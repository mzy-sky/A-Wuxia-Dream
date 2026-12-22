#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《一个武侠梦》 物品 / UI / 丹炉 / 特效 像素美术生成器

用法：
  python tools/art_items.py all              # 生成全部（若找到 Blender 会依次渲染丹炉）
  python tools/art_items.py pills            # 13 个丹药 96x96
  python tools/art_items.py ingredients      # 12 个药材 64x64
  python tools/art_items.py ui               # 29 个 UI 图标 32x32
  python tools/art_items.py fx               # slash / petal / ember
  python tools/art_items.py cauldron-texture # 丹炉纹饰贴图 -> art_src/blender/
  python tools/art_items.py cauldron-post    # 像素化 Blender 渲染 -> big_cauldron.png
  python tools/art_items.py preview          # docs/art_items_preview.png 联系表
  python tools/art_items.py all              # 以上全部（自动调用 Blender，可用 --no-blender 跳过）

所有素材均为程序化原创绘制，不使用任何外部商业图片。
"""
from __future__ import annotations

import argparse
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets" / "art"
PILL_DIR = ASSETS / "items" / "pills"
ING_DIR = ASSETS / "items" / "ingredients"
UI_DIR = ASSETS / "ui"
FX_DIR = ASSETS / "fx"
ART_SRC = ROOT / "art_src" / "blender"
DOCS = ROOT / "docs"
BLENDER_DEFAULT = ""  # override with the BLENDER environment variable or --blender <path>

# ---------------------------------------------------------------------------
# small colour / raster helpers (all canvases are float-free uint8 HxWx4 RGBA)
# ---------------------------------------------------------------------------

BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0
INK = (10, 12, 18)


def hx(s: str):
    s = s.lstrip("#")
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def to_col(c):
    return hx(c) if isinstance(c, str) else np.asarray(c, np.float32)


def bayer(h, w):
    return np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]


def blank(w, h):
    return np.zeros((h, w, 4), dtype=np.uint8)


def over(dst, src):
    """Alpha-composite src over dst in-place (straight alpha)."""
    a = src[..., 3:4].astype(np.float32) / 255.0
    da = dst[..., 3:4].astype(np.float32) / 255.0
    oa = a + da * (1.0 - a)
    safe = np.clip(oa, 1e-6, 1.0)
    rgb = (src[..., :3].astype(np.float32) * a + dst[..., :3].astype(np.float32) * da * (1.0 - a)) / safe
    dst[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    dst[..., 3] = np.clip(oa[..., 0] * 255.0, 0, 255).astype(np.uint8)
    return dst


def blend_px(dst, x, y, color, alpha=255):
    x = int(round(x)); y = int(round(y))
    h, w = dst.shape[:2]
    if not (0 <= x < w and 0 <= y < h) or alpha <= 0:
        return
    a = alpha / 255.0
    da = dst[y, x, 3] / 255.0
    oa = a + da * (1 - a)
    if oa <= 0:
        return
    dst[y, x, :3] = np.clip((to_col(color) * a + dst[y, x, :3].astype(np.float32) * da * (1 - a)) / oa, 0, 255).astype(np.uint8)
    dst[y, x, 3] = int(round(oa * 255))


def fill_mask(dst, mask, color, alpha=255):
    if mask is None or not mask.any():
        return
    c = to_col(color)
    if alpha >= 255:
        dst[mask, :3] = c.astype(np.uint8)
        dst[mask, 3] = 255
        return
    a = alpha / 255.0
    da = dst[mask, 3].astype(np.float32) / 255.0
    oa = a + da * (1 - a)
    safe = np.clip(oa, 1e-6, 1.0)
    rgb = (c[None, :] * a + dst[mask, :3].astype(np.float32) * da[:, None] * (1 - a)) / safe[:, None]
    dst[mask, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    dst[mask, 3] = np.clip(oa * 255, 0, 255).astype(np.uint8)


def darken_mask(dst, mask, factor):
    dst[mask, :3] = np.clip(dst[mask, :3].astype(np.float32) * factor, 0, 255).astype(np.uint8)


def tint_mask(dst, mask, color, amount):
    if not mask.any():
        return
    c = to_col(color)
    dst[mask, :3] = np.clip(dst[mask, :3].astype(np.float32) * (1 - amount) + c * amount, 0, 255).astype(np.uint8)


def dilate(mask, r=1, eight=True):
    h, w = mask.shape
    out = np.zeros_like(mask)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx == 0 and dy == 0:
                continue
            if not eight and abs(dx) + abs(dy) > r:
                continue
            if dx * dx + dy * dy > r * r + (1 if eight else 0):
                continue
            out[max(0, dy):min(h, h + dy), max(0, dx):min(w, w + dx)] |= mask[max(0, -dy):min(h, h - dy), max(0, -dx):min(w, w - dx)]
    return out


def erode(mask, r=1):
    return ~dilate(~mask, r, eight=True)


def m_ellipse(h, w, cx, cy, rx, ry, rot=0.0):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = xx + 0.5 - cx
    dy = yy + 0.5 - cy
    if rot:
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        xr = dx * c + dy * s
        yr = -dx * s + dy * c
    else:
        xr, yr = dx, dy
    return (xr / rx) ** 2 + (yr / ry) ** 2 <= 1.0


def m_disc(h, w, cx, cy, r):
    return m_ellipse(h, w, cx, cy, r, r)


def m_poly(h, w, pts):
    img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(img).polygon([(float(x), float(y)) for x, y in pts], fill=255)
    return np.asarray(img) > 127


def m_line(h, w, pts, width=1, caps=True):
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    d.line([(float(x), float(y)) for x, y in pts], fill=255, width=max(1, int(round(width))), joint="curve")
    if caps:
        r = max(1.0, width / 2.0)
        for x, y in (pts[0], pts[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return np.asarray(img) > 127


def catmull(ctrl, samples=12):
    if len(ctrl) <= 2:
        out = []
        for i in range(len(ctrl) - 1):
            x0, y0 = ctrl[i]; x1, y1 = ctrl[i + 1]
            for k in range(samples):
                t = k / samples
                out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
        out.append(tuple(ctrl[-1]))
        return out
    pts = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(samples):
            t = k / samples
            t2 = t * t; t3 = t2 * t
            x = 0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(tuple(ctrl[-1]))
    return out


def stamp_path(h, w, path, widths):
    """Rasterise a tapered stroke by stamping discs along a polyline. widths: scalar or list."""
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    n = len(path)
    if np.isscalar(widths):
        widths = [float(widths)] * n
    for i, (x, y) in enumerate(path):
        r = max(0.5, float(widths[i]) / 2.0)
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return np.asarray(img) > 127


def taper_mask(h, w, ctrl, widths, samples=14):
    path = catmull(ctrl, samples)
    ws = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(widths)), list(widths))
    return stamp_path(h, w, path, list(ws))


def ellipse_path(cx, cy, rx, ry, rot=0.0, a0=0.0, a1=360.0, n=100):
    out = []
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        x = math.cos(t) * rx; y = math.sin(t) * ry
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


def ellipse_ring_mask(h, w, cx, cy, rx, ry, rot=0.0, thick=1.5, a0=0.0, a1=360.0, n=120):
    pts = ellipse_path(cx, cy, rx, ry, rot, a0, a1, n)
    return stamp_path(h, w, pts, thick)


def glow_layer(h, w, cx, cy, rx, ry, color, peak=110, levels=5, power=2.2):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2)
    t = np.clip(1.0 - d, 0, 1) ** power
    a = t * (peak / 255.0)
    b = bayer(h, w)
    aq = np.clip(np.floor(a * levels + b) / levels, 0, 1)
    layer = np.zeros((h, w, 4), np.uint8)
    m = aq > 0
    col = hx(color) if isinstance(color, str) else np.asarray(color, np.float32)
    layer[m, :3] = col.astype(np.uint8)
    layer[m, 3] = (aq[m] * 255).astype(np.uint8)
    return layer


def add_glow(dst, cx, cy, rx, ry, color, peak=110, levels=5, power=2.2):
    over(dst, glow_layer(dst.shape[1], dst.shape[0], cx, cy, rx, ry, color, peak, levels, power))
    return dst


def sparkle(dst, cx, cy, size=3, color="fff4c6", core="fffff2", alpha=255):
    cx = int(round(cx)); cy = int(round(cy))
    c = hx(color) if isinstance(color, str) else np.array(color, np.float32)
    cc = hx(core) if isinstance(core, str) else np.array(core, np.float32)
    for d in range(1, size + 1):
        a = int(alpha * (1 - d / (size + 1.4)) ** 0.8)
        for (x, y) in [(cx + d, cy), (cx - d, cy), (cx, cy + d), (cx, cy - d)]:
            blend_px(dst, x, y, c, a)
    for (x, y) in [(cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)]:
        blend_px(dst, x, y, cc, alpha)
    if size >= 3:
        for (x, y) in [(cx - 1, cy - 1), (cx + 2, cy - 1), (cx - 1, cy + 2), (cx + 2, cy + 2)]:
            blend_px(dst, x, y, c, int(alpha * 0.45))


def dot_glow(dst, x, y, color, alpha=255, r=1):
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r + (1 if r > 1 else 0):
                blend_px(dst, x + dx, y + dy, color, alpha if (dx == 0 and dy == 0) else max(40, alpha // 2))


def orb_geo(h, w, cx, cy, rx, ry, light=(-0.5, -0.62, 0.62)):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx + 0.5 - cx) / rx
    dy = (yy + 0.5 - cy) / ry
    r2 = dx * dx + dy * dy
    mask = r2 <= 1.0
    nz = np.sqrt(np.clip(1 - r2, 0, 1))
    L = np.array(light, np.float32); L = L / np.linalg.norm(L)
    lum = dx * L[0] + dy * L[1] + nz * L[2]
    t = np.clip((lum + 0.30) / 1.28, 0, 1)
    return dict(dx=dx, dy=dy, r2=r2, mask=mask, nz=nz, t=t)


def orb_ramp(h, w, geo, ramp, dither=True):
    """Map continuous light t through the colour ramp with a 4x4 ordered dither."""
    cols = np.array([hx(c) if isinstance(c, str) else np.array(c, np.float32) for c in ramp], np.float32)
    n = len(cols)
    t = geo["t"]
    f = t * (n - 1)
    i = np.floor(f).astype(np.int32)
    frac = f - i
    if dither:
        b = bayer(h, w)
        idx = np.clip(i + (frac > b), 0, n - 1)
    else:
        idx = np.clip(np.round(f).astype(np.int32), 0, n - 1)
    return cols[idx]


def draw_orb(dst, cx, cy, rx, ry, ramp, *, light=(-0.5, -0.62, 0.62), outline=None,
             rim=None, rim_dir=(0.7, 0.65), rim_peak=0.7, spec=None,
             spec_pos=(-0.31, -0.38), spec_size=(0.25, 0.14), dither=True, geo=None):
    """Shaded pixel-art sphere with dither, specular, rim light and 1px outline.

    Returns the geometry dict so callers can overlay patterns inside the orb mask.
    """
    h, w = dst.shape[:2]
    if geo is None:
        geo = orb_geo(h, w, cx, cy, rx, ry, light)
    mask = geo["mask"]
    col = orb_ramp(h, w, geo, ramp, dither)
    out = np.zeros((h, w, 4), np.uint8)
    out[mask, :3] = np.clip(col[mask], 0, 255).astype(np.uint8)
    out[mask, 3] = 255

    # (optional) darker terminator band on the shadow side to add volume
    b = bayer(h, w)

    # rim light from the opposite (lower right) side
    if rim is not None:
        rdx, rdy = rim_dir
        ln = math.hypot(rdx, rdy); rdx /= ln; rdy /= ln
        align = geo["dx"] * rdx + geo["dy"] * rdy
        band = np.clip((geo["r2"] - 0.60) / 0.40, 0, 1) ** 1.2 * np.clip(align, 0, 1) ** 1.4
        aq = np.clip(np.floor(band * rim_peak * 4 + b) / 4.0, 0, 1)
        rc = hx(rim) if isinstance(rim, str) else np.array(rim, np.float32)
        m = mask & (aq > 0)
        rr = out[m, :3].astype(np.float32) * (1 - aq[m, None]) + rc * aq[m, None]
        out[m, :3] = np.clip(rr, 0, 255).astype(np.uint8)

    # specular highlights
    if spec is not False:
        sc = spec if spec is not None else ramp[-1]
        sc1 = hx(sc) if isinstance(sc, str) else np.array(sc, np.float32)
        sc2 = hx("fffff0") if isinstance(sc, str) else np.array(sc, np.float32)
        sx = cx + spec_pos[0] * rx
        sy = cy + spec_pos[1] * ry
        e1 = m_ellipse(h, w, sx, sy, spec_size[0] * rx, spec_size[1] * ry, -28)
        e2 = m_ellipse(h, w, sx - 0.5, sy - 0.6, spec_size[0] * rx * 0.58, spec_size[1] * ry * 0.55, -28)
        out[e1 & mask, :3] = sc1.astype(np.uint8)
        out[e2 & mask, :3] = sc2.astype(np.uint8)
        # small secondary glint
        e3 = m_ellipse(h, w, cx - 0.52 * rx, cy - 0.12 * ry, 0.065 * rx, 0.06 * ry)
        out[e3 & mask, :3] = sc2.astype(np.uint8)

    # 1px outline around silhouette
    ol = dilate(mask, 1, True) & ~mask
    olc = to_col(outline) if outline is not None else hx("080a0f")
    if outline is None:
        olc = np.clip(hx(ramp[0]) * 0.62, 0, 255)
    out[ol, :3] = olc.astype(np.uint8)
    out[ol, 3] = 255

    over(dst, out)
    return geo


# ---------------------------------------------------------------------------
# path / leaf / petal helpers
# ---------------------------------------------------------------------------

def leaf_path(p0, p1, halfw, curve=0.0, n=22):
    x0, y0 = p0; x1, y1 = p1
    dx = x1 - x0; dy = y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    path, widths = [], []
    for i in range(n + 1):
        t = i / n
        off = curve * math.sin(math.pi * t)
        path.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
        widths.append(max(0.8, halfw * 2.0 * (math.sin(math.pi * t) ** 0.82) * (1 - 0.28 * t)))
    return path, widths


def gradient_path_fill(dst, path, widths, ramp, outline=INK, outline_r=1):
    """Fill a stamped path with a dithered gradient along its length."""
    h, w = dst.shape[:2]
    m = stamp_path(h, w, path, widths)
    if outline is not None:
        fill_mask(dst, dilate(m, outline_r) & ~m, outline)
    tmap = np.full((h, w), -1.0, np.float32)
    n = len(path)
    for i, (x, y) in enumerate(path):
        rr = max(1.0, widths[i] / 2.0) + 1.0
        x0 = max(0, int(x - rr)); x1 = min(w, int(x + rr) + 2)
        y0 = max(0, int(y - rr)); y1 = min(h, int(y + rr) + 2)
        if x1 <= x0 or y1 <= y0:
            continue
        ys, xs = np.mgrid[y0:y1, x0:x1]
        inside = (xs + 0.5 - x) ** 2 + (ys + 0.5 - y) ** 2 <= (max(0.5, widths[i] / 2.0)) ** 2
        tmap[y0:y1, x0:x1][inside] = i / max(1, n - 1)
    cols = np.array([hx(c) if isinstance(c, str) else np.array(c, np.float32) for c in ramp], np.float32)
    nn = len(cols)
    f = np.clip(tmap, 0, 1) * (nn - 1)
    i0 = np.clip(np.floor(f).astype(np.int32), 0, nn - 2)
    frac = f - i0
    idx = np.clip(i0 + (frac > bayer(h, w)), 0, nn - 1)
    rr = cols[idx]
    dst[m, :3] = rr[m].astype(np.uint8)
    dst[m, 3] = 255
    return m


def draw_tube(dst, ctrl, widths, ramp, outline=INK, vein=None, vein_w=1.2, samples=12):
    path = catmull(ctrl, samples)
    ws = list(np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(widths)), list(widths)))
    m = gradient_path_fill(dst, path, ws, ramp, outline=outline)
    if vein is not None:
        a = max(1, int(len(path) * 0.12)); b = max(a + 2, int(len(path) * 0.88))
        vm = stamp_path(dst.shape[1], dst.shape[0], path[a:b], max(1.0, vein_w)) & m
        tint_mask(dst, vm, vein, 0.72)
    return m, path


def draw_leaf(dst, p0, p1, halfw, curve=0.0, ramp=None, outline=INK, vein=None, n=22):
    path, widths = leaf_path(p0, p1, halfw, curve, n)
    m = gradient_path_fill(dst, path, widths, ramp, outline=outline)
    if vein is not None:
        vm = stamp_path(dst.shape[1], dst.shape[0], path[2:-2], max(1.0, halfw * 0.16)) & m
        tint_mask(dst, vm, vein, 0.65)
    return m, path


def draw_drop(dst, cx, cy, r, base="7fd7e3", hi="e8fdfc", dark="15485d", outline=INK):
    h, w = dst.shape[:2]
    m = m_ellipse(h, w, cx, cy + 0.28 * r, 0.68 * r, 0.68 * r)
    m |= m_poly(h, w, [(cx - 0.48 * r, cy + 0.16 * r), (cx, cy - 0.95 * r), (cx + 0.48 * r, cy + 0.16 * r)])
    fill_mask(dst, dilate(m, 1) & ~m, outline)
    fill_mask(dst, m, base)
    hm = m & m_ellipse(h, w, cx - 0.22 * r, cy + 0.12 * r, 0.26 * r, 0.34 * r)
    fill_mask(dst, hm, hi)
    sm = m & m_ellipse(h, w, cx + 0.24 * r, cy + 0.62 * r, 0.45 * r, 0.33 * r)
    tint_mask(dst, sm, dark, 0.62)
    blend_px(dst, cx - 0.26 * r, cy + 0.02 * r, "ffffff", 255)
    return m


def flame_blade_mask(h, w, cx, cy, angle, r0, r1, width, curve=0.0, n=22):
    pts = []
    for i in range(n + 1):
        t = i / n
        th = math.radians(angle + curve * t * t)
        rr = r0 + (r1 - r0) * t
        pts.append((cx + math.cos(th) * rr, cy + math.sin(th) * rr))
    ws = [max(0.8, width * math.sin(math.pi * min(1.0, 0.06 + t * 0.92)) ** 0.72 * (1.0 - 0.30 * t)) for t in [i / n for i in range(n + 1)]]
    return stamp_path(h, w, pts, ws)


def fill_flame_blade(dst, cx, cy, angle, r0, r1, width, curve=0.0, ramp=None,
                     outline="2a0806", glow=None):
    """Flame-shaped blade radiating from (cx,cy); hot at r0, cooling toward tip."""
    h, w = dst.shape[:2]
    m = flame_blade_mask(h, w, cx, cy, angle, r0, r1, width, curve)
    if not m.any():
        return m
    if outline is not None:
        fill_mask(dst, dilate(m, 1) & ~m, outline)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rr = np.sqrt((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2)
    t = np.clip((rr - r0) / max(1.0, r1 - r0), 0, 1)
    cols = np.array([hx(c) for c in ramp], np.float32)
    f = (1.0 - t) * (len(ramp) - 1)
    i0 = np.clip(np.floor(f).astype(np.int32), 0, len(ramp) - 2)
    frac = f - i0
    idx = np.clip(i0 + (frac > bayer(h, w)), 0, len(ramp) - 1)
    dst[m, :3] = cols[idx][m].astype(np.uint8)
    dst[m, 3] = 255
    return m


# ===========================================================================
# 13 PILLS — 96x96
# ===========================================================================

def pill_huichun():
    """回春丹 — 翠绿丹丸，嫩芽与暖光"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 44, 46, 42, "e9b95d", 98, 5, 2.2)
    add_glow(dst, 48, 55, 38, 36, "55bd61", 70, 4, 2.0)
    for rr, a0, a1, al in [(33, 205, 335, 120), (37, 222, 320, 62)]:
        fill_mask(dst, ellipse_ring_mask(h, w, 48, 50, rr, rr, 0, 1.6, a0, a1), "f3d284", al)

    ramp = ["0a2015", "0e3220", "144a2c", "1d683a", "2c8a4b", "45aa5c", "6ac96f", "99e08c", "c9f4b0", "f4ffe0"]
    geo = draw_orb(dst, 48, 54, 24, 24, ramp, rim="f6d585", rim_dir=(0.6, 0.75), rim_peak=0.55,
                   spec="dcf9b4", spec_pos=(-0.34, -0.38), spec_size=(0.24, 0.135), outline="07100b")
    mask = geo["mask"]

    # faint glowing sprout sigil inside the pill
    sig = taper_mask(h, w, [(48, 64), (48, 58), (47, 53)], [4.0, 3.0, 1.5])
    sig |= m_poly(h, w, [(47.5, 56), (40, 50), (37.5, 50.5), (41, 55), (47, 58)])
    sig |= m_poly(h, w, [(48, 55), (55, 48), (58.5, 48), (55, 54), (49, 58)])
    fill_mask(dst, sig & mask, "d6f7b8", 90)
    blend_px(dst, 48, 61, "f3ffd8", 180)

    # glow behind sprout
    add_glow(dst, 48, 20, 22, 16, "ffe9a8", 58, 4, 2.0)

    # sprout: stem then leaves (dark ink outline, green gradient)
    leaf_ramp = ["1c5431", "2b763e", "3e9a4c", "5cbb61", "84d477", "b1e795", "d8f8bb"]
    draw_tube(dst, [(48, 34), (47.5, 29), (46.5, 24), (46.2, 19), (48.8, 15.5)],
              [5.2, 4.8, 4.4, 3.6, 1.8], leaf_ramp, outline="07110b", vein="c9ef9e", vein_w=1.0)
    draw_leaf(dst, (46.5, 24.5), (27, 16.5), 6.2, curve=-2.2, ramp=leaf_ramp,
              outline="07110b", vein="c9ef9e")
    draw_leaf(dst, (47.5, 23), (69, 12.5), 6.8, curve=2.6, ramp=leaf_ramp,
              outline="07110b", vein="c9ef9e")
    draw_leaf(dst, (48.5, 29.5), (63, 30), 4.1, curve=1.4, ramp=leaf_ramp,
              outline="07110b", vein="c9ef9e")

    # warm pollen, sparkles, tiny flower
    for (x, y, r) in [(73, 26, 3), (20, 30, 2), (73, 70, 2), (24, 72, 2), (82, 51, 2)]:
        sparkle(dst, x, y, r, "fff1b8", "fffff0", 245)
    for (x, y) in [(63, 32), (33, 21), (80, 42), (17, 55), (60, 78), (35, 84), (70, 46)]:
        dot_glow(dst, x, y, "ffe7a2", 230, 1)
    for (x, y) in [(31, 70), (70, 32), (78, 60)]:
        blend_px(dst, x, y, "fff3c2", 230)
        blend_px(dst, x + 1, y, "fff3c2", 140)
        blend_px(dst, x, y + 1, "fff3c2", 140)

    return dst


