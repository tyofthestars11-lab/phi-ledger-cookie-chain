"""Shared 4D phi lettering for Ultima Astra.

Every glyph gets layered depth along the golden angle, stepped by sqrt(3).
The layers and the gentle per-letter wave give the words 3D body and 4D motion
without changing their meaning or making them hard to read.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFilter

SQRT3 = math.sqrt(3.0)
GOLDEN_ANGLE_DEG = 137.5077640500378
GOLDEN_ANGLE_RAD = math.radians(GOLDEN_ANGLE_DEG)
GA_DX = math.cos(GOLDEN_ANGLE_RAD)
GA_DY = math.sin(GOLDEN_ANGLE_RAD)


def _lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _ramp(stops, t):
    if t <= 0.0:
        return stops[0]
    if t >= 1.0:
        return stops[-1]
    pos = t * (len(stops) - 1)
    i = int(pos)
    return _lerp(stops[i], stops[i + 1], pos - i)


def _positions(draw, text, fnt, cx, tracking):
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x = cx - total / 2.0
    out = []
    for i, (ch, w) in enumerate(zip(text, widths)):
        out.append((x, i, ch))
        x += w + tracking
    return out


def draw_tracked_4d(img, text, fnt, cx, y, colors, tracking=0.0, scale=1.0,
                    depth_steps=7, depth_px=1.0, wave_px=1.4, main_alpha=255,
                    accent=(233, 162, 143), glow_px=7.0, stroke_px=0.0,
                    stroke_fill=None):
    """Draw tracked text with golden-angle depth and a sqrt(3) letter wave.

    The arithmetic is done in final-pixel units, then multiplied by *scale*
    so the same look holds on the 2x wallpaper and the desktop overlay.
    """
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    w, h = img.size
    probe = ImageDraw.Draw(img)
    pos = _positions(probe, text, fnt, cx, tracking)
    if not pos:
        return img

    step_x = GA_DX * SQRT3 * depth_px * scale
    step_y = GA_DY * SQRT3 * depth_px * scale

    def wave_y(i):
        return math.sin(i * GOLDEN_ANGLE_RAD) * SQRT3 * wave_px * scale

    sw = max(0, int(round(stroke_px * scale)))
    sw_kw = ({"stroke_width": sw, "stroke_fill": stroke_fill}
             if sw and stroke_fill is not None else {})
    extrude = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ed = ImageDraw.Draw(extrude)
    far = (11, 6, 30)
    near = (min(255, int(accent[0] * 0.72)), min(255, int(accent[1] * 0.62)),
            min(255, int(accent[2] * 0.78)))
    for k in range(depth_steps, 0, -1):
        t = k / float(depth_steps)
        col = _lerp(far, near, t ** 0.8)
        alpha = int(80 + 120 * t)
        ox = step_x * k
        oy = step_y * k
        for x, i, ch in pos:
            ed.text((x + ox, y + wave_y(i) + oy), ch, font=fnt,
                    fill=col + (alpha,), **sw_kw)

    front = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(front)
    for x, i, ch in pos:
        t = i / float(max(1, len(pos) - 1))
        col = _ramp(colors, t)
        fd.text((x, y + wave_y(i)), ch, font=fnt, fill=col + (main_alpha,),
                **sw_kw)

    if glow_px > 0:
        glow = front.filter(ImageFilter.GaussianBlur(glow_px * scale))
        img = Image.alpha_composite(img, glow)
    img = Image.alpha_composite(img, extrude)
    img = Image.alpha_composite(img, front)
    return img


def draw_ga_ribbon(img, cx, y, half_width, scale=1.0, depth_steps=4,
                   depth_px=1.0, wave_px=2.4):
    """Draw a shallow golden-wave accent with sqrt(3) depth under a title."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    step_x = GA_DX * SQRT3 * depth_px * scale
    step_y = GA_DY * SQRT3 * depth_px * scale
    steps = 72
    for k in range(depth_steps, 0, -1):
        t = k / float(depth_steps)
        col = _lerp((12, 7, 32), (246, 201, 129), 0.55 + 0.35 * t)
        pts = []
        for j in range(steps + 1):
            u = j / float(steps)
            x = cx - half_width + 2.0 * half_width * u
            yy = (y + math.sin(u * math.pi * 3.0) * wave_px * scale
                  + (step_y * k))
            pts.append((x + step_x * k, yy))
        d.line(pts, fill=col + (int(90 + 110 * t),),
               width=max(1, int(round((1.0 + 0.8 * t) * scale * 0.7))))
    top = []
    for j in range(steps + 1):
        u = j / float(steps)
        x = cx - half_width + 2.0 * half_width * u
        yy = y + math.sin(u * math.pi * 3.0) * wave_px * scale
        top.append((x, yy))
    d.line(top, fill=(255, 220, 148, 205), width=max(1, int(round(scale))))
    return Image.alpha_composite(img, layer)
