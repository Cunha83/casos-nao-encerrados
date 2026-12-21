#!/usr/bin/env python3
"""Render Casos Não Encerrados EP02 (Priscila Belfort): long 16:9, thumbnail 1280x720, and 2 Shorts 9:16."""
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
AUDIO = ROOT / "audio"
WORK = ROOT / "work"

BADGE_COLORS = {
    "FATO": ((165, 28, 30, 240), (245, 238, 224, 255)),
    "HIPÓTESE": ((196, 128, 22, 240), (18, 16, 14, 255)),
    "RELATO": ((42, 82, 128, 240), (245, 245, 248, 255)),
    "LENDA": ((90, 56, 118, 240), (245, 240, 250, 255)),
}


def run_ff(cmd: list[str], desc: str) -> None:
    print(f"[ffmpeg] {desc}...")
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({desc}):\n{p.stderr[-1500:]}")


def probe_dur(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def find_asset(stem: str) -> Path:
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        p = ASSETS / f"{stem}{ext}"
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing asset {stem}.* in {ASSETS}")


def build_thumbnail() -> None:
    src = Image.open(find_asset("thumb_base")).convert("RGB")
    w, h = 1280, 720
    scale = max(w / src.width, h / src.height)
    nw, nh = int(round(src.width * scale)), int(round(src.height * scale))
    im = src.resize((nw, nh), Image.Resampling.LANCZOS)
    im = im.crop(((nw - w) // 2, (nh - h) // 2, (nw + w) // 2, (nh + h) // 2))
    im = ImageEnhance.Contrast(im).enhance(1.12).convert("RGBA")

    # Dark documentary vignette & bottom scrim
    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y in range(380, h):
        a = int(215 * ((y - 380) / (h - 380)))
        sd.line([(0, y), (w, y)], fill=(8, 10, 14, a))
    im = Image.alpha_composite(im, scrim)

    draw = ImageDraw.Draw(im)
    f_badge = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 34)
    draw.rectangle((42, 34, 212, 84), fill=(165, 28, 30, 240), outline=(245, 238, 224, 220), width=2)
    draw.text((88, 39), "FATO", font=f_badge, fill=(245, 238, 224, 255))

    f_title = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 92)
    line1 = "NUNCA VOLTOU"
    line2 = "DO ALMOÇO"
    for idx, txt in enumerate((line1, line2)):
        bb = draw.textbbox((0, 0), txt, font=f_title)
        tw = bb[2] - bb[0]
        tx = 52
        ty = 470 + idx * 102
        col = (248, 245, 238, 255) if idx == 0 else (245, 185, 58, 255)
        draw.text((tx + 5, ty + 6), txt, font=f_title, fill=(0, 0, 0, 235), stroke_width=6, stroke_fill=(0, 0, 0, 235))
        draw.text((tx, ty), txt, font=f_title, fill=col, stroke_width=4, stroke_fill=(12, 12, 14, 255))

    out = ROOT / "thumbnail_1280x720.png"
    im.convert("RGB").save(out, quality=95)
    print(f"Saved {out.name} (1280x720)")


def make_badge_overlay(w: int, h: int, badge: str, footer_text: str | None, out_png: Path, vertical: bool = False) -> None:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    bg_col, fg_col = BADGE_COLORS.get(badge, BADGE_COLORS["FATO"])
    f_b = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 40 if not vertical else 48)
    bx, by = (64, 52) if not vertical else (56, 76)
    bb = draw.textbbox((0, 0), badge, font=f_b)
    bw = (bb[2] - bb[0]) + 46
    bh = (bb[3] - bb[1]) + 24
    draw.rectangle((bx, by, bx + bw, by + bh), fill=bg_col, outline=(245, 240, 228, 210), width=3)
    draw.text((bx + 23, by + 6), badge, font=f_b, fill=fg_col)

    # Small channel watermark top-right
    f_ch = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 24 if not vertical else 28)
    ch_txt = "CASOS NÃO ENCERRADOS"
    cbb = draw.textbbox((0, 0), ch_txt, font=f_ch)
    draw.text((w - (cbb[2] - cbb[0]) - (60 if not vertical else 50), by + 12), ch_txt, font=f_ch, fill=(235, 232, 225, 185))

    if footer_text:
        f_ft = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 44 if not vertical else 52)
        fbb = draw.textbbox((0, 0), footer_text, font=f_ft)
        tw = fbb[2] - fbb[0]
        th = fbb[3] - fbb[1]
        fx = (w - tw) // 2
        fy = h - th - (90 if not vertical else 240)
        draw.rectangle((fx - 36, fy - 18, fx + tw + 36, fy + th + 24), fill=(12, 14, 18, 225), outline=(218, 172, 68, 235), width=4)
        draw.text((fx, fy - 4), footer_text, font=f_ft, fill=(248, 244, 234, 255))

    im.save(out_png)