def pill_tiegu():
    """铁骨丹 — 古铜色丹丸，金属护甲纹"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 49, 46, 44, "d8a14b", 102, 5, 2.2)
    add_glow(dst, 48, 51, 36, 36, "f4c66b", 52, 4, 2.0)
    for rr, a0, a1, al in [(32, 208, 332, 110), (36, 222, 318, 56)]:
        fill_mask(dst, ellipse_ring_mask(h, w, 48, 51, rr, rr, 0, 1.7, a0, a1), "f2d084", al)

    ramp = ["150d08", "2a1a0f", "452b17", "623e20", "85582d", "ab763c", "d09b54", "eec578", "ffe7ad"]
    geo = draw_orb(dst, 48, 51, 24, 24, ramp, rim="fff0bd", rim_dir=(0.62, 0.72), rim_peak=0.75,
                   spec="fff0c2", spec_pos=(-0.34, -0.37), spec_size=(0.25, 0.145), outline="0b0705")
    mask = geo["mask"]

    # armor plate seams (curved bands)
    for ym in (40.5, 54.5):
        xs = np.arange(19, 78)
        ys = ym + 6.0 * (1 - ((xs - 48) / 24.0) ** 2)
        pts = list(zip(xs, ys))
        seam = m_line(h, w, pts, 2, caps=False) & mask
        darken_mask(dst, seam, 0.48)
        hi = m_line(h, w, [(x, y + 2) for x, y in pts], 1, caps=False) & mask & ~seam
        tint_mask(dst, hi, "f5d99e", 0.38)
        hi2 = m_line(h, w, [(x, y - 2) for x, y in pts], 1, caps=False) & mask
        tint_mask(dst, hi2, "3b2412", 0.30)

    # vertical centre ridge
    ridge = m_line(h, w, [(48, 28), (48, 46)], 2) & mask
    ridge |= m_line(h, w, [(48, 58), (48, 73)], 2) & mask
    darken_mask(dst, ridge, 0.55)
    r_hi = m_line(h, w, [(47, 29), (47, 45)], 1) & mask & ~ridge
    tint_mask(dst, r_hi, "f7dda2", 0.32)

    # central golden heart-guard boss
    boss_ramp = ["3a250a", "5d3c12", "83581a", "a97624", "c89335", "e4b24c", "f5d174", "ffecad", "fffbe8"]
    draw_orb(dst, 48, 51, 8.0, 8.0, boss_ramp, spec="fff5c8", spec_pos=(-0.32, -0.36),
             spec_size=(0.30, 0.20), outline="150e08", rim="fff0bc", rim_peak=0.5)
    fill_mask(dst, ellipse_ring_mask(h, w, 48, 51, 9.6, 9.6, 0, 1.3), "1d130a", 160)

    # rivets
    for (x, y) in [(33, 46), (63, 46), (33, 59), (63, 59), (48, 35), (48, 67)]:
        fill_mask(dst, m_disc(h, w, x, y, 2.4), "24170d")
        fill_mask(dst, m_disc(h, w, x, y, 1.5), "f7d47c")
        blend_px(dst, x - 1, y - 1, "fff8d4", 255)

    # golden guard-light arcs at the flanks
    for ang, a0, a1 in [(0, 150, 210), (1, -30, 30)]:
        mm = ellipse_ring_mask(h, w, 48, 51, 29.5, 29.5, 0, 2.0, a0, a1)
        fill_mask(dst, mm, "ffe294", 185)

    sparkle(dst, 76, 24, 3, "fff1b8", "fffff0", 245)
    sparkle(dst, 20, 70, 2, "ffe9a2", "fffff0", 235)
    sparkle(dst, 25, 26, 2, "ffe9a2", "fffff0", 225)
    for (x, y) in [(70, 76), (79, 58), (15, 55), (60, 12), (36, 80)]:
        dot_glow(dst, x, y, "ffe6a0", 220, 1)

    return dst


def pill_ningshen():
    """凝神丹 — 青蓝丹丸，凝神光晕与清露"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 49, 47, 45, "58c8dc", 100, 5, 2.2)
    add_glow(dst, 48, 50, 34, 34, "9be8f2", 46, 4, 2.0)

    # 凝神光晕：叠弧
    for k, (rr, al) in enumerate([(30, 150), (33.5, 120), (37, 88), (41, 54)]):
        m = ellipse_ring_mask(h, w, 48, 49, rr, rr, 0, 1.4, 196 - k * 5, 344 + k * 5, 140)
        if k % 2 == 1:
            m &= (np.indices((h, w)).sum(axis=0) // 1) >= 0  # keep
        fill_mask(dst, m, "a9edf4", al)
    for rr, al in [(33, 100), (37, 55)]:
        m = ellipse_ring_mask(h, w, 48, 49, rr, rr, 0, 1.3, 24, 156, 100)
        fill_mask(dst, m, "8edbe8", al)

    ramp = ["071624", "0b2a41", "0f405c", "175d7f", "2583a5", "3fabc5", "6ed3df", "a8edf2", "e4fdfb"]
    geo = draw_orb(dst, 48, 51, 23, 23, ramp, rim="d4fbff", rim_dir=(0.6, 0.74), rim_peak=0.70,
                   spec="dffcfb", spec_pos=(-0.32, -0.38), spec_size=(0.25, 0.135), outline="050d16")
    mask = geo["mask"]

    # 内芯：集中光晕与涟漪
    add_glow(dst, 48, 49, 10, 10, "e8fdff", 55, 4, 2.0)
    for rr, al in [(16, 100), (11, 120)]:
        mm = ellipse_ring_mask(h, w, 48, 49, rr, rr, 0, 1.3, 205, 335, 70) & mask
        tint_mask(dst, mm, "d6fafd", 0.55)
    sparkle(dst, 48, 46, 3, "e8feff", "ffffff", 250)
    blend_px(dst, 48, 46, "ffffff", 255)

    # 清露
    draw_drop(dst, 73, 25, 6.2, "6fcfdf", "e9fefd", "16506a")
    draw_drop(dst, 21, 36, 4.6, "6fcfdf", "e9fefd", "16506a")
    draw_drop(dst, 72, 70, 4.0, "6fcfdf", "e9fefd", "16506a")
    draw_drop(dst, 24, 72, 3.2, "6fcfdf", "e9fefd", "16506a")

    # 凝神星芒
    sparkle(dst, 48, 12, 4, "c9f7fb", "ffffff", 245)
    blend_px(dst, 30, 19, "d8fbff", 210)
    blend_px(dst, 67, 14, "d8fbff", 190)
    blend_px(dst, 83, 48, "a8edf5", 200)
    blend_px(dst, 14, 58, "a8edf5", 170)
    for (x, y) in [(60, 82), (36, 82), (82, 60), (18, 20)]:
        dot_glow(dst, x, y, "9fe9f2", 190, 1)

    return dst


def pill_cuidu():
    """淬毒丹 — 紫黑丹丸，绿色毒烟"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 50, 46, 44, "7650a0", 104, 5, 2.2)
    add_glow(dst, 50, 37, 38, 34, "83c94c", 72, 4, 2.0)

    # toxic smoke (behind orb)
    smoke_ramp = ["2a4526", "3e6b31", "568e39", "76b447", "9bd35a", "c3eb79"]
    draw_tube(dst, [(34, 38), (27, 32), (26, 24), (31, 17), (28, 10), (21, 7)],
              [8.5, 9.5, 8.5, 7.0, 4.5, 1.6], smoke_ramp, outline="0c140d", vein="b8e070", vein_w=1.2)
    draw_tube(dst, [(58, 35), (66, 29), (68, 21), (63, 14), (66, 8), (73, 4)],
              [8.5, 9.5, 8.5, 6.5, 4.0, 1.4], smoke_ramp, outline="0c140d", vein="b8e070", vein_w=1.2)
    draw_tube(dst, [(26, 51), (18, 46), (14, 38), (18, 31)],
              [5.5, 5.0, 4.0, 1.5], smoke_ramp, outline="0c140d")
    draw_tube(dst, [(70, 54), (80, 49), (83, 41), (79, 34)],
              [5.5, 5.0, 4.0, 1.5], smoke_ramp, outline="0c140d")

    # floating toxic bubbles
    for (bx, by, br) in [(72, 31, 3.2), (23, 22, 2.6), (38, 12, 2.2), (62, 13, 2.0), (85, 34, 2.0)]:
        fill_mask(dst, m_disc(h, w, bx, by, br + 1.0), "10200e")
        fill_mask(dst, m_disc(h, w, bx, by, br), "69a942")
        fill_mask(dst, m_disc(h, w, bx - br * 0.3, by - br * 0.3, br * 0.35), "e3f9a4")

    ramp = ["0a0613", "130a22", "1e1235", "2b1c4a", "3a2860", "4d387c", "654f9b", "806bb4", "a38dcd", "cbb8e6"]
    geo = draw_orb(dst, 48, 55, 23, 23, ramp, rim="a7df5f", rim_dir=(0.58, 0.78), rim_peak=0.66,
                   spec="e0d4f5", spec_pos=(-0.33, -0.38), spec_size=(0.24, 0.13), outline="07050e")
    mask = geo["mask"]

    # green cracks glowing from inside
    cracks = [
        [(48, 42), (45, 47), (50, 51), (46, 56), (49, 62), (46, 69)],
        [(50, 51), (56, 48), (60, 52), (66, 50)],
        [(46, 56), (40, 53), (35, 56)],
        [(49, 62), (55, 64), (58, 69)],
        [(45, 47), (39, 45), (36, 41)],
        [(46, 69), (41, 71)],
    ]
    for pts in cracks:
        glowm = m_line(h, w, pts, 4) & mask
        fill_mask(dst, glowm, "8ccf4e", 70)
        core = m_line(h, w, pts, 2) & mask
        fill_mask(dst, core, "d4f57e", 235)
        hi = m_line(h, w, pts, 1) & mask
        fill_mask(dst, hi, "f7ffc2", 255)

    # bubbles on the orb
    for (bx, by, br) in [(40, 61, 2.4), (57, 59, 1.8), (51, 67, 1.6), (42, 48, 1.3)]:
        fill_mask(dst, m_disc(h, w, bx, by, br + 1.0) & mask, "1a102b")
        fill_mask(dst, m_disc(h, w, bx, by, br) & mask, "8bc64e")
        blend_px(dst, bx - 1, by - 1, "edfcae", 255)

    # green poison droplets
    draw_drop(dst, 73, 76, 4.4, "70aa45", "e5f9a1", "1c3a1c")
    draw_drop(dst, 21, 69, 3.2, "70aa45", "e5f9a1", "1c3a1c")

    sparkle(dst, 76, 20, 2, "dcffa1", "ffffff", 235)
    sparkle(dst, 18, 15, 2, "a9e66b", "ffffff", 210)
    for (x, y) in [(64, 81), (32, 84), (86, 55), (11, 50), (55, 6)]:
        dot_glow(dst, x, y, "b4e86e", 205, 1)

    return dst


def pill_lieyang():
    """烈阳丹 — 赤金火丹，火焰纹"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 50, 47, 47, "f2762c", 115, 5, 2.2)
    add_glow(dst, 48, 51, 34, 34, "ffd062", 72, 4, 2.0)

    # flame crown: 15 curved blades, hot near orb -> red tips
    flame_ramp = ["6e1a0e", "a82a15", "d1441c", "ea6425", "f68a2d", "fcb648", "ffe58e", "fff8d2"]
    angles = [-90, -68, -112, -46, -134, -24, -156, -2, -178, 22, 158, 46, 134, 70, 110]
    tips = [45, 42, 42, 38, 38, 32, 32, 28, 28, 25, 25, 22, 22, 19, 19]
    for i, (ang, r1) in enumerate(zip(angles, tips)):
        fill_flame_blade(dst, 48, 52, ang, 15, r1, 13 - (i % 3), curve=14 if ang < 0 else 8,
                         ramp=flame_ramp, outline="2a0806")

    ramp = ["2a0908", "4e100c", "791b11", "a12715", "c73c1d", "e45c24", "f58333", "fbae4e", "ffd988", "fff4cf"]
    geo = draw_orb(dst, 48, 52, 22, 22, ramp, rim="ffe496", rim_dir=(0.62, 0.72), rim_peak=0.75,
                   spec="fff6cc", spec_pos=(-0.33, -0.38), spec_size=(0.25, 0.14), outline="1c0605")
    mask = geo["mask"]

    # glowing inner fire + flame emblem (火焰纹)
    add_glow(dst, 48, 57, 17, 17, "ffe08a", 58, 4, 2.0)
    inner_ramp = ["d2401c", "e86528", "f6872f", "fbb144", "ffd779", "fff3bd", "ffffff"]
    fill_flame_blade(dst, 48, 66, -90, 0, 22, 12, -4, ramp=inner_ramp, outline="7a200c")
    fill_flame_blade(dst, 48, 64, -112, 0, 16, 8, -20, ramp=inner_ramp, outline="7a200c")
    fill_flame_blade(dst, 48, 64, -68, 0, 16, 8, 20, ramp=inner_ramp, outline="7a200c")
    fill_flame_blade(dst, 48, 64, -135, 0, 11, 6, -20, ramp=inner_ramp, outline="7a200c")
    fill_flame_blade(dst, 48, 64, -45, 0, 11, 6, 20, ramp=inner_ramp, outline="7a200c")
    blend_px(dst, 48, 61, "fffce8", 255)

    # embers
    for (x, y, r) in [(75, 21, 3), (19, 27, 2), (82, 66, 2), (17, 68, 2), (60, 86, 2)]:
        sparkle(dst, x, y, r, "ffe38c", "fffbe6", 245)
    for (x, y) in [(66, 12), (28, 22), (83, 41), (12, 46), (72, 78), (30, 82), (58, 8), (38, 4)]:
        dot_glow(dst, x, y, "ffc65d", 235, 1)

    return dst


def pill_qingxin():
    """清心丹 — 冰白丹丸，莲花与清泉"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 46, 46, 43, "84dae7", 100, 5, 2.2)
    add_glow(dst, 48, 48, 30, 30, "e5fbff", 48, 4, 2.0)

    petal_ramp = ["2f5c70", "40788d", "5b96a9", "7eb6c5", "a6d3dc", "c9e9ec", "e9faf8", "ffffff"]
    outline = "06121a"
    # back lotus petals — 8 around the orb
    for ang in [-90, -45, 0, 45, 135, 180, 225, 90]:
        r1 = 37 if ang not in (45, 135) else 36
        p0 = (48 + math.cos(math.radians(ang)) * 5, 49 + math.sin(math.radians(ang)) * 5)
        p1 = (48 + math.cos(math.radians(ang)) * r1, 49 + math.sin(math.radians(ang)) * r1)
        draw_leaf(dst, p0, p1, 9.8, curve=0.0, ramp=petal_ramp, outline=outline,
                  vein="e8fbfb")

    # water ripple behind
    for (rrx, rry, al) in [(29, 6, 140), (35, 8, 90)]:
        mm = ellipse_ring_mask(h, w, 48, 79, rrx, rry, 0, 1.3, 18, 162, 80)
        fill_mask(dst, mm, "9edfe9", al)

    ramp = ["0e202e", "173345", "234c60", "356c82", "5392a5", "7cbbc7", "a8dce2", "d0f1f2", "f2fffe", "ffffff"]
    geo = draw_orb(dst, 48, 47, 21, 21, ramp, rim="f4ffff", rim_dir=(0.6, 0.74), rim_peak=0.72,
                   spec="ffffff", spec_pos=(-0.33, -0.38), spec_size=(0.26, 0.14), outline="06121a")
    mask = geo["mask"]
    # subtle gold heart-light
    add_glow(dst, 48, 48, 9, 9, "ffe9a8", 40, 4, 2.0)
    sparkle(dst, 48, 44, 3, "f2ffff", "ffffff", 240)

    # front lotus petals cradling the orb
    for ang, r1, hw in [(58, 27, 9.8), (90, 31, 10.2), (122, 27, 9.8)]:
        p0 = (48 + math.cos(math.radians(ang)) * 7, 57 + math.sin(math.radians(ang)) * 7)
        p1 = (48 + math.cos(math.radians(ang)) * r1, 57 + math.sin(math.radians(ang)) * r1)
        draw_leaf(dst, p0, p1, hw, curve=0.0, ramp=petal_ramp, outline=outline, vein="ffffff")
    # golden stamen dots
    for (x, y) in [(42, 67), (49, 70), (55, 67)]:
        blend_px(dst, x, y, "ffe7a0", 235)
        blend_px(dst, x, y + 1, "c9a457", 200)

    # clear water ripples in front
    for (rrx, rry, al, a0) in [(25, 5, 150, 15), (31, 7, 100, 24), (20, 4, 120, 25)]:
        mm = ellipse_ring_mask(h, w, 48, 82, rrx, rry, 0, 1.4, a0, 180 - a0, 70)
        fill_mask(dst, mm, "c2f1f6", al)

    draw_drop(dst, 76, 28, 4.8, "9fe4ee", "ffffff", "2c6d82")
    draw_drop(dst, 20, 55, 3.8, "9fe4ee", "ffffff", "2c6d82")

    sparkle(dst, 25, 18, 3, "f0ffff", "ffffff", 245)
    sparkle(dst, 78, 48, 2, "d9fbfb", "ffffff", 230)
    sparkle(dst, 61, 82, 2, "d9fbfb", "ffffff", 220)
    for (x, y) in [(12, 42), (84, 22), (86, 67), (30, 88), (65, 18)]:
        dot_glow(dst, x, y, "c2f1f6", 190, 1)

    return dst


def pill_juqi():
    """聚气丹 — 青色丹丸，气旋围绕"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 50, 47, 45, "47c5a3", 104, 5, 2.2)
    add_glow(dst, 48, 51, 34, 34, "9df0d4", 48, 4, 2.0)

    # wide swirl rings around the pill (back and front halves)
    def qi_arc(a0, a1, rx, ry, rot, width, alpha=255, hi="e2fff1"):
        pts = ellipse_path(48, 51, rx, ry, rot, a0, a1, 70)
        ws = [max(0.8, width * math.sin(math.pi * i / 70) ** 0.75) for i in range(71)]
        m = stamp_path(h, w, pts, ws)
        fill_mask(dst, dilate(m, 1) & ~m, "082721", 235)
        fill_mask(dst, m, "55bfa2")
        hi_m = stamp_path(h, w, pts, [max(0.6, ww * 0.34) for ww in ws]) & m
        tint_mask(dst, hi_m, hi, 0.7)
        return m

    qi_arc(182, 352, 34, 21, -20, 9.0)
    # thin wind streaks (behind)
    for (a0, a1, rx, ry, rot) in [(196, 250, 39, 25, -20), (292, 345, 39, 25, -20)]:
        m = ellipse_ring_mask(h, w, 48, 51, rx, ry, rot, 1.4, a0, a1, 60)
        fill_mask(dst, m, "a2efd5", 150)

    ramp = ["06201b", "0a3028", "0f4438", "175d4b", "23775f", "3a9377", "5db391", "8ad2b4", "c0efd8", "ecfff3"]
    geo = draw_orb(dst, 48, 51, 22, 22, ramp, rim="c9ffec", rim_dir=(0.6, 0.75), rim_peak=0.70,
                   spec="dcfff2", spec_pos=(-0.33, -0.38), spec_size=(0.25, 0.135), outline="041210")
    mask = geo["mask"]

    # inner gathering spiral (气旋)
    spiral = []
    for i in range(60):
        t = i / 59
        th = -1.0 + t * 2.15 * 2 * math.pi
        r = 1.2 + 12.8 * (t ** 0.92)
        spiral.append((48 + math.cos(th) * r, 51 + math.sin(th) * r))
    sm = stamp_path(h, w, spiral, [2.2 + 1.5 * math.sin(math.pi * i / 59) for i in range(60)]) & mask
    fill_mask(dst, sm, "bff8e3", 210)
    hi = stamp_path(h, w, spiral[:40], [1.4] * 40) & mask
    tint_mask(dst, hi, "f5fff7", 0.85)
    add_glow(dst, 48, 51, 12, 12, "e9fff8", 44, 4, 2.0)

    # front half of the swirl ribbon
    qi_arc(2, 172, 34, 21, -20, 9.0)

    # small qi wisps
    draw_tube(dst, [(66, 30), (74, 25), (83, 27), (86, 33)], [3.6, 3.4, 2.6, 1.0],
              ["1d6c59", "2b8a72", "4aae91", "7ed7ba", "c8f7e5"], outline="082721", vein="e7fff5", vein_w=1.0)
    draw_tube(dst, [(26, 73), (18, 77), (11, 74), (9, 68)], [3.4, 3.0, 2.2, 1.0],
              ["1d6c59", "2b8a72", "4aae91", "7ed7ba", "c8f7e5"], outline="082721", vein="e7fff5", vein_w=1.0)

    sparkle(dst, 74, 17, 3, "d2fff0", "ffffff", 245)
    sparkle(dst, 20, 30, 2, "c3f8e5", "ffffff", 220)
    sparkle(dst, 76, 70, 2, "c3f8e5", "ffffff", 220)
    for (x, y) in [(86, 48), (11, 51), (30, 14), (61, 86), (84, 57)]:
        dot_glow(dst, x, y, "a4efd7", 200, 1)

    return dst


def pill_wudu():
    """五毒丹 — 紫黑丹丸，五毒暗纹"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 50, 47, 46, "7450a0", 105, 5, 2.2)
    add_glow(dst, 48, 50, 34, 34, "86c44f", 42, 4, 2.0)

    cx, cy, R = 48, 49, 35.5
    angles = [-90, -18, 54, 126, 198]
    nodes = [(cx + math.cos(math.radians(a)) * R, cy + math.sin(math.radians(a)) * R) for a in angles]

    # pentagram star lines + outer circle (behind)
    for i in range(5):
        p0 = nodes[i]; p1 = nodes[(i + 2) % 5]
        mm = m_line(h, w, [p0, p1], 2, caps=False)
        fill_mask(dst, mm, "9b7bc0", 120)
    for i in range(5):
        p0 = nodes[i]; p1 = nodes[(i + 1) % 5]
        mm = m_line(h, w, [p0, p1], 1, caps=False)
        fill_mask(dst, mm, "6f4c91", 110)

    # main orb
    ramp = ["0a0613", "130a22", "1e1235", "2b1c4a", "3a2860", "4d387c", "654f9b", "806bb4", "a38dcd", "cbb8e6"]
    geo = draw_orb(dst, 48, 50, 20, 20, ramp, rim="b6e77a", rim_dir=(0.56, 0.78), rim_peak=0.60,
                   spec="e0d4f5", spec_pos=(-0.34, -0.38), spec_size=(0.26, 0.14), outline="06040c")
    mask = geo["mask"]

    # coiled green serpent sigil in the centre
    coil = []
    for i in range(46):
        t = i / 45
        th = 0.8 + t * 2.3 * 2 * math.pi
        r = 1.5 + 10.5 * t
        coil.append((48 + math.cos(th) * r, 50 + math.sin(th) * r))
    cm = stamp_path(h, w, coil, [3.2 - 1.6 * i / 45 for i in range(46)]) & mask
    fill_mask(dst, cm, "a7dd61", 230)
    hi = stamp_path(h, w, coil[8:38], [1.2] * 30) & mask
    tint_mask(dst, hi, "f2ffc0", 0.8)
    # snake head dot
    hx_, hy_ = coil[-1]
    fill_mask(dst, m_disc(h, w, hx_, hy_, 3.0) & mask, "d3f57f", 245)
    blend_px(dst, int(hx_) - 1, int(hy_) - 1, "2a1b2e", 255)
    blend_px(dst, int(hx_) - 1, int(hy_) - 1, "1c1120", 255)

    # five venom beads on pentagram nodes + tiny sigils
    for i, (nx, ny) in enumerate(nodes):
        add_glow(dst, nx, ny, 12, 12, "a6e160", 70, 4, 2.0)
        fill_mask(dst, m_disc(h, w, nx, ny, 7.6), "0a0711")
        fill_mask(dst, m_disc(h, w, nx, ny, 6.3), "271a3b")
        fill_mask(dst, ellipse_ring_mask(h, w, nx, ny, 5.6, 5.6, 0, 1.6), "b7e06b")
        fill_mask(dst, m_disc(h, w, nx - 1.2, ny - 1.4, 1.3), "e9ffab")
    glow = "d6f47e"
    # 0 top - snake
    fill_mask(dst, m_line(h, w, [(46.5, 17.5), (46.5, 14), (50.5, 13.5), (51, 17), (47.5, 18.5)], 1.6), glow)
    # 1 upper-right - scorpion
    fill_mask(dst, m_line(h, w, [(78, 40), (81, 41), (83, 39), (83, 36), (80.5, 34.5)], 1.5), glow)
    fill_mask(dst, m_line(h, w, [(78, 38), (76.5, 36.5)], 1.4), glow)
    fill_mask(dst, m_line(h, w, [(78, 40.5), (76.5, 41.5)], 1.4), glow)
    # 2 lower-right - centipede
    for k in range(4):
        fill_mask(dst, m_line(h, w, [(64.5 + k * 2.3, 77 + (1.2 if k % 2 else -0.8)), (66.4 + k * 2.3, 76.2 + (1.2 if k % 2 else -0.8))], 1.3), glow)
    fill_mask(dst, m_line(h, w, [(64, 74.5), (65, 76.5), (67, 75), (69, 77), (72, 75.8), (74, 77.5), (76.5, 76.5)], 1.3), glow)
    # 3 lower-left - gecko
    fill_mask(dst, m_ellipse(h, w, 27.5, 78, 3.1, 2.2, -25), glow)
    for (dx1, dy1, dx2, dy2) in [(-2.2, -1.6, -4.2, -3.3), (-1.2, 1.8, -2.5, 3.8), (2.2, -1.8, 4.2, -3.5), (1.6, 1.8, 3.3, 3.7)]:
        fill_mask(dst, m_line(h, w, [(27.5 + dx1, 78 + dy1), (27.5 + dx2, 78 + dy2)], 1.4), glow)
    # 4 upper-left - toad
    fill_mask(dst, m_ellipse(h, w, 15, 40, 3.6, 2.9), glow)
    fill_mask(dst, m_disc(h, w, 13.2, 37.2, 1.3), glow)
    fill_mask(dst, m_disc(h, w, 17.0, 37.2, 1.3), glow)
    blend_px(dst, 15, 41, "261838", 255)

    # toxic bubbles & motes
    for (bx, by, br) in [(30, 30, 1.6), (67, 60, 1.5), (61, 25, 1.4)]:
        fill_mask(dst, m_disc(h, w, bx, by, br + 0.8) & mask, "1b102a")
        fill_mask(dst, m_disc(h, w, bx, by, br) & mask, "ace166")
    sparkle(dst, 79, 14, 2, "d6f47e", "ffffff", 225)
    sparkle(dst, 12, 66, 2, "c4e46e", "ffffff", 210)
    for (x, y) in [(85, 24), (8, 26), (90, 72), (8, 84), (60, 5)]:
        dot_glow(dst, x, y, "b7e06b", 190, 1)

    return dst


def pill_longxue():
    """龙血丹 — 赤红丹丸，龙鳞血纹"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 50, 47, 46, "d13a24", 116, 5, 2.2)
    add_glow(dst, 48, 51, 34, 34, "ff9a52", 52, 4, 2.0)

    # golden dragon horns behind the orb
    horn_ramp = ["3a240a", "5f3f14", "8a6020", "b5842f", "d9aa4e", "f1cd7a", "fff0b8"]
    for sgn in (-1, 1):
        ctrl = [(48 + sgn * 6, 34), (48 + sgn * 11, 26), (48 + sgn * 19, 19),
                (48 + sgn * 27, 15), (48 + sgn * 34, 18), (48 + sgn * 37, 24)]
        draw_tube(dst, ctrl, [7.5, 7.8, 7.0, 5.8, 4.2, 1.4], horn_ramp, outline="1a0a06", vein="fff1b4", vein_w=1.1)
        # antler branch
        draw_tube(dst, [(48 + sgn * 20, 18), (48 + sgn * 22, 11), (48 + sgn * 27, 7)],
                  [4.8, 3.6, 1.2], horn_ramp, outline="1a0a06")

    ramp = ["1d0507", "35080d", "531014", "74181a", "96241f", "b63527", "d64e2f", "ee7244", "f9a071", "ffd7ac"]
    geo = draw_orb(dst, 48, 53, 23, 23, ramp, rim="ffc98c", rim_dir=(0.58, 0.78), rim_peak=0.65,
                   spec="ffd8b0", spec_pos=(-0.34, -0.38), spec_size=(0.24, 0.13), outline="0d0304")
    mask = geo["mask"]

    # dragon scale arcs
    for row, yy in enumerate([39, 47, 55, 63, 71]):
        off = 0 if row % 2 == 0 else 6
        for cx0 in range(18 + off, 82, 12):
            xs = np.linspace(cx0 - 5.5, cx0 + 5.5, 12)
            ys = yy + 4.2 * np.sqrt(np.clip(1 - ((xs - cx0) / 6.2) ** 2, 0, 1))
            pts = list(zip(xs, ys))
            sm = m_line(h, w, pts, 2) & mask
            darken_mask(dst, sm, 0.55)
            hi = m_line(h, w, [(x, y - 2) for x, y in pts], 1) & mask & ~sm
            tint_mask(dst, hi, "ffcc98", 0.30)

    # dragon eye (vertical slit) — dark socket, gold iris
    fill_mask(dst, m_ellipse(h, w, 48, 51, 18.5, 11.5) & mask, "1a0406", 170)
    eye = m_ellipse(h, w, 48, 51, 15.5, 8.2) & mask
    fill_mask(dst, eye, "2a0708")
    fill_mask(dst, m_ellipse(h, w, 48, 51, 13.0, 6.7) & mask, "e0a33a")
    fill_mask(dst, m_ellipse(h, w, 48, 51, 10.8, 5.5) & mask, "ffd76a")
    fill_mask(dst, m_ellipse(h, w, 48, 51, 2.4, 6.2) & mask, "1a0908")
    fill_mask(dst, m_disc(h, w, 44, 48, 1.8) & mask, "ffffff")
    # eyelids
    lid = ellipse_ring_mask(h, w, 48, 51, 15.8, 8.6, 0, 1.8, 190, 350, 60) & mask
    fill_mask(dst, lid, "ffbd8a", 220)
    lid2 = ellipse_ring_mask(h, w, 48, 51, 15.8, 8.6, 0, 1.8, 10, 170, 60) & mask
    fill_mask(dst, lid2, "7e1a16", 220)

    # blood-gold wisps
    draw_tube(dst, [(26, 62), (16, 64), (10, 71), (12, 79)], [3.2, 3.0, 2.4, 0.9],
              ["4e0e10", "7c1a18", "b33624", "e26933", "ffb66a"], outline="1a0606")
    draw_tube(dst, [(70, 64), (80, 65), (86, 72), (85, 80)], [3.2, 3.0, 2.4, 0.9],
              ["4e0e10", "7c1a18", "b33624", "e26933", "ffb66a"], outline="1a0606")

    sparkle(dst, 77, 24, 3, "ffe6a4", "ffffff", 240)
    sparkle(dst, 18, 34, 2, "ffd890", "ffffff", 220)
    sparkle(dst, 70, 82, 2, "ffd890", "ffffff", 220)
    for (x, y) in [(61, 12), (34, 8), (86, 48), (9, 51), (55, 87), (28, 79)]:
        dot_glow(dst, x, y, "ffc074", 220, 1)

    return dst


def pill_pozhan():
    """破障丹 — 金色丹丸，碎裂的枷锁光"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 50, 47, 47, "f1b84a", 112, 5, 2.2)
    add_glow(dst, 48, 49, 34, 34, "fff1b0", 62, 4, 2.0)

    # radiating burst rays (behind)
    for ang, r1, wd in [(-90, 47, 5.0), (-68, 43, 4.0), (-112, 43, 4.0), (-45, 39, 3.5), (-135, 39, 3.5),
                        (-23, 34, 3.0), (-157, 34, 3.0), (0, 29, 3.0), (180, 29, 3.0)]:
        a = math.radians(ang)
        p = [(48 + math.cos(a) * 18, 49 + math.sin(a) * 18),
             (48 + math.cos(a - 0.05) * r1, 49 + math.sin(a - 0.05) * r1),
             (48 + math.cos(a + 0.05) * r1, 49 + math.sin(a + 0.05) * r1)]
        fill_mask(dst, m_poly(h, w, p), "ffe89e", 120)
        fill_mask(dst, m_line(h, w, [p[0], p[1]], 1.2), "fff8d8", 200)

    # broken chain links sweeping around the lower half
    def link(x, y, ang, rx=7.0, ry=4.4, thick=2.3):
        m = ellipse_ring_mask(h, w, x, y, rx, ry, ang, thick, 0, 360, 70)
        fill_mask(dst, dilate(m, 1) & ~m, "0a0c12")
        fill_mask(dst, m, "8a94a4")
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        hi = m & (yy < y - 0.6)
        tint_mask(dst, hi, "dfe7ef", 0.65)
        lo = m & (yy > y + 0.8)
        tint_mask(dst, lo, "3a404d", 0.55)
        return m

    for si, sgn in enumerate([-1, 1]):
        for j, th in enumerate([184, 158, 132, 108] if sgn < 0 else [356, 22, 48, 72]):
            tx = 48 + math.cos(math.radians(th)) * 32.0
            ty = 50 + math.sin(math.radians(th)) * 32.0
            ang = math.degrees(math.atan2(math.cos(math.radians(th)) * 32, -math.sin(math.radians(th)) * 32))
            link(tx, ty, ang, rx=7.0 if j % 2 == 0 else 6.0, ry=4.3 if j % 2 == 0 else 4.8)

    # flying broken links above
    link(38, 13, -30, 6.4, 4.0, 2.2)
    link(60, 9, 25, 5.6, 4.0, 2.2)
    link(77, 22, 62, 4.6, 3.4, 1.9)

    ramp = ["2a1905", "472a09", "68410e", "8f5c16", "b47a22", "d79c33", "f0be50", "ffdf86", "fff7ca"]
    geo = draw_orb(dst, 48, 52, 21, 21, ramp, rim="fff4c0", rim_dir=(0.6, 0.75), rim_peak=0.75,
                   spec="fff9d8", spec_pos=(-0.33, -0.38), spec_size=(0.25, 0.14), outline="130b02")
    mask = geo["mask"]

    # glowing cracks / broken barrier light
    add_glow(dst, 48, 52, 15, 15, "fff3b0", 70, 4, 2.0)
    cracks = [
        [(48, 45), (44, 40), (47, 34), (43, 29)],
        [(48, 45), (55, 41), (57, 35), (63, 33)],
        [(48, 58), (43, 62), (46, 68), (42, 72)],
        [(48, 58), (55, 61), (58, 67)],
        [(47, 45), (40, 48), (36, 45)],
        [(50, 47), (55, 49), (59, 47)],
    ]
    for pts in cracks:
        fill_mask(dst, m_line(h, w, pts, 4) & mask, "ffe48a", 70)
        fill_mask(dst, m_line(h, w, pts, 2) & mask, "fff7c9", 250)
        fill_mask(dst, m_line(h, w, pts, 1) & mask, "ffffff", 255)
    # bright impact star in the centre
    sparkle(dst, 48, 52, 4, "fff5c0", "ffffff", 250)

    # flying gold shards
    for (px, py, rot, sz) in [(25, 15, 20, 4.2), (70, 14, -15, 3.8), (84, 38, 40, 3.0), (12, 34, -30, 3.0)]:
        a = math.radians(rot)
        pts = [(px + math.cos(a + k * 2.1) * sz * (1.0 if k == 0 else 0.62),
                py + math.sin(a + k * 2.1) * sz * (1.0 if k == 0 else 0.62)) for k in range(3)]
        mm = m_poly(h, w, pts)
        fill_mask(dst, dilate(mm, 1) & ~mm, "130b02")
        fill_mask(dst, mm, "ffe188")

    for (x, y, r) in [(15, 63, 2), (82, 63, 2), (70, 82, 2), (23, 79, 2)]:
        sparkle(dst, x, y, r, "ffe9a2", "ffffff", 225)
    for (x, y) in [(30, 28), (67, 27), (88, 49), (9, 48), (48, 4), (61, 86), (32, 88)]:
        dot_glow(dst, x, y, "ffd974", 220, 1)

    return dst


def pill_xuanyuan():
    """玄元丹 — 黑白金三色丹丸，星斗与月华"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 49, 46, 45, "6066a8", 92, 5, 2.2)
    add_glow(dst, 48, 48, 37, 37, "e7c675", 68, 4, 2.0)

    # outer orbit arcs in old gold
    for k in range(4):
        a0 = k * 90 + 12
        m = ellipse_ring_mask(h, w, 48, 51, 30.5, 30.5, 0, 1.5, a0, a0 + 66, 60)
        fill_mask(dst, m, "ecd18a", 150)

    ivory = ["3b3427", "574b37", "77664c", "9a8566", "b8a382", "d3bd9b", "e8d6b5", "f8eed4", "fffdf0"]
    night = ["03050c", "070a14", "0c111e", "12192a", "1a2438", "24324b", "32445f", "445d7a", "5b7894"]
    geo = draw_orb(dst, 48, 51, 23, 23, ivory, outline="08080d", spec=False)
    mask = geo["mask"]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xb = 48 + 6.5 * np.sin((yy + 0.5 - 51) * 0.115) + 1.2 * np.sin((yy + 0.5 - 51) * 0.29)
    dark = mask & ((xx + 0.5) < xb)

    ncols = orb_ramp(h, w, geo, night)
    dst[dark, :3] = ncols[dark].astype(np.uint8)
    # split boundary gold seam
    seam = dilate(dark, 1) & ~dark & mask
    tint_mask(dst, seam, "eac66f", 0.85)

    # specular on both halves
    fill_mask(dst, m_ellipse(h, w, 48 - 8.0, 51 - 8.5, 4.6, 2.5, -30) & mask & dark, "b9c7dd", 230)
    fill_mask(dst, m_ellipse(h, w, 48 - 9.0, 51 - 9.3, 2.6, 1.2, -30) & mask & dark, "f2f4fa", 245)
    fill_mask(dst, m_ellipse(h, w, 48 + 7.0, 51 - 9.0, 4.0, 2.0, -30) & mask & ~dark, "ffffff", 235)

    # Big Dipper stars on the night half
    stars = [(27, 59), (31, 53), (35, 47), (41, 44), (37, 38), (42, 34), (35, 31)]
    for a, b in zip(stars[:-1], stars[1:]):
        fill_mask(dst, m_line(h, w, [a, b], 1) & dark, "e7c46d", 120)
    for i, (sx, sy) in enumerate(stars):
        blend_px(dst, sx, sy, "fff2c2", 255)
        if i % 2 == 0:
            blend_px(dst, sx + 1, sy, "ffe7a0", 220); blend_px(dst, sx, sy + 1, "ffe7a0", 180)
        else:
            blend_px(dst, sx - 1, sy, "ffe7a0", 190)
        if i in (0, 4, 6):
            blend_px(dst, sx, sy - 1, "fffbe6", 200)
    for (sx, sy) in [(24, 39), (33, 27), (44, 27), (25, 69), (36, 62), (55, 40), (58, 28), (45, 68)]:
        if dark[sy, sx]:
            blend_px(dst, sx, sy, "e8dcb9", 220)
    # gold crescent moon on the ivory half
    moon = m_disc(h, w, 59.5, 58.5, 8.0) & ~m_disc(h, w, 62.8, 56.0, 6.3) & mask & ~dark
    fill_mask(dst, dilate(moon, 1) & ~moon & mask, "4a3220", 150)
    fill_mask(dst, moon, "e8bd5d")
    fill_mask(dst, moon & (yy < 56), "ffe9a7")
    blend_px(dst, 55, 54, "fffbe2", 255)
    blend_px(dst, 56, 56, "fff4c4", 220)

    # gold rim highlights
    rim_m = ellipse_ring_mask(h, w, 48, 51, 22.2, 22.2, 0, 1.5, 20, 110, 70) & mask
    tint_mask(dst, rim_m, "ffe6a0", 0.75)

    sparkle(dst, 75, 22, 3, "fff0bd", "ffffff", 245)
    sparkle(dst, 21, 26, 2, "ffe6a2", "ffffff", 230)
    sparkle(dst, 82, 66, 2, "ffe6a2", "ffffff", 230)
    sparkle(dst, 30, 79, 2, "e7d3a1", "ffffff", 220)
    for (x, y) in [(80, 44), (16, 44), (60, 8), (48, 88), (72, 82), (13, 70)]:
        dot_glow(dst, x, y, "e7cf96", 205, 1)

    return dst


def pill_jiuzhuan():
    """九转还魂丹 — 金红仙丹，九重光环与凤凰羽"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 50, 47, 47, "ff9a3e", 110, 5, 2.2)
    add_glow(dst, 48, 50, 36, 36, "ffe18a", 64, 4, 2.0)

    # nine halo rings (alternating full / dashed, fading outward)
    for k in range(9):
        r = 26.5 + k * 2.15
        if k % 2 == 0:
            m = ellipse_ring_mask(h, w, 48, 50, r, r, 0, 1.3, 0, 360, 130)
        else:
            m = np.zeros((h, w), bool)
            for j in range(4):
                a0 = j * 90 + 10 + k * 4
                m |= ellipse_ring_mask(h, w, 48, 50, r, r, 0, 1.2, a0, a0 + 56, 40)
        fill_mask(dst, m, "ffd783" if k % 3 else "ffa657", 205 - k * 13)

    # phoenix feather sweeping from upper-right around the right flank
    feather_ramp = ["5d1a0d", "8f2a13", "b53a19", "d85622", "ed7a2d", "f7a33d", "fbcb6a", "ffe9a6"]
    fctrl = [(55, 13), (65, 15), (75, 21), (82, 30), (85, 41), (83, 52), (77, 61), (69, 68), (59, 73)]
    fwidths = [2.0, 5.8, 8.8, 10.2, 10.0, 8.6, 6.8, 4.6, 1.5]
    fm, fpath = draw_tube(dst, fctrl, fwidths, feather_ramp, outline="1e0705", vein="fff3c2", vein_w=1.6)
    # feather barbs
    fws = list(np.interp(np.linspace(0, 1, len(fpath)), np.linspace(0, 1, len(fwidths)), fwidths))
    for i in range(8, len(fpath) - 8, 4):
        x, y = fpath[i]
        x2, y2 = fpath[i + 1]
        tx, ty = x2 - x, y2 - y
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        ww = fws[i] * 0.42
        for sgn in (-1, 1):
            p1 = (x + nx * sgn * ww + tx * 0.7, y + ny * sgn * ww + ty * 0.7)
            bm = m_line(h, w, [(x, y), p1], 1) & fm
            tint_mask(dst, bm, "ffe9ae" if sgn < 0 else "7d250f", 0.45 if sgn < 0 else 0.55)

    ramp = ["2a0806", "4f0d0a", "74160f", "991f13", "bb2c18", "d74320", "ee632a", "f88e3d", "fcc163", "ffe79a", "fffbe2"]
    geo = draw_orb(dst, 48, 50, 20, 20, ramp, rim="fff0b0", rim_dir=(0.6, 0.76), rim_peak=0.75,
                   spec="fffbd8", spec_pos=(-0.33, -0.38), spec_size=(0.25, 0.14), outline="180504")
    mask = geo["mask"]

    # golden core, flame curl inside
    add_glow(dst, 48, 52, 13, 13, "ffeb9e", 90, 4, 2.0)
    inner_ramp = ["cf3b18", "e85a22", "f98a32", "fbb84a", "ffe18a", "fff6c8", "ffffff"]
    fill_flame_blade(dst, 48, 62, -90, 0, 15, 9, 6, ramp=inner_ramp, outline=None)
    fill_flame_blade(dst, 48, 62, -128, 0, 11, 7, 4, ramp=inner_ramp, outline=None)
    fill_flame_blade(dst, 48, 62, -52, 0, 11, 7, -4, ramp=inner_ramp, outline=None)
    blend_px(dst, 48, 58, "ffffea", 255)

    # 9 small orbiting pearls
    for k in range(9):
        a = math.radians(-90 + k * 40)
        px = 48 + math.cos(a) * 45.0
        py = 50 + math.sin(a) * 45.0
        if 0 <= px < w and 0 <= py < h:
            blend_px(dst, int(px), int(py), "fff2b8", 255)
            blend_px(dst, int(px) + 1, int(py), "ffd570", 200)
            blend_px(dst, int(px), int(py) + 1, "ffd570", 180)

    sparkle(dst, 23, 20, 3, "fff1b0", "ffffff", 245)
    sparkle(dst, 76, 82, 3, "ffe9a2", "ffffff", 235)
    sparkle(dst, 13, 70, 2, "ffe9a2", "ffffff", 225)
    for (x, y) in [(88, 53), (8, 40), (47, 5), (30, 86), (67, 8)]:
        dot_glow(dst, x, y, "ffd77d", 220, 1)

    return dst


def pill_taiyi():
    """太乙金丹 — 璀璨金丹，太极与星云"""
    h = w = 96
    dst = blank(w, h)
    add_glow(dst, 48, 49, 47, 46, "ffd268", 100, 5, 2.2)
    add_glow(dst, 48, 48, 42, 42, "7d57a8", 78, 4, 2.0)
    add_glow(dst, 48, 48, 30, 30, "63c5cc", 42, 4, 2.0)

    # nebula spiral arms
    def spiral_arm(deg0, deg1, r0, r1, width, color, peak):
        pts = []
        n = 46
        for i in range(n + 1):
            t = i / n
            th = math.radians(deg0 + (deg1 - deg0) * t)
            r = r0 + (r1 - r0) * t
            pts.append((48 + math.cos(th) * r, 49 + math.sin(th) * r))
        ws = [max(0.8, width * math.sin(math.pi * (0.06 + t * 0.88)) ** 0.9) for t in [i / n for i in range(n + 1)]]
        mm = stamp_path(h, w, pts, ws)
        fill_mask(dst, mm, color, peak)
        return mm

    spiral_arm(-58, 55, 23, 43, 13, "6f4c96", 120)
    spiral_arm(122, 235, 23, 43, 13, "4c8b9b", 105)
    spiral_arm(22, 106, 30, 44, 8, "9a7cbf", 90)
    spiral_arm(202, 286, 30, 44, 8, "74b6c2", 80)

    # gold outer ring + 8 trigram ticks
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        p0 = (48 + math.cos(a) * 29.5, 49 + math.sin(a) * 29.5)
        p1 = (48 + math.cos(a) * 33.5, 49 + math.sin(a) * 33.5)
        fill_mask(dst, m_line(h, w, [p0, p1], 2), "f1c769", 200)
    for k in range(4):
        a0 = k * 90 + 6
        fill_mask(dst, ellipse_ring_mask(h, w, 48, 49, 26.5, 26.5, 0, 1.4, a0, a0 + 78, 50), "f5d27b", 170)

    # star dust in the nebula
    rng = np.random.default_rng(33)
    for i in range(48):
        th = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(24, 44)
        x = int(48 + math.cos(th) * rr); y = int(49 + math.sin(th) * rr)
        if 0 <= x < w and 0 <= y < h and dst[y, x, 3] < 120:
            blend_px(dst, x, y, ["ffecc0", "fff6d9", "bcdff0", "d9c3ef"][i % 4], 190)

    ramp = ["33200a", "57380d", "7d5213", "a46c1b", "c88a28", "e6ac3f", "f7c965", "ffe79b", "fff9d4"]
    geo = draw_orb(dst, 48, 50, 21, 21, ramp, rim="fff5c6", rim_dir=(0.6, 0.76), rim_peak=0.75,
                   spec=False, outline="120b02")
    mask = geo["mask"]

    # taiji symbol in the golden pearl
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tdx = xx + 0.5 - 48
    tdy = yy + 0.5 - 51
    R = 13.2
    big = (tdx ** 2 + tdy ** 2) <= R * R
    c1 = tdx ** 2 + (tdy + R / 2) ** 2 <= (R / 2) ** 2
    c2 = tdx ** 2 + (tdy - R / 2) ** 2 <= (R / 2) ** 2
    dark = big & (((tdy < 0) & ~c1) | ((tdy > 0) & c2))
    light = big & ~dark
    dark_ramp = ["160d21", "21152f", "2e1e42", "3f2a57", "54386f", "6d4d89"]
    light_ramp = ["8f6c23", "b48a2e", "d6a942", "efc25b", "fbd980", "ffedb0", "fffbe2"]
    # gradient from top-left
    tt = np.clip(0.55 - tdx * 0.025 - tdy * 0.022, 0, 1)
    def ramp_by_t(ramp, tt):
        cols = np.array([hx(c) for c in ramp], np.float32)
        f = np.clip(tt, 0, 1) * (len(ramp) - 1)
        i0 = np.clip(np.floor(f).astype(np.int32), 0, len(ramp) - 2)
        idx = np.clip(i0 + ((f - i0) > bayer(h, w)), 0, len(ramp) - 1)
        return cols[idx]
    dcol = ramp_by_t(dark_ramp, tt)
    lcol = ramp_by_t(light_ramp, tt)
    dst[dark & mask, :3] = dcol[dark & mask].astype(np.uint8)
    dst[light & mask, :3] = lcol[light & mask].astype(np.uint8)
    # taiji eyes
    fill_mask(dst, m_disc(h, w, 48, 51 - R / 2, 3.0) & mask, "ffe9a6")
    fill_mask(dst, m_disc(h, w, 48, 51 + R / 2, 3.0) & mask, "231532")
    blend_px(dst, 47, 38, "ffffff", 245)
    blend_px(dst, 47, 39, "fff6ce", 210)
    # gold border around taiji
    ring = ellipse_ring_mask(h, w, 48, 51, 14.1, 14.1, 0, 1.4, 0, 360, 60) & mask
    fill_mask(dst, ring, "ffe9a2", 240)
    # re-assert orb outer spec glint
    fill_mask(dst, m_ellipse(h, w, 39.5, 39.0, 3.6, 1.9, -30) & mask, "fffbe4", 230)

    sparkle(dst, 19, 20, 4, "fff3bd", "ffffff", 250)
    sparkle(dst, 79, 19, 3, "ffe9a2", "ffffff", 240)
    sparkle(dst, 83, 57, 3, "d9c3ef", "ffffff", 225)
    sparkle(dst, 23, 76, 3, "bfe8ee", "ffffff", 225)
    sparkle(dst, 64, 84, 2, "ffe9a2", "ffffff", 220)
    for (x, y) in [(64, 7), (31, 8), (90, 40), (6, 47), (45, 89), (73, 76)]:
        dot_glow(dst, x, y, "ffe28b", 220, 1)

    return dst


PILL_DEFS = [
    ("huichun", "回春丹", pill_huichun),
    ("tiegu", "铁骨丹", pill_tiegu),
    ("ningshen", "凝神丹", pill_ningshen),
    ("cuidu", "淬毒丹", pill_cuidu),
    ("lieyang", "烈阳丹", pill_lieyang),
    ("qingxin", "清心丹", pill_qingxin),
    ("juqi", "聚气丹", pill_juqi),
    ("wudu", "五毒丹", pill_wudu),
    ("longxue", "龙血丹", pill_longxue),
    ("pozhan", "破障丹", pill_pozhan),
    ("xuanyuan", "玄元丹", pill_xuanyuan),
    ("jiuzhuan", "九转还魂丹", pill_jiuzhuan),
    ("taiyi", "太乙金丹", pill_taiyi),
]


def build_pills(out_dir=None):
    out_dir = Path(out_dir) if out_dir else PILL_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    for pid, name, fn in PILL_DEFS:
        arr = fn()
        img = Image.fromarray(arr, "RGBA")
        img.save(out_dir / f"{pid}.png", optimize=True)
        print("pill", pid, arr.shape, "opaque%%=%.1f" % (100.0 * (arr[..., 3] > 0).mean()))
    return out_dir



def fill_gradient(dst, m, ramp, t, outline=INK, dither=True):
    """Fill a mask with a dithered gradient driven by a float array t (HxW, 0..1)."""
    h, w = dst.shape[:2]
    if outline is not None:
        fill_mask(dst, dilate(m, 1) & ~m, outline)
    cols = np.array([hx(c) if isinstance(c, str) else np.array(c, np.float32) for c in ramp], np.float32)
    nn = len(cols)
    f = np.clip(t, 0, 1) * (nn - 1)
    i0 = np.clip(np.floor(f).astype(np.int32), 0, nn - 2)
    idx = np.clip(i0 + ((f - i0) > bayer(h, w)), 0, nn - 1)
    if dither is False:
        idx = np.clip(np.round(f).astype(np.int32), 0, nn - 1)
    dst[m, :3] = cols[idx][m].astype(np.uint8)
    dst[m, 3] = 255


# ===========================================================================
# 12 INGREDIENTS — 64x64
# ===========================================================================

def ing_chilingzhi():
    """赤灵芝 — 赤红灵芝，云纹"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 28, 31, 29, "d84a32", 96, 5, 2.2)
    add_glow(dst, 30, 20, 25, 17, "ffd684", 45, 4, 2.0)

    # reishi cap: cloud-lobed silhouette
    cap = m_ellipse(h, w, 32, 27, 24, 13.5)
    cap |= m_ellipse(h, w, 20, 19, 10, 8.5)
    cap |= m_ellipse(h, w, 44, 19, 10, 8.5)
    cap |= m_ellipse(h, w, 32, 36, 14.5, 7.0)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tt = np.clip((yy - 11) / 27.0, 0, 1)
    ramp = ["ffe2a0", "f8b45a", "f07c40", "dd5034", "bf3a30", "962a27", "6d1c1c"]
    fill_gradient(dst, cap, ramp, tt, outline="1b0808")

    # top cloud highlight
    fill_mask(dst, m_ellipse(h, w, 24, 19, 10, 5.2, -8) & cap, "ffe7ad", 105)
    fill_mask(dst, m_ellipse(h, w, 45, 20, 7, 3.2, 10) & cap, "ffcc88", 80)

    # cloud curls (云纹) in gold-orange
    for (cx_, cy_, rx_, ry_, a0, a1, wd, col) in [
        (20, 25, 7.2, 5.4, 185, 420, 2.2, "ffd181"),
        (43, 26, 7.4, 5.2, 165, 405, 2.2, "ffd181"),
        (32, 17, 9.5, 4.0, 200, 340, 1.8, "ffe5a0"),
        (32, 33, 11.0, 4.0, 20, 160, 1.8, "6d1c1c"),
    ]:
        pts = ellipse_path(cx_, cy_, rx_, ry_, 0, a0, a1, 70)
        mm = stamp_path(h, w, pts, wd) & cap
        tint_mask(dst, mm, col, 0.75 if col != "6d1c1c" else 0.5)

    # gills / rim
    rim = cap & ~erode(cap, 2) & (yy > 25)
    tint_mask(dst, rim, "ffd27a", 0.55)

    # stem
    stem_ramp = ["4a2d18", "6d4524", "936030", "b98042", "d6a35a", "eec27a", "fff0c4"]
    draw_tube(dst, [(32, 34), (31, 42), (29, 50), (30, 56), (33, 58)],
              [10.0, 8.5, 7.2, 7.8, 7.0], stem_ramp, outline="1b0808", vein="fff0c0", vein_w=1.1)
    # stem rings
    for sy in (41, 47, 53):
        mm = m_line(h, w, [(25, sy), (38, sy + 1)], 1) & (yy > sy - 1) & (yy < sy + 2)
        tint_mask(dst, mm, "4a2d18", 0.5)
    # base grass / little leaves
    for (p0, p1, hw) in [((29, 57), (17, 56), 3.6), ((33, 57), (46, 57), 3.6), ((27, 58), (22, 60), 2.5)]:
        draw_leaf(dst, p0, p1, hw, curve=1.0,
                  ramp=["163a22", "23552f", "35743d", "4f944c", "75b665", "a4d68e"], outline="07130b")

    # spores & sparkles
    for (x, y) in [(13, 25), (52, 16), (51, 40), (10, 44), (22, 11)]:
        dot_glow(dst, x, y, "ffd684", 210, 1)
    sparkle(dst, 53, 10, 2, "fff0b8", "ffffff", 240)
    sparkle(dst, 10, 34, 2, "ffe6a2", "ffffff", 220)

    return dst


def ing_hantanlian():
    """寒潭莲 — 冰蓝莲花与露水"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 31, 31, 31, "66cfe0", 100, 5, 2.2)
    add_glow(dst, 32, 34, 26, 24, "e6fbff", 48, 4, 2.0)

    # dark water pool + ripples
    fill_mask(dst, m_ellipse(h, w, 32, 55, 27, 6.0), "0e3544", 180)
    for rrx, rry, alb, a0 in [(24, 4.5, 120, 15), (28, 6.2, 80, 25), (15, 2.8, 120, 20)]:
        mm = ellipse_ring_mask(h, w, 32, 55, rrx, rry, 0, 1.4, a0, 180 - a0, 70)
        fill_mask(dst, mm, "9be3ee", alb)

    # stem
    draw_tube(dst, [(32, 42), (32, 49), (31, 55)], [5.6, 4.8, 4.0],
              ["0b2b38", "124554", "1d6274", "2b8294", "4ba7b7", "7bcdd8"],
              outline="05141c", vein="c6f6fb", vein_w=1.0)

    # pad leaf
    pad = m_ellipse(h, w, 22, 53, 12, 4.2, -10)
    fill_mask(dst, dilate(pad, 1) & ~pad, "06141b")
    fill_mask(dst, pad, "1b5c68")
    fill_mask(dst, m_ellipse(h, w, 20, 51.5, 7, 1.8, -10) & pad, "3f97a0")
    fill_mask(dst, m_line(h, w, [(15, 54), (29, 51)], 1) & pad, "93e3e9", 200)

    # lotus petals (back layer)
    ice_ramp = ["1b4052", "2b647a", "46879d", "6fadbf", "9dd0dd", "c8edf2", "ecfdfc", "ffffff"]
    for ang in [-90, -45, 0, 45, 135, 180, 225]:
        r1 = 24 if ang in (-90, 45, 135) else 22
        p0 = (32 + math.cos(math.radians(ang)) * 3.5, 34 + math.sin(math.radians(ang)) * 3.5)
        p1 = (32 + math.cos(math.radians(ang)) * r1, 34 + math.sin(math.radians(ang)) * r1)
        draw_leaf(dst, p0, p1, 6.8, curve=0.0, ramp=ice_ramp, outline="06131b", vein="f2ffff")

    # forward central petals
    for ang in [90, 68, 112]:
        p0 = (32, 36)
        r1 = 25 if ang == 90 else 22
        p1 = (32 + math.cos(math.radians(ang)) * r1, 36 + math.sin(math.radians(ang)) * r1)
        draw_leaf(dst, p0, p1, 6.3, ramp=ice_ramp, outline="06131b", vein="ffffff")

    # golden seed pod
    fill_mask(dst, m_disc(h, w, 32, 34, 7.0), "1b2620")
    fill_mask(dst, m_disc(h, w, 32, 34, 5.8), "d0a13f")
    fill_mask(dst, m_ellipse(h, w, 30.5, 32.5, 3.6, 2.5), "ffe7a0")
    for (sx, sy) in [(30, 34), (34, 34), (32, 37), (32, 32)]:
        blend_px(dst, sx, sy, "8f5f1f", 255)
    blend_px(dst, 31, 32, "fff8da", 255)

    # dew drops
    draw_drop(dst, 48, 20, 4.6, "8fdde8", "ffffff", "23637a")
    draw_drop(dst, 17, 27, 3.2, "8fdde8", "ffffff", "23637a")
    draw_drop(dst, 46, 43, 2.8, "8fdde8", "ffffff", "23637a")

    sparkle(dst, 14, 14, 2, "e8fdff", "ffffff", 240)
    sparkle(dst, 54, 32, 2, "d2f7fb", "ffffff", 225)
    for (x, y) in [(11, 43), (52, 48), (36, 8), (7, 21)]:
        dot_glow(dst, x, y, "b9edf4", 190, 1)

    return dst


def ing_zhusha():
    """朱砂 — 朱砂矿石/粉末罐"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 38, 31, 29, "d54830", 100, 5, 2.2)
    add_glow(dst, 32, 22, 22, 18, "ffb266", 44, 4, 2.0)

    # loose cinnabar crystals (left/right)
    def crystal(pts, fac_hi, fac_mid, fac_lo):
        mm = m_poly(h, w, pts)
        fill_mask(dst, dilate(mm, 1) & ~mm, "1b0808")
        fill_mask(dst, mm, "8f2a27")
        return mm

    c1 = m_poly(h, w, [(8, 50), (11, 41), (16, 43), (19, 51), (17, 57), (10, 56)])
    fill_mask(dst, dilate(c1, 1) & ~c1, "1b0808")
    fill_mask(dst, c1, "b7372b")
    fill_mask(dst, m_poly(h, w, [(8, 50), (11, 41), (16, 43), (15, 51)]) & c1, "e3543f")
    fill_mask(dst, m_poly(h, w, [(16, 43), (19, 51), (17, 57), (13, 55)]) & c1, "7c1c1d")
    fill_mask(dst, m_line(h, w, [(11, 42), (13, 48)], 1) & c1, "ffd08e", 220)

    c2 = m_poly(h, w, [(46, 49), (49, 41), (55, 44), (56, 52), (52, 57), (47, 55)])
    fill_mask(dst, dilate(c2, 1) & ~c2, "1b0808")
    fill_mask(dst, c2, "b7372b")
    fill_mask(dst, m_poly(h, w, [(46, 49), (49, 41), (55, 44), (51, 50)]) & c2, "f2604a")
    fill_mask(dst, m_poly(h, w, [(51, 50), (55, 44), (56, 52), (52, 57)]) & c2, "7c1c1d")
    fill_mask(dst, m_line(h, w, [(49, 42), (50, 48)], 1) & c2, "ffe3b0", 220)

    # pot silhouette
    pot = m_ellipse(h, w, 32, 44, 13.2, 13.8)
    pot |= m_poly(h, w, [(23, 30), (41, 30), (41, 42), (23, 42)])
    pot |= m_ellipse(h, w, 32, 30, 10.2, 3.6)
    fill_mask(dst, dilate(pot, 1) & ~pot, "180807")
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tt = np.clip((yy - 30) / 27.0, 0, 1)
    porcelain = ["f9f0da", "e6d9bc", "cfc09e", "b3a384", "928369", "746750", "5b503e"]
    fill_gradient(dst, pot, porcelain, 0.15 + tt * 0.85, outline=None)

    # porcelain highlight + shade
    fill_mask(dst, m_ellipse(h, w, 24, 43, 3.2, 8.5, -8) & pot, "fffbea", 160)
    fill_mask(dst, pot & (xx > 39), "3a3024", 55)

    # cinnabar band
    band = pot & (yy >= 39) & (yy < 45)
    fill_mask(dst, band, "b7372b")
    fill_mask(dst, band & (yy < 40.4), "e3543f")
    fill_mask(dst, band & (yy > 43.5), "7c1c1d")
    for by in (38.6, 45.0):
        fill_mask(dst, pot & (np.abs(yy - by) < 0.75), "d9ac55")
    # diamond seal on band
    fill_mask(dst, m_poly(h, w, [(32, 39.5), (35, 41.6), (32, 43.8), (29, 41.6)]), "f2ce7e")
    blend_px(dst, 32, 41, "fff5cb", 255)

    # rim
    rim = ellipse_ring_mask(h, w, 32, 30, 10.2, 3.6, 0, 2.0, 0, 360, 30)
    fill_mask(dst, rim, "e8c271")

    # powder mound
    mound = m_ellipse(h, w, 32, 27, 10.5, 6.3) | m_poly(h, w, [(22, 29), (25, 24), (29, 20.5), (32, 19), (36, 21), (40, 25), (42, 29)])
    fill_mask(dst, dilate(mound, 1) & ~mound, "2c0c0d")
    t2 = np.clip((yy - 18) / 14.0, 0, 1)
    fill_gradient(dst, mound, ["ffb46e", "f47b4e", "e3543f", "bf3a30", "8f2a27"], t2, outline=None)
    # grains
    rng = np.random.default_rng(7)
    for i in range(34):
        gx = int(rng.integers(23, 42)); gy = int(rng.integers(21, 33))
        if mound[gy, gx]:
            blend_px(dst, gx, gy, ["ffdca0", "ff9a6b", "7c1c1d", "ffe9c2"][i % 4], 210)
    # gold flecks in the powder
    for (gx, gy) in [(27, 24), (34, 22), (39, 27), (30, 29)]:
        if mound[gy, gx]:
            blend_px(dst, gx, gy, "ffe28a", 255)
    # tiny crystal on the mound
    cr = m_poly(h, w, [(29, 21), (31, 15), (34, 19), (33, 23), (30, 23)])
    fill_mask(dst, dilate(cr, 1) & ~cr, "2c0c0d")
    fill_mask(dst, cr, "e3543f")
    fill_mask(dst, m_poly(h, w, [(31, 15), (34, 19), (32, 21), (30, 18)]) & cr, "ffca8c")
    blend_px(dst, 31, 17, "fff4d4", 255)

    # spilled grains
    for (gx, gy) in [(20, 58), (43, 57), (46, 59), (20, 60), (36, 61), (53, 59), (12, 60)]:
        blend_px(dst, gx, gy, "e3543f", 230)
        blend_px(dst, gx + 1, gy, "8f2a27", 180)

    sparkle(dst, 49, 16, 2, "ffe2a4", "ffffff", 235)
    sparkle(dst, 14, 30, 2, "ffe2a4", "ffffff", 220)
    for (x, y) in [(57, 30), (8, 38), (36, 5), (57, 56)]:
        dot_glow(dst, x, y, "ffc47c", 200, 1)

    return dst


def ing_leijimu():
    """雷击木 — 焦黑雷纹木段，电光"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 34, 34, 31, 30, "3c8f9c", 80, 5, 2.2)
    add_glow(dst, 50, 14, 22, 20, "77e0ea", 88, 4, 2.0)

    # charred diagonal log
    wood_ramp = ["1a120e", "2a1c14", "3f2b1b", "5a3f25", "7a5a32", "9d7b45", "c19b5a", "dbb975"]
    draw_tube(dst, [(15, 50), (24, 42), (33, 33), (42, 24), (50, 16)],
              [15, 15.5, 14.5, 12.5, 9.0, 5.0], wood_ramp, outline="080605", vein=None)
    # cut end (rings)
    end = m_ellipse(h, w, 15, 50, 6.6, 4.4, -40)
    fill_mask(dst, dilate(end, 1) & ~end, "080605")
    fill_mask(dst, end, "d3ae68")
    fill_mask(dst, m_ellipse(h, w, 15, 50, 4.6, 2.8, -40) & end, "a87f41")
    fill_mask(dst, m_ellipse(h, w, 15, 50, 2.6, 1.4, -40) & end, "6e4c26")
    fill_mask(dst, m_ellipse(h, w, 14.2, 49.3, 1.1, 0.6, -40) & end, "2a1a0d")

    # bark streaks
    for (pts, col, al) in [
        ([(22, 43), (31, 34), (40, 25), (48, 18)], "1c120c", 190),
        ([(18, 46), (27, 38), (36, 28), (42, 22)], "6e4c26", 140),
        ([(20, 48), (29, 39), (38, 30)], "0f0b08", 200),
    ]:
        mm = m_line(h, w, pts, 1) & dilate(m_poly(h, w, [(15, 47), (44, 14), (52, 20), (23, 58)]), 2)
        tint_mask(dst, mm, col, 0.65)

    # glowing lightning crack across the wood
    crack = [(20, 44), (26, 39), (27, 33), (33, 30), (35, 23), (41, 22), (44, 17)]
    fill_mask(dst, m_line(h, w, crack, 4), "42c5d2", 90)
    fill_mask(dst, m_line(h, w, crack, 2), "8ef0f2", 235)
    fill_mask(dst, m_line(h, w, crack, 1), "f0fffe", 255)
    for i in (1, 3, 5):
        px, py = crack[i]
        fill_mask(dst, m_line(h, w, [(px, py), (px + 4, py - 2)], 1), "9deff2", 220)

    # lightning bolts around
    bolts = [
        [(48, 10), (52, 5), (50, 10), (55, 6), (53, 12)],
        [(20, 17), (24, 13), (22, 18), (27, 14)],
        [(54, 30), (58, 27), (57, 31), (60, 30)],
    ]
    for b in bolts:
        fill_mask(dst, m_line(h, w, b, 3), "6ddde8", 90)
        fill_mask(dst, m_line(h, w, b, 1.4), "d8fbfd", 245)

    add_glow(dst, 50, 15, 14, 12, "9cf3f9", 80, 4, 2.0)
    sparkle(dst, 50, 8, 3, "d5fbff", "ffffff", 245)
    sparkle(dst, 9, 24, 2, "a9ecf0", "ffffff", 220)
    for (x, y) in [(29, 14), (58, 45), (40, 57), (9, 40)]:
        dot_glow(dst, x, y, "8de8ef", 210, 1)

    return dst


def ing_xuejiecao():
    """血竭草 — 滴血的红草"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 38, 30, 30, "a02824", 90, 5, 2.2)
    add_glow(dst, 32, 20, 22, 18, "ff8a55", 40, 4, 2.0)

    # soil base
    soil = m_ellipse(h, w, 32, 57, 16, 5)
    fill_mask(dst, dilate(soil, 1) & ~soil, "120707")
    fill_mask(dst, soil, "3a1a14")
    fill_mask(dst, m_ellipse(h, w, 32, 55.5, 11, 2.4), "5e2b20")

    blade = ["320a0c", "551013", "7d1717", "a5221e", "c93126", "e34f35", "f77c55", "ffc5a0"]
    blades = [
        ((32, 54), (12, 40), 4.8, 2.0),
        ((32, 54), (18, 24), 5.4, -2.0),
        ((31, 54), (28, 12), 5.8, 1.2),
        ((32, 54), (38, 7), 5.8, -1.0),
        ((33, 54), (47, 15), 5.4, 2.4),
        ((33, 54), (53, 30), 4.8, 1.8),
        ((32, 54), (51, 44), 4.2, 1.4),
        ((31, 54), (21, 45), 3.8, -1.4),
    ]
    for (p0, p1, hw, cv) in blades:
        draw_leaf(dst, p0, p1, hw, curve=cv, ramp=blade, outline="0d0405", vein="ffb495")

    # blood drops hanging from blade tips
    for (dx, dy, dr) in [(46, 22, 3.6), (20, 30, 2.8), (55, 36, 2.4), (26, 38, 2.0), (40, 17, 2.2)]:
        draw_drop(dst, dx, dy, dr, "a5221e", "ffd0b8", "3a0a0c")
    # a drip thread
    fill_mask(dst, m_line(h, w, [(47, 16), (47, 21)], 1), "c93126", 220)

    # tiny dark blossoms
    for (bx, by) in [(27, 31), (39, 39), (32, 23)]:
        for (ox, oy) in [(-1.6, 0), (1.6, 0), (0, -1.6), (0, 1.6)]:
            blend_px(dst, int(bx + ox), int(by + oy), "e34f35", 230)
        blend_px(dst, int(bx), int(by), "ffe1a8", 255)

    sparkle(dst, 12, 18, 2, "ffc6a4", "ffffff", 230)
    sparkle(dst, 53, 14, 2, "ffd0b4", "ffffff", 220)
    for (x, y) in [(5, 34), (58, 48), (43, 58), (14, 53)]:
        dot_glow(dst, x, y, "ff9263", 190, 1)

    return dst


def ing_shedacao():
    """蛇涎草 — 盘蛇状草叶，紫露"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 36, 30, 30, "5b9a55", 82, 5, 2.2)
    add_glow(dst, 38, 22, 22, 20, "9268bd", 62, 4, 2.0)

    # side leaf blades
    gblade = ["0c2a1c", "133c26", "1e5632", "2d733f", "438f4b", "60ab58", "84c66a", "b6e08d"]
    draw_leaf(dst, (28, 55), (11, 48), 4.2, 1.0, gblade, outline="06130c", vein="c8ee9f")
    draw_leaf(dst, (36, 55), (53, 46), 4.4, -1.2, gblade, outline="06130c", vein="c8ee9f")

    # serpentine leaf coil
    ctrl = [(25, 55), (38, 55), (48, 49), (45, 39), (34, 34), (22, 36), (15, 29), (18, 20), (28, 14), (39, 15), (44, 22)]
    widths = [8.5, 10.5, 10.5, 9.5, 9.0, 8.2, 7.6, 7.0, 6.2, 5.4, 4.2]
    draw_tube(dst, ctrl, widths, gblade, outline="06130c", vein="c8ee9f", vein_w=1.4)

    # snake scale bands on coil
    path = catmull(ctrl, 12)
    ws = list(np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(widths)), widths))
    for i in range(8, len(path) - 4, 7):
        x, y = path[i]; x2, y2 = path[i + 1]
        tx, ty = x2 - x, y2 - y; ln = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / ln, tx / ln
        ww = ws[i] * 0.36
        mm = m_line(h, w, [(x - nx * ww, y - ny * ww), (x + nx * ww, y + ny * ww)], 1.4)
        tint_mask(dst, mm, "1c4b2e", 0.62)

    # snake head at the tip
    hx0, hy0 = 45, 23
    hm = m_ellipse(h, w, hx0, hy0, 4.4, 3.4, -35)
    fill_mask(dst, dilate(hm, 1) & ~hm, "06130c")
    fill_mask(dst, hm, "4f9e52")
    fill_mask(dst, m_ellipse(h, w, hx0 - 1.2, hy0 - 1.1, 2.4, 1.5, -35) & hm, "8fd07b")
    blend_px(dst, 45, 22, "1a1a12", 255)
    blend_px(dst, 46, 21, "fff8c6", 255)
    # forked tongue
    fill_mask(dst, m_line(h, w, [(48, 20), (52, 17)], 1), "d2a6ea", 240)
    fill_mask(dst, m_line(h, w, [(48, 20), (52, 21)], 1), "d2a6ea", 240)

    # purple dew drops
    draw_drop(dst, 34, 24, 3.8, "a681c2", "f2e2ff", "442a60")
    draw_drop(dst, 24, 46, 3.0, "a681c2", "f2e2ff", "442a60")
    draw_drop(dst, 49, 39, 2.6, "a681c2", "f2e2ff", "442a60")
    draw_drop(dst, 13, 34, 2.2, "a681c2", "f2e2ff", "442a60")

    sparkle(dst, 53, 20, 2, "e7d2fb", "ffffff", 235)
    sparkle(dst, 10, 22, 2, "d8bbf0", "ffffff", 220)
    for (x, y) in [(57, 37), (5, 42), (32, 5), (42, 58)]:
        dot_glow(dst, x, y, "c6a8e2", 190, 1)

    return dst


def ing_xuantiesha():
    """玄铁砂 — 玄铁砂粒与矿石"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 34, 31, 30, "527d9d", 86, 5, 2.2)
    add_glow(dst, 25, 22, 22, 20, "9ecdea", 40, 4, 2.0)

    # main ore rock: faceted silhouette
    rock = m_poly(h, w, [(13, 42), (16, 29), (24, 20), (36, 17), (46, 23), (52, 34), (50, 45), (42, 53), (28, 55), (18, 50)])
    fill_mask(dst, dilate(rock, 1) & ~rock, "060b11")
    fill_mask(dst, rock, "34424f")

    # facets
    facets = [
        ([(13, 42), (16, 29), (24, 20), (30, 26), (28, 38), (20, 46)], "6c8296", "8fa9bd"),
        ([(24, 20), (36, 17), (46, 23), (42, 30), (30, 26)], "536a7d", "7e99ad"),
        ([(30, 26), (42, 30), (50, 44), (42, 53), (28, 55), (28, 38)], "293745", "3f5265"),
        ([(20, 46), (28, 38), (28, 55), (18, 50)], "17222e", "263646"),
        ([(46, 23), (52, 34), (50, 45), (42, 30)], "1d2a37", "2f4254"),
    ]
    for pts, base, hi in facets:
        mm = m_poly(h, w, pts) & rock
        fill_mask(dst, mm, base)
        # highlight toward the top-left edge
        hh = m_poly(h, w, pts) & rock & dilate(erode(mm, 1), 1) & ~erode(mm, 1)
        fill_mask(dst, hh, hi, 200)

    # bright facet ridges
    for pts in [[(16, 29), (24, 20), (36, 17)], [(24, 20), (30, 26), (42, 30)], [(30, 26), (28, 38)], [(28, 38), (28, 55)]]:
        fill_mask(dst, m_line(h, w, pts, 1.2) & rock, "b8d5e8", 180)

    # blue metal veins
    for pts in [[(20, 44), (26, 39), (25, 31), (33, 27)], [(36, 36), (43, 40), (44, 46)], [(33, 44), (36, 50)]]:
        fill_mask(dst, m_line(h, w, pts, 2) & rock, "7fb8d7", 200)
        fill_mask(dst, m_line(h, w, pts, 1) & rock, "e3f6ff", 230)

    # sand heap: many dark grains
    rng = np.random.default_rng(21)
    heap = m_ellipse(h, w, 31, 56, 17, 5.4)
    fill_mask(dst, heap, "1d2834")
    for i in range(160):
        a = rng.uniform(0, math.pi)
        rr = rng.uniform(0, 1) ** 0.6
        gx = int(31 + math.cos(a) * rr * 16.5)
        gy = int(56 + math.sin(a) * rr * 5.0)
        if 0 <= gx < w and 0 <= gy < h:
            col = ["0c131a", "2e3d4c", "52687d", "8eb2cb", "c8e0ef"][int(rng.integers(0, 5))]
            blend_px(dst, gx, gy, col, 235)
    # a few stray grains
    for (gx, gy) in [(6, 57), (10, 60), (55, 57), (58, 53), (22, 61), (44, 60), (52, 60), (14, 52)]:
        blend_px(dst, gx, gy, ["2e3d4c", "8eb2cb", "c8e0ef"][int(rng.integers(0, 3))], 230)

    # small crystals
    for (cx_, cy_, sz, rot) in [(49, 25, 4.2, 20), (14, 49, 3.0, -15)]:
        a = math.radians(rot)
        pts = [(cx_ + math.cos(a + k * 1.2) * sz * (1.0 if k % 2 == 0 else 0.7),
                cy_ + math.sin(a + k * 1.2) * sz * (1.0 if k % 2 == 0 else 0.7)) for k in range(6)]
        mm = m_poly(h, w, pts)
        fill_mask(dst, dilate(mm, 1) & ~mm, "060b11")
        fill_mask(dst, mm, "4d6a82")
        fill_mask(dst, m_poly(h, w, [(cx_ - 1, cy_ - 2), (cx_ + 1, cy_ - 2), (cx_, cy_ + 1)]) & mm, "d7eefb")
        blend_px(dst, int(cx_), int(cy_), "ffffff", 255)

    # blue glints
    sparkle(dst, 24, 22, 3, "d9f2ff", "ffffff", 245)
    sparkle(dst, 43, 24, 2, "bfe4f8", "ffffff", 225)
    sparkle(dst, 53, 50, 2, "bfe4f8", "ffffff", 220)
    for (x, y) in [(10, 26), (37, 10), (58, 38), (33, 44)]:
        dot_glow(dst, x, y, "a9d8f2", 210, 1)

    return dst


def ing_wugenshui():
    """无根水 — 悬浮水滴与玉瓶"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 36, 30, 31, "6acbd6", 96, 5, 2.2)
    add_glow(dst, 32, 12, 22, 16, "baf3f8", 60, 4, 2.0)

    # jade bottle silhouette
    body = m_ellipse(h, w, 32, 46, 12.2, 11.2)
    neck = m_poly(h, w, [(28, 25), (36, 25), (36, 39), (40, 42), (24, 42), (28, 39)])
    lip = m_ellipse(h, w, 32, 24, 7.4, 2.8)
    bottle = body | neck | lip
    fill_mask(dst, dilate(bottle, 1) & ~bottle, "06171a")

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tt = np.clip((xx - 19) / 27.0, 0, 1)
    jade = ["0b2f2d", "11423e", "1d5e56", "2d7e70", "489b88", "6dbba4", "97d8c2", "c5f0e0", "edfff8"]
    fill_gradient(dst, bottle, jade, tt, outline=None)

    # glassy highlight streaks
    fill_mask(dst, m_ellipse(h, w, 25, 44, 3.2, 8.4, -6) & bottle, "d6fff2", 150)
    fill_mask(dst, m_ellipse(h, w, 24, 43, 1.4, 4.5, -6) & bottle, "ffffff", 190)
    fill_mask(dst, m_ellipse(h, w, 38, 51, 3.4, 4.2, 20) & bottle, "062a2c", 80)

    # neck gold band + red cord
    cb = neck & (yy > 26) & (yy < 30)
    fill_mask(dst, cb, "d9b45c")
    fill_mask(dst, cb & (yy < 27.2), "f7dd97")
    fill_mask(dst, cb & (yy > 28.6), "8d6a2e")
    fill_mask(dst, ellipse_ring_mask(h, w, 32, 24, 7.4, 2.8, 0, 1.6, 0, 360, 30), "f0d488")
    fill_mask(dst, m_ellipse(h, w, 32, 24.8, 5.5, 1.8), "0b3138")
    # small red tassel / cord
    fill_mask(dst, m_line(h, w, [(39.5, 29), (44, 32), (46, 38)], 1.5), "b7372b")
    fill_mask(dst, m_line(h, w, [(44, 32), (46, 38), (45, 43)], 1.2), "e3543f")
    fill_mask(dst, m_disc(h, w, 46, 41, 1.5), "e3543f")

    # water motif on the bottle
    for (cx_, cy_, rx_, ry_, a0, a1) in [(32, 46, 6.5, 2.6, 180, 360), (32, 49, 5.2, 2.0, 0, 180), (32, 52, 5.8, 2.0, 190, 350)]:
        mm = ellipse_ring_mask(h, w, cx_, cy_, rx_, ry_, 0, 1.2, a0, a1, 30) & bottle
        tint_mask(dst, mm, "d0f8ec", 0.68)

    # floating water drop above the mouth
    draw_drop(dst, 32, 12, 6.6, "79d9e3", "f4ffff", "185670")
    fill_mask(dst, m_ellipse(h, w, 29.5, 14, 1.6, 2.6, -18), "ffffff", 240)
    # satellites
    draw_drop(dst, 48, 14, 2.8, "8de3ea", "ffffff", "236076")
    draw_drop(dst, 17, 18, 2.4, "8de3ea", "ffffff", "236076")
    draw_drop(dst, 52, 30, 1.8, "8de3ea", "ffffff", "236076")

    # mist sparkles
    sparkle(dst, 14, 34, 2, "d7fbff", "ffffff", 235)
    sparkle(dst, 51, 44, 2, "c2f2f8", "ffffff", 220)
    for (x, y) in [(20, 8), (43, 6), (57, 20), (7, 48), (57, 50), (32, 61)]:
        dot_glow(dst, x, y, "b3eef6", 200, 1)

    return dst


def ing_jiaogu():
    """蛟骨 — 弯曲蛟骨"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 34, 31, 31, "438a89", 88, 5, 2.2)
    add_glow(dst, 30, 26, 23, 22, "b7f1e7", 38, 4, 2.0)

    bone_ramp = ["33433f", "4f625c", "6f8279", "92a196", "b6bca9", "d4cfb6", "ebe3c6", "fbf5dd", "fffdf2"]

    # ribs first (behind the spine)
    rib_ctrl = [
        [(26, 30), (36, 33), (47, 33), (54, 28)],
        [(36, 20), (45, 24), (52, 29), (55, 37)],
        [(20, 42), (30, 46), (42, 47), (51, 44)],
        [(23, 22), (30, 18), (38, 17)],
    ]
    for i, rc in enumerate(rib_ctrl):
        draw_tube(dst, rc, [6.0, 5.2, 3.8, 1.4][:len(rc)], bone_ramp, outline="0b1211", vein="fffbe4", vein_w=1.0)

    # curved spine
    spine_ctrl = [(12, 52), (15, 42), (22, 32), (32, 24), (42, 17), (51, 15), (57, 19), (59, 25)]
    draw_tube(dst, spine_ctrl, [10.5, 10.5, 10.0, 9.4, 8.4, 6.6, 4.4, 1.4], bone_ramp, outline="0b1211", vein="fffbe4", vein_w=1.4)

    # vertebra knobs / segment bands
    path = catmull(spine_ctrl, 12)
    for i in range(4, len(path) - 4, 6):
        x, y = path[i]
        fill_mask(dst, m_ellipse(h, w, x, y, 4.2, 3.4, (i * 17) % 50 - 25), "e6dfc3", 150)
        blend_px(dst, int(x) - 1, int(y) - 1, "fffbe8", 220)

    # crack lines
    for pts in [[(18, 39), (21, 35), (24, 35)], [(29, 26), (33, 22)], [(45, 16), (48, 19), (52, 18)]]:
        tint_mask(dst, m_line(h, w, pts, 1), "4f625c", 0.55)

    # cyan spirit wisps
    draw_tube(dst, [(20, 19), (26, 14), (34, 12)], [3.0, 2.4, 1.0], ["1e5b58", "34938d", "6bcfc4", "bdf7ed"], outline=None)
    draw_tube(dst, [(47, 41), (53, 45), (58, 44)], [2.6, 2.0, 0.9], ["1e5b58", "34938d", "6bcfc4", "bdf7ed"], outline=None)

    sparkle(dst, 20, 13, 2, "d5fff8", "ffffff", 230)
    sparkle(dst, 56, 42, 2, "c4f5ed", "ffffff", 220)
    for (x, y) in [(7, 26), (55, 7), (44, 55), (8, 47)]:
        dot_glow(dst, x, y, "9fe8de", 190, 1)

    return dst


def ing_yuehualu():
    """月华露 — 弯月与发光露珠"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 30, 30, 31, 31, "7d9ddd", 92, 5, 2.2)
    add_glow(dst, 42, 45, 22, 20, "d7f6ff", 70, 4, 2.0)
    add_glow(dst, 30, 24, 22, 22, "ffd982", 46, 4, 2.0)

    # crescent moon
    moon = m_disc(h, w, 30, 28, 20) & ~m_disc(h, w, 41.5, 22.5, 18.2)
    moon &= ~m_disc(h, w, 43, 41, 8.0)  # let the dew drop breathe
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tt = np.clip((yy - 8) / 38.0, 0, 1)
    moon_ramp = ["3f5877", "5c7b9c", "7d9fb8", "9dbfd2", "bcd9e4", "d9edf1", "f0fbfa", "ffffff"]
    fill_gradient(dst, moon, moon_ramp, tt, outline="08111c")

    # gold edge glow on the moon's inner rim
    inner = moon & dilate(~moon, 3)
    tint_mask(dst, inner, "ffe6a0", 0.45)
    fill_mask(dst, m_ellipse(h, w, 20, 22, 5.0, 8.0, 25) & moon, "fff6cb", 100)

    # glowing dew drop
    du = m_disc(h, w, 42, 44, 10) | m_poly(h, w, [(37, 38), (42, 30), (47, 38)])
    add_glow(dst, 42, 43, 17, 17, "c8f5ff", 110, 5, 2.0)
    draw_drop(dst, 42, 42, 8.2, "7fd9e8", "ffffff", "2a6687")
    blend_px(dst, 39, 41, "ffffff", 255)
    blend_px(dst, 40, 41, "ffffff", 230)

    # small dew drops
    draw_drop(dst, 52, 16, 2.8, "9fe5ef", "ffffff", "2a6687")
    draw_drop(dst, 14, 43, 2.6, "9fe5ef", "ffffff", "2a6687")
    draw_drop(dst, 53, 36, 2.0, "9fe5ef", "ffffff", "2a6687")

    # little night clouds at the moon base
    for (cx_, cy_, rx_, ry_) in [(15, 51, 8, 2.5), (25, 54, 9, 2.2)]:
        c = m_ellipse(h, w, cx_, cy_, rx_, ry_)
        fill_mask(dst, dilate(c, 1) & ~c, "08111c")
        fill_mask(dst, c, "26415c")
        fill_mask(dst, m_ellipse(h, w, cx_ - 2, cy_ - 1, rx_ * 0.5, ry_ * 0.5) & c, "567b9a", 190)

    sparkle(dst, 12, 12, 3, "fff3c2", "ffffff", 245)
    sparkle(dst, 55, 8, 2, "ffe7a8", "ffffff", 235)
    sparkle(dst, 8, 30, 2, "e5f8ff", "ffffff", 225)
    for (x, y) in [(20, 8), (49, 26), (30, 56), (57, 47), (34, 3)]:
        dot_glow(dst, x, y, "ffe8a8", 215, 1)
        dot_glow(dst, x + 2, y + 3, "bfe7ff", 150, 0)

    return dst


def ing_dimai():
    """地脉根 — 盘结根须与地气"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 32, 34, 31, 30, "a98a3e", 82, 5, 2.2)
    add_glow(dst, 30, 22, 25, 22, "7dbb6a", 52, 4, 2.0)

    # soil mound
    soil = m_ellipse(h, w, 32, 56, 22, 6.0)
    fill_mask(dst, dilate(soil, 1) & ~soil, "0f0b06")
    fill_mask(dst, soil, "3b2c18")
    fill_mask(dst, m_ellipse(h, w, 32, 54.5, 16, 3.0), "5e4824")
    rng = np.random.default_rng(3)
    for i in range(34):
        gx = int(rng.integers(12, 52)); gy = int(rng.integers(52, 61))
        if soil[gy, gx]:
            blend_px(dst, gx, gy, ["d3a65a", "7a5a2e", "1c140c"][i % 3], 200)

    root_ramp = ["2e1c10", "4b2f17", "6e4620", "90612d", "b5813f", "d4a458", "efc478", "ffe4a4"]

    # side roots
    for ctrl, ws in [
        ([(28, 44), (20, 49), (13, 48), (8, 52)], [7, 5.5, 3.8, 1.4]),
        ([(25, 33), (17, 30), (11, 32), (7, 36)], [5.8, 4.6, 3.0, 1.2]),
        ([(35, 22), (43, 19), (50, 19), (54, 14)], [5.4, 4.2, 2.8, 1.1]),
        ([(32, 48), (40, 52), (48, 51), (54, 55)], [6.5, 5.0, 3.4, 1.2]),
        ([(37, 35), (46, 35), (52, 39)], [5.0, 3.6, 1.2]),
    ]:
        draw_tube(dst, ctrl, ws, root_ramp, outline="0f0b06", vein="ffe7ae", vein_w=1.0)

    # main gnarled root
    ctrl = [(31, 55), (29, 45), (24, 36), (25, 27), (32, 20), (40, 15)]
    draw_tube(dst, ctrl, [12.5, 11.0, 9.6, 8.6, 6.8, 3.2], root_ramp, outline="0f0b06", vein="ffe7ae", vein_w=1.4)

    # knot
    fill_mask(dst, m_ellipse(h, w, 31, 27, 6.2, 5.0, 20), "6e4620")
    fill_mask(dst, m_ellipse(h, w, 30, 26, 4.0, 2.8, 20), "b5813f")
    fill_mask(dst, m_ellipse(h, w, 29, 25, 2.0, 1.2, 20), "ffe4a4")

    # root texture strokes
    for pts in [[(30, 49), (27, 43), (26, 38)], [(34, 39), (36, 32), (38, 26)], [(26, 21), (30, 17)], [(20, 48), (15, 49)]]:
        tint_mask(dst, m_line(h, w, pts, 1), "3b2512", 0.5)
    for pts in [[(31, 51), (29, 45)], [(27, 37), (28, 30)], [(35, 20), (39, 16)]]:
        tint_mask(dst, m_line(h, w, pts, 1), "ffe7ae", 0.5)

    # green sprout leaves on top
    green = ["143f26", "1f5a34", "2f7a42", "489c52", "6fc468", "9ce08a", "c8f5ab"]
    draw_leaf(dst, (38, 16), (23, 8), 5.0, -1.6, green, outline="07130b", vein="dff8b9")
    draw_leaf(dst, (40, 14), (52, 5), 4.6, 1.8, green, outline="07130b", vein="dff8b9")
    draw_leaf(dst, (40, 15), (55, 19), 3.6, 1.2, green, outline="07130b", vein="dff8b9")

    # golden earth-energy motes
    for (x, y) in [(22, 37), (33, 33), (46, 43), (17, 27), (45, 26), (26, 50)]:
        dot_glow(dst, x, y, "ffe38a", 230, 1)
        blend_px(dst, x, y, "fff9d4", 255)
    sparkle(dst, 14, 16, 2, "ffe7a0", "ffffff", 235)
    sparkle(dst, 53, 36, 2, "ffe7a0", "ffffff", 225)

    return dst


def ing_fenghuangjin():
    """凤凰烬 — 凤凰羽毛与余烬"""
    h = w = 64
    dst = blank(w, h)
    add_glow(dst, 34, 32, 31, 31, "f07a2d", 108, 5, 2.2)
    add_glow(dst, 44, 20, 24, 22, "ffe184", 58, 4, 2.0)

    spine_ctrl = [(18.0, 53.0), (25.0, 44.0), (32.0, 37.0), (39.0, 30.0), (44.0, 24.0), (49.0, 17.0), (53.0, 11.0)]
    sp = catmull(spine_ctrl, 10)
    n = len(sp)
    vane = stamp_path(h, w, sp, [2.6] * n)

    # barbs: tapered leaves fanning from the spine toward the tip -> serrated feather vane
    barb_paths = []
    for i in range(5, n - 4, 8):
        x, y = sp[i]; x2, y2 = sp[i + 1]
        tx, ty = x2 - x, y2 - y
        ln = math.hypot(tx, ty) or 1.0
        tx /= ln; ty /= ln
        nx, ny = -ty, tx
        t = i / (n - 1)
        base_len = 4.5 + 10.5 * math.sin(math.pi * min(1.0, 0.12 + t * 0.90)) ** 0.7
        for sgn in (-1, 1):
            ll = base_len * (0.94 if sgn < 0 else 1.0)
            ex = x + nx * sgn * ll * 0.80 + tx * ll * 1.05
            ey = y + ny * sgn * ll * 0.80 + ty * ll * 1.05
            mx_ = x + nx * sgn * ll * 0.48 + tx * ll * 0.30
            my_ = y + ny * sgn * ll * 0.48 + ty * ll * 0.30
            bpath = catmull([(x, y), (mx_, my_), (ex, ey)], 5)
            bws = list(np.interp(np.linspace(0, 1, len(bpath)), [0, 0.35, 1.0], [1.2, 3.4, 0.6]))
            vane |= stamp_path(h, w, bpath, bws)
            barb_paths.append(bpath)

    fill_mask(dst, dilate(vane, 1) & ~vane, "1c0604")
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tt = np.clip((58.0 - yy) / 50.0, 0, 1)
    framp = ["4a1708", "7a2a10", "a83d16", "cb5520", "e3752a", "f19a3c", "fbc55c", "ffe08e", "fff4c4"]
    fill_gradient(dst, vane, framp, tt, outline=None)

    # barb hatch lines (subtle)
    for bp in barb_paths[::2]:
        bm = m_line(h, w, bp[2:-2], 1) & vane
        tint_mask(dst, bm, "7a260d", 0.28)

    # central shaft
    fill_mask(dst, stamp_path(h, w, sp, [2.0] * n), "fff3c0", 230)
    fill_mask(dst, stamp_path(h, w, sp, [1.0] * n), "ffffff", 220)
    fill_mask(dst, stamp_path(h, w, sp[2:17], [2.8] * 15), "fff8d4", 200)

    # phoenix-feather eye near the upper third
    ex, ey = 47.0, 20.5
    fill_mask(dst, m_ellipse(h, w, ex, ey, 4.6, 3.8, -28), "2b0c06")
    fill_mask(dst, m_ellipse(h, w, ex, ey, 3.8, 3.0, -28), "f09a3c")
    fill_mask(dst, m_ellipse(h, w, ex, ey, 2.7, 2.1, -28), "8fd4c4")
    fill_mask(dst, m_ellipse(h, w, ex, ey, 1.3, 1.0, -28), "fff9d8")
    blend_px(dst, 45, 19, "ffffff", 250)

    # flame at the quill
    flame_ramp = ["8f2415", "c33a1c", "e85a22", "f58a2e", "fbb744", "ffe38a", "fff6c4"]
    fill_flame_blade(dst, 17, 55, -70, 0, 13, 8, 10, ramp=flame_ramp, outline="2a0806")
    fill_flame_blade(dst, 15, 55, -110, 0, 9, 6, 6, ramp=flame_ramp, outline="2a0806")

    # embers
    for (x, y, r) in [(12, 23, 2), (50, 51, 2), (56, 35, 2), (34, 8, 2)]:
        sparkle(dst, x, y, r, "ffe38a", "ffffff", 240)
    for (x, y) in [(24, 14), (8, 30), (40, 58), (58, 48), (32, 3), (54, 28)]:
        dot_glow(dst, x, y, "ffc461", 230, 1)
        blend_px(dst, x, y, "fff4c0", 255)

    return dst


ING_DEFS = [
    ("chilingzhi", "赤灵芝", ing_chilingzhi),
    ("hantanlian", "寒潭莲", ing_hantanlian),
    ("zhusha", "朱砂", ing_zhusha),
    ("leijimu", "雷击木", ing_leijimu),
    ("xuejiecao", "血竭草", ing_xuejiecao),
    ("shedacao", "蛇涎草", ing_shedacao),
    ("xuantiesha", "玄铁砂", ing_xuantiesha),
    ("wugenshui", "无根水", ing_wugenshui),
    ("jiaogu", "蛟骨", ing_jiaogu),
    ("yuehualu", "月华露", ing_yuehualu),
    ("dimai", "地脉根", ing_dimai),
    ("fenghuangjin", "凤凰烬", ing_fenghuangjin),
]


def build_ingredients(out_dir=None):
    out_dir = Path(out_dir) if out_dir else ING_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    for iid, name, fn in ING_DEFS:
        arr = fn()
        Image.fromarray(arr, "RGBA").save(out_dir / f"{iid}.png", optimize=True)
        print("ingredient", iid, arr.shape, "opaque%%=%.1f" % (100.0 * (arr[..., 3] > 0).mean()))
    return out_dir



# ===========================================================================
# UI ICONS — 32x32, white/gold main body, dark ink outline
# ===========================================================================

FONT_PIXEL = ROOT / "assets" / "fonts" / "FusionPixel12.ttf"


def _ui_ty():
    return (np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5) / 32.0


def _ui_tx():
    return (np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5) / 32.0


def star_points(cx, cy, R, r, n=5, rot=-90.0):
    pts = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180.0 / n)
        rr = R if i % 2 == 0 else r
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return pts


