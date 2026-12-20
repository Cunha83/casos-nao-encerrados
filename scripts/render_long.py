import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_common as rc

ROOT = Path(__file__).resolve().parent.parent
W, H = 1920, 1080
FPS_GEN = 10


def draw_header(draw: ImageDraw.ImageDraw, hero: str, seals: list[str], active_seals: set[str] | None = None, hero_size: int = 86, right_tag: str = "CASOS NÃO ENCERRADOS • EP 01") -> None:
    rc.draw_seals_row(draw, 72, 42, seals, active_set=active_seals, scale=1.0)
    f_tag = rc.get_font("mono", 21)
    draw.text((W - 72, 62), right_tag, font=f_tag, fill=rc.C_SEPIA_MD, anchor="rm")
    f_hero = rc.get_font("cond", hero_size)
    # Sombra sutil + texto-heroi amarelo
    draw.text((76, 114), hero, font=f_hero, fill=(0, 0, 0))
    draw.text((72, 110), hero, font=f_hero, fill=rc.C_YELLOW)
    hw = int(draw.textlength(hero, font=f_hero))
    draw.rectangle((72, 110 + int(hero_size * 1.05), min(W - 72, 72 + max(180, hw)), 110 + int(hero_size * 1.05) + 4), fill=rc.C_SEPIA_DK)


def preload_assets() -> dict:
    a = {}
    a["bg_big"] = rc.make_dark_archive_bg(W + 180, H + 100, seed=1966, grid_step=96)
    a["masks_big"] = rc.load_cover(rc.ILLUS / "mascaras_duas.png", 980, 560, brightness=1.02, contrast=1.12)
    a["masks_full"] = rc.load_cover(rc.ILLUS / "mascaras_duas.png", W + 160, H + 90, brightness=0.80, contrast=1.15)
    a["masks_small"] = rc.load_cover(rc.ILLUS / "mascaras_duas.png", 440, 250, brightness=1.06, contrast=1.14)
    a["morro_pipa"] = rc.load_cover(rc.ILLUS / "morro_silhueta_pipa.png", W + 180, H + 100, brightness=0.86, contrast=1.10)
    a["morro_luz"] = rc.load_cover(rc.ILLUS / "morro_luz_laranja.png", W + 180, H + 100, brightness=0.92, contrast=1.10)
    a["oficina_big"] = rc.load_cover(rc.ILLUS / "oficina_eletronica.png", 680, 390, brightness=0.96, contrast=1.12)
    a["oficina_sm"] = rc.load_cover(rc.ILLUS / "oficina_eletronica.png", 460, 260, brightness=0.94, contrast=1.10)

    # Ampulheta com fundo escuro mesclado suavemente
    hg = Image.open(rc.ILLUS / "ampulheta_arquivo.png").convert("RGB")
    hg = hg.resize((460, 460), Image.LANCZOS)
    hg_arr = np.asarray(hg, dtype=np.float32)
    # Remove cantos pretos tornando-os transparentes suavemente
    lum = hg_arr.max(axis=2)
    alpha = np.clip((lum - 16.0) / 34.0, 0.0, 1.0) * 255.0
    hg_rgba = hg.convert("RGBA")
    hg_rgba.putalpha(Image.fromarray(alpha.astype(np.uint8), mode="L"))
    a["hourglass"] = hg_rgba

    # Mapa RJ
    map_img, pt_campos, pt_niteroi = rc.make_rj_map(1000, 600)
    a["map_img"] = map_img
    a["pt_campos"] = pt_campos
    a["pt_niteroi"] = pt_niteroi

    # Jornais estilizados
    a["news_money_1"] = rc.make_stylized_newspaper(
        520, 620, "JORNAL DE ARQUIVO", "AGOSTO 1966", "QUANTIA CONSIDERÁVEL",
        ["Fonte A aponta valor elevado levado na viagem.", "Parte pequena localizada na cena."], seed=101, dark_mode=False
    )
    a["news_money_2"] = rc.make_stylized_newspaper(
        520, 620, "GAZETA DA ÉPOCA", "AGOSTO 1966", "VALORES DIVERGEM",
        ["Fonte B relata quantia diferente.", "Números variam conforme o registro."], seed=102, dark_mode=True
    )
    a["news_money_3"] = rc.make_stylized_newspaper(
        520, 620, "TRIBUNA ESTILIZADA", "SETEMBRO 1966", "ROUBO OU OUTRA COISA?",
        ["Sem sinais de luta no alto do morro.", "Instrução escrita deixada no bolso."], seed=103, dark_mode=False
    )
    a["news_c6"] = rc.make_stylized_newspaper(
        560, 640, "DIÁRIO DE SETEMBRO", "SETEMBRO 1966", "EXPERIÊNCIA PARAPSICOLÓGICA",
        ["Delegado aponta experiência mal-sucedida.", "Restos de chumbo e leituras encontrados na oficina."], seed=106, dark_mode=False
    )

    # Laudo estilizado IML
    a["laudo"] = rc.draw_laudo_card(760, 610)

    # Carimbos
    a["stamp_indet"] = rc.make_stamp_image("CAUSA\nINDETERMINADA", color=rc.C_RED, font_size=62)
    a["stamp_toxi"] = rc.make_stamp_image("TOXICOLÓGICO NÃO CONCLUÍDO", color=rc.C_YELLOW, font_size=34, pad_x=24, pad_y=12)
    a["stamp_nao_prova"] = rc.make_stamp_image("NÃO É PROVA", color=rc.C_RED, font_size=52)
    a["stamp_arquivado"] = rc.make_stamp_image("ARQUIVADO", color=rc.C_RED, font_size=76, pad_x=44, pad_y=20)
    a["stamp_cena"] = rc.make_stamp_image("ARQUIVO", color=rc.C_YELLOW, font_size=38, pad_x=24, pad_y=10)
    return a


