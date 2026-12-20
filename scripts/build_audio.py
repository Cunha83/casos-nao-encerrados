import asyncio
import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import edge_tts
import numpy as np
from scipy.signal import butter, filtfilt

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_music

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "audio"
PARTS_DIR = AUDIO_DIR / "parts"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
PARTS_DIR.mkdir(parents=True, exist_ok=True)

SR = 48000
VOICE = "pt-BR-AntonioNeural"
PITCH = "-7Hz"
LONG_RATE = "-11%"
SHORT_RATE = "-1%"

# Roteiro LITERAL EXATO dividido em blocos de frase (pause_after em segundos)
SCENES_SCRIPT = [
    {
        "id": 1,
        "slug": "cena1_gancho",
        "hero": "18:30",
        "seals": ["FATO"],
        "scene_pause_after": 2.4,
        "segments": [
            ("Dezoito e trinta: ingerir cápsula.", 0.70),
            ("Depois do efeito, proteger os metais.", 0.65),
            ("Aguardar sinal.", 0.65),
            ("Máscara.", 1.10),
            ("Esse bilhete foi encontrado no bolso de um homem morto no alto de um morro em Niterói, em agosto de 1966.", 0.85),
            ("Ao lado dele, outro homem morto.", 0.85),
            ("Os dois vestiam terno, capa de chuva e uma máscara de chumbo sobre os olhos.", 1.05),
            ("E até hoje, quase sessenta anos depois, ninguém sabe dizer do que eles morreram.", 0.90),
            ("Esse é o caso das Máscaras de Chumbo.", 0.75),
            ("E ele continua não encerrado.", 0.80),
        ],
    },
    {
        "id": 2,
        "slug": "cena2_quem_eram",
        "hero": "DOIS TÉCNICOS",
        "seals": ["FATO"],
        "scene_pause_after": 2.4,
        "segments": [
            ("Miguel José Viana, 34 anos.", 0.65),
            ("Manoel Pereira da Cruz, 32.", 0.80),
            ("Os dois eram técnicos em eletrônica em Campos dos Goytacazes, no interior do Rio de Janeiro, onde trabalhavam com conserto de aparelhos.", 0.85),
            ("No dia 17 de agosto de 1966, eles saíram de casa dizendo às famílias que viajariam para comprar material de trabalho.", 0.85),
            ("Pegaram um ônibus e chegaram a Niterói no começo da tarde.", 0.65),
            ("Chovia.", 0.85),
            ("Em Niterói, compraram duas capas de chuva iguais e uma garrafa de água mineral.", 0.75),
            ("Depois, subiram o Morro do Vintém.", 0.85),
            ("Foi a última vez que alguém os viu com vida — pelo menos, a última vez que a investigação conseguiu confirmar.", 0.80),
        ],
    },
    {
        "id": 3,
        "slug": "cena3_descoberta",
        "hero": "20 DE AGOSTO",
        "seals": ["FATO"],
        "scene_pause_after": 2.5,
        "segments": [
            ("Três dias depois, no sábado, 20 de agosto, um rapaz de 18 anos que empinava pipa no morro encontrou os dois corpos, lado a lado, já em decomposição.", 0.85),
            ("Não havia sinais aparentes de violência.", 0.80),
            ("Perto deles, a polícia recolheu a garrafa de água vazia, um pacote com duas toalhas e as máscaras: peças rústicas de chumbo, recortadas em formato de óculos.", 0.90),
            ("Num dos bolsos, um bloco de anotações com códigos de válvulas eletrônicas — material de trabalho dos dois — e o bilhete, com a letra que exames grafotécnicos atribuíram a Miguel.", 0.95),
            ("Repare no que esse bilhete é: não é um recado de despedida, não é uma ameaça.", 0.80),
            ("É uma instrução, com hora marcada.", 0.80),
            ("Alguém planejou estar naquele morro, naquela hora, fazer alguma coisa — e esperar um sinal.", 0.85),
        ],
    },
    {
        "id": 4,
        "slug": "cena4_dinheiro",
        "hero": "E O DINHEIRO?",
        "seals": ["HIPÓTESE"],
        "scene_pause_after": 2.5,
        "segments": [
            ("A primeira hipótese da polícia foi a mais comum: latrocínio, roubo seguido de morte.", 0.85),
            ("Os dois teriam saído de Campos com uma quantia considerável para a época — os valores variam conforme a fonte, e é importante dizer que variam — e só uma parte pequena desse dinheiro foi encontrada com os corpos.", 0.95),
            ("Mas a cena não combinava com um assalto comum: não havia sinais de luta, os corpos estavam lado a lado, vestidos, com as máscaras e o bilhete.", 0.90),
            ("Quem rouba e mata não costuma deixar uma instrução escrita com hora marcada no bolso da vítima.", 0.85),
            ("A hipótese do roubo nunca foi provada — e nunca foi totalmente descartada.", 0.85),
        ],
    },
    {
        "id": 5,
        "slug": "cena5_pericia",
        "hero": "INDETERMINADA",
        "seals": ["FATO"],
        "scene_pause_after": 2.6,
        "segments": [
            ("Aqui está o centro deste caso, e ele não é sobrenatural: é burocrático.", 0.90),
            ("O laudo do Instituto Médico Legal saiu quase dois meses depois da descoberta dos corpos e apontou causa indeterminada para as duas mortes.", 0.85),
            ("Não havia sinais de violência.", 0.75),
            ("E o exame que poderia responder à pergunta principal — o toxicológico, para saber se eles ingeriram alguma substância, como o bilhete sugere — nunca foi concluído de forma confiável, porque os corpos já estavam em decomposição avançada quando foram examinados.", 0.95),
            ("Pense nisso: o bilhete fala em ingerir uma cápsula.", 0.80),
            ("A única prova capaz de confirmar ou descartar isso era o exame toxicológico.", 0.80),
            ("Esse exame se perdeu.", 1.05),
            ("Sem causa da morte, qualquer teoria vira chute — e foi exatamente isso que aconteceu nas décadas seguintes.", 0.90),
        ],
    },
    {
        "id": 6,
        "slug": "cena6_conclusao_policial",
        "hero": "EXPERIÊNCIA?",
        "seals": ["FATO", "HIPÓTESE"],
        "scene_pause_after": 2.5,
        "segments": [
            ("Em setembro de 1966, o delegado responsável concluiu que os dois morreram numa, nas palavras registradas na imprensa da época, experiência parapsicológica mal-sucedida.", 0.90),
            ("A investigação encontrou, na oficina de um deles, restos do chumbo usado nas máscaras e material de leitura sobre espiritismo científico, com trechos marcados falando de máscaras e de luz intensa.", 0.85),
            ("Um amigo dos dois relatou o interesse deles por esse tipo de experiência.", 0.80),
            ("Isso é fato documentado: eles se prepararam, fabricaram as máscaras e subiram o morro seguindo um plano.", 0.90),
            ("O que é hipótese — e precisa ser dito como hipótese — é que a cápsula tenha causado as mortes.", 0.85),
            ("Sem toxicológico, ninguém provou.", 0.80),
            ("A conclusão policial foi uma interpretação, não uma prova.", 0.85),
        ],
    },
    {
        "id": 7,
        "slug": "cena7_luz",
        "hero": "O RELATO",
        "seals": ["RELATO"],
        "scene_pause_after": 2.5,
        "segments": [
            ("E tem o relato que transformou esse caso policial em lenda mundial.", 0.85),
            ("Uma moradora de Niterói contou à imprensa, dias depois, que na noite de 17 de agosto viu um objeto oval e alaranjado, com brilho ao redor, pairando sobre o Morro do Vintém por alguns minutos.", 0.90),
            ("Esse relato existe e foi publicado na época — isso é fato.", 0.85),
            ("O que ele significa, ninguém sabe.", 0.75),
            ("Pode ter sido um fenômeno comum mal interpretado, pode ter sido exagero de memória depois que o caso ficou famoso, pode ter sido qualquer outra coisa.", 0.85),
            ("O que ele não é: prova.", 0.85),
            ("Nenhuma investigação ligou aquela luz às mortes.", 0.80),
            ("Mas foi esse relato que fez o caso atravessar fronteiras e entrar para sempre nas listas de mistérios sem solução.", 0.85),
        ],
    },
    {
        "id": 8,
        "slug": "cena8_arquivamento",
        "hero": "ARQUIVADO",
        "seals": ["FATO"],
        "scene_pause_after": 2.5,
        "segments": [
            ("Sem causa da morte, sem toxicológico e sem suspeito, a investigação foi arquivada cerca de três anos depois, em 1969.", 0.85),
            ("Ninguém foi responsabilizado.", 0.75),
            ("Nenhuma das hipóteses — roubo, substância ingerida por vontade própria, experiência que deu errado, participação de terceiros — foi provada ou descartada com prova material.", 0.95),
            ("O arquivo fechou, mas o caso não.", 0.85),
            ("E repare na ironia: o que manteve esse mistério vivo por quase sessenta anos não foi um sinal no céu.", 0.80),
            ("Foi um exame que não foi feito a tempo.", 0.90),
            ("A pergunta mais simples de todas — do que eles morreram? — ficou sem resposta por falha do próprio processo.", 0.85),
        ],
    },
    {
        "id": 9,
        "slug": "cena9_fecho_cta",
        "hero": "QUAL É A SUA TEORIA?",
        "seals": ["FATO", "HIPÓTESE", "LENDA"],
        "scene_pause_after": 2.2,
        "segments": [
            ("Então vamos separar, como a gente faz aqui.", 0.75),
            ("Fato: dois técnicos subiram um morro com máscaras de chumbo fabricadas por eles, um bilhete com hora marcada e uma cápsula mencionada que nunca foi encontrada.", 0.85),
            ("Fato: não havia sinais de violência, e a causa das mortes nunca foi determinada.", 0.85),
            ("Hipótese: uma experiência que saiu do controle.", 0.70),
            ("Hipótese: crime com participação de terceiros.", 0.75),
            ("Lenda: tudo o que foi acrescentado depois sem prova.", 0.95),
            ("Agora eu quero saber de você: com o que a investigação realmente provou, qual explicação faz mais sentido?", 0.70),
            ("Comenta aí embaixo.", 0.65),
            ("E se você gosta de caso real contado sem inventar detalhe, deixa o like e se inscreve no canal, porque toda semana tem um caso novo aqui.", 0.80),
            ("No próximo vídeo, uma mulher que saiu para almoçar no centro do Rio, em plena luz do dia, e nunca mais foi vista.", 0.90),
            ("Esse é o Casos Não Encerrados.", 0.65),
            ("Até lá.", 1.20),
        ],
    },
]