def _heart_mask(h=32, w=32, cx=16.0, cy=15.0):
    m = m_disc(h, w, cx - 5.0, cy - 4.3, 5.7) | m_disc(h, w, cx + 5.0, cy - 4.3, 5.7)
    m |= m_poly(h, w, [(cx - 10.5, cy - 2.0), (cx, cy + 12.8), (cx + 10.5, cy - 2.0)])
    return m


def ui_qi():
    h = w = 32
    dst = blank(w, h)

    def spiral(a0, turns, r0, r1, w0, w1, n=40):
        pts = []
        for i in range(n + 1):
            t = i / n
            th = math.radians(a0) + t * turns * 2 * math.pi
            rr = r0 + (r1 - r0) * t
            pts.append((16 + math.cos(th) * rr, 16 + math.sin(th) * rr))
        ws = [w0 + (w1 - w0) * i / n for i in range(n + 1)]
        return stamp_path(h, w, pts, ws)

    m1 = spiral(-90, 1.2, 2.0, 12.2, 4.6, 1.0)
    m2 = spiral(90, 1.15, 2.0, 11.8, 4.2, 1.0)
    m = m1 | m2
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip(np.sqrt((xx - 16) ** 2 + (yy - 16) ** 2) / 14.0, 0, 1)
    fill_gradient(dst, m, ["fff9e8", "f2e9d1", "dcc890", "c9a457", "9a7a3f"], t * 0.95, outline=None)
    # cyan core
    fill_mask(dst, m_disc(h, w, 16, 16, 3.3), "0c1a1e")
    fill_mask(dst, m_disc(h, w, 16, 16, 2.3), "b9f2e8")
    blend_px(dst, 15, 15, "ffffff", 255)
    blend_px(dst, 26, 7, "b9f2e8", 240)
    blend_px(dst, 5, 24, "b9f2e8", 240)
    return dst


