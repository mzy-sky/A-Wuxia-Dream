#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《一个武侠梦》原创像素背景与标题纹章 —— 程序化绘制脚本。

用法（在工程根目录 一个武侠梦/ 下）：
    python tools/art_backgrounds.py                 # 重绘全部背景 + 纹章 + 联系表
    python tools/art_backgrounds.py --only title    # 只重绘某几张，逗号分隔
    python tools/art_backgrounds.py --skip-brand    # 只重绘背景
    python tools/art_backgrounds.py --skip-preview

画法：
  * 逻辑画布 640x360，所有图形为硬边像素（无抗锯齿），最后最近邻放大 2x 到 1280x720。
  * 每张场景用有限的固定色板（一般 16–26 色）；渐变、光晕、云气、月面均用
    Bayer 有序抖动做渐变，因此放大后仍保持 2x2 像素块。
  * 纹章由 art_src/emblem/emblem.svg 手写矢量路径，经 Inkscape 命令行导出 1024px
    PNG，再由本脚本用 Pillow 阈值透明化 + 限色 + 最近邻像素化到 512x512。

所有画面均为原创程序化绘制，无外部图片素材、无文字。
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ----------------------------------------------------------------------------
# 基本常量
# ----------------------------------------------------------------------------
W, H = 640, 360               # 逻辑像素（作画尺寸）
S = 2                          # 最近邻放大倍率
OUT_W, OUT_H = W * S, H * S    # 1280x720

ROOT = Path(__file__).resolve().parent.parent
BG_DIR = ROOT / "assets" / "art" / "backgrounds"
BRAND_DIR = ROOT / "assets" / "art" / "ui" / "brand"
SRC_DIR = ROOT / "art_src" / "emblem"
DOCS_DIR = ROOT / "docs"
PY_TEMP = Path(tempfile.gettempdir()) / "wuxia_bg_iter"
INKSCAPE = Path(r"D:\Inkscape\bin\inkscape.exe")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ----------------------------------------------------------------------------
# 色板 & 基础工具
# ----------------------------------------------------------------------------
def RGB(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def A(h):
    return np.array(RGB(h), dtype=np.uint8)


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(round(v))))


# 共用色（色板来自 docs/BRIEF.md，少量同系深浅补色）
K0, K1, K2 = "#080b11", "#0d1219", "#141d26"
T0, T1, T2 = "#1b3036", "#29474a", "#436967"
O0, O1, O2 = "#b8c2b6", "#d9d2bd", "#efe6ce"
R0, R1, R2, R3 = "#5c1f26", "#8f2a27", "#bf3a30", "#e3543f"
G0, G1, G2 = "#9a7a3f", "#c9a457", "#ecd08a"
J0, J1, J2 = "#2b6657", "#4b9a7e", "#87c7a6"
P0, P1, P2 = "#44315f", "#6f4c91", "#a681c2"
F0, F1 = "#e1733d", "#f2a451"


