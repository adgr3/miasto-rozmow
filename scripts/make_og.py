"""Generuje obrazek Open Graph (1200×630) dla panelu Miasto Rozmów.

Wymaga Pillow i fontów systemowych Windows (Georgia, Segoe UI, Consolas).
Użycie: python scripts/make_og.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = Path("C:/Windows/Fonts")

INK = (21, 19, 15)
PAPER = (246, 240, 226)
CARD = (255, 253, 247)
RED = (207, 68, 45)
CORAL = (238, 122, 95)
YELLOW = (242, 182, 50)
MUTED = (106, 97, 83)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def spark(draw: ImageDraw.ImageDraw, cx: float, cy: float, outer: float, inner: float, fill: tuple[int, int, int]) -> None:
    points = []
    for i in range(8):
        angle = -math.pi / 2 + i * math.pi / 4
        radius = outer if i % 2 == 0 else inner
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    draw.polygon(points, fill=fill)


def make() -> Path:
    width, height = 1200, 630
    image = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(image)

    # Delikatna siatka kropek.
    for y in range(18, height, 24):
        for x in range(14, width, 24):
            draw.ellipse((x, y, x + 2, y + 2), fill=(226, 216, 197))

    # Duża poświata.
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse((760, -220, 1420, 440), fill=(242, 182, 50, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    image.paste(glow, (0, 0), glow)
    draw = ImageDraw.Draw(image)

    # Lewa kolumna — typografia.
    draw.text((72, 74), "WARSZAWA I OKOLICE  ·  WSTĘP WOLNY  ·  OPEN SOURCE", font=font("consolab.ttf", 19), fill=RED)

    title_font = font("georgiab.ttf", 140)
    italic_font = font("georgiai.ttf", 150)
    draw.text((68, 128), "Miasto", font=title_font, fill=INK)
    draw.text((112, 266), "Rozmów", font=italic_font, fill=RED)
    title_width = draw.textlength("Rozmów", font=italic_font)
    spark(draw, 112 + title_width + 28, 346, 19, 6, INK)

    subtitle = font("segoeui.ttf", 26)
    draw.text((72, 480), "Darmowe spotkania w Warszawie i okolicach.", font=subtitle, fill=INK)
    draw.text((72, 518), "AI, biznes, NGO i miasto. Wstęp wolny, bez logowania.", font=subtitle, fill=MUTED)

    # Pasek dolny.
    draw.rectangle((72, 578, 700, 580), fill=(210, 199, 179))
    draw.text((72, 592), "miasto-rozmow.pages.dev", font=font("consolab.ttf", 19), fill=INK)

    # Prawa kolumna — przekrzywiony bilet miejski.
    card = Image.new("RGBA", (360, 470), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((6, 6, 354, 452), radius=30, fill=INK + (255,), outline=(60, 54, 45, 255), width=2)
    cd.text((38, 36), "WARSZAWA", font=font("consolab.ttf", 15), fill=(246, 240, 226, 180))
    cd.text((238, 36), "52°13′N 21°00′E", font=font("consolab.ttf", 12), fill=(246, 240, 226, 150))
    spark(cd, 75, 116, 34, 11, YELLOW + (255,))
    cd.text((38, 160), "MIASTO / WYDARZENIA / LUDZIE", font=font("consolab.ttf", 12), fill=YELLOW + (255,))
    cd.text((34, 184), "Miasto", font=font("georgiab.ttf", 56), fill=PAPER + (255,))
    cd.text((50, 238), "Rozmów", font=font("georgiai.ttf", 62), fill=CORAL + (255,))

    # Prosta linia miasta.
    base_y = 408
    cd.rectangle((30, base_y - 14, 62, base_y), fill=(246, 240, 226, 50))
    cd.polygon([(30, base_y - 14), (46, base_y - 28), (62, base_y - 14)], fill=(246, 240, 226, 50))
    cd.rectangle((68, base_y - 24, 112, base_y), fill=(246, 240, 226, 44))
    cd.polygon([(68, base_y - 24), (90, base_y - 40), (112, base_y - 24)], fill=(246, 240, 226, 44))
    cd.rectangle((150, base_y - 50, 234, base_y), fill=(246, 240, 226, 56))
    cd.rectangle((168, base_y - 66, 216, base_y - 50), fill=(246, 240, 226, 56))
    cd.rectangle((184, base_y - 80, 200, base_y - 66), fill=(246, 240, 226, 56))
    cd.rectangle((190, base_y - 98, 194, base_y - 80), fill=(246, 240, 226, 56))
    cd.rectangle((252, base_y - 32, 292, base_y), fill=(246, 240, 226, 46))
    cd.rectangle((300, base_y - 58, 322, base_y), fill=(246, 240, 226, 52))
    cd.line((24, base_y + 10, 336, base_y + 10), fill=YELLOW + (255,), width=4)
    cd.line((38, 422, 322, 422), fill=(246, 240, 226, 40), width=1)
    cd.text((38, 429), "WSTĘP WOLNY", font=font("consolab.ttf", 13), fill=PAPER + (220,))
    cd.text((242, 429), "EDYCJA 2026", font=font("consolab.ttf", 13), fill=PAPER + (220,))

    card = card.rotate(-5, expand=True, resample=Image.Resampling.BICUBIC)
    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.rounded_rectangle((852, 104, 1178, 532), radius=30, fill=(207, 68, 45, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6))
    image.paste(shadow, (0, 0), shadow)
    image.paste(card, (782, 68), card)

    output = ROOT / "site" / "og-image.png"
    image.save(output, "PNG", optimize=True)
    return output


if __name__ == "__main__":
    print(make())
