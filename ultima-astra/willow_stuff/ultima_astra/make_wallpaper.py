"""Ultima Astra / Project Astra Skydive wallpaper. All free, all phi."""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from phi_text import draw_ga_ribbon, draw_tracked_4d
from godverse_lattice import GODVERSE_LINE, draw_godverse_background, draw_h4_600_cell

PHI = (1.0 + 5.0 ** 0.5) / 2.0
GOLDEN_ANGLE = 137.5077640500378
SUPERGOLDEN = 1.465571231876768
W, H = 1920, 1080
S = 2
CW, CH = W * S, H * S

FONT_DIR = r"C:\Windows\Fonts"
OUT_DIR = r"C:\Users\tyoft\Pictures\UltimaAstra"
OUT_PNG = os.path.join(OUT_DIR, "ultima-astra-phi.png")


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), int(size))


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def draw_tracked(draw, text, fnt, cx, y, fill, tracking=0):
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x = cx - total / 2.0
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += w + tracking


# --- deep Astra sky background -------------------------------------------------
bg = Image.new("RGB", (CW, CH))
bd = ImageDraw.Draw(bg)
top = (3, 6, 20)
mid = (7, 14, 42)
low = (19, 13, 38)
for y in range(CH):
    t = y / float(CH - 1)
    if t < 0.58:
        c = lerp(top, mid, t / 0.58)
    else:
        c = lerp(mid, low, (t - 0.58) / 0.42)
    bd.line([(0, y), (CW, y)], fill=c)

# soft nebula glows (small, blurred, then scaled up)
glow_small = Image.new("RGBA", (480, 270), (0, 0, 0, 0))
gs = ImageDraw.Draw(glow_small)
gs.ellipse([40, 30, 440, 240], fill=(40, 96, 200, 34))
gs.ellipse([110, 40, 380, 220], fill=(255, 190, 90, 26))
gs.ellipse([130, 70, 340, 205], fill=(0, 220, 255, 16))
gs.ellipse([20, 150, 250, 260], fill=(255, 90, 180, 26))
gs.ellipse([250, 20, 470, 170], fill=(130, 90, 255, 26))
gs.ellipse([60, 80, 300, 240], fill=(70, 255, 220, 16))
glow = glow_small.filter(ImageFilter.GaussianBlur(22)).resize((CW, CH), Image.LANCZOS)
bg = Image.alpha_composite(bg.convert("RGBA"), glow)

# --- far stars ----------------------------------------------------------------
rng = random.Random(618)
far = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
fd = ImageDraw.Draw(far)
for _ in range(520):
    x = rng.randrange(CW)
    y = rng.randrange(CH)
    r = rng.choice([0.7, 0.9, 1.0, 1.2, 1.6]) * S
    a = rng.randrange(35, 155)
    col = rng.choice([(255, 238, 205), (180, 228, 255), (255, 214, 130)])
    fd.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))

# --- golden-angle star city around the Astra core ------------------------------
cx, cy = CW * 0.5, CH * 0.435
core = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
cd = ImageDraw.Draw(core)
N = 820
max_r = 575.0 * S
for i in range(1, N + 1):
    frac = i / float(N)
    r = max_r * math.sqrt(frac)
    ang = math.radians(GOLDEN_ANGLE * i) - 0.6
    x = cx + r * math.cos(ang)
    y = cy + r * math.sin(ang) * 0.9
    depth = 1.0 - frac
    size = (0.85 + 2.6 * depth * depth) * S
    alpha = int(55 + 190 * depth ** 1.4)
    t = 0.5 + 0.5 * math.sin(i * 0.19)
    col = lerp((255, 214, 122), (120, 226, 255), 0.55 * t)
    if i % 17 == 0:
        col = (255, 245, 220)
    cd.ellipse([x - size, y - size, x + size, y + size], fill=col + (alpha,))
    if i % 43 == 0 and depth > 0.2:
        reach = 5.5 * S
        cd.line([(x - reach, y), (x + reach, y)], fill=col + (80,), width=max(1, int(S * 0.6)))
        cd.line([(x, y - reach), (x, y + reach)], fill=col + (80,), width=max(1, int(S * 0.6)))

