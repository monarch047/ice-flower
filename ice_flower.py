#!/usr/bin/env python3
"""Ice Flower on a Frozen Lake — procedural Python art & video generator.

Every crack, crystal facet, lotus petal, aurora curtain, snowflake, and star
is drawn deterministically with NumPy and Pillow, paired with scrolling
syntax-highlighted source code synchronized to each visual act.
"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


# ---------------------------------------------------------------------------
# Core animation math (also featured in the scrolling code panel)
# ---------------------------------------------------------------------------

def sm(a: float, b: float, x):
    """Quintic smoothstep easing."""
    t = np.clip((x - a) / max(1e-6, b - a), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def wave(r, start: float):
    """Accelerating radial crack front along the frozen lake."""
    a, b = 3.3, 1.1
    root = np.sqrt(b * b + 4.0 * a * np.maximum(0.0, r - 0.3))
    return start + (root - b) / (2.0 * a)


def path(t: float, *kv: tuple[float, float]) -> float:
    """Monotone PCHIP-style cubic spline through (time, value) keyframes."""
    x, y = np.array(kv, float).T
    if not x[0] < t < x[-1]:
        return float(y[0] if t <= x[0] else y[-1])
    h = np.diff(x)
    d = np.diff(y) / h
    p = np.maximum(d[:-1] * d[1:], 0.0)
    m = np.zeros(len(x))
    q = d[:-1] + d[1:] + (p == 0)
    m[1:-1] = 2.0 * p / q
    i = int(np.searchsorted(x, t, "right") - 1)
    s = (t - x[i]) / h[i]
    u, v = m[i] * h[i], m[i + 1] * h[i]
    e = y[i + 1] - y[i]
    r = u + v - 2.0 * e
    f = u + s * (e - u - r + s * r)
    return float(y[i] + s * f)


def flakes(p: np.ndarray, t0, t1, goal: np.ndarray, axis: np.ndarray, t: float) -> np.ndarray:
    """Swirl frost particles along a spiral arc into a luminous galaxy."""
    x = np.clip((t - t0) / np.maximum(1e-6, t1 - t0), 0.0, 1.0)
    e = x * x * x * (x * (x * 6.0 - 15.0) + 10.0)
    a, b = p - axis, goal - axis
    ra = np.hypot(a[:, 0], a[:, 2])
    rb = np.hypot(b[:, 0], b[:, 2])
    fa = np.arctan2(a[:, 2], a[:, 0])
    fb = np.arctan2(b[:, 2], b[:, 0])
    turn = (fb - fa + np.pi) % (2.0 * np.pi)
    f = fa + (turn - np.pi) * e + 1.25 * np.sin(np.pi * e)
    r = ra + (rb - ra) * e
    y = p[:, 1] * (1.0 - e) + goal[:, 1] * e
    return np.stack([axis[0] + r * np.cos(f), y, axis[2] + r * np.sin(f)], axis=-1)


def frost(t: float, hit: np.ndarray | float, speed: float = 1.0, lag: float = 0.52):
    """Exponential crack propagation followed by smooth refreezing."""
    hit_arr = np.asarray(hit, dtype=np.float64)
    active = t >= hit_arr
    grow = np.where(active, 1.0 - np.exp(-np.maximum(0.0, t - hit_arr) / lag), 0.0)
    heal = 1.0 - sm(10.6, 12.6, t)
    return speed * grow * heal


# ---------------------------------------------------------------------------
# Helpers: fonts, syntax highlighting, procedural sprites
# ---------------------------------------------------------------------------

def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/ubuntu/UbuntuMono-B.ttf" if bold else "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


CODE_SNIPPET = """def wave(r, start):
    a, b = 3.3, 1.1
    root = np.sqrt(b * b + 4 * a * (r - .3))
    return start + (root - b) / (2 * a)

def path(t, *kv):
    x, y = np.array(kv, float).T
    if not x[0] < t < x[-1]:
        return float(y[0] if t <= x[0] else y[-1])
    h = np.diff(x)
    d = np.diff(y) / h
    p = np.maximum(d[:-1] * d[1:], 0)
    m = np.zeros(len(x))
    q = d[:-1] + d[1:] + (p == 0)
    m[1:-1] = 2 * p / q
    i = np.searchsorted(x, t, "right") - 1
    s = (t - x[i]) / h[i]
    u, v = m[i] * h[i], m[i + 1] * h[i]
    e = y[i + 1] - y[i]
    r = u + v - 2 * e
    f = u + s * (e - u - r + s * r)
    return float(y[i] + s * f)

def bloom(tiers, t):
    open_f = path(t, (0.8, 0), (2.4, .22), (4.8, 1))
    for k, n, pitch, scale in tiers:
        ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
        tilt = pitch * (0.28 + 0.72 * open_f)
        emit_crystal_petals(ang, tilt, scale, k)

def aurora(x, t):
    shimmer = np.sin(x * 3.1 + t * .62) * .6
    curtain = np.sin(x * 7.4 - t * .45) * .35
    return np.clip(shimmer + curtain + .5, 0, 1)

def flakes(p, t0, t1, goal, axis, t):
    x = np.clip((t - t0) / (t1 - t0), 0, 1)
    e = x ** 3 * (x * (6 * x - 15) + 10)
    a, b = p - axis, goal - axis
    ra = np.hypot(a[:, 0], a[:, 2])
    rb = np.hypot(b[:, 0], b[:, 2])
    fa = np.arctan2(a[:, 2], a[:, 0])
    fb = np.arctan2(b[:, 2], b[:, 0])
    turn = (fb - fa + np.pi) % (2 * np.pi)
    f = fa + (turn - np.pi) * e + 1.25 * np.sin(np.pi * e)
    r = ra + (rb - ra) * e
    y = p[:, 1] * (1 - e) + goal[:, 1] * e
    return np.stack([axis[0] + r * np.cos(f),
                     y,
                     axis[2] + r * np.sin(f)], -1)

def frost(t, hit, speed=3.5, lag=.55):
    if t < hit:
        return 0.
    grow = 1 - math.exp(-(t - hit) / lag)
    heal = 1 - sm(10.6, 12.6, t)
    return speed * grow * heal
