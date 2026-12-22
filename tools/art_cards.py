#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《一个武侠梦》卡牌像素插画生成器.

36 张 128x96 卡牌插画（逻辑分辨率 64x48，最近邻放大 2x）。
所有画面均为本脚本原创程序绘制，无外部素材，无文字。
输出:
  assets/art/cards/{id}.png            36 张卡牌插画
  docs/art_cards_preview.png            6x6 联系表（带 ID 标注）
用法:
  python tools/art_cards.py             生成全部 + 联系表
  python tools/art_cards.py --only n01  只生成指定卡（逗号分隔）
"""
from __future__ import annotations

import math
import random
import sys
from collections import OrderedDict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CARD_DIR = ROOT / "assets" / "art" / "cards"
DOCS_DIR = ROOT / "docs"
PREVIEW_PATH = DOCS_DIR / "art_cards_preview.png"
FONT_PIXEL = ROOT / "assets" / "fonts" / "FusionPixel12.ttf"
FONT_BRUSH = ROOT / "assets" / "fonts" / "MaShanZheng.ttf"

W, H = 64, 48
OUT_W, OUT_H = 128, 96

# ---------------------------------------------------------------------------
# 调色板：墨色底 + 五组主题色（朱砂 / 旧金 / 玉青 / 毒紫 / 焰橙）+ 钢白 / 雷青
# ---------------------------------------------------------------------------
_HEX = {
    "K0": "#080b11", "K1": "#0d1219", "K2": "#141d26", "K3": "#1c2b37", "K4": "#273d49",
    "T0": "#1b3036", "T1": "#29474a", "T2": "#436967", "T3": "#6b9891", "T4": "#9dc3b7",
    "M0": "#7f8d84", "M1": "#b8c2b6", "BONE": "#d9d2bd", "CREAM": "#efe6ce", "WHITE": "#fff6df",
    "R0": "#3b131e", "R1": "#621b25", "R2": "#8f2a27", "R3": "#bf3a30", "R4": "#e3543f", "R5": "#ff8a60",
    "G0": "#3b3120", "G1": "#5e4a2a", "G2": "#9a7a3f", "G3": "#c9a457", "G4": "#ecd08a", "G5": "#fff1bd",
    "J0": "#12342f", "J1": "#1c4a41", "J2": "#2b6657", "J3": "#4b9a7e", "J4": "#87c7a6", "J5": "#c8f0d4",
    "U0": "#1a1430", "U1": "#2a2041", "U2": "#44315f", "U3": "#6f4c91", "U4": "#a681c2", "U5": "#d8bcea",
    "F0": "#542316", "F1": "#85351f", "F2": "#c4552a", "F3": "#e1733d", "F4": "#f2a451", "F5": "#ffd28a",
    "S0": "#2d3e47", "S1": "#4f666c", "S2": "#7f9e9b", "S3": "#b3d1c5", "S4": "#e9f5e7",
    "L0": "#2f6a7c", "L1": "#57a7b8", "L2": "#9adce2", "L3": "#e6fcf7",
}
PAL = {k: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) for k, v in _HEX.items()}

BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16.0
YY, XX = np.mgrid[0:H, 0:W]
BAY = BAYER4[np.arange(H)[:, None] % 4, np.arange(W)[None, :] % 4]

INK_KEYS = ["K0", "K1", "K2", "K3", "K4"]
INK_INDEX = {PAL[k]: i for i, k in enumerate(INK_KEYS)}


# ---------------------------------------------------------------------------
# 画布与通用像素绘制辅助
# ---------------------------------------------------------------------------
class Canvas:
    def __init__(self, bg="K1"):
        self.im = Image.new("RGB", (W, H), PAL[bg])
        self.d = ImageDraw.Draw(self.im)
        self.rng = random.Random(0)

    # -- 基础笔触 -----------------------------------------------------------
    def px(self, x, y, col):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H:
            self.im.putpixel((x, y), PAL[col])

    def line(self, pts, col, width=1):
        pts = [(int(round(x)), int(round(y))) for x, y in pts]
        if len(pts) >= 2:
            self.d.line(pts, fill=PAL[col], width=width)

    def poly(self, pts, col, outline=None):
        pts = [(int(round(x)), int(round(y))) for x, y in pts]
        if len(pts) < 3:
            return
        self.d.polygon(pts, fill=PAL[col], outline=PAL[outline] if outline else None)

    def ell(self, cx, cy, rx, ry, col, outline=None, width=1):
        box = [int(round(cx - rx)), int(round(cy - ry)), int(round(cx + rx)), int(round(cy + ry))]
        if outline:
            self.d.ellipse(box, fill=PAL[col], outline=PAL[outline], width=width)
        else:
            self.d.ellipse(box, fill=PAL[col])

    def arc(self, cx, cy, rx, ry, a0, a1, col, width=1):
        box = [int(round(cx - rx)), int(round(cy - ry)), int(round(cx + rx)), int(round(cy + ry))]
        self.d.arc(box, start=a0, end=a1, fill=PAL[col], width=width)

    def ring(self, cx, cy, rx, ry, col, width=1):
        box = [int(round(cx - rx)), int(round(cy - ry)), int(round(cx + rx)), int(round(cy + ry))]
        self.d.ellipse(box, outline=PAL[col], width=width)

    def rect(self, x0, y0, x1, y1, col):
        self.d.rectangle([int(x0), int(y0), int(x1), int(y1)], fill=PAL[col])

    # -- 抖动 / 光晕 --------------------------------------------------------
    def glow(self, cx, cy, rx, ry=None, col="G2", strength=0.6, falloff=1.6):
        """4x4 Bayer 抖动径向光晕（只使用调色板色，无渐变模糊）。"""
        if ry is None:
            ry = rx
        d = np.sqrt(((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2)
        p = strength * np.clip(1.0 - d, 0.0, 1.0) ** falloff
        arr = np.asarray(self.im).copy()
        arr[(d < 1.0) & (BAY < p)] = PAL[col]
        self.im = Image.fromarray(arr)
        self.d = ImageDraw.Draw(self.im)

    def glow_poly(self, pts, radius, col, strength=0.55, falloff=1.5):
        """沿折线的抖动光晕（用于闪电 / 剑光 / 气劲）。"""
        arr = np.asarray(self.im).copy()
        dmin = np.full((H, W), 1e9, dtype=np.float32)
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            vx, vy = x1 - x0, y1 - y0
            l2 = vx * vx + vy * vy
            if l2 < 1e-6:
                dd = np.sqrt((XX - x0) ** 2 + (YY - y0) ** 2)
            else:
                t = np.clip(((XX - x0) * vx + (YY - y0) * vy) / l2, 0, 1)
                dd = np.sqrt((XX - (x0 + t * vx)) ** 2 + (YY - (y0 + t * vy)) ** 2)
            dmin = np.minimum(dmin, dd)
        p = strength * np.clip(1.0 - dmin / radius, 0, 1) ** falloff
        arr[(dmin < radius) & (BAY < p)] = PAL[col]
        self.im = Image.fromarray(arr)
        self.d = ImageDraw.Draw(self.im)

    def dither(self, mask, col, p=1.0):
        arr = np.asarray(self.im).copy()
        sel = mask if p >= 1.0 else (mask & (BAY < p))
        arr[sel] = PAL[col]
        self.im = Image.fromarray(arr)
        self.d = ImageDraw.Draw(self.im)

    def blend_dither(self, mask, col, p=0.5):
        return self.dither(mask, col, p)


# -- 掩膜工具 ----------------------------------------------------------------
def poly_mask(pts):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(int(round(x)), int(round(y))) for x, y in pts], fill=255)
    return np.asarray(m) > 0


def ell_mask(cx, cy, rx, ry):
    return ((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2 <= 1.0


def dist_mask(cx, cy, r):
    d = np.sqrt((XX - cx) ** 2 + (YY - cy) ** 2)
    return d, d <= r


# -- 背景 --------------------------------------------------------------------
def base(c: Canvas, seed=0, top="K2", mid="K1", bot="K0", mid_pos=0.55,
         grain_amt=0.045, vig=0.72):
    """深墨蓝竖向抖动渐变 + 轻微颗粒 + 暗角。"""
    t = YY / (H - 1)
    arr = np.empty((H, W, 3), dtype=np.uint8)
    arr[:] = PAL[top]
    upper = t <= mid_pos
    loc = np.clip(t / max(mid_pos, 1e-5), 0, 1)
    arr[upper & (BAY < loc)] = PAL[mid]
    lower = ~upper
    arr[lower] = PAL[mid]
    loc2 = np.clip((t - mid_pos) / max(1 - mid_pos, 1e-5), 0, 1)
    arr[lower & (BAY < loc2)] = PAL[bot]
    c.im = Image.fromarray(arr)
    c.d = ImageDraw.Draw(c.im)

    # 轻微颗粒：只把墨色阶向相邻墨色挪一格
    rng = random.Random(seed * 131 + 7)
    arr = np.asarray(c.im).copy()
    for _ in range(int(W * H * grain_amt)):
        x = rng.randrange(W)
        y = rng.randrange(H)
        cur = tuple(int(v) for v in arr[y, x])
        idx = INK_INDEX.get(cur)
        if idx is None:
            continue
        if idx == 0:
            arr[y, x] = PAL[INK_KEYS[1]]
        elif idx == 4:
            arr[y, x] = PAL[INK_KEYS[3]]
        else:
            arr[y, x] = PAL[INK_KEYS[idx + (1 if rng.random() < 0.5 else -1)]]
    c.im = Image.fromarray(arr)
    c.d = ImageDraw.Draw(c.im)

    if vig > 0:
        d = np.sqrt(((XX - 31.5) / 31.5) ** 2 + ((YY - 23.5) / 23.5) ** 2) / math.sqrt(2)
        p = np.clip((d - 0.52) / 0.48, 0, 1) * vig
        arr = np.asarray(c.im).copy()
        arr[BAY < p] = PAL["K0"]
        c.im = Image.fromarray(arr)
        c.d = ImageDraw.Draw(c.im)


def stars(c: Canvas, n=26, seed=0, ymax=26, bright=0.14):
    rng = random.Random(seed + 977)
    dim = ["K3", "K4", "T1", "T2", "S1"]
    mid = ["T3", "S2", "G2", "G1"]
    hi = ["M1", "G3", "S3"]
    for _ in range(n):
        x = rng.randrange(W)
        y = rng.randrange(ymax)
        r = rng.random()
        col = rng.choice(dim)
        if r < bright:
            col = rng.choice(mid)
        if r < bright * 0.3:
            col = rng.choice(hi)
        c.px(x, y, col)
        if r > 0.93:
            c.px(x - 1, y, col)
            c.px(x + 1, y, col)
            c.px(x, y - 1, col)
            c.px(x, y + 1, col)


def hills(c: Canvas, ybase=38, hmax=6, col="T0", seed=0, hi=None, step=(3, 7), bottom=H):
    rng = random.Random(seed + 31)
    pts = [(0, bottom), (0, ybase)]
    x = 0
    last_y = ybase
    while x < W:
        x += rng.randint(step[0], step[1])
        y = ybase - rng.randint(0, hmax)
        if y == last_y:
            y = max(0, y - rng.randint(1, 2))
        pts.append((min(x, W - 1), y))
        last_y = y
    pts += [(W, last_y), (W, bottom)]
    c.poly(pts, col)
    if hi:
        c.line(pts[1:-1], hi, 1)


def mist(c: Canvas, cx, cy, rx, ry, col="T1", strength=0.35):
    c.glow(cx, cy, rx, ry, col, strength, 1.4)


def moon_disc(c: Canvas, cx, cy, r, base_col="G3", hi=None, dim=None, glow_col=None,
              seed=0, craters=True, glow_radius=2.2, glow_strength=0.45, lit=(-0.55, -0.72)):
    if glow_col:
        c.glow(cx, cy, r * glow_radius, r * glow_radius, glow_col, glow_strength, 1.6)
    d = np.sqrt((XX - cx) ** 2 + (YY - cy) ** 2)
    inside = d <= r
    arr = np.asarray(c.im).copy()
    arr[inside] = PAL[base_col]
    dx = (XX - cx) / max(r, 1.0)
    dy = (YY - cy) / max(r, 1.0)
    light = dx * lit[0] + dy * lit[1]
    if hi:
        sel = inside & (BAY < np.clip(light * 1.15, 0, 1) * 0.85)
        arr[sel] = PAL[hi]
    if dim:
        sel = inside & (BAY < np.clip(-light, 0, 1) * 0.7) & (d > r * 0.30)
        arr[sel] = PAL[dim]
    if craters:
        rng = random.Random(seed + 5)
        for _ in range(3):
            ang = rng.uniform(0, 6.283)
            rr = rng.uniform(0, r * 0.55)
            qx, qy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            rad = rng.uniform(r * 0.10, r * 0.20)
            if dim:
                selc = (((XX - qx) ** 2 + (YY - qy) ** 2) <= rad * rad) & inside
                arr[selc & (BAY < 0.5)] = PAL[dim]
    c.im = Image.fromarray(arr)
    c.d = ImageDraw.Draw(c.im)


def crescent(c: Canvas, cx, cy, r, col="G3", hi=None, cut=(2.3, -0.8), cut_scale=0.96,
             glow_col=None, glow_strength=0.4, glow_radius=2.4):
    if glow_col:
        c.glow(cx, cy, r * glow_radius, r * glow_radius, glow_col, glow_strength, 1.6)
    d = np.sqrt((XX - cx) ** 2 + (YY - cy) ** 2)
    ccut = np.sqrt((XX - (cx + cut[0])) ** 2 + (YY - (cy + cut[1])) ** 2) <= r * cut_scale
    sel = (d <= r) & ~ccut
    arr = np.asarray(c.im).copy()
    arr[sel] = PAL[col]
    if hi:
        # 亮缘：靠近未遮挡内弧的窄边
        dd = np.sqrt((XX - (cx + cut[0])) ** 2 + (YY - (cy + cut[1])) ** 2)
        band = sel & (dd <= r * cut_scale + 1.6) & (dd > r * cut_scale - 0.6)
        arr[band] = PAL[hi]
    c.im = Image.fromarray(arr)
    c.d = ImageDraw.Draw(c.im)


# -- 曲线 / 带状 / 花瓣 -------------------------------------------------------
def quad_bezier(p0, p1, p2, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 2
        b = 2 * (1 - t) * t
        d = t * t
        out.append((a * p0[0] + b * p1[0] + d * p2[0], a * p0[1] + b * p1[1] + d * p2[1]))
    return out


def cubic_bezier(p0, p1, p2, p3, n=28):
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 3
        b = 3 * (1 - t) ** 2 * t
        cc = 3 * (1 - t) * t * t
        dd = t ** 3
        out.append((a * p0[0] + b * p1[0] + cc * p2[0] + dd * p3[0],
                    a * p0[1] + b * p1[1] + cc * p2[1] + dd * p3[1]))
    return out


def spiral_pts(cx, cy, r0, r1, a0, a1, n=44, ex=1.0, ey=1.0):
    out = []
    for i in range(n + 1):
        t = i / n
        ang = math.radians(a0 + (a1 - a0) * t)
        r = r0 + (r1 - r0) * t
        out.append((cx + math.cos(ang) * r * ex, cy + math.sin(ang) * r * ey))
    return out


def ellipse_pts(cx, cy, rx, ry, a0, a1, n=30):
    return [(cx + math.cos(math.radians(a0 + (a1 - a0) * i / n)) * rx,
             cy + math.sin(math.radians(a0 + (a1 - a0) * i / n)) * ry) for i in range(n + 1)]


def ribbon_poly(pts, widths):
    n = len(pts)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        if i == 0:
            dx, dy = pts[1][0] - x, pts[1][1] - y
        elif i == n - 1:
            dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
        else:
            dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        ll = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ll, dx / ll
        w = widths[i] if isinstance(widths, (list, tuple)) else widths
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def ribbon(c: Canvas, pts, widths, col, outline=None):
    if outline:
        ow = [(w + 1.1) if isinstance(widths, (list, tuple)) else widths + 1.1 for w in widths] if isinstance(widths, (list, tuple)) else widths + 1.1
        c.poly(ribbon_poly(pts, ow), outline)
    c.poly(ribbon_poly(pts, widths), col)


def arc_ribbon(c: Canvas, cx, cy, rx, ry, a0, a1, col, wmax, wmin=0.2,
               outline=None, n=26, sharp=0.8):
    pts = ellipse_pts(cx, cy, rx, ry, a0, a1, n)
    ws = [wmin + (wmax - wmin) * (max(0.0, math.sin(math.pi * i / n)) ** sharp) for i in range(n + 1)]
    ribbon(c, pts, ws, col, outline=outline)
    return pts


def petal_poly(cx, cy, ang, r0, length, width, curve=0.0, sharp=0.85, n=8):
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        w = width * (max(0.0, math.sin(math.pi * (0.05 + 0.95 * t))) ** sharp)
        co = curve * math.sin(math.pi * t)
        bx = cx + ux * (r0 + length * t) + px * co
        by = cy + uy * (r0 + length * t) + py * co
        left.append((bx + px * w, by + py * w))
        right.append((bx - px * w, by - py * w))
    return left + right[::-1]


def petal(c: Canvas, cx, cy, ang, r0, length, width, fill, hi=None, outline=None,
          vein=None, curve=0.0):
    pts = petal_poly(cx, cy, ang, r0, length, width, curve=curve)
    c.poly(pts, fill, outline=outline)
    if hi:
        hp = petal_poly(cx, cy, ang, r0 + length * 0.16, length * 0.68, width * 0.48, curve=curve)
        c.poly(hp, hi)
    if vein:
        a = math.radians(ang)
        p0 = (cx + math.cos(a) * (r0 + length * 0.12), cy + math.sin(a) * (r0 + length * 0.12))
        p1 = (cx + math.cos(a) * (r0 + length * 0.88), cy + math.sin(a) * (r0 + length * 0.88))
        c.line([p0, p1], vein, 1)
    return pts


def lotus(c: Canvas, cx, cy, R, outer, inner, center=None, start=-90, n=8,
          outline=None, outer_hi=None, inner_hi=None, vein=None, curve=None):
    """简单莲花：外层大瓣 + 内层小瓣 + 花心。颜色参数为色名。"""
    curve = R * 0.05 if curve is None else curve
    for i in range(n):
        ang = start + i * 360.0 / n
        petal(c, cx, cy, ang, R * 0.12, R * 0.92, R * 0.26, outer, hi=outer_hi,
              outline=outline, curve=curve)
    for i in range(n):
        ang = start + 180.0 / n + i * 360.0 / n
        petal(c, cx, cy, ang, R * 0.10, R * 0.62, R * 0.20, inner, hi=inner_hi,
              outline=outline, curve=curve * 0.6)
    if center:
        c.ell(cx, cy, R * 0.20, R * 0.20, center[0])
        c.ell(cx - R * 0.05, cy - R * 0.06, R * 0.10, R * 0.10, center[1])
        c.px(cx, cy, center[1] if len(center) < 3 else center[2])


# -- 剑 / 闪光 / 雷电 ---------------------------------------------------------
def tassel(c: Canvas, x, y, dx, dy, col="R4", hi="R5", length=7.0, curl=1.5):
    """从剑首拖出的穗子：沿方向波动的一根细线。"""
    ll = math.hypot(dx, dy) or 1.0
    ux, uy = dx / ll, dy / ll
    nx, ny = -uy, ux
    for i in range(int(length) + 1):
        t = i / length
        off = math.sin(t * math.pi * 1.6) * curl * t
        c.px(x + ux * i + nx * off, y + uy * i + ny * off, hi if i % 3 == 0 else col)


def sword(c: Canvas, p0, p1, *, w=2.8, blade="S2", edge="S3", glint="S4",
          dark="S1", guard="G3", guard_hi="G4", grip="G1", grip_hi="G2",
          pommel="G3", outline="K0", guard_span=5.0, guard_w=2,
          guard_pos=0.24, tassel_col=None, tassel_hi=None, tassel_len=7.0,
          tassel_vec=None, tip_glint=True, hilt=True):
    """按剑首 p0 → 剑尖 p1 画一柄直剑（像素硬边，含护手 / 剑穗）。"""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    gx, gy = x0 + dx * guard_pos, y0 + dy * guard_pos
    hw = w / 2.0

    if hilt:
        # 剑柄
        c.line([(x0, y0), (gx, gy)], outline, 3)
        c.line([(x0, y0), (gx, gy)], grip, 2)
        for t in (0.35, 0.62, 0.86):
            wx = x0 + (gx - x0) * t
            wy = y0 + (gy - y0) * t
            c.px(wx, wy, grip_hi)
        # 剑首
        c.ell(x0, y0, 1.35, 1.35, outline)
        c.ell(x0, y0, 0.85, 0.85, pommel)
        # 护手（垂直剑身）
        g0 = (gx - nx * guard_span / 2, gy - ny * guard_span / 2)
        g1 = (gx + nx * guard_span / 2, gy + ny * guard_span / 2)
        c.line([g0, g1], outline, guard_w + 2)
        c.line([g0, g1], guard, guard_w)
        c.line([(g0[0] + nx * 0.4, g0[1] + ny * 0.4), (g1[0] + nx * 0.4, g1[1] + ny * 0.4)], guard_hi, 1)
        if tassel_col:
            if tassel_vec is None:
                tassel_vec = (-ux - nx * 0.35, -uy - ny * 0.35)
            tassel(c, x0, y0, tassel_vec[0], tassel_vec[1], tassel_col,
                   tassel_hi or tassel_col, tassel_len)

    # 剑身：先暗描边，再底色，再亮刃 / 暗面 / 血槽
    c.poly([(gx + nx * (hw + 1.0), gy + ny * (hw + 1.0)),
            (x1 + ux * 1.4, y1 + uy * 1.4),
            (gx - nx * (hw + 1.0), gy - ny * (hw + 1.0))], outline)
    c.poly([(gx + nx * hw, gy + ny * hw), (x1, y1), (gx - nx * hw, gy - ny * hw)], blade)
    # 亮刃（一侧）
    c.line([(gx + nx * max(hw - 0.7, 0.4), gy + ny * max(hw - 0.7, 0.4)),
            (x1 - ux * 1.2, y1 - uy * 1.2)], edge, 1)
    # 暗面
    if w >= 2.6:
        c.line([(gx - nx * max(hw - 0.9, 0.2), gy - ny * max(hw - 0.9, 0.2)),
                (gx + ux * (L * 0.55), gy + uy * (L * 0.55))], dark, 1)
    if tip_glint:
        c.px(x1, y1, glint)
        c.px(x1 - ux * 2.0 + nx * 0.5, y1 - uy * 2.0 + ny * 0.5, glint)
    return (gx, gy)


def sparkle(c: Canvas, x, y, size=2, core="WHITE", arm="G4", diag=False):
    x, y = int(round(x)), int(round(y))
    c.px(x, y, core)
    for i in range(1, size + 1):
        cc = arm if i < size else (arm if i == size else arm)
        c.px(x - i, y, arm)
        c.px(x + i, y, arm)
        c.px(x, y - i, arm)
        c.px(x, y + i, arm)
    if diag and size >= 2:
        for dx, dy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
            c.px(x + dx, y + dy, arm)


def spark_burst(c: Canvas, cx, cy, r=5, col="G4", core="WHITE", n=8, seed=0, a0=0.0):
    rng = random.Random(seed)
    for i in range(n):
        a = math.radians(a0 + i * 360.0 / n + rng.uniform(-8, 8))
        rr = r * rng.uniform(0.65, 1.0)
        c.line([(cx + math.cos(a) * r * 0.25, cy + math.sin(a) * r * 0.25),
                (cx + math.cos(a) * rr, cy + math.sin(a) * rr)], col if i % 2 else core, 1)
    c.px(cx, cy, core)


def bolt(c: Canvas, pts, core="L3", mid="L2", outer="L1", glow="L0",
         strength=0.55, radius=6.0, widths=(1, 2, 3)):
    """折线闪电：抖动辉光 + 三层硬边线。"""
    if glow:
        c.glow_poly(pts, radius, glow, strength, 1.5)
    c.line(pts, outer, widths[2])
    c.line(pts, mid, widths[1])
    c.line(pts, core, widths[0])


def jagged_path(x0, y0, x1, y1, seed=0, steps=5, jag=3.0):
    rng = random.Random(seed)
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    pts = [(x0, y0)]
    for i in range(1, steps):
        t = i / steps
        off = rng.uniform(-jag, jag)
        pts.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
    pts.append((x1, y1))
    return pts


# -- 小图标 ------------------------------------------------------------------
def heart_mask(cx, cy, s):
    """经典心形：两个圆 + 倒三角，s 为半宽。"""
    left = ell_mask(cx - s * 0.48, cy - s * 0.30, s * 0.55, s * 0.55)
    right = ell_mask(cx + s * 0.48, cy - s * 0.30, s * 0.55, s * 0.55)
    tri = poly_mask([(cx - s * 0.95, cy - s * 0.05), (cx + s * 0.95, cy - s * 0.05), (cx, cy + s * 1.05)])
    return left | right | tri


def draw_heart(c: Canvas, cx, cy, s, base="R3", hi="R4", dim="R1", glow_col=None):
    if glow_col:
        c.glow(cx, cy, s * 2.6, s * 2.4, glow_col, 0.5, 1.7)
    m = heart_mask(cx, cy, s)
    c.dither(m, base)
    # 右下暗部
    shade = m & (XX > cx + s * 0.15) & (YY > cy + s * 0.05) & (BAY < 0.55)
    c.dither(shade, dim)
    # 左上高光
    c.ell(cx - s * 0.45, cy - s * 0.35, s * 0.22, s * 0.18, hi)
    c.ell(cx - s * 0.15, cy - s * 0.5, s * 0.10, s * 0.08, "R5")


def skull(c: Canvas, cx, cy, s=1.0, base="BONE", hi="WHITE", dim="M0", socket="K0"):
    """白骨骷髅头（s=1 时约 11x12 像素）。"""
    c.ell(cx, cy - 0.5 * s, 5.2 * s, 4.8 * s, base)
    c.poly([(cx - 3.5 * s, cy + 2.0 * s), (cx + 3.5 * s, cy + 2.0 * s),
            (cx + 2.7 * s, cy + 5.3 * s), (cx - 2.7 * s, cy + 5.3 * s)], base)
    # 高光
    c.ell(cx - 1.8 * s, cy - 2.4 * s, 2.0 * s, 1.3 * s, hi)
    # 眼窝
    c.ell(cx - 2.2 * s, cy - 0.2 * s, 1.5 * s, 1.6 * s, socket)
    c.ell(cx + 2.2 * s, cy - 0.2 * s, 1.5 * s, 1.6 * s, socket)
    c.px(cx - 2.2 * s, cy - 0.2 * s, hi)
    c.px(cx + 2.2 * s, cy - 0.2 * s, hi)
    # 鼻腔
    c.poly([(cx, cy + 1.0 * s), (cx - 0.9 * s, cy + 2.5 * s), (cx + 0.9 * s, cy + 2.5 * s)], socket)
    # 牙缝
    for dx in (-1.5, 0, 1.5):
        c.line([(cx + dx * s, cy + 3.5 * s), (cx + dx * s, cy + 5.0 * s)], dim, 1)
    c.line([(cx - 2.4 * s, cy + 3.5 * s), (cx + 2.4 * s, cy + 3.5 * s)], dim, 1)


def tiny_bug(c: Canvas, x, y, col="U4", hi="J4", wing="U2"):
    """3x3 小蛊虫：身体 + 两翅/足。"""
    c.px(x, y, hi)
    c.px(x - 1, y, col)
    c.px(x + 1, y, col)
    c.px(x, y - 1, wing)
    c.px(x, y + 1, wing)
    c.px(x - 1, y + 1, col)
    c.px(x + 1, y + 1, col)


def quad_point(quad, u, v):
    a, b, c2, d = quad
    bx = a[0] + (b[0] - a[0]) * u
    by = a[1] + (b[1] - a[1]) * u
    cx2 = d[0] + (c2[0] - d[0]) * u
    cy2 = d[1] + (c2[1] - d[1]) * u
    return (bx + (cx2 - bx) * v, by + (cy2 - by) * v)


def die(c: Canvas, cx, cy, s, top_pips=1, left_pips=4, right_pips=6):
    """等轴小骰子：顶面亮、左面中、右面暗，红点。"""
    top = [(cx, cy - 1.05 * s), (cx + 0.86 * s, cy - 0.55 * s), (cx, cy - 0.05 * s), (cx - 0.86 * s, cy - 0.55 * s)]
    lf = [(cx - 0.86 * s, cy - 0.55 * s), (cx, cy - 0.05 * s), (cx, cy + 0.95 * s), (cx - 0.86 * s, cy + 0.45 * s)]
    rt = [(cx, cy - 0.05 * s), (cx + 0.86 * s, cy - 0.55 * s), (cx + 0.86 * s, cy + 0.45 * s), (cx, cy + 0.95 * s)]
    for q, cc in ((top, "CREAM"), (lf, "BONE"), (rt, "G2")):
        c.poly(q, cc, outline="K0")
    # 顶边高光
    c.line([top[3], top[0]], "WHITE", 1)
    c.line([top[0], top[1]], "G4", 1)

    def pip(q, u, v, col="R3"):
        px, py = quad_point(q, u, v)
        c.px(px, py, col)
        c.px(px + 0.6, py, col)
        c.px(px, py + 0.6, col)

    def pips(q, n):
        if n == 1:
            pip(q, 0.5, 0.5)
        elif n == 2:
            pip(q, 0.28, 0.28); pip(q, 0.72, 0.72)
        elif n == 3:
            pip(q, 0.25, 0.25); pip(q, 0.5, 0.5); pip(q, 0.75, 0.75)
        elif n == 4:
            pip(q, 0.28, 0.28); pip(q, 0.72, 0.28); pip(q, 0.28, 0.72); pip(q, 0.72, 0.72)
        elif n == 5:
            pips(q, 4); pip(q, 0.5, 0.5)
        elif n == 6:
            pip(q, 0.28, 0.2); pip(q, 0.72, 0.2); pip(q, 0.28, 0.5); pip(q, 0.72, 0.5)
            pip(q, 0.28, 0.8); pip(q, 0.72, 0.8)

    pips(top, top_pips)
    pips(lf, left_pips)
    pips(rt, right_pips)


# -- 图层叠加 / 飞鸟 ---------------------------------------------------------
def clone(c: Canvas) -> Canvas:
    n = Canvas()
    n.im = c.im.copy()
    n.d = ImageDraw.Draw(n.im)
    return n


def overlay_dither(c: Canvas, over: Canvas, p=0.5):
    """把 over 相对于 c 新增的像素按 Bayer 阈值 p 抖入 c（做残影 / 半透明层）。"""
    a = np.asarray(c.im).copy()
    b = np.asarray(over.im)
    mask = (a != b).any(axis=2) & (BAY < p)
    a[mask] = b[mask]
    c.im = Image.fromarray(a)
    c.d = ImageDraw.Draw(c.im)


def goose(c: Canvas, x, y, s=1.0, up=1.0, col="BONE", hi="WHITE", dark="K0"):
    """飞行孤雁剪影：V 形双翼 + 长颈 + 小头，s≈1 时翼展约 24px。"""
    for sgn in (-1, 1):
        pts = [(x + sgn * 1.2 * s, y - 0.4 * s),
               (x + sgn * 4.4 * s, y - 3.6 * s * up),
               (x + sgn * 8.2 * s, y - 5.8 * s * up),
               (x + sgn * 12.2 * s, y - 4.4 * s * up),
               (x + sgn * 10.0 * s, y - 2.7 * s * up)]
        c.line([(px, py + 1.2 * s) for px, py in pts], dark, 2 if s >= 0.8 else 1)
        c.line(pts, col, 2 if s >= 0.8 else 1)
        c.line([pts[2], (pts[2][0] + sgn * 2.4 * s, pts[2][1] - 0.8 * s)], hi, 1)
        c.line([pts[3], (pts[3][0] - sgn * 0.5 * s, pts[3][1] + 1.0 * s)], hi, 1)
        c.line([pts[4], (pts[4][0], pts[4][1] + 1.2 * s)], col, 1)
    # 身体
    c.ell(x, y, 2.7 * s, 1.8 * s, dark)
    c.ell(x - 0.2 * s, y - 0.3 * s, 2.1 * s, 1.2 * s, col)
    c.px(x - 0.8 * s, y - 0.8 * s, hi)
    # 颈 / 头 / 喙
    c.line([(x + 2.0 * s, y - 0.5 * s), (x + 5.0 * s, y - 1.4 * s), (x + 7.4 * s, y - 1.4 * s)], col, 2 if s >= 0.8 else 1)
    c.ell(x + 8.0 * s, y - 1.5 * s, 1.35 * s, 1.15 * s, col)
    c.px(x + 9.2 * s, y - 1.2 * s, "G4")
    c.px(x + 8.0 * s, y - 1.9 * s, dark)
    # 尾
    c.line([(x - 2.4 * s, y + 0.2 * s), (x - 5.4 * s, y + 0.9 * s)], col, 1)
    c.px(x - 5.8 * s, y + 1.0 * s, hi)


# -- 符箓（旋转蒙版贴图） -----------------------------------------------------
_TALI_CACHE = {}


def talisman_grid(w, h, seed=0, bright=True):
    """生成一张无文字的符纸像素网格（. 透明 / 色名）。抽象朱砂符纹，绝不使用汉字。"""
    key = (w, h, seed, bright)
    if key in _TALI_CACHE:
        return _TALI_CACHE[key]
    fill = "G4" if bright else "G3"
    edge = "G2" if bright else "G1"
    shade = "G3" if bright else "G2"
    red = "R3"
    dark = "R2"
    hi = "G5" if bright else "G4"
    g = [[None] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            g[y][x] = fill
    for y in range(h):
        g[y][0] = edge
        g[y][w - 1] = edge
    for x in range(w):
        g[0][x] = edge
        g[h - 1][x] = edge
    for dx, dy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        g[dy][dx] = None
    if w >= 8 and h >= 16:
        # 左侧高光、右侧阴影
        for y in range(1, h - 1):
            g[y][1] = hi
            g[y][w - 2] = shade
        for x in range(1, w - 1):
            g[h - 2][x] = shade
        # 顶部朱砂横线
        for x in range(2, w - 2):
            g[2][x] = red
        g[3][w // 2] = dark
        # 符纹（抽象折线 / 环 / 三点）
        rng = random.Random(seed + 9)
        midx = w // 2
        cy = h // 2
        # 上半：折线
        yy = 4
        for row in range(2):
            span = [midx - 2, midx - 1, midx, midx + 1, midx + 2]
            if row == 1:
                span = [midx - 1, midx, midx + 1]
            for x in span:
                g[yy + row][x] = red
            yy += 2
        # 中段：环
        for dx, dy in ((-2, 0), (2, 0), (-1, -1), (1, -1), (-1, 1), (1, 1), (0, -2), (0, 2)):
            xx2, yy2 = midx + dx, cy + dy
            if 1 <= xx2 < w - 1 and 1 <= yy2 < h - 1:
                g[yy2][xx2] = red
        g[cy][midx] = dark
        # 下半：折线 + 三点
        yy = cy + 4
        for row in range(2):
            for x in range(midx - 2 + row, midx + 3 - row):
                if 1 <= x < w - 1 and yy + row < h - 2:
                    g[yy + row][x] = red
        for x in (midx - 1, midx + 1):
            if h >= 18:
                g[h - 4][x] = dark
    elif w >= 5:
        # 小符：朱砂点 / 竖条
        g[h // 3][w // 2] = red
        g[h // 2][w // 2] = dark
        for yy2 in range(h // 2 + 1, min(h - 1, h // 2 + 4)):
            g[yy2][w // 2] = red
    _TALI_CACHE[key] = g
    return g


def stamp_talisman(c: Canvas, cx, cy, w=12, h=22, angle=0.0, seed=0,
                   bright=True, glow_col=None, glow_strength=0.35):
    grid = talisman_grid(w, h, seed, bright)
    if glow_col:
        c.glow(cx, cy, max(w, h) * 0.95, max(w, h) * 1.02, glow_col, glow_strength, 1.5)
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    r = int(math.ceil(math.hypot(w, h) / 2)) + 2
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            lx = dx * ca + dy * sa
            ly = -dx * sa + dy * ca
            ix = int(round(lx + (w - 1) / 2.0))
            iy = int(round(ly + (h - 1) / 2.0))
            if 0 <= ix < w and 0 <= iy < h:
                cc = grid[iy][ix]
                if cc:
                    c.px(cx + dx, cy + dy, cc)


def small_sword(c: Canvas, cx, cy, ang_deg, length=8, col="G4", hi="WHITE",
                guard="G3", glow_col=None):
    """简短小剑：指向 ang 方向，用于剑雨 / 八方剑光。"""
    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a)
    nx, ny = -uy, ux
    if glow_col:
        c.glow(cx + ux * length * 0.4, cy + uy * length * 0.4, length * 1.2, length * 0.9,
               glow_col, 0.45, 1.5)
    x0, y0 = cx - ux * length * 0.35, cy - uy * length * 0.35
    x1, y1 = cx + ux * length * 0.65, cy + uy * length * 0.65
    c.line([(x0, y0), (x1, y1)], col, 2)
    c.line([(x0 + ux * 1.5, y0 + uy * 1.5), (x1 - ux * 1.2, y1 - uy * 1.2)], hi, 1)
    gx, gy = x0 + ux * length * 0.18, y0 + uy * length * 0.18
    c.line([(gx - nx * 2.0, gy - ny * 2.0), (gx + nx * 2.0, gy + ny * 2.0)], guard, 1)
    c.px(x1, y1, hi)
    c.px(x1 - ux * 1.5, y1 - uy * 1.5, hi)
    c.px(x0, y0, guard)


# ---------------------------------------------------------------------------
# 卡牌数据（与 docs/CARD_LIST.md 一致）
# ---------------------------------------------------------------------------
CARD_DATA = OrderedDict([
    ("n01", ("基础剑法", "剑招", "凡")),
    ("n02", ("吐纳", "内功", "凡")),
    ("n03", ("铁布衫", "内功", "凡")),
    ("n04", ("流云步", "身法", "良")),
    ("n05", ("心眼", "内功", "良")),
    ("n06", ("飞蝗石", "身法", "凡")),
    ("m01", ("破风斩", "剑招", "凡")),
    ("m02", ("回风落雁", "剑招", "良")),
    ("m03", ("孤鸿剑意", "内功", "良")),
    ("m04", ("断水", "剑招", "良")),
    ("m05", ("残影", "身法", "良")),
    ("m06", ("剑荡八方", "剑招", "上")),
    ("m07", ("以气御剑", "剑招", "上")),
    ("m08", ("孤注一掷", "剑招", "上")),
    ("m09", ("心剑通明", "内功", "上")),
    ("m10", ("万剑归宗", "剑招", "绝")),
    ("s01", ("银针渡穴", "丹术", "凡")),
    ("s02", ("淬毒", "丹术", "凡")),
    ("s03", ("腐骨掌", "丹术", "良")),
    ("s04", ("青囊渡", "丹术", "良")),
    ("s05", ("金针截脉", "丹术", "良")),
    ("s06", ("毒经", "内功", "良")),
    ("s07", ("以毒攻毒", "丹术", "上")),
    ("s08", ("五毒蚀心", "丹术", "上")),
    ("s09", ("百草回春", "丹术", "上")),
    ("s10", ("万蛊噬心", "丹术", "绝")),
    ("q01", ("引雷符", "符法", "凡")),
    ("q02", ("五行护身", "符法", "凡")),
    ("q03", ("太极劲", "符法", "良")),
    ("q04", ("八卦阵", "符法", "良")),
    ("q05", ("净天地神咒", "符法", "良")),
    ("q06", ("五雷正法", "符法", "上")),
    ("q07", ("定身咒", "符法", "上")),
    ("q08", ("天罡护体", "符法", "上")),
    ("q09", ("雷法·天罚", "符法", "上")),
    ("q10", ("万法归宗", "符法", "绝")),
])

TYPE_COLORS = {"剑招": "R4", "内功": "L2", "身法": "J4", "丹术": "J3", "符法": "U4"}


# ===========================================================================
# 卡牌绘制函数 n01 - n06
# ===========================================================================
def card_n01(c: Canvas):
    """基础剑法：月下斜劈的一柄长剑，简单利落。"""
    base(c, seed=101, top="K2", mid="K1", bot="K0")
    # 远山与月
    crescent(c, 13, 11, 7.2, "G3", hi="G4", cut=(2.8, -1.0), cut_scale=0.96,
             glow_col="G1", glow_strength=0.42, glow_radius=2.5)
    stars(c, 22, 101, ymax=25)
    hills(c, 40, 5, "T0", seed=101, hi="T1")
    mist(c, 32, 38, 30, 6, "T1", 0.25)
    # 斜劈后的细长月牙剑光（由左下到右上）
    sweep = quad_bezier((5, 44), (21, 15), (60, 3), 34)
    ws = [0.2 + 1.45 * max(0.0, math.sin(math.pi * i / 34)) ** 0.8 for i in range(35)]
    ribbon(c, sweep, [w + 0.8 for w in ws], "R1")
    ribbon(c, sweep, ws, "R3")
    c.line(sweep[6:24], "R4", 1)
    c.line(sweep[16:31], "G4", 1)
    # 贴刃金线
    sp2 = quad_bezier((9, 43), (25, 19), (57, 5), 26)
    c.line(sp2[:22], "G2", 1)
    c.line(sp2[8:20], "G3", 1)
    # 长剑
    sword(c, (17, 39), (53, 7), w=3.4, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G4", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=6.0, guard_w=2, guard_pos=0.22,
          tassel_col="R3", tassel_hi="R4", tassel_len=8.0, tassel_vec=(-0.5, 0.85))
    # 剑尖星芒 / 飘散火星
    sparkle(c, 52, 8, 3, core="WHITE", arm="G4")
    sparkle(c, 56, 15, 2, core="G4", arm="G3")
    for i, (x, y) in enumerate([(47, 5), (58, 9), (44, 13), (35, 27), (23, 34), (12, 41)]):
        c.px(x, y, "R4" if i % 2 else "G4")
    # 几片飞叶
    for x, y, col in ((8, 25, "R3"), (55, 28, "R2"), (40, 39, "R2")):
        c.line([(x, y), (x + 2, y - 1)], col, 1)
        c.px(x + 2, y, col)
    mist(c, 48, 35, 16, 5, "R1", 0.25)


def card_n02(c: Canvas):
    """吐纳：盘坐人影与环绕的青白气旋。"""
    base(c, seed=102, top="K3", mid="K2", bot="K0")
    stars(c, 26, 102, ymax=24)
    crescent(c, 52, 8, 4.8, "J3", hi="J4", cut=(1.9, -0.6), cut_scale=0.96,
             glow_col="J1", glow_strength=0.4)
    hills(c, 43, 4, "T0", seed=102, hi="T1")
    mist(c, 32, 40, 30, 5, "T1", 0.25)
    c.glow(32, 25, 30, 22, "T1", 0.55, 1.5)
    c.glow(32, 25, 20, 17, "L0", 0.42, 1.8)
    # 环绕气旋：四段互不相接的细弧 + 卷云尾
    arc_ribbon(c, 32, 25, 27, 18, 205, 335, "L1", 1.7, 0.25, outline="K0", n=30)
    arc_ribbon(c, 32, 25, 27, 18, 20, 145, "T2", 1.6, 0.25, outline="K0", n=30)
    arc_ribbon(c, 32, 25, 23, 15, 300, 430, "L2", 1.1, 0.18, n=28)
    arc_ribbon(c, 32, 25, 23, 15, 130, 245, "L1", 1.0, 0.18, n=26)
    for cx, cy, rr, a0, cc in ((10, 19, 4.2, 200, "L1"), (54, 19, 4.2, 340, "L1"),
                                (32, 7, 3.8, 150, "L2")):
        pts = spiral_pts(cx, cy, rr, 0.9, a0, a0 + 380, 26, 1.0, 0.82)
        c.line(pts, "K0", 2)
        c.line(pts, cc, 1)
    # 金色气点
    for i, a in enumerate(range(0, 360, 45)):
        xx = 32 + math.cos(math.radians(a)) * 25.5
        yy = 25 + math.sin(math.radians(a)) * 16.5
        c.px(xx, yy, "G4" if i % 2 else "L3")
    # 座垫与盘坐人影
    c.glow(32, 29, 17, 15, "L0", 0.42, 1.7)
    c.ell(32, 40, 21, 5, "K0")
    c.ell(32, 39, 20, 4, "T1")
    c.ell(32, 39, 18, 3, "T2")
    # 盘腿
    c.poly([(12, 39), (18, 34), (27, 35), (32, 37), (37, 35), (46, 34), (52, 39),
            (48, 43), (32, 44), (16, 43)], "K0")
    c.poly([(14, 39), (20, 35), (27, 36), (32, 38), (37, 36), (44, 35), (50, 39),
            (46, 41), (32, 42), (18, 41)], "T0")
    c.line([(15, 38), (20, 35), (27, 36), (32, 38)], "T2", 1)
    c.line([(49, 38), (44, 35), (37, 36), (32, 38)], "T1", 1)
    # 躯干
    c.poly([(26, 25), (32, 22), (38, 25), (42, 35), (39, 39), (25, 39), (22, 35)], "K0")
    c.poly([(27, 25), (32, 23), (37, 25), (41, 35), (38, 38), (26, 38), (23, 35)], "T0")
    c.line([(25, 26), (28, 24), (31, 23)], "L2", 1)
    c.line([(39, 26), (36, 24), (33, 23)], "T2", 1)
    # 手臂
    c.line([(25, 27), (19, 32), (17, 36)], "K0", 3)
    c.line([(39, 27), (45, 32), (47, 36)], "K0", 3)
    c.line([(25, 27), (20, 31), (18, 35)], "T1", 1)
    c.line([(39, 27), (44, 31), (46, 35)], "T1", 1)
    c.line([(21, 34), (18, 37)], "L1", 1)
    # 头 / 发髻
    c.ell(32, 19, 3.6, 4.0, "K0")
    c.ell(32, 18.6, 3.0, 3.4, "T0")
    c.ell(32, 14, 1.6, 1.3, "K0")
    c.line([(30, 15), (30, 12)], "G3", 1)
    c.px(31, 12, "G4")
    c.arc(32, 19, 3.4, 3.8, 180, 300, "L2", 1)
    # 丹田金点
    c.glow(32, 31, 7, 7, "G2", 0.5, 1.8)
    c.ell(32, 31, 1.6, 1.6, "G4")
    c.ell(32, 31, 0.8, 0.8, "WHITE")
    c.line([(32, 26), (32, 29)], "G2", 1)
    c.line([(32, 33), (32, 35)], "G2", 1)
    # 吸气细流
    for sx, sy in ((11, 17), (53, 17)):
        c.line(quad_bezier((sx, sy), (sx + (7 if sx < 32 else -7), 24), (32, 30), 14), "L1", 1)
    # 上方青白气团
    c.glow(32, 8, 8, 4, "L1", 0.32, 1.6)
    c.line([(28, 8), (32, 6), (36, 8)], "L2", 1)
    c.px(32, 5, "WHITE")
    c.px(29, 6, "L1")
    c.px(35, 6, "L1")
    # 细碎光点
    for x, y in ((16, 14), (49, 13), (11, 29), (54, 30), (29, 9), (37, 10), (22, 22), (43, 23)):
        sparkle(c, x, y, 1, core="WHITE", arm="L2")


def card_n03(c: Canvas):
    """铁布衫：古铜铁钟、铁甲衣纹与金色护体光。"""
    base(c, seed=103, top="K2", mid="K1", bot="K0")
    stars(c, 20, 103, ymax=22)
    # 金色护体光轮
    c.glow(32, 24, 30, 25, "G1", 0.65, 1.5)
    c.glow(32, 24, 22, 20, "G2", 0.45, 1.8)
    c.arc(32, 24, 26, 22, 200, 340, "G3", 1)
    c.arc(32, 24, 26, 22, 20, 160, "G2", 1)
    c.arc(32, 24, 29, 24, 250, 290, "G4", 1)
    c.arc(32, 24, 29, 24, 70, 110, "G4", 1)
    # 护体光竖直弧线（金钟罩）
    for sx in (-1, 1):
        for rr, cc in ((25, "G2"), (24, "G3")):
            pts = ellipse_pts(32, 25, rr, rr * 1.12, 250 if sx < 0 else 290, 250 if sx < 0 else 290, 1)
            c.line(pts, cc, 1)
    for i in range(10):
        ang = math.radians(i * 36 + 18)
        x0 = 32 + math.cos(ang) * 22
        y0 = 25 + math.sin(ang) * 21
        x1 = 32 + math.cos(ang) * 28
        y1 = 25 + math.sin(ang) * 26
        c.px(x1, y1, "G4" if i % 2 else "G3")
    # 地面光台
    c.ell(32, 43, 24, 4, "G0")
    c.ell(32, 42, 22, 3, "G1")
    c.ell(32, 42, 16, 2, "G2")
    # 钟身：多边形
    body = [(27, 9), (32, 7), (37, 9), (39, 12), (41, 17), (43, 24), (46, 31),
            (49, 35), (49, 39), (15, 39), (15, 35), (18, 31), (21, 24), (23, 17),
            (25, 12)]
    c.poly(body, "K0")
    body2 = [(27, 10), (32, 8.5), (37, 10), (38.5, 12.5), (40.5, 17), (42.5, 24),
             (45.2, 31), (47.6, 35), (47.6, 37.5), (16.4, 37.5), (16.4, 35),
             (18.8, 31), (21.5, 24), (23.5, 17), (25.5, 12.5)]
    c.poly(body2, "G2")
    # 钟身明暗
    arr = np.asarray(c.im).copy()
    bm = poly_mask(body2)
    arr[bm & (XX < 24) & (BAY < 0.65)] = PAL["G3"]
    arr[bm & (XX < 21) & (BAY < 0.35)] = PAL["G4"]
    arr[bm & (XX > 41) & (BAY < 0.7)] = PAL["G1"]
    arr[bm & (XX > 45) & (BAY < 0.5)] = PAL["G0"]
    c.im = Image.fromarray(arr)
    c.d = ImageDraw.Draw(c.im)
    # 钟顶钮
    c.arc(32, 7, 4, 4, 180, 360, "K0", 3)
    c.arc(32, 7, 4, 4, 180, 360, "G3", 2)
    c.px(30, 3, "G4")
    # 铁甲衣纹：横向甲片弧线 + 中缝
    for row, yy in enumerate((16, 22, 28, 33)):
        half = int(7 + row * 2.4)
        for xx in range(32 - half, 32 + half + 1):
            if bm[yy, xx]:
                c.px(xx, yy, "G1")
                c.px(xx, yy + 1, "G3" if (xx + row) % 3 else "G2")
        # 甲片 U 形凹口
        for k in range(-2, 3):
            xx = 32 + k * 6 - row
            if 1 <= xx < W - 1 and 12 <= yy < H - 1 and bm[yy, xx]:
                c.px(xx, yy + 1, "G0")
                c.px(xx, yy + 2, "G3")
    # 中缝与卷云纹
    c.line([(32, 11), (32, 38)], "G1", 1)
    for cy in (18, 25, 32):
        c.arc(32 - 3, cy, 3, 2.5, 40, 320, "G4", 1)
        c.arc(32 + 3, cy, 3, 2.5, 220, 140, "G4", 1)
    # 钟口厚边
    c.rect(15, 36, 49, 39, "G0")
    c.line([(15, 36), (49, 36)], "G4", 1)
    c.line([(16, 38), (48, 38)], "G2", 1)
    c.line([(15, 39), (49, 39)], "K0", 1)
    for xx in range(18, 47, 4):
        c.px(xx, 37, "G3")
    # 钟舌
    c.line([(32, 39), (32, 42)], "G1", 1)
    c.ell(32, 43, 2.4, 2.2, "K0")
    c.ell(32, 43, 1.6, 1.5, "G3")
    c.px(31, 42, "G4")
    # 金色护体光：爆裂小星与上升光粒
    for x, y, s in ((13, 14, 2), (50, 13, 2), (18, 8, 1), (46, 20, 1), (10, 27, 1),
                    (55, 30, 1), (24, 35, 1), (41, 34, 1), (27, 5, 1), (39, 5, 1)):
        sparkle(c, x, y, s, core="WHITE", arm="G4")
    for x, y in ((18, 20), (14, 31), (49, 24), (52, 36), (22, 9), (43, 8)):
        c.px(x, y, "G3")
        c.px(x, y - 1, "G4")


def card_n04(c: Canvas):
    """流云步：踏云留下的青色足印与流云飘带。"""
    base(c, seed=104, top="K2", mid="K1", bot="J0")
    stars(c, 24, 104, ymax=22)
    crescent(c, 51, 9, 5.2, "J4", hi="J5", cut=(2.0, -0.5), cut_scale=0.96,
             glow_col="J2", glow_strength=0.4)
    hills(c, 42, 5, "J0", seed=104, hi="J1")
    c.glow(32, 26, 31, 23, "J1", 0.55, 1.5)
    # 流云带
    rib1 = cubic_bezier((2, 40), (14, 47), (26, 31), (44, 36), 32) + cubic_bezier((44, 36), (52, 38), (57, 33), (62, 27), 16)[1:]
    ws = [0.3 + 1.3 * max(0.0, math.sin(math.pi * i / (len(rib1) - 1))) ** 0.7 for i in range(len(rib1))]
    ribbon(c, rib1, [w + 1.0 for w in ws], "K0")
    ribbon(c, rib1, ws, "J2")
    c.line(rib1[4:len(rib1) - 4], "J3", 1)
    rib2 = cubic_bezier((0, 30), (14, 33), (22, 45), (40, 43), 26) + cubic_bezier((40, 43), (50, 42), (56, 37), (63, 36), 14)[1:]
    ws2 = [0.3 + 1.0 * max(0.0, math.sin(math.pi * i / (len(rib2) - 1))) ** 0.8 for i in range(len(rib2))]
    ribbon(c, rib2, ws2, "J1")
    c.line(rib2[2:len(rib2) - 2], "J3", 1)
    # 卷云
    for cx, cy, r, col in ((12, 35, 5.6, "J2"), (25, 42, 4.6, "J1"), (51, 33, 5.0, "J2"), (58, 40, 3.8, "J1")):
        c.glow(cx, cy, r * 1.7, r * 1.2, "J1", 0.32, 1.5)
        pts = spiral_pts(cx, cy, r, 1.2, 180, 560, 32, 1.15, 0.75)
        c.line(pts, col, 2)
        c.line(pts, "J3" if col == "J2" else "J2", 1)
        c.px(cx + r * 0.7, cy - r * 0.5, "J4")

    # 足印：前掌 + 足弓 + 足跟 + 五趾
    def footprint(fx, fy, ang, sc):
        c.glow(fx, fy, 11.5 * sc, 9.5 * sc, "J2", 0.62, 1.6)
        a = math.radians(ang)
        ux, uy = math.cos(a), math.sin(a)
        nx, ny = -uy, ux

        def P(dx, dy):
            return (fx + (ux * dx + nx * dy) * sc, fy + (uy * dx + ny * dy) * sc)

        ff = [P(1.0, -1.7), P(2.2, -2.8), P(4.2, -2.7), P(5.4, -1.5), P(5.8, 0),
              P(5.4, 1.5), P(4.2, 2.7), P(2.2, 2.8), P(1.0, 1.7), P(0.5, 0)]
        c.poly(ff, "K0")
        ff2 = [P(1.5, -1.3), P(2.5, -2.1), P(4.0, -2.0), P(5.0, -1.1), P(5.3, 0),
               P(5.0, 1.1), P(4.0, 2.0), P(2.5, 2.1), P(1.5, 1.3), P(1.1, 0)]
        c.poly(ff2, "J4")
        c.poly([P(2.1, -1.5), P(3.5, -1.5), P(4.3, -0.6), P(3.0, 0.1)], "J5")
        c.poly([P(2.3, 0.9), P(3.6, 1.2), P(4.3, 0.5), P(3.0, 0.3)], "J3")
        ar = [P(0.9, -1.1), P(1.0, 0), P(0.9, 1.1), P(-1.0, 1.4),
              P(-2.0, 0.9), P(-2.1, -0.9), P(-1.0, -1.4)]
        c.poly(ar, "K0")
        ar2 = [P(0.8, -0.8), P(0.8, 0), P(0.8, 0.8), P(-1.0, 1.0),
               P(-1.7, 0.6), P(-1.7, -0.6), P(-1.0, -1.0)]
        c.poly(ar2, "J3")
        hl = [P(-1.6, -1.3), P(-2.8, -1.7), P(-4.0, -1.0), P(-4.4, 0.2),
              P(-3.5, 1.5), P(-2.3, 1.5), P(-1.5, 0.6), P(-1.5, -0.5)]
        c.poly(hl, "K0")
        hl2 = [P(-1.9, -1.0), P(-2.8, -1.2), P(-3.6, -0.7), P(-3.9, 0.2),
               P(-3.2, 1.0), P(-2.4, 1.1), P(-1.9, 0.5), P(-1.8, -0.4)]
        c.poly(hl2, "J4")
        c.line([P(-3.3, -0.8), P(-2.0, -0.7)], "J5", 1)
        for j, (tx, ty) in enumerate(((6.3, -1.9), (6.9, -0.6), (7.0, 0.7),
                                       (6.4, 1.9), (5.4, 2.8))):
            qx, qy = P(tx, ty)
            c.ell(qx, qy, 0.95 * sc + 0.4, 0.95 * sc + 0.4, "K0")
            c.ell(qx, qy, 0.85 * sc, 0.85 * sc, "J5" if j in (1, 2) else "J4")
        c.px(fx, fy, "WHITE")

    for fx, fy, ang, sc in ((12.5, 37.5, -20, 1.12), (23.0, 31.0, -26, 1.02),
                             (33.5, 24.0, -33, 0.94), (44.0, 16.5, -40, 0.84)):
        footprint(fx, fy, ang, sc)
    # 飘带末端光粒 / 风线
    for x0, y0, x1, y1 in ((4, 22, 18, 18), (40, 10, 55, 6), (6, 16, 15, 14), (52, 21, 60, 17)):
        c.line([(x0, y0), (x1, y1)], "J2", 1)
        c.px(x0, y0, "J4")
    for x, y in ((20, 17), (31, 11), (26, 24), (49, 26), (8, 27), (39, 35)):
        sparkle(c, x, y, 1, core="WHITE", arm="J4")
    for x, y, ss in ((15, 27, 1), (27, 19, 1), (37, 13, 1), (46, 8, 2), (55, 24, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="J4")


def card_n05(c: Canvas):
    """心眼：黑暗中睁开的金色慧眼，周围莲纹。"""
    base(c, seed=105, top="K3", mid="K2", bot="K0")
    c.glow(32, 24, 32, 26, "K3", 0.8, 1.4)
    c.glow(32, 24, 27, 22, "G1", 0.5, 1.7)
    # 背后放射金光
    for i in range(16):
        ang = math.radians(i * 22.5 + 11.25)
        r0, r1 = 15, 29 if i % 2 else 24
        c.line([(32 + math.cos(ang) * r0, 24 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 24 + math.sin(ang) * r1)], "G2" if i % 2 else "G3", 1)
    stars(c, 26, 105, ymax=42)
    # 莲纹：外圈 12 瓣金蓝
    for i in range(12):
        ang = i * 30 + 15
        petal(c, 32, 24, ang, 15, 12, 4.0, "T1", hi="G2", outline="K0", curve=1.2)
    for i in range(8):
        ang = i * 45 + 22.5
        petal(c, 32, 24, ang, 14, 8.5, 2.8, "G2", hi="G3", outline="K0", curve=0.8)
    for i in range(8):
        petal(c, 32, 24, i * 45, 14.5, 5.5, 1.8, "G3", hi="G4")
    # 眼角火焰状光须（左右）
    for sx in (-1, 1):
        for k in range(3):
            pts = quad_bezier((32 + sx * 43, 24 + (k - 1) * 4),
                              (32 + sx * (35 - k * 3), 24 + (k - 3) * 7),
                              (32 + sx * (28 - k * 2), 24 + (k - 2) * 8), 12)
            c.line(pts, "G2" if k != 1 else "G3", 1)
    # 眼睑：上下杏仁形
    upper = quad_bezier((9, 24), (32, 5), (55, 24), 30)
    lower = quad_bezier((9, 24), (32, 43), (55, 24), 30)
    lid = upper + lower[::-1]
    c.poly(lid, "K0")
    # 眼白 / 虹膜外圈
    inner_lid = quad_bezier((13, 24), (32, 10), (51, 24), 24) + quad_bezier((51, 24), (32, 38), (13, 24), 24)[::-1]
    c.poly(inner_lid, "G0")
    c.poly(inner_lid, "G1")
    # 虹膜：同心圆与放射纹
    c.ell(32, 24, 11.5, 11.5, "K0")
    c.ell(32, 24, 10.4, 10.4, "G2")
    c.ell(32, 24, 9.0, 9.0, "G3")
    c.ell(32, 24, 6.8, 6.8, "G2")
    c.ell(32, 24, 5.6, 5.6, "G3")
    c.ell(32, 24, 4.0, 4.0, "G4")
    for i in range(20):
        a = math.radians(i * 18)
        c.line([(32 + math.cos(a) * 4.5, 24 + math.sin(a) * 4.5),
                (32 + math.cos(a) * 9.8, 24 + math.sin(a) * 9.8)], "G1" if i % 2 else "G4", 1)
    # 竖瞳
    c.ell(32, 24, 2.0, 5.6, "K0")
    c.ell(32, 24, 1.0, 4.4, "R1")
    c.px(32, 21, "R3")
    # 眼神光
    c.ell(27.5, 19.5, 2.5, 1.6, "WHITE")
    c.ell(37.5, 29.5, 1.2, 0.9, "G5")
    sparkle(c, 38, 18, 2, core="WHITE", arm="G4")
    # 眼睑亮边
    c.line(upper, "G4", 2)
    c.line(upper, "G5", 1)
    c.line(lower, "G3", 2)
    c.line(lower[4:26], "G2", 1)
    # 眼睑上的小卷纹
    for sx in (-1, 1):
        c.arc(32 + sx * 17, 25, 4.5, 3.0, 20 if sx > 0 else 160, 160 if sx > 0 else 340, "G2", 1)
    # 四周金尘
    for x, y, s in ((12, 12, 1), (51, 11, 2), (7, 28, 1), (57, 33, 1), (22, 42, 1),
                    (44, 42, 1), (50, 39, 2), (17, 4, 1), (32, 3, 2)):
        sparkle(c, x, y, s, core="WHITE", arm="G4")


def card_n06(c: Canvas):
    """飞蝗石：数枚疾飞的黑石划出弧光。"""
    base(c, seed=106, top="K2", mid="K1", bot="J0")
    stars(c, 22, 106, ymax=22)
    crescent(c, 56, 7, 4.2, "J3", hi="J4", cut=(1.6, -0.5), cut_scale=0.96,
             glow_col="J1", glow_strength=0.35)
    hills(c, 43, 5, "J0", seed=106, hi="J1")
    mist(c, 32, 38, 30, 6, "J1", 0.3)
    # 破空弧线
    trails = [((2, 43), (18, 25), (41, 17)),
              ((3, 45), (16, 40), (27, 30)),
              ((14, 45), (33, 38), (51, 32)),
              ((2, 36), (9, 28), (16, 23)),
              ((19, 20), (27, 10), (34, 9)),
              ((0, 30), (6, 33), (9, 36))]
    for i, (p0, p1, p2) in enumerate(trails):
        pts = quad_bezier(p0, p1, p2, 26)
        ws = [0.15 + (1.2 if i < 3 else 0.8) * max(0.0, math.sin(math.pi * j / 26)) ** 0.8
              for j in range(27)]
        c.glow_poly(pts, 5.0, "J1", 0.42, 1.5)
        ribbon(c, pts, [w + 0.8 for w in ws], "K0")
        ribbon(c, pts, ws, "J2")
        c.line(pts[4:-2], "J3", 1)
        for j in range(5, len(pts) - 2, 4):
            c.px(pts[j][0], pts[j][1] - 1, "J4")
    # 飞蝗石：黑石 + 青缘 + 棱面
    stones = [(47, 16, 7.4, 0.2), (30.5, 29.5, 5.8, 0.0), (54.5, 31.5, 4.2, 0.5),
              (18.5, 22, 3.6, 0.3), (37, 8.0, 3.2, 0.4), (11.5, 36, 2.4, 0.8)]
    for i, (sx, sy, sr, rot) in enumerate(stones):
        rng = random.Random(600 + i)
        n = 8
        pts = []
        for j in range(n):
            ang = rot + j * 2 * math.pi / n
            rr = sr * rng.uniform(0.80, 1.12)
            pts.append((sx + math.cos(ang) * rr, sy + math.sin(ang) * rr * 0.86))
        # 外描边
        c.poly([(sx + (x - sx) * 1.12, sy + (y - sy) * 1.12) for x, y in pts], "K0")
        c.poly(pts, "K1")
        # 暗面
        c.poly([(sx + (x - sx) * 0.72 + 0.14 * sr, sy + (y - sy) * 0.72 + 0.18 * sr) for x, y in pts], "T0")
        # 迎光棱面
        lit = [p for p in pts if ((p[0] - sx) + (p[1] - sy)) < -0.25 * sr]
        if len(lit) >= 2:
            c.poly([(sx - 0.25 * sr, sy - 0.3 * sr)] + lit, "S1")
            c.line([lit[0], (sx - 0.25 * sr, sy - 0.3 * sr)], "J3", 1)
            c.line([lit[0], lit[1]], "J4", 1)
        # 上缘轮廓高光
        for j in range(n):
            a = (pts[j][0] - sx, pts[j][1] - sy)
            b = (pts[(j + 1) % n][0] - sx, pts[(j + 1) % n][1] - sy)
            if a[0] + a[1] < -0.35 * sr and b[0] + b[1] < -0.35 * sr:
                c.line([pts[j], pts[(j + 1) % n]], "J3", 1)
        # 裂纹
        if sr > 4:
            c.line([(sx - 0.1 * sr, sy - 0.1 * sr), (sx + 0.3 * sr, sy + 0.2 * sr),
                    (sx + 0.2 * sr, sy + 0.5 * sr)], "K0", 1)
            c.line([(sx - 0.5 * sr, sy - 0.2 * sr), (sx - 0.2 * sr, sy + 0.2 * sr)], "K0", 1)
            c.px(sx - 0.35 * sr, sy - 0.4 * sr, "J4")
        else:
            c.px(sx - 0.3 * sr, sy - 0.3 * sr, "J4")
    # 星芒与碎屑
    sparkle(c, 41, 14, 2, core="WHITE", arm="J4")
    sparkle(c, 57, 4, 2, core="WHITE", arm="J4")
    sparkle(c, 23, 35, 1, core="WHITE", arm="J4")
    for x, y in ((13, 17), (36, 40), (28, 5), (58, 23), (8, 31), (45, 43)):
        c.px(x, y, "J4")
    for x0, y0, x1, y1 in ((2, 20, 12, 16), (35, 44, 50, 40), (44, 2, 54, 2)):
        c.line([(x0, y0), (x1, y1)], "J2", 1)


# ===========================================================================
# 卡牌绘制函数 m01 - m05
# ===========================================================================
def card_m01(c: Canvas):
    """破风斩：青色弯月风刃与劈下的长剑。"""
    base(c, seed=201, top="K2", mid="K1", bot="T0")
    stars(c, 18, 201, ymax=22)
    hills(c, 43, 4, "T0", seed=201, hi="T1")
    c.glow(32, 23, 32, 24, "T1", 0.55, 1.5)
    c.glow(36, 25, 22, 18, "L0", 0.35, 1.8)
    # 远处风线
    for p0, p1, col in [((0, 17), (16, 12), "T2"), ((3, 25), (15, 23), "T1"),
                        ((40, 44), (60, 41), "T1"), ((44, 5), (58, 3), "T2")]:
        c.line([p0, p1], col, 1)
    # 大弯月风刃（右侧）＋ 内侧亮刃
    arc_ribbon(c, 30, 22, 26, 24, -85, 105, "L1", 4.6, 0.2, outline="K0", n=30)
    arc_ribbon(c, 30, 22, 26, 24, -73, 92, "L2", 2.4, 0.15, n=28)
    arc_ribbon(c, 30, 22, 25, 23, -50, 68, "L3", 0.9, 0.1, n=26)
    # 次级风弧
    arc_ribbon(c, 25, 25, 21, 16, -150, -25, "T2", 2.0, 0.15, n=22)
    arc_ribbon(c, 30, 24, 16, 20, 110, 205, "L0", 1.6, 0.1, n=18)
    for a0, a1 in [(-160, -55), (120, 205)]:
        c.line(ellipse_pts(30, 22, 29, 26, a0, a1, 18), "T2", 1)
    # 赤金刀气（贴剑身左侧）
    trail = quad_bezier((6, 27), (14, 13), (28, 4), 22)
    wt = [0.2 + 1.5 * max(0.0, math.sin(math.pi * i / 22)) ** 0.9 for i in range(23)]
    ribbon(c, trail, wt, "R2")
    c.line(trail[5:19], "G3", 1)
    # 劈下的长剑
    sword(c, (14, 3), (37, 30), w=3.2, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G4", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=6.5, guard_w=2, guard_pos=0.21,
          tassel_col="R3", tassel_hi="R4", tassel_len=7.0, tassel_vec=(-0.85, 0.15))
    # 剑尖风爆
    sparkle(c, 37, 30, 3, core="WHITE", arm="G4")
    spark_burst(c, 37, 30, 6, "L2", "WHITE", 6, seed=3)
    # 金红火星
    for x, y in ((17, 9), (22, 26), (30, 34), (45, 30), (52, 24), (49, 10), (10, 20)):
        sparkle(c, x, y, 1, core="WHITE", arm="G4")
    for x, y in ((12, 33), (24, 16), (46, 36), (55, 17)):
        c.px(x, y, "R4")
    # 被风卷起的碎叶
    for x, y in ((8, 12), (49, 39), (57, 30)):
        c.line([(x, y), (x + 3, y - 2)], "R2", 1)
        c.px(x + 3, y - 2, "R3")


def card_m02(c: Canvas):
    """回风落雁：空中回旋剑光与惊起落雁。"""
    base(c, seed=202, top="K3", mid="K2", bot="K0")
    stars(c, 26, 202, ymax=24)
    crescent(c, 12, 10, 5.4, "G3", hi="G4", cut=(2.0, -0.8), cut_scale=0.96,
             glow_col="G1", glow_strength=0.4)
    # 回旋剑光：三道螺旋弧 + 一道外弧
    for k, (a0, turn, r0, r1, col, w0, w1) in enumerate([
        (25, 325, 5.0, 23.0, "G3", 0.4, 1.5),
        (205, 325, 5.0, 22.0, "R3", 0.4, 1.6),
        (115, 300, 4.0, 17.0, "G4", 0.3, 1.0),
    ]):
        pts = spiral_pts(28, 25, r0, r1, a0, a0 + turn, 44, 1.0, 0.8)
        ws = [w0 + (w1 - w0) * i / 44 for i in range(45)]
        ribbon(c, pts, [w + 0.8 for w in ws], "K0")
        ribbon(c, pts, ws, col)
        c.line(pts[8:38], "G4" if col != "G3" else "G4", 1)
    arc_ribbon(c, 28, 25, 24, 17, 150, 300, "R2", 1.1, 0.15, n=22)
    arc_ribbon(c, 28, 25, 24, 17, 330, 480, "G2", 1.0, 0.15, n=22)
    # 旋心长剑
    c.glow(27, 25, 15, 11, "G1", 0.42, 1.7)
    sword(c, (13, 34), (43, 17), w=2.9, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G4", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=5.5, guard_w=2, guard_pos=0.24,
          tassel_col="R3", tassel_hi="R4", tassel_len=7.0, tassel_vec=(-0.3, 1.0))
    # 旋转轨迹上的碎光
    for ang in range(10, 360, 44):
        a = math.radians(ang)
        xx = 28 + math.cos(a) * 22
        yy = 25 + math.sin(a) * 16
        c.px(xx, yy, "G4" if ang % 88 == 10 else "R4")
    # 惊起落雁
    goose(c, 49.5, 11.5, s=1.12, up=1.0, col="BONE", hi="WHITE", dark="K3")
    goose(c, 57.0, 20.5, s=0.82, up=0.9, col="M1", hi="WHITE", dark="K2")
    goose(c, 39.0, 5.0, s=0.66, up=1.0, col="BONE", hi="WHITE", dark="K2")
    goose(c, 58.0, 5.0, s=0.48, up=0.8, col="M1", hi="BONE", dark="K2")
    # 芦苇
    for i, (bx, tx, th) in enumerate([(2, 7, 29), (7, 4, 32), (11, 15, 33),
                                      (16, 21, 36), (20, 26, 38)]):
        pts = quad_bezier((bx, 46), ((bx + tx) / 2 + 1, (46 + th) / 2), (tx, th), 16)
        c.line(pts, "T1" if i % 2 else "T2", 1)
        c.line([(tx, th), (tx - 2, th - 4)], "G2", 1)
        c.ell(tx - 2, th - 4, 1.2, 2.1, "G1")
        c.px(tx - 2, th - 6, "G3")
        c.px(tx - 2, th - 5, "G2")
    # 飘羽 / 光点
    for x, y in ((34, 34), (50, 30), (9, 22), (24, 9), (58, 32)):
        sparkle(c, x, y, 1, core="WHITE", arm="G4")
    c.line([(38, 32), (41, 30)], "BONE", 1)
    c.line([(41, 30), (43, 31)], "M1", 1)
    c.line([(6, 20), (9, 18)], "M1", 1)


def card_m03(c: Canvas):
    """孤鸿剑意：孤雁掠过赤月，一柄剑悬浮于空。"""
    base(c, seed=203, top="K2", mid="K1", bot="T0")
    stars(c, 25, 203, ymax=30)
    # 赤月
    moon_disc(c, 32, 18, 13.5, base_col="R2", hi="R4", dim="R1", glow_col="R1",
              seed=203, craters=True, glow_radius=2.35, glow_strength=0.55)
    c.arc(32, 18, 15.8, 15.8, 190, 350, "G2", 1)
    c.arc(32, 18, 15.8, 15.8, 15, 140, "R1", 1)
    # 月前流云
    for cx, cy, rx, ry in ((12, 27, 12, 3.2), (51, 29, 13, 3.2), (25, 33, 14, 2.6)):
        c.glow(cx, cy, rx, ry, "T1", 0.55, 1.3)
        c.glow(cx + 3, cy - 1, rx * 0.6, ry * 0.7, "T2", 0.35, 1.4)
    # 掠月孤雁（剪影）
    goose(c, 29.5, 13.2, s=1.02, up=1.0, col="K0", hi="G4", dark="K0")
    goose(c, 55, 8, s=0.52, up=0.9, col="M1", hi="WHITE", dark="K2")
    goose(c, 58, 14, s=0.36, up=0.9, col="T3", hi="M1", dark="K2")
    # 悬浮的剑与环
    c.glow(32, 37, 18, 14, "G1", 0.5, 1.7)
    c.glow(32, 23, 14, 10, "R1", 0.35, 1.8)
    c.ring(32, 37, 12.5, 4.2, "G2", 1)
    c.arc(32, 37, 12.5, 4.2, 200, 340, "G4", 1)
    c.arc(32, 37, 12.5, 4.2, 20, 160, "G3", 1)
    sword(c, (32, 22.5), (32, 45.5), w=3.3, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G5", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=8.0, guard_w=2, guard_pos=0.25,
          tassel_col="R4", tassel_hi="R5", tassel_len=8.0, tassel_vec=(-0.8, -0.45))
    # 剑身金光
    c.line([(30, 30), (30, 41)], "G3", 1)
    c.px(32, 45, "WHITE")
    sparkle(c, 32, 22, 2, core="WHITE", arm="G4")
    sparkle(c, 22, 38, 1, core="WHITE", arm="G4")
    sparkle(c, 43, 34, 1, core="WHITE", arm="G4")
    # 升腾金粒 / 落羽
    for x, y in ((21, 21), (45, 22), (16, 34), (49, 39), (26, 43), (39, 43), (20, 14)):
        c.px(x, y, "G4" if y % 2 else "G3")
        c.px(x, y - 1, "G2")
    for x, y in ((37, 29), (20, 30)):
        c.line([(x, y), (x + 3, y + 1)], "G3", 1)
        c.px(x + 4, y + 1, "G4")
    # 近地雾与远山
    hills(c, 45, 3, "T0", seed=203, hi="T1")
    mist(c, 32, 43, 30, 4, "T1", 0.35)


def card_m04(c: Canvas):
    """断水：一剑劈开水面，水幕两分。"""
    base(c, seed=204, top="K2", mid="K1", bot="K0")
    stars(c, 20, 204, ymax=18)
    crescent(c, 52, 8, 5.2, "G3", hi="G4", cut=(2.0, -0.7), cut_scale=0.96,
             glow_col="G1", glow_strength=0.38)
    hills(c, 25, 3, "T0", seed=204, hi="T1")
    # 水面底色
    c.poly([(0, 25), (63, 25), (63, 47), (0, 47)], "T0")
    arr = np.asarray(c.im).copy()
    wm = (YY >= 25)
    arr[wm & (BAY < np.clip((YY - 25) / 20.0, 0, 1) * 0.9)] = PAL["K1"]
    c.im = Image.fromarray(arr)
    c.d = ImageDraw.Draw(c.im)
    # 劈开的两片水幕
    left_edge = [(0, 28.5), (4, 28), (8, 26), (12, 22), (16, 16), (19, 12),
                 (21, 11.5), (22.5, 13), (22.5, 18), (21.5, 23), (22.5, 28),
                 (25, 33), (27, 40), (28, 47)]
    right_edge = [(64, 28.5), (60, 28), (56, 26), (52, 22), (48, 16), (45, 12),
                  (43, 11.5), (41.5, 13), (41.5, 18), (42.5, 23), (41.5, 28),
                  (39, 33), (37, 40), (36, 47)]
    lp = left_edge + [(0, 47)]
    rp = right_edge + [(64, 47)]
    c.poly(lp, "T1")
    c.poly(rp, "T1")
    lm, rm = poly_mask(lp), poly_mask(rp)
    wm2 = lm | rm
    # 水幕明暗（上亮下暗）
    c.dither(wm2 & (YY < 29) & (BAY < 0.55), "T2")
    c.dither(wm2 & (YY < 22) & (BAY < 0.42), "L0")
    c.dither(wm2 & (YY > 34) & (BAY < 0.5), "T0")
    c.dither(wm2 & (YY > 40) & (BAY < 0.7), "K1")
    # 水幕上缘泡沫亮边（只亮浪尖，不整条发白）
    c.line(left_edge[3:10], "T2", 2)
    c.line(left_edge[4:9], "L1", 2)
    c.line(left_edge[5:8], "L2", 1)
    c.line(left_edge[6:8], "L3", 1)
    c.line(right_edge[3:10], "T2", 2)
    c.line(right_edge[4:9], "L1", 2)
    c.line(right_edge[5:8], "L2", 1)
    c.line(right_edge[6:8], "L3", 1)
    # 水幕内流纹（弧线）
    c.arc(21, 27, 10, 12, 190, 320, "T2", 1)
    c.arc(21, 27, 6.5, 8.5, 190, 320, "L0", 1)
    c.arc(43, 27, 10, 12, 220, 350, "T2", 1)
    c.arc(43, 27, 6.5, 8.5, 220, 350, "L0", 1)
    c.line([(5, 33), (13, 32), (18, 35)], "T2", 1)
    c.line([(59, 33), (51, 32), (46, 35)], "T2", 1)
    for yy in (31, 35, 39, 43):
        for xx in range(2, 22, 5):
            c.line([(xx, yy), (xx + 2, yy - 1)], "T2" if yy < 40 else "T1", 1)
        for xx in range(42, 62, 5):
            c.line([(xx, yy), (xx + 2, yy - 1)], "T2" if yy < 40 else "T1", 1)
    # 中缝：幽深海沟
    c.poly([(28, 47), (26, 33), (28, 27), (32, 25), (36, 27), (38, 33), (36, 47)], "K0")
    c.glow(32, 31, 5, 9, "L0", 0.35, 1.6)
    # 水花
    rng = random.Random(204)
    for i in range(22):
        side = -1 if i % 2 else 1
        rad = rng.uniform(2, 12)
        xx = 32 + side * (4 + rad * 0.7)
        yy = 24 - rad * 0.9 + rng.uniform(-1, 3)
        c.px(xx, yy, rng.choice(["L2", "L3", "S3", "WHITE"]))
    for x, y in ((18, 8), (21, 7), (24, 9), (42, 8), (45, 7), (47, 9),
                 (14, 14), (50, 14), (27, 15), (37, 16)):
        c.px(x, y, "L2" if (x + y) % 3 else "WHITE")
        c.px(x + 1, y + 1, "L1")
    # 劈下的巨剑
    c.glow(32, 15, 12, 18, "G1", 0.42, 1.6)
    sword(c, (32, 1), (32, 29), w=3.8, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G4", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=8.5, guard_w=2, guard_pos=0.25,
          tassel_col="R3", tassel_hi="R4", tassel_len=7.0, tassel_vec=(0.7, 0.55))
    # 冲击与裂水光弧
    sparkle(c, 32, 29, 3, core="WHITE", arm="G4")
    spark_burst(c, 32, 29, 7, "L2", "WHITE", 8, seed=2)
    for sx, xy in ((-1, (26, 22, 18, 17)), (1, (38, 22, 46, 17))):
        a0 = 200 if sx < 0 else 340
        arc_ribbon(c, 32, 29, 18, 15, a0 - 40, a0 + 40, "S3", 1.6, 0.1, n=14)
    # 飞溅水珠
    for x, y in ((12, 21), (8, 19), (51, 20), (56, 18), (30, 20), (34, 21)):
        c.px(x, y, "L3")
    for x, y in ((24, 30), (40, 30), (29, 36), (35, 35)):
        sparkle(c, x, y, 1, core="WHITE", arm="L2")


def _lunge(c: Canvas, ox, oy, *, body="K0", body2="K1", rim="J4", rim2="J3",
           scarf="R4", scarf_hi="R5", blade="S2", edge="S3", glint="S4",
           guard="G3", grip="G1", hair="K0"):
    """向右突刺的剑客剪影（ox, oy 为双脚之间的落点）。"""
    def P(x, y):
        return (ox + x, oy + y)

    # 后腿
    c.line([P(-1, -11), P(-6, -6), P(-10, -1), P(-13, 0)], body2, 4)
    c.line([P(-1, -11), P(-6, -6), P(-10, -1), P(-13, 0)], body, 3)
    c.line([P(-13, 0), P(-8, 0)], body, 2)
    # 后臂
    c.line([P(-1, -18), P(-5, -14), P(-7, -16)], body, 3)
    # 衣摆
    c.poly([P(-2, -10), P(-7, -9), P(-12, -5), P(-9, -4), P(-4, -6)], body2)
    # 躯干
    c.poly([P(-3, -20), P(3, -20), P(5, -16), P(4, -10), P(1, -8), P(-2, -8), P(-4, -12), P(-4, -17)], body)
    # 前腿
    c.line([P(1, -11), P(6, -6), P(10, -1), P(13, 0)], body2, 4)
    c.line([P(1, -11), P(6, -6), P(10, -1), P(13, 0)], body, 3)
    c.line([P(13, 0), P(9, 0)], body, 2)
    # 头与高马尾
    c.ell(ox + 1.5, oy - 22.5, 2.8, 2.9, hair)
    c.ell(ox - 1.0, oy - 25.8, 1.5, 1.4, hair)
    c.line([P(-2.2, -25.5), P(-4.8, -24.3)], hair, 2)
    c.line([P(-1.4, -16.5), P(-1.6, -14.5)], hair, 2)
    # 前臂 + 手
    c.line([P(3, -18), P(8, -14.5), P(11, -16)], body, 3)
    # 长剑
    sword(c, P(8, -15), P(25, -23), w=2.2, blade=blade, edge=edge, glint=glint,
          dark=blade, guard=guard, guard_hi=guard, grip=grip, grip_hi=guard,
          pommel=guard, guard_span=4.0, guard_w=1, guard_pos=0.24, hilt=True)
    c.ell(ox + 11, oy - 16, 1.3, 1.3, body)
    # 红围巾
    sc = cubic_bezier(P(-1, -20), P(-7, -25), P(-10, -15), P(-17, -21), 20)
    widths = [0.4 + 1.2 * max(0.0, math.sin(math.pi * i / 20)) ** 0.8 for i in range(21)]
    ribbon(c, sc, [w + 0.9 for w in widths], "K0")
    ribbon(c, sc, widths, scarf)
    c.line(sc[3:15], scarf_hi, 1)
    # 轮廓亮边
    c.line([P(-2, -20.5), P(2, -20.5)], rim, 1)
    c.line([P(3.2, -19), P(4.6, -16.5)], rim, 1)
    c.line([P(3, -11), P(5, -8.5)], rim2, 1)
    c.line([P(4, -7.5), P(8, -2.5)], rim2, 1)
    c.arc(ox + 1.5, oy - 22.5, 2.8, 2.9, 275, 390, rim, 1)
    c.px(ox + 2.6, oy - 22.6, rim)


def card_m05(c: Canvas):
    """残影：三个重叠的剑客剪影与残影。"""
    base(c, seed=205, top="K2", mid="K1", bot="J0")
    stars(c, 24, 205, ymax=22)
    # 冷月与远山
    moon_disc(c, 51, 12, 8.5, base_col="T2", hi="T3", dim="T1", glow_col="T2",
              seed=205, craters=False, glow_radius=2.0, glow_strength=0.35)
    hills(c, 44, 4, "T0", seed=205, hi="T1")
    mist(c, 30, 40, 32, 5, "T1", 0.32)
    # 速度线
    for y, x0, x1, col in ((22, 2, 24, "T2"), (26, 6, 30, "T1"), (30, 2, 22, "T2"),
                           (35, 0, 12, "T1"), (20, 30, 46, "T1"), (39, 6, 62, "T1")):
        c.line([(x0, y), (x1, y)], col, 1)
    # 残影一（最淡）：直接用青墨色画轮廓
    _lunge(c, 13, 42, body="T2", body2="T1", rim="J3", rim2="T2",
           scarf="T2", scarf_hi="T3", blade="T3", edge="J3", glint="J3",
           guard="G1", grip="G1", hair="T0")
    # 残影二
    _lunge(c, 25, 42, body="T2", body2="T1", rim="J4", rim2="J3",
           scarf="T3", scarf_hi="J4", blade="S1", edge="S2", glint="S2",
           guard="G2", grip="G1", hair="K0")
    # 实体剑客
    c.glow(41, 30, 16, 14, "J1", 0.32, 1.6)
    _lunge(c, 37, 43, body="K0", body2="K1", rim="J4", rim2="J3",
           scarf="R4", scarf_hi="R5", blade="S2", edge="S3", glint="S4",
           guard="G3", grip="G1", hair="K0")
    # 残影拉丝
    for y, x0, x1 in ((29, 4, 28), (24, 8, 32), (34, 2, 20)):
        c.line([(x0, y), (x1, y)], "J2", 1)
        c.px(x0, y, "J4")
    # 剑光碎屑
    for x, y in ((57, 17), (54, 21), (31, 17), (17, 20), (9, 30), (49, 38)):
        sparkle(c, x, y, 1, core="WHITE", arm="J4")
    for x, y in ((40, 14), (16, 27), (30, 28)):
        c.px(x, y, "R3")


# ===========================================================================
# 卡牌绘制函数 m06 - m10
# ===========================================================================
def card_m06(c: Canvas):
    """剑荡八方：八方剑光组成的放射阵。"""
    base(c, seed=206, top="K2", mid="K1", bot="K0")
    stars(c, 16, 206, ymax=20)
    c.glow(32, 24, 33, 28, "R1", 0.62, 1.5)
    c.glow(32, 24, 23, 21, "R2", 0.42, 1.75)
    c.glow(32, 24, 13, 12, "G1", 0.6, 1.8)
    # 八方之间的细光丝
    for i in range(16):
        ang = math.radians(i * 22.5 + 11.25)
        r0 = 9 + (i % 2) * 3
        r1 = 22 + (i % 3) * 2.5
        c.line([(32 + math.cos(ang) * r0, 24 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 24 + math.sin(ang) * r1)],
               "G2" if i % 2 else "R3", 1)
    # 八枚向外放射的剑光
    for i in range(8):
        a = i * 45.0
        ar = math.radians(a)
        ux, uy = math.cos(ar), math.sin(ar)
        nx, ny = -uy, ux
        r0, r1 = 11.0, (25.5 if i % 2 == 0 else 23.5)
        w = 2.6 if i % 2 == 0 else 2.2
        def P(r, d=0.0):
            return (32 + ux * r + nx * d, 24 + uy * r + ny * d)
        c.glow_poly([P(r0), P(r1)], 6.0, "G2", 0.5, 1.5)
        c.poly([P(r0, w), P(r1, 0), P(r0, -w)], "G4", outline="K0")
        c.line([P(r0 + 0.8, 0), P(r1 - 1.0, 0)], "WHITE", 1)
        c.line([P(r0, w * 0.7), P(r1 - 2, 0)], "G5", 1)
        # 小护手
        c.line([P(r0 + 0.8, -2.8), P(r0 + 0.8, 2.8)], "K0", 3)
        c.line([P(r0 + 0.8, -2.6), P(r0 + 0.8, 2.6)], "G3", 1)
        c.px(P(r0 + 4, -1)[0], P(r0 + 4, -1)[1], "WHITE")
        sparkle(c, P(r1 + 0.2)[0], P(r1 + 0.2)[1], 1, core="WHITE", arm="G4")
    # 冲击环
    c.arc(32, 24, 13, 13, 20, 160, "R4", 1)
    c.arc(32, 24, 13, 13, 200, 340, "G3", 1)
    c.arc(32, 24, 17, 17, 30, 120, "R2", 1)
    c.arc(32, 24, 17, 17, 210, 300, "G2", 1)
    # 中央主剑
    c.glow(32, 24, 12, 16, "G2", 0.6, 1.7)
    sword(c, (32, 36), (32, 12.5), w=3.8, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G5", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=9.0, guard_w=2, guard_pos=0.25,
          tassel_col="R3", tassel_hi="R4", tassel_len=5.5, tassel_vec=(0.5, 0.85))
    sparkle(c, 32, 12, 3, core="WHITE", arm="G4")
    spark_burst(c, 32, 24, 8, "R3", "WHITE", 8, seed=6)
    # 火星
    rng = random.Random(206)
    for _ in range(16):
        ang = rng.uniform(0, 6.28)
        rad = rng.uniform(14, 30)
        x = 32 + math.cos(ang) * rad
        y = 24 + math.sin(ang) * rad * 0.86
        c.px(x, y, rng.choice(["R4", "G4", "G3", "R3"]))
    for x, y in ((9, 6), (54, 5), (5, 40), (58, 41)):
        sparkle(c, x, y, 1, core="G4", arm="R3")


def card_m07(c: Canvas):
    """以气御剑：手捻剑诀，气流环绕飞剑。"""
    base(c, seed=207, top="K3", mid="K2", bot="K0")
    stars(c, 26, 207, ymax=24)
    hills(c, 45, 3, "T0", seed=207, hi="T1")
    # 剑周围气旋
    c.glow(43, 18, 26, 20, "T1", 0.6, 1.5)
    c.glow(43, 18, 17, 14, "L0", 0.45, 1.8)
    arc_ribbon(c, 43, 18, 21, 13, 160, 410, "L1", 2.2, 0.15, outline="K0", n=32)
    arc_ribbon(c, 43, 18, 17, 10, -40, 170, "L2", 1.6, 0.12, n=26)
    arc_ribbon(c, 43, 18, 25, 17, 270, 380, "T2", 1.8, 0.12, n=22)
    # 气旋金点
    for i in range(10):
        a = math.radians(i * 36 + 12)
        c.px(43 + math.cos(a) * 21, 18 + math.sin(a) * 13, "G4" if i % 2 else "L3")
    # 飞剑
    c.glow(43, 16, 15, 12, "G1", 0.5, 1.7)
    sword(c, (29, 29), (55, 7), w=3.1, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G4", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=6.5, guard_w=2, guard_pos=0.23,
          tassel_col="R3", tassel_hi="R4", tassel_len=7.0, tassel_vec=(-0.75, 0.55))
    sparkle(c, 55, 7, 2, core="WHITE", arm="G4")
    # 手与袖（左下）
    # 袖口
    c.poly([(0, 47), (2, 40), (9, 34), (18, 36), (21, 41), (18, 47)], "K0")
    c.poly([(1, 47), (4, 41), (10, 36), (17, 37), (20, 41), (17, 46)], "T0")
    c.poly([(3, 45), (6, 40), (11, 37), (15, 38)], "T1")
    c.line([(8, 36), (13, 35), (18, 36), (20, 40)], "G2", 1)
    c.line([(10, 35), (15, 34.5), (19, 36)], "G3", 1)
    # 手腕 / 掌
    c.poly([(10, 36), (14, 30), (22, 30), (25, 35), (22, 39), (15, 39)], "K0")
    c.poly([(11, 35.5), (14.5, 30.5), (21.5, 30.5), (24, 35), (21.5, 38), (15.5, 38)], "BONE")
    c.poly([(12, 33), (15, 31), (20, 31), (22, 33), (18, 35), (14, 35)], "CREAM")
    # 手指：食指 / 中指（剑指）；无名指 / 小指屈起；拇指
    for (x0, y0, x1, y1) in ((14.5, 31, 13.5, 21.0), (17.4, 31, 17.2, 19.0)):
        c.line([(x0, y0), (x1, y1)], "K0", 4)
        c.line([(x0, y0), (x1, y1)], "BONE", 2)
        c.line([(x0 - 0.4, y0 - 1), (x1 - 0.4, y1 + 0.5)], "CREAM", 1)
        c.px(x1, y1 - 1, "CREAM")
        c.px(x1 - 1, y1 - 1, "G4")
    c.line([(20, 31), (20.8, 26.5)], "K0", 4)
    c.line([(20, 31), (20.8, 26.5)], "BONE", 2)
    c.px(20.4, 26.5, "CREAM")
    c.line([(22.5, 34), (23.8, 30.5)], "K0", 4)
    c.line([(22.5, 34), (23.8, 30.5)], "BONE", 2)
    c.px(23.2, 31.0, "CREAM")
    # 拇指
    c.line([(13, 34), (8.5, 30.5)], "K0", 4)
    c.line([(13, 34), (8.5, 30.5)], "BONE", 2)
    c.px(9.5, 30.5, "CREAM")
    # 掌纹 / 阴影
    c.line([(14, 35), (18, 36), (22, 35)], "G2", 1)
    c.line([(19, 36.5), (21, 38)], "M0", 1)
    c.line([(15.5, 32.5), (17.5, 34.5)], "G2", 1)
    c.line([(20, 32.8), (21.4, 34.2)], "G2", 1)
    # 指诀灵光
    c.glow(17, 20, 9, 9, "G2", 0.5, 1.7)
    c.glow(17, 20, 6, 6, "L2", 0.45, 1.8)
    sparkle(c, 17, 20, 3, core="WHITE", arm="G4")
    # 指尖引出的气流丝线
    for p1, p2, col in [((16, 19), (24, 10), "L2"), ((18, 19), (28, 16), "G3"), ((17, 21), (22, 26), "L1")]:
        pts = quad_bezier((17, 20), p1, p2, 14)
        c.line(pts, col, 1)
    # 指尖到剑身的气流
    q = quad_bezier((19, 20), (29, 4), (36, 25), 18)
    c.line(q, "L1", 1)
    c.line(q[3:14], "G3", 1)
    # 四周光点
    for x, y in ((26, 17), (34, 7), (50, 30), (56, 24), (22, 12), (38, 33)):
        sparkle(c, x, y, 1, core="WHITE", arm="L2")


def card_m08(c: Canvas):
    """孤注一掷：血染长剑与骰子，决绝一搏。"""
    base(c, seed=208, top="K3", mid="K1", bot="R0")
    # 背后血色圆环与斜向血线
    c.glow(32, 25, 30, 24, "R1", 0.42, 1.5)
    for i in range(8):
        a = math.radians(i * 45 + 9)
        r0, r1 = 17, 26 + (i % 3) * 2
        c.line([(30 + math.cos(a) * r0, 24 + math.sin(a) * r0 * 0.82),
                (30 + math.cos(a) * r1, 24 + math.sin(a) * r1 * 0.82)],
               "R2" if i % 2 else "R1", 1)
    c.arc(31, 24, 24, 19, 200, 340, "R2", 1)
    c.arc(31, 24, 24, 19, 20, 150, "G1", 1)
    stars(c, 12, 208, ymax=20, bright=0.08)
    # 斜劈长剑（沾血）
    c.glow(29, 24, 22, 22, "R1", 0.42, 1.6)
    sword(c, (14, 42), (45, 5), w=3.3, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G4", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=7.0, guard_w=2, guard_pos=0.215,
          tassel_col="R3", tassel_hi="R4", tassel_len=7.0, tassel_vec=(-0.65, 0.75))
    # 血染剑身（沿刃口一缕）
    for i in range(13):
        t = 0.55 + i * 0.030
        x = 14 + (45 - 14) * t
        y = 42 + (5 - 42) * t
        c.px(x, y + 0.6, "R3")
        c.px(x + 0.9, y + 1.4, "R2")
        if i % 3 == 0:
            c.px(x - 0.5, y, "R4")
    # 滴血
    for (x, y, ln) in ((26.8, 27.5, 6), (32.3, 20.4, 5)):
        for k in range(ln):
            c.px(x + (k // 3), y + k, "R3" if k < ln - 2 else "R2")
            c.px(x + (k // 3) + 1, y + k, "R4" if k < 2 else "R3")
        c.px(x + (ln // 3) + 1, y + ln + 1, "R3")
    # 地面裂纹
    for pts in ([(2, 43), (12, 45), (18, 48)], [(62, 41), (52, 44), (46, 47)],
                [(30, 46), (38, 45), (42, 48)]):
        c.line(pts, "R1", 1)
        c.px(pts[0][0], pts[0][1], "G2")
    # 骰子
    c.glow(43, 33, 15, 14, "G1", 0.45, 1.7)
    die(c, 43.5, 34.5, 7.3, top_pips=1, left_pips=4, right_pips=6)
    c.glow(53, 42, 10, 9, "G1", 0.4, 1.7)
    die(c, 53.5, 42.0, 5.0, top_pips=1, left_pips=2, right_pips=3)
    # 另一枚小骰子（左下，赌注散落）
    die(c, 13.5, 32.5, 3.7, top_pips=5, left_pips=3, right_pips=2)
    # 赌注金币
    c.ell(24, 43.5, 3.8, 2.2, "K0")
    c.ell(24, 43, 3.4, 1.9, "G3")
    c.ell(24, 43, 2.5, 1.3, "G4")
    c.rect(23, 42, 25, 44, "K0")
    c.px(22, 42, "G5")
    # 金红火星
    for x, y, s in ((49, 8, 2), (58, 20, 1), (10, 18, 1), (33, 38, 1), (58, 33, 1), (5, 30, 1)):
        sparkle(c, x, y, s, core="WHITE", arm="G4" if (x + y) % 2 else "R4")
    for x, y in ((21, 12), (38, 27), (47, 24), (18, 24), (57, 38), (8, 37)):
        c.px(x, y, "R4")


def card_m09(c: Canvas):
    """心剑通明：心口绽放的剑形金莲。"""
    base(c, seed=209, top="K3", mid="K2", bot="K0")
    stars(c, 26, 209, ymax=34)
    c.glow(32, 27, 32, 27, "G1", 0.55, 1.5)
    c.glow(32, 27, 23, 21, "R1", 0.5, 1.7)
    # 放射金线
    for i in range(24):
        ang = math.radians(i * 15 + 7.5)
        r0 = 14
        r1 = 22 + (i % 3) * 5
        c.line([(32 + math.cos(ang) * r0, 28 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 28 + math.sin(ang) * r1)],
               "G2" if i % 2 else "G3", 1)
    # 心口处淡淡的胸膛剪影
    torso = [(7, 47), (10, 40), (17, 36), (25, 33), (28, 29), (30, 29),
             (32, 33), (34, 29), (36, 29), (39, 33), (47, 36), (54, 40), (57, 47)]
    c.poly(torso, "K0")
    c.poly([(9, 47), (12, 41), (18, 37), (26, 34), (29, 31), (32, 35),
            (35, 31), (38, 34), (46, 37), (52, 41), (55, 47)], "T0")
    c.line([(10, 40), (17, 36), (25, 33)], "T1", 1)
    c.line([(54, 40), (47, 36), (39, 33)], "T1", 1)
    c.line([(30, 29), (29, 33)], "T2", 1)
    c.line([(34, 29), (35, 33)], "T2", 1)
    # 心口暖光
    c.glow(32, 31, 11, 11, "R2", 0.55, 1.7)
    c.glow(32, 31, 7, 7, "G2", 0.55, 1.7)
    # 外层大瓣（朱砂 / 金边）
    for i in range(12):
        ang = -90 + i * 30
        petal(c, 32, 31, ang, 4.0, 15.0, 4.2, "R2", hi="R3", outline="K0", vein="G3")
    for i in range(12):
        ang = -90 + i * 30
        petal(c, 32, 31, ang, 8.0, 9.0, 2.2, "R3", hi="R4")
    # 中层金瓣
    for i in range(8):
        ang = -90 + 22.5 + i * 45
        petal(c, 32, 31, ang, 3.0, 11.5, 3.2, "G2", hi="G3", outline="K0", vein="G4")
    for i in range(8):
        ang = -90 + 22.5 + i * 45
        petal(c, 32, 31, ang, 6.0, 6.5, 1.6, "G3", hi="G4")
    # 由莲心升起的剑
    c.glow(32, 17, 10, 17, "G2", 0.5, 1.6)
    sword(c, (32, 31), (32, 4), w=3.4, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G3", guard_hi="G5", grip="G1", grip_hi="G2", pommel="G3",
          guard_span=7.5, guard_w=2, guard_pos=0.19, hilt=True)
    sparkle(c, 32, 4, 3, core="WHITE", arm="G4")
    # 内层莲瓣（遮住剑根，像从花心长出）
    for i in range(6):
        ang = -90 + i * 60
        petal(c, 32, 32, ang, 3.0, 7.0, 2.3, "G4", hi="G5", outline="G2", vein="WHITE")
    c.ell(32, 32, 2.6, 2.2, "G4")
    c.ell(32, 32, 1.4, 1.2, "WHITE")
    # 由花心向上升起的光粒
    for x, y, s in ((25, 13, 1), (40, 12, 2), (19, 22, 1), (46, 22, 1),
                    (29, 8, 1), (36, 20, 1), (22, 33, 1), (42, 32, 1),
                    (11, 28, 1), (53, 27, 2), (32, 44, 1), (16, 42, 1), (49, 42, 1)):
        sparkle(c, x, y, s, core="WHITE", arm="G4")
    for x, y in ((14, 20), (50, 17), (27, 35), (37, 35), (7, 36), (58, 37)):
        c.px(x, y, "R4")
    # 花瓣上的金尘
    rng = random.Random(209)
    for _ in range(14):
        a = rng.uniform(0, 6.28)
        rr = rng.uniform(8, 19)
        c.px(32 + math.cos(a) * rr, 31 + math.sin(a) * rr * 0.8, "G4")


def card_m10(c: Canvas):
    """万剑归宗：满天剑雨归向一柄主剑。"""
    base(c, seed=210, top="K3", mid="K2", bot="R0")
    stars(c, 18, 210, ymax=22)
    c.glow(32, 24, 34, 28, "R1", 0.68, 1.5)
    c.glow(32, 24, 24, 22, "R2", 0.5, 1.8)
    c.glow(32, 24, 15, 16, "G1", 0.62, 1.8)
    # 向心光丝 / 旋流弧
    for i in range(20):
        ang = math.radians(i * 18 + 5)
        r0 = 11
        r1 = 24 + (i % 4) * 2.0
        c.line([(32 + math.cos(ang) * r0, 24 + math.sin(ang) * r0 * 0.86),
                (32 + math.cos(ang) * r1, 24 + math.sin(ang) * r1 * 0.86)],
               "G2" if i % 2 else "R3", 1)
    arc_ribbon(c, 32, 24, 27, 21, 195, 330, "R2", 2.4, 0.15, n=28)
    arc_ribbon(c, 32, 24, 27, 21, 20, 150, "G2", 1.8, 0.12, n=24)
    arc_ribbon(c, 32, 24, 21, 16, 240, 420, "G3", 1.5, 0.1, n=26)
    # 四面八方归来的小剑
    incoming = [
        (8, 9, 135), (56, 9, 45), (7, 30, 170), (57, 31, 10),
        (15, 18, 150), (49, 18, 30), (21, 4, 110), (43, 4, 70),
        (18, 41, 220), (47, 41, 320), (26, 12, 115), (38, 12, 65),
        (24, 42, 250), (40, 42, 290), (58, 20, 20), (6, 40, 195),
    ]
    for i, (sx, sy, _ang) in enumerate(incoming):
        ang = math.degrees(math.atan2(24 - sy, 32 - sx))
        ln = 9.5 if i < 8 else 8.0
        small_sword(c, sx, sy, ang, length=ln, col="G4" if i % 3 else "S3",
                    hi="WHITE", guard="G3", glow_col="R2")
        sparkle(c, sx, sy, 1, core="WHITE", arm="G4")
    # 汇聚的剑雨光点
    rng = random.Random(210)
    for _ in range(26):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(10, 30)
        x = 32 + math.cos(a) * r
        y = 24 + math.sin(a) * r * 0.86
        c.line([(x, y), (x + (32 - x) * 0.22, y + (24 - y) * 0.22)], "G3" if rng.random() < 0.5 else "R4", 1)
    # 中央主剑
    c.glow(32, 25, 13, 19, "G2", 0.65, 1.7)
    sword(c, (32, 44), (32, 8), w=4.4, blade="S2", edge="S3", glint="S4", dark="S1",
          guard="G4", guard_hi="G5", grip="G1", grip_hi="G2", pommel="G4",
          guard_span=11.0, guard_w=2, guard_pos=0.20,
          tassel_col="R4", tassel_hi="R5", tassel_len=6.0, tassel_vec=(0.62, 0.78))
    # 主剑两侧金焰
    for sx in (-1, 1):
        pts = [(32 + sx * 3, 32), (32 + sx * 7, 24), (32 + sx * 6, 16), (32 + sx * 4, 11)]
        c.line(pts, "G3", 1)
        c.line([(32 + sx * 2, 30), (32 + sx * 5, 23), (32 + sx * 4, 17)], "G4", 1)
    sparkle(c, 32, 8, 3, core="WHITE", arm="G4")
    spark_burst(c, 32, 27, 11, "R3", "WHITE", 10, seed=10)
    # 星屑
    for x, y, s in ((6, 20, 1), (58, 40, 2), (11, 33, 1), (52, 26, 1),
                    (24, 30, 1), (43, 31, 1), (20, 16, 1), (48, 14, 1)):
        sparkle(c, x, y, s, core="WHITE", arm="G4")
    # 红色焰环
    c.arc(32, 24, 28, 22, 210, 250, "R4", 1)
    c.arc(32, 24, 28, 22, 30, 70, "R4", 1)


# ===========================================================================
# 丹术组共用小工具
# ===========================================================================
def _erode(m, n=1):
    r = m.copy()
    for _ in range(n):
        p = np.pad(r, 1, constant_values=False)
        r = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return r


def potion_bottle(c: Canvas, cx, cy, s=1.0, *, glass="U1", glass_hi="U4", glass_lo="U0",
                  liquid="J2", liquid_hi="J4", liquid_lo="J1", cork="G2"):
    """圆底毒瓶：玻璃瓶身、绿液、软木塞与高光（s=1 时约 25x30 像素）。"""
    rx, ry = 11.0 * s, 10.0 * s
    top = cy - ry
    # 外描边
    c.ell(cx, cy, rx + 1.4 * s, ry + 1.4 * s, "K0")
    c.rect(cx - 4.0 * s, top - 3.0 * s, cx + 4.0 * s, top + 4.0 * s, "K0")
    c.rect(cx - 5.4 * s, top - 5.2 * s, cx + 5.4 * s, top - 2.6 * s, "K0")
    c.rect(cx - 2.8 * s, top - 9.6 * s, cx + 2.8 * s, top - 4.6 * s, "K0")
    # 瓶身玻璃
    c.ell(cx, cy, rx, ry, glass)
    c.rect(cx - 2.9 * s, top - 2.3 * s, cx + 2.9 * s, top + 3.0 * s, glass)
    c.rect(cx - 4.2 * s, top - 4.2 * s, cx + 4.2 * s, top - 2.0 * s, glass_hi)
    c.line([(cx - 3.4 * s, top - 4.0 * s), (cx + 2.8 * s, top - 4.0 * s)], "U5", 1)
    # 软木塞
    c.rect(cx - 2.1 * s, top - 8.6 * s, cx + 2.1 * s, top - 4.8 * s, cork)
    c.line([(cx - 2.0 * s, top - 8.2 * s), (cx + 1.7 * s, top - 8.2 * s)], "G4", 1)
    c.line([(cx - 1.0 * s, top - 8.5 * s), (cx - 1.0 * s, top - 5.0 * s)], "G3", 1)
    c.line([(cx - 2.4 * s, top - 5.6 * s), (cx + 2.4 * s, top - 5.6 * s)], "G1", 1)
    # 液面
    ly = top + 5.5 * s
    m = ell_mask(cx, cy + 1.0 * s, rx - 1.2 * s, ry - 1.6 * s) & (YY > ly)
    c.dither(m, liquid)
    c.dither(m & (YY < ly + 3.5 * s) & (BAY < 0.6), liquid_hi)
    c.dither(m & (YY > cy + 4.0 * s) & (BAY < 0.45), liquid_lo)
    c.line([(cx - 6.2 * s, ly), (cx - 2.0 * s, ly - 0.8 * s)], liquid_hi, 1)
    c.line([(cx + 0.2 * s, ly - 0.8 * s), (cx + 5.6 * s, ly)], liquid_hi, 1)
    # 气泡
    for bx, by, br in ((-3.4, 1.5, 1.5), (2.8, 4.4, 1.2), (-1.8, 7.0, 0.9), (4.1, 0.5, 0.8)):
        c.ring(cx + bx * s, cy + by * s, br * s, br * s, liquid_hi, 1)
        c.px(cx + bx * s - 0.4 * s, cy + by * s - 0.4 * s, "J5")
    # 玻璃高光
    c.arc(cx, cy, rx - 1.9 * s, ry - 1.9 * s, 178, 286, glass_hi, 1)
    c.px(cx - 5.6 * s, cy - 4.6 * s, "U5")
    c.px(cx - 6.2 * s, cy - 2.8 * s, "U4")
    c.line([(cx - 2.2 * s, top - 1.0 * s), (cx - 2.2 * s, top + 2.2 * s)], glass_hi, 1)
    c.px(cx + 4.6 * s, cy + 4.8 * s, glass_hi)
    c.arc(cx, cy, rx - 0.6 * s, ry - 0.6 * s, 30, 120, glass_lo, 1)


def simple_flower(c: Canvas, cx, cy, r, n=6, col="CREAM", hi="WHITE", center="G4",
                  outline=None, start=-90):
    """小花：n 瓣 + 金心。"""
    for i in range(n):
        ang = start + i * 360.0 / n
        petal(c, cx, cy, ang, r * 0.1, r, r * 0.36, col, hi=hi, outline=outline)
    c.ell(cx, cy, r * 0.22 + 0.6, r * 0.22 + 0.6, center)
    c.px(cx, cy, "WHITE")


# ===========================================================================
# 卡牌绘制函数 s01 - s05
# ===========================================================================
def card_s01(c: Canvas):
    """银针渡穴：银针悬于泛光的经络之上。"""
    base(c, seed=301, top="K3", mid="T0", bot="K0")
    stars(c, 22, 301, ymax=20)
    hills(c, 45, 3, "T0", seed=301, hi="T1")
    c.glow(32, 25, 30, 25, "T1", 0.55, 1.5)
    c.glow(32, 24, 20, 19, "J1", 0.55, 1.7)
    # 背影剪影（头 + 肩背）
    body = [(29, 17), (35, 17), (37, 20), (40, 22), (46, 24), (51, 29), (54, 47),
            (10, 47), (13, 29), (18, 24), (24, 22), (27, 20)]
    c.ell(32, 13, 5.8, 6.4, "K0")
    c.ell(32, 4.5, 2.2, 1.8, "K0")
    c.line([(30.2, 4), (30.2, 2)], "G3", 1)
    c.px(31, 2, "G4")
    c.poly(body, "K0")
    bm = poly_mask(body) | ell_mask(32, 13, 5.8, 6.4)
    c.dither(bm & (BAY < 0.24), "T0")
    # 轮廓的微光
    c.line([(18, 24), (24, 22), (27, 20), (29, 17.5)], "T1", 1)
    c.line([(46, 24), (40, 22), (37, 20), (35, 17.5)], "T1", 1)
    c.arc(32, 13, 5.8, 6.4, 190, 330, "T2", 1)
    c.line([(13, 29), (11, 37), (11, 47)], "T1", 1)
    c.line([(51, 29), (53, 37), (53, 47)], "T1", 1)
    # 经络主脉（沿脊柱）
    spine = [(32, 20), (31.5, 23), (32, 25), (31.6, 28), (32.4, 30.5),
             (31.8, 33.5), (32.2, 36.5), (31.8, 40), (32, 44.5)]
    c.glow_poly(spine, 7.5, "J2", 0.55, 1.5)
    c.line(spine, "J3", 2)
    c.line(spine, "J4", 1)
    for i in range(1, len(spine) - 1):
        if i % 2 == 0:
            c.px(spine[i][0], spine[i][1], "J5")
    # 支脉
    for sx in (-1, 1):
        pts = quad_bezier((32, 21), (32 + sx * 9, 18), (32 + sx * 16, 25), 16)
        c.line(pts, "J2", 1)
        c.px(pts[8][0], pts[8][1], "J4")
        pts2 = quad_bezier((32, 31), (32 + sx * 8, 33), (32 + sx * 12, 40), 12)
        c.line(pts2, "J2", 1)
        c.px(pts2[6][0], pts2[6][1], "J4")
    # 穴位节点
    nodes = [(31.5, 23.0, 1.4), (31.7, 27.9, 2.7), (32.2, 33.5, 1.6),
             (32.0, 39.5, 1.7), (31.9, 44.0, 1.2)]
    for i, (nx, ny, nr) in enumerate(nodes):
        c.glow(nx, ny, nr * 3.4, nr * 3.4, "J3", 0.5, 1.8)
        c.ell(nx, ny, nr + 0.9, nr + 0.9, "K0")
        c.ell(nx, ny, nr, nr, "J3")
        c.ell(nx, ny, nr * 0.6, nr * 0.6, "J5")
        c.px(nx, ny, "WHITE")
        if i == 1:
            c.ring(nx, ny, nr + 3.0, nr + 3.0, "J3", 1)
            c.arc(nx, ny, nr + 4.6, nr + 4.6, 200, 330, "J2", 1)
    # 穴位涟漪
    c.arc(32, 28, 11, 4.2, 200, 340, "J2", 1)
    c.arc(32, 28, 15, 5.8, 20, 160, "J2", 1)
    c.arc(32, 28, 18.5, 7.4, 200, 340, "T2", 1)
    # 银针（斜悬，针尖指向主穴）
    c.glow(27, 16, 10, 15, "S2", 0.3, 1.7)
    c.ring(20.6, 4.2, 2.7, 2.7, "K0", 3)
    c.ring(20.6, 4.2, 2.4, 2.4, "S2", 1)
    c.arc(20.6, 4.2, 2.4, 2.4, 190, 335, "S4", 1)
    c.line([(21, 4.5), (32, 26.5)], "K0", 4)
    c.line([(21, 4.5), (32, 26.5)], "S2", 2)
    c.line([(22, 6.5), (31.0, 24.5)], "S4", 1)
    c.line([(23.0, 9.0), (24.2, 11.2)], "G3", 2)
    c.line([(23.0, 9.0), (24.2, 11.2)], "G4", 1)
    # 针尾细丝
    th = quad_bezier((18.0, 3.6), (10, 8), (3, 4), 16)
    c.line(th, "S2", 1)
    c.line(th[2:10], "S3", 1)
    c.px(3, 4, "S4")
    # 针尖光
    sparkle(c, 32, 27, 3, core="WHITE", arm="J4")
    spark_burst(c, 32, 28, 7, "J3", "WHITE", 8, seed=31)
    # 光尘
    for x, y, ss in ((13, 15, 1), (49, 18, 1), (55, 33, 1), (8, 30, 1),
                     (22, 35, 1), (42, 36, 1), (28, 8, 2), (40, 7, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="J4")
    for x, y in ((26, 20), (37, 24), (24, 31), (40, 40), (16, 41), (48, 42)):
        c.px(x, y, "J4")


def card_s02(c: Canvas):
    """淬毒：紫黑毒瓶冒出绿烟。"""
    base(c, seed=302, top="K3", mid="U1", bot="K0")
    stars(c, 16, 302, ymax=16)
    c.glow(32, 30, 29, 25, "U2", 0.55, 1.5)
    c.glow(32, 35, 18, 16, "J1", 0.5, 1.7)
    # 背景毒涡
    for rx, ry, a0, a1, col, wm in [(24, 18, 190, 330, "U2", 1.6), (20, 15, 20, 150, "U1", 2.0),
                                     (13, 10, 250, 390, "J1", 1.2)]:
        arc_ribbon(c, 32, 31, rx, ry, a0, a1, col, wm, 0.1, n=26)
    # 瓶
    c.glow(32, 38, 17, 12, "J2", 0.4, 1.7)
    potion_bottle(c, 32, 35, 1.0)
    # 地面影子
    c.ell(32, 46.2, 15, 1.8, "K0")
    # 绿烟：主烟柱 + 卷须
    c.glow(32, 9, 17, 12, "J1", 0.55, 1.6)
    smoke = cubic_bezier((32, 16), (25, 12), (39, 8), (29, 1.5), 26)
    sw = [0.5 + 2.1 * (max(0.0, math.sin(math.pi * i / 26)) ** 0.8) for i in range(27)]
    ribbon(c, smoke, [w + 0.9 for w in sw], "J1")
    ribbon(c, smoke, sw, "J2")
    c.line(smoke[3:22], "J4", 1)
    # 左侧卷烟
    sl = spiral_pts(20, 8, 4.5, 1.0, 150, 620, 34, 1.1, 0.8)
    c.line(sl, "J2", 2)
    c.line(sl, "J3", 1)
    c.line(sl[10:25], "J4", 1)
    # 右侧卷烟
    sr = spiral_pts(46, 7, 5.0, 1.0, 300, -150, 34, 1.0, 0.85)
    c.line(sr, "J2", 2)
    c.line(sr, "J3", 1)
    c.line(sr[10:25], "J4", 1)
    # 紫烟丝
    for pts in ([(33, 14), (40, 10), (42, 4)], [(30, 14), (22, 12), (18, 15)],
                [(34, 12), (36, 6), (41, 2)]):
        c.line(quad_bezier(pts[0], pts[1], pts[2], 12), "U3", 1)
    # 绿色毒滴与气泡
    for x, y, r in ((22, 11, 1.6), (43, 12, 1.2), (27, 5, 1.0), (37, 4, 1.4)):
        c.ring(x, y, r, r, "J4", 1)
        c.px(x - 0.3, y - 0.3, "J5")
    for x, y in ((19, 16), (47, 18), (30, 9), (40, 8), (35, 2)):
        c.px(x, y, "J4")
    # 瓶身周边毒气光点
    for x, y, ss in ((13, 25, 1), (52, 27, 1), (18, 41, 1), (48, 43, 1), (25, 20, 1), (38, 18, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="J4")
    for x, y in ((16, 33), (50, 35), (27, 46), (41, 46)):
        c.px(x, y, "J3")
    # 瓶口溢出的绿雾
    c.glow(32, 16, 7, 4, "J2", 0.55, 1.6)


def card_s03(c: Canvas):
    """腐骨掌：紫黑掌印与白骨。"""
    base(c, seed=303, top="K3", mid="U1", bot="K0")
    stars(c, 14, 303, ymax=22)
    c.glow(25, 26, 29, 25, "U2", 0.42, 1.5)
    c.glow(25, 26, 19, 19, "J1", 0.3, 1.7)
    # 紫色邪气弧线
    arc_ribbon(c, 26, 26, 26, 22, 190, 330, "U2", 1.8, 0.12, n=26)
    arc_ribbon(c, 26, 26, 22, 18, 20, 150, "U1", 2.0, 0.12, n=24)
    arc_ribbon(c, 26, 26, 16, 13, 250, 395, "J1", 1.2, 0.1, n=22)
    # ---- 掌印 mask ----
    tmp = Canvas("K0")
    fingers = [
        ([(18.0, 24.0), (15.0, 16.0), (12.5, 8.0)], 4.2, 2.4),
        ([(22.0, 22.0), (20.0, 13.0), (20.0, 4.5)], 4.6, 2.6),
        ([(26.0, 21.5), (26.0, 13.0), (27.0, 4.0)], 4.6, 2.6),
        ([(30.0, 22.5), (33.0, 14.0), (35.5, 8.0)], 4.2, 2.4),
        ([(18.5, 31.0), (12.5, 28.0), (8.5, 21.0)], 4.4, 2.4),
    ]
    for ctrl, w0, w1 in fingers:
        pts = quad_bezier(ctrl[0], ctrl[1], ctrl[2], 18)
        ws = [w0 + (w1 - w0) * (i / 18) for i in range(19)]
        ribbon(tmp, pts, ws, "WHITE")
    tmp.ell(25.5, 28.0, 8.6, 9.2, "WHITE")
    tmp.ell(24.5, 34.5, 7.2, 5.5, "WHITE")
    m = (np.asarray(tmp.im) != PAL["K0"]).any(axis=2)
    # 掌印填色：紫黑实体 + 明亮妖边
    c.dither(m, "K1")
    c.dither(m & (BAY < 0.55), "U1")
    c.dither(m & (BAY < 0.22), "U0")
    edge = m & ~_erode(m)
    c.dither(edge, "U4", 0.9)
    c.dither(edge & (YY < 16), "J4", 0.5)
    c.dither(edge & (XX > 30), "U5", 0.25)
    c.dither(edge & (YY > 32), "U3", 0.55)
    # 掌纹与指节
    c.line([(19, 27), (23, 30), (28, 30), (32, 27)], "U3", 1)
    c.line(quad_bezier((20, 26), (23, 33), (30, 37), 10), "U2", 1)
    c.line([(27, 23), (30, 31), (28, 37)], "U2", 1)
    c.line([(21, 25), (23, 28)], "U4", 1)
    for jy in (15, 16):
        c.px(15, jy, "U4")
        c.px(20, jy, "U4")
        c.px(27, jy, "U4")
        c.px(33, jy, "U4")
    for jx, jy in ((12, 10), (20, 7), (27, 6), (35, 10)):
        c.px(jx, jy, "U5")
    # 指尖腐蚀的绿光
    for x, y in ((12, 7), (20, 3), (27, 2), (36, 7), (7, 20)):
        c.px(x, y, "J4")
        c.px(x, y - 1, "J3")
    # 自指尖升起的腐气
    for (x0, y0, x1, y1, x2, y2) in ((12, 6, 8, 4, 9, 1), (20, 2, 22, 1, 18, 0),
                                      (27, 1, 29, 0, 31, 0), (36, 6, 40, 4, 39, 0)):
        c.line(quad_bezier((x0, y0), (x1, y1), (x2, y2), 8), "J3", 1)
        c.px(x1, y1, "J4")
    for x, y in ((17, 22), (31, 18), (24, 32), (33, 33), (16, 35), (27, 21)):
        c.px(x, y, "J3")
    # ---- 白骨：骷髅 + 长骨 ----
    c.glow(49, 31, 13, 13, "U2", 0.46, 1.6)
    c.glow(49, 31, 8, 8, "J1", 0.35, 1.8)
    skull(c, 49, 30.5, 0.92)
    # 长骨（右下斜放）
    bx0, by0, bx1, by1 = 36.0, 43.0, 58.0, 39.5
    c.line([(bx0, by0), (bx1, by1)], "K0", 6)
    c.line([(bx0, by0), (bx1, by1)], "BONE", 3)
    c.line([(bx0 + 2, by0 - 1), (bx1 - 2, by1 - 1)], "WHITE", 1)
    c.line([(bx0 + 1, by0 + 1), (bx1 - 1, by1 + 1)], "M0", 1)
    for ex, ey in ((bx0, by0), (bx1, by1)):
        c.ell(ex, ey - 1.2, 2.5, 2.2, "K0")
        c.ell(ex, ey - 1.2, 1.8, 1.5, "BONE")
        c.ell(ex, ey + 1.4, 2.2, 2.0, "K0")
        c.ell(ex, ey + 1.4, 1.5, 1.3, "BONE")
        c.px(ex - 0.8, ey - 1.9, "WHITE")
    # 几根肋骨
    for i in range(2):
        c.arc(10, 40 + i * 3, 8, 5 + i, 200, 340, "BONE", 2)
        c.arc(10, 40 + i * 3, 8, 5 + i, 200, 340, "WHITE", 1)
    # 骨屑 / 绿火
    for x, y, ss in ((43, 22, 1), (54, 19, 1), (58, 27, 1), (40, 38, 1),
                     (6, 32, 1), (32, 12, 1), (56, 43, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="J4")
    for x, y in ((44, 43), (54, 44), (32, 38), (11, 31)):
        c.px(x, y, "J3")


def card_s04(c: Canvas):
    """青囊渡：药囊、青草与治愈光点。"""
    base(c, seed=304, top="K3", mid="T1", bot="J0")
    stars(c, 24, 304, ymax=20)
    crescent(c, 12, 9, 5.0, "J4", hi="J5", cut=(2.0, -0.7), cut_scale=0.96,
             glow_col="J2", glow_strength=0.38)
    # 光轮
    c.glow(32, 28, 30, 25, "J1", 0.55, 1.5)
    c.glow(32, 27, 21, 19, "J2", 0.45, 1.8)
    c.arc(32, 28, 21, 22, 200, 340, "J2", 1)
    c.arc(32, 28, 21, 22, 20, 160, "G2", 1)
    # 草叶
    for i, (gx, gh, lean, col) in enumerate([(5, 7, -2, "J2"), (9, 11, 2, "J3"), (14, 6, -1, "J2"),
                                              (19, 9, 1, "J2"), (25, 5, 0, "J1"),
                                              (39, 6, 0, "J1"), (44, 10, -1, "J2"), (49, 7, 2, "J3"),
                                              (55, 11, 2, "J2"), (59, 7, -2, "J1"), (3, 4, 2, "J1")]):
        pts = quad_bezier((gx, 47), (gx + lean, 47 - gh * 0.5), (gx + lean * 2, 47 - gh), 10)
        c.line(pts, col, 2 if i % 3 == 0 else 1)
        c.px(pts[-1][0], pts[-1][1], "J4")
    # 药囊袋身
    c.ell(32, 34, 13.0, 11.2, "K0")
    c.ell(32, 34, 11.6, 9.9, "J2")
    bm = ell_mask(32, 34, 11.6, 9.9)
    c.dither(bm & (XX > 32) & (BAY < 0.55), "J1")
    c.dither(bm & (XX < 28) & (YY < 33) & (BAY < 0.5), "J3")
    c.dither(bm & (YY > 40) & (BAY < 0.4), "J1")
    c.arc(32, 34, 11.6, 9.9, 185, 300, "J4", 1)
    c.arc(32, 34, 10.4, 8.7, 200, 290, "J3", 1)
    # 袋身褶皱
    for pts in ([(24, 28), (22, 36), (25, 43)], [(29, 27), (27, 36), (29, 43)],
                [(35, 27), (37, 35), (36, 42)], [(40, 29), (42, 36), (40, 42)]):
        c.line(quad_bezier(pts[0], pts[1], pts[2], 14), "J1", 1)
    c.line(quad_bezier((26, 31), (28, 39), (34, 43), 14), "J3", 1)
    # 袋上叶纹
    petal(c, 32, 35, -72, 1.0, 7.5, 2.6, "J4", hi="J5", vein="G3")
    petal(c, 31, 35, 130, 1.0, 5.5, 1.8, "G3", hi="G4")
    c.line([(32, 36), (32, 43)], "G3", 1)
    c.px(32, 34, "WHITE")
    c.glow(32, 34, 7, 7, "J3", 0.3, 1.8)
    # 收口褶边
    for ang, ln, wd in ((-152, 8.5, 3.6), (-117, 9.5, 3.8), (-90, 8.5, 4.0),
                        (-63, 9.5, 3.8), (-28, 8.5, 3.6)):
        petal(c, 32, 23, ang, 1.0, ln, wd, "J1", hi="J2", outline="K0")
    # 金绳与蝴蝶结
    c.line([(25, 22), (33, 22), (39, 22)], "K0", 3)
    c.line([(25, 22), (33, 22), (39, 22)], "G3", 2)
    c.line([(26, 21.2), (38, 21.2)], "G4", 1)
    c.arc(42, 20, 3.0, 2.5, 270, 110, "G3", 2)
    c.line([(40, 22), (44, 26)], "G3", 1)
    c.line([(40, 22), (38, 27)], "G3", 1)
    c.px(42, 22, "G5")
    # 袋口草药：细茎 + 叶 + 小花
    stem = quad_bezier((32, 21), (29, 15), (31, 8), 16)
    c.line(stem, "J3", 2)
    c.line(stem, "J4", 1)
    for ang, ln, wd, col, hi in ((-160, 5.0, 2.0, "J3", "J4"), (-25, 6.0, 2.2, "J3", "J4"),
                                  (-135, 4.5, 1.8, "J2", "J3"), (40, 4.5, 1.8, "J3", "J4")):
        petal(c, 32, 14, ang, 0.5, ln, wd, col, hi=hi)
    simple_flower(c, 31, 7.5, 4.6, 5, col="CREAM", hi="WHITE", center="G4")
    c.px(31, 7.5, "G5")
    # 右边小药草
    stem2 = quad_bezier((37, 22), (43, 17), (46, 9), 16)
    c.line(stem2, "J2", 1)
    c.line(stem2, "J4", 1)
    for ang, ln, wd in ((-40, 5.0, 2.0), (20, 5.5, 2.0), (-100, 4.5, 1.8)):
        petal(c, 42, 14, ang, 0.5, ln, wd, "J3", hi="J4")
    # 治愈光点（十字）
    for x, y, r, col in ((10, 21, 2, "J4"), (51, 16, 2, "G4"), (55, 30, 1, "J4"),
                         (21, 14, 1, "WHITE"), (44, 30, 1, "J4"), (7, 31, 1, "G4"),
                         (38, 7, 1, "WHITE"), (17, 35, 1, "J5")):
        c.line([(x - r, y), (x + r, y)], col, 1)
        c.line([(x, y - r), (x, y + r)], col, 1)
        c.px(x, y, "WHITE")
    for x, y in ((23, 12), (49, 23), (59, 25), (4, 26), (35, 16), (15, 29), (44, 20), (28, 10)):
        c.px(x, y, "J4")
        c.px(x + 1, y - 1, "G4")
    # 底部柔光
    c.glow(32, 44, 20, 4, "J2", 0.35, 1.5)


def card_s05(c: Canvas):
    """金针截脉：数枚金针刺入经络节点。"""
    base(c, seed=305, top="K3", mid="T0", bot="K0")
    stars(c, 18, 305, ymax=22)
    c.glow(32, 26, 30, 24, "J1", 0.5, 1.5)
    c.glow(32, 26, 20, 18, "G1", 0.36, 1.7)
    # 手臂 / 经络带（左下 -> 右上）
    center = quad_bezier((2, 44), (28, 30), (60, 14), 32)
    ws = [7.2 + 1.2 * math.sin(math.pi * i / 32) for i in range(33)]
    ribbon(c, center, [w + 1.5 for w in ws], "K0")
    ribbon(c, center, ws, "T0")
    top_edge = [(x, y - w + 1.5) for (x, y), w in zip(center, ws)]
    bot_edge = [(x, y + w - 1.5) for (x, y), w in zip(center, ws)]
    c.line(top_edge[2:30], "T2", 1)
    c.line([(x, y + 2) for x, y in center], "T1", 1)
    # 经络发光主线
    c.glow_poly(center, 8.0, "J2", 0.55, 1.5)
    c.line(center, "J3", 2)
    c.line(center, "J4", 1)
    for i in range(2, 30, 3):
        c.px(center[i][0], center[i][1], "J5")
    # 节点（沿经络）
    node_idx = [6, 13, 20, 27]
    for k, ni in enumerate(node_idx):
        nx, ny = center[ni]
        c.glow(nx, ny, 6.5, 5.5, "J3", 0.5, 1.8)
        c.ell(nx, ny, 2.5, 2.5, "K0")
        c.ell(nx, ny, 1.9, 1.9, "J3")
        c.ell(nx, ny, 1.0, 1.0, "J5")
        c.px(nx, ny, "WHITE")
        c.ring(nx, ny, 4.0, 4.0, "J2", 1)
    # 四枚金针（斜刺入节点）
    for k, ni in enumerate(node_idx):
        nx, ny = center[ni]
        sx, sy = nx - 6.0, ny - 11.0
        c.glow_poly([(sx, sy), (nx, ny)], 5.5, "G1", 0.5, 1.5)
        c.line([(sx, sy), (nx + 0.5, ny + 0.8)], "K0", 4)
        c.line([(sx, sy), (nx + 0.5, ny + 0.8)], "G3", 2)
        c.line([(sx + 0.7, sy + 0.5), (nx - 0.5, ny - 1.5)], "G5", 1)
        # 针首圆环
        c.ring(sx, sy, 2.6, 2.6, "K0", 3)
        c.ring(sx, sy, 2.5, 2.5, "G3", 1)
        c.arc(sx, sy, 2.5, 2.5, 190, 330, "G5", 1)
        c.px(sx - 0.7, sy - 1.2, "WHITE")
        # 针身金缠
        c.line([(sx + 2.2, sy + 3.2), (sx + 3.2, sy + 5.0)], "G4", 1)
        sparkle(c, nx, ny, 2, core="WHITE", arm="G4")
        spark_burst(c, nx, ny, 5, "G4", "WHITE", 6, seed=k + 5)
    # 针刺处的金色波动弧
    c.arc(center[13][0], center[13][1], 11, 8, 200, 330, "G3", 1)
    c.arc(center[20][0], center[20][1], 12, 9, 20, 150, "G2", 1)
    # 金屑 / 星芒
    for x, y, ss in ((12, 21, 1), (30, 12, 1), (48, 5, 2), (57, 24, 1), (38, 35, 1),
                     (8, 35, 1), (24, 42, 1), (52, 39, 1), (44, 13, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")
    for x, y in ((17, 29), (34, 20), (42, 27), (54, 30), (10, 40), (30, 42), (24, 18)):
        c.px(x, y, "G4")
    # 底部淡雾
    mist(c, 32, 46, 30, 3.5, "T1", 0.3)


# ===========================================================================
# 五毒小兽（s06 / s07 / s08 共用）
# ===========================================================================
def scorpion(c: Canvas, x, y, s=1.0, facing=1, col="U3", hi="U4", dark="U1",
             leg="U2", accent="J4"):
    f = facing

    def Q(dx, dy):
        return (x + dx * s * f, y + dy * s)

    # 步足
    for i in range(4):
        bx = -3.0 + i * 2.0
        for side in (-1, 1):
            c.line([Q(bx, side * 2.0), Q(bx - 0.8, side * 4.0), Q(bx - 1.8, side * 5.2)], leg, 1)
            e = Q(bx - 1.8, side * 5.2)
            c.px(e[0], e[1], hi)
    # 卷尾
    tail = [Q(-4.0, -1.0), Q(-6.4, -3.0), Q(-6.6, -5.8), Q(-4.8, -8.0),
            Q(-2.0, -8.8), Q(0.2, -7.6), Q(1.0, -5.8)]
    tw = [1.8 * s, 1.8 * s, 1.7 * s, 1.5 * s, 1.3 * s, 1.1 * s, 0.9 * s]
    ribbon(c, tail, [w + 0.9 for w in tw], "K0")
    ribbon(c, tail, tw, col)
    c.line(tail[2:6], hi, 1)
    st0, st1 = Q(1.0, -5.8), Q(2.0, -3.7)
    c.line([st0, st1], "K0", 3)
    c.line([st0, st1], hi, 1)
    c.px(st1[0], st1[1], accent)
    c.px(st1[0], st1[1] - 1, accent)
    # 双螯
    for side in (-1, 1):
        pts = [Q(3.2, side * 1.0), Q(6.0, side * 3.2), Q(9.0, side * 3.4)]
        c.line(pts, "K0", 4)
        c.line(pts, col, 2)
        ccx, ccy = Q(10.0, side * 3.4)
        c.ell(ccx, ccy, 2.4 * s, 1.7 * s, "K0")
        c.ell(ccx, ccy, 1.8 * s, 1.2 * s, col)
        c.line([Q(11.4, side * 3.4), Q(13.0, side * 2.5)], hi, 1)
        c.line([Q(11.4, side * 3.4), Q(13.0, side * 4.4)], hi, 1)
    # 身体
    c.ell(x, y, 4.6 * s, 3.1 * s, "K0")
    c.ell(x, y, 4.0 * s, 2.6 * s, dark)
    c.ell(x, y - 0.2 * s, 3.4 * s, 2.0 * s, col)
    c.ell(x - 0.7 * f * s, y - 0.9 * s, 1.8 * s, 0.9 * s, hi)
    c.ell(x + 3.8 * f * s, y, 1.8 * s, 1.5 * s, dark)
    c.px(x + 4.4 * f * s, y - 0.5 * s, accent)


def centipede(c: Canvas, pts, s=1.0, segs=10, col="U3", hi="U4", dark="U1",
              leg="J3", accent="J4"):
    """沿中心线画一条多足蜈蚣，头在 pts[-1]。"""
    n = len(pts)
    for i in range(segs):
        tt = i / max(1, segs - 1)
        ix = int(round(tt * (n - 1)))
        x, y = pts[ix]
        x0, y0 = pts[max(0, ix - 1)]
        x1, y1 = pts[min(n - 1, ix + 1)]
        dx, dy = x1 - x0, y1 - y0
        ll = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ll, dx / ll
        rad = (1.9 - 0.6 * tt) * s
        # 步足
        for sgn in (-1, 1):
            ex = x + nx * (rad + 2.0 * s) * sgn
            ey = y + ny * (rad + 2.0 * s) * sgn
            c.line([(x, y), (ex, ey)], leg, 1)
            c.px(ex, ey, accent)
        c.ell(x, y, rad + 0.7, rad + 0.7, "K0")
        c.ell(x, y, rad, rad, hi if i % 2 == 0 else col)
        c.px(x - 0.5, y - 0.5, hi)
    hx, hy = pts[-1]
    bx, by = pts[-2]
    dx, dy = hx - bx, hy - by
    ll = math.hypot(dx, dy) or 1.0
    ux, uy = dx / ll, dy / ll
    nx, ny = -uy, ux
    c.ell(hx, hy, 2.2 * s, 1.9 * s, col)
    c.px(hx - 0.6 * s, hy - 0.6 * s, hi)
    c.px(hx + 0.3 * s, hy - 0.5 * s, accent)
    # 触角
    for sgn in (-1, 1):
        ax = hx + ux * 3.0 * s + nx * sgn * 1.4 * s
        ay = hy + uy * 3.0 * s + ny * sgn * 1.4 * s
        c.line([(hx + nx * sgn * 0.8 * s, hy + ny * sgn * 0.8 * s), (ax, ay)], accent, 1)
    # 尾须
    tx, ty = pts[0]
    for sgn in (-1, 1):
        c.line([(tx, ty), (tx - ux * 2.6 * s + nx * sgn * 1.2 * s, ty - uy * 2.6 * s + ny * sgn * 1.2 * s)],
               accent, 1)


def snake(c: Canvas, pts, s=1.0, col="J3", hi="J4", dark="J1", accent="U4", tongue="R4"):
    """沿中心线画一条蛇，头在 pts[-1]。"""
    n = len(pts)
    ws = [(0.5 + 2.2 * (i / (n - 1)) ** 0.8) * s for i in range(n)]
    ribbon(c, pts, [w + 1.1 for w in ws], "K0")
    ribbon(c, pts, ws, col)
    for i in range(3, n - 3, 3):
        c.px(pts[i][0], pts[i][1], hi)
    # 背部亮线
    hi_pts = []
    for i in range(2, n - 2):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        ll = math.hypot(dx, dy) or 1.0
        hi_pts.append((pts[i][0] - dy / ll * ws[i] * 0.35, pts[i][1] + dx / ll * ws[i] * 0.35))
    c.line(hi_pts, hi, 1)
    # 头
    hx, hy = pts[-1]
    bx, by = pts[-2]
    dx, dy = hx - bx, hy - by
    ll = math.hypot(dx, dy) or 1.0
    ux, uy = dx / ll, dy / ll
    c.ell(hx, hy, 2.6 * s, 2.1 * s, "K0")
    c.ell(hx, hy, 2.2 * s, 1.7 * s, col)
    c.px(hx - 0.4 * s, hy - 0.7 * s, hi)
    c.px(hx + ux * 1.1 * s - uy * 0.6 * s, hy + uy * 1.1 * s + ux * 0.6 * s, "G4")
    c.px(hx + ux * 1.1 * s - uy * 0.6 * s, hy + uy * 1.1 * s + ux * 0.6 * s, "G5")
    # 分叉信子
    tx = hx + ux * 2.8 * s
    ty = hy + uy * 2.8 * s
    c.line([(hx + ux * 2.0 * s, hy + uy * 2.0 * s), (tx, ty)], tongue, 1)
    c.px(tx + ux * 1.2 * s - uy * 1.0 * s, ty + uy * 1.2 * s + ux * 1.0 * s, tongue)
    c.px(tx + ux * 1.2 * s + uy * 1.0 * s, ty + uy * 1.2 * s - ux * 1.0 * s, tongue)


def gecko(c: Canvas, x, y, s=1.0, facing=1, col="J3", hi="J4", dark="J1",
          accent="U3"):
    f = facing

    def Q(dx, dy):
        return (x + dx * s * f, y + dy * s)

    # 尾巴
    tail = quad_bezier(Q(-3.5, 0.2), Q(-8.0, -3.2), Q(-12.5, 1.8), 14)
    tw = [(1.8 - 1.2 * i / 14) * s for i in range(15)]
    ribbon(c, tail, [w + 0.9 for w in tw], "K0")
    ribbon(c, tail, tw, col)
    c.px(tail[-1][0], tail[-1][1], hi)
    # 四肢
    for ax, ay, bx, by in ((2.2, 1.8, 4.6, 5.2), (2.2, -1.8, 4.6, -5.2),
                           (-2.2, 1.8, -4.8, 5.0), (-2.2, -1.8, -4.8, -5.0)):
        c.line([Q(ax, ay), Q(bx, by)], "K0", 3)
        c.line([Q(ax, ay), Q(bx, by)], col, 1)
        ex, ey = Q(bx, by)
        c.px(ex + 1.5 * f, ey + 1.2, hi)
        c.px(ex - 1.2 * f, ey + 1.2, hi)
    # 身体
    c.ell(x, y, 4.8 * s, 2.6 * s, "K0")
    c.ell(x, y, 4.1 * s, 2.0 * s, dark)
    c.ell(x - 0.3 * f * s, y - 0.4 * s, 3.3 * s, 1.4 * s, col)
    for sx, sy in ((-1.6, -0.4), (0.2, 0.2), (1.5, -0.7), (-0.5, -1.0)):
        px, py = Q(sx, sy)
        c.px(px, py, hi)
    # 头
    c.ell(x + 5.0 * f * s, y - 0.3 * s, 2.6 * s, 2.0 * s, "K0")
    c.ell(x + 5.0 * f * s, y - 0.3 * s, 2.1 * s, 1.5 * s, col)
    c.px(x + 5.6 * f * s, y - 0.9 * s, "G4")
    c.px(x + 5.6 * f * s + 0.4, y - 0.7 * s, "K0")
    c.px(x + 6.3 * f * s, y - 0.2 * s, hi)


def toad(c: Canvas, x, y, s=1.0, col="J2", hi="J4", dark="J1", accent="G4"):
    """正面蹲伏的蟾蜍，宽嘴、鼓眼、疣粒。"""
    # 后腿
    for sgn in (-1, 1):
        c.ell(x + sgn * 5.4 * s, y + 2.4 * s, 2.4 * s, 2.0 * s, "K0")
        c.ell(x + sgn * 5.4 * s, y + 2.4 * s, 1.8 * s, 1.4 * s, dark)
        c.px(x + sgn * 6.8 * s, y + 3.8 * s, hi)
    # 身体
    c.ell(x, y, 6.2 * s, 4.5 * s, "K0")
    c.ell(x, y, 5.5 * s, 3.9 * s, dark)
    c.ell(x, y - 0.4 * s, 4.7 * s, 3.0 * s, col)
    c.ell(x - 1.2 * s, y - 1.4 * s, 2.6 * s, 1.4 * s, hi)
    # 眼泡
    for sgn in (-1, 1):
        ex = x + sgn * 2.8 * s
        ey = y - 3.7 * s
        c.ell(ex, ey, 2.0 * s, 2.0 * s, "K0")
        c.ell(ex, ey, 1.5 * s, 1.5 * s, col)
        c.ell(ex, ey, 0.65 * s, 0.95 * s, "K0")
        c.px(ex - 0.5 * s, ey - 0.6 * s, accent)
    # 嘴
    c.arc(x, y + 0.6 * s, 4.7 * s, 2.1 * s, 25, 155, "K0", 1)
    c.arc(x, y + 0.2 * s, 4.2 * s, 1.8 * s, 25, 155, hi, 1)
    # 前足
    for sgn in (-1, 1):
        c.line([(x + sgn * 3.8 * s, y + 2.8 * s), (x + sgn * 6.3 * s, y + 3.8 * s)], "K0", 2)
        c.line([(x + sgn * 3.8 * s, y + 2.8 * s), (x + sgn * 6.3 * s, y + 3.8 * s)], col, 1)
    # 疣粒
    for dx, dy in ((-2.2, 0.6), (0.4, 1.0), (2.0, 0.2), (-0.6, -0.8), (3.0, -1.6)):
        c.px(x + dx * s, y + dy * s, accent)


# ===========================================================================
# 卡牌绘制函数 s06 - s10
# ===========================================================================
def card_s06(c: Canvas):
    """毒经：摊开的古书，书页飘出毒虫。"""
    base(c, seed=306, top="K3", mid="U1", bot="K0")
    stars(c, 20, 306, ymax=22)
    c.glow(32, 22, 30, 24, "U2", 0.6, 1.5)
    c.glow(32, 18, 17, 14, "J1", 0.42, 1.7)
    # 书页上方的毒烟涡
    for rx, ry, a0, a1, col, wm in [(23, 15, 190, 330, "U2", 2.2), (19, 12, 20, 150, "U1", 2.0),
                                     (14, 9, 240, 390, "J1", 1.2)]:
        arc_ribbon(c, 32, 23, rx, ry, a0, a1, col, wm, 0.12, n=26)
    # 书
    c.glow(32, 38, 29, 12, "G1", 0.3, 1.6)
    cover = [(4, 35), (29, 29), (32, 32.5), (35, 29), (60, 35), (58, 46), (33, 47),
             (32, 47.5), (31, 47), (6, 46)]
    c.poly(cover, "K0")
    c.poly([(5, 36), (29, 30.5), (32, 34), (35, 30.5), (59, 36), (57, 45),
            (32, 46), (7, 45)], "U2")
    c.line([(5, 36), (29, 30.5), (32, 34), (35, 30.5), (59, 36)], "G2", 1)
    c.line([(7, 45), (32, 46), (57, 45)], "G1", 1)
    # 书页
    left = [(6.5, 35.5), (29.2, 31.5), (32, 35.2), (32, 44.2), (7.5, 42.8)]
    right = [(57.5, 35.5), (34.8, 31.5), (32, 35.2), (32, 44.2), (56.5, 42.8)]
    c.poly(left, "BONE", outline="K0")
    c.poly(right, "BONE", outline="K0")
    # 页边高光 / 页角
    c.line([(8, 36), (29, 32.3)], "CREAM", 1)
    c.line([(56, 36), (35, 32.3)], "CREAM", 1)
    c.line([(9, 42), (31, 43.3)], "G3", 1)
    c.line([(55, 42), (33, 43.3)], "G3", 1)
    # 书页上的抽象行纹（不构成文字）
    rng = random.Random(306)
    for side, x0, x1 in ((0, 9, 29), (1, 35, 55)):
        for row, yy in enumerate((35.5, 37.2, 38.8, 40.4, 42.0)):
            xx = x0 + 1
            lim = x1 - (3 if row == 4 else 0) - (2 if side else 0)
            while xx < lim:
                seg = rng.randint(2, 5)
                c.line([(xx, yy + (0.6 if side else 0)), (min(lim, xx + seg), yy + (0.6 if side else 0))],
                       "G2" if (row + side) % 2 else "M0", 1)
                xx += seg + rng.randint(1, 3)
    # 中缝
    c.line([(32, 34.5), (32, 44.5)], "G1", 1)
    c.line([(31, 35), (31, 44)], "G0", 1)
    # 红色书签
    bm = [(32, 35), (33, 39), (32, 43), (33.6, 46.2), (32, 45.4), (30.4, 46.6), (31.5, 42)]
    c.poly(bm, "R3", outline="K0")
    c.line([(32, 36), (32, 41)], "R4", 1)
    # 书角金饰
    for x, y in ((6, 36), (58, 36), (8, 44), (56, 44)):
        c.px(x, y, "G3")
        c.px(x + (1 if x < 32 else -1), y, "G4")
    # 书页上浮起的烟
    c.glow(32, 22, 16, 13, "U2", 0.45, 1.6)
    # 蜈蚣（从书心爬出，弯向左上）
    cpts = cubic_bezier((33, 31), (40, 25), (26, 20), (17, 9), 24)
    centipede(c, cpts, s=1.0, segs=11, col="U3", hi="U4", dark="U1", leg="J3", accent="J4")
    # 蝎子（右上）
    scorpion(c, 47.5, 20.5, s=0.74, facing=-1, col="U3", hi="U4", dark="U1", leg="U2", accent="J4")
    # 小毒虫若干
    for x, y in ((12, 19), (24, 13), (39, 9), (55, 27), (41, 28), (8, 28), (50, 28)):
        tiny_bug(c, x, y, "U4", "J4", "U2")
    # 毒烟
    for pts, col in (([(28, 26), (20, 22), (20, 17)], "U3"), ([(38, 26), (43, 22), (39, 17)], "U2"),
                     ([(29, 27), (30, 21), (24, 17)], "J2")):
        c.line(quad_bezier(pts[0], pts[1], pts[2], 12), col, 1)
    # 光点
    for x, y, ss in ((11, 12, 1), (29, 7, 1), (52, 11, 1), (57, 22, 1), (17, 30, 1),
                     (44, 30, 1), (36, 16, 2), (24, 24, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="J4")
    for x, y in ((9, 26), (57, 30), (21, 16), (35, 8), (46, 25), (30, 26)):
        c.px(x, y, "J4")


def card_s07(c: Canvas):
    """以毒攻毒：毒蝎与药瓶相抵，紫色雷光迸裂。"""
    base(c, seed=307, top="K3", mid="U1", bot="K0")
    stars(c, 16, 307, ymax=20)
    # 左紫右绿的双色辉光
    c.glow(20, 30, 22, 20, "U2", 0.55, 1.5)
    c.glow(48, 28, 16, 20, "J1", 0.5, 1.6)
    c.glow(36, 24, 11, 12, "U3", 0.3, 1.7)
    # 地面
    c.poly([(0, 41), (14, 39), (30, 42), (44, 40), (64, 42), (64, 47), (0, 47)], "K0")
    c.line([(2, 42), (15, 40), (29, 43), (45, 41), (62, 43)], "U1", 1)
    c.line([(4, 43), (16, 41)], "T1", 1)
    c.line([(46, 42), (60, 44)], "T1", 1)
    # 蝎子（左）
    c.glow(22, 31, 15, 14, "U2", 0.42, 1.7)
    scorpion(c, 22.0, 31.0, s=1.1, facing=1, col="U3", hi="U5", dark="U1",
             leg="U2", accent="J4")
    # 药瓶（右）
    c.glow(47, 30, 13, 15, "J1", 0.47, 1.7)
    potion_bottle(c, 48.0, 31.0, 0.68)
    c.ell(48, 39.5, 9, 1.4, "K0")
    # 瓶口绿烟
    for x, y in ((46, 16), (50, 14), (48, 12), (52, 18), (44, 19)):
        c.px(x, y, "J4")
        c.px(x + 1, y - 1, "J3")
    c.line([(48, 16), (50, 12), (47, 9)], "J3", 1)
    # 紫色雷光（细而锐，位于两者之间）
    bolts = [
        ([(31, 22), (35, 21), (34, 24), (38, 23), (40, 22)], (1, 2, 3)),
        ([(36, 27), (39, 27), (38, 30), (41, 29), (43, 27)], (1, 2, 3)),
        ([(28, 17), (33, 16), (34, 19), (39, 18)], (1, 1, 2)),
        ([(36, 34), (39, 33), (40, 35), (43, 34)], (1, 1, 2)),
    ]
    for pts, ww in bolts:
        bolt(c, pts, core="WHITE", mid="U4", outer="U3", glow="U2",
             strength=0.36, radius=4.5, widths=ww)
    # 中间炸裂的雷星
    c.glow(37, 25, 8, 7, "U3", 0.4, 1.7)
    spark_burst(c, 37, 25, 5.5, "U4", "WHITE", 8, seed=7)
    sparkle(c, 37, 25, 2, core="WHITE", arm="U4")
    # 绿色电点
    for x, y in ((43, 18), (41, 20), (44, 33), (39, 31), (46, 14), (42, 36)):
        c.px(x, y, "J4")
        c.px(x + 1, y, "J3")
    # 光点
    for x, y, ss in ((56, 20, 1), (57, 33, 1), (9, 17, 1), (12, 36, 1), (21, 12, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4" if x > 40 else "U4")
    for x, y in ((17, 17), (28, 16), (53, 23), (54, 36), (5, 29), (59, 27)):
        c.px(x, y, "U4" if x < 32 else "J4")


def card_s08(c: Canvas):
    """五毒蚀心：蝎、蛇、蜈蚣、壁虎、蟾蜍环心。"""
    base(c, seed=308, top="K3", mid="U1", bot="K0")
    stars(c, 12, 308, ymax=18)
    c.glow(32, 24, 30, 25, "U2", 0.5, 1.5)
    c.glow(32, 24, 18, 17, "R1", 0.42, 1.7)
    # 环心阵：一圈细线与五处绿点
    c.ring(32, 24, 21.0, 18.5, "U2", 1)
    for i in range(10):
        a = math.radians(i * 36)
        c.px(32 + math.cos(a) * 21.0, 24 + math.sin(a) * 18.5, "J4" if i % 2 else "U4")
    # 蝎（左上）
    c.glow(16, 13, 13, 11, "K0", 0.55, 1.25)
    c.glow(16, 13, 10, 9, "U2", 0.42, 1.7)
    scorpion(c, 16.0, 13.2, s=0.74, facing=1, col="U4", hi="U5", dark="U1",
             leg="U2", accent="G4")
    # 蛇（右上）：S 形从尾到头
    spts = [(59, 20), (55, 20), (52, 17), (53, 13), (50, 9), (46, 6), (42, 7), (40.5, 10)]
    c.glow(49, 12, 12, 10, "K0", 0.5, 1.25)
    c.glow(49, 12, 10, 9, "J1", 0.38, 1.7)
    snake(c, spts, s=0.92, col="J3", hi="J5", dark="J1", accent="G4", tongue="R4")
    # 蜈蚣（右）：从右下弯向心口外侧
    cpts = quad_bezier((62, 30), (57, 30), (49, 25), 20)
    c.glow(54, 27, 11, 8, "K0", 0.55, 1.25)
    c.glow(54, 27, 10, 7, "U2", 0.4, 1.7)
    centipede(c, cpts, s=1.0, segs=9, col="J3", hi="J5", dark="J1",
              leg="G3", accent="G4")
    # 壁虎（右下，面朝左）
    c.glow(46, 40.0, 12, 8, "K0", 0.52, 1.25)
    c.glow(46, 40.0, 9, 7, "J1", 0.35, 1.7)
    gecko(c, 46.0, 40.0, s=0.82, facing=-1, col="J4", hi="J5", dark="J2", accent="G4")
    # 蟾蜍（左下）
    c.glow(17, 37.5, 12, 9, "K0", 0.52, 1.25)
    c.glow(17, 37.5, 9, 8, "J1", 0.38, 1.7)
    toad(c, 17.0, 37.5, s=0.86, col="J2", hi="J4", dark="J1", accent="G4")
    # 中心的心
    c.glow(32, 24, 12, 12, "K0", 0.45, 1.25)
    c.glow(32, 24, 12, 12, "R2", 0.55, 1.7)
    draw_heart(c, 32, 24, 6.0, base="R3", hi="R4", dim="R1", glow_col="U2")
    # 心上的紫黑脉络
    for pts in ([(32, 25), (29, 22), (26, 20)], [(32, 25), (36, 22), (39, 20)],
                [(32, 26), (32, 31), (30, 34)], [(32, 26), (35, 30), (38, 30)]):
        c.line(pts, "U3", 1)
        c.px(pts[-1][0], pts[-1][1], "J4")
    c.px(30, 22, "R5")
    c.px(31, 21, "WHITE")
    c.px(34, 23, "R2")
    c.line([(32, 21), (31, 24), (33, 26)], "K0", 1)
    # 小毒虫点缀
    for x, y in ((26, 7), (34, 7), (61, 22), (7, 27), (29, 43), (36, 43), (5, 39), (58, 5)):
        tiny_bug(c, x, y, "U4", "J4", "U2")
    # 毒雾与光点
    for x, y, ss in ((8, 20, 1), (56, 4, 1), (60, 33, 1), (50, 44, 1),
                     (7, 43, 1), (24, 20, 1), (40, 20, 1), (32, 8, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="J4")
    for x, y in ((22, 24), (42, 24), (30, 37), (35, 12), (14, 31), (51, 39)):
        c.px(x, y, "J4")


def card_s09(c: Canvas):
    """百草回春：百草生辉，灵芝与花齐放。"""
    base(c, seed=309, top="K3", mid="T1", bot="J0")
    stars(c, 22, 309, ymax=20)
    c.glow(32, 25, 33, 27, "J1", 0.6, 1.5)
    c.glow(32, 25, 23, 21, "G1", 0.32, 1.7)
    # 放射光
    for i in range(22):
        ang = math.radians(i * 16.36 + 8)
        r0, r1 = 13, 22 + (i % 3) * 5
        c.line([(32 + math.cos(ang) * r0, 25 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 25 + math.sin(ang) * r1)],
               "G2" if i % 2 else "J2", 1)
    # 远山
    hills(c, 43, 4, "J1", seed=309, hi="J2")
    # 地面
    c.ell(32, 45, 30, 4.5, "J0")
    # 草叶
    rng = random.Random(309)
    for i in range(26):
        gx = rng.uniform(2, 62)
        gh = rng.uniform(3, 13)
        lean = rng.uniform(-4, 4)
        col = rng.choice(["J2", "J2", "J3", "T2", "J1"])
        pts = quad_bezier((gx, 47), (gx + lean * 0.5, 47 - gh * 0.5), (gx + lean, 47 - gh), 12)
        c.line(pts, col, 1)
        c.px(pts[-1][0], pts[-1][1], "J4" if col != "J1" else "J2")
    # 灵芝（左中，赤红金边）
    c.glow(21, 25, 16, 13, "R1", 0.45, 1.7)
    stem = quad_bezier((22.5, 29), (23.5, 36), (24.5, 44.5), 16)
    sw = [1.8 + 1.4 * (i / 16) for i in range(17)]
    ribbon(c, stem, [w + 1.0 for w in sw], "K0")
    ribbon(c, stem, sw, "G2")
    c.line([(x - 0.5, y) for x, y in stem[2:]], "G3", 1)
    c.line([(x + 1.0, y) for x, y in stem[3:]], "G1", 1)
    for ss in (0.15, 0.42, 0.7):
        i = int(ss * 16)
        c.line([(stem[i][0] - 2, stem[i][1] + 1), (stem[i][0] + 2, stem[i][1])], "G1", 1)
    # 根部裙边
    c.ell(24, 44, 4.5, 1.8, "G2")
    c.ell(24, 44, 3.2, 1.2, "G3")
    # 灵芝伞盖
    cap = (ell_mask(21, 22.5, 11.5, 4.6) | ell_mask(15.5, 24.5, 5.8, 3.7) |
           ell_mask(26.5, 24.5, 5.8, 3.7) | ell_mask(21, 26.0, 8.0, 2.8))
    c.dither(cap, "R2")
    c.dither(cap & (YY < 22) & (BAY < 0.55), "R3")
    c.dither(cap & (YY < 20.6) & (BAY < 0.35), "R4")
    c.dither(cap & (YY > 25.5) & (BAY < 0.6), "R1")
    c.dither(cap & (YY > 27.5), "G2")
    # 伞盖云纹
    c.arc(21, 23.5, 10.5, 4.0, 195, 345, "G4", 1)
    c.arc(21, 23.5, 7.4, 2.8, 200, 340, "G3", 1)
    c.arc(21, 23.5, 4.3, 1.8, 205, 335, "G2", 1)
    c.arc(21, 25, 9.0, 3.0, 200, 340, "R4", 1)
    for x, y in ((13, 23), (18, 20), (24, 20), (29, 23)):
        c.px(x, y, "G4")
        c.px(x, y - 1, "R5")
    for x, y in ((15, 26), (22, 27), (28, 26)):
        c.px(x, y, "R1")
    # 伞盖下缘高光
    c.line([(12, 26.5), (16, 28.2), (21, 28.8), (26, 28), (30, 26.5)], "G3", 1)
    # 白花（右中）
    stem2 = quad_bezier((46, 26), (45, 35), (47, 45), 16)
    c.line(stem2, "K0", 3)
    c.line(stem2, "J2", 2)
    c.line(stem2, "J3", 1)
    for ang, ln, wd in ((-125, 5.5, 2.2), (40, 5.0, 2.0), (-45, 4.0, 1.8)):
        petal(c, 46, 35, ang, 0.5, ln, wd, "J3", hi="J4")
    simple_flower(c, 46, 23.5, 6.4, 8, col="CREAM", hi="WHITE", center="G4")
    c.ell(46, 23.5, 1.6, 1.6, "G4")
    c.px(46, 23.5, "G5")
    starspark = [(46, 17), (40, 22), (52, 22), (41, 29), (52, 29)]
    for x, y in starspark:
        c.px(x, y, "WHITE")
    # 蓝色小花（左下）
    c.line(quad_bezier((11, 36), (12, 41), (10, 46), 10), "J2", 1)
    simple_flower(c, 11, 34.5, 3.8, 5, col="J4", hi="J5", center="G3")
    for ang in (-145, -35):
        petal(c, 11, 37, ang, 0.5, 4.5, 1.8, "J3", hi="J4")
    # 小红花 / 花苞
    for (bx, by, cc) in ((32, 38, "R4"), (36, 33, "R3"), (54, 35, "R4"), (6, 41, "R3")):
        c.ell(bx, by, 1.5, 1.5, cc)
        c.px(bx, by, "G4")
        c.line([(bx, by + 1), (bx - 1, by + 5)], "J2", 1)
    # 治愈光点
    for x, y, ss in ((13, 13, 1), (31, 11, 2), (40, 8, 1), (55, 13, 1), (58, 27, 2),
                     (7, 24, 1), (34, 20, 1), (39, 30, 1), (24, 10, 1), (51, 38, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4" if ss > 1 else "J4")
    for x, y in ((28, 18), (50, 18), (19, 14), (43, 44), (16, 42), (38, 13), (60, 36)):
        c.px(x, y, "J4")


def card_s10(c: Canvas):
    """万蛊噬心：万千紫黑蛊虫化作鬼面漩涡。"""
    base(c, seed=310, top="U1", mid="K2", bot="K0")
    c.glow(32, 23, 32, 27, "U2", 0.63, 1.5)
    c.glow(32, 23, 21, 20, "J1", 0.36, 1.7)
    # 四臂蛊虫漩涡（内端止于鬼面之外）
    for k in range(4):
        pts = spiral_pts(32, 23, 30, 15, k * 90 + 20, k * 90 + 265, 40, 1.0, 0.84)
        ws = [0.35 + 1.8 * ((i + 1) / 40) ** 0.8 for i in range(41)]
        ribbon(c, pts, [w + 1.0 for w in ws], "K0")
        ribbon(c, pts, ws, "U2" if k % 2 else "U3")
        c.line(pts[6:36], "U3" if k % 2 else "U4", 1)
        for i in range(4, 40, 6):
            xx, yy = pts[i]
            c.px(xx, yy, "J4")
            c.px(xx + 1, yy - 1, "U4")
    # 蛊虫群（沿漩涡）
    rng = random.Random(310)
    for _ in range(44):
        k = rng.randrange(4)
        t = rng.uniform(0.08, 1.0)
        ang = math.radians(k * 90 + 20 + 250 * t)
        rr = 30 - 15 * t
        x = 32 + math.cos(ang) * rr
        y = 23 + math.sin(ang) * rr * 0.84
        if rng.random() < 0.28:
            tiny_bug(c, x, y, "U4", "J4", "U2")
        else:
            c.px(x, y, rng.choice(["U4", "U3", "J4", "U2"]))
            c.px(x + rng.choice((-1, 0, 1)), y + rng.choice((-1, 0, 1)), "U3")
    # 鬼面：先压一层暗底，让脸从漩涡里浮出来
    c.glow(32, 22.5, 15, 15, "K0", 0.7, 1.2)
    face = ell_mask(32, 22.5, 10.9, 12.0)
    c.dither(face, "U1")
    c.dither(face & (BAY < 0.42), "K1")
    c.dither(face & (XX < 28) & (BAY < 0.55), "U2")
    c.dither(face & (YY > 30) & (BAY < 0.5), "U2")
    edge = face & ~_erode(face)
    c.dither(edge, "U4", 0.95)
    c.dither(edge & (XX < 30), "J3", 0.45)
    c.dither(edge & (XX >= 31) & (YY < 22), "U5", 0.3)
    # 鬼角烟雾
    for sx in (-1, 1):
        horn = spiral_pts(32 + sx * 11, 10, 5.5, 0.8,
                          120 if sx > 0 else 240, 420 if sx > 0 else 600, 26, 1.0, 0.85)
        c.line(horn, "U3", 2)
        c.line(horn, "U4", 1)
        c.line(quad_bezier((32 + sx * 12, 17), (32 + sx * 16, 12), (32 + sx * 18, 4), 14), "U2", 2)
    # 眼窝与绿火
    for sx in (-1, 1):
        ex = 32 + sx * 4.9
        ey = 20.3
        c.ell(ex, ey, 3.8, 3.4, "K0")
        c.glow(ex, ey, 5.5, 5.5, "J2", 0.6, 1.4)
        c.ell(ex, ey, 2.5, 2.3, "J2")
        c.ell(ex, ey, 1.5, 1.4, "J4")
        c.ell(ex, ey - 0.2, 0.7, 0.9, "WHITE")
        c.px(ex + sx * 1.8, ey + 0.8, "J3")
        c.px(ex - sx * 1.2, ey - 2.6, "U5")
    # 鼻
    c.poly([(32, 24.0), (30.2, 27.8), (33.8, 27.8)], "K0")
    c.px(32, 25.0, "U4")
    # 裂口
    mouth = [(26.0, 30.4), (28.8, 29.2), (32, 29.8), (35.2, 29.2), (38.0, 30.4),
             (36.5, 34.6), (32, 35.8), (27.5, 34.6)]
    c.poly(mouth, "K0", outline="U3")
    c.glow(32, 32.5, 5.5, 3.8, "J1", 0.55, 1.4)
    # 獠牙
    for x, y0, y1 in ((27.8, 30.4, 32.6), (30.6, 29.6, 31.6), (33.4, 29.6, 31.6),
                       (36.2, 30.4, 32.6)):
        c.line([(x, y0), (x + (0.5 if x < 32 else -0.5), y1)], "U5", 1)
    for x, y0, y1 in ((29.2, 34.6, 31.6), (32.0, 35.2, 32.0), (34.8, 34.6, 31.6)):
        c.line([(x, y0), (x, y1)], "U4", 1)
    # 面部裂纹与虫蚀痕
    for pts in ([(22, 24), (24, 26), (23, 29)], [(42, 24), (40, 26), (41, 29)],
                [(29, 16), (28, 19)], [(35, 16), (36, 19)]):
        c.line(pts, "K0", 1)
        c.px(pts[-1][0], pts[-1][1], "U4")
    # 边缘爬出的虫
    for x, y in ((19, 11), (44, 12), (15, 30), (50, 30), (24, 41), (42, 40),
                 (26, 7), (40, 7), (58, 22), (7, 24)):
        tiny_bug(c, x, y, "U4" if (x + y) % 2 else "J4", "J4", "U2")
    # 光点
    for x, y, ss in ((4, 15, 1), (59, 14, 1), (6, 38, 1), (58, 41, 1),
                     (22, 5, 1), (45, 4, 2), (28, 44, 1), (35, 44, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="J4")


# ===========================================================================
# 符法组共用：太极 / 五行珠
# ===========================================================================
def _taiji(c: Canvas, cx, cy, R, light="CREAM", dark="U1", rim="G3", hi="G4",
           dot_light="WHITE", dot_dark=None, outline="K0"):
    """像素太极：左白右黑 + 上下鱼眼，S 形分界。"""
    dx = XX - cx
    dy = YY - cy
    ins = dx * dx + dy * dy <= R * R
    up = dx * dx + (dy + R * 0.5) ** 2 <= (R * 0.5) ** 2
    dn = dx * dx + (dy - R * 0.5) ** 2 <= (R * 0.5) ** 2
    wh = ((dx < 0) & ~dn) | up
    c.dither(ins & wh, light)
    c.dither(ins & ~wh, dark)
    if R >= 10:
        c.dither(ins & wh & (YY > cy + 2) & (BAY < 0.28), "G4")
        c.dither(ins & ~wh & (BAY < 0.22) & (XX < cx - 2), "U2")
    # 鱼眼
    dm = (XX - cx) ** 2 + (YY - (cy - R * 0.5)) ** 2 <= max(1.0, R * 0.18) ** 2
    c.dither(dm, dot_dark or dark)
    wm = (XX - cx) ** 2 + (YY - (cy + R * 0.5)) ** 2 <= max(1.0, R * 0.18) ** 2
    c.dither(wm, light)
    c.px(cx, cy - R * 0.5, dot_light if R >= 10 else light)
    c.px(cx, cy + R * 0.5, dot_dark or dark)
    # 外圈
    if R >= 10:
        c.ring(cx, cy, R, R, outline, 3)
        c.ring(cx, cy, R, R, rim, 2)
        c.arc(cx, cy, R - 1, R - 1, 200, 340, hi, 1)
        c.arc(cx, cy, R - 1, R - 1, 20, 160, rim, 1)
    else:
        c.ring(cx, cy, R, R, outline, 2)
        c.ring(cx, cy, R, R, rim, 1)
        c.arc(cx, cy, R, R, 200, 340, hi, 1)


_ORB_DEF = {
    "metal": ("G4", "G5", "WHITE", "G2"),
    "water": ("L2", "L3", "WHITE", "L1"),
    "wood": ("J3", "J4", "J5", "J2"),
    "fire": ("F3", "F4", "F5", "R2"),
    "earth": ("G3", "G4", "G5", "G2"),
}


def _element_orb(c: Canvas, x, y, kind, r=4.3):
    a, b, hi, dk = _ORB_DEF[kind]
    c.glow(x, y, r * 2.3, r * 2.3, dk, 0.5, 1.6)
    c.ell(x, y, r + 1.4, r + 1.4, "K0")
    c.ell(x, y, r, r, "K2")
    c.ell(x, y, r - 0.9, r - 0.9, a)
    c.arc(x, y, r - 0.9, r - 0.9, 190, 330, b, 1)
    c.arc(x, y, r, r, 20, 160, dk, 1)
    if kind == "metal":
        c.poly([(x, y - 2.6), (x + 2.0, y), (x, y + 2.6), (x - 2.0, y)], hi)
        c.line([(x, y - 2.6), (x - 2.0, y)], b, 1)
        c.px(x, y, a)
    elif kind == "water":
        c.poly([(x, y - 3.0), (x + 2.1, y + 0.5), (x + 1.2, y + 2.2),
                (x, y + 2.8), (x - 1.2, y + 2.2), (x - 2.1, y + 0.5)], b)
        c.px(x - 0.8, y + 0.2, "WHITE")
        c.px(x - 0.5, y - 0.8, "WHITE")
    elif kind == "wood":
        petal(c, x, y + 1.5, -62, 0.5, 5.2, 1.9, b, hi=hi, vein=dk)
        petal(c, x, y + 1.5, 62, 0.5, 5.2, 1.9, b, hi=hi, vein=dk)
        c.px(x, y + 1.4, dk)
    elif kind == "fire":
        c.poly([(x, y + 2.8), (x - 2.2, y + 0.8), (x - 1.4, y - 1.2), (x - 0.3, y - 2.8),
                (x + 0.4, y - 1.2), (x + 1.8, y - 2.2), (x + 2.2, y + 0.6)], b)
        c.poly([(x, y + 2.2), (x - 0.9, y + 0.4), (x, y - 1.4), (x + 0.9, y + 0.4)], hi)
    elif kind == "earth":
        c.rect(x - 2.2, y - 2.2, x + 2.2, y + 2.2, b)
        c.rect(x - 1.0, y - 1.0, x + 1.0, y + 1.0, a)
        c.line([(x - 2.2, y - 2.2), (x + 2.2, y - 2.2)], hi, 1)
        c.line([(x - 2.2, y - 2.2), (x - 2.2, y + 2.2)], hi, 1)


# ===========================================================================
# 卡牌绘制函数 q01 - q05
# ===========================================================================
def card_q01(c: Canvas):
    """引雷符：明黄符纸引下青白闪电。"""
    base(c, seed=401, top="K3", mid="K2", bot="K0")
    stars(c, 18, 401, ymax=18)
    # 雷云
    for cx, cy, rx, ry in ((12, 5, 19, 7), (51, 5, 19, 7), (32, 2, 22, 5)):
        c.glow(cx, cy, rx, ry, "U2", 0.6, 1.3)
        c.glow(cx, cy + 1, rx * 0.7, ry * 0.6, "U1", 0.4, 1.4)
    hills(c, 45, 3, "T0", seed=401, hi="T1")
    # 符纸周围金光与放射线
    c.glow(32, 25, 27, 25, "G1", 0.55, 1.5)
    c.glow(32, 25, 18, 18, "G2", 0.35, 1.7)
    for i in range(18):
        ang = math.radians(i * 20 + 10)
        r0 = 17
        r1 = 22 + (i % 3) * 3.0
        c.line([(32 + math.cos(ang) * r0, 25 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 25 + math.sin(ang) * r1)],
               "G2" if i % 2 else "G3", 1)
    # 主雷
    m1 = [(35, 0), (31, 3), (35, 6), (30, 9), (34, 12), (32, 14)]
    bolt(c, m1, core="L3", mid="L2", outer="L1", glow="L0", strength=0.65, radius=7.5, widths=(1, 2, 4))
    m2 = [(31, 3), (25, 5), (27, 8), (21, 11)]
    bolt(c, m2, core="L3", mid="L2", outer="L1", glow="L0", strength=0.45, radius=5.5, widths=(1, 2, 2))
    m3 = [(34, 6), (41, 7), (39, 10), (45, 12)]
    bolt(c, m3, core="L3", mid="L2", outer="L1", glow="L0", strength=0.45, radius=5.5, widths=(1, 2, 2))
    # 符纸
    stamp_talisman(c, 32, 26, 14, 24, angle=5, seed=1, bright=True,
                   glow_col="G2", glow_strength=0.45)
    # 符纸引雷的亮点
    sparkle(c, 32, 14, 3, core="WHITE", arm="G4")
    spark_burst(c, 32, 14, 7, "L2", "WHITE", 8, seed=41)
    # 符纸边缘的电弧与金屑
    for pts in ([(24, 17), (20, 19), (22, 22)], [(41, 21), (44, 23), (42, 26)],
                [(22, 31), (19, 34), (22, 36)], [(39, 35), (43, 33), (44, 37)]):
        c.line(pts, "L2", 1)
        c.px(pts[-1][0], pts[-1][1], "WHITE")
    for x, y, ss in ((11, 24, 1), (53, 27, 1), (20, 8, 1), (46, 9, 1),
                     (16, 39, 1), (49, 40, 1), (9, 15, 1), (56, 16, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")
    for x, y in ((26, 12), (39, 13), (23, 27), (41, 31), (28, 41), (36, 43)):
        c.px(x, y, "G4")
    # 地面余波
    c.arc(32, 44, 14, 3, 20, 160, "G2", 1)
    c.arc(32, 45, 20, 4, 20, 160, "T2", 1)


def card_q02(c: Canvas):
    """五行护身：金木水火土五色环阵护体。"""
    base(c, seed=402, top="K3", mid="K2", bot="K0")
    stars(c, 26, 402, ymax=30)
    c.glow(32, 25, 31, 24, "U2", 0.42, 1.5)
    c.glow(32, 25, 23, 21, "T1", 0.45, 1.7)
    # 五色环阵：外圈 + 五边形连线 + 内星线
    c.ring(32, 25, 24.5, 21.5, "G2", 1)
    c.ring(32, 25, 17.5, 15.5, "T2", 1)
    orbs = [(32.0, 4.8), (55.0, 17.2), (44.5, 41.0), (19.5, 41.0), (9.0, 17.2)]
    kinds = ["metal", "water", "wood", "fire", "earth"]
    for i in range(5):
        x0, y0 = orbs[i]
        x1, y1 = orbs[(i + 1) % 5]
        c.line([(x0, y0), (x1, y1)], "G2", 1)
        c.px(x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5, "G3")
    # 五角星连线（细，半透明）
    for i in range(5):
        x0, y0 = orbs[i]
        x1, y1 = orbs[(i + 2) % 5]
        c.line([(x0, y0), (x1, y1)], "T2", 1)
    # 护体光罩弧
    for a0, a1 in ((200, 250), (290, 340), (20, 70), (110, 160)):
        c.arc(32, 25, 20.5, 18.5, a0, a1, "L1", 1)
    c.arc(32, 25, 26.5, 23.0, 205, 335, "G3", 1)
    c.arc(32, 25, 26.5, 23.0, 25, 155, "G2", 1)
    # 立姿人影
    c.glow(32, 27, 12, 15, "L0", 0.42, 1.7)
    # 腿 / 袍摆
    c.poly([(26.0, 35), (38.0, 35), (41, 47), (23, 47)], "K0")
    c.poly([(27.5, 36), (36.5, 36), (38.0, 45.5), (26.0, 45.5)], "T0")
    c.line([(32, 37), (32, 46)], "T1", 1)
    # 躯干
    c.poly([(26, 23), (38, 23), (40, 30), (38, 36), (26, 36), (24, 30)], "K0")
    c.poly([(27, 24), (37, 24), (38.5, 30), (36, 35), (28, 35), (25.5, 30)], "T0")
    # 双臂（向两侧垂下）
    c.line([(26, 25), (20, 29), (17, 35)], "K0", 4)
    c.line([(38, 25), (44, 29), (47, 35)], "K0", 4)
    c.line([(26, 25), (21, 29), (18, 34)], "T1", 1)
    c.line([(38, 25), (43, 29), (46, 34)], "T1", 1)
    c.ell(17, 36, 1.5, 1.6, "T0")
    c.ell(47, 36, 1.5, 1.6, "T0")
    # 头 / 发髻
    c.ell(32, 19.5, 3.7, 4.1, "K0")
    c.ell(32, 19.5, 2.9, 3.3, "T0")
    c.ell(32, 14.6, 1.8, 1.5, "K0")
    # 轮廓亮边
    c.arc(32, 19.5, 3.7, 4.1, 190, 330, "L1", 1)
    c.line([(27, 24), (25.5, 30)], "L1", 1)
    c.line([(26, 35), (25, 42)], "T2", 1)
    c.line([(38, 35), (39, 42)], "T2", 1)
    # 心口护体光
    c.glow(32, 29, 6, 6, "L1", 0.5, 1.7)
    c.ell(32, 29, 1.6, 1.6, "L2")
    c.px(32, 29, "WHITE")
    # 五色珠
    for (x, y), kind in zip(orbs, kinds):
        _element_orb(c, x, y, kind, r=4.2)
        # 朝心口的细光
        dx, dy = 32 - x, 28 - y
        ll = math.hypot(dx, dy) or 1
        for tt in (0.52, 0.62):
            c.px(x + dx * tt, y + dy * tt, _ORB_DEF[kind][0])
    # 光粒
    for x, y, ss in ((20, 17, 1), (44, 18, 1), (14, 31, 1), (50, 32, 1),
                     (27, 10, 1), (37, 10, 1), (32, 43, 1), (20, 44, 1), (44, 44, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")


def card_q03(c: Canvas):
    """太极劲：阴阳太极图与推掌气劲。"""
    base(c, seed=403, top="K3", mid="K2", bot="U0")
    stars(c, 22, 403, ymax=26)
    c.glow(26, 24, 26, 24, "L0", 0.45, 1.5)
    c.glow(26, 24, 19, 19, "G1", 0.35, 1.7)
    # 背景气旋
    for rx, ry, a0, a1, col, wm in [(29, 24, 130, 310, "T2", 2.0), (25, 21, 300, 460, "U2", 1.8),
                                     (22, 17, 20, 120, "L0", 1.6)]:
        arc_ribbon(c, 26, 24, rx, ry, a0, a1, col, wm, 0.15, outline="K0" if wm > 1.8 else None, n=26)
    # 太极
    c.glow(25, 24, 18, 18, "G1", 0.5, 1.7)
    _taiji(c, 24.5, 24.0, 13.0, light="CREAM", dark="U1", rim="G3", hi="G4")
    c.arc(24.5, 24, 15.3, 15.3, 195, 345, "G2", 1)
    # 推掌气劲：从右向左的同心弧
    for rx, ry, wm, col in ((17.5, 16.5, 2.4, "L2"), (20.5, 19.0, 1.8, "G3"),
                            (22.8, 20.6, 1.2, "L1")):
        arc_ribbon(c, 24.5, 24, rx, ry, -52, 52, col, wm, 0.15, outline="K0" if wm > 2 else None, n=18)
    # 推掌的手（从右缘推出）
    # 袖
    c.poly([(52, 23), (64, 15), (64, 43), (53, 37)], "K0")
    c.poly([(53, 24), (64, 17), (64, 41), (53, 36)], "T1")
    c.poly([(54, 27), (64, 22), (64, 35), (54, 34)], "T0")
    c.line([(53, 24), (53, 36)], "G3", 2)
    c.line([(54, 24), (54, 36)], "G4", 1)
    for yy in (28, 32):
        c.px(58, yy, "T2")
    # 掌
    c.poly([(46, 23), (54, 22), (57, 26), (56, 32), (53, 36), (47, 35), (43, 32), (43, 27)], "K0")
    c.poly([(46.5, 24), (53.5, 23), (56, 26.5), (55, 31.5), (52.5, 35), (47.5, 34), (44.2, 31.5), (44.2, 27.5)], "BONE")
    # 掌的高光
    c.poly([(47, 25), (52, 24), (53, 27), (49, 29), (45.8, 28)], "CREAM")
    c.line([(45, 30), (47, 32), (51, 33)], "G3", 1)
    c.line([(49, 26), (50, 30)], "G2", 1)
    c.line([(51, 24.5), (53.5, 26)], "G3", 1)
    # 四指
    for (x0, y0, x1, y1, w0, w1) in (
        (45.0, 24.8, 37.0, 23.0, 3.8, 3.2),
        (44.2, 27.5, 36.0, 27.0, 4.0, 3.2),
        (44.2, 30.2, 36.5, 31.0, 4.0, 3.2),
        (45.4, 32.6, 39.0, 34.4, 3.6, 2.8),
    ):
        pts = quad_bezier((x0, y0), ((x0 + x1) / 2, (y0 + y1) / 2 - 0.8), (x1, y1), 8)
        ws = [w0 + (w1 - w0) * (i / 8) for i in range(9)]
        ribbon(c, pts, [w + 1.4 for w in ws], "K0")
        ribbon(c, pts, ws, "BONE")
        # 指背高光
        c.line([(pts[i][0], pts[i][1] - 0.6) for i in range(1, 8)], "CREAM", 1)
        c.px(pts[-1][0], pts[-1][1], "CREAM")
    # 拇指
    tp = quad_bezier((47.2, 23.2), (47.5, 19.5), (46.4, 16.2), 8)
    tw = [3.4 - 0.8 * i / 8 for i in range(9)]
    ribbon(c, tp, [w + 1.4 for w in tw], "K0")
    ribbon(c, tp, tw, "BONE")
    c.line([(p[0] - 0.6, p[1]) for p in tp[1:7]], "CREAM", 1)
    # 掌边气劲
    spark_burst(c, 40, 29, 6, "L2", "WHITE", 8, seed=43)
    sparkle(c, 37, 27, 2, core="WHITE", arm="L2")
    # 光点
    for x, y, ss in ((12, 10, 1), (42, 10, 2), (9, 32, 1), (22, 42, 1), (35, 42, 1),
                     (56, 12, 1), (44, 42, 1), (31, 7, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")
    for x, y in ((14, 18), (17, 34), (36, 11), (52, 44), (28, 42), (41, 20)):
        c.px(x, y, "G4")


def card_q04(c: Canvas):
    """八卦阵：八卦阵盘发青光。"""
    base(c, seed=404, top="K3", mid="K2", bot="U0")
    stars(c, 24, 404, ymax=26)
    c.glow(32, 24, 32, 26, "L0", 0.5, 1.5)
    c.glow(32, 24, 22, 22, "J1", 0.4, 1.7)
    # 放射光
    for i in range(24):
        ang = math.radians(i * 15 + 7.5)
        r0, r1 = 23, 27 + (i % 3) * 1.5
        c.line([(32 + math.cos(ang) * r0, 24 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 24 + math.sin(ang) * r1)], "L1" if i % 2 else "T2", 1)
    # 外圈虚点
    for i in range(24):
        ang = math.radians(i * 15 + 7.5)
        c.px(32 + math.cos(ang) * 27.5, 24 + math.sin(ang) * 23.0, "G3" if i % 3 == 0 else "T2")
    # 八边形外框
    octv = [(32 + math.cos(math.radians(22.5 + 45 * k)) * 23.0,
             24 + math.sin(math.radians(22.5 + 45 * k)) * 20.5) for k in range(8)]
    c.line(octv + [octv[0]], "K0", 3)
    c.line(octv + [octv[0]], "G3", 1)
    for k in range(8):
        c.line([octv[k], octv[(k + 1) % 8]], "G2", 1)
        c.px(octv[k][0], octv[k][1], "G4")
        c.px(octv[k][0] + 1, octv[k][1], "G3")
    # 八卦三爻（离坤兑乾坎艮震巽，按顺时针）
    trigrams = [(1, 0, 1), (0, 0, 0), (1, 1, 0), (1, 1, 1),
                (0, 1, 0), (0, 0, 1), (1, 0, 0), (0, 1, 1)]
    for k in range(8):
        ang = math.radians(-90 + k * 45)
        ux, uy = math.cos(ang), math.sin(ang)
        tx, ty = -uy, ux
        # 小光晕
        gx = 32 + ux * 17.0
        gy = 24 + uy * 15.4
        c.glow(gx, gy, 6.0, 5.4, "L0", 0.45, 1.6)
        for j in range(3):
            rr = 14.2 + j * 2.25
            bx = 32 + ux * rr * 1.0
            by = 24 + uy * rr * 0.91
            if trigrams[k][j]:
                c.line([(bx - tx * 2.9, by - ty * 2.9), (bx + tx * 2.9, by + ty * 2.9)], "L2", 1)
                c.line([(bx - tx * 2.9, by - ty * 2.9 + 0.9), (bx + tx * 2.9, by + ty * 2.9 + 0.9)], "L1", 1)
            else:
                for sgn in (-1, 1):
                    c.line([(bx + sgn * 0.9 * tx - tx * 1.9 * (1 if sgn > 0 else 1) * 0,
                             by + sgn * 0.9 * ty),
                            (bx + sgn * 2.9 * tx, by + sgn * 2.9 * ty)], "L2", 1)
    # 内环
    c.ring(32, 24, 13.0, 11.8, "G2", 1)
    c.ring(32, 24, 11.6, 10.5, "T2", 1)
    # 中心小太极
    c.glow(32, 24, 9, 9, "L1", 0.45, 1.7)
    _taiji(c, 32, 24, 6.6, light="L3", dark="U1", rim="G3", hi="G4")
    # 阵眼亮光
    c.glow(32, 24, 5.5, 5.5, "L2", 0.45, 1.8)
    # 八道阵光
    for k in range(8):
        ang = math.radians(k * 45)
        c.line([(32 + math.cos(ang) * 14.5, 24 + math.sin(ang) * 13.2),
                (32 + math.cos(ang) * 16.5, 24 + math.sin(ang) * 15.0)], "G4", 1)
    # 星芒
    for x, y, ss in ((8, 8, 1), (56, 8, 1), (6, 39, 1), (58, 39, 1),
                     (32, 2, 2), (32, 46, 1), (2, 24, 1), (62, 24, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="L2")
    # 上升青气
    for x, y in ((20, 5), (42, 4), (12, 32), (52, 30), (28, 44), (38, 45)):
        c.px(x, y, "L2")
        c.px(x, y - 1, "L1")


def card_q05(c: Canvas):
    """净天地神咒：净化法印、白色莲华与符纸。"""
    base(c, seed=405, top="K3", mid="K2", bot="K0")
    stars(c, 24, 405, ymax=26)
    c.glow(32, 26, 30, 27, "L0", 0.48, 1.5)
    c.glow(32, 26, 23, 23, "G1", 0.5, 1.6)
    # 法印圆环
    c.ring(32, 26, 21.5, 20.5, "G2", 1)
    c.ring(32, 26, 19.0, 18.0, "L1", 1)
    c.arc(32, 26, 21.5, 20.5, 200, 340, "G4", 1)
    c.arc(32, 26, 21.5, 20.5, 20, 160, "G3", 1)
    # 法印光芒
    for i in range(24):
        ang = math.radians(i * 15 + 7.5)
        r0 = 15
        r1 = 18 + (i % 3) * 2.5
        c.line([(32 + math.cos(ang) * r0, 26 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 26 + math.sin(ang) * r1)],
               "G2" if i % 2 else "L1", 1)
    for i in range(8):
        ang = math.radians(i * 45)
        x = 32 + math.cos(ang) * 21.5
        y = 26 + math.sin(ang) * 20.5
        c.ell(x, y, 1.3, 1.3, "G3")
        c.px(x, y, "WHITE")
    # 向上光柱
    c.glow(32, 14, 8, 15, "L0", 0.35, 1.5)
    for x in (29, 32, 35):
        for yy in range(0, 12, 3):
            c.px(x, yy, "L1" if x == 32 else "T2")
    # 四周符纸
    for (cx, cy, w, h, ang, sd) in ((10.5, 9.5, 8, 16, -22, 1), (53.5, 9.5, 8, 16, 22, 2),
                                    (7, 33, 8, 15, 64, 3), (57, 33, 8, 15, -64, 4)):
        stamp_talisman(c, cx, cy, w, h, angle=ang, seed=sd, bright=True,
                       glow_col="G2", glow_strength=0.35)
    # 莲华
    c.glow(32, 28, 19, 16, "L1", 0.4, 1.7)
    for i in range(12):
        ang = -90 + i * 30
        petal(c, 32, 28, ang, 3.0, 16.5, 4.4, "L1", hi="L2", outline="K0", vein="T2")
    for i in range(10):
        ang = -90 + 18 + i * 36
        petal(c, 32, 28, ang, 3.5, 13.5, 4.0, "BONE", hi="CREAM", outline="T1", vein="G3")
    for i in range(8):
        ang = -90 + i * 45
        petal(c, 32, 28, ang, 2.5, 9.8, 3.2, "CREAM", hi="WHITE", outline="T2", vein="G3")
    for i in range(6):
        ang = -90 + i * 60
        petal(c, 32, 28, ang, 1.0, 5.8, 2.3, "WHITE", hi="WHITE", outline="G3")
    # 花心
    c.glow(32, 28, 5.5, 5.5, "G3", 0.5, 1.7)
    c.ell(32, 28, 2.8, 2.8, "G3")
    c.ell(32, 28, 1.9, 1.9, "G4")
    c.ell(32, 28, 0.9, 0.9, "WHITE")
    for i in range(6):
        a = math.radians(i * 60 + 30)
        c.px(32 + math.cos(a) * 3.4, 28 + math.sin(a) * 3.4, "G5")
    # 底部水波 / 净化涟漪
    for i in range(3):
        c.arc(32, 42 + i * 2, 17 + i * 4, 3.5 + i * 1.2, 20, 160, "L2" if i == 0 else "T2", 1)
    # 净化光点
    for x, y, ss in ((16, 14, 1), (48, 14, 1), (15, 29, 1), (49, 29, 1),
                     (27, 7, 1), (37, 6, 2), (24, 39, 1), (40, 39, 1), (6, 20, 1), (58, 20, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4" if ss > 1 else "L2")
    for x, y in ((22, 19), (44, 21), (29, 14), (36, 17), (12, 41), (52, 41), (33, 43)):
        c.px(x, y, "WHITE" if (x + y) % 3 else "L2")


# ===========================================================================
# 卡牌绘制函数 q06 - q10
# ===========================================================================
def card_q06(c: Canvas):
    """五雷正法：五道雷光轰击法阵。"""
    base(c, seed=406, top="K3", mid="U1", bot="K0")
    stars(c, 14, 406, ymax=16)
    # 雷云
    for cx, cy, rx, ry in ((8, 5, 17, 6), (32, 3, 20, 5), (56, 5, 17, 6)):
        c.glow(cx, cy, rx, ry, "U2", 0.62, 1.3)
        c.glow(cx, cy + 1, rx * 0.6, ry * 0.6, "U1", 0.42, 1.4)
    # 法阵（椭圆透视）
    ax, ay = 32, 38
    c.glow(ax, ay, 29, 11, "G1", 0.55, 1.5)
    c.glow(ax, ay, 18, 7, "L1", 0.45, 1.7)
    c.ring(ax, ay, 23.0, 7.2, "K0", 3)
    c.ring(ax, ay, 23.0, 7.2, "G3", 1)
    c.ring(ax, ay, 20.0, 6.2, "G2", 1)
    c.ring(ax, ay, 13.0, 4.2, "L1", 1)
    c.ring(ax, ay, 6.0, 2.0, "G3", 1)
    for i in range(8):
        a = math.radians(i * 45)
        x = ax + math.cos(a) * 20.0
        y = ay + math.sin(a) * 6.2
        c.ell(x, y, 1.5, 1.5, "K0")
        c.ell(x, y, 1.0, 1.0, "G4")
        c.px(x, y, "WHITE")
    # 阵中心
    c.ell(ax, ay, 3.4, 1.4, "G3")
    c.ell(ax, ay, 1.8, 0.8, "WHITE")
    c.glow(ax, ay, 8, 5, "G2", 0.45, 1.7)
    # 五道雷光
    starts = [(5, 0), (19, 0), (32, 0), (45, 0), (59, 0)]
    ends = [(16, 35.5), (24, 36.5), (32, 37.0), (40, 36.5), (48, 35.5)]
    for i, ((sx, sy), (ex, ey)) in enumerate(zip(starts, ends)):
        pts = jagged_path(sx, sy, ex, ey, seed=406 + i * 37, steps=6, jag=3.4 if i != 2 else 4.0)
        # 让中间那道更粗
        ww = (1, 2, 4) if i == 2 else (1, 2, 3)
        bolt(c, pts, core="WHITE", mid="L2", outer="L1", glow="L0",
             strength=0.6, radius=7.0, widths=ww)
        # 分叉
        if i in (0, 4):
            bp = pts[3]
            branch = jagged_path(bp[0], bp[1], bp[0] + (5 if i == 0 else -5), bp[1] + 8,
                                 seed=406 + i * 5 + 1, steps=3, jag=2.0)
            bolt(c, branch, core="L3", mid="L2", outer="L1", glow="L0",
                 strength=0.35, radius=4.0, widths=(1, 1, 2))
        # 落点星爆
        c.glow(ex, ey, 6.0, 4.5, "G2", 0.6, 1.6)
        spark_burst(c, ex, ey, 4.6, "L2", "WHITE", 6, seed=60 + i)
        c.ell(ex, ey, 1.7, 1.2, "WHITE")
    # 云中电光
    for pts in ([(8, 7), (14, 6), (16, 9)], [(48, 8), (53, 6), (56, 8)],
                [(26, 6), (29, 5), (32, 7)]):
        c.line(pts, "L2", 1)
        c.px(pts[1][0], pts[1][1], "WHITE")
    # 金屑
    for x, y, ss in ((11, 23, 1), (53, 25, 1), (10, 34, 1), (55, 34, 1),
                     (22, 17, 1), (42, 16, 1), (32, 25, 1), (27, 30, 1),
                     (38, 29, 1), (4, 16, 1), (60, 14, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")
    for x, y in ((19, 10), (45, 13), (30, 19), (36, 20), (7, 30), (58, 31)):
        c.px(x, y, "G4")


def card_q07(c: Canvas):
    """定身咒：发光的符咒缠住挣扎的人影。"""
    base(c, seed=407, top="K3", mid="U1", bot="K0")
    stars(c, 18, 407, ymax=22)
    c.glow(32, 24, 28, 24, "U2", 0.52, 1.5)
    c.glow(32, 24, 17, 19, "L1", 0.28, 1.7)
    # 地面法阵
    c.ring(32, 44.5, 17, 3.2, "G2", 1)
    c.arc(32, 44.5, 20, 3.8, 200, 340, "G3", 1)
    c.arc(32, 44.5, 20, 3.8, 20, 160, "L1", 1)
    for i in range(6):
        a = math.radians(i * 60)
        c.px(32 + math.cos(a) * 17, 44.5 + math.sin(a) * 3.2, "G4")
    # 被定住的人影
    c.line([(30, 32), (27, 39), (25, 45)], "K0", 5)
    c.line([(34, 32), (38, 39), (40, 45)], "K0", 5)
    c.line([(30, 32), (27, 39), (25, 45)], "T0", 3)
    c.line([(34, 32), (38, 39), (40, 45)], "T0", 3)
    c.line([(25, 45), (21, 46)], "K0", 3)
    c.line([(40, 45), (44, 46)], "K0", 3)
    c.poly([(28, 32), (27, 40), (22, 44), (26, 43), (30, 37)], "T0")
    c.poly([(36, 32), (38, 39), (44, 43), (39, 43), (34, 37)], "T0")
    c.poly([(27, 22), (37, 22), (39, 28), (37, 34), (34, 36), (30, 36), (27, 33), (25, 28)], "K0")
    c.poly([(28, 23), (36, 23), (37.5, 28), (35.5, 33), (33, 34.5), (31, 34.5), (28.5, 32), (26.8, 28)], "T0")
    c.line([(27, 24), (20, 25), (15, 20), (13, 15)], "K0", 5)
    c.line([(37, 24), (44, 22), (48, 17)], "K0", 5)
    c.line([(27, 24), (20, 25), (15, 20), (13, 15)], "T0", 3)
    c.line([(37, 24), (44, 22), (48, 17)], "T0", 3)
    c.ell(12.5, 14, 2.0, 2.0, "K0")
    c.ell(48.5, 16, 2.0, 2.0, "K0")
    c.ell(32, 17, 4.1, 4.3, "K0")
    c.ell(32, 17, 3.3, 3.5, "T0")
    c.ell(32, 12, 1.8, 1.5, "K0")
    c.line([(30, 12), (27, 10)], "K0", 1)
    # 人物轮廓亮边
    c.arc(32, 17, 4.1, 4.3, 190, 330, "L2", 1)
    c.line([(28, 23), (26.8, 28), (28, 32)], "L1", 1)
    c.line([(36, 23), (37.5, 28), (36, 33)], "T1", 1)
    c.line([(30, 33), (27, 39), (25, 45)], "L1", 1)
    c.line([(34, 33), (38, 39), (40, 45)], "T1", 1)
    c.line([(26, 24), (20, 25), (15, 20)], "L1", 1)
    c.line([(38, 24), (44, 22), (48, 17)], "T1", 1)
    # 从符咒射向四肢的金色束线
    for (tx, ty) in ((12.5, 14), (48.5, 16), (25, 45), (40, 45), (22, 25), (42, 23)):
        for k in range(1, 9):
            tt = k / 10.0
            c.px(32 + (tx - 32) * tt, 28 + (ty - 28) * tt, "G4" if k % 2 else "G3")
    # 四肢上的金环
    for (cx, cy, rxx, ryy) in ((12.5, 14, 3.2, 2.8), (48.5, 16, 3.2, 2.8),
                                (25, 45, 3.2, 2.5), (40, 45, 3.2, 2.5)):
        c.ring(cx, cy, rxx + 1.0, ryy + 1.0, "K0", 3)
        c.ring(cx, cy, rxx, ryy, "G3", 2)
        c.arc(cx, cy, rxx, ryy, 200, 340, "G4", 1)
        c.px(cx - rxx, cy, "WHITE")
    # 心口主符（发光）
    c.glow(32, 29, 14, 12, "G1", 0.55, 1.6)
    stamp_talisman(c, 32, 29.5, 11, 19, angle=0, seed=7, bright=True,
                   glow_col="G2", glow_strength=0.45)
    sparkle(c, 32, 20, 2, core="WHITE", arm="G4")
    # 主符周围的光针
    for i in range(8):
        a = math.radians(i * 45 + 22.5)
        c.line([(32 + math.cos(a) * 8, 29.5 + math.sin(a) * 10.5),
                (32 + math.cos(a) * 12, 29.5 + math.sin(a) * 14.5)], "G3", 1)
        c.px(32 + math.cos(a) * 12, 29.5 + math.sin(a) * 14.5, "WHITE")
    # 两张小符纸（上方）
    for (cx, cy, w, h, ang, sd) in ((10.5, 8.0, 8, 15, -22, 11), (53.5, 8.0, 8, 15, 22, 12)):
        stamp_talisman(c, cx, cy, w, h, angle=ang, seed=sd, bright=True,
                       glow_col="G2", glow_strength=0.35)
    # 金屑
    for x, y, ss in ((20, 11, 1), (44, 10, 1), (29, 5, 1), (51, 37, 1),
                     (14, 37, 1), (18, 43, 1), (45, 43, 1), (6, 22, 1), (58, 25, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")


def card_q08(c: Canvas):
    """天罡护体：北斗七星与金色星光护甲。"""
    base(c, seed=408, top="K3", mid="K2", bot="U0")
    stars(c, 26, 408, ymax=44, bright=0.16)
    c.glow(32, 29, 30, 23, "U2", 0.4, 1.5)
    c.glow(32, 32, 21, 17, "G1", 0.36, 1.7)
    # ---- 北斗七星 ----（斗柄三星 + 斗魁四星）
    dip = [(5, 16), (12, 11), (20, 9), (28, 6), (37, 4), (47, 10), (43, 19)]
    links = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)]
    for a, b in links:
        c.line([dip[a], dip[b]], "G2", 1)
    for i, (sx, sy) in enumerate(dip):
        c.glow(sx, sy, 4.2, 4.2, "G2", 0.42, 1.6)
        sparkle(c, sx, sy, 2, core="WHITE", arm="G4")
    # 星光垂落（三条，很轻）
    for (x0, y0, x1, y1) in ((28, 6, 28, 27), (37, 4, 36, 27), (47, 10, 45, 31)):
        for tt in (0.36, 0.5, 0.64, 0.78):
            c.px(x0 + (x1 - x0) * tt, y0 + (y1 - y0) * tt, "G3")
    # ---- 半身护甲 ----
    c.ell(32, 26.5, 4.1, 4.4, "K0")
    c.ell(32, 26.7, 3.3, 3.6, "T0")
    c.ell(31.4, 25.8, 1.6, 1.8, "T1")
    c.ell(32, 21.9, 1.8, 1.6, "K0")
    c.line([(29.5, 21.2), (26.0, 18.6)], "K0", 2)
    body = [(27, 29), (37, 29), (43, 32), (49, 35), (53, 41), (54, 47),
            (10, 47), (11, 41), (15, 35), (21, 32)]
    c.poly(body, "K0")
    bm = poly_mask(body) | ell_mask(32, 26.5, 4.1, 4.4)
    c.dither(bm & (BAY < 0.32), "T0")
    c.dither(bm & (BAY < 0.14), "T1")
    # 外缘亮边
    c.line([(21, 32), (15, 35), (11, 41), (10, 47)], "T2", 1)
    c.line([(43, 32), (49, 35), (53, 41), (54, 47)], "T2", 1)
    c.line([(27, 29), (21, 32)], "G2", 1)
    c.line([(37, 29), (43, 32)], "G2", 1)
    c.arc(32, 26.5, 4.1, 4.4, 190, 330, "G3", 1)
    c.line([(28.5, 24.2), (35.5, 24.2)], "G3", 1)
    c.px(32, 23.5, "G4")
    # 肩甲
    for cxx in (18.5, 45.5):
        c.arc(cxx, 37.0, 7.8, 5.8, 180, 360, "K0", 4)
        c.arc(cxx, 37.0, 7.4, 5.4, 180, 360, "G3", 2)
        c.arc(cxx, 37.0, 7.4, 5.4, 200, 300, "G4", 1)
        c.line([(cxx - 5.5, 37.8), (cxx + 5.5, 37.8)], "G2", 1)
        c.line([(cxx - 5.0, 39.0), (cxx + 5.0, 39.0)], "G1", 1)
        sparkle(c, cxx, 36, 1, core="WHITE", arm="G4")
    # 胸甲 V 纹
    c.line([(24, 32), (32, 42)], "K0", 4)
    c.line([(40, 32), (32, 42)], "K0", 4)
    c.line([(24, 32), (32, 42)], "G3", 2)
    c.line([(40, 32), (32, 42)], "G3", 2)
    c.line([(25.5, 32.5), (32, 40)], "G4", 1)
    c.line([(38.5, 32.5), (32, 40)], "G4", 1)
    c.line([(32, 29), (32, 45)], "G2", 1)
    c.line([(28, 45), (36, 45)], "G3", 1)
    # 胸甲中央星
    sparkle(c, 32, 37, 3, core="WHITE", arm="G4")
    c.ell(32, 37, 1.6, 1.6, "G3")
    c.px(32, 37, "WHITE")
    # 护领
    c.arc(32, 29.5, 6.0, 2.6, 200, 340, "G3", 2)
    c.arc(32, 29.5, 6.0, 2.6, 200, 340, "G4", 1)
    # 护体星辉：左右两道短弧
    for sx in (-1, 1):
        c.arc(32 + sx * 15, 34, 10, 15, 250 if sx < 0 else 290,
              250 if sx < 0 else 290, "G2", 1)
    # 星光
    for x, y, ss in ((12, 22, 1), (52, 21, 1), (6, 28, 1), (58, 29, 1),
                     (23, 43, 1), (42, 43, 1), (17, 8, 1), (54, 7, 1),
                     (27, 37, 1), (38, 35, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")
    # 天罡 36 小星
    rng = random.Random(408 ^ 36)
    for _ in range(36):
        x = rng.randrange(1, 62)
        y = rng.randrange(1, 46)
        if (x - 32) ** 2 / 400 + (y - 30) ** 2 / 300 < 1:
            continue
        c.px(x, y, rng.choice(["G3", "G2", "L1", "M1"]))


def card_q09(c: Canvas):
    """雷法·天罚：天穹裂开，降下金色巨雷。"""
    base(c, seed=409, top="U1", mid="K2", bot="K0")
    stars(c, 16, 409, ymax=20)
    # 穹顶雷云
    for cx, cy, rx, ry in ((9, 6, 17, 8), (31, 2, 20, 5), (54, 6, 17, 8),
                            (2, 20, 9, 7), (62, 20, 9, 7)):
        c.glow(cx, cy, rx, ry, "U2", 0.62, 1.3)
        c.glow(cx, cy + 1, rx * 0.65, ry * 0.6, "U1", 0.45, 1.4)
    # 远山（雨雾中的黑峰）
    hills(c, 39, 6, "T0", seed=409, hi="T1")
    hills(c, 44, 4, "K0", seed=410, hi="U1")
    # 天穹裂口
    crack_top = [(10, 5), (16, 4), (20, 6), (25, 3), (30, 5), (33, 2), (36, 5),
                 (41, 3), (46, 6), (54, 4)]
    crack_bot = [(51, 8), (45, 7), (40, 9), (34, 8), (30, 11), (25, 9),
                 (21, 11), (16, 8), (12, 9)]
    crack = crack_top + crack_bot
    c.glow(32, 7, 17, 5.5, "G1", 0.42, 1.5)
    c.poly(crack, "K0")
    c.poly(crack, "G5")
    cm = poly_mask(crack)
    c.dither(cm & (YY > 6.5) & (BAY < 0.55), "G4")
    c.dither(cm & (YY > 8.5) & (BAY < 0.5), "G3")
    c.line(crack_top, "WHITE", 1)
    c.line(crack_bot, "G4", 1)
    # 天光放射
    for i in range(16):
        ang = math.radians(i * 22.5 + 11)
        r0 = 12
        r1 = 18 + (i % 3) * 2.5
        c.line([(32 + math.cos(ang) * r0, 8 + math.sin(ang) * r0 * 0.8),
                (32 + math.cos(ang) * r1, 8 + math.sin(ang) * r1 * 0.8)],
               "G2" if i % 2 else "G3", 1)
    # 巨雷主干（细而锐的金白雷，不走粗块）
    main = [(32, 9), (30, 12), (33, 15), (31, 19), (34, 22), (31, 25),
            (34, 28), (31, 31), (33, 34), (31, 37), (32, 41)]
    c.glow_poly(main, 7.0, "G2", 0.3, 1.7)
    bolt(c, main, core="WHITE", mid="G5", outer="G4", glow="G3",
         strength=0.22, radius=4.6, widths=(1, 2, 3))
    # 分支（三条）
    for pts in ([(33, 15), (39, 18), (38, 23), (43, 25), (42, 30)],
                [(31, 25), (25, 27), (26, 31), (21, 34)],
                [(34, 28), (39, 30), (38, 35)]):
        bolt(c, pts, core="WHITE", mid="G5", outer="G4", glow="G3",
             strength=0.2, radius=3.6, widths=(1, 1, 2))
    # 落雷爆炸
    c.glow(32, 42, 20, 7, "G1", 0.38, 1.4)
    c.glow(32, 41, 11, 5, "G2", 0.32, 1.5)
    spark_burst(c, 32, 42, 8, "G4", "WHITE", 10, seed=91)
    sparkle(c, 32, 42, 2, core="WHITE", arm="G4")
    for i in range(2):
        c.arc(32, 43, 13 + i * 5, 3.0 + i * 1.2, 20, 160, "G3" if i == 0 else "G2", 1)
    # 碎石 / 火星
    rng = random.Random(409)
    for _ in range(20):
        ang = math.radians(rng.uniform(-165, -15))
        rad = rng.uniform(5, 20)
        c.px(32 + math.cos(ang) * rad, 41 + math.sin(ang) * rad * 0.7,
             rng.choice(["G4", "G3", "R4", "WHITE"]))
    for x, y, ss in ((7, 28, 1), (57, 27, 1), (20, 14, 1), (44, 12, 1),
                     (12, 20, 1), (54, 18, 1), (24, 42, 1), (41, 43, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")
    for x, y in ((17, 31), (47, 24), (27, 19), (39, 15), (14, 36), (51, 37)):
        c.px(x, y, "R4")


def card_q10(c: Canvas):
    """万法归宗：万象法轮与无数符箓周流。"""
    base(c, seed=410, top="U1", mid="K2", bot="K0")
    stars(c, 28, 410, ymax=44, bright=0.25)
    c.glow(32, 24, 33, 28, "U2", 0.62, 1.5)
    c.glow(32, 24, 24, 22, "G1", 0.52, 1.6)
    c.glow(32, 24, 13, 13, "L1", 0.32, 1.8)
    # 外放光芒
    for i in range(24):
        ang = math.radians(i * 15 + 7.5)
        r0, r1 = 17.0, 25 + (i % 3) * 2.5
        c.line([(32 + math.cos(ang) * r0, 24 + math.sin(ang) * r0),
                (32 + math.cos(ang) * r1, 24 + math.sin(ang) * r1)],
               "G2" if i % 2 else "U3", 1)
    # 周流轨道（椭圆双弧）
    c.arc(32, 24, 28.0, 21.0, 200, 340, "G2", 1)
    c.arc(32, 24, 28.0, 21.0, 20, 160, "U3", 1)
    c.arc(32, 24, 24.0, 18.0, 210, 330, "U2", 1)
    c.arc(32, 24, 24.0, 18.0, 30, 150, "G2", 1)
    # 周天符箓（12 张，沿椭圆轨道，切向旋转）
    for i in range(12):
        ang = i * 30 + 15
        a = math.radians(ang)
        tx = 32 + math.cos(a) * 27.6
        ty = 24 + math.sin(a) * 20.7
        w, hh = (5, 10) if i % 2 == 0 else (4, 8)
        stamp_talisman(c, tx, ty, w, hh, angle=ang + 90, seed=20 + i,
                       bright=True, glow_col="G2", glow_strength=0.3)
        c.px(tx, ty + (3 if i % 2 == 0 else 2), "G5")
    # 法轮
    # 外环
    c.ring(32, 24, 17.5, 17.5, "K0", 4)
    c.ring(32, 24, 17.5, 17.5, "G3", 2)
    c.ring(32, 24, 16.2, 16.2, "G2", 1)
    c.arc(32, 24, 17.5, 17.5, 200, 340, "G4", 1)
    c.arc(32, 24, 17.5, 17.5, 20, 160, "L2", 1)
    # 内环
    c.ring(32, 24, 10.8, 10.8, "K0", 3)
    c.ring(32, 24, 10.8, 10.8, "G3", 1)
    c.ring(32, 24, 9.6, 9.6, "L1", 1)
    # 八辐
    for i in range(8):
        ang = math.radians(i * 45 + 22.5)
        ux, uy = math.cos(ang), math.sin(ang)
        c.line([(32 + ux * 4.0, 24 + uy * 4.0), (32 + ux * 16.2, 24 + uy * 16.2)], "K0", 3)
        c.line([(32 + ux * 4.0, 24 + uy * 4.0), (32 + ux * 16.2, 24 + uy * 16.2)], "G3", 1)
        c.line([(32 + ux * 7.0, 24 + uy * 7.0), (32 + ux * 13.5, 24 + uy * 13.5)], "G4", 1)
        # 轮辐外端的小金钉
        c.ell(32 + ux * 17.5, 24 + uy * 17.5, 1.3, 1.3, "G4")
        c.px(32 + ux * 17.5, 24 + uy * 17.5, "WHITE")
    # 轮辐之间的 8 个小点
    for i in range(8):
        ang = math.radians(i * 45)
        c.px(32 + math.cos(ang) * 14.0, 24 + math.sin(ang) * 14.0, "L3")
        c.px(32 + math.cos(ang) * 12.5, 24 + math.sin(ang) * 12.5, "G4")
    # 轮心
    c.glow(32, 24, 8.0, 8.0, "G2", 0.6, 1.7)
    c.ell(32, 24, 4.6, 4.6, "K0")
    c.ell(32, 24, 3.8, 3.8, "G3")
    c.ell(32, 24, 2.6, 2.6, "G4")
    c.ell(32, 24, 1.4, 1.4, "WHITE")
    sparkle(c, 32, 24, 3, core="WHITE", arm="G5")
    # 光尘
    for x, y, ss in ((3, 10, 1), (60, 11, 1), (2, 38, 1), (61, 37, 1),
                     (17, 4, 1), (47, 5, 1), (19, 44, 1), (45, 44, 1),
                     (32, 1, 1), (31, 46, 1)):
        sparkle(c, x, y, ss, core="WHITE", arm="G4")
    for x, y in ((9, 25), (55, 24), (22, 20), (42, 20), (25, 31), (40, 32),
                 (20, 36), (44, 35), (32, 8), (32, 40)):
        c.px(x, y, "L2" if (x + y) % 2 else "G4")
    # 轮缘外三道流光
    for i in range(3):
        ang = math.radians(i * 120 + 25)
        pts = spiral_pts(32, 24, 21, 19.5, i * 120 + 25, i * 120 + 105, 18, 1.0, 1.0)
        c.line(pts, "L2" if i == 0 else "G4", 1)


# ===========================================================================
# 输出 / 联系表 / 校验
# ===========================================================================
def render_card(cid, draw_fn):
    c = Canvas("K1")
    c.rng = random.Random(sum(ord(ch) for ch in cid) * 97)
    draw_fn(c)
    arr = np.asarray(c.im)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    im = im.resize((OUT_W, OUT_H), Image.Resampling.NEAREST)
    return im


def build_contact_sheet(images):
    """6x6 联系表，深色底 + 每格 ID 标注（仅供核对）。"""
    cols, rows = 6, 6
    cell_w, cell_h = 152, 128
    gap = 10
    margin = 30
    header = 74
    footer = 32
    sw = margin * 2 + cols * cell_w + (cols - 1) * gap
    sh = header + rows * cell_h + (rows - 1) * gap + footer + margin
    sheet = Image.new("RGB", (sw, sh), (7, 10, 15))
    d = ImageDraw.Draw(sheet)

    try:
        f_title = ImageFont.truetype(str(FONT_BRUSH), 44)
    except Exception:
        f_title = ImageFont.load_default()
    try:
        f_id = ImageFont.truetype(str(FONT_PIXEL), 16)
        f_name = ImageFont.truetype(str(FONT_PIXEL), 12)
        f_small = ImageFont.truetype(str(FONT_PIXEL), 10)
    except Exception:
        f_id = f_name = f_small = ImageFont.load_default()

    # header
    accent = (201, 164, 87)
    d.text((margin, 12), "一个武侠梦", font=f_title, fill=(236, 208, 138))
    tw = d.textlength("一个武侠梦", font=f_title)
    d.text((margin + tw + 16, 30), "卡牌插画联系表 · 36 张 · 128×96", font=f_name, fill=(184, 194, 182))
    d.line([(margin, 64), (sw - margin, 64)], fill=(58, 76, 84), width=1)
    # 类别图例
    legend = [("剑招", "R4"), ("内功", "L2"), ("身法", "J4"), ("丹术", "J3"), ("符法", "U4")]
    lx = sw - margin
    for name, col in reversed(legend):
        cw = d.textlength(name, font=f_name) + 14
        lx -= cw
        d.rectangle([lx, 46, lx + 6, 52], fill=PAL[col])
        d.text((lx + 10, 41), name, font=f_name, fill=(184, 194, 182))

    ids = list(images.keys())
    for k, cid in enumerate(ids):
        r, col = divmod(k, cols)
        x = margin + col * (cell_w + gap)
        y = header + r * (cell_h + gap)
        name, typ, rarity = CARD_DATA[cid]
        # cell panel
        d.rectangle([x, y, x + cell_w - 1, y + cell_h - 1], fill=(11, 16, 23), outline=(35, 50, 59))
        d.rectangle([x, y, x + 3, y + cell_h - 1], fill=PAL[TYPE_COLORS[typ]])
        # image (128 x 96)
        im = images[cid]
        sheet.paste(im, (x + 12, y + 6))
        d.rectangle([x + 11, y + 5, x + 140, y + 102], outline=(46, 66, 76))
        # labels
        d.text((x + 12, y + 106), cid, font=f_id, fill=PAL["G4"])
        d.text((x + 45, y + 109), name, font=f_name, fill=(217, 210, 189))
        rw = d.textlength(rarity, font=f_small)
        d.text((x + cell_w - 8 - rw, y + 110), rarity, font=f_small, fill=(127, 141, 132))
        tw2 = d.textlength(typ, font=f_small)
        d.text((x + cell_w - 8 - rw - tw2 - 6, y + 110), typ, font=f_small, fill=PAL[TYPE_COLORS[typ]])

    d.text((margin, sh - footer + 2), "原创程序像素画 · 64×48 逻辑像素 → 最近邻 2× · 调色板见 docs/ART_CARDS.md",
           font=f_small, fill=(110, 128, 126))
    return sheet


def validate_outputs(images):
    problems = []
    if len(images) != 36:
        problems.append(f"card count {len(images)} != 36")
    for cid, im in images.items():
        if im.size != (OUT_W, OUT_H):
            problems.append(f"{cid}: size {im.size}")
        arr = np.asarray(im)
        # 检查 2x 像素块：每个 2x2 块应该同色
        block_ok = (arr[0::2, 0::2] == arr[0::2, 1::2]).all() and (arr[0::2, 0::2] == arr[1::2, 0::2]).all() and (arr[0::2, 0::2] == arr[1::2, 1::2]).all()
        if not block_ok:
            problems.append(f"{cid}: not 2x nearest blocks")
        # 颜色必须来自调色板
        uniq = {tuple(int(v) for v in row) for row in arr.reshape(-1, 3)}
        off = uniq - set(PAL.values())
        if off:
            problems.append(f"{cid}: {len(off)} off-palette colors")
    return problems


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = None
    for i, a in enumerate(argv):
        if a == "--only" and i + 1 < len(argv):
            only = set(x.strip() for x in argv[i + 1].split(",") if x.strip())
    CARD_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    images = OrderedDict()
    missing_draw = []
    for cid in CARD_DATA:
        if only and cid not in only:
            continue
        fn = globals().get("card_" + cid)
        if fn is None:
            missing_draw.append(cid)
            continue
        im = render_card(cid, fn)
        im.save(CARD_DIR / f"{cid}.png", optimize=True)
        images[cid] = im
    if missing_draw:
        print("MISSING DRAW FUNCTIONS:", ", ".join(missing_draw))

    if not only:
        for cid in CARD_DATA:
            if cid not in images and (CARD_DIR / f"{cid}.png").exists():
                images[cid] = Image.open(CARD_DIR / f"{cid}.png").convert("RGB")
        sheet = build_contact_sheet(images)
        sheet.save(PREVIEW_PATH, optimize=True)
        problems = validate_outputs(images)
        print(f"cards: {len(images)}; preview: {PREVIEW_PATH}")
        if problems:
            print("VALIDATION PROBLEMS:")
            for p in problems:
                print("  -", p)
        else:
            print("validation: OK (36 cards, 128x96, 2x blocks, palette-clean)")
    else:
        print("only:", ", ".join(images.keys()))


if __name__ == "__main__":
    main()
