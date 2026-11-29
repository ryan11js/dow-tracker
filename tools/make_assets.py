"""Build the app's image assets.

    python tools/make_assets.py

1. Downloads the Heritage Capital logo and recolors it for the dark theme
   (transparent background, light text, brighter swooshes).
   -> assets/heritage_wordmark.png, assets/heritage_mark.png
2. Draws the DowTracker app logo.
   -> assets/app_logo.png, assets/app.ico
"""
from __future__ import annotations

import colorsys
import io
import os
import sys

import requests
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
ASSETS = os.path.join(ROOT, "assets")
LOGO_URL = "https://investfortomorrow.com/wp-content/uploads/2020/06/logo.png"

TEXT_RGB = (236, 236, 240)


# ------------------------------------------------------------------ Heritage logo
def color_to_alpha(px):
    """Remove a white background: p = a*fg + (1-a)*white  ->  (fg, a)."""
    r, g, b = px[:3]
    a = max(255 - r, 255 - g, 255 - b) / 255.0
    if a <= 0.0:
        return (0, 0, 0), 0.0
    fg = tuple(max(0, min(255, round((c - (1 - a) * 255) / a))) for c in (r, g, b))
    return fg, a


def recolor(fg):
    """Dark neutral text -> light text; navy/green swooshes -> brighter, same hue."""
    if max(fg) - min(fg) < 40:  # black / grey text (low chroma)
        return TEXT_RGB
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in fg))
    if 0.15 < h < 0.45:  # green
        s, v = 0.52, 0.80
    else:  # navy / blue -> periwinkle that sits next to the UI accent
        h, s, v = 0.64, 0.50, 1.0
    return tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, s, v))


def build_heritage(src: Image.Image) -> tuple[Image.Image, Image.Image]:
    src = src.convert("RGBA")
    w, h = src.size
    out = Image.new("RGBA", src.size, (0, 0, 0, 0))
    sp, op = src.load(), out.load()
    swoosh_right = 0
    for y in range(h):
        for x in range(w):
            fg, a = color_to_alpha(sp[x, y])
            if a < 0.04:
                continue
            col = recolor(fg)
            op[x, y] = (*col, round(a * 255))
            if col != TEXT_RGB and a > 0.3:
                swoosh_right = max(swoosh_right, x)

    wordmark = out.crop(out.getbbox())
    mark = out.crop((0, 0, swoosh_right + 3, h))
    mark = mark.crop(mark.getbbox())
    return wordmark, mark


# ------------------------------------------------------------------ App logo
def vgradient(size, top, bottom):
    g = Image.new("RGBA", (1, size))
    for y in range(size):
        t = y / (size - 1)
        g.putpixel((0, y), tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))
    return g.resize((size, size))


def build_app_logo(size=1024) -> Image.Image:
    S = size * 4  # supersample for smooth edges
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # 1) badge: rounded square with a dark vertical gradient + hairline border
    pad = int(S * 0.03)
    radius = int(S * 0.22)
    box = (pad, pad, S - pad, S - pad)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius, fill=255)
    canvas.paste(vgradient(S, (46, 50, 64), (22, 23, 28)), (0, 0), mask)

    # 2) three rising high-to-low range bars: (center x, high, low) as fractions
    blue, green = (120, 160, 255), (76, 195, 138)
    bars = [(0.29, 0.47, 0.79), (0.50, 0.34, 0.66), (0.71, 0.21, 0.53)]
    width = int(S * 0.12)

    def draw_bars(layer: Image.Image, alpha: int) -> None:
        dd = ImageDraw.Draw(layer)
        for i, (cx, hi, lo) in enumerate(bars):
            c = (green if i == len(bars) - 1 else blue) + (alpha,)
            x, r = int(S * cx), width // 2
            dd.rounded_rectangle((x - r, int(S * hi), x + r, int(S * lo)), r, fill=c)

    # soft glow under the bars, clipped to the badge
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw_bars(glow, 120)
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.035))
    glow.putalpha(Image.composite(glow.getchannel("A"), Image.new("L", (S, S), 0), mask))
    canvas = Image.alpha_composite(canvas, glow)

    bars_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw_bars(bars_layer, 255)
    canvas = Image.alpha_composite(canvas, bars_layer)

    ImageDraw.Draw(canvas).rounded_rectangle(box, radius, outline=(255, 255, 255, 30), width=int(S * 0.006))
    return canvas.resize((size, size), Image.LANCZOS)


def main() -> None:
    os.makedirs(ASSETS, exist_ok=True)
    src_path = sys.argv[1] if len(sys.argv) > 1 else None
    if src_path:
        src = Image.open(src_path)
    else:
        r = requests.get(LOGO_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        r.raise_for_status()
        src = Image.open(io.BytesIO(r.content))

    wordmark, mark = build_heritage(src)
    wordmark.save(os.path.join(ASSETS, "heritage_wordmark.png"))
    mark.save(os.path.join(ASSETS, "heritage_mark.png"))

    logo = build_app_logo(1024)
    logo.save(os.path.join(ASSETS, "app_logo.png"))
    logo.save(
        os.path.join(ASSETS, "app.ico"),
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("Wrote:", ", ".join(sorted(os.listdir(ASSETS))))


if __name__ == "__main__":
    main()