def ui_hp():
    h = w = 32
    dst = blank(w, h)
    m = _heart_mask(h, w, 16, 15)
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = (np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5)
    t = np.clip((ty - 5) / 24.0, 0, 1)
    fill_gradient(dst, m, ["ffe6d8", "ffb49f", "ff7f66", "e3543f", "bf3a30", "8f2a27", "621a1b"], t, outline=None)
    fill_mask(dst, m_ellipse(h, w, 11, 10.6, 3.2, 1.8, -25) & m, "fff3ea", 235)
    fill_mask(dst, m_ellipse(h, w, 9.5, 12.5, 1.2, 1.2) & m, "ffffff", 255)
    tint_mask(dst, m & (np.mgrid[0:32, 0:32][1] > 22), "5b1718", 0.25)
    return dst


def ui_block():
    h = w = 32
    dst = blank(w, h)
    shield = m_poly(h, w, [(16, 2.5), (27, 5.8), (26, 14.5), (21.5, 21.3), (16, 28), (10.5, 21.3), (6, 14.5), (5, 5.8)])
    inner = erode(shield, 2)
    fill_mask(dst, dilate(shield, 1) & ~shield, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, shield, ["fff2c4", "e8c16b", "c9a457", "9a7a3f", "6b5128"], np.clip((ty - 3) / 25, 0, 1), outline=None)
    fill_gradient(dst, inner, ["eaf7ff", "b6d8e8", "7ea7c0", "4d7490", "31506a", "1e3448"], np.clip((ty - 5) / 22, 0, 1), outline=None)
    # centre ridge + emblem
    fill_mask(dst, m_line(h, w, [(16, 7), (16, 23)], 1.3) & inner, "dff3ff", 210)
    fill_mask(dst, m_poly(h, w, [(16, 12), (19.5, 16), (16, 20), (12.5, 16)]) & inner, "ffe6a0")
    fill_mask(dst, m_poly(h, w, [(16, 14), (17.5, 16), (16, 18), (14.5, 16)]) & inner, "fffbe4")
    fill_mask(dst, m_ellipse(h, w, 10, 10, 2.2, 4.5, 20) & inner, "ffffff", 100)
    return dst