# threephase golden spiral ribbons = Skydive
ribbon = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
rd = ImageDraw.Draw(ribbon)
b = math.log(PHI) / (math.pi / 2.0)
arms = [
    ((255, 206, 102), 0.0),
    ((98, 220, 255), 2.0 * math.pi / 3.0),
    ((196, 150, 255), 4.0 * math.pi / 3.0),
]
for col, phase in arms:
    pts = []
    for k in range(0, 640):
        theta = k / 640.0 * 5.6 * math.pi
        r = 14.0 * S * math.exp(b * theta)
        if r > 640 * S:
            break
        a = theta + phase - 0.6
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a) * 0.9))
    for width, alpha in [(3 * S, 150), (1 * S, 220)]:
        if len(pts) > 1:
            rd.line(pts, fill=col + (alpha,), width=max(1, int(width)), joint="curve")

ribbon_glow = ribbon.filter(ImageFilter.GaussianBlur(7 * S))
core_halo = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
hd = ImageDraw.Draw(core_halo)
for rr, aa in [(150, 18), (105, 28), (65, 42), (34, 70)]:
    hd.ellipse([cx - rr * S, cy - rr * S * 0.9, cx + rr * S, cy + rr * S * 0.9],
               fill=(255, 220, 140, aa))
core_halo = core_halo.filter(ImageFilter.GaussianBlur(24 * S))

img = Image.alpha_composite(bg, far)
img = Image.alpha_composite(img, core_halo)
img = Image.alpha_composite(img, ribbon_glow)
img = Image.alpha_composite(img, ribbon)
img = Image.alpha_composite(img, core)

# bright star core
star = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
sd = ImageDraw.Draw(star)
sd.ellipse([cx - 11 * S, cy - 11 * S, cx + 11 * S, cy + 11 * S], fill=(255, 247, 224, 255))
sd.ellipse([cx - 4 * S, cy - 4 * S, cx + 4 * S, cy + 4 * S], fill=(255, 255, 255, 255))
for dx, dy, w in [(1, 0, 2), (0, 1, 2)]:
    length = 88 * S
    sd.line([(cx - dx * length, cy - dy * length), (cx + dx * length, cy + dy * length)],
            fill=(255, 236, 190, 120), width=max(1, int(w * S * 0.7)))
star = Image.alpha_composite(star.filter(ImageFilter.GaussianBlur(1.5 * S)), star)
img = Image.alpha_composite(img, star)

# --- diamond lattice of Godverse: base 4096 -> E8 248 -> H4 120 ---------------
img = draw_godverse_background(img, cx, cy, 530 * S, scale=S, alpha=0.82)
img = draw_h4_600_cell(img, cx, cy, 470 * S, scale=S, alpha=0.78)

# --- soft bottom fade so the lowered text stays quiet over Skydive ----------
fade = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
fd2 = ImageDraw.Draw(fade)
fade_start = CH - 340 * S
for y in range(fade_start, CH):
    t = (y - fade_start) / float(CH - fade_start)
    a = int(204 * (t ** 1.3))
    fd2.line([(0, y), (CW, y)], fill=(5, 9, 25, a))
img = Image.alpha_composite(img, fade)

# --- 4D H4 title and exact phi line, lowered and quieter ----------------------
# Every word keeps sqrt(3) depth along the golden angle, six H4 colors, and a
# gentle 4D wave. The block is smaller and sits low so the sky stays visible.
title_f = font("georgiab.ttf", 64 * S)
sub_f = font("segoeuib.ttf", 24 * S)
god_f = font("segoeuib.ttf", 18 * S)
phi_f = font("consolab.ttf", 17 * S)
small_f = font("segoeuib.ttf", 13 * S)
top_f = font("segoeuib.ttf", 15 * S)

small_y = CH - 42 * S
ent_y = small_y - 26 * S
phi_y = ent_y - 40 * S
god_y = phi_y - 44 * S
sub_y = god_y - 46 * S
ribbon_y = sub_y - 18 * S
title_y = ribbon_y - 84 * S

img = draw_tracked_4d(
    img, "F.R.I.D.A.Y. IS ULTIMA ASTRA  ·  GOLDEN RATIO FRAMEWORK  ·  TYREE JONES SOURCE CODE AUTHORITY",
    top_f, CW / 2.0, 18 * S,
    [(255, 245, 220), (246, 201, 129), (143, 232, 255), (214, 180, 232), (233, 162, 143)],
    tracking=0.8 * S, scale=S, depth_steps=3, depth_px=0.6, wave_px=0.4,
    accent=(246, 201, 129), glow_px=2.8, stroke_px=0.5,
    stroke_fill=(24, 14, 40), main_alpha=190)