# ----------------------------------------------------------------------------
# Bayer 有序抖动阈值
# ----------------------------------------------------------------------------
def _bayer_rec(n: int) -> np.ndarray:
    if n == 1:
        return np.zeros((1, 1), dtype=np.float64)
    half = _bayer_rec(n // 2)
    out = np.zeros((n, n), dtype=np.float64)
    k = n // 2
    out[:k, :k] = 4 * half + 0
    out[:k, k:] = 4 * half + 2
    out[k:, :k] = 4 * half + 3
    out[k:, k:] = 4 * half + 1
    return out


def _bayer_tiled(n: int) -> np.ndarray:
    base = (_bayer_rec(n) + 0.5) / (n * n)
    return np.tile(base, (H // n + 1, W // n + 1))[:H, :W].astype(np.float32)


BT4 = _bayer_tiled(4)
BT8 = _bayer_tiled(8)


def smoothstep(a: float, b: float, x):
    t = np.clip((np.asarray(x, dtype=np.float32) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------
# 基础绘制封装（全部硬边，无抗锯齿）
# ----------------------------------------------------------------------------
def polygon(arr, pts, color):
    im = Image.fromarray(arr)
    ImageDraw.Draw(im).polygon([(int(round(x)), int(round(y))) for x, y in pts], fill=RGB(color))
    arr[:] = np.asarray(im)


def ellipse(arr, cx, cy, rx, ry, color):
    im = Image.fromarray(arr)
    ImageDraw.Draw(im).ellipse([int(cx - rx), int(cy - ry), int(cx + rx), int(cy + ry)], fill=RGB(color))
    arr[:] = np.asarray(im)


def line(arr, pts, color, width=1):
    im = Image.fromarray(arr)
    ImageDraw.Draw(im).line([(int(round(x)), int(round(y))) for x, y in pts], fill=RGB(color), width=int(width))
    arr[:] = np.asarray(im)


def dline(arr, pts, color, density=1.0, width=1):
    """带 Bayer 密度的线（density<1 时呈断续像素），用于屋顶受光边。"""
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).line([(int(round(x)), int(round(y))) for x, y in pts], fill=255, width=int(width))
    mm = np.asarray(m) > 127
    if density < 1.0:
        mm &= BT4 < density
    arr[mm] = A(color)


def rect(arr, x0, y0, x1, y1, color):
    x0, y0, x1, y1 = map(int, (round(x0), round(y0), round(x1), round(y1)))
    arr[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = A(color)


def set_px(arr, x, y, color):
    if 0 <= x < W and 0 <= y < H:
        arr[int(y), int(x)] = A(color)


def point(arr, x, y, color):
    set_px(arr, round(x), round(y), color)


def mask_shift(m, dy=0, dx=0):
    """把布尔 mask 平移 (dy, dx)，空出的部分为 False。"""
    out = np.zeros_like(m, dtype=bool)
    ys = slice(max(0, dy), H + min(0, dy))
    xs = slice(max(0, dx), W + min(0, dx))
    sy = slice(max(0, -dy), H + min(0, -dy))
    sx = slice(max(0, -dx), W + min(0, -dx))
    out[ys, xs] = m[sy, sx]
    return out


def make_mask(draw_fn):
    """用 PIL 在 L 画布上画 mask，返回 bool 数组。"""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    draw_fn(d)
    return np.asarray(m) > 127


def apply_mask(arr, mask, color):
    arr[mask] = A(color)


def rim_mask(mask, side, thickness=1):
    """mask 朝某方向的外缘像素：side in {top,bottom,left,right}。"""
    out = mask.copy()
    for i in range(1, thickness + 1):
        if side == "top":
            out &= ~mask_shift(mask, i, 0)
        elif side == "bottom":
            out &= ~mask_shift(mask, -i, 0)
        elif side == "left":
            out &= ~mask_shift(mask, 0, i)
        elif side == "right":
            out &= ~mask_shift(mask, 0, -i)
    return out


# ----------------------------------------------------------------------------
# 噪声 / 渐变 / 光晕 / 云气
# ----------------------------------------------------------------------------
def value_noise(w: int, h: int, cx: int, cy: int, seed: int) -> np.ndarray:
    """低频值噪声（只用作阈值权重，不直接进色板）。"""
    rng = np.random.default_rng(seed)
    g = rng.random((max(1, cy) + 2, max(1, cx) + 2)).astype(np.float32)
    im = Image.fromarray((g * 255).astype(np.uint8))
    im = im.resize((max(1, w), max(1, h)), Image.Resampling.BICUBIC)
    n = np.asarray(im, dtype=np.float32) / 255.0
    lo, hi = float(n.min()), float(n.max())
    if hi - lo < 1e-6:
        return np.full((h, w), 0.5, dtype=np.float32)
    return (n - lo) / (hi - lo)


def ramp_rows(arr, stops, x0=0, x1=W, y0=0, y1=H, bayer=None, gamma=1.0):
    """竖向抖色渐变。stops: [(y, '#hex'), ...]，按 y 升序。"""
    if bayer is None:
        bayer = BT4
    stops = sorted(stops, key=lambda s: s[0])
    for i in range(len(stops) - 1):
        ya, ca = stops[i]
        yb, cb = stops[i + 1]
        if yb <= ya:
            continue
        lo = max(y0, ya)
        hi = min(y1, yb)
        if lo >= hi:
            continue
        rows = np.arange(lo, hi)
        t = ((rows - ya) / float(yb - ya)) ** gamma
        w = t[:, None].astype(np.float32)
        sub = arr[lo:hi, x0:x1]
        mask = w > bayer[lo:hi, x0:x1]
        sub[~mask] = A(ca)
        sub[mask] = A(cb)
    first_y, first_c = stops[0]
    if y0 < first_y:
        arr[y0:min(y1, first_y), x0:x1] = A(first_c)
    last_y, last_c = stops[-1]
    if y1 > last_y:
        arr[max(y0, last_y):y1, x0:x1] = A(last_c)


def halo(arr, cx, cy, radius, color, strength=0.65, power=1.8, bayer=None, x0=0, x1=W, y0=0, y1=H):
    """以 Bayer 抖动向外扩散的圆形光晕。"""
    if bayer is None:
        bayer = BT4
    x0 = max(0, int(min(x0, cx - radius)))
    x1 = min(W, int(max(x1, cx + radius)) + 1)
    y0 = max(0, int(min(y0, cy - radius)))
    y1 = min(H, int(max(y1, cy + radius)) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2).astype(np.float32)
    w = np.clip(1.0 - d / float(radius), 0.0, 1.0) ** power * strength
    sub = arr[y0:y1, x0:x1]
    m = w > bayer[y0:y1, x0:x1]
    sub[m] = A(color)


def dither_veil(arr, weight, color, bayer=None):
    """用抖动按权重覆盖颜色（weight 为 HxW 的 0..1 数组）。"""
    if bayer is None:
        bayer = BT8
    m = weight > bayer
    arr[m] = A(color)


def fog_band(arr, y0, y1, color, density=0.45, seed=0, x0=0, x1=W,
             bayer=None, profile="sine", cells=None, floor=0.0, gamma=1.0,
             weight_only=False):
    """低对比的雾带 / 云气：垂直包络 x 噪声 x 有序抖色。返回权重图。"""
    if bayer is None:
        bayer = BT8
    y0, y1 = int(max(0, y0)), int(min(H, y1))
    x0, x1 = int(max(0, x0)), int(min(W, x1))
    hh, ww = y1 - y0, x1 - x0
    if hh <= 0 or ww <= 0:
        return None
    if cells is None:
        cells = (max(3, ww // 70), max(2, hh // 16))
    n = value_noise(ww, hh, cells[0], cells[1], seed)
    yy = np.linspace(0.0, 1.0, hh, dtype=np.float32)[:, None]
    if profile == "sine":
        shape = np.clip(np.sin(np.pi * yy), 0, 1) ** 1.1
    elif profile == "top":
        shape = (1 - yy) ** 1.15
    elif profile == "bottom":
        shape = yy ** 1.15
    else:
        shape = np.ones((hh, 1), dtype=np.float32)
    wgt = np.clip((floor + (1 - floor) * n) * shape, 0, 1) ** gamma * density
    if not weight_only:
        sub = arr[y0:y1, x0:x1]
        sub[wgt > bayer[y0:y1, x0:x1]] = A(color)
    return wgt


def fog_clouds(arr, y0, y1, colors, densities, seed=0, x0=0, x1=W, cells=(6, 2), profile="sine"):
    """同一包络上叠 2–3 层颜色（由暗到亮），形成有层次的云气。"""
    for i, (c, d) in enumerate(zip(colors, densities)):
        fog_band(arr, y0, y1, c, density=d, seed=seed + i * 7, x0=x0, x1=x1,
                 cells=cells, profile=profile)


# ----------------------------------------------------------------------------
# 星空 / 月 / 山脊
# ----------------------------------------------------------------------------
def stars(arr, n, seed, xr=(0, W), yr=(0, H), colors=None, avoid=None, plus_frac=0.10):
    if colors is None:
        colors = [T2, O0, O1]
    rng = np.random.default_rng(seed)
    avoid = avoid or []
    placed = 0
    tries = 0
    while placed < n and tries < n * 25:
        tries += 1
        x = int(rng.integers(xr[0], xr[1]))
        y = int(rng.integers(yr[0], yr[1]))
        if any((x - ax) ** 2 + (y - ay) ** 2 <= r * r for ax, ay, r in avoid):
            continue
        c = colors[int(rng.integers(0, len(colors)))]
        set_px(arr, x, y, c)
        if rng.random() < plus_frac:
            dim = colors[0] if len(colors) > 1 else c
            set_px(arr, x - 1, y, dim)
            set_px(arr, x + 1, y, dim)
            set_px(arr, x, y - 1, dim)
            set_px(arr, x, y + 1, dim)
        placed += 1


def ridge_heights(width, peaks, seed=0, jag=1.5):
    """peaks: [(center_x, height, half_width, sharp), ...]; 返回整数高度数组。"""
    xs = np.arange(width, dtype=np.float32)
    h = np.zeros(width, dtype=np.float32)
    for p in peaks:
        c, ht, hw, sh = p
        d = np.abs(xs - c) / float(hw)
        v = np.clip(1 - d, 0, 1) ** sh * ht
        h = np.maximum(h, v)
    rng = np.random.default_rng(seed)
    # 多尺度锯齿（4px 粗噪 + 1px 细噪）
    coarse = rng.normal(0, 1, width // 4 + 2).astype(np.float32)
    coarse = np.repeat(coarse, 4)[:width]
    fine = rng.normal(0, 1, width).astype(np.float32)
    h = h + jag * (0.55 * coarse + 0.45 * fine)
    return np.maximum(h, 0).round().astype(np.int32)


def draw_ridge(arr, base_y, heights, color, x0=0, rim_color=None, facing="right",
               rim_density=0.75, rim_thickness=1, bottom=H):
    """画一条从 base_y 到 bottom 的山脊剪影，可加上受光山脊线。"""
    n = len(heights)
    x1 = min(W, x0 + n)
    n = x1 - x0
    hh = heights[:n]
    top = base_y - hh
    ys = np.arange(H)[:, None]
    mask = (ys >= top[None, :]) & (ys < bottom)
    region = arr[:, x0:x1]
    region[mask] = A(color)
    if rim_color is not None:
        sl = np.gradient(hh.astype(np.float32))
        if facing == "right":
            lit = sl < -0.15
        elif facing == "left":
            lit = sl > 0.15
        else:
            lit = np.ones(n, dtype=bool)
        for i in range(n):
            if not lit[i]:
                continue
            ty = int(top[i])
            for k in range(rim_thickness):
                yy = ty + k
                if 0 <= yy < H and (BT4[yy, x0 + i] < rim_density or k > 0):
                    arr[yy, x0 + i] = A(rim_color)
    return top


# ----------------------------------------------------------------------------
# 输出 / 校验
# ----------------------------------------------------------------------------
def save_scene(name, arr, palette):
    """校验限色板、2x 最近邻像素块后保存 1280x720 PNG。"""
    assert arr.shape == (H, W, 3), (name, arr.shape)
    cols = {tuple(int(v) for v in c) for c in np.unique(arr.reshape(-1, 3), axis=0)}
    if palette is not None:
        allowed = {RGB(h) for h in palette}
        extra = cols - allowed
        if extra:
            raise AssertionError(f"{name}: 出现色板外颜色 {sorted(extra)[:8]}")
    out = np.repeat(np.repeat(arr, S, axis=0), S, axis=1)
    # 2x2 块一致性（最近邻放大的必要条件）
    blk = out.reshape(H, S, W, S, 3)
    assert np.all(blk == blk[:, :1, :, :1, :]), f"{name}: 不是 2x 最近邻像素块"
    BG_DIR.mkdir(parents=True, exist_ok=True)
    fp = BG_DIR / f"{name}.png"
    Image.fromarray(out, "RGB").save(fp, optimize=True)
    print(f"[bg] {name:14s} 1280x720  colors={len(cols):2d}  -> {fp.name}")
    return fp


def iter_notes(name, arr):
    """把每轮迭代的中间稿写到系统临时目录，供人工对比（不进工程）。"""
    try:
        PY_TEMP.mkdir(parents=True, exist_ok=True)
        Image.fromarray(arr, "RGB").save(PY_TEMP / f"{name}_logical.png")
    except Exception:
        pass


# ============================================================================
# 场景 01 · title —— 血月孤剑（左侧深色 UI 区，右侧人物+月）
# ============================================================================
TITLE_PALETTE = [
    K0, K1, K2, T0, T1, T2,
    "#3a1b23", R0, R1, R2, R3, F1, G2, G1, G0, O0, O1, O2, "#6e2220",
]


def _bezier(p0, p1, p2, p3, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0]
        y = u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    return pts


def _ribbon_polygon(center, widths):
    """沿折线中心线、按 widths 做出左右偏移的多边形顶点。"""
    left, right = [], []
    n = len(center)
    for i, (x, y) in enumerate(center):
        if i == 0:
            x0, y0 = center[0]
            x1, y1 = center[1]
        elif i == n - 1:
            x0, y0 = center[i - 1]
            x1, y1 = center[i]
        else:
            x0, y0 = center[i - 1]
            x1, y1 = center[i + 1]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        w = widths[i] * 0.5
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def _draw_moon(arr, cx, cy, r, palette="blood", seed=211):
    """血月 / 素月：带抖动明暗、低频月海、亮缘（不放对称圆坑，避免拟人）。"""
    yy, xx = np.mgrid[0:H, 0:W]
    dx, dy = (xx - cx).astype(np.float32), (yy - cy).astype(np.float32)
    d = np.sqrt(dx * dx + dy * dy)
    disk = d <= r

    if palette == "blood":
        base, light, dark, deep, hot = R2, R3, R1, "#6e2220", F1
    elif palette == "pale":
        base, light, dark, deep, hot = O1, O2, O0, G1, G2
    else:  # amber
        base, light, dark, deep, hot = G1, G2, G0, R1, O2

    arr[disk] = A(base)

    # 右上方受光，左下方压暗（月光来自右上），全部用抖色过渡
    lw = np.clip((dx * 0.58 - dy * 0.82) / r, -1, 1)
    lwgt = np.clip(lw * 0.62 + 0.02, 0, 1) * 0.80
    arr[disk & (lwgt > BT8)] = A(light)
    swgt = np.clip((-dx * 0.55 + dy * 0.80) / r * 0.9 - 0.06, 0, 1) * 0.95
    arr[disk & (swgt > BT8)] = A(dark)

    # 月海：低频噪声阈值，自然形成不规则暗斑（偏左下）
    mn = value_noise(W, H, 7, 4, seed)
    mw = np.clip((mn - 0.50) * 2.6, 0, 1) * 0.88
    mw *= 0.55 + 0.45 * np.clip((-dx * 0.50 + dy * 0.82) / r * 0.8 + 0.5, 0, 1)
    arr[disk & (mw > BT8)] = A(dark)
    arr[disk & (mw > BT8 + 0.28)] = A(deep)
    # 几个小环形山（不对称，只作点缀）
    for ox, oy, rr_ in [(-0.26, 0.32, 0.13), (0.30, -0.18, 0.085), (0.44, 0.22, 0.055)]:
        cxp, cyp = cx + ox * r, cy + oy * r
        q = ((xx - cxp) / (rr_ * r)) ** 2 + ((yy - cyp) / (rr_ * r * 0.78)) ** 2
        m = (q <= 1.0) & disk
        arr[m & (BT8 < 0.62)] = A(deep)
        arr[(q > 1.0) & (q <= 1.5) & disk & (BT8 < 0.4)] = A(light)

    # 亮缘：右上弧一条暖金边，往下渐隐成暗边
    ang = np.arctan2(dy, dx)
    sector = (ang > -2.30) & (ang < 0.12)
    rim = disk & (d > r - 3.0) & sector
    arr[rim] = A(light)
    rim2 = disk & (d > r - 1.7) & sector
    arr[rim2] = A(hot)
    arr[disk & (d > r - 1.8) & (ang <= -2.30) & (ang > -2.8)] = A(dark)

    # 外缘一圈隐入夜色
    ring = (d > r) & (d <= r + 1.7)
    arr[ring & (BT4 < 0.50)] = A(dark)
    arr[ring & (BT4 < 0.18)] = A(deep)


def _title_swordsman(arr, fx, foot_y):
    """标题主视觉：孤鸿剑客剪影（高马尾、红围巾、斜持长剑），带月光轮廓。"""
    fy = foot_y

    def rp(pts):
        return [(fx + x, fy + y) for x, y in pts]

    def rel_ribbon(points, widths):
        return _ribbon_polygon([(fx + x, fy + y) for x, y in points], widths)

    # ---- 剪影：头、发、躯干、飘摆衣尾、双臂、双腿
    def body_d(d):
        # 头 + 侧脸轮廓（面朝左）
        d.ellipse([fx - 11, fy - 136, fx + 5, fy - 116], fill=255)
        d.polygon(rp([(-10, -129), (-14, -126), (-10, -124), (-12, -120), (-8, -116), (-4, -115)]), fill=255)
        # 发顶 + 发髻
        d.ellipse([fx - 13, fy - 141, fx + 6, fy - 126], fill=255)
        d.ellipse([fx - 4, fy - 147, fx + 5, fy - 137], fill=255)
        # 颈
        d.polygon(rp([(-4, -118), (5, -118), (6, -108), (-3, -108)]), fill=255)
        # 躯干与长袍（收腰，下摆微张）
        d.polygon(rp([
            (-11, -110), (-16, -104), (-16, -93), (-12, -81), (-14, -70),
            (-23, -55), (-27, -42), (-12, -32), (8, -30), (25, -36), (31, -46),
            (22, -58), (15, -70), (17, -86), (16, -100), (12, -108), (4, -111),
            (-4, -111),
        ]), fill=255)
        # 飘向右侧的衣尾
        d.polygon(rel_ribbon([(10, -70), (26, -63), (40, -48), (49, -31), (53, -17)],
                             [16, 14, 11, 7, 2]), fill=255)
        # 持剑的左臂（向左下斜伸）
        d.polygon(rel_ribbon([(-10, -104), (-20, -88), (-31, -68), (-43, -46)],
                             [9, 8, 6, 4]), fill=255)
        # 右臂（弯在身侧）
        d.polygon(rel_ribbon([(12, -104), (20, -90), (17, -72), (12, -66)],
                             [8, 7, 5, 3]), fill=255)
        # 左腿（前探）+ 靴
        d.polygon(rp([(-21, -44), (-9, -42), (-14, -20), (-18, -9), (-19, -5),
                      (-33, -5), (-34, -9), (-24, -14)]), fill=255)
        # 右腿 + 靴
        d.polygon(rp([(3, -43), (16, -42), (14, -21), (12, -8), (10, -3),
                      (-4, -4), (-5, -8), (2, -12)]), fill=255)

    body = make_mask(body_d)
    apply_mask(arr, body, K0)

    # 高马尾：发带束起，向右飘落（一条主束，不分叉成环）
    tail_c = _bezier((fx + 2, fy - 138), (fx + 16, fy - 149),
                     (fx + 31, fy - 139), (fx + 37, fy - 111), 24)
    tail_c += [(fx + 39, fy - 102), (fx + 36, fy - 96)]
    tail_w = [5.4 * (1 - i / (len(tail_c) - 1)) ** 0.95 + 1.4 for i in range(len(tail_c))]
    tail = make_mask(lambda d: d.polygon(_ribbon_polygon(tail_c, tail_w), fill=255))
    apply_mask(arr, tail, K0)
    arr[rim_mask(tail, "top") & (BT4 < 0.6)] = A(T2)
    arr[rim_mask(tail, "top") & (BT4 < 0.25)] = A(G0)
    # 几缕发丝亮线
    line(arr, [(fx + 14, fy - 136), (fx + 26, fy - 128), (fx + 32, fy - 112)], K2, 1)
    line(arr, [(fx + 18, fy - 142), (fx + 30, fy - 133)], T1, 1)

    # 月光轮廓：上缘金 / 左缘暖金 / 右缘一点青色反光
    top = rim_mask(body, "top")
    arr[top] = A(G1)
    arr[top & (BT4 < 0.35)] = A(G2)
    left = rim_mask(body, "left")
    arr[left & (BT4 < 0.55)] = A(G0)
    right = rim_mask(body, "right")
    arr[right & (BT4 < 0.30)] = A(T1)

    # 衣褶：沿躯干/衣尾的少量低对比折线
    def folds_d(d):
        for pts in [
            [(-7, -106), (-3, -92), (-6, -78)],
            [(4, -108), (8, -94), (5, -76)],
            [(10, -68), (23, -55), (31, -43)],
            [(-12, -67), (-20, -53), (-24, -42)],
            [(-1, -52), (1, -35)],
            [(30, -40), (42, -32), (50, -19)],
            [(-19, -39), (-23, -18)],
            [(6, -38), (4, -18)],
        ]:
            d.line([(fx + x, fy + y) for x, y in pts], fill=255, width=1)
    folds = make_mask(folds_d) & body
    arr[folds & (BT4 < 0.80)] = A(K1)
    arr[folds & (BT4 < 0.35)] = A(K2)

    # 腰带 + 垂下的红穗
    sash = make_mask(lambda d: d.polygon(rp([(-13, -78), (16, -80), (17, -74), (-12, -72)]), fill=255))
    apply_mask(arr, sash, R1)
    arr[rim_mask(sash, "top") & (BT4 < 0.8)] = A(R2)
    sash_tail = make_mask(lambda d: d.polygon(rel_ribbon([(-8, -74), (-11, -60), (-15, -48), (-20, -36)],
                                                       [4.5, 4, 3, 1.5]), fill=255))
    apply_mask(arr, sash_tail, R1)
    arr[rim_mask(sash_tail, "left") & (BT4 < 0.6)] = A(R2)

    # ---- 红围巾：从颈后向左飘，两条尾带
    neck_c = _bezier((fx - 3, fy - 112), (fx - 24, fy - 111),
                     (fx - 46, fy - 125), (fx - 88, fy - 117), 26) + \
        [(fx - 96, fy - 121), (fx - 100, fy - 114)]
    neck_w = [11 * (1 - i / (len(neck_c) - 1)) ** 1.15 + 1.2 for i in range(len(neck_c))]
    scarf1 = make_mask(lambda d: d.polygon(_ribbon_polygon(neck_c, neck_w), fill=255))

    low_c = _bezier((fx - 4, fy - 107), (fx - 24, fy - 100),
                    (fx - 48, fy - 101), (fx - 68, fy - 94), 22) + [(fx - 82, fy - 90), (fx - 88, fy - 86)]
    low_w = [9 * (1 - i / (len(low_c) - 1)) ** 1.25 + 1.0 for i in range(len(low_c))]
    scarf2 = make_mask(lambda d: d.polygon(_ribbon_polygon(low_c, low_w), fill=255))

    scarf = scarf1 | scarf2
    apply_mask(arr, scarf, R2)
    st = rim_mask(scarf, "top")
    arr[st] = A(R3)
    arr[st & (BT4 < 0.25)] = A(F1)
    sb = rim_mask(scarf, "bottom")
    arr[sb & (BT4 < 0.75)] = A(R1)

    # 颈间围巾结（让围巾衔接头部）+ 金扣
    knot = make_mask(lambda d: d.ellipse([fx - 8, fy - 116, fx + 8, fy - 103], fill=255))
    apply_mask(arr, knot, R2)
    arr[rim_mask(knot, "top")] = A(R3)
    set_px(arr, fx - 4, fy - 110, G1)
    set_px(arr, fx - 3, fy - 109, G1)

    # 发带 / 金扣
    set_px(arr, fx - 1, fy - 139, G1)
    set_px(arr, fx + 1, fy - 138, G1)
    # 一点眼神光（面朝左）
    set_px(arr, fx - 7, fy - 128, G2)

    # ---- 长剑：从手 (fx-43, fy-44) 斜指左下
    hx, hy = fx - 43, fy - 44
    bx, by = fx - 70, fy + 1          # 剑尖
    dxs, dys = bx - hx, by - hy
    ln = math.hypot(dxs, dys)
    ux, uy = dxs / ln, dys / ln
    px_, py_ = -uy, ux
    blade = [(hx + px_ * 3.4, hy + py_ * 3.4), (hx - px_ * 3.4, hy - py_ * 3.4),
             (bx - px_ * 2.0 + ux * 2, by - py_ * 2.0 + uy * 2),
             (bx - px_ * 1.2, by - py_ * 1.2), (bx + ux * 3, by + uy * 3),
             (bx + px_ * 1.2, by + py_ * 1.2),
             (bx + px_ * 2.0 + ux * 2, by + py_ * 2.0 + uy * 2)]
    polygon(arr, blade, O1)
    line(arr, [(hx - px_ * 0.9, hy - py_ * 0.9), (bx - px_ * 0.8 + ux * 1, by - py_ * 0.8 + uy * 1)], O2, 1)
    line(arr, [(hx + px_ * 3.0, hy + py_ * 3.0), (bx + px_ * 1.1, by + py_ * 1.1)], O0, 1)
    # 剑格（护手）
    gx, gy = hx + ux * 5, hy + uy * 5
    g1 = (gx + px_ * 10, gy + py_ * 10)
    g2 = (gx - px_ * 10, gy - py_ * 10)
    line(arr, [g1, g2], G1, 4)
    line(arr, [g1, g2], G2, 1)
    line(arr, [(gx + px_ * 9 + px_ * 2, gy + py_ * 9 + py_ * 2),
               (gx - px_ * 9 - px_ * 2, gy - py_ * 9 - py_ * 2)], G0, 1)
    # 剑柄与剑首
    hp1 = (hx - ux * 4, hy - uy * 4)
    hp2 = (hx - ux * 20, hy - uy * 20)
    line(arr, [hp1, hp2], R1, 5)
    line(arr, [hp1, hp2], R2, 2)
    ellipse(arr, hp2[0], hp2[1], 3, 3, G1)
    set_px(arr, int(round(hp2[0] + 1)), int(round(hp2[1] - 1)), G2)
    # 手
    ellipse(arr, hx + 1, hy + 1, 4, 4, K0)
    set_px(arr, int(round(hx + 2)), int(round(hy - 3)), G0)


def _pine_cluster(arr, cx, cy, length, seed, colors, angles=None, density=0.65):
    """松针簇：从中心发出的短针叶。"""
    rng = np.random.default_rng(seed)
    if angles is None:
        angles = [(-160, 0.7), (-140, 1.0), (-120, 0.9), (-100, 1.0), (-80, 0.9), (-60, 0.9), (-40, 0.6)]
    for ang_d, k in angles:
        a = math.radians(ang_d + rng.uniform(-6, 6))
        ll = length * k * rng.uniform(0.7, 1.05)
        x1, y1 = cx + math.cos(a) * ll, cy + math.sin(a) * ll
        c = colors[int(rng.integers(0, len(colors)))]
        line(arr, [(cx, cy), (x1, y1)], c, 1)
        # 针叶分叉
        if rng.random() < 0.65:
            a2 = a + rng.choice([-0.5, 0.5])
            line(arr, [(cx + math.cos(a) * ll * 0.5, cy + math.sin(a) * ll * 0.5),
                       (cx + math.cos(a2) * ll * 0.85, cy + math.sin(a2) * ll * 0.85)], c, 1)


def _title_pine(arr):
    """右上角探出的老松枝 + 松针，为血月做前景框。"""
    # 主枝：从右上角伸入
    center = [(640, 2), (622, 18), (601, 30), (578, 37), (560, 47), (548, 60), (534, 69)]
    widths = [22, 18, 15, 12, 9, 7, 5]
    br = make_mask(lambda d: d.polygon(_ribbon_polygon(center, widths), fill=255))
    apply_mask(arr, br, K1)
    arr[rim_mask(br, "top") & (BT4 < 0.6)] = A(T0)
    arr[rim_mask(br, "bottom") & (BT4 < 0.4)] = A(K0)

    # 分枝
    c2 = [(601, 28), (578, 21), (556, 17), (540, 15)]
    br2 = make_mask(lambda d: d.polygon(_ribbon_polygon(_bezier(*c2[:1], c2[1], c2[2], c2[3], 20), [9 - 6 * i / 20 for i in range(21)]), fill=255))
    apply_mask(arr, br2, K1)
    c3 = [(571, 41), (568, 62), (560, 78), (548, 91)]
    br3 = make_mask(lambda d: d.polygon(_ribbon_polygon(_bezier(*c3[:1], c3[1], c3[2], c3[3], 20), [7 - 4.5 * i / 20 for i in range(21)]), fill=255))
    apply_mask(arr, br3, K1)

    # 松针簇：深青为主，靠月光的一侧略亮
    clusters = [
        (600, 26, 20, 1), (575, 19, 19, 2), (552, 14, 16, 3), (533, 16, 15, 4),
        (560, 47, 19, 5), (548, 71, 20, 6), (533, 82, 17, 7), (544, 96, 16, 8),
        (580, 32, 16, 9), (615, 16, 18, 10), (523, 62, 15, 11),
    ]
    for cx, cy, ll, sd in clusters:
        _pine_cluster(arr, cx, cy, ll, sd, [T0, T0, T1, K2], density=0.7)
    # 松针上缘月光的金青反光
    for cx, cy, ll, sd in clusters[:6]:
        _pine_cluster(arr, cx, cy, ll * 0.8, sd + 100, [T1, T2, G0], angles=[(-150, 0.6), (-120, 0.8), (-90, 0.8), (-60, 0.6)])


def make_title(iteration: int = 1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)

    # 1) 夜空渐变（右侧稍亮，天上隐红）
    ramp_rows(arr, [(0, K0), (55, K1), (150, K2), (238, T0), (320, T1)], gamma=1.1, bayer=BT8)

    # 2) 月晕（三层红晕，抖动）
    halo(arr, 474, 103, 190, "#3a1b23", 0.72, 1.7)
    halo(arr, 474, 103, 130, R0, 0.66, 1.6)
    halo(arr, 474, 103, 92, R1, 0.62, 1.5)

    # 3) 星（右侧为主，左侧极稀）
    stars(arr, 74, 101, xr=(300, 640), yr=(0, 235), colors=[T2, T1, O0], avoid=[(474, 103, 76)], plus_frac=0.12)
    stars(arr, 18, 102, xr=(0, 300), yr=(0, 210), colors=[T0, T1], plus_frac=0.0)
    stars(arr, 12, 103, xr=(330, 640), yr=(10, 180), colors=[O1, O2], avoid=[(474, 103, 74)], plus_frac=0.45)

    # 4) 血月
    _draw_moon(arr, 474, 103, 58, "blood")

    # 5) 掠过月面的薄云
    fog_band(arr, 127, 170, K1, 0.52, seed=7, x0=352, x1=610, cells=(5, 2), profile="sine")
    fog_band(arr, 137, 158, K2, 0.36, seed=8, x0=380, x1=600, cells=(4, 1), profile="sine")
    fog_band(arr, 68, 104, K1, 0.28, seed=9, x0=380, x1=640, cells=(4, 1), profile="sine")
    fog_band(arr, 168, 236, K1, 0.34, seed=10, x0=250, x1=640, cells=(5, 1), profile="sine")
    # 地平线处上一层暗红雾光
    halo(arr, 466, 252, 150, "#3a1b23", 0.55, 1.8)
    halo(arr, 458, 246, 86, R0, 0.38, 1.8)

    # 6) 远山（三层）
    h_far = ridge_heights(W, [(120, 20, 130, 1.8), (236, 32, 96, 2.0), (336, 42, 100, 2.1),
                              (438, 30, 70, 2.0), (552, 38, 100, 2.0), (630, 26, 80, 2.0)], seed=41, jag=1.6)
    draw_ridge(arr, 258, h_far, T0, rim_color=T1, facing="right", rim_density=0.55)
    fog_band(arr, 236, 268, T1, 0.34, seed=21, cells=(7, 2))
    fog_band(arr, 250, 282, K2, 0.44, seed=22, cells=(6, 2))

    h_mid = ridge_heights(W, [(52, 22, 100, 2.0), (206, 26, 100, 1.8), (300, 20, 70, 1.9),
                              (404, 26, 70, 2.0), (520, 22, 80, 2.1), (614, 28, 80, 2.0)], seed=42, jag=2.0)
    draw_ridge(arr, 279, h_mid, K2, rim_color=T0, facing="right", rim_density=0.6)
    fog_band(arr, 268, 302, T0, 0.36, seed=23, cells=(7, 2))

    # 6b) 远山上的小塔（塔影，点出"江湖"）
    px, py = 376, 254
    for tier, (ww, hh) in enumerate([(26, 9), (21, 8), (16, 7), (11, 6)]):
        yy = py - 6 - tier * 10
        polygon(arr, [(px - ww, yy + 2), (px - ww - 2, yy - 2), (px - ww + 3, yy - 3), (px - 4, yy - 6),
                      (px - 5, yy - 9), (px + 5, yy - 9), (px + 4, yy - 6), (px + ww - 3, yy - 3),
                      (px + ww + 2, yy - 2), (px + ww, yy + 2), (px + ww - 2, yy + 3), (px - ww + 2, yy + 3)], K1)
        rect(arr, px - 3, yy - 14, px + 3, yy - 7, K1)
        # 飞檐受光的一线
        line(arr, [(px - ww - 1, yy - 2), (px - ww + 3, yy - 3), (px - 4, yy - 6)], T0, 1)
        # 塔窗灯火（两点）
        if tier < 2:
            set_px(arr, px, yy - 11, R3 if tier == 0 else G1)
    line(arr, [(px, py - 54), (px, py - 48)], K1, 2)
    set_px(arr, px, py - 56, G1)
    # 塔尖红灯
    set_px(arr, px, py - 40, R3)

    # 7) 右侧悬崖
    x0 = 352
    anchors = [(0, 356), (16, 330), (40, 316), (64, 299), (86, 287), (108, 274), (128, 266),
               (148, 263), (168, 267), (190, 263), (210, 259), (232, 260), (252, 250),
               (272, 242), (288, 232), (288, 220)]
    xs = np.arange(0, 288)
    ya = np.interp(xs, [a[0] for a in anchors], [a[1] for a in anchors])
    rng = np.random.default_rng(77)
    jag = rng.normal(0, 1.2, 288)
    ya = (ya + jag).round().astype(np.int32)
    ya = np.minimum(ya, 359)
    cliff_h = 360 - ya
    draw_ridge(arr, 360, cliff_h, K0, x0=x0, rim_color=T1, facing="all", rim_density=0.55)
    # 崖顶受月光的一线暖金（断续）
    for i in range(0, 288, 2):
        if i < 40 or BT4[ya[i], x0 + i] < 0.42:
            arr[ya[i], x0 + i] = A(G0 if i % 3 else T1)

    # 崖体棱线与碎石
    for pts in [
        [(388, 320), (410, 300), (432, 291), (450, 281), (475, 278)],
        [(420, 319), (438, 312), (460, 302), (482, 295), (500, 288)],
        [(544, 300), (557, 283), (578, 270), (596, 262)],
        [(500, 306), (526, 297), (548, 286), (566, 282)],
        [(470, 330), (496, 316), (520, 310), (548, 301)],
        [(600, 286), (612, 268), (627, 251)],
    ]:
        line(arr, pts, K1, 1)
    for i in range(26):
        gx = int(rng.integers(365, 638)); gy = int(rng.integers(275, 358))
        if arr[gy, gx].tolist() == A(K0).tolist():
            if rng.random() < 0.55:
                set_px(arr, gx, gy, K1 if rng.random() < 0.7 else T0)
    # 崖顶草丛
    for gx in [380, 397, 415, 434, 458, 468, 520, 541, 554, 575, 596, 617, 634]:
        gy = int(np.interp(gx - x0, xs, ya))
        for k in range(4):
            gx2 = gx + int(rng.integers(-3, 4))
            line(arr, [(gx2, gy), (gx2 + int(rng.integers(-2, 3)), gy - int(rng.integers(2, 7)))], T1 if k % 2 else T0, 1)

    # 8) 人物
    _title_swordsman(arr, 504, 274 if False else 271)

    # 9) 左下前景礁岩（压住画面底边，保持左暗）
    left_rock = [(0, 360), (0, 326), (18, 329), (36, 336), (58, 341), (78, 347), (100, 354),
                 (118, 360)]
    polygon(arr, left_rock, K0)
    for a, b in [((3, 327), (28, 333)), ((28, 333), (56, 340)), ((56, 340), (86, 348))]:
        line(arr, [a, b], T0, 1)
    for gx in (22, 40, 61, 82):
        gy = 360
        for a in range(3):
            line(arr, [(gx, 359), (gx - 4 + a * 4, 347 + a % 2 * 3)], T0, 1)

    # 10) 底雾与光尘
    fog_band(arr, 296, 360, T1, 0.30, seed=51, x0=0, x1=470, cells=(7, 2), profile="bottom")
    fog_band(arr, 268, 330, T0, 0.34, seed=52, x0=280, x1=640, cells=(6, 2), profile="sine")
    fog_band(arr, 300, 360, K1, 0.35, seed=53, x0=280, x1=640, cells=(5, 2))

    rng2 = np.random.default_rng(303)
    for i in range(26):
        gx = int(rng2.integers(360, 630)); gy = int(rng2.integers(150, 340))
        c = [R3, F1, G1, G2][int(rng2.integers(0, 4))]
        set_px(arr, gx, gy, c)
        if rng2.random() < 0.3:
            set_px(arr, gx + 1, gy, c)

    # 11) 左侧深色 UI 安全区：抖动蒙版
    yy, xx = np.mgrid[0:H, 0:W]
    wgt = (1 - smoothstep(120, 330, xx)) * 0.93
    # 顶部也再压一点
    wgt = np.maximum(wgt, (1 - smoothstep(60, 170, yy)) * 0.35)
    dither_veil(arr, wgt, K0, BT8)

    # 淡淡的左边墨云（非常克制，不抢 logo）
    fog_band(arr, 250, 345, K1, 0.42, seed=61, x0=0, x1=310, cells=(5, 2), profile="sine")

    # 12) 小雁阵（写在左侧/月前，增加"孤鸿"叙事）
    geese = [(326, 76), (343, 70), (358, 64), (372, 72), (388, 68), (404, 74)]
    for gx, gy in geese:
        line(arr, [(gx - 4, gy - 2), (gx, gy), (gx + 4, gy - 2)], T1, 1)
    for gx, gy in [(350, 78), (368, 82), (386, 81)]:
        line(arr, [(gx - 3, gy - 1), (gx, gy + 1), (gx + 3, gy - 1)], T0, 1)

    return arr


# ============================================================================
# 场景 02 · hub —— 落雁镇夜色（水乡石桥、客栈灯火、远塔残月、雁阵）
# ============================================================================
HUB_PALETTE = [
    K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F1, G0, G1, G2,
    "#2a211e", "#4a3324", "#3b2c26",
]
_WOOD0, _WOOD1, _WARMH = "#2a211e", "#4a3324", "#3b2c26"


def _quad_pts(p0, p1, p2, n=8):
    out = []
    for i in range(1, n):
        t = i / n
        u = 1 - t
        out.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return out


def _roof_parts(cx, yr, hw, rise, rw, tip=3.0):
    tl = (cx - hw - tip, yr + rise - tip * 0.8)
    tr = (cx + hw + tip, yr + rise - tip * 0.8)
    lq = _quad_pts(tl, (cx - hw * 0.74, yr + rise * 0.42), (cx - rw, yr), 7)
    rq = _quad_pts((cx + rw, yr), (cx + hw * 0.74, yr + rise * 0.42), tr, 7)
    left_top = [tl] + lq + [(cx - rw, yr)]
    right_top = [(cx + rw, yr)] + rq + [tr]
    bottom = [(cx + hw + 1, yr + rise + 2), (cx + hw * 0.5, yr + rise + 3),
              (cx - hw * 0.5, yr + rise + 3), (cx - hw - 1, yr + rise + 2)]
    return left_top + right_top + bottom, left_top, right_top


def draw_roof(arr, cx, yr, hw, rise, rw, tip=3.0, fill=K1, rim_l=T0, rim_r=G0,
              density=0.8, ridge_color=None, ridge_w=0.0):
    """中式飞檐屋顶剪影：脊 + 上翘檐角 + 受光边。"""
    pts, lt, rt = _roof_parts(cx, yr, hw, rise, rw, tip)
    polygon(arr, pts, fill)
    dline(arr, lt, rim_l, density=density)
    dline(arr, rt, rim_r, density=density)
    if ridge_color is not None:
        line(arr, [(cx - rw, yr), (cx + rw, yr)], ridge_color, 1)
        if ridge_w:
            line(arr, [(cx - rw + 2, yr - 1), (cx + rw - 2, yr - 1)], ridge_color, 1)
    # 瓦垄：从脊到檐的 3 条暗线
    for k in (-0.55, 0.0, 0.55):
        x0, x1 = cx + k * rw * 0.9, cx + k * hw * 0.9
        dline(arr, [(x0, yr + 2), (x1, yr + rise + 1)], K0 if fill != K0 else K1, density=0.45)


def _lantern(arr, x, y, s=1.0, glow=True, glow_r=14.0, glow_s=0.55):
    """古式红灯笼（x,y 为灯身中心）。"""
    if glow:
        halo(arr, x, y, glow_r, R0, glow_s, 1.9)
        halo(arr, x, y, glow_r * 0.55, G0, glow_s * 0.95, 2.0)
    w = max(2, int(round(2.5 * s)))
    for dy, half in [(-5, 1), (-4, 2), (-3, 2), (-2, 3), (-1, 3), (0, 3), (1, 3), (2, 2), (3, 2), (4, 1)]:
        yy = int(round(y + dy * s))
        x0, x1 = int(round(x - half)), int(round(x + half + 1))
        rect(arr, x0, yy, x1, yy + 1, R2)
    # 亮面 & 暗面
    rect(arr, int(round(x - 1)), int(round(y - 4)), int(round(x + 1)), int(round(y - 3)), R3)
    set_px(arr, int(round(x)), int(round(y - 5)), F1)
    set_px(arr, int(round(x - 1)), int(round(y - 1)), R3)
    set_px(arr, int(round(x - 2)), int(round(y - 1)), R1)
    set_px(arr, int(round(x + 2)), int(round(y + 1)), R1)
    # 金盖 / 金穗
    line(arr, [(x - 2, y - 6), (x + 2, y - 6)], G1, 1)
    line(arr, [(x, y + 4), (x, y + 7)], G0, 1)
    set_px(arr, int(round(x)), int(round(y + 8)), R2)
    set_px(arr, int(round(x - 1)), int(round(y - 6)), G2)


def _lit_window(arr, x, y, w, h, color=G1, bright=G2, glow=True):
    if glow:
        halo(arr, x + w / 2, y + h / 2, 10 + max(w, h), R0, 0.42, 2.0)
    rect(arr, x, y, x + w, y + h, color)
    rect(arr, x + 1, y + 1, x + w - 1, y + h - 1, bright)
    # 窗棂
    if w >= 5:
        line(arr, [(x + w // 2, y), (x + w // 2, y + h)], _WOOD0, 1)
        line(arr, [(x, y + h // 2), (x + w, y + h // 2)], _WOOD0, 1)


def _water_reflect(arr, x, y0, y1, color, width=5, seed=0, density=0.6):
    rng = np.random.default_rng(seed)
    y = y0
    while y < y1:
        t = (y - y0) / max(1, (y1 - y0))
        w = max(1, int(round(width * (1 - 0.6 * t))))
        if rng.random() < density:
            jx = int(rng.integers(-2, 3))
            half = w // 2 + int(w % 2)
            rect(arr, x + jx - half, y, x + jx + half, y + 1, color)
        y += int(rng.integers(1, 3))


def _geese(arr, x, y, side=1, color=T2, big=False):
    """小雁剪影：一撇一捺。side=1 朝右飞。"""
    if big:
        line(arr, [(x - 6, y - 2), (x - 1, y + 1), (x + 3, y - 3)], color, 1)
        line(arr, [(x - 1, y + 1), (x + 5, y + 4)], color, 1)
    else:
        line(arr, [(x - 4, y - 1), (x, y + 1), (x + 4, y - 2)], color, 1)


def _maple_leaf(arr, x, y, s, color, dark):
    """小枫叶：五裂掌状，纯像素剪影。"""
    pts = [(0, -s), (s * 0.45, -s * 0.35), (s * 1.05, -s * 0.42), (s * 0.55, s * 0.18),
           (s * 0.8, s * 0.8), (s * 0.15, s * 0.5), (0, s * 1.05), (-s * 0.15, s * 0.5),
           (-s * 0.8, s * 0.8), (-s * 0.55, s * 0.18), (-s * 1.05, -s * 0.42), (-s * 0.45, -s * 0.35)]
    polygon(arr, [(x + px, y + py) for px, py in pts], color)
    set_px(arr, int(round(x)), int(round(y)), dark)
    set_px(arr, int(round(x)), int(round(y + s * 0.6)), dark)


def make_hub(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)

    # 1) 夜空
    ramp_rows(arr, [(0, K0), (40, K1), (120, K2), (205, T0), (255, T1)], gamma=1.0, bayer=BT8)

    # 2) 残月：月晕 + 月牙
    cx, cy, r = 516, 60, 30
    halo(arr, cx, cy, 150, _WARMH, 0.55, 1.8)
    halo(arr, cx, cy, 78, G0, 0.42, 1.9)
    halo(arr, cx, cy, 44, O0, 0.25, 2.0)

    stars(arr, 62, 201, xr=(0, 640), yr=(0, 220), colors=[T2, T1, O0], avoid=[(cx, cy, 42)], plus_frac=0.10)
    stars(arr, 14, 202, xr=(300, 640), yr=(0, 170), colors=[O1, O2], avoid=[(cx, cy, 42)], plus_frac=0.35)

    yy, xx = np.mgrid[0:H, 0:W]
    d1 = np.hypot(xx - cx, yy - cy)
    d2 = np.hypot(xx - (cx + 13), yy - (cy - 5))
    cres = (d1 <= r) & ~(d2 <= r * 0.86)
    arr[cres] = A(O2)
    arr[cres & (yy > cy + 6) & (BT4 < 0.55)] = A(O1)
    arr[cres & (d1 > r - 2.0) & (xx < cx) & (yy < cy + 10)] = A(G2)

    # 3) 薄云
    fog_band(arr, 75, 130, K1, 0.34, seed=211, x0=300, x1=640, cells=(5, 2), profile="sine")
    fog_band(arr, 130, 205, K1, 0.30, seed=212, x0=200, x1=640, cells=(6, 2), profile="sine")
    fog_band(arr, 195, 255, T0, 0.30, seed=213, x0=0, x1=640, cells=(7, 2), profile="sine")

    # 4) 雁阵（落雁）
    geese = [(388, 112, False), (405, 104, False), (424, 98, False), (444, 92, True),
             (460, 100, False), (477, 108, False), (495, 114, False),
             (421, 117, False), (442, 112, False), (462, 121, False)]
    for gx, gy, bg in geese:
        _geese(arr, gx, gy, color=O0 if bg else T2, big=bg)

    # 5) 远山
    h_far = ridge_heights(W, [(60, 26, 120, 1.9), (180, 20, 90, 1.8), (300, 30, 110, 2.0),
                              (420, 20, 80, 1.9), (590, 34, 100, 2.0)], seed=221, jag=1.7)
    draw_ridge(arr, 255, h_far, T0, rim_color=T1, facing="right", rim_density=0.55)
    fog_band(arr, 232, 270, T1, 0.30, seed=222, cells=(7, 2))
    h_mid = ridge_heights(W, [(40, 22, 110, 1.9), (150, 16, 70, 1.8), (260, 18, 80, 1.9),
                              (390, 16, 80, 2.0), (540, 20, 70, 1.9), (630, 18, 60, 2.0)], seed=223, jag=1.8)
    draw_ridge(arr, 268, h_mid, K2, rim_color=T0, facing="right", rim_density=0.55)

    # 6) 后排水乡屋顶（小房子，暗剪影）
    for (bx, by, bw, br, brw) in [(280, 246, 26, 9, 14), (316, 241, 30, 10, 16),
                                  (356, 248, 23, 8, 12), (385, 244, 22, 8, 12)]:
        polygon(arr, [(bx - bw, 300), (bx - bw + 3, by + br), (bx + bw - 3, by + br), (bx + bw, 300)], K1)
        draw_roof(arr, bx, by, bw, br, brw, tip=3, fill=K1, rim_l=T0, rim_r=G0, density=0.7)
        _lit_window(arr, bx - 4, by + br + 7, 3, 4, G0, G1, glow=False)
        _lit_window(arr, bx + 6, by + br + 8, 3, 4, R2, G1, glow=False)

    # 6b) 左侧人家（渐入暗区）
    for (bx, by, bw, br, brw) in [(186, 254, 22, 8, 12), (222, 247, 24, 9, 13), (252, 251, 20, 7, 11), (92, 236, 26, 9, 14)]:
        polygon(arr, [(bx - bw, 300), (bx - bw + 3, by + br), (bx + bw - 3, by + br), (bx + bw, 300)], K1)
        draw_roof(arr, bx, by, bw, br, brw, tip=3, fill=K1, rim_l=T0, rim_r=G0, density=0.6)
        _lit_window(arr, bx - 4, by + br + 8, 3, 4, G0, G1, glow=False)

    # 6c) 山上小亭（左上山头）
    px, py = 92, 228
    rect(arr, px - 12, py, px + 12, py + 3, K1)
    line(arr, [(px - 8, py + 3), (px - 8, py + 18)], K1, 2)
    line(arr, [(px + 8, py + 3), (px + 8, py + 18)], K1, 2)
    draw_roof(arr, px, py - 9, 17, 7, 9, tip=4, fill=K1, rim_l=T0, rim_r=G0, density=0.8)
    set_px(arr, px, py + 7, G1)

    # 7) 客栈（主建筑，二层，灯火最暖）
    # 上层
    polygon(arr, [(427, 204), (492, 204), (492, 227), (427, 227)], K2)
    for wx in (438, 452, 466, 478):
        _lit_window(arr, wx, 209, 5, 8, G0, G1, glow=(wx in (452, 466)))
    draw_roof(arr, 459, 185, 43, 16, 25, tip=5, fill=K1, rim_l=T0, rim_r=G0, density=0.85, ridge_color=G0)
    # 下层墙体
    polygon(arr, [(412, 243), (506, 243), (506, 297), (412, 297)], K2)
    # 木柱
    for px_ in (412, 429, 489, 506):
        rect(arr, px_ - 1, 243, px_ + 2, 297, _WOOD0)
    # 门窗
    _lit_window(arr, 434, 255, 12, 13, G0, G1, glow=True)
    _lit_window(arr, 476, 255, 12, 13, G0, G1, glow=True)
    # 中央门洞
    rect(arr, 448, 259, 471, 297, _WOOD0)
    rect(arr, 450, 261, 469, 297, G1)
    rect(arr, 453, 264, 466, 297, G2)
    rect(arr, 458, 268, 461, 297, G1)
    line(arr, [(458, 261), (458, 297)], _WOOD0, 1)
    halo(arr, 459, 280, 26, G0, 0.45, 2.0)
    # 招牌（纯纹样，无文字）
    rect(arr, 443, 247, 477, 256, _WOOD0)
    rect(arr, 445, 248, 475, 255, _WOOD1)
    line(arr, [(445, 248), (475, 248)], G1, 1)
    polygon(arr, [(459, 250), (463, 252), (459, 254), (455, 252)], G1)
    set_px(arr, 459, 252, R3)
    set_px(arr, 450, 251, G0)
    set_px(arr, 468, 251, G0)
    draw_roof(arr, 459, 222, 57, 18, 32, tip=5, fill=K1, rim_l=T0, rim_r=G0, density=0.85, ridge_color=G0)
    # 灯笼（檐下）
    _lantern(arr, 404, 250, 0.9, glow=True, glow_r=15, glow_s=0.5)
    _lantern(arr, 514, 250, 0.9, glow=True, glow_r=15, glow_s=0.5)
    _lantern(arr, 437, 241, 0.75, glow=True, glow_r=11, glow_s=0.42)
    _lantern(arr, 481, 241, 0.75, glow=True, glow_r=11, glow_s=0.42)

    # 8) 右塔（五层，镇子的地标）
    tx = 578
    rect(arr, tx - 1, 84, tx + 2, 102, K1)
    line(arr, [(tx, 80), (tx, 96)], G0, 1)
    set_px(arr, tx, 78, G1)
    set_px(arr, tx, 77, G2)
    halo(arr, tx, 80, 12, G0, 0.35, 2.0)
    tiers = [(103, 19, 8, 8, 114, 126), (124, 25, 9, 11, 135, 149),
             (147, 31, 10, 14, 159, 176), (173, 38, 12, 17, 188, 208),
             (205, 45, 13, 21, 220, 238)]
    for (yr, hw, rise, rw, by0, by1) in tiers:
        halfb = hw - 8
        polygon(arr, [(tx - halfb, by0), (tx + halfb, by0), (tx + halfb + 2, by1), (tx - halfb - 2, by1)], K1)
        draw_roof(arr, tx, yr, hw, rise, rw, tip=4, fill=K1, rim_l=T0, rim_r=G0, density=0.8)
    # 塔基
    polygon(arr, [(tx - 34, 238), (tx + 34, 238), (tx + 38, 286), (tx - 38, 286)], K1)
    rect(arr, tx - 36, 238, tx + 36, 242, K2)
    _lit_window(arr, tx - 4, 246, 8, 10, G0, G1, glow=True)
    _lit_window(arr, tx - 28, 252, 5, 7, R2, G1, glow=True)
    _lit_window(arr, tx + 22, 252, 5, 7, R2, G1, glow=True)
    for (yy2, ww) in [(120, 5), (140, 5), (165, 6), (197, 7)]:
        _lit_window(arr, tx - ww // 2, yy2, ww, 5, G0, G1, glow=True)

    # 8b) 酒旗（无字）：桥头左侧
    line(arr, [(352, 224), (352, 274)], _WOOD0, 2)
    polygon(arr, [(352, 228), (373, 231), (368, 238), (373, 245), (352, 242)], R1)
    polygon(arr, [(352, 228), (371, 230), (369, 234), (352, 232)], R2)
    line(arr, [(352, 228), (372, 231)], G0, 1)
    set_px(arr, 364, 236, G1)
    set_px(arr, 362, 239, R3)

    # 9) 河面
    ramp_rows(arr, [(298, K1), (327, K2), (358, K0)], y0=296, gamma=1.0, bayer=BT8)
    # 水纹
    rngw = np.random.default_rng(231)
    for i in range(70):
        wx = int(rngw.integers(0, W)); wy = int(rngw.integers(301, 359)); wl = int(rngw.integers(3, 13))
        c = T0 if rngw.random() < 0.6 else K2
        rect(arr, wx, wy, min(W, wx + wl), wy + 1, c)
    # 月亮 / 灯火倒影
    _water_reflect(arr, 516, 310, 358, G1, 7, 241, 0.55)
    _water_reflect(arr, 516, 312, 356, O1, 3, 242, 0.35)
    for i, (rx, rc, rw) in enumerate([(404, R2, 6), (437, G1, 5), (459, G1, 9), (481, G1, 5), (514, R2, 6),
                                      (548, G1, 5), (578, G1, 7), (606, R3, 4), (186, G0, 4), (230, G0, 4)]):
        _water_reflect(arr, rx, 306, 352, rc, rw, 250 + i, 0.5)

    # 10) 石拱桥
    xL, xR = 152, 484

    def btop(x):
        t = max(0.0, min(1.0, (x - xL) / (xR - xL)))
        return 301.0 - 24.0 * math.sin(math.pi * t) ** 0.82

    top_pts = [(x, btop(x)) for x in range(xL, xR + 1, 2)]
    bot_pts = [(x, btop(x) + 10) for x in range(xR, xL - 1, -2)]
    deck = make_mask(lambda d: d.polygon(top_pts + bot_pts, fill=255))
    arch = (((xx - 318) / 36.0) ** 2 + ((yy - 314) / 24.0) ** 2) <= 1.0
    bridge_mask = deck & ~arch
    apply_mask(arr, bridge_mask, K2)
    # 桥底阴影
    for i, (x, y) in enumerate(top_pts):
        for k in range(1, 4):
            yy2 = int(round(y)) + 10 - k
            if 0 <= yy2 < H and BT4[yy2, x] < (0.8 - k * 0.2):
                arr[yy2, x] = A(K1)
    # 桥面受光：顶边亮线 + 金点
    dline(arr, top_pts, T1, density=0.95)
    dline(arr, [(x, y + 1) for x, y in top_pts], T0, density=0.45)
    for i, (x, y) in enumerate(top_pts):
        if i % 4 == 0:
            arr[int(round(y)), x] = A(G0)
    # 桥身石缝
    for sx in range(170, 480, 23):
        yt = btop(sx)
        if abs(sx - 318) > 40:
            dline(arr, [(sx, yt + 3), (sx + 1, yt + 9)], K1, density=0.9)
    # 拱圈：半圆石边 + 拱顶石
    arc_pts = [(318 + 39 * math.cos(math.radians(a_)), 315 + 27 * math.sin(math.radians(a_)))
               for a_ in range(180, 361, 3)]
    dline(arr, arc_pts, T0, density=0.95, width=2)
    arc_in = [(318 + 35.5 * math.cos(math.radians(a_)), 315 + 23.5 * math.sin(math.radians(a_)))
              for a_ in range(180, 361, 4)]
    dline(arr, arc_in, T1, density=0.55)
    # 拱洞内水面：略提亮 + 几道暖色倒影
    dither_veil(arr, np.where(arch, 0.22, 0.0).astype(np.float32), T0, BT8)
    _water_reflect(arr, 318, 318, 340, G1, 8, 261, 0.55)
    _water_reflect(arr, 304, 320, 340, R2, 5, 262, 0.5)
    _water_reflect(arr, 334, 321, 342, R3, 5, 263, 0.45)
    # 拱顶石
    rect(arr, 315, 288, 322, 294, T0)
    set_px(arr, 318, 289, G1)
    set_px(arr, 317, 291, G0)
    set_px(arr, 319, 291, G0)

    # 栏杆 + 望柱
    rail_pts = [(x, btop(x) - 7) for x in range(xL + 2, xR - 1, 2)]
    dline(arr, rail_pts, T1, density=0.95)
    dline(arr, [(x, y + 1) for x, y in rail_pts], T0, density=0.45)
    posts = [164, 196, 228, 260, 288, 318, 348, 378, 410, 440, 474]
    for i, px_ in enumerate(posts):
        yt = int(round(btop(px_)))
        rect(arr, px_ - 1, yt - 10, px_ + 2, yt + 4, K1)
        set_px(arr, px_, yt - 11, G0)
        set_px(arr, px_, yt - 12, G1 if i in (1, 8) else T2)
        if i in (1, 8):
            rect(arr, px_ - 2, yt - 15, px_ + 3, yt - 12, T0)
    # 桥面中点的栏板装饰（菱形）
    set_px(arr, 318, int(btop(318)) - 6, G1)
    set_px(arr, 317, int(btop(318)) - 5, G0)
    set_px(arr, 319, int(btop(318)) - 5, G0)
    set_px(arr, 318, int(btop(318)) - 4, G0)
    # 桥头灯笼（挂于望柱）
    _lantern(arr, 196, int(round(btop(196))) - 18, 0.72, glow=True, glow_r=13, glow_s=0.5)
    _lantern(arr, 410, int(round(btop(410))) - 18, 0.72, glow=True, glow_r=13, glow_s=0.5)

    # 11) 河岸
    polygon(arr, [(0, 298), (160, 298), (166, 312), (0, 318)], K1)
    polygon(arr, [(476, 298), (640, 298), (640, 318), (470, 312)], K1)
    dline(arr, [(0, 298), (160, 298)], T0, density=0.7)
    dline(arr, [(476, 298), (640, 298)], T0, density=0.7)
    for rx in range(0, 160, 19):
        rect(arr, rx, 298, rx + 8, 300, K2)
    for rx in range(476, 640, 21):
        rect(arr, rx, 298, rx + 9, 300, K2)

    # 11b) 街边小灯笼与岸边薄雾
    _lantern(arr, 300, 260, 0.5, glow=True, glow_r=9, glow_s=0.42)
    _lantern(arr, 342, 262, 0.5, glow=True, glow_r=9, glow_s=0.42)
    _lantern(arr, 262, 264, 0.45, glow=True, glow_r=8, glow_s=0.36)
    fog_band(arr, 296, 326, T0, 0.13, seed=236, cells=(8, 1), profile="sine")
    _water_reflect(arr, 300, 322, 348, G1, 4, 266, 0.45)
    _water_reflect(arr, 342, 322, 346, G1, 4, 267, 0.45)

    # 12) 前景：岸边芦苇、小船、右上枫枝
    # 小船（左侧岸下，暗影里）
    polygon(arr, [(52, 334), (58, 329), (128, 329), (140, 337), (120, 341), (66, 341)], K0)
    polygon(arr, [(74, 329), (82, 316), (106, 316), (115, 329)], K1)
    dline(arr, [(74, 329), (82, 316), (106, 316), (115, 329)], T0, density=0.6)
    line(arr, [(103, 316), (104, 300)], _WOOD0, 1)
    _lantern(arr, 106, 304, 0.55, glow=True, glow_r=11, glow_s=0.5)
    _water_reflect(arr, 107, 340, 358, R2, 4, 271, 0.5)

    # 芦苇（左下）
    rngr = np.random.default_rng(281)
    for i in range(34):
        rx = int(rngr.integers(0, 70)); rh = int(rngr.integers(18, 55)); ry = 360
        c = T0 if i % 3 else T1
        sway = int(rngr.integers(-5, 5))
        line(arr, [(rx, ry), (rx + sway // 2, ry - rh // 2), (rx + sway, ry - rh)], c, 1)
        if i % 4 == 0:
            line(arr, [(rx + sway, ry - rh), (rx + sway + 4, ry - rh + 7)], T1, 1)

    # 右上枫枝
    c1 = [(640, 4), (614, 16), (592, 26), (572, 40), (556, 52)]
    br = make_mask(lambda d: d.polygon(_ribbon_polygon(c1, [16, 13, 10, 7, 3]), fill=255))
    apply_mask(arr, br, _WOOD0)
    arr[rim_mask(br, "top") & (BT4 < 0.6)] = A(T0)
    arr[rim_mask(br, "top") & (BT4 < 0.22)] = A(G0)
    for bxc, byc, sd in [(612, 16, 1), (592, 24, 2), (573, 38, 3), (557, 51, 4),
                          (604, 34, 5), (580, 50, 6), (598, 50, 7), (563, 32, 8)]:
        rngl = np.random.default_rng(300 + sd)
        for k in range(6):
            lx = bxc + int(rngl.integers(-10, 11)); ly = byc + int(rngl.integers(-8, 9))
            cc = [R1, R2, R2, R3, G0][int(rngl.integers(0, 5))]
            _maple_leaf(arr, lx, ly, float(rngl.integers(3, 5)), cc, R1 if cc != R1 else K2)
            if rngl.random() < 0.3:
                set_px(arr, lx + 2, ly + 2, R1)

    # 13) 光尘 / 萤火
    rngp = np.random.default_rng(291)
    for i in range(30):
        gx = int(rngp.integers(240, 640)); gy = int(rngp.integers(180, 320))
        c = [G1, G2, R3, F1][int(rngp.integers(0, 4))]
        set_px(arr, gx, gy, c)

    # 14) 左侧深色 UI 区 + 顶带
    wgt = (1 - smoothstep(40, 185, xx)) * 0.86
    wgt = np.maximum(wgt, (1 - smoothstep(35, 105, yy)) * 0.35)
    wgt = np.maximum(wgt, smoothstep(332, 360, yy) * 0.35)
    dither_veil(arr, wgt, K0, BT8)

    return arr


# ============================================================================
# 场景 03 · hero_select —— 三命格 · 问心台（剑 / 药葫芦 / 太极 三座石碑）
# ============================================================================
HERO_PALETTE = [
    K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F1, G0, G1, G2,
    J0, J1, J2, P0, P1, P2,
]


def _blossom(arr, x, y, s=2, c=O1, c2=O0, core=R2):
    """梅瓣：s>=3 画五瓣团花，s<=2 画小花点。"""
    x, y = int(round(x)), int(round(y))
    if s >= 3:
        for a in range(5):
            ang = -math.pi / 2 + a * 2 * math.pi / 5
            px = x + int(round(math.cos(ang) * (s - 0.6)))
            py = y + int(round(math.sin(ang) * (s - 0.6)))
            rect(arr, px - 1, py - 1, px + 1, py + 1, c if a % 2 == 0 else c2)
            set_px(arr, px, py, c2 if a % 2 == 0 else c)
        rect(arr, x - 1, y - 1, x + 2, y + 2, core)
        set_px(arr, x, y, G2)
        set_px(arr, x - 1, y - 1, c2)
    else:
        for dx, dy in [(0, -s), (s, -1), (1, s), (-1, s), (-s, -1)]:
            set_px(arr, x + dx, y + dy, c)
        set_px(arr, x, y, core)
        set_px(arr, x + 1, y + 1, c2)


def _crane(arr, x, y, s=1.0, body=O2, shade=O0):
    """飞鹤剪影（向右上飞）。"""
    x, y = int(round(x)), int(round(y))
    # 双翼：上扬的弧
    line(arr, [(x, y), (x - int(9 * s), y - int(7 * s)), (x - int(16 * s), y - int(6 * s))], body, 1)
    line(arr, [(x - int(9 * s), y - int(7 * s)), (x - int(13 * s), y - int(11 * s))], shade, 1)
    line(arr, [(x, y), (x + int(2 * s), y - int(9 * s)), (x - int(2 * s), y - int(15 * s))], shade, 1)
    # 身体
    ellipse(arr, x, y, int(round(4 * s)), int(round(2.4 * s)), body)
    # 长颈与头
    line(arr, [(x + 3 * s, y - 1), (x + 8 * s, y - 4 * s), (x + 12 * s, y - 5 * s)], body, 1)
    set_px(arr, x + int(round(13 * s)), y - int(round(5 * s)), R3)
    # 长腿
    line(arr, [(x - 2 * s, y + 2), (x - 9 * s, y + 5 * s)], shade, 1)
    line(arr, [(x - 1 * s, y + 2), (x - 7 * s, y + 6 * s)], shade, 1)


def _stele_icon(arr, ix, iy, kind):
    """石碑卦龛里的三命格标记。"""
    if kind == "sword":
        # 背后的残月弧
        for a in range(115, 246, 3):
            ax = ix + 17 * math.cos(math.radians(a))
            ay = iy + 19 * math.sin(math.radians(a))
            set_px(arr, int(round(ax)), int(round(ay)), J1 if a % 2 else J2)
        # 剑
        polygon(arr, [(ix - 2, iy - 15), (ix + 2, iy - 15), (ix + 2, iy + 7),
                      (ix, iy + 17), (ix - 2, iy + 7)], O2)
        dline(arr, [(ix - 1, iy - 12), (ix - 1, iy + 6)], O1, 0.9)
        line(arr, [(ix + 2, iy - 14), (ix + 2, iy + 7)], J2, 1)
        # 剑格 + 剑柄 + 剑首
        rect(arr, ix - 8, iy - 18, ix + 8, iy - 15, G1)
        set_px(arr, ix - 9, iy - 19, G2)
        set_px(arr, ix + 8, iy - 19, G2)
        rect(arr, ix - 1, iy - 27, ix + 2, iy - 18, J1)
        set_px(arr, ix, iy - 26, J2)
        ellipse(arr, ix, iy - 29, 2, 2, G1)
        set_px(arr, ix - 1, iy - 30, G2)
        # 两只小雁
        for gx, gy in [(ix - 11, iy - 4), (ix - 13, iy + 4), (ix + 10, iy + 12)]:
            line(arr, [(gx - 3, gy - 1), (gx, gy + 1), (gx + 3, gy - 2)], J2, 1)
    elif kind == "gourd":
        # 青鸞药葫芦
        halo(arr, ix, iy, 23, J0, 0.55, 2.0)
        ellipse(arr, ix, iy + 8, 10, 10, J1)
        ellipse(arr, ix, iy - 5, 6, 7, J1)
        rect(arr, ix - 2, iy - 15, ix + 3, iy - 9, J1)
        # 亮面
        ellipse(arr, ix - 3, iy + 5, 5, 5, J2)
        ellipse(arr, ix - 2, iy - 7, 3, 2, J2)
        set_px(arr, ix - 5, iy + 3, O2)
        set_px(arr, ix - 4, iy - 8, O2)
        # 葫芦口 + 红绳 + 药草
        rect(arr, ix - 3, iy - 18, ix + 4, iy - 15, G0)
        line(arr, [(ix - 3, iy - 13), (ix + 4, iy - 13)], R2, 1)
        line(arr, [(ix + 4, iy - 13), (ix + 7, iy - 11), (ix + 8, iy - 7)], R2, 1)
        set_px(arr, ix + 8, iy - 6, R3)
        line(arr, [(ix, iy - 18), (ix - 2, iy - 22), (ix + 2, iy - 25)], J2, 1)
        line(arr, [(ix - 1, iy - 21), (ix - 6, iy - 23)], J2, 1)
        # 药草荧光点
        for gx, gy in [(ix - 14, iy - 4), (ix + 12, iy + 8), (ix + 10, iy - 10), (ix - 12, iy + 13)]:
            set_px(arr, gx, gy, O2)
    else:  # taiji
        yy, xx = np.mgrid[iy - 24:iy + 25, ix - 24:ix + 25]
        r = 16.0
        d = np.sqrt((xx - ix) ** 2 + (yy - iy) ** 2)
        disk = d <= r
        top = ((xx - ix) ** 2 + (yy - (iy - r / 2)) ** 2) <= (r / 2) ** 2
        bot = ((xx - ix) ** 2 + (yy - (iy + r / 2)) ** 2) <= (r / 2) ** 2
        light = (xx < ix)
        light = light ^ top ^ bot
        sub = arr[iy - 24:iy + 25, ix - 24:ix + 25]
        sub[disk & light] = A(G2)
        sub[disk & ~light] = A(K1)
        # 鱼眼
        eye_t = ((xx - ix) ** 2 + (yy - (iy - 8)) ** 2) <= 7
        eye_b = ((xx - ix) ** 2 + (yy - (iy + 8)) ** 2) <= 7
        sub[(eye_t | eye_b) & disk & light] = A(K1)
        sub[(eye_t | eye_b) & disk & ~light] = A(G2)
        # 外环
        ring = (d > r) & (d <= r + 2.4)
        sub[ring] = A(G1)
        sub[(d > r + 1.2) & (d <= r + 2.4) & (yy < iy) & (BT4[iy - 24:iy + 25, ix - 24:ix + 25] < 0.5)] = A(G2)
        # 八卦短划（八向）
        for k in range(8):
            a = k * math.pi / 4
            for rr in (20, 22):
                gx = int(round(ix + math.cos(a) * rr)); gy = int(round(iy + math.sin(a) * rr))
                if 0 <= gx < W and 0 <= gy < H:
                    arr[gy, gx] = A(G1)
                    if k % 2 == 0:
                        arr[min(H - 1, gy + 1), gx] = A(G0)
        # 金光
        for gx, gy in [(ix - 17, iy - 17), (ix + 17, iy + 14), (ix + 15, iy - 19)]:
            set_px(arr, gx, gy, G2)


def _stele(arr, cx, top, base, hw, kind):
    glowc = {"sword": J1, "gourd": J1, "taiji": G1}[kind]
    # 碑身（弧顶）
    slab = [(cx - hw - 2, base), (cx - hw, top + 17), (cx - hw + 4, top + 7), (cx - hw + 13, top + 2),
            (cx - 8, top - 1), (cx - 3, top - 6), (cx, top - 8), (cx + 3, top - 6), (cx + 8, top - 1),
            (cx + hw - 13, top + 2), (cx + hw - 4, top + 7), (cx + hw, top + 17), (cx + hw + 2, base)]
    polygon(arr, slab, K2)
    # 受光边：右侧 + 顶
    dline(arr, [(cx + hw + 2, base), (cx + hw, top + 17), (cx + hw - 4, top + 7), (cx + hw - 13, top + 2),
                (cx + 8, top - 1), (cx + 3, top - 6), (cx, top - 8)], T0, 0.8)
    dline(arr, [(cx - hw + 4, top + 8), (cx - hw + 13, top + 3), (cx - 8, top), (cx - 2, top - 5)], T1, 0.6)
    dline(arr, [(cx - hw - 1, base - 2), (cx - hw, top + 19)], K1, 0.8)
    # 碑额横带
    dline(arr, [(cx - hw + 6, top + 17), (cx + hw - 6, top + 17)], T0, 0.55)
    set_px(arr, cx, top - 11, G0)
    set_px(arr, cx, top - 12, G1)
    # 石面碎裂 / 风化
    for pts in [
        [(cx - hw + 6, top + 22), (cx - hw + 11, top + 28), (cx - hw + 8, top + 36)],
        [(cx + hw - 7, top + 8), (cx + hw - 9, top + 17), (cx + hw - 5, top + 24)],
        [(cx + 3, base - 22), (cx - 3, base - 14), (cx + 1, base - 5)],
        [(cx - hw + 5, base - 36), (cx - hw + 9, base - 30)],
    ]:
        dline(arr, pts, T0, 0.45)
    # 内框阴刻线
    dline(arr, [(cx - hw + 5, base - 6), (cx - hw + 5, top + 20), (cx - hw + 10, top + 12)], T0, 0.5)
    dline(arr, [(cx + hw - 5, base - 6), (cx + hw - 5, top + 20), (cx + hw - 10, top + 12)], T1, 0.5)

    iy = top + 52
    # 龛
    yy, xx = np.mgrid[iy - 24:iy + 25, cx - 24:cx + 25]
    dd = np.sqrt((xx - cx) ** 2 + (yy - iy) ** 2)
    niche = dd <= 22
    sub = arr[iy - 24:iy + 25, cx - 24:cx + 25]
    sub[niche] = A(K1)
    sub[(dd > 20) & (dd <= 22)] = A(T0)
    sub[(dd > 21.2) & (dd <= 22) & (BT4[iy - 24:iy + 25, cx - 24:cx + 25] < 0.5)] = A(glowc)
    # 龛内微光（抖动）
    halo(arr, cx, iy, 30, glowc, 0.28, 2.0)
    # 阴刻小云纹（龛上方）
    for sx in (-1, 1):
        line(arr, [(cx + sx * 8, top + 17), (cx + sx * 11, top + 14), (cx + sx * 14, top + 15), (cx + sx * 13, top + 19)], T0, 1)
    _stele_icon(arr, cx, iy, kind)
    # 龛下小字位置 → 改成菱形印记（无文字）
    set_px(arr, cx, iy + 31, glowc)
    set_px(arr, cx - 1, iy + 32, G0)
    set_px(arr, cx + 1, iy + 32, G0)

    # 台座
    rect(arr, cx - hw - 5, base, cx + hw + 5, base + 10, K1)
    rect(arr, cx - hw - 10, base + 10, cx + hw + 10, base + 15, K1)
    dline(arr, [(cx - hw - 5, base), (cx + hw + 5, base)], T0, 0.85)
    dline(arr, [(cx - hw - 10, base + 10), (cx + hw + 10, base + 10)], T0, 0.8)
    dline(arr, [(cx - hw - 10, base + 15), (cx + hw + 10, base + 15)], G0, 0.35)
    for sx in (-1, 1):
        line(arr, [(cx + sx * (hw + 3), base + 2), (cx + sx * (hw + 3), base + 9)], T1, 1)
    # 苔点 / 幽光
    rngl = np.random.default_rng(cx)
    for k in range(6):
        set_px(arr, cx + int(rngl.integers(-hw, hw)), base + int(rngl.integers(0, 12)),
               J0 if k % 2 else T0)
    for k in range(4):
        gx = cx + int(rngl.integers(-hw - 6, hw + 7)); gy = base - int(rngl.integers(2, 20))
        set_px(arr, gx, gy, glowc if k % 2 else G0)


def make_hero_select(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)

    # 1) 夜空 + 淡月
    ramp_rows(arr, [(0, K0), (50, K1), (140, K2), (222, T0), (290, T1)], gamma=1.05, bayer=BT8)
    halo(arr, 320, 92, 190, T0, 0.45, 1.8)
    halo(arr, 320, 92, 118, G0, 0.42, 1.8)
    halo(arr, 320, 92, 68, G1, 0.33, 1.9)
    stars(arr, 74, 401, xr=(0, 640), yr=(0, 230), colors=[T2, T1, O0],
          avoid=[(320, 92, 58), (70, 45, 42), (575, 45, 42)], plus_frac=0.1)
    stars(arr, 14, 402, xr=(60, 580), yr=(0, 170), colors=[O1, O2],
          avoid=[(320, 92, 58), (70, 45, 42), (575, 45, 42)], plus_frac=0.35)
    _draw_moon(arr, 320, 92, 39, "pale", seed=413)
    # 月面加一点金边
    yy0, xx0 = np.mgrid[0:H, 0:W]
    ang0 = np.arctan2(yy0 - 92, xx0 - 320)
    rim0 = (np.hypot(xx0 - 320, yy0 - 92) <= 41) & (np.hypot(xx0 - 320, yy0 - 92) > 37) & (ang0 > -2.4) & (ang0 < 0.0)
    arr[rim0 & (BT4 < 0.55)] = A(G2)

    fog_band(arr, 96, 148, K1, 0.50, seed=431, x0=220, x1=470, cells=(5, 2), profile="sine")
    fog_band(arr, 112, 140, K2, 0.36, seed=432, x0=250, x1=450, cells=(4, 1), profile="sine")
    fog_band(arr, 150, 230, K1, 0.28, seed=433, x0=180, x1=640, cells=(5, 1), profile="sine")

    # 2) 仙鹤
    _crane(arr, 238, 74, 1.0, O2, O0)
    _crane(arr, 262, 94, 0.75, O1, O0)
    _crane(arr, 401, 84, 0.85, O2, O1)

    # 3) 远山
    h_far = ridge_heights(W, [(66, 30, 110, 1.9), (188, 34, 90, 2.0), (320, 44, 110, 2.0),
                              (452, 32, 90, 2.0), (588, 36, 100, 1.9)], seed=441, jag=1.6)
    draw_ridge(arr, 262, h_far, T0, rim_color=T1, facing="right", rim_density=0.55)
    fog_band(arr, 236, 276, T1, 0.32, seed=442, cells=(8, 2))
    h_mid = ridge_heights(W, [(30, 26, 90, 1.9), (122, 22, 70, 1.9), (210, 28, 70, 2.0),
                              (430, 25, 70, 2.0), (530, 22, 60, 1.9), (630, 24, 70, 1.9)], seed=443, jag=1.8)
    draw_ridge(arr, 278, h_mid, K2, rim_color=T0, facing="right", rim_density=0.55)
    fog_band(arr, 262, 300, T0, 0.42, seed=444, cells=(8, 2))

    # 4) 云海 / 平台栏杆（横贯中景，低对比）
    fog_band(arr, 268, 302, T0, 0.36, seed=445, x0=0, x1=640, cells=(7, 2), profile="sine")
    for i in range(0, 11):
        px_ = 14 + i * 62
        rect(arr, px_ - 2, 279, px_ + 3, 300, K1)
        rect(arr, px_ - 4, 276, px_ + 5, 280, K1)
        set_px(arr, px_ - 4, 276, T1)
        set_px(arr, px_, 275, T0)
        set_px(arr, px_, 274, G0 if i % 3 == 0 else T2)
    dline(arr, [(0, 282), (640, 282)], T0, 0.65)
    dline(arr, [(0, 283), (640, 283)], K1, 0.9)
    dline(arr, [(0, 294), (640, 294)], T0, 0.45)
    # 栏杆花格（细竖条）
    for gx in range(6, 640, 9):
        dline(arr, [(gx, 284), (gx, 293)], T0, 0.42)

    # 5) 石台地面（透视石板 + 同心命纹）
    ramp_rows(arr, [(300, K1), (330, K2), (360, K0)], y0=300, gamma=1.0, bayer=BT8)
    dline(arr, [(0, 300), (640, 300)], T0, 0.7)
    for xb in range(-60, 700, 54):
        dline(arr, [(320 + (xb - 320) * 0.22, 300), (xb, 360)], T0, 0.32)
    for i, yy_ in enumerate((308, 318, 331, 347)):
        for x in range(0, 640, 6):
            if BT4[yy_, x] < 0.5:
                arr[yy_, x] = A(T0 if i < 2 else K2)
    # 圆环
    for rx, ry, c, dens in [(250, 26, T0, 0.55), (168, 17, T0, 0.4), (88, 8, G0, 0.5)]:
        pts = [(320 + rx * math.cos(math.radians(a)), 331 + ry * math.sin(math.radians(a)))
               for a in range(0, 361, 3)]
        dline(arr, pts, c, dens)

    # 6) 三座石碑
    _stele(arr, 150, 176, 302, 25, "sword")
    _stele(arr, 320, 161, 302, 27, "gourd")
    _stele(arr, 490, 176, 302, 25, "taiji")

    # 6a) 玄门符纸（右侧碑旁漂浮）
    for (tx_, ty_, tw_) in [(523, 222, 6), (462, 244, 5), (531, 262, 5), (448, 225, 4)]:
        polygon(arr, [(tx_, ty_), (tx_ + tw_, ty_ - 1), (tx_ + tw_, ty_ + 9), (tx_, ty_ + 10)], O1)
        dline(arr, [(tx_, ty_), (tx_ + tw_, ty_ - 1), (tx_ + tw_, ty_ + 9), (tx_, ty_ + 10), (tx_, ty_)], G0, 0.8)
        line(arr, [(tx_ + 2, ty_ + 2), (tx_ + tw_ - 2, ty_ + 2)], R2, 1)
        line(arr, [(tx_ + 3, ty_ + 4), (tx_ + tw_ - 2, ty_ + 4), (tx_ + 2, ty_ + 6), (tx_ + tw_ - 2, ty_ + 6)], R1, 1)
        set_px(arr, tx_ + tw_ // 2, ty_ + 8, R2)
        halo(arr, tx_ + tw_ // 2, ty_ + 5, 11, G0, 0.30, 2.0)

    # 6b) 三缕命气：从石碑顶端升起的抖动细烟
    for (sx, sc) in [(150, J1), (320, J1), (490, G1)]:
        for k in range(26):
            t = k / 25.0
            px_ = int(round(sx + 5 * math.sin(t * 7.5 + sx) * (0.3 + t)))
            py_ = int(round(168 - t * 54 - (0 if sx != 320 else 16)))
            if 0 <= py_ < H and BT4[py_, max(0, min(W - 1, px_))] < 0.45:
                arr[py_, max(0, min(W - 1, px_))] = A(sc)

    # 6c) 中央香炉
    line(arr, [(320 - 10, 328), (320 - 12, 346)], K1, 2)
    line(arr, [(320 + 10, 328), (320 + 12, 346)], K1, 2)
    line(arr, [(320, 330), (320, 344)], K1, 2)
    polygon(arr, [(305, 327), (335, 327), (332, 338), (326, 342), (314, 342), (308, 338)], T0)
    rect(arr, 303, 325, 337, 328, T1)
    rect(arr, 308, 329, 332, 331, G0)
    for gx in (314, 320, 326):
        set_px(arr, gx, 326, R3)
        set_px(arr, gx, 325, F1)
    halo(arr, 320, 326, 24, G0, 0.4, 2.0)
    dline(arr, [(320, 324), (317, 316), (322, 308), (318, 298), (323, 288)], T0, 0.4)
    dline(arr, [(318, 322), (323, 314), (319, 306), (322, 297)], T0, 0.25)

    # 7) 左右梅枝（前景框）
    for side in (-1, 1):
        if side < 0:
            c = [(0, 22), (30, 30), (55, 45), (78, 48), (104, 63), (124, 68)]
        else:
            c = [(640, 14), (612, 24), (590, 40), (566, 44), (544, 59), (522, 62)]
        widths = [12, 10, 8, 7, 5, 2]
        br = make_mask(lambda d, c=c, w=widths: d.polygon(_ribbon_polygon(c, w), fill=255))
        apply_mask(arr, br, K1)
        arr[rim_mask(br, "top") & (BT4 < 0.75)] = A(T0)
        arr[rim_mask(br, "top") & (BT4 < 0.25)] = A(T1)
        arr[rim_mask(br, "bottom") & (BT4 < 0.5)] = A(K0)
        # 细枝
        br2c = [(60, 45), (78, 30), (96, 26)] if side < 0 else [(590, 40), (606, 58), (620, 66)]
        br2 = make_mask(lambda d, c=br2c: d.polygon(_ribbon_polygon(c, [4, 4, 2]), fill=255))
        apply_mask(arr, br2, K1)
        arr[rim_mask(br2, "top") & (BT4 < 0.6)] = A(T0)
        # 梅花（沿枝摆放的五瓣团花）
        if side < 0:
            blossoms = [(24, 30, 3), (44, 39, 3), (66, 47, 3), (82, 54, 2), (99, 59, 3),
                        (115, 67, 3), (73, 30, 3), (90, 25, 2), (59, 55, 2), (105, 47, 2),
                        (87, 43, 2), (37, 44, 2)]
        else:
            blossoms = [(616, 24, 3), (598, 33, 3), (579, 43, 3), (560, 51, 2), (545, 59, 3),
                        (530, 62, 3), (606, 49, 3), (590, 59, 2), (617, 60, 2), (566, 35, 2),
                        (549, 45, 2), (624, 40, 2)]
        for (bx_, by_, bs_) in blossoms:
            _blossom(arr, bx_, by_, bs_, O1 if bs_ == 3 else O2, O0, R2 if bx_ % 3 else G1)
        # 花苞
        for (bx_, by_) in ([(52, 50), (96, 68), (34, 32)] if side < 0 else [(586, 46), (540, 64), (612, 16)]):
            set_px(arr, bx_, by_, R2)
            set_px(arr, bx_ + 1, by_, O1)
            set_px(arr, bx_ + 1, by_ - 1, O1)

    # 8) 低处雾、落花、萤火
    fog_band(arr, 306, 360, T1, 0.26, seed=461, cells=(8, 2), profile="bottom")
    fog_band(arr, 326, 360, K1, 0.32, seed=462, cells=(8, 2))
    rngp = np.random.default_rng(471)
    for i in range(24):
        gx = int(rngp.integers(20, 620)); gy = int(rngp.integers(215, 340))
        c = [J2, G1, G2, O1][int(rngp.integers(0, 4))]
        set_px(arr, gx, gy, c)
    for i in range(12):
        gx = int(rngp.integers(30, 610)); gy = int(rngp.integers(290, 356))
        set_px(arr, gx, gy, O1 if i % 2 else O0)

    # 9) 暗角 + 顶部 UI 安全区
    wgt = (1 - smoothstep(35, 120, xx0)) * 0.62
    wgt = np.maximum(wgt, smoothstep(605, 650, xx0) * 0.62)
    wgt = np.maximum(wgt, (1 - smoothstep(28, 88, yy0)) * 0.46)
    wgt = np.maximum(wgt, smoothstep(346, 360, yy0) * 0.30)
    dither_veil(arr, wgt.astype(np.float32), K0, BT8)

    return arr


# ============================================================================
# 场景 04 · battle_bamboo —— 月夜竹林（中景留白，两侧竹影夹道）
# ============================================================================
BAMBOO_PALETTE = [K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F1, G0, G1, G2, J0, J1, J2]


def _bamboo_leaf(arr, x, y, ang, length, color, hi=None):
    dx, dy = math.cos(ang), math.sin(ang)
    nx, ny = -dy, dx
    x1, y1 = x + dx * length, y + dy * length
    xm, ym = x + dx * length * 0.42, y + dy * length * 0.42
    w = max(1.0, length * 0.13)
    polygon(arr, [(x, y), (xm + nx * w, ym + ny * w), (x1, y1), (xm - nx * w, ym - ny * w)], color)
    if hi is not None:
        dline(arr, [(x, y), (x1, y1)], hi, 0.55)


def _leaf_fan(arr, x, y, side, n, seed, length=13.0, colors=(T0, T1), spread=1.15):
    rng = np.random.default_rng(seed)
    for k in range(n):
        if side >= 0:
            ang = rng.uniform(-0.55, spread)
        else:
            ang = math.pi - rng.uniform(-0.55, spread)
        ll = length * rng.uniform(0.6, 1.25)
        _bamboo_leaf(arr, x + rng.uniform(-2, 2), y + rng.uniform(-2, 2), ang, ll,
                     colors[int(rng.integers(0, len(colors)))],
                     None)


def _bamboo_stalk(arr, x, y_top, y_bot, w, c=K1, hi=T0, hi2=T1, lean=0.0, seed=0,
                  node_step=27.0, leaves=True, leaf_side=0, leaf_len=14.0, leaf_cols=(T0, T1)):
    rng = np.random.default_rng(seed)
    bend = rng.uniform(-2.5, 2.5)
    yy0 = max(0, int(y_top)); yy1 = min(H, int(y_bot))
    for y in range(yy0, yy1):
        t = (y - y_top) / max(1.0, y_bot - y_top)
        cx = x + lean * t + bend * math.sin(t * math.pi)
        ww = max(1, int(round(w * (0.70 + 0.30 * t))))
        x0 = int(round(cx - ww / 2.0)); x1 = x0 + ww
        rect(arr, x0, y, x1, y + 1, c)
        if ww >= 3:
            rect(arr, x0, y, min(x1, x0 + max(1, ww // 3)), y + 1, hi)
            rect(arr, max(x0, x1 - 1), y, x1, y + 1, K0)
        if ww >= 5 and (y % 4) == 0:
            set_px(arr, x0 + ww // 3 + 1, y, hi2)
    # 竹节
    node_ys = []
    yy = int(y_top + node_step * 0.65)
    while yy < y_bot - 4:
        t = (yy - y_top) / max(1.0, y_bot - y_top)
        cx = x + lean * t + bend * math.sin(t * math.pi)
        ww = max(1, int(round(w * (0.70 + 0.30 * t))))
        x0 = int(round(cx - ww / 2.0)); x1 = x0 + ww + 1
        rect(arr, x0 - 1, yy - 1, x1 + 1, yy + 1, hi)
        rect(arr, x0, yy + 1, x1 + 1, yy + 3, K0)
        if ww >= 3:
            set_px(arr, x0, yy - 1, hi2)
        node_ys.append((cx, yy, ww))
        yy += int(node_step * rng.uniform(0.85, 1.2))
    # 侧枝 + 叶
    if leaves:
        for i, (cx, yy, ww) in enumerate(node_ys):
            if i % 2 == 0 and i < len(node_ys) - 1:
                sd = leaf_side if leaf_side != 0 else rng.choice([-1, 1])
                bl = 10 + i * 1.5
                ex = cx + sd * bl
                ey = yy - 5 - i * 2
                line(arr, [(cx, yy), (cx + sd * bl * 0.55, yy - 3), (ex, ey)], hi2 if ww > 3 else hi, 1)
                _leaf_fan(arr, ex, ey, sd, 3 + (i + seed) % 3, seed * 17 + i * 5,
                          length=leaf_len, colors=leaf_cols)


def _bamboo_far(arr, n, seed, xr=(0, W), ybase=290, c=T0, hi=T1, hmin=150, hmax=240):
    rng = np.random.default_rng(seed)
    for i in range(n):
        bx = int(rng.integers(xr[0], xr[1]))
        w = int(rng.choice([1, 1, 2]))
        yy0 = ybase - int(rng.integers(hmin, hmax))
        t = (0.5 + 0.5 * rng.random())
        for y in range(yy0, ybase):
            xx_ = bx + int(round(1.5 * math.sin(y * 0.02 + i)))
            rect(arr, xx_, y, xx_ + w, y + 1, c if (y // 5 + i) % 3 else hi)
            if y % 28 == 0 and w == 2:
                rect(arr, xx_ - 1, y, xx_ + w + 1, y + 1, hi)
        if i % 2 == 0:
            _leaf_fan(arr, bx + 1, yy0 + int(rng.integers(15, 50)), rng.choice([-1, 1]), 2,
                      seed * 31 + i, length=9.0, colors=(c, hi))


def _bamboo_cluster(arr, xs, seed, side, y_top=0, y_bot=300, wbase=6.0):
    rng = np.random.default_rng(seed)
    for i, bx in enumerate(xs):
        w = wbase * rng.uniform(0.65, 1.25)
        _bamboo_stalk(arr, bx, y_top - rng.uniform(0, 20), y_bot, w,
                      c=K1, hi=T0, hi2=T1, lean=rng.uniform(-8, 8),
                      seed=seed + i * 11, node_step=rng.uniform(24, 32),
                      leaves=True, leaf_side=side, leaf_len=rng.uniform(12, 19),
                      leaf_cols=(T0, T1, T1, J0))


def make_battle_bamboo(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]

    # 1) 夜空 + 残月
    ramp_rows(arr, [(0, K0), (50, K1), (140, K2), (225, T0), (290, T1)], gamma=1.0, bayer=BT8)
    mx, my, mr = 338, 68, 33
    halo(arr, mx, my, 160, T0, 0.50, 1.8)
    halo(arr, mx, my, 92, J0, 0.34, 1.9)
    halo(arr, mx, my, 56, O0, 0.22, 2.0)
    stars(arr, 44, 601, xr=(120, 560), yr=(0, 190), colors=[T2, T1, O0], avoid=[(mx, my, 42)], plus_frac=0.1)
    stars(arr, 10, 602, xr=(200, 470), yr=(0, 200), colors=[O1, O2], avoid=[(mx, my, 44)], plus_frac=0.4)

    d1 = np.hypot(xx - mx, yy - my)
    d2 = np.hypot(xx - (mx + 14), yy - (my - 5))
    cres = (d1 <= mr) & ~(d2 <= mr * 0.86)
    arr[cres] = A(O2)
    arr[cres & (yy > my + 7) & (BT4 < 0.55)] = A(O1)
    arr[cres & (d1 > mr - 2) & (xx < mx) & (yy < my + 12)] = A(G2)

    # 2) 远竹林（只在两侧，中间留空；淡入雾中）
    _bamboo_far(arr, 10, 611, xr=(0, 200), ybase=292, c=K2, hi=T0, hmin=70, hmax=145)
    _bamboo_far(arr, 10, 612, xr=(460, 640), ybase=292, c=K2, hi=T0, hmin=70, hmax=145)
    fog_band(arr, 200, 292, T0, 0.38, seed=613, x0=0, x1=230, cells=(4, 3), profile="sine")
    fog_band(arr, 200, 292, T0, 0.38, seed=614, x0=430, x1=640, cells=(4, 3), profile="sine")
    _bamboo_far(arr, 7, 615, xr=(0, 165), ybase=300, c=T0, hi=T1, hmin=80, hmax=160)
    _bamboo_far(arr, 7, 616, xr=(500, 640), ybase=300, c=T0, hi=T1, hmin=80, hmax=160)
    # 一两竿极淡的远竹探进中景
    _bamboo_far(arr, 2, 617, xr=(214, 250), ybase=298, c=K2, hi=T0, hmin=50, hmax=110)
    _bamboo_far(arr, 2, 618, xr=(402, 440), ybase=298, c=K2, hi=T0, hmin=50, hmax=110)
    fog_band(arr, 200, 292, T0, 0.28, seed=619, cells=(6, 2), profile="sine")

    # 3) 月下薄云
    fog_band(arr, 94, 140, K1, 0.46, seed=521, x0=230, x1=480, cells=(5, 2), profile="sine")
    fog_band(arr, 106, 132, K2, 0.32, seed=522, x0=250, x1=450, cells=(4, 1), profile="sine")
    fog_band(arr, 156, 225, T0, 0.22, seed=523, x0=150, x1=520, cells=(6, 2), profile="sine")

    # 4) 中景两侧竹丛（夹出中央空地）
    for i, bx in enumerate([198, 476]):
        _bamboo_stalk(arr, bx, 76, 296, 4.0, c=K2, hi=T0, hi2=T1, lean=(3 if i else -3), seed=530 + i,
                      node_step=25, leaves=True, leaf_side=(1 if i == 0 else -1), leaf_len=12,
                      leaf_cols=(T0, T1))
    _bamboo_cluster(arr, [30, 55, 81, 110, 137], 541, -1, y_top=-10, y_bot=302, wbase=6.5)
    _bamboo_cluster(arr, [504, 531, 560, 589, 617], 551, 1, y_top=-10, y_bot=302, wbase=7.0)

    # 5) 中央空地：地坪 + 月下光潭
    ramp_rows(arr, [(286, K1), (312, K2), (344, K1), (360, K0)], y0=286, gamma=1.0, bayer=BT8)
    pool = np.clip(1 - (((xx - 330) / 200.0) ** 2 + ((yy - 323) / 34.0) ** 2), 0, 1)
    dither_veil(arr, np.clip(pool * 0.5, 0, 1), T0, BT8)
    dither_veil(arr, np.clip(pool * 0.24 - 0.05, 0, 1), T1, BT4)
    # 浅石径
    polygon(arr, [(292, 290), (366, 290), (438, 360), (222, 360)], K2)
    dline(arr, [(292, 290), (222, 360)], T0, 0.35)
    dline(arr, [(366, 290), (438, 360)], T0, 0.35)
    for i in range(4):
        yy_ = 304 + i * 14
        xl = 290 - i * 16; xr = 368 + i * 17
        dline(arr, [(xl, yy_), (xr, yy_)], T0, 0.30)
        dline(arr, [(int((xl + xr) / 2) - 5, yy_), (int((xl + xr) / 2) + 7, yy_)], G0, 0.28)
    # 草簇、落竹叶（主要分布于边缘）
    rngg = np.random.default_rng(561)
    for i in range(80):
        gx = int(rngg.integers(0, 640)); gy = int(rngg.integers(292, 359))
        edge = min(1.0, min(gx, 639 - gx) / 150.0)
        if rngg.random() > 0.22 + edge * 0.78:
            continue
        c = T0 if i % 3 else T1
        hl = int(rngg.integers(2, 7))
        line(arr, [(gx, gy), (gx + int(rngg.integers(-2, 3)), gy - hl)], c, 1)
    for i in range(30):
        gx = int(rngg.integers(0, 640)); gy = int(rngg.integers(295, 357))
        ang = rngg.uniform(-0.9, 0.9)
        c = [T1, T0, J0, G0][int(rngg.integers(0, 4))]
        _bamboo_leaf(arr, gx, gy, ang, rngg.uniform(4, 9), c, None)
    for gx, gy, gw in [(244, 336, 8), (250, 347, 5), (397, 344, 9), (384, 335, 5), (310, 352, 4)]:
        rect(arr, gx, gy, gx + gw, gy + 2, T0)
        rect(arr, gx + 1, gy - 1, gx + gw - 1, gy + 1, K2)
        set_px(arr, gx + 1, gy, T1)

    # 6) 前景粗竹（贴边剪影）
    _bamboo_stalk(arr, 8, -10, 360, 16, c=K0, hi=K1, hi2=T0, lean=6, seed=571, node_step=41, leaves=False)
    _bamboo_stalk(arr, 40, -10, 360, 10, c=K1, hi=T0, hi2=T1, lean=3, seed=572, node_step=37, leaves=True,
                  leaf_side=-1, leaf_len=18, leaf_cols=(T0, K1))
    _bamboo_stalk(arr, 633, -10, 360, 15, c=K0, hi=K1, hi2=T0, lean=-6, seed=573, node_step=42, leaves=False)
    _bamboo_stalk(arr, 607, -10, 360, 9, c=K1, hi=T0, hi2=T1, lean=-4, seed=574, node_step=36, leaves=True,
                  leaf_side=1, leaf_len=18, leaf_cols=(T0, K1))

    # 7) 顶部垂叶冠（大叶簇，框住月亮）
    for (fx, fy, sd, n, ln, sd_) in [(127, 36, 1, 8, 23, 581), (160, 78, 1, 6, 20, 582),
                                      (182, 118, 1, 4, 17, 583), (94, 14, 1, 6, 20, 584),
                                      (514, 38, -1, 8, 23, 585), (486, 82, -1, 6, 20, 586),
                                      (456, 116, -1, 4, 17, 587), (554, 16, -1, 6, 20, 588)]:
        _leaf_fan(arr, fx, fy, sd, n, sd_, length=ln, colors=(T0, T1, J0, K2), spread=0.9)
        line(arr, [(fx - sd * 26, fy - 6), (fx, fy)], T0, 1)
        line(arr, [(fx - sd * 12, fy - 6), (fx - sd * 8, fy - 15)], T1, 1)

    # 8) 一盏竹灯（左侧）与石灯（右侧）
    _lantern(arr, 118, 132, 1.0, glow=True, glow_r=20, glow_s=0.55)
    line(arr, [(118, 118), (118, 104)], K1, 1)
    line(arr, [(118, 104), (126, 99)], T0, 1)
    # 右侧石灯
    px_, py_ = 548, 283
    rect(arr, px_ - 9, py_ - 10, px_ + 10, py_ - 2, K1)
    rect(arr, px_ - 14, py_ - 3, px_ + 14, py_ + 3, K1)
    rect(arr, px_ - 4, py_ - 24, px_ + 5, py_ - 10, K1)
    rect(arr, px_ - 8, py_ - 18, px_ + 8, py_ - 10, K1)
    rect(arr, px_ - 2, py_ - 17, px_ + 3, py_ - 12, G1)
    set_px(arr, px_, py_ - 15, G2)
    draw_roof(arr, px_, py_ - 30, 17, 6, 8, tip=4, fill=K1, rim_l=T0, rim_r=G0, density=0.7)
    halo(arr, px_, py_ - 15, 30, G0, 0.36, 2.0)
    polygon(arr, [(px_ - 16, py_ + 3), (px_ + 16, py_ + 3), (px_ + 20, py_ + 12), (px_ - 20, py_ + 12)], K1)
    dline(arr, [(px_ - 14, py_ + 3), (px_ + 14, py_ + 3)], T0, 0.7)

    # 9) 萤火 / 光尘
    rngf = np.random.default_rng(591)
    for i in range(34):
        if i < 22:
            gx = int(rngf.integers(0, 190)) if i % 2 else int(rngf.integers(450, 640))
        else:
            gx = int(rngf.integers(190, 450))
        gy = int(rngf.integers(185, 335))
        c = [J2, G2, G1, O1][int(rngf.integers(0, 4))]
        set_px(arr, gx, gy, c)
        if i % 6 == 0:
            halo(arr, gx, gy, 6, J1, 0.35, 2.0)
            set_px(arr, gx, gy, O2)

    # 10) 薄雾 + 中央安全区轻压暗
    fog_band(arr, 292, 360, K1, 0.20, seed=595, cells=(8, 2), profile="bottom")
    wgt = np.clip(1 - np.abs(xx - 320) / 240.0, 0, 1) * 0.16
    wgt = np.maximum(wgt, (1 - smoothstep(70, 0, xx)) * 0.35)
    wgt = np.maximum(wgt, smoothstep(570, 640, xx) * 0.35)
    wgt = np.maximum(wgt, smoothstep(337, 360, yy) * 0.35)
    dither_veil(arr, wgt.astype(np.float32), K0, BT8)

    return arr


# ============================================================================
# 场景 05 · battle_temple —— 月夜古寺（右侧殿宇灯火，左侧老松，中庭留白）
# ============================================================================
TEMPLE_PALETTE = [
    K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F1, G0, G1, G2,
    J0, J1, J2, _WOOD0, _WOOD1,
]


def make_battle_temple(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]

    # 1) 夜空 + 满月
    ramp_rows(arr, [(0, K0), (40, K1), (120, K2), (212, T0), (270, T1)], gamma=1.0, bayer=BT8)
    mx, my, mr = 262, 80, 42
    halo(arr, mx, my, 170, T0, 0.48, 1.8)
    halo(arr, mx, my, 104, G0, 0.42, 1.8)
    halo(arr, mx, my, 64, O0, 0.26, 2.0)
    stars(arr, 54, 701, xr=(0, 640), yr=(0, 210), colors=[T2, T1, O0], avoid=[(mx, my, 52)], plus_frac=0.1)
    stars(arr, 12, 702, xr=(40, 420), yr=(0, 170), colors=[O1, O2], avoid=[(mx, my, 52)], plus_frac=0.35)
    _draw_moon(arr, mx, my, mr, "pale", seed=711)
    # 暖金亮缘
    angm = np.arctan2(yy - my, xx - mx)
    dm = np.hypot(xx - mx, yy - my)
    rim_ = (dm <= mr + 1.5) & (dm > mr - 2.0) & (angm > -2.4) & (angm < 0.1)
    arr[rim_ & (BT4 < 0.5)] = A(G2)

    # 2) 云气
    fog_band(arr, 96, 148, K1, 0.50, seed=712, x0=170, x1=390, cells=(5, 2), profile="sine")
    fog_band(arr, 116, 146, K2, 0.34, seed=713, x0=200, x1=370, cells=(4, 1), profile="sine")
    fog_band(arr, 158, 228, K1, 0.28, seed=714, x0=120, x1=600, cells=(6, 2), profile="sine")

    # 2b) 飞鹤
    _crane(arr, 322, 128, 0.72, O1, O0)
    _crane(arr, 352, 112, 0.55, O1, T1)
    _crane(arr, 198, 152, 0.5, O0, T1)

    # 3) 远山
    h_far = ridge_heights(W, [(60, 34, 110, 1.9), (178, 26, 80, 1.9), (300, 30, 100, 2.0),
                              (430, 24, 80, 1.9), (560, 30, 90, 2.0)], seed=721, jag=1.6)
    draw_ridge(arr, 248, h_far, T0, rim_color=T1, facing="right", rim_density=0.55)
    fog_band(arr, 224, 270, T1, 0.30, seed=722, cells=(8, 2))
    h_mid = ridge_heights(W, [(20, 26, 90, 1.9), (130, 20, 80, 1.9), (245, 22, 80, 2.0),
                              (368, 18, 70, 1.9), (500, 20, 70, 2.0), (620, 22, 70, 1.9)], seed=723, jag=1.8)
    draw_ridge(arr, 270, h_mid, K2, rim_color=T0, facing="right", rim_density=0.55)

    # 4) 中景薄雾与檐下远景
    fog_band(arr, 250, 296, T0, 0.36, seed=724, x0=0, x1=640, cells=(8, 2), profile="sine")

    # 5) 远塔（右侧边缘，五层）
    tx = 592
    rect(arr, tx - 1, 30, tx + 2, 46, K1)
    line(arr, [(tx, 24), (tx, 40)], G0, 1)
    set_px(arr, tx, 21, G1)
    set_px(arr, tx, 20, G2)
    halo(arr, tx, 24, 14, G0, 0.4, 2.0)
    tiers = [(48, 15, 6, 6, 56, 68), (68, 20, 7, 8, 77, 92),
             (91, 25, 8, 10, 102, 119), (118, 31, 9, 13, 131, 150),
             (148, 38, 10, 16, 162, 182)]
    for (yr, hw, rise, rw, by0, by1) in tiers:
        polygon(arr, [(tx - hw + 8, by0), (tx + hw - 8, by0), (tx + hw - 6, by1), (tx - hw + 6, by1)], K1)
        draw_roof(arr, tx, yr, hw, rise, rw, tip=4, fill=K1, rim_l=T0, rim_r=G0, density=0.8)
    polygon(arr, [(tx - 28, 178), (tx + 28, 178), (tx + 32, 250), (tx - 32, 250)], K1)
    _lit_window(arr, tx - 4, 184, 6, 8, G0, G1, glow=True)
    _lit_window(arr, tx - 22, 196, 4, 6, R2, G1, glow=True)
    _lit_window(arr, tx + 16, 196, 4, 6, R2, G1, glow=True)
    for (yy2, ww) in [(62, 3), (82, 4), (109, 5), (139, 5)]:
        _lit_window(arr, tx - ww // 2, yy2, ww, 4, G0, G1, glow=True)

    # 6) 大雄宝殿（重檐，右侧主体）
    cxh = 520
    # 上层墙体
    polygon(arr, [(441, 158), (599, 158), (599, 190), (441, 190)], K2)
    for wx in (450, 478, 510, 542, 574):
        _lit_window(arr, wx, 162, 14, 16, G0, G1, glow=(wx in (510, 542)))
    # 檐下斗拱：连续小方块
    for k in range(0, 156, 8):
        rect(arr, 444 + k, 158, 448 + k, 162, _WOOD1)
    draw_roof(arr, cxh, 126, 101, 30, 45, tip=9, fill=K1, rim_l=T0, rim_r=G0,
              density=0.85, ridge_color=G0)
    # 脊上宝饰 + 鸱吻卷尾
    line(arr, [(cxh - 30, 125), (cxh - 30, 118)], G0, 2)
    line(arr, [(cxh - 48, 126), (cxh - 54, 121), (cxh - 56, 115)], G0, 2)
    line(arr, [(cxh + 48, 126), (cxh + 54, 121), (cxh + 56, 115)], G0, 2)
    set_px(arr, cxh - 56, 114, G1)
    set_px(arr, cxh + 56, 114, G1)
    line(arr, [(cxh + 30, 125), (cxh + 30, 118)], G0, 2)
    polygon(arr, [(cxh - 5, 118), (cxh, 110), (cxh + 5, 118)], G1)
    set_px(arr, cxh, 109, G2)
    # 下层墙体
    polygon(arr, [(416, 212), (624, 212), (624, 258), (416, 258)], K2)
    # 红柱
    for px_ in (416, 480, 486, 552, 558, 624):
        rect(arr, px_ - 2, 212, px_ + 3, 258, R1)
        dline(arr, [(px_ - 2, 214), (px_ - 2, 256)], R2, 0.8)
        set_px(arr, px_ - 2, 213, G0)
    # 门洞（暖光）
    rect(arr, 501, 220, 541, 258, _WOOD0)
    polygon(arr, [(505, 258), (505, 232), (509, 224), (521, 220), (533, 224), (537, 232), (537, 258)], G1)
    rect(arr, 509, 229, 533, 258, G2)
    line(arr, [(521, 223), (521, 258)], G0, 1)
    line(arr, [(507, 236), (507, 258)], G0, 1)
    line(arr, [(535, 236), (535, 258)], G0, 1)
    halo(arr, 521, 248, 42, G0, 0.45, 2.0)
    # 匾额（纯纹样，无文字）
    rect(arr, 506, 208, 536, 220, _WOOD0)
    rect(arr, 508, 210, 534, 218, _WOOD1)
    line(arr, [(508, 210), (534, 210)], G1, 1)
    polygon(arr, [(521, 212), (526, 214), (521, 216), (516, 214)], G1)
    set_px(arr, 521, 214, R3)
    # 侧窗
    _lit_window(arr, 438, 222, 22, 20, G0, G1, glow=True)
    _lit_window(arr, 582, 222, 22, 20, G0, G1, glow=True)
    # 斗拱带
    for k in range(0, 204, 9):
        rect(arr, 420 + k, 212, 425 + k, 217, _WOOD1)
    draw_roof(arr, cxh, 190, 116, 24, 54, tip=10, fill=K1, rim_l=T0, rim_r=G0,
              density=0.85, ridge_color=G0)
    # 檐角风铃
    for fx_, fy_ in [(403, 214), (637, 214)]:
        line(arr, [(fx_, fy_), (fx_, fy_ + 5)], G0, 1)
        set_px(arr, fx_, fy_ + 6, G1)
    # 灯笼：檐下四盏 + 灯下光
    _lantern(arr, 424, 225, 1.0, glow=True, glow_r=19, glow_s=0.55)
    _lantern(arr, 616, 225, 1.0, glow=True, glow_r=19, glow_s=0.55)
    _lantern(arr, 470, 226, 0.8, glow=True, glow_r=14, glow_s=0.45)
    _lantern(arr, 572, 226, 0.8, glow=True, glow_r=14, glow_s=0.45)
    _lantern(arr, 470, 171, 0.7, glow=True, glow_r=12, glow_s=0.42)
    _lantern(arr, 566, 171, 0.7, glow=True, glow_r=12, glow_s=0.42)
    # 长幡（无字布条）
    for bx_ in (499, 535):
        rect(arr, bx_, 163, bx_ + 5, 187, R1)
        rect(arr, bx_, 163, bx_ + 2, 187, R2)
        dline(arr, [(bx_ + 2, 164), (bx_ + 4, 182)], G0, 0.6)
        line(arr, [(bx_, 187), (bx_ + 2, 192)], R2, 1)
        set_px(arr, bx_ + 2, 186, G1)

    # 7) 石阶（殿前）
    for i, (y0_, y1_, xw) in enumerate([(258, 270, 66), (270, 280, 76), (280, 290, 86)]):
        polygon(arr, [(cxh - xw, y0_), (cxh + xw, y0_), (cxh + xw - 4, y1_), (cxh - xw + 4, y1_)], K1 if i % 2 else K2)
        dline(arr, [(cxh - xw, y0_), (cxh + xw, y0_)], T0, 0.85)
        dline(arr, [(cxh - xw + 4, y1_), (cxh + xw - 4, y1_)], K0, 0.8)
    for k in range(-3, 4):
        dline(arr, [(cxh + k * 22, 258), (cxh + k * 25, 290)], K0, 0.6)

    # 8) 中庭地面（石板、八卦圆纹、青苔）
    ramp_rows(arr, [(288, K1), (315, K2), (342, K1), (360, K0)], y0=288, gamma=1.0, bayer=BT8)
    dline(arr, [(0, 288), (640, 288)], T0, 0.6)
    # 透视石板线
    for k in range(-6, 7):
        xb = 320 + k * 62
        dline(arr, [(320 + (xb - 320) * 0.18, 288), (xb, 360)], T0, 0.28)
    for i, yy_ in enumerate((298, 313, 331, 349)):
        for x in range(0, 640, 5):
            if BT4[yy_, x] < 0.42:
                arr[yy_, x] = A(T0 if i < 2 else K2)
    # 八卦圆纹（非常克制）
    for rr_, ry_, dens in [(196, 30, 0.36), (150, 22, 0.28), (76, 12, 0.32)]:
        pts = [(320 + rr_ * math.cos(math.radians(a_)), 330 + ry_ * math.sin(math.radians(a_)))
               for a_ in range(0, 361, 3)]
        dline(arr, pts, T0, dens)
    for a_ in range(0, 360, 45):
        x1_ = 320 + 76 * math.cos(math.radians(a_)); y1_ = 330 + 12 * math.sin(math.radians(a_))
        x2_ = 320 + 150 * math.cos(math.radians(a_)); y2_ = 330 + 22 * math.sin(math.radians(a_))
        dline(arr, [(x1_, y1_), (x2_, y2_)], T0, 0.22)
    # 青苔斑
    moss = value_noise(W, H, 14, 8, 731)
    mm = (yy > 290) & (moss > 0.68) & (BT8 < 0.28)
    arr[mm] = A(J0)
    mm2 = (yy > 290) & (moss > 0.74) & (BT8 < 0.18)
    arr[mm2] = A(J1)
    # 月光洒在庭院上（抖动光池）
    pool = np.clip(1 - (((xx - 330) / 190.0) ** 2 + ((yy - 322) / 36.0) ** 2), 0, 1)
    dither_veil(arr, np.clip(pool * 0.36, 0, 1), T0, BT8)

    # 8b) 石阶（重画于庭院之上：踏面提亮、台阶线清晰）
    for i, (y0_, y1_, xw) in enumerate([(258, 270, 68), (270, 280, 78), (280, 292, 88), (292, 302, 96)]):
        pts_ = [(cxh - xw, y0_), (cxh + xw, y0_), (cxh + xw - 4, y1_), (cxh - xw + 4, y1_)]
        sm = make_mask(lambda d, pts_=pts_: d.polygon(pts_, fill=255))
        arr[sm] = A(K2)
        dither_veil(arr, np.where(sm, 0.32 + (0.08 if i == 0 else 0), 0.0).astype(np.float32), T0, BT8)
        dline(arr, [(cxh - xw, y0_), (cxh + xw, y0_)], T1, 0.9)
        dline(arr, [(cxh - xw + 4, y1_), (cxh + xw - 4, y1_)], K0, 0.8)
        for k in range(-4, 5):
            dline(arr, [(cxh + k * (xw / 4.6), y0_), (cxh + k * ((xw - 4) / 4.6), y1_)], K1, 0.7)
    # 自台阶向下的斜石道
    pathm = make_mask(lambda d: d.polygon([(482, 302), (558, 302), (592, 360), (448, 360)], fill=255))
    arr[pathm] = A(K2)
    dither_veil(arr, np.where(pathm, 0.22, 0.0).astype(np.float32), T0, BT8)
    dline(arr, [(482, 302), (448, 360)], T0, 0.55)
    dline(arr, [(558, 302), (592, 360)], T0, 0.55)
    for i in range(3):
        yy_ = 314 + i * 14
        xl_ = 486 - i * 9; xr_ = 554 + i * 11
        dline(arr, [(xl_, yy_), (xr_, yy_)], T0, 0.35)

    # 8c) 中央大香炉（前景底边，压住画面重心）
    cxx, cyy = 320, 342
    halo(arr, cxx, cyy - 8, 46, G0, 0.36, 2.0)
    for (lxx, lyy) in [(300, 343), (340, 343), (320, 346)]:
        line(arr, [(lxx, lyy), (lxx + (lxx - 320) // 5, 360)], K1, 4)
    bowlm = make_mask(lambda d: d.polygon([(290, 326), (350, 326), (344, 342), (336, 351), (304, 351), (296, 342)], fill=255))
    arr[bowlm] = A(T0)
    dither_veil(arr, np.where(bowlm & (yy > 334), 0.65, 0.0).astype(np.float32), K2, BT8)
    dither_veil(arr, np.where(bowlm & (yy < 333), 0.45, 0.0).astype(np.float32), T1, BT4)
    rect(arr, 286, 322, 354, 329, T0)
    rect(arr, 288, 323, 352, 326, G0)
    rect(arr, 291, 323, 348, 324, G1)
    dline(arr, [(288, 322), (352, 322)], G2, 0.55)
    # 炉身纹饰
    dline(arr, [(296, 335), (344, 335)], G1, 0.6)
    dline(arr, [(302, 340), (338, 340)], G0, 0.6)
    for gx in (308, 320, 332):
        set_px(arr, gx, 332, G1)
    polygon(arr, [(320, 328), (326, 332), (320, 336), (314, 332)], G1)
    set_px(arr, 320, 331, R3)
    # 炉耳
    line(arr, [(284, 322), (280, 316), (286, 312)], G1, 2)
    line(arr, [(356, 322), (360, 316), (354, 312)], G1, 2)
    # 炉腿受光
    dline(arr, [(300, 346), (295, 359)], T0, 0.8)
    dline(arr, [(340, 346), (345, 359)], T0, 0.8)
    dline(arr, [(320, 350), (320, 359)], T0, 0.7)
    # 炉中香火与烟
    for gx in (308, 316, 324, 332):
        set_px(arr, gx, 321, R3 if gx % 8 else F1)
        set_px(arr, gx, 320, G1)
    for k in range(24):
        t = k / 23.0
        px_ = int(round(320 + 9 * math.sin(t * 6.5 + 1.0) * t))
        py_ = int(round(318 - t * 46))
        if 0 <= py_ < H and BT4[py_, max(0, min(W - 1, px_))] < 0.55:
            arr[py_, max(0, min(W - 1, px_))] = A(T0)

    # 9) 左侧老松（粗干、虬枝、松针）
    trunk_c = [(18, 360), (30, 326), (40, 290), (52, 250), (50, 212), (58, 180), (68, 148), (72, 118)]
    trunk_w = [34, 30, 24, 20, 16, 13, 10, 5]
    tr = make_mask(lambda d: d.polygon(_ribbon_polygon(trunk_c, trunk_w), fill=255))
    apply_mask(arr, tr, K1)
    arr[rim_mask(tr, "left") & (BT4 < 0.6)] = A(T0)
    arr[rim_mask(tr, "left") & (BT4 < 0.25)] = A(T1)
    arr[rim_mask(tr, "right") & (BT4 < 0.5)] = A(K0)
    # 树皮纹
    for pts_ in [[(20, 350), (34, 306), (38, 280)], [(36, 276), (50, 240), (46, 220)],
                 [(56, 190), (60, 170), (64, 152)], [(12, 340), (24, 318), (30, 298)]]:
        dline(arr, pts_, K0, 0.8)
    # 虬枝
    branches = [
        ([(52, 230), (86, 219), (116, 207), (148, 201), (172, 194)], [12, 9, 7, 5, 2]),
        ([(60, 178), (94, 156), (124, 136), (154, 120), (178, 108)], [9, 7, 6, 4, 2]),
        ([(52, 208), (34, 176), (22, 148)], [6, 4, 2]),
        ([(70, 132), (92, 108), (108, 86)], [6, 4, 2]),
        ([(46, 262), (24, 250), (8, 238)], [8, 5, 2]),
    ]
    for cc, ww in branches:
        bm = make_mask(lambda d, cc=cc, ww=ww: d.polygon(_ribbon_polygon(cc, ww), fill=255))
        apply_mask(arr, bm, K1)
        arr[rim_mask(bm, "top") & (BT4 < 0.55)] = A(T0)
        arr[rim_mask(bm, "top") & (BT4 < 0.2)] = A(T1)
    # 松针簇（暗青为主，迎月一侧略亮）
    clusters = [(170, 194, 22, 1), (178, 108, 22, 2), (154, 120, 20, 3), (148, 201, 20, 4),
                (124, 136, 22, 5), (116, 207, 20, 6), (94, 156, 19, 7), (86, 219, 18, 8),
                (108, 86, 18, 9), (72, 118, 18, 10), (22, 148, 17, 11), (8, 238, 16, 12),
                (44, 172, 16, 13), (132, 112, 17, 14), (160, 214, 18, 15)]
    for ccx, ccy, ll, sd_ in clusters:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 730, [T0, T0, T1, K2], density=0.7)
    for ccx, ccy, ll, sd_ in clusters[:8]:
        _pine_cluster(arr, ccx, ccy, ll * 0.8, sd_ + 800, [T1, T1, T2, G0],
                      angles=[(-160, 0.5), (-130, 0.7), (-100, 0.8), (-70, 0.7), (-40, 0.5)])

    # 10) 左侧石灯
    px_, py_ = 180, 276
    rect(arr, px_ - 8, py_ - 8, px_ + 9, py_ - 1, K1)
    rect(arr, px_ - 12, py_ - 2, px_ + 13, py_ + 3, K1)
    rect(arr, px_ - 3, py_ - 24, px_ + 4, py_ - 8, K1)
    rect(arr, px_ - 8, py_ - 18, px_ + 8, py_ - 9, K1)
    rect(arr, px_ - 2, py_ - 17, px_ + 3, py_ - 12, G1)
    set_px(arr, px_, py_ - 15, G2)
    draw_roof(arr, px_, py_ - 30, 16, 6, 7, tip=4, fill=K1, rim_l=T0, rim_r=G0, density=0.7)
    halo(arr, px_, py_ - 15, 30, G0, 0.36, 2.0)
    polygon(arr, [(px_ - 14, py_ + 3), (px_ + 15, py_ + 3), (px_ + 19, py_ + 11), (px_ - 18, py_ + 11)], K1)
    dline(arr, [(px_ - 12, py_ + 3), (px_ + 13, py_ + 3)], T0, 0.7)

    # 11) 飘落的枫叶 / 地上的落叶
    rngl = np.random.default_rng(741)
    for i in range(8):
        lx = int(rngl.integers(30, 610)); ly = int(rngl.integers(215, 328))
        _maple_leaf(arr, lx, ly, float(rngl.integers(3, 5)), [R1, R2, R2, G0][int(rngl.integers(0, 4))], R0)
    for i in range(22):
        lx = int(rngl.integers(10, 630)); ly = int(rngl.integers(295, 358))
        _maple_leaf(arr, lx, ly, float(rngl.integers(2, 3)), [R1, R1, R2, G0][int(rngl.integers(0, 4))], R0)

    # 12) 低雾、光尘
    fog_band(arr, 276, 330, T0, 0.24, seed=751, x0=0, x1=640, cells=(8, 2), profile="sine")
    rngp = np.random.default_rng(761)
    for i in range(22):
        gx = int(rngp.integers(24, 620)); gy = int(rngp.integers(190, 330))
        c = [G1, G2, R3, F1, O1][int(rngp.integers(0, 5))]
        set_px(arr, gx, gy, c)

    # 13) 前景暗角 + 中央安全区 + 顶带
    wgt = np.clip(1 - np.abs(xx - 320) / 250.0, 0, 1) * 0.13
    wgt = np.maximum(wgt, (1 - smoothstep(50, 0, xx)) * 0.5)
    wgt = np.maximum(wgt, smoothstep(600, 640, xx) * 0.3)
    wgt = np.maximum(wgt, (1 - smoothstep(24, 76, yy)) * 0.35)
    wgt = np.maximum(wgt, smoothstep(338, 360, yy) * 0.4)
    dither_veil(arr, wgt.astype(np.float32), K0, BT8)

    return arr


# ============================================================================
# 场景 06 · battle_cliff —— 云海山巅（断崖对峙平台、远峰、星河残月）
# ============================================================================
CLIFF_PALETTE = [K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F1, G0, G1, G2, J0, J1, J2, P0, P1]


def anchored_ridge(width, anchors, seed=0, jag=1.5):
    """用折线锚点 + 多尺度噪声画山脊（比孤立圆锥更自然）。"""
    xs = np.arange(width, dtype=np.float32)
    ax = [a[0] for a in anchors]
    ay = [a[1] for a in anchors]
    h = np.interp(xs, ax, ay).astype(np.float32)
    rng = np.random.default_rng(seed)
    coarse = np.repeat(rng.normal(0, 1, width // 5 + 2).astype(np.float32), 5)[:width]
    fine = rng.normal(0, 1, width).astype(np.float32)
    h = h + jag * (0.55 * coarse + 0.45 * fine)
    return np.maximum(h, 0).round().astype(np.int32)


def _cloud_puff(arr, cx, cy, rx, ry, color, density=0.5, seed=0, bayer=None):
    """云团：椭圆包络 x 低频噪声 x 有序抖色。"""
    if bayer is None:
        bayer = BT8
    x0 = max(0, int(cx - rx)); x1 = min(W, int(cx + rx) + 1)
    y0 = max(0, int(cy - ry)); y1 = min(H, int(cy + ry) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    hh, ww = y1 - y0, x1 - x0
    yy_, xx_ = np.mgrid[y0:y1, x0:x1]
    n = value_noise(ww, hh, max(2, ww // 26), max(1, hh // 10), seed)
    e = np.clip(1 - ((xx_ - cx) / rx) ** 2 - ((yy_ - cy) / ry) ** 2, 0, 1)
    w = (e ** 0.9) * (0.35 + 0.65 * n) * density
    m = w > bayer[y0:y1, x0:x1]
    sub = arr[y0:y1, x0:x1]
    sub[m] = A(color)


def make_battle_cliff(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]

    # 1) 夜空 + 星河
    ramp_rows(arr, [(0, K0), (40, K1), (112, K2), (185, T0), (250, T1), (300, K2)], gamma=1.0, bayer=BT8)
    band = np.exp(-(((yy - (252 - 0.56 * xx)) / 26.0) ** 2))
    n1 = value_noise(W, H, 7, 3, 801)
    dither_veil(arr, np.clip(band * (0.30 + 0.35 * n1), 0, 1).astype(np.float32), P0, BT8)
    dither_veil(arr, np.clip(band * 0.20 * n1, 0, 1).astype(np.float32), P1, BT8)
    dither_veil(arr, np.clip(band * 0.12 * (1 - n1), 0, 1).astype(np.float32), J0, BT8)
    stars(arr, 120, 802, xr=(0, 640), yr=(0, 230), colors=[T2, T1, O0], avoid=[(102, 62, 52)], plus_frac=0.14)
    stars(arr, 28, 803, xr=(20, 620), yr=(0, 200), colors=[O1, O2], avoid=[(102, 62, 52)], plus_frac=0.45)

    # 2) 残月（左上，冷金）
    mx, my, mr = 102, 62, 33
    halo(arr, mx, my, 170, T0, 0.5, 1.8)
    halo(arr, mx, my, 100, G0, 0.36, 1.9)
    halo(arr, mx, my, 54, O0, 0.22, 2.0)
    d1 = np.hypot(xx - mx, yy - my)
    d2 = np.hypot(xx - (mx + 15), yy - (my - 5))
    cres = (d1 <= mr) & ~(d2 <= mr * 0.85)
    arr[cres] = A(O2)
    arr[cres & (yy > my + 8) & (BT4 < 0.55)] = A(O1)
    arr[cres & (d1 > mr - 2.2) & (yy < my + 12)] = A(G2)
    fog_band(arr, 74, 118, K1, 0.5, seed=804, x0=30, x1=210, cells=(4, 2), profile="sine")
    fog_band(arr, 56, 88, K2, 0.3, seed=805, x0=50, x1=190, cells=(3, 1), profile="sine")

    # 3) 最远群峰（云海之上）
    h_far = anchored_ridge(W, [(0, 28), (18, 42), (36, 34), (54, 58), (72, 48), (90, 66), (108, 52),
                               (126, 74), (144, 60), (162, 46), (180, 62), (198, 52), (216, 70), (234, 56),
                               (252, 80), (270, 62), (288, 42), (306, 58), (324, 74), (342, 52), (360, 44),
                               (378, 62), (396, 48), (414, 72), (432, 56), (450, 78), (468, 58), (486, 44),
                               (504, 62), (522, 50), (540, 72), (558, 60), (576, 84), (594, 64), (612, 50),
                               (630, 66), (640, 58)], seed=811, jag=1.6)
    draw_ridge(arr, 286, h_far, T0, rim_color=T1, facing="right", rim_density=0.6)
    fog_band(arr, 244, 296, T1, 0.42, seed=812, cells=(8, 2))
    # 云海（多层云团）
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [
        (150, 290, 110, 20, T0, 0.62, 813), (330, 292, 100, 18, T0, 0.62, 814),
        (520, 292, 110, 20, T0, 0.62, 815), (240, 304, 120, 20, T1, 0.46, 816),
        (430, 302, 110, 18, T1, 0.46, 817), (70, 300, 80, 18, T1, 0.42, 818),
        (590, 302, 80, 18, T1, 0.42, 819), (340, 312, 80, 14, O0, 0.16, 809),
    ]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)
    fog_band(arr, 300, 350, T0, 0.4, seed=820, cells=(8, 2), profile="sine")

    # 4) 中景峭峰（深色）
    h_mid = anchored_ridge(W, [(0, 20), (20, 36), (40, 26), (60, 48), (80, 38), (100, 56), (118, 44),
                               (136, 60), (156, 46), (176, 34), (196, 50), (214, 40), (232, 52), (250, 42),
                               (268, 58), (286, 44), (304, 32), (322, 48), (340, 40), (358, 54), (376, 42),
                               (394, 30), (412, 46), (430, 52), (448, 38), (466, 54), (484, 42), (502, 58),
                               (520, 46), (538, 34), (556, 50), (574, 42), (592, 56), (610, 44), (628, 52),
                               (640, 44)], seed=821, jag=1.7)
    draw_ridge(arr, 322, h_mid, K2, rim_color=T1, facing="right", rim_density=0.55)
    # 峭壁上的一点松
    for px_ in (60, 136, 281, 434, 556):
        py_ = 322 - int(h_mid[px_]) + 2
        _pine_cluster(arr, px_, py_, 11, px_ + 900, [T0, T1, K1], density=0.7)
    fog_band(arr, 292, 350, T1, 0.28, seed=822, cells=(8, 2))
    # 云团再压一层
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [
        (170, 318, 130, 19, T0, 0.55, 823), (400, 320, 140, 19, T0, 0.55, 824),
        (570, 318, 100, 18, T0, 0.5, 825),
        (120, 326, 110, 15, T1, 0.5, 850), (310, 332, 130, 15, T1, 0.5, 851),
        (520, 328, 110, 15, T1, 0.46, 852), (230, 338, 90, 11, T2, 0.3, 853),
        (455, 339, 90, 11, T2, 0.3, 854), (370, 345, 70, 8, O0, 0.12, 855),
    ]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)
    # 云海亮云带（中央空隙，明确"云海"读感）
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [
        (200, 300, 86, 13, T1, 0.72, 861), (316, 302, 90, 14, T1, 0.68, 862),
        (436, 300, 86, 13, T1, 0.72, 863), (258, 291, 60, 10, T2, 0.42, 864),
        (382, 291, 60, 10, T2, 0.42, 865), (316, 310, 70, 8, O0, 0.16, 866),
    ]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)

    # 5) 左侧断崖（高峰）
    l_heights = anchored_ridge(186, [(0, 80), (8, 95), (16, 100), (24, 118), (32, 132), (40, 150), (48, 160),
                                     (56, 154), (64, 144), (72, 130), (80, 122), (88, 130), (96, 120), (104, 110),
                                     (112, 114), (120, 102), (128, 94), (136, 82), (144, 74), (152, 68), (160, 58),
                                     (168, 48), (176, 34), (182, 18), (186, 0)], seed=831, jag=2.0)
    draw_ridge(arr, 360, l_heights, K0, x0=0, rim_color=T0, facing="all", rim_density=0.5)
    # 受光岩面（用抖动 T0 轻描）
    for (pts_, w_) in [
        ([(4, 244), (30, 214), (52, 199), (72, 194)], 0.35),
        ([(42, 228), (64, 244), (78, 270), (70, 298)], 0.30),
        ([(88, 248), (104, 266), (116, 296), (112, 324)], 0.28),
        ([(124, 270), (140, 292), (144, 320)], 0.25),
        ([(0, 276), (20, 292), (30, 322)], 0.25),
    ]:
        sm = make_mask(lambda d, pts_=pts_: d.line([(int(x), int(y)) for x, y in pts_], fill=255, width=2))
        dither_veil(arr, np.where(sm, w_, 0).astype(np.float32), T0, BT8)
    for pts_ in [[(12, 250), (28, 270), (20, 292), (34, 318), (26, 344)],
                 [(56, 244), (70, 262), (62, 286), (76, 308), (70, 338)],
                 [(100, 240), (112, 258), (104, 284), (118, 304), (112, 332)],
                 [(132, 246), (141, 266), (136, 286), (146, 310)],
                 [(84, 298), (94, 320), (88, 344)]]:
        dline(arr, pts_, K1, 0.85)
        dline(arr, [(x + 1, y + 1) for x, y in pts_], T0, 0.28)
    # 崖顶草
    for gx in [4, 18, 30, 48, 66, 86, 104, 124, 142, 158]:
        gy = 360 - int(l_heights[min(gx, 185)])
        for k in range(3):
            dline(arr, [(gx + k * 2, gy), (gx + k * 2 + (k - 1), gy - 4 - k)], T0, 0.8)
    # 崖顶孤松（显眼一点）
    trunk_ = [(60, 196), (66, 180), (64, 164), (76, 152), (84, 142)]
    trm = make_mask(lambda d: d.polygon(_ribbon_polygon(trunk_, [8, 7, 6, 4, 2]), fill=255))
    apply_mask(arr, trm, K0)
    arr[rim_mask(trm, "top") & (BT4 < 0.55)] = A(T0)
    for ccx, ccy, ll, sd_ in [(84, 142, 20, 1), (72, 152, 18, 2), (62, 164, 18, 3), (94, 154, 16, 4), (50, 170, 15, 5), (108, 148, 15, 6)]:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 840, [T0, T1, K2, T1], density=0.7)
    for ccx, ccy, ll, sd_ in [(84, 142, 15, 1), (72, 152, 14, 4), (94, 154, 13, 3)]:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 860, [T1, T2, G0], angles=[(-160, 0.5), (-130, 0.7), (-100, 0.8), (-70, 0.6)])
    # 崖边石灯（暖光小点）
    lx_, ly_ = 127, 268
    rect(arr, lx_ - 7, ly_ - 6, lx_ + 8, ly_ + 1, K1)
    rect(arr, lx_ - 10, ly_ + 1, lx_ + 11, ly_ + 5, K1)
    rect(arr, lx_ - 2, ly_ - 18, lx_ + 3, ly_ - 5, K1)
    rect(arr, lx_ - 7, ly_ - 13, lx_ + 8, ly_ - 6, K1)
    rect(arr, lx_ - 2, ly_ - 13, lx_ + 3, ly_ - 9, G1)
    set_px(arr, lx_, ly_ - 12, G2)
    draw_roof(arr, lx_, ly_ - 23, 14, 5, 6, tip=3, fill=K1, rim_l=T0, rim_r=G0, density=0.7)
    halo(arr, lx_, ly_ - 11, 26, G0, 0.38, 2.0)

    # 6) 右侧巨岩尖峰 + 旗幡 + 松
    r_heights = anchored_ridge(178, [(0, 0), (8, 20), (16, 40), (24, 60), (32, 78), (40, 94), (48, 112),
                                     (56, 128), (64, 140), (72, 152), (80, 164), (88, 172), (96, 166), (104, 156),
                                     (112, 148), (120, 158), (128, 164), (136, 154), (144, 146), (152, 138),
                                     (160, 128), (168, 116), (178, 100)], seed=832, jag=2.0)
    draw_ridge(arr, 360, r_heights, K0, x0=462, rim_color=T0, facing="all", rim_density=0.5)
    for (pts_, w_) in [
        ([(480, 292), (500, 264), (516, 246)], 0.28),
        ([(530, 252), (548, 272), (558, 298)], 0.30),
        ([(574, 236), (590, 258), (600, 282)], 0.28),
        ([(606, 270), (620, 290), (628, 310)], 0.24),
    ]:
        sm = make_mask(lambda d, pts_=pts_: d.line([(int(x), int(y)) for x, y in pts_], fill=255, width=2))
        dither_veil(arr, np.where(sm, w_, 0).astype(np.float32), T0, BT8)
    for pts_ in [[(490, 262), (508, 280), (498, 302), (516, 326), (508, 348)],
                 [(530, 244), (546, 262), (538, 286), (554, 312), (548, 340)],
                 [(574, 254), (590, 276), (584, 300), (598, 324)],
                 [(606, 282), (618, 300), (612, 326)]]:
        dline(arr, pts_, K1, 0.85)
        dline(arr, [(x + 1, y + 1) for x, y in pts_], T0, 0.28)
    # 峰顶旗杆
    line(arr, [(586, 240), (586, 186)], K0, 3)
    polygon(arr, [(586, 190), (614, 195), (609, 202), (615, 210), (586, 207)], R1)
    polygon(arr, [(586, 190), (611, 194), (610, 197), (586, 196)], R2)
    line(arr, [(586, 190), (614, 195)], G0, 1)
    set_px(arr, 604, 200, G1)
    set_px(arr, 586, 184, G1)
    for ccx, ccy, ll, sd_ in [(586, 240, 20, 11), (576, 228, 17, 12), (596, 232, 17, 13), (560, 246, 16, 14), (604, 246, 15, 15), (548, 238, 14, 16)]:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 870, [T0, T1, K2, T1], density=0.7)
    for ccx, ccy, ll, sd_ in [(586, 240, 15, 11), (576, 228, 13, 12)]:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 880, [T1, T2, G0], angles=[(-160, 0.5), (-130, 0.7), (-100, 0.8), (-70, 0.6)])

    # 7) 对战场：中央石台
    deck_pts = [(0, 360), (0, 344), (44, 338), (96, 332), (160, 327), (228, 323), (320, 321),
                (412, 323), (480, 327), (544, 331), (596, 338), (640, 345), (640, 360)]
    polygon(arr, deck_pts, K1)
    dline(arr, deck_pts[1:-1], T1, 0.7)
    dline(arr, [(x, y + 1) for x, y in deck_pts[1:-1]], T0, 0.35)
    for (ovx, ovy, rxx, ryy) in [(320, 341, 286, 24), (320, 341, 212, 17), (320, 341, 128, 10)]:
        pts_ = [(ovx + rxx * math.cos(math.radians(a)), ovy + ryy * math.sin(math.radians(a)))
                for a in range(0, 361, 4)]
        dline(arr, pts_, T0, 0.4)
    for a in range(0, 360, 30):
        dline(arr, [(320 + 128 * math.cos(math.radians(a)), 341 + 10 * math.sin(math.radians(a))),
                    (320 + 286 * math.cos(math.radians(a)), 341 + 24 * math.sin(math.radians(a)))], T0, 0.28)
    for pts_ in [[(120, 345), (150, 341), (178, 349)], [(430, 339), (468, 347), (505, 342)],
                 [(232, 351), (270, 347), (300, 353)], [(346, 353), (388, 345), (404, 351)],
                 [(58, 351), (92, 347), (118, 355)]]:
        dline(arr, pts_, T0, 0.55)
    for k in range(12):
        a_ = k * math.pi / 6
        dline(arr, [(320 + 20 * math.cos(a_), 340 + 4 * math.sin(a_)),
                    (320 + 58 * math.cos(a_), 340 + 8 * math.sin(a_))], T0, 0.5)
    dline(arr, [(300, 340), (340, 340)], G0, 0.28)
    rng3 = np.random.default_rng(833)
    for i in range(46):
        gx = int(rng3.integers(0, 640)); gy = int(rng3.integers(336, 359))
        if 180 < gx < 460 and rng3.random() < 0.62:
            continue
        dline(arr, [(gx, gy), (gx + int(rng3.integers(-2, 3)), gy - int(rng3.integers(2, 6)))], T0, 0.65)
    for i in range(8):
        gx = int(rng3.integers(5, 635)); gy = int(rng3.integers(333, 354))
        col = [G0, R2, T1][int(rng3.integers(0, 3))]
        _bamboo_leaf(arr, gx, gy, rng3.uniform(-0.6, 0.6), rng3.uniform(4, 7), col, None)

    # 8) 前景暗岩压角
    polygon(arr, [(0, 360), (0, 343), (22, 338), (44, 343), (62, 349), (86, 356), (104, 360)], K0)
    dline(arr, [(0, 343), (22, 338), (44, 343), (62, 349), (86, 356)], T0, 0.55)
    polygon(arr, [(640, 360), (640, 345), (618, 340), (596, 345), (574, 352), (554, 360)], K0)
    dline(arr, [(640, 345), (618, 340), (596, 345), (574, 352), (554, 360)], T0, 0.55)

    # 9) 飞鹤 / 雁阵 / 光尘
    _crane(arr, 300, 126, 0.78, O1, O0)
    _crane(arr, 334, 112, 0.6, O1, T1)
    _crane(arr, 246, 156, 0.55, O0, T1)
    for (gx, gy) in [(392, 132), (410, 124), (428, 136), (445, 128), (330, 159), (348, 152), (366, 164)]:
        _geese(arr, gx, gy, color=T2)
    rngp = np.random.default_rng(841)
    for i in range(34):
        gx = int(rngp.integers(0, 640)); gy = int(rngp.integers(120, 330))
        c = [G1, G2, O1, T2][int(rngp.integers(0, 4))]
        set_px(arr, gx, gy, c)

    # 10) 云雾收尾 + 暗角 + 安全区
    fog_band(arr, 304, 360, T1, 0.20, seed=842, cells=(8, 2), profile="sine")
    wgt = np.clip(1 - np.abs(xx - 320) / 260.0, 0, 1) * 0.12
    wgt = np.maximum(wgt, (1 - smoothstep(30, 0, xx)) * 0.25)
    wgt = np.maximum(wgt, smoothstep(610, 640, xx) * 0.25)
    wgt = np.maximum(wgt, (1 - smoothstep(20, 80, yy)) * 0.38)
    wgt = np.maximum(wgt, smoothstep(342, 360, yy) * 0.35)
    dither_veil(arr, wgt.astype(np.float32), K0, BT8)

    return arr


# ============================================================================
# 场景 07 · alchemy —— 百草丹房（室内丹炉暖光，左侧与中央暗区留给面板）
# ============================================================================
ALCHEMY_PALETTE = [
    K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F0, F1, G0, G1, G2,
    J0, J1, J2, _WOOD0, _WOOD1, "#3a2b24",
]


def make_alchemy(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]

    # 1) 室内暗墙：上方木梁，下方土墙，整体极暗（给左侧面板留空间）
    ramp_rows(arr, [(0, K0), (26, K1), (120, K2), (230, K1), (300, K0), (360, K0)], gamma=1.0, bayer=BT8)
    # 墙面木纹 / 土墙斑驳（低对比）
    wn = value_noise(W, H, 10, 12, 901)
    dither_veil(arr, np.clip((wn - 0.62) * 1.4, 0, 1).astype(np.float32) * 0.8, K2, BT8)
    # 横梁（顶部）
    rect(arr, 0, 18, 640, 32, _WOOD0)
    dline(arr, [(0, 18), (640, 18)], _WOOD1, 0.8)
    dline(arr, [(0, 26), (640, 26)], _WOOD1, 0.35)
    dline(arr, [(0, 33), (640, 33)], K0, 0.9)
    for bx_ in (56, 196, 388, 590):
        rect(arr, bx_ - 7, 8, bx_ + 8, 46, _WOOD0)
        rect(arr, bx_ - 7, 8, bx_ - 4, 46, _WOOD1)
        set_px(arr, bx_ - 5, 20, G0)
        set_px(arr, bx_ + 2, 38, G0)
    # 右上角垂挂的药草束
    for (hx_, hy_, hn_) in [(430, 34, 4), (470, 34, 3), (506, 34, 4), (540, 34, 3), (574, 34, 4), (608, 34, 3)]:
        rng = np.random.default_rng(910 + hx_)
        line(arr, [(hx_, 30), (hx_, 40)], G0, 1)
        for k in range(hn_):
            lx_ = hx_ + int(rng.integers(-6, 7)); ly_ = 40 + int(rng.integers(0, 6))
            dline(arr, [(hx_, 38), (lx_, ly_ + 14), (lx_ + int(rng.integers(-3, 4)), ly_ + 26)], J0 if k % 2 else J1, 0.85)
            _bamboo_leaf(arr, lx_, ly_ + 18, rng.uniform(0.4, 2.4), rng.uniform(6, 10), J0 if k % 2 else J1, None)
        set_px(arr, hx_, 38, G1)
    # 一条悬挂的干辣椒/药串（朱砂点）
    for i in range(8):
        set_px(arr, 390 + i * 2, 42 + i * 3, R2 if i % 2 else R1)
        set_px(arr, 391 + i * 2, 43 + i * 3, R2)

    # 2) 左侧圆窗（透出月色竹影）
    wx_, wy_, wr = 108, 130, 46
    halo(arr, wx_, wy_, 90, T0, 0.25, 2.0)
    dd = np.hypot(xx - wx_, yy - wy_)
    winm = dd <= wr
    arr[winm] = A(K2)
    # 窗外夜空
    for y_ in range(wy_ - wr, wy_ + wr + 1):
        for x_ in range(wx_ - wr, wx_ + wr + 1):
            if dd[y_, x_] <= wr - 5:
                t_ = np.clip((y_ - (wy_ - wr)) / (2 * wr), 0, 1)
                arr[y_, x_] = A(K1 if t_ < 0.35 else (K2 if t_ < 0.62 else T0))
    # 窗外月
    md = np.hypot(xx - (wx_ + 14), yy - (wy_ - 14)) <= 15
    arr[md & (dd <= wr - 6)] = A(O1)
    arr[md & (dd <= wr - 6) & (BT8 < 0.4)] = A(O2)
    # 窗外竹影
    for bx_ in (wx_ - 20, wx_ - 4, wx_ + 26):
        for y_ in range(wy_ - 36, wy_ + 36):
            if dd[y_, bx_ + int(2 * math.sin(y_ * 0.1))] <= wr - 6:
                arr[y_, bx_ + int(2 * math.sin(y_ * 0.1))] = A(K1)
                arr[y_, bx_ + 1 + int(2 * math.sin(y_ * 0.1))] = A(K1)
    for lx_, ly_, ang_ in [(wx_ - 12, wy_ - 4, 0.5), (wx_ + 22, wy_ - 8, 2.7), (wx_ + 20, wy_ + 12, 0.6)]:
        _bamboo_leaf(arr, lx_, ly_, ang_, 11, K1, None)
    # 窗框（木格）
    for i in range(-2, 3):
        x_ = wx_ + i * 15
        dline(arr, [(x_, wy_ - int(math.sqrt(max(0, wr * wr - (i * 15) ** 2)))),
                    (x_, wy_ + int(math.sqrt(max(0, wr * wr - (i * 15) ** 2))))], _WOOD0, 0.85)
        y_ = wy_ + i * 15
        dline(arr, [(wx_ - int(math.sqrt(max(0, wr * wr - (i * 15) ** 2))), y_),
                    (wx_ + int(math.sqrt(max(0, wr * wr - (i * 15) ** 2))), y_)], _WOOD0, 0.85)
    for a_ in range(0, 360, 4):
        px_ = int(round(wx_ + wr * math.cos(math.radians(a_)))); py_ = int(round(wy_ + wr * math.sin(math.radians(a_))))
        arr[py_, px_] = A(_WOOD0)
        if a_ % 12 == 0 and 0 <= py_ + 1 < H:
            arr[py_ + 1, px_] = A(_WOOD1)
    # 窗边挂布（自梁下垂落，绕开窗沿）
    polygon(arr, [(50, 33), (66, 33), (63, 86), (68, 112), (58, 122), (50, 108)], R1)
    polygon(arr, [(50, 33), (58, 33), (56, 105), (50, 108)], R2)
    line(arr, [(51, 70), (66, 72)], G0, 1)
    set_px(arr, 57, 73, G1)

    # 3) 左侧药架（轮廓暗，药罐微光）
    rect(arr, 0, 190, 74, 330, _WOOD0)
    for sy_ in (206, 256, 306):
        rect(arr, 0, sy_, 78, sy_ + 5, _WOOD1)
        dline(arr, [(0, sy_), (78, sy_)], G0, 0.25)
    for i, (jx, jy, jw, jh, jc) in enumerate([(10, 180, 14, 22, T0), (30, 185, 12, 17, J0), (48, 178, 14, 24, T0),
                                               (14, 232, 14, 20, J0), (34, 236, 13, 16, T0), (52, 230, 15, 22, J0),
                                               (12, 286, 16, 16, T0), (34, 290, 12, 12, J0), (52, 282, 15, 20, T0)]):
        rect(arr, jx, jy, jx + jw, jy + jh, jc)
        rect(arr, jx + 1, jy + 1, jx + jw - 1, jy + jh - 1, K1 if jc == T0 else J0)
        rect(arr, jx, jy, jx + jw, jy + 2, O0 if i % 4 == 0 else T1)
        set_px(arr, jx + 1, jy + 3, O0 if i % 4 == 0 else J1)
        set_px(arr, jx + jw // 2, jy + jh // 2, R2 if i % 5 == 0 else G0)
    # 药架前的小匾（无字，菱形）
    rect(arr, 12, 160, 66, 176, _WOOD0)
    rect(arr, 15, 162, 63, 173, _WOOD1)
    polygon(arr, [(39, 164), (44, 167), (39, 170), (34, 167)], G1)
    set_px(arr, 39, 167, R3)

    # 4) 右侧：丹炉（主体，暖光来源）
    cxx, cyy = 492, 268
    # 地面石台
    polygon(arr, [(386, 322), (608, 322), (640, 344), (640, 360), (360, 360), (360, 344)], K1)
    dline(arr, [(386, 322), (608, 322)], T0, 0.7)
    for i in range(5):
        dline(arr, [(380 + i * 54, 326), (370 + i * 58, 360)], K0, 0.8)
    # 炉后光晕（大、暖、抖动）
    halo(arr, cxx, cyy - 18, 180, R0, 0.28, 2.0)
    halo(arr, cxx, cyy - 18, 118, F0, 0.24, 2.0)
    halo(arr, cxx, cyy - 18, 72, G0, 0.30, 2.0)
    gn_ = value_noise(W, H, 6, 5, 920)
    dith_ = np.clip(1 - np.hypot(xx - cxx, yy - cyy + 18) / 160.0, 0, 1) ** 1.8 * (0.18 + 0.28 * gn_)
    dither_veil(arr, dith_.astype(np.float32), R0, BT8)

    # 丹炉：三足圆鼎（青铜 + 绿色铜锈）
    # 足
    for (lx_, rx_) in [(452, 462), (492, 500), (524, 533)]:
        polygon(arr, [(lx_, 300), (rx_, 300), (rx_ + 5, 342), (rx_ + 1, 348), (lx_ - 1, 346), (lx_ - 2, 338)], _WOOD1)
        dline(arr, [(lx_, 301), (lx_ - 1, 340)], G0, 0.55)
        rect(arr, lx_ - 2, 344, rx_ + 6, 348, G0)
    # 炉腹：大肚
    bowl = make_mask(lambda d: d.ellipse([430, 234, 560, 330], fill=255))
    arr[bowl] = A(_WOOD1)
    # 铜绿与明暗（全用抖色叠加）
    dither_veil(arr, np.where(bowl & (yy > 274), 0.72, 0).astype(np.float32), _WOOD0, BT8)
    dither_veil(arr, np.where(bowl & (xx < 470) & (yy < 290), 0.4, 0).astype(np.float32), J0, BT8)
    dither_veil(arr, np.where(bowl & (xx < 455) & (yy < 290), 0.25, 0).astype(np.float32), J1, BT8)
    # 炉腹高光（左侧弧带）
    hlm = bowl & ((xx - 486) ** 2 + (yy - 268) ** 2 < 42 ** 2) & (xx < 488) & (yy < 300)
    dither_veil(arr, np.where(hlm, 0.45, 0).astype(np.float32), G0, BT8)
    dither_veil(arr, np.where(hlm & (xx < 470), 0.3, 0).astype(np.float32), G1, BT4)
    # 炉沿（宽口）
    rect(arr, 426, 228, 564, 244, _WOOD1)
    rect(arr, 426, 228, 564, 231, G0)
    rect(arr, 432, 229, 520, 231, G1)
    rect(arr, 426, 241, 564, 245, _WOOD0)
    dline(arr, [(426, 228), (564, 228)], G2, 0.45)
    # 炉口内焰
    for fx0_ in range(446, 546, 4):
        set_px(arr, fx0_, 230, F1 if fx0_ % 8 else G2)
    # 鼎耳
    for ex_ in (420, 564):
        line(arr, [(ex_, 232), (ex_ + (8 if ex_ == 420 else -8), 224), (ex_ + (14 if ex_ == 420 else -14), 230),
                   (ex_ + (12 if ex_ == 420 else -12), 244)], G0, 3)
        dline(arr, [(ex_ + (12 if ex_ == 420 else -12), 232), (ex_ + (10 if ex_ == 420 else -10), 242)], G1, 0.6)
    # 炉身纹饰：回纹与兽面（抽象菱形）
    for dy_ in range(256, 300, 8):
        for dx_ in range(446, 546, 12):
            if (xx[0, 0] * 0 + dx_ + dy_) % 24 < 12:
                set_px(arr, dx_, dy_, G0)
                set_px(arr, dx_ + 1, dy_ + 2, G0)
    polygon(arr, [(494, 262), (514, 270), (494, 282), (474, 270)], G0)
    polygon(arr, [(494, 265), (509, 271), (494, 279), (479, 271)], _WOOD0)
    polygon(arr, [(494, 268), (503, 272), (494, 276), (485, 272)], R2)
    set_px(arr, 494, 271, G1)
    for sx_ in (460, 528):
        line(arr, [(sx_, 266), (sx_ + 4, 276), (sx_, 286), (sx_ - 4, 276), (sx_, 266)], G0, 1)
    # 炉盖 + 顶钮
    polygon(arr, [(452, 214), (498, 190), (540, 214), (540, 228), (452, 228)], _WOOD1)
    dline(arr, [(452, 214), (498, 190), (540, 214)], G0, 0.8)
    dline(arr, [(460, 214), (498, 196), (532, 214)], G1, 0.3)
    dline(arr, [(452, 228), (540, 228)], G0, 0.7)
    ellipse(arr, 496, 187, 8, 7, G0)
    ellipse(arr, 496, 184, 4, 4, G1)
    set_px(arr, 494, 182, G2)
    # 盖孔冒火（焰橙小舌）
    for i, (fx0_, fy0_, fh_) in enumerate([(486, 178, 10), (496, 172, 16), (508, 176, 12)]):
        polygon(arr, [(fx0_ - 4, fy0_), (fx0_, fy0_ - fh_), (fx0_ + 4, fy0_), (fx0_ + 1, fy0_ + 3)], F0 if i != 1 else F1)
        set_px(arr, fx0_, fy0_ - fh_ + 2, G2)
    # 炉口冒出的烟（向右上飘）
    for k in range(50):
        t = k / 49.0
        px_ = int(round(508 + 60 * t + 16 * math.sin(t * 8)))
        py_ = int(round(170 - 122 * t))
        if 0 <= py_ < H and 0 <= px_ < W and BT8[py_, px_] < (0.55 * (1 - t) + 0.12):
            arr[py_, px_] = A(T0 if t < 0.45 else T1)
    for k in range(30):
        t = k / 29.0
        px_ = int(round(474 - 44 * t + 12 * math.sin(t * 7 + 1.5)))
        py_ = int(round(182 - 82 * t))
        if 0 <= py_ < H and 0 <= px_ < W and BT8[py_, px_] < 0.4 * (1 - t) + 0.08:
            arr[py_, px_] = A(T0)

    # 炉烟弥漫（右上空，轻）
    fog_band(arr, 34, 170, T0, 0.20, seed=921, x0=500, x1=640, cells=(3, 3), profile="top")
    fog_band(arr, 60, 150, T1, 0.10, seed=922, x0=520, x1=640, cells=(3, 2), profile="top")

    # 炉火地面反光 + 火星
    for i in range(22):
        rng = np.random.default_rng(930 + i)
        gx = int(rng.integers(430, 566)); gy = int(rng.integers(300, 355))
        set_px(arr, gx, gy, F1 if i % 3 else G1)
    for i in range(14):
        rng = np.random.default_rng(950 + i)
        set_px(arr, int(rng.integers(470, 590)), int(rng.integers(120, 210)), F1 if i % 2 else G1)

    # 5) 前景操作台（右下角，药碾、药碗、散落药材）
    polygon(arr, [(0, 360), (0, 344), (150, 344), (142, 360)], _WOOD0)
    polygon(arr, [(556, 360), (570, 344), (640, 344), (640, 360)], _WOOD0)
    dline(arr, [(0, 344), (150, 344)], G0, 0.4)
    dline(arr, [(570, 344), (640, 344)], G0, 0.4)
    # 药碾
    ellipse(arr, 588, 333, 24, 6, _WOOD0)
    ellipse(arr, 588, 330, 24, 6, _WOOD1)
    rect(arr, 578, 322, 600, 330, _WOOD1)
    line(arr, [(588, 326), (614, 318)], G0, 4)
    ellipse(arr, 616, 316, 6, 6, G0)
    set_px(arr, 614, 314, G2)
    # 药碗
    polygon(arr, [(540, 332), (562, 332), (558, 342), (546, 342)], T0)
    rect(arr, 540, 332, 562, 334, G0)
    ellipse(arr, 551, 333, 8, 3, J0)
    set_px(arr, 551, 331, J1)
    set_px(arr, 554, 330, G1)
    # 散落药材
    for (gx, gy, c) in [(520, 350, J1), (526, 354, J0), (532, 351, G0), (540, 355, J1), (558, 352, R2), (600, 350, G0)]:
        _bamboo_leaf(arr, gx, gy, 0.4, 5, c, None)

    # 6) 左侧大面板暗区（压得更暗），底边 UI 暗带
    wgt = (1 - smoothstep(150, 330, xx)) * 0.62
    wgt = np.maximum(wgt, (1 - smoothstep(18, 64, yy)) * 0.25)
    wgt = np.maximum(wgt, smoothstep(344, 360, yy) * 0.35)
    wgt = wgt.astype(np.float32)
    dither_veil(arr, wgt, K0, BT8)

    return arr


# ============================================================================
# 场景 08 · cultivation —— 山巅闭关 · 周天星环（中心打坐，两侧留面板暗区）
# ============================================================================
CULTIVATION_PALETTE = [K0, K1, K2, T0, T1, T2, O0, O1, O2, G0, G1, G2, J0, J1, J2, R1, R2, R3, F1, P0, P1]


def _cultivation_figure(arr, fx, fy):
    """山巅打坐的剪影 + 经脉光点（fx,fy = 打坐根基中心）。"""
    # 身体各部件先合成一个 mask
    def body_d(d):
        # 头 + 发髻
        d.ellipse([fx - 8, fy - 47, fx + 8, fy - 29], fill=255)
        d.ellipse([fx - 5, fy - 55, fx + 5, fy - 46], fill=255)
        d.ellipse([fx - 3, fy - 60, fx + 3, fy - 54], fill=255)
        # 颈
        d.rectangle([fx - 4, fy - 33, fx + 4, fy - 25], fill=255)
        # 肩、躯干（上宽下收）
        d.polygon([(fx - 9, fy - 28), (fx - 17, fy - 25), (fx - 23, fy - 16), (fx - 26, fy - 5),
                   (fx - 18, fy + 3), (fx + 18, fy + 3), (fx + 26, fy - 5), (fx + 23, fy - 16),
                   (fx + 17, fy - 25), (fx + 9, fy - 28)], fill=255)
        # 左右臂：肩 -> 肘 -> 手落膝
        d.polygon([(fx - 22, fy - 20), (fx - 33, fy - 8), (fx - 39, fy + 5), (fx - 31, fy + 10),
                   (fx - 24, fy - 1), (fx - 15, fy - 12)], fill=255)
        d.polygon([(fx + 22, fy - 20), (fx + 33, fy - 8), (fx + 39, fy + 5), (fx + 31, fy + 10),
                   (fx + 24, fy - 1), (fx + 15, fy - 12)], fill=255)
        # 盘坐双腿（莲台）
        d.ellipse([fx - 46, fy + 2, fx - 6, fy + 22], fill=255)
        d.ellipse([fx + 6, fy + 2, fx + 46, fy + 22], fill=255)
        d.polygon([(fx - 38, fy + 8), (fx + 38, fy + 8), (fx + 46, fy + 20), (fx + 30, fy + 28),
                   (fx, fy + 30), (fx - 30, fy + 28), (fx - 46, fy + 20)], fill=255)
        # 双膝上的手
        d.ellipse([fx - 34, fy + 4, fx - 22, fy + 12], fill=255)
        d.ellipse([fx + 22, fy + 4, fx + 34, fy + 12], fill=255)

    m = make_mask(body_d)
    # 身下淡淡光
    halo(arr, fx, fy + 4, 62, J0, 0.35, 2.0)
    apply_mask(arr, m, K0)
    # 轮廓：顶缘受月光/星光为金，侧缘为玉青
    top = rim_mask(m, "top")
    yy_idx = np.arange(H)[:, None]
    hd_ = top & (yy_idx < fy - 30)
    arr[hd_] = A(G1)
    arr[hd_ & (BT4 < 0.3)] = A(G2)
    arr[top & ~(yy_idx < fy - 30)] = A(J2)
    arr[rim_mask(m, "top") & ~(yy_idx < fy - 30) & (BT4 < 0.35)] = A(G0)
    lr = rim_mask(m, "left") | rim_mask(m, "right")
    arr[lr & (BT4 < 0.55)] = A(J1)
    arr[rim_mask(m, "right") & (BT4 < 0.2)] = A(J2)

    # 衣纹
    for pts_ in [[(fx - 6, fy - 20), (fx - 3, fy - 4)], [(fx + 7, fy - 22), (fx + 10, fy - 2)],
                 [(fx - 24, fy + 8), (fx - 12, fy + 16)], [(fx + 24, fy + 8), (fx + 12, fy + 16)],
                 [(fx - 24, fy - 9), (fx - 31, fy - 2)], [(fx + 24, fy - 9), (fx + 31, fy - 2)]]:
        dline(arr, pts_, T0, 0.6)

    # 经脉光点：丹田 / 膻中 / 泥丸 + 双肩
    for (px_, py_, c_) in [(fx, fy + 9, J2), (fx, fy - 9, J2), (fx, fy - 35, G2),
                           (fx - 18, fy - 15, J1), (fx + 18, fy - 15, J1),
                           (fx - 30, fy + 7, G1), (fx + 30, fy + 7, G1)]:
        set_px(arr, px_, py_, c_)
        halo(arr, px_, py_, 7, c_, 0.35, 2.0)
    dline(arr, [(fx, fy - 30), (fx, fy + 8)], J1, 0.6)
    dline(arr, [(fx, fy - 9), (fx - 18, fy - 15), (fx - 30, fy + 6)], J0, 0.55)
    dline(arr, [(fx, fy - 9), (fx + 18, fy - 15), (fx + 30, fy + 6)], J0, 0.55)

    # 发簪
    line(arr, [(fx - 8, fy - 52), (fx + 8, fy - 54)], G1, 1)
    set_px(arr, fx + 9, fy - 54, G2)
    # 头后一圈极淡的圆光
    for a_ in range(160, 381, 3):
        hx_ = fx + 21 * math.cos(math.radians(a_))
        hy_ = fy - 38 + 21 * math.sin(math.radians(a_))
        if BT4[int(hy_) % H, int(hx_) % W] < 0.45:
            arr[int(hy_), int(hx_)] = A(G0 if a_ % 2 else G1)


def make_cultivation(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]

    # 1) 深色夜空
    ramp_rows(arr, [(0, K0), (40, K1), (120, K2), (200, T0), (260, K2), (330, K0)], gamma=1.0, bayer=BT8)
    halo(arr, 320, 86, 190, T0, 0.42, 1.9)
    halo(arr, 320, 86, 112, G0, 0.30, 2.0)
    halo(arr, 320, 86, 62, O0, 0.20, 2.0)
    stars(arr, 90, 1001, xr=(0, 640), yr=(0, 225), colors=[T2, T1, O0], avoid=[(320, 86, 50)], plus_frac=0.12)
    stars(arr, 22, 1002, xr=(80, 560), yr=(0, 190), colors=[O1, O2], avoid=[(320, 86, 50)], plus_frac=0.4)
    _draw_moon(arr, 320, 86, 38, "pale", seed=1011)
    rim_ = (np.hypot(xx - 320, yy - 86) <= 40) & (np.hypot(xx - 320, yy - 86) > 36.8)
    angm = np.arctan2(yy - 86, xx - 320)
    arr[rim_ & (angm > -2.4) & (angm < 0.1) & (BT4 < 0.55)] = A(G2)

    # 2) 薄云与远山
    fog_band(arr, 100, 152, K1, 0.46, seed=1012, x0=220, x1=430, cells=(5, 2), profile="sine")
    fog_band(arr, 150, 228, K1, 0.22, seed=1013, x0=100, x1=540, cells=(6, 2), profile="sine")
    h_far = anchored_ridge(W, [(0, 34), (26, 28), (52, 48), (80, 38), (108, 56), (136, 42), (160, 30),
                               (188, 46), (222, 34), (250, 22), (280, 14), (320, 10), (360, 14),
                               (392, 24), (424, 36), (456, 50), (484, 38), (512, 56), (540, 44),
                               (568, 52), (596, 34), (624, 42), (640, 36)], seed=1021, jag=1.5)
    draw_ridge(arr, 268, h_far, T0, rim_color=T1, facing="right", rim_density=0.55)
    fog_band(arr, 242, 288, T1, 0.32, seed=1022, cells=(8, 2))
    h_mid = anchored_ridge(W, [(0, 20), (30, 34), (58, 22), (88, 44), (118, 30), (150, 18),
                               (190, 26), (240, 12), (280, 6), (320, 2), (360, 6), (400, 12),
                               (440, 24), (480, 18), (516, 34), (548, 26), (580, 40), (612, 24), (640, 30)],
                           seed=1023, jag=1.5)
    draw_ridge(arr, 286, h_mid, K2, rim_color=T0, facing="right", rim_density=0.55)
    # 云海
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [
        (90, 304, 130, 20, T0, 0.55, 1031), (250, 312, 140, 18, T0, 0.5, 1032),
        (450, 310, 130, 18, T0, 0.5, 1033), (580, 304, 100, 20, T0, 0.55, 1034),
        (150, 320, 120, 16, T1, 0.34, 1035), (400, 324, 130, 16, T1, 0.3, 1036),
        (560, 322, 100, 14, T1, 0.32, 1037),
    ]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)

    # 3) 周天星环（两圈虚线椭圆 + 九窍光点）
    rcx, rcy, rrx, rry = 320, 224, 122, 92
    pts_l, pts_r = [], []
    for a in range(0, 361, 2):
        px_ = rcx + rrx * math.cos(math.radians(a)); py_ = rcy + rry * math.sin(math.radians(a))
        (pts_l if px_ < rcx else pts_r).append((px_, py_))
    dline(arr, pts_l, J1, 0.6)
    dline(arr, pts_r, G1, 0.6)
    # 内圈细环
    for a in range(0, 361, 3):
        px_ = rcx + 106 * math.cos(math.radians(a)); py_ = rcy + 80 * math.sin(math.radians(a))
        if BT4[min(H - 1, max(0, int(py_))), min(W - 1, max(0, int(px_)))] < 0.42:
            arr[min(H - 1, max(0, int(py_))), min(W - 1, max(0, int(px_)))] = A(J0 if px_ < rcx else G0)
    # 九窍
    node_angles = [-155, -120, -85, -50, -15, 25, 70, 115, 160]
    for k, ang in enumerate(node_angles):
        nx = rcx + rrx * math.cos(math.radians(ang))
        ny = rcy + rry * math.sin(math.radians(ang))
        if nx < rcx:
            hi, lo = J2, J1
        else:
            hi, lo = G2, G1
        halo(arr, nx, ny, 19, lo, 0.55, 2.0)
        halo(arr, nx, ny, 9, hi, 0.55, 1.8)
        r = 4 if k in (0, 3, 6) else 3
        polygon(arr, [(nx, ny - r - 1), (nx + r + 1, ny), (nx, ny + r + 1), (nx - r - 1, ny)], hi)
        set_px(arr, int(round(nx)), int(round(ny)), O2)
        # 节点外小刻线
        ox_ = math.cos(math.radians(ang)); oy_ = math.sin(math.radians(ang))
        line(arr, [(nx + ox_ * 9, ny + oy_ * 8), (nx + ox_ * 14, ny + oy_ * 12)], lo, 1)

    # 4) 命气：从坐者两侧升起的两缕旋转气流
    for side, col_a, col_b in [(-1, J1, J2), (1, G1, G2)]:
        path = _bezier((320 + side * 30, 300), (320 + side * 76, 282),
                       (320 + side * 84, 216), (320 + side * 52, 186), 60)
        path += _bezier((320 + side * 52, 186), (320 + side * 36, 170),
                        (320 + side * 20, 166), (320 + side * 14, 150), 22)
        for i, (px_, py_) in enumerate(path):
            t = i / max(1, len(path) - 1)
            if BT4[int(py_) % H, int(px_) % W] < 0.52 * (1 - 0.35 * t):
                arr[int(round(py_)), int(round(px_))] = A(col_a if i % 3 else col_b)
            if i % 9 == 0 and t < 0.8:
                halo(arr, px_, py_, 6, col_a, 0.3, 2.0)
                set_px(arr, int(round(px_)), int(round(py_)), O1)
    # 顶部的合气小星
    for (sx_, sy_) in [(320, 148), (320, 136)]:
        _ = 0

    # 5) 山巅石台（中央）
    summit = [(0, 360), (0, 332), (36, 330), (70, 328), (104, 321), (140, 314), (176, 308),
              (208, 304), (244, 301), (292, 299), (320, 298), (352, 300), (392, 301),
              (424, 304), (460, 308), (496, 316), (530, 322), (568, 328), (604, 330), (640, 332),
              (640, 360)]
    polygon(arr, summit, K0)
    dline(arr, summit[1:-1], T1, 0.6)
    # 山顶石纹与受光面
    for pts_ in [[(150, 326), (170, 316), (196, 311)], [(206, 326), (224, 312), (250, 306)],
                 [(274, 326), (286, 310), (302, 304)], [(338, 306), (354, 318), (366, 332)],
                 [(404, 312), (424, 324), (438, 336)], [(472, 328), (494, 320), (514, 326)],
                 [(72, 344), (98, 334), (120, 336)], [(558, 344), (580, 338), (604, 340)]]:
        dline(arr, pts_, T0, 0.48)
        dline(arr, [(x + 8, y - 4) for x, y in pts_], J0, 0.25)
    # 山巅草与松
    rngg = np.random.default_rng(1041)
    for i in range(38):
        gx = int(rngg.integers(90, 570)); gy = 360 - 0
        # 找 summit 高度近似
        gy = int(np.interp(gx, [p[0] for p in summit[1:-1]], [p[1] for p in summit[1:-1]])) + 2
        dline(arr, [(gx, gy), (gx + int(rngg.integers(-2, 3)), gy - int(rngg.integers(3, 9)))], T0 if i % 2 else T1, 0.6)
    # 小松（左侧石台边）
    trunk_ = [(216, 303), (214, 290), (218, 278), (214, 266)]
    trm = make_mask(lambda d: d.polygon(_ribbon_polygon(trunk_, [6, 5, 4, 2]), fill=255))
    apply_mask(arr, trm, K0)
    arr[rim_mask(trm, "top") & (BT4 < 0.5)] = A(T0)
    for ccx, ccy, ll, sd_ in [(214, 266, 15, 1), (220, 278, 14, 2), (210, 286, 13, 3), (226, 270, 12, 4)]:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 1050, [T0, T1, J0, K2], density=0.72)
    # 右侧石灯（小）
    lx_, ly_ = 434, 305
    rect(arr, lx_ - 5, ly_ - 3, lx_ + 6, ly_ + 3, K1)
    rect(arr, lx_ - 2, ly_ - 14, lx_ + 2, ly_ - 3, K1)
    rect(arr, lx_ - 6, ly_ - 12, lx_ + 6, ly_ - 7, K1)
    set_px(arr, lx_, ly_ - 10, G1); set_px(arr, lx_, ly_ - 9, G2)
    draw_roof(arr, lx_, ly_ - 20, 11, 4, 5, tip=3, fill=K1, rim_l=T0, rim_r=G0, density=0.7)
    halo(arr, lx_, ly_ - 10, 22, G0, 0.34, 2.0)

    # 6) 打坐者 + 莲台光
    _cultivation_figure(arr, 320, 268)
    # 莲台椭圆光环
    for rxx, ryy, cc, den in [(52, 8, J1, 0.5), (60, 10, G0, 0.35)]:
        pts_ = [(320 + rxx * math.cos(math.radians(a)), 297 + ryy * math.sin(math.radians(a))) for a in range(0, 361, 3)]
        dline(arr, pts_, cc, den)

    # 7) 零星光尘、飘浮符光
    rngp = np.random.default_rng(1061)
    for i in range(32):
        gx = int(rngp.integers(40, 600)); gy = int(rngp.integers(130, 330))
        c = [J2, G1, G2, O1][int(rngp.integers(0, 4))]
        set_px(arr, gx, gy, c)
    for i in range(9):
        gx = int(rngp.integers(180, 460)); gy = int(rngp.integers(110, 220))
        set_px(arr, gx, gy, O1)
        if i % 2 == 0:
            set_px(arr, gx + 1, gy, G1)

    # 8) 前景暗角 / 两侧面板暗区 / 顶部
    fog_band(arr, 318, 360, T0, 0.18, seed=1071, cells=(8, 2), profile="sine")
    wgt = (1 - smoothstep(60, 230, xx)) * 0.55
    wgt = np.maximum(wgt, smoothstep(410, 580, xx) * 0.55)
    wgt = np.maximum(wgt, (1 - smoothstep(24, 80, yy)) * 0.32)
    wgt = np.maximum(wgt, smoothstep(340, 360, yy) * 0.40)
    dither_veil(arr, wgt.astype(np.float32), K0, BT8)

    return arr


# ============================================================================
# 场景 09 · lan —— 同袍论剑（双人对峙 · 石桥 · 一青一红两盏灯）
# ============================================================================
LAN_PALETTE = [K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F1, G0, G1, G2, J0, J1, J2, P0, P1]


def _duelist_left(arr, fx, fy):
    """左侧剑客（面朝右，高马尾、红围巾，剑指中庭）。"""
    def rp(pts):
        return [(fx + x, fy + y) for x, y in pts]

    def rel(points, widths):
        return _ribbon_polygon([(fx + x, fy + y) for x, y in points], widths)

    def body_d(d):
        d.ellipse([fx - 5, fy - 100, fx + 8, fy - 83], fill=255)
        d.polygon(rp([(-5, -86), (4, -86), (5, -78), (-4, -77)]), fill=255)  # 颈
        d.ellipse([fx - 8, fy - 104, fx + 4, fy - 95], fill=255)  # 发
        d.ellipse([fx - 2, fy - 109, fx + 4, fy - 102], fill=255)  # 发髻
        d.polygon(rp([(-10, -80), (5, -81), (13, -72), (14, -58), (17, -44), (8, -32),
                      (-8, -31), (-18, -40), (-20, -52), (-16, -64), (-14, -74)]), fill=255)
        d.polygon(rel([(-10, -54), (-26, -46), (-38, -30), (-48, -14)], [14, 12, 8, 2]), fill=255)
        d.polygon(rp([(2, -35), (15, -33), (17, -16), (24, -5), (27, 0), (11, 0), (11, -6), (8, -12)]), fill=255)
        d.polygon(rp([(-12, -34), (-1, -34), (-4, -16), (-8, -4), (-21, -2), (-23, -7), (-12, -12)]), fill=255)
        d.polygon(rel([(6, -76), (16, -73), (24, -69), (30, -70)], [9, 7, 5, 4]), fill=255)
        d.polygon(rel([(-12, -73), (-19, -60), (-18, -48), (-10, -44)], [8, 6, 5, 3]), fill=255)

    body = make_mask(body_d)
    apply_mask(arr, body, K0)
    # 高马尾
    tail_c = _bezier((fx - 5, fy - 102), (fx - 22, fy - 114), (fx - 41, fy - 104), (fx - 47, fy - 76), 24)
    tail_w = [5.4 * (1 - i / 24) ** 0.95 + 1.2 for i in range(25)]
    tail = make_mask(lambda d: d.polygon(_ribbon_polygon(tail_c, tail_w), fill=255))
    apply_mask(arr, tail, K0)
    arr[rim_mask(tail, "top") & (BT4 < 0.55)] = A(T2)
    # 轮廓光
    top = rim_mask(body, "top")
    arr[top] = A(G0)
    arr[top & (BT4 < 0.35)] = A(G1)
    arr[rim_mask(body, "left") & (BT4 < 0.45)] = A(T1)

    # 红围巾（向左后飘）
    s1 = _bezier((fx + 1, fy - 84), (fx - 17, fy - 90), (fx - 38, fy - 88), (fx - 59, fy - 78), 24)
    sw1 = [8.5 * (1 - i / 24) ** 1.1 + 1.2 for i in range(25)]
    s2 = _bezier((fx + 1, fy - 80), (fx - 18, fy - 74), (fx - 34, fy - 66), (fx - 50, fy - 64), 20)
    sw2 = [6.5 * (1 - i / 20) ** 1.2 + 1.0 for i in range(21)]
    scarf = make_mask(lambda d: d.polygon(_ribbon_polygon(s1, sw1), fill=255))
    scarf |= make_mask(lambda d: d.polygon(_ribbon_polygon(s2, sw2), fill=255))
    apply_mask(arr, scarf, R2)
    arr[rim_mask(scarf, "top")] = A(R3)
    arr[rim_mask(scarf, "top") & (BT4 < 0.28)] = A(F1)
    arr[rim_mask(scarf, "bottom") & (BT4 < 0.65)] = A(R1)
    knot = make_mask(lambda d: d.ellipse([fx - 5, fy - 88, fx + 7, fy - 78], fill=255))
    apply_mask(arr, knot, R2)
    arr[rim_mask(knot, "top")] = A(R3)

    # 腰带
    sash = make_mask(lambda d: d.polygon(rp([(-15, -56), (14, -58), (15, -52), (-14, -50)]), fill=255))
    apply_mask(arr, sash, R1)
    arr[rim_mask(sash, "top") & (BT4 < 0.7)] = A(R2)

    # 朝向中庭的长剑（右手剑，剑尖指向右上）
    hx, hy = fx + 30, fy - 70
    bx, by = fx + 62, fy - 86
    dxs, dys = bx - hx, by - hy
    ln = math.hypot(dxs, dys)
    ux, uy = dxs / ln, dys / ln
    px_, py_ = -uy, ux
    blade = [(hx + px_ * 2.8, hy + py_ * 2.8), (hx - px_ * 2.8, hy - py_ * 2.8),
             (bx - px_ * 1.6, by - py_ * 1.6), (bx, by), (bx + px_ * 1.6, by + py_ * 1.6),
             (hx + px_ * 2.8 - ux, hy + py_ * 2.8 - uy)]
    polygon(arr, blade, O1)
    line(arr, [(hx - px_ * 0.7, hy - py_ * 0.7), (bx - px_ * 0.5, by - py_ * 0.5)], O2, 1)
    line(arr, [(hx + px_ * 2.6, hy + py_ * 2.6), (bx + px_ * 0.4, by + py_ * 0.4)], O0, 1)
    gx, gy = hx + ux * 4, hy + uy * 4
    line(arr, [(gx + px_ * 8, gy + py_ * 8), (gx - px_ * 8, gy - py_ * 8)], G1, 3)
    line(arr, [(gx + px_ * 7, gy + py_ * 7), (gx - px_ * 7, gy - py_ * 7)], G2, 1)
    hp1 = (hx - ux * 3, hy - uy * 3)
    hp2 = (hx - ux * 15, hy - uy * 15)
    line(arr, [hp1, hp2], R1, 4)
    line(arr, [hp1, hp2], R2, 1)
    ellipse(arr, hp2[0], hp2[1], 2.5, 2.5, G1)
    # 剑穗
    line(arr, [(hp2[0], hp2[1] + 2), (hp2[0] - 2, hp2[1] + 9), (hp2[0] + 1, hp2[1] + 14)], R2, 1)
    set_px(arr, int(hp2[0]), int(hp2[1] + 15), R3)
    # 手
    ellipse(arr, hx, hy, 3.5, 3.5, K0)
    set_px(arr, int(hx + 1), int(hy - 2), G0)

    # 衣褶
    for pts_ in [[(fx - 4, fy - 70), (fx - 1, fy - 54)], [(fx + 6, fy - 70), (fx + 8, fy - 54)],
                 [(fx - 12, fy - 44), (fx - 26, fy - 34)], [(fx - 6, fy - 40), (fx + 2, fy - 33)]]:
        dline(arr, pts_, K1, 0.85)


def _duelist_right(arr, fx, fy):
    """右侧刀客（面朝左，斗笠、披风，长刀横指中庭）。"""
    def rp(pts):
        return [(fx + x, fy + y) for x, y in pts]

    def rel(points, widths):
        return _ribbon_polygon([(fx + x, fy + y) for x, y in points], widths)

    def body_d(d):
        d.ellipse([fx - 6, fy - 91, fx + 6, fy - 74], fill=255)  # 脸
        d.polygon(rp([(-4, -78), (4, -78), (5, -70), (-4, -70)]), fill=255)
        # 披风 + 躯干（右侧大幅披风）
        d.polygon(rp([(-12, -73), (4, -75), (15, -68), (22, -52), (30, -36), (43, -22), (38, -15),
                      (26, -17), (18, -28), (10, -26), (-1, -28), (-14, -34), (-20, -46), (-18, -60)]), fill=255)
        # 前腿（向左探）
        d.polygon(rp([(-15, -34), (-3, -33), (-8, -16), (-14, -5), (-28, -3), (-31, -8), (-18, -13)]), fill=255)
        # 后腿
        d.polygon(rp([(4, -33), (17, -32), (14, -14), (12, -4), (-1, -3), (-2, -8), (4, -12)]), fill=255)
        # 左臂持刀
        d.polygon(rel([(-11, -70), (-21, -71), (-29, -69), (-35, -68)], [9, 7, 5, 4]), fill=255)
        # 右臂垂在披风内
        d.polygon(rel([(8, -69), (15, -57), (14, -44)], [7, 5, 3]), fill=255)

    body = make_mask(body_d)
    apply_mask(arr, body, K0)
    top = rim_mask(body, "top")
    arr[top] = A(G0)
    arr[top & (BT4 < 0.32)] = A(G1)
    arr[rim_mask(body, "left") & (BT4 < 0.4)] = A(T1)

    # 斗笠（很显眼的轮廓）
    hat = make_mask(lambda d: d.polygon(rp([(-31, -83), (-13, -93), (0, -106), (13, -93),
                                            (31, -83), (22, -79), (-22, -79)]), fill=255))
    apply_mask(arr, hat, K0)
    arr[rim_mask(hat, "top") & (BT4 < 0.85)] = A(G0)
    arr[rim_mask(hat, "top") & (BT4 < 0.35)] = A(G1)
    line(arr, [(fx - 28, fy - 82), (fx + 28, fy - 82)], T0, 1)
    line(arr, [(fx - 2, fy - 104), (fx, fy - 95)], T1, 1)
    line(arr, [(fx - 2, fy - 104), (fx - 12, fy - 91)], T1, 1)
    line(arr, [(fx - 2, fy - 104), (fx + 10, fy - 91)], T1, 1)
    # 帽带 / 垂发
    hc = _bezier((fx + 14, fy - 86), (fx + 24, fy - 78), (fx + 26, fy - 62), (fx + 20, fy - 44), 18)
    hw = [4.2 * (1 - i / 18) ** 0.8 + 1.0 for i in range(19)]
    hair = make_mask(lambda d: d.polygon(_ribbon_polygon(hc, hw), fill=255))
    apply_mask(arr, hair, K0)
    arr[rim_mask(hair, "top") & (BT4 < 0.5)] = A(T1)

    # 浅色披巾 / 飘带（豆白，与左侧红围巾呼应）
    bc = _bezier((fx + 6, fy - 68), (fx + 22, fy - 50), (fx + 34, fy - 34), (fx + 50, fy - 20), 22)
    bw = [5.0 * (1 - i / 22) ** 1.0 + 1.2 for i in range(23)]
    band_ = make_mask(lambda d: d.polygon(_ribbon_polygon(bc, bw), fill=255))
    apply_mask(arr, band_, O0)
    arr[rim_mask(band_, "top") & (BT4 < 0.75)] = A(O1)
    arr[rim_mask(band_, "bottom") & (BT4 < 0.5)] = A(G0)

    # 腰带
    sash = make_mask(lambda d: d.polygon(rp([(-16, -48), (14, -50), (15, -44), (-15, -42)]), fill=255))
    apply_mask(arr, sash, R1)
    arr[rim_mask(sash, "top") & (BT4 < 0.7)] = A(G0)

    # 长刀（刀尖指向左上，中庭方向）
    hx, hy = fx - 34, fy - 68
    bx, by = fx - 64, fy - 84
    dxs, dys = bx - hx, by - hy
    ln = math.hypot(dxs, dys)
    ux, uy = dxs / ln, dys / ln
    px_, py_ = -uy, ux
    blade = [(hx + px_ * 4.2, hy + py_ * 4.2), (hx - px_ * 4.2, hy - py_ * 4.2),
             (bx - px_ * 2.8 + ux * 2, by - py_ * 2.8 + uy * 2), (bx + ux * 3, by + uy * 3),
             (bx + px_ * 2.8 + ux * 2, by + py_ * 2.8 + uy * 2),
             (hx + px_ * 4.2 - ux, hy + py_ * 4.2 - uy)]
    polygon(arr, blade, O1)
    line(arr, [(hx + px_ * 1.2, hy + py_ * 1.2), (bx + ux * 1, by + uy * 1)], O2, 1)
    line(arr, [(hx - px_ * 3.4, hy - py_ * 3.4), (bx - px_ * 1.6 + ux * 2, by - py_ * 1.6 + uy * 2)], O0, 1)
    # 刀背金脊
    line(arr, [(hx - px_ * 4.0, hy - py_ * 4.0), (bx - px_ * 2.4 + ux * 2, by - py_ * 2.4 + uy * 2)], G0, 1)
    gx, gy = hx + ux * 4, hy + uy * 4
    line(arr, [(gx + px_ * 9, gy + py_ * 9), (gx - px_ * 9, gy - py_ * 9)], G1, 3)
    line(arr, [(gx + px_ * 8, gy + py_ * 8), (gx - px_ * 8, gy - py_ * 8)], G2, 1)
    hp1 = (hx - ux * 3, hy - uy * 3)
    hp2 = (hx - ux * 14, hy - uy * 14)
    line(arr, [hp1, hp2], R1, 4)
    line(arr, [hp1, hp2], R2, 1)
    ellipse(arr, hp2[0], hp2[1], 2.5, 2.5, G1)
    ellipse(arr, hx, hy, 3.6, 3.6, K0)
    set_px(arr, int(hx + 1), int(hy - 2), G0)

    # 衣褶
    for pts_ in [[(fx + 2, fy - 60), (fx + 12, fy - 48)], [(fx + 16, fy - 50), (fx + 26, fy - 34)],
                 [(fx - 6, fy - 40), (fx + 2, fy - 33)], [(fx + 22, fy - 64), (fx + 28, fy - 52)]]:
        dline(arr, pts_, K1, 0.8)


def make_lan(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]

    # 1) 夜空 + 满月
    ramp_rows(arr, [(0, K0), (42, K1), (120, K2), (200, T0), (268, T1)], gamma=1.0, bayer=BT8)
    halo(arr, 320, 84, 190, T0, 0.45, 1.8)
    halo(arr, 320, 84, 112, G0, 0.34, 1.9)
    halo(arr, 320, 84, 62, O0, 0.22, 2.0)
    stars(arr, 80, 1101, xr=(0, 640), yr=(0, 222), colors=[T2, T1, O0], avoid=[(320, 84, 52)], plus_frac=0.12)
    stars(arr, 20, 1102, xr=(50, 590), yr=(0, 180), colors=[O1, O2], avoid=[(320, 84, 52)], plus_frac=0.4)
    _draw_moon(arr, 320, 84, 41, "pale", seed=1111)
    angm = np.arctan2(yy - 84, xx - 320)
    rim_ = (np.hypot(xx - 320, yy - 84) <= 43) & (np.hypot(xx - 320, yy - 84) > 39.2)
    arr[rim_ & (angm > -2.4) & (angm < 0.1) & (BT4 < 0.55)] = A(G2)

    # 2) 云气、双鹤
    fog_band(arr, 100, 150, K1, 0.48, seed=1112, x0=200, x1=440, cells=(5, 2), profile="sine")
    fog_band(arr, 112, 140, K2, 0.3, seed=1113, x0=230, x1=410, cells=(4, 1), profile="sine")
    fog_band(arr, 154, 226, K1, 0.25, seed=1114, x0=120, x1=540, cells=(6, 2), profile="sine")
    _crane(arr, 254, 112, 0.78, O1, O0)
    _crane(arr, 393, 120, 0.7, O1, O0)

    # 3) 远山
    h_far = anchored_ridge(W, [(0, 36), (26, 28), (50, 46), (78, 36), (104, 52), (130, 42), (156, 30),
                               (184, 44), (212, 34), (240, 20), (268, 10), (300, 6), (334, 4), (360, 10),
                               (390, 22), (418, 34), (446, 46), (474, 36), (500, 52), (528, 42), (554, 50),
                               (580, 32), (610, 40), (636, 34), (640, 36)], seed=1121, jag=1.6)
    draw_ridge(arr, 262, h_far, T0, rim_color=T1, facing="right", rim_density=0.55)
    fog_band(arr, 236, 282, T1, 0.32, seed=1122, cells=(8, 2))
    h_mid = anchored_ridge(W, [(0, 24), (30, 30), (60, 20), (92, 38), (124, 26), (154, 14), (196, 20),
                               (240, 10), (280, 6), (320, 2), (360, 6), (400, 12), (440, 20), (478, 14),
                               (510, 28), (540, 22), (572, 36), (604, 24), (640, 28)], seed=1123, jag=1.5)
    draw_ridge(arr, 284, h_mid, K2, rim_color=T0, facing="right", rim_density=0.55)
    # 云海（中间峡谷与两侧）
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [
        (100, 306, 130, 22, T0, 0.5, 1131), (280, 318, 100, 18, T0, 0.5, 1132),
        (380, 320, 100, 18, T0, 0.5, 1133), (560, 306, 120, 22, T0, 0.5, 1134),
        (200, 326, 110, 16, T1, 0.32, 1135), (450, 328, 110, 16, T1, 0.32, 1136),
        (320, 334, 90, 14, T1, 0.3, 1137),
    ]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)

    # 4) 左右山崖（对峙的平台）
    ltop = [(0, 252), (26, 247), (52, 250), (80, 258), (108, 266), (136, 273), (164, 280),
            (190, 284), (214, 288), (236, 294), (254, 303), (266, 322), (272, 360)]
    rtop = [(640, 252), (614, 247), (588, 251), (560, 259), (532, 267), (504, 274), (476, 280),
            (450, 285), (426, 289), (404, 294), (386, 303), (374, 322), (368, 360)]
    for pts_, sd_ in [(ltop, 1), (rtop, 2)]:
        polygon(arr, pts_, K0)
        dline(arr, pts_[:12], T1, 0.7)
        dline(arr, [(x, y + 1) for x, y in pts_[:12]], T0, 0.4)
    # 岩纹
    for pts_ in [[(18, 270), (40, 286), (28, 310), (46, 334)], [(70, 282), (94, 300), (80, 326), (94, 350)],
                 [(124, 300), (146, 318), (136, 342)], [(166, 316), (190, 334), (184, 354)],
                 [(222, 328), (240, 344), (236, 358)], [(612, 270), (592, 288), (600, 316)],
                 [(558, 282), (536, 304), (544, 332)], [(500, 300), (482, 320), (488, 344)],
                 [(454, 318), (436, 338)], [(408, 326), (392, 346)]]:
        dline(arr, pts_, K1, 0.85)
        dline(arr, [(x + 1, y + 1) for x, y in pts_], T0, 0.26)
    # 崖顶草
    rngg = np.random.default_rng(1141)
    for i in range(46):
        gx = int(rngg.integers(0, 640))
        if 258 < gx < 380:
            continue
        if gx < 260:
            gy = int(np.interp(gx, [p[0] for p in ltop[:12]], [p[1] for p in ltop[:12]]))
        else:
            gy = int(np.interp(gx, [p[0] for p in rtop[:12]][::-1], [p[1] for p in rtop[:12]][::-1]))
        dline(arr, [(gx, gy), (gx + int(rngg.integers(-2, 3)), gy - int(rngg.integers(3, 8)))], T0 if i % 2 else T1, 0.6)

    # 5) 中央石桥
    bxL, bxR = 252, 388

    def btop(x):
        t = max(0.0, min(1.0, (x - bxL) / (bxR - bxL)))
        return 306.0 - 20.0 * math.sin(math.pi * t) ** 0.82

    top_pts = [(x, btop(x)) for x in range(bxL, bxR + 1, 2)]
    bot_pts = [(x, btop(x) + 8) for x in range(bxR, bxL - 1, -2)]
    deck = make_mask(lambda d: d.polygon(top_pts + bot_pts, fill=255))
    arch = (((xx - 320) / 25.0) ** 2 + ((yy - 310) / 16.0) ** 2) <= 1.0
    bm = deck & ~arch
    apply_mask(arr, bm, K2)
    dline(arr, top_pts, T1, 0.9)
    dline(arr, [(x, y + 1) for x, y in top_pts], T0, 0.4)
    for i, (x, y) in enumerate(top_pts):
        if i % 4 == 0:
            arr[int(round(y)), x] = A(G0)
    arc_pts = [(320 + 27.5 * math.cos(math.radians(a_)), 310 + 18.5 * math.sin(math.radians(a_)))
               for a_ in range(180, 361, 4)]
    dline(arr, arc_pts, T0, 0.8, width=2)
    # 桥栏
    rail = [(x, btop(x) - 5) for x in range(bxL + 2, bxR - 1, 2)]
    dline(arr, rail, T1, 0.8)
    for px_ in (258, 284, 320, 356, 382):
        yt = int(round(btop(px_)))
        rect(arr, px_ - 1, yt - 8, px_ + 2, yt + 2, K1)
        set_px(arr, px_, yt - 9, G0)
        set_px(arr, px_, yt - 10, G1)
    # 桥中灯（小，暖）
    _lantern(arr, 320, int(round(btop(320))) - 14, 0.55, glow=True, glow_r=14, glow_s=0.5)
    # 桥头小灯：左青右红
    _lantern(arr, 262, 292, 0.62, glow=True, glow_r=13, glow_s=0.45)
    _lantern(arr, 378, 292, 0.62, glow=True, glow_r=13, glow_s=0.45)

    # 6) 两位剑客
    _duelist_left(arr, 178, 286)
    _duelist_right(arr, 464, 286)

    # 7) 两方旗幡（左青右朱，无字）
    line(arr, [(48, 208), (48, 288)], K1, 2)
    polygon(arr, [(48, 212), (86, 220), (80, 232), (88, 244), (48, 238)], J0)
    polygon(arr, [(48, 212), (82, 219), (80, 224), (48, 220)], J1)
    dline(arr, [(48, 212), (86, 220), (80, 232), (88, 244), (48, 238)], J2, 0.7)
    polygon(arr, [(64, 222), (69, 227), (64, 232), (59, 227)], O1)
    set_px(arr, 64, 227, J2)
    line(arr, [(48, 238), (44, 250)], J1, 2)
    line(arr, [(592, 208), (592, 288)], K1, 2)
    polygon(arr, [(592, 212), (554, 220), (560, 232), (552, 244), (592, 238)], R1)
    polygon(arr, [(592, 212), (558, 219), (560, 224), (592, 220)], R2)
    dline(arr, [(592, 212), (554, 220), (560, 232), (552, 244), (592, 238)], R3, 0.7)
    polygon(arr, [(576, 222), (581, 227), (576, 232), (571, 227)], O1)
    set_px(arr, 576, 227, R2)
    line(arr, [(592, 238), (596, 250)], R2, 2)

    # 8) 剑光在月前相交（两道虚线弧 + 中央星芒）
    for pts_, cols in [(_bezier((243, 201), (268, 162), (296, 146), (320, 136), 36), (J1, J2)),
                       (_bezier((399, 201), (374, 162), (344, 146), (320, 136), 36), (G1, G2))]:
        for i, (px_, py_) in enumerate(pts_):
            if BT4[int(py_) % H, int(px_) % W] < 0.84:
                arr[int(py_), int(px_)] = A(cols[i % 2])
    halo(arr, 320, 136, 42, O0, 0.26, 2.0)
    halo(arr, 320, 136, 26, O0, 0.5, 2.0)
    halo(arr, 320, 136, 14, G2, 0.5, 2.0)
    line(arr, [(310, 136), (330, 136)], O2, 1)
    line(arr, [(320, 128), (320, 144)], O2, 1)
    line(arr, [(314, 130), (326, 142)], G2, 1)
    line(arr, [(326, 130), (314, 142)], G2, 1)
    set_px(arr, 319, 135, G2)
    set_px(arr, 321, 137, G2)
    for (sx_, sy_) in [(309, 126), (332, 123), (335, 148), (304, 147), (320, 122), (320, 150)]:
        set_px(arr, sx_, sy_, O1)

    # 9) 萤火 / 光尘
    rngp = np.random.default_rng(1161)
    for i in range(30):
        gx = int(rngp.integers(20, 620)); gy = int(rngp.integers(170, 335))
        set_px(arr, gx, gy, [G1, G2, J2, O1][int(rngp.integers(0, 4))])

    # 10) 边缘暗区 + 顶带 + 底部
    wgt = (1 - smoothstep(30, 110, xx)) * 0.42
    wgt = np.maximum(wgt, smoothstep(540, 630, xx) * 0.42)
    wgt = np.maximum(wgt, (1 - smoothstep(24, 78, yy)) * 0.32)
    wgt = np.maximum(wgt, smoothstep(342, 360, yy) * 0.45)
    dither_veil(arr, wgt.astype(np.float32), K0, BT8)

    return arr


# ============================================================================
# 场景 10 · online —— 云海天门（紫霄夜、浮岛、重檐天门、封印金环）
# ============================================================================
ONLINE_PALETTE = [K0, K1, K2, T0, T1, T2, O0, O1, O2, G0, G1, G2, J0, J1, J2,
                  P0, P1, P2, R0, R1, R2, R3, F1, "#11162b", "#1c2340", _WOOD0]
_ID0, _ID1 = "#11162b", "#1c2340"


def _spirit_lamp(arr, x, y, s=1.0, glow=True, glow_r=16.0, glow_s=0.5):
    """天门灵灯：金玉色菱形灯，无字。"""
    if glow:
        halo(arr, x, y, glow_r, G0, glow_s, 1.9)
        halo(arr, x, y, glow_r * 0.55, G1, glow_s * 0.8, 2.0)
    r = 2.6 * s
    polygon(arr, [(x, y - r * 2), (x + r, y), (x, y + r * 2), (x - r, y)], G1)
    polygon(arr, [(x, y - r), (x + r * 0.55, y), (x, y + r), (x - r * 0.55, y)], G2)
    set_px(arr, int(round(x)), int(round(y)), O2)
    line(arr, [(x, y - r * 2), (x, y - r * 2 - 3)], G0, 1)
    line(arr, [(x, y + r * 2), (x, y + r * 2 + 5)], G0, 1)
    set_px(arr, int(round(x)), int(round(y + r * 2 + 6)), J2)
    set_px(arr, int(round(x)), int(round(y - r * 2 - 4)), G2)


def make_online(iteration=1):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]

    # 1) 紫霄夜空
    ramp_rows(arr, [(0, K0), (38, K1), (96, _ID0), (150, _ID1), (205, P0), (250, T0), (300, K2)],
              gamma=1.0, bayer=BT8)
    # 星河
    band = np.exp(-(((yy - (205 - 0.35 * xx)) / 32.0) ** 2))
    n1 = value_noise(W, H, 7, 3, 1201)
    dither_veil(arr, np.clip(band * (0.28 + 0.30 * n1), 0, 1).astype(np.float32), P1, BT8)
    dither_veil(arr, np.clip(band * 0.19 * n1, 0, 1).astype(np.float32), P2, BT8)
    dither_veil(arr, np.clip(band * 0.14 * (1 - n1), 0, 1).astype(np.float32), J0, BT8)

    halo(arr, 320, 88, 210, P0, 0.42, 1.8)
    halo(arr, 320, 88, 140, J0, 0.28, 1.9)
    halo(arr, 320, 88, 96, G0, 0.36, 1.9)
    halo(arr, 320, 88, 62, O0, 0.22, 2.0)
    stars(arr, 120, 1202, xr=(0, 640), yr=(0, 235), colors=[T2, T1, O0], avoid=[(320, 88, 56)], plus_frac=0.14)
    stars(arr, 30, 1203, xr=(20, 620), yr=(0, 200), colors=[O1, O2, P2], avoid=[(320, 88, 56)], plus_frac=0.45)
    _draw_moon(arr, 320, 88, 46, "pale", seed=1211)
    angm = np.arctan2(yy - 88, xx - 320)
    dm = np.hypot(xx - 320, yy - 88)
    rim_ = (dm <= 48.5) & (dm > 43.5) & (angm > -2.4) & (angm < 0.15)
    arr[rim_ & (BT4 < 0.55)] = A(G2)

    # 2) 高空云气
    fog_band(arr, 106, 158, _ID1, 0.5, seed=1212, x0=180, x1=460, cells=(5, 2), profile="sine")
    fog_band(arr, 120, 148, P0, 0.3, seed=1213, x0=220, x1=420, cells=(4, 1), profile="sine")
    fog_band(arr, 160, 236, P0, 0.24, seed=1214, x0=80, x1=560, cells=(6, 2), profile="sine")

    # 3) 远山（紫青）
    h_far = anchored_ridge(W, [(0, 42), (24, 34), (46, 52), (70, 38), (92, 56), (116, 44), (140, 30),
                               (166, 42), (190, 28), (220, 18), (250, 8), (280, 20), (310, 12),
                               (342, 8), (370, 18), (398, 10), (430, 24), (456, 40), (482, 30),
                               (508, 50), (534, 40), (560, 54), (586, 38), (612, 44), (638, 34), (640, 40)],
                             seed=1221, jag=1.7)
    draw_ridge(arr, 272, h_far, P0, rim_color=P2, facing="right", rim_density=0.5)
    fog_band(arr, 248, 298, T0, 0.36, seed=1222, cells=(8, 2))
    h_mid = anchored_ridge(W, [(0, 24), (30, 36), (58, 20), (86, 40), (114, 26), (140, 14),
                               (180, 20), (220, 6), (260, 2), (300, 6), (340, 2), (380, 6), (420, 18),
                               (454, 12), (486, 26), (518, 16), (552, 32), (580, 22), (612, 34), (640, 24)],
                           seed=1223, jag=1.6)
    draw_ridge(arr, 292, h_mid, K2, rim_color=T0, facing="right", rim_density=0.55)

    # 4) 云海底层
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [
        (80, 308, 120, 22, T0, 0.5, 1231), (260, 314, 130, 20, T0, 0.45, 1232),
        (390, 316, 120, 20, T0, 0.45, 1233), (560, 308, 120, 22, T0, 0.5, 1234),
        (160, 326, 110, 16, T1, 0.32, 1235), (480, 326, 110, 16, T1, 0.32, 1236),
    ]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)

    # 5) 浮空岛（左右）
    # 左岛
    polygon(arr, [(48, 236), (68, 228), (100, 224), (130, 226), (152, 234), (160, 244), (150, 258),
                  (140, 274), (126, 286), (114, 300), (104, 288), (88, 282), (74, 266), (60, 256),
                  (50, 246)], K1)
    dline(arr, [(48, 236), (68, 228), (100, 224), (130, 226), (152, 234), (160, 244)], T0, 0.8)
    dline(arr, [(60, 250), (80, 268), (86, 284)], K2, 0.9)
    dline(arr, [(120, 238), (132, 254), (128, 272)], K2, 0.9)
    # 岛上小亭
    rect(arr, 90, 214, 94, 232, K1)
    rect(arr, 110, 214, 114, 232, K1)
    draw_roof(arr, 102, 204, 22, 8, 11, tip=4, fill=K1, rim_l=T0, rim_r=G0, density=0.8)
    line(arr, [(102, 204), (102, 196)], G0, 1)
    set_px(arr, 102, 194, G1)
    for ccx, ccy, ll, sd_ in [(86, 232, 16, 21), (120, 232, 16, 22), (102, 224, 14, 23),
                              (76, 244, 14, 24), (134, 240, 14, 25), (112, 242, 13, 26)]:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 1240, [T0, T1, K2, P1], density=0.7)
    halo(arr, 102, 220, 16, G1, 0.35, 2.0)
    set_px(arr, 102, 220, G1)
    # 右岛
    polygon(arr, [(486, 250), (502, 236), (524, 230), (550, 228), (578, 232), (600, 242), (610, 254),
                  (598, 266), (584, 276), (568, 292), (554, 300), (546, 282), (526, 278), (510, 262)], K1)
    dline(arr, [(486, 250), (502, 236), (524, 230), (550, 228), (578, 232), (600, 242), (610, 254)], T0, 0.8)
    dline(arr, [(516, 246), (528, 266), (522, 284)], K2, 0.9)
    dline(arr, [(572, 240), (580, 256), (574, 272)], K2, 0.9)
    # 小塔
    for i, (ww, yy_) in enumerate([(12, 214), (9, 203)]):
        polygon(arr, [(550 - ww, yy_ + 10), (550 + ww, yy_ + 10), (550 + ww - 3, yy_), (550 - ww + 3, yy_)], K1)
        draw_roof(arr, 550, yy_ - 6, ww + 5, 5, ww - 3, tip=3, fill=K1, rim_l=T0, rim_r=G0, density=0.8)
    line(arr, [(550, 183), (550, 196)], G0, 1)
    set_px(arr, 550, 181, G1)
    _lit_window(arr, 549, 208, 3, 4, G1, G2, glow=True)
    for ccx, ccy, ll, sd_ in [(518, 244, 16, 31), (584, 250, 16, 32), (602, 246, 14, 33),
                              (530, 250, 13, 34), (566, 240, 13, 35)]:
        _pine_cluster(arr, ccx, ccy, ll, sd_ + 1250, [T0, T1, K2, P1], density=0.7)
    # 云绕岛底
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [(104, 274, 72, 16, T0, 0.6, 1261), (548, 282, 70, 16, T0, 0.6, 1262),
                                                  (96, 288, 60, 14, T1, 0.38, 1263), (552, 292, 60, 14, T1, 0.38, 1264)]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)

    # 6) 天门：台阶与平台
    # 台阶（从 316 到 360 逐级放大）
    for i in range(6):
        y0_ = 316 + i * 8
        y1_ = min(360, y0_ + 8)
        hw_ = 114 + i * 10
        polygon(arr, [(320 - hw_, y0_), (320 + hw_, y0_), (320 + hw_ + 4, y1_), (320 - hw_ - 4, y1_)],
                K1 if i % 2 else K2)
        dline(arr, [(320 - hw_, y0_), (320 + hw_, y0_)], T1, 0.7)
        dline(arr, [(320 - hw_ - 4, y1_), (320 + hw_ + 4, y1_)], K0, 0.8)
        for k in range(-4, 5):
            dline(arr, [(320 + k * hw_ / 4.4, y0_), (320 + k * (hw_ + 4) / 4.4, y1_)], K0, 0.55)
    # 平台
    polygon(arr, [(196, 300), (444, 300), (462, 318), (178, 318)], K2)
    dline(arr, [(196, 300), (444, 300)], T1, 0.9)
    dline(arr, [(178, 318), (462, 318)], T0, 0.9)
    for k in range(-4, 5):
        dline(arr, [(320 + k * 34, 300), (320 + k * 40, 318)], T0, 0.45)
    # 平台上仙纹
    for rxx, ryy in [(70, 5), (50, 4)]:
        pts_ = [(320 + rxx * math.cos(math.radians(a_)), 309 + ryy * math.sin(math.radians(a_)))
                for a_ in range(0, 361, 4)]
        dline(arr, pts_, G0, 0.32)

    # 7) 门柱
    for (px_, pw_, py0) in [(204, 16, 214), (430, 16, 214), (268, 13, 222), (359, 13, 222)]:
        rect(arr, px_, py0, px_ + pw_, 301, K1)
        rect(arr, px_, py0, px_ + max(2, pw_ // 4), 301, T0)
        rect(arr, px_ + pw_ - 2, py0, px_ + pw_, 301, K0)
        for gy_ in range(py0 + 6, 300, 22):
            rect(arr, px_, gy_, px_ + pw_, gy_ + 2, G0)
            set_px(arr, px_ + 1, gy_, G1)
        # 柱础
        rect(arr, px_ - 4, 296, px_ + pw_ + 4, 303, T0)
        dline(arr, [(px_ - 4, 296), (px_ + pw_ + 4, 296)], T1, 0.8)
    # 侧墙 + 格窗（左：222..268，右：372..418）
    for wx0_, wx1_ in [(222, 268), (372, 418)]:
        rect(arr, wx0_, 256, wx1_, 301, K2)
        dline(arr, [(wx0_, 256), (wx1_, 256)], T1, 0.7)
        # 窗
        wcx = (wx0_ + wx1_) // 2
        rect(arr, wcx - 14, 264, wcx + 14, 290, K1)
        for ggx in range(wcx - 12, wcx + 13, 6):
            line(arr, [(ggx, 266), (ggx, 288)], G0, 1)
            line(arr, [(ggx + 2, 266), (ggx + 2, 288)], G1, 1)
        for ggy in range(268, 289, 6):
            line(arr, [(wcx - 13, ggy), (wcx + 13, ggy)], G0, 1)
        halo(arr, wcx, 277, 22, G0, 0.3, 2.0)

    # 8) 中央门洞（紧闭，金色封印环）
    rect(arr, 281, 242, 359, 301, K1)
    rect(arr, 284, 250, 356, 301, K2)
    dline(arr, [(284, 250), (356, 250)], T1, 0.85)
    # 门扇
    for sx_ in (284, 320):
        rect(arr, sx_, 252, sx_ + 36, 301, K2)
        dline(arr, [(sx_, 252), (sx_, 301)], T0, 0.7)
    line(arr, [(320, 250), (320, 301)], G0, 2)
    set_px(arr, 320, 252, G1)
    # 门钉
    for gy_ in range(260, 298, 7):
        for gx_ in (291, 301, 311, 329, 339, 349):
            set_px(arr, gx_, gy_, G0)
            if (gx_ + gy_) % 3 == 0:
                set_px(arr, gx_, gy_ - 1, G1)
    # 门楣 / 匾额（无字，菱形云纹）
    rect(arr, 290, 230, 350, 250, K1)
    rect(arr, 294, 233, 346, 247, _ID0)
    dline(arr, [(294, 233), (346, 233), (346, 247), (294, 247), (294, 233)], G0, 0.9)
    polygon(arr, [(320, 235), (332, 240), (320, 245), (308, 240)], G0)
    polygon(arr, [(320, 237), (327, 240), (320, 243), (313, 240)], G1)
    set_px(arr, 320, 240, O2)
    for gx_ in (300, 340):
        line(arr, [(gx_, 238), (gx_, 242)], G0, 1)

    # 封印金环（中央，发光）
    halo(arr, 320, 279, 46, G0, 0.52, 1.9)
    halo(arr, 320, 279, 28, G1, 0.45, 1.9)
    for rr_ in (22, 16):
        pts_ = [(320 + rr_ * math.cos(math.radians(a_)), 279 + rr_ * math.cos(math.radians(a_)) * 0 + rr_ * math.sin(math.radians(a_)))
                for a_ in range(0, 361, 4)]
        dline(arr, pts_, G1 if rr_ == 22 else J1, 0.95)
    for k in range(8):
        a_ = k * math.pi / 4 + math.pi / 8
        line(arr, [(320 + 16 * math.cos(a_), 279 + 16 * math.sin(a_)),
                   (320 + 22 * math.cos(a_), 279 + 22 * math.sin(a_))], G0, 2)
    polygon(arr, [(320, 268), (328, 279), (320, 290), (312, 279)], G1)
    polygon(arr, [(320, 272), (324, 279), (320, 286), (316, 279)], G2)
    set_px(arr, 320, 279, O2)
    for k in range(4):
        a_ = k * math.pi / 2 + math.pi / 4
        set_px(arr, int(round(320 + 29 * math.cos(a_))), int(round(279 + 29 * math.sin(a_))), O1)

    # 9) 三重飞檐
    # 侧檐
    for ccx in (244, 396):
        draw_roof(arr, ccx, 224, 50, 14, 22, tip=6, fill=K1, rim_l=T1, rim_r=G1, density=0.85, ridge_color=G0)
        line(arr, [(ccx - 16, 222), (ccx - 18, 216), (ccx - 22, 214)], G0, 2)
        line(arr, [(ccx + 16, 222), (ccx + 18, 216), (ccx + 22, 214)], G0, 2)
        set_px(arr, ccx - 22, 213, G1); set_px(arr, ccx + 22, 213, G1)
    # 主檐
    draw_roof(arr, 320, 190, 88, 23, 34, tip=9, fill=K1, rim_l=T1, rim_r=G1, density=0.9, ridge_color=G1)
    line(arr, [(320 - 44, 187), (320 - 50, 180), (320 - 55, 178)], G0, 2)
    line(arr, [(320 + 44, 187), (320 + 50, 180), (320 + 55, 178)], G0, 2)
    set_px(arr, 320 - 55, 177, G1); set_px(arr, 320 + 55, 177, G1)
    # 斗拱带
    for k in range(-38, 39, 8):
        rect(arr, 320 + k, 212, 320 + k + 4, 218, G0)
        rect(arr, 320 + k + 1, 213, 320 + k + 3, 216, _ID1)
    # 楼身
    rect(arr, 296, 164, 344, 196, K2)
    dline(arr, [(296, 164), (344, 164)], T1, 0.85)
    dline(arr, [(296, 164), (296, 196)], T1, 0.7)
    for wx_ in (302, 316, 331):
        _lit_window(arr, wx_, 170, 8, 14, G1, G2, glow=True)
    for px_ in (296, 318, 342):
        rect(arr, px_ - 2, 164, px_ + 3, 196, R1)
    # 上檐
    draw_roof(arr, 320, 146, 46, 18, 20, tip=7, fill=K1, rim_l=T1, rim_r=G1, density=0.9, ridge_color=G1)
    # 宝顶
    line(arr, [(320, 128), (320, 143)], G0, 2)
    ellipse(arr, 320, 124, 5, 5, G1)
    set_px(arr, 318, 122, G2)
    set_px(arr, 320, 116, G2)
    line(arr, [(320, 117), (320, 120)], G1, 1)
    halo(arr, 320, 123, 20, G1, 0.45, 2.0)

    # 10) 灵灯：檐下与台阶边
    for (lx_, ly_, ls_) in [(212, 244, 0.9), (428, 244, 0.9), (258, 221, 0.75), (382, 221, 0.75),
                             (292, 216, 0.62), (348, 216, 0.62)]:
        line(arr, [(lx_, ly_ - 13), (lx_, ly_ - 10)], G0, 1)
        _spirit_lamp(arr, lx_, ly_, ls_, glow=True, glow_r=16, glow_s=0.45)
    for (lx_, ly_) in [(230, 343), (410, 343), (196, 355), (444, 355)]:
        _spirit_lamp(arr, lx_, ly_, 0.65, glow=True, glow_r=12, glow_s=0.4)

    # 11) 鹤 / 光尘
    _crane(arr, 178, 112, 0.82, O1, O0)
    _crane(arr, 205, 134, 0.6, O1, P2)
    _crane(arr, 468, 120, 0.74, O1, O0)
    _crane(arr, 438, 150, 0.55, O1, P2)
    # 流星
    dline(arr, [(74, 92), (112, 76)], O1, 0.8)
    set_px(arr, 74, 92, O2)
    set_px(arr, 72, 93, G2)

    # 12) 门脚云气 + 萤光 + 暗角
    for (cx_, cy_, rx_, ry_, cc_, den_, sd_) in [(250, 312, 70, 16, T0, 0.55, 1271), (390, 314, 70, 16, T0, 0.55, 1272),
                                                  (150, 332, 90, 18, T1, 0.36, 1273), (492, 334, 90, 18, T1, 0.36, 1274)]:
        _cloud_puff(arr, cx_, cy_, rx_, ry_, cc_, den_, sd_)
    fog_band(arr, 330, 360, T1, 0.14, seed=1281, cells=(8, 2), profile="sine")
    rngp = np.random.default_rng(1291)
    for i in range(36):
        gx = int(rngp.integers(0, 640)); gy = int(rngp.integers(120, 338))
        set_px(arr, gx, gy, [G1, G2, J2, O1, P2][int(rngp.integers(0, 5))])

    wgt = (1 - smoothstep(26, 96, xx)) * 0.42
    wgt = np.maximum(wgt, smoothstep(544, 626, xx) * 0.42)
    wgt = np.maximum(wgt, (1 - smoothstep(24, 76, yy)) * 0.36)
    wgt = np.maximum(wgt, smoothstep(342, 360, yy) * 0.42)
    dither_veil(arr, wgt.astype(np.float32), K0, BT8)

    return arr


# ============================================================================
# 纹章 / 分隔符：Inkscape 矢量 → PIL 像素化
# ============================================================================
EMBLEM_PALETTE = [K0, K1, K2, T0, T1, T2, O0, O1, O2, R0, R1, R2, R3, F1, G0, G1, G2, J0, J1, J2, "#6e2220"]
DIVIDER_PALETTE = [K0, T0, O0, O1, O2, G0, G1, G2, R1, R2, R3, F1]


def _run_inkscape(svg_path, png_path, width):
    """调用 Inkscape 命令行，把矢量 SVG 导出为指定宽度的透明 PNG。"""
    if not INKSCAPE.exists():
        raise RuntimeError(f"找不到 Inkscape: {INKSCAPE}")
    cmd = [str(INKSCAPE), "--export-type=png", f"--export-width={width}",
           f"--export-filename={png_path}", str(svg_path)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=180)


def _map_to_palette(rgb_float, palette):
    """把浮点 RGB 图逐像素映射到限色板（欧氏距离最近色）。"""
    pal = np.array([RGB(h) for h in palette], dtype=np.float32)
    flat = rgb_float.reshape(-1, 3).astype(np.float32)
    out = np.empty(len(flat), dtype=np.int32)
    step = 32768
    for i in range(0, len(flat), step):
        chunk = flat[i:i + step]
        d = ((chunk[:, None, :] - pal[None, :, :]) ** 2).sum(axis=-1)
        out[i:i + step] = d.argmin(axis=1)
    return pal[out].astype(np.uint8).reshape(rgb_float.shape)


def build_brand():
    """emblem.svg → Inkscape 1024 → 256 逻辑像素 → 2x = 512x512 RGBA。
    divider.svg → Inkscape 512x24 → 透明阈值 + 限色。"""
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    BRAND_DIR.mkdir(parents=True, exist_ok=True)

    # ---- emblem ----
    raw = SRC_DIR / "emblem_inkscape_1024.png"
    _run_inkscape(SRC_DIR / "emblem.svg", raw, 1024)
    im = Image.open(raw).convert("RGBA")
    assert im.size == (1024, 1024), im.size
    a = np.asarray(im, dtype=np.float32)
    alpha = a[..., 3] / 255.0
    # 4x4 分区平均（1024 → 256 逻辑像素），按 alpha 加权颜色，避免透明边发黑
    al = alpha.reshape(256, 4, 256, 4).mean(axis=(1, 3))
    pr = (a[..., :3] * alpha[..., None]).reshape(256, 4, 256, 4, 3).mean(axis=(1, 3))
    col = pr / np.maximum(al[..., None], 1e-5)
    opaque = al >= 0.42
    q = _map_to_palette(col, EMBLEM_PALETTE)
    q[~opaque] = 0
    rgba256 = np.dstack([q, np.where(opaque, 255, 0).astype(np.uint8)])
    # 轻微清边：去掉孤立 1px 噪点（只保留周围 8 邻域 >=1 个不透明像素者）
    op = rgba256[..., 3] > 0
    nb = np.zeros_like(op, dtype=np.int32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            nb += np.roll(np.roll(op.astype(np.int32), dy, axis=0), dx, axis=1)
    drop = op & (nb == 0)
    rgba256[drop] = 0
    Image.fromarray(rgba256, "RGBA").save(SRC_DIR / "emblem_pixel_256.png")
    big = np.repeat(np.repeat(rgba256, 2, axis=0), 2, axis=1)
    assert big.shape == (512, 512, 4)
    Image.fromarray(big, "RGBA").save(BRAND_DIR / "emblem.png", optimize=True)
    ef = np.asarray(Image.open(BRAND_DIR / "emblem.png").convert("RGBA"))
    ecols = len({tuple(int(v) for v in c) for c in np.unique(ef[..., :3][ef[..., 3] > 0], axis=0)})
    print(f"[brand] emblem        512x512 RGBA  alpha={'0/255 only' if set(np.unique(ef[...,3])) <= {0,255} else 'soft'}  colors={ecols}")
    # 2x2 块一致性
    eb = big.reshape(256, 2, 256, 2, 4)
    assert np.all(eb == eb[:, :1, :, :1, :])

    # ---- divider ----
    draw_raw = SRC_DIR / "divider_inkscape_512.png"
    _run_inkscape(SRC_DIR / "divider.svg", draw_raw, 512)
    dim = Image.open(draw_raw).convert("RGBA")
    assert dim.size == (512, 24), dim.size
    da = np.asarray(dim, dtype=np.float32)
    dalpha = da[..., 3] >= 110
    dq = _map_to_palette(da[..., :3], DIVIDER_PALETTE)
    dq[~dalpha] = 0
    dout = np.dstack([dq, np.where(dalpha, 255, 0).astype(np.uint8)])
    Image.fromarray(dout, "RGBA").save(BRAND_DIR / "divider.png", optimize=True)
    df = np.asarray(Image.open(BRAND_DIR / "divider.png").convert("RGBA"))
    print(f"[brand] divider       512x24  RGBA  opaque={int((df[...,3]>0).sum())} px  colors={len(np.unique(df[..., :3][df[...,3]>0], axis=0))}")

    return ef, df


# ============================================================================
# 联系表 + 元数据
# ============================================================================
PREVIEW_ITEMS = [
    ("title", "标题 · 血月孤剑", "左侧 300px 暗区 · 右侧人物/血月", "title"),
    ("hub", "落雁镇", "夜景水乡 · 石桥灯火 · 残月雁阵", "hub"),
    ("hero_select", "三命格 · 问心台", "孤鸿剑 / 青囊葫芦 / 玄门太极三碑", "hero_select"),
    ("battle_bamboo", "月夜竹林", "两侧竹影夹道 · 中央留空 · 残月冷光", "battle_bamboo"),
    ("battle_temple", "月夜古寺", "重檐殿宇 · 老松 · 中庭留白", "battle_temple"),
    ("battle_cliff", "云海山巅", "断崖石台 · 星河残月 · 云海孤松", "battle_cliff"),
    ("alchemy", "百草丹房", "丹炉暖光 · 左侧与中央暗区留面板", "alchemy"),
    ("cultivation", "山巅闭关", "周天星环 · 九窍光点 · 打坐剪影", "cultivation"),
    ("lan", "同袍论剑", "双人对峙 · 石桥 · 一青一红旗幡", "lan"),
    ("online", "云海天门", "紫霄星河 · 浮岛 · 封印天门", "online"),
]

BG_SAFE_ZONES = {
    "title": "左 300px 全暗（logo/菜单），右 300–640 为人物+血月；顶部 60px 低对比",
    "hub": "顶部 ~70px、左侧 ~180px、底部 ~40px 压暗；镇景主在右中下",
    "hero_select": "顶部 80px、左右各 ~100px 与底部 30px 压暗；三碑在一、三、五等分处",
    "battle_bamboo": "中央 x=120–520 / y=70–290 留空并轻压暗；资源在两侧+顶部垂叶",
    "battle_temple": "中庭 x=140–480 / y=80–290 留空；殿宇在右、松树在左",
    "battle_cliff": "中央 x=180–500 / y=100–300 为天空+云海留空；崖体在两侧",
    "alchemy": "左侧 x<330 与中央为暗墙/暗区（面板）；丹炉暖光集中在 x=420–570",
    "cultivation": "左 x<160 / 右 x>500 为暗区（面板）；中心星环+坐者为主视觉；顶部 80px 压暗",
    "lan": "顶部 80px 暗带；左右为对峙者/旗幡，中央为月与剑光；底部 40px 压暗",
    "online": "顶部 80px、左右各 ~80px、底部 ~40px 压暗；天门居中",
}


def make_preview(out_path=None):
    """把 10 张背景 + 纹章/分隔符拼成 docs/art_backgrounds_preview.png 联系表。"""
    if out_path is None:
        out_path = DOCS_DIR / "art_backgrounds_preview.png"
    Wt, Ht = 1600, 1120
    sheet = Image.new("RGB", (Wt, Ht), "#080b11")
    # 背景轻微竖向抖动渐变
    grad = np.zeros((Ht, Wt, 3), dtype=np.uint8)
    ramp_rows(grad, [(0, "#0a0e15"), (250, "#0c1219"), (600, "#0b1017"), (Ht, "#080b11")],
              gamma=1.0, bayer=BT8)
    sheet = Image.fromarray(grad, "RGB")
    d = ImageDraw.Draw(sheet)

    f_title = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "MaShanZheng.ttf"), 56)
    f_h2 = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "MaShanZheng.ttf"), 30)
    f_cn = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "FusionPixel12.ttf"), 20)
    f_cn_s = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "FusionPixel12.ttf"), 15)
    f_en = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "FusionPixel12.ttf"), 14)
    f_big = ImageFont.truetype(str(ROOT / "assets" / "fonts" / "MaShanZheng.ttf"), 40)

    # Header
    d.text((44, 14), "一个武侠梦 — 背景与纹章总览", font=f_title, fill="#efe6ce")
    d.text((48, 86), "ORIGINAL PIXEL-ART BACKGROUNDS  ·  LOGICAL 640×360  →  NEAREST 2×  →  1280×720",
           font=f_en, fill="#9a7a3f")
    d.text((1556, 32), "10 SCENES  ·  BRAND MARKS", font=f_en, fill="#c9a457", anchor="ra")
    d.text((1556, 54), "limited palette · hard edges · Bayer dither", font=f_en, fill="#436967", anchor="ra")
    d.line([(44, 110), (1556, 110)], fill="#29474a", width=1)

    # Background grid 5 x 2
    cols, x0, gap, tw, th = 5, 44, 20, 288, 162
    row_y = [124, 366]
    for i, (name, cn_title, cn_sub, _) in enumerate(PREVIEW_ITEMS):
        r, c = divmod(i, cols)
        x = x0 + c * (tw + gap)
        y = row_y[r]
        fp = BG_DIR / f"{name}.png"
        im = Image.open(fp).convert("RGB")
        assert im.size == (1280, 720), (name, im.size)
        # 精确 2 倍缩小到 640x360，再一半 -> 320x180? 用 288 宽：LANCZOS 只用于联系表缩略图
        thumb = im.resize((tw, th), Image.Resampling.LANCZOS)
        # 细边框
        d.rectangle([x - 2, y - 2, x + tw + 1, y + th + 1], outline="#29474a", width=1)
        sheet.paste(thumb, (x, y))
        # 顶部高光线
        d.line([(x - 1, y - 1), (x + tw, y - 1)], fill="#436967")
        # 序号
        d.rectangle([x, y, x + 27, y + 21], fill="#080b11")
        d.text((x + 6, y + 2), f"{i + 1:02d}", font=f_en, fill="#c9a457")
        # 色数
        arr18 = np.asarray(im)
        ncol = len(np.unique(arr18.reshape(-1, 3), axis=0))
        d.text((x + tw - 2, y + th + 7), f"{ncol} 色", font=f_en, fill="#436967", anchor="ra")
        d.text((x, y + th + 6), cn_title, font=f_cn, fill="#efe6ce")
        d.text((x, y + th + 30), cn_sub, font=f_cn_s, fill="#b8c2b6")
        d.text((x, y + th + 50), f"{name}.png · 1280×720", font=f_en, fill="#436967")

    # divider
    d.line([(44, 612), (1556, 612)], fill="#29474a", width=1)

    # Brand band
    by = 636
    d.text((44, by - 8), "纹章 / 血月孤剑", font=f_h2, fill="#d9d2bd")
    # emblem backdrop panel
    panel = Image.new("RGB", (288, 288), "#0b1118")
    sheet.paste(panel, (44, by + 36))
    d.rectangle([43, by + 35, 44 + 288, by + 36 + 288], outline="#29474a")
    em = Image.open(BRAND_DIR / "emblem.png").convert("RGBA")
    # 256 preview
    em256 = em.resize((256, 256), Image.Resampling.LANCZOS)
    sheet.paste(em256, (60, by + 52), em256)
    d.text((46, by + 330), "emblem.png · 512×512 · RGBA 透明底", font=f_cn_s, fill="#b8c2b6")
    d.text((46, by + 352), "emblem.svg → Inkscape → 256px → 2x", font=f_en, fill="#436967")

    bx = 356
    d.text((bx, by + 44), "以墨环、血月、孤剑、远山与孤雁，",
           font=f_cn, fill="#d9d2bd")
    d.text((bx, by + 74), "落成一枚 512×512 透明底标题纹章。",
           font=f_cn, fill="#d9d2bd")
    d.text((bx, by + 114), "VECTOR → INKSCAPE → PIXEL", font=f_en, fill="#c9a457")
    # emblem at 96 and 64 for UI scale reference
    for (sz, sx, sy) in [(96, bx, by + 140), (64, bx + 112, by + 172)]:
        e2 = em.resize((sz, sz), Image.Resampling.LANCZOS)
        sheet.paste(e2, (sx, sy), e2)
        d.rectangle([sx - 1, sy - 1, sx + sz, sy + sz], outline="#1b3036")
    d.text((bx + 190, by + 150), "96 px / 64 px", font=f_en, fill="#436967")
    d.text((bx + 190, by + 176), "UI 实际使用尺寸参考", font=f_cn_s, fill="#436967")

    # divider showcase
    dv = Image.open(BRAND_DIR / "divider.png").convert("RGBA")
    assert dv.size == (512, 24), dv.size
    d.text((bx, by + 262), "分隔符 / divider.png", font=f_h2, fill="#d9d2bd")
    d.rectangle([bx - 4, by + 304, bx + 512 + 4, by + 304 + 24 + 8], fill="#0b1118", outline="#1b3036")
    sheet.paste(dv, (bx, by + 308), dv)
    d.text((bx, by + 344), "512×24 · 透明底 · 云纹金线 + 中心朱砂菱印", font=f_cn_s, fill="#b8c2b6")
    d.text((bx + 530, by + 306), "divider.svg", font=f_en, fill="#436967")

    # notes
    d.line([(44, 1072), (1556, 1072)], fill="#1b3036", width=1)
    d.text((44, 1080), "全部画面为原创程序化像素绘制（tools/art_backgrounds.py）；无外部图片素材、无文字。",
           font=f_cn_s, fill="#436967")
    d.text((1556, 1080), "contact sheet · generated by art_backgrounds.py", font=f_en, fill="#436967", anchor="ra")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, optimize=True)
    print(f"[preview] {out_path.name}  {Wt}x{Ht}")
    return out_path


def validate_outputs():
    """尺寸、RGBA、限色、2x 像素块的最终校验，打印并返回报告 dict。"""
    report = {"backgrounds": {}, "brand": {}}
    names = list(SCENES.keys())
    for name in names:
        fp = BG_DIR / f"{name}.png"
        im = Image.open(fp).convert("RGB")
        assert im.size == (1280, 720), (name, im.size)
        arr = np.asarray(im)
        blocks = arr.reshape(360, 2, 640, 2, 3)
        assert np.all(blocks == blocks[:, :1, :, :1, :]), f"{name}: blocks not 2x nearest"
        cols = len(np.unique(arr.reshape(-1, 3), axis=0))
        assert cols <= 32, (name, cols)
        nc_ok = cols == len(np.unique(np.asarray(Image.open(fp).convert("RGB")).reshape(-1, 3), axis=0))
        report["backgrounds"][name] = {"size": [1280, 720], "colors": int(cols), "block2x": True}
        print(f"[check] bg  {name:14s} 1280x720  block2x=True  colors={cols}")
    for bn, exp in [("emblem.png", (512, 512)), ("divider.png", (512, 24))]:
        fp = BRAND_DIR / bn
        im = Image.open(fp)
        assert im.mode == "RGBA" and im.size == exp, (bn, im.mode, im.size)
        a = np.asarray(im)[..., 3]
        assert a.min() == 0, bn
        assert len(np.unique(a)) <= 2, (bn, np.unique(a))
        report["brand"][bn] = {"size": list(exp), "rgba": True, "alpha_values": [0, 255]}
        print(f"[check] brand {bn:12s} {exp[0]}x{exp[1]} RGBA  alpha=0/255")
    return report


# ============================================================================
# 主入口
# ============================================================================
SCENES = {
    "title": make_title,
    "hub": make_hub,
    "hero_select": make_hero_select,
    "battle_bamboo": make_battle_bamboo,
    "battle_temple": make_battle_temple,
    "battle_cliff": make_battle_cliff,
    "alchemy": make_alchemy,
    "cultivation": make_cultivation,
    "lan": make_lan,
    "online": make_online,
}

PALETTES = {
    "title": TITLE_PALETTE,
    "hub": HUB_PALETTE,
    "hero_select": HERO_PALETTE,
    "battle_bamboo": BAMBOO_PALETTE,
    "battle_temple": TEMPLE_PALETTE,
    "battle_cliff": CLIFF_PALETTE,
    "alchemy": ALCHEMY_PALETTE,
    "cultivation": CULTIVATION_PALETTE,
    "lan": LAN_PALETTE,
    "online": ONLINE_PALETTE,
}


def build_backgrounds(only=None):
    names = list(SCENES.keys()) if not only else [n.strip() for n in only if n.strip()]
    for name in names:
        if name not in SCENES:
            print(f"[skip] unknown scene: {name}")
            continue
        arr = SCENES[name]()
        save_scene(name, arr, PALETTES.get(name))
        iter_notes(name, arr)


def main(argv=None):
    ap = argparse.ArgumentParser(description="《一个武侠梦》背景与纹章绘制")
    ap.add_argument("--only", default="", help="逗号分隔的场景名，只重绘这些")
    ap.add_argument("--skip-brand", action="store_true")
    ap.add_argument("--skip-preview", action="store_true")
    args = ap.parse_args(argv)
    only = [s for s in args.only.split(",") if s.strip()] if args.only else None
    build_backgrounds(only)
    if not args.skip_brand and not only:
        build_brand()
    if not args.skip_preview and not only:
        make_preview()
    if not only:
        validate_outputs()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