SHORT1_SEGMENTS = [
    ("Dezoito e trinta: ingerir cápsula.", 0.45),
    ("Depois do efeito, proteger os metais.", 0.40),
    ("Aguardar sinal.", 0.40),
    ("Máscara.", 0.65),
    ("Esse bilhete foi encontrado no bolso de um homem morto no alto de um morro em Niterói, em agosto de 1966.", 0.45),
    ("Ao lado dele, outro homem morto.", 0.40),
    ("Os dois vestiam terno, capa de chuva e uma máscara de chumbo sobre os olhos.", 0.60),
    ("Do que eles morreram? Ninguém sabe até hoje. O caso completo está no canal, se inscreve para não perder.", 0.55),
]

SHORT2_FULL_SEGMENTS = [
    ("O laudo do Instituto Médico Legal saiu quase dois meses depois da descoberta dos corpos e apontou causa indeterminada para as duas mortes.", 0.45),
    ("Não havia sinais de violência.", 0.35),
    ("E o exame que poderia responder à pergunta principal — o toxicológico, para saber se eles ingeriram alguma substância, como o bilhete sugere — nunca foi concluído de forma confiável, porque os corpos já estavam em decomposição avançada quando foram examinados.", 0.55),
    ("Pense nisso: o bilhete fala em ingerir uma cápsula.", 0.40),
    ("A única prova capaz de confirmar ou descartar isso era o exame toxicológico.", 0.40),
    ("Esse exame se perdeu.", 0.60),
    ("O mistério não é o sinal. É o exame que não foi feito. Caso completo no canal.", 0.55),
]

