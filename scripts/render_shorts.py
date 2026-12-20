import json
import math
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_common as rc

ROOT = Path(__file__).resolve().parent.parent
W, H = 1080, 1920
FPS_GEN = 10


def draw_short_header(draw: ImageDraw.ImageDraw, title: str, seal: str, subtag: str = "CASOS NÃO ENCERRADOS") -> None:
    rc.draw_seal(draw, 58, 92, seal, active=True, scale=1.08)
    draw.text((W - 58, 118), subtag, font=rc.get_font("mono", 22), fill=rc.C_SEPIA_LT, anchor="rm")
    f_t = rc.get_font("cond", 86)
    lines = rc.wrap_text(draw, title.upper(), f_t, W - 116)
    y = 178
    for ln in lines:
        draw.text((62, y + 4), ln, font=f_t, fill=(0, 0, 0))
        draw.text((58, y), ln, font=f_t, fill=rc.C_YELLOW)
        y += 92
    draw.rectangle((58, y + 6, 420, y + 12), fill=rc.C_YELLOW)


def render_short_1(info: dict) -> None:
    t0 = time.time()
    dur = float(info["duration"])
    segs = info["segments"]
    total_frames = int(round(dur * FPS_GEN))

    bg_big = rc.make_dark_archive_bg(W + 100, H + 120, seed=1830, grid_step=90)
    masks_big = rc.load_cover(rc.ILLUS / "mascaras_duas.png", 960, 540, brightness=1.06, contrast=1.16)
    stamp_end = rc.make_stamp_image("AGUARDAR SINAL", color=rc.C_YELLOW, font_size=56)

    out_mp4 = ROOT / "ep01-short1-aguardar-sinal.mp4"
    (ROOT / "audit").mkdir(parents=True, exist_ok=True)
    ff_log_p = ROOT / "audit" / "ffmpeg_short1.log"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS_GEN),
        "-i", "pipe:0",
        "-i", "assets/crt_overlay_1080x1920.png",
        "-i", "audio/short1_master.m4a",
        "-filter_complex",
        "[0:v]rgbashift=rh=2:bh=-2,noise=alls=6:allf=t+u[v1];[v1][1:v]overlay=0:0,ass=audio/short1.ass,fps=30[vout]",
        "-map", "[vout]", "-map", "2:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    ff_log = open(ff_log_p, "wb")
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log)

    try:
        for fi in range(total_frames):
            t = fi / FPS_GEN
            p = t / max(0.1, dur)
            canvas = rc.crop_parallax(bg_big, W, H, p, pan_x=0.3, pan_y=0.5)

            # Frame t=0.0s: ja abre com bilhete + "O bilhete das 18:30" + selo FATO!
            note_lines = [
                ("18:30: INGERIR CÁPSULA.", max(0.45 if t < 0.25 else 0.0, (t - segs[0]["start"]) / max(0.4, segs[0]["dur"] * 0.9))),
                ("DEPOIS DO EFEITO,", (t - segs[1]["start"]) / max(0.3, segs[1]["dur"] * 0.45)),
                ("PROTEGER OS METAIS.", (t - (segs[1]["start"] + segs[1]["dur"] * 0.4)) / max(0.3, segs[1]["dur"] * 0.5)),
                ("AGUARDAR SINAL.", (t - segs[2]["start"]) / max(0.3, segs[2]["dur"] * 0.9)),
                ("MÁSCARA.", (t - segs[3]["start"]) / max(0.3, segs[3]["dur"] * 0.9)),
            ]
            note_lines = [(txt, rc.clamp01(pr)) for txt, pr in note_lines]
            note = rc.draw_note_card(960, 560, note_lines, title="TRANSCRIÇÃO ESTILIZADA • 1966", footer="NÃO É DOCUMENTO REAL", font_size=40)
            rc.paste_card_shadow(canvas, note, 60, 390, shadow_offset=14)

            # Mascaras entram embaixo a partir do segmento 4
            m_prog = rc.ease_out_cubic((t - (segs[4]["start"] - 0.1)) / 0.8) if t >= segs[4]["start"] - 0.1 else 0.0
            if m_prog > 0.02:
                mw = 960
                mh = int(mw * masks_big.height / masks_big.width)
                m_im = masks_big.resize((mw, mh), Image.LANCZOS)
                md = ImageDraw.Draw(m_im)
                md.rectangle((0, 0, mw - 1, mh - 1), outline=rc.C_SEPIA_MD, width=3)
                rc.paste_card_shadow(canvas, m_im, 60, int(985 + 60 * (1.0 - m_prog)), shadow_offset=14, alpha=m_prog)
            else:
                draw_tmp = ImageDraw.Draw(canvas)
                draw_tmp.text((W // 2, 1080), "NITERÓI • AGOSTO DE 1966", font=rc.get_font("monob", 30), fill=rc.C_SEPIA_LT, anchor="mm")
                draw_tmp.text((W // 2, 1130), "MORRO DO VINTÉM", font=rc.get_font("cond", 64), fill=rc.C_CREAM, anchor="mm")

            # Fecho do Short 1
            if t >= segs[-1]["start"]:
                st = stamp_end.rotate(-4.0, resample=Image.BICUBIC, expand=True)
                canvas.paste(st, ((W - st.width) // 2, 1270), st)
                d_end = ImageDraw.Draw(canvas)
                d_end.text((W // 2, 1465), "CASO COMPLETO NO CANAL", font=rc.get_font("monob", 28), fill=rc.C_CREAM, anchor="mm")

            draw = ImageDraw.Draw(canvas)
            draw_short_header(draw, "O bilhete das 18:30", "FATO")
            proc.stdin.write(canvas.tobytes())
    finally:
        if proc.stdin:
            proc.stdin.close()
    rc_code = proc.wait()
    ff_log.close()
    if rc_code != 0:
        print(ff_log_p.read_text(encoding="utf-8", errors="ignore")[-2000:])
        raise RuntimeError("FFmpeg Short 1 falhou")
    print(f"[SHORT 1] CONCLUIDO em {time.time()-t0:.1f}s -> {out_mp4}", flush=True)


def render_short_2(info: dict) -> None:
    t0 = time.time()
    dur = float(info["duration"])
    segs = info["segments"]
    total_frames = int(round(dur * FPS_GEN))

    bg_big = rc.make_dark_archive_bg(W + 100, H + 120, seed=1966, grid_step=90)
    laudo = rc.draw_laudo_card(900, 700, title="LAUDO IML • RESUMO ESTILIZADO")
    hg = Image.open(rc.ILLUS / "ampulheta_arquivo.png").convert("RGB").resize((420, 420), Image.LANCZOS)
    import numpy as np
    lum = np.asarray(hg, dtype=np.float32).max(axis=2)
    alpha = np.clip((lum - 16.0) / 34.0, 0.0, 1.0) * 255.0
    hg_rgba = hg.convert("RGBA")
    hg_rgba.putalpha(Image.fromarray(alpha.astype(np.uint8), mode="L"))

    stamp_indet = rc.make_stamp_image("CAUSA\nINDETERMINADA", color=rc.C_RED, font_size=62)
    stamp_lost = rc.make_stamp_image("EXAME PERDIDO", color=rc.C_RED, font_size=56)

    out_mp4 = ROOT / "ep01-short2-exame.mp4"
    (ROOT / "audit").mkdir(parents=True, exist_ok=True)
    ff_log_p = ROOT / "audit" / "ffmpeg_short2.log"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS_GEN),
        "-i", "pipe:0",
        "-i", "assets/crt_overlay_1080x1920.png",
        "-i", "audio/short2_master.m4a",
        "-filter_complex",
        "[0:v]rgbashift=rh=2:bh=-2,noise=alls=6:allf=t+u[v1];[v1][1:v]overlay=0:0,ass=audio/short2.ass,fps=30[vout]",
        "-map", "[vout]", "-map", "2:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    ff_log = open(ff_log_p, "wb")
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log)

    try:
        for fi in range(total_frames):
            t = fi / FPS_GEN
            p = t / max(0.1, dur)
            canvas = rc.crop_parallax(bg_big, W, H, p, pan_x=-0.3, pan_y=0.4)

            # Frame t=0.0s: ja abre no laudo estilizado + "Causa: indeterminada" + selo FATO!
            rc.paste_card_shadow(canvas, laudo, 90, 390, shadow_offset=14, angle=-1.0)
            st1 = stamp_indet.rotate(-9.0, resample=Image.BICUBIC, expand=True)
            canvas.paste(st1, (220, 650), st1)

            # Ampulheta e bilhete entram na metade
            hg_y = int(1125 + 12 * math.sin(t * 0.9))
            canvas.paste(hg_rgba, ((W - 420) // 2, hg_y), hg_rgba)

            if t >= segs[-2]["start"]:
                st2 = stamp_lost.rotate(3.0, resample=Image.BICUBIC, expand=True)
                canvas.paste(st2, ((W - st2.width) // 2, 1270), st2)

            if t >= segs[-1]["start"]:
                d_end = ImageDraw.Draw(canvas)
                d_end.text((W // 2, 1485), "CASO COMPLETO NO CANAL", font=rc.get_font("monob", 28), fill=rc.C_YELLOW, anchor="mm")

            draw = ImageDraw.Draw(canvas)
            draw_short_header(draw, "Causa: indeterminada", "FATO")
            proc.stdin.write(canvas.tobytes())
    finally:
        if proc.stdin:
            proc.stdin.close()
    rc_code = proc.wait()
    ff_log.close()
    if rc_code != 0:
        print(ff_log_p.read_text(encoding="utf-8", errors="ignore")[-2000:])
        raise RuntimeError("FFmpeg Short 2 falhou")
    print(f"[SHORT 2] CONCLUIDO em {time.time()-t0:.1f}s -> {out_mp4}", flush=True)


def main():
    timeline = json.loads((ROOT / "audio" / "timeline_ep01.json").read_text(encoding="utf-8"))
    render_short_1(timeline["short1"])
    render_short_2(timeline["short2"])


if __name__ == "__main__":
    main()