def ui_strength():
    h = w = 32
    dst = blank(w, h)
    arrow = m_poly(h, w, [(16, 1.5), (26, 12), (20.5, 12), (20.5, 20), (11.5, 20), (11.5, 12), (6, 12)])
    fill_mask(dst, dilate(arrow, 1) & ~arrow, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    fill_gradient(dst, arrow, ["fff3c6", "ffc263", "f08232", "d14a28", "8f2a27"], np.clip((ty - 2) / 20, 0, 1), outline=None)

    # clenched fist
    fist = m_ellipse(h, w, 16, 22.6, 8.2, 7.0) | m_poly(h, w, [(10.5, 25), (21.5, 25), (22.5, 29.5), (9.5, 29.5)])
    thumb = m_ellipse(h, w, 8.6, 22.4, 2.6, 4.2, -8)
    fm = fist | thumb
    fill_mask(dst, dilate(fm, 1) & ~fm, INK)
    fill_gradient(dst, fm, ["fffbea", "f2e7c8", "d6c295", "ab9360", "75603a"], np.clip((ty - 15) / 15, 0, 1), outline=None)
    # finger separations
    for fx in (13, 16, 19):
        fill_mask(dst, m_line(h, w, [(fx, 16.8), (fx, 23.6)], 1.2) & fist, "6e5b3a")
    fill_mask(dst, m_line(h, w, [(11, 24), (21, 24)], 1.2) & fist, "8a7449", 220)
    # cuff
    cuff = m_poly(h, w, [(9.5, 27.5), (22.5, 27.5), (23, 30.5), (9, 30.5)])
    fill_mask(dst, dilate(cuff, 1) & ~cuff, INK)
    fill_gradient(dst, cuff, ["fff2c4", "e8c16b", "c9a457", "9a7a3f"], ty / 32, outline=None)
    fill_mask(dst, m_ellipse(h, w, 14, 17.2, 3.2, 1.4, -20) & fm, "ffffff", 180)
    return dst


def ui_poison():
    h = w = 32
    dst = blank(w, h)
    add_glow(dst, 16, 16, 17, 18, "8bc45e", 96, 4, 2.0)
    skull = m_ellipse(h, w, 16, 13.2, 9.7, 8.7)
    skull |= m_ellipse(h, w, 16, 22.0, 5.8, 5.2)
    skull |= m_poly(h, w, [(11, 18), (21, 18), (21, 24), (16, 28.5), (11, 24)])
    fill_mask(dst, dilate(skull, 1) & ~skull, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    fill_gradient(dst, skull, ["f4ffde", "dcecae", "b9d27a", "8caf53", "5f7d37", "3e5525"], np.clip((ty - 5) / 22, 0, 1), outline=None)
    # eye sockets
    ey = m_ellipse(h, w, 12, 13.7, 3.1, 3.7, -8) | m_ellipse(h, w, 20, 13.7, 3.1, 3.7, 8)
    fill_mask(dst, ey, "0a0e0b")
    fill_mask(dst, m_ellipse(h, w, 11.2, 12.5, 1.0, 1.0) & ey, "b6e060", 240)
    fill_mask(dst, m_ellipse(h, w, 19.2, 12.5, 1.0, 1.0) & ey, "b6e060", 240)
    # nose
    fill_mask(dst, m_poly(h, w, [(16, 17.2), (13.9, 21.0), (18.1, 21.0)]), "0a0e0b")
    # teeth
    for tx_ in (13.3, 16, 18.7):
        fill_mask(dst, m_line(h, w, [(tx_, 23.5), (tx_, 28.0)], 1.2), "1a2414")
    fill_mask(dst, m_line(h, w, [(11.5, 23.6), (20.5, 23.6)], 1.2), "1a2414")
    fill_mask(dst, m_ellipse(h, w, 11.3, 8.2, 3.0, 1.6, -25) & skull, "ffffff", 160)
    # poison bubbles
    for (bx, by, br) in [(26, 8, 2.2), (5.5, 23, 1.8), (27.5, 20, 1.4)]:
        fill_mask(dst, m_disc(h, w, bx, by, br + 0.9), INK)
        fill_mask(dst, m_disc(h, w, bx, by, br), "9bcf62")
        blend_px(dst, bx - 1, by - 1, "f2ffc0", 240)
    return dst


def ui_vulnerable():
    h = w = 32
    dst = blank(w, h)
    shield = m_poly(h, w, [(16, 2.5), (27, 5.8), (26, 14.5), (21.5, 21.3), (16, 28), (10.5, 21.3), (6, 14.5), (5, 5.8)])
    # chip off the top-right corner to look broken
    chip = m_poly(h, w, [(22.5, 3.5), (28.5, 5.3), (26.8, 11.5), (23.2, 10.2), (24.5, 7.2)])
    shield = shield & ~chip
    crack = m_line(h, w, [(17.5, 2.8), (14.2, 8.2), (18.2, 12.5), (13.2, 17.2), (16.2, 21.2), (14.0, 27.2)], 2.0)
    left = shield & ~dilate(crack, 1)
    fill_mask(dst, dilate(shield, 1) & ~shield, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    fill_gradient(dst, shield, ["fff6d8", "ffd08c", "f59c52", "e16c32", "b84820", "7c2a14"], np.clip((ty - 3) / 25, 0, 1), outline=None)
    # gold rim
    rim = shield & ~erode(shield, 2)
    fill_gradient(dst, rim, ["fff2c4", "e8c16b", "c9a457", "9a7a3f"], np.clip((ty - 3) / 25, 0, 1), outline=None)
    # dark crack + bright edge
    fill_mask(dst, crack & (shield | dilate(shield, 1)), "150a08")
    fill_mask(dst, m_line(h, w, [(18.5, 3.5), (15.4, 8.0), (19.2, 12.6)], 1), "ffe7a8", 180)
    # flying shards
    for pts in [[(25.5, 1.8), (29.8, 3.0), (27.0, 5.4)], [(28.0, 12.5), (31, 15.0), (26.8, 16.2)]]:
        sm = m_poly(h, w, pts)
        fill_mask(dst, dilate(sm, 1) & ~sm, INK)
        fill_mask(dst, sm, "ffbb6a")
    # impact tick marks
    for (x0, y0, x1, y1) in [(3, 4, 6, 5), (2.5, 10, 5.5, 10), (27, 20, 30, 22)]:
        fill_mask(dst, m_line(h, w, [(x0, y0), (x1, y1)], 1.3), "ffd88a", 230)
    return dst


def ui_weak():
    h = w = 32
    dst = blank(w, h)
    # downward violet arrow
    arrow = m_poly(h, w, [(16, 30), (5.5, 19), (11.5, 19), (11.5, 6), (20.5, 6), (20.5, 19), (26.5, 19)])
    fill_mask(dst, dilate(arrow, 1) & ~arrow, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    fill_gradient(dst, arrow, ["e9d9fb", "c5a8e6", "a681c2", "7d5b9e", "4c3569"], np.clip((ty - 4) / 24, 0, 1), outline=None)
    fill_mask(dst, m_line(h, w, [(14.5, 8), (14.5, 21)], 1.2) & arrow, "f6eaff", 190)

    # broken sword crossing the lower-left
    blade1 = m_poly(h, w, [(3.5, 24.0), (5.5, 20.0), (10.5, 20.6), (13.4, 23.4), (11.0, 26.6), (7.6, 25.8)])
    blade2 = m_poly(h, w, [(14.8, 16.6), (19.0, 12.6), (21.2, 14.2), (18.4, 18.4), (16.6, 19.0)])
    hilt = m_line(h, w, [(4.0, 25.8), (1.6, 29.0)], 2.6)
    allm = blade1 | blade2 | hilt
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    fill_gradient(dst, blade1, ["f7fbff", "cdd8e8", "9daec4", "63738c", "3d4b62"], np.clip((ty - 18) / 10, 0, 1), outline=None)
    fill_gradient(dst, blade2, ["f7fbff", "cdd8e8", "9daec4", "63738c"], np.clip((ty - 11) / 9, 0, 1), outline=None)
    fill_mask(dst, hilt, "9a6b3c")
    # small white glint on the broken blade
    blend_px(dst, 18, 14, "ffffff", 250)
    blend_px(dst, 19, 14, "ffffff", 220)
    return dst


def ui_regen():
    h = w = 32
    dst = blank(w, h)
    add_glow(dst, 16, 16, 17, 17, "7bd16a", 70, 4, 2.0)
    m = _heart_mask(h, w, 16, 15)
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    t = np.clip((ty - 5) / 24.0, 0, 1)
    fill_gradient(dst, m, ["eaffd2", "b9ef9c", "7fd06c", "4ba953", "2b7a3d", "1a5129"], t, outline=None)
    # white plus
    pm = m_poly(h, w, [(13.4, 8.5), (18.6, 8.5), (18.6, 12.4), (22.6, 12.4), (22.6, 17.6), (18.6, 17.6), (18.6, 21.5), (13.4, 21.5), (13.4, 17.6), (9.4, 17.6), (9.4, 12.4), (13.4, 12.4)])
    fill_mask(dst, dilate(pm, 1) & ~pm, "0e2a17")
    fill_mask(dst, pm, "f4ffe0")
    fill_mask(dst, pm & m_ellipse(h, w, 13, 11, 2.0, 3.0, -15), "ffffff", 255)
    # little leaf
    lf = m_poly(h, w, [(23.5, 8.2), (27.5, 4.0), (29.8, 5.6), (27.2, 9.3), (24.0, 10.2)])
    fill_mask(dst, dilate(lf, 1) & ~lf, "0e2a17")
    fill_mask(dst, lf, "8bd477")
    fill_mask(dst, m_line(h, w, [(24.5, 8.5), (28.4, 5.0)], 0.9) & lf, "e2ffc4", 240)
    return dst


def ui_stun():
    h = w = 32
    dst = blank(w, h)
    ad = np.linspace(0, 4.6 * math.pi, 60)
    pts = []
    for i, th in enumerate(ad):
        t = i / 59
        r = 1.0 + 10.2 * t
        pts.append((16 + math.cos(th) * r, 15.5 + math.sin(th) * r * 0.92))
    ws = [3.8 - 2.4 * i / 59 for i in range(60)]
    m = stamp_path(h, w, pts, ws)
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    t = np.clip((ty + tx) / 56.0, 0, 1)
    fill_gradient(dst, m, ["fffbe4", "ffe98e", "f6ce58", "d6a236", "9a6f22"], t, outline=None)
    # stars
    for (sx, sy, sz) in [(25.5, 6.0, 2.8), (5.8, 24.5, 2.2), (7.5, 6.5, 1.5)]:
        for d in range(1, int(sz) + 1):
            blend_px(dst, sx + d, sy, "fff6c0", 250 - d * 30)
            blend_px(dst, sx - d, sy, "fff6c0", 250 - d * 30)
            blend_px(dst, sx, sy + d, "fff6c0", 250 - d * 30)
            blend_px(dst, sx, sy - d, "fff6c0", 250 - d * 30)
        blend_px(dst, sx, sy, "ffffff", 255)
    return dst


def ui_sword():
    h = w = 32
    dst = blank(w, h)
    # blade along (13,20) -> (26,4)
    bp = catmull([(14, 19), (19, 13), (24, 7), (26, 4)], 10)
    bw = list(np.interp(np.linspace(0, 1, len(bp)), [0, 0.15, 0.45, 0.8, 1.0], [4.6, 5.4, 5.0, 3.2, 0.8]))
    blade = stamp_path(h, w, bp, bw)
    guard = stamp_path(h, w, [(7.5, 16.2), (18.5, 26.8)], 3.6)
    grip = stamp_path(h, w, [(11.2, 22.0), (5.2, 28.8)], 4.0)
    pommel = m_disc(h, w, 4.5, 29.5, 2.5)
    allm = blade | guard | grip | pommel
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, blade, ["ffffff", "e6f4fb", "b5d6e8", "7fa8c0", "4e738c"], np.clip((tx - 12) / 16, 0, 1), outline=None)
    fill_mask(dst, m_line(h, w, [(16, 17), (24.5, 6.5)], 1.2) & blade, "ffffff", 230)
    fill_gradient(dst, guard, ["fff6cc", "f0cf7c", "c9a457", "8c6c32"], np.clip((ty - 15) / 14, 0, 1), outline=None)
    fill_gradient(dst, grip, ["e3a08d", "b5533f", "7c2a27", "4a1818"], np.clip((tx - 5) / 9, 0, 1), outline=None)
    for i in range(3):
        fill_mask(dst, m_line(h, w, [(10.5 - i * 1.4, 20.6 + i * 1.4), (8.2 - i * 1.4, 18.8 + i * 1.4)], 1.0) & grip, "3c1111")
    fill_gradient(dst, pommel, ["fff2c0", "e8c16b", "c9a457", "8a6a30"], ty / 32, outline=None)
    blend_px(dst, 4, 29, "fff9dc", 255)
    return dst


def ui_cauldron():
    h = w = 32
    dst = blank(w, h)
    # handles
    h1 = m_line(h, w, [(8.2, 12), (8.2, 5.8), (12.0, 5.8), (12.0, 12)], 2.2)
    h2 = m_line(h, w, [(20.0, 12), (20.0, 5.8), (23.8, 5.8), (23.8, 12)], 2.2)
    # bowl
    bowl = m_ellipse(h, w, 16, 17.2, 10.6, 7.2) & (np.mgrid[0:32, 0:32][0] >= 11.6)
    # legs
    legs = m_line(h, w, [(10.6, 21.5), (9.2, 28.5)], 3.0) | m_line(h, w, [(16, 22.5), (16, 30)], 3.0) | m_line(h, w, [(21.4, 21.5), (22.8, 28.5)], 3.0)
    legfeet = m_disc(h, w, 9.2, 28.3, 2.1) | m_ellipse(h, w, 16, 29.7, 2.3, 1.6) | m_disc(h, w, 22.8, 28.3, 2.1)
    allm = bowl | h1 | h2 | legs | legfeet
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    t = np.clip(((tx / 32.0) * 0.55 + (ty / 32.0) * 0.45), 0, 1)
    fill_gradient(dst, bowl, ["fff1b6", "efd07c", "d5a94e", "b18133", "855b24", "5b3b16"], t, outline=None)
    fill_gradient(dst, h1 | h2, ["fff1b6", "e3b95e", "b98a39", "825e25"], t, outline=None)
    fill_gradient(dst, legs | legfeet, ["f7d98c", "d8ae55", "a67a30", "6f4e1d"], t, outline=None)
    # rim + glowing mouth
    rim = m_line(h, w, [(5.4, 11.4), (26.6, 11.4)], 2.6)
    fill_mask(dst, rim, "1b1108")
    fill_mask(dst, m_line(h, w, [(6.0, 11.0), (26.0, 11.0)], 1.6), "f5d27a")
    fill_mask(dst, m_ellipse(h, w, 16, 12.0, 8.0, 2.0), "ffc24a")
    fill_mask(dst, m_ellipse(h, w, 16, 11.8, 4.8, 1.2), "fff0a0")
    # bowl light + highlight
    fill_mask(dst, m_ellipse(h, w, 13, 17.5, 4.0, 3.0) & bowl, "ffe8a2", 110)
    # embers / steam
    for (sx, sy) in [(12, 3.0), (16, 2.2), (20, 3.6)]:
        blend_px(dst, sx, sy, "ffd784", 220)
        blend_px(dst, sx, sy - 1, "fff0b8", 170)
    for (sx, sy) in [(25.5, 14), (6.5, 16), (26, 22)]:
        blend_px(dst, sx, sy, "ffd784", 220)
    return dst


def ui_meditate():
    h = w = 32
    dst = blank(w, h)
    # aura
    fill_mask(dst, ellipse_ring_mask(h, w, 16, 16.5, 14.6, 14.4, 0, 1.3, 0, 360, 60), "e8c56c", 110)
    # body silhouette
    head = m_disc(h, w, 16, 7.8, 3.3)
    torso = m_poly(h, w, [(12.3, 11.4), (19.7, 11.4), (21.2, 19.5), (10.8, 19.5)])
    arms = m_line(h, w, [(12.6, 12.6), (7.0, 18.6), (9.6, 21.2)], 2.7) | m_line(h, w, [(19.4, 12.6), (25.0, 18.6), (22.4, 21.2)], 2.7)
    legs = m_ellipse(h, w, 16, 23.3, 11.2, 4.3)
    knees = m_disc(h, w, 6.7, 22.3, 3.2) | m_disc(h, w, 25.3, 22.3, 3.2)
    hands = m_disc(h, w, 9.4, 21.0, 1.8) | m_disc(h, w, 22.6, 21.0, 1.8)
    allm = head | torso | arms | legs | knees | hands
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, allm, ["fffbe8", "f4e8c4", "ddc78f", "c9a457", "9a7a3f", "6c542c"], np.clip((ty - 4) / 26, 0, 1), outline=None)
    # silhouette separation lines
    fill_mask(dst, m_line(h, w, [(11, 14.5), (16, 17.8), (21, 14.5)], 1.0) & (torso | arms), "6e5a35", 200)
    fill_mask(dst, m_line(h, w, [(16, 16.5), (16, 20.4)], 1.1) & torso, "7e663c", 190)
    fill_mask(dst, m_line(h, w, [(10, 21.8), (16, 23.0), (22, 21.8)], 1.0) & legs, "7e663c", 190)
    # halo dot on the forehead
    blend_px(dst, 16, 6, "fff5c0", 255)
    blend_px(dst, 15, 12, "fff2c0", 220)
    blend_px(dst, 17, 12, "fff2c0", 220)
    return dst


def ui_lantern():
    h = w = 32
    dst = blank(w, h)
    add_glow(dst, 16, 15, 17, 18, "ff9b3d", 110, 4, 2.0)
    # string
    fill_mask(dst, m_line(h, w, [(16, 0), (16, 5)], 1.3), "d9b45c")
    # top / bottom caps
    topcap = m_poly(h, w, [(10.5, 5.0), (21.5, 5.0), (22.5, 8.0), (9.5, 8.0)])
    botcap = m_poly(h, w, [(9.5, 23.4), (22.5, 23.4), (21.5, 26.0), (10.5, 26.0)])
    body = m_ellipse(h, w, 16, 15.6, 9.4, 8.8)
    fill_mask(dst, dilate(body | topcap | botcap, 1) & ~(body | topcap | botcap), INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    r = np.clip(np.sqrt(((tx - 16) / 9.4) ** 2 + ((ty - 15.6) / 8.8) ** 2), 0, 1)
    fill_gradient(dst, body, ["fff2a8", "ffc45c", "f98338", "e3543f", "bf3a30", "8f2a27", "5b1718"], r, outline=None)
    fill_gradient(dst, topcap | botcap, ["fff2c4", "e8c16b", "c9a457", "9a7a3f"], np.clip((ty - 5) / 21, 0, 1), outline=None)
    # ribs
    for rx_ in (3.2, 6.6):
        fill_mask(dst, ellipse_ring_mask(h, w, 16, 15.6, rx_, 8.8, 0, 1.1, 0, 360, 40) & body, "7c241d", 140)
    # inner light
    fill_mask(dst, m_ellipse(h, w, 16, 15, 3.2, 3.8), "fff5c2", 220)
    blend_px(dst, 14, 13, "ffffff", 255)
    # tassel
    fill_mask(dst, m_line(h, w, [(16, 26), (16, 30.6)], 1.6), "d9a64f")
    fill_mask(dst, m_line(h, w, [(13.5, 30.6), (16, 27.2), (18.5, 30.6)], 1.4), "e3543f")
    blend_px(dst, 14, 29, "ffe28a", 240)
    blend_px(dst, 18, 29, "ffe28a", 240)
    return dst


def ui_scroll():
    h = w = 32
    dst = blank(w, h)
    paper = m_poly(h, w, [(7.5, 8), (24.5, 8), (24.5, 24), (7.5, 24)])
    topcap = m_ellipse(h, w, 7, 7.2, 2.7, 3.0) | m_ellipse(h, w, 25, 7.2, 2.7, 3.0) | m_poly(h, w, [(7, 4.6), (25, 4.6), (25, 10), (7, 10)])
    botcap = m_ellipse(h, w, 7, 24.8, 2.7, 3.0) | m_ellipse(h, w, 25, 24.8, 2.7, 3.0) | m_poly(h, w, [(7, 22), (25, 22), (25, 27.4), (7, 27.4)])
    allm = paper | topcap | botcap
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    fill_gradient(dst, paper, ["fffbe8", "f3ead0", "e5d7b4", "cdbf98"], np.clip((ty - 8) / 16, 0, 1), outline=None)
    fill_gradient(dst, topcap | botcap, ["fff2c4", "efd18a", "d9b45c", "b18a42", "85652d"], np.clip((ty - 5) / 21, 0, 1), outline=None)
    # rolled ends
    for (ex, ey) in [(7, 7.2), (25, 7.2), (7, 24.8), (25, 24.8)]:
        fill_mask(dst, ellipse_ring_mask(h, w, ex, ey, 1.9, 2.4, 0, 1.2, 0, 360, 20), "6a4c24", 220)
    # text lines
    for (x0, x1, y_) in [(10.5, 20.5, 12.0), (10.5, 21.5, 15.2), (10.5, 19.0, 18.4)]:
        fill_mask(dst, m_line(h, w, [(x0, y_), (x1, y_)], 1.2), "5d4a30", 210)
    # red seal
    fill_mask(dst, m_poly(h, w, [(20.2, 19.4), (23.4, 19.4), (23.4, 22.5), (20.2, 22.5)]), "b7372b")
    blend_px(dst, 21, 20, "ffe5a0", 240)
    blend_px(dst, 22, 21, "ffe5a0", 240)
    # highlight
    fill_mask(dst, m_line(h, w, [(9.5, 9.5), (9.5, 21)], 1.0) & paper, "ffffff", 160)
    return dst


def ui_lan():
    h = w = 32
    dst = blank(w, h)
    n0 = (16.0, 8.0); n1 = (6.8, 24.5); n2 = (25.2, 24.5)
    lines = m_line(h, w, [n0, n1], 2.2) | m_line(h, w, [n0, n2], 2.2) | m_line(h, w, [n1, n2], 2.2)
    nodes = m_disc(h, w, n0[0], n0[1], 3.4) | m_disc(h, w, n1[0], n1[1], 3.4) | m_disc(h, w, n2[0], n2[1], 3.4)
    allm = lines | nodes
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, lines, ["efe6ce", "c9a457", "9a7a3f"], np.clip((ty + tx) / 64, 0, 1), outline=None)
    fill_gradient(dst, nodes, ["fffbe8", "ffe28a", "d9b45c", "a57d31"], np.clip((ty - 5) / 25, 0, 1), outline=None)
    for (nx, ny) in [n0, n1, n2]:
        fill_mask(dst, m_disc(h, w, nx, ny, 1.6), "193034")
        fill_mask(dst, m_disc(h, w, nx, ny, 1.0), "9fe8d8")
        blend_px(dst, nx - 1, ny - 1, "ffffff", 240)
    # signal arcs
    for rx_ in (5.5, 8.5):
        fill_mask(dst, ellipse_ring_mask(h, w, 16, 8, rx_, rx_ * 0.8, 0, 1.2, 205, 335, 25), "ffe6a0", 200)
    return dst


def ui_online():
    h = w = 32
    dst = blank(w, h)
    # outer gold ring
    fill_mask(dst, m_disc(h, w, 16, 16, 13.2), INK)
    fill_mask(dst, m_disc(h, w, 16, 16, 12.4), "e8c16b")
    globe = m_disc(h, w, 16, 16, 11.1)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, globe, ["d8f6f3", "9edbe0", "5fb4c4", "37879c", "236072", "163f4f"], np.clip((ty - 5) / 22, 0, 1), outline=None)
    # meridians
    for rx_ in (3.6, 7.5):
        fill_mask(dst, ellipse_ring_mask(h, w, 16, 16, rx_, 11.1, 0, 1.1, 0, 360, 50) & globe, "e6fff9", 190)
    fill_mask(dst, ellipse_ring_mask(h, w, 16, 16, 11.1, 4.0, 0, 1.1, 0, 360, 50) & globe, "e6fff9", 170)
    fill_mask(dst, m_line(h, w, [(5, 16), (27, 16)], 1.1) & globe, "e6fff9", 190)
    # highlight
    fill_mask(dst, m_ellipse(h, w, 11, 9.5, 3.2, 1.8, -35) & globe, "ffffff", 150)
    # orbit node
    fill_mask(dst, m_disc(h, w, 27.2, 6.0, 2.4), INK)
    fill_mask(dst, m_disc(h, w, 27.2, 6.0, 1.6), "ffe28a")
    blend_px(dst, 27, 6, "ffffff", 255)
    return dst


def ui_lock():
    h = w = 32
    dst = blank(w, h)
    shackle = stamp_path(h, w, catmull([(10.4, 15), (10.4, 10.5), (12.2, 6.2), (16, 4.6), (19.8, 6.2), (21.6, 10.5), (21.6, 15)], 10), [3.6] * 71)
    body = m_poly(h, w, [(11, 13.5), (21, 13.5), (23, 15.5), (23, 26), (21, 28.5), (11, 28.5), (9, 26), (9, 15.5)])
    allm = shackle | body
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, shackle, ["fffbe8", "f0d891", "d3ad5c", "a57d31", "75551d"], np.clip((ty - 4) / 14, 0, 1), outline=None)
    fill_gradient(dst, body, ["fff6cf", "ffe28a", "e3b95e", "c9a457", "9a7a3f", "6b5128"], np.clip((ty - 14) / 15, 0, 1), outline=None)
    # bevel
    fill_mask(dst, m_line(h, w, [(11.5, 15.5), (20.5, 15.5)], 1.3) & body, "fff9dc", 220)
    # keyhole
    kh = m_disc(h, w, 16, 19.5, 2.3) | m_poly(h, w, [(15.1, 20.5), (16.9, 20.5), (18.2, 25.8), (13.8, 25.8)])
    fill_mask(dst, kh, "211208")
    fill_mask(dst, m_disc(h, w, 15.2, 18.7, 0.7), "6b4b22", 200)
    return dst