SHORT2_COMPACT_SEGMENTS = [
    ("O exame que poderia responder à pergunta principal — o toxicológico, para saber se eles ingeriram alguma substância, como o bilhete sugere — nunca foi concluído de forma confiável, porque os corpos já estavam em decomposição avançada quando foram examinados.", 0.50),
    ("Pense nisso: o bilhete fala em ingerir uma cápsula.", 0.40),
    ("A única prova capaz de confirmar ou descartar isso era o exame toxicológico.", 0.40),
    ("Esse exame se perdeu.", 0.60),
    ("O mistério não é o sinal. É o exame que não foi feito. Caso completo no canal.", 0.55),
]


def norm_tok(s: str) -> str:
    return re.sub(r"[^\wáéíóúâêôãõàç]", "", s.lower(), flags=re.UNICODE)


def decode_mp3_to_f32(mp3_path: Path) -> np.ndarray:
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(mp3_path),
        "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"
    ]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, dtype=np.float32).copy()


def trim_silence_bounds(samples: np.ndarray, thr_db: float = -45.0) -> tuple[np.ndarray, float, float]:
    thr = 10.0 ** (thr_db / 20.0)
    idx = np.flatnonzero(np.abs(samples) > thr)
    if len(idx) == 0:
        return samples, 0.0, len(samples) / SR
    pad_pre = int(0.015 * SR)
    pad_post = int(0.030 * SR)
    first_idx = max(0, int(idx[0]) - pad_pre)
    last_idx = min(len(samples), int(idx[-1]) + pad_post)
    trimmed = samples[first_idx:last_idx]
    return trimmed, first_idx / SR, last_idx / SR


