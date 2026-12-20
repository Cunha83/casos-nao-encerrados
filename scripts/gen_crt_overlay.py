from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)


def make_crt_overlay(w: int, h: int, out_path: Path, scan_period: float = 5.4, vig_strength: float = 0.42) -> None:
    y = np.arange(h, dtype=np.float32)
    x = np.arange(w, dtype=np.float32)
    # Scanlines horizontais sutis estilo Editorial Archival CRT
    scan = 0.5 - 0.5 * np.cos(2.0 * np.pi * y / scan_period)
    scan_alpha = (scan * 36.0)[:, None]  # max ~14% opacidade nas linhas

    # Vinheta quente/escura nas bordas
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.52)
    ny = (yy - h * 0.5) / (h * 0.52)
    dist = np.sqrt(nx * nx + ny * ny)
    vig = np.clip((dist - 0.42) / 0.85, 0.0, 1.0) ** 1.65
    vig_alpha = vig * (255.0 * vig_strength)

    # Borda sutil de tubo CRT (frame bem escuro nas quinas)
    alpha = np.clip(scan_alpha + vig_alpha, 0, 220).astype(np.uint8)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, 0] = 8
    rgba[:, :, 1] = 6
    rgba[:, :, 2] = 4
    rgba[:, :, 3] = alpha

    Image.fromarray(rgba, mode="RGBA").save(out_path)
    print(f"CRT OVERLAY: {out_path} ({w}x{h})")


if __name__ == "__main__":
    make_crt_overlay(1920, 1080, ASSETS / "crt_overlay_1920x1080.png", scan_period=5.4, vig_strength=0.45)
    make_crt_overlay(1080, 1920, ASSETS / "crt_overlay_1080x1920.png", scan_period=5.4, vig_strength=0.42)