def ui_check():
    h = w = 32
    dst = blank(w, h)
    path = catmull([(5.0, 17.5), (11.8, 24.3), (26.6, 6.2)], 26)
    ws = list(np.interp(np.linspace(0, 1, len(path)), [0, 0.25, 0.5, 1.0], [4.2, 5.2, 5.2, 2.8]))
    m = stamp_path(h, w, path, ws)
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    t = np.clip((tx - 4) / 24, 0, 1)
    fill_gradient(dst, m, ["fffbe8", "f8e7ae", "e8c16b", "c9a457", "9a7a3f"], t * 0.95, outline=None)
    fill_mask(dst, stamp_path(h, w, path[8:28], [1.4] * 20) & m, "ffffff", 210)
    return dst


def ui_star_on():
    h = w = 32
    dst = blank(w, h)
    m = m_poly(h, w, star_points(16, 16.4, 14.0, 6.0))
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    t = np.clip((ty - 3) / 26, 0, 1)
    fill_gradient(dst, m, ["fffbe0", "fff1a8", "f8d56a", "e0ad3e", "b17f2c", "7c5720"], t, outline=None)
    fill_mask(dst, m_ellipse(h, w, 13.5, 12.5, 3.2, 4.0, -20) & m, "ffffff", 190)
    blend_px(dst, 13, 10, "ffffff", 255)
    blend_px(dst, 14, 10, "ffffff", 255)
    return dst


