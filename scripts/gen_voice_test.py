import asyncio
import json
import subprocess
import wave
from pathlib import Path

import edge_tts
import numpy as np
from scipy.signal import butter, filtfilt

VOICE = "pt-BR-AntonioNeural"
RATE = "-3%"
PITCH = "-7Hz"

# Texto EXATO da Cena 1 dividido em blocos para controlar pausas dramaticas antes das revelacoes
SEGMENTS = [
    ("Dezoito e trinta: ingerir cápsula. Depois do efeito, proteger os metais. Aguardar sinal. Máscara.", 0.70),
    ("Esse bilhete foi encontrado no bolso de um homem morto no alto de um morro em Niterói, em agosto de 1966.", 0.45),
    ("Ao lado dele, outro homem morto.", 0.45),
    ("Os dois vestiam terno, capa de chuva e uma máscara de chumbo sobre os olhos.", 0.65),
    ("E até hoje, quase sessenta anos depois, ninguém sabe dizer do que eles morreram.", 0.55),
    ("Esse é o caso das Máscaras de Chumbo.", 0.35),
    ("E ele continua não encerrado.", 0.25),
]

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "audio" / "teste_cena1"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def probe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
    )


def synthesize_tension_bed(wav_path: Path, duration: float, sr: int = 48000) -> None:
    """Sintetiza trilha discreta de tensao de documentario (100% original / livre de direitos)."""
    n = int(round(duration * sr))
    t = np.arange(n, dtype=np.float64) / sr

    # Drone grave em Re menor / quintas abertas com LFO muito lento (0.07 Hz)
    lfo_l = 0.78 + 0.22 * np.sin(2 * np.pi * 0.07 * t)
    lfo_r = 0.78 + 0.22 * np.sin(2 * np.pi * 0.07 * t + 0.85)
    drone_base = (
        0.52 * np.sin(2 * np.pi * 73.42 * t)          # D2
        + 0.28 * np.sin(2 * np.pi * 110.0 * t + 0.4)  # A2
        + 0.36 * np.sin(2 * np.pi * 36.71 * t)        # D1 sub
        + 0.08 * np.sin(2 * np.pi * 146.83 * t + 1.1) # D3 sutil
    )
    # Harmonica de tensao quase imperceptivel (F3 leve)
    pad_l = drone_base * lfo_l + 0.05 * np.sin(2 * np.pi * 174.61 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.045 * t))
    pad_r = drone_base * lfo_r + 0.05 * np.sin(2 * np.pi * 174.61 * t + 0.6) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.045 * t + 0.9))

    # Filtro passa-baixa (~320 Hz) para manter o drone escuro e discreto
    b_lp, a_lp = butter(4, 320.0 / (sr / 2.0), btype="low")
    pad_l = filtfilt(b_lp, a_lp, pad_l)
    pad_r = filtfilt(b_lp, a_lp, pad_r)

    # Pulso sutil de tensao grave a cada 2.4s (batida abafada, sem terror/jumpscare)
    beat_phase = np.mod(t, 2.4)
    env = np.where(beat_phase < 0.04, beat_phase / 0.04, np.exp(-(beat_phase - 0.04) * 3.8))
    pulse = 0.28 * env * np.sin(2 * np.pi * (52.0 - 10.0 * np.minimum(beat_phase, 0.4)) * beat_phase)
    b_p, a_p = butter(3, 180.0 / (sr / 2.0), btype="low")
    pulse = filtfilt(b_p, a_p, pulse)

    # Textura minima de arquivo/sala (ruido rosa aproximado filtrado 200-1200 Hz)
    rng = np.random.default_rng(1966)
    white_l = rng.standard_normal(n)
    white_r = rng.standard_normal(n)
    # Pink-ish via passa-baixa acumulada / filtro simples 1/f
    b_pink = np.array([0.049922035, -0.095993537, 0.050612699, -0.004408786])
    a_pink = np.array([1.0, -2.494956002, 2.017265875, -0.522189400])
    pink_l = filtfilt(b_pink, a_pink, white_l)
    pink_r = filtfilt(b_pink, a_pink, white_r)
    b_bp, a_bp = butter(2, [200.0 / (sr / 2.0), 1200.0 / (sr / 2.0)], btype="band")
    tex_l = 0.045 * filtfilt(b_bp, a_bp, pink_l)
    tex_r = 0.045 * filtfilt(b_bp, a_bp, pink_r)

    sig_l = pad_l + pulse + tex_l
    sig_r = pad_r + pulse + tex_r

    # Fade-in rapido discreto (0.15s) e fade-out final (0.4s)
    fi = min(n, int(0.15 * sr))
    fo = min(n, int(0.40 * sr))
    if fi > 0:
        ramp_in = np.linspace(0.0, 1.0, fi)
        sig_l[:fi] *= ramp_in
        sig_r[:fi] *= ramp_in
    if fo > 0:
        ramp_out = np.linspace(1.0, 0.0, fo)
        sig_l[-fo:] *= ramp_out
        sig_r[-fo:] *= ramp_out

    stereo = np.stack([sig_l, sig_r], axis=1)
    peak = np.max(np.abs(stereo)) + 1e-12
    # Normaliza o bed em 0.75 de pico antes do controle de ganho na mixagem
    stereo = (stereo / peak) * 0.75
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


