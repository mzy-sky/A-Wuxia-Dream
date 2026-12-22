#!/usr/bin/env python3
"""Generate the README/cover banner for A Wuxia Dream (1440 x 360)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "cover_1440x360.png"
W, H = 1440, 360

FONT_CALLI = ROOT / "assets" / "fonts" / "MaShanZheng.ttf"
FONT_PIXEL = ROOT / "assets" / "fonts" / "FusionPixel12.ttf"
TITLE_BG = ROOT / "assets" / "art" / "backgrounds" / "title.png"

GOLD_TOP = (250, 228, 168)
GOLD_BOTTOM = (201, 153, 76)
PARCHMENT = (236, 225, 202)
MIST = (176, 190, 183)
JADE = (148, 207, 187)
DIM = (128, 136, 132)


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size=size)


def vgrad(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    im = Image.new("RGB", (w, h))
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        ImageDraw.Draw(im).line([(0, y), (w, y)], fill=c)
    return im


def text_bbox(text: str, f: ImageFont.FreeTypeFont) -> tuple[int, int, int, int]:
    return f.getbbox(text)


def paste_text(base: Image.Image, xy: tuple[int, int], text: str, f: ImageFont.FreeTypeFont,
               fill: tuple[int, int, int] | tuple[int, int, int, int],
               stroke: int = 0, stroke_fill: tuple[int, int, int, int] = (5, 8, 12, 230)) -> None:
    d = ImageDraw.Draw(base)
    bb = text_bbox(text, f)
    x, y = xy[0] - bb[0], xy[1] - bb[1]
    if stroke:
        d.text((x, y), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    else:
        d.text((x, y), text, font=f, fill=fill)


def paste_gradient_text(base: Image.Image, xy: tuple[int, int], text: str, f: ImageFont.FreeTypeFont,
                        top: tuple[int, int, int] = GOLD_TOP, bottom: tuple[int, int, int] = GOLD_BOTTOM,
                        stroke: int = 3) -> tuple[int, int]:
    bb = text_bbox(text, f)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((-bb[0], -bb[1]), text, font=f, fill=255)
    layer = vgrad((w, h), top, bottom).convert("RGBA")
    layer.putalpha(mask)
    if stroke:
        shadow = Image.new("RGBA", (w + stroke * 2 + 8, h + stroke * 2 + 8), (0, 0, 0, 0))
        shmask = Image.new("L", (w + stroke * 2 + 8, h + stroke * 2 + 8), 0)
        ImageDraw.Draw(shmask).text((stroke + 4 - bb[0], stroke + 4 - bb[1]), text, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
        shmask = shmask.filter(ImageFilter.GaussianBlur(1.6))
        shadow.putalpha(shmask.point(lambda p: int(p * 0.78)))
        base.alpha_composite(shadow, (xy[0] - stroke - 4, xy[1] - stroke - 2))
    base.alpha_composite(layer, xy)
    return w, h


def paste_icon(base: Image.Image, name: str, xy: tuple[int, int], size: int = 28) -> None:
    ic = Image.open(ROOT / "assets" / "art" / "ui" / (name + ".png")).convert("RGBA")
    ic = ic.resize((size, size), Image.Resampling.LANCZOS)
    base.alpha_composite(ic, xy)


def chip(base: Image.Image, x: int, y: int, icon: str, text: str, fname: str, color: tuple[int, int, int], bg_alpha: int = 112) -> int:
    f = font(FONT_PIXEL if fname == "pixel" else FONT_CALLI, 19 if fname == "pixel" else 27)
    tw = int(f.getlength(text))
    w = 34 + tw + 14
    d = ImageDraw.Draw(base)
    d.rounded_rectangle([x, y, x + w, y + 32], radius=6, fill=(8, 18, 23, bg_alpha), outline=(92, 77, 45, 210), width=1)
    paste_icon(base, icon, (x + 5, y + 2), 28)
    paste_text(base, (x + 39, y + 7), text, f, color)
    return w


def build() -> Image.Image:
    title = Image.open(TITLE_BG).convert("RGB")
    # Left: original star-field alone. Right: full title art at half scale (full moon + swordsman).
    base = Image.new("RGBA", (W, H), (8, 11, 17, 255))
    base.alpha_composite(title.crop((0, 0, 800, 360)).convert("RGBA"), (0, 0))
    art = title.resize((640, 360), Image.Resampling.LANCZOS).convert("RGBA")
    # Fade the art into the left sky over its first 150px.
    mask = Image.new("L", (640, 1), 255)
    for x in range(0, 240):
        t = x / 239.0
        s = t * t * (3 - 2 * t)
        mask.putpixel((x, 0), int(255 * s))
    mask = mask.resize((640, 360))
    art.putalpha(Image.composite(art.getchannel("A"), Image.new("L", (640, 360), 0), mask))
    base.alpha_composite(art, (800, 0))

    # Readability shade over the left copy block.
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for x in range(0, 900):
        t = x / 900.0
        a = int(120 * ((1 - t) ** 1.6))
        sd.line([(x, 0), (x, H)], fill=(3, 7, 10, a))
    for y in range(250, H):
        a = int(70 * ((y - 250) / 110.0) ** 1.5)
        sd.line([(0, y), (W, y)], fill=(2, 5, 8, a))
    base.alpha_composite(shade)

    # Brand emblem.
    emblem = Image.open(ROOT / "assets" / "art" / "ui" / "brand" / "emblem.png").convert("RGBA")
    emblem = emblem.resize((62, 62), Image.Resampling.LANCZOS)
    base.alpha_composite(emblem, (38, 18))

    # Eyebrow.
    f_eye = font(FONT_PIXEL, 20)
    f_eye2 = font(FONT_PIXEL, 16)
    paste_text(base, (112, 25), "WUXIA DREAM", f_eye, (212, 179, 108, 255))
    paste_text(base, (112, 49), "原创像素武侠卡牌对战  ·  v2.0.0 三骰同袍", f_eye2, MIST)
    # thin rule under eyebrow
    ImageDraw.Draw(base).line([(112, 75), (724, 75)], fill=(101, 83, 48, 220), width=1)

    # Big calligraphy title.
    f_title = font(FONT_CALLI, 126)
    paste_gradient_text(base, (40, 70), "一个武侠梦", f_title)

    # Ink-seal: three dice company.
    sd2 = ImageDraw.Draw(base)
    sd2.rounded_rectangle([670, 91, 730, 172], radius=5, fill=(105, 27, 22, 238), outline=(214, 174, 100, 230), width=2)
    f_seal = font(FONT_CALLI, 28)
    paste_text(base, (682, 97), "三骰", f_seal, (246, 223, 171, 255))
    paste_text(base, (682, 130), "同袍", f_seal, (246, 223, 171, 255))

    # Tagline.
    f_tag = font(FONT_CALLI, 29)
    paste_text(base, (46, 186), "一纸江湖，半盏浮生。", f_tag, (233, 214, 173, 255))
    f_sub = font(FONT_PIXEL, 20)
    paste_text(base, (46, 228), "剑、丹、符，不过一场不愿醒的梦。", f_sub, (203, 190, 161, 255))

    # Feature chips.
    f_chip = font(FONT_PIXEL, 18)
    d = ImageDraw.Draw(base)
    # gold hairline + one-line feature facts
    d.line([(46, 261), (728, 261)], fill=(94, 78, 47, 200), width=1)
    y = 270
    paste_icon(base, "dice", (46, y), 30)
    paste_text(base, (80, y + 5), "三骰同袍 · 局域网联机", f_chip, (244, 220, 165, 255))
    paste_text(base, (330, y + 5), "｜  36 张武学卡牌  ·  3 位命格", f_chip, MIST)
    y2 = 304
    paste_icon(base, "scroll", (46, y2), 28)
    paste_text(base, (80, y2 + 4), "45 条江湖奇遇 · 12 级修炼 · 6 大悬赏", f_chip, MIST)
    paste_text(base, (436, y2 + 4), "·  丹道 / 神兵 / 秘境 / 周目", f_chip, (180, 159, 99, 255))

    # Bottom-left version credit.
    f_foot = font(FONT_PIXEL, 15)
    paste_text(base, (46, 338), "WUXIA DREAM  ·  WINDOWS / ANDROID  ·  GODOT 4.8  ·  MIT 开源", f_foot, DIM)
    return base.convert("RGB")


def main() -> None:
    im = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    im.save(OUT, optimize=True)
    print(f"saved {OUT} {im.size} {OUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
