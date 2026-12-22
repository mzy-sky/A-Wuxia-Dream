#!/usr/bin/env python3
"""Generate the centered 1440 x 360 cover for A Wuxia Dream."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "cover_1440x360.png"
W, H = 1440, 360

FONT_CALLI = ROOT / "assets" / "fonts" / "MaShanZheng.ttf"
FONT_PIXEL = ROOT / "assets" / "fonts" / "FusionPixel12.ttf"
LAN_BG = ROOT / "assets" / "art" / "backgrounds" / "lan.png"
EMBLEM = ROOT / "assets" / "art" / "ui" / "brand" / "emblem.png"

GOLD_TOP = (250, 228, 168)
GOLD_BOTTOM = (203, 156, 80)
GOLD = (216, 182, 111, 255)
PARCHMENT = (237, 225, 200, 255)
MIST = (190, 202, 193, 255)
DIM = (142, 150, 143, 255)


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size=size)


def vgrad(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return im


def paste_gradient_text(base: Image.Image, xy: tuple[int, int], text: str, f: ImageFont.FreeTypeFont,
                        top: tuple[int, int, int] = GOLD_TOP, bottom: tuple[int, int, int] = GOLD_BOTTOM,
                        stroke: int = 3) -> tuple[int, int]:
    bb = f.getbbox(text)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((-bb[0], -bb[1]), text, font=f, fill=255)
    layer = vgrad((w, h), top, bottom).convert("RGBA")
    layer.putalpha(mask)
    if stroke:
        pad = stroke + 6
        shmask = Image.new("L", (w + pad * 2, h + pad * 2), 0)
        ImageDraw.Draw(shmask).text((pad - bb[0], pad - bb[1]), text, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
        shmask = shmask.filter(ImageFilter.GaussianBlur(1.6))
        shadow = Image.new("RGBA", shmask.size, (0, 0, 0, 0))
        shadow.putalpha(shmask.point(lambda p: int(p * 0.78)))
        base.alpha_composite(shadow, (xy[0] - pad, xy[1] - pad + 2))
    base.alpha_composite(layer, xy)
    return w, h


def centered_text(draw: ImageDraw.ImageDraw, y: int, text: str, f: ImageFont.FreeTypeFont,
                  fill: tuple[int, int, int, int], stroke: int = 0,
                  stroke_fill: tuple[int, int, int, int] = (5, 8, 12, 230)) -> tuple[int, int, int, int]:
    bb = f.getbbox(text)
    w = bb[2] - bb[0]
    x = (W - w) // 2 - bb[0]
    draw.text((x, y - bb[1]), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return (x + bb[0], y, w, bb[3] - bb[1])


def build() -> Image.Image:
    # The LAN courtyard is already a symmetrical, centred face-off: moon above, two swords below.
    # Scale it to width and take the band that shows the full moon and both silhouettes.
    bg = Image.open(LAN_BG).convert("RGB").resize((W, 810), Image.Resampling.LANCZOS).crop((0, 150, W, 510)).convert("RGBA")

    # Darken the art so the centred lettering reads clearly; darker near the footer.
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(H):
        t = max(0.0, (y - 245) / 115.0)
        a = int(118 + 25 * (y / H) + 90 * t ** 1.5)
        sd.line([(0, y), (W, y)], fill=(3, 7, 10, min(235, a)))
    bg.alpha_composite(shade)
    d = ImageDraw.Draw(bg)

    # Top brand row: emblem + wordmark, centred as a single row.
    f_eye = font(FONT_PIXEL, 18)
    eye_text = "WUXIA DREAM  ·  原创像素武侠卡牌对战  ·  v2.0.0 三骰同袍"
    tw = int(f_eye.getlength(eye_text))
    icon = Image.open(EMBLEM).convert("RGBA").resize((38, 38), Image.Resampling.LANCZOS)
    gap = 12
    start_x = (W - (38 + gap + tw)) // 2
    bg.alpha_composite(icon, (start_x, 14))
    d.text((start_x + 38 + gap, 22), eye_text, font=f_eye, fill=GOLD, stroke_width=1, stroke_fill=(4, 7, 10, 230))

    # Centred calligraphy title.
    f_title = font(FONT_CALLI, 118)
    bb = f_title.getbbox("一个武侠梦")
    tw_title = bb[2] - bb[0]
    paste_gradient_text(bg, ((W - tw_title) // 2, 55), "一个武侠梦", f_title)
    d = ImageDraw.Draw(bg)

    # Centred tagline + feature facts.
    centered_text(d, 181, "一纸江湖，半盏浮生。  剑、丹、符，不过一场不愿醒的梦。", font(FONT_PIXEL, 21), PARCHMENT, 2)
    centered_text(d, 224, "三骰同袍 · 局域网联机   |   36 张武学卡牌  ·  3 位命格  ·  6 大悬赏  ·  12 级修炼  ·  45 条奇遇", font(FONT_PIXEL, 18), MIST, 2)
    centered_text(d, 263, "丹道 · 穴窍 · 百炼工坊 · 江湖商肆 · 每周四秘境 · 无上限周目", font(FONT_PIXEL, 17), (196, 175, 124, 255), 2)

    # Footer.
    centered_text(d, 319, "WUXIA DREAM  ·  v2.0.0  ·  WINDOWS / ANDROID  ·  GODOT 4.8  ·  MIT 开源", font(FONT_PIXEL, 15), (166, 172, 160, 255), 1)
    return bg.convert("RGB")


def main() -> None:
    im = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    im.save(OUT, optimize=True)
    print(f"saved {OUT} {im.size} {OUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