def ui_star_off():
    h = w = 32
    dst = blank(w, h)
    outer = m_poly(h, w, star_points(16, 16.4, 14.0, 6.0))
    inner = erode(outer, 2)
    ring = outer & ~inner
    fill_mask(dst, dilate(outer, 1) & ~outer, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    t = np.clip((ty - 3) / 26, 0, 1)
    fill_gradient(dst, ring, ["e7ddbd", "c7bb98", "9d9174", "77705a", "524d3e"], t, outline=None)
    fill_mask(dst, m_disc(h, w, 16, 16.6, 2.0), "5d5847")
    fill_mask(dst, m_disc(h, w, 16, 16.6, 1.0), "8a8066")
    return dst


FIRE_WEN = ["3b1806", "7a3411", "c58a2c", "efc65b", "fff1a8", "fffbe6"]
FIRE_WU = ["3b1008", "7f1e10", "b83616", "e35d20", "f8942f", "ffc857", "ffe8a0", "fffbe6"]
FIRE_MIX = ["3b1806", "7a3411", "b83616", "e35d20", "f8942f", "ffc857", "ffe8a0", "fffbe6"]


def ui_fire_wen():
    h = w = 32
    dst = blank(w, h)
    # gentle small flame + a wispy curl
    m = flame_blade_mask(h, w, 16, 28.5, -90, 0, 12.5, 8.4, curve=6)
    m |= flame_blade_mask(h, w, 13.5, 28.5, -112, 0, 8.0, 5.0, curve=8)
    fill_mask(dst, dilate(m, 1) & ~m, "241106")
    cy = 28.5
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rr = np.sqrt((xx + 0.5 - 16) ** 2 + (yy + 0.5 - cy) ** 2)
    t = np.clip(rr / 12.5, 0, 1)
    cols = np.array([hx(c) for c in FIRE_WEN], np.float32)
    f = (1 - t) * (len(FIRE_WEN) - 1) * 0.95
    i0 = np.clip(np.floor(f).astype(np.int32), 0, len(FIRE_WEN) - 2)
    idx = np.clip(i0 + ((f - i0) > bayer(h, w)), 0, len(FIRE_WEN) - 1)
    dst[m, :3] = cols[idx][m].astype(np.uint8); dst[m, 3] = 255
    # little glow arcs / spark
    for (sx, sy) in [(21, 10), (9, 16)]:
        blend_px(dst, sx, sy, "ffe9a8", 220)
        blend_px(dst, sx + 1, sy, "ffe9a8", 140)
    fill_mask(dst, ellipse_ring_mask(h, w, 16, 28.5, 7.5, 1.8, 0, 1.2, 15, 165, 20), "e0b566", 160)
    return dst


def ui_fire_wu():
    h = w = 32
    dst = blank(w, h)
    m_all = flame_blade_mask(h, w, 16, 29.5, -90, 0, 22.5, 15.0, curve=4)
    m_all |= flame_blade_mask(h, w, 16, 29.5, -118, 0, 15.5, 9.0, curve=4)
    m_all |= flame_blade_mask(h, w, 16, 29.5, -62, 0, 15.5, 9.0, curve=-4)
    m_all |= flame_blade_mask(h, w, 16, 29.5, -140, 0, 9.5, 5.5, curve=8)
    m_all |= flame_blade_mask(h, w, 16, 29.5, -40, 0, 9.5, 5.5, curve=-8)
    fill_mask(dst, dilate(m_all, 1) & ~m_all, "1d0805")
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rr = np.sqrt((xx + 0.5 - 16) ** 2 + ((yy + 0.5 - 29.5) * 1.0) ** 2)
    t = np.clip(rr / 22.5, 0, 1)
    cols = np.array([hx(c) for c in FIRE_WU], np.float32)
    f = (1 - t) * (len(FIRE_WU) - 1) * 0.95
    i0 = np.clip(np.floor(f).astype(np.int32), 0, len(FIRE_WU) - 2)
    idx = np.clip(i0 + ((f - i0) > bayer(h, w)), 0, len(FIRE_WU) - 1)
    dst[m_all, :3] = cols[idx][m_all].astype(np.uint8); dst[m_all, 3] = 255
    # bright inner core
    cm = flame_blade_mask(h, w, 16, 29.5, -90, 0, 12.5, 6.5, curve=2)
    fill_mask(dst, cm, "fff4ba", 220)
    fill_mask(dst, flame_blade_mask(h, w, 16, 29.5, -90, 0, 7.0, 3.0, curve=0), "ffffff", 240)
    for (sx, sy) in [(25, 7), (6, 12), (28, 20), (4, 22)]:
        blend_px(dst, sx, sy, "ffc857", 240)
        blend_px(dst, sx, sy - 1, "ffe9a8", 180)
    return dst


def ui_fire_wenwu():
    h = w = 32
    dst = blank(w, h)
    # left: small gentle golden flame. right: tall fierce flame.
    m_l = flame_blade_mask(h, w, 10.5, 29.5, -92, 0, 13.5, 8.5, curve=4)
    m_r = flame_blade_mask(h, w, 21.0, 29.5, -88, 0, 20.5, 10.5, curve=-3)
    m_r |= flame_blade_mask(h, w, 21.0, 29.5, -112, 0, 13.0, 6.2, curve=2)
    m_all = m_l | m_r
    fill_mask(dst, dilate(m_all, 1) & ~m_all, "1d0b05")
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cols = np.array([hx(c) for c in FIRE_MIX], np.float32)
    for mm, cx_, cy_, rr_max in [(m_l, 10.5, 29.5, 13.5), (m_r, 21.0, 29.5, 20.5)]:
        rr = np.sqrt((xx + 0.5 - cx_) ** 2 + (yy + 0.5 - cy_) ** 2)
        t = np.clip(rr / rr_max, 0, 1)
        f = (1 - t) * (len(FIRE_MIX) - 1) * 0.95
        i0 = np.clip(np.floor(f).astype(np.int32), 0, len(FIRE_MIX) - 2)
        idx = np.clip(i0 + ((f - i0) > bayer(h, w)), 0, len(FIRE_MIX) - 1)
        dst[mm, :3] = cols[idx][mm].astype(np.uint8); dst[mm, 3] = 255
    # golden core on the left, white core on the right
    fill_mask(dst, flame_blade_mask(h, w, 10.5, 29.5, -92, 0, 8.0, 3.8, curve=2), "fff5bd", 230)
    fill_mask(dst, flame_blade_mask(h, w, 21.0, 29.5, -88, 0, 10.5, 4.6, curve=0), "fffbe2", 230)
    for (sx, sy) in [(27, 12), (15, 7), (4, 18)]:
        blend_px(dst, sx, sy, "ffe9a8", 230)
    return dst


def ui_arrow_left():
    h = w = 32
    dst = blank(w, h)
    m = m_poly(h, w, [(3, 16), (13.5, 5), (13.5, 11.5), (29, 11.5), (29, 20.5), (13.5, 20.5), (13.5, 27)])
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, m, ["fffbe8", "f3e3b5", "d9c48a", "c9a457", "9a7a3f", "6b5128"], np.clip((ty - 5) / 22, 0, 1), outline=None)
    fill_mask(dst, m_line(h, w, [(15, 14.2), (27, 14.2)], 1.3) & m, "ffffff", 190)
    fill_mask(dst, m_line(h, w, [(7, 15.5), (14.5, 8)], 1.2) & m, "fff8d8", 210)
    return dst


def _draw_big_question(dst):
    h, w = 32, 32
    font = ImageFont.truetype(str(FONT_PIXEL), 24)
    tmp = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(tmp)
    bbox = d.textbbox((0, 0), "?", font=font)
    tw = bbox[2] - bbox[0]; th = bbox[3] - bbox[1]
    x = (w - tw) / 2 - bbox[0]
    y = (h - th) / 2 - bbox[1] - 1
    d.text((x, y), "?", font=font, fill=255)
    m = np.asarray(tmp) > 127
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    fill_gradient(dst, m, ["fffbe8", "f3e3b5", "e2c987", "c9a457", "9a7a3f"], np.clip((ty - 3) / 26, 0, 1), outline=None)
    return m