def map_words_to_original(text: str, wb_events: list[dict], trim_start_s: float, trimmed_dur: float) -> list[dict]:
    """Alinha eventos WordBoundary do edge-tts com os tokens exatos (com pontuacao) do roteiro."""
    orig_tokens = text.split()
    if not wb_events or not orig_tokens:
        # Fallback proporcional
        total_chars = max(1, sum(len(t) for t in orig_tokens))
        cur = 0.0
        out = []
        for t in orig_tokens:
            d = trimmed_dur * (len(t) / total_chars)
            out.append({"text": t, "start": round(cur, 4), "end": round(cur + d, 4)})
            cur += d
        return out

    # Normaliza tempos dos eventos relativos ao audio aparado
    ev = []
    for e in wb_events:
        st = max(0.0, (e["offset"] / 1e7) - trim_start_s)
        dur = max(0.02, e["duration"] / 1e7)
        en = min(trimmed_dur, st + dur)
        if en <= st:
            en = min(trimmed_dur, st + 0.04)
        ev.append({"text": e["text"], "norm": norm_tok(e["text"]), "start": st, "end": en})

    # Se quantidade bate, 1:1 direto; caso contrario, interpola por matching guloso
    aligned = []
    if len(ev) == len(orig_tokens):
        for tok, e in zip(orig_tokens, ev):
            aligned.append({"text": tok, "start": round(e["start"], 4), "end": round(e["end"], 4)})
        return aligned

    e_idx = 0
    for i, tok in enumerate(orig_tokens):
        nt = norm_tok(tok)
        if not nt:
            # Pontuacao isolada (ex: travessao "—"): anexa ao fim anterior
            t_ref = aligned[-1]["end"] if aligned else 0.0
            aligned.append({"text": tok, "start": round(t_ref, 4), "end": round(min(trimmed_dur, t_ref + 0.04), 4)})
            continue
        # Procura melhor match nos proximos eventos
        found = -1
        for k in range(e_idx, min(len(ev), e_idx + 4)):
            if ev[k]["norm"] == nt or (len(nt) >= 3 and (ev[k]["norm"].startswith(nt[:3]) or nt.startswith(ev[k]["norm"][:3]))):
                found = k
                break
        if found >= 0:
            aligned.append({"text": tok, "start": round(ev[found]["start"], 4), "end": round(ev[found]["end"], 4)})
            e_idx = found + 1
        else:
            # Interpola entre o fim anterior e o proximo evento
            prev_end = aligned[-1]["end"] if aligned else 0.0
            if e_idx < len(ev):
                next_st = ev[e_idx]["start"]
                st = prev_end
                en = max(st + 0.05, next_st if next_st > st else st + 0.14)
            else:
                st = prev_end
                en = min(trimmed_dur, st + 0.18)
            aligned.append({"text": tok, "start": round(st, 4), "end": round(min(trimmed_dur, en), 4)})
    return aligned


async def synth_segment_with_wb(text: str, rate: str, mp3_path: Path, wb_path: Path) -> tuple[np.ndarray, list[dict]]:
    if not (mp3_path.exists() and wb_path.exists()):
        last_err = None
        for attempt in range(1, 6):
            try:
                comm = edge_tts.Communicate(text, VOICE, rate=rate, pitch=PITCH, boundary="WordBoundary")
                chunks = bytearray()
                wbs = []
                async for msg in comm.stream():
                    if msg["type"] == "audio":
                        chunks.extend(msg["data"])
                    elif msg["type"] == "WordBoundary":
                        wbs.append({
                            "offset": msg["offset"],
                            "duration": msg["duration"],
                            "text": msg["text"],
                        })
                if len(chunks) == 0:
                    raise RuntimeError("Audio vazio retornado pelo edge-tts")
                mp3_path.write_bytes(bytes(chunks))
                wb_path.write_text(json.dumps(wbs, ensure_ascii=False), encoding="utf-8")
                break
            except Exception as exc:
                last_err = exc
                wait_s = 2.0 * attempt
                print(f"  [retry {attempt}/5] {mp3_path.name}: {exc} (aguardando {wait_s:.0f}s)")
                await asyncio.sleep(wait_s)
        else:
            raise last_err
    else:
        wbs = json.loads(wb_path.read_text(encoding="utf-8"))

    raw = decode_mp3_to_f32(mp3_path)
    trimmed, trim_start_s, _ = trim_silence_bounds(raw, thr_db=-45.0)
    words = map_words_to_original(text, wbs, trim_start_s, len(trimmed) / SR)
    return trimmed, words


