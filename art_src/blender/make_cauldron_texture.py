# -*- coding: utf-8 -*-
import os, math, random
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'art_src', 'blender', 'cauldron_body_tex.png')

W, H = 1024, 512

def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

GOLD = rgb('e0ad52')
GOLD_HI = rgb('f5d788')
GOLD_DK = rgb('9a6b2c')
INK = rgb('1b120a')
IVORY = rgb('f2dfa9')

def noise(w, h, cw, ch, seed):
    rng = np.random.default_rng(seed)
    small = (rng.random((ch, cw)) * 255).astype(np.uint8)
    im = Image.fromarray(small, 'L').resize((w, h), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0

def draw_spiral(d, x, y, w, h, thick, color, steps=4, shadow=None):
    pts = [(0,0),(1,0),(1,1),(0,1),(0,0.25),(0.75,0.25),(0.75,0.75),(0.25,0.75),(0.25,0.5),(0.5,0.5),(0.5,0.62)]
    pts = [(x + px * w, y + py * h) for px, py in pts]
    if shadow:
        d.line([(a+2, b+2) for a, b in pts], fill=shadow, width=thick, joint='curve')
    d.line(pts, fill=color, width=thick, joint='curve')

def make_texture():
    # ------- base metal field: vertical warm bronze gradient + mottled patina -------
    yy = np.linspace(0, 1, H)[:, None]
    xx = np.linspace(0, 1, W)[None, :]
    bottom = np.array([42, 25, 11], np.float32)
    mid = np.array([104, 63, 25], np.float32)
    top = np.array([126, 79, 32], np.float32)
    t = np.clip(yy * 1.25, 0, 1)
    grad = bottom + (mid - bottom) * np.clip(t * 2, 0, 1)
    grad = np.where(t > 0.5, mid + (top - mid) * ((t - 0.5) * 2), grad)
    img = np.broadcast_to(grad[:, None, :], (H, W, 3)).copy()
    n1 = noise(W, H, 8, 4, 7)
    n2 = noise(W, H, 24, 12, 11)
    n3 = noise(W, H, 64, 32, 23)
    patina = np.clip((n1 * 0.55 + n2 * 0.3 + n3 * 0.15 - 0.52) * 4.0, 0, 1)
    teal = np.array([30, 70, 58], np.float32)
    img = img * (1 - patina[..., None] * 0.55) + teal * patina[..., None] * 0.55
    warm = np.clip((n2 * 0.7 + n3 * 0.3 - 0.58) * 4, 0, 1)
    img = img * (1 - warm[..., None] * 0.35) + np.array([150, 100, 45], np.float32) * warm[..., None] * 0.35
    img += (n3[..., None] - 0.5) * 12
    img = np.clip(img, 0, 255).astype(np.uint8)
    baseim = Image.fromarray(img, 'RGB').convert('RGBA')
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # ------- top meander band (回纹) around the neck -------
    d.rectangle([0, 86, W, 148], fill=(21, 30, 27, 205))
    for i in range(18):
        x0 = i * 57 + 7
        y0 = 96
        tw = 43
        draw_spiral(d, x0, y0, tw, tw - 4, 5, GOLD, shadow=(20, 14, 8, 180))
    for y in (82, 88, 147, 153):
        d.line([(0, y), (W, y)], fill=GOLD_DK, width=2 if y in (82,153) else 4)
    d.line([(0, 150), (W, 150)], fill=(25, 15, 8, 220), width=3)

    # ------- taotie mask (饕餮纹) centered on the front (x=512) -------
    cx = 512
    cy = 256
    # framing lines
    for y in (171, 342):
        d.line([(0, y), (W, y)], fill=(20, 14, 8, 230), width=5)
        d.line([(0, y - 3), (W, y - 3)], fill=GOLD_DK, width=2)
    # left / right side cloud-thunder curls (夔龙纹)
    for sgn in (-1, 1):
        for k, (ox, oy, s) in enumerate([(232, 262, 64), (160, 248, 54), (232, 190, 40), (160, 320, 46)]):
            bx = cx + sgn * ox - s // 2
            by = oy - s // 2
            draw_spiral(d, bx, by, s, s, 6, GOLD, shadow=(20, 14, 8, 180))
    # horns: thick curled hook sweeping up/out from the centre
    for sgn in (-1, 1):
        horn = [(cx + sgn * 34, 196), (cx + sgn * 56, 178), (cx + sgn * 98, 168),
                (cx + sgn * 132, 174), (cx + sgn * 146, 190), (cx + sgn * 136, 206),
                (cx + sgn * 118, 206), (cx + sgn * 112, 194)]
        d.line(horn, fill=(20, 14, 8, 230), width=21, joint='curve')
        d.line(horn, fill=GOLD, width=14, joint='curve')
        d.line(horn, fill=GOLD_HI, width=5, joint='curve')
    # eyebrows
    for sgn in (-1, 1):
        brow = [(cx + sgn * 44, 226), (cx + sgn * 62, 207), (cx + sgn * 98, 199),
                (cx + sgn * 136, 208), (cx + sgn * 152, 226)]
        d.line(brow, fill=(20, 14, 8, 230), width=19, joint='curve')
        d.line(brow, fill=GOLD, width=12, joint='curve')
        d.line([(p[0], p[1] - 4) for p in brow], fill=GOLD_HI, width=3, joint='curve')
    # eyes
    for sgn in (-1, 1):
        ex, ey = cx + sgn * 84, 252
        d.ellipse([ex - 43, ey - 43, ex + 43, ey + 43], fill=(20, 14, 8, 240))
        d.ellipse([ex - 39, ey - 39, ex + 39, ey + 39], fill=GOLD_DK)
        d.ellipse([ex - 32, ey - 32, ex + 32, ey + 32], fill=(30, 20, 11))
        d.ellipse([ex - 24, ey - 24, ex + 24, ey + 24], fill=GOLD)
        d.ellipse([ex - 19, ey - 19, ex + 19, ey + 19], fill=GOLD_HI)
        d.ellipse([ex - 11, ey - 11, ex + 11, ey + 11], fill=INK)
        d.ellipse([ex - 12, ey - 17, ex - 3, ey - 8], fill=IVORY)
        # eye corner lashes / little rays
        for ang in (-38, -8, 22):
            a = math.radians(ang)
            if sgn < 0:
                a = math.pi - a
            x1 = ex + math.cos(a) * 44
            y1 = ey + math.sin(a) * 44
            x2 = ex + math.cos(a) * 60
            y2 = ey + math.sin(a) * 60
            d.line([(x1, y1), (x2, y2)], fill=GOLD_DK, width=5)
    # nose bridge / nostril
    d.polygon([(cx, 204), (cx + 27, 232), (cx + 22, 286), (cx + 34, 301),
               (cx + 13, 310), (cx, 303), (cx - 13, 310), (cx - 34, 301),
               (cx - 22, 286), (cx - 27, 232)], fill=(22, 15, 8, 235))
    d.line([(cx, 215), (cx, 292)], fill=GOLD, width=6)
    d.line([(cx - 18, 297), (cx - 4, 303)], fill=GOLD_HI, width=4)
    d.line([(cx + 18, 297), (cx + 4, 303)], fill=GOLD_HI, width=4)
    # mouth with fangs
    d.line([(cx - 92, 312), (cx - 60, 325), (cx - 20, 331), (cx, 332),
            (cx + 20, 331), (cx + 60, 325), (cx + 92, 312)], fill=(18, 12, 7, 240), width=9, joint='curve')
    for sgn in (-1, 1):
        # long fangs
        fx = cx + sgn * 58
        d.polygon([(fx - 12, 318), (fx + 12, 318), (fx + 3, 354), (fx - 4, 354)], fill=(19, 13, 8, 245))
        d.polygon([(fx - 8, 321), (fx + 8, 321), (fx + 1, 347), (fx - 3, 347)], fill=IVORY)
        # short fangs near the centre
        fx = cx + sgn * 22
        d.polygon([(fx - 8, 326), (fx + 8, 326), (fx + 2, 346), (fx - 2, 346)], fill=IVORY)
    # cheek curls
    for sgn in (-1, 1):
        for (ox, oy, s) in [(158, 300, 40), (206, 316, 34), (140, 342, 30)]:
            x0 = cx + sgn * ox - s // 2
            draw_spiral(d, x0, oy - s // 2, s, s, 5, GOLD)
    # small bead dots around border
    for x in range(24, W, 48):
        d.ellipse([x - 4, 162 - 4, x + 4, 162 + 4], fill=GOLD_HI)
        d.ellipse([x - 4, 352 - 4, x + 4, 352 + 4], fill=GOLD_DK)

    # ------- hanging leaf-blade band (垂叶纹) -------
    for i in range(16):
        lx = i * 64 + 32
        top = 396
        leaf = [(lx - 24, top), (lx - 8, top + 8), (lx + 8, top + 8), (lx + 24, top),
                (lx + 18, top + 34), (lx + 5, top + 70), (lx, top + 80),
                (lx - 5, top + 70), (lx - 18, top + 34)]
        d.polygon(leaf, fill=(26, 19, 12, 235))
        d.line(leaf + [leaf[0]], fill=GOLD_DK, width=4, joint='curve')
        d.line([(lx, top + 14), (lx, top + 62)], fill=GOLD, width=4)
        d.ellipse([lx - 7, top + 22, lx + 7, top + 36], fill=(28, 22, 14, 240))
        d.ellipse([lx - 4, top + 25, lx + 4, top + 33], fill=GOLD)
    for y in (388, 492):
        d.line([(0, y), (W, y)], fill=(20, 14, 8, 225), width=4)
        d.line([(0, y - 4), (W, y - 4)], fill=GOLD_DK, width=2)

    out = Image.alpha_composite(baseim, ov).convert('RGB')
    out.save(OUT, optimize=True)
    print('texture saved', OUT, out.size)

if __name__ == '__main__':
    make_texture()
