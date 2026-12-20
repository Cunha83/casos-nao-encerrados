import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "audit"
AUDIT.mkdir(parents=True, exist_ok=True)


def probe(path: Path) -> dict:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of", "json", str(path)
        ],
        text=True,
    )
    return json.loads(out)


def extract_frame(video: Path, t: float, out_w: int, out_h: int) -> Image.Image:
    tmp = AUDIT / "_tmp_frame.png"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{t:.3f}", "-i", str(video),
            "-frames:v", "1", str(tmp)
        ],
        check=True,
    )
    im = Image.open(tmp).convert("RGB")
    im.thumbnail((out_w, out_h), Image.LANCZOS)
    canvas = Image.new("RGB", (out_w, out_h), (16, 14, 12))
    canvas.paste(im, ((out_w - im.width) // 2, (out_h - im.height) // 2))
    return canvas


def main():
    print("=== VERIFICACAO TECNICA DOS ENTREGAVEIS ===")
    long_p = ROOT / "ep01-mascaras-de-chumbo-longo.mp4"
    thumb_p = ROOT / "ep01-thumbnail.png"
    s1_p = ROOT / "ep01-short1-aguardar-sinal.mp4"
    s2_p = ROOT / "ep01-short2-exame.mp4"

    for p, exp_res, min_d, max_d in [
        (long_p, (1920, 1080), 540.0, 660.0),
        (s1_p, (1080, 1920), 30.0, 50.0),
        (s2_p, (1080, 1920), 30.0, 50.0),
    ]:
        assert p.exists(), f"FALTANDO: {p}"
        info = probe(p)
        vs = [s for s in info["streams"] if s["codec_type"] == "video"][0]
        aus = [s for s in info["streams"] if s["codec_type"] == "audio"][0]
        dur = float(info["format"]["duration"])
        sz_mb = int(info["format"]["size"]) / (1024 * 1024)
        res = (int(vs["width"]), int(vs["height"]))
        print(f"OK {p.name}: {res[0]}x{res[1]} | fps={vs['r_frame_rate']} | v={vs['codec_name']} a={aus['codec_name']} | dur={dur:.2f}s ({dur/60:.2f} min) | {sz_mb:.1f} MB")
        assert res == exp_res, f"Resolucao inesperada em {p.name}: {res} != {exp_res}"
        assert min_d <= dur <= max_d, f"Duracao fora do alvo em {p.name}: {dur:.2f}s (esperado {min_d}-{max_d}s)"

    assert thumb_p.exists(), f"FALTANDO: {thumb_p}"
    tim = Image.open(thumb_p)
    print(f"OK {thumb_p.name}: {tim.size[0]}x{tim.size[1]} | {thumb_p.stat().st_size/1024:.1f} KB")
    assert tim.size == (1280, 720), f"Thumbnail tamanho errado: {tim.size}"

    # Verifica nomes corretos nas legendas .ass
    long_ass = (ROOT / "audio" / "longo.ass").read_text(encoding="utf-8")
    assert "MIGUEL JOSÉ VIANA" in long_ass, "Nome MIGUEL JOSÉ VIANA ausente em longo.ass!"
    assert "MANOEL PEREIRA DA CRUZ" in long_ass, "Nome MANOEL PEREIRA DA CRUZ ausente em longo.ass!"
    print("OK legendas longo.ass: nomes verificados (MIGUEL JOSÉ VIANA / MANOEL PEREIRA DA CRUZ)")

    # Folha de contato QA (16 quadros em grade 4x4)
    tl = json.loads((ROOT / "audio" / "timeline_ep01.json").read_text(encoding="utf-8"))
    scenes = tl["longo"]["scenes"]
    samples = [("LONGO t=0.0s", long_p, 0.0)]
    for sc in scenes:
        mid_t = sc["start"] + (sc["speech_end"] - sc["start"]) * 0.62
        samples.append((f"CENA {sc['id']} ({sc['hero']})", long_p, mid_t))
    # Reforco like/inscricao fim Cena 5
    samples.append(("CENA 5 CTA LIKE/INSCR", long_p, scenes[4]["speech_end"] - 3.0))
    # Shorts
    samples.append(("SHORT 1 t=0.0s", s1_p, 0.0))
    samples.append(("SHORT 1 meio", s1_p, tl["short1"]["duration"] * 0.58))
    samples.append(("SHORT 2 t=0.0s", s2_p, 0.0))
    samples.append(("SHORT 2 meio", s2_p, tl["short2"]["duration"] * 0.58))
    samples.append(("SHORT 2 fim", s2_p, tl["short2"]["duration"] - 2.0))

    cols, rows = 4, 4
    tw, th, pad = 420, 260, 32
    sheet = Image.new("RGB", (cols * tw, rows * (th + pad)), (14, 12, 10))
    d = ImageDraw.Draw(sheet)
    try:
        fnt = ImageFont.truetype(r"C:\Windows\Fonts\consolab.ttf", 17)
    except Exception:
        fnt = ImageFont.load_default()

    for i, (lbl, vp, ts) in enumerate(samples[:16]):
        r, c = divmod(i, cols)
        x, y = c * tw, r * (th + pad)
        fr = extract_frame(vp, ts, tw - 8, th - 6)
        sheet.paste(fr, (x + 4, y + pad))
        d.text((x + 8, y + 6), f"{i+1:02d} {lbl} @ {ts:.1f}s", font=fnt, fill=(242, 193, 46))

    tmp = AUDIT / "_tmp_frame.png"
    if tmp.exists():
        tmp.unlink()
    out_sheet = AUDIT / "qa_contact_sheet.png"
    sheet.save(out_sheet, quality=92)
    print(f"OK FOLHA DE CONTATO: {out_sheet}")


if __name__ == "__main__":
    main()