def write_wav_mono(path: Path, samples: np.ndarray) -> None:
    peak = float(np.max(np.abs(samples))) + 1e-12
    if peak > 0.98:
        samples = samples * (0.98 / peak)
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def write_wav_stereo(path: Path, sig_l: np.ndarray, sig_r: np.ndarray) -> None:
    stereo = np.stack([sig_l, sig_r], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def process_voice_chain(in_wav: Path, out_wav: Path) -> None:
    af = (
        "highpass=f=75,"
        "equalizer=f=140:t=q:w=1.2:g=2.8,"
        "equalizer=f=6500:t=q:w=1.5:g=-1.8,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180,"
        "loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(in_wav), "-af", af, "-ac", "2", str(out_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def format_ass_time(t: float) -> str:
    t = max(0.0, t)
    cs = int(round(t * 100))
    s, cs = divmod(cs, 100)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_single_line_cues(words: list[dict], max_chars: int) -> list[dict]:
    """Agrupa palavras em legendas curtas garantidamente de 1 linha."""
    cues = []
    cur = []
    cur_len = 0
    for w in words:
        tok = w["text"].strip()
        if not tok:
            continue
        # Ignora travessao solto como inicio de legenda; cola na palavra anterior
        if tok == "—" and cur:
            cur[-1] = {**cur[-1], "text": cur[-1]["text"] + " —", "end": w["end"]}
            cur_len += 2
            continue
        add_len = len(tok) + (1 if cur else 0)
        # Quebra se exceder max_chars ou apos pontuacao forte se ja tiver >= 2 palavras
        should_break = False
        if cur and (cur_len + add_len > max_chars):
            should_break = True
        elif cur and len(cur) >= 2 and cur[-1]["text"].endswith((".", "!", "?", ":")) and (cur_len >= max_chars * 0.45):
            should_break = True
        if should_break:
            cues.append({
                "text": " ".join(x["text"] for x in cur),
                "start": cur[0]["start"],
                "end": cur[-1]["end"],
            })
            cur = [w]
            cur_len = len(tok)
        else:
            cur.append(w)
            cur_len += add_len
    if cur:
        cues.append({
            "text": " ".join(x["text"] for x in cur),
            "start": cur[0]["start"],
            "end": cur[-1]["end"],
        })

    # Limpa pequenas sobreposicoes e da leve folga de leitura
    for i in range(len(cues)):
        if i < len(cues) - 1:
            nxt_st = cues[i + 1]["start"]
            if nxt_st - cues[i]["end"] < 0.25:
                cues[i]["end"] = max(cues[i]["start"] + 0.12, nxt_st - 0.02)
            else:
                cues[i]["end"] = min(nxt_st - 0.04, cues[i]["end"] + 0.18)
        else:
            cues[i]["end"] = cues[i]["end"] + 0.22
    return cues


def write_ass(path: Path, cues: list[dict], res_x: int, res_y: int, font_size: int, margin_v: int, highlight_yellow: bool = False) -> None:
    # WrapStyle=2 impede quebra automatica de linha em qualquer circunstancia
    header = f"""[Script Info]
Title: Casos Nao Encerrados - EP01
ScriptType: v4.00+
PlayResX: {res_x}
PlayResY: {res_y}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Impact,{font_size},&H00E2EFF4,&H002EC1F2,&H00080A0B,&H96000000,-1,0,0,0,100,100,1.2,0,1,4.5,2.5,2,60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for c in cues:
        txt = c["text"].replace("\n", " ").replace("{", "(").replace("}", ")")
        # Caixa alta para visual editorial condensado bold
        txt_up = txt.upper()
        lines.append(
            f"Dialogue: 0,{format_ass_time(c['start'])},{format_ass_time(c['end'])},Sub,,0,0,0,,{txt_up}\n"
        )
    path.write_text("".join(lines), encoding="utf-8")


def _make_stamp_sound() -> np.ndarray:
    n = int(0.32 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(77)
    thud = np.sin(2 * np.pi * (115.0 * np.exp(-t * 18.0) + 42.0) * t) * np.exp(-t / 0.055)
    b_n, a_n = butter(2, [350.0 / (SR / 2), 2600.0 / (SR / 2)], btype="band")
    slap = filtfilt(b_n, a_n, rng.standard_normal(n) * np.exp(-t / 0.018)).astype(np.float32)
    out = 0.72 * thud + 0.48 * slap
    return out.astype(np.float32)


def _make_type_tick(seed: int) -> np.ndarray:
    n = int(0.045 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(seed)
    b_t, a_t = butter(2, [900.0 / (SR / 2), 4200.0 / (SR / 2)], btype="band")
    click = filtfilt(b_t, a_t, rng.standard_normal(n) * np.exp(-t / 0.005)).astype(np.float32)
    click += (0.18 * np.sin(2 * np.pi * 1650.0 * t) * np.exp(-t / 0.006)).astype(np.float32)
    return click.astype(np.float32) * 0.55


def _make_paper_slide() -> np.ndarray:
    n = int(0.36 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(33)
    env = np.sin(np.pi * (t / 0.36)) ** 1.4
    b_p, a_p = butter(2, [700.0 / (SR / 2), 3400.0 / (SR / 2)], btype="band")
    rust = filtfilt(b_p, a_p, rng.standard_normal(n) * env).astype(np.float32)
    return rust * 0.28


def synthesize_foley_track(wav_path: Path, total_dur: float, events: list[dict]) -> None:
    n = int(round(total_dur * SR))
    sig_l = np.zeros(n, dtype=np.float32)
    sig_r = np.zeros(n, dtype=np.float32)
    stamp = _make_stamp_sound()
    paper = _make_paper_slide()
    ticks = [_make_type_tick(100 + i) for i in range(6)]

    for i, ev in enumerate(events):
        t0 = float(ev["t"])
        if t0 < 0 or t0 >= total_dur:
            continue
        idx = int(round(t0 * SR))
        gain = float(ev.get("gain", 0.7))
        kind = ev["kind"]
        if kind == "stamp":
            snd = stamp * gain
            pan = 0.0
        elif kind == "paper":
            snd = paper * gain
            pan = -0.15 if (i % 2 == 0) else 0.15
        elif kind == "tick":
            snd = ticks[i % len(ticks)] * gain
            pan = -0.12 if (i % 2 == 0) else 0.12
        else:
            continue
        take = min(len(snd), n - idx)
        gl = np.sqrt(0.5 * (1.0 - pan))
        gr = np.sqrt(0.5 * (1.0 + pan))
        sig_l[idx : idx + take] += snd[:take] * gl
        sig_r[idx : idx + take] += snd[:take] * gr

    peak = float(np.max(np.abs([sig_l, sig_r])))
    if peak > 0.95:
        scale = 0.95 / peak
        sig_l *= scale
        sig_r *= scale
    write_wav_stereo(wav_path, sig_l, sig_r)


def mix_master(voice_wav: Path, music_raw_wav: Path, foley_wav: Path, out_m4a: Path, total_dur: float) -> None:
    fade_start = max(0.0, total_dur - 0.9)
    fc = (
        f"[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur={total_dur:.3f},asplit=2[vo_mix][vo_sc];"
        "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        "loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000,"
        "equalizer=f=1800:t=q:w=1.0:g=-3.5,"
        f"volume=-8dB,afade=t=in:st=0:d=0.15,afade=t=out:st={fade_start:.3f}:d=0.9[mus_pre];"
        "[mus_pre][vo_sc]sidechaincompress=threshold=0.04:ratio=2.8:attack=25:release=350[mus_duck];"
        f"[2:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur={total_dur:.3f},volume=-6dB[fol];"
        "[vo_mix][mus_duck][fol]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,"
        "loudnorm=I=-15:TP=-1.5:LRA=8,aresample=48000[out]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(voice_wav),
            "-i", str(music_raw_wav),
            "-i", str(foley_wav),
            "-filter_complex", fc,
            "-map", "[out]",
            "-c:a", "aac", "-b:a", "192k",
            str(out_m4a),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def assemble_track(items: list[tuple[np.ndarray, float]]) -> tuple[np.ndarray, list[float]]:
    """Concatena (samples, pause_after_s) e retorna audio + starts de cada item."""
    chunks = []
    starts = []
    cur = 0
    for wav, pause_s in items:
        starts.append(cur / SR)
        chunks.append(wav)
        cur += len(wav)
        p_n = int(round(pause_s * SR))
        if p_n > 0:
            chunks.append(np.zeros(p_n, dtype=np.float32))
            cur += p_n
    return np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float32), starts


async def build_long() -> dict:
    print("[LONGO] Sintetizando Cenas 1-9...")
    scene_data = []
    total_speech_s = 0.0
    for sc in SCENES_SCRIPT:
        segs_out = []
        for s_i, (text, pause_after) in enumerate(sc["segments"], start=1):
            mp3_p = PARTS_DIR / f"long_c{sc['id']:02d}_s{s_i:02d}.mp3"
            wb_p = PARTS_DIR / f"long_c{sc['id']:02d}_s{s_i:02d}.wb.json"
            wav, words = await synth_segment_with_wb(text, LONG_RATE, mp3_p, wb_p)
            dur = len(wav) / SR
            total_speech_s += dur
            segs_out.append({"idx": s_i, "text": text, "dur": dur, "pause_after": pause_after, "wav": wav, "words": words})
        scene_data.append({**sc, "segs": segs_out})

    # Calcula duracao inicial com as pausas padrao
    def calc_total(extra_seg_pause: float = 0.0, extra_scene_pause: float = 0.0) -> float:
        tot = 0.0
        for sc in scene_data:
            for j, sg in enumerate(sc["segs"]):
                tot += sg["dur"]
                if j < len(sc["segs"]) - 1:
                    tot += sg["pause_after"] + extra_seg_pause
                else:
                    tot += sc["scene_pause_after"] + extra_scene_pause
        return tot

    base_total = calc_total(0.0, 0.0)
    print(f"[LONGO] Fala pura: {total_speech_s:.2f}s | Base com pausas: {base_total:.2f}s")

    # Garante duracao dentro de 550s-640s (9m10s a 10m40s)
    extra_seg = 0.0
    extra_sc = 0.0
    if base_total < 550.0:
        deficit = 556.0 - base_total
        num_seg_gaps = sum(len(sc["segs"]) - 1 for sc in scene_data)
        num_sc_gaps = len(scene_data)
        # Distribui principalmente entre cenas e levemente entre frases (evitando pausas artificiais)
        extra_sc = min(1.8, (deficit * 0.30) / max(1, num_sc_gaps))
        rem = max(0.0, deficit - extra_sc * num_sc_gaps)
        extra_seg = rem / max(1, num_seg_gaps)
        print(f"[LONGO] Ajustando pausas (+{extra_seg:.2f}s/frase, +{extra_sc:.2f}s/cena) para atingir ~556s")

    # Monta timeline completa
    items = []
    scenes_meta = []
    all_words = []
    foley_events = []
    cursor = 0.0
    for sc in scene_data:
        sc_start = cursor
        segs_meta = []
        for j, sg in enumerate(sc["segs"]):
            is_last = (j == len(sc["segs"]) - 1)
            pause_s = (sc["scene_pause_after"] + extra_sc) if is_last else (sg["pause_after"] + extra_seg)
            sg_start = cursor
            sg_end = sg_start + sg["dur"]
            # Ajusta words para tempo global
            global_words = [
                {"text": w["text"], "start": round(sg_start + w["start"], 4), "end": round(sg_start + w["end"], 4)}
                for w in sg["words"]
            ]
            all_words.extend(global_words)
            segs_meta.append({
                "idx": sg["idx"],
                "text": sg["text"],
                "start": round(sg_start, 3),
                "end": round(sg_end, 3),
                "dur": round(sg["dur"], 3),
                "pause_after": round(pause_s, 3),
            })
            items.append((sg["wav"], pause_s))
            cursor += sg["dur"] + pause_s

        sc_end = cursor
        scenes_meta.append({
            "id": sc["id"],
            "slug": sc["slug"],
            "hero": sc["hero"],
            "seals": sc["seals"],
            "start": round(sc_start, 3),
            "end": round(sc_end, 3),
            "speech_end": round(segs_meta[-1]["end"], 3),
            "segments": segs_meta,
        })

        # Foley de transicao seca + carimbo
        if sc["id"] >= 2:
            foley_events.append({"t": round(sc_start + 0.04, 3), "kind": "stamp", "gain": 0.72})

    # Foley especifico de cenas
    # Cena 1: maquina de escrever nos 4 primeiros segmentos (bilhete)
    for sg in scenes_meta[0]["segments"][:4]:
        t_tick = sg["start"]
        while t_tick < sg["end"] - 0.08:
            foley_events.append({"t": round(t_tick, 3), "kind": "tick", "gain": 0.42})
            t_tick += 0.14
    # Cena 3: papel deslizando nas fichas
    for sg in scenes_meta[2]["segments"][2:5]:
        foley_events.append({"t": round(sg["start"] + 0.3, 3), "kind": "paper", "gain": 0.60})
    # Cena 5: carimbo CAUSA INDETERMINADA
    c5_seg2 = scenes_meta[4]["segments"][1]
    foley_events.append({"t": round(c5_seg2["start"] + c5_seg2["dur"] * 0.62, 3), "kind": "stamp", "gain": 0.85})
    # Cena 8: pasta fechando + carimbo ARQUIVADO
    c8_seg1 = scenes_meta[7]["segments"][0]
    foley_events.append({"t": round(c8_seg1["start"] + c8_seg1["dur"] * 0.55, 3), "kind": "paper", "gain": 0.70})
    foley_events.append({"t": round(c8_seg1["start"] + c8_seg1["dur"] * 0.68, 3), "kind": "stamp", "gain": 0.90})

    raw_vo, _ = assemble_track(items)
    total_dur = len(raw_vo) / SR

    # Salva ASS 16:9 (1 linha por vez, <= 38 chars)
    cues = build_single_line_cues(all_words, max_chars=38)
    write_ass(AUDIO_DIR / "longo.ass", cues, 1920, 1080, font_size=56, margin_v=58)

    master_m4a = AUDIO_DIR / "longo_master.m4a"
    if master_m4a.exists() and master_m4a.stat().st_size > 1_000_000:
        print(f"[LONGO] Reutilizando master existente: {master_m4a} ({total_dur:.2f}s)")
    else:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            vo_raw_w = td_p / "longo_vo_raw.wav"
            vo_proc_w = td_p / "longo_vo_proc.wav"
            mus_raw_w = td_p / "longo_music_raw.wav"
            fol_w = td_p / "longo_foley.wav"

            write_wav_mono(vo_raw_w, raw_vo)
            process_voice_chain(vo_raw_w, vo_proc_w)
            print(f"[LONGO] Sintetizando trilha continua de {total_dur:.2f}s...")
            gen_music.synthesize_music_wav(mus_raw_w, total_dur + 0.5, sr=SR)
            synthesize_foley_track(fol_w, total_dur, foley_events)
            print("[LONGO] Mixando master audio/longo_master.m4a...")
            mix_master(vo_proc_w, mus_raw_w, fol_w, master_m4a, total_dur)

    print(f"[LONGO] OK! Duracao total: {total_dur:.2f}s ({total_dur/60:.2f} min) | Legendas: {len(cues)}")
    return {"duration": round(total_dur, 3), "scenes": scenes_meta, "foley": foley_events, "num_cues": len(cues)}


async def build_short(name: str, segments: list[tuple[str, float]], rate: str, foley_fn) -> dict:
    print(f"[{name.upper()}] Sintetizando...")
    items = []
    segs_meta = []
    all_words = []
    cursor = 0.0
    for idx, (text, pause_after) in enumerate(segments, start=1):
        mp3_p = PARTS_DIR / f"{name}_r{rate.replace('%','p')}_s{idx:02d}.mp3"
        wb_p = PARTS_DIR / f"{name}_r{rate.replace('%','p')}_s{idx:02d}.wb.json"
        wav, words = await synth_segment_with_wb(text, rate, mp3_p, wb_p)
        dur = len(wav) / SR
        global_words = [
            {"text": w["text"], "start": round(cursor + w["start"], 4), "end": round(cursor + w["end"], 4)}
            for w in words
        ]
        all_words.extend(global_words)
        segs_meta.append({
            "idx": idx,
            "text": text,
            "start": round(cursor, 3),
            "end": round(cursor + dur, 3),
            "dur": round(dur, 3),
            "pause_after": pause_after,
        })
        items.append((wav, pause_after))
        cursor += dur + pause_after

    raw_vo, _ = assemble_track(items)
    total_dur = len(raw_vo) / SR
    foley_events = foley_fn(segs_meta)

    cues = build_single_line_cues(all_words, max_chars=24)
    write_ass(AUDIO_DIR / f"{name}.ass", cues, 1080, 1920, font_size=64, margin_v=270)

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        vo_raw_w = td_p / f"{name}_vo_raw.wav"
        vo_proc_w = td_p / f"{name}_vo_proc.wav"
        mus_raw_w = td_p / f"{name}_music_raw.wav"
        fol_w = td_p / f"{name}_foley.wav"

        write_wav_mono(vo_raw_w, raw_vo)
        process_voice_chain(vo_raw_w, vo_proc_w)
        gen_music.synthesize_music_wav(mus_raw_w, total_dur + 0.5, sr=SR)
        synthesize_foley_track(fol_w, total_dur, foley_events)
        mix_master(vo_proc_w, mus_raw_w, fol_w, AUDIO_DIR / f"{name}_master.m4a", total_dur)

    print(f"[{name.upper()}] OK! Duracao: {total_dur:.2f}s | Legendas: {len(cues)}")
    return {"duration": round(total_dur, 3), "segments": segs_meta, "foley": foley_events, "rate": rate, "num_cues": len(cues)}


def foley_short1(segs):
    evs = []
    for sg in segs[:4]:
        t = sg["start"]
        while t < sg["end"] - 0.06:
            evs.append({"t": round(t, 3), "kind": "tick", "gain": 0.44})
            t += 0.14
    evs.append({"t": round(segs[4]["start"], 3), "kind": "stamp", "gain": 0.68})
    evs.append({"t": round(segs[-1]["start"], 3), "kind": "stamp", "gain": 0.78})
    return evs


def foley_short2(segs):
    evs = [
        {"t": 0.05, "kind": "stamp", "gain": 0.72},
        {"t": round(segs[-2]["start"], 3), "kind": "stamp", "gain": 0.85},
        {"t": round(segs[-1]["start"], 3), "kind": "paper", "gain": 0.65},
    ]
    return evs


async def main():
    long_info = await build_long()
    s1_info = await build_short("short1", SHORT1_SEGMENTS, SHORT_RATE, foley_short1)
    # Tenta Short 2 completo; se > 48.5s usa a versao compacta exata (comecando na frase do toxicologico)
    s2_info = await build_short("short2", SHORT2_FULL_SEGMENTS, SHORT_RATE, foley_short2)
    if s2_info["duration"] > 49.0:
        print(f"[SHORT2] {s2_info['duration']:.2f}s > 49.0s -> usando trecho exato focado no toxicologico...")
        s2_info = await build_short("short2", SHORT2_COMPACT_SEGMENTS, SHORT_RATE, foley_short2)

    timeline = {"longo": long_info, "short1": s1_info, "short2": s2_info}
    (AUDIO_DIR / "timeline_ep01.json").write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TIMELINE SALVA EM audio/timeline_ep01.json")


if __name__ == "__main__":
    asyncio.run(main())
