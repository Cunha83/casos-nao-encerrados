from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_common as rc

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "ep01-thumbnail.png"


def main():
    W, H = 1280, 720
    canvas = rc.make_dark_archive_bg(W, H, seed=196608, grid_step=80).convert("RGBA")

    # Recorte de jornal estilizado ao fundo (inclinado, baixa opacidade)
    news = rc.make_stylized_newspaper(
        680, 860,
        masthead="DIÁRIO DE ARQUIVO",
        date_line="AGOSTO DE 1966 • NITERÓI",
        headline="MISTÉRIO NO MORRO DO VINTÉM",
        sublines=[
            "Dois técnicos em eletrônica encontrados com máscaras de chumbo.",
            "Bilhete com instruções e hora marcada: 18:30.",
            "Causa das mortes segue indeterminada.",
        ],
        seed=88,
        dark_mode=True,
    ).convert("RGBA")
    news_rot = news.rotate(-4.5, resample=Image.BICUBIC, expand=True)
    # Reduz opacidade do jornal para dar profundidade editorial sem competir com o texto
    na = news_rot.split()[3].point(lambda v: int(v * 0.42))
    news_rot.putalpha(na)
    canvas.paste(news_rot, (520, -90), news_rot)

    # Mascaras de chumbo ilustradas em destaque a direita (duas mascaras visiveis!)
    masks_src = Image.open(rc.ILLUS / "mascaras_duas.png").convert("RGB")
    scale = max(790 / masks_src.width, 540 / masks_src.height)
    mw, mh = int(round(masks_src.width * scale)), int(round(masks_src.height * scale))
    masks = masks_src.resize((mw, mh), Image.LANCZOS)
    masks = ImageEnhance.Contrast(masks).enhance(1.24)
    masks = ImageEnhance.Brightness(masks).enhance(1.08)

    # Mascara de fade suave nas bordas para fundir com o fundo
    mx = np.linspace(0.0, 1.0, mw, dtype=np.float32)[None, :]
    my = np.linspace(0.0, 1.0, mh, dtype=np.float32)[:, None]
    fade_l = np.clip((mx - 0.02) / 0.22, 0.0, 1.0) ** 1.15
    fade_t = np.clip(my / 0.14, 0.0, 1.0)
    fade_b = np.clip((1.0 - my) / 0.14, 0.0, 1.0)
    fade_r = np.clip((1.0 - mx) / 0.06, 0.0, 1.0)
    m_alpha = (fade_l * fade_t * fade_b * fade_r * 255.0).astype(np.uint8)
    masks_rgba = masks.convert("RGBA")
    masks_rgba.putalpha(Image.fromarray(m_alpha, mode="L"))
    canvas.paste(masks_rgba, (W - mw + 20, (H - mh) // 2 + 52), masks_rgba)

    # Gradiente escuro a esquerda para garantir legibilidade brutal do texto amarelo
    grad = np.zeros((H, W, 4), dtype=np.uint8)
    gx = np.linspace(0.0, 1.0, W, dtype=np.float32)
    ga = np.clip((0.50 - gx) / 0.34, 0.0, 1.0) ** 1.25 * 220.0
    grad[:, :, 0] = 8
    grad[:, :, 1] = 7
    grad[:, :, 2] = 5
    grad[:, :, 3] = ga.astype(np.uint8)[None, :]
    canvas = Image.alpha_composite(canvas, Image.fromarray(grad, mode="RGBA"))

    # Camada de texto e selo
    draw = ImageDraw.Draw(canvas)

    # Selo superior esquerdo (amarelo FATO + ano 1966)
    fw_s = rc.draw_seal(draw, 54, 48, "FATO", active=True, scale=1.08)
    draw.rectangle((54 + fw_s + 10, 48, 54 + fw_s + 126, 102), fill=(26, 22, 16), outline=rc.C_SEPIA_MD, width=3)
    draw.text((54 + fw_s + 68, 75), "1966", font=rc.get_font("cond", 32), fill=rc.C_CREAM, anchor="mm")

    # Texto curto e ENORME: "AGUARDAR SINAL"
    f_big = rc.get_font("cond", 142)
    f_sub = rc.get_font("monob", 26)

    # Sombra pesada deslocada
    sh_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh_layer)
    sd.text((62, 166), "AGUARDAR", font=f_big, fill=(0, 0, 0, 235))
    sd.text((62, 308), "SINAL", font=f_big, fill=(0, 0, 0, 235))
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(10))
    canvas = Image.alpha_composite(canvas, sh_layer)

    draw = ImageDraw.Draw(canvas)
    # Faixa editorial ajustada ao comprimento real do texto
    sub_txt = "BILHETE DAS 18:30 • NITERÓI"
    sub_w = int(draw.textlength(sub_txt, font=f_sub))
    draw.rectangle((54, 492, 54 + sub_w + 38, 546), fill=(184, 59, 42, 240))
    draw.text((73, 519), sub_txt, font=f_sub, fill=rc.C_CREAM, anchor="lm")

    # Texto principal em amarelo com contorno preto sutil
    for dx, dy in [(-4, 0), (4, 0), (0, -4), (0, 4), (6, 8)]:
        draw.text((54 + dx, 158 + dy), "AGUARDAR", font=f_big, fill=(10, 8, 6, 255))
        draw.text((54 + dx, 300 + dy), "SINAL", font=f_big, fill=(10, 8, 6, 255))
    draw.text((54, 158), "AGUARDAR", font=f_big, fill=rc.C_YELLOW)
    draw.text((54, 300), "SINAL", font=f_big, fill=rc.C_YELLOW)

    # Assinatura discreta do canal
    draw.line((54, 628, 390, 628), fill=rc.C_SEPIA_MD, width=2)
    draw.text((54, 650), "CASOS NÃO ENCERRADOS", font=rc.get_font("monob", 22), fill=rc.C_SEPIA_LT)

    # Scanlines CRT sutis e vinheta
    crt = Image.open(ROOT / "assets" / "crt_overlay_1920x1080.png").resize((W, H), Image.LANCZOS)
    ca = crt.split()[3].point(lambda v: int(v * 0.55))
    crt.putalpha(ca)
    canvas = Image.alpha_composite(canvas, crt)

    # Moldura fina sepia externa
    d_final = ImageDraw.Draw(canvas)
    d_final.rectangle((0, 0, W - 1, H - 1), outline=rc.C_SEPIA_DK, width=4)

    canvas.convert("RGB").save(OUT, quality=95)
    print(f"THUMBNAIL SALVA: {OUT} ({W}x{H})")


if __name__ == "__main__":
    main()