"""

_KW = {"def", "return", "if", "not", "else", "for", "in", "and", "or"}
_TOKEN_RE = re.compile(r'("[^"]*"|\'[^\']*\'|\b\d+(?:\.\d+)?|\.\d+\b|\b[A-Za-z_]\w*\b|\s+|.)')


def _tokenize_line(line: str) -> list[tuple[str, tuple[int, int, int]]]:
    tokens = []
    after_def = False
    for m in _TOKEN_RE.finditer(line):
        tok = m.group(0)
        if tok in _KW:
            color = (146, 202, 255)
            after_def = tok == "def"
        elif after_def and tok.strip():
            color = (210, 238, 255)
            after_def = False
        elif tok.startswith(('"', "'")):
            color = (244, 194, 168)
        elif re.fullmatch(r'\d+(?:\.\d+)?|\.\d+', tok):
            color = (238, 198, 152)
        elif tok in {"np", "math"}:
            color = (138, 218, 224)
        elif tok in {"+", "-", "*", "/", "=", "<", ">", "(", ")", "[", "]", "{", "}", ",", ":", "."}:
            color = (136, 174, 210)
        else:
            color = (206, 222, 240)
        tokens.append((tok, color))
    return tokens


def _make_snowflake_sprite(size: int = 64, arms: int = 6, variant: int = 0) -> np.ndarray:
    """Create a crisp RGBA geometric 6-armed snowflake sprite."""
    s = size * 2
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx = cy = s / 2.0
    rad = s * 0.42
    w_main = max(2, int(s * (0.028 if variant % 2 == 0 else 0.022)))
    w_branch = max(1, int(s * 0.018))
    for k in range(arms):
        ang = k * (2.0 * math.pi / arms)
        dx, dy = math.cos(ang), math.sin(ang)
        ex, ey = cx + dx * rad, cy + dy * rad
        draw.line([(cx, cy), (ex, ey)], fill=(238, 249, 255, 255), width=w_main)
        for frac, blen in [(0.34, 0.25), (0.60, 0.22), (0.82, 0.11)]:
            bx, by = cx + dx * rad * frac, cy + dy * rad * frac
            for side in (-1, 1):
                ba = ang + side * (math.pi / 3.0 if variant % 3 != 1 else math.pi / 3.5)
                tx, ty = bx + math.cos(ba) * rad * blen, by + math.sin(ba) * rad * blen
                draw.line([(bx, by), (tx, ty)], fill=(212, 240, 255, 240), width=w_branch)
        if variant % 2 == 0:
            px, py = -dy, dx
            p_base = (cx + dx * rad * 0.86, cy + dy * rad * 0.86)
            p_tip = (cx + dx * rad * 1.04, cy + dy * rad * 1.04)
            p_l = (cx + dx * rad * 0.95 + px * rad * 0.065, cy + dy * rad * 0.95 + py * rad * 0.065)
            p_r = (cx + dx * rad * 0.95 - px * rad * 0.065, cy + dy * rad * 0.95 - py * rad * 0.065)
            draw.polygon([p_base, p_l, p_tip, p_r], fill=(246, 252, 255, 240))
    r_c = rad * 0.15
    draw.ellipse([cx - r_c, cy - r_c, cx + r_c, cy + r_c], fill=(255, 255, 255, 235))
    img = img.filter(ImageFilter.GaussianBlur(radius=0.6)).resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32) / 255.0


def _make_glow_sprite(size: int = 64, color=(190, 230, 255), power: float = 2.6, hot_core: float = 0.22) -> np.ndarray:
    yy, xx = np.mgrid[0:size, 0:size]
    c = (size - 1) / 2.0
    d = np.hypot(xx - c, yy - c) / max(1.0, c)
    g = np.clip(1.0 - d, 0.0, 1.0) ** power
    core = np.clip(1.0 - d * 2.8, 0.0, 1.0) ** 3.2
    out = np.zeros((size, size, 3), dtype=np.float32)
    for ch in range(3):
        out[..., ch] = (g * color[ch] + core * 255.0 * hot_core) / 255.0
    return out


# ---------------------------------------------------------------------------
# Procedural scene asset generator (cached once per render)
# ---------------------------------------------------------------------------

class IceFlowerScene:
    def __init__(self, width: int = 720, height: int = 1280, duration: float = 16.5, seed: int = 2026):
        self.W = width
        self.H = height
        self.H_ART = int(height * 0.72)
        self.duration = duration
        self.rng = np.random.default_rng(seed)

        # Normalized sprite bank (restrained hot cores so peach & cyan hues stay lush)
        self.flakes_bank = [_make_snowflake_sprite(64, variant=i) for i in range(4)]
        self.glow_blue = _make_glow_sprite(64, (98, 186, 255), 2.5, hot_core=0.10)
        self.glow_warm = _make_glow_sprite(64, (255, 162, 146), 2.3, hot_core=0.20)
        self.glow_cyan = _make_glow_sprite(64, (88, 224, 255), 2.8, hot_core=0.12)
        self.glow_amber = _make_glow_sprite(64, (242, 164, 108), 2.5, hot_core=0.16)

        self._init_cracks()
        self._init_stars()
        self._init_horizon()
        self._init_lake_flowers()
        self._init_particles()
        self._init_ambient_snow()
        self._init_code_panel()

    def _init_cracks(self) -> None:
        rng = self.rng
        segments = []  # (x0, z0, x1, z1, r_mid, width_scale, is_primary)

        def grow(x, z, ang, length, depth, w_scale, primary):
            if depth <= 0 or length < 0.08:
                return
            steps = 4 if primary else 2
            cx, cz, ca = x, z, ang
            for _ in range(steps):
                seg_len = (length / steps) * rng.uniform(0.75, 1.25)
                ca += rng.uniform(-0.36, 0.36)
                nx, nz = cx + math.cos(ca) * seg_len, cz + math.sin(ca) * seg_len
                r_mid = math.hypot((cx + nx) * 0.5, (cz + nz) * 0.5)
                segments.append((cx, cz, nx, nz, r_mid, w_scale, primary))
                if rng.random() < (0.64 if primary else 0.42):
                    branch_ang = ca + rng.choice([-1, 1]) * rng.uniform(0.42, 1.12)
                    grow(nx, nz, branch_ang, seg_len * rng.uniform(0.82, 1.5), depth - 1, w_scale * 0.68, False)
                cx, cz = nx, nz

        n_main = 16
        for i in range(n_main):
            ang = i * (2.0 * math.pi / n_main) + rng.uniform(-0.18, 0.18)
            grow(0.0, 0.0, ang, rng.uniform(2.6, 5.2), 3, 1.0, True)

        # Voronoi-like cross-fracture webbing across foreground and mid-lake
        for r_ring in [0.55, 1.05, 1.65, 2.35, 3.25]:
            k = int(12 + r_ring * 6)
            angs = np.linspace(0, 2 * np.pi, k, endpoint=False) + rng.uniform(-0.16, 0.16, k)
            rs = r_ring * rng.uniform(0.82, 1.18, k)
            pts = np.stack([rs * np.cos(angs), rs * np.sin(angs)], axis=-1)
            for j in range(k):
                if rng.random() < 0.78:
                    p0, p1 = pts[j], pts[(j + 1) % k]
                    rm = float(np.hypot((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5))
                    segments.append((float(p0[0]), float(p0[1]), float(p1[0]), float(p1[1]), rm, 0.52, False))

        self.cracks = segments
        self.crack_hits = np.array([wave(s[4], 0.04) for s in segments], dtype=np.float64)

        # Secondary dark ice crack overlay for Acts I & V anchored at the flower heart
        web = []
        W, H = self.W, self.H_ART
        cx, cy = W * 0.5, H * 0.66

        def grow2d(x, y, ang, length, depth):
            if depth <= 0 or length < 16:
                return
            steps = 3
            for _ in range(steps):
                sl = (length / steps) * rng.uniform(0.75, 1.25)
                ang += rng.uniform(-0.34, 0.34)
                nx, ny = x + math.cos(ang) * sl, y + math.sin(ang) * sl
                r_norm = math.hypot((x + nx) * 0.5 - cx, (y + ny) * 0.5 - cy) / (W * 0.45)
                web.append((x, y, nx, ny, r_norm, depth))
                if rng.random() < 0.62:
                    grow2d(nx, ny, ang + rng.choice([-1, 1]) * rng.uniform(0.45, 1.05), sl * 1.15, depth - 1)
                x, y = nx, ny

        for i in range(13):
            a = i * (2 * math.pi / 13.0) + rng.uniform(-0.18, 0.18)
            grow2d(cx, cy, a, rng.uniform(W * 0.35, W * 0.72), 3)
        self.web_cracks = web
        self.web_hits = np.array([wave(s[4] * 1.6, 0.02) for s in web], dtype=np.float64)

    def _init_stars(self) -> None:
        rng = self.rng
        n = 210
        self.star_x = rng.uniform(0.0, self.W, n)
        self.star_y = rng.uniform(0.0, self.H_ART * 0.92, n)
        self.star_r = rng.choice([0.8, 1.1, 1.5, 2.0, 2.6], size=n, p=[0.44, 0.28, 0.16, 0.08, 0.04])
        self.star_phase = rng.uniform(0.0, 2 * np.pi, n)
        self.star_speed = rng.uniform(1.0, 3.0, n)
        self.star_tint = rng.uniform(0.0, 1.0, n)

    def _init_horizon(self) -> None:
        rng = self.rng
        W, HA = self.W, self.H_ART
        xs = np.linspace(0, W, 280)

        def alpine_ridge(amp: float, freqs: list[tuple[float, float, float]], peaks: list[tuple[float, float, float]]) -> np.ndarray:
            y = np.zeros_like(xs)
            for f, a, p in freqs:
                y += np.abs(np.sin(xs * f / W * np.pi + p)) * a * amp
            for px, pw, ph in peaks:
                dist = np.abs(xs - px * W) / (pw * W)
                # Sharp angular alpine pyramid profile + subtle ridge serration
                cone = np.maximum(0.0, 1.0 - dist) ** 1.35 * (ph * amp)
                serr = 1.0 + 0.08 * np.sin(xs * 0.09 + px * 17.0)
                y += cone * serr
            return -y

        self.mt_xs = xs
        self.mt_far = alpine_ridge(
            HA * 0.19,
            [(2.4, 0.18, 0.5), (5.9, 0.11, 1.4), (13.0, 0.045, 2.7), (29.0, 0.018, 0.9)],
            [(0.72, 0.18, 0.88), (0.56, 0.13, 0.56), (0.14, 0.21, 0.65), (0.91, 0.15, 0.52)],
        )
        self.mt_near = alpine_ridge(
            HA * 0.10,
            [(3.1, 0.24, 2.1), (7.2, 0.14, 0.7), (16.5, 0.055, 1.8)],
            [(0.30, 0.19, 0.42), (0.85, 0.20, 0.48), (0.04, 0.14, 0.38)],
        )

        # Jagged snow highlight ridges directly derived from the far alpine peak shape
        self.snow_facets = []
        for px, pw, ph in [(0.72, 0.16, 0.88), (0.56, 0.11, 0.56), (0.14, 0.18, 0.65)]:
            cx = px * W
            idx_c = int(np.argmin(np.abs(xs - cx)))
            idx_l = int(np.argmin(np.abs(xs - (cx - pw * W * 0.62))))
            idx_r = int(np.argmin(np.abs(xs - (cx + pw * W * 0.52))))
            self.snow_facets.append((idx_l, idx_c, idx_r))

        # Pine treeline along far shore
        n_trees = 130
        self.tree_x = np.linspace(-10, W + 10, n_trees) + rng.uniform(-2.5, 2.5, n_trees)
        self.tree_h = rng.uniform(11, 28, n_trees) * (W / 720.0)
        clear = np.abs(self.tree_x - W * 0.42) < W * 0.055
        self.tree_h[clear] *= 0.42

    def _init_lake_flowers(self) -> None:
        rng = self.rng
        flowers = []
        # Perspective-spread field across the ENTIRE lake surface from z=1.1 to z=16.0
        z_bands = [
            (1.1, 2.0, 5, 2.2),
            (2.1, 3.3, 8, 3.4),
            (3.4, 5.0, 11, 4.9),
            (5.1, 7.6, 15, 6.8),
            (7.7, 11.2, 18, 9.6),
            (11.3, 15.8, 22, 13.0),
        ]
        for z0, z1, count, spread in z_bands:
            xs = np.linspace(-spread, spread, count) + rng.uniform(-0.38, 0.38, count)
            for x in xs:
                z = float(rng.uniform(z0, z1))
                if math.hypot(x, z) < 1.05:
                    continue
                delay = float(wave(math.hypot(x * 0.55, z * 0.45), 5.3) + rng.uniform(-0.22, 0.25))
                flowers.append({
                    "x": float(x),
                    "z": z,
                    "scale": float(rng.uniform(0.62, 1.02)),
                    "rot": float(rng.uniform(0, 2 * np.pi)),
                    "delay": delay,
                    "tint": float(rng.uniform(0.0, 1.0)),
                })
        flowers.sort(key=lambda f: f["z"], reverse=True)
        self.lake_flowers = flowers

    def _init_particles(self) -> None:
        rng = self.rng
        n = 3600
        ang = rng.uniform(0, 2 * np.pi, n)
        rad = np.abs(rng.normal(0.32, 0.85, n))
        px = rad * np.cos(ang)
        py = rng.uniform(-0.1, 0.9, n)
        pz = rad * np.sin(ang)
        self.p_start = np.stack([px, py, pz], axis=-1)

        # Tilted wide luminous spiral galaxy vortex
        arm = rng.integers(0, 3, n)
        u = rng.random(n) ** 0.72
        gr = 0.06 + u * 2.55
        ga = arm * (2 * np.pi / 3.0) + gr * 2.15 + rng.normal(0, 0.42, n)
        gx = gr * np.cos(ga)
        gz = gr * np.sin(ga)
        gy = rng.normal(0, 0.16 + 0.12 * (1 - u), n) + 0.25
        self.p_goal = np.stack([gx, gy, gz], axis=-1)
        self.p_size = rng.choice([1.2, 1.8, 2.5, 3.6], size=n, p=[0.46, 0.30, 0.16, 0.08])
        self.p_warm = rng.random(n) < 0.20
        self.p_phase = rng.uniform(0, 2 * np.pi, n)
        self.p_t0 = rng.uniform(9.5, 10.5, n)
        self.p_t1 = self.p_t0 + rng.uniform(1.6, 2.5, n)

        # Crisp vortex snowflake sprites
        nf = 110
        fu = rng.random(nf) ** 0.78
        fr = 0.12 + fu * 2.25
        fa = rng.uniform(0, 2 * np.pi, nf)
        self.vf_start = np.stack([rng.uniform(-1.8, 1.8, nf), rng.uniform(-0.3, 1.4, nf), rng.uniform(-0.9, 2.0, nf)], axis=-1)
        self.vf_goal = np.stack([fr * np.cos(fa), rng.normal(0.25, 0.42, nf), fr * np.sin(fa)], axis=-1)
        self.vf_size = rng.uniform(14, 52, nf) * (self.W / 720.0)
        self.vf_variant = rng.integers(0, len(self.flakes_bank), nf)
        self.vf_phase = rng.uniform(0, 2 * np.pi, nf)

    def _init_ambient_snow(self) -> None:
        rng = self.rng
        n = 58
        self.amb_x = rng.uniform(0, self.W, n)
        self.amb_y = rng.uniform(0, self.H_ART, n)
        self.amb_vy = rng.uniform(14, 38, n) * (self.H / 1280.0)
        self.amb_vx = rng.uniform(-10, 10, n)
        self.amb_size = rng.uniform(6, 19, n) * (self.W / 720.0)
        self.amb_alpha = rng.uniform(0.28, 0.80, n)
        self.amb_variant = rng.integers(0, len(self.flakes_bank), n)

    def _init_code_panel(self) -> None:
        self.code_lines = CODE_SNIPPET.strip("\n").splitlines()
        self.line_h = max(16, int(self.H * 0.0175))
        font_sz = max(11, int(self.H * 0.0132))
        self.code_font = _load_font(font_sz, bold=False)

        pad_x = int(self.W * 0.042)
        total_h = (len(self.code_lines) + 20) * self.line_h
        img = Image.new("RGB", (self.W, total_h), (5, 10, 20))
        draw = ImageDraw.Draw(img)

        y = int(self.line_h * 1.4)
        for line in self.code_lines:
            x = pad_x
            for tok, col in _tokenize_line(line):
                draw.text((x, y), tok, font=self.code_font, fill=col)
                bbox = draw.textbbox((0, 0), tok, font=self.code_font)
                x += bbox[2] - bbox[0]
            y += self.line_h

        self.code_strip = np.asarray(img, dtype=np.float32)
        self.code_h = self.H - self.H_ART
        self.code_pad_x = pad_x

        self.line_groups = [
            (0.0, 2.5, (0, 4)),     # wave()
            (2.5, 5.8, (5, 22)),    # path()
            (5.8, 7.6, (23, 29)),   # bloom()
            (7.6, 10.2, (30, 34)),  # aurora()
            (10.2, 13.8, (35, 49)), # flakes()
            (13.8, 17.0, (50, 56)), # frost()
        ]

    # -----------------------------------------------------------------------
    # True perspective camera toward horizon_y
    # -----------------------------------------------------------------------

    def _camera(self, t: float) -> dict[str, float]:
        pull = float(sm(5.5, 8.6, t) * (1.0 - sm(10.2, 11.7, t)))
        cam_dist = path(t, (0.0, 2.35), (2.8, 2.15), (5.8, 2.10), (8.3, 3.15), (10.1, 3.05), (11.5, 2.6), (16.5, 2.4))
        cam_y = path(t, (0.0, 1.05), (3.0, 0.96), (5.8, 0.92), (8.3, 1.38), (10.1, 1.32), (12.0, 1.25), (16.5, 1.15))
        horizon_y = self.H_ART * (0.28 + 0.04 * pull)
        fov = self.W * (1.08 - 0.16 * pull)
        return {
            "dist": cam_dist,
            "y": cam_y,
            "horizon": horizon_y,
            "fov": fov,
            "pull": pull,
        }

    def _project_xz(self, x: float, y: float, z: float, cam: dict[str, float]) -> tuple[float, float, float]:
        """True pinhole projection: as z -> inf, lake plane (y=0) meets horizon_y."""
        dz = z + cam["dist"]
        if dz < 0.18:
            return -9999.0, -9999.0, -1.0
        s = cam["fov"] / dz
        sx = self.W * 0.5 + x * s
        sy = cam["horizon"] + ((cam["y"] - y) * s)
        return sx, sy, s

    # -----------------------------------------------------------------------
    # Background, sky, aurora, mountains, cabin
    # -----------------------------------------------------------------------

    def _render_sky_and_lake_base(self, t: float, cam: dict[str, float]) -> np.ndarray:
        H, W = self.H_ART, self.W
        yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        xx = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
        pull = cam["pull"]
        hy = cam["horizon"] / H

        img = np.zeros((H, W, 3), dtype=np.float32)

        is_sky = np.clip((hy + 0.015 - yy) / 0.03, 0.0, 1.0)
        sky_t = np.clip(yy / max(0.05, hy), 0.0, 1.0)
        sky_r = 4.0 + (42.0 * sky_t ** 1.5) * (0.22 + 0.78 * pull)
        sky_g = 11.0 + (68.0 * sky_t ** 1.45) * (0.22 + 0.78 * pull)
        sky_b = 26.0 + (104.0 * sky_t ** 1.30) * (0.30 + 0.70 * pull)

        # Frozen lake gradient: luminous misty teal near far shore -> dark glass slate foreground
        lake_t = np.clip((yy - hy) / max(0.05, 1.0 - hy), 0.0, 1.0)
        lake_r = 5.0 + (26.0 * (1.0 - lake_t) ** 2.1) * (0.2 + 0.8 * pull)
        lake_g = 12.0 + (60.0 * (1.0 - lake_t) ** 1.9) * (0.22 + 0.78 * pull)
        lake_b = 24.0 + (88.0 * (1.0 - lake_t) ** 1.7) * (0.28 + 0.72 * pull)

        img[..., 0] = sky_r * is_sky + lake_r * (1.0 - is_sky)
        img[..., 1] = sky_g * is_sky + lake_g * (1.0 - is_sky)
        img[..., 2] = sky_b * is_sky + lake_b * (1.0 - is_sky)

        # Subtle cool frosty mist pool around center
        d2 = ((xx - 0.5) * 1.15) ** 2 + ((yy - 0.56) * 1.45) ** 2
        pool = np.exp(-d2 * 7.2) * (0.30 + 0.24 * (1.0 - pull))
        img[..., 0] += pool * 22.0
        img[..., 1] += pool * 52.0
        img[..., 2] += pool * 86.0

        # Aurora Borealis curtains during Act III
        if pull > 0.01:
            aur_mask = np.clip((hy + 0.01 - yy) / 0.07, 0.0, 1.0) * pull
            y_band1 = 0.035 + 0.088 * np.sin(xx * 5.2 + t * 0.42 + 0.7) + 0.028 * np.cos(xx * 11.2 - t * 0.30)
            d1 = yy - y_band1
            ray1 = 0.50 + 0.50 * np.sin(xx * 46.0 + t * 1.15 + np.sin(xx * 8.5) * 2.8)
            b1 = np.where(d1 < 0, np.exp(d1 * 16.0), np.exp(-d1 * 48.0)) * ray1

            y_band2 = 0.018 + 0.072 * np.cos(xx * 4.3 - t * 0.35 + 1.4)
            d2_a = yy - y_band2
            ray2 = 0.48 + 0.52 * np.cos(xx * 36.0 - t * 0.85)
            b2 = np.where(d2_a < 0, np.exp(d2_a * 15.0), np.exp(-d2_a * 52.0)) * ray2

            fade_x = np.maximum(0.0, np.sin(np.pi * np.clip(xx, 0.0, 1.0))) ** 0.42
            a1 = b1 * aur_mask * fade_x * 0.82
            a2 = b2 * aur_mask * fade_x * 0.54
            top_v = np.clip((0.14 - yy) / 0.14, 0.0, 1.0)
            img[..., 0] += a1 * (32.0 + 98.0 * top_v) + a2 * (78.0 + 90.0 * top_v)
            img[..., 1] += a1 * (222.0 - 65.0 * top_v) + a2 * (180.0 - 45.0 * top_v)
            img[..., 2] += a1 * (168.0 + 62.0 * top_v) + a2 * (238.0)

            # Soft green/teal aurora reflection band on the upper frozen lake
            refl = np.exp(-((yy - (hy + 0.08)) / 0.14) ** 2) * np.clip((yy - hy) / 0.03, 0.0, 1.0) * pull
            shimmer = 0.55 + 0.45 * np.sin(xx * 22.0 + t * 0.9)
            img[..., 0] += refl * shimmer * 14.0
            img[..., 1] += refl * shimmer * 52.0
            img[..., 2] += refl * shimmer * 46.0

            # Delicate misty fog right along the distant shoreline base
            shore_mist = np.exp(-((yy - hy) / 0.032) ** 2) * pull
            img[..., 0] += shore_mist * 42.0
            img[..., 1] += shore_mist * 72.0
            img[..., 2] += shore_mist * 98.0

        return img

    def _draw_mountains_and_cabin(self, base: Image.Image, t: float, cam: dict[str, float]) -> None:
        pull = cam["pull"]
        if pull < 0.02:
            return
        draw = ImageDraw.Draw(base, "RGBA")
        hy = cam["horizon"]
        W, H = self.W, self.H_ART
        alpha_m = int(255 * min(1.0, pull * 1.15))

        # Far misty mountain range
        pts_far = [(0, hy + 6)]
        for x, y_off in zip(self.mt_xs, self.mt_far):
            pts_far.append((float(x), float(hy + y_off * pull)))
        pts_far.append((W, hy + 6))
        draw.polygon(pts_far, fill=(32, 54, 80, int(alpha_m * 0.94)))

        # Crisp moonlit snow faces anchored directly to the real mountain ridge vertices
        for il, ic, ir in self.snow_facets:
            xl, yl = float(self.mt_xs[il]), float(hy + self.mt_far[il] * pull)
            xc, yc = float(self.mt_xs[ic]), float(hy + self.mt_far[ic] * pull)
            xr, yr = float(self.mt_xs[ir]), float(hy + self.mt_far[ir] * pull)
            # Mid-ridge spine sweeping down toward the lake valley
            mid_spine = [(xc, yc)]
            for frac, dx_f in [(0.30, -0.05), (0.62, 0.04), (0.94, -0.02)]:
                mid_spine.append((xc + (xr - xl) * dx_f, yc + (hy - yc) * frac))
            left_face = [mid_spine[0]] + [(float(self.mt_xs[j]), float(hy + self.mt_far[j] * pull)) for j in range(ic - 1, il - 1, -2)] + [(float(self.mt_xs[il]), hy)] + list(reversed(mid_spine[1:]))
            right_face = [mid_spine[0]] + mid_spine[1:] + [(float(self.mt_xs[ir]), hy)] + [(float(self.mt_xs[j]), float(hy + self.mt_far[j] * pull)) for j in range(ir, ic, -2)]
            draw.polygon(left_face, fill=(168, 206, 234, int(alpha_m * 0.34)))
            draw.polygon(right_face, fill=(14, 28, 48, int(alpha_m * 0.48)))
            draw.line(mid_spine, fill=(214, 238, 255, int(alpha_m * 0.34)), width=1)

        # Near darker ridge
        pts_near = [(0, hy + 8)]
        for x, y_off in zip(self.mt_xs, self.mt_near):
            pts_near.append((float(x), float(hy + y_off * pull)))
        pts_near.append((W, hy + 8))
        draw.polygon(pts_near, fill=(13, 27, 42, alpha_m))

        # Pine treeline along shoreline
        tree_col = (9, 20, 32, int(alpha_m * 0.96))
        for tx, th in zip(self.tree_x, self.tree_h):
            h = th * pull
            w = h * 0.33
            draw.polygon([(float(tx), float(hy - h)), (float(tx - w), float(hy + 3)), (float(tx + w), float(hy + 3))], fill=tree_col)

        # Tiny warm glowing lakeside cabin
        cab_x = W * 0.42
        cab_w = 15 * (W / 720.0) * pull
        cab_h = 9 * (W / 720.0) * pull
        draw.rectangle([cab_x - cab_w, hy - cab_h, cab_x + cab_w, hy + 2], fill=(22, 22, 30, alpha_m))
        draw.polygon([(cab_x - cab_w * 1.25, hy - cab_h), (cab_x, hy - cab_h * 2.0), (cab_x + cab_w * 1.25, hy - cab_h)], fill=(18, 22, 30, alpha_m))
        draw.line([(cab_x - cab_w * 1.25, hy - cab_h), (cab_x, hy - cab_h * 2.0), (cab_x + cab_w * 1.25, hy - cab_h)], fill=(198, 222, 240, int(alpha_m * 0.72)), width=2)
        flicker = 0.88 + 0.12 * math.sin(t * 7.2) * math.cos(t * 3.1)
        wx0, wx1 = cab_x - cab_w * 0.30, cab_x + cab_w * 0.30
        wy0, wy1 = hy - cab_h * 0.78, hy - cab_h * 0.24
        draw.rectangle([wx0, wy0, wx1, wy1], fill=(255, int(196 * flicker), int(92 * flicker), alpha_m))
        # Amber shimmering reflection on lake ice
        for k in range(1, 10):
            ry = hy + k * 6.5 * (H / 920.0) * pull
            rw = cab_w * (0.48 + 0.16 * math.sin(t * 2.4 + k)) * (1.0 - k / 12.0)
            ra = int(alpha_m * 0.45 * (1.0 - k / 10.5))
            draw.line([(cab_x - rw, ry), (cab_x + rw, ry)], fill=(255, 194, 96, ra), width=2)

    # -----------------------------------------------------------------------
    # Ice fractures (both perspective lake web & full-canvas close-up web)
    # -----------------------------------------------------------------------

    def _draw_cracks(self, draw: ImageDraw.ImageDraw, t: float, cam: dict[str, float]) -> None:
        pull = cam["pull"]
        # 1. Close-up full-canvas dark cracked ice web (Acts I, II & V)
        web_vis = (1.0 - pull * 0.92) * (1.0 - 0.58 * float(sm(10.0, 11.8, t)) + 0.32 * float(sm(13.6, 15.0, t)))
        if web_vis > 0.03:
            g_web = frost(t, self.web_hits, speed=1.0, lag=0.45)
            # Keep faint glowing scar in finale
            if t > 12.5:
                g_web = np.maximum(g_web, 0.55 * float(sm(13.2, 14.8, t)))
            for (x0, y0, x1, y1, r_norm, depth), g in zip(self.web_cracks, g_web):
                if g <= 0.01:
                    continue
                px1 = x0 + (x1 - x0) * g
                py1 = y0 + (y1 - y0) * g
                dist_fade = np.clip(1.08 - r_norm * 0.52, 0.18, 1.0)
                a = int(np.clip((105 + 32 * depth) * g * dist_fade * web_vis, 0, 185))
                if a < 4:
                    continue
                w = max(1, int(round((depth * 0.9) * (self.W / 720.0))))
                draw.line([(x0, y0), (px1, py1)], fill=(62, 148, 206, int(a * 0.42)), width=w + 2)
                draw.line([(x0, y0), (px1, py1)], fill=(154, 218, 248, a), width=w)

        # 2. Perspective cracks on the frozen lake surface during Act III pullback
        lake_vis = pull * (1.0 - 0.65 * float(sm(10.0, 11.6, t)))
        if lake_vis > 0.03:
            grow_vals = frost(t, self.crack_hits, speed=1.0, lag=0.45)
            for (x0, z0, x1, z1, _rm, ws, primary), g in zip(self.cracks, grow_vals):
                if g <= 0.01:
                    continue
                sx0, sy0, s0 = self._project_xz(x0, 0.0, z0, cam)
                sx1, sy1, s1 = self._project_xz(x1, 0.0, z1, cam)
                if s0 < 0 or s1 < 0:
                    continue
                if max(sy0, sy1) < cam["horizon"] + 2 or min(sy0, sy1) > self.H_ART + 30:
                    continue
                depth_fade = np.clip((s0 - 30.0) / 300.0, 0.12, 1.0)
                a = int(np.clip((155 if primary else 88) * g * depth_fade * lake_vis, 0, 195))
                if a < 4:
                    continue
                w = max(1, int(round((2.4 if primary else 1.2) * ws * (self.W / 720.0))))
                draw.line([(sx0, sy0), (sx1, sy1)], fill=(64, 162, 220, int(a * 0.42)), width=w + 2)
                draw.line([(sx0, sy0), (sx1, sy1)], fill=(166, 228, 255, a), width=w)

    # -----------------------------------------------------------------------
    # 3D Translucent Lotus Ice Flower (smooth curved multi-segment petals)
    # -----------------------------------------------------------------------

    def _draw_ice_flower(
        self,
        draw: ImageDraw.ImageDraw,
        cx: float,
        cy: float,
        scale: float,
        open_f: float,
        t: float,
        alpha_mul: float = 1.0,
        rot_offset: float = 0.0,
        detail: str = "hero",
        reflect: bool = False,
        tint_shift: float = 0.0,
    ) -> None:
        if alpha_mul <= 0.02 or scale < 5.0:
            return

        if detail == "hero":
            tiers = [
                # (num_petals, length, width, base_pitch, tip_curl, angle_offset, warmth)
                (12, 1.12, 0.34, 1.16, 0.24, 0.10, 0.16),
                (10, 0.88, 0.31, 0.84, 0.16, 0.42, 0.42),
                (8,  0.60, 0.26, 0.44, 0.08, 0.18, 0.78),
            ]
            tilt_cam = 0.44 + 0.03 * math.sin(t * 0.65)
            yaw_base = rot_offset + t * 0.09
            s_vals = [0.0, 0.22, 0.45, 0.70, 0.88, 1.0]
            widths = [0.14, 0.68, 1.00, 0.82, 0.40, 0.0]
        else:
            tiers = [
                (9, 1.00, 0.34, 1.08, 0.18, 0.0, 0.22),
                (6, 0.64, 0.26, 0.56, 0.08, 0.52, 0.68),
            ]
            tilt_cam = 0.42
            yaw_base = rot_offset + math.sin(t * 0.4 + rot_offset) * 0.08
            s_vals = [0.0, 0.36, 0.72, 1.0]
            widths = [0.16, 0.96, 0.72, 0.0]

        cos_t, sin_t = math.cos(tilt_cam), math.sin(tilt_cam)
        refl_sign = -1.0 if reflect else 1.0
        alpha_base = alpha_mul * (0.28 if reflect else 1.0)

        def proj3(vx: float, vy: float, vz: float) -> tuple[float, float, float]:
            ry = vy * cos_t - vz * sin_t
            rz = vy * sin_t + vz * cos_t
            p = 3.8 / max(1.0, 3.8 + rz * 0.50)
            return cx + vx * scale * p, cy - ry * scale * p * refl_sign, rz

        petals = []
        for n_pet, plen, pwid, b_pitch, curl, a_off, warmth in tiers:
            for k in range(n_pet):
                az = yaw_base + a_off + k * (2.0 * math.pi / n_pet)
                pitch = b_pitch * (0.22 + 0.78 * open_f)
                petals.append((math.sin(az), az, plen, pwid, pitch, curl, warmth))
        petals.sort(key=lambda item: item[0], reverse=True)

        for _sz, az, plen, pwid, pitch, curl, warmth in petals:
            ca, sa = math.cos(az), math.sin(az)
            rx, rz = -sa, ca
            len_now = plen * (0.38 + 0.62 * open_f)
            wid_now = pwid * (0.48 + 0.52 * open_f)

            mid_pts, left_pts, right_pts = [], [], []
            for s, wf in zip(s_vals, widths):
                w = wf * wid_now
                ang = pitch + curl * (s * s) * open_f
                r_dist = s * len_now * math.sin(ang)
                h_dist = s * len_now * math.cos(ang) - 0.11 * s * s * open_f
                cup = 0.09 * w
                mx, my, mz = r_dist * ca, h_dist, r_dist * sa
                pm = proj3(mx, my, mz)
                pl = proj3(mx - rx * w, my + cup, mz - rz * w)
                pr = proj3(mx + rx * w, my + cup, mz + rz * w)
                mid_pts.append((pm[0], pm[1]))
                left_pts.append((pl[0], pl[1]))
                right_pts.append((pr[0], pr[1]))

            light = 0.52 + 0.48 * math.cos(az - 0.85)
            wm = min(1.0, warmth * (1.0 - 0.18 * open_f) + tint_shift * 0.16)
            r_col = int(np.clip(92 + 128 * wm * 0.72 + 44 * light, 0, 240))
            g_col = int(np.clip(144 + 48 * light + 16 * wm, 0, 238))
            b_col = int(np.clip(212 + 32 * light - 22 * wm, 0, 250))
            a_fill = int(np.clip((108 + 42 * light) * alpha_base, 0, 215))

            l_poly = left_pts + list(reversed(mid_pts))
            r_poly = mid_pts + list(reversed(right_pts))
            draw.polygon(l_poly, fill=(min(255, r_col + 22), min(255, g_col + 26), min(255, b_col + 20), a_fill))
            draw.polygon(r_poly, fill=(max(0, r_col - 18), max(0, g_col - 10), min(255, b_col + 8), int(a_fill * 0.84)))

            # Warm blush-peach core glow tucked inside the petal root
            if wm > 0.22:
                core_a = int(np.clip(126 * wm * alpha_base, 0, 175))
                draw.polygon([mid_pts[0], left_pts[1], mid_pts[2], mid_pts[1]], fill=(255, 178, 168, core_a))
                draw.polygon([mid_pts[0], mid_pts[1], mid_pts[2], right_pts[1]], fill=(242, 158, 162, int(core_a * 0.86)))

            # Delicate crystalline Fresnel edge + glowing spine vein
            rim_a = int(np.clip(198 * alpha_base, 0, 235))
            rim_w = 2 if detail == "hero" else 1
            outline = left_pts + list(reversed(right_pts)) + [left_pts[0]]
            draw.line(outline, fill=(208, 240, 255, rim_a), width=rim_w)
            draw.line(mid_pts, fill=(238, 250, 255, int(rim_a * 0.72)), width=1)

        if not reflect:
            r_heart = scale * (0.14 + 0.04 * open_f)
            draw.ellipse([cx - r_heart, cy - r_heart * 0.70, cx + r_heart, cy + r_heart * 0.70],
                         fill=(255, 188, 176, int(162 * alpha_base)))
            r_core = r_heart * 0.48
            draw.ellipse([cx - r_core, cy - r_core * 0.68, cx + r_core, cy + r_core * 0.68],
                         fill=(255, 236, 228, int(205 * alpha_base)))

    # -----------------------------------------------------------------------
    # Faceted Hexagonal Crystal Cluster (Act I bud & Act V closing gem)
    # -----------------------------------------------------------------------

    def _draw_crystal_cluster(self, draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, t: float, alpha: float, angle: float = -0.35) -> None:
        if alpha <= 0.02:
            return
        shards = [
            (0.0,   0.0,  1.18, 0.34, angle,        0.78),
            (-0.22, 0.14, 0.78, 0.24, angle - 0.50, 0.42),
            (0.24,  0.10, 0.84, 0.25, angle + 0.48, 0.28),
            (-0.34, 0.22, 0.48, 0.16, angle - 0.90, 0.20),
            (0.36,  0.24, 0.52, 0.18, angle + 0.88, 0.36),
        ]
        for ox, oy, length, width, tilt, wm in shards:
            shimmer = 0.88 + 0.12 * math.sin(t * 2.2 + tilt * 3.0)
            ca, sa = math.cos(tilt - math.pi / 2.0), math.sin(tilt - math.pi / 2.0)
            px, py = -sa, ca
            bx, by = cx + ox * scale, cy + oy * scale
            L, Wd = length * scale, width * scale

            base_l = (bx - px * Wd * 0.75, by - py * Wd * 0.75)
            base_r = (bx + px * Wd * 0.75, by + py * Wd * 0.75)
            sh_l = (bx + ca * L * 0.72 - px * Wd, by + sa * L * 0.72 - py * Wd)
            sh_r = (bx + ca * L * 0.72 + px * Wd, by + sa * L * 0.72 + py * Wd)
            sh_m = (bx + ca * L * 0.76 + px * Wd * 0.08, by + sa * L * 0.76 + py * Wd * 0.08)
            tip = (bx + ca * L, by + sa * L)

            a_l = int(np.clip(138 * alpha * shimmer, 0, 225))
            a_r = int(np.clip(98 * alpha * shimmer, 0, 200))
            a_edge = int(np.clip(220 * alpha * shimmer, 0, 245))

            draw.polygon([base_l, sh_l, tip, sh_m, (bx, by)], fill=(96, 168, 224, a_l))
            draw.polygon([base_r, sh_r, tip, sh_m, (bx, by)], fill=(54, 118, 188, a_r))
            core_pts = [
                (bx + ca * L * 0.14 - px * Wd * 0.42, by + sa * L * 0.14 - py * Wd * 0.42),
                (bx + ca * L * 0.48 - px * Wd * 0.36, by + sa * L * 0.48 - py * Wd * 0.36),
                (bx + ca * L * 0.64, by + sa * L * 0.64),
                (bx + ca * L * 0.42 + px * Wd * 0.34, by + sa * L * 0.42 + py * Wd * 0.34),
            ]
            draw.polygon(core_pts, fill=(255, int(162 + 38 * wm), 140, int(138 * wm * alpha * shimmer)))
            draw.line([base_l, sh_l, tip, sh_r, base_r, base_l], fill=(208, 242, 255, a_edge), width=2)
            draw.line([(bx, by), sh_m, tip], fill=(238, 250, 255, int(a_edge * 0.85)), width=1)
            draw.line([sh_l, sh_m, sh_r], fill=(186, 234, 255, int(a_edge * 0.65)), width=1)

    # -----------------------------------------------------------------------
    # Fast additive sprite stamping in NumPy
    # -----------------------------------------------------------------------

    @staticmethod
    def _stamp_add(canvas: np.ndarray, sprite: np.ndarray, cx: float, cy: float, size: float, intensity: float) -> None:
        if intensity <= 0.01 or size < 2.0:
            return
        H, W = canvas.shape[:2]
        s = max(2, int(round(size)))
        x0 = int(round(cx - s * 0.5))
        y0 = int(round(cy - s * 0.5))
        if x0 >= W or y0 >= H or x0 + s <= 0 or y0 + s <= 0:
            return
        if s != sprite.shape[0]:
            sp_u8 = (sprite * 255.0).astype(np.uint8)
            sp = np.asarray(Image.fromarray(sp_u8).resize((s, s), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        else:
            sp = sprite

        sx0, sy0 = max(0, -x0), max(0, -y0)
        dx0, dy0 = max(0, x0), max(0, y0)
        dx1, dy1 = min(W, x0 + s), min(H, y0 + s)
        sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)
        if dx1 <= dx0 or dy1 <= dy0:
            return

        patch = sp[sy0:sy1, sx0:sx1]
        rgb = patch[..., :3] * patch[..., 3:4] if patch.shape[2] == 4 else patch
        canvas[dy0:dy1, dx0:dx1] += rgb * intensity * 255.0

    # -----------------------------------------------------------------------
    # Scrolling syntax-highlighted Python code panel
    # -----------------------------------------------------------------------

    def _render_code_panel(self, t: float) -> np.ndarray:
        strip_h = self.code_strip.shape[0]
        max_scroll = max(0, strip_h - self.code_h - self.line_h * 12)
        prog = np.clip(t / max(1e-6, self.duration), 0.0, 1.0)
        y0 = max(0, min(strip_h - self.code_h, int(prog * max_scroll * 0.88)))
        panel = self.code_strip[y0 : y0 + self.code_h].copy()

        active_range = None
        for t0, t1, lr in self.line_groups:
            if t0 <= t < t1:
                active_range = lr
                break
        if active_range is not None:
            l0, l1 = active_range
            cy0 = max(0, int((l0 + 1.4) * self.line_h) - y0)
            cy1 = min(self.code_h, int((l1 + 1.4) * self.line_h) - y0)
            if cy1 > cy0:
                dim_mask = np.ones((self.code_h, 1, 1), dtype=np.float32) * 0.58
                dim_mask[cy0:cy1] = 1.22
                panel *= dim_mask
                panel[cy0:cy1, max(0, self.code_pad_x - 10) : max(0, self.code_pad_x - 7)] += np.array([72.0, 168.0, 232.0])

        fade_top = np.clip(np.linspace(0.0, 1.0, 32, dtype=np.float32), 0.0, 1.0)[:, None, None]
        fade_bot = np.clip(np.linspace(1.0, 0.25, 22, dtype=np.float32), 0.0, 1.0)[:, None, None]
        panel[:32] = panel[:32] * fade_top + np.array([5.0, 10.0, 20.0]) * (1.0 - fade_top)
        panel[-22:] *= fade_bot
        return np.clip(panel, 0.0, 255.0)

    # -----------------------------------------------------------------------
    # Main per-frame compositor
    # -----------------------------------------------------------------------

    def render_frame(self, t: float) -> np.ndarray:
        cam = self._camera(t)
        H, W = self.H_ART, self.W

        canvas = self._render_sky_and_lake_base(t, cam)

        # Twinkling stars
        star_alpha = 0.68 + 0.32 * cam["pull"]
        for sx, sy, sr, ph, sp, tint in zip(self.star_x, self.star_y, self.star_r, self.star_phase, self.star_speed, self.star_tint):
            if cam["pull"] > 0.25 and sy > cam["horizon"] + 2:
                continue
            tw = (0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * sp + ph))) * star_alpha
            x_i, y_i = int(sx), int(sy)
            r_i = max(1, int(round(sr)))
            y0, y1 = max(0, y_i - r_i), min(H, y_i + r_i + 1)
            x0, x1 = max(0, x_i - r_i), min(W, x_i + r_i + 1)
            col = np.array([214.0 + 40.0 * tint, 232.0, 255.0 - 24.0 * tint], dtype=np.float32)
            canvas[y0:y1, x0:x1] += col * tw * 0.72

        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay, "RGBA")

        self._draw_mountains_and_cabin(overlay, t, cam)
        self._draw_cracks(draw, t, cam)

        open_f = path(t, (0.0, 0.0), (1.7, 0.16), (3.0, 0.52), (4.6, 0.96), (6.0, 1.0), (10.5, 1.0))
        hero_alpha = float(sm(1.3, 2.3, t) * (1.0 - sm(10.0, 11.4, t)))
        bud_alpha = float((1.0 - sm(1.9, 3.0, t)) * sm(0.0, 0.6, t))
        close_crystal_alpha = float(sm(13.8, 14.9, t) * (1.0 - sm(16.0, 16.5, t) * 0.42))

        # Field of blooming ice flowers stretching across the ENTIRE frozen lake toward the shoreline
        if cam["pull"] > 0.02:
            for fl in self.lake_flowers:
                f_open = float(sm(fl["delay"], fl["delay"] + 1.35, t))
                if f_open <= 0.02:
                    continue
                sx, sy, s = self._project_xz(fl["x"], 0.0, fl["z"], cam)
                if s < 0 or sy < cam["horizon"] + 2 or sy > H + 40 or sx < -120 or sx > W + 120:
                    continue
                dist_fog = float(np.clip(1.0 - (fl["z"] - 1.2) / 18.0, 0.28, 0.96))
                fa = cam["pull"] * f_open * dist_fog * (1.0 - float(sm(10.0, 11.2, t)))
                fscale = fl["scale"] * s * 0.34
                self._draw_ice_flower(draw, sx, sy + fscale * 0.12, fscale, f_open, t, fa * 0.78, fl["rot"], detail="lake", reflect=True, tint_shift=fl["tint"])
                self._draw_ice_flower(draw, sx, sy, fscale, f_open, t, fa, fl["rot"], detail="lake", reflect=False, tint_shift=fl["tint"])

        # Hero flower (foreground center, framed larger and richer)
        hx, hy, hs = self._project_xz(0.0, 0.0, 0.0, cam)
        hero_scale = hs * (0.58 - 0.10 * cam["pull"])
        if hero_alpha > 0.02:
            self._draw_ice_flower(draw, hx, hy + hero_scale * 0.28, hero_scale, open_f, t, hero_alpha, detail="hero", reflect=True)
            self._draw_ice_flower(draw, hx, hy, hero_scale, open_f, t, hero_alpha, detail="hero", reflect=False)

        if bud_alpha > 0.02:
            self._draw_crystal_cluster(draw, hx, hy - hero_scale * 0.05, hero_scale * 0.56, t, bud_alpha, angle=-0.12)

        if close_crystal_alpha > 0.02:
            self._draw_crystal_cluster(draw, W * 0.62, H * 0.43, W * 0.25, t, close_crystal_alpha, angle=0.52)
            self._draw_crystal_cluster(draw, W * 0.45, H * 0.81, W * 0.11, t, close_crystal_alpha * 0.30, angle=-0.42)

        # Act IV soft transition alpha (warm amber wisps stamped as feathered glow clouds below)
        vortex_a = float(sm(9.6, 11.2, t) * (1.0 - sm(13.6, 14.9, t)))

        ov = np.asarray(overlay, dtype=np.float32)
        oa = ov[..., 3:4] / 255.0
        canvas = canvas * (1.0 - oa) + ov[..., :3] * oa

        # Restrained volumetric glow halos (keeps peach heart & cyan facets crisp)
        if hero_alpha > 0.02 or bud_alpha > 0.02:
            g_str = max(hero_alpha, bud_alpha)
            self._stamp_add(canvas, self.glow_warm, hx, hy - hero_scale * 0.06, hero_scale * 1.25, 0.34 * g_str)
            self._stamp_add(canvas, self.glow_blue, hx, hy - hero_scale * 0.05, hero_scale * 2.35, 0.24 * g_str)
        if close_crystal_alpha > 0.02:
            self._stamp_add(canvas, self.glow_warm, W * 0.62, H * 0.40, W * 0.40, 0.36 * close_crystal_alpha)
            self._stamp_add(canvas, self.glow_cyan, W * 0.64, H * 0.38, W * 0.58, 0.20 * close_crystal_alpha)

        # Act IV: Swirling Snowflake Galaxy Vortex
        if vortex_a > 0.01:
            axis = np.array([0.0, 0.28, 0.0])
            pos = flakes(self.p_start, self.p_t0, self.p_t1, self.p_goal, axis, t)
            spin = (t - 9.8) * 0.36
            cs, sn = math.cos(spin), math.sin(spin)
            rx = pos[:, 0] * cs - pos[:, 2] * sn
            rz = pos[:, 0] * sn + pos[:, 2] * cs
            ry = pos[:, 1]
            # Diagonal tilt filling vertical frame gracefully
            ty = ry * 0.72 - rz * 0.46 + rx * 0.24
            tz = ry * 0.46 + rz * 0.72 + 2.85
            valid = tz > 0.35
            sx = W * 0.5 + (rx[valid] * W * 0.72) / tz[valid]
            sy = H * 0.51 - (ty[valid] * W * 0.72) / tz[valid]
            warm = self.p_warm[valid]
            tw = 0.60 + 0.40 * np.sin(t * 4.2 + self.p_phase[valid])

            xi = np.round(sx).astype(np.int32)
            yi = np.round(sy).astype(np.int32)
            inside = (xi >= 2) & (xi < W - 2) & (yi >= 2) & (yi < H - 2)
            xi, yi, warm, tw = xi[inside], yi[inside], warm[inside], tw[inside]
            for ox, oy, wgt in [(0, 0, 1.0), (1, 0, 0.42), (-1, 0, 0.42), (0, 1, 0.42), (0, -1, 0.42)]:
                inten = tw * vortex_a * wgt * 0.82
                np.add.at(canvas[..., 0], (yi + oy, xi + ox), np.where(warm, 255.0, 178.0) * inten)
                np.add.at(canvas[..., 1], (yi + oy, xi + ox), np.where(warm, 188.0, 224.0) * inten)
                np.add.at(canvas[..., 2], (yi + oy, xi + ox), np.where(warm, 156.0, 255.0) * inten)

            for k, oy in [(0, 0.40), (1, 0.70)]:
                ea = spin * 1.1 + (0.5 if k == 0 else 2.8)
                ex = W * 0.50 + math.cos(ea) * W * 0.13 * (1.0 if k == 0 else -0.8)
                ey = H * oy + math.sin(ea) * H * 0.04
                # Feathered multi-lobe warm amber/peach petal nebula cloud
                for off_l, scl, inten in [(-0.04, 0.24, 0.34), (0.0, 0.34, 0.42), (0.045, 0.20, 0.30)]:
                    ox = off_l * W * math.cos(ea + 0.9)
                    oy_p = off_l * W * math.sin(ea + 0.9)
                    self._stamp_add(canvas, self.glow_amber, ex + ox, ey + oy_p, W * scl * (1.0 if k == 0 else 0.72), inten * vortex_a)
                self._stamp_add(canvas, self.glow_warm, ex, ey, W * (0.20 if k == 0 else 0.14), 0.32 * vortex_a)

            vfp = flakes(self.vf_start, 9.7, 12.1, self.vf_goal, axis, t)
            vfx = vfp[:, 0] * cs - vfp[:, 2] * sn
            vfz = vfp[:, 0] * sn + vfp[:, 2] * cs
            vfy = vfp[:, 1]
            vty = vfy * 0.72 - vfz * 0.46 + vfx * 0.24
            vtz = vfy * 0.46 + vfz * 0.72 + 2.85
            for j in range(len(vfx)):
                if vtz[j] < 0.45:
                    continue
                px = W * 0.5 + (vfx[j] * W * 0.72) / vtz[j]
                py = H * 0.51 - (vty[j] * W * 0.72) / vtz[j]
                ps = self.vf_size[j] * (2.5 / vtz[j])
                pa = vortex_a * (0.48 + 0.52 * (0.5 + 0.5 * math.sin(t * 2.5 + self.vf_phase[j])))
                self._stamp_add(canvas, self.flakes_bank[self.vf_variant[j]], px, py, ps, pa)

        # Gentle ambient falling snowflakes
        for j in range(len(self.amb_x)):
            px = (self.amb_x[j] + self.amb_vx[j] * t + 14.0 * math.sin(t * 0.8 + j)) % W
            py = (self.amb_y[j] + self.amb_vy[j] * t) % H
            self._stamp_add(canvas, self.flakes_bank[self.amb_variant[j]], px, py, self.amb_size[j], self.amb_alpha[j] * 0.62)

        # Subtle filmic bloom pass (high threshold preserves petal facets & peach hues)
        clipped = np.clip(canvas, 0.0, 255.0).astype(np.uint8)
        bright = np.clip((canvas - 142.0) * 1.35, 0.0, 255.0).astype(np.uint8)
        bloom_img = Image.fromarray(bright).resize((W // 4, H // 4), Image.Resampling.BILINEAR)
        bloom_img = bloom_img.filter(ImageFilter.GaussianBlur(radius=4.0)).resize((W, H), Image.Resampling.BILINEAR)
        bloom = np.asarray(bloom_img, dtype=np.float32)
        art = np.clip(clipped.astype(np.float32) + bloom * 0.36, 0.0, 255.0)

        fade_h = 46
        f_bot = np.linspace(1.0, 0.0, fade_h, dtype=np.float32)[:, None, None]
        art[-fade_h:] = art[-fade_h:] * f_bot + np.array([5.0, 10.0, 20.0]) * (1.0 - f_bot)

        vy = np.linspace(-1.0, 1.0, H, dtype=np.float32)[:, None]
        vx = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
        vig = np.clip(1.0 - (vx * vx * 0.22 + vy * vy * 0.16), 0.72, 1.0)[..., None]
        art *= vig

        code_panel = self._render_code_panel(t)
        full = np.vstack([np.clip(art, 0.0, 255.0), code_panel])
        return full.astype(np.uint8)


# ---------------------------------------------------------------------------
# CLI: render preview keyframes or full MP4 via FFmpeg pipe
# ---------------------------------------------------------------------------

def render_video(out_path: Path, width: int, height: int, fps: int, duration: float, audio_path: Path | None) -> None:
    scene = IceFlowerScene(width=width, height=height, duration=duration)
    total_frames = int(round(duration * fps))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{width}x{height}",
        "-pix_fmt", "rgb24",
        "-r", str(fps),
        "-i", "-",
    ]
    if audio_path and audio_path.exists():
        cmd += ["-i", str(audio_path), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += [
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_path),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(total_frames):
            t = i / fps
            frame = scene.render_frame(t)
            proc.stdin.write(frame.tobytes())
            if (i + 1) % max(1, fps) == 0 or i + 1 == total_frames:
                pct = (i + 1) / total_frames * 100.0
                print(f"\rRendering frame {i + 1}/{total_frames} ({pct:5.1f}%)", end="", flush=True)
        print()
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg exited with status {ret}")
    print(f"Saved video -> {out_path}")


def render_previews(out_dir: Path, width: int, height: int, duration: float, times: list[float]) -> None:
    scene = IceFlowerScene(width=width, height=height, duration=duration)
    out_dir.mkdir(parents=True, exist_ok=True)
    for t in times:
        frame = scene.render_frame(t)
        p = out_dir / f"preview_{t:04.1f}s.png"
        Image.fromarray(frame).save(p)
        print(f"Saved preview -> {p}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the Ice Flower procedural animation.")
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--height", type=int, default=1280)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--duration", type=float, default=16.5)
    parser.add_argument("--out", type=Path, default=Path("out/ice_flower.mp4"))
    parser.add_argument("--audio", type=Path, default=None)
    parser.add_argument("--preview-dir", type=Path, default=None, help="Only render sample PNG frames for quick inspection.")
    parser.add_argument("--preview-times", type=str, default="1.1,4.8,8.6,12.1,15.2")
    args = parser.parse_args()

    if args.preview_dir is not None:
        times = [float(x.strip()) for x in args.preview_times.split(",") if x.strip()]
        render_previews(args.preview_dir, args.width, args.height, args.duration, times)
    else:
        render_video(args.out, args.width, args.height, args.fps, args.duration, args.audio)


if __name__ == "__main__":
    main()
