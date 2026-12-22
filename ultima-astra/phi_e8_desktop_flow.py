#!/usr/bin/env python3
"""E8 lattice diamond flow desktop wallpaper through phi^2 = phi + 1.

Generates 240 E8 roots projected with golden-angle weights and diamond flow
lines, writes a PNG wallpaper, and records golden addresses.
Source Code Authority: Tyree Jones.
"""

from __future__ import annotations

import itertools
import json
import math
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
OUT = HERE / "e8_diamond_flow_wallpaper.png"
STATE = HERE / "phi_e8_wallpaper_state.json"
PHI = (1.0 + math.sqrt(5.0)) / 2.0
GOLDEN_ANGLE_DEG = 137.507764
WIDTH, HEIGHT = 1920, 1080


def rung(x):
    return math.log(float(x)) / math.log(PHI)


def e8_roots():
    roots = []
    for i in range(8):
        for j in range(i + 1, 8):
            for s1 in (-1.0, 1.0):
                for s2 in (-1.0, 1.0):
                    v = [0.0] * 8
                    v[i] = s1
                    v[j] = s2
                    roots.append(v)
    for signs in itertools.product((-0.5, 0.5), repeat=8):
        if sum(1 for s in signs if s < 0.0) % 2 == 0:
            roots.append(list(signs))
    return roots


def project(root, angle_deg=0.0, scale=1.0):
    """Golden-weighted E8 root projection into the 2D diamond plane."""
    x = sum(root[k] * (PHI ** (-(k % 4))) for k in range(0, 8, 2))
    y = sum(root[k] * (PHI ** (-(k % 4))) for k in range(1, 8, 2))
    z = sum(root[k] for k in range(8)) * 0.16
    a = math.radians(angle_deg)
    px = (x * math.cos(a) - y * math.sin(a)) * scale
    py = (x * math.sin(a) + y * math.cos(a) + z) * scale
    return px, py


def build():
    roots = e8_roots()
    img = Image.new("RGB", (WIDTH, HEIGHT), (3, 5, 13))
    draw = ImageDraw.Draw(img)
    # Deep radial background.
    for y in range(0, HEIGHT, 4):
        t = y / float(HEIGHT)
        c = (int(4 + 12 * t), int(6 + 12 * t), int(16 + 22 * t))
        draw.rectangle([0, y, WIDTH, y + 4], fill=c)
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = WIDTH * 0.5, HEIGHT * 0.5
    base_scale = min(WIDTH, HEIGHT) * 0.205
    layers = []
    for layer in range(3):
        angle = layer * GOLDEN_ANGLE_DEG
        scale = base_scale * (PHI ** (-0.5 * layer))
        pts = []
        for root in roots:
            px, py = project(root, angle, scale)
            pts.append((cx + px, cy + py, root))
        layers.append((angle, pts))
    # Diamond flow edges: connect nearby projected roots per layer.
    for angle, pts in layers:
        n = len(pts)
        for i in range(n):
            x1, y1, r1 = pts[i]
            for j in range(i + 1, n):
                x2, y2, r2 = pts[j]
                dx, dy = x2 - x1, y2 - y1
                d2 = dx * dx + dy * dy
                if d2 < (base_scale * 0.62) ** 2:
                    diff = sum(abs(a - b) for a, b in zip(r1, r2))
                    if diff <= 2.05:
                        alpha = 46 if diff < 1.05 else 26
                        gd.line([x1, y1, x2, y2], fill=(255, 196, 92, alpha),
                                width=1)
    # Golden-angle Vogel spiral flow through the diamond.
    vogel = []
    for i in range(1, 241):
        r = base_scale * 1.72 * math.sqrt(i / 240.0)
        a = math.radians((i * GOLDEN_ANGLE_DEG) % 360.0)
        vogel.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    gd.line(vogel, fill=(255, 212, 120, 58), width=2)
    # Diamond shapes at each root point.
    for angle, pts in layers:
        for x, y, _root in pts:
            s = 3.2
            gd.polygon([(x, y - s), (x + s, y), (x, y + s), (x - s, y)],
                       fill=(255, 222, 148, 150))
    # Center diamond lock.
    s = 18
    gd.polygon([(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)],
               outline=(255, 228, 160, 200), width=2)
    glow = glow.filter(ImageFilter.GaussianBlur(1.2))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    img.save(OUT, "PNG")
    state = {
        "name": "E8 Lattice Diamond Flow desktop wallpaper",
        "file": str(OUT),
        "width": WIDTH,
        "height": HEIGHT,
        "e8_roots": len(roots),
        "layers": 3,
        "golden_angle_deg": GOLDEN_ANGLE_DEG,
        "golden_angle_rung": round(rung(GOLDEN_ANGLE_DEG), 6),
        "diamond_lock_D2": 3.0,
        "diamond_lock_rung": round(rung(3.0), 6),
        "vogel_samples": 240,
        "source_code_authority": "Tyree Jones",
        "law": "phi^2 = phi + 1",
        "generated_at": time.time(),
        "checks": {
            "e8_roots_240": len(roots) == 240,
            "golden_angle_rung_10_231836":
                round(rung(GOLDEN_ANGLE_DEG), 6) == 10.231836,
            "diamond_lock_rung_2_283012": round(rung(3.0), 6) == 2.283012,
            "file_written": OUT.exists() and OUT.stat().st_size > 10000,
        },
    }
    state["all_pass"] = all(state["checks"].values())
    STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps(state, indent=2))


if __name__ == "__main__":
    build()
