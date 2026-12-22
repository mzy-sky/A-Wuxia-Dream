#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《一个武侠梦》v1.1 江湖万象 · 扩展美术生成器 (art-expansion)

用法（在工程根目录 一个武侠梦/ 下）：
    python tools/art_expansion.py all          # 生成全部新素材 + 联系表
    python tools/art_expansion.py backgrounds  # shop / forge / secret_realm (1280x720)
    python tools/art_expansion.py minerals | equipment | tools | cosmetics | decor | treasures
    python tools/art_expansion.py beasts       # 5 灵兽立绘 (360x420)
    python tools/art_expansion.py faces        # 5 灵兽头像 (96x96)
    python tools/art_expansion.py ui           # anvil/shop/realm/coin/fate/dice (32x32)
    python tools/art_expansion.py preview      # docs/art_expansion_preview.png
    python tools/art_expansion.py verify       # 规格 / alpha / 限色 / 可重生成检查

所有素材均为程序化原创绘制（Pillow + numpy），固定种子，不使用任何外部图片。
背景在 640x360 逻辑画布绘制后 2x 最近邻放大到 1280x720，与既有背景工艺一致。
物品 / 灵兽 / 图标全部硬边像素画；无抗锯齿、有限色板、Bayer 4x4 有序抖动。
"""
from __future__ import annotations

import argparse
import hashlib
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "assets" / "art"
BG_DIR = ART / "backgrounds"
ITEMS = ART / "items"
MIN_DIR = ITEMS / "minerals"
EQ_DIR = ITEMS / "equipment"
TOOL_DIR = ITEMS / "tools"
COS_DIR = ITEMS / "cosmetics"
DECOR_DIR = ITEMS / "decor"
TREAS_DIR = ITEMS / "treasures"
ENEMY_DIR = ART / "enemies"
UI_DIR = ART / "ui"
DOCS = ROOT / "docs"
PREVIEW_PATH = DOCS / "art_expansion_preview.png"

SEED = 20261217
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0
INK = "#0a0c12"
INK_WARM = "#1a0f0c"

# BRIEF 主色板（少量同系深浅补色见各资产定义）
K0, K1, K2 = "#080b11", "#0d1219", "#141d26"
T0, T1, T2 = "#1b3036", "#29474a", "#436967"
O0, O1, O2 = "#b8c2b6", "#d9d2bd", "#efe6ce"
R0, R1, R2, R3 = "#5c1f26", "#8f2a27", "#bf3a30", "#e3543f"
G0, G1, G2 = "#9a7a3f", "#c9a457", "#ecd08a"
J0, J1, J2 = "#2b6657", "#4b9a7e", "#87c7a6"
P0, P1, P2 = "#44315f", "#6f4c91", "#a681c2"
F0, F1 = "#e1733d", "#f2a451"

# 额外补色（与主色板同系）
WHITE = "#fff8e6"
CYAN = "#8fe0e8"
ICE = "#bfe8ff"


# ============================================================================
# 基础工具：颜色 / 蒙版 / 渐变抖动 / 光晕 / 描边
# ============================================================================
def col(c):
    """hex 或 RGB(A) tuple -> (r, g, b) ints."""
    if isinstance(c, str):
        c = c.lstrip("#")
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    return (int(c[0]), int(c[1]), int(c[2]))


def new_cv(w, h):
    return np.zeros((h, w, 4), dtype=np.uint8)


def bayer(h, w):
    return np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]


def _m(w, h, fn):
    im = Image.new("L", (w, h), 0)
    fn(ImageDraw.Draw(im))
    return np.asarray(im) > 0


def m_poly(w, h, pts):
    return _m(w, h, lambda d: d.polygon([(int(round(x)), int(round(y))) for x, y in pts], fill=255))


def m_ell(w, h, cx, cy, rx, ry):
    return _m(w, h, lambda d: d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255))


def m_rect(w, h, x0, y0, x1, y1):
    return _m(w, h, lambda d: d.rectangle([x0, y0, x1, y1], fill=255))


def m_stroke(w, h, pts, width=1, caps=True):
    wp = [(int(round(x)), int(round(y))) for x, y in pts]
    wd = max(1, int(round(width)))

    def f(d):
        if len(wp) >= 2:
            try:
                d.line(wp, fill=255, width=wd, joint="curve")
            except TypeError:
                d.line(wp, fill=255, width=wd)
        if caps and wd >= 3:
            r = wd / 2.0
            for x, y in wp:
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)

    return _m(w, h, f)


def m_disc(w, h, cx, cy, r):
    return m_ell(w, h, cx, cy, r, r)


def arc_pts(cx, cy, rx, ry, a0, a1, n=28):
    """角度制；0° 向右，正角向下（屏幕坐标）。"""
    return [(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)))
            for a in np.linspace(a0, a1, n)]


def bez(p0, p1, p2, n=18):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            for t in np.linspace(0, 1, n)]


def star_pts(cx, cy, R, r=None, n=4, rot=-90.0):
    if r is None:
        r = R * 0.36
    pts = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180.0 / n)
        rad = R if i % 2 == 0 else r
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    return pts


def shift(m, dx, dy):
    out = np.zeros_like(m)
    h, w = m.shape
    ys0, ys1 = max(0, dy), min(h, h + dy)
    xs0, xs1 = max(0, dx), min(w, w + dx)
    if ys1 > ys0 and xs1 > xs0:
        out[ys0:ys1, xs0:xs1] = m[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return out


def dilate(m, r=1):
    out = m.copy()
    for _ in range(r):
        out = out | shift(out, 1, 0) | shift(out, -1, 0) | shift(out, 0, 1) | shift(out, 0, -1)
    return out


def dilate8(m, r=1):
    out = m.copy()
    for _ in range(r):
        n8 = out.copy()
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            n8 |= shift(out, dx, dy)
        out = dilate(n8, 1)
    return out


def erode(m, r=1):
    return ~dilate(~m, r)


def outline(cv, color=INK, r=1, eight=False):
    """给已有不透明区域外扩 1px 墨线（只填透明像素）。"""
    a = cv[..., 3] > 0
    exp = dilate8(a, r) if eight else dilate(a, r)
    border = exp & ~a
    cv[border] = (*col(color), 255)
    return border


def inner_stroke(cv, mask, color=INK, r=1):
    """沿蒙版内缘描边（内部墨线）。"""
    border = mask & ~erode(mask, r)
    ys, xs = np.nonzero(border)
    cv[ys, xs, :3] = col(color)
    cv[ys, xs, 3] = 255
    return border


def paint(cv, mask, color, alpha=255):
    if mask is None:
        return
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return
    cv[ys, xs, 0], cv[ys, xs, 1], cv[ys, xs, 2] = col(color)
    cv[ys, xs, 3] = alpha


def px(cv, x, y, color, alpha=255):
    x, y = int(round(x)), int(round(y))
    h, w = cv.shape[:2]
    if 0 <= x < w and 0 <= y < h:
        cv[y, x, :3] = col(color)
        cv[y, x, 3] = alpha


def blend(cv, mask, color, alpha=255):
    """alpha-over 混合到蒙版区域（alpha 0..255）。"""
    if mask is None or not mask.any():
        return
    r, g, b = col(color)
    sa = alpha / 255.0
    sub = cv[mask].astype(np.float32)
    da = sub[:, 3] / 255.0
    oa = sa + da * (1 - sa)
    oa_safe = np.maximum(oa, 1e-6)
    out = np.zeros_like(sub)
    out[:, 0] = (r * sa + sub[:, 0] * da * (1 - sa)) / oa_safe
    out[:, 1] = (g * sa + sub[:, 1] * da * (1 - sa)) / oa_safe
    out[:, 2] = (b * sa + sub[:, 2] * da * (1 - sa)) / oa_safe
    out[:, 3] = oa * 255.0
    cv[mask] = np.clip(out, 0, 255).astype(np.uint8)


def f_linear(w, h, x0, y0, x1, y1):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = x1 - x0, y1 - y0
    t = ((xx - x0) * dx + (yy - y0) * dy) / (dx * dx + dy * dy + 1e-6)
    return np.clip(t, 0.0, 1.0)


def f_radial(w, h, cx, cy, rx, ry, power=1.0):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    return np.clip(1.0 - d, 0.0, 1.0) ** power


def ramp_fill(cv, mask, colors, field=0.5, dither=0.55):
    """用抖动把 field(0..1) 映射到色带 colors（由暗到亮）。"""
    cs = np.array([col(c) for c in colors], dtype=np.uint8)
    n = len(cs)
    if not mask.any():
        return
    h, w = mask.shape
    if np.isscalar(field):
        fld = np.full((h, w), float(field), dtype=np.float32)
    else:
        fld = np.asarray(field, dtype=np.float32)
    pos = np.clip(fld, 0, 1) * (n - 1)
    idx = np.floor(pos + 0.5 + (bayer(h, w) - 0.5) * dither).astype(np.int32)
    idx = np.clip(idx, 0, n - 1)
    ys, xs = np.nonzero(mask)
    cv[ys, xs, :3] = cs[idx[ys, xs]]
    cv[ys, xs, 3] = 255


def glow(cv, cx, cy, rx, ry, color, peak=110, power=2.0, levels=5):
    """抖动径向光晕（alpha-over，可叠加在透明底或背景上）。"""
    h, w = cv.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    f = np.clip(1.0 - d, 0.0, 1.0) ** power
    if levels:
        f = np.clip(np.floor(f * levels + (bayer(h, w) - 0.5)) / levels, 0.0, 1.0)
    a = f * (peak / 255.0)
    r, g, b = col(color)
    dst = cv.astype(np.float32)
    da = dst[..., 3] / 255.0
    oa = a + da * (1 - a)
    safe = np.maximum(oa, 1e-6)
    for i, s in enumerate((r, g, b)):
        dst[..., i] = (s * a + dst[..., i] * da * (1 - a)) / safe
    dst[..., 3] = oa * 255.0
    cv[:] = np.clip(dst, 0, 255).astype(np.uint8)


def sparkle(cv, x, y, r=3, c1="#ecd08a", c0="#fffbe8"):
    """十字星芒（硬边，1px 中心亮核）。"""
    x, y = int(round(x)), int(round(y))
    for i in range(-r, r + 1):
        a = 255 if abs(i) <= max(0, r - 2) else 170
        px(cv, x + i, y, c1, a)
        px(cv, x, y + i, c1, a)
    if r >= 2:
        for i in (-1, 1):
            px(cv, x + i, y + i, c1, 150)
            px(cv, x + i, y - i, c1, 150)
    px(cv, x, y, c0)
    px(cv, x - 1, y, c0)
    px(cv, x + 1, y, c0)


def upscale2(a):
    return np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)


def save_rgba(arr, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, "RGBA").save(path, optimize=True)
    return path


def save_bg(arr):
    """逻辑 640x360 不透明 RGBA -> 2x 最近邻 1280x720 RGB PNG。"""
    assert arr.shape == (360, 640, 4), arr.shape
    out = upscale2(arr)[..., :3]
    return out


# ============================================================================
# 背景公共：噪声 / 星 / 山脊 / 雾 / 月 / 灯笼 / 屋顶
# ============================================================================
def noise2(h, w, gy, gx, seed):
    rng = np.random.default_rng(seed)
    g = rng.random((gy + 1, gx + 1), dtype=np.float32)
    ys = np.linspace(0, gy, h)
    xs = np.linspace(0, gx, w)
    y0 = np.clip(ys.astype(int), 0, gy - 1)
    x0 = np.clip(xs.astype(int), 0, gx - 1)
    fy = (ys - y0)[:, None].astype(np.float32)
    fx = (xs - x0)[None, :].astype(np.float32)
    a = g[np.ix_(y0, x0)]
    b = g[np.ix_(y0, x0 + 1)]
    c = g[np.ix_(y0 + 1, x0)]
    d = g[np.ix_(y0 + 1, x0 + 1)]
    top = a * (1 - fx) + b * fx
    bot = c * (1 - fx) + d * fx
    return top * (1 - fy) + bot * fy


class BGC:
    """背景绘制小画布：640x360 不透明 RGBA。"""

    W, H = 640, 360

    def __init__(self, top, bottom, seed=None):
        self.cv = np.zeros((self.H, self.W, 4), dtype=np.uint8)
        self.cv[..., 3] = 255
        # 垂直抖动渐变
        hh = np.linspace(0, 1, self.H, dtype=np.float32)[:, None] * np.ones((1, self.W), dtype=np.float32)
        ct = np.array(col(top), dtype=np.float32)
        cbot = np.array(col(bottom), dtype=np.float32)
        # 三段：顶 -> 中 -> 底
        rgb = ct[None, None, :] * (1 - hh[..., None]) + cbot[None, None, :] * hh[..., None]
        rgb = rgb + (bayer(self.H, self.W)[..., None] - 0.5) * 10.0
        self.cv[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)

    def set(self, mask, c, a=255):
        paint(self.cv, mask, c, 255)

    def blend(self, mask, c, a=255):
        blend(self.cv, mask, c, a)

    def glow(self, cx, cy, rx, ry, c, peak=100, power=2.0, levels=5):
        glow(self.cv, cx, cy, rx, ry, c, peak, power, levels)

    def starfield(self, n, seed, y0=0, y1=180, x0=0, x1=640, colors=None, plus=0.06):
        colors = colors or ["#5d7f8a", O0, O1]
        rng = np.random.default_rng(seed)
        for _ in range(n):
            x = int(rng.integers(x0, x1))
            y = int(rng.integers(y0, y1))
            c = colors[int(rng.integers(0, len(colors)))]
            px(self.cv, x, y, c, 230 if c != colors[0] else 150)
            if rng.random() < plus:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    px(self.cv, x + dx, y + dy, colors[0], 160)

    def ridge(self, base_y, peaks, color, seed=0, jag=1.4, rim=None, rim_density=0.65, bottom=360, x0=0, x1=640):
        """peaks: (center, height, half_width, sharp)"""
        xs = np.arange(x1 - x0, dtype=np.float32)
        h = np.zeros(len(xs), dtype=np.float32)
        for (c, ht, hw, sh) in peaks:
            d = np.abs(xs + x0 - c) / float(hw)
            v = np.clip(1 - d, 0, 1) ** sh * ht
            h = np.maximum(h, v)
        rng = np.random.default_rng(seed)
        coarse = np.repeat(rng.normal(0, 1, (x1 - x0) // 4 + 2).astype(np.float32), 4)[:x1 - x0]
        fine = rng.normal(0, 1, x1 - x0).astype(np.float32)
        h = np.maximum(h + jag * (0.55 * coarse + 0.45 * fine), 0).round().astype(np.int32)
        top = base_y - h
        yy = np.arange(self.H)[:, None]
        mm = (yy >= top[None, :]) & (yy < bottom)
        cv = self.cv[:, x0:x1]
        yy2, xx2 = np.nonzero(mm)
        cv[yy2, xx2, :3] = col(color)
        if rim:
            sl = np.gradient(h.astype(np.float32))
            lit = (sl < -0.18) if rim_density >= 0 else (sl > 0.18)
            lit = (np.abs(sl) > 0.18)
            for i in range(x1 - x0):
                if lit[i]:
                    ty = int(top[i])
                    if 0 <= ty < self.H and bayer(1, 1)[0, 0] < rim_density:
                        px(self.cv, x0 + i, ty, rim, 230)
        return top

    def fog(self, y0, y1, color, density=0.4, seed=1, cells=(8, 2), x0=0, x1=640):
        """横向雾带（抖动，不做模糊）。"""
        hh, ww = y1 - y0, x1 - x0
        if hh <= 0 or ww <= 0:
            return
        n = noise2(hh, ww, cells[1], cells[0], seed)
        yy = np.linspace(0, 1, hh, dtype=np.float32)[:, None]
        env = np.clip(np.sin(np.pi * yy), 0, 1) ** 1.2
        wgt = np.clip((0.15 + 0.85 * n) * env, 0, 1) * density
        sub = self.cv[y0:y1, x0:x1]
        mm = wgt > bayer(hh, ww)
        sub[mm, :3] = col(color)
        sub[mm, 3] = 255

    def moon(self, cx, cy, r, color="#ecd08a", halo="#c9a457", phase="crescent", cut_dx=None, cut_dy=None):
        """月亮：crescent 用剪去一枚偏移圆盘。"""
        mm = m_disc(self.W, self.H, cx, cy, r)
        if phase == "crescent":
            cut_dx = r * 0.62 if cut_dx is None else cut_dx
            cut_dy = -r * 0.30 if cut_dy is None else cut_dy
            mm = mm & ~m_disc(self.W, self.H, cx + cut_dx, cy + cut_dy, r * 0.92)
        if halo:
            self.glow(cx, cy, r * 2.8, r * 2.8, halo, peak=55, power=2.0, levels=4)
        if phase == "crescent":
            ramp_fill(self.cv, mm, [halo, color, "#fff6d8"], field=1.0, dither=0.4)
        else:
            # 月面斑驳
            mm2 = mm & (noise2(self.H, self.W, 18, 18, 4242) > 0.54)
            ramp_fill(self.cv, mm, ["#a89a6b", halo, color, "#fff6d8"], field=f_radial(self.W, self.H, cx - r * 0.3, cy - r * 0.3, r * 2.1, r * 1.6), dither=0.55)
            self.blend(mm2 & mm, halo, 130)
        return mm

    def lantern(self, x, y, s=1.0, glow_r=26, glow_peak=65, body=("#e3543f", "#bf3a30", "#8f2a27"), cap=G1, tassel=G1):
        """悬挂红灯笼（含光晕）；y 为灯身中心。"""
        self.glow(x, y, glow_r, glow_r * 1.1, "#f2a451", peak=glow_peak, power=2.1, levels=5)
        rx, ry = 4.6 * s, 6.4 * s
        m = m_ell(self.W, self.H, x, y, rx, ry)
        ramp_fill(self.cv, m, [body[2], body[1], body[0], "#f2a451"], field=f_radial(self.W, self.H, x - rx * 0.25, y - ry * 0.15, rx * 2.3, ry * 1.8), dither=0.5)
        # 灯笼骨
        for k in (-0.55, 0.0, 0.55):
            for yy in range(int(y - ry), int(y + ry) + 1):
                xx = int(round(x + k * rx * math.sqrt(max(0.0, 1 - ((yy - y) / ry) ** 2))))
                if m[min(max(yy, 0), self.H - 1), min(max(xx, 0), self.W - 1)]:
                    px(self.cv, xx, yy, body[2], 200)
        # 上下盖
        capm = m_rect(self.W, self.H, int(x - rx * 0.65), int(y - ry - 2 * s), int(x + rx * 0.65), int(y - ry - 0.5 * s))
        capm |= m_rect(self.W, self.H, int(x - rx * 0.65), int(y + ry + 0.5 * s), int(x + rx * 0.65), int(y + ry + 2 * s))
        self.set(capm, cap)
        # 提绳与流苏
        for i in range(1, 5):
            px(self.cv, x, y - ry - 2 * s - i, G0 if i > 2 else cap)
        for i in range(1, 5):
            px(self.cv, x - (1 if i % 2 else 0), y + ry + 2 * s + i, tassel)
            px(self.cv, x + (1 if i % 2 else 0), y + ry + 2 * s + i, G0)
        return m

    def save(self, name):
        out = save_bg(self.cv)
        path = BG_DIR / (name + ".png")
        BG_DIR.mkdir(parents=True, exist_ok=True)
        Image.fromarray(out, "RGB").save(path, optimize=True)
        print("[bg]", name, "1280x720 ->", path.name)
        return path


def bg_roof(c, x0, x1, ytop, ybase, body="#1c2a30", rim="#436967", ridge="#0d1219"):
    """简化的中式屋檐：梯形瓦面 + 翘角 + 瓦垄。"""
    W = c.W
    mid = (x0 + x1) / 2
    pts = [(x0 - 14, ybase + 5), (x0 + 6, ybase - 2), (x0 + 28, ytop + 16), (x0 + 70, ytop + 4),
           (mid - 20, ytop), (mid + 20, ytop), (x1 - 70, ytop + 4), (x1 - 28, ytop + 16),
           (x1 - 6, ybase - 2), (x1 + 14, ybase + 5), (x1, ybase + 12), (x0, ybase + 12)]
    mm = m_poly(W, c.H, pts)
    c.set(mm, body)
    # 屋脊亮线
    c.set(m_stroke(W, c.H, [(x0 + 30, ytop + 15), (mid - 24, ytop + 1), (mid + 24, ytop + 1), (x1 - 30, ytop + 15)], 1), rim)
    # 瓦垄竖线
    n = max(6, int((x1 - x0) / 16))
    for i in range(n + 1):
        xx = x0 + 8 + (x1 - x0 - 16) * i / n
        y0 = ytop + 8 + 22 * abs(i / n - 0.5) * 2
        c.set(m_stroke(W, c.H, [(xx, y0), (xx + (i / n - 0.5) * 10, ybase + 8)], 1) & mm, "#2b4047", 230)
    # 檐口
    c.set(m_rect(W, c.H, x0, ybase + 5, x1, ybase + 11), ridge)
    c.set(m_rect(W, c.H, x0, ybase + 5, x1, ybase + 6), G0)
    # 翘角小尖
    c.set(m_poly(W, c.H, [(x0 - 14, ybase + 5), (x0 - 6, ybase - 1), (x0 + 8, ybase - 2), (x0 + 2, ybase + 3)]), body)
    c.set(m_poly(W, c.H, [(x1 + 14, ybase + 5), (x1 + 6, ybase - 1), (x1 - 8, ybase - 2), (x1 - 2, ybase + 3)]), body)
    return mm


def bg_lattice_window(c, x0, y0, x1, y1, frame="#5a3d28", glow="#ecd08a", warm="#c9a457", bars=True, glow_peak=45):
    """暖光格窗。"""
    c.glow((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 1.8, (y1 - y0) * 1.8, glow, peak=glow_peak, power=2.0, levels=4)
    mm = m_rect(c.W, c.H, x0, y0, x1, y1)
    fld = f_radial(c.W, c.H, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 0.9, (y1 - y0) * 0.9)
    ramp_fill(c.cv, mm, [warm, glow, "#f9e8b0"], field=fld, dither=0.8)
    c.set(m_rect(c.W, c.H, x0, y0, x1, y0 + 1), frame)
    c.set(m_rect(c.W, c.H, x0, y1 - 1, x1, y1), frame)
    c.set(m_rect(c.W, c.H, x0, y0, x0 + 1, y1), frame)
    c.set(m_rect(c.W, c.H, x1 - 1, y0, x1, y1), frame)
    if bars:
        mx = (x0 + x1) // 2
        my = (y0 + y1) // 2
        c.set(m_rect(c.W, c.H, mx - 1, y0 + 1, mx, y1 - 1), frame)
        c.set(m_rect(c.W, c.H, x0 + 1, my - 1, x1 - 1, my), frame)
        c.set(m_rect(c.W, c.H, (x0 + mx) // 2, y0 + 1, (x0 + mx) // 2 + 1, y1 - 1), frame, 200)
        c.set(m_rect(c.W, c.H, (mx + x1) // 2, y0 + 1, (mx + x1) // 2 + 1, y1 - 1), frame, 200)
    return mm


def bg_tile_floor(c, y0, color="#1a252b", hi="#2e4048", seed=7):
    """石板路 / 地面：透视石板缝 + 抖动反光。"""
    W, H = c.W, c.H
    mm = m_rect(W, H, 0, y0, W, H)
    c.set(mm, color)
    rng = np.random.default_rng(seed)
    # 行
    yy = y0
    row = 0
    while yy < H:
        step = 8 + row * 3
        c.set(m_rect(W, H, 0, yy, W, yy + 1), "#0e161b", 190)
        stepx = 36 + row * 10
        off = (row * 23) % stepx
        for x in range(-off, W, stepx):
            c.set(m_stroke(W, H, [(x, yy), (x - 6 - row * 2, yy + step)], 1), "#0e161b", 180)
        # 随机石板高光
        for _ in range(5):
            xs = int(rng.integers(0, W))
            c.blend(m_rect(W, H, xs, yy + 2, xs + int(rng.integers(8, 22)), yy + 3), hi, 60)
        yy += step
        row += 1


def bg_pine(c, x, y, s=1.0, color="#1b3036", hi="#29474a"):
    """远景小松。"""
    W, H = c.W, c.H
    c.set(m_rect(W, H, int(x - 1.5 * s), int(y - 20 * s), int(x + 1.5 * s), y), color)
    for i in range(3):
        yy = y - 14 * s - i * 10 * s
        ww = (20 - i * 4) * s
        c.set(m_poly(W, H, [(x, yy - 10 * s), (x - ww, yy + 5 * s), (x, yy + 1 * s), (x + ww, yy + 5 * s)]), color)
        c.set(m_stroke(W, H, [(x - ww * 0.6, yy + 2 * s), (x, yy - 5 * s)], 1), hi, 190)





# ============================================================================
# 背景 01 · shop —— 江湖商肆 · 夜市长街
# ============================================================================
def bg_far_house(c, cx, yb, w, h=18, color="#15272d", rim="#2b4a50", lit="#b98e4a"):
    W, H = c.W, c.H
    c.set(m_rect(W, H, cx - w * 0.34, yb - h, cx + w * 0.34, yb), color)
    pts = [(cx - w / 2 - 5, yb - h + 1), (cx - w / 2, yb - h - 2), (cx - w * 0.2, yb - h - 9),
           (cx + w * 0.2, yb - h - 9), (cx + w / 2, yb - h - 2), (cx + w / 2 + 5, yb - h + 1),
           (cx + w / 2 - 2, yb - h + 4), (cx - w / 2 + 2, yb - h + 4)]
    c.set(m_poly(W, H, pts), color)
    c.set(m_stroke(W, H, [(cx - w * 0.2, yb - h - 9), (cx + w * 0.2, yb - h - 9)], 1), rim)
    c.set(m_rect(W, H, cx - 2, yb - h + 5, cx + 3, yb - h + 10), lit)
    return


def bg_pagoda(c, cx, base_y, s=1.0, color="#162a30", rim="#35565b", lit="#c9a457"):
    tiers = 4
    for i in range(tiers):
        w = (52 - i * 9) * s
        yb = base_y - i * 24 * s
        c.set(m_rect(c.W, c.H, cx - w * 0.32, yb - 18 * s, cx + w * 0.32, yb), color)
        pts = [(cx - w / 2 - 6 * s, yb - 17 * s), (cx - w / 2, yb - 20 * s), (cx - w * 0.2, yb - 27 * s),
               (cx + w * 0.2, yb - 27 * s), (cx + w / 2, yb - 20 * s), (cx + w / 2 + 6 * s, yb - 17 * s),
               (cx + w / 2 - 2 * s, yb - 15 * s), (cx - w / 2 + 2 * s, yb - 15 * s)]
        c.set(m_poly(c.W, c.H, pts), color)
        c.set(m_stroke(c.W, c.H, [(cx - w / 2, yb - 20 * s), (cx - w * 0.2, yb - 27 * s),
                                  (cx + w * 0.2, yb - 27 * s), (cx + w / 2, yb - 20 * s)], 1), rim)
        c.set(m_rect(c.W, c.H, cx - 2 * s, yb - 14 * s, cx + 2 * s, yb - 9 * s), lit)
    top_y = base_y - tiers * 24 * s
    c.set(m_stroke(c.W, c.H, [(cx, top_y + 2), (cx, top_y - 14 * s)], 2), rim)
    c.set(m_stroke(c.W, c.H, [(cx - 4 * s, top_y - 4 * s), (cx + 4 * s, top_y - 4 * s)], 1), rim)


def bg_jar(c, cx, by, w=14, h=20, body="#4b9a7e", hi="#87c7a6", dark="#2b6657", rim="#c9a457"):
    W, H = c.W, c.H
    mm = m_ell(W, H, cx, by - h * 0.42, w * 0.48, h * 0.46) | m_rect(W, H, cx - w * 0.34, by - h * 0.62, cx + w * 0.34, by - 1) | m_ell(W, H, cx, by - 4, w * 0.37, 5)
    c.set(mm, body)
    c.set(m_ell(W, H, cx + w * 0.22, by - h * 0.38, w * 0.3, h * 0.4) & mm, dark)
    c.set(m_ell(W, H, cx - w * 0.17, by - h * 0.55, max(1.0, w * 0.09), h * 0.2) & mm, hi)
    c.set(m_rect(W, H, cx - w * 0.28, by - h, cx + w * 0.28, by - h + 3), rim)
    c.set(m_rect(W, H, cx - w * 0.28, by - h, cx + w * 0.28, by - h + 1), "#f4e1a8")
    band = m_rect(W, H, cx - int(w * 0.45), by - int(h * 0.35), cx + int(w * 0.45), by - int(h * 0.35) + 2) & mm
    c.set(band, dark)
    c.set(m_rect(W, H, cx - int(w * 0.45), by - int(h * 0.35), cx + int(w * 0.45), by - int(h * 0.35) + 1) & mm, rim)
    return mm


def bg_scroll_stack(c, x, by, n=3, w=16, body="#d9d2bd", edge="#9a7a3f", tie="#bf3a30"):
    W, H = c.W, c.H
    for i in range(n):
        yy = by - i * 6
        mm = m_rect(W, H, x, yy - 5, x + w, yy)
        c.set(mm, body)
        c.set(m_rect(W, H, x, yy - 5, x + 1, yy), edge)
        c.set(m_rect(W, H, x + w - 1, yy - 5, x + w, yy), edge)
        c.set(m_rect(W, H, x + 2, yy - 4, x + w - 2, yy - 3), "#efe6ce")
        c.set(m_rect(W, H, x + w // 2 - 1, yy - 5, x + w // 2, yy), tie)


def bg_cloth_roll(c, x, by, w=22, h=10, body="#bf3a30", hi="#e3543f", band="#c9a457"):
    W, H = c.W, c.H
    mm = m_rect(W, H, x, by - h, x + w, by) | m_ell(W, H, x, by - h / 2, 2, h / 2) | m_ell(W, H, x + w, by - h / 2, 2, h / 2)
    c.set(mm, body)
    c.set(m_rect(W, H, x + 2, by - h + 1, x + w - 2, by - h + 2), hi)
    c.set(m_rect(W, H, x + w // 2 - 1, by - h, x + w // 2 + 1, by), band)
    c.set(m_ell(W, H, x + w, by - h / 2, 1, h / 2 - 1), "#5a1c1c")


def bg_abacus(c, x, y, w=34, h=15, frame="#7a5230", bead_hi="#ecd08a", bead_lo="#c9a457"):
    W, H = c.W, c.H
    c.set(m_rect(W, H, x, y, x + w, y + h), frame)
    c.set(m_rect(W, H, x + 2, y + 2, x + w - 2, y + h - 2), "#231812")
    c.set(m_rect(W, H, x + 1, y + 1, x + w - 1, y + 2), "#a97b45")
    for i in range(5):
        bx = x + 4 + i * 6
        c.set(m_rect(W, H, bx, y + 2, bx + 1, y + h - 2), "#6b4b2e")
        for j in range(2):
            c.set(m_rect(W, H, bx - 1, y + 4 + j * 4 + (i % 2), bx + 2, y + 6 + j * 4 + (i % 2)), bead_hi if (i + j) % 2 else bead_lo)


def bg_scale(c, x, by, w=30, h=26):
    W, H = c.W, c.H
    c.set(m_rect(W, H, x - 5, by - 2, x + 5, by + 1), "#5a3d28")
    c.set(m_stroke(W, H, [(x, by), (x, by - h)], 2), "#a97b45")
    c.set(m_stroke(W, H, [(x - w // 2, by - h - 2), (x + w // 2, by - h - 2)], 2), "#c9a457")
    for sx in (x - w // 2, x + w // 2):
        c.set(m_stroke(W, H, [(sx, by - h - 2), (sx - 5, by - h + 4), (sx + 5, by - h + 4), (sx, by - h - 2)], 1), "#c9a457")
        c.set(m_ell(W, H, sx, by - h + 5, 7, 2), "#c9a457")


def make_shop():
    W, H = 640, 360
    c = BGC("#070a10", "#1c2d34")
    c.starfield(100, SEED + 101, y1=150, plus=0.05)
    c.moon(84, 48, 17, color="#ecd08a", halo="#c9a457", phase="crescent")
    c.fog(44, 86, "#1b3036", 0.30, seed=11, cells=(6, 1))
    c.fog(112, 158, "#29474a", 0.20, seed=14, cells=(5, 1))

    # 远山
    c.ridge(228, [(20, 44, 130, 1.2), (170, 66, 170, 1.4), (360, 52, 160, 1.35), (540, 62, 170, 1.3)],
            "#14252c", seed=3, rim="#2b4a50")
    # 远镇：塔与屋脊
    bg_pagoda(c, 152, 264, s=0.92, color="#132228", rim="#2b4449", lit="#b98e4a")
    bg_pagoda(c, 60, 274, s=0.62, color="#112026", rim="#233a3f", lit="#8a6a3a")
    for i, (rx, rw, rh) in enumerate([(24, 44, 24), (74, 50, 28), (124, 36, 22), (196, 54, 28), (250, 44, 24), (294, 46, 26)]):
        bg_far_house(c, rx, 286 - i % 2 * 4, rw, rh, color="#132228", rim="#2b4a50")
    bg_far_house(c, 330, 288, 32, 18, color="#132228", rim="#2b4a50")

    c.fog(240, 292, "#1b3036", 0.35, seed=21, cells=(7, 2))

    # ---- 主建筑：江湖商肆 ----
    # 墙体
    wall = m_rect(W, H, 350, 116, 640, 320)
    c.set(wall, "#1b1513")
    c.set(m_rect(W, H, 350, 116, 640, 140), "#120f0f")
    for xx in range(356, 640, 15):
        c.set(m_rect(W, H, xx, 118, xx + 1, 318), "#2a201a")
        c.set(m_rect(W, H, xx + 1, 118, xx + 2, 318), "#120e0c")
    # 主屋顶
    bg_roof(c, 334, 660, 42, 120, body="#1a262c", rim="#436967")
    c.set(m_rect(W, H, 348, 118, 640, 122), "#0c1114")
    # 上层格窗（左右两扇）与中央匾额
    bg_lattice_window(c, 374, 136, 426, 180, frame="#5a3d28", glow="#ecd08a", warm="#c9a457", glow_peak=52)
    bg_lattice_window(c, 560, 136, 612, 180, frame="#5a3d28", glow="#ecd08a", warm="#c9a457", glow_peak=52)
    # 匾额：黑漆金边 + 铜钱纹
    sb = m_rect(W, H, 442, 126, 554, 180)
    c.set(sb, "#2a1a12")
    c.set(m_rect(W, H, 442, 126, 554, 130), "#c9a457")
    c.set(m_rect(W, H, 442, 176, 554, 180), "#9a7a3f")
    c.set(m_rect(W, H, 442, 126, 446, 180), "#c9a457")
    c.set(m_rect(W, H, 550, 126, 554, 180), "#c9a457")
    c.set(m_rect(W, H, 448, 132, 548, 134), "#6d5226")
    c.set(m_rect(W, H, 448, 172, 548, 174), "#6d5226")
    # 铜钱纹
    c.glow(498, 153, 40, 36, "#ecd08a", peak=42, power=2.0, levels=4)
    coin = m_disc(W, H, 498, 153, 17) & ~m_rect(W, H, 493, 148, 503, 158)
    ramp_fill(c.cv, coin, ["#9a7a3f", "#c9a457", "#ecd08a", "#fff0b8"], field=f_radial(W, H, 492, 147, 32, 32), dither=0.6)
    c.set(m_rect(W, H, 493, 148, 503, 158), "#2a1a12")
    c.set(m_rect(W, H, 493, 148, 503, 150), "#c9a457")
    c.set(m_rect(W, H, 493, 148, 495, 158), "#c9a457")
    # 匾额两侧小灯
    c.set(m_stroke(W, H, [(448, 136), (438, 134)], 1), G0)
    c.set(m_stroke(W, H, [(548, 136), (558, 134)], 1), G0)

    # 下檐雨棚
    bg_roof(c, 334, 660, 184, 226, body="#1c282d", rim="#436967")
    c.set(m_rect(W, H, 348, 224, 640, 228), "#0b1013")

    # 店面 / 货架内景
    inside = m_rect(W, H, 362, 228, 640, 322)
    c.set(inside, "#2e1d13")
    # 店内暖光
    c.glow(500, 258, 150, 80, "#e1733d", peak=42, power=1.9, levels=5)
    c.glow(430, 252, 85, 60, "#ecd08a", peak=28, power=2.0, levels=4)
    # 立柱与背板
    for xx in (366, 452, 540, 628):
        c.set(m_rect(W, H, xx, 228, xx + 5, 320), "#3c2a1c")
        c.set(m_rect(W, H, xx, 228, xx + 1, 320), "#6b4b2e")
    for yy in (248, 270, 291):
        c.set(m_rect(W, H, 370, yy, 636, yy + 3), "#5a3d28")
        c.set(m_rect(W, H, 370, yy, 636, yy + 1), "#8a6239")
        c.set(m_rect(W, H, 370, yy + 3, 636, yy + 5), "#1a110c")
    # 上层货架：陶罐 / 卷轴 / 布匹
    bg_jar(c, 386, 248, 14, 19, "#4b9a7e", "#87c7a6", "#2b6657", "#c9a457")
    bg_jar(c, 407, 248, 12, 15, "#8f5a3c", "#d69a6a", "#5e3320", "#c9a457")
    bg_jar(c, 428, 248, 15, 21, "#3e6d92", "#8ccbe8", "#254a67", "#c9a457")
    bg_scroll_stack(c, 463, 247, 3, 18, "#d9d2bd", "#9a7a3f", "#bf3a30")
    bg_scroll_stack(c, 487, 247, 2, 14, "#c9b68a", "#9a7a3f", "#4b9a7e")
    bg_cloth_roll(c, 510, 247, 22, 9, "#bf3a30", "#e3543f", "#ecd08a")
    bg_cloth_roll(c, 512, 237, 18, 8, "#4b9a7e", "#87c7a6", "#ecd08a")
    bg_jar(c, 552, 248, 16, 18, "#c9a457", "#f0d78f", "#8a6a35", "#efe6ce")
    c.set(m_rect(W, H, 566, 234, 578, 248), "#d9d2bd")
    c.set(m_rect(W, H, 569, 231, 575, 235), "#9a7a3f")
    bg_jar(c, 588, 248, 13, 17, "#6f4c91", "#a681c2", "#44315f", "#c9a457")
    # 玄铁小剑摆件
    c.set(m_stroke(W, H, [(612, 246), (622, 230)], 3), "#9aa8b4")
    c.set(m_stroke(W, H, [(608, 244), (617, 244)], 2), "#c9a457")
    c.set(m_stroke(W, H, [(612, 246), (606, 246)], 2), "#7a5230")

    # 中层货架：盒子 / 卷轴 / 药瓶 / 铜钱罐
    c.set(m_rect(W, H, 378, 257, 402, 270), "#5a3d28")
    c.set(m_rect(W, H, 378, 257, 402, 259), "#a97b45")
    c.set(m_rect(W, H, 388, 261, 392, 266), "#ecd08a")
    c.set(m_rect(W, H, 406, 260, 428, 270), "#6b4b2e")
    c.set(m_rect(W, H, 406, 260, 428, 262), "#c9a457")
    bg_jar(c, 442, 270, 13, 17, "#d9d2bd", "#fff8e6", "#9a8c6d", "#bf3a30")
    bg_scroll_stack(c, 460, 270, 2, 16, "#d9d2bd", "#9a7a3f", "#bf3a30")
    bg_cloth_roll(c, 486, 270, 20, 9, "#6f4c91", "#a681c2", "#ecd08a")
    bg_jar(c, 520, 270, 16, 18, "#8f5a3c", "#d69a6a", "#5e3320", "#ecd08a")
    bg_jar(c, 542, 270, 11, 14, "#4b9a7e", "#87c7a6", "#2b6657", "#c9a457")
    # 香炉
    c.set(m_ell(W, H, 566, 265, 8, 4), "#9a7a3f")
    c.set(m_rect(W, H, 558, 265, 574, 270), "#c9a457")
    c.set(m_rect(W, H, 562, 261, 570, 265), "#ecd08a")
    c.set(m_stroke(W, H, [(566, 260), (564, 252), (568, 246)], 1), "#b8c2b6")
    # 笔架 / 毛笔
    for i in range(3):
        c.set(m_stroke(W, H, [(592 + i * 5, 269), (590 + i * 5, 252)], 2), "#7a5230")
        c.set(m_stroke(W, H, [(592 + i * 5, 269), (590 + i * 5, 254)], 1), "#d9d2bd")
    c.set(m_rect(W, H, 585, 252, 610, 255), "#5a3d28")
    # 算盘
    bg_abacus(c, 600, 258, 30, 12)

    # 柜台
    counter = m_rect(W, H, 356, 288, 640, 322)
    c.set(counter, "#3a2819")
    c.set(m_rect(W, H, 356, 288, 640, 292), "#9a7a3f")
    c.set(m_rect(W, H, 356, 292, 640, 294), "#5a3d28")
    for xx in range(368, 640, 42):
        c.set(m_rect(W, H, xx, 298, xx + 32, 320), "#2b1e14")
        c.set(m_rect(W, H, xx, 298, xx + 32, 300), "#5a3d28")
        c.set(m_rect(W, H, xx + 14, 302, xx + 18, 310), "#c9a457")
        c.set(m_rect(W, H, xx + 15, 303, xx + 17, 308), "#2b1e14")
    # 柜台上：秤、铜钱、小罐
    bg_scale(c, 402, 289, 30, 26)
    bg_jar(c, 456, 288, 14, 16, "#4b9a7e", "#87c7a6", "#2b6657", "#c9a457")
    for k, (cx, cy) in enumerate([(488, 284), (495, 285), (501, 283), (494, 281)]):
        c.set(m_ell(W, H, cx, cy, 3, 2), "#ecd08a")
        c.set(m_rect(W, H, cx - 1, cy - 1, cx + 1, cy + 1), "#9a7a3f")
    c.set(m_rect(W, H, 516, 276, 542, 288), "#5a3d28")
    c.set(m_rect(W, H, 516, 276, 542, 278), "#ecd08a")
    c.set(m_rect(W, H, 527, 280, 531, 284), "#c9a457")
    bg_jar(c, 570, 288, 15, 17, "#8f5a3c", "#d69a6a", "#5e3320", "#c9a457")
    bg_scroll_stack(c, 590, 288, 2, 22, "#d9d2bd", "#9a7a3f", "#bf3a30")
    c.set(m_rect(W, H, 620, 280, 632, 288), "#d9d2bd")
    c.set(m_rect(W, H, 620, 280, 632, 282), "#9a7a3f")

    # ---- 灯笼 ----
    c.set(m_stroke(W, H, [(366, 122), (366, 136)], 1), G0)
    c.lantern(366, 146, 0.85, glow_r=24, glow_peak=55)
    c.lantern(628, 146, 0.85, glow_r=24, glow_peak=55)
    for lx, s in ((386, 1.15), (446, 1.28), (552, 1.28), (620, 1.15)):
        c.set(m_stroke(W, H, [(lx, 226), (lx, 236)], 1), G0)
        c.lantern(lx, 250, s, glow_r=32, glow_peak=68)

    # ---- 幌子（布幡）----
    ban = m_poly(W, H, [(350, 234), (366, 236), (368, 290), (360, 296), (352, 288)])
    c.set(ban, "#8f2a27")
    c.set(m_poly(W, H, [(350, 234), (358, 235), (360, 288), (353, 288)]), "#bf3a30")
    c.set(m_stroke(W, H, [(350, 234), (366, 236)], 1), "#ecd08a")
    c.set(m_ell(W, H, 359, 262, 5, 5), "#ecd08a")
    c.set(m_rect(W, H, 357, 260, 361, 264), "#8f2a27")
    c.set(m_stroke(W, H, [(354, 282), (364, 284)], 1), "#ecd08a")

    # ---- 地面 ----
    bg_tile_floor(c, 318, "#1a252b", "#2e4048", seed=7)
    # 台阶
    for k, (sx0, sx1, sy) in enumerate([(344, 640, 314), (350, 640, 322), (358, 640, 330)]):
        c.set(m_rect(W, H, sx0, sy, sx1, sy + 4), "#3a4a4e")
        c.set(m_rect(W, H, sx0, sy, sx1, sy + 1), "#5d7378")
    # 灯笼倒影：抖动竖纹
    rng = np.random.default_rng(SEED + 7)
    for lx, lw in ((386, 14), (446, 16), (552, 16), (620, 14)):
        for k in range(30):
            yy = 336 + k
            if yy >= H:
                break
            ww = max(2, int(lw * (1 - k / 44)))
            mm = m_rect(W, H, lx - ww // 2 + int(rng.integers(-2, 3)), yy, lx + ww // 2, yy + 1)
            if (k + int(rng.integers(0, 3))) % 4 != 0:
                c.blend(mm, "#e1733d" if k < 18 else "#9a7a3f", 120 - k * 2)
    # 左侧：小摊与灯柱
    c.set(m_stroke(W, H, [(62, 206), (62, 328)], 3), "#2a201a")
    c.set(m_stroke(W, H, [(61, 206), (61, 328)], 1), "#6b4b2e")
    c.set(m_stroke(W, H, [(46, 210), (78, 210)], 2), "#5a3d28")
    c.lantern(70, 222, 1.0, glow_r=30, glow_peak=58)
    # 摊车
    cart = m_rect(W, H, 24, 286, 118, 324)
    c.set(cart, "#2c211a")
    c.set(m_rect(W, H, 20, 280, 122, 290), "#5a3d28")
    c.set(m_rect(W, H, 20, 280, 122, 282), "#a97b45")
    bg_jar(c, 40, 280, 14, 18, "#4b9a7e", "#87c7a6", "#2b6657", "#c9a457")
    bg_jar(c, 60, 280, 12, 14, "#8f5a3c", "#d69a6a", "#5e3320", "#c9a457")
    bg_cloth_roll(c, 78, 280, 22, 9, "#bf3a30", "#e3543f", "#ecd08a")
    c.set(m_ell(W, H, 36, 326, 10, 10), "#1b1513")
    c.set(m_ell(W, H, 36, 326, 6, 6), "#436967")
    c.set(m_ell(W, H, 98, 326, 10, 10), "#1b1513")
    c.set(m_ell(W, H, 98, 326, 6, 6), "#436967")
    for xx in (28, 46, 56, 70, 90, 108):
        c.set(m_stroke(W, H, [(xx, 288), (xx + 4, 294)], 1), "#5a3d28")

    # 左前景：大缸与酒坛
    bg_jar(c, 150, 346, 30, 40, "#584a3a", "#8f7c5e", "#332a20", "#c9a457")
    bg_jar(c, 184, 350, 22, 28, "#4b9a7e", "#87c7a6", "#2b6657", "#c9a457")
    # 右下角：木箱
    c.set(m_rect(W, H, 610, 326, 640, 358), "#2a201a")
    c.set(m_rect(W, H, 610, 326, 640, 330), "#5a3d28")
    c.set(m_stroke(W, H, [(610, 326), (640, 358)], 1), "#5a3d28")
    # 草
    for gx in (6, 16, 130, 140, 320, 330, 500, 635):
        c.set(m_stroke(W, H, [(gx, 360), (gx - 3, 350)], 1), "#2b6657")
        c.set(m_stroke(W, H, [(gx + 3, 360), (gx + 5, 352)], 1), "#29474a")

    # 前景暗角
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vg = np.clip(((xx - 320) ** 2 / 320 ** 2 + (yy - 210) ** 2 / 260 ** 2 - 0.55) * 0.6, 0, 1)
    mvg = vg > bayer(H, W) * 0.66
    c.blend(mvg, "#080b11", 70)

    return c.save("shop")


# ============================================================================
# 背景 02 · forge —— 百炼工坊 · 炉火照夜
# ============================================================================
def bg_brick_wall(c, x0=0, y0=0, x1=640, y1=326, base="#111920", mortar="#0a1116", hi="#1d2a31", seed=1):
    W, H = c.W, c.H
    c.set(m_rect(W, H, x0, y0, x1, y1), base)
    rng = np.random.default_rng(seed)
    row = 0
    for yy in range(y0, y1, 16):
        c.set(m_rect(W, H, x0, yy, x1, yy + 1), mortar)
        off = (row % 2) * 24
        for xx in range(x0 - off, x1, 48):
            xa, xb = max(x0, xx), min(x1, xx + 1)
            if xb > xa:
                c.set(m_rect(W, H, xa, yy, xb, yy + 16), mortar)
            if rng.random() < 0.36:
                xa2, xb2 = max(x0, xx + 1), min(x1, xx + 47)
                if xb2 > xa2:
                    c.blend(m_rect(W, H, xa2, yy + 1, xb2, yy + 15), hi, int(rng.integers(30, 90)))
        row += 1


def make_forge():
    W, H = 640, 360
    c = BGC("#070a10", "#111a20")
    bg_brick_wall(c, 0, 18, 640, 326, "#121a21", "#090f14", "#22323b", seed=31)

    # 顶部大梁
    c.set(m_rect(W, H, 0, 0, W, 18), "#1a120e")
    c.set(m_rect(W, H, 0, 17, W, 22), "#3a291c")
    c.set(m_rect(W, H, 0, 18, W, 19), "#6b4b2e")
    for xx in range(0, W, 80):
        c.set(m_rect(W, H, xx, 0, xx + 5, 18), "#2b1d14")
    # 梁下木柱
    for xx in (0, 628):
        c.set(m_rect(W, H, xx, 20, xx + 12, 326), "#221811")
        c.set(m_rect(W, H, xx + 10, 20, xx + 12, 326), "#3a291c")

    # 左上格窗 + 月光
    wx0, wy0, wx1, wy1 = 30, 30, 112, 116
    c.set(m_rect(W, H, wx0 - 4, wy0 - 4, wx1 + 4, wy1 + 4), "#241a13")
    c.set(m_rect(W, H, wx0 - 4, wy0 - 4, wx1 + 4, wy0 - 2), "#5a3d28")
    sky = m_rect(W, H, wx0, wy0, wx1, wy1)
    c.set(sky, "#0a1622")
    c.starfield(14, SEED + 51, y0=wy0, y1=wy0 + 50, x0=wx0, x1=wx1, colors=["#436967", O0])
    c.moon(wx0 + 42, wy0 + 32, 15, color="#d9d2bd", halo="#436967", phase="full")
    # 窗棂
    for xx in (wx0 + 20, wx0 + 40, wx0 + 60):
        c.set(m_rect(W, H, xx, wy0, xx + 2, wy1), "#241a13")
    for yy in (wy0 + 28, wy0 + 57):
        c.set(m_rect(W, H, wx0, yy, wx1, yy + 2), "#241a13")
    c.set(m_rect(W, H, wx0, wy0, wx1, wy0 + 1), "#5a3d28")
    c.set(m_rect(W, H, wx0, wy1 - 1, wx1, wy1), "#5a3d28")
    c.set(m_rect(W, H, wx0, wy0, wx0 + 1, wy1), "#5a3d28")
    c.set(m_rect(W, H, wx1 - 1, wy0, wx1, wy1), "#5a3d28")
    # 月光斜照
    shaft = m_poly(W, H, [(wx0, wy0 + 20), (wx1, wy0 + 6), (340, 326), (130, 326)])
    c.blend(shaft & (bayer(H, W) < 0.16), "#6da4b5", 120)
    c.blend(shaft & (bayer(H, W) < 0.07), "#bfe8ff", 95)

    # 墙上悬挂的器具（左中）：铁钳、锤、钩
    c.set(m_rect(W, H, 130, 124, 300, 128), "#2a1d15")
    c.set(m_rect(W, H, 130, 124, 300, 125), "#6b4b2e")
    # 挂钩
    hooks = [150, 190, 230, 270]
    for hx in hooks:
        c.set(m_stroke(W, H, [(hx, 128), (hx, 142)], 2), "#5a6b74")
    # 锤
    c.set(m_stroke(W, H, [(150, 142), (150, 196)], 3), "#5a3d28")
    c.set(m_rect(W, H, 138, 140, 166, 158), "#6f7f8a")
    c.set(m_rect(W, H, 138, 140, 166, 143), "#a9b9c2")
    c.set(m_rect(W, H, 150, 144, 158, 154), "#3a4852")
    # 铁钳
    c.set(m_stroke(W, H, [(186, 142), (202, 190)], 2), "#6b7c88")
    c.set(m_stroke(W, H, [(198, 142), (186, 190)], 2), "#6b7c88")
    c.set(m_stroke(W, H, [(190, 142), (190, 150)], 4), "#3a4852")
    # 链钩
    for k in range(5):
        c.set(m_ell(W, H, 230, 150 + k * 11, 4, 5), "#3a4852")
        c.set(m_ell(W, H, 230, 150 + k * 11, 2, 3), "#111920")
    c.set(m_stroke(W, H, [(230, 200), (230, 216), (243, 216), (243, 208)], 3), "#6b7c88")
    # 小铁砧形挂件 / 瓢
    c.set(m_ell(W, H, 270, 160, 10, 8), "#4a5a64")
    c.set(m_ell(W, H, 270, 160, 7, 5), "#1a242b")
    c.set(m_stroke(W, H, [(270, 168), (270, 186), (280, 186)], 2), "#5a3d28")

    # 左侧兵器架
    rk_x = 34
    c.set(m_stroke(W, H, [(rk_x, 226), (rk_x, 326)], 4), "#2a1d15")
    c.set(m_stroke(W, H, [(rk_x + 118, 226), (rk_x + 118, 326)], 4), "#2a1d15")
    for yy in (236, 298):
        c.set(m_rect(W, H, rk_x, yy, rk_x + 118, yy + 4), "#5a3d28")
        c.set(m_rect(W, H, rk_x, yy, rk_x + 118, yy + 1), "#8a6239")
    for k in range(4):
        bx = 46 + k * 26
        tilt = (k - 1.5) * 5
        c.set(m_stroke(W, H, [(bx, 302), (bx + tilt, 222)], 5 if k % 2 == 0 else 4), "#8696a1")
        c.set(m_stroke(W, H, [(bx - 1, 302), (bx + tilt - 1, 222)], 1), "#d9e4e8")
        c.set(m_stroke(W, H, [(bx - 5, 236), (bx + 5, 236)], 3), "#c9a457")
        c.set(m_stroke(W, H, [(bx, 236), (bx, 214)], 3), "#5a3d28")
    # 木桶
    bx, by = 44, 360
    c.set(m_ell(W, H, 44, 336, 20, 6), "#2a1d15")
    c.set(m_rect(W, H, 24, 336, 64, 356), "#4a3222")
    c.set(m_ell(W, H, 44, 356, 20, 6), "#2a1d15")
    c.set(m_ell(W, H, 44, 336, 20, 6), "#3a4a52")
    c.set(m_ell(W, H, 44, 336, 16, 4), "#6b9aa8")
    for xx in (30, 42, 54, 60):
        c.set(m_stroke(W, H, [(xx, 337), (xx, 355)], 1), "#6b4b2e")
    c.set(m_rect(W, H, 24, 344, 64, 347), "#9a7a3f")

    # ---- 熔炉 ----
    # 烟罩
    hood = m_poly(W, H, [(440, 18), (610, 18), (592, 96), (462, 96)])
    c.set(hood, "#1c262e")
    c.set(m_poly(W, H, [(440, 18), (470, 18), (482, 96), (462, 96)]), "#283640")
    c.set(m_rect(W, H, 458, 92, 594, 100), "#3a4852")
    c.set(m_rect(W, H, 458, 92, 594, 94), "#6b7c88")
    for yy in (36, 62, 82):
        c.set(m_rect(W, H, 444 + (yy - 18) * 0.17, yy, 608 - (yy - 18) * 0.17, yy + 2), "#111920")
    for i in range(6):
        px_ = int(470 + i * 22)
        c.set(m_rect(W, H, px_, 56, px_ + 3, 60), "#6b7c88")
    # 炉体
    body = m_rect(W, H, 442, 100, 594, 326)
    c.set(body, "#1d2830")
    # 石砖纹理
    for yy in range(104, 326, 18):
        c.set(m_rect(W, H, 442, yy, 594, yy + 1), "#0c1218")
        off = ((yy - 104) // 18 % 2) * 20
        for xx in range(442 + off, 594, 40):
            c.set(m_rect(W, H, xx, yy, xx + 1, yy + 18), "#0c1218")
    # 炉体受光（右侧偏红）
    c.glow(513, 250, 180, 150, "#e1733d", peak=56, power=2.0, levels=5)
    # 顶部铁箍
    c.set(m_rect(W, H, 438, 98, 598, 108), "#3a4852")
    c.set(m_rect(W, H, 438, 98, 598, 101), "#7f8f99")
    for xx in range(448, 598, 18):
        c.set(m_rect(W, H, xx, 102, xx + 4, 106), "#c9a457")
    # 拱形炉口
    outer_arch = m_rect(W, H, 466, 180, 560, 302) | m_ell(W, H, 513, 180, 47, 47)
    c.set(outer_arch, "#0a0b0e")
    # 拱口石框（外圈）
    rim_arch = outer_arch & ~(m_rect(W, H, 474, 186, 552, 302) | m_ell(W, H, 513, 186, 39, 39))
    c.set(rim_arch, "#3a4852")
    c.set(rim_arch & ~(m_rect(W, H, 476, 186, 550, 302) | m_ell(W, H, 513, 186, 37, 37)), "#6b7c88")
    # 拱口石框铆钉
    for a in range(180, 361, 18):
        rx = 513 + 43 * math.cos(math.radians(a))
        ry = 180 + 43 * math.sin(math.radians(a))
        c.set(m_disc(W, H, rx, ry, 2), "#c9a457")
    # 炉膛内
    inner = m_rect(W, H, 476, 190, 550, 300) | m_ell(W, H, 513, 190, 37, 37)
    c.set(inner, "#1b0b08")
    c.glow(513, 258, 72, 84, "#e1733d", peak=110, power=1.5, levels=6)
    c.glow(513, 268, 40, 56, "#f2a451", peak=110, power=1.5, levels=5)
    # 火焰
    fl_outer = m_poly(W, H, [(478, 298), (480, 270), (490, 246), (486, 224), (500, 240), (502, 206), (516, 232), (524, 196), (534, 232), (546, 216), (544, 250), (552, 272), (548, 298)])
    fl_outer |= m_ell(W, H, 513, 282, 34, 22)
    c.set(fl_outer & inner, "#bf3a30")
    fl_mid = m_poly(W, H, [(486, 298), (488, 272), (498, 252), (496, 232), (508, 246), (511, 220), (520, 246), (528, 222), (532, 252), (542, 244), (540, 274), (544, 298)])
    fl_mid |= m_ell(W, H, 513, 286, 26, 16)
    c.set(fl_mid & inner, "#e1733d")
    fl_bright = m_poly(W, H, [(496, 298), (498, 274), (506, 258), (508, 244), (516, 260), (521, 242), (528, 266), (534, 260), (534, 298)])
    fl_bright |= m_ell(W, H, 513, 290, 17, 11)
    c.set(fl_bright & inner, "#f2a451")
    fl_core = m_poly(W, H, [(505, 298), (507, 278), (513, 262), (519, 278), (522, 298)])
    fl_core |= m_ell(W, H, 513, 292, 10, 7)
    c.set(fl_core & inner, "#ecd08a")
    c.set(m_ell(W, H, 513, 292, 5, 5) & inner, "#fff8e6")
    # 被火映亮的炉口内沿
    c.set(rim_arch & ~m_ell(W, H, 513, 250, 70, 80), "#5a4a3a")
    # 火舌飞出的小火星
    c.set(m_poly(W, H, [(512, 168), (516, 152), (520, 168)]), "#f2a451")
    c.set(m_poly(W, H, [(500, 172), (502, 160), (508, 170)]), "#e1733d")
    c.set(m_poly(W, H, [(526, 174), (530, 160), (532, 174)]), "#e1733d")

    # 炉体裂纹 / 熔金纹
    for pts in ([(444, 150), (456, 166), (452, 180), (466, 196)], [(594, 210), (578, 224), (582, 240)]):
        c.set(m_stroke(W, H, pts, 1), "#e1733d")
    c.set(m_poly(W, H, [(452, 128), (462, 128), (457, 140)]), "#c9a457")
    c.set(m_poly(W, H, [(560, 128), (570, 128), (565, 140)]), "#c9a457")

    # 风箱（炉左侧）
    c.set(m_rect(W, H, 376, 240, 438, 290), "#3a291c")
    c.set(m_rect(W, H, 376, 240, 438, 244), "#9a7a3f")
    c.set(m_poly(W, H, [(396, 240), (416, 224), (424, 240)]), "#5a3d28")
    c.set(m_rect(W, H, 390, 252, 434, 266), "#2a1d15")
    c.set(m_rect(W, H, 390, 252, 434, 254), "#6b4b2e")
    c.set(m_stroke(W, H, [(438, 264), (458, 264)], 3), "#5a6b74")
    c.set(m_ell(W, H, 382, 276, 4, 6), "#c9a457")

    # ---- 铁砧与 stump ----
    st = m_poly(W, H, [(300, 326), (392, 326), (406, 360), (288, 360)])
    c.set(st, "#3a291c")
    c.set(m_poly(W, H, [(300, 326), (392, 326), (394, 332), (298, 332)]), "#6b4b2e")
    for yy in (340, 350):
        c.set(m_stroke(W, H, [(300, yy), (400, yy)], 1), "#221811")
    c.set(m_ell(W, H, 350, 346, 24, 7), "#2a1d15")
    c.set(m_ell(W, H, 350, 346, 17, 4), "#5a3d28")
    anvil = m_poly(W, H, [(284, 280), (398, 280), (404, 290), (388, 298), (372, 300), (368, 308), (368, 318), (396, 326), (400, 340), (310, 340), (318, 326), (344, 318), (344, 308), (340, 300), (320, 298), (302, 290)])
    c.set(anvil, "#3d4b56")
    c.set(m_poly(W, H, [(284, 280), (398, 280), (404, 290), (388, 298), (372, 300), (368, 308), (368, 318), (396, 326), (400, 340), (310, 340), (318, 326), (344, 318), (344, 308), (340, 300), (320, 298), (302, 290)]) & m_poly(W, H, [(330, 280), (400, 280), (404, 290), (388, 298), (372, 300), (368, 308), (368, 318), (396, 326), (400, 340), (350, 340)]), "#5c6c78")
    c.set(m_rect(W, H, 288, 282, 398, 286), "#9ba9b2")
    c.set(m_rect(W, H, 290, 286, 398, 288), "#6b7c88")
    c.set(m_stroke(W, H, [(284, 280), (398, 280)], 2), "#d9e4e8")
    c.set(m_stroke(W, H, [(396, 288), (404, 292)], 2), "#e1733d")
    c.set(m_stroke(W, H, [(310, 340), (400, 340)], 1), "#e1733d")
    # 砧上烧红的剑坯
    blade = m_poly(W, H, [(318, 277), (378, 270), (404, 266), (398, 274), (344, 284)])
    c.set(blade, "#e1733d")
    c.set(m_poly(W, H, [(318, 277), (378, 270), (404, 266), (400, 270), (350, 279)]), "#f2a451")
    c.set(m_poly(W, H, [(352, 276), (394, 268), (398, 270), (356, 278)]), "#ecd08a")
    c.set(m_stroke(W, H, [(310, 280), (322, 276)], 4), "#5a3d28")
    c.glow(360, 272, 58, 34, "#f2a451", peak=70, power=2.0, levels=5)

    # 淬火桶
    c.set(m_rect(W, H, 228, 300, 286, 348), "#3a291c")
    c.set(m_ell(W, H, 257, 300, 29, 7), "#1a2a32")
    c.set(m_ell(W, H, 257, 300, 26, 5), "#3f6f7c")
    c.set(m_ell(W, H, 257, 300, 18, 3), "#8ccbe8")
    for xx in (236, 250, 264, 278):
        c.set(m_stroke(W, H, [(xx, 303), (xx, 344)], 1), "#5a3d28")
    c.set(m_rect(W, H, 228, 318, 286, 322), "#9a7a3f")
    c.set(m_rect(W, H, 228, 332, 286, 336), "#9a7a3f")
    c.set(m_ell(W, H, 257, 348, 29, 7), "#221811")
    # 热气
    for k, (sx, sy) in enumerate([(246, 292), (262, 286), (274, 280)]):
        c.set(m_stroke(W, H, [(sx, sy), (sx + 4, sy - 8), (sx - 2, sy - 16), (sx + 3, sy - 24)], 1), "#6b9aa8")
    # 搁在桶边的铁钳
    c.set(m_stroke(W, H, [(286, 336), (322, 322)], 2), "#6b7c88")
    c.set(m_stroke(W, H, [(286, 342), (322, 326)], 2), "#6b7c88")
    c.set(m_ell(W, H, 286, 339, 4, 3), "#c9a457")

    # ---- 地面 ----
    bg_tile_floor(c, 326, "#131c22", "#2b3d45", seed=9)
    # 炉火地面反光
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - 513) / 170) ** 2 + ((yy - 340) / 36) ** 2)
    wgt = np.clip(1 - d, 0, 1) ** 1.6
    c.blend((wgt > bayer(H, W) * 0.7) & (yy > 326), "#e1733d", 100)
    c.blend((wgt > 0.55) & (yy > 326), "#f2a451", 90)

    # 散落煤炭
    rng = np.random.default_rng(SEED + 5)
    for _ in range(18):
        cx = int(rng.integers(410, 600))
        cy = int(rng.integers(330, 358))
        r = int(rng.integers(1, 3))
        c.set(m_ell(W, H, cx, cy, r + 1, r), "#0a0b0e")
        c.set(m_ell(W, H, cx - 1, cy - 1, max(1, r - 1), 1), "#3a4852")

    # 火星
    for _ in range(70):
        sx = int(rng.integers(420, 600))
        sy = int(rng.integers(120, 330))
        c.set(m_rect(W, H, sx, sy, sx + 1, sy + 1), ["#f2a451", "#ecd08a", "#e1733d", "#fff8e6"][int(rng.integers(0, 4))])
    for _ in range(12):
        sx = int(rng.integers(360, 640))
        sy = int(rng.integers(30, 180))
        c.set(m_rect(W, H, sx, sy, sx + 1, sy + 1), "#e1733d")
    # 顶部烟尘 / 热浪
    c.fog(20, 70, "#3a4852", 0.30, seed=61, cells=(5, 1), x0=430, x1=620)

    # 前景暗角
    vg = np.clip(((xx - 320) ** 2 / 320 ** 2 + (yy - 200) ** 2 / 240 ** 2 - 0.62) * 0.7, 0, 1)
    c.blend(vg > bayer(H, W) * 0.7, "#070a10", 95)

    return c.save("forge")


# ============================================================================
# 背景 03 · secret_realm —— 秘境试炼 · 太虚月门
# ============================================================================
def bg_float_island(c, cx, top_y, w, h=20, seed=0, pine=True):
    W, H = c.W, c.H
    mm = m_ell(W, H, cx, top_y, w / 2, 5)
    c.set(mm, "#1b3036")
    c.set(m_ell(W, H, cx - w * 0.08, top_y - 1, w * 0.38, 3), "#29474a")
    c.set(m_ell(W, H, cx - w * 0.15, top_y - 1, w * 0.2, 2), "#436967")
    pts = [(cx - w / 2, top_y), (cx + w / 2, top_y), (cx + w * 0.34, top_y + h * 0.45),
           (cx + w * 0.16, top_y + h * 0.72), (cx + w * 0.06, top_y + h), (cx - w * 0.08, top_y + h * 0.8),
           (cx - w * 0.26, top_y + h * 0.5)]
    c.set(m_poly(W, H, pts), "#152730")
    c.set(m_poly(W, H, [(cx - w * 0.3, top_y), (cx - w * 0.12, top_y), (cx - w * 0.1, top_y + h * 0.66), (cx - w * 0.24, top_y + h * 0.45)]), "#223a44")
    rng = np.random.default_rng(seed)
    for _ in range(6):
        rx = cx + int(rng.integers(-int(w * 0.25), int(w * 0.25)))
        ry = top_y + int(rng.integers(4, max(5, int(h * 0.7))))
        c.set(m_rect(W, H, rx, ry, rx + 1, ry + 2), "#29474a")
    for k in range(3):
        rx = cx - w * 0.18 + k * w * 0.15
        c.set(m_stroke(W, H, [(rx, top_y + h * 0.2), (rx + 2, top_y + h * 0.5 + k * 2)], 1), "#1b3036")
    if pine:
        bg_pine(c, cx - w * 0.1, top_y + 1, s=0.55, color="#1b3036", hi="#436967")
        bg_pine(c, cx + w * 0.18, top_y + 2, s=0.4, color="#152730", hi="#29474a")
    return mm


def make_secret_realm():
    W, H = 640, 360
    c = BGC("#05070f", "#12212d")
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # 星河 / 紫气
    band = np.exp(-((yy - (180 - 0.44 * xx)) / 42.0) ** 2)
    nn = noise2(H, W, 5, 9, SEED + 3)
    wgt = np.clip(band * (0.35 + 0.8 * nn) * 0.9, 0, 1)
    c.blend(wgt > bayer(H, W) * 0.82, "#44315f", 150)
    c.blend(wgt > bayer(H, W) * 0.62 + 0.15, "#6f4c91", 80)
    c.blend(wgt > bayer(H, W) * 0.85 + 0.2, "#1b6a7c", 90)

    # 星
    c.starfield(260, SEED + 21, y1=245, plus=0.10, colors=["#3c5a6b", O0, O1, "#ecd08a"])
    rng = np.random.default_rng(SEED + 22)
    for _ in range(150):
        px_ = float(rng.uniform(0, 400))
        yy_ = 180 - 0.44 * px_ + float(rng.normal(0, 17))
        if 0 <= yy_ < 260:
            px(c.cv, px_, yy_, ["#8fd7dd", "#a681c2", "#d9d2bd", "#fff8e6"][int(rng.integers(0, 4))], 220)
    for (sx, sy, sr) in ((64, 36, 3), (250, 28, 4), (352, 66, 3), (566, 32, 4), (604, 120, 3), (20, 122, 2)):
        sparkle(c.cv, sx, sy, sr, "#d9d2bd", "#fff8e6")

    # 满月
    c.moon(104, 78, 32, color="#efe6ce", halo="#7c9ba0", phase="full")
    # 月下云丝
    c.fog(70, 120, "#436967", 0.26, seed=71, cells=(7, 1), x0=0, x1=300)
    c.fog(112, 160, "#29474a", 0.20, seed=72, cells=(6, 1))

    # 远山（三层）
    c.ridge(248, [(20, 70, 130, 1.35), (180, 56, 130, 1.4), (360, 86, 170, 1.2), (520, 60, 170, 1.4), (640, 84, 120, 1.3)],
            "#101e28", seed=41, rim="#29474a")
    c.ridge(272, [(80, 46, 150, 1.3), (280, 58, 180, 1.45), (470, 40, 160, 1.3), (610, 56, 150, 1.3)],
            "#0c1720", seed=43, rim="#1b3036")
    c.fog(236, 300, "#1b3036", 0.42, seed=44, cells=(8, 2))
    c.fog(252, 320, "#436967", 0.28, seed=45, cells=(7, 2))

    # 浮空岛
    bg_float_island(c, 64, 172, 72, 18, seed=5)
    bg_float_island(c, 590, 150, 95, 24, seed=6)
    bg_float_island(c, 250, 138, 38, 10, seed=7, pine=False)
    bg_float_island(c, 540, 246, 42, 10, seed=8, pine=False)
    for (fx, fy) in ((140, 208), (206, 240), (600, 220), (350, 96), (470, 132)):
        c.set(m_poly(W, H, [(fx - 5, fy), (fx + 4, fy - 1), (fx + 2, fy + 3), (fx - 1, fy + 5), (fx - 4, fy + 3)]), "#1b3036")

    # 远程古柱（左）
    c.set(m_rect(W, H, 214, 170, 232, 306), "#12222b")
    c.set(m_rect(W, H, 214, 170, 219, 306), "#29474a")
    c.set(m_rect(W, H, 208, 166, 238, 174), "#1b3036")
    c.set(m_poly(W, H, [(208, 166), (222, 154), (238, 166)]), "#1b3036")
    c.set(m_rect(W, H, 214, 210, 232, 213), "#29474a")
    c.set(m_rect(W, H, 214, 250, 232, 253), "#29474a")
    for (sx, sy) in ((223, 190), (223, 232), (223, 274)):
        c.set(m_poly(W, H, [(sx, sy - 5), (sx + 4, sy), (sx, sy + 5), (sx - 4, sy)]), "#c9a457")
    # 右侧远柱
    c.set(m_rect(W, H, 586, 196, 604, 306), "#12222b")
    c.set(m_rect(W, H, 586, 196, 590, 306), "#29474a")
    c.set(m_rect(W, H, 580, 192, 610, 200), "#1b3036")
    c.set(m_poly(W, H, [(580, 192), (595, 180), (610, 192)]), "#1b3036")
    c.set(m_poly(W, H, [(595, 214), (600, 220), (595, 226), (590, 220)]), "#8ccbe8")

    # ---- 月门 ----
    gx, gy, R = 420, 196, 88
    # 门外光晕
    c.glow(gx, gy, 190, 190, "#4b9a9e", peak=50, power=2.2, levels=5)
    c.glow(gx, gy, 128, 128, "#a681c2", peak=55, power=2.0, levels=5)
    # 外环石座
    base_outer = m_disc(W, H, gx, gy, R + 18)
    base_inner = m_disc(W, H, gx, gy, R + 6)
    c.set(base_outer & ~base_inner, "#0c1820")
    # 石环
    ring = m_disc(W, H, gx, gy, R + 8) & ~m_disc(W, H, gx, gy, R - 2)
    fld = f_radial(W, H, gx - 55, gy - 65, R * 2.6, R * 2.6)
    ramp_fill(c.cv, ring, ["#0e1a22", "#152832", "#223d48", "#31585e", "#477a78"], field=fld, dither=0.8)
    # 环上分块缝
    for a in range(0, 360, 20):
        ar = math.radians(a)
        c.set(m_stroke(W, H, [(gx + (R + 0) * math.cos(ar), gy + (R + 0) * math.sin(ar)),
                              (gx + (R + 8) * math.cos(ar), gy + (R + 8) * math.sin(ar))], 1), "#0a141a")
    # 环缘亮边
    c.blend(m_stroke(W, H, arc_pts(gx, gy, R + 7, R + 7, 195, 325, 26), 1), "#7fb2aa", 210)
    c.blend(m_stroke(W, H, arc_pts(gx, gy, R + 7, R + 7, 20, 120, 20), 1), "#1d4b52", 200)
    c.blend(m_stroke(W, H, arc_pts(gx, gy, R, R, 0, 360, 80), 1), "#182c35", 255)

    # 门内旋涡
    inside = m_disc(W, H, gx, gy, R - 1)
    dx = xx - gx
    dy = yy - gy
    rr = np.sqrt(dx * dx + dy * dy) + 0.001
    ang = np.arctan2(dy, dx)
    swirl = 0.5 + 0.5 * np.sin(ang * 3.0 + rr * 0.085)
    fld2 = np.clip(1 - rr / (R - 1), 0, 1) ** 0.8 * (0.48 + 0.52 * swirl)
    ramp_fill(c.cv, inside, ["#120d25", "#1c1638", "#2e2b58", "#294c68", "#2a7a88", "#55b6b8", "#a5e6e0", "#e0fbf6"], field=fld2, dither=0.55)
    # 边缘压暗
    c.blend(m_disc(W, H, gx, gy, R - 1) & ~m_disc(W, H, gx, gy, R - 14), "#080b16", 120)
    # 旋臂
    for a0, alpha in ((-0.25, 190), (2.0, 150), (4.35, 130)):
        pts = []
        for t in np.linspace(0.05, 0.98, 40):
            aa = a0 + t * 4.0
            r_ = 5 + t * (R - 12)
            pts.append((gx + r_ * math.cos(aa), gy + r_ * math.sin(aa) * 0.94))
        c.blend(m_stroke(W, H, pts, 2) & inside, "#c9f2ee", alpha)
    # 旋涡中心
    c.glow(gx, gy, 40, 40, "#d9f8f0", peak=130, power=1.8, levels=5)
    c.set(m_disc(W, H, gx, gy, 8) & inside, "#f4fffb")
    # 门内星屑
    rng = np.random.default_rng(SEED + 33)
    for _ in range(65):
        aa = rng.uniform(0, 2 * math.pi)
        r_ = rng.uniform(8, R - 10)
        sx = gx + r_ * math.cos(aa)
        sy = gy + r_ * math.sin(aa)
        px(c.cv, sx, sy, ["#e0fbf6", "#a5e6e0", "#d9d2bd", "#a681c2"][int(rng.integers(0, 4))], 220)

    # 五枚试炼灵珠（绿/橙/冰蓝/紫/粉）
    gem_cols = [("#7fbf8e", "#d7f2d0"), ("#e47b54", "#ffe0b0"), ("#8ccbe8", "#e8fbff"), ("#9b94ef", "#e8e0ff"), ("#d9a8ef", "#fff0ff")]
    for i in range(5):
        aa = math.radians(-90 + i * 72)
        ex = gx + (R + 4) * math.cos(aa)
        ey = gy + (R + 4) * math.sin(aa)
        col_, hi_ = gem_cols[i]
        c.glow(ex, ey, 26, 26, col_, peak=120, power=2.0, levels=5)
        c.set(m_poly(W, H, star_pts(ex, ey, 11, 5, 4)), "#0a0c12")
        c.set(m_poly(W, H, star_pts(ex, ey, 9, 4, 4)), col_)
        c.set(m_poly(W, H, star_pts(ex, ey, 5, 2, 4)), hi_)
        px(c.cv, ex - 2, ey - 2, "#fff8e6")
        # 灵珠下方的一道小光
        c.blend(m_stroke(W, H, [(ex, ey + 10), (ex, ey + 17)], 1), col_, 160)

    # 门前石阶
    for i in range(6):
        y0 = 284 + i * 8
        halfw = 42 + i * 8
        c.set(m_rect(W, H, gx - halfw, y0, gx + halfw, y0 + 8), "#162b35")
        c.set(m_rect(W, H, gx - halfw, y0, gx + halfw, y0 + 2), "#3b6268")
        c.set(m_rect(W, H, gx - halfw, y0 + 6, gx + halfw, y0 + 8), "#0a141a")
        c.blend(m_rect(W, H, gx - halfw + 12, y0 + 3, gx + halfw - 12, y0 + 4), "#7fc8d0", 60)
    # 台阶中央纹路
    c.set(m_poly(W, H, [(gx - 7, 300), (gx, 292), (gx + 7, 300), (gx, 308)]), "#5fb0b8")
    c.set(m_poly(W, H, [(gx - 3, 300), (gx, 296), (gx + 3, 300), (gx, 304)]), "#d9f8f0")

    # 门侧残柱
    for (px0, py0, wd) in ((300, 234, 24), (516, 230, 24)):
        c.set(m_rect(W, H, px0, py0, px0 + wd, 320), "#162b35")
        c.set(m_rect(W, H, px0, py0, px0 + 5, 320), "#35616a")
        c.set(m_poly(W, H, [(px0, py0), (px0 + 6, py0 - 10), (px0 + 14, py0 - 4), (px0 + wd - 2, py0 - 12), (px0 + wd, py0)]), "#29474a")
        c.set(m_rect(W, H, px0 - 4, py0, px0 + wd + 4, py0 + 6), "#29474a")
        c.set(m_rect(W, H, px0 - 4, py0, px0 + wd + 4, py0 + 2), "#5b8a86")
        c.set(m_poly(W, H, [(px0 + wd / 2, py0 + 26), (px0 + wd / 2 + 7, py0 + 36), (px0 + wd / 2, py0 + 46), (px0 + wd / 2 - 7, py0 + 36)]), "#8ccbe8")
        c.blend(m_stroke(W, H, [(px0 + 8, py0 + 62), (px0 + 8, py0 + 80)], 1), "#8ccbe8", 150)

    # 左侧大松与崖
    bg_pine(c, 64, 338, s=2.2, color="#0f1e26", hi="#29474a")
    bg_pine(c, 118, 342, s=1.5, color="#0d1a22", hi="#223d48")
    cliff_l = m_poly(W, H, [(0, 282), (44, 292), (86, 306), (128, 324), (176, 344), (196, 360), (0, 360)])
    c.set(cliff_l, "#0b151c")
    c.set(m_poly(W, H, [(0, 282), (44, 292), (86, 306), (128, 324), (176, 344), (196, 360), (150, 360), (80, 330), (0, 312)]), "#162730")
    c.set(m_stroke(W, H, [(0, 282), (44, 292), (86, 306), (128, 324), (176, 344)], 2), "#3b6268")
    cliff_r = m_poly(W, H, [(640, 270), (600, 288), (566, 310), (540, 334), (520, 360), (640, 360)])
    c.set(cliff_r, "#0b151c")
    c.set(m_stroke(W, H, [(640, 270), (600, 288), (566, 310), (540, 334), (520, 360)], 2), "#2b4a4c")

    # 草 / 灵光植物
    for gx2 in (20, 48, 96, 150, 320, 360, 480, 560, 620):
        c.set(m_stroke(W, H, [(gx2, 360), (gx2 - 4, 346)], 1), "#2b6657")
        c.set(m_stroke(W, H, [(gx2 + 4, 360), (gx2 + 8, 350)], 1), "#4b9a7e")
        if gx2 % 3 == 0:
            px(c.cv, gx2 + 2, 346, "#87c7a6")

    # 浮光 / 萤火
    rng = np.random.default_rng(SEED + 44)
    for _ in range(90):
        sx = int(rng.integers(0, W))
        sy = int(rng.integers(40, 350))
        cc = ["#87c7a6", "#8ccbe8", "#ecd08a", "#a681c2"][int(rng.integers(0, 4))]
        px(c.cv, sx, sy, cc, 190)
        if rng.random() < 0.16:
            px(c.cv, sx + 1, sy, cc, 110)
            px(c.cv, sx, sy - 1, cc, 110)

    # 雾
    c.fog(300, 360, "#29474a", 0.35, seed=88, cells=(8, 1))
    c.fog(330, 360, "#436967", 0.22, seed=89, cells=(6, 1))
    # 暗角
    vg = np.clip(((xx - 320) ** 2 / 320 ** 2 + (yy - 190) ** 2 / 260 ** 2 - 0.58) * 0.7, 0, 1)
    c.blend(vg > bayer(H, W) * 0.66, "#05070f", 100)

    return c.save("secret_realm")


# ============================================================================
# 物品通用：alpha 合成 / 收尾（先描边 -> 背后光晕 -> 前景星芒）
# ============================================================================
def comp(dst, src):
    return np.array(Image.alpha_composite(Image.fromarray(dst), Image.fromarray(src)))


def finish(w, h, body, glows=(), sparks=(), ink=INK):
    outline(body, ink, 1, eight=False)
    cv = new_cv(w, h)
    for g in glows:
        glow(cv, g[0], g[1], g[2], g[3], g[4], peak=(g[5] if len(g) > 5 else 90),
             power=(g[6] if len(g) > 6 else 2.0), levels=5)
    cv = comp(cv, body)
    for sp in sparks:
        sparkle(cv, sp[0], sp[1], sp[2] if len(sp) > 2 else 3,
                sp[3] if len(sp) > 3 else "#ecd08a", sp[4] if len(sp) > 4 else "#fffbe8")
    return cv


def pp(cv, pts, color):
    m = m_poly(cv.shape[1], cv.shape[0], pts)
    paint(cv, m, color)
    return m


def ee(cv, cx, cy, rx, ry, color):
    m = m_ell(cv.shape[1], cv.shape[0], cx, cy, rx, ry)
    paint(cv, m, color)
    return m


def rr(cv, x0, y0, x1, y1, color):
    m = m_rect(cv.shape[1], cv.shape[0], x0, y0, x1, y1)
    paint(cv, m, color)
    return m


def ss(cv, pts, width, color):
    m = m_stroke(cv.shape[1], cv.shape[0], pts, width)
    paint(cv, m, color)
    return m


def rot(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def quad_band(cx, cy, ang, half_len, half_thick):
    """以 (cx,cy) 为中点、沿 ang 方向长 half_len、垂直方向厚 half_thick 的矩形四角。"""
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    return [(cx - ux * half_len - vx * half_thick, cy - uy * half_len - vy * half_thick),
            (cx + ux * half_len - vx * half_thick, cy + uy * half_len - vy * half_thick),
            (cx + ux * half_len + vx * half_thick, cy + uy * half_len + vy * half_thick),
            (cx - ux * half_len + vx * half_thick, cy - uy * half_len + vy * half_thick)]


# ============================================================================
# 矿物 7（64x64）：每块有可辨矿形 + 主题色 + 抖动切面 + 光晕/星芒
# ============================================================================
def min_tiemeng():
    W = H = 64
    b = new_cv(W, H)
    rock = m_poly(W, H, [(6, 50), (8, 38), (14, 27), (22, 23), (28, 26), (33, 18), (42, 16), (49, 20),
                         (56, 28), (58, 39), (55, 50), (48, 56), (36, 58), (22, 57), (12, 55)])
    ramp_fill(b, rock, ["#17232b", "#26353f", "#394d59", "#586f7c", "#8299a4"],
              f_radial(W, H, 22, 28, 36, 32), 0.7)
    f1 = m_poly(W, H, [(14, 27), (22, 23), (28, 26), (33, 18), (42, 16), (35, 28), (27, 35), (17, 36)]) & rock
    ramp_fill(b, f1, ["#344651", "#586f7c", "#8299a4", "#b6c7cb"], f_linear(W, H, 14, 38, 42, 16), 0.7)
    f2 = m_poly(W, H, [(42, 16), (49, 20), (56, 28), (58, 39), (55, 50), (48, 56), (36, 58), (45, 28), (39, 40)]) & rock
    ramp_fill(b, f2, ["#0f191f", "#1c2a33", "#2a3a45"], f_linear(W, H, 36, 20, 58, 58), 0.55)
    ss(b, [(30, 27), (34, 35), (30, 42), (34, 50)], 1, "#0c1419")
    ss(b, [(42, 24), (38, 31), (41, 37)], 1, "#0c1419")
    ss(b, [(22, 34), (24, 39), (21, 45)], 1, "#0c1419")
    for (cx, cy, rx, ry) in ((24, 45, 6, 4), (47, 35, 4, 3), (36, 50, 4, 2)):
        m = m_ell(W, H, cx, cy, rx, ry) & rock
        ramp_fill(b, m, ["#5b2e1e", "#8f4a26", "#c9763c"], f_radial(W, H, cx - 2, cy - 2, rx * 2, ry * 2), 0.7)
    # 小碎矿
    ee(b, 13, 53, 7, 4, "#26353f")
    ee(b, 12, 51, 4, 2, "#586f7c")
    # 矿脉亮线
    ss(b, [(22, 23), (28, 26), (33, 18), (42, 16)], 1, "#c3d2d4")
    ss(b, [(42, 16), (49, 20), (56, 28)], 1, "#9ab2bc")
    return finish(W, H, b, glows=((32, 34, 30, 30, "#8299a4", 55),),
                  sparks=((51, 12, 3, "#d9e4e8", "#ffffff"), (11, 22, 2, "#c3d2d4", "#ffffff")))


def min_chitong():
    W = H = 64
    b = new_cv(W, H)
    rock = m_poly(W, H, [(7, 49), (8, 37), (16, 27), (25, 21), (30, 24), (37, 17), (45, 18), (51, 23),
                         (57, 30), (58, 41), (54, 51), (45, 56), (30, 57), (16, 54)])
    ramp_fill(b, rock, ["#3a1a15", "#5a271c", "#8a3c25", "#bf5a32", "#e48549"],
              f_radial(W, H, 24, 26, 34, 32), 0.7)
    f1 = m_poly(W, H, [(16, 27), (25, 21), (30, 24), (37, 17), (45, 18), (37, 28), (28, 32), (19, 34)]) & rock
    ramp_fill(b, f1, ["#8a3c25", "#bf5a32", "#e48549", "#ffc07c"], f_linear(W, H, 16, 34, 42, 17), 0.7)
    f2 = m_poly(W, H, [(45, 18), (51, 23), (57, 30), (58, 41), (54, 51), (45, 56), (30, 57), (43, 30), (39, 44)]) & rock
    ramp_fill(b, f2, ["#2e1410", "#4a2118", "#6e3220"], f_linear(W, H, 38, 20, 58, 56), 0.55)
    # 铜绿斑
    for (cx, cy, rx, ry) in ((20, 43, 5, 3), (35, 49, 5, 3), (47, 30, 4, 3), (27, 30, 3, 2)):
        m = m_ell(W, H, cx, cy, rx, ry) & rock
        ramp_fill(b, m, ["#1c4a3c", "#2b6657", "#4b9a7e", "#87c7a6"], f_radial(W, H, cx - 1, cy - 1, rx * 2, ry * 2), 0.6)
    ss(b, [(31, 30), (35, 38), (30, 45), (34, 53)], 1, "#2a120e")
    ss(b, [(44, 23), (41, 29), (45, 35)], 1, "#2a120e")
    # 一簇铜晶
    c1 = m_poly(W, H, [(39, 20), (43, 6), (47, 20), (44, 28), (41, 28)])
    ramp_fill(b, c1, ["#7a2f1e", "#c65a2e", "#f09a52", "#ffd39c"], f_linear(W, H, 42, 28, 44, 6), 0.5)
    ss(b, [(43, 20), (43, 8)], 1, "#ffe3b0")
    c2 = m_poly(W, H, [(48, 22), (52, 12), (55, 24), (51, 29)])
    ramp_fill(b, c2, ["#7a2f1e", "#c65a2e", "#f09a52"], f_linear(W, H, 52, 28, 52, 12), 0.5)
    ee(b, 13, 53, 7, 4, "#4a2118")
    ee(b, 12, 51, 4, 2, "#c65a2e")
    return finish(W, H, b, glows=((32, 34, 30, 30, "#e1733d", 55),),
                  sparks=((50, 10, 3, "#ffd39c", "#fffbe8"), (14, 24, 2, "#f09a52", "#fffbe8")))


def min_xuantie():
    W = H = 64
    b = new_cv(W, H)
    # 背后小晶
    for (pts, cols) in (
        ([(10, 44), (14, 24), (19, 14), (24, 26), (27, 44)], ["#0d1424", "#1a2740", "#2b3d60", "#4d6892"]),
        ([(38, 46), (41, 18), (47, 8), (52, 20), (52, 42), (46, 50)], ["#0b1220", "#17233b", "#283a5e", "#44618a"]),
    ):
        m = m_poly(W, H, pts)
        ramp_fill(b, m, cols, f_linear(W, H, min(p[0] for p in pts), 46, sum(p[0] for p in pts) / len(pts), 8), 0.6)
    # 主晶体
    main = m_poly(W, H, [(20, 52), (21, 34), (27, 20), (32, 7), (37, 22), (42, 32), (43, 52), (36, 57), (27, 57)])
    ramp_fill(b, main, ["#0a101e", "#16233c", "#273b60", "#42608f", "#7f9cc8", "#c5d8f0"],
              f_linear(W, H, 23, 50, 35, 8), 0.65)
    # 左亮面
    left = m_poly(W, H, [(21, 34), (27, 20), (32, 7), (32, 30), (30, 50), (22, 52)]) & main
    ramp_fill(b, left, ["#263b5e", "#42608f", "#7f9cc8", "#c5d8f0"], f_linear(W, H, 24, 45, 32, 8), 0.6)
    # 棱线
    ss(b, [(32, 8), (32, 30), (30, 50)], 1, "#dce9ff")
    ss(b, [(32, 30), (41, 44)], 1, "#2a3d60")
    ss(b, [(38, 22), (36, 34), (39, 46)], 1, "#0a101e")
    ss(b, [(27, 20), (25, 30), (27, 38)], 1, "#0a101e")
    # 玄铁纹
    ss(b, [(28, 44), (34, 42), (36, 47)], 1, "#7f9cc8")
    # 底部碎块
    ee(b, 16, 54, 6, 4, "#17233b")
    ee(b, 15, 52, 3, 2, "#42608f")
    return finish(W, H, b, glows=((32, 34, 34, 34, "#42608f", 70),),
                  sparks=((33, 5, 3, "#dce9ff", "#ffffff"), (52, 12, 2, "#7f9cc8", "#ffffff"), (9, 28, 2, "#7f9cc8", "#ffffff")))


def min_hanyin():
    W = H = 64
    b = new_cv(W, H)
    # 两块冰银主晶
    c1 = m_poly(W, H, [(25, 54), (20, 36), (24, 22), (31, 8), (37, 23), (41, 38), (38, 54), (33, 58)])
    ramp_fill(b, c1, ["#24435a", "#3f6b86", "#6ea6c5", "#a5d5ea", "#dcf2fa", "#ffffff"],
              f_linear(W, H, 23, 52, 34, 8), 0.65)
    left = m_poly(W, H, [(21, 36), (24, 22), (31, 8), (31, 28), (29, 50), (25, 54)]) & c1
    ramp_fill(b, left, ["#6ea6c5", "#a5d5ea", "#dcf2fa"], f_linear(W, H, 22, 45, 31, 8), 0.55)
    ss(b, [(31, 9), (31, 30), (30, 52)], 1, "#ffffff")
    ss(b, [(37, 24), (35, 36), (38, 48)], 1, "#24435a")
    # 右侧晶
    c2 = m_poly(W, H, [(38, 51), (40, 32), (46, 18), (51, 29), (54, 43), (50, 53), (44, 56)])
    ramp_fill(b, c2, ["#1d3a4d", "#3f6b86", "#77b2cf", "#bfe8ff"], f_linear(W, H, 42, 52, 48, 18), 0.6)
    ss(b, [(46, 20), (46, 36), (48, 48)], 1, "#ffffff")
    # 小晶
    c3 = m_poly(W, H, [(10, 52), (13, 36), (19, 28), (23, 40), (22, 53), (16, 56)])
    ramp_fill(b, c3, ["#24435a", "#4f86a3", "#8fc3db", "#d2eef8"], f_linear(W, H, 14, 52, 19, 29), 0.6)
    # 霜花 / 雪点
    for (sx, sy) in ((19, 44), (30, 34), (45, 41), (36, 51), (49, 30), (14, 49)):
        px(b, sx, sy, "#ffffff")
    for (dx, dy) in ((2, 0), (-2, 0), (0, 2), (0, -2)):
        px(b, 30 + dx, 34 + dy, "#bfe8ff")
    # 底边冰碴
    ee(b, 35, 58, 15, 3, "#3f6b86")
    ee(b, 30, 56, 9, 2, "#a5d5ea")
    return finish(W, H, b, glows=((32, 36, 32, 32, "#8ccbe8", 70),),
                  sparks=((31, 6, 3, "#e8fbff", "#ffffff"), (51, 16, 2, "#bfe8ff", "#ffffff"), (10, 30, 2, "#bfe8ff", "#ffffff")))


def min_lingyu():
    W = H = 64
    b = new_cv(W, H)
    rock = m_poly(W, H, [(7, 45), (9, 33), (16, 23), (27, 17), (41, 17), (52, 23), (58, 33), (58, 44),
                         (53, 52), (43, 57), (26, 58), (14, 53)])
    ramp_fill(b, rock, ["#182a25", "#263f37", "#3c6154", "#577f6c", "#7fa891"],
              f_radial(W, H, 24, 26, 34, 32), 0.7)
    # 开窗玉肉
    jade = m_ell(W, H, 33, 37, 16, 15) | m_poly(W, H, [(22, 30), (28, 24), (38, 24), (44, 32), (39, 30), (33, 26), (27, 31)])
    ramp_fill(b, jade, ["#1c4a3c", "#2b6657", "#4b9a7e", "#87c7a6", "#d4f5df"],
              f_radial(W, H, 28, 30, 28, 26), 0.7)
    # 玉纹
    ss(b, [(25, 37), (30, 34), (34, 39), (29, 43), (35, 48), (41, 45)], 1, "#1c4a3c")
    ss(b, [(36, 30), (40, 34), (39, 41)], 1, "#2b6657")
    ee(b, 27, 32, 4, 3, "#e9fff0")
    px(b, 26, 31, "#ffffff")
    # 石壳裂纹
    ss(b, [(16, 23), (20, 31), (17, 38)], 1, "#0e1d18")
    ss(b, [(52, 23), (48, 31), (53, 37), (50, 45)], 1, "#0e1d18")
    ss(b, [(43, 57), (41, 49), (46, 44)], 1, "#0e1d18")
    # 金丝
    ss(b, [(20, 44), (28, 49), (37, 47), (44, 50)], 1, "#c9a457")
    ss(b, [(44, 30), (50, 28), (54, 32)], 1, "#c9a457")
    # 嫩芽
    ss(b, [(33, 23), (33, 16), (37, 11)], 1, "#4b9a7e")
    pp(b, [(37, 13), (42, 8), (42, 14), (38, 16)], "#87c7a6")
    pp(b, [(33, 17), (28, 12), (28, 18), (32, 20)], "#4b9a7e")
    # 小碎玉
    pp(b, [(12, 50), (18, 47), (21, 52), (16, 56)], "#4b9a7e")
    pp(b, [(14, 51), (18, 49), (18, 52)], "#87c7a6")
    return finish(W, H, b, glows=((32, 36, 32, 32, "#4b9a7e", 70),),
                  sparks=((43, 10, 3, "#d4f5df", "#ffffff"), (11, 30, 2, "#87c7a6", "#ffffff")))


def min_xingyun():
    W = H = 64
    b = new_cv(W, H)
    rock = m_poly(W, H, [(6, 48), (9, 36), (18, 28), (23, 20), (34, 18), (40, 23), (48, 16), (56, 26),
                         (58, 39), (52, 51), (41, 56), (28, 57), (15, 54)])
    ramp_fill(b, rock, ["#100e24", "#1d193c", "#322d63", "#4a4589", "#7b76c8"],
              f_radial(W, H, 25, 28, 34, 32), 0.7)
    f1 = m_poly(W, H, [(18, 28), (23, 20), (34, 18), (40, 23), (48, 16), (43, 28), (33, 32), (22, 35)]) & rock
    ramp_fill(b, f1, ["#3a346e", "#4a4589", "#6f69b8", "#a39ef0"], f_linear(W, H, 18, 34, 45, 17), 0.65)
    f2 = m_poly(W, H, [(48, 16), (56, 26), (58, 39), (52, 51), (41, 56), (28, 57), (43, 32), (39, 46)]) & rock
    ramp_fill(b, f2, ["#0a0818", "#151230", "#27224e"], f_linear(W, H, 38, 20, 56, 56), 0.55)
    # 陨坑
    crater = m_ell(W, H, 33, 40, 9, 6)
    ramp_fill(b, crater & rock, ["#0a0818", "#191536", "#2c2757"], f_radial(W, H, 30, 38, 12, 10), 0.5)
    c_rim = m_stroke(W, H, arc_pts(33, 40, 9, 6, 190, 340, 12), 1)
    paint(b, c_rim & rock, "#a39ef0")
    # 星纹裂隙
    ss(b, [(24, 33), (29, 36), (27, 42), (33, 46)], 1, "#8c8ad8")
    ss(b, [(38, 26), (42, 30), (40, 36)], 1, "#8c8ad8")
    ss(b, [(46, 32), (49, 37), (47, 43)], 1, "#6f69b8")
    # 星点
    rng = np.random.default_rng(SEED + 900)
    for _ in range(15):
        sx = int(rng.integers(12, 56))
        sy = int(rng.integers(24, 54))
        if rock[sy, sx]:
            px(b, sx, sy, ["#d9d2bd", "#bfe8ff", "#ecd08a", "#a39ef0"][int(rng.integers(0, 4))])
    for (sx, sy) in ((20, 30), (48, 24), (30, 24), (36, 30)):
        sparkle(b, sx, sy, 1, "#c5c0ff", "#ffffff")
    # 小陨块
    pp(b, [(48, 52), (53, 48), (57, 51), (54, 56), (49, 56)], "#27224e")
    pp(b, [(50, 52), (53, 50), (54, 52)], "#7b76c8")
    return finish(W, H, b, glows=((32, 34, 32, 32, "#7b76c8", 66), (44, 22, 20, 20, "#8c8ad8", 40)),
                  sparks=((37, 12, 3, "#d9e0ff", "#ffffff"), (12, 25, 2, "#a39ef0", "#ffffff"), (55, 17, 2, "#a39ef0", "#ffffff")))


def min_longlin():
    W = H = 64
    b = new_cv(W, H)
    rock = m_poly(W, H, [(8, 48), (9, 35), (16, 25), (25, 20), (32, 14), (39, 20), (50, 24), (56, 35),
                         (57, 47), (51, 55), (40, 58), (25, 57), (14, 53)])
    ramp_fill(b, rock, ["#3a2410", "#5c3918", "#8a5c25", "#c9a457", "#ecd08a"],
              f_radial(W, H, 24, 26, 36, 32), 0.7)
    # 龙鳞：多排弧形鳞片
    rows = [(27, [19, 30, 41, 52]), (35, [14, 25, 36, 47, 56]), (43, [18, 30, 42, 53]), (51, [24, 36, 47])]
    for ri, (ry, xs) in enumerate(rows):
        for cx in xs:
            sm = m_ell(W, H, cx, ry, 7, 6) & rock
            ramp_fill(b, sm, ["#5c3918", "#8a5c25", "#c9a457", "#ecd08a", "#fff0b8"],
                      f_radial(W, H, cx - 2, ry - 3, 12, 12), 0.6)
            # 鳞缘暗弧
            arc = m_stroke(W, H, arc_pts(cx, ry, 7, 6, 10, 170, 12), 1)
            paint(b, arc & rock, "#4a2c12")
            # 鳞心高光
            px(b, cx - 2, ry - 2, "#fff0b8")
    # 龙角状石脊
    horn = m_poly(W, H, [(30, 17), (29, 7), (35, 12), (39, 4), (41, 17), (36, 22)])
    ramp_fill(b, horn, ["#5c3918", "#c9a457", "#ecd08a", "#fff0b8"], f_linear(W, H, 33, 20, 38, 5), 0.6)
    # 裂金
    ss(b, [(12, 46), (20, 49), (26, 46)], 1, "#4a2c12")
    ss(b, [(40, 56), (44, 49), (51, 46)], 1, "#4a2c12")
    # 红光脉
    ss(b, [(45, 27), (48, 32), (46, 38)], 1, "#bf3a30")
    px(b, 47, 31, "#e3543f")
    return finish(W, H, b, glows=((32, 34, 32, 32, "#c9a457", 64), (48, 28, 18, 18, "#e1733d", 40)),
                  sparks=((43, 11, 3, "#fff0b8", "#ffffff"), (11, 27, 2, "#ecd08a", "#ffffff")))


MINERAL_FUNCS = [min_tiemeng, min_chitong, min_xuantie, min_hanyin, min_lingyu, min_xingyun, min_longlin]
MINERAL_IDS = ["tiemeng", "chitong", "xuantie", "hanyin", "lingyu", "xingyun", "longlin"]


def build_minerals():
    MIN_DIR.mkdir(parents=True, exist_ok=True)
    for i, (mid, fn) in enumerate(zip(MINERAL_IDS, MINERAL_FUNCS)):
        cv = fn()
        save_rgba(cv, MIN_DIR / (mid + ".png"))
        print("[mineral]", mid)


# ============================================================================
# 装备 8（96x96）：3 剑 / 3 甲 / 2 佩饰
# ============================================================================
def draw_sword(b, base, tip, w, ramp, guard_len=12, guard_thick=2.2, grip_len=14, grip_w=3.2,
               guard_ramp=("#6b4b2e", "#c9a457", "#ecd08a"), grip_ramp=("#2a1d15", "#4a3524", "#6b4b2e"),
               tassel="#bf3a30", tassel_len=14, ridge_col=None):
    H, W = b.shape[:2]
    dx, dy = tip[0] - base[0], tip[1] - base[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    vx, vy = -uy, ux

    def P(t, off):
        return (base[0] + ux * L * t + vx * off, base[1] + uy * L * t + vy * off)

    left = [P(0, w * 0.5), P(0.62, w * 0.47), P(0.86, w * 0.3), P(0.96, w * 0.14), P(1.0, 0)]
    right = [P(0, -w * 0.5), P(0.62, -w * 0.47), P(0.87, -w * 0.3), P(0.97, -w * 0.13)]
    m = m_poly(W, H, left + right[::-1])
    xx = np.arange(W)[None, :]
    yy = np.arange(H)[:, None]
    proj = (xx - base[0]) * vx + (yy - base[1]) * vy
    fld = np.clip(0.5 - proj / max(w * 1.05, 1.0), 0, 1)
    ramp_fill(b, m, ramp, fld, 0.45)
    rc = ridge_col or ramp[-2]
    ss(b, [P(0.04, 0), P(0.55, 0.2), P(0.9, 0.3)], 1, rc)
    ss(b, [P(0.04, 1.2), P(0.7, 1.2), P(0.95, 0.5)], 1, ramp[-1])
    ss(b, left[:-1], 1, ramp[-1])

    ang = math.degrees(math.atan2(uy, ux)) + 90
    gm = m_poly(W, H, quad_band(base[0], base[1], ang, guard_len, guard_thick))
    gf = f_linear(W, H, base[0] - vx * guard_len * 0.6 - ux * 4, base[1] - vy * guard_len * 0.6 - uy * 4,
                  base[0] + vx * guard_len * 0.6 + ux * 4, base[1] + vy * guard_len * 0.6 + uy * 4)
    ramp_fill(b, gm, list(guard_ramp), gf, 0.6)
    for sgn in (-1, 1):
        ex = base[0] + vx * guard_len * sgn
        ey = base[1] + vy * guard_len * sgn
        ee(b, ex, ey, 3.0, 3.0, guard_ramp[1])
        px(b, ex - 0.8, ey - 0.8, guard_ramp[-1])
    # 护手宝石
    ee(b, base[0], base[1], 3.2, 3.2, guard_ramp[1])
    ee(b, base[0], base[1], 1.8, 1.8, "#8ccbe8")
    px(b, base[0] - 1, base[1] - 1, "#ffffff")

    # 握柄
    gx0 = base[0] - ux * grip_len
    gy0 = base[1] - uy * grip_len
    gmx, gmy = (base[0] + gx0) / 2, (base[1] + gy0) / 2
    gpoly = quad_band(gmx, gmy, math.degrees(math.atan2(uy, ux)), grip_len / 2, grip_w)
    paint(b, m_poly(W, H, gpoly), grip_ramp[1])
    for t in (0.2, 0.42, 0.64, 0.86):
        wx = base[0] - ux * grip_len * t
        wy = base[1] - uy * grip_len * t
        ss(b, [(wx + vx * grip_w, wy + vy * grip_w), (wx - vx * grip_w, wy - vy * grip_w)], 1, grip_ramp[2])
    ee(b, gx0, gy0, 3.4, 3.4, guard_ramp[1])
    ee(b, gx0 - 0.6, gy0 - 0.6, 1.5, 1.5, guard_ramp[-1])

    # 穗子（垂坠）
    if tassel:
        pts = [(gx0, gy0 + 2), (gx0 - 2, gy0 + 6), (gx0 - 3, min(H - 6, gy0 + 10)),
               (gx0 - 2, min(H - 4, gy0 + tassel_len))]
        ss(b, pts, 2, tassel)
        ee(b, pts[-1][0], pts[-1][1], 2.4, 2.4, tassel)
        px(b, pts[-1][0] - 1, pts[-1][1] - 1, "#ffe3b0")
    return m


def eq_qingfeng():
    W = H = 96
    b = new_cv(W, H)
    draw_sword(b, (30, 66), (86, 10), 8, ["#234a55", "#2f6f7d", "#4b9a9e", "#8fe0d0", "#e2fff6"],
               guard_len=13, guard_thick=2.2, grip_len=14, grip_w=3.2,
               guard_ramp=("#6b4b2e", "#c9a457", "#ecd08a"), grip_ramp=("#17343a", "#2b565e", "#4b8a86"),
               tassel="#87c7a6")
    # 绕剑清风
    ss(b, [(20, 48), (32, 42), (46, 45), (58, 39)], 1, "#8fe0d0")
    ss(b, [(60, 30), (68, 25), (77, 27)], 1, "#87c7a6")
    ss(b, [(14, 56), (20, 51)], 1, "#4b9a9e")
    px(b, 20, 48, "#e2fff6")
    px(b, 58, 39, "#e2fff6")
    return finish(W, H, b, glows=((46, 42, 46, 46, "#4b9a9e", 56), (72, 22, 26, 26, "#8fe0d0", 50)),
                  sparks=((88, 8, 3, "#e2fff6", "#ffffff"), (18, 40, 2, "#8fe0d0", "#ffffff"), (64, 16, 2, "#87c7a6", "#ffffff")))


def eq_chitong():
    W = H = 96
    b = new_cv(W, H)
    draw_sword(b, (25, 68), (86, 9), 15, ["#4a1f17", "#7a3220", "#a54a2b", "#c9764c", "#e8a76a", "#ffd39c"],
               guard_len=19, guard_thick=3.0, grip_len=13, grip_w=4.0,
               guard_ramp=("#5a3d28", "#9a7a3f", "#c9a457", "#ecd08a"), grip_ramp=("#2a1410", "#4a2418", "#7a3a22"),
               tassel="#bf3a30", ridge_col="#7a3220")
    # 重剑赤纹
    ss(b, [(42, 48), (50, 44), (58, 46), (66, 40), (74, 34)], 1, "#7a3220")
    ss(b, [(34, 55), (40, 52)], 1, "#7a3220")
    # 护手红宝石
    ee(b, 25, 68, 3.0, 3.0, "#bf3a30")
    px(b, 24, 67, "#ffe3b0")
    # 火星
    px(b, 70, 28, "#f2a451")
    px(b, 78, 22, "#ecd08a")
    px(b, 60, 38, "#f2a451")
    return finish(W, H, b, glows=((48, 42, 50, 50, "#e1733d", 62), (68, 24, 36, 36, "#f2a451", 46)),
                  sparks=((86, 8, 3, "#ffe3b0", "#ffffff"), (32, 44, 2, "#f2a451", "#ffffff"), (72, 12, 2, "#ecd08a", "#ffffff")))


def eq_xingyun():
    W = H = 96
    b = new_cv(W, H)
    draw_sword(b, (30, 67), (88, 9), 8.5, ["#141a3a", "#252c5c", "#3f4a8f", "#7c8cd8", "#c9d8ff"],
               guard_len=15, guard_thick=2.2, grip_len=14, grip_w=3.2,
               guard_ramp=("#3b3568", "#6f69b8", "#a39ef0", "#e4e0ff"), grip_ramp=("#15122e", "#2a2450", "#453d7c"),
               tassel="#8c8ad8")
    # 剑身星点
    for (sx, sy) in ((40, 56), (48, 48), (56, 43), (63, 35), (70, 29), (52, 38), (76, 21)):
        px(b, sx, sy, "#ffffff")
        px(b, sx + 1, sy, "#bfe8ff")
    sparkle(b, 62, 34, 2, "#c9d8ff", "#ffffff")
    sparkle(b, 45, 52, 1, "#c9d8ff", "#ffffff")
    # 月牙护手翼
    ss(b, arc_pts(30, 67, 12, 12, 200, 340, 14), 2, "#c9d8ff")
    # 星屑
    for (sx, sy) in ((20, 46), (68, 14), (80, 30), (26, 82)):
        px(b, sx, sy, "#a39ef0")
    return finish(W, H, b, glows=((48, 42, 50, 50, "#7c8cd8", 66), (70, 22, 30, 30, "#8c8ad8", 46)),
                  sparks=((90, 8, 3, "#e4e0ff", "#ffffff"), (16, 54, 2, "#c9d8ff", "#ffffff"), (72, 36, 2, "#a39ef0", "#ffffff")))


def eq_xuantie():
    W = H = 96
    b = new_cv(W, H)
    torso_pts = [(32, 20), (48, 28), (64, 20), (80, 26), (86, 36), (82, 44), (72, 42), (70, 52), (71, 64),
                 (70, 76), (66, 90), (52, 93), (44, 93), (30, 90), (26, 76), (25, 64), (26, 52), (24, 42),
                 (14, 44), (10, 36), (16, 26)]
    tm = m_poly(W, H, torso_pts)
    ramp_fill(b, tm, ["#0c111c", "#172234", "#24364e", "#3a536e", "#5f7f9a", "#93b1c6"],
              f_radial(W, H, 38, 30, 52, 55), 0.65)
    # 双肩甲
    for sgn in (-1, 1):
        cx = 48 + sgn * 30
        pts = [(cx - 20, 26), (cx, 22), (cx + 20, 26), (cx + 16, 40), (cx, 44), (cx - 16, 40)]
        pm = m_poly(W, H, pts)
        ramp_fill(b, pm, ["#16263a", "#27405a", "#40627f", "#6b8ca5", "#a9c2d2"],
                  f_linear(W, H, cx - 20, 24, cx + 20, 44), 0.6)
        inner_stroke(b, pm, "#0b111b", 1)
        ss(b, [(cx - 14, 30), (cx, 27), (cx + 14, 30)], 1, "#8fa8be")
        ss(b, [(cx - 14, 36), (cx, 34), (cx + 14, 36)], 1, "#0b111b")
        ee(b, cx, 35, 2, 2, "#c9a457")
    # 领口
    ee(b, 48, 28, 11, 5, "#0a0e16")
    ss(b, [(36, 22), (48, 30), (60, 22)], 2, "#c9a457")
    # 胸甲中线 & 甲片纹
    for yy in (42, 50, 58, 66):
        ss(b, [(30, yy), (48, yy + 3), (66, yy)], 1, "#0a111a")
        for xx in range(33, 65, 8):
            px(b, xx, yy + 1, "#6b8ca5")
    ss(b, [(48, 30), (48, 72)], 1, "#8fa8be")
    # 护心镜
    dm = m_poly(W, H, star_pts(48, 48, 8, 4, 4))
    paint(b, dm, "#0b111b")
    dm2 = m_poly(W, H, star_pts(48, 48, 6, 3, 4))
    ramp_fill(b, dm2, ["#3a536e", "#5f7f9a", "#93b1c6"], f_radial(W, H, 46, 46, 10, 10))
    px(b, 47, 47, "#d9efff")
    # 腰带
    bm = m_rect(W, H, 27, 70, 69, 78)
    ramp_fill(b, bm, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457"], f_linear(W, H, 27, 70, 27, 78), 0.5)
    ee(b, 48, 74, 5, 4, "#1b2c42")
    ee(b, 48, 74, 2.5, 2.2, "#8ccbe8")
    px(b, 47, 73, "#ffffff")
    # 甲裙
    for i in range(4):
        x0 = 30 + i * 9
        pts = [(x0, 80), (x0 + 8, 80), (x0 + 7, 92), (x0 + 1, 92)]
        pm = m_poly(W, H, pts)
        ramp_fill(b, pm, ["#172234", "#24364e", "#3a536e"], f_linear(W, H, x0, 80, x0 + 8, 92), 0.5)
        inner_stroke(b, pm, "#0a111a", 1)
        px(b, x0 + 4, 86, "#c9a457")
        px(b, x0 + 4, 88, "#c9a457")
    # 锁子甲袖口阴影
    for sgn in (-1, 1):
        cx = 48 + sgn * 27
        for yy in (50, 56, 62):
            ss(b, [(cx - 8, yy), (cx + 4 * sgn, yy - 2)], 1, "#0a111a")
    return finish(W, H, b, glows=((48, 48, 44, 44, "#3a536e", 55),),
                  sparks=((28, 26, 2, "#93b1c6", "#ffffff"), (70, 60, 2, "#93b1c6", "#ffffff")))


def eq_longlin():
    W = H = 96
    b = new_cv(W, H)
    torso_pts = [(32, 20), (48, 28), (64, 20), (80, 24), (88, 32), (86, 44), (74, 44), (70, 54), (70, 66),
                 (70, 78), (66, 92), (52, 94), (44, 94), (30, 92), (26, 78), (26, 66), (26, 54), (22, 44),
                 (10, 44), (8, 32), (16, 24)]
    tm = m_poly(W, H, torso_pts)
    ramp_fill(b, tm, ["#30140f", "#5a2117", "#8a3120", "#b84a28", "#e0773a", "#f2a451"],
              f_radial(W, H, 38, 28, 52, 58), 0.65)
    # 鳞甲：多排小弧
    for i, yy in enumerate((36, 44, 52, 60, 68, 76, 84)):
        off = 0 if i % 2 == 0 else 5
        for xx in range(24 + off, 76, 10):
            arc = m_stroke(W, H, arc_pts(xx, yy, 5, 4, 15, 165, 10), 1)
            paint(b, arc & tm, "#5a2117")
            px(b, xx - 2, yy, "#ffd88a")
            px(b, xx - 3, yy + 1, "#f2a451")
    # 金边 / 领口
    ss(b, [(34, 22), (48, 31), (62, 22)], 2, "#ecd08a")
    ss(b, [(36, 24), (48, 33), (60, 24)], 1, "#9a7a3f")
    # 龙首肩甲
    for sgn in (-1, 1):
        cx = 48 + sgn * 31
        pm = m_poly(W, H, [(cx - 17, 28), (cx - 4, 22), (cx + 13, 20), (cx + 19, 28), (cx + 15, 40), (cx, 44), (cx - 17, 40)])
        ramp_fill(b, pm, ["#4a1c12", "#7a2c1a", "#b04524", "#e0773a", "#ffd88a"],
                  f_linear(W, H, cx - 17, 22, cx + 17, 44), 0.6)
        inner_stroke(b, pm, "#2a100c", 1)
        # 龙目与角
        ee(b, cx + sgn * 4, 31, 3, 2, "#ecd08a")
        px(b, cx + sgn * 4, 31, "#2a100c")
        ss(b, [(cx + sgn * 8, 20), (cx + sgn * 12, 14)], 3, "#ecd08a")
        ss(b, [(cx + sgn * 14, 22), (cx + sgn * 17, 17)], 2, "#c9a457")
        ss(b, [(cx - 10, 36), (cx + 10, 38)], 1, "#5a2117")
    # 胸中龙纹圆徽
    ee(b, 48, 48, 11, 11, "#2a100c")
    ee(b, 48, 48, 9.5, 9.5, "#c9a457")
    ee(b, 48, 48, 7.5, 7.5, "#5a2117")
    ss(b, [(43, 50), (47, 44), (52, 46), (50, 52), (54, 51)], 2, "#ecd08a")
    px(b, 48, 46, "#fff0b8")
    # 金腰带 + 红宝石
    bm = m_rect(W, H, 25, 70, 71, 79)
    ramp_fill(b, bm, ["#5a3d1c", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 25, 70, 25, 79), 0.5)
    ee(b, 48, 74.5, 6, 4.5, "#2a100c")
    ee(b, 48, 74.5, 4, 3, "#bf3a30")
    ee(b, 47, 74, 1.4, 1.4, "#ffe3b0")
    # 裙甲尖片
    for i in range(3):
        x0 = 31 + i * 13
        pts = [(x0, 80), (x0 + 11, 80), (x0 + 8, 92), (x0 + 5, 95), (x0 + 2, 91)]
        pm = m_poly(W, H, pts)
        ramp_fill(b, pm, ["#5a2117", "#8a3120", "#b84a28", "#e0773a"], f_linear(W, H, x0, 80, x0 + 10, 94), 0.5)
        inner_stroke(b, pm, "#2a100c", 1)
        px(b, x0 + 5, 87, "#ecd08a")
    return finish(W, H, b, glows=((48, 48, 50, 50, "#e1733d", 58), (70, 30, 24, 24, "#f2a451", 38)),
                  sparks=((26, 24, 3, "#ffd88a", "#ffffff"), (70, 58, 2, "#ffd88a", "#ffffff"), (48, 20, 2, "#ecd08a", "#ffffff")))


def eq_hanyin():
    W = H = 96
    b = new_cv(W, H)
    cx, cy = 48, 46
    # 顶部挂环与绳
    ss(b, [(48, 10), (48, 20)], 2, "#bf3a30")
    ee(b, 48, 11, 4, 3.5, "#c9a457")
    ee(b, 48, 11, 2, 1.6, "#2a1d15")
    # 外银环
    ring = m_disc(W, H, cx, cy, 28) & ~m_disc(W, H, cx, cy, 22)
    ramp_fill(b, ring, ["#1c3b50", "#3a647e", "#6b9cb5", "#a5d0e2", "#e3f5fc", "#ffffff"],
              f_radial(W, H, cx - 14, cy - 16, 48, 48), 0.65)
    inner_stroke(b, m_disc(W, H, cx, cy, 28), "#0d2233", 1)
    inner_stroke(b, m_disc(W, H, cx, cy, 22), "#0d2233", 1)
    # 镜面
    disc = m_disc(W, H, cx, cy, 21)
    ramp_fill(b, disc, ["#0f2a3a", "#16465e", "#236b86", "#3c97b0", "#7fc8d0"],
              f_radial(W, H, cx - 7, cy - 8, 40, 40), 0.6)
    # 冰纹镜心：雪花
    for a in range(0, 180, 30):
        ar = math.radians(a)
        x1 = cx + 16 * math.cos(ar); y1 = cy + 16 * math.sin(ar)
        x2 = cx - 16 * math.cos(ar); y2 = cy - 16 * math.sin(ar)
        ss(b, [(x1, y1), (x2, y2)], 1, "#bfe8ff")
    for a in range(0, 360, 60):
        ar = math.radians(a)
        for rr in (9, 13):
            bx = cx + rr * math.cos(ar); by = cy + rr * math.sin(ar)
            ss(b, [(bx, by), (bx + 4 * math.cos(ar + 0.9), by + 4 * math.sin(ar + 0.9))], 1, "#e3f5fc")
            ss(b, [(bx, by), (bx + 4 * math.cos(ar - 0.9), by + 4 * math.sin(ar - 0.9))], 1, "#e3f5fc")
    ee(b, cx, cy, 7, 7, "#c9a457")
    ee(b, cx, cy, 4.5, 4.5, "#8ccbe8")
    ee(b, cx - 1.5, cy - 1.5, 1.5, 1.5, "#ffffff")
    # 环上刻纹
    for a in range(0, 360, 45):
        ar = math.radians(a)
        ex = cx + 25 * math.cos(ar); ey = cy + 25 * math.sin(ar)
        px(b, ex, ey, "#c9a457")
        px(b, ex + 1, ey, "#ecd08a")
    # 流苏
    ss(b, [(48, 80), (48, 88)], 2, "#bf3a30")
    ee(b, 48, 80, 4, 3, "#c9a457")
    ee(b, 48, 80, 2, 1.5, "#bf3a30")
    for dx_ in (-3, -1, 1, 3):
        ss(b, [(48, 88), (48 + dx_, 95)], 1, "#bf3a30")
    return finish(W, H, b, glows=((48, 44, 46, 46, "#8ccbe8", 68),),
                  sparks=((22, 20, 3, "#e3f5fc", "#ffffff"), (75, 32, 2, "#bfe8ff", "#ffffff"), (64, 72, 2, "#8ccbe8", "#ffffff")))


def eq_lingyu():
    W = H = 96
    b = new_cv(W, H)
    # 红绳
    for pts in ([(48, 10), (40, 18), (36, 28)], [(48, 10), (56, 18), (60, 28)]):
        ss(b, pts, 2, "#bf3a30")
    ee(b, 48, 10, 4, 4, "#c9a457")
    ee(b, 48, 10, 2, 2, "#2a1d15")
    # 玉坠主体（水滴形）
    jade = m_ell(W, H, 48, 52, 20, 24) | m_poly(W, H, [(40, 30), (48, 26), (56, 30), (60, 44), (48, 42), (36, 44)])
    ramp_fill(b, jade, ["#173e36", "#2b6657", "#4b9a7e", "#87c7a6", "#c9f2d6", "#f1fff4"],
              f_radial(W, H, 40, 36, 42, 46), 0.65)
    inner_stroke(b, jade, "#0c2a24", 1)
    # 镂空云纹
    ss(b, [(36, 50), (42, 44), (48, 48), (54, 44), (60, 50)], 2, "#1c4a3c")
    ss(b, [(38, 58), (44, 54), (48, 58), (52, 54), (58, 58)], 2, "#1c4a3c")
    ee(b, 48, 64, 5, 4, "#1c4a3c")
    px(b, 38, 44, "#f1fff4")
    px(b, 50, 38, "#c9f2d6")
    # 金盖
    cap = m_poly(W, H, [(36, 30), (40, 24), (48, 22), (56, 24), (60, 30), (56, 34), (48, 32), (40, 34)])
    ramp_fill(b, cap, ["#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 38, 24, 58, 34), 0.5)
    inner_stroke(b, cap, "#3a2410", 1)
    ee(b, 48, 29, 3.5, 3, "#87c7a6")
    px(b, 47, 28, "#ffffff")
    # 底部金托
    cap2 = m_poly(W, H, [(40, 72), (48, 78), (56, 72), (52, 78), (48, 84), (44, 78)])
    ramp_fill(b, cap2, ["#6b4b2e", "#c9a457", "#ecd08a"], f_linear(W, H, 48, 72, 48, 84), 0.5)
    ee(b, 48, 86, 3, 3, "#c9a457")
    # 流苏
    for dx_ in (-4, -2, 0, 2, 4):
        ss(b, [(48, 88), (48 + dx_, 95)], 1, "#bf3a30" if dx_ % 2 == 0 else "#e3543f")
    # 玉光小点
    px(b, 28, 42, "#87c7a6"); px(b, 70, 56, "#87c7a6"); px(b, 62, 76, "#c9f2d6")
    return finish(W, H, b, glows=((48, 50, 46, 46, "#4b9a7e", 62),),
                  sparks=((22, 30, 3, "#c9f2d6", "#ffffff"), (74, 42, 2, "#87c7a6", "#ffffff"), (36, 70, 2, "#87c7a6", "#ffffff")))


def eq_zhaodan():
    W = H = 96
    b = new_cv(W, H)
    cx, cy = 48, 46
    # 顶部挂绳
    ss(b, [(48, 8), (48, 20)], 2, "#bf3a30")
    ee(b, 48, 9, 4, 4, "#c9a457")
    ee(b, 48, 9, 2, 2, "#2a1d15")
    # 宝珠
    orb = m_disc(W, H, cx, cy, 22)
    ramp_fill(b, orb, ["#3a2414", "#6d4a1e", "#b08a3e", "#e0bc6a", "#f9e6aa", "#fffdf0"],
              f_radial(W, H, cx - 8, cy - 9, 44, 44), 0.6)
    # 珠内云气
    ss(b, arc_pts(cx - 2, cy + 2, 14, 10, 180, 340, 16), 2, "#f2a451")
    ss(b, arc_pts(cx + 2, cy - 2, 12, 14, 20, 200, 14), 1, "#ecd08a")
    ee(b, cx - 9, cy - 10, 6, 4.5, "#fffdf0")
    px(b, cx - 12, cy - 12, "#ffffff")
    # 金焰托架
    for a in range(20, 341, 40):
        ar = math.radians(a)
        px1 = cx + 25 * math.cos(ar); py1 = cy + 25 * math.sin(ar)
        pts = [(px1, py1), (cx + 31 * math.cos(ar - 0.12), cy + 31 * math.sin(ar - 0.12)),
               (cx + 27 * math.cos(ar + 0.2), cy + 27 * math.sin(ar + 0.2))]
        pp(b, pts, "#c9a457")
    # 上下金扣
    cap = m_poly(W, H, [(40, 22), (48, 18), (56, 22), (52, 28), (48, 30), (44, 28)])
    ramp_fill(b, cap, ["#6b4b2e", "#c9a457", "#ecd08a"], f_linear(W, H, 44, 18, 52, 30), 0.5)
    eecap = m_poly(W, H, [(40, 70), (48, 74), (56, 70), (52, 78), (48, 82), (44, 78)])
    ramp_fill(b, eecap, ["#6b4b2e", "#c9a457", "#ecd08a"], f_linear(W, H, 48, 70, 48, 82), 0.5)
    ee(b, 48, 84, 4, 4, "#c9a457")
    ee(b, 48, 84, 2, 2, "#8f2a27")
    for dx_ in (-4, -2, 0, 2, 4):
        ss(b, [(48, 88), (48 + dx_, 95)], 1, "#bf3a30" if dx_ % 2 == 0 else "#e3543f")
    # 光芒
    for a in range(0, 360, 45):
        ar = math.radians(a)
        x1 = cx + 27 * math.cos(ar); y1 = cy + 27 * math.sin(ar)
        x2 = cx + 32 * math.cos(ar); y2 = cy + 32 * math.sin(ar)
        ss(b, [(x1, y1), (x2, y2)], 1, "#ecd08a")
    return finish(W, H, b, glows=((48, 46, 50, 50, "#ecd08a", 78), (48, 46, 28, 28, "#fffdf0", 55)),
                  sparks=((20, 24, 3, "#fff8e6", "#ffffff"), (76, 26, 3, "#ecd08a", "#ffffff"), (28, 72, 2, "#f2a451", "#ffffff"), (74, 68, 2, "#ecd08a", "#ffffff")))


EQUIPMENT_FUNCS = [eq_qingfeng, eq_chitong, eq_xuantie, eq_hanyin, eq_xingyun, eq_lingyu, eq_longlin, eq_zhaodan]
EQUIPMENT_IDS = ["eq_qingfeng", "eq_chitong", "eq_xuantie", "eq_hanyin", "eq_xingyun", "eq_lingyu", "eq_longlin", "eq_zhaodan"]


def build_equipment():
    EQ_DIR.mkdir(parents=True, exist_ok=True)
    for eid, fn in zip(EQUIPMENT_IDS, EQUIPMENT_FUNCS):
        save_rgba(fn(), EQ_DIR / (eid + ".png"))
        print("[equipment]", eid)


# ============================================================================
# 工具 4（64x64）：百炼锤 / 灵药碾 / 寻宝罗盘 / 商贾算盘
# ============================================================================
def tool_hammer():
    W = H = 64
    b = new_cv(W, H)
    # 木柄
    hx0, hy0, hx1, hy1 = 12, 53, 36, 26
    ang = math.degrees(math.atan2(hy1 - hy0, hx1 - hx0))
    hm = m_poly(W, H, quad_band((hx0 + hx1) / 2, (hy0 + hy1) / 2, ang, math.hypot(hx1 - hx0, hy1 - hy0) / 2, 3.1))
    ramp_fill(b, hm, ["#2a1d15", "#5a3d28", "#8a6239", "#c9a457"], f_linear(W, H, 10, 56, 40, 22), 0.5)
    # 柄上缠绳
    for t in (0.18, 0.3, 0.42):
        bx = hx0 + (hx1 - hx0) * t
        by = hy0 + (hy1 - hy0) * t
        bm = m_poly(W, H, quad_band(bx, by, ang, 1.6, 3.6))
        paint(b, bm, "#bf3a30")
        px(b, bx - 1, by, "#e3543f")
    # 锤头（垂直柄方向）
    hcx, hcy = 41, 21
    ha = ang + 90
    head = quad_band(hcx, hcy, ha, 15.5, 7.0)
    hm2 = m_poly(W, H, head)
    ramp_fill(b, hm2, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a", "#fff3c0"],
              f_linear(W, H, 28, 8, 56, 40), 0.55)
    inner_stroke(b, hm2, "#2a1d15", 1)
    # 高光棱线
    c1 = quad_band(hcx, hcy, ha, 15.5, 7.0)
    ss(b, [(c1[0][0], c1[0][1]), (c1[3][0], c1[3][1])], 1, "#fff3c0")
    ss(b, [(c1[1][0], c1[1][1]), (c1[2][0], c1[2][1])], 1, "#2a1d15")
    # 锤面刻纹
    face = quad_band(hcx, hcy, ha, 12.5, 4.2)
    fm = m_poly(W, H, face)
    ramp_fill(b, fm, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457"], f_linear(W, H, 30, 10, 50, 34), 0.5)
    inner_stroke(b, fm, "#2a1d15", 1)
    # 中央符文
    dm = m_poly(W, H, star_pts(hcx, hcy, 5.5, 2.5, 4))
    paint(b, dm, "#0e1c20")
    dm2 = m_poly(W, H, star_pts(hcx, hcy, 4.0, 1.8, 4))
    paint(b, dm2, "#8fe0d0")
    px(b, hcx, hcy, "#ffffff")
    # 铆钉
    for sgn in (-1, 1):
        rx = hcx + math.cos(math.radians(ha)) * 11 * sgn
        ry = hcy + math.sin(math.radians(ha)) * 11 * sgn
        ee(b, rx, ry, 1.6, 1.6, "#ecd08a")
    # 柄尾
    ee(b, hx0, hy0, 3.0, 3.0, "#c9a457")
    ee(b, hx0 - 1, hy0 - 1, 1.3, 1.3, "#fff3c0")
    # 火星
    for (sx, sy, c) in ((52, 9, "#f2a451"), (58, 18, "#ecd08a"), (47, 5, "#ffe3b0"), (57, 30, "#e1733d")):
        px(b, sx, sy, c)
    return finish(W, H, b, glows=((40, 22, 30, 30, "#f2a451", 60), (30, 44, 26, 26, "#9a7a3f", 42)),
                  sparks=((54, 8, 3, "#fff3c0", "#ffffff"), (9, 42, 2, "#ecd08a", "#ffffff")))


def tool_grind():
    W = H = 64
    b = new_cv(W, H)
    # 药碾轮（铁轮）在后
    wm = m_disc(W, H, 30, 31, 16.5)
    ramp_fill(b, wm, ["#1a242c", "#2c3d47", "#445d69", "#6f8c96", "#a9c2c6"],
              f_radial(W, H, 24, 24, 40, 40), 0.65)
    ring = wm & ~m_disc(W, H, 30, 31, 12.5)
    ramp_fill(b, ring, ["#2c3d47", "#445d69", "#6f8c96", "#a9c2c6"], f_radial(W, H, 24, 24, 36, 36), 0.6)
    for a in range(0, 360, 60):
        ar = math.radians(a)
        ss(b, [(30, 31), (30 + 15 * math.cos(ar), 31 + 15 * math.sin(ar))], 2, "#2c3d47")
        ss(b, [(30, 31), (30 + 14 * math.cos(ar), 31 + 14 * math.sin(ar))], 1, "#6f8c96")
    ee(b, 30, 31, 5.5, 5.5, "#9a7a3f")
    ee(b, 30, 31, 3.3, 3.3, "#ecd08a")
    ee(b, 29, 30, 1.2, 1.2, "#ffffff")
    # 轮轴木柄
    ss(b, [(30, 30), (47, 15)], 4, "#5a3d28")
    ss(b, [(29, 30), (46, 14)], 1, "#c9a457")
    ee(b, 48, 14, 4, 4, "#9a7a3f")
    ee(b, 47, 13, 1.6, 1.6, "#fff3c0")
    # 碾槽（前）
    trough = m_poly(W, H, [(4, 39), (8, 45), (16, 51), (26, 54), (38, 54), (48, 51), (56, 45), (60, 39),
                           (54, 41), (48, 44), (38, 46), (26, 46), (16, 44), (10, 41)])
    ramp_fill(b, trough, ["#1b1510", "#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457"],
              f_linear(W, H, 32, 38, 32, 54), 0.6)
    inner_stroke(b, trough, "#2a1d15", 1)
    # 槽沿高光
    ss(b, [(6, 40), (16, 46), (26, 48), (38, 48), (50, 46), (59, 40)], 1, "#ecd08a")
    ss(b, [(10, 43), (16, 47), (26, 49), (38, 49)], 1, "#8a6239")
    # 槽内药末
    for (sx, sy) in ((24, 48), (30, 49), (36, 49), (42, 47), (22, 47), (33, 47)):
        px(b, sx, sy, "#87c7a6")
    # 药草（右侧）
    ss(b, [(45, 44), (50, 32), (54, 24)], 1, "#4b9a7e")
    for (lx, ly, w_, ang_) in ((50, 33, 9, -40), (52, 29, 8, 20), (55, 24, 8, -30), (48, 37, 8, 30)):
        ar = math.radians(ang_)
        ex = lx + math.cos(ar) * w_; ey = ly + math.sin(ar) * w_
        lp = m_poly(W, H, [(lx, ly), (lx + math.cos(ar + 0.5) * w_ * 0.5, ly + math.sin(ar + 0.5) * w_ * 0.5), (ex, ey),
                           (lx + math.cos(ar - 0.5) * w_ * 0.5, ly + math.sin(ar - 0.5) * w_ * 0.5)])
        paint(b, lp, "#4b9a7e")
        ss(b, [(lx, ly), (ex, ey)], 1, "#87c7a6")
    # 左小药丸/山
    ee(b, 11, 36, 4, 3, "#87c7a6")
    ee(b, 12, 35, 1.5, 1.2, "#d4f5df")
    return finish(W, H, b, glows=((32, 34, 34, 34, "#4b9a7e", 54), (30, 30, 26, 26, "#8ccbe8", 36)),
                  sparks=((55, 20, 2, "#d4f5df", "#ffffff"), (8, 30, 2, "#ecd08a", "#ffffff")))


def tool_compass():
    W = H = 64
    b = new_cv(W, H)
    cx, cy = 32, 35
    # 顶部挂环
    ring = m_disc(W, H, 32, 8, 6) & ~m_disc(W, H, 32, 8, 3.5)
    ramp_fill(b, ring, ["#6b4b2e", "#c9a457", "#ecd08a"], f_linear(W, H, 26, 6, 38, 12), 0.5)
    ss(b, [(32, 13), (32, 17)], 2, "#c9a457")
    # 罗盘外圈
    outer = m_disc(W, H, cx, cy, 25)
    ringm = outer & ~m_disc(W, H, cx, cy, 20.5)
    ramp_fill(b, ringm, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a", "#fff3c0"],
              f_radial(W, H, cx - 10, cy - 10, 48, 48), 0.55)
    inner_stroke(b, outer, "#2a1d15", 1)
    # 刻度
    for a in range(0, 360, 30):
        ar = math.radians(a)
        r0, r1 = (21, 24) if a % 90 == 0 else (22, 24)
        ss(b, [(cx + r0 * math.cos(ar), cy + r0 * math.sin(ar)), (cx + r1 * math.cos(ar), cy + r1 * math.sin(ar))], 1,
           "#2a1d15" if a % 90 else "#bf3a30")
    # 盘面
    dial = m_disc(W, H, cx, cy, 20.5)
    ramp_fill(b, dial, ["#0a1b24", "#102b34", "#173f48", "#215763", "#2f7480"],
              f_radial(W, H, cx - 6, cy - 7, 42, 42), 0.6)
    # 八卦方位星
    for a in range(0, 360, 45):
        ar = math.radians(a)
        if a % 90 == 0:
            pp(b, [(cx + 17 * math.cos(ar), cy + 17 * math.sin(ar)),
                   (cx + 13 * math.cos(ar + 0.28), cy + 13 * math.sin(ar + 0.28)),
                   (cx + 12 * math.cos(ar), cy + 12 * math.sin(ar)),
                   (cx + 13 * math.cos(ar - 0.28), cy + 13 * math.sin(ar - 0.28))], "#8fe0d0")
        else:
            pp(b, [(cx + 11 * math.cos(ar), cy + 11 * math.sin(ar)),
                   (cx + 8 * math.cos(ar + 0.4), cy + 8 * math.sin(ar + 0.4)),
                   (cx + 7 * math.cos(ar), cy + 7 * math.sin(ar)),
                   (cx + 8 * math.cos(ar - 0.4), cy + 8 * math.sin(ar - 0.4))], "#4b9a9e")
    ee(b, cx, cy, 10, 10, "#0a1b24")
    # 指北针：指向右上（寻宝）
    ss(b, [(cx, cy), (cx + 11, cy - 13)], 2, "#bf3a30")
    pp(b, [(cx, cy), (cx + 14, cy - 16), (cx + 11, cy - 13), (cx + 2, cy - 4)], "#ecd08a")
    pp(b, [(cx, cy), (cx + 14, cy - 16), (cx + 3, cy - 6)], "#fff3c0")
    pp(b, [(cx, cy), (cx - 8, cy + 10), (cx - 2, cy + 3)], "#8ccbe8")
    ss(b, [(cx, cy), (cx - 9, cy + 11)], 1, "#4b9a9e")
    # 中心轴
    ee(b, cx, cy, 3.5, 3.5, "#c9a457")
    ee(b, cx, cy, 1.8, 1.8, "#fff3c0")
    # 底部流苏
    ee(b, 32, 61, 3, 2, "#c9a457")
    for dx_ in (-2, 0, 2):
        ss(b, [(32, 61), (32 + dx_, 64)], 2, "#bf3a30")
    return finish(W, H, b, glows=((32, 35, 34, 34, "#8ccbe8", 58), (32, 35, 24, 24, "#c9a457", 36)),
                  sparks=((51, 15, 3, "#e8fbff", "#ffffff"), (13, 24, 2, "#8fe0d0", "#ffffff"), (52, 47, 2, "#ecd08a", "#ffffff")))


def tool_ledger():
    W = H = 64
    b = new_cv(W, H)
    # 外框
    frame = m_rect(W, H, 6, 13, 58, 52)
    ramp_fill(b, frame, ["#2a1d15", "#3a291c", "#5a3d28", "#6b4b2e", "#8a6239"],
              f_linear(W, H, 6, 13, 58, 52), 0.5)
    inner = m_rect(W, H, 10, 17, 54, 48)
    paint(b, inner, "#160f0b")
    # 高光边
    ss(b, [(6, 13), (58, 13)], 1, "#c9a457")
    ss(b, [(6, 13), (6, 52)], 1, "#9a7a3f")
    ss(b, [(58, 13), (58, 52)], 1, "#9a7a3f")
    ss(b, [(6, 52), (58, 52)], 1, "#2a1d15")
    # 横梁
    bm = m_rect(W, H, 9, 30, 55, 33)
    ramp_fill(b, bm, ["#6b4b2e", "#9a7a3f", "#c9a457"], f_linear(W, H, 9, 30, 9, 33), 0.5)
    # 档杆 + 算珠
    rods = [15, 24, 33, 42, 51]
    for i, rx in enumerate(rods):
        ss(b, [(rx, 18), (rx, 47)], 1, "#6b4b2e")
        # 上珠 2
        for j, by in enumerate((20, 25)):
            col_ = "#ecd08a" if j == 0 else "#c9a457"
            ee(b, rx, by, 3.4, 2.2, col_)
            ee(b, rx - 1, by - 0.6, 1.4, 0.8, "#fff3c0")
        # 下珠 3
        for j, by in enumerate((36, 40, 44)):
            col_ = "#bf3a30" if (i + j) % 2 == 0 else "#8f2a27"
            ee(b, rx, by, 3.4, 2.2, col_)
            ee(b, rx - 1, by - 0.6, 1.4, 0.8, "#e3543f")
        # 中间一颗金珠
        if i == 2:
            ee(b, rx, 40, 3.4, 2.2, "#ecd08a")
            ee(b, rx - 1, 39.4, 1.4, 0.8, "#fff3c0")
    # 右下角小铜钱
    ee(b, 54, 56, 6, 6, "#ecd08a")
    ee(b, 54, 56, 4.5, 4.5, "#c9a457")
    rr(b, 52, 54, 56, 58, "#3a291c")
    # 顶部挂穗
    ss(b, [(20, 10), (20, 13)], 2, "#bf3a30")
    ee(b, 20, 9, 1.6, 1.6, "#c9a457")
    return finish(W, H, b, glows=((32, 32, 34, 34, "#c9a457", 56),),
                  sparks=((57, 10, 2, "#fff3c0", "#ffffff"), (8, 23, 2, "#ecd08a", "#ffffff")))


TOOL_FUNCS = [tool_hammer, tool_grind, tool_compass, tool_ledger]
TOOL_IDS = ["tool_hammer", "tool_grind", "tool_compass", "tool_ledger"]


def build_tools():
    TOOL_DIR.mkdir(parents=True, exist_ok=True)
    for tid, fn in zip(TOOL_IDS, TOOL_FUNCS):
        save_rgba(fn(), TOOL_DIR / (tid + ".png"))
        print("[tool]", tid)


# ============================================================================
# 装扮 8（64x64）：称号 3 / 头像框 3 / 披风 2
# ============================================================================
def cos_title_jianghu():
    W = H = 64
    b = new_cv(W, H)
    badge = m_disc(W, H, 32, 32, 27)
    ramp_fill(b, badge, ["#0f272d", "#16383e", "#1e4b4e", "#2b6657", "#3d7f68"],
              f_radial(W, H, 24, 22, 44, 44), 0.6)
    ring = m_disc(W, H, 32, 32, 29) & ~m_disc(W, H, 32, 32, 24.5)
    ramp_fill(b, ring, ["#5c6663", "#8b958d", "#b8c2b6", "#d9d2bd", "#efe6ce"],
              f_radial(W, H, 20, 18, 52, 52), 0.55)
    inner_stroke(b, m_disc(W, H, 32, 32, 29), "#1c2526", 1)
    inner_stroke(b, m_disc(W, H, 32, 32, 24), "#1c2526", 1)
    # 小剑（帽下斜置）
    ss(b, [(19, 49), (43, 37)], 3, "#4b9a9e")
    ss(b, [(20, 48), (42, 37)], 1, "#e2fff6")
    ss(b, [(18, 46), (25, 51)], 3, "#c9a457")
    ss(b, [(19, 50), (14, 54)], 3, "#5a3d28")
    ee(b, 13, 55, 2.5, 2.5, "#c9a457")
    # 斗笠
    hat = m_poly(W, H, [(32, 12), (12, 32), (16, 35), (22, 36), (42, 36), (48, 35), (52, 32)])
    ramp_fill(b, hat, ["#4a3220", "#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a"],
              f_linear(W, H, 32, 12, 32, 36), 0.55)
    # 帽檐
    ss(b, [(12, 32), (16, 35), (22, 36), (42, 36), (48, 35), (52, 32)], 2, "#fff3c0")
    ss(b, [(20, 34), (24, 36), (40, 36), (44, 34)], 1, "#4a3220")
    # 斗笠编织线
    for k in range(-3, 4):
        ss(b, [(32, 13), (32 + k * 5.2, 35)], 1, "#4a3220")
    ss(b, [(28, 24), (36, 24)], 1, "#4a3220")
    # 红穗
    ss(b, [(32, 12), (37, 15), (41, 19)], 2, "#bf3a30")
    ss(b, [(41, 19), (43, 25)], 2, "#e3543f")
    ee(b, 43, 27, 2.4, 3.0, "#bf3a30")
    # 金边铆钉
    for a in range(0, 360, 30):
        ar = math.radians(a)
        px(b, 32 + 27 * math.cos(ar), 32 + 27 * math.sin(ar), "#fff3c0")
    return finish(W, H, b, glows=((32, 32, 28, 28, "#87c7a6", 34),),
                  sparks=((53, 12, 2, "#efe6ce", "#ffffff"), (10, 24, 2, "#87c7a6", "#ffffff")))


def cos_title_guhong():
    W = H = 64
    b = new_cv(W, H)
    badge = m_disc(W, H, 32, 32, 27)
    ramp_fill(b, badge, ["#210c12", "#3a131b", "#5c1f26", "#7a2529", "#9a3035"],
              f_radial(W, H, 24, 22, 44, 44), 0.6)
    ring = m_disc(W, H, 32, 32, 29) & ~m_disc(W, H, 32, 32, 24.5)
    ramp_fill(b, ring, ["#6b3b26", "#9a5f33", "#c9a457", "#ecd08a", "#fff3c0"],
              f_radial(W, H, 20, 18, 52, 52), 0.55)
    inner_stroke(b, m_disc(W, H, 32, 32, 29), "#1a0b0c", 1)
    inner_stroke(b, m_disc(W, H, 32, 32, 24), "#1a0b0c", 1)
    # 赤月
    moon = m_disc(W, H, 33, 33, 19) & ~m_disc(W, H, 41, 27, 18)
    ramp_fill(b, moon, ["#5c1f26", "#8f2a27", "#bf3a30", "#e3543f"], f_radial(W, H, 25, 28, 40, 40), 0.5)
    # 孤鸿（展翅）
    bird = m_poly(W, H, [(31, 35), (27, 30), (18, 26), (7, 21), (12, 29), (19, 33), (27, 37)])
    bird |= m_poly(W, H, [(33, 35), (37, 30), (46, 26), (57, 21), (52, 29), (45, 33), (37, 37)])
    bird |= m_ell(W, H, 32, 38, 5, 6)
    bird |= m_poly(W, H, [(34, 33), (39, 27), (42, 25), (42, 29), (37, 36)])
    bird |= m_ell(W, H, 43, 24, 3, 2.5)
    bird |= m_poly(W, H, [(45, 23), (51, 22), (46, 26)])
    bird |= m_poly(W, H, [(30, 43), (25, 51), (30, 47), (32, 50), (34, 47), (38, 50), (35, 43)])
    ramp_fill(b, bird, ["#a9a58f", "#d9d2bd", "#efe6ce", "#fffdf0"], f_linear(W, H, 32, 22, 32, 50), 0.5)
    # 翅羽线
    for (xa, ya, xb, yb) in ((26, 31, 10, 23), (27, 33, 14, 28), (38, 31, 54, 23), (37, 33, 50, 28)):
        ss(b, [(xa, ya), (xb, yb)], 1, "#8c8770")
    px(b, 43, 24, "#1a0b0c")
    # 小星
    for (sx, sy) in ((16, 44), (50, 42), (46, 50), (14, 34)):
        px(b, sx, sy, "#ecd08a")
    sparkle(b, 50, 49, 1, "#ecd08a", "#ffffff")
    for a in range(0, 360, 30):
        ar = math.radians(a)
        px(b, 32 + 27 * math.cos(ar), 32 + 27 * math.sin(ar), "#fff3c0")
    return finish(W, H, b, glows=((32, 33, 28, 28, "#bf3a30", 38),),
                  sparks=((9, 18, 2, "#efe6ce", "#ffffff"), (56, 14, 2, "#ecd08a", "#ffffff")))


def cos_title_zhaixing():
    W = H = 64
    b = new_cv(W, H)
    badge = m_disc(W, H, 32, 32, 27)
    ramp_fill(b, badge, ["#17122c", "#241a44", "#33265e", "#46367d", "#5c4899"],
              f_radial(W, H, 24, 22, 44, 44), 0.6)
    ring = m_disc(W, H, 32, 32, 29) & ~m_disc(W, H, 32, 32, 24.5)
    ramp_fill(b, ring, ["#44315f", "#6f4c91", "#a681c2", "#d9a8ef", "#f4e2ff"],
              f_radial(W, H, 20, 18, 52, 52), 0.55)
    inner_stroke(b, m_disc(W, H, 32, 32, 29), "#120e20", 1)
    inner_stroke(b, m_disc(W, H, 32, 32, 24), "#120e20", 1)
    # 星河弧
    ss(b, arc_pts(32, 32, 18, 18, 160, 330, 20), 1, "#a681c2")
    ss(b, arc_pts(32, 32, 19, 19, 170, 300, 20), 1, "#6f4c91")
    # 大星
    st = m_poly(W, H, star_pts(32, 29, 14, 6, 5))
    ramp_fill(b, st, ["#6f4c91", "#a681c2", "#d9a8ef", "#f4e2ff", "#ffffff"],
              f_radial(W, H, 29, 25, 26, 26), 0.55)
    inner_stroke(b, st, "#2a1c44", 1)
    ee(b, 32, 29, 2.4, 2.4, "#fffdf0")
    # 摘星的手？用一道流光滑弧代替
    ss(b, [(12, 46), (18, 48), (24, 45), (27, 40)], 2, "#d9a8ef")
    ss(b, [(12, 46), (17, 47)], 1, "#f4e2ff")
    ee(b, 12, 46, 2.2, 2.2, "#ecd08a")
    # 小星
    for (sx, sy, r) in ((18, 20, 2), (47, 17, 2), (48, 43, 2), (20, 50, 2), (43, 50, 1)):
        sparkle(b, sx, sy, r, "#d9a8ef", "#ffffff")
    for a in range(0, 360, 30):
        ar = math.radians(a)
        px(b, 32 + 27 * math.cos(ar), 32 + 27 * math.sin(ar), "#f4e2ff")
    return finish(W, H, b, glows=((32, 32, 28, 28, "#a681c2", 42),),
                  sparks=((52, 12, 2, "#f4e2ff", "#ffffff"), (10, 30, 2, "#a681c2", "#ffffff")))


def cos_frame_zhuying():
    W = H = 64
    b = new_cv(W, H)
    ring = m_disc(W, H, 32, 32, 27) & ~m_disc(W, H, 32, 32, 19)
    ramp_fill(b, ring, ["#12302c", "#1c4a3c", "#2b6657", "#4b9a7e", "#87c7a6"],
              f_radial(W, H, 20, 16, 50, 50), 0.6)
    # 竹节
    for a in range(0, 360, 36):
        ar = math.radians(a + 8)
        x1 = 32 + 19 * math.cos(ar); y1 = 32 + 19 * math.sin(ar)
        x2 = 32 + 27 * math.cos(ar); y2 = 32 + 27 * math.sin(ar)
        ss(b, [(x1, y1), (x2, y2)], 2, "#0c211c")
        ss(b, [(x1 + 1, y1), (x2 + 1, y2)], 1, "#87c7a6")
    inner_stroke(b, m_disc(W, H, 32, 32, 27), "#0c211c", 1)
    inner_stroke(b, m_disc(W, H, 32, 32, 19), "#0c211c", 1)

    def leaf(bx, by, ang, ln, hw, c1="#2b6657", c2="#87c7a6"):
        ar = math.radians(ang)
        tx = bx + math.cos(ar) * ln; ty = by + math.sin(ar) * ln
        px_ = -math.sin(ar) * hw; py_ = math.cos(ar) * hw
        mx = bx + math.cos(ar) * ln * 0.45; my = by + math.sin(ar) * ln * 0.45
        m = m_poly(W, H, [(bx, by), (mx + px_, my + py_), (tx, ty), (mx - px_, my - py_)])
        paint(b, m, c1)
        ss(b, [(bx, by), (tx, ty)], 1, c2)

    for ang, ln in ((150, 11), (140, 8), (30, 11), (20, 8), (210, 9), (330, 9), (250, 10), (70, 10), (90, 8), (270, 8)):
        ar = math.radians(ang)
        bx = 32 + 23 * math.cos(ar); by = 32 + 23 * math.sin(ar)
        leaf(bx, by, ang, ln, 3.4)
    # 竹叶上露珠
    ee(b, 12, 47, 2.2, 2.2, "#d4f5df")
    px(b, 11, 46, "#ffffff")
    ee(b, 54, 17, 2.2, 2.2, "#d4f5df")
    px(b, 53, 16, "#ffffff")
    return finish(W, H, b, glows=(), sparks=((32, 5, 2, "#d4f5df", "#ffffff"), (59, 36, 2, "#87c7a6", "#ffffff")))


def cos_frame_denglong():
    W = H = 64
    b = new_cv(W, H)
    ring = m_disc(W, H, 32, 32, 25) & ~m_disc(W, H, 32, 32, 18.5)
    ramp_fill(b, ring, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a", "#fff3c0"],
              f_radial(W, H, 20, 16, 48, 48), 0.55)
    inner_stroke(b, m_disc(W, H, 32, 32, 25), "#241a12", 1)
    inner_stroke(b, m_disc(W, H, 32, 32, 18.5), "#241a12", 1)
    # 四角金珠
    for a in (45, 135, 225, 315):
        ar = math.radians(a)
        ee(b, 32 + 22 * math.cos(ar), 32 + 22 * math.sin(ar), 3.2, 3.2, "#ecd08a")
        ee(b, 32 + 22 * math.cos(ar), 32 + 22 * math.sin(ar), 1.5, 1.5, "#bf3a30")
    # 四盏小红灯笼
    for a, (lx, ly) in ((270, (32, 6)), (0, (58, 32)), (90, (32, 58)), (180, (6, 32))):
        # 光晕（小，不侵入中心）
        glow(b, lx, ly, 9, 9, "#f2a451", peak=80, power=2.0, levels=4)
    for lx, ly in ((32, 7), (58, 32), (32, 58), (6, 32)):
        ee(b, lx, ly, 4.8, 5.6, "#bf3a30")
        ee(b, lx - 1, ly - 1, 2.8, 3.4, "#e3543f")
        rr(b, lx - 3, ly - 7, lx + 4, ly - 5, "#c9a457")
        rr(b, lx - 3, ly + 5, lx + 4, ly + 7, "#c9a457")
        px(b, lx, ly + 8, "#ecd08a")
        px(b, lx, ly + 9, "#bf3a30")
    # 灯笼间的小金点
    for a in range(0, 360, 30):
        ar = math.radians(a + 15)
        px(b, 32 + 22 * math.cos(ar), 32 + 22 * math.sin(ar), "#fff3c0")
    return finish(W, H, b, glows=(), sparks=((24, 17, 2, "#fff3c0", "#ffffff"), (46, 44, 2, "#ecd08a", "#ffffff")))


def cos_frame_xueyue():
    W = H = 64
    b = new_cv(W, H)
    ring = m_disc(W, H, 32, 32, 25) & ~m_disc(W, H, 32, 32, 18.5)
    ramp_fill(b, ring, ["#2c1014", "#48161b", "#6b2024", "#8f2a27", "#bf3a30", "#e3543f"],
              f_radial(W, H, 20, 16, 48, 48), 0.55)
    inner_stroke(b, m_disc(W, H, 32, 32, 25), "#150a0c", 1)
    inner_stroke(b, m_disc(W, H, 32, 32, 18.5), "#150a0c", 1)
    # 血色尖刺
    for a in range(0, 360, 45):
        ar = math.radians(a)
        bx = 32 + 24 * math.cos(ar); by = 32 + 24 * math.sin(ar)
        tx = 32 + 31 * math.cos(ar); ty = 32 + 31 * math.sin(ar)
        ax = 32 + 24 * math.cos(ar + 0.16); ay = 32 + 24 * math.sin(ar + 0.16)
        bx2 = 32 + 24 * math.cos(ar - 0.16); by2 = 32 + 24 * math.sin(ar - 0.16)
        pp(b, [(ax, ay), (tx, ty), (bx2, by2)], "#8f2a27")
        ss(b, [(ax, ay), (tx, ty)], 1, "#e3543f")
    # 顶部血月
    moon = m_disc(W, H, 32, 9, 10)
    ramp_fill(b, moon, ["#5c1f26", "#8f2a27", "#bf3a30", "#e3543f", "#ff9a80"],
              f_radial(W, H, 28, 5, 22, 22), 0.55)
    bite = m_disc(W, H, 37, 5, 8.5)
    paint(b, bite, "#150a0c")
    # 月蚀暗缘
    c = m_stroke(W, H, arc_pts(32, 9, 10, 10, 100, 330, 18), 1)
    paint(b, c, "#ff9a80")
    # 小星 / 血珠
    for (sx, sy) in ((48, 42), (15, 44), (43, 52), (22, 19), (51, 24)):
        sparkle(b, sx, sy, 1, "#e3543f", "#fff3c0")
    # 环上暗云纹
    ss(b, arc_pts(32, 32, 21.5, 21.5, 30, 110, 14), 1, "#ff9a80")
    ss(b, arc_pts(32, 32, 21.5, 21.5, 210, 290, 14), 1, "#ff9a80")
    return finish(W, H, b, glows=(), sparks=((52, 10, 2, "#ff9a80", "#ffffff"), (10, 18, 2, "#e3543f", "#ffffff")))


def _cloak_outline_qingshan():
    return [(20, 13), (26, 9), (32, 15), (38, 9), (44, 13), (45, 26), (46, 40), (50, 57), (38, 60),
            (32, 54), (26, 60), (14, 57), (18, 40), (19, 26)]


def cos_cloak_qingshan():
    W = H = 64
    b = new_cv(W, H)
    # 双袖
    for pts in ([(20, 14), (13, 18), (5, 33), (6, 40), (14, 43), (20, 36), (20, 26)],
                [(44, 14), (51, 18), (59, 33), (58, 40), (50, 43), (44, 36), (44, 26)]):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, ["#143a35", "#1c5a4e", "#2b7a64", "#4b9a7e", "#87c7a6"],
                  f_linear(W, H, 32, 14, 32, 44), 0.55)
        inner_stroke(b, mm, "#0c2824", 1)
    # 衣身
    body = m_poly(W, H, _cloak_outline_qingshan())
    ramp_fill(b, body, ["#0f2e2b", "#17463f", "#23665a", "#3a8873", "#63b596"],
              f_radial(W, H, 26, 22, 36, 50), 0.6)
    inner_stroke(b, body, "#0c2824", 1)
    # 交领：白领 + 青领
    ss(b, [(26, 10), (32, 22), (38, 10)], 3, "#e8e1c8")
    ss(b, [(28, 12), (32, 20), (36, 12)], 1, "#8fbfa0")
    ss(b, [(32, 22), (31, 36)], 1, "#0c2824")
    ss(b, [(32, 22), (34, 36)], 1, "#e8e1c8")
    # 衣褶
    for pts in ([(22, 22), (24, 34), (22, 46)], [(42, 22), (40, 34), (42, 46)], [(30, 42), (28, 56)], [(35, 42), (37, 56)]):
        ss(b, pts, 1, "#0f2e2b")
    # 腰带
    bm = m_rect(W, H, 19, 39, 46, 44)
    ramp_fill(b, bm, ["#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 19, 39, 19, 44), 0.5)
    ss(b, [(32, 39), (32, 44)], 1, "#3a291c")
    ee(b, 32, 41.5, 3, 2.6, "#87c7a6")
    px(b, 31, 41, "#ffffff")
    # 下摆云纹
    ss(b, [(23, 52), (27, 49), (31, 52), (35, 49), (39, 52), (43, 49)], 1, "#c9a457")
    ss(b, [(25, 56), (29, 53), (33, 56), (37, 53), (41, 56)], 1, "#87c7a6")
    # 肩上小叶
    pp(b, [(18, 16), (11, 12), (13, 19), (18, 21)], "#4b9a7e")
    ss(b, [(18, 16), (12, 13)], 1, "#d4f5df")
    # 风纹
    ss(b, [(4, 48), (10, 46), (15, 48)], 1, "#87c7a6")
    ss(b, [(50, 49), (55, 47), (60, 49)], 1, "#4b9a7e")
    return finish(W, H, b, glows=((32, 32, 34, 34, "#4b9a7e", 46),),
                  sparks=((12, 24, 2, "#d4f5df", "#ffffff"), (52, 22, 2, "#87c7a6", "#ffffff")))


def cos_cloak_chixia():
    W = H = 64
    b = new_cv(W, H)
    # 大披风（展开）
    cloak = m_poly(W, H, [(20, 13), (26, 9), (32, 15), (38, 9), (44, 13), (52, 20), (59, 36), (62, 48),
                          (53, 46), (54, 58), (46, 53), (42, 61), (32, 55), (22, 61), (18, 53), (12, 58),
                          (10, 46), (2, 48), (6, 34), (12, 20)])
    ramp_fill(b, cloak, ["#3a1317", "#5c1f26", "#8f2a27", "#bf3a30", "#e1733d", "#f2a451"],
              f_radial(W, H, 30, 24, 48, 55), 0.62)
    inner_stroke(b, cloak, "#24100f", 1)
    # 金边
    ss(b, [(6, 34), (2, 48), (10, 46)], 1, "#ecd08a")
    ss(b, [(58, 34), (62, 48), (54, 46)], 1, "#ecd08a")
    ss(b, [(22, 61), (32, 55), (42, 61)], 1, "#ecd08a")
    # 肩部高光
    for pts in ([(13, 21), (20, 14), (25, 18), (20, 28)], [(51, 21), (44, 14), (39, 18), (44, 28)]):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, ["#8f2a27", "#bf3a30", "#e1733d", "#f2a451"], f_linear(W, H, 12, 20, 32, 20), 0.5)
    # 高领 + 金扣
    collar = m_poly(W, H, [(26, 9), (32, 16), (38, 9), (41, 14), (32, 24), (23, 14)])
    ramp_fill(b, collar, ["#6b2024", "#bf3a30", "#e1733d", "#f2a451"], f_linear(W, H, 32, 9, 32, 24), 0.55)
    inner_stroke(b, collar, "#ecd08a", 1)
    ee(b, 32, 18, 3.4, 4.0, "#ecd08a")
    ee(b, 32, 18, 1.8, 2.2, "#87c7a6")
    # 披风褶 / 火焰纹
    for pts in ([(26, 34), (24, 46), (22, 56)], [(38, 34), (40, 46), (42, 56)], [(32, 40), (32, 55)]):
        ss(b, pts, 1, "#5c1f26")
    for pts in ([(16, 50), (19, 44), (22, 50), (24, 42), (27, 50)], [(36, 50), (39, 44), (42, 50), (44, 42), (47, 50)]):
        ss(b, pts, 1, "#f2a451")
    ss(b, [(30, 50), (32, 43), (34, 50)], 1, "#f2a451")
    # 流火飞屑
    for (sx, sy) in ((9, 28), (55, 27), (5, 38), (59, 39), (32, 4)):
        px(b, sx, sy, "#f2a451")
    return finish(W, H, b, glows=((32, 30, 36, 36, "#e1733d", 50),),
                  sparks=((32, 5, 3, "#ffe3b0", "#ffffff"), (8, 24, 2, "#f2a451", "#ffffff"), (56, 24, 2, "#e1733d", "#ffffff")))


COSMETIC_FUNCS = [cos_title_jianghu, cos_title_guhong, cos_title_zhaixing, cos_frame_zhuying, cos_frame_denglong,
                  cos_frame_xueyue, cos_cloak_qingshan, cos_cloak_chixia]
COSMETIC_IDS = ["cos_title_jianghu", "cos_title_guhong", "cos_title_zhaixing", "cos_frame_zhuying", "cos_frame_denglong",
                "cos_frame_xueyue", "cos_cloak_qingshan", "cos_cloak_chixia"]


def build_cosmetics():
    COS_DIR.mkdir(parents=True, exist_ok=True)
    for cid, fn in zip(COSMETIC_IDS, COSMETIC_FUNCS):
        save_rgba(fn(), COS_DIR / (cid + ".png"))
        print("[cosmetic]", cid)


# ============================================================================
# 装饰 4（64x64）：青铜灯 / 寒江独钓图 / 博山香炉 / 壁上君子剑
# ============================================================================
def decor_lantern():
    W = H = 64
    b = new_cv(W, H)
    # 顶珠
    ee(b, 32, 7, 3, 3, "#9a7a3f")
    ee(b, 31, 6, 1.4, 1.4, "#fff3c0")
    # 灯顶
    roof = m_poly(W, H, [(13, 21), (20, 15), (28, 11), (32, 8), (36, 11), (44, 15), (51, 21), (47, 23), (17, 23)])
    ramp_fill(b, roof, ["#2a1d15", "#5a3d28", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 32, 8, 32, 23), 0.5)
    inner_stroke(b, roof, "#1a1210", 1)
    # 灯身
    body = m_rect(W, H, 18, 23, 46, 40)
    ramp_fill(b, body, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457"], f_linear(W, H, 18, 23, 46, 40), 0.5)
    inner_stroke(b, body, "#1a1210", 1)
    # 窗
    win = m_rect(W, H, 21, 26, 43, 37)
    ramp_fill(b, win, ["#e1733d", "#f2a451", "#ecd08a", "#fff8e6"], f_radial(W, H, 32, 31, 24, 16), 0.5)
    for xx in (26, 32, 38):
        ss(b, [(xx, 26), (xx, 37)], 1, "#5a3d28")
    ss(b, [(21, 31), (43, 31)], 1, "#5a3d28")
    inner_stroke(b, win, "#3a291c", 1)
    # 灯柱与底座
    stem = m_rect(W, H, 29, 40, 35, 54)
    ramp_fill(b, stem, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457"], f_linear(W, H, 29, 40, 35, 54), 0.5)
    inner_stroke(b, stem, "#1a1210", 1)
    base = m_poly(W, H, [(21, 59), (25, 53), (39, 53), (43, 59), (40, 62), (24, 62)])
    ramp_fill(b, base, ["#3a291c", "#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 32, 53, 32, 62), 0.5)
    inner_stroke(b, base, "#1a1210", 1)
    # 侧流苏
    for sgn in (-1, 1):
        ss(b, [(32 + sgn * 15, 23), (32 + sgn * 19, 28), (32 + sgn * 18, 36)], 1, "#bf3a30")
        ee(b, 32 + sgn * 18, 37, 1.8, 2.4, "#bf3a30")
    # 灯侧铜耳
    for sgn in (-1, 1):
        ee(b, 32 + sgn * 15, 27, 2, 3, "#c9a457")
    return finish(W, H, b, glows=((32, 31, 34, 34, "#f2a451", 70), (32, 31, 20, 20, "#fff3c0", 45)),
                  sparks=((27, 24, 1, "#fff8e6", "#ffffff"), (40, 28, 1, "#fff8e6", "#ffffff")))


def decor_scroll():
    W = H = 64
    b = new_cv(W, H)
    # 挂绳
    ss(b, [(26, 2), (32, 9), (38, 2)], 1, "#c9a457")
    ee(b, 32, 2, 2, 2, "#9a7a3f")
    # 天杆
    rod1 = m_rect(W, H, 13, 8, 51, 13)
    ramp_fill(b, rod1, ["#2a1d15", "#3a291c", "#6b4b2e", "#9a7a3f"], f_linear(W, H, 32, 8, 32, 13), 0.5)
    inner_stroke(b, rod1, "#1a1210", 1)
    for xx in (11, 50):
        ee(b, xx + 1.5, 10.5, 3.2, 3.2, "#c9a457")
        ee(b, xx + 0.8, 9.8, 1.4, 1.4, "#fff3c0")
    # 画心
    paper = m_rect(W, H, 17, 13, 47, 52)
    ramp_fill(b, paper, ["#7a6b52", "#a99d80", "#c9bda0", "#d9d2bd", "#efe6ce"], f_linear(W, H, 32, 13, 32, 52), 0.45)
    inner_stroke(b, paper, "#3a291c", 1)
    # 绫边
    for xx in (17, 45):
        ss(b, [(xx + 0.5, 14), (xx + 0.5, 51)], 1, "#c9a457")
    # 远山
    mt = m_poly(W, H, [(20, 30), (26, 22), (31, 28), (36, 19), (43, 29), (44, 34), (20, 34)])
    paint(b, mt, "#436967")
    mt2 = m_poly(W, H, [(20, 34), (28, 28), (33, 32), (39, 27), (44, 33), (44, 37), (20, 37)])
    paint(b, mt2, "#29474a")
    # 水纹
    for yy in (35, 39, 43, 47):
        ss(b, [(20, yy), (24, yy - 1), (28, yy), (32, yy - 1), (36, yy), (40, yy - 1), (44, yy)], 1, "#6d8c8a")
    ss(b, [(22, 41), (26, 40), (30, 41)], 1, "#b8c2b6")
    # 独钓：小舟 + 蓑笠翁
    hull = m_poly(W, H, [(24, 43), (28, 41), (37, 41), (41, 43), (38, 44), (27, 44)])
    paint(b, hull, "#2a1d15")
    ss(b, [(25, 42), (40, 42)], 1, "#9a7a3f")
    # 人
    ee(b, 33, 37, 2.2, 2.6, "#3a291c")
    hat = m_poly(W, H, [(29, 36), (33, 33), (37, 36)])
    paint(b, hat, "#4a3220")
    ss(b, [(28, 36), (38, 36)], 1, "#c9a457")
    # 钓竿与线
    ss(b, [(35, 38), (42, 28), (45, 33)], 1, "#3a291c")
    ss(b, [(45, 33), (45, 41)], 1, "#b8c2b6")
    px(b, 45, 42, "#e3543f")
    # 芦苇
    for xx in (21, 23, 25):
        ss(b, [(xx, 47), (xx - 1, 40)], 1, "#29474a")
    # 朱印
    seal = m_rect(W, H, 40, 45, 45, 50)
    paint(b, seal, "#bf3a30")
    px(b, 42, 47, "#efe6ce")
    px(b, 43, 48, "#efe6ce")
    # 地杆
    rod2 = m_rect(W, H, 13, 52, 51, 57)
    ramp_fill(b, rod2, ["#2a1d15", "#3a291c", "#6b4b2e", "#9a7a3f"], f_linear(W, H, 32, 52, 32, 57), 0.5)
    inner_stroke(b, rod2, "#1a1210", 1)
    for xx in (11, 50):
        ee(b, xx + 1.5, 54.5, 3.2, 3.2, "#c9a457")
        ee(b, xx + 0.8, 53.8, 1.4, 1.4, "#fff3c0")
    # 垂穗
    ss(b, [(41, 57), (41, 61)], 2, "#bf3a30")
    ee(b, 41, 62, 2.2, 2.5, "#bf3a30")
    return finish(W, H, b, glows=((32, 32, 32, 32, "#d9d2bd", 26),),
                  sparks=((47, 18, 2, "#efe6ce", "#ffffff"),))


def decor_incense():
    W = H = 64
    b = new_cv(W, H)
    # 底座
    base = m_poly(W, H, [(20, 57), (24, 53), (40, 53), (44, 57), (41, 61), (23, 61)])
    ramp_fill(b, base, ["#2a1d15", "#5a3d28", "#9a7a3f", "#c9a457"], f_linear(W, H, 32, 53, 32, 61), 0.5)
    inner_stroke(b, base, "#1a1210", 1)
    ee(b, 32, 56, 7, 2.5, "#6b4b2e")
    # 炉腹
    bowl = m_ell(W, H, 32, 43, 18, 11) | m_rect(W, H, 16, 36, 48, 43)
    ramp_fill(b, bowl, ["#2a1d15", "#5a3d28", "#8a6a35", "#c9a457", "#ecd08a"],
              f_radial(W, H, 26, 36, 36, 28), 0.6)
    inner_stroke(b, bowl, "#1a1210", 1)
    # 炉口沿
    rim = m_ell(W, H, 32, 36, 19, 4.5) & ~m_ell(W, H, 32, 37, 17, 3.5)
    ramp_fill(b, rim, ["#6b4b2e", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 14, 34, 50, 40), 0.5)
    ee(b, 32, 36, 15, 2.5, "#1a1210")
    # 博山：三峰山形盖
    for pts, c in (
        ([(16, 36), (20, 27), (24, 22), (28, 27), (30, 33), (20, 36)], "#6b4b2e"),
        ([(30, 35), (34, 22), (38, 15), (42, 23), (46, 34), (38, 36)], "#9a7a3f"),
        ([(18, 32), (24, 18), (30, 21), (34, 28), (30, 33), (22, 34)], "#c9a457"),
        ([(34, 30), (40, 20), (44, 26), (47, 34), (36, 33)], "#8a6a35"),
    ):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, [c, "#ecd08a", "#fff3c0"], f_linear(W, H, 32, 15, 32, 36), 0.45)
        inner_stroke(b, mm, "#2a1d15", 1)
    # 山形孔洞
    for (sx, sy) in ((26, 27), (37, 26), (41, 30), (23, 30)):
        ee(b, sx, sy, 1.7, 1.7, "#1a1210")
    # 云纹
    ss(b, arc_pts(32, 44, 10, 4, 10, 170, 12), 1, "#ecd08a")
    ss(b, [(26, 48), (32, 50), (38, 48)], 1, "#6b4b2e")
    # 两侧耳
    for sgn in (-1, 1):
        ss(b, arc_pts(32 + sgn * 20, 40, 4, 5, -90 if sgn > 0 else 90, 90 if sgn > 0 else 270, 10), 2, "#c9a457")
    # 烟
    for pts in ([(32, 13), (30, 8), (34, 4), (31, 1)], [(39, 17), (41, 12), (38, 8)], [(25, 18), (23, 14), (26, 10)]):
        ss(b, pts, 1, "#b8c2b6")
        px(b, pts[-1][0], pts[-1][1], "#efe6ce")
    # 小香
    ss(b, [(31, 22), (31, 16)], 1, "#bf3a30")
    return finish(W, H, b, glows=((32, 35, 34, 34, "#e1733d", 44), (32, 30, 26, 24, "#ecd08a", 36)),
                  sparks=((15, 18, 2, "#fff3c0", "#ffffff"), (49, 16, 2, "#ecd08a", "#ffffff")))


def decor_sword():
    W = H = 64
    b = new_cv(W, H)
    # 壁板
    board = m_poly(W, H, [(6, 17), (58, 17), (58, 49), (54, 53), (10, 53), (6, 49)])
    ramp_fill(b, board, ["#1e1511", "#3a291c", "#5a3d28", "#6b4b2e"], f_linear(W, H, 32, 17, 32, 53), 0.5)
    inner_stroke(b, board, "#0f0c0a", 2)
    ss(b, [(8, 19), (56, 19)], 1, "#9a7a3f")
    ss(b, [(8, 19), (8, 47)], 1, "#9a7a3f")
    # 板上一道云纹
    ss(b, [(12, 45), (17, 42), (22, 45), (27, 42)], 1, "#6b4b2e")
    ss(b, [(42, 44), (47, 42), (52, 44)], 1, "#6b4b2e")
    # 剑：横置，尖向右
    blade = m_poly(W, H, [(25, 28), (50, 29), (55, 32), (50, 35), (25, 36)])
    ramp_fill(b, blade, ["#3d4b56", "#657984", "#9bb1bc", "#cfe4ec", "#f2fdff"],
              f_linear(W, H, 28, 28, 51, 36), 0.5)
    ss(b, [(27, 32), (49, 32)], 1, "#657984")
    ss(b, [(27, 30), (48, 30)], 1, "#f2fdff")
    inner_stroke(b, blade, "#141c22", 1)
    # 护手
    guard = m_rect(W, H, 21, 25, 26, 39)
    ramp_fill(b, guard, ["#5a3d28", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 21, 25, 26, 39), 0.5)
    inner_stroke(b, guard, "#1a1210", 1)
    ee(b, 23, 27, 2.5, 2.5, "#c9a457")
    ee(b, 23, 37, 2.5, 2.5, "#c9a457")
    # 剑柄
    grip = m_rect(W, H, 12, 30, 21, 34)
    ramp_fill(b, grip, ["#1a1220", "#2c1d35", "#44315f"], f_linear(W, H, 12, 30, 21, 34), 0.5)
    for xx in (14, 17, 20):
        ss(b, [(xx, 30), (xx, 34)], 1, "#c9a457")
    ee(b, 11, 32, 3, 3, "#c9a457")
    ee(b, 10.5, 31.5, 1.3, 1.3, "#fff3c0")
    # 挂钉
    for (px_, py_) in ((29, 25), (43, 25)):
        ee(b, px_, py_, 2.2, 2.2, "#c9a457")
        px(b, px_ - 1, py_ - 1, "#fff3c0")
    # 垂穗
    ss(b, [(12, 35), (13, 42), (11, 49)], 2, "#bf3a30")
    ee(b, 11, 50, 2.4, 3, "#bf3a30")
    px(b, 10, 49, "#ffe3b0")
    # 铜钩
    ss(b, [(32, 11), (32, 17)], 2, "#9a7a3f")
    ee(b, 32, 10, 3, 3, "#c9a457")
    ee(b, 32, 10, 1.3, 1.3, "#fff3c0")
    return finish(W, H, b, glows=((32, 32, 32, 32, "#c9a457", 28),),
                  sparks=((50, 22, 2, "#fff3c0", "#ffffff"), (16, 20, 2, "#ecd08a", "#ffffff")))


DECOR_FUNCS = [decor_lantern, decor_scroll, decor_incense, decor_sword]
DECOR_IDS = ["decor_lantern", "decor_scroll", "decor_incense", "decor_sword"]


def build_decor():
    DECOR_DIR.mkdir(parents=True, exist_ok=True)
    for did, fn in zip(DECOR_IDS, DECOR_FUNCS):
        save_rgba(fn(), DECOR_DIR / (did + ".png"))
        print("[decor]", did)


# ============================================================================
# 灵宝 5（96x96）：青木灵珠 / 赤焰精魄 / 玄冰玉魄 / 星陨残片 / 太虚剑意
# ============================================================================
def leaf_mask(W, H, bx, by, ang, L, hw):
    ar = math.radians(ang)
    tx = bx + math.cos(ar) * L
    ty = by + math.sin(ar) * L
    nx, ny = -math.sin(ar) * hw, math.cos(ar) * hw
    mx, my = bx + math.cos(ar) * L * 0.42, by + math.sin(ar) * L * 0.42
    return m_poly(W, H, [(bx, by), (mx + nx, my + ny), (tx, ty), (mx - nx, my - ny)])


def leaf_fill(b, bx, by, ang, L, hw, ramp=("#1c4a3c", "#2b6657", "#4b9a7e", "#87c7a6")):
    W, H = 96, 96
    lm = leaf_mask(W, H, bx, by, ang, L, hw)
    ar = math.radians(ang)
    fld = f_linear(W, H, bx, by, bx + math.cos(ar) * L, by + math.sin(ar) * L)
    ramp_fill(b, lm, list(ramp), fld, 0.45)
    ss(b, [(bx, by), (bx + math.cos(ar) * L * 0.9, by + math.sin(ar) * L * 0.9)], 1, ramp[-1])
    inner_stroke(b, lm, ramp[0], 1)


def treasure_qingmu():
    W = H = 96
    b = new_cv(W, H)
    # 外绕枝条
    for a0, a1, rr_ in ((190, 300, 30), (300, 80, 31), (80, 170, 29)):
        ss(b, arc_pts(48, 47, rr_, rr_, a0, a1, 24), 3, "#5a3d28")
        ss(b, arc_pts(48, 47, rr_ + 1, rr_ + 1, a0, a1, 24), 1, "#9a7a3f")
    # 底部根须
    for pts in ([(40, 72), (34, 82), (28, 88)], [(48, 74), (48, 86), (44, 92)], [(56, 72), (62, 82), (69, 88)]):
        ss(b, pts, 2, "#5a3d28")
        px(b, pts[-1][0], pts[-1][1], "#87c7a6")
    # 主珠
    orb = m_disc(W, H, 48, 46, 22)
    ramp_fill(b, orb, ["#103a2c", "#1c5140", "#2b6657", "#4b9a7e", "#87c7a6", "#d4f5df", "#f6fff8"],
              f_radial(W, H, 40, 36, 44, 44), 0.6)
    inner_stroke(b, orb, "#0c2a24", 1)
    # 珠内嫩芽
    ss(b, [(48, 60), (48, 43), (46, 36)], 2, "#1c4a3c")
    leafm = leaf_mask(W, H, 48, 42, -55, 16, 5)
    ramp_fill(b, leafm, ["#2b6657", "#4b9a7e", "#87c7a6", "#d4f5df"], f_linear(W, H, 48, 42, 57, 29), 0.45)
    leafm2 = leaf_mask(W, H, 47, 44, -130, 14, 4.5)
    ramp_fill(b, leafm2, ["#2b6657", "#4b9a7e", "#87c7a6"], f_linear(W, H, 47, 44, 39, 35), 0.45)
    inner_stroke(b, leafm, "#1c4a3c", 1)
    inner_stroke(b, leafm2, "#1c4a3c", 1)
    # 珠光
    ee(b, 39, 35, 5, 3.5, "#e9fff0")
    ee(b, 37, 33, 2.5, 1.5, "#ffffff")
    # 珠外灵叶
    leaf_fill(b, 29, 27, 215, 20, 6)
    leaf_fill(b, 66, 26, 320, 21, 6)
    leaf_fill(b, 72, 52, 20, 17, 5)
    leaf_fill(b, 24, 58, 150, 17, 5)
    leaf_fill(b, 52, 21, 265, 14, 4)
    # 灵纹弧
    ss(b, arc_pts(48, 47, 27, 27, 240, 320, 14), 1, "#d4f5df")
    ss(b, arc_pts(48, 47, 27, 27, 60, 140, 14), 1, "#87c7a6")
    return finish(W, H, b, glows=((48, 46, 50, 50, "#4b9a7e", 76), (48, 46, 30, 30, "#87c7a6", 48)),
                  sparks=((22, 20, 3, "#d4f5df", "#ffffff"), (75, 20, 3, "#87c7a6", "#ffffff"), (77, 66, 2, "#d4f5df", "#ffffff"),
                          (20, 70, 2, "#87c7a6", "#ffffff")))


def treasure_chiyan():
    W = H = 96
    b = new_cv(W, H)
    # 金环
    ring = m_disc(W, H, 48, 50, 35) & ~m_disc(W, H, 48, 50, 30)
    ramp_fill(b, ring, ["#5a3d1c", "#9a7a3f", "#c9a457", "#ecd08a", "#fff3c0"],
              f_radial(W, H, 30, 24, 58, 58), 0.55)
    inner_stroke(b, m_disc(W, H, 48, 50, 35), "#2a1d15", 1)
    # 外焰
    outer = m_poly(W, H, [(48, 8), (56, 20), (52, 26), (62, 22), (60, 36), (69, 40), (64, 52), (72, 64),
                          (62, 68), (62, 80), (52, 74), (48, 88), (44, 74), (34, 80), (34, 68), (24, 64),
                          (32, 52), (27, 40), (36, 36), (34, 22), (44, 26), (40, 20)])
    ramp_fill(b, outer, ["#6b1a18", "#9a2a20", "#bf3a30", "#e1733d", "#f2a451", "#ffd88a"],
              f_linear(W, H, 48, 86, 48, 10), 0.55)
    inner_stroke(b, outer, "#3a1010", 1)
    # 内焰
    inner = m_poly(W, H, [(48, 26), (55, 38), (52, 44), (60, 44), (57, 56), (63, 66), (56, 72), (48, 84),
                          (40, 72), (33, 66), (39, 56), (36, 44), (44, 44), (41, 38)])
    ramp_fill(b, inner, ["#c6462a", "#e1733d", "#f2a451", "#ecd08a", "#fff8e6"],
              f_linear(W, H, 48, 84, 48, 26), 0.5)
    # 焰心：赤焰精魄宝石
    gem = m_poly(W, H, star_pts(48, 52, 14, 7, 4))
    ramp_fill(b, gem, ["#8f2a27", "#d64b30", "#ffb05a", "#ffe9b0", "#ffffff"],
              f_radial(W, H, 48, 52, 16, 16), 0.5)
    inner_stroke(b, gem, "#5a1614", 1)
    # 宝石内火纹
    ss(b, [(48, 44), (52, 52), (48, 60), (44, 52), (48, 44)], 1, "#fff8e6")
    px(b, 48, 52, "#ffffff")
    # 飞火
    for (fx, fy, c) in ((22, 30, "#f2a451"), (76, 34, "#e1733d"), (18, 50, "#ecd08a"), (79, 54, "#f2a451"),
                        (26, 72, "#e1733d"), (70, 78, "#f2a451"), (48, 5, "#ecd08a")):
        pp(b, [(fx, fy - 3), (fx + 2, fy), (fx, fy + 3), (fx - 2, fy)], c)
    # 环上刻纹
    for a in range(0, 360, 30):
        ar = math.radians(a)
        px(b, 48 + 32.5 * math.cos(ar), 50 + 32.5 * math.sin(ar), "#fff3c0")
    return finish(W, H, b, glows=((48, 50, 52, 52, "#e1733d", 86), (48, 50, 34, 34, "#f2a451", 56)),
                  sparks=((48, 6, 3, "#ffe3b0", "#ffffff"), (18, 20, 3, "#f2a451", "#ffffff"), (80, 22, 3, "#ecd08a", "#ffffff"),
                          (82, 68, 2, "#e1733d", "#ffffff"), (20, 78, 2, "#f2a451", "#ffffff")))


def treasure_xuanbing():
    W = H = 96
    b = new_cv(W, H)
    # 两侧小冰晶
    for pts, cols in (
        ([(18, 78), (20, 52), (28, 38), (34, 52), (32, 78), (25, 84)], ["#1d3a4d", "#3f6b86", "#77b2cf", "#bfe8ff"]),
        ([(64, 80), (66, 46), (76, 30), (83, 48), (82, 72), (74, 84)], ["#1d3a4d", "#3f6b86", "#77b2cf", "#bfe8ff"]),
    ):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, cols, f_linear(W, H, 25, 80, 48, 26), 0.55)
        inner_stroke(b, mm, "#102a3a", 1)
    # 主冰晶（六棱）
    main = m_poly(W, H, [(48, 9), (60, 20), (64, 42), (59, 60), (48, 78), (37, 60), (32, 42), (36, 20)])
    ramp_fill(b, main, ["#1e4257", "#2f6885", "#4c91ae", "#79bdd8", "#b7e7f5", "#eefcff"],
              f_linear(W, H, 34, 70, 55, 12), 0.6)
    inner_stroke(b, main, "#102a3a", 1)
    # 主晶切面
    facet = m_poly(W, H, [(48, 9), (36, 20), (32, 42), (37, 60), (48, 78), (48, 44)])
    ramp_fill(b, facet, ["#2a5a74", "#3e7f9d", "#65aac8", "#9ed6e8", "#d7f4fc"],
              f_linear(W, H, 32, 62, 47, 16), 0.55)
    ss(b, [(48, 10), (48, 44), (48, 76)], 1, "#ffffff")
    ss(b, [(48, 44), (62, 28)], 1, "#24455a")
    ss(b, [(48, 44), (34, 30)], 1, "#24455a")
    # 冰魄核心
    core = m_disc(W, H, 48, 48, 11)
    ramp_fill(b, core, ["#2a6b84", "#3f97ae", "#7fc8d0", "#c9f2ee", "#ffffff"], f_radial(W, H, 45, 44, 20, 20), 0.55)
    inner_stroke(b, core, "#143a4d", 1)
    ss(b, star_pts(48, 48, 7, 2, 4) + [star_pts(48, 48, 7, 2, 4)[0]], 1, "#ffffff")
    px(b, 48, 48, "#ffffff")
    # 雪花点
    for (sx, sy, r_) in ((20, 26, 3), (77, 22, 3), (16, 60, 2), (82, 60, 2), (48, 4, 2)):
        for a in range(0, 360, 60):
            ar = math.radians(a)
            ss(b, [(sx, sy), (sx + r_ * 2 * math.cos(ar), sy + r_ * 2 * math.sin(ar))], 1, "#d7f4fc")
    # 底部冰台
    ee(b, 48, 86, 22, 4, "#3f6b86")
    ee(b, 48, 84, 15, 2.5, "#a5d5ea")
    return finish(W, H, b, glows=((48, 46, 50, 50, "#8ccbe8", 80), (48, 48, 28, 28, "#d7f4fc", 50)),
                  sparks=((15, 18, 3, "#e8fbff", "#ffffff"), (85, 14, 3, "#bfe8ff", "#ffffff"), (86, 72, 2, "#8ccbe8", "#ffffff"),
                          (8, 52, 2, "#bfe8ff", "#ffffff")))


def treasure_xingyun():
    W = H = 96
    b = new_cv(W, H)
    # 陨星尾迹（右上）
    for k in range(5):
        ss(b, [(62 + k * 4, 32 - k * 4), (72 + k * 4, 20 - k * 4)], 1, ["#a39ef0", "#8c8ad8", "#7b76c8", "#6f69b8", "#4a4589"][k])
    # 残片主体（斜向棱块）
    shard = m_poly(W, H, [(20, 70), (26, 48), (36, 30), (54, 18), (68, 12), (72, 22), (70, 38), (60, 54),
                          (44, 68), (30, 76)])
    ramp_fill(b, shard, ["#100e24", "#1d193c", "#322d63", "#4a4589", "#7b76c8", "#b7b2ff"],
              f_linear(W, H, 26, 70, 68, 16), 0.6)
    inner_stroke(b, shard, "#0a0818", 1)
    # 亮面切角
    facet = m_poly(W, H, [(26, 48), (36, 30), (54, 18), (68, 12), (64, 26), (50, 38), (38, 52), (30, 62)])
    ramp_fill(b, facet, ["#3a346e", "#4a4589", "#6f69b8", "#9b94ef", "#d0cbff"],
              f_linear(W, H, 28, 58, 66, 14), 0.55)
    # 脊线
    ss(b, [(26, 48), (38, 46), (54, 36), (68, 12)], 1, "#e8e4ff")
    ss(b, [(38, 46), (44, 68)], 1, "#0a0818")
    ss(b, [(54, 36), (70, 38)], 1, "#241d4a")
    # 内部星野
    rng = np.random.default_rng(SEED + 777)
    for _ in range(26):
        sx = int(rng.integers(24, 70))
        sy = int(rng.integers(22, 72))
        if shard[sy, sx]:
            px(b, sx, sy, ["#ffffff", "#bfe8ff", "#ecd08a", "#d0cbff"][int(rng.integers(0, 4))])
    for (sx, sy, r_) in ((42, 40, 3), (56, 30, 3), (46, 56, 2), (60, 46, 2), (33, 52, 2)):
        sparkle(b, sx, sy, r_, "#d0cbff", "#ffffff")
    # 星纹裂隙
    ss(b, [(40, 50), (46, 44), (43, 38), (49, 32)], 1, "#bfe8ff")
    ss(b, [(52, 46), (57, 42), (55, 36)], 1, "#ecd08a")
    # 环（星轨）
    ss(b, arc_pts(48, 50, 34, 28, 200, 340, 22), 2, "#ecd08a")
    ss(b, arc_pts(48, 50, 34, 28, 200, 340, 22), 1, "#fff3c0")
    # 轨道上小星
    for a in (205, 240, 305, 333):
        ar = math.radians(a)
        sparkle(b, 48 + 34 * math.cos(ar), 50 + 28 * math.sin(ar), 1, "#ecd08a", "#ffffff")
    # 碎屑
    for (sx, sy) in ((18, 42), (80, 42), (28, 26), (72, 60), (86, 30), (54, 86)):
        pp(b, [(sx, sy - 2), (sx + 2, sy), (sx, sy + 2), (sx - 2, sy)], "#8c8ad8")
    return finish(W, H, b, glows=((48, 48, 52, 52, "#7b76c8", 76), (58, 36, 30, 30, "#9b94ef", 50)),
                  sparks=((74, 10, 3, "#d0cbff", "#ffffff"), (17, 68, 3, "#9b94ef", "#ffffff"), (86, 34, 2, "#ecd08a", "#ffffff"),
                          (10, 44, 2, "#bfe8ff", "#ffffff")))


def treasure_taixu():
    W = H = 96
    b = new_cv(W, H)
    # 虚空圆环
    ring = m_disc(W, H, 48, 46, 37) & ~m_disc(W, H, 48, 46, 33)
    ramp_fill(b, ring, ["#241a44", "#44315f", "#6f4c91", "#a681c2", "#d9a8ef"],
              f_radial(W, H, 30, 22, 60, 60), 0.55)
    inner_stroke(b, m_disc(W, H, 48, 46, 37), "#120e20", 1)
    # 两重虚环
    ss(b, arc_pts(48, 46, 29, 29, 200, 340, 22), 1, "#d9a8ef")
    ss(b, arc_pts(48, 46, 27, 27, 20, 160, 22), 1, "#6f4c91")
    # 太虚气旋
    for k in range(3):
        pts = arc_pts(48, 46, 22 - k * 5, 22 - k * 5, 30 + k * 90, 240 + k * 90, 20)
        ss(b, pts, 1, ["#a681c2", "#6f4c91", "#44315f"][k])
    # 八卦刻度
    for a in range(0, 360, 45):
        ar = math.radians(a)
        px(b, 48 + 35 * math.cos(ar), 46 + 35 * math.sin(ar), "#fff3c0")
        x1 = 48 + 30 * math.cos(ar); y1 = 46 + 30 * math.sin(ar)
        x2 = 48 + 32 * math.cos(ar); y2 = 46 + 32 * math.sin(ar)
        ss(b, [(x1, y1), (x2, y2)], 1, "#d9a8ef")
    # 剑身（纵向，剑尖向上）
    blade = m_poly(W, H, [(48, 12), (55, 30), (54, 50), (52, 64), (44, 64), (42, 50), (41, 30)])
    ramp_fill(b, blade, ["#3b3465", "#6b5a9e", "#a681c2", "#d9c7f5", "#ffffff"],
              f_linear(W, H, 42, 56, 54, 16), 0.55)
    inner_stroke(b, blade, "#2a1c44", 1)
    ss(b, [(48, 14), (48, 62)], 1, "#ffffff")
    ss(b, [(46, 34), (46, 58)], 1, "#d9c7f5")
    # 剑格（弯月）
    ss(b, arc_pts(48, 66, 17, 5, 200, 340, 18), 3, "#ecd08a")
    ss(b, arc_pts(48, 65, 17, 5, 200, 340, 18), 1, "#fff3c0")
    ee(b, 48, 65, 3, 3, "#d9a8ef")
    px(b, 47, 64, "#ffffff")
    # 剑柄
    grip = m_rect(W, H, 45, 68, 51, 82)
    ramp_fill(b, grip, ["#241a44", "#44315f", "#6f4c91"], f_linear(W, H, 45, 68, 51, 82), 0.5)
    for yy in (71, 75, 79):
        ss(b, [(45, yy), (51, yy)], 1, "#d9a8ef")
    ee(b, 48, 84, 4, 4, "#ecd08a")
    ee(b, 48, 84, 2, 2, "#bf3a30")
    # 剑穗
    for dx_ in (-3, -1, 1, 3):
        ss(b, [(48, 88), (48 + dx_ * 1.4, 95)], 1, "#d9a8ef")
    # 剑尖星芒
    sparkle(b, 48, 11, 4, "#f4e2ff", "#ffffff")
    # 浮游光点
    for (sx, sy) in ((15, 30), (80, 24), (12, 66), (84, 62), (26, 80), (70, 82)):
        px(b, sx, sy, "#d9a8ef")
    return finish(W, H, b, glows=((48, 46, 52, 52, "#a681c2", 80), (48, 40, 28, 36, "#d9a8ef", 55)),
                  sparks=((22, 16, 3, "#f4e2ff", "#ffffff"), (78, 18, 3, "#d9a8ef", "#ffffff"), (86, 46, 2, "#a681c2", "#ffffff"),
                          (12, 48, 2, "#d9a8ef", "#ffffff")))


TREASURE_FUNCS = [treasure_qingmu, treasure_chiyan, treasure_xuanbing, treasure_xingyun, treasure_taixu]
TREASURE_IDS = ["treasure_qingmu", "treasure_chiyan", "treasure_xuanbing", "treasure_xingyun", "treasure_taixu"]


def build_treasures():
    TREAS_DIR.mkdir(parents=True, exist_ok=True)
    for tid, fn in zip(TREASURE_IDS, TREASURE_FUNCS):
        save_rgba(fn(), TREAS_DIR / (tid + ".png"))
        print("[treasure]", tid)


# ============================================================================
# 新 UI 图标 6（32x32）：anvil / shop / realm / coin / fate / dice
# ============================================================================
def ui_anvil():
    W = H = 32
    b = new_cv(W, H)
    # 铁砧
    body = m_poly(W, H, [(7, 12), (27, 12), (30, 14), (27, 16), (20, 16), (20, 19), (24, 21), (26, 28),
                         (7, 28), (9, 21), (13, 19), (13, 16), (8, 16), (4, 14)])
    ramp_fill(b, body, ["#1c2a33", "#2c3d47", "#445d69", "#6f8c96", "#a9c2c6", "#e3f5fc"],
              f_linear(W, H, 8, 12, 27, 28), 0.55)
    inner_stroke(b, body, "#0c141a", 1)
    # 顶面亮线
    ss(b, [(7, 12), (27, 12)], 2, "#e3f5fc")
    ss(b, [(8, 14), (27, 14)], 1, "#6f8c96")
    ss(b, [(12, 22), (24, 22)], 1, "#0c141a")
    # 金边铆钉
    ee(b, 16, 24, 1.5, 1.5, "#c9a457")
    # 火星（上方）
    pp(b, [(23, 4), (25, 7), (23, 10), (21, 7)], "#ecd08a")
    pp(b, [(23, 6), (24, 7), (23, 8), (22, 7)], "#fffbe8")
    px(b, 18, 5, "#f2a451")
    px(b, 27, 9, "#e1733d")
    px(b, 13, 8, "#f2a451")
    return finish(W, H, b, glows=((23, 8, 12, 12, "#f2a451", 70),), sparks=((26, 4, 1, "#fffbe8", "#ffffff"),))


def ui_shop():
    W = H = 32
    b = new_cv(W, H)
    # 屋顶
    roof = m_poly(W, H, [(2, 13), (5, 10), (10, 7), (14, 4), (18, 4), (22, 7), (27, 10), (30, 13), (27, 15), (5, 15)])
    ramp_fill(b, roof, ["#1c2a30", "#29474a", "#436967", "#5c807c"], f_linear(W, H, 16, 4, 16, 15), 0.5)
    inner_stroke(b, roof, "#0c141a", 1)
    ss(b, [(5, 11), (10, 8), (14, 5), (18, 5), (22, 8), (27, 11)], 1, "#87c7a6")
    # 墙
    wall = m_rect(W, H, 6, 15, 26, 28)
    ramp_fill(b, wall, ["#2a1a12", "#4a2d1b", "#6b4225"], f_linear(W, H, 16, 15, 16, 28), 0.5)
    inner_stroke(b, wall, "#0c141a", 1)
    # 门/窗暖光
    door = m_rect(W, H, 13, 19, 19, 28)
    ramp_fill(b, door, ["#c9a457", "#ecd08a", "#fff3c0"], f_linear(W, H, 16, 19, 16, 28), 0.5)
    ss(b, [(16, 19), (16, 28)], 1, "#6b4b2e")
    rr(b, 8, 18, 11, 22, "#ecd08a")
    rr(b, 21, 18, 24, 22, "#ecd08a")
    ss(b, [(8, 20), (11, 20)], 1, "#6b4b2e")
    ss(b, [(21, 20), (24, 20)], 1, "#6b4b2e")
    # 门额小匾
    sb = m_rect(W, H, 11, 16, 21, 20)
    paint(b, sb, "#2a1a12")
    ss(b, [(11, 16), (21, 16)], 1, "#ecd08a")
    ss(b, [(11, 19), (21, 19)], 1, "#c9a457")
    ee(b, 16, 18, 1.6, 1.6, "#ecd08a")
    # 地面
    ss(b, [(4, 29), (28, 29)], 2, "#29474a")
    ss(b, [(6, 28), (26, 28)], 1, "#436967")
    return finish(W, H, b, glows=((16, 20, 14, 14, "#ecd08a", 58),), sparks=((27, 5, 1, "#fffbe8", "#ffffff"),))


def ui_realm():
    W = H = 32
    b = new_cv(W, H)
    cx, cy = 16, 14
    # 月门环
    outer = m_disc(W, H, cx, cy, 12.5)
    ring = outer & ~m_disc(W, H, cx, cy, 9.2)
    ramp_fill(b, ring, ["#1d3038", "#29474a", "#436967", "#6f9a92", "#a5c9bc"],
              f_radial(W, H, cx - 5, cy - 5, 24, 24), 0.55)
    inner_stroke(b, outer, "#0c141a", 1)
    inner_stroke(b, m_disc(W, H, cx, cy, 9), "#0c141a", 1)
    # 涡心
    inner = m_disc(W, H, cx, cy, 8.5)
    ramp_fill(b, inner, ["#241a44", "#44315f", "#6f4c91", "#8ccbe8", "#d9f8f0"],
              f_radial(W, H, cx - 2, cy - 2, 18, 18), 0.55)
    ss(b, arc_pts(cx, cy, 5, 5, 200, 340, 10), 2, "#d9f8f0")
    ss(b, arc_pts(cx, cy, 3, 3, 20, 160, 10), 1, "#8ccbe8")
    sparkle(b, cx, cy, 2, "#d9f8f0", "#ffffff")
    # 五灵珠刻点
    for a in range(0, 360, 72):
        ar = math.radians(a - 90 - 36)
        ee(b, cx + 10.8 * math.cos(ar), cy + 10.8 * math.sin(ar), 1.4, 1.4, "#ecd08a")
    # 门前小阶
    for i, ww in enumerate((10, 13, 16)):
        y_ = 27 + i
        ss(b, [(cx - ww, y_), (cx + ww, y_)], 1, "#436967" if i < 2 else "#29474a")
    ss(b, [(cx - 8, 26), (cx + 8, 26)], 1, "#6f9a92")
    return finish(W, H, b, glows=((cx, cy, 14, 14, "#8ccbe8", 58),),
                  sparks=((28, 4, 1, "#e8fbff", "#ffffff"), (3, 20, 1, "#d9f8f0", "#ffffff")))


def ui_coin():
    W = H = 32
    b = new_cv(W, H)
    cx, cy = 16, 16
    disc = m_disc(W, H, cx, cy, 13)
    ramp_fill(b, disc, ["#4a5560", "#6f7c83", "#9aa8ad", "#c3d2d4", "#efe6ce", "#ffffff"],
              f_radial(W, H, cx - 5, cy - 5, 26, 26), 0.55)
    inner_stroke(b, disc, "#0c141a", 1)
    ring = m_disc(W, H, cx, cy, 13) & ~m_disc(W, H, cx, cy, 10.5)
    ramp_fill(b, ring, ["#6f7c83", "#9aa8ad", "#c3d2d4", "#efe6ce", "#ffffff"],
              f_radial(W, H, cx - 5, cy - 5, 26, 26), 0.55)
    # 方孔
    hole = m_rect(W, H, cx - 3.5, cy - 3.5, cx + 3.5, cy + 3.5)
    paint(b, hole, "#0c141a")
    ss(b, [(cx - 3, cy - 3), (cx + 3, cy - 3)], 1, "#c9a457")
    ss(b, [(cx - 3, cy - 3), (cx - 3, cy + 3)], 1, "#c9a457")
    ss(b, [(cx - 3, cy + 3), (cx + 3, cy + 3)], 1, "#6f7c83")
    # 内圈刻纹
    for a in range(0, 360, 45):
        ar = math.radians(a)
        px(b, cx + 9.1 * math.cos(ar), cy + 9.1 * math.sin(ar), "#9aa8ad")
    # 高光
    ss(b, arc_pts(cx, cy, 10.5, 10.5, 195, 285, 10), 2, "#ffffff")
    ee(b, cx - 5, cy - 7, 1.6, 1.0, "#ffffff")
    return finish(W, H, b, glows=((cx, cy, 14, 14, "#efe6ce", 46),),
                  sparks=((27, 5, 2, "#fffbe8", "#ffffff"),))


def ui_fate():
    W = H = 32
    b = new_cv(W, H)
    cx, cy = 16, 16
    # 外圈命轮
    ring = m_disc(W, H, cx, cy, 13) & ~m_disc(W, H, cx, cy, 10.8)
    ramp_fill(b, ring, ["#44315f", "#6f4c91", "#a681c2", "#d9a8ef", "#f4e2ff"],
              f_radial(W, H, cx - 4, cy - 4, 26, 26), 0.55)
    inner_stroke(b, m_disc(W, H, cx, cy, 13), "#120e20", 1)
    inner_stroke(b, m_disc(W, H, cx, cy, 10.8), "#120e20", 1)
    # 内圈
    inner = m_disc(W, H, cx, cy, 10.5)
    ramp_fill(b, inner, ["#120e20", "#241a44", "#33265e", "#44315f"],
              f_radial(W, H, cx - 3, cy - 3, 20, 20), 0.5)
    # 四芒大星（机缘）
    st = m_poly(W, H, star_pts(cx, cy, 11, 3.8, 4))
    ramp_fill(b, st, ["#6f4c91", "#a681c2", "#d9a8ef", "#f4e2ff", "#ffffff"],
              f_radial(W, H, cx - 1, cy - 2, 14, 14), 0.5)
    inner_stroke(b, st, "#44315f", 1)
    ee(b, cx, cy, 2.2, 2.2, "#fffbe8")
    # 流金轨弧 + 小星
    ss(b, arc_pts(cx, cy, 8.3, 8.3, 200, 300, 12), 1, "#ecd08a")
    ss(b, arc_pts(cx, cy, 8.3, 8.3, 20, 100, 12), 1, "#ecd08a")
    sparkle(b, 27, 6, 2, "#ecd08a", "#ffffff")
    sparkle(b, 4, 24, 1, "#d9a8ef", "#ffffff")
    return finish(W, H, b, glows=((cx, cy, 15, 15, "#a681c2", 62),),
                  sparks=((5, 6, 1, "#f4e2ff", "#ffffff"),))


def ui_dice():
    W = H = 32
    b = new_cv(W, H)
    # 三个面
    top = m_poly(W, H, [(5, 11), (16, 5), (27, 10), (17, 16)])
    left = m_poly(W, H, [(5, 11), (17, 16), (17, 29), (5, 23)])
    right = m_poly(W, H, [(17, 16), (27, 10), (27, 23), (17, 29)])
    ramp_fill(b, top, ["#a99d80", "#c9bda0", "#d9d2bd", "#efe6ce", "#fffbe8"], f_linear(W, H, 16, 5, 16, 16), 0.55)
    ramp_fill(b, left, ["#6f7c83", "#8c9a94", "#b8c2b6", "#d9d2bd"], f_linear(W, H, 5, 11, 17, 29), 0.5)
    ramp_fill(b, right, ["#3f4a50", "#57666b", "#7f8f8c", "#a9b3ab"], f_linear(W, H, 17, 16, 27, 29), 0.5)
    inner_stroke(b, top, "#0c141a", 1)
    inner_stroke(b, left, "#0c141a", 1)
    inner_stroke(b, right, "#0c141a", 1)
    # 点数：顶 1，左 3，右 2
    ee(b, 16, 11, 1.9, 1.9, "#bf3a30")
    px(b, 15, 10, "#ffb09a")
    for (px_, py_) in ((8.5, 13.5), (11, 18), (13.5, 22.5)):
        ee(b, px_, py_, 1.8, 1.8, "#8f2a27")
        px(b, px_ - 1, py_ - 1, "#e3543f")
    for (px_, py_) in ((20.5, 19.5), (24, 22.5)):
        ee(b, px_, py_, 1.8, 1.8, "#bf3a30")
        px(b, px_ - 1, py_ - 1, "#ffb09a")
    # 高光棱
    ss(b, [(5, 11), (16, 5), (27, 10)], 1, "#fffbe8")
    ss(b, [(17, 16), (17, 29)], 1, "#0c141a")
    # 底部投影小点
    px(b, 4, 27, "#29474a")
    px(b, 28, 25, "#29474a")
    return finish(W, H, b, glows=((16, 16, 16, 16, "#ecd08a", 40),),
                  sparks=((27, 5, 1, "#fffbe8", "#ffffff"),))


UI_FUNCS = {"anvil": ui_anvil, "shop": ui_shop, "realm": ui_realm, "coin": ui_coin, "fate": ui_fate, "dice": ui_dice}
UI_IDS = ["anvil", "shop", "realm", "coin", "fate", "dice"]


def build_ui():
    UI_DIR.mkdir(parents=True, exist_ok=True)
    for uid in UI_IDS:
        save_rgba(UI_FUNCS[uid](), UI_DIR / (uid + ".png"))
        print("[ui]", uid)


# ============================================================================
# 灵兽立绘 5（360x420，透明底）：青萝鹿灵 / 赤焰火蜥 / 玄冰霜蛟 / 星陨天狼 / 太虚剑灵
# ============================================================================
BW, BH = 360, 420
BEAST_SPOTS = {
    1: [("#7fbf8e", 90), ("#87c7a6", 60), ("#ecd08a", 50), ("#8ccbe8", 60)],
    2: [("#e47b54", 90), ("#f2a451", 70), ("#ecd08a", 50), ("#bf3a30", 60)],
    3: [("#8ccbe8", 90), ("#d7f4fc", 60), ("#5f9fd0", 60), ("#a681c2", 40)],
    4: [("#9b94ef", 90), ("#ecd08a", 55), ("#bfe8ff", 55), ("#d9d2bd", 60)],
    5: [("#d9a8ef", 90), ("#a681c2", 70), ("#ecd08a", 50), ("#8fe0e8", 55)],
}


def beast_finish(b, glows=(), sparks=(), shadow=(180, 402, 145, 20), ink=INK, extra=None):
    """b: 360x420 主体；外扩 2px 墨线 → 底影 → 光晕 → 主体 → 星芒。"""
    outline(b, ink, 2, eight=False)
    cv = new_cv(BW, BH)
    if shadow:
        blend(cv, m_ell(BW, BH, shadow[0], shadow[1], shadow[2], shadow[3]), "#05070c", 140)
    for g in glows:
        glow(cv, g[0], g[1], g[2], g[3], g[4], peak=(g[5] if len(g) > 5 else 90),
             power=(g[6] if len(g) > 6 else 2.0), levels=5)
    cv = comp(cv, b)
    if extra is not None:
        extra(cv)
    for sp in sparks:
        sparkle(cv, sp[0], sp[1], sp[2], sp[3] if len(sp) > 3 else "#ecd08a", sp[4] if len(sp) > 4 else "#fffbe8")
    return cv


def leaf_pt(bx, by, ang, L, hw):
    ar = math.radians(ang)
    tx = bx + math.cos(ar) * L
    ty = by + math.sin(ar) * L
    nx, ny = -math.sin(ar) * hw, math.cos(ar) * hw
    mx, my = bx + math.cos(ar) * L * 0.4, by + math.sin(ar) * L * 0.4
    return [(bx, by), (mx + nx, my + ny), (tx, ty), (mx - nx, my - ny)]


def bg_leaf(cv, bx, by, ang, L, hw, c1="#4b9a7e", c2="#87c7a6", c3="#d4f5df"):
    m = m_poly(BW, BH, leaf_pt(bx, by, ang, L, hw))
    if not m.any():
        return
    ramp_fill(cv, m, [c1, c2, c3], f_linear(BW, BH, bx, by, bx + math.cos(math.radians(ang)) * L,
                                            by + math.sin(math.radians(ang)) * L), 0.4)
    ar = math.radians(ang)
    ss(cv, [(bx, by), (bx + math.cos(ar) * L * 0.9, by + math.sin(ar) * L * 0.9)], 1, c3)
    inner_stroke(cv, m, c1, 1)


def draw_antler(b, pts, widths, dark="#6b4b2e", mid="#c9a457", hi="#ecd08a"):
    """沿路径画渐细的鹿角枝。"""
    for i in range(len(pts) - 1):
        w0 = widths[i]
        w1 = widths[i + 1]
        seg = [pts[i], ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2), pts[i + 1]]
        ss(b, seg, max(1, int(round((w0 + w1) / 2))), dark)
    for i in range(len(pts) - 1):
        w0 = widths[i]
        w1 = widths[i + 1]
        seg = [pts[i], pts[i + 1]]
        ss(b, seg, max(1, int(round((w0 + w1) / 2)) - 2), mid)
        ss(b, [(pts[i][0] - 1, pts[i][1] - 1), (pts[i + 1][0] - 1, pts[i + 1][1] - 1)], 1, hi)
    ee(b, pts[-1][0], pts[-1][1], 2.5, 2.5, hi)


def beast_1():
    W, H = BW, BH
    b = new_cv(W, H)

    # ---- 后腿（远侧，略暗）----
    for pts in (
        [(136, 290), (124, 320), (110, 356), (100, 386), (86, 390), (80, 388), (88, 364), (96, 328), (100, 296), (110, 274)],
        [(196, 296), (192, 328), (186, 360), (180, 386), (166, 390), (160, 386), (166, 362), (172, 330), (172, 300)],
    ):
        lm = m_poly(W, H, pts)
        ramp_fill(b, lm, ["#4b625c", "#6f8a7c", "#8fa595", "#b8c2b6"], f_linear(W, H, 100, 300, 130, 390), 0.5)
        inner_stroke(b, lm, "#2f463f", 1)
    # 远侧蹄
    for (hx, hy) in ((82, 390), (162, 390)):
        ee(b, hx, hy, 12, 8, "#2a1d15")
        ee(b, hx - 3, hy - 2, 5, 2, "#5a4a36")

    # ---- 尾巴 ----
    tail = m_ell(W, H, 82, 260, 16, 14) | m_poly(W, H, [(88, 252), (64, 234), (62, 250), (72, 268), (90, 274)])
    ramp_fill(b, tail, ["#8fa595", "#b8c2b6", "#d9d2bd", "#efe6ce", "#fffbe8"], f_linear(W, H, 90, 270, 62, 236), 0.5)
    inner_stroke(b, tail, "#4b625c", 1)

    # ---- 躯干 ----
    body = m_poly(W, H, [(84, 268), (96, 240), (124, 224), (158, 219), (194, 224), (225, 240), (246, 262),
                         (253, 288), (245, 310), (224, 326), (196, 332), (166, 324), (136, 322), (108, 316), (90, 298)])
    ramp_fill(b, body, ["#4b625c", "#6f8a7c", "#8fa595", "#b8c2b6", "#d9d2bd", "#efe6ce", "#fffbe8"],
              f_radial(W, H, 150, 240, 200, 130), 0.6)
    inner_stroke(b, body, "#2f463f", 1)
    # 背脊月色高光
    ss(b, [(104, 244), (134, 226), (166, 222), (198, 228), (224, 242)], 3, "#fffbe8")
    ss(b, [(96, 258), (110, 240), (135, 225)], 1, "#d4f5df")
    # 腹部阴影
    shade = body & m_poly(W, H, [(90, 300), (110, 316), (140, 322), (180, 328), (220, 324), (248, 300), (250, 330), (80, 330)])
    blend(b, shade, "#2b6657", 80)

    # ---- 远侧前腿 / 近侧腿 ----
    # 近后腿
    hl = m_poly(W, H, [(102, 288), (116, 308), (110, 342), (104, 366), (100, 388), (80, 390), (72, 382), (82, 360), (86, 326), (88, 300)])
    ramp_fill(b, hl, ["#6f8a7c", "#8fa595", "#b8c2b6", "#d9d2bd"], f_linear(W, H, 90, 300, 100, 390), 0.5)
    inner_stroke(b, hl, "#2f463f", 1)
    hh = m_ell(W, H, 80, 390, 14, 8) | m_rect(W, H, 70, 386, 90, 392)
    ramp_fill(b, hh, ["#1a120e", "#2a1d15", "#4a3524"], f_linear(W, H, 80, 382, 80, 396), 0.5)
    inner_stroke(b, hh, "#0c0a08", 1)
    ss(b, [(72, 391), (88, 391)], 1, "#6b4b2e")
    # 近前腿
    fl = m_poly(W, H, [(210, 286), (228, 292), (232, 322), (228, 356), (226, 384), (240, 390), (236, 396),
                       (206, 396), (200, 390), (210, 382), (212, 352), (210, 320)])
    ramp_fill(b, fl, ["#8fa595", "#b8c2b6", "#d9d2bd", "#efe6ce", "#fffbe8"], f_linear(W, H, 212, 292, 226, 392), 0.55)
    inner_stroke(b, fl, "#2f463f", 1)
    fh = m_ell(W, H, 220, 390, 17, 9)
    ramp_fill(b, fh, ["#1a120e", "#2a1d15", "#4a3524"], f_linear(W, H, 220, 382, 220, 398), 0.5)
    inner_stroke(b, fh, "#0c0a08", 1)
    ss(b, [(209, 391), (231, 391)], 1, "#6b4b2e")
    # 腿上灵纹
    ss(b, [(220, 320), (224, 340), (220, 356)], 1, "#4b9a7e")
    ss(b, [(102, 330), (106, 348), (100, 364)], 1, "#4b9a7e")

    # ---- 颈 ----
    neck = m_poly(W, H, [(198, 250), (206, 214), (218, 180), (232, 148), (250, 130), (276, 128), (270, 158),
                         (258, 188), (252, 224), (246, 260), (232, 286), (210, 280)])
    ramp_fill(b, neck, ["#4b625c", "#6f8a7c", "#8fa595", "#b8c2b6", "#d9d2bd", "#efe6ce"],
              f_linear(W, H, 270, 140, 210, 280), 0.6)
    inner_stroke(b, neck, "#2f463f", 1)
    # 颈前白鬃毛
    for i, (mx, my, ex, ey) in enumerate(((246, 222, 228, 238), (244, 240, 224, 256), (240, 258, 218, 266),
                                           (256, 192, 236, 202), (264, 166, 246, 170))):
        fur = m_poly(W, H, [(mx, my), (ex + 4, ey - 4), (ex, ey), (ex + 8, ey + 2), (mx + 6, my + 8)])
        paint(b, fur, "#efe6ce")
        ss(b, [(mx, my), (ex, ey)], 1, "#8fa595")

    # ---- 头 ----
    head = m_poly(W, H, [(250, 126), (257, 108), (276, 97), (298, 97), (318, 106), (331, 120), (335, 134),
                         (327, 145), (308, 150), (286, 150), (266, 143), (254, 136)])
    ramp_fill(b, head, ["#6f8a7c", "#8fa595", "#b8c2b6", "#d9d2bd", "#efe6ce", "#fffbe8"],
              f_linear(W, H, 262, 100, 318, 150), 0.55)
    inner_stroke(b, head, "#2f463f", 1)
    # 下颌
    jaw = m_poly(W, H, [(260, 138), (274, 150), (296, 156), (318, 152), (330, 142), (318, 146), (292, 148), (272, 142)])
    paint(b, jaw, "#b8c2b6")
    ss(b, [(260, 138), (274, 150), (296, 156), (318, 152), (330, 142)], 1, "#2f463f")
    # 鼻
    nose = m_ell(W, H, 328, 133, 6, 4.5)
    paint(b, nose, "#2a1d15")
    ee(b, 326, 132, 2, 1.2, "#8fa595")
    # 嘴线
    ss(b, [(318, 144), (308, 148), (292, 148)], 1, "#2f463f")
    # 眼
    ee(b, 293, 122, 8, 7, "#1c2a26")
    ee(b, 293, 122, 6, 5, "#8fe0e8")
    ee(b, 292, 121, 3, 3, "#1c2a26")
    ee(b, 291, 120, 1.5, 1.5, "#ffffff")
    ss(b, [(283, 116), (293, 113), (304, 117)], 2, "#2f463f")
    # 眉上灵纹
    pp(b, star_pts(300, 105, 4.5, 2, 4), "#87c7a6")
    px(b, 300, 105, "#f6fff8")
    # 耳
    ear1 = m_poly(W, H, [(256, 108), (240, 78), (234, 96), (242, 116)])
    ramp_fill(b, ear1, ["#8fa595", "#b8c2b6", "#efe6ce"], f_linear(W, H, 250, 112, 240, 82), 0.5)
    inner_stroke(b, ear1, "#2f463f", 1)
    pp(b, [(247, 102), (241, 86), (240, 100), (246, 109)], "#4b9a7e")
    ear2 = m_poly(W, H, [(277, 98), (280, 68), (292, 82), (300, 100)])
    ramp_fill(b, ear2, ["#8fa595", "#b8c2b6", "#efe6ce"], f_linear(W, H, 286, 98, 284, 70), 0.5)
    inner_stroke(b, ear2, "#2f463f", 1)

    # ---- 鹿角 ----
    draw_antler(b, [(268, 100), (254, 78), (242, 58), (228, 38), (212, 22)], [6, 5, 5, 4, 2])
    draw_antler(b, [(250, 72), (230, 58), (210, 48), (194, 40)], [4, 4, 3, 2])
    draw_antler(b, [(238, 50), (244, 30), (246, 14)], [4, 3, 2])
    draw_antler(b, [(224, 34), (206, 26), (192, 20)], [3, 2, 1])
    draw_antler(b, [(286, 98), (298, 76), (312, 56), (326, 36), (340, 20)], [6, 5, 5, 4, 2])
    draw_antler(b, [(308, 62), (327, 55), (344, 46)], [4, 3, 2])
    draw_antler(b, [(318, 46), (326, 28), (332, 14)], [4, 3, 2])
    draw_antler(b, [(298, 76), (303, 56), (310, 42)], [3, 2, 1])
    # 角上嫩叶与灵光
    for (lx, ly, ang, ln) in ((210, 24, 200, 14), (194, 40, 210, 13), (246, 14, 260, 12), (340, 20, 320, 13),
                               (344, 46, 5, 12), (332, 14, 300, 12)):
        bg_leaf(b, lx, ly, ang, ln, 4.5)
    for (ox, oy) in ((244, 16), (212, 22), (310, 42), (342, 20), (326, 40)):
        ee(b, ox, oy, 3.2, 3.2, "#8fe0e8")
        px(b, ox - 1, oy - 1, "#ffffff")

    # 躯干上的青萝灵纹 / 光点
    for (sx, sy) in ((122, 258), (141, 270), (160, 250), (180, 268), (198, 254), (212, 272), (132, 292), (168, 300)):
        pp(b, star_pts(sx, sy, 3.5, 1.4, 4), "#87c7a6")
    ss(b, [(118, 268), (128, 260), (140, 264)], 1, "#d4f5df")
    ss(b, [(170, 252), (182, 258), (194, 252)], 1, "#d4f5df")

    # ---- 苔石底座 ----
    rock = m_poly(W, H, [(30, 398), (48, 378), (86, 370), (120, 378), (156, 386), (196, 392), (236, 386),
                         (276, 376), (312, 384), (336, 402), (330, 414), (280, 418), (200, 420), (110, 418), (48, 412)])
    ramp_fill(b, rock, ["#0f1e20", "#1b3036", "#29474a", "#3f6f5e", "#577f6c"], f_linear(W, H, 180, 370, 180, 420), 0.55)
    inner_stroke(b, rock, "#0a1517", 1)
    for (gx, gy) in ((60, 388), (96, 380), (260, 382), (306, 390), (150, 390), (222, 392)):
        ss(b, [(gx, gy), (gx - 5, gy - 12)], 2, "#2b6657")
        ss(b, [(gx + 4, gy), (gx + 8, gy - 10)], 2, "#4b9a7e")
        ss(b, [(gx + 2, gy), (gx + 1, gy - 14)], 1, "#87c7a6")
    for (fx, fy) in ((72, 376), (288, 380), (156, 386)):
        ee(b, fx, fy, 2.6, 2.6, "#87c7a6")
        px(b, fx - 1, fy - 1, "#ffffff")

    # 飘浮灵叶
    for (lx, ly, ang, ln) in ((42, 160, 40, 22), (60, 250, 20, 20), (320, 210, 160, 22), (340, 300, 200, 18),
                               (34, 320, 70, 18), (250, 48, 60, 16)):
        bg_leaf(b, lx, ly, ang, ln, 6)

    # 残月
    moon = m_disc(W, H, 62, 70, 27) & ~m_disc(W, H, 78, 59, 25)
    ramp_fill(b, moon, ["#9a7a3f", "#c9a457", "#ecd08a", "#fff6d8"], f_radial(W, H, 48, 48, 60, 60), 0.5)

    return beast_finish(
        b,
        glows=((150, 270, 200, 220, "#4b9a7e", 50), (110, 120, 130, 150, "#c9a457", 40), (280, 150, 150, 150, "#87c7a6", 36)),
        sparks=((40, 64, 4, "#fff6d8", "#ffffff"), (330, 60, 4, "#d4f5df", "#ffffff"), (330, 250, 3, "#87c7a6", "#ffffff"),
                (28, 230, 3, "#ecd08a", "#ffffff"), (180, 30, 3, "#d4f5df", "#ffffff"), (300, 200, 2, "#8fe0e8", "#ffffff")),
        shadow=(180, 406, 150, 18),
    )


BEAST_PORTRAIT_FUNCS = [beast_1]


def build_beasts(which=None):
    ENEMY_DIR.mkdir(parents=True, exist_ok=True)
    for i, fn in enumerate(BEAST_PORTRAIT_FUNCS, 1):
        if which and i not in which:
            continue
        save_rgba(fn(), ENEMY_DIR / f"beast_{i}_portrait.png")
        print(f"[beast] beast_{i} portrait")


def flame_blade(b, x0, y0, x1, y1, w, c_out="#bf3a30", c_mid="#e1733d", c_in="#f2a451", bend=0.0):
    """一簇火焰：底在 (x0,y0)，尖在 (x1,y1)。"""
    W, H = BW, BH
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    nx, ny = -(y1 - y0), (x1 - x0)
    nl = math.hypot(nx, ny) or 1
    nx, ny = nx / nl, ny / nl
    outer = [(x0 - w / 2, y0), (x0 - w * 0.34 + bend, my), (x1, y1), (x0 + w * 0.34 + bend, my), (x0 + w / 2, y0)]
    om = m_poly(W, H, outer)
    paint(b, om, c_out)
    inner = [(x0 - w * 0.28, y0), (x0 - w * 0.16 + bend, my + 2), (x1 + (x0 - x1) * 0.12, y1 + (y0 - y1) * 0.18),
             (x0 + w * 0.2 + bend, my + 2), (x0 + w * 0.28, y0)]
    im = m_poly(W, H, inner)
    paint(b, im, c_mid)
    core = [(x0 - w * 0.12, y0), (x0 - w * 0.05 + bend, my + 4), (x1 + (x0 - x1) * 0.3, y1 + (y0 - y1) * 0.3),
            (x0 + w * 0.1 + bend, my + 4), (x0 + w * 0.12, y0)]
    paint(b, m_poly(W, H, core), c_in)
    return om


def beast_2():
    W, H = BW, BH
    b = new_cv(W, H)

    # 背后火幕：几簇远焰
    for (x0, y0, x1, y1, w) in ((150, 250, 118, 126, 26), (190, 236, 170, 112, 28), (230, 220, 240, 92, 30),
                                 (268, 200, 292, 86, 26), (300, 206, 328, 112, 22), (112, 258, 80, 160, 24)):
        flame_blade(b, x0, y0, x1, y1, w, "#7a2419", "#a83a22", "#d35a2e", bend=8)

    # ---- 尾（后层）----
    tail_pts = [(118, 322), (82, 340), (52, 360), (32, 384), (24, 398), (36, 406), (58, 408), (82, 402), (96, 390)]
    tws = [52, 46, 38, 28, 20, 14, 10, 8, 6]
    tm = np.zeros((H, W), dtype=bool)
    for idx in range(len(tail_pts) - 1):
        for t in np.linspace(0, 1, 6):
            xx = tail_pts[idx][0] + (tail_pts[idx + 1][0] - tail_pts[idx][0]) * t
            yy = tail_pts[idx][1] + (tail_pts[idx + 1][1] - tail_pts[idx][1]) * t
            rr = tws[idx] + (tws[idx + 1] - tws[idx]) * t
            tm |= m_disc(W, H, xx, yy, rr / 2)
    ramp_fill(b, tm, ["#4a1410", "#7a2419", "#a83a22", "#d35a2e", "#f2a451"],
              f_linear(W, H, 40, 330, 80, 410), 0.55)
    inner_stroke(b, tm, "#2a0c0a", 2)
    # 尾上火焰纹
    for i in range(len(tail_pts) - 2):
        px_, py_ = tail_pts[i]
        ss(b, [(px_, py_), (px_ - 4, py_ + 7)], 1, "#ffd88a")
    # 尾梢火簇
    flame_blade(b, 92, 392, 110, 336, 24, "#bf3a30", "#e1733d", "#f2a451", bend=-8)
    flame_blade(b, 80, 398, 68, 348, 18, "#a83a22", "#e1733d", "#ecd08a", bend=5)

    # ---- 远侧腿 ----
    for pts in ([(130, 320), (118, 348), (108, 378), (96, 390), (112, 398), (134, 390), (140, 360), (152, 334)],
                [(252, 320), (252, 350), (256, 376), (248, 390), (266, 398), (288, 388), (280, 360), (276, 330)]):
        lm = m_poly(W, H, pts)
        ramp_fill(b, lm, ["#4a1410", "#7a2419", "#a83a22", "#d35a2e"], f_linear(W, H, 120, 320, 150, 398), 0.5)
        inner_stroke(b, lm, "#2a0c0a", 1)

    # ---- 躯干 ----
    body = m_ell(W, H, 155, 300, 112, 64) | m_ell(W, H, 225, 285, 75, 60) | m_ell(W, H, 110, 298, 55, 52)
    ramp_fill(b, body, ["#4a1410", "#7a2419", "#a83a22", "#d35a2e", "#e1733d", "#f2a451", "#ffd88a"],
              f_linear(W, H, 180, 232, 180, 366), 0.6)
    inner_stroke(b, body, "#2a0c0a", 2)
    # 腹甲（浅金）
    belly = body & m_ell(W, H, 170, 355, 85, 26)
    ramp_fill(b, belly, ["#c9582a", "#e1733d", "#f2a451", "#ffd88a"], f_linear(W, H, 170, 336, 170, 368), 0.5)
    for i in range(8):
        xx = 104 + i * 18
        ss(b, [(xx, 338), (xx + 5, 352), (xx, 364)], 1, "#a83a22")
    # 鳞片：交错菱形点
    for row in range(5):
        for col_ in range(10):
            sx = 78 + col_ * 20 + (row % 2) * 10
            sy = 256 + row * 16
            if 0 <= sx < W and 0 <= sy < H and body[sy, sx]:
                pp(b, [(sx, sy - 3), (sx + 4, sy), (sx, sy + 3), (sx - 4, sy)], "#f2a451" if (row + col_) % 3 == 0 else "#8f2a1a")
                px(b, sx - 1, sy - 1, "#ffd88a")
    # 背脊深纹
    ss(b, [(60, 286), (110, 250), (168, 238), (226, 240), (268, 252)], 3, "#4a1410")
    ss(b, [(70, 280), (112, 252), (168, 242)], 1, "#f2a451")

    # 背棘火焰（近）
    for (x0, y0, x1, y1, w) in ((88, 268, 62, 208, 20), (116, 252, 96, 184, 22), (146, 242, 136, 166, 24),
                                 (178, 238, 180, 160, 24), (208, 240, 220, 164, 22)):
        flame_blade(b, x0, y0, x1, y1, w, "#8f2a1a", "#e1733d", "#ffd88a", bend=5)

    # ---- 近侧后腿 ----
    hind = m_poly(W, H, [(112, 308), (146, 300), (170, 318), (180, 342), (180, 368), (190, 386), (182, 400),
                         (132, 400), (122, 388), (124, 362), (112, 338)])
    ramp_fill(b, hind, ["#4a1410", "#7a2419", "#a83a22", "#d35a2e", "#e1733d", "#f2a451"],
              f_linear(W, H, 120, 306, 170, 400), 0.55)
    inner_stroke(b, hind, "#2a0c0a", 1)
    # 脚爪
    for i in range(3):
        claw = m_poly(W, H, [(128 + i * 17, 396), (132 + i * 17, 406), (143 + i * 17, 400), (138 + i * 17, 396)])
        paint(b, claw, "#ffd88a")
        ss(b, [(130 + i * 17, 396), (133 + i * 17, 404)], 1, "#8f2a1a")

    # ---- 近侧前腿 ----
    fore = m_poly(W, H, [(238, 302), (274, 298), (286, 318), (286, 344), (292, 368), (304, 386), (300, 400),
                         (258, 400), (246, 388), (250, 362), (242, 336)])
    ramp_fill(b, fore, ["#7a2419", "#a83a22", "#d35a2e", "#e1733d", "#f2a451", "#ffd88a"],
              f_linear(W, H, 250, 300, 290, 400), 0.55)
    inner_stroke(b, fore, "#2a0c0a", 1)
    for i in range(3):
        claw = m_poly(W, H, [(258 + i * 15, 394), (262 + i * 15, 408), (276 + i * 15, 400), (270 + i * 15, 394)])
        paint(b, claw, "#ffd88a")
        ss(b, [(260 + i * 15, 395), (264 + i * 15, 405)], 1, "#8f2a1a")
    ss(b, [(262, 320), (270, 342), (266, 362), (278, 382)], 1, "#4a1410")
    ss(b, [(240, 318), (246, 344), (240, 362)], 1, "#ffd88a")

    # ---- 头 ----
    head = m_poly(W, H, [(222, 186), (230, 162), (250, 144), (276, 134), (304, 134), (326, 146), (340, 164),
                         (346, 184), (340, 202), (332, 216), (316, 228), (294, 236), (268, 238), (244, 230), (228, 214)])
    ramp_fill(b, head, ["#4a1410", "#7a2419", "#a83a22", "#d35a2e", "#e1733d", "#f2a451", "#ffd88a"],
              f_linear(W, H, 262, 134, 306, 236), 0.58)
    inner_stroke(b, head, "#2a0c0a", 2)
    # 下颌
    jaw = m_poly(W, H, [(236, 216), (252, 238), (278, 250), (306, 250), (326, 242), (342, 224), (330, 226),
                        (310, 234), (286, 236), (262, 230), (248, 222)])
    ramp_fill(b, jaw, ["#a83a22", "#d35a2e", "#f2a451", "#ffd88a"], f_linear(W, H, 280, 230, 300, 250), 0.5)
    inner_stroke(b, jaw, "#2a0c0a", 1)
    # 嘴
    ss(b, [(342, 200), (320, 218), (290, 226), (262, 222), (244, 214)], 2, "#2a0c0a")
    # 牙
    for (tx, ty) in ((316, 218), (298, 224), (276, 225)):
        pp(b, [(tx, ty), (tx + 5, ty + 11), (tx + 9, ty - 1)], "#fff8e6")
    # 鼻孔
    ee(b, 334, 174, 4, 3, "#2a0c0a")
    ee(b, 322, 166, 3, 2.4, "#2a0c0a")
    px(b, 332, 172, "#ffd88a")
    # 眼：金瞳竖瞳
    ee(b, 288, 180, 17, 13, "#2a0c0a")
    ee(b, 288, 180, 13, 10, "#ecd08a")
    ee(b, 288, 180, 11, 8, "#f2a451")
    ee(b, 289, 180, 4, 9, "#1a0a08")
    ee(b, 284, 176, 3, 2.5, "#ffffff")
    # 眉骨 / 鳞脊
    ss(b, [(264, 166), (286, 156), (310, 160), (322, 170)], 3, "#4a1410")
    ss(b, [(268, 163), (286, 155), (310, 159)], 1, "#ffd88a")
    # 颊鳞
    for (sx, sy) in ((256, 196), (270, 208), (250, 210), (286, 208), (310, 202), (326, 192)):
        pp(b, [(sx, sy - 4), (sx + 5, sy), (sx, sy + 4), (sx - 5, sy)], "#f2a451")
        px(b, sx - 1, sy - 1, "#ffd88a")
    # 火焰冠
    flame_blade(b, 252, 146, 228, 94, 20, "#bf3a30", "#e1733d", "#f2a451", bend=-7)
    flame_blade(b, 282, 138, 278, 72, 24, "#bf3a30", "#e1733d", "#f2a451", bend=4)
    flame_blade(b, 312, 142, 330, 82, 22, "#bf3a30", "#e1733d", "#f2a451", bend=8)
    flame_blade(b, 330, 156, 352, 116, 16, "#8f2a1a", "#e1733d", "#ffd88a", bend=5)
    # 颊侧火须
    ss(b, [(240, 214), (220, 228), (212, 250)], 3, "#e1733d")
    ss(b, [(236, 220), (224, 236)], 1, "#ffd88a")

    # ---- 熔岩地台 ----
    ground = m_poly(W, H, [(20, 398), (40, 382), (70, 380), (94, 392), (140, 396), (188, 390), (232, 398),
                           (276, 394), (320, 386), (340, 398), (332, 412), (280, 418), (196, 420), (110, 416), (40, 412)])
    ramp_fill(b, ground, ["#1a0c0b", "#2a1210", "#3e1a15", "#5a2418", "#7a2c18"],
              f_linear(W, H, 180, 382, 180, 420), 0.5)
    inner_stroke(b, ground, "#120808", 1)
    for pts in ([(40, 402), (70, 404), (96, 400)], [(150, 404), (190, 408), (236, 404)], [(250, 404), (300, 402), (328, 406)]):
        ss(b, pts, 2, "#e1733d")
        ss(b, pts, 1, "#ffd88a")
    for (sx, sy) in ((70, 398), (180, 400), (270, 398), (310, 404)):
        pp(b, [(sx, sy - 3), (sx + 4, sy), (sx, sy + 3), (sx - 4, sy)], "#f2a451")
    # 火星
    rng = np.random.default_rng(SEED + 201)
    for _ in range(36):
        sx = int(rng.integers(20, 345))
        sy = int(rng.integers(30, 390))
        px(b, sx, sy, ["#f2a451", "#ffd88a", "#e1733d", "#bf3a30"][int(rng.integers(0, 4))])

    return beast_finish(
        b,
        glows=((180, 280, 215, 190, "#e1733d", 62), (275, 150, 150, 140, "#f2a451", 48), (110, 340, 150, 120, "#bf3a30", 40)),
        sparks=((60, 180, 4, "#ffd88a", "#ffffff"), (322, 96, 4, "#f2a451", "#ffffff"), (28, 300, 3, "#ffd88a", "#ffffff"),
                (214, 60, 3, "#e1733d", "#ffffff"), (350, 250, 3, "#ecd08a", "#ffffff"), (150, 96, 3, "#f2a451", "#ffffff"),
                (300, 300, 2, "#ffd88a", "#ffffff")),
        shadow=(180, 406, 168, 18),
    )


BEAST_PORTRAIT_FUNCS.append(beast_2)


def path_blob(path, wfull, step=10):
    """由中心线 + 全宽（直径）采样出圆头蛇形蒙版。返回 (mask, samples: [(x,y,r,tx,ty)])。"""
    W, H = BW, BH
    mask = np.zeros((H, W), dtype=bool)
    samples = []
    for i in range(len(path) - 1):
        x0, y0 = path[i]
        x1, y1 = path[i + 1]
        d0, d1 = wfull[i], wfull[i + 1]
        for t in np.linspace(0, 1, step, endpoint=False):
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            r = (d0 + (d1 - d0) * t) / 2
            mask |= m_disc(W, H, x, y, max(r, 2))
            tx, ty = x1 - x0, y1 - y0
            tl = math.hypot(tx, ty) or 1.0
            samples.append((x, y, r, tx / tl, ty / tl))
    x, y = path[-1]
    mask |= m_disc(W, H, x, y, wfull[-1] / 2)
    return mask, samples


def beast_3():
    W, H = BW, BH
    b = new_cv(W, H)

    # 冷月
    moon = m_disc(W, H, 286, 74, 40)
    ramp_fill(b, moon, ["#4f7f9c", "#8fbfdc", "#cfe7f2", "#eefcff"], f_radial(W, H, 276, 62, 80, 80), 0.5)
    moon_spots = moon & (noise2(H, W, 12, 12, 909) > 0.58)
    blend(b, moon_spots, "#8fbfdc", 130)

    # 远冰峰（背景）
    for pts in ([(14, 326), (28, 270), (58, 292), (92, 250), (128, 298), (158, 322), (154, 394), (14, 398)],
                [(212, 332), (240, 280), (270, 300), (300, 250), (336, 300), (346, 320), (346, 396), (212, 398)]):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, ["#0b1b28", "#132a3a", "#1d3f54", "#2c5a70", "#3f7490"],
                  f_linear(W, H, 180, 250, 180, 360), 0.5)
        inner_stroke(b, mm, "#08131d", 1)
    # 冰面
    ice_floor = m_poly(W, H, [(14, 388), (44, 382), (92, 390), (150, 396), (214, 396), (272, 388), (330, 390), (346, 398), (344, 412), (300, 419), (60, 419), (16, 412)])
    ramp_fill(b, ice_floor, ["#0c1e2c", "#143348", "#1f4c65", "#326c82", "#5c9eb0"],
              f_linear(W, H, 180, 382, 180, 420), 0.5)
    inner_stroke(b, ice_floor, "#08131d", 1)
    # 冰台（填住蛟身下的空档）
    shelf = m_poly(W, H, [(70, 366), (100, 356), (140, 350), (190, 344), (240, 344), (292, 354), (334, 372), (350, 390),
                          (344, 414), (300, 420), (60, 420), (16, 412), (8, 398), (24, 382)])
    ramp_fill(b, shelf, ["#0b1b28", "#122b3c", "#1b3f55", "#2a5a70", "#3c7d94"], f_linear(W, H, 180, 344, 180, 420), 0.5)
    inner_stroke(b, shelf, "#08131d", 1)
    for (sx, sy) in ((112, 376), (160, 368), (232, 376), (280, 366), (318, 384)):
        ss(b, [(sx, sy), (sx + 8, sy + 7), (sx + 16, sy + 4)], 1, "#5c9eb0")
    for pts, cc in (([(176, 402), (184, 358), (194, 342), (204, 360), (210, 402)], ["#2c6a86", "#4f9fbe", "#8fd0e4", "#e8fbff"]),
                    ([(206, 404), (214, 376), (224, 364), (232, 384), (236, 404)], ["#2c6a86", "#4f9fbe", "#8fd0e4", "#d7f4fc"])):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, cc, f_linear(W, H, 195, 400, 215, 350), 0.5)
        inner_stroke(b, mm, "#0a2434", 1)
        px(b, 195, 350, "#ffffff")
    for pts in ([(28, 398), (84, 400), (132, 404)], [(200, 402), (260, 398), (318, 402)], [(100, 412), (180, 410), (250, 414)]):
        ss(b, pts, 1, "#6fb7c9")
    for (sx, sy) in ((66, 392), (156, 400), (242, 394), (300, 398)):
        pp(b, [(sx, sy - 4), (sx + 5, sy), (sx, sy + 4), (sx - 5, sy)], "#bfe8ff")
        px(b, sx, sy, "#ffffff")

    # ---- 蛟身 ----
    path = [(42, 378), (78, 358), (120, 342), (170, 336), (220, 338), (262, 326), (298, 298),
            (306, 258), (288, 218), (252, 188), (212, 170), (178, 156), (150, 142)]
    wfull = [14, 24, 34, 40, 42, 40, 36, 32, 30, 28, 26, 26, 28]
    body, samples = path_blob(path, wfull, 12)
    ramp_fill(b, body, ["#0d2636", "#16445e", "#236b86", "#3c97b0", "#7fc8d0", "#bff2f5", "#ffffff"],
              f_radial(W, H, 150, 230, 210, 210), 0.58)
    inner_stroke(b, body, "#081b28", 2)

    # 腹部浅色带（沿路径向下/内侧采样短线）
    for i in range(0, len(samples), 3):
        x, y, r, tx, ty = samples[i]
        nx, ny = -ty, tx
        if ny < 0:
            nx, ny = -nx, -ny
        if ny < 0.25:
            nx, ny = nx, abs(ny)
        ss(b, [(x + nx * r * 0.35, y + ny * r * 0.35), (x + nx * r * 0.92, y + ny * r * 0.92)], 3, "#bff2f5")
        px(b, x + nx * r * 0.8, y + ny * r * 0.8, "#ffffff")
    # 鳞纹：路径两侧小弧
    for i in range(2, len(samples), 4):
        x, y, r, tx, ty = samples[i]
        nx, ny = -ty, tx
        if ny > 0:
            nx, ny = -nx, -ny
        cx = x + nx * r * 0.35
        cy = y + ny * r * 0.35
        ss(b, [(cx - ty * 5, cy + tx * 5), (cx - nx * 3 + tx * 2, cy - ny * 3 + ty * 2), (cx + ty * 5, cy - tx * 5)], 1, "#236b86")
        if i % 8 == 2:
            px(b, cx + nx * 4, cy + ny * 4, "#e8fbff")
    # 背鳍冰刺
    for i in range(0, len(samples), 6):
        x, y, r, tx, ty = samples[i]
        nx, ny = -ty, tx
        if ny > 0:
            nx, ny = -nx, -ny
        h = 14 + (i % 5) * 3
        base_x, base_y = x + nx * (r - 1), y + ny * (r - 1)
        tipx, tipy = x + nx * (r + h) + tx * 6, y + ny * (r + h) + ty * 6
        a = 7 if i % 12 == 0 else 5
        tri = [(base_x - ty * a, base_y + tx * a), (tipx, tipy), (base_x + ty * a, base_y - tx * a)]
        tm = m_poly(W, H, tri)
        ramp_fill(b, tm, ["#2c6a86", "#4f9fbe", "#8fd0e4", "#d7f4fc", "#ffffff"],
                  f_linear(W, H, base_x, base_y, tipx, tipy), 0.4)
        inner_stroke(b, tm, "#0a2434", 1)

    # 尾尖冰晶
    tip = m_poly(W, H, [(20, 388), (22, 362), (32, 346), (42, 364), (44, 384), (34, 398)])
    ramp_fill(b, tip, ["#2c6a86", "#4f9fbe", "#8fd0e4", "#d7f4fc"], f_linear(W, H, 30, 396, 30, 344), 0.5)
    inner_stroke(b, tip, "#0a2434", 1)

    # 爪（左右各一）
    arm1 = m_stroke(W, H, [(286, 250), (318, 268), (334, 292), (346, 304)], 16)
    ramp_fill(b, arm1, ["#16445e", "#236b86", "#3c97b0", "#7fc8d0"], f_linear(W, H, 290, 240, 346, 310), 0.5)
    inner_stroke(b, arm1, "#081b28", 1)
    for k in range(3):
        cl = m_poly(W, H, [(340 + k * 4, 300 + k * 3), (352 - k * 2, 324 + k * 2), (344 + k * 3, 312 + k * 3)])
        paint(b, cl, "#d7f4fc")
        ss(b, [(342 + k * 4, 302 + k * 3), (350 - k * 2, 322 + k * 2)], 1, "#4f9fbe")
    arm2 = m_stroke(W, H, [(196, 268), (158, 292), (118, 308), (94, 326)], 15)
    ramp_fill(b, arm2, ["#16445e", "#236b86", "#3c97b0", "#7fc8d0"], f_linear(W, H, 200, 260, 92, 330), 0.5)
    inner_stroke(b, arm2, "#081b28", 1)
    for k in range(3):
        cl = m_poly(W, H, [(96 - k * 3, 320 + k * 4), (74 - k * 5, 340 + k * 3), (86 - k * 3, 330 + k * 3)])
        paint(b, cl, "#d7f4fc")
        ss(b, [(94 - k * 3, 322 + k * 4), (76 - k * 5, 338 + k * 3)], 1, "#4f9fbe")

    # ---- 蛟首（朝左）----
    # 冰鬃（头后）
    for pts in ([(188, 92), (214, 48), (206, 88), (198, 112)], [(198, 112), (240, 86), (224, 120), (210, 136)],
                [(176, 78), (190, 34), (190, 80), (184, 98)], [(196, 130), (246, 138), (212, 150), (190, 148)]):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, ["#1d4b63", "#2f7a9a", "#63b2cc", "#a5dff0", "#e8fbff"], f_linear(W, H, 190, 100, 235, 100), 0.45)
        inner_stroke(b, mm, "#0a2434", 1)
    # 头
    head = m_poly(W, H, [(80, 120), (86, 102), (104, 86), (130, 76), (158, 76), (180, 84), (196, 102),
                         (202, 122), (196, 140), (176, 152), (148, 160), (116, 158), (94, 148), (78, 136)])
    ramp_fill(b, head, ["#0d2636", "#16445e", "#236b86", "#3c97b0", "#7fc8d0", "#bff2f5", "#ffffff"],
              f_radial(W, H, 112, 86, 130, 120), 0.58)
    inner_stroke(b, head, "#081b28", 2)
    # 吻部（前伸）
    snout = m_poly(W, H, [(62, 122), (74, 112), (96, 112), (116, 122), (110, 138), (88, 142), (68, 136)])
    ramp_fill(b, snout, ["#16445e", "#236b86", "#3c97b0", "#7fc8d0", "#bff2f5"], f_linear(W, H, 64, 134, 112, 114), 0.5)
    inner_stroke(b, snout, "#081b28", 1)
    # 下颚
    jaw = m_poly(W, H, [(90, 146), (104, 158), (126, 170), (154, 174), (178, 166), (190, 150), (176, 158),
                        (152, 160), (124, 158), (102, 148)])
    ramp_fill(b, jaw, ["#16445e", "#236b86", "#3c97b0", "#7fc8d0"], f_linear(W, H, 100, 155, 170, 172), 0.5)
    inner_stroke(b, jaw, "#081b28", 1)
    # 口
    ss(b, [(60, 128), (82, 140), (108, 146), (136, 148), (160, 146)], 2, "#081b28")
    for (tx, ty) in ((70, 136), (84, 142), (100, 146)):
        pp(b, [(tx, ty), (tx + 3, ty + 10), (tx + 6, ty + 1)], "#eefcff")
    # 眼
    ee(b, 128, 108, 14, 10, "#081b28")
    ee(b, 128, 108, 11, 7.5, "#8fe0e8")
    ee(b, 129, 108, 6, 4.5, "#e8fbff")
    ee(b, 130, 108, 2.5, 6.5, "#081b28")
    ee(b, 124, 104, 2, 1.6, "#ffffff")
    ss(b, [(110, 98), (128, 92), (148, 95), (160, 101)], 3, "#0d2636")
    ss(b, [(112, 96), (128, 91), (146, 94)], 1, "#d7f4fc")
    # 鼻孔
    ee(b, 70, 122, 3, 2, "#081b28")
    px(b, 69, 121, "#bff2f5")
    # 额星
    pp(b, star_pts(148, 86, 6, 2.5, 4), "#8fe0e8")
    px(b, 148, 86, "#ffffff")
    # 角（冰晶长角）
    for pts, wds in (([(152, 84), (172, 48), (190, 24), (202, 10)], [8, 7, 5, 2]),
                     ([(168, 82), (192, 52), (212, 30), (228, 18)], [7, 6, 4, 2]),
                     ([(162, 92), (182, 74), (198, 62)], [5, 4, 2])):
        ss(b, pts, 7, "#0a2434")
        for k in range(len(pts) - 1):
            ss(b, [pts[k], pts[k + 1]], wds[k], "#8fd0e4")
            ss(b, [(pts[k][0] - 1, pts[k][1] - 1), (pts[k + 1][0] - 1, pts[k + 1][1] - 1)], max(1, wds[k] - 4), "#e8fbff")
        ee(b, pts[-1][0], pts[-1][1], 2.5, 2.5, "#ffffff")
    # 龙须
    for pts in ([(66, 130), (42, 118), (20, 128), (6, 118)], [(70, 134), (44, 150), (22, 166), (8, 160)]):
        ss(b, pts, 2, "#8fe0e8")
        ss(b, pts, 1, "#e8fbff")
    # 颊侧冰晶鳞
    for (sx, sy) in ((174, 124), (188, 118), (164, 136), (180, 140)):
        pp(b, [(sx, sy - 4), (sx + 4, sy), (sx, sy + 4), (sx - 4, sy)], "#bff2f5")
        px(b, sx - 1, sy - 1, "#ffffff")
    # 霜息
    for (sx, sy, rx, ry) in ((42, 156, 13, 8), (26, 148, 10, 7), (32, 168, 12, 6)):
        mm = m_ell(W, H, sx, sy, rx, ry) & (bayer(H, W) < 0.55)
        blend(b, mm, "#d7f4fc", 130)
    # 冰刺（底）
    for (sx, sy, hh, w_) in ((70, 404, 20, 8), (110, 408, 14, 6), (252, 402, 22, 8), (288, 406, 15, 6), (330, 400, 18, 7)):
        mm = m_poly(W, H, [(sx - w_, sy), (sx, sy - hh), (sx + w_, sy)])
        ramp_fill(b, mm, ["#4f9fbe", "#8fd0e4", "#d7f4fc", "#ffffff"], f_linear(W, H, sx, sy, sx, sy - hh), 0.4)
        inner_stroke(b, mm, "#0a2434", 1)

    # 雪 / 灵屑
    rng = np.random.default_rng(SEED + 303)
    for _ in range(46):
        sx = int(rng.integers(8, 352))
        sy = int(rng.integers(20, 350))
        px(b, sx, sy, ["#d7f4fc", "#8fe0e8", "#ffffff", "#a681c2"][int(rng.integers(0, 4))])
    for (fx, fy) in ((46, 54), (330, 30), (338, 206), (32, 300), (236, 72), (16, 208)):
        sparkle(b, fx, fy, 2, "#e8fbff", "#ffffff")

    return beast_finish(
        b,
        glows=((190, 200, 210, 200, "#3c97b0", 55), (270, 76, 120, 120, "#8fbfdc", 46), (120, 120, 130, 120, "#8fe0e8", 34)),
        sparks=((50, 52, 4, "#e8fbff", "#ffffff"), (330, 64, 4, "#d7f4fc", "#ffffff"), (22, 240, 3, "#8fe0e8", "#ffffff"),
                (334, 260, 3, "#bff2f5", "#ffffff"), (120, 36, 3, "#d7f4fc", "#ffffff"), (250, 44, 2, "#8fe0e8", "#ffffff")),
        shadow=(180, 406, 158, 18),
    )


BEAST_PORTRAIT_FUNCS.append(beast_3)


def beast_4():
    W, H = BW, BH
    b = new_cv(W, H)

    # 星月与星屑
    moon = m_disc(W, H, 62, 66, 31) & ~m_disc(W, H, 79, 54, 29)
    ramp_fill(b, moon, ["#6b4f2a", "#9a7a3f", "#c9a457", "#ecd08a", "#fff6d8"],
              f_radial(W, H, 46, 44, 52, 52), 0.5)
    for (sx, sy, sr) in ((30, 130, 2), (120, 32, 2), (302, 54, 2), (336, 110, 2), (48, 232, 2), (318, 176, 1)):
        sparkle(b, sx, sy, sr, "#d9e0ff", "#ffffff")

    # ---- 尾（后层，毛绒尾）----
    tail, _s = path_blob([(326, 320), (348, 288), (352, 250), (338, 220), (318, 204)], [40, 34, 28, 18, 8], 10)
    ramp_fill(b, tail, ["#10162a", "#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4"],
              f_radial(W, H, 320, 210, 90, 120), 0.55)
    inner_stroke(b, tail, "#0a0f1e", 2)
    # 尾梢星芒
    sparkle(b, 318, 202, 4, "#e4ecf8", "#ffffff")
    ee(b, 318, 202, 3.5, 3.5, "#ecd08a")

    # ---- 远侧腿 ----
    far_leg = m_poly(W, H, [(132, 302), (158, 300), (164, 334), (158, 364), (154, 386), (166, 396),
                            (148, 400), (122, 398), (116, 386), (124, 362), (122, 334)])
    ramp_fill(b, far_leg, ["#0f1528", "#1a2440", "#2a3a5c", "#3f557d"], f_linear(W, H, 130, 300, 150, 398), 0.5)
    inner_stroke(b, far_leg, "#0a0f1e", 1)

    # ---- 躯干 ----
    body = m_poly(W, H, [(150, 246), (184, 222), (232, 216), (278, 226), (314, 248), (338, 280), (342, 312),
                         (328, 340), (304, 358), (276, 356), (246, 342), (212, 336), (180, 322), (154, 298), (142, 272)])
    ramp_fill(b, body, ["#10162a", "#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4", "#dbe4f5"],
              f_radial(W, H, 215, 238, 190, 150), 0.58)
    inner_stroke(b, body, "#0a0f1e", 2)
    # 背部银毛高光
    for pts in ([(176, 232), (212, 220), (252, 222), (288, 234), (316, 252)],
                [(200, 246), (230, 238), (262, 240), (292, 252)]):
        ss(b, pts, 2, "#dbe4f5")
    # 腹部阴影
    shade = body & m_poly(W, H, [(160, 320), (210, 340), (260, 350), (310, 348), (340, 310), (340, 360), (150, 360)])
    blend(b, shade, "#0a0f1e", 100)

    # ---- 颈 ----
    neck = m_poly(W, H, [(136, 164), (158, 146), (186, 146), (214, 160), (234, 190), (248, 226), (252, 262),
                         (232, 274), (206, 262), (182, 246), (160, 228), (140, 204), (128, 184)])
    ramp_fill(b, neck, ["#10162a", "#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4"],
              f_linear(W, H, 130, 160, 230, 270), 0.58)
    inner_stroke(b, neck, "#0a0f1e", 2)
    # 蓬松颈毛（尖簇）
    for pts in ([(136, 168), (108, 190), (138, 190)], [(144, 186), (110, 212), (148, 210)],
                [(158, 204), (124, 236), (166, 228)], [(180, 226), (146, 258), (190, 248)],
                [(206, 244), (180, 278), (220, 266)], [(230, 256), (216, 292), (246, 276)]):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, ["#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4"],
                  f_linear(W, H, 140, 180, 220, 270), 0.5)
        inner_stroke(b, mm, "#0a0f1e", 1)

    # ---- 近侧前腿 ----
    fore = m_poly(W, H, [(186, 296), (218, 296), (226, 322), (222, 352), (230, 378), (242, 390),
                         (236, 402), (196, 402), (184, 390), (192, 368), (186, 340), (180, 316)])
    ramp_fill(b, fore, ["#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4", "#dbe4f5"],
              f_linear(W, H, 186, 300, 218, 400), 0.55)
    inner_stroke(b, fore, "#0a0f1e", 2)
    # 爪
    for i in range(3):
        pp(b, [(198 + i * 13, 396), (200 + i * 13, 410), (211 + i * 13, 400), (206 + i * 13, 396)], "#efe6ce")
        ss(b, [(201 + i * 13, 398), (202 + i * 13, 407)], 1, "#8c8770")

    # ---- 近侧后腿 ----
    hind = m_poly(W, H, [(286, 304), (320, 304), (336, 328), (338, 356), (348, 378), (358, 390),
                         (350, 402), (308, 402), (294, 390), (292, 362), (280, 338)])
    ramp_fill(b, hind, ["#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4", "#dbe4f5"],
              f_linear(W, H, 310, 306, 320, 400), 0.55)
    inner_stroke(b, hind, "#0a0f1e", 2)
    for i in range(3):
        pp(b, [(310 + i * 13, 396), (312 + i * 13, 410), (323 + i * 13, 400), (318 + i * 13, 396)], "#efe6ce")
        ss(b, [(313 + i * 13, 398), (314 + i * 13, 407)], 1, "#8c8770")

    # ---- 头（仰首啸月，朝左上）----
    ear2 = m_poly(W, H, [(174, 92), (192, 38), (204, 88), (196, 108)])
    ramp_fill(b, ear2, ["#1c2542", "#2c3a5f", "#465a86"], f_linear(W, H, 190, 90, 196, 40), 0.5)
    inner_stroke(b, ear2, "#0a0f1e", 1)
    pp(b, [(184, 86), (193, 52), (197, 84)], "#7288b0")
    head = m_poly(W, H, [(88, 82), (100, 68), (118, 64), (138, 68), (154, 78), (170, 94), (190, 112),
                         (208, 132), (214, 154), (206, 172), (188, 184), (164, 184), (146, 172), (132, 152),
                         (120, 130), (106, 112), (94, 100)])
    ramp_fill(b, head, ["#10162a", "#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4", "#dbe4f5"],
              f_radial(W, H, 128, 88, 130, 110), 0.56)
    inner_stroke(b, head, "#0a0f1e", 2)
    # 鼻头
    ee(b, 94, 78, 7, 5.5, "#0a0f1e")
    ee(b, 92, 76, 2.4, 1.6, "#7288b0")
    # 张开的嘴（暗腔）
    mouth = m_poly(W, H, [(96, 94), (110, 98), (128, 112), (142, 130), (150, 150), (138, 144), (118, 128), (102, 110)])
    paint(b, mouth, "#070a14")
    # 下颚
    jaw = m_poly(W, H, [(104, 112), (118, 128), (138, 144), (152, 154), (150, 168), (130, 160), (110, 142), (98, 122)])
    ramp_fill(b, jaw, ["#10162a", "#1c2542", "#2c3a5f", "#465a86", "#7288b0"], f_linear(W, H, 104, 114, 150, 168), 0.5)
    inner_stroke(b, jaw, "#0a0f1e", 2)
    # 獠牙
    for (tx, ty, sx_) in ((104, 98, 1), (118, 108, 1), (132, 122, 1)):
        pp(b, [(tx, ty), (tx + 6 * sx_, ty + 16), (tx + 10, ty + 2)], "#fffbe8")
    for (tx, ty) in ((114, 136), (126, 146)):
        pp(b, [(tx, ty), (tx + 2, ty - 13), (tx + 8, ty - 1)], "#fffbe8")
    # 眼（金色，竖瞳）
    ee(b, 158, 114, 13, 9, "#0a0f1e")
    ee(b, 158, 114, 10, 6.5, "#ecd08a")
    ee(b, 159, 114, 5, 6, "#e1733d")
    ee(b, 159, 114, 2, 5.4, "#0a0f1e")
    ee(b, 153, 111, 2.5, 1.6, "#ffffff")
    ss(b, [(140, 102), (158, 98), (178, 104), (188, 114)], 3, "#0a0f1e")
    ss(b, [(144, 100), (158, 96), (174, 101)], 1, "#dbe4f5")
    # 额心大星
    pp(b, star_pts(180, 96, 10, 4.2, 4), "#ecd08a")
    pp(b, star_pts(180, 96, 6, 2.6, 4), "#fffbe8")
    px(b, 180, 96, "#ffffff")
    # 近侧耳
    ear1 = m_poly(W, H, [(138, 78), (118, 26), (160, 68), (166, 94)])
    ramp_fill(b, ear1, ["#1c2542", "#2c3a5f", "#465a86", "#7288b0"], f_linear(W, H, 140, 80, 130, 30), 0.5)
    inner_stroke(b, ear1, "#0a0f1e", 2)
    pp(b, [(140, 74), (126, 42), (152, 70)], "#7288b0")
    pp(b, [(142, 66), (134, 50), (148, 66)], "#bfe8ff")

    # ---- 星纹（毛内星野 + 星座）----
    fur_mask = body | neck | head | fore | hind | tail
    rng = np.random.default_rng(SEED + 404)
    for _ in range(72):
        sx = int(rng.integers(100, 345))
        sy = int(rng.integers(60, 400))
        if fur_mask[sy, sx] and (b[sy, sx, 3] > 0):
            px(b, sx, sy, ["#ffffff", "#bfe8ff", "#ecd08a", "#d9e0ff"][int(rng.integers(0, 4))], 255)
    const = [(186, 250), (214, 270), (244, 280), (274, 296), (300, 318)]
    for j in range(len(const) - 1):
        ss(b, [const[j], const[j + 1]], 1, "#8c8ad8")
    for (sx, sy) in const:
        sparkle(b, sx, sy, 2, "#d9e0ff", "#ffffff")
    # 肩部星环
    ss(b, arc_pts(232, 268, 24, 24, 200, 340, 18), 1, "#ecd08a")
    ss(b, arc_pts(232, 268, 28, 28, 210, 330, 18), 1, "#9b94ef")
    # 毛上的银蓝亮丝
    for pts in ([(200, 260), (230, 272), (260, 290)], [(250, 246), (280, 258), (304, 276)],
                [(150, 250), (172, 260), (190, 276)], [(250, 310), (280, 326), (310, 334)]):
        ss(b, pts, 1, "#a5b4d4")

    # ---- 岩石基座 ----
    rock = m_poly(W, H, [(30, 400), (56, 384), (96, 382), (126, 394), (170, 400), (218, 398), (262, 390),
                         (304, 392), (336, 402), (330, 414), (270, 418), (186, 420), (106, 418), (42, 412)])
    ramp_fill(b, rock, ["#0b111f", "#141d32", "#1f2c48", "#30405e", "#40537a"],
              f_linear(W, H, 180, 382, 180, 420), 0.5)
    inner_stroke(b, rock, "#070b14", 1)
    for (sx, sy) in ((64, 400), (120, 400), (230, 402), (300, 400)):
        pp(b, star_pts(sx, sy, 5, 2, 4), "#9b94ef")
        px(b, sx, sy, "#ffffff")

    return beast_finish(
        b,
        glows=((190, 250, 210, 210, "#465a86", 52), (70, 66, 110, 110, "#c9a457", 46), (270, 140, 130, 150, "#9b94ef", 40)),
        sparks=((40, 62, 4, "#fff6d8", "#ffffff"), (322, 72, 4, "#d9e0ff", "#ffffff"), (38, 250, 3, "#9b94ef", "#ffffff"),
                (338, 188, 3, "#d9e0ff", "#ffffff"), (112, 30, 3, "#bfe8ff", "#ffffff"), (206, 44, 2, "#ecd08a", "#ffffff")),
        shadow=(180, 406, 160, 18),
    )


BEAST_PORTRAIT_FUNCS.append(beast_4)


def beast_5():
    W, H = BW, BH
    b = new_cv(W, H)

    # 太虚星环
    ring = m_disc(W, H, 180, 200, 132) & ~m_disc(W, H, 180, 200, 125)
    ramp_fill(b, ring, ["#241a44", "#44315f", "#6f4c91", "#a681c2", "#d9a8ef"],
              f_radial(W, H, 120, 100, 230, 230), 0.55)
    inner_stroke(b, m_disc(W, H, 180, 200, 132), "#120e20", 1)
    inner_stroke(b, m_disc(W, H, 180, 200, 125), "#120e20", 1)
    for a in range(0, 360, 20):
        ar = math.radians(a)
        px(b, 180 + 128.5 * math.cos(ar), 200 + 128.5 * math.sin(ar), "#f4e2ff")
    # 内层虚环
    ss(b, arc_pts(180, 200, 106, 106, 205, 335, 30), 2, "#a681c2")
    ss(b, arc_pts(180, 200, 102, 102, 25, 155, 30), 1, "#6f4c91")
    ss(b, arc_pts(180, 200, 94, 94, 280, 380, 20), 1, "#d9a8ef")

    # 背后浮剑（左 / 右）
    for (bx, by, tipx, tipy, ww) in ((70, 232, 58, 104, 16), (306, 238, 318, 120, 18), (116, 300, 104, 200, 13)):
        dx, dy = tipx - bx, tipy - by
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        vx, vy = -uy, ux
        pts = [(bx + vx * ww / 2, by + vy * ww / 2), (bx + ux * L * 0.7 + vx * ww * 0.42, by + uy * L * 0.7 + vy * ww * 0.42),
               (tipx, tipy), (bx + ux * L * 0.7 - vx * ww * 0.42, by + uy * L * 0.7 - vy * ww * 0.42),
               (bx - vx * ww / 2, by - vy * ww / 2)]
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, ["#2a1e4a", "#44315f", "#6f4c91", "#a681c2", "#d9a8ef", "#f4e2ff"],
                  f_linear(W, H, bx - 10, by, tipx, tipy), 0.5)
        inner_stroke(b, mm, "#1b1430", 1)
        ss(b, [(bx, by), (tipx, tipy)], 1, "#f4e2ff")
        gm = m_rect(W, H, bx - ww * 0.7, by - 5, bx + ww * 0.7, by + 5)
        paint(b, gm, "#c9a457")
        inner_stroke(b, gm, "#5a3d28", 1)
        ss(b, [(bx, by + 5), (bx, by + 30)], 4, "#44315f")

    # 后发 / 飘带
    for pts in ([(162, 92), (130, 112), (108, 152), (98, 200), (86, 244)], [(198, 92), (232, 112), (252, 154), (262, 202), (274, 242)],
                [(150, 108), (122, 144), (116, 190)], [(212, 108), (240, 144), (246, 192)]):
        ss(b, pts, 8, "#241a44")
        ss(b, pts, 5, "#44315f")
        ss(b, pts, 2, "#6f4c91")

    # ---- 长袍 ----
    robe = m_poly(W, H, [(140, 148), (158, 138), (180, 150), (202, 138), (222, 148), (238, 168), (246, 196), (260, 226),
            (268, 262), (282, 302), (298, 344), (306, 374), (284, 368), (276, 392), (256, 372), (246, 400),
            (226, 374), (214, 404), (198, 378), (180, 406), (164, 380), (148, 402), (132, 374), (112, 392),
            (106, 360), (88, 366), (104, 318), (110, 286), (114, 250), (124, 214), (132, 178)])
    ramp_fill(b, robe, ["#1b1430", "#2a1e4a", "#44315f", "#5b4480", "#6f4c91", "#8c6fc0", "#a681c2"],
              f_radial(W, H, 150, 190, 200, 250), 0.58)
    inner_stroke(b, robe, "#120e20", 2)
    # 长袍明暗
    ss(b, [(124, 214), (114, 250), (110, 286), (104, 318)], 2, "#8c6fc0")
    ss(b, [(238, 168), (246, 196), (260, 226), (268, 262)], 2, "#8c6fc0")
    # 中襟
    lap = m_poly(W, H, [(164, 148), (180, 176), (196, 148), (206, 200), (196, 270), (186, 330), (180, 388),
                        (174, 330), (164, 270), (154, 200)])
    ramp_fill(b, lap, ["#2a1e4a", "#44315f", "#6f4c91", "#a681c2"],
              f_linear(W, H, 180, 150, 180, 390), 0.55)
    inner_stroke(b, lap, "#120e20", 1)
    # 交领白边
    ss(b, [(158, 142), (180, 177), (202, 142)], 5, "#f4e2ff")
    ss(b, [(162, 143), (180, 170), (198, 143)], 2, "#c9a457")
    # 腰带
    belt = m_rect(W, H, 146, 234, 218, 248)
    ramp_fill(b, belt, ["#5a3d28", "#9a7a3f", "#c9a457", "#ecd08a"], f_linear(W, H, 146, 234, 146, 248), 0.5)
    inner_stroke(b, belt, "#2a1d15", 1)
    ee(b, 180, 241, 11, 8, "#1b1430")
    ee(b, 180, 241, 8, 5.5, "#6f4c91")
    pp(b, star_pts(180, 241, 6, 2.4, 4), "#8fe0e8")
    px(b, 180, 241, "#ffffff")
    # 袍上云纹
    for (cx, cy, rr_, a0_) in ((136, 298, 16, 200), (232, 300, 16, 340), (152, 340, 12, 250), (216, 344, 12, 300)):
        ss(b, arc_pts(cx, cy, rr_, rr_, a0_, a0_ + 150, 14), 2, "#a681c2")
        ss(b, arc_pts(cx, cy, rr_ * 0.55, rr_ * 0.55, a0_ + 40, a0_ + 190, 12), 1, "#d9a8ef")
    # 衣摆金边
    for pts in ([(104, 318), (106, 360), (110, 390)], [(256, 372), (276, 392), (284, 368)], [(214, 404), (226, 374)]):
        ss(b, pts, 1, "#ecd08a")

    # ---- 肩甲 ----
    for sign, pts in ((-1, [(126, 158), (142, 146), (160, 144), (158, 174), (146, 202), (124, 200), (112, 180)]),
                       (1, [(234, 158), (218, 146), (200, 144), (202, 174), (214, 202), (236, 200), (248, 180)])):
        mm = m_poly(W, H, pts)
        ramp_fill(b, mm, ["#1b1430", "#2a1e4a", "#44315f", "#6f4c91", "#a681c2", "#d9a8ef"],
                  f_linear(W, H, 180 + sign * 60, 150, 180 + sign * 70, 200), 0.5)
        inner_stroke(b, mm, "#120e20", 2)
        # 肩甲金纹
        ss(b, [(180 + sign * 52, 164), (180 + sign * 44, 182), (180 + sign * 48, 196)], 1, "#ecd08a")
        ee(b, 180 + sign * 38, 172, 2.4, 2.4, "#8fe0e8")

    # ---- 左臂：掐诀 ----
    armL = m_stroke(W, H, [(134, 190), (116, 216), (106, 236), (114, 252)], 22)
    ramp_fill(b, armL, ["#1b1430", "#2a1e4a", "#44315f", "#6f4c91", "#a681c2"], f_linear(W, H, 130, 190, 110, 250), 0.5)
    inner_stroke(b, armL, "#120e20", 1)
    ee(b, 117, 256, 10, 9, "#d9a8ef")
    inner_stroke(b, m_ell(W, H, 117, 256, 10, 9), "#44315f", 1)
    ss(b, [(110, 250), (102, 240)], 3, "#f4e2ff")
    ss(b, [(114, 250), (108, 236)], 3, "#f4e2ff")

    # ---- 头 / 面 / 冠 ----
    face = m_poly(W, H, [(160, 110), (163, 86), (180, 74), (198, 86), (202, 110), (198, 132), (180, 148), (164, 132)])
    ramp_fill(b, face, ["#a681c2", "#d9a8ef", "#f4e2ff", "#ffffff"], f_radial(W, H, 172, 92, 40, 50), 0.5)
    inner_stroke(b, face, "#1b1430", 2)
    # 眼（燃光）
    for ex in (170, 190):
        ee(b, ex, 108, 5.5, 3.6, "#1b1430")
        ee(b, ex, 108, 4.2, 2.4, "#8fe0e8")
        ee(b, ex, 108, 2.0, 1.2, "#ffffff")
    ss(b, [(163, 99), (171, 97), (177, 100)], 1, "#6f4c91")
    ss(b, [(183, 100), (189, 97), (197, 99)], 1, "#6f4c91")
    ss(b, [(177, 130), (180, 132), (183, 130)], 1, "#6f4c91")
    # 额星
    pp(b, star_pts(180, 88, 5, 2, 4), "#8fe0e8")
    px(b, 180, 88, "#ffffff")
    # 发鬓
    for pts in ([(160, 92), (148, 116), (142, 148)], [(200, 92), (212, 116), (218, 148)]):
        ss(b, pts, 7, "#2a1e4a")
        ss(b, pts, 4, "#6f4c91")
        ss(b, pts, 1, "#a681c2")
    # 冠
    crown = m_poly(W, H, [(154, 84), (144, 48), (164, 66), (180, 32), (196, 66), (216, 48), (206, 84), (180, 94)])
    ramp_fill(b, crown, ["#5a3d28", "#9a7a3f", "#c9a457", "#ecd08a", "#fff3c0"], f_linear(W, H, 180, 32, 180, 94), 0.5)
    inner_stroke(b, crown, "#2a1d15", 2)
    pp(b, star_pts(180, 70, 8, 3.4, 4), "#8fe0e8")
    px(b, 180, 70, "#ffffff")
    ee(b, 164, 76, 2.2, 2.2, "#d9a8ef")
    ee(b, 196, 76, 2.2, 2.2, "#d9a8ef")
    # 发冠两侧垂饰
    for sign in (-1, 1):
        ss(b, [(180 + sign * 27, 82), (180 + sign * 34, 104), (180 + sign * 32, 126)], 2, "#ecd08a")
        ee(b, 180 + sign * 32, 129, 3.2, 5, "#d9a8ef")

    # ---- 右臂 & 巨剑 ----
    armR = m_stroke(W, H, [(226, 190), (248, 214), (262, 238), (270, 252)], 22)
    ramp_fill(b, armR, ["#1b1430", "#2a1e4a", "#44315f", "#6f4c91", "#a681c2"], f_linear(W, H, 226, 188, 270, 254), 0.5)
    inner_stroke(b, armR, "#120e20", 1)

    draw_sword(b, (274, 250), (326, 38), 18,
               ["#2a1e4a", "#44315f", "#6f4c91", "#a681c2", "#d9a8ef", "#f4e2ff"],
               guard_len=22, guard_thick=4.5, grip_len=24, grip_w=5.0,
               guard_ramp=("#5a3d28", "#9a7a3f", "#c9a457", "#ecd08a"),
               grip_ramp=("#1b1430", "#2a1e4a", "#44315f"), tassel="#d9a8ef", tassel_len=20)
    # 握剑的手
    ee(b, 271, 250, 9, 8, "#d9a8ef")
    inner_stroke(b, m_ell(W, H, 271, 250, 9, 8), "#44315f", 1)
    for yy in (244, 249, 254):
        ss(b, [(263, yy), (277, yy + 1)], 1, "#a681c2")
    # 剑光
    for (x0, y0, x1, y1) in ((336, 96, 350, 60), (318, 84, 336, 58), (342, 140, 352, 120)):
        ss(b, [(x0, y0), (x1, y1)], 1, "#f4e2ff")

    # 漂浮灵片
    for (sx, sy, r_) in ((58, 300, 7), (316, 302, 6), (100, 100, 5), (270, 92, 5), (40, 176, 5), (322, 190, 6)):
        mm = m_poly(W, H, star_pts(sx, sy, r_, r_ * 0.42, 4))
        ramp_fill(b, mm, ["#44315f", "#a681c2", "#d9a8ef", "#f4e2ff"], f_radial(W, H, sx - 2, sy - 2, r_ * 2, r_ * 2), 0.4)
        inner_stroke(b, mm, "#241a44", 1)
    # 灵光星点
    rng = np.random.default_rng(SEED + 505)
    for _ in range(46):
        sx = int(rng.integers(18, 345))
        sy = int(rng.integers(20, 400))
        px(b, sx, sy, ["#d9a8ef", "#f4e2ff", "#8fe0e8", "#ecd08a"][int(rng.integers(0, 4))])
    # 底部灵雾
    for (cx, cy, rx, ry) in ((110, 380, 70, 20), (250, 384, 70, 18), (180, 400, 100, 18)):
        mm = m_ell(W, H, cx, cy, rx, ry) & (bayer(H, W) < 0.42)
        blend(b, mm, "#a681c2", 120)

    return beast_finish(
        b,
        glows=((180, 200, 220, 220, "#6f4c91", 60), (180, 110, 130, 130, "#d9a8ef", 40), (304, 100, 130, 130, "#a681c2", 44)),
        sparks=((42, 112, 4, "#f4e2ff", "#ffffff"), (334, 46, 4, "#f4e2ff", "#ffffff"), (26, 250, 3, "#d9a8ef", "#ffffff"),
                (342, 260, 3, "#8fe0e8", "#ffffff"), (146, 28, 3, "#ecd08a", "#ffffff"), (222, 34, 2, "#d9a8ef", "#ffffff"),
                (90, 352, 2, "#a681c2", "#ffffff")),
        shadow=(180, 404, 148, 18),
    )


BEAST_PORTRAIT_FUNCS.append(beast_5)


# ============================================================================
# 灵兽头像 5（96x96）：与立绘同主题的正面特写，填满画框
# ============================================================================
def mir(pts, cx=48):
    return [(2 * cx - x, y) for x, y in pts]


def face_finish(b, glows=(), sparks=(), ink=INK):
    outline(b, ink, 2, eight=False)
    cv = new_cv(96, 96)
    for g in glows:
        glow(cv, g[0], g[1], g[2], g[3], g[4], peak=(g[5] if len(g) > 5 else 90),
             power=(g[6] if len(g) > 6 else 2.0), levels=5)
    cv = comp(cv, b)
    for sp in sparks:
        sparkle(cv, sp[0], sp[1], sp[2], sp[3] if len(sp) > 3 else "#ecd08a", sp[4] if len(sp) > 4 else "#fffbe8")
    return cv


def face_1():
    W = H = 96
    b = new_cv(W, H)
    # 鹿角（左右）
    for sign in (-1, 1):
        def mp(pts):
            return [(48 + sign * (x - 48), y) for x, y in pts]

        draw_antler(b, mp([(34, 30), (27, 18), (19, 9), (11, 3)]), [5, 4, 3, 2])
        draw_antler(b, mp([(28, 20), (14, 16), (4, 12)]), [3, 3, 2])
        draw_antler(b, mp([(22, 12), (24, 4), (28, 0)]), [3, 2, 1])
    # 耳朵
    for sign in (-1, 1):
        ear = m_poly(W, H, [(48 + sign * 26, 32), (48 + sign * 42, 12), (48 + sign * 34, 34)])
        ramp_fill(b, ear, ["#6f8a7c", "#b8c2b6", "#efe6ce"], f_linear(W, H, 48 + sign * 30, 30, 48 + sign * 38, 14), 0.5)
        inner_stroke(b, ear, "#2f463f", 1)
    # 脸
    head = m_ell(W, H, 48, 54, 29, 30) | m_poly(W, H, [(26, 66), (36, 78), (48, 84), (60, 78), (70, 66), (62, 84), (48, 92), (34, 84)])
    ramp_fill(b, head, ["#4b625c", "#6f8a7c", "#8fa595", "#b8c2b6", "#d9d2bd", "#efe6ce", "#fffbe8"],
              f_radial(W, H, 38, 40, 56, 58), 0.55)
    inner_stroke(b, head, "#2f463f", 2)
    # 额上叶纹
    pp(b, star_pts(48, 34, 6, 2.5, 4), "#4b9a7e")
    px(b, 48, 34, "#d4f5df")
    ss(b, [(48, 38), (48, 28)], 2, "#4b9a7e")
    # 眼
    for sign in (-1, 1):
        ex = 48 + sign * 14
        ee(b, ex, 52, 8, 7, "#1c2a26")
        ee(b, ex, 52, 6, 5, "#8fe0e8")
        ee(b, ex, 52, 2, 4, "#1c2a26")
        ee(b, ex - sign * 2, 50, 1.8, 1.5, "#ffffff")
        ss(b, [(ex - sign * 8, 44), (ex, 42), (ex + sign * 8, 45)], 2, "#2f463f")
    # 吻部
    muzzle = m_ell(W, H, 48, 70, 14, 12)
    ramp_fill(b, muzzle, ["#8fa595", "#b8c2b6", "#efe6ce", "#fffbe8"], f_radial(W, H, 48, 63, 20, 20), 0.5)
    inner_stroke(b, muzzle, "#4b625c", 1)
    # 鼻
    nose = m_poly(W, H, [(42, 64), (54, 64), (52, 70), (48, 73), (44, 70)])
    paint(b, nose, "#2a1d15")
    px(b, 45, 65, "#8fa595")
    px(b, 51, 65, "#8fa595")
    # 嘴
    ss(b, [(48, 73), (48, 78)], 1, "#2f463f")
    ss(b, [(43, 77), (48, 79), (53, 77)], 1, "#2f463f")
    # 颊边叶
    for sign in (-1, 1):
        bg_leaf(b, 48 + sign * 27, 68, 90 + sign * 50, 13, 4)
    # 眼上灵光
    for sign in (-1, 1):
        px(b, 48 + sign * 16, 44, "#d4f5df")
    return face_finish(b, glows=((48, 52, 52, 50, "#4b9a7e", 60), (48, 20, 30, 30, "#ecd08a", 40)),
                       sparks=((12, 12, 3, "#d4f5df", "#ffffff"), (84, 12, 3, "#ecd08a", "#ffffff"), (8, 70, 2, "#87c7a6", "#ffffff"),
                               (88, 72, 2, "#d4f5df", "#ffffff")))


def face_2():
    W = H = 96
    b = new_cv(W, H)
    # 火焰冠
    for (x0, y0, x1, y1, w) in ((24, 34, 16, 4, 12), (36, 30, 32, 2, 14), (48, 28, 48, 0, 16), (60, 30, 64, 2, 14), (72, 34, 80, 4, 12)):
        flame_blade(b, x0, y0, x1, y1, w, "#8f2a1a", "#e1733d", "#ffd88a", bend=(x1 - 48) * 0.1)
    # 脸
    head = m_ell(W, H, 48, 58, 31, 27) | m_poly(W, H, [(17, 58), (24, 42), (38, 34), (58, 34), (72, 42), (79, 58),
                                                        (76, 76), (62, 86), (34, 86), (20, 76)])
    ramp_fill(b, head, ["#4a1410", "#7a2419", "#a83a22", "#d35a2e", "#e1733d", "#f2a451", "#ffd88a"],
              f_radial(W, H, 40, 40, 58, 56), 0.55)
    inner_stroke(b, head, "#2a0c0a", 2)
    # 颊鳞
    for sign in (-1, 1):
        for k in range(3):
            sx = 48 + sign * (22 + k * 5)
            sy = 70 + k * 4
            pp(b, [(sx, sy - 3), (sx + sign * 4, sy), (sx, sy + 3), (sx - sign * 4, sy)], "#f2a451")
            px(b, sx - 1, sy - 1, "#ffd88a")
    # 眼（金瞳竖瞳，斜挑）
    for sign in (-1, 1):
        ex = 48 + sign * 15
        ee(b, ex, 50, 10, 8, "#2a0c0a")
        ee(b, ex, 50, 8, 6, "#ecd08a")
        ee(b, ex, 51, 4.5, 5.5, "#f2a451")
        ee(b, ex, 51, 2, 5, "#1a0a08")
        ee(b, ex - sign * 2, 48, 2.2, 1.6, "#ffffff")
        ss(b, [(ex - sign * 10, 43), (ex, 39), (ex + sign * 10, 42)], 2, "#4a1410")
        ss(b, [(ex - sign * 8, 42), (ex, 38), (ex + sign * 8, 41)], 1, "#ffd88a")
    # 鼻 / 吻
    ee(b, 48, 63, 30, 18, "#e1733d", 255) if False else None
    snout = m_ell(W, H, 48, 68, 20, 15)
    ramp_fill(b, snout, ["#d35a2e", "#e1733d", "#f2a451", "#ffd88a"], f_radial(W, H, 44, 62, 30, 26), 0.55)
    for sign in (-1, 1):
        ee(b, 48 + sign * 9, 64, 3.5, 2.5, "#2a0c0a")
        px(b, 48 + sign * 9 - 1, 63, "#ffd88a")
    # 嘴 + 牙
    ss(b, [(24, 75), (38, 85), (48, 86), (58, 85), (72, 75)], 2, "#2a0c0a")
    for sign in (-1, 1):
        pp(b, [(48 + sign * 14, 82), (48 + sign * 18, 94), (48 + sign * 22, 80)], "#fff8e6")
    pp(b, [(43, 84), (48, 93), (53, 84)], "#fff8e6")
    # 额火纹
    fp = m_poly(W, H, [(48, 32), (52, 40), (48, 46), (44, 40)])
    paint(b, fp, "#ecd08a")
    px(b, 48, 40, "#ffffff")
    return face_finish(b, glows=((48, 56, 54, 52, "#e1733d", 66), (48, 14, 30, 24, "#f2a451", 46)),
                       sparks=((10, 30, 3, "#ffd88a", "#ffffff"), (86, 30, 3, "#f2a451", "#ffffff"), (14, 80, 2, "#ecd08a", "#ffffff"),
                               (82, 80, 2, "#ffd88a", "#ffffff")))


def face_3():
    W = H = 96
    b = new_cv(W, H)
    # 冰鬃（两侧）
    for sign in (-1, 1):
        for k in range(3):
            mm = m_poly(W, H, [(48 + sign * 28, 34 + k * 10), (48 + sign * 47, 22 + k * 16), (48 + sign * 38, 46 + k * 12)])
            ramp_fill(b, mm, ["#1d4b63", "#2f7a9a", "#63b2cc", "#a5dff0", "#e8fbff"],
                      f_linear(W, H, 48 + sign * 28, 34, 48 + sign * 46, 30 + k * 14), 0.5)
            inner_stroke(b, mm, "#0a2434", 1)
    # 角
    for sign in (-1, 1):
        pts = [(48 + sign * 14, 26), (48 + sign * 26, 14), (48 + sign * 36, 4), (48 + sign * 40, 0)]
        ss(b, pts, 6, "#0a2434")
        ss(b, pts, 4, "#8fd0e4")
        ss(b, [(x - 1, y - 1) for x, y in pts], 1, "#e8fbff")
    # 头
    head = m_poly(W, H, [(48, 20), (68, 28), (80, 46), (78, 64), (68, 78), (48, 90), (28, 78), (18, 64), (16, 46), (28, 28)])
    ramp_fill(b, head, ["#0d2636", "#16445e", "#236b86", "#3c97b0", "#7fc8d0", "#bff2f5", "#ffffff"],
              f_radial(W, H, 40, 38, 60, 60), 0.56)
    inner_stroke(b, head, "#081b28", 2)
    # 额星
    pp(b, star_pts(48, 34, 6, 2.5, 4), "#8fe0e8")
    px(b, 48, 34, "#ffffff")
    # 眼
    for sign in (-1, 1):
        ex = 48 + sign * 15
        ee(b, ex, 50, 9, 6, "#081b28")
        ee(b, ex, 50, 7, 3.8, "#8fe0e8")
        ee(b, ex, 50, 6, 1.6, "#e8fbff")
        ee(b, ex, 50, 2.4, 4.5, "#081b28")
        ee(b, ex - sign * 3, 48, 1.5, 1.2, "#ffffff")
        ss(b, [(ex - sign * 10, 42), (ex, 39), (ex + sign * 10, 42)], 2, "#081b28")
    # 吻
    snout = m_ell(W, H, 48, 68, 18, 14)
    ramp_fill(b, snout, ["#16445e", "#236b86", "#3c97b0", "#7fc8d0", "#bff2f5"], f_radial(W, H, 44, 60, 30, 28), 0.55)
    inner_stroke(b, snout, "#081b28", 1)
    for sign in (-1, 1):
        ee(b, 48 + sign * 7, 64, 3, 2.2, "#081b28")
        px(b, 48 + sign * 7 - 1, 63, "#bff2f5")
    # 嘴与獠牙
    ss(b, [(29, 74), (40, 82), (48, 84), (56, 82), (67, 74)], 2, "#081b28")
    for sign in (-1, 1):
        pp(b, [(48 + sign * 12, 79), (48 + sign * 15, 91), (48 + sign * 19, 77)], "#eefcff")
    # 龙须
    for sign in (-1, 1):
        ss(b, [(48 + sign * 20, 70), (48 + sign * 34, 68), (48 + sign * 46, 74), (48 + sign * 49, 82)], 2, "#8fe0e8")
        ss(b, [(48 + sign * 18, 74), (48 + sign * 30, 80), (48 + sign * 38, 90)], 1, "#bff2f5")
    # 颊冰鳞
    for sign in (-1, 1):
        for k in range(2):
            sx = 48 + sign * (24 + k * 5)
            sy = 58 + k * 7
            pp(b, [(sx, sy - 3), (sx + 3 * sign, sy), (sx, sy + 3), (sx - 3 * sign, sy)], "#bff2f5")
            px(b, sx - 1, sy - 1, "#ffffff")
    return face_finish(b, glows=((48, 54, 52, 52, "#3c97b0", 64), (48, 16, 28, 26, "#8ccbe8", 44)),
                       sparks=((8, 14, 3, "#e8fbff", "#ffffff"), (88, 14, 3, "#d7f4fc", "#ffffff"), (6, 60, 2, "#8fe0e8", "#ffffff"),
                               (90, 60, 2, "#bfe8ff", "#ffffff")))


def face_4():
    W = H = 96
    b = new_cv(W, H)
    # 耳朵
    for sign in (-1, 1):
        ear = m_poly(W, H, [(48 + sign * 22, 42), (48 + sign * 30, 8), (48 + sign * 42, 34)])
        ramp_fill(b, ear, ["#1c2542", "#2c3a5f", "#465a86", "#7288b0"],
                  f_linear(W, H, 48 + sign * 30, 40, 48 + sign * 30, 10), 0.5)
        inner_stroke(b, ear, "#0a0f1e", 2)
        pp(b, [(48 + sign * 24, 40), (48 + sign * 30, 16), (48 + sign * 36, 38)], "#7288b0")
        pp(b, [(48 + sign * 28, 36), (48 + sign * 30, 24), (48 + sign * 33, 36)], "#bfe8ff")
    # 脸颊毛簇
    for sign in (-1, 1):
        for k, (yy, xx) in enumerate(((60, 20), (70, 16), (80, 22))):
            mm = m_poly(W, H, [(48 + sign * 28, yy - 4), (48 + sign * xx, yy + 2), (48 + sign * 30, yy + 8)])
            paint(b, mm, "#2c3a5f")
    # 头
    head = m_ell(W, H, 48, 54, 31, 31) | m_poly(W, H, [(32, 66), (64, 66), (60, 82), (48, 90), (36, 82)])
    ramp_fill(b, head, ["#10162a", "#1c2542", "#2c3a5f", "#465a86", "#7288b0", "#a5b4d4", "#dbe4f5"],
              f_radial(W, H, 40, 40, 58, 58), 0.55)
    inner_stroke(b, head, "#0a0f1e", 2)
    # 额星
    pp(b, star_pts(48, 32, 7, 2.8, 4), "#ecd08a")
    pp(b, star_pts(48, 32, 4, 1.8, 4), "#fffbe8")
    px(b, 48, 32, "#ffffff")
    # 眼
    for sign in (-1, 1):
        ex = 48 + sign * 15
        ee(b, ex, 50, 10, 7, "#0a0f1e")
        ee(b, ex, 50, 8, 5, "#ecd08a")
        ee(b, ex, 50, 4.5, 4, "#e1733d")
        ee(b, ex, 50, 1.8, 4.5, "#0a0f1e")
        ee(b, ex - sign * 2, 48, 1.7, 1.2, "#ffffff")
        ss(b, [(ex - sign * 10, 42), (ex, 39), (ex + sign * 10, 43)], 2, "#0a0f1e")
    # 吻部
    muzzle = m_ell(W, H, 48, 70, 16, 13)
    ramp_fill(b, muzzle, ["#465a86", "#7288b0", "#a5b4d4", "#dbe4f5"], f_radial(W, H, 48, 62, 24, 24), 0.5)
    inner_stroke(b, muzzle, "#1c2542", 1)
    # 鼻
    nose = m_poly(W, H, [(41, 68), (55, 68), (51, 76), (48, 78), (45, 76)])
    paint(b, nose, "#0a0f1e")
    px(b, 43, 69, "#7288b0")
    px(b, 53, 69, "#7288b0")
    # 嘴
    ss(b, [(48, 78), (48, 82)], 1, "#0a0f1e")
    ss(b, [(41, 82), (48, 85), (55, 82)], 1, "#0a0f1e")
    for sign in (-1, 1):
        pp(b, [(48 + sign * 4, 83), (48 + sign * 4, 89), (48 + sign * 7, 83)], "#fffbe8")
    # 星点
    for (sx, sy) in ((30, 62), (66, 62), (34, 70), (62, 70), (48, 24)):
        px(b, sx, sy, "#bfe8ff")
    return face_finish(b, glows=((48, 52, 52, 52, "#465a86", 60), (48, 34, 28, 28, "#ecd08a", 38)),
                       sparks=((8, 10, 3, "#d9e0ff", "#ffffff"), (88, 10, 3, "#ecd08a", "#ffffff"), (6, 70, 2, "#9b94ef", "#ffffff"),
                               (90, 70, 2, "#bfe8ff", "#ffffff")))


def face_5():
    W = H = 96
    b = new_cv(W, H)
    # 后发
    for sign in (-1, 1):
        ss(b, [(48 + sign * 22, 38), (48 + sign * 34, 48), (48 + sign * 40, 66), (48 + sign * 38, 88)], 9, "#241a44")
        ss(b, [(48 + sign * 22, 38), (48 + sign * 34, 48), (48 + sign * 40, 66), (48 + sign * 38, 88)], 5, "#44315f")
        ss(b, [(48 + sign * 24, 40), (48 + sign * 35, 50), (48 + sign * 40, 67)], 1, "#6f4c91")
    # 肩 / 领
    collar = m_poly(W, H, [(2, 88), (20, 72), (34, 74), (48, 90), (62, 74), (76, 72), (94, 88), (90, 96), (6, 96)])
    ramp_fill(b, collar, ["#1b1430", "#2a1e4a", "#44315f", "#6f4c91", "#a681c2"],
              f_linear(W, H, 48, 72, 48, 96), 0.5)
    inner_stroke(b, collar, "#120e20", 2)
    ss(b, [(20, 74), (36, 88), (48, 92), (60, 88), (76, 74)], 2, "#ecd08a")
    ee(b, 48, 90, 4, 4, "#8fe0e8")
    px(b, 48, 90, "#ffffff")
    # 面
    face = m_poly(W, H, [(28, 42), (34, 26), (48, 20), (62, 26), (68, 42), (66, 60), (56, 74), (48, 80), (40, 74), (30, 60)])
    ramp_fill(b, face, ["#a681c2", "#d9a8ef", "#f4e2ff", "#ffffff"], f_radial(W, H, 42, 34, 44, 48), 0.5)
    inner_stroke(b, face, "#1b1430", 2)
    # 眼（燃光）
    for sign in (-1, 1):
        ex = 48 + sign * 13
        ee(b, ex, 47, 8, 4.5, "#1b1430")
        ee(b, ex, 47, 6.5, 2.8, "#8fe0e8")
        ee(b, ex, 47, 3.2, 1.5, "#ffffff")
        ss(b, [(ex - sign * 9, 40), (ex, 37), (ex + sign * 9, 40)], 2, "#6f4c91")
    # 额星
    pp(b, star_pts(48, 30, 5.5, 2.2, 4), "#8fe0e8")
    px(b, 48, 30, "#ffffff")
    # 嘴
    ss(b, [(44, 65), (48, 67), (52, 65)], 1, "#6f4c91")
    # 冠
    crown = m_poly(W, H, [(18, 36), (22, 12), (34, 26), (48, 2), (62, 26), (74, 12), (78, 36), (48, 44)])
    ramp_fill(b, crown, ["#5a3d28", "#9a7a3f", "#c9a457", "#ecd08a", "#fff3c0"], f_linear(W, H, 48, 2, 48, 44), 0.5)
    inner_stroke(b, crown, "#2a1d15", 2)
    pp(b, star_pts(48, 34, 5, 2, 4), "#8fe0e8")
    px(b, 48, 34, "#ffffff")
    # 冠侧垂饰
    for sign in (-1, 1):
        ss(b, [(48 + sign * 27, 36), (48 + sign * 34, 50), (48 + sign * 33, 62)], 2, "#ecd08a")
        ee(b, 48 + sign * 33, 65, 3, 4.5, "#d9a8ef")
    # 飘浮小星
    for (sx, sy) in ((8, 36), (88, 36), (10, 62), (86, 62)):
        sparkle(b, sx, sy, 1, "#d9a8ef", "#ffffff")
    return face_finish(b, glows=((48, 50, 52, 52, "#6f4c91", 62), (48, 30, 30, 30, "#d9a8ef", 36)),
                       sparks=((8, 20, 2, "#f4e2ff", "#ffffff"), (88, 20, 2, "#d9a8ef", "#ffffff"), (6, 80, 2, "#8fe0e8", "#ffffff"),
                               (90, 80, 2, "#ecd08a", "#ffffff")))


FACE_FUNCS = [face_1, face_2, face_3, face_4, face_5]


def build_faces():
    ENEMY_DIR.mkdir(parents=True, exist_ok=True)
    for i, fn in enumerate(FACE_FUNCS, 1):
        save_rgba(fn(), ENEMY_DIR / f"beast_{i}_face.png")
        print(f"[face] beast_{i} face")


# ============================================================================
# 联系表 docs/art_expansion_preview.png（1600 宽，暗底）
# ============================================================================
MIN_DEFS = [("tiemeng", "铁矿石"), ("chitong", "赤铜矿"), ("xuantie", "玄铁矿"), ("hanyin", "寒银矿"),
            ("lingyu", "灵玉原石"), ("xingyun", "星陨铁"), ("longlin", "龙鳞石")]
EQ_DEFS = [("eq_qingfeng", "青锋剑"), ("eq_chitong", "赤铜重剑"), ("eq_xuantie", "玄铁软甲"), ("eq_hanyin", "寒银护心镜"),
           ("eq_xingyun", "星陨剑"), ("eq_lingyu", "灵玉坠"), ("eq_longlin", "龙鳞甲"), ("eq_zhaodan", "照胆珠")]
TOOL_DEFS = [("tool_hammer", "百炼锤"), ("tool_grind", "灵药碾"), ("tool_compass", "寻宝罗盘"), ("tool_ledger", "商贾算盘")]
COS_DEFS = [("cos_title_jianghu", "江湖客"), ("cos_title_guhong", "孤鸿客"), ("cos_title_zhaixing", "摘星客"),
            ("cos_frame_zhuying", "竹影"), ("cos_frame_denglong", "灯火"), ("cos_frame_xueyue", "血月"),
            ("cos_cloak_qingshan", "青衫"), ("cos_cloak_chixia", "赤霞")]
DECOR_DEFS = [("decor_lantern", "青铜灯"), ("decor_scroll", "寒江独钓图"), ("decor_incense", "博山香炉"), ("decor_sword", "壁上君子剑")]
TREAS_DEFS = [("treasure_qingmu", "青木灵珠"), ("treasure_chiyan", "赤焰精魄"), ("treasure_xuanbing", "玄冰玉魄"),
              ("treasure_xingyun", "星陨残片"), ("treasure_taixu", "太虚剑意")]
BEAST_DEFS = [("beast_1", "青萝鹿灵", "青萝灵谷 · 灵兽"), ("beast_2", "赤焰火蜥", "赤焰熔窟 · 灵兽"),
              ("beast_3", "玄冰霜蛟", "玄冰寒渊 · 灵兽"), ("beast_4", "星陨天狼", "星陨古战 · 灵兽"),
              ("beast_5", "太虚剑灵", "太虚古墟 · 灵兽")]
UI_DEFS = [("anvil", "铁砧"), ("shop", "商肆"), ("realm", "秘境"), ("coin", "银两"), ("fate", "机缘"), ("dice", "骰子")]

BG_DEFS = [("shop", "江湖商肆", "夜市长街 · 檐下灯暖，货陈百宝"),
           ("forge", "百炼工坊", "炉火照夜 · 铁砧、熔炉与淬火桶"),
           ("secret_realm", "秘境试炼", "太虚月门 · 五灵珠、浮岛与星汉")]
BG_NOTES = [("shop", "夜市长街 · 灯下货栈，匾额铜钱纹；灯笼、陶罐、卷轴、布匹、算盘、秤俱全"),
            ("forge", "炉火照夜 · 月窗斜光，熔炉吐焰、铁砧烧红剑坯，壁上悬锤钳、兵器架与淬火桶"),
            ("secret_realm", "太虚月门 · 星河浮岛，五色试炼灵珠嵌于石环，阶前残柱与松崖")]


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


def _fit(im, w, h, nearest=False):
    if nearest:
        return im.resize((w, h), Image.NEAREST)
    return im.resize((w, h), Image.LANCZOS)


def build_preview(out_path=None):
    out_path = Path(out_path) if out_path else PREVIEW_PATH
    W = 1600
    H = 2340
    bgc = (11, 15, 22)
    sheet = Image.new("RGBA", (W, H), (*bgc, 255))
    d = ImageDraw.Draw(sheet)

    f_tag = _font("FusionPixel12.ttf", 24)
    f_title = _font("MaShanZheng.ttf", 62)
    f_sec = _font("MaShanZheng.ttf", 38)
    f_num = _font("FusionPixel12.ttf", 22)
    f_small = _font("FusionPixel12.ttf", 16)
    f_id = _font("FusionPixel12.ttf", 13)
    f_name = _font("MaShanZheng.ttf", 22)
    f_name_s = _font("MaShanZheng.ttf", 20)
    gold = (201, 164, 87, 255)
    bone = (240, 230, 206, 255)
    muted = (139, 149, 163, 255)
    dim = (106, 121, 137, 255)

    # 顶部渐变带
    for yy in range(0, 120):
        t = yy / 119.0
        col_ = (int(11 + 8 * (1 - t)), int(15 + 9 * (1 - t)), int(22 + 10 * (1 - t)))
        d.line([(0, yy), (W, yy)], fill=(*col_, 255))
    d.line([(50, 120), (1550, 120)], fill=(58, 72, 86, 255))

    # 标题
    _ltext(d, 50, 18, "ART SHEET  /  美术联系表  /  v1.1", f_tag, gold)
    tw1 = _ltext(d, 46, 42, "一个武侠梦", f_title, bone)
    dx0 = 46 + tw1 + 24
    d.polygon([(dx0, 66), (dx0 + 10, 78), (dx0, 90), (dx0 - 10, 78)], fill=gold)
    d.polygon([(dx0, 72), (dx0 + 5, 78), (dx0, 84), (dx0 - 5, 78)], fill=(11, 15, 22, 255))
    _ltext(d, dx0 + 32, 42, "江湖万象 新素材", f_title, bone)
    _rtext(d, 1550, 30, "v1.1 EXPANSION  ·  3 背景 · 7 矿物 · 8 装备 · 4 工具 · 8 装扮 · 4 装饰 · 5 灵宝 · 5 灵兽 · 6 图标", f_small, bone)
    _rtext(d, 1550, 58, "1280×720 背景 · 64/96 物品 · 360×420 立绘 · 96×96 头像 · 32×32 图标", f_small, muted)
    _rtext(d, 1550, 84, "原创程序化像素画 · tools/art_expansion.py · fixed seed 20261217", f_small, dim)

    def section(y, num, cn, en, note="", accent=gold):
        _ltext(d, 50, y, num, f_num, accent)
        _ltext(d, 92, y - 10, cn, f_sec, bone)
        right = en + ("   ·   " + note if note else "")
        _rtext(d, 1550, y + 2, right, f_small, muted)
        d.line([(50, y + 42), (1550, y + 42)], fill=(44, 56, 68, 255))
        d.line([(50, y + 43), (120, y + 43)], fill=accent)

    # ============ 01 背景 ============
    y = 140
    section(y, "01", "新背景", "BACKGROUNDS  /  3  /  1280 × 720", "夜市长街 · 百炼炉火 · 太虚月门")
    tx = [50, 560, 1070]
    for i, (bid, cn, sub) in enumerate(BG_DEFS):
        p = BG_DIR / f"{bid}.png"
        im = Image.open(p).convert("RGB")
        th = im.resize((478, 269), Image.LANCZOS)
        sheet.paste(th.convert("RGBA"), (tx[i], 196))
        d.rectangle([tx[i] - 1, 195, tx[i] + 478, 465], outline=(44, 56, 68, 255))
        _ltext(d, tx[i], 474, f"{cn}", _font("MaShanZheng.ttf", 26), bone)
        _rtext(d, tx[i] + 478, 478, f"backgrounds/{bid}.png", f_id, dim)
        _ltext(d, tx[i], 508, sub, f_small, muted)

    # ============ 02 矿物 ============
    y = 548
    section(y, "02", "矿物", "MINERALS  /  7  /  64 × 64  /  RGBA  ·  2× 预览", "铁 / 铜 / 玄铁 / 寒银 / 灵玉 / 星陨 / 龙鳞")
    top = 608
    colw = 1480.0 / 7
    for i, (mid, cn) in enumerate(MIN_DEFS):
        cx = 50 + (i + 0.5) * colw
        im = Image.open(MIN_DIR / f"{mid}.png").convert("RGBA").resize((128, 128), Image.NEAREST)
        sheet.alpha_composite(im, (int(round(cx - 64)), top))
        _ctext(d, cx, top + 132, cn, f_name, bone)
        _ctext(d, cx, top + 160, mid, f_id, dim)

    # ============ 03 装备 ============
    y = 806
    section(y, "03", "装备", "EQUIPMENT  /  8  /  96 × 96  /  RGBA", "3 剑 · 3 甲 · 2 佩饰 · 青锋 / 赤铜 / 玄铁 / 寒银 / 星陨 / 灵玉 / 龙鳞 / 照胆")
    top = 864
    for i, (eid, cn) in enumerate(EQ_DEFS):
        cx = 50 + (i + 0.5) * 1480.0 / 8
        im = Image.open(EQ_DIR / f"{eid}.png").convert("RGBA")
        sheet.alpha_composite(im, (int(round(cx - 48)), top))
        _ctext(d, cx, top + 98, cn, f_name_s, bone)
        _ctext(d, cx, top + 125, eid, f_id, dim)

    # ============ 04 工具 + 装饰 ============
    y = 1018
    section(y, "04", "工具与装饰", "TOOLS 4  +  DECOR 4  /  64 × 64  /  RGBA  ·  2× 预览", "百工器具 / 洞府陈设")
    top = 1078
    all_defs = [("tools", TOOL_DEFS), ("decor", DECOR_DEFS)]
    idx = 0
    for folder, defs in all_defs:
        for did, cn in defs:
            cx = 50 + (idx + 0.5) * 1480.0 / 8
            im = Image.open(ITEMS / folder / f"{did}.png").convert("RGBA").resize((112, 112), Image.NEAREST)
            sheet.alpha_composite(im, (int(round(cx - 56)), top))
            _ctext(d, cx, top + 116, cn, f_name_s, bone)
            _ctext(d, cx, top + 142, did, f_id, dim)
            idx += 1

    # ============ 05 装扮 ============
    y = 1240
    section(y, "05", "侠客装扮", "COSMETICS  /  8  /  64 × 64  /  RGBA  ·  2× 预览", "称号 3 · 头像框 3 · 披风 2")
    top = 1300
    for i, (cid, cn) in enumerate(COS_DEFS):
        cx = 50 + (i + 0.5) * 1480.0 / 8
        im = Image.open(COS_DIR / f"{cid}.png").convert("RGBA").resize((112, 112), Image.NEAREST)
        sheet.alpha_composite(im, (int(round(cx - 56)), top))
        _ctext(d, cx, top + 116, cn, f_name_s, bone)
        _ctext(d, cx, top + 142, cid, f_id, dim)

    # ============ 06 灵宝 ============
    y = 1462
    section(y, "06", "灵宝", "TREASURES  /  5  /  96 × 96  /  RGBA", "青木 / 赤焰 / 玄冰 / 星陨 / 太虚")
    top = 1520
    for i, (tid, cn) in enumerate(TREAS_DEFS):
        cx = 50 + (i + 0.5) * 1480.0 / 5
        im = Image.open(TREAS_DIR / f"{tid}.png").convert("RGBA")
        sheet.alpha_composite(im, (int(round(cx - 48)), top))
        _ctext(d, cx, top + 98, cn, f_name_s, bone)
        _ctext(d, cx, top + 125, tid, f_id, dim)

    # ============ 07 灵兽 ============
    y = 1672
    section(y, "07", "灵兽立绘与头像", "BEASTS  /  5  /  portrait 360 × 420  +  face 96 × 96", "青萝鹿灵 · 赤焰火蜥 · 玄冰霜蛟 · 星陨天狼 · 太虚剑灵")
    top = 1734
    for i, (bid, cn, sub) in enumerate(BEAST_DEFS):
        x0 = 50 + i * 296
        pim = Image.open(ENEMY_DIR / f"{bid}_portrait.png").convert("RGBA").resize((180, 210), Image.LANCZOS)
        sheet.alpha_composite(pim, (x0, top))
        d.rectangle([x0 - 1, top - 1, x0 + 180, top + 210], outline=(44, 56, 68, 255))
        fim = Image.open(ENEMY_DIR / f"{bid}_face.png").convert("RGBA").resize((96, 96), Image.NEAREST)
        sheet.alpha_composite(fim, (x0 + 188, top))
        _ltext(d, x0 + 188, top + 104, cn, _font("MaShanZheng.ttf", 26), bone)
        _ltext(d, x0 + 188, top + 136, sub.split(" · ")[0], f_small, muted)
        _ltext(d, x0 + 188, top + 158, bid, f_tag, gold)
        _ltext(d, x0 + 188, top + 186, f"与 {bid}b 共用", f_id, muted)
        _ltext(d, x0 + 188, top + 204, "portrait 360×420", f_id, dim)
        _ltext(d, x0 + 188, top + 220, "face 96×96", f_id, dim)
        _ltext(d, x0, top + 242, f"{bid}_portrait.png  ·  {bid}_face.png", f_id, dim)
    # 灵兽说明
    _ltext(d, 50, top + 268, "共用约定：beast_x 与 beast_xb（同试炼普通 / 首领）共用同一套 portrait 与 face。", f_small, muted)
    _ltext(d, 50, top + 292, "青萝鹿灵 · 鹿角月光；赤焰火蜥 · 熔鳞火焰冠；玄冰霜蛟 · S 形冰躯与冰刺；星陨天狼 · 星纹银毛啸月；太虚剑灵 · 紫虚冠冕与巨剑。", f_small, dim)

    # ============ 08 UI 图标 ============
    y = 2070
    section(y, "08", "新 UI 图标", "UI ICONS  /  6  /  32 × 32  /  RGBA  ·  3× 预览", "anvil · shop · realm · coin · fate · dice")
    top = 2128
    for i, (uid, cn) in enumerate(UI_DEFS):
        cx = 50 + (i + 0.5) * 1480.0 / 6
        im = Image.open(UI_DIR / f"{uid}.png").convert("RGBA").resize((96, 96), Image.NEAREST)
        sheet.alpha_composite(im, (int(round(cx - 48)), top))
        _ctext(d, cx, top + 104, cn, _font("MaShanZheng.ttf", 24), bone)
        _ctext(d, cx, top + 132, uid, f_id, dim)

    # footer
    d.line([(50, 2280), (1550, 2280)], fill=(44, 56, 68, 255))
    _ltext(d, 50, 2292, "《一个武侠梦》v1.1 · 原创程序化像素美术 · tools/art_expansion.py（Pillow + numpy，固定种子）", f_small, dim)
    _rtext(d, 1550, 2292, "contact sheet 1600 × 2340", f_id, dim)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(out_path, optimize=True)
    print("preview ->", out_path)
    return out_path


# ============================================================================
# 验证 & 命令行
# ============================================================================
def _asset_paths():
    p = []
    for b in ("shop", "forge", "secret_realm"):
        p.append((BG_DIR / f"{b}.png", 1280, 720, "bg"))
    for mid in MINERAL_IDS:
        p.append((MIN_DIR / f"{mid}.png", 64, 64, "item"))
    for eid in EQUIPMENT_IDS:
        p.append((EQ_DIR / f"{eid}.png", 96, 96, "item"))
    for tid in TOOL_IDS:
        p.append((TOOL_DIR / f"{tid}.png", 64, 64, "item"))
    for cid in COSMETIC_IDS:
        p.append((COS_DIR / f"{cid}.png", 64, 64, "item"))
    for did in DECOR_IDS:
        p.append((DECOR_DIR / f"{did}.png", 64, 64, "item"))
    for tid in TREASURE_IDS:
        p.append((TREAS_DIR / f"{tid}.png", 96, 96, "item"))
    for i in range(1, 6):
        p.append((ENEMY_DIR / f"beast_{i}_portrait.png", 360, 420, "portrait"))
        p.append((ENEMY_DIR / f"beast_{i}_face.png", 96, 96, "face"))
    for uid in UI_IDS:
        p.append((UI_DIR / f"{uid}.png", 32, 32, "ui"))
    return p


def verify():
    ok = True
    files = _asset_paths()
    for path, w, h, kind in files:
        if not path.exists():
            print("MISSING", path)
            ok = False
            continue
        im = Image.open(path)
        if im.size != (w, h):
            print("BAD SIZE", path.name, im.size, "expected", (w, h))
            ok = False
        arr = np.asarray(im.convert("RGBA"))
        if kind == "bg":
            if im.mode != "RGB":
                print("BG NOT RGB", path.name, im.mode)
                ok = False
            rgb = np.asarray(im.convert("RGB"))
            if not (np.array_equal(rgb[::2, ::2], rgb[1::2, ::2]) and np.array_equal(rgb[::2, ::2], rgb[::2, 1::2])):
                print("BG NOT 2x NEAREST", path.name)
                ok = False
        else:
            if im.mode != "RGBA":
                print("NOT RGBA", path.name, im.mode)
                ok = False
            a = arr[..., 3]
            if a[0, 0] != 0 or a[0, -1] != 0 or a[-1, 0] != 0 or a[-1, -1] != 0:
                print("ALPHA CORNER NONZERO", path.name)
                ok = False
            if a.max() != 255:
                print("ALPHA MAX != 255", path.name, a.max())
                ok = False
            cov = float((a > 0).mean())
            if cov < (0.05 if kind != "face" else 0.20):
                print("ALPHA TOO SPARSE", path.name, round(cov, 3))
                ok = False
            if kind == "ui" and cov < 0.12:
                print("UI TOO SPARSE", path.name, round(cov, 3))
                ok = False
    # frame center must stay transparent
    for cid in ("cos_frame_zhuying", "cos_frame_denglong", "cos_frame_xueyue"):
        a = np.asarray(Image.open(COS_DIR / f"{cid}.png").convert("RGBA"))[..., 3]
        if a[32, 32] != 0:
            print("FRAME CENTER NOT TRANSPARENT", cid, a[32, 32])
            ok = False
    # preview
    if not PREVIEW_PATH.exists():
        print("MISSING preview")
        ok = False
    print("verify:", "PASS" if ok else "FAIL", f"({len(files)} asset files + preview)")
    return ok


def build_backgrounds():
    make_shop()
    make_forge()
    make_secret_realm()


def build_all():
    build_backgrounds()
    build_minerals()
    build_equipment()
    build_tools()
    build_cosmetics()
    build_decor()
    build_treasures()
    build_beasts()
    build_faces()
    build_ui()
    build_preview()
    return verify()


def main(argv=None):
    ap = argparse.ArgumentParser(description="《一个武侠梦》v1.1 expansion pixel art generator")
    ap.add_argument("command", nargs="?", default="all",
                    choices=["all", "backgrounds", "minerals", "equipment", "tools", "cosmetics", "decor",
                             "treasures", "beasts", "faces", "ui", "preview", "verify"])
    args = ap.parse_args(argv)
    if args.command == "all":
        build_all()
    elif args.command == "backgrounds":
        build_backgrounds()
    elif args.command == "minerals":
        build_minerals()
    elif args.command == "equipment":
        build_equipment()
    elif args.command == "tools":
        build_tools()
    elif args.command == "cosmetics":
        build_cosmetics()
    elif args.command == "decor":
        build_decor()
    elif args.command == "treasures":
        build_treasures()
    elif args.command == "beasts":
        build_beasts()
    elif args.command == "faces":
        build_faces()
    elif args.command == "ui":
        build_ui()
    elif args.command == "preview":
        build_preview()
    elif args.command == "verify":
        raise SystemExit(0 if verify() else 1)


if __name__ == "__main__":
    main()