async def synth_all():
    meta = []
    for idx, (text, pause_after) in enumerate(SEGMENTS, start=1):
        part_mp3 = OUT_DIR / f"part_{idx:02d}.mp3"
        comm = edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH)
        await comm.save(str(part_mp3))
        raw_dur = probe_duration(part_mp3)

        # Tambem gera versao aparada nas pontas para medir duracao real de cada fala
        trim_wav = OUT_DIR / f"part_{idx:02d}_trim.wav"
        trim_af = (
            "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,"
            "silenceremove=start_periods=1:start_duration=0.01:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_duration=0.01:start_threshold=-45dB,areverse"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(part_mp3), "-af", trim_af, str(trim_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        trim_dur = probe_duration(trim_wav)
        meta.append(
            {
                "idx": idx,
                "text": text,
                "raw_dur": round(raw_dur, 3),
                "trimmed_dur": round(trim_dur, 3),
                "pause_after": pause_after,
                "file": str(part_mp3.relative_to(ROOT)),
            }
        )
    return meta


def main():
    meta = asyncio.run(synth_all())

    # Calcula timestamps exatos de cada segmento
    cursor = 0.0
    for m in meta:
        m["start"] = round(cursor, 3)
        m["end"] = round(cursor + m["trimmed_dur"], 3)
        cursor += m["trimmed_dur"] + m["pause_after"]

    # Monta filtro ffmpeg aplicando trim nas duas pontas de cada segmento antes da concatenacao
    inputs = []
    filter_parts = []
    concat_labels = []
    in_idx = 0
    for m in meta:
        inputs.extend(["-i", str(ROOT / m["file"])])
        lbl = f"[a{in_idx}]"
        filter_parts.append(
            f"[{in_idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,"
            "silenceremove=start_periods=1:start_duration=0.01:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_duration=0.01:start_threshold=-45dB,areverse"
            f"{lbl}"
        )
        concat_labels.append(lbl)
        in_idx += 1
        if m["pause_after"] > 0:
            sil_lbl = f"[s{in_idx}]"
            filter_parts.append(
                f"aevalsrc=0:channel_layout=mono:sample_rate=48000:d={m['pause_after']}{sil_lbl}"
            )
            concat_labels.append(sil_lbl)

    n_concat = len(concat_labels)
    fc = (
        ";".join(filter_parts)
        + ";"
        + "".join(concat_labels)
        + f"concat=n={n_concat}:v=0:a=1[raw];"
        + "[raw]highpass=f=75,"
        "equalizer=f=140:t=q:w=1.2:g=2.8,"
        "equalizer=f=6500:t=q:w=1.5:g=-1.8,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180,"
        "loudnorm=I=-16:TP=-1.5:LRA=8[out]"
    )

    out_vo = ROOT / "ep01-teste-voz-cena1.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            fc,
            "-map",
            "[out]",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(out_vo),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    vo_dur = probe_duration(out_vo)

    # Sintetiza trilha discreta de tensao (duracao = voz + 0.5s) e gera previa mixada
    bed_wav = OUT_DIR / "trilha_tensao_cena1.wav"
    bed_dur = vo_dur + 0.5
    synthesize_tension_bed(bed_wav, bed_dur, sr=48000)

    out_mix = ROOT / "ep01-teste-voz-cena1-com-trilha.mp3"
    fade_start = max(0.0, bed_dur - 0.4)
    mix_fc = (
        f"[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur={bed_dur:.3f}[vo];"
        f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=-23dB,afade=t=out:st={fade_start:.3f}:d=0.4[bed];"
        "[vo][bed]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
        "loudnorm=I=-15:TP=-1.5:LRA=8[mix]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(out_vo),
            "-i",
            str(bed_wav),
            "-filter_complex",
            mix_fc,
            "-map",
            "[mix]",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(out_mix),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    mix_dur = probe_duration(out_mix)

    meta_out = {
        "voice": VOICE,
        "rate": RATE,
        "pitch": PITCH,
        "vo_duration": round(vo_dur, 3),
        "mix_duration": round(mix_dur, 3),
        "segments": meta,
    }
    (OUT_DIR / "meta.json").write_text(json.dumps(meta_out, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"VO_LIMPA: {out_vo} | Duracao: {vo_dur:.2f}s")
    print(f"VO_TRILHA: {out_mix} | Duracao: {mix_dur:.2f}s")


if __name__ == "__main__":
    main()
