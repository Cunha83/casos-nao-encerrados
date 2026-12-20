from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ILLUS = ROOT / "assets" / "illustrations"

# Paleta Editorial Archival CRT — Casos Nao Encerrados (preto, sepia, amarelo)
C_BG       = (11, 10, 8)       # #0B0A08
C_PAPER    = (21, 18, 14)      # #15120E
C_PAPER_LT = (34, 28, 21)      # #221C15
C_SEPIA_LT = (217, 197, 160)   # #D9C5A0
C_SEPIA_MD = (140, 114, 80)    # #8C7250
C_SEPIA_DK = (76, 61, 43)      # #4C3D2B
C_YELLOW   = (242, 193, 46)    # #F2C12E
C_RED      = (184, 59, 42)     # #B83B2A
C_CREAM    = (244, 239, 226)   # #F4EFE2
C_MUTED    = (166, 150, 124)

_FONT_CACHE = {}

FONT_PATHS = {
    "cond":   [r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
    "serifb": [r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
    "serif":  [r"C:\Windows\Fonts\georgia.ttf", r"C:\Windows\Fonts\arial.ttf"],
    "serifi": [r"C:\Windows\Fonts\georgiai.ttf", r"C:\Windows\Fonts\georgia.ttf"],
    "monob":  [r"C:\Windows\Fonts\courbd.ttf", r"C:\Windows\Fonts\consolab.ttf"],
    "mono":   [r"C:\Windows\Fonts\cour.ttf", r"C:\Windows\Fonts\consola.ttf"],
    "sansb":  [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
    "sans":   [r"C:\Windows\Fonts\arial.ttf"],
}


def get_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key not in _FONT_CACHE:
        for p in FONT_PATHS.get(kind, FONT_PATHS["sans"]):
            if Path(p).exists():
                _FONT_CACHE[key] = ImageFont.truetype(p, size)
                break
        else:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def make_dark_archive_bg(w: int, h: int, seed: int = 1966, grid_step: int = 96) -> Image.Image:
    """Gera fundo escuro editorial texturizado com grade fina sepia e grao sutil."""
    rng = np.random.default_rng(seed)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = C_BG[0]
    base[:, :, 1] = C_BG[1]
    base[:, :, 2] = C_BG[2]

    # Gradiente radial suave sepia no centro
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.62)
    ny = (yy - h * 0.48) / (h * 0.62)
    glow = np.clip(1.0 - (nx * nx + ny * ny), 0.0, 1.0) ** 1.6
    base[:, :, 0] += glow * 16.0
    base[:, :, 1] += glow * 12.0
    base[:, :, 2] += glow * 7.0

    # Mancha larga de papel envelhecido
    low = rng.normal(0.0, 1.0, (max(4, h // 48), max(4, w // 48))).astype(np.float32)
    low_im = Image.fromarray(np.clip((low * 28 + 128), 0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    low_arr = (np.asarray(low_im, dtype=np.float32) - 128.0) / 28.0
    base[:, :, 0] += low_arr * 3.8
    base[:, :, 1] += low_arr * 3.0
    base[:, :, 2] += low_arr * 2.0

    # Grao fino
    grain = rng.normal(0.0, 2.8, (h, w, 1)).astype(np.float32)
    base += grain

    # Grade fina editorial sepia
    grid_col = np.array([11, 9, 6], dtype=np.float32)
    base[::grid_step, :, :] += grid_col
    base[:, ::grid_step, :] += grid_col

    arr = np.clip(base, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def make_stylized_newspaper(w: int, h: int, masthead: str, date_line: str, headline: str, sublines: list[str], seed: int = 42, dark_mode: bool = False) -> Image.Image:
    """Gera recorte de jornal de epoca estilizado (nunca documento real)."""
    rng = np.random.default_rng(seed)
    if dark_mode:
        bg_rgb = (44, 36, 26)
        ink = (224, 206, 172)
        mid = (162, 138, 102)
        acc = C_YELLOW
        bar = (92, 74, 52)
    else:
        bg_rgb = (204, 185, 148)
        ink = (30, 25, 19)
        mid = (78, 64, 46)
        acc = C_RED
        bar = (146, 126, 94)

    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:, :] = bg_rgb
    low = rng.normal(0, 1.0, (max(4, h // 24), max(4, w // 24))).astype(np.float32)
    low_im = Image.fromarray(np.clip(low * 24 + 128, 0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    low_arr = (np.asarray(low_im, dtype=np.float32) - 128.0) / 24.0
    arr += low_arr[:, :, None] * 8.0
    arr += rng.normal(0, 4.2, (h, w, 1)).astype(np.float32)

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    d = ImageDraw.Draw(img)
    pad = max(18, int(w * 0.055))

    d.line((pad, pad, w - pad, pad), fill=ink, width=4)
    d.line((pad, pad + 8, w - pad, pad + 8), fill=mid, width=1)
    f_mast = get_font("serifb", max(20, int(w * 0.064)))
    d.text((w // 2, pad + int(w * 0.058)), masthead, font=f_mast, fill=ink, anchor="mm")
    y_line = pad + int(w * 0.105)
    d.line((pad, y_line, w - pad, y_line), fill=ink, width=2)
    f_date = get_font("monob", max(12, int(w * 0.025)))
    d.text((pad, y_line + 10), date_line, font=f_date, fill=mid)
    d.text((w - pad, y_line + 10), "ARQUIVO ESTILIZADO", font=f_date, fill=mid, anchor="ra")
    y_h = y_line + int(w * 0.052)
    d.line((pad, y_h, w - pad, y_h), fill=bar, width=1)

    f_head = get_font("cond", max(24, int(w * 0.072)))
    y_cur = y_h + int(w * 0.04)
    for ln in wrap_text(d, headline, f_head, w - 2 * pad):
        d.text((w // 2, y_cur), ln, font=f_head, fill=acc, anchor="ma")
        y_cur += int(w * 0.082)

    d.line((pad, y_cur + 8, w - pad, y_cur + 8), fill=mid, width=2)
    y_cur += 26

    # Colunas com linhas reais de subtitulo + colunas editoriais estilizadas
    f_body = get_font("serif", max(13, int(w * 0.028)))
    col_gap = 24
    col_w = (w - 2 * pad - col_gap) // 2
    d.line((pad + col_w + col_gap // 2, y_cur, pad + col_w + col_gap // 2, h - pad), fill=bar, width=1)
    left_y = y_cur
    for s_line in sublines:
        for wl in wrap_text(d, s_line, f_body, col_w - 6):
            if left_y > h - pad - 24:
                break
            d.text((pad, left_y), wl, font=f_body, fill=ink)
            left_y += int(w * 0.040)
        left_y += 10

    # Coluna direita: blocos de texto editorial abstratos (linhas de impressao)
    rx = pad + col_w + col_gap
    ry = y_cur + 4
    while ry < h - pad - 14:
        lw = int(col_w * rng.uniform(0.72, 0.98))
        d.rectangle((rx, ry, rx + lw, ry + max(4, int(w * 0.011))), fill=mid if rng.random() > 0.12 else bar)
        ry += int(w * 0.028)

    d.rectangle((0, 0, w - 1, h - 1), outline=bar, width=2)
    return img


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def load_cover(path: Path, target_w: int, target_h: int, brightness: float = 1.0, contrast: float = 1.05, sepia_tint: float = 0.0) -> Image.Image:
    im = Image.open(path).convert("RGB")
    scale = max(target_w / im.width, target_h / im.height)
    nw, nh = int(round(im.width * scale)), int(round(im.height * scale))
    im = im.resize((nw, nh), Image.LANCZOS)
    if brightness != 1.0:
        im = ImageEnhance.Brightness(im).enhance(brightness)
    if contrast != 1.0:
        im = ImageEnhance.Contrast(im).enhance(contrast)
    if sepia_tint > 0:
        arr = np.asarray(im, dtype=np.float32)
        gray = arr[:, :, 0] * 0.30 + arr[:, :, 1] * 0.59 + arr[:, :, 2] * 0.11
        sep = np.stack([gray * 1.08, gray * 0.90, gray * 0.66], axis=2)
        arr = arr * (1.0 - sepia_tint) + sep * sepia_tint
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    return im


def crop_parallax(big_im: Image.Image, out_w: int, out_h: int, progress: float, mode: str = "zoom_in", pan_x: float = 0.0, pan_y: float = 0.0) -> Image.Image:
    """Aplica parallax lento suave sem jamais mostrar bordas vazias."""
    bw, bh = big_im.size
    max_dx = max(0, bw - out_w)
    max_dy = max(0, bh - out_h)
    p = clamp01(progress)
    if mode == "pan_right":
        x0 = int(max_dx * (0.1 + 0.8 * p))
        y0 = int(max_dy * 0.5)
    elif mode == "pan_left":
        x0 = int(max_dx * (0.9 - 0.8 * p))
        y0 = int(max_dy * 0.5)
    else:
        # Zoom sutil + drift
        x0 = int(max_dx * (0.5 + pan_x * (p - 0.5)))
        y0 = int(max_dy * (0.5 + pan_y * (p - 0.5)))
    x0 = max(0, min(max_dx, x0))
    y0 = max(0, min(max_dy, y0))
    return big_im.crop((x0, y0, x0 + out_w, y0 + out_h))


def paste_card_shadow(canvas: Image.Image, card: Image.Image, x: int, y: int, shadow_offset: int = 12, alpha: float = 1.0, angle: float = 0.0) -> None:
    if alpha <= 0.01:
        return
    im = card.convert("RGBA")
    if abs(angle) > 0.05:
        im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        a = im.split()[3].point(lambda v: int(v * alpha))
        im.putalpha(a)
    # Sombra projetada suave
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh_a = im.split()[3].point(lambda v: int(v * 0.62 * alpha))
    sh.putalpha(sh_a)
    sh = sh.filter(ImageFilter.BoxBlur(6))
    canvas.paste(sh, (x + shadow_offset, y + shadow_offset), sh)
    canvas.paste(im, (x, y), im)


def draw_seal(draw: ImageDraw.ImageDraw, x: int, y: int, label: str, active: bool = True, scale: float = 1.0) -> int:
    """Desenha selo editorial FATO / HIPOTESE / RELATO / LENDA e retorna largura usada."""
    f = get_font("cond", int(round(30 * scale)))
    up = label.upper()
    tw = int(draw.textlength(up, font=f))
    pad_x = int(round(20 * scale))
    pad_y = int(round(9 * scale))
    bw = tw + 2 * pad_x
    bh = int(round(34 * scale)) + 2 * pad_y

    if up == "FATO":
        fill = C_YELLOW if active else (46, 40, 26)
        border = C_YELLOW
        tcol = (14, 12, 8) if active else C_SEPIA_MD
    elif up == "HIPÓTESE":
        fill = (62, 46, 22) if active else (34, 28, 20)
        border = C_YELLOW if active else C_SEPIA_DK
        tcol = C_YELLOW if active else C_SEPIA_MD
    elif up == "RELATO":
        fill = (102, 74, 42) if active else (36, 28, 20)
        border = C_SEPIA_LT if active else C_SEPIA_DK
        tcol = C_CREAM if active else C_SEPIA_MD
    else:  # LENDA
        fill = C_RED if active else (46, 24, 20)
        border = (232, 108, 88) if active else (102, 44, 34)
        tcol = C_CREAM if active else C_SEPIA_MD

    draw.rectangle((x, y, x + bw, y + bh), fill=fill, outline=border, width=3)
    draw.text((x + bw // 2, y + bh // 2), up, font=f, fill=tcol, anchor="mm")
    return bw


def draw_seals_row(draw: ImageDraw.ImageDraw, x: int, y: int, seals: list[str], active_set: set[str] | None = None, scale: float = 1.0) -> None:
    cx = x
    for s in seals:
        is_act = True if active_set is None else (s in active_set)
        w = draw_seal(draw, cx, y, s, active=is_act, scale=scale)
        cx += w + int(14 * scale)


def make_stamp_image(text: str, color: tuple = C_RED, font_size: int = 58, pad_x: int = 34, pad_y: int = 16) -> Image.Image:
    """Cria carimbo retangular com borda dupla desgastada."""
    f = get_font("cond", font_size)
    tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    lines = text.upper().split("\n")
    max_w = max(int(td.textlength(ln, font=f)) for ln in lines)
    line_h = int(font_size * 1.12)
    bw = max_w + 2 * pad_x
    bh = len(lines) * line_h + 2 * pad_y

    img = Image.new("RGBA", (bw + 12, bh + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col_a = (*color, 238)
    d.rectangle((6, 6, bw + 6, bh + 6), fill=(18, 12, 10, 185), outline=col_a, width=7)
    d.rectangle((14, 14, bw - 2, bh - 2), outline=col_a, width=2)
    cy = 6 + pad_y + line_h // 2
    for ln in lines:
        d.text(((bw + 12) // 2, cy), ln, font=f, fill=col_a, anchor="mm")
        cy += line_h
    return img


def make_rj_map(w: int = 1040, h: int = 620) -> tuple[Image.Image, tuple[int, int], tuple[int, int]]:
    """Cria mapa editorial estilizado do estado do RJ com posicoes de Campos e Niteroi."""
    img = Image.new("RGB", (w, h), (16, 14, 11))
    d = ImageDraw.Draw(img)

    # Grade cartografica sepia fina
    for gx in range(0, w, 65):
        d.line((gx, 0, gx, h), fill=(36, 30, 22), width=1)
    for gy in range(0, h, 65):
        d.line((0, gy, w, gy), fill=(36, 30, 22), width=1)

    # Oceano Atlantico (sudeste mais escuro)
    d.rectangle((0, int(h * 0.56), w, h), fill=(11, 13, 15))
    # Silhueta estilizada do territorio fluminense
    poly = [
        (int(w * 0.03), int(h * 0.72)),
        (int(w * 0.14), int(h * 0.58)),
        (int(w * 0.25), int(h * 0.48)),
        (int(w * 0.34), int(h * 0.40)),
        (int(w * 0.46), int(h * 0.28)),
        (int(w * 0.62), int(h * 0.19)),
        (int(w * 0.78), int(h * 0.14)),
        (int(w * 0.94), int(h * 0.21)),
        (int(w * 0.97), int(h * 0.38)),
        (int(w * 0.88), int(h * 0.49)),
        (int(w * 0.78), int(h * 0.55)),
        (int(w * 0.68), int(h * 0.62)),
        (int(w * 0.55), int(h * 0.65)),
        (int(w * 0.42), int(h * 0.66)),
        (int(w * 0.32), int(h * 0.63)),
        (int(w * 0.22), int(h * 0.74)),
        (int(w * 0.10), int(h * 0.80)),
    ]
    d.polygon(poly, fill=(46, 38, 28), outline=C_SEPIA_MD)
    d.line(poly + [poly[0]], fill=C_SEPIA_LT, width=3)

    # Baia de Guanabara (detalhe sutil)
    baia = [(int(w * 0.34), int(h * 0.66)), (int(w * 0.36), int(h * 0.57)), (int(w * 0.40), int(h * 0.58)), (int(w * 0.40), int(h * 0.66))]
    d.polygon(baia, fill=(11, 13, 15))

    # Linha de costa / rotulo do oceano
    f_lbl = get_font("mono", 19)
    d.text((int(w * 0.66), int(h * 0.82)), "OCEANO ATLÂNTICO", font=f_lbl, fill=(92, 82, 66), anchor="mm")
    d.text((int(w * 0.24), int(h * 0.24)), "ESTADO DO RIO DE JANEIRO", font=get_font("monob", 22), fill=C_SEPIA_MD, anchor="mm")
    d.text((int(w * 0.18), int(h * 0.31)), "17 DE AGOSTO DE 1966", font=get_font("mono", 18), fill=C_YELLOW, anchor="mm")

    # Bussola minimalista
    bx, by = w - 82, h - 82
    d.ellipse((bx - 36, by - 36, bx + 36, by + 36), outline=C_SEPIA_MD, width=2)
    d.polygon([(bx, by - 28), (bx - 8, by + 4), (bx + 8, by + 4)], fill=C_YELLOW)
    d.text((bx, by - 46), "N", font=get_font("monob", 18), fill=C_YELLOW, anchor="mm")

    d.rectangle((0, 0, w - 1, h - 1), outline=C_SEPIA_MD, width=3)

    campos = (int(w * 0.81), int(h * 0.31))
    niteroi = (int(w * 0.41), int(h * 0.62))
    return img, campos, niteroi


def draw_note_card(w: int, h: int, lines_reveal: list[tuple[str, float]], title: str = "TRANSCRIÇÃO ESTILIZADA — BILHETE", footer: str = "REPRODUÇÃO GRÁFICA • NÃO É DOCUMENTO REAL", font_size: int = 44) -> Image.Image:
    """Bilhete datilografado estilizado sobre papel escuro de arquivo."""
    card = Image.new("RGB", (w, h), (26, 22, 16))
    d = ImageDraw.Draw(card)
    # Borda de papel de arquivo
    d.rectangle((4, 4, w - 5, h - 5), outline=C_SEPIA_MD, width=3)
    d.rectangle((14, 14, w - 15, h - 15), outline=C_SEPIA_DK, width=1)

    pad_x = int(w * 0.07)
    # Cabecalho de arquivo
    f_hdr = get_font("monob", max(18, int(w * 0.021)))
    d.text((pad_x, 38), title, font=f_hdr, fill=C_SEPIA_MD)
    d.line((pad_x, 72, w - pad_x, 72), fill=C_SEPIA_DK, width=2)

    f_txt = get_font("monob", font_size)
    y_cur = max(92, int(h * 0.24))
    line_step = int(font_size * 1.95)
    for idx, (txt, prog) in enumerate(lines_reveal):
        if prog <= 0.0:
            y_cur += line_step
            continue
        vis_chars = max(1, int(round(len(txt) * clamp01(prog))))
        shown = txt[:vis_chars]
        # Linha horizontal pautada sutil
        d.line((pad_x, y_cur + font_size + 14, w - pad_x, y_cur + font_size + 14), fill=(48, 40, 29), width=1)
        # Marcador lateral amarelo na linha ativa
        is_active = 0.0 < prog < 1.0
        col = C_YELLOW if (idx == 0 or idx == 2 or is_active) else C_CREAM
        if idx == 0:
            d.rectangle((pad_x - 18, y_cur + 4, pad_x - 10, y_cur + font_size + 4), fill=C_YELLOW)
        d.text((pad_x, y_cur), shown, font=f_txt, fill=col)
        if is_active:
            cw = int(d.textlength(shown, font=f_txt))
            d.rectangle((pad_x + cw + 4, y_cur + 2, pad_x + cw + 14, y_cur + font_size + 4), fill=C_YELLOW)
        y_cur += line_step

    f_ft = get_font("mono", max(15, int(w * 0.017)))
    d.line((pad_x, h - 68, w - pad_x, h - 68), fill=C_SEPIA_DK, width=1)
    d.text((pad_x, h - 48), footer, font=f_ft, fill=C_SEPIA_MD)
    return card


def draw_laudo_card(w: int, h: int, title: str = "LAUDO PERICIAL — RESUMO ESTILIZADO") -> Image.Image:
    """Laudo estilizado do IML (nunca documento real)."""
    card = Image.new("RGB", (w, h), (206, 190, 158))
    d = ImageDraw.Draw(card)
    pad = int(w * 0.07)
    ink = (30, 25, 19)
    mid = (84, 70, 52)
    f_h = get_font("monob", max(20, int(w * 0.032)))
    f_b = get_font("mono", max(16, int(w * 0.026)))
    f_bb = get_font("monob", max(18, int(w * 0.028)))

    d.rectangle((6, 6, w - 7, h - 7), outline=(112, 92, 66), width=4)
    d.text((w // 2, 46), "INSTITUTO MÉDICO LEGAL", font=f_h, fill=ink, anchor="mm")
    d.text((w // 2, 78), title, font=get_font("mono", max(14, int(w * 0.020))), fill=mid, anchor="mm")
    d.line((pad, 102, w - pad, 102), fill=ink, width=3)

    rows = [
        ("OCORRÊNCIA:", "MORRO DO VINTÉM — NITERÓI / RJ"),
        ("DATA ENCONTRO:", "20 DE AGOSTO DE 1966"),
        ("EMISSÃO LAUDO:", "QUASE 2 MESES APÓS"),
        ("VIOLÊNCIA APAR.:", "NÃO CONSTATADA"),
        ("EX. TOXICOLÓGICO:", "NÃO CONCLUÍDO (DECOMPOSIÇÃO)"),
        ("CAUSA DA MORTE:", "INDETERMINADA"),
    ]
    y = 136
    step = max(52, int((h - 210) / len(rows)))
    for lbl, val in rows:
        d.text((pad, y), lbl, font=f_bb, fill=mid)
        d.text((pad, y + int(step * 0.40)), val, font=f_b if lbl != "CAUSA DA MORTE:" else f_bb, fill=C_RED if lbl == "CAUSA DA MORTE:" else ink)
        d.line((pad, y + step - 8, w - pad, y + step - 8), fill=(158, 138, 108), width=1)
        y += step

    d.text((w // 2, h - 32), "GRÁFICO EDITORIAL • NÃO É DOCUMENTO REAL", font=get_font("mono", max(13, int(w * 0.018))), fill=mid, anchor="mm")
    return card


def draw_like_sub_pill(draw: ImageDraw.ImageDraw, x: int, y: int, w: int = 380, h: int = 74) -> None:
    """Reforco visual discreto de like/inscricao no fim da Cena 5."""
    draw.rounded_rectangle((x, y, x + w, y + h), radius=14, fill=(18, 15, 11), outline=C_YELLOW, width=3)
    # Icone simples de joinha (geometrico limpo)
    tx, ty = x + 36, y + 36
    draw.rectangle((tx - 12, ty - 2, tx - 4, ty + 14), fill=C_YELLOW)
    draw.polygon([(tx - 2, ty + 14), (tx + 12, ty + 14), (tx + 15, ty - 2), (tx + 4, ty - 2), (tx + 6, ty - 14), (tx + 1, ty - 14), (tx - 2, ty - 2)], fill=C_YELLOW)
    # Divisoria
    draw.line((x + 68, y + 18, x + 68, y + h - 18), fill=C_SEPIA_DK, width=2)
    # Icone play/inscricao
    px, py = x + 98, y + 37
    draw.rounded_rectangle((px - 14, py - 12, px + 14, py + 12), radius=5, fill=C_RED)
    draw.polygon([(px - 4, py - 6), (px - 4, py + 6), (px + 7, py)], fill=C_CREAM)
    # Texto
    f = get_font("cond", 31)
    draw.text((x + 128, y + h // 2), "CURTA E INSCREVA-SE", font=f, fill=C_CREAM, anchor="lm")