def make_chapter_card(idx_num: int, title: str, badge: str, out_png: Path) -> None:
    w, h = 1920, 1080
    im = Image.new("RGB", (w, h), (12, 14, 18))
    draw = ImageDraw.Draw(im)
    # Subtle dark horizontal accent lines
    draw.line([(160, 420), (w - 160, 420)], fill=(165, 28, 30), width=4)
    draw.line([(160, 680), (w - 160, 680)], fill=(90, 96, 108), width=2)

    bg_col, fg_col = BADGE_COLORS.get(badge, BADGE_COLORS["FATO"])
    f_b = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 36)
    f_num = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 32)
    f_t = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 78)

    chap_lbl = f"CAPÍTULO {idx_num:02d}"
    nbb = draw.textbbox((0, 0), chap_lbl, font=f_num)
    draw.text(((w - (nbb[2] - nbb[0])) // 2, 355), chap_lbl, font=f_num, fill=(205, 198, 185))

    t_up = title.upper()
    tbb = draw.textbbox((0, 0), t_up, font=f_t)
    draw.text(((w - (tbb[2] - tbb[0])) // 2, 488), t_up, font=f_t, fill=(246, 242, 234))

    bbb = draw.textbbox((0, 0), badge, font=f_b)
    bw = (bbb[2] - bbb[0]) + 46
    draw.rectangle(((w - bw) // 2, 725, (w + bw) // 2, 782), fill=bg_col, outline=(245, 240, 228, 220), width=2)
    draw.text(((w - (bbb[2] - bbb[0])) // 2, 731), badge, font=f_b, fill=fg_col)
    im.save(out_png)


def make_vertical_hook_overlay(w: int, h: int, badge: str, hook_text: str, out_png: Path) -> None:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    bg_col, fg_col = BADGE_COLORS.get(badge, BADGE_COLORS["FATO"])
    f_b = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 46)
    draw.rectangle((56, 76, 250, 146), fill=bg_col, outline=(245, 240, 228, 220), width=3)
    draw.text((100, 84), badge, font=f_b, fill=fg_col)

    f_hk = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 88)
    words = hook_text.split()
    lines = []
    cur = []
    for word in words:
        trial = " ".join(cur + [word])
        if draw.textbbox((0, 0), trial, font=f_hk)[2] > 940 and cur:
            lines.append(" ".join(cur))
            cur = [word]
        else:
            cur.append(word)
    if cur:
        lines.append(" ".join(cur))

    y0 = 190
    draw.rectangle((46, y0 - 16, w - 46, y0 + len(lines) * 98 + 20), fill=(12, 14, 18, 228), outline=(245, 185, 58, 240), width=5)
    for li, ln in enumerate(lines):
        bb = draw.textbbox((0, 0), ln, font=f_hk)
        draw.text(((w - (bb[2] - bb[0])) // 2, y0 + li * 96), ln, font=f_hk, fill=(248, 244, 232, 255))
    im.save(out_png)


def render_still_clip(img_path: Path, overlay_png: Path | None, out_mp4: Path, dur: float, w: int, h: int, motion: str = "zoom_in", cta_png: Path | None = None, cta_start: float = 0.0) -> None:
    fps = 30
    total_f = max(1, int(round(dur * fps)))
    up_w, up_h = w * 2, h * 2
    if motion == "zoom_in":
        zp = f"zoompan=z='1+0.07*(on/{total_f})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_f}:s={w}x{h}:fps={fps}"
    elif motion == "zoom_out":
        zp = f"zoompan=z='1.07-0.07*(on/{total_f})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_f}:s={w}x{h}:fps={fps}"
    elif motion == "pan_right":
        zp = f"zoompan=z='1.06':x='(iw-iw/zoom)*(on/{total_f})':y='ih/2-(ih/zoom/2)':d={total_f}:s={w}x{h}:fps={fps}"
    else:
        zp = f"zoompan=z='1.06':x='(iw-iw/zoom)*(1-on/{total_f})':y='ih/2-(ih/zoom/2)':d={total_f}:s={w}x{h}:fps={fps}"

    inputs = ["-loop", "1", "-i", str(img_path)]
    f_parts = [f"[0:v]scale={up_w}:{up_h}:force_original_aspect_ratio=increase,crop={up_w}:{up_h},{zp},vignette=PI/5[v0]"]
    last = "[v0]"
    idx = 1
    if overlay_png is not None:
        inputs.extend(["-i", str(overlay_png)])
        f_parts.append(f"{last}[{idx}:v]overlay=0:0[v{idx}]")
        last = f"[v{idx}]"
        idx += 1
    if cta_png is not None:
        inputs.extend(["-i", str(cta_png)])
        f_parts.append(f"{last}[{idx}:v]overlay=0:0:enable='gte(t,{cta_start:.2f})'[v{idx}]")
        last = f"[v{idx}]"
        idx += 1
    f_parts.append(f"{last}format=yuv420p[vout]")

    run_ff(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(f_parts),
            "-map", "[vout]", "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        f"clip {out_mp4.name} ({dur:.2f}s)",
    )


def concat_xfade(clips: list[tuple[Path, float]], out_mp4: Path, fade: float = 0.6) -> float:
    inputs = []
    for p, _ in clips:
        inputs.extend(["-i", str(p)])
    flines = []
    prev = "[0:v]"
    offset = clips[0][1] - fade
    for i in range(1, len(clips)):
        out_l = "[vout]" if i == len(clips) - 1 else f"[vx{i}]"
        flines.append(f"{prev}[{i}:v]xfade=transition=fade:duration={fade:.3f}:offset={offset:.3f}{out_l}")
        prev = out_l
        offset += clips[i][1] - fade
    run_ff(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(flines),
            "-map", "[vout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        f"xfade {out_mp4.name}",
    )
    return offset + fade


def mux_audio(vid_in: Path, vo_events: list[tuple[Path, float]], amb_wav: Path, total_dur: float, out_mp4: Path, lufs: float = -16.0) -> None:
    inputs = ["-i", str(vid_in), "-stream_loop", "-1", "-i", str(amb_wav)]
    fparts = []
    labels = []
    for i, (vp, st) in enumerate(vo_events):
        inputs.extend(["-i", str(vp)])
        ms = int(round(st * 1000))
        fparts.append(f"[{i+2}:a]aresample=48000,adelay={ms}|{ms}[vo{i}]")
        labels.append(f"[vo{i}]")
    fparts.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:normalize=0[vomix]")
    fade_out_st = max(0.0, total_dur - 3.0)
    fparts.append(f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},volume=0.08,afade=t=in:st=0:d=1.5,afade=t=out:st={fade_out_st:.3f}:d=3.0[amb]")
    fparts.append(f"[vomix][amb]amix=inputs=2:duration=longest:normalize=0,loudnorm=I={lufs}:TP=-1.5:LRA=11[aout]")
    run_ff(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(fparts),
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total_dur:.3f}", "-movflags", "+faststart",
            str(out_mp4),
        ],
        f"mux {out_mp4.name}",
    )


def build_long(script: dict, manifest: dict) -> None:
    amb_wav = AUDIO / manifest["ambient_file"]
    fade = 0.6
    motions = ["zoom_in", "pan_right", "zoom_out", "pan_left"]
    clips: list[tuple[Path, float]] = []
    vo_events: list[tuple[Path, float]] = []
    cursor = 0.0

    for idx, (sc, am) in enumerate(zip(script["scenes"], manifest["scenes"])):
        sid = sc["id"]
        # Chapter card before scenes 2..9 (3.2s respectful breathing transition)
        if idx > 0:
            chap_png = WORK / f"chap_{sid}.png"
            make_chapter_card(idx + 1, sc["name"], sc["badge"], chap_png)
            chap_mp4 = WORK / f"chap_{sid}.mp4"
            chap_dur = 3.2 + fade
            render_still_clip(chap_png, None, chap_mp4, chap_dur, 1920, 1080, motion="zoom_in")
            clips.append((chap_mp4, chap_dur))
            cursor += 3.2

        vo_path = AUDIO / am["file"]
        vo_dur = am["vo_duration"]
        # Frame 0 starts straight on Scene 1 (no black intro)
        vo_start = 0.25 if idx == 0 else cursor + 0.35
        vo_events.append((vo_path, vo_start))

        hold_after = 1.6 if idx < len(script["scenes"]) - 1 else 4.0
        sc_vis_len = (0.25 if idx == 0 else 0.35) + vo_dur + hold_after
        clip_dur = sc_vis_len + fade

        footer = "O Alerta Pri deveria existir há quanto tempo?" if sid == "c09" else None
        ov_png = WORK / f"ov_{sid}.png"
        make_badge_overlay(1920, 1080, sc["badge"], footer, ov_png, vertical=False)

        cta_png = None
        cta_start = 0.0
        if sc.get("cta_visual"):
            cta_png = WORK / f"cta_{sid}.png"
            make_badge_overlay(1920, 1080, sc["badge"], "CASOS NÃO ENCERRADOS — INSCREVA-SE", cta_png, vertical=False)
            cta_start = max(1.0, sc_vis_len - 4.0)

        sc_mp4 = WORK / f"long_{sid}.mp4"
        render_still_clip(find_asset(sid), ov_png, sc_mp4, clip_dur, 1920, 1080, motion=motions[idx % len(motions)], cta_png=cta_png, cta_start=cta_start)
        clips.append((sc_mp4, clip_dur))
        cursor += sc_vis_len

    vid_only = WORK / "long_vid.mp4"
    actual_dur = concat_xfade(clips, vid_only, fade=fade)
    out_mp4 = ROOT / "casos-ep02-priscila-belfort_16x9.mp4"
    mux_audio(vid_only, vo_events, amb_wav, actual_dur, out_mp4, lufs=-16.0)
    print(f"OK LONG: {out_mp4.name} ({probe_dur(out_mp4):.2f}s)")


def build_shorts(manifest: dict) -> None:
    amb_wav = AUDIO / manifest["ambient_file"]
    sc_durs = {x["id"]: x["vo_duration"] for x in manifest["scenes"]}
    fade = 0.5

    # Short 1: c01 + c03 + closing question ("13h, Centro do Rio")
    c01_d = sc_durs["c01"]
    c03_d = sc_durs["c03"]
    close_d = manifest["shorts"]["short1_closing"]["duration"]
    s1_ov1 = WORK / "s1_ov1.png"
    make_vertical_hook_overlay(1080, 1920, "FATO", "ELA SAIU PARA ALMOÇAR", s1_ov1)
    s1_ov2 = WORK / "s1_ov2.png"
    make_badge_overlay(1080, 1920, "FATO", "COMO ALGUÉM SOME ASSIM?", s1_ov2, vertical=True)

    s1_c1_dur = c01_d + 0.35 + fade
    s1_c2_dur = c03_d + close_d + 1.4 + fade
    s1_c1 = WORK / "s1_c1.mp4"
    s1_c2 = WORK / "s1_c2.mp4"
    render_still_clip(find_asset("c01"), s1_ov1, s1_c1, s1_c1_dur, 1080, 1920, motion="zoom_in")
    render_still_clip(find_asset("c03"), s1_ov2, s1_c2, s1_c2_dur, 1080, 1920, motion="pan_right")
    s1_vid = WORK / "s1_vid.mp4"
    s1_total = concat_xfade([(s1_c1, s1_c1_dur), (s1_c2, s1_c2_dur)], s1_vid, fade=fade)
    s1_out = ROOT / "short1-13h-centro-do-rio.mp4"
    mux_audio(
        s1_vid,
        [
            (AUDIO / "c01.wav", 0.15),
            (AUDIO / "c03.wav", c01_d + 0.50),
            (AUDIO / "short1_closing.wav", c01_d + c03_d + 0.85),
        ],
        amb_wav,
        s1_total,
        s1_out,
        lufs=-14.0,
    )
    print(f"OK SHORT 1: {s1_out.name} ({probe_dur(s1_out):.2f}s)")

    # Short 2: c08 ("O nome dela virou alerta")
    c08_d = sc_durs["c08"]
    s2_ov = WORK / "s2_ov.png"
    make_vertical_hook_overlay(1080, 1920, "FATO", "ALERTA PRI", s2_ov)
    s2_total = c08_d + 1.5
    s2_vid = WORK / "s2_vid.mp4"
    render_still_clip(find_asset("c08"), s2_ov, s2_vid, s2_total, 1080, 1920, motion="zoom_in")
    s2_out = ROOT / "short2-alerta-pri.mp4"
    mux_audio(s2_vid, [(AUDIO / "c08.wav", 0.20)], amb_wav, s2_total, s2_out, lufs=-14.0)
    print(f"OK SHORT 2: {s2_out.name} ({probe_dur(s2_out):.2f}s)")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    script = json.loads((ROOT / "script_ep02.json").read_text(encoding="utf-8"))
    manifest = json.loads((AUDIO / "audio_manifest.json").read_text(encoding="utf-8"))
    build_thumbnail()
    build_long(script, manifest)
    build_shorts(manifest)


if __name__ == "__main__":
    main()