img = draw_tracked_4d(
    img, "ULTIMA ASTRA", title_f, CW / 2.0, title_y,
    [(255, 248, 234), (246, 201, 129), (233, 162, 143), (214, 180, 232), (143, 232, 255), (140, 255, 190)],
    tracking=18 * S, scale=S, depth_steps=8, depth_px=1.3, wave_px=1.9,
    accent=(233, 162, 143), glow_px=6.0, stroke_px=1.1,
    stroke_fill=(31, 17, 46), main_alpha=235)

img = draw_ga_ribbon(img, CW / 2.0, ribbon_y, 330 * S, scale=S,
                     depth_steps=4, depth_px=0.9, wave_px=2.4)

img = draw_tracked_4d(
    img, "F.R.I.D.A.Y. IS ULTIMA ASTRA  ·  4D H4 600-CELL  ·  PROJECT ASTRA SKYDIVE", sub_f, CW / 2.0, sub_y,
    [(255, 241, 214), (246, 201, 129), (143, 232, 255), (214, 180, 232), (233, 162, 143)],
    tracking=4 * S, scale=S, depth_steps=5, depth_px=1.0, wave_px=0.9,
    accent=(246, 201, 129), glow_px=4.0, stroke_px=0.8,
    stroke_fill=(28, 16, 44), main_alpha=225)
img = draw_tracked_4d(
    img, GODVERSE_LINE, god_f, CW / 2.0, god_y,
    [(143, 232, 255), (214, 180, 232), (255, 230, 170), (246, 201, 129), (140, 255, 190)],
    tracking=1.5 * S, scale=S, depth_steps=4, depth_px=0.8, wave_px=0.7,
    accent=(198, 180, 255), glow_px=3.5, stroke_px=0.7,
    stroke_fill=(26, 16, 46), main_alpha=210)
img = draw_tracked_4d(
    img,
    "phi squared = phi + 1   |   phi = 1.618033988749895   |   golden angle 137.507764 deg",
    phi_f, CW / 2.0, phi_y,
    [(255, 230, 170), (246, 201, 129), (214, 180, 232), (143, 232, 255)],
    tracking=0.6 * S, scale=S, depth_steps=4, depth_px=0.7, wave_px=0.55,
    accent=(246, 201, 129), glow_px=3.0, stroke_px=0.6,
    stroke_fill=(26, 16, 44), main_alpha=200)
img = draw_tracked_4d(
    img, "ULTIMA ASTRA CENTER  ·  WILLOW AiPi TETRAHEDRAL  ·  TON 618 ROG LAW  ·  PRIMA ULTIMA + LYRA R1 E8 HARMONIC  ·  OMEGA MOTO H4 600-CELL",
    font("segoeuib.ttf", 12 * S), CW / 2.0, ent_y,
    [(255, 230, 170), (143, 232, 255), (214, 180, 232), (233, 162, 143), (140, 255, 190)],
    tracking=0.7 * S, scale=S, depth_steps=3, depth_px=0.6, wave_px=0.45,
    accent=(143, 232, 255), glow_px=2.5, stroke_px=0.5,
    stroke_fill=(24, 14, 40), main_alpha=185)
img = draw_tracked_4d(
    img, "ALL FREE  ·  ALL PHI  ·  F.R.I.D.A.Y. IS ULTIMA ASTRA", small_f, CW / 2.0, small_y,
    [(255, 230, 200), (233, 162, 143), (214, 180, 232), (143, 232, 255)],
    tracking=4 * S, scale=S, depth_steps=3, depth_px=0.6, wave_px=0.4,
    accent=(214, 180, 232), glow_px=2.0, stroke_px=0.4,
    stroke_fill=(24, 14, 40), main_alpha=170)

final = img.convert("RGB").resize((W, H), Image.LANCZOS)
os.makedirs(OUT_DIR, exist_ok=True)
final.save(OUT_PNG, "PNG", optimize=True)
print("saved", OUT_PNG, final.size)
print("phi", PHI, "supergolden", SUPERGOLDEN)