def ui_help():
    h = w = 32
    dst = blank(w, h)
    ring = ellipse_ring_mask(h, w, 16, 16, 13.6, 13.6, 0, 2.4, 0, 360, 90)
    fill_mask(dst, dilate(ring, 1) & ~ring, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    fill_gradient(dst, ring, ["fffbe8", "f3e3b5", "d9c48a", "c9a457", "9a7a3f"], np.clip((ty - 2) / 28, 0, 1), outline=None)
    _draw_big_question(dst)
    return dst


def ui_gear():
    h = w = 32
    dst = blank(w, h)
    pts = []
    for i in range(8):
        a = i * 45 - 90
        for da, rr in [(-12, 14.2), (12, 14.2), (17, 10.8), (28, 10.8), (33, 10.8)]:
            pass
    pts = []
    for i in range(8):
        a = i * 45 - 90
        for da, rr in [(-11, 14.3), (11, 14.3), (16, 10.8), (29, 10.8)]:
            ang = math.radians(a + da)
            pts.append((16 + math.cos(ang) * rr, 16 + math.sin(ang) * rr))
    gear = m_poly(h, w, pts) | m_disc(h, w, 16, 16, 10.0)
    hole = m_disc(h, w, 16, 16, 4.2)
    m = gear & ~hole
    fill_mask(dst, dilate(m, 1) & ~m, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    t = np.clip((tx + ty) / 64.0, 0, 1)
    fill_gradient(dst, m, ["fffbe8", "f3e3b5", "e2c987", "c9a457", "9a7a3f", "6b5128"], t, outline=None)
    fill_mask(dst, ellipse_ring_mask(h, w, 16, 16, 7.4, 7.4, 0, 1.3, 0, 360, 40) & m, "7b5c2a", 220)
    fill_mask(dst, ellipse_ring_mask(h, w, 16, 16, 9.0, 9.0, 0, 1.2, 190, 310, 30) & m, "fff6d0", 200)
    return dst


def ui_home():
    h = w = 32
    dst = blank(w, h)
    roof = m_poly(h, w, [(16, 2.6), (29.2, 13.0), (27.0, 15.2), (24.0, 14.2), (8.0, 14.2), (5.0, 15.2), (2.8, 13.0)])
    wall = m_poly(h, w, [(8.2, 14.0), (23.8, 14.0), (23.8, 27.0), (18.6, 29.2), (13.4, 29.2), (8.2, 27.0)])
    door = m_poly(h, w, [(13.8, 19.2), (18.2, 19.2), (18.2, 27.4), (13.8, 27.4)])
    allm = roof | wall
    fill_mask(dst, dilate(allm, 1) & ~allm, INK)
    ty = np.mgrid[0:32, 0:32][0].astype(np.float32) + 0.5
    tx = np.mgrid[0:32, 0:32][1].astype(np.float32) + 0.5
    fill_gradient(dst, wall, ["fffbe8", "f3ead0", "ddcfae", "bfae86", "998863"], np.clip((ty - 14) / 15, 0, 1), outline=None)
    fill_gradient(dst, roof, ["fff6d8", "f1d68e", "d9b45c", "b18a42", "80632d"], np.clip((ty - 3) / 12, 0, 1), outline=None)
    fill_mask(dst, door, "2a1c12")
    fill_mask(dst, m_ellipse(h, w, 16, 24.4, 1.2, 2.4), "e8c16b")
    blend_px(dst, 15, 24, "fff2c0", 240)
    # eave highlight + ridge line
    fill_mask(dst, m_line(h, w, [(5.5, 14.4), (16, 4.2), (26.5, 14.4)], 1.1) & roof, "fff9dc", 200)
    # small window
    fill_mask(dst, m_poly(h, w, [(10.0, 17.0), (12.6, 17.0), (12.6, 19.8), (10.0, 19.8)]), "2e2016")
    fill_mask(dst, m_poly(h, w, [(19.4, 17.0), (22.0, 17.0), (22.0, 19.8), (19.4, 19.8)]), "2e2016")
    blend_px(dst, 11, 18, "ffe9a8", 230)
    blend_px(dst, 21, 18, "ffe9a8", 230)
    # little chimney smoke
    blend_px(dst, 25, 6, "e6d7b0", 190); blend_px(dst, 26, 4, "e6d7b0", 140)
    return dst


def ui_pill():
    h = w = 32
    dst = blank(w, h)
    add_glow(dst, 16, 16, 16, 16, "ffd05c", 90, 4, 2.0)
    for k in range(3):
        a0 = k * 120 + 10
        fill_mask(dst, ellipse_ring_mask(h, w, 16, 16, 13.2, 13.2, 0, 1.4, a0, a0 + 70, 30), "ffe6a0", 150)
    draw_orb(dst, 16, 16.3, 10.0, 10.0, ["6b3e12", "96591a", "c18a2e", "e6b448", "f8d577", "ffeaa4", "fffbe2"],
             outline=INK, rim="fff3b8", rim_dir=(0.6, 0.75), rim_peak=0.7,
             spec="fffbe2", spec_pos=(-0.32, -0.37), spec_size=(0.28, 0.16))
    # small orbit glint (sparkles)
    for (sx, sy) in [(25.5, 5.5), (6.5, 23.5)]:
        blend_px(dst, sx, sy, "fff7ce", 255)
        blend_px(dst, sx + 1, sy, "ffe28a", 200)
        blend_px(dst, sx, sy + 1, "ffe28a", 200)
    blend_px(dst, 27, 14, "ffe28a", 220)
    blend_px(dst, 5, 12, "ffe28a", 190)
    return dst


def ui_herb():
    h = w = 32
    dst = blank(w, h)
    g = ["143c25", "1f5a32", "2d7b40", "469c50", "6fc266", "9bdc84", "cdf5ae"]
    draw_tube(dst, [(9, 29.5), (12.5, 24.5), (16.5, 18.5), (20.5, 12.0), (22.5, 7.0)],
              [3.0, 2.9, 2.7, 2.3, 1.4], g, outline="07130b", vein="dff8b9", vein_w=1.0)
    leaves = [
        ((12.5, 24.0), (4.0, 20.0), 3.6, -1.2),
        ((14.0, 22.0), (24.0, 19.5), 3.8, 1.4),
        ((16.5, 18.0), (8.0, 11.5), 3.4, -1.1),
        ((18.5, 15.5), (28.5, 10.5), 3.4, 1.2),
        ((20.5, 11.5), (14.0, 4.5), 3.0, -1.0),
        ((22.0, 8.5), (28.5, 3.5), 2.6, 0.8),
    ]
    for (p0, p1, hw, cv) in leaves:
        draw_leaf(dst, p0, p1, hw, curve=cv, ramp=g, outline="07130b", vein="e6fbc6")
    # golden bud
    fill_mask(dst, dilate(m_disc(h, w, 23.2, 6.5, 1.6), 1) & ~m_disc(h, w, 23.2, 6.5, 1.6), "07130b")
    fill_mask(dst, m_disc(h, w, 23.2, 6.5, 1.6), "ffe28a")
    blend_px(dst, 23, 6, "ffffff", 255)
    # tiny dew sparkle
    blend_px(dst, 28, 17, "d7f8ff", 230); blend_px(dst, 29, 17, "d7f8ff", 150); blend_px(dst, 28, 16, "ffffff", 240)
    return dst


UI_DEFS = [
    ("qi", "内力", ui_qi), ("hp", "气血", ui_hp), ("block", "格挡", ui_block),
    ("strength", "力量", ui_strength), ("poison", "中毒", ui_poison),
    ("vulnerable", "易伤", ui_vulnerable), ("weak", "虚弱", ui_weak),
    ("regen", "回复", ui_regen), ("stun", "眩晕", ui_stun),
    ("sword", "剑", ui_sword), ("cauldron", "丹炉", ui_cauldron),
    ("meditate", "闭关", ui_meditate), ("lantern", "灯笼", ui_lantern),
    ("scroll", "卷轴", ui_scroll), ("lan", "局域网", ui_lan), ("online", "联机", ui_online),
    ("lock", "未解锁", ui_lock), ("check", "完成", ui_check),
    ("star_on", "星标亮", ui_star_on), ("star_off", "星标暗", ui_star_off),
    ("fire_wen", "文火", ui_fire_wen), ("fire_wu", "武火", ui_fire_wu),
    ("fire_wenwu", "文武火", ui_fire_wenwu), ("arrow_left", "返回", ui_arrow_left),
    ("help", "帮助", ui_help), ("gear", "设置", ui_gear), ("home", "主页", ui_home),
    ("pill", "丹药", ui_pill), ("herb", "药材", ui_herb),
]


def build_ui(out_dir=None):
    out_dir = Path(out_dir) if out_dir else UI_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    for iid, name, fn in UI_DEFS:
        arr = fn()
        Image.fromarray(arr, "RGBA").save(out_dir / f"{iid}.png", optimize=True)
    print("ui icons built:", len(UI_DEFS), "->", out_dir)
    return out_dir



# ===========================================================================
# FX — slash 256x128, petal 8x8, ember 8x8
# ===========================================================================

def _blur_glow(dst, mask, color, blur=5.0, peak=140, levels=5, power=1.2):
    from PIL import ImageFilter
    im = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    a = (np.asarray(im).astype(np.float32) / 255.0) ** power * (peak / 255.0)
    h, w = a.shape
    aq = np.clip(np.floor(a * levels + bayer(h, w)) / levels, 0, 1)
    m = aq > 0
    layer = np.zeros((h, w, 4), np.uint8)
    layer[m, :3] = hx(color).astype(np.uint8)
    layer[m, 3] = (aq[m] * 255).astype(np.uint8)
    over(dst, layer)


def fx_slash():
    """剑光弧 — 256x128 transparent sword-light crescent (tilted, tapering tips)."""
    W, H = 256, 128
    dst = blank(W, H)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    px = xx + 0.5; py = yy + 0.5
    cx, cy = 134.0, 108.0
    rx, ry = 118.0, 94.0
    rot = math.radians(-17.0)
    c, sn = math.cos(rot), math.sin(rot)
    lx = c * (px - cx) + sn * (py - cy)
    ly = -sn * (px - cx) + c * (py - cy)
    ang = np.degrees(np.arctan2(ly / ry, lx / rx))
    ang = np.where(ang < 0, ang + 360.0, ang)
    a0, a1 = 196.0, 340.0
    inside = (ang >= a0) & (ang <= a1)
    tau = np.clip((ang - a0) / (a1 - a0), 0, 1)
    wid = 30.0 * np.sin(math.pi * tau) ** 0.60 * (0.82 + 0.18 * np.sin(tau * 5.0 + 0.8))
    m = np.sqrt((lx / rx) ** 2 + (ly / ry) ** 2)
    dpx = (m - 1.0) * ((rx + ry) * 0.5)
    u = (dpx + wid / 2.0) / np.maximum(wid, 1e-3)
    main = inside & (u >= 0.0) & (u <= 1.0)

    _blur_glow(dst, main, "47c9d8", blur=8.0, peak=150, levels=5, power=1.15)
    _blur_glow(dst, main, "bdeff0", blur=2.8, peak=130, levels=5, power=1.2)

    # thin trailing afterimage just outside the cutting edge
    edge_d = -wid / 2.0
    echo = inside & (np.abs(dpx - (edge_d - 7.5)) <= 1.7) & (tau > 0.14) & (tau < 0.86) & (np.sin(tau * 23.0 + 0.3) > -0.35)
    fill_mask(dst, echo, "72e3e8", 200)
    echo2 = inside & (np.abs(dpx - (edge_d - 13.0)) <= 1.0) & (tau > 0.22) & (tau < 0.78) & (np.sin(tau * 19.0 + 1.0) > 0.0)
    fill_mask(dst, echo2, "9ceef2", 200)

    # inner thin streak below the main arc
    inner_d = wid / 2.0
    echo3 = inside & (np.abs(dpx - (inner_d - 10.0)) <= 1.3) & (tau > 0.16) & (tau < 0.8) & (np.sin(tau * 17.0 + 1.0) > -0.2)
    fill_mask(dst, echo3, "9ceef2", 195)

    # main crescent gradient: cutting edge (u=0) white -> deep teal (u=1)
    pal = ["0a3b52", "0e5f79", "1a8ea6", "38b8ca", "73dce4", "b7f2ee", "e6faf3", "fff8d8", "fffef0"]
    cols = np.array([hx(c_) for c_ in pal], np.float32)
    f = (1.0 - u) * (len(pal) - 1)
    i0 = np.clip(np.floor(f).astype(np.int32), 0, len(pal) - 2)
    idx = np.clip(i0 + ((f - i0) > bayer(H, W)), 0, len(pal) - 1)
    dst[main, :3] = cols[idx][main].astype(np.uint8)
    dst[main, 3] = 255

    # warm golden glint dashed along the cutting rim
    rim = main & (u < 0.09) & (np.sin(tau * 31.0 + 0.4) > -0.25)
    fill_mask(dst, rim, "ffe7a2", 235)
    rim2 = main & (u < 0.035) & (np.sin(tau * 23.0) > -0.1)
    fill_mask(dst, rim2, "fffbe6", 245)

    def fx_sparkle(sx, sy, size, col="fff7d0", core="ffffff"):
        for d in range(1, size + 1):
            a = int(240 * (1 - d / (size + 1.4)) ** 0.8)
            for (ax, ay) in [(sx + d, sy), (sx - d, sy), (sx, sy + d), (sx, sy - d)]:
                blend_px(dst, ax, ay, col, a)
        for (ax, ay) in [(sx, sy), (sx + 1, sy), (sx, sy + 1), (sx + 1, sy + 1)]:
            blend_px(dst, ax, ay, core, 255)

    fx_sparkle(232, 43, 6)
    fx_sparkle(13, 100, 4, "d7f8ff")
    fx_sparkle(92, 16, 4, "fff6c8")
    fx_sparkle(52, 58, 3, "d7f8ff")

    # flying sparks / speed streaks
    rng = np.random.default_rng(11)
    for i in range(42):
        t_ = rng.uniform(0.06, 0.94)
        angd = a0 + (a1 - a0) * t_
        rr = rng.uniform(0.85, 1.32)
        sx = int(round(cx + (math.cos(math.radians(angd)) * rx * rr) * c - (math.sin(math.radians(angd)) * ry * rr) * sn))
        sy = int(round(cy + (math.cos(math.radians(angd)) * rx * rr) * sn + (math.sin(math.radians(angd)) * ry * rr) * c))
        if 0 <= sx < W and 0 <= sy < H and dst[sy, sx, 3] < 120:
            col = ["ffe7a2", "fff8d8", "9ceef2", "73dce4"][i % 4]
            blend_px(dst, sx, sy, col, 230)
            if i % 5 == 0:
                blend_px(dst, sx + 1, sy, col, 150); blend_px(dst, sx + 2, sy, col, 90)

    for (p0, p1, wd, col_, al) in [
        ((6, 96), (2, 110), 1.5, "8fe9ee", 190),
        ((14, 113), (10, 124), 1.2, "6cd8e2", 160),
        ((235, 37), (250, 30), 1.5, "8fe9ee", 190),
        ((241, 52), (254, 54), 1.2, "6cd8e2", 160),
    ]:
        fill_mask(dst, m_line(H, W, [p0, p1], wd), col_, al)

    return dst

def fx_petal():
    # 8x8 rose petal, hand-pixelled
    h = w = 8
    dst = blank(w, h)
    rows = [
        "..ABBA..",
        ".ABCCBA.",
        "ABCCDDBA",
        "ABCDEEDA",
        "ABCDDCBA",
        ".ABCCBA.",
        "..ACCA..",
        "...AA...",
    ]
    pal = {"A": "4e1c2c", "B": "a13e5a", "C": "dd7d92", "D": "f7b4bf", "E": "fff2ee"}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                dst[y, x, :3] = hx(pal[ch]).astype(np.uint8)
                dst[y, x, 3] = 255
    # curl highlight + soft shadow
    blend_px(dst, 4, 3, "ffffff", 255)
    blend_px(dst, 5, 2, "ffffff", 180)
    blend_px(dst, 2, 5, "7a2d45", 130)
    return dst


def fx_ember():
    h = w = 8
    dst = blank(w, h)
    rows = [
        "........",
        "...AA...",
        "..ABBA..",
        ".ABCCBA.",
        ".ABCDBA.",
        "..ABBA..",
        "...AA...",
        "........",
    ]
    pal = {"A": "8f2415", "B": "e85a22", "C": "fbb744", "D": "ffef9c"}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                dst[y, x, :3] = hx(pal[ch]).astype(np.uint8)
                dst[y, x, 3] = 255
    blend_px(dst, 3, 3, "FFFFFF", 255)
    blend_px(dst, 4, 2, "ffd35a", 220)
    blend_px(dst, 5, 4, "b33a19", 200)
    return dst


def build_fx(out_dir=None):
    out_dir = Path(out_dir) if out_dir else FX_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(fx_slash(), "RGBA").save(out_dir / "slash.png", optimize=True)
    Image.fromarray(fx_petal(), "RGBA").save(out_dir / "petal.png", optimize=True)
    Image.fromarray(fx_ember(), "RGBA").save(out_dir / "ember.png", optimize=True)
    print("fx built ->", out_dir)
    return out_dir



# ===========================================================================
# CAULDRON — texture runner, Blender runner, and pixel post-processing
# ===========================================================================

def build_cauldron_texture():
    """Run the ornament texture generator (writes art_src/blender/cauldron_body_tex.png)."""
    script = ART_SRC / "make_cauldron_texture.py"
    subprocess.run([sys.executable, str(script)], check=True)
    return ART_SRC / "cauldron_body_tex.png"


def find_blender(explicit=None):
    cand = [explicit, os.environ.get("BLENDER"), str(BLENDER_DEFAULT)]
    for c in cand:
        if c and Path(c).exists():
            return str(c)
    return None


def run_blender(explicit=None):
    blender = find_blender(explicit)
    if not blender:
        print("Blender not found — skipping render (cauldron-post can be rerun later).")
        return False
    script = ART_SRC / "cauldron_scene.py"
    subprocess.run([blender, "-b", "--factory-startup", "-P", str(script)], check=True)
    return True


def build_cauldron_post(render_path=None, out_path=None, preview_path=None):
    """Pixelate the 840x720 Blender render into the 420x360 final cauldron asset.

    Pipeline: LANCZOS 0.47x downscale -> median-cut 40 colour quantise with
    Floyd-Steinberg dither -> opaque mask + 1px ink outline -> dithered glows ->
    procedural pixel fire bed (gaussian clusters + tapering flame tongues) ->
    smoke curls -> solid cauldron -> front flame licks -> embers & sparkles.
    """
    from PIL import ImageEnhance

    W, H = 420, 360
    render_path = Path(render_path) if render_path else ART_SRC / "cauldron_render.png"
    out_path = Path(out_path) if out_path else UI_DIR / "big_cauldron.png"
    preview_path = Path(preview_path) if preview_path else DOCS / "big_cauldron_preview.png"
    FIRE_PAL = ["5a140c", "8f2415", "c33a1c", "e85a22", "f58a2e", "fbb744", "ffe38a", "fff6c4"]

    def hxr(s):
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))

    def radial_glow(arr, cx, cy, rx, ry, color, peak=100, levels=5, power=2.0):
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        t = np.clip(1.0 - d, 0, 1) ** power
        a = t * peak / 255.0
        b = bayer(H, W)
        aq = np.clip(np.floor(a * levels + b) / levels, 0, 1)
        m = aq > 0
        col = np.array(hxr(color), np.float32)
        arr[m, :3] = (arr[m, :3] * (1 - aq[m, None]) + col * aq[m, None]).astype(np.uint8)
        arr[m, 3] = np.maximum(arr[m, 3], (aq[m] * 255).astype(np.uint8))
        return arr

    def fire_cluster(arr, base_y, peaks, seed=0, alpha=255):
        xs = np.arange(W).astype(np.float32)
        hh_ = np.zeros(W, np.float32)
        for (pcx, ph, pw) in peaks:
            d = (xs - pcx) / float(pw)
            hh_ = np.maximum(hh_, ph * np.exp(-(d * d) * 2.0))
        hh_ += np.sin(xs * 0.53 + seed) * 1.6 + np.sin(xs * 1.13 + seed * 2.3) * 1.0
        hh_ = np.clip(hh_, 0, None)
        for x in range(W):
            hh = int(round(float(hh_[x])))
            if hh <= 0:
                continue
            for y in range(max(0, base_y - hh), min(H, base_y)):
                t = (base_y - y) / max(1.0, hh)
                n = (math.sin(x * 0.53 + y * 0.31 + seed * 1.9) + math.sin(x * 1.7 - y * 0.2 + seed)) * 0.5
                heat = (1 - t) * 0.82 + 0.20 + n * 0.10
                idx = max(0, min(len(FIRE_PAL) - 1, int(round(heat * (len(FIRE_PAL) - 1)))))
                arr[y, x, :3] = hxr(FIRE_PAL[idx]); arr[y, x, 3] = alpha
        return arr

    def flame_tongue(arr, cx, base_y, height, width, seed=0, bend=0.0, amp=0.25):
        for y in range(max(0, base_y - height), min(H, base_y)):
            t = (base_y - y) / height
            hw = width * 0.5 * math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.9 * (1 - t * 0.55)
            c_ = cx + bend * width * math.sin(math.pi * t * 1.2) + amp * width * math.sin(t * 4.3 + seed * 1.6) * (t ** 1.2)
            for x in range(int(c_ - hw), int(c_ + hw) + 1):
                if 0 <= x < W:
                    dd = abs(x - c_) / max(1.0, hw)
                    heat = (1 - t) * 0.75 + (1 - dd) * 0.25 + 0.2
                    idx = max(0, min(len(FIRE_PAL) - 1, int(round(heat * 6))))
                    arr[y, x, :3] = hxr(FIRE_PAL[idx]); arr[y, x, 3] = 255
        return arr

    def smoke_wisp(steam, ctrl, width, color, peak=170):
        path_ = catmull(ctrl, 18)
        b = bayer(H, W)
        n = len(path_)
        for i, (cx_, cy_) in enumerate(path_):
            t = i / max(1, n - 1)
            w = width * (0.45 + 0.55 * math.sin(math.pi * min(1.0, t * 1.45 + 0.1)))
            r = max(1.0, w)
            for y in range(int(cy_ - r - 1), int(cy_ + r + 2)):
                for x in range(int(cx_ - r - 1), int(cx_ + r + 2)):
                    if 0 <= x < W and 0 <= y < H:
                        d = math.hypot(x + .5 - cx_, y + .5 - cy_)
                        if d <= r:
                            edge = 1.0 if d <= r - 1.3 else 0.45
                            a = peak * edge * (0.55 + 0.45 * (1 - t * 0.7))
                            a *= 0.65 + 0.35 * (b[y, x] * 1.7)
                            if a > steam[y, x, 3]:
                                steam[y, x, :3] = hxr(color); steam[y, x, 3] = int(min(255, a))

    im = Image.open(render_path).convert("RGBA")
    nw, nh = round(840 * .47), round(720 * .47)
    sm = im.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(sm, ((W - nw) // 2, -8))
    rgb = ImageEnhance.Color(canvas.convert("RGB")).enhance(1.10)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.05)
    q = rgb.quantize(colors=40, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).convert("RGBA")
    qa = np.array(q)
    al = np.asarray(canvas)[..., 3]
    mask = al > 96
    solid = np.zeros((H, W, 4), np.uint8)
    solid[mask] = qa[mask]
    solid[mask, 3] = 255
    outline = dilate(mask, 1, True) & ~mask
    solid[outline] = np.array(hxr("0b0e14") + (255,), np.uint8)

    bg = np.zeros((H, W, 4), np.uint8)
    radial_glow(bg, 210, 182, 212, 180, "b47a38", peak=56, levels=5, power=2.4)
    radial_glow(bg, 210, 322, 196, 62, "f2852f", peak=134, levels=5, power=2.0)
    radial_glow(bg, 210, 74, 76, 68, "ffcf66", peak=88, levels=5, power=2.2)
    radial_glow(bg, 210, 348, 156, 24, "ff8e3a", peak=96, levels=4, power=2.0)

    steam = np.zeros((H, W, 4), np.uint8)
    smoke_wisp(steam, [(168, 114), (152, 100), (145, 84), (150, 67), (165, 55), (177, 44), (176, 32), (164, 26), (156, 32)], 5.5, "eee9c6", 168)
    smoke_wisp(steam, [(252, 114), (268, 100), (275, 84), (270, 67), (255, 55), (243, 44), (244, 32), (256, 26), (264, 32)], 5.5, "eee9c6", 168)
    smoke_wisp(steam, [(196, 102), (186, 90), (184, 78), (190, 68)], 3.4, "fff1c7", 120)
    smoke_wisp(steam, [(232, 101), (240, 89), (242, 77), (237, 68)], 3.2, "fff1c7", 115)

    fire = np.zeros((H, W, 4), np.uint8)
    peaks = [(96, 34, 25), (124, 50, 30), (158, 40, 24), (190, 28, 20), (232, 28, 20), (264, 40, 24), (296, 52, 30), (330, 36, 26)]
    fire_cluster(fire, 358, peaks, seed=3)
    tongues = [(110, 58, 24, 1, -.45, .22), (132, 46, 22, 2, .4, .26), (162, 40, 20, 3, -.3, .22), (254, 40, 20, 4, .35, .22), (286, 48, 22, 5, -.4, .24), (312, 60, 24, 6, .45, .22), (85, 30, 18, 7, -.2, .2), (338, 30, 18, 8, .2, .2)]
    for (cx_, hh, wd, sd, bd, am) in tongues:
        flame_tongue(fire, cx_, 358, hh, wd, sd, bd, am)

    out = bg.copy()
    over(out, fire)
    over(out, steam)
    over(out, solid)

    front = np.zeros((H, W, 4), np.uint8)
    for (cx_, hh, wd, sd, bd, am) in [(104, 34, 18, 21, -.3, .22), (150, 24, 16, 22, .3, .2), (268, 24, 16, 23, -.3, .2), (286, 28, 16, 24, .2, .2), (318, 34, 18, 25, .35, .22)]:
        flame_tongue(front, cx_, 358, hh, wd, sd, bd, am)
    over(out, front)

    rng = np.random.default_rng(5)
    for i in range(34):
        x = int(rng.integers(58, 368)); y = int(rng.integers(22, 336))
        if out[y, x, 3] > 120:
            continue
        col = hxr(["ffd46a", "f9a642", "ffeab0"][i % 3])
        out[y, x, :3] = col; out[y, x, 3] = 235
        if i % 4 == 0:
            out[y, x + 1, :3] = col; out[y, x + 1, 3] = 150
            out[y - 1, x, :3] = col; out[y - 1, x, 3] = 150

    def sp(cx_, cy_, size, color="fff4c6"):
        c = hxr(color)
        for d in range(-size, size + 1):
            for (x, y) in [(cx_ + d, cy_), (cx_, cy_ + d)]:
                if 0 <= x < W and 0 <= y < H and out[y, x, 3] < 130:
                    out[y, x, :3] = c
                    out[y, x, 3] = 255 if d == 0 else 210 - abs(d) * 28
        out[cy_, cx_, :3] = (255, 250, 226); out[cy_, cx_, 3] = 255

    sp(178, 32, 4); sp(250, 42, 3); sp(128, 64, 2); sp(294, 60, 2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(out_path, optimize=True)
    bgim = Image.new("RGBA", (W, H), (11, 15, 22, 255))
    bgim.alpha_composite(Image.fromarray(out))
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    bgim.convert("RGB").save(preview_path, optimize=True)
    print("cauldron post ->", out_path, "| preview ->", preview_path)
    return out_path



# ===========================================================================
# CONTACT SHEET + CLI + VERIFY
# ===========================================================================

def _font(name, size):
    return ImageFont.truetype(str(ROOT / "assets" / "fonts" / name), size)


def _ctext(draw, cx, y, text, font, fill):
    b = draw.textbbox((0, 0), text, font=font)
    w = b[2] - b[0]
    draw.text((cx - w / 2 - b[0], y - b[1]), text, font=font, fill=fill)


def _ltext(draw, x, y, text, font, fill):
    b = draw.textbbox((0, 0), text, font=font)
    draw.text((x - b[0], y - b[1]), text, font=font, fill=fill)
    return b[2] - b[0]


def _rtext(draw, xr, y, text, font, fill):
    b = draw.textbbox((0, 0), text, font=font)
    w = b[2] - b[0]
    draw.text((xr - w - b[0], y - b[1]), text, font=font, fill=fill)
    return w


def build_preview(out_path=None):
    """docs/art_items_preview.png — 1600px-wide dark contact sheet of all assets."""
    out_path = Path(out_path) if out_path else DOCS / "art_items_preview.png"
    W, H = 1600, 1500
    bg_col = (11, 15, 22)
    sheet = Image.new("RGBA", (W, H), (*bg_col, 255))
    d = ImageDraw.Draw(sheet)

    # subtle vignette-ish band + rule lines
    for yy in range(0, 118):
        t = yy / 117.0
        col = (int(11 + 8 * (1 - t)), int(15 + 9 * (1 - t)), int(22 + 12 * (1 - t)))
        d.line([(0, yy), (W, yy)], fill=(*col, 255))
    d.line([(50, 112), (1550, 112)], fill=(58, 72, 86, 255))

    # ---------------- header ----------------
    f_tag = _font("FusionPixel12.ttf", 24)
    f_title = _font("MaShanZheng.ttf", 62)
    _ltext(d, 50, 20, "ART SHEET  /  美术联系表", f_tag, (201, 164, 87, 255))
    tw1 = _ltext(d, 46, 44, "一个武侠梦", f_title, (240, 230, 206, 255))
    # small gold diamond separator (MaShanZheng has no U+00B7 glyph)
    dx0 = 46 + tw1 + 26
    d.polygon([(dx0, 70), (dx0 + 10, 82), (dx0, 94), (dx0 - 10, 82)], fill=(201, 164, 87, 255))
    d.polygon([(dx0, 76), (dx0 + 5, 82), (dx0, 88), (dx0 - 5, 82)], fill=(11, 15, 22, 255))
    _ltext(d, dx0 + 34, 44, "物品与界面像素画", f_title, (240, 230, 206, 255))
    _rtext(d, 1550, 38, "13 丹药 · 12 药材 · 29 UI 图标", f_tag, (217, 210, 189, 255))
    _rtext(d, 1550, 70, "丹炉 × 1 · 特效 × 3 · 原创程序化像素美术", _font("FusionPixel12.ttf", 24), (139, 149, 163, 255))

    def section(y, num, cn, en, note=""):
        _ltext(d, 50, y, num, _font("FusionPixel12.ttf", 24), (201, 164, 87, 255))
        _ltext(d, 92, y - 8, cn, _font("MaShanZheng.ttf", 38), (240, 230, 206, 255))
        f_hdr = _font("FusionPixel12.ttf", 24)
        note_w = 0
        if note:
            note_w = _rtext(d, 1550, y + 4, note, f_hdr, (139, 149, 163, 255))
        _rtext(d, 1550 - note_w - (26 if note else 0), y + 4, en, f_hdr, (201, 164, 87, 255))
        d.line([(50, y + 40), (1550, y + 40)], fill=(44, 56, 68, 255))
        d.line([(50, y + 41), (110, y + 41)], fill=(201, 164, 87, 255))

    # ---------------- pills ----------------
    section(124, "01", "丹药", "PILLS  /  13  /  96 × 96  /  RGBA", "丹药图标 · 统一墨线描边 + 抖动光晕 + 品质特效")
    f_name = _font("MaShanZheng.ttf", 22)
    f_id = _font("FusionPixel12.ttf", 12)
    pills_top = 176
    colw = 1500.0 / 13
    for i, (pid, cname, fn) in enumerate(PILL_DEFS):
        cx = 50 + (i + 0.5) * colw
        im = Image.open(PILL_DIR / f"{pid}.png").convert("RGBA")
        sheet.alpha_composite(im, (int(round(cx - 48)), pills_top))
        _ctext(d, cx, pills_top + 101, cname, f_name, (232, 222, 198, 255))
        _ctext(d, cx, pills_top + 131, pid, f_id, (113, 127, 143, 255))

    # ---------------- ingredients ----------------
    section(344, "02", "药材", "INGREDIENTS  /  12  /  64 × 64  /  RGBA", "十二味药材 · 草药 / 矿石 / 灵物，透明底")
    ing_top = 398
    colw2 = 1500.0 / 12
    for i, (iid, cname, fn) in enumerate(ING_DEFS):
        cx = 50 + (i + 0.5) * colw2
        im = Image.open(ING_DIR / f"{iid}.png").convert("RGBA")
        sheet.alpha_composite(im, (int(round(cx - 32)), ing_top))
        _ctext(d, cx, ing_top + 69, cname, f_name, (232, 222, 198, 255))
        _ctext(d, cx, ing_top + 97, iid, f_id, (113, 127, 143, 255))

    # ---------------- UI icons (2x display) ----------------
    section(556, "03", "界面图标", "UI ICONS  /  29  /  32 × 32  /  RGBA  ·  2× 最近邻展示",
            "白色 / 旧金主体 + 墨线描边；战斗状态以色彩区分")
    ui_top = 612
    cols = 10
    cellw = 150.0
    rowh = 104
    f_ui_cn = _font("MaShanZheng.ttf", 19)
    for i, (iid, cname, fn) in enumerate(UI_DEFS):
        cx = 50 + (i % cols + 0.5) * cellw
        iy = ui_top + (i // cols) * rowh
        im = Image.open(UI_DIR / f"{iid}.png").convert("RGBA").resize((64, 64), Image.NEAREST)
        sheet.alpha_composite(im, (int(round(cx - 32)), iy))
        _ctext(d, cx, iy + 68, cname, f_ui_cn, (220, 211, 189, 255))
        _ctext(d, cx, iy + 87, iid, f_id, (106, 121, 137, 255))

    # ---------------- cauldron + fx ----------------
    section(940, "04", "丹炉与特效", "BIG CAULDRON  /  FX", "Blender 低模渲染 → 像素化；炉火与热气为 PIL 像素绘制")
    cy0 = 994
    # frame behind cauldron
    frame = Image.new("RGBA", (436, 376), (0, 0, 0, 0))
    ImageDraw.Draw(frame).rounded_rectangle([0, 0, 435, 375], radius=10, fill=(17, 24, 34, 255), outline=(48, 60, 72, 255), width=1)
    sheet.alpha_composite(frame, (42, cy0 - 8))
    cim = Image.open(UI_DIR / "big_cauldron.png").convert("RGBA")
    sheet.alpha_composite(cim, (50, cy0))
    _ltext(d, 50, cy0 + 368 + 4, "big_cauldron.png  ·  420 × 360  ·  三足青铜炼丹炉 + 丹火 + 热气", f_id, (146, 157, 169, 255))

    # slash 2x
    sx = 520 + (1030 - 512) // 2
    sy = cy0 + 2
    sim = Image.open(FX_DIR / "slash.png").convert("RGBA").resize((512, 256), Image.NEAREST)
    sheet.alpha_composite(sim, (sx, sy))
    _ctext(d, 520 + 515, sy + 262, "slash.png  ·  256 × 128  ·  剑光弧（2× 展示）", f_id, (146, 157, 169, 255))

    # petal & ember: zoomed 8x + native
    for j, (fname, label, cn) in enumerate([("petal", "petal.png", "花瓣"), ("ember", "ember.png", "火星")]):
        x0 = 560 + j * 420
        yy0 = cy0 + 308
        im = Image.open(FX_DIR / f"{fname}.png").convert("RGBA")
        zoom = im.resize((64, 64), Image.NEAREST)
        d.rounded_rectangle([x0 - 6, yy0 - 6, x0 + 70, yy0 + 70], radius=4, fill=(17, 24, 34, 255), outline=(48, 60, 72, 255))
        sheet.alpha_composite(zoom, (x0, yy0))
        sheet.alpha_composite(im, (x0 + 92, yy0 + 28))
        _ltext(d, x0 + 118, yy0 + 20, f"{label}", f_id, (220, 211, 189, 255))
        _ltext(d, x0 + 118, yy0 + 38, "8 × 8  ·  8× 放大 / 原寸", f_id, (106, 121, 137, 255))
        _ltext(d, x0 + 118, yy0 + 54, cn, f_ui_cn, (146, 157, 169, 255))

    # footer
    d.line([(50, 1440), (1550, 1440)], fill=(44, 56, 68, 255))
    _ltext(d, 50, 1452, "《一个武侠梦》· 原创程序化像素美术 · tools/art_items.py + art_src/blender/cauldron_scene.py", f_id, (106, 121, 137, 255))
    _rtext(d, 1550, 1452, "Pillow + numpy + Blender 5.3 · contact sheet 1600 × 1500", f_id, (106, 121, 137, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_path, optimize=True)
    print("preview ->", out_path)
    return out_path


def build_cauldron_process(out_path=None):
    """docs/big_cauldron_process.png — raw Blender render vs pixelated result."""
    out_path = Path(out_path) if out_path else DOCS / "big_cauldron_process.png"
    W, H = 900, 500
    sheet = Image.new("RGBA", (W, H), (11, 15, 22, 255))
    d = ImageDraw.Draw(sheet)
    f_title = _font("MaShanZheng.ttf", 40)
    f_tag = _font("FusionPixel12.ttf", 24)
    f_small = _font("FusionPixel12.ttf", 12)
    _ltext(d, 40, 22, "丹炉制作过程", f_title, (240, 230, 206, 255))
    _rtext(d, 860, 30, "BLENDER LOW-POLY  →  PIXEL ART", f_tag, (201, 164, 87, 255))
    d.line([(40, 72), (860, 72)], fill=(44, 56, 68, 255))

    raw = Image.open(ART_SRC / "cauldron_render.png").convert("RGBA").resize((420, 360), Image.LANCZOS)
    rawbg = Image.new("RGBA", (420, 360), (17, 24, 34, 255))
    rawbg.alpha_composite(raw)
    sheet.alpha_composite(rawbg, (40, 86))
    final = Image.open(DOCS / "big_cauldron_preview.png").convert("RGBA")
    sheet.alpha_composite(final, (440, 86))

    # arrow between the two panels
    ax = 421
    d.polygon([(ax, 250), (ax + 12, 250), (ax + 12, 240), (ax + 24, 256),
               (ax + 12, 272), (ax + 12, 262), (ax, 262)], fill=(201, 164, 87, 255))

    _ltext(d, 40, 454, "① EEVEE 低模渲染 840×720（透明） → ② 0.47× 降采样 / 40色量化 / 墨线 → ③ 炉火+热气+光晕", f_small, (146, 157, 169, 255))
    _rtext(d, 860, 476, "docs/big_cauldron_render_raw.png  →  docs/big_cauldron_preview.png", f_small, (106, 121, 137, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_path, optimize=True)
    print("process preview ->", out_path)
    return out_path


# ---------------------------------------------------------------------------
# verification
# ---------------------------------------------------------------------------

def verify():
    ok = True
    checks = []
    for pid, _, _ in PILL_DEFS:
        p = PILL_DIR / f"{pid}.png"
        checks.append((p, 96, 96))
    for iid, _, _ in ING_DEFS:
        checks.append((ING_DIR / f"{iid}.png", 64, 64))
    for iid, _, _ in UI_DEFS:
        checks.append((UI_DIR / f"{iid}.png", 32, 32))
    checks += [(UI_DIR / "big_cauldron.png", 420, 360), (FX_DIR / "slash.png", 256, 128),
               (FX_DIR / "petal.png", 8, 8), (FX_DIR / "ember.png", 8, 8)]
    for p, w, h in checks:
        if not p.exists():
            print("MISSING", p); ok = False; continue
        im = Image.open(p)
        if im.mode != "RGBA":
            print("NOT RGBA", p, im.mode); ok = False
        if im.size != (w, h):
            print("BAD SIZE", p, im.size, "expected", (w, h)); ok = False
        a = np.asarray(im)[..., 3]
        if a[0, 0] != 0 or a.max() != 255:
            print("ALPHA WARN", p, "corner", a[0, 0], "max", a.max()); ok = False
        if (a > 0).mean() < 0.05:
            print("ALPHA TOO SPARSE", p); ok = False
    print("verify:", "PASS" if ok else "FAIL", f"({len(checks)} files: {len(PILL_DEFS)} pills, {len(ING_DEFS)} ingredients, {len(UI_DEFS)} UI, cauldron, 3 fx)")
    return ok


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="《一个武侠梦》 item / UI / cauldron / FX pixel art generator")
    ap.add_argument("command", nargs="?", default="all",
                    choices=["all", "pills", "ingredients", "ui", "fx", "cauldron-texture",
                             "cauldron-post", "preview", "verify"])
    ap.add_argument("--no-blender", action="store_true", help="skip the Blender render step when running 'all'")
    ap.add_argument("--blender", default=None, help="path to blender.exe (default: $BLENDER; if absent, skip the optional cauldron render)")
    args = ap.parse_args(argv)

    if args.command in ("all", "pills"):
        build_pills()
    if args.command in ("all", "ingredients"):
        build_ingredients()
    if args.command in ("all", "ui"):
        build_ui()
    if args.command in ("all", "fx"):
        build_fx()
    if args.command in ("all", "cauldron-texture"):
        build_cauldron_texture()
    if args.command == "all":
        rendered = False
        if not args.no_blender:
            rendered = run_blender(args.blender)
        if rendered or (ART_SRC / "cauldron_render.png").exists():
            build_cauldron_post()
        else:
            print("cauldron post skipped (no render and no Blender).")
    if args.command == "cauldron-post":
        if not (ART_SRC / "cauldron_render.png").exists():
            print("cauldron_render.png not found — run Blender first: python tools/art_items.py all", file=sys.stderr)
            return 2
        build_cauldron_post()
    if args.command in ("all", "preview"):
        build_preview()
        if (ART_SRC / "cauldron_render.png").exists() and (DOCS / "big_cauldron_preview.png").exists():
            build_cauldron_process()
    if args.command == "verify":
        return 0 if verify() else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