def apply_scene_transition(frame: Image.Image, local_t: float, sc_id: int) -> Image.Image:
    """Transicao seca de arquivo (corte + borda flash sepia + leve shake) nos primeiros 0.28s."""
    if sc_id == 1 or local_t >= 0.28:
        return frame
    d = ImageDraw.Draw(frame)
    if local_t < 0.12:
        # Flash sutil de papel de arquivo nas bordas
        d.rectangle((0, 0, W - 1, H - 1), outline=rc.C_YELLOW, width=10)
    # Pequeno deslocamento de impacto (shake de 2 frames)
    if local_t < 0.18:
        dx = 10 if (int(local_t * 30) % 2 == 0) else -8
        dy = -6 if (int(local_t * 30) % 2 == 0) else 5
        shifted = Image.new("RGB", (W, H), rc.C_BG)
        shifted.paste(frame, (dx, dy))
        return shifted
    return frame


def render_scene_1(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    canvas = rc.crop_parallax(a["bg_big"], W, H, p, pan_x=0.6, pan_y=0.3)

    # Momento de entrada das mascaras ilustradas (a partir do seg 7: "terno, capa de chuva e uma mascara")
    t_masks = segs[6]["start"] - 0.3
    mask_prog = rc.ease_out_cubic((t - t_masks) / 1.1) if t >= t_masks else 0.0

    # No primeiro frame (t=0.0): bilhete em TELA CHEIA com texto-heroi "18:30" em amarelo!
    # Conforme as mascaras entram, o bilhete desliza levemente para a esquerda abrindo espaco.
    note_lines = [
        ("18:30 — INGERIR CÁPSULA.", max(0.38 if lt < 0.2 else 0.0, (t - segs[0]["start"]) / max(0.4, segs[0]["dur"] * 0.92))),
        ("DEPOIS DO EFEITO, PROTEGER OS METAIS.", (t - segs[1]["start"]) / max(0.4, segs[1]["dur"] * 0.92)),
        ("AGUARDAR SINAL.", (t - segs[2]["start"]) / max(0.3, segs[2]["dur"] * 0.92)),
        ("MÁSCARA.", (t - segs[3]["start"]) / max(0.3, segs[3]["dur"] * 0.90)),
    ]
    note_lines = [(txt, rc.clamp01(pr)) for txt, pr in note_lines]

    note_w = int(1660 - 650 * mask_prog)
    note_h = 560
    note_x = int(130 - 58 * mask_prog)
    note_y = 266
    note_fs = int(50 - 15 * mask_prog)
    note_card = rc.draw_note_card(
        note_w, note_h, note_lines,
        title="BILHETE ENCONTRADO NO MORRO DO VINTÉM • AGOSTO DE 1966",
        font_size=note_fs,
    )
    rc.paste_card_shadow(canvas, note_card, note_x, note_y, shadow_offset=14)

    if mask_prog > 0.01:
        mw = 790
        mh = int(mw * (a["masks_big"].height / a["masks_big"].width))
        m_img = a["masks_big"].resize((mw, mh), Image.LANCZOS)
        # Moldura editorial fina nas mascaras
        md = ImageDraw.Draw(m_img)
        md.rectangle((0, 0, mw - 1, mh - 1), outline=rc.C_SEPIA_MD, width=3)
        mx = int(W - mw - 72 + 120 * (1.0 - mask_prog))
        my = 308
        rc.paste_card_shadow(canvas, m_img, mx, my, shadow_offset=16, alpha=mask_prog)
        d_m = ImageDraw.Draw(canvas)
        if mask_prog > 0.5:
            d_m.text((mx, my + mh + 18), "ILUSTRAÇÃO EDITORIAL • MÁSCARAS DE CHUMBO", font=rc.get_font("mono", 20), fill=rc.C_SEPIA_LT)

    draw = ImageDraw.Draw(canvas)
    draw_header(draw, sc["hero"], sc["seals"], hero_size=98)
    # Reforco contextual discreto ao lado do 18:30
    draw.text((315, 138), "MORRO DO VINTÉM • NITERÓI • AGOSTO DE 1966", font=rc.get_font("monob", 26), fill=rc.C_SEPIA_LT)
    draw.text((315, 174), "CASO DAS MÁSCARAS DE CHUMBO", font=rc.get_font("mono", 22), fill=rc.C_SEPIA_MD)
    return canvas


def render_scene_2(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    canvas = rc.crop_parallax(a["bg_big"], W, H, p, pan_x=-0.5, pan_y=0.2)

    # Mapa RJ a direita
    map_im = a["map_img"].copy()
    md = ImageDraw.Draw(map_im)
    pt_c, pt_n = a["pt_campos"], a["pt_niteroi"]
    # Animacao da rota Campos -> Niteroi comeca no seg 3 ("viajariam")
    route_p = rc.ease_in_out((t - segs[3]["start"]) / max(2.2, segs[4]["end"] - segs[3]["start"]))
    # Linha tracejada base
    steps = 36
    for i in range(steps):
        if i / steps > route_p:
            break
        if i % 2 == 1:
            continue
        f0 = i / steps
        f1 = min(route_p, (i + 1) / steps)
        # Curva suave
        cx0 = pt_c[0] + (pt_n[0] - pt_c[0]) * f0
        cy0 = pt_c[1] + (pt_n[1] - pt_c[1]) * f0 - math.sin(f0 * math.pi) * 34
        cx1 = pt_c[0] + (pt_n[0] - pt_c[0]) * f1
        cy1 = pt_c[1] + (pt_n[1] - pt_c[1]) * f1 - math.sin(f1 * math.pi) * 34
        md.line((cx0, cy0, cx1, cy1), fill=rc.C_YELLOW, width=5)

    # Pinos
    md.ellipse((pt_c[0] - 11, pt_c[1] - 11, pt_c[0] + 11, pt_c[1] + 11), fill=rc.C_YELLOW, outline=rc.C_BG, width=3)
    md.text((pt_c[0] - 10, pt_c[1] - 32), "CAMPOS DOS GOYTACAZES", font=rc.get_font("monob", 19), fill=rc.C_CREAM, anchor="rm")
    md.ellipse((pt_n[0] - 12, pt_n[1] - 12, pt_n[0] + 12, pt_n[1] + 12), fill=rc.C_RED if route_p > 0.9 else rc.C_SEPIA_LT, outline=rc.C_CREAM, width=3)
    md.text((pt_n[0] + 18, pt_n[1] + 14), "NITERÓI", font=rc.get_font("monob", 22), fill=rc.C_YELLOW if route_p > 0.9 else rc.C_CREAM, anchor="lm")
    if t >= segs[7]["start"]:
        md.text((pt_n[0] + 18, pt_n[1] + 42), "MORRO DO VINTÉM", font=rc.get_font("mono", 17), fill=rc.C_SEPIA_LT, anchor="lm")

    rc.paste_card_shadow(canvas, map_im, 845, 255, shadow_offset=14)

    # Cartoes de arquivo dos dois nomes (esquerda)
    def make_person_card(name: str, age: str, role: str, active: bool) -> Image.Image:
        c = Image.new("RGB", (710, 178), (28, 23, 17))
        d = ImageDraw.Draw(c)
        d.rectangle((0, 0, 709, 177), outline=rc.C_YELLOW if active else rc.C_SEPIA_MD, width=4 if active else 2)
        d.rectangle((0, 0, 14, 177), fill=rc.C_YELLOW if active else rc.C_SEPIA_DK)
        d.text((38, 22), "FICHA DE IDENTIFICAÇÃO • ARQUIVO", font=rc.get_font("mono", 17), fill=rc.C_SEPIA_MD)
        d.text((38, 56), name, font=rc.get_font("cond", 44), fill=rc.C_CREAM)
        d.text((38, 118), f"{age}  •  {role}", font=rc.get_font("monob", 21), fill=rc.C_YELLOW if active else rc.C_SEPIA_LT)
        return c

    c1_p = rc.ease_out_cubic((t - segs[0]["start"] + 0.1) / 0.5)
    c2_p = rc.ease_out_cubic((t - segs[1]["start"] + 0.1) / 0.5) if t >= segs[1]["start"] - 0.1 else 0.0
    card1 = make_person_card("MIGUEL JOSÉ VIANA", "34 ANOS", "TÉCNICO EM ELETRÔNICA", segs[0]["start"] <= t < segs[1]["start"])
    card2 = make_person_card("MANOEL PEREIRA DA CRUZ", "32 ANOS", "TÉCNICO EM ELETRÔNICA", segs[1]["start"] <= t < segs[2]["end"])
    rc.paste_card_shadow(canvas, card1, int(72 - 40 * (1.0 - c1_p)), 255, alpha=max(0.25, c1_p))
    rc.paste_card_shadow(canvas, card2, int(72 - 40 * (1.0 - c2_p)), 458, alpha=max(0.25, c2_p))

    # Miniatura da oficina abaixo dos cartoes
    of_im = a["oficina_sm"].copy()
    od = ImageDraw.Draw(of_im)
    od.rectangle((0, 0, of_im.width - 1, of_im.height - 1), outline=rc.C_SEPIA_MD, width=2)
    rc.paste_card_shadow(canvas, of_im, 72, 662, shadow_offset=10, alpha=0.92)
    d = ImageDraw.Draw(canvas)
    d.text((555, 692), "17 AGO 1966", font=rc.get_font("cond", 40), fill=rc.C_YELLOW)
    d.text((555, 744), "SAÍDA DE CAMPOS", font=rc.get_font("mono", 20), fill=rc.C_CREAM)
    d.text((555, 774), "ÔNIBUS → NITERÓI", font=rc.get_font("mono", 20), fill=rc.C_SEPIA_LT)
    if t >= segs[5]["start"]:
        d.text((555, 814), "• CHOVIA", font=rc.get_font("monob", 22), fill=rc.C_YELLOW)
    if t >= segs[6]["start"]:
        d.text((555, 846), "• 2 CAPAS + ÁGUA", font=rc.get_font("mono", 19), fill=rc.C_CREAM)

    draw_header(d, sc["hero"], sc["seals"], hero_size=84)
    return canvas


def render_scene_3(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    # Fundo: morro em recorte de jornal sepia + pipa pequena no ceu (sem corpos!)
    bg = rc.crop_parallax(a["morro_pipa"], W, H, p, mode="pan_right")
    # Pelicula escura suave para garantir legibilidade das fichas
    overlay = Image.new("RGBA", (W, H), (10, 9, 7, 138))
    canvas = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")

    # Fichas de arquivo que surgem uma a uma conforme a narracao
    items = [
        ("ITEM 01", "GARRAFA DE ÁGUA VAZIA", segs[2]["start"] + 0.8),
        ("ITEM 02", "PACOTE COM DUAS TOALHAS", segs[2]["start"] + 2.4),
        ("ITEM 03", "MÁSCARAS DE CHUMBO (FORMATO DE ÓCULOS)", segs[2]["start"] + 4.1),
        ("ITEM 04", "BLOCO COM CÓDIGOS DE VÁLVULAS", segs[3]["start"] + 0.6),
        ("ITEM 05", "BILHETE (LETRA ATRIBUÍDA A MIGUEL)", segs[3]["start"] + 4.2),
    ]
    y_card = 262
    for code, label, t_in in items:
        pr = rc.ease_out_cubic((t - t_in) / 0.45) if t >= t_in else 0.0
        if pr <= 0.01:
            y_card += 116
            continue
        cw, ch = 870, 96
        card = Image.new("RGB", (cw, ch), (26, 22, 16))
        cd = ImageDraw.Draw(card)
        cd.rectangle((0, 0, cw - 1, ch - 1), outline=rc.C_YELLOW if pr < 0.99 else rc.C_SEPIA_MD, width=3)
        cd.rectangle((0, 0, 128, ch - 1), fill=rc.C_YELLOW)
        cd.text((64, ch // 2), code, font=rc.get_font("cond", 32), fill=(12, 10, 8), anchor="mm")
        cd.text((152, ch // 2), label, font=rc.get_font("monob", 26), fill=rc.C_CREAM, anchor="lm")
        rc.paste_card_shadow(canvas, card, int(72 - 60 * (1.0 - pr)), y_card, shadow_offset=10, alpha=pr)
        y_card += 116

    # Recorte das mascaras ilustradas a direita quando ITEM 03 entra
    t_m = segs[2]["start"] + 4.0
    if t >= t_m:
        mp = rc.ease_out_cubic((t - t_m) / 0.65)
        m_im = a["masks_small"].resize((620, 352), Image.LANCZOS)
        md = ImageDraw.Draw(m_im)
        md.rectangle((0, 0, 619, 351), outline=rc.C_YELLOW, width=3)
        rc.paste_card_shadow(canvas, m_im, 1200, int(290 + 30 * (1.0 - mp)), shadow_offset=14, alpha=mp)
        d = ImageDraw.Draw(canvas)
        if t >= segs[4]["start"]:
            # Destaque analitico sobre o bilhete
            box = Image.new("RGB", (620, 170), (22, 18, 13))
            bd = ImageDraw.Draw(box)
            bd.rectangle((0, 0, 619, 169), outline=rc.C_YELLOW, width=3)
            bd.text((30, 30), "NÃO É DESPEDIDA. NÃO É AMEAÇA.", font=rc.get_font("monob", 22), fill=rc.C_SEPIA_LT)
            bd.text((30, 82), "INSTRUÇÃO COM HORA MARCADA.", font=rc.get_font("cond", 42), fill=rc.C_YELLOW)
            rc.paste_card_shadow(canvas, box, 1200, 675, shadow_offset=10)

    draw = ImageDraw.Draw(canvas)
    draw_header(draw, sc["hero"], sc["seals"], hero_size=84)
    draw.text((1200, 240), "SÁBADO • RAPAZ DE 18 ANOS EMPINAVA PIPA", font=rc.get_font("mono", 20), fill=rc.C_SEPIA_LT)
    return canvas


def render_scene_4(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    canvas = rc.crop_parallax(a["bg_big"], W, H, p, pan_x=0.35, pan_y=-0.3)

    # Contador estilizado de cruzeiros subindo e despencando (sem inventar valores exatos!)
    t_drop = segs[1]["start"] + segs[1]["dur"] * 0.62
    if t < t_drop:
        up_p = rc.clamp01((t - segs[0]["start"]) / max(2.0, t_drop - segs[0]["start"]))
        bar_frac = 0.22 + 0.72 * rc.ease_out_cubic(up_p)
        status_txt = "QUANTIA CONSIDERÁVEL (CONFORME FONTES)"
        bar_col = rc.C_YELLOW
    else:
        dn_p = rc.ease_out_cubic((t - t_drop) / 1.1)
        bar_frac = 0.94 - 0.76 * dn_p
        status_txt = "PEQUENA PARTE ENCONTRADA NA CENA"
        bar_col = rc.C_RED

    # Painel do medidor de cruzeiros a esquerda
    panel = Image.new("RGB", (640, 560), (24, 20, 15))
    pd = ImageDraw.Draw(panel)
    pd.rectangle((0, 0, 639, 559), outline=rc.C_SEPIA_MD, width=3)
    pd.text((38, 32), "HIPÓTESE INICIAL: LATROCÍNIO", font=rc.get_font("monob", 23), fill=rc.C_YELLOW)
    pd.text((38, 70), "CRUZEIROS (Cr$) — VALOR NÃO PADRONIZADO", font=rc.get_font("mono", 19), fill=rc.C_SEPIA_LT)
    # Barras verticais estilo grafico editorial de arquivo
    bx0, by_bot, bw_max = 60, 440, 520
    num_bars = 14
    for i in range(num_bars):
        bf = (i + 1) / num_bars
        # Simula subida e queda dramatica
        local_f = max(0.08, bar_frac * (0.55 + 0.45 * math.sin(bf * 2.1 + lt * 0.35)))
        bh = int(310 * local_f)
        x0 = bx0 + i * 37
        col = bar_col if i >= num_bars - 4 else (92, 74, 52)
        pd.rectangle((x0, by_bot - bh, x0 + 26, by_bot), fill=col)
    pd.line((bx0 - 10, by_bot, bx0 + bw_max, by_bot), fill=rc.C_SEPIA_LT, width=3)
    pd.text((38, 466), "Cr$  ???", font=rc.get_font("cond", 50), fill=bar_col)
    pd.text((225, 480), status_txt, font=rc.get_font("mono", 18), fill=rc.C_CREAM)
    rc.paste_card_shadow(canvas, panel, 72, 270, shadow_offset=14)

    # 3 manchetes estilizadas em camadas a direita
    p1 = rc.ease_out_cubic((t - (segs[1]["start"] + 1.0)) / 0.5) if t >= segs[1]["start"] + 1.0 else 0.0
    p2 = rc.ease_out_cubic((t - (segs[1]["start"] + 3.8)) / 0.5) if t >= segs[1]["start"] + 3.8 else 0.0
    p3 = rc.ease_out_cubic((t - segs[2]["start"]) / 0.5) if t >= segs[2]["start"] else 0.0
    rc.paste_card_shadow(canvas, a["news_money_1"].resize((470, 560), Image.LANCZOS), 790, 268, angle=-4.0, alpha=max(0.28, p1))
    rc.paste_card_shadow(canvas, a["news_money_2"].resize((470, 560), Image.LANCZOS), 1070, 278, angle=2.5, alpha=p2)
    rc.paste_card_shadow(canvas, a["news_money_3"].resize((470, 560), Image.LANCZOS), 1350, 258, angle=-2.0, alpha=p3)

    draw = ImageDraw.Draw(canvas)
    draw_header(draw, sc["hero"], sc["seals"], hero_size=86)
    return canvas


def render_scene_5(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    canvas = rc.crop_parallax(a["bg_big"], W, H, p, pan_x=-0.4, pan_y=0.3)

    # Laudo estilizado do IML a esquerda
    laudo_im = a["laudo"].copy()
    rc.paste_card_shadow(canvas, laudo_im, 110, 252, shadow_offset=16, angle=-1.2)

    # Carimbo "CAUSA INDETERMINADA" bate no momento da fala
    t_stamp = segs[1]["start"] + segs[1]["dur"] * 0.62
    if t >= t_stamp:
        sp = rc.ease_out_cubic((t - t_stamp) / 0.16)
        scale = 1.45 - 0.45 * sp
        st = a["stamp_indet"]
        stw, sth = int(st.width * scale), int(st.height * scale)
        st_r = st.resize((stw, sth), Image.LANCZOS).rotate(-9.5, resample=Image.BICUBIC, expand=True)
        canvas.paste(st_r, (235 + (st.width - st_r.width) // 2, 505 + (st.height - st_r.height) // 2), st_r)

    # Ampulheta de arquivo a direita (parallax sutil vertical)
    hg = a["hourglass"]
    hg_y = int(218 + 10 * math.sin(lt * 0.6))
    canvas.paste(hg, (1180, hg_y), hg)

    draw = ImageDraw.Draw(canvas)
    draw.text((1410, 698), "EXAME PERDIDO PELA DECOMPOSIÇÃO", font=rc.get_font("monob", 22), fill=rc.C_SEPIA_LT, anchor="mm")

    # Segundo carimbo sobre toxicologico (acima da pilula de CTA)
    t_toxi = segs[3]["start"] + segs[3]["dur"] * 0.48
    if t >= t_toxi:
        st2 = a["stamp_toxi"].rotate(2.0, resample=Image.BICUBIC, expand=True)
        canvas.paste(st2, (1125, 725), st2)

    # Reforco visual discreto de like e inscricao nos ultimos ~10s da Cena 5
    t_cta = sc["speech_end"] - 10.0
    if t >= t_cta and t < sc["end"] - 0.1:
        rc.draw_like_sub_pill(draw, 1460, 825, w=390, h=74)

    draw_header(draw, sc["hero"], sc["seals"], hero_size=86)
    return canvas


def render_scene_6(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    canvas = rc.crop_parallax(a["bg_big"], W, H, p, pan_x=0.5, pan_y=-0.2)

    # Recorte de jornal estilizado a esquerda
    rc.paste_card_shadow(canvas, a["news_c6"].resize((490, 560), Image.LANCZOS), 72, 270, angle=-2.0)

    # Destaca FATO ou HIPOTESE conforme a fala
    t_hip = segs[4]["start"]
    active_set = {"FATO"} if t < t_hip else {"HIPÓTESE"}
    if t >= segs[6]["start"]:
        active_set = {"FATO", "HIPÓTESE"}

    # Cartoes FATO e HIPOTESE lado a lado (direita)
    def make_split_card(title: str, bullets: list[str], border_col: tuple, header_bg: tuple, header_fg: tuple, active: bool) -> Image.Image:
        c = Image.new("RGB", (590, 390), (26, 22, 16) if active else (18, 16, 12))
        d = ImageDraw.Draw(c)
        d.rectangle((0, 0, 589, 389), outline=border_col if active else rc.C_SEPIA_DK, width=5 if active else 2)
        d.rectangle((0, 0, 589, 68), fill=header_bg if active else (40, 34, 24))
        d.text((295, 34), title, font=rc.get_font("cond", 38), fill=header_fg if active else rc.C_SEPIA_MD, anchor="mm")
        y = 98
        f_b = rc.get_font("monob", 23)
        for b in bullets:
            for wl in rc.wrap_text(d, f"• {b}", f_b, 530):
                d.text((30, y), wl, font=f_b, fill=rc.C_CREAM if active else rc.C_MUTED)
                y += 32
            y += 14
        return c

    c_fato = make_split_card(
        "FATO DOCUMENTADO",
        [
            "Restos de chumbo na oficina",
            "Leituras sobre espiritismo científico",
            "Interesse relatado por um amigo",
            "Subiram o morro seguindo um plano",
        ],
        rc.C_YELLOW, rc.C_YELLOW, (12, 10, 8), "FATO" in active_set
    )
    c_hip = make_split_card(
        "HIPÓTESE (NÃO PROVADA)",
        [
            "A cápsula ter causado as mortes",
            "Sem exame toxicológico confiável",
            "Conclusão policial foi interpretação",
        ],
        rc.C_RED, rc.C_RED, rc.C_CREAM, "HIPÓTESE" in active_set
    )
    rc.paste_card_shadow(canvas, c_fato, 610, 270, shadow_offset=12)
    rc.paste_card_shadow(canvas, c_hip, 1250, 270, shadow_offset=12)

    # Miniatura da oficina embaixo dos cartoes
    of = a["oficina_sm"].resize((380, 210), Image.LANCZOS)
    od = ImageDraw.Draw(of)
    od.rectangle((0, 0, 379, 209), outline=rc.C_SEPIA_MD, width=2)
    rc.paste_card_shadow(canvas, of, 610, 682, shadow_offset=8)
    d = ImageDraw.Draw(canvas)
    d.text((1020, 725), "OFICINA DE ELETRÔNICA • ANOS 1960", font=rc.get_font("monob", 22), fill=rc.C_SEPIA_LT)
    d.text((1020, 765), "RESTOS DE CHUMBO + VÁLVULAS + LEITURAS", font=rc.get_font("mono", 20), fill=rc.C_MUTED)
    d.text((1020, 815), "“EXPERIÊNCIA PARAPSICOLÓGICA”", font=rc.get_font("cond", 36), fill=rc.C_YELLOW)

    draw_header(d, sc["hero"], sc["seals"], active_seals=active_set, hero_size=86)
    return canvas


def render_scene_7(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    # Morro escuro, ponto de luz laranja distante e desfocado (nada de nave!)
    canvas = rc.crop_parallax(a["morro_luz"], W, H, p, mode="zoom_in", pan_x=0.35, pan_y=0.25)

    # Pulso suave e discreto de brilho alaranjado difuso
    pulse = 0.5 + 0.5 * math.sin(lt * 1.1)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gx, gy = int(W * 0.5), int(H * 0.34)
    gd.ellipse((gx - 120, gy - 55, gx + 120, gy + 55), fill=(255, 145, 42, int(24 + 26 * pulse)))
    glow = glow.filter(ImageFilter.GaussianBlur(42))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")

    # Ficha discreta do relato publicado
    card = Image.new("RGB", (600, 150), (18, 15, 11))
    cd = ImageDraw.Draw(card)
    cd.rectangle((0, 0, 599, 149), outline=rc.C_SEPIA_LT, width=2)
    cd.text((28, 22), "RELATO PUBLICADO NA IMPRENSA", font=rc.get_font("monob", 21), fill=rc.C_YELLOW)
    cd.text((28, 58), "NOITE DE 17 DE AGOSTO DE 1966", font=rc.get_font("mono", 20), fill=rc.C_CREAM)
    cd.text((28, 94), "OBJETO OVAL ALARANJADO • SEM VÍNCULO PROVADO", font=rc.get_font("mono", 18), fill=rc.C_SEPIA_LT)
    rc.paste_card_shadow(canvas, card, 72, 710, shadow_offset=10, alpha=0.88)

    # Carimbo "NAO E PROVA" quando narrador enfatiza
    t_np = segs[5]["start"]
    if t >= t_np:
        sp = rc.ease_out_cubic((t - t_np) / 0.2)
        st = a["stamp_nao_prova"].rotate(-6.0, resample=Image.BICUBIC, expand=True)
        canvas.paste(st, (1340, int(680 + 20 * (1.0 - sp))), st)

    draw = ImageDraw.Draw(canvas)
    draw_header(draw, sc["hero"], sc["seals"], hero_size=86)
    return canvas


def render_scene_8(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    canvas = rc.crop_parallax(a["bg_big"], W, H, p, pan_x=-0.3, pan_y=0.2)

    # Pasta de arquivo estilizada sendo fechada
    close_p = rc.ease_in_out((t - segs[0]["start"]) / 2.2)
    fx, fy, fw, fh = 520, 260, 880, 410
    folder = Image.new("RGB", (fw, fh), (142, 112, 74))
    fd = ImageDraw.Draw(folder)
    # Aba da pasta
    fd.rectangle((0, 0, fw - 1, fh - 1), outline=(74, 56, 36), width=5)
    fd.rectangle((22, 22, fw - 23, fh - 23), outline=(108, 84, 54), width=2)
    fd.text((54, 48), "DOSSIÊ: CASO DAS MÁSCARAS DE CHUMBO", font=rc.get_font("monob", 26), fill=(30, 24, 16))
    fd.text((54, 92), "PERÍODO: 1966 — 1969", font=rc.get_font("mono", 22), fill=(52, 40, 26))
    fd.text((54, 128), "SITUAÇÃO: SEM CAUSA DETERMINADA / SEM SUSPEITO", font=rc.get_font("mono", 20), fill=(52, 40, 26))
    # Aba de fechamento escurecendo levemente
    if close_p < 1.0:
        sh_w = int((1.0 - close_p) * 180)
        fd.rectangle((0, 0, sh_w, fh), fill=(215, 200, 170))
    rc.paste_card_shadow(canvas, folder, fx, fy, shadow_offset=16, angle=-1.5)

    # Carimbo ARQUIVADO bate com impacto
    t_st = segs[0]["start"] + segs[0]["dur"] * 0.65
    if t >= t_st:
        sp = rc.ease_out_cubic((t - t_st) / 0.16)
        scale = 1.50 - 0.50 * sp
        st = a["stamp_arquivado"]
        st_r = st.resize((int(st.width * scale), int(st.height * scale)), Image.LANCZOS).rotate(-8.0, resample=Image.BICUBIC, expand=True)
        canvas.paste(st_r, (fx + (fw - st_r.width) // 2 + 20, fy + 165 + (st.height - st_r.height) // 2), st_r)

    # Linha do tempo 1966 - 1969
    draw = ImageDraw.Draw(canvas)
    tl_x0, tl_x1, tl_y = 200, 1720, 775
    draw.line((tl_x0, tl_y, tl_x1, tl_y), fill=rc.C_SEPIA_DK, width=8)
    tl_p = rc.ease_in_out(min(1.0, lt / 6.0))
    draw.line((tl_x0, tl_y, int(tl_x0 + (tl_x1 - tl_x0) * tl_p), tl_y), fill=rc.C_YELLOW, width=8)
    milestones = [
        (0.0, "1966", "AGO • MORRO DO VINTÉM"),
        (0.28, "OUT 1966", "LAUDO INDETERMINADO"),
        (0.65, "1967–68", "SEM NOVAS PROVAS"),
        (1.0, "1969", "ARQUIVADO"),
    ]
    for frac, yr, lbl in milestones:
        mx = int(tl_x0 + (tl_x1 - tl_x0) * frac)
        hit = tl_p >= frac - 0.02
        draw.ellipse((mx - 14, tl_y - 14, mx + 14, tl_y + 14), fill=rc.C_YELLOW if hit else rc.C_SEPIA_DK, outline=rc.C_BG, width=4)
        draw.text((mx, tl_y - 34), yr, font=rc.get_font("cond", 34), fill=rc.C_YELLOW if hit else rc.C_SEPIA_MD, anchor="mm")
        draw.text((mx, tl_y + 38), lbl, font=rc.get_font("mono", 20), fill=rc.C_CREAM if hit else rc.C_MUTED, anchor="mm")

    draw_header(draw, sc["hero"], sc["seals"], hero_size=86)
    return canvas


def render_scene_9(t: float, sc: dict, a: dict) -> Image.Image:
    lt = t - sc["start"]
    dur = max(0.1, sc["end"] - sc["start"])
    p = lt / dur
    segs = sc["segments"]

    # Fundo: as duas mascaras ilustradas sobre fundo escuro
    bg = rc.crop_parallax(a["masks_full"], W, H, p, mode="zoom_in", pan_x=0.2, pan_y=0.2)
    dim = Image.new("RGBA", (W, H), (10, 9, 7, 178))
    canvas = Image.alpha_composite(bg.convert("RGBA"), dim).convert("RGB")

    # Destaca selos conforme fala
    if t < segs[3]["start"]:
        active = {"FATO"}
    elif t < segs[5]["start"]:
        active = {"HIPÓTESE"}
    elif t < segs[6]["start"]:
        active = {"LENDA"}
    else:
        active = {"FATO", "HIPÓTESE", "LENDA"}

    # Trecho final (CTA / marca do canal)
    if t < segs[8]["start"]:
        # Painel 3 colunas: FATO / HIPOTESE / LENDA
        cols = [
            ("FATO", rc.C_YELLOW, (12, 10, 8), ["Máscaras feitas por eles", "Bilhete com hora marcada", "Sem sinais de violência", "Causa indeterminada"]),
            ("HIPÓTESE", rc.C_YELLOW, rc.C_YELLOW, ["Experiência fora de controle", "Crime com terceiros", "Nada provado com laudo"]),
            ("LENDA", rc.C_RED, rc.C_CREAM, ["Tudo que foi acrescentado", "depois sem prova material"]),
        ]
        cw, ch, gap = 510, 390, 42
        sx = 72
        for title, col_b, fg_h, bullets in cols:
            is_act = title in active
            card = Image.new("RGB", (cw, ch), (24, 20, 15) if is_act else (14, 12, 10))
            cd = ImageDraw.Draw(card)
            cd.rectangle((0, 0, cw - 1, ch - 1), outline=col_b if is_act else rc.C_SEPIA_DK, width=4 if is_act else 2)
            cd.rectangle((0, 0, cw - 1, 64), fill=col_b if (is_act and title != "HIPÓTESE") else ((62, 46, 22) if is_act else (32, 26, 20)))
            cd.text((cw // 2, 32), title, font=rc.get_font("cond", 36), fill=fg_h if is_act else rc.C_SEPIA_MD, anchor="mm")
            y = 92
            fb = rc.get_font("monob", 22)
            for b in bullets:
                cd.text((28, y), f"• {b}", font=fb, fill=rc.C_CREAM if is_act else rc.C_MUTED)
                y += 48
            rc.paste_card_shadow(canvas, card, sx, 290, shadow_offset=12, alpha=1.0 if is_act else 0.55)
            sx += cw + gap

        # Miniatura do bilhete reaparecendo no rodape direito
        mini_note = rc.draw_note_card(
            610, 198,
            [("18:30 — AGUARDAR SINAL. MÁSCARA.", 1.0)],
            title="O BILHETE", footer="1966", font_size=22
        )
        rc.paste_card_shadow(canvas, mini_note, 1238, 698, shadow_offset=8)
    else:
        # Encerramento limpo com marca do canal e mascaras + bilhete
        mini_note = rc.draw_note_card(
            620, 290,
            [("18:30: INGERIR CÁPSULA.", 1.0), ("AGUARDAR SINAL. MÁSCARA.", 1.0)],
            title="TRANSCRIÇÃO ESTILIZADA", footer="CASO NÃO ENCERRADO", font_size=30
        )
        rc.paste_card_shadow(canvas, mini_note, 72, 360, shadow_offset=14, angle=-1.5)
        draw = ImageDraw.Draw(canvas)
        draw.text((800, 390), "CASOS NÃO ENCERRADOS", font=rc.get_font("cond", 76), fill=rc.C_YELLOW)
        draw.text((800, 488), "TODA SEMANA UM CASO REAL • SEM INVENTAR DETALHE", font=rc.get_font("monob", 25), fill=rc.C_CREAM)
        if t >= segs[9]["start"]:
            draw.line((800, 548, 1720, 548), fill=rc.C_SEPIA_MD, width=2)
            draw.text((800, 578), "PRÓXIMO EPISÓDIO:", font=rc.get_font("mono", 22), fill=rc.C_SEPIA_LT)
            draw.text((800, 616), "CENTRO DO RIO • EM PLENA LUZ DO DIA", font=rc.get_font("cond", 42), fill=rc.C_CREAM)

    draw = ImageDraw.Draw(canvas)
    draw_header(draw, sc["hero"], sc["seals"], active_seals=active, hero_size=82)
    return canvas


RENDERERS = {
    1: render_scene_1,
    2: render_scene_2,
    3: render_scene_3,
    4: render_scene_4,
    5: render_scene_5,
    6: render_scene_6,
    7: render_scene_7,
    8: render_scene_8,
    9: render_scene_9,
}


def main():
    t0 = time.time()
    timeline = json.loads((ROOT / "audio" / "timeline_ep01.json").read_text(encoding="utf-8"))
    info = timeline["longo"]
    total_dur = float(info["duration"])
    scenes = info["scenes"]
    total_frames = int(round(total_dur * FPS_GEN))

    print(f"[RENDER LONGO] {total_dur:.2f}s ({total_dur/60:.2f} min) | {total_frames} frames @ {FPS_GEN}fps -> 30fps CRT")
    assets = preload_assets()

    out_mp4 = ROOT / "ep01-mascaras-de-chumbo-longo.mp4"
    log_dir = ROOT / "audit"
    log_dir.mkdir(parents=True, exist_ok=True)
    ff_log_p = log_dir / "ffmpeg_longo.log"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS_GEN),
        "-i", "pipe:0",
        "-i", "assets/crt_overlay_1920x1080.png",
        "-i", "audio/longo_master.m4a",
        "-filter_complex",
        "[0:v]rgbashift=rh=2:bh=-2,noise=alls=6:allf=t+u[v1];[v1][1:v]overlay=0:0,ass=audio/longo.ass,fps=30[vout]",
        "-map", "[vout]", "-map", "2:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    ff_log = open(ff_log_p, "wb")
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log)

    sc_idx = 0
    try:
        for fi in range(total_frames):
            t = fi / FPS_GEN
            while sc_idx < len(scenes) - 1 and t >= scenes[sc_idx]["end"]:
                sc_idx += 1
            sc = scenes[sc_idx]
            frame = RENDERERS[sc["id"]](t, sc, assets)
            frame = apply_scene_transition(frame, t - sc["start"], sc["id"])
            proc.stdin.write(frame.tobytes())
            if fi % 500 == 0 and fi > 0:
                elapsed = time.time() - t0
                fps_eff = fi / elapsed
                eta = (total_frames - fi) / max(0.1, fps_eff)
                print(f"  frame {fi}/{total_frames} ({100*fi/total_frames:.1f}%) | {fps_eff:.1f} f/s | ETA {eta:.0f}s", flush=True)
    finally:
        if proc.stdin:
            proc.stdin.close()
    rc_code = proc.wait()
    ff_log.close()
    if rc_code != 0:
        print(ff_log_p.read_text(encoding="utf-8", errors="ignore")[-2000:])
        raise RuntimeError(f"FFmpeg falhou com codigo {rc_code}")
    print(f"[RENDER LONGO] CONCLUIDO em {time.time()-t0:.1f}s -> {out_mp4}")


if __name__ == "__main__":
    main()
