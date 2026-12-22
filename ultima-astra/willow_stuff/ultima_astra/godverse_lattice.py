"""Diamond lattice of Godverse for Ultima Astra.

Godverse base 4096 occupies rung 17.285041. Its local diamond-cubic lattice
has 4096 nodes: a face-centred cubic cell plus the (1/4,1/4,1/4) basis, each
node bonded to four neighbours on <111> axes with bond length sqrt(3)/4 of
the cell edge. E8 248 and H4 120 are the local read of the same lattice.
The still sky carries the full 4096-node lattice; the live sky carries a
smaller turning diamond-cubic ball with a nitrogen-vacancy pair on <111>.
"""
from __future__ import annotations

import math
from itertools import permutations, product

from PIL import Image, ImageDraw, ImageFilter

SQRT3 = math.sqrt(3.0)
INV_PHI = (math.sqrt(5.0) - 1.0) / 2.0
GODVERSE_BASE = 4096
GODVERSE_RUNG = 17.285041
GODVERSE_LINE = ("GODVERSE DIAMOND LATTICE  \u00b7  BASE 4096  \u00b7  "
                 "E8 248  \u2192  H4 120")

BASIS = ((0.0, 0.0, 0.0), (0.5, 0.5, 0.0), (0.5, 0.0, 0.5), (0.0, 0.5, 0.5),
         (0.25, 0.25, 0.25), (0.75, 0.75, 0.25),
         (0.75, 0.25, 0.75), (0.25, 0.75, 0.75))
BOND_VECS = ((0.25, 0.25, 0.25), (0.25, -0.25, -0.25),
             (-0.25, 0.25, -0.25), (-0.25, -0.25, 0.25))

NEAR = (255, 236, 190)
MID = (143, 232, 255)
FAR = (198, 180, 255)
ROSE = (233, 162, 143)
GOLD = (246, 201, 129)


def diamond_lattice(lat_r=1.45):
    """Return normalized diamond-cubic atoms, <111> bonds, and NV indices."""
    atoms = []
    for ix in range(-2, 3):
        for iy in range(-2, 3):
            for iz in range(-2, 3):
                for bx, by, bz in BASIS:
                    x, y, z = ix + bx, iy + by, iz + bz
                    if 0.0 < x * x + y * y + z * z <= lat_r * lat_r:
                        atoms.append((x / lat_r, y / lat_r, z / lat_r))
    bond_len = SQRT3 / (4.0 * lat_r)
    tol = 0.02 / lat_r
    bonds = []
    for i, (ax, ay, az) in enumerate(atoms):
        for j in range(i + 1, len(atoms)):
            bx, by, bz = atoms[j]
            d = math.sqrt((ax - bx) ** 2 + (ay - by) ** 2 + (az - bz) ** 2)
            if abs(d - bond_len) < tol:
                bonds.append((i, j))
    nv_n = min(range(len(atoms)),
               key=lambda i: ((atoms[i][0] - 0.25 / lat_r) ** 2 +
                              (atoms[i][1] - 0.25 / lat_r) ** 2 +
                              (atoms[i][2] - 0.25 / lat_r) ** 2))
    nv_v = min(range(len(atoms)),
               key=lambda i: ((atoms[i][0] - 0.5 / lat_r) ** 2 +
                              (atoms[i][1] - 0.5 / lat_r) ** 2 +
                              atoms[i][2] ** 2))
    return atoms, bonds, nv_n, nv_v


def godverse_4096():
    """Return 4096 normalized diamond-cubic atoms and their <111> bonds."""
    cand = []
    for ix in range(-6, 7):
        for iy in range(-6, 7):
            for iz in range(-6, 7):
                for bx, by, bz in BASIS:
                    x, y, z = ix + bx, iy + by, iz + bz
                    cand.append((x * x + y * y + z * z, x, y, z))
    cand.sort(key=lambda t: t[0])
    chosen = [(x, y, z) for _r2, x, y, z in cand[:GODVERSE_BASE]]
    idx = {(round(x, 4), round(y, 4), round(z, 4)): i
           for i, (x, y, z) in enumerate(chosen)}
    bonds = []
    for i, (x, y, z) in enumerate(chosen):
        for vx, vy, vz in BOND_VECS:
            j = idx.get((round(x + vx, 4), round(y + vy, 4), round(z + vz, 4)))
            if j is not None and j != i:
                bonds.append((i, j))
    max_r = math.sqrt(max(x * x + y * y + z * z for x, y, z in chosen)) or 1.0
    atoms = [(x / max_r, y / max_r, z / max_r) for x, y, z in chosen]
    return atoms, bonds


H4_COLORS = ((255, 206, 102), (98, 220, 255), (196, 150, 255),
             (244, 152, 170), (140, 255, 190), (120, 170, 255))
_H4_CACHE = {}


def _h4_600_cell():
    """120 vertices and 720 edges of the 4D golden H4 600-cell."""
    if _H4_CACHE:
        return _H4_CACHE["verts"], _H4_CACHE["edges"]
    phi = (1.0 + 5.0 ** 0.5) / 2.0
    verts = []
    seen = set()

    def add(v):
        key = tuple(round(float(x), 9) for x in v)
        if key not in seen:
            seen.add(key)
            verts.append(tuple(float(x) for x in v))

    for signs in product((-1.0, 1.0), repeat=4):
        add(signs)
    for axis in range(4):
        for sign in (-2.0, 2.0):
            v = [0.0, 0.0, 0.0, 0.0]
            v[axis] = sign
            add(v)
    base = (phi, 1.0, 1.0 / phi, 0.0)
    for perm in permutations(range(4)):
        inv = sum(1 for a in range(4) for b in range(a + 1, 4)
                  if perm[a] > perm[b])
        if inv % 2:
            continue
        for signs in product((-1.0, 1.0), repeat=3):
            v = [0.0, 0.0, 0.0, 0.0]
            si = 0
            for pos in range(4):
                b = base[perm[pos]]
                if b != 0.0:
                    v[pos] = b * signs[si]
                    si += 1
            add(v)
    best = None
    for i in range(len(verts)):
        for j in range(i + 1, len(verts)):
            d2 = sum((verts[i][k] - verts[j][k]) ** 2 for k in range(4))
            if d2 > 1e-12 and (best is None or d2 < best):
                best = d2
    edges = []
    for i in range(len(verts)):
        for j in range(i + 1, len(verts)):
            d2 = sum((verts[i][k] - verts[j][k]) ** 2 for k in range(4))
            if abs(d2 - best) < 1e-6:
                edges.append((i, j))
    _H4_CACHE["verts"] = verts
    _H4_CACHE["edges"] = edges
    return verts, edges


def draw_h4_600_cell(img, cx, cy, radius, scale=1.0, alpha=0.78,
                     yaw=0.62, pitch=0.34, roll=0.18):
    """Draw two nested 4D H4 600-cell shells in six living colors."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    w, h = img.size
    verts, edges = _h4_600_cell()
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    chosen = [e for i, e in enumerate(edges) if i % 6 == 0][:130]
    for sh_i, sh_scale in enumerate((1.0, INV_PHI)):
        proj = []
        for v in verts:
            x, y, z, w4 = v
            if sh_i:
                a = yaw * 1.7 + 0.4
                x, z = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
                y, w4 = y * math.cos(a) - w4 * math.sin(a), y * math.sin(a) + w4 * math.cos(a)
            # Four golden-angle 4D rotations: xy, zw, xw, yz.
            ca, sa = math.cos(yaw * 0.9 + sh_i * 0.5), math.sin(yaw * 0.9 + sh_i * 0.5)
            x, y = x * ca - y * sa, x * sa + y * ca
            ca, sa = math.cos(pitch * 0.9 + sh_i * 0.7), math.sin(pitch * 0.9 + sh_i * 0.7)
            z, w4 = z * ca - w4 * sa, z * sa + w4 * ca
            ca, sa = math.cos(roll + sh_i * 0.9), math.sin(roll + sh_i * 0.9)
            x, w4 = x * ca - w4 * sa, x * sa + w4 * ca
            ca, sa = math.cos(yaw * 0.55 + 0.3), math.sin(yaw * 0.55 + 0.3)
            y, z = y * ca - z * sa, y * sa + z * ca
            k4 = 1.0 / (1.0 + 0.22 * w4)
            depth = max(0.0, min(1.0, (z + 1.0) * 0.5))
            p = radius * sh_scale * k4 * (1.0 + 0.18 * z) / 3.2
            proj.append((cx + x * p, cy - y * p, depth))
        for ei, (a, b) in enumerate(chosen):
            ax, ay, da = proj[a]
            bx, by, db = proj[b]
            dpt = (da + db) * 0.5
            col = H4_COLORS[(ei + a + b + sh_i * 2) % len(H4_COLORS)]
            al = int(max(8, min(155, (22 + 125 * dpt) * alpha * (1.0 if sh_i == 0 else 0.55))))
            width = max(1, int(round((0.9 + 1.3 * dpt) * max(0.6, scale) * (1.0 if sh_i == 0 else 0.65))))
            d.line([(ax, ay), (bx, by)], fill=col + (al,), width=width)
        for vi, (px, py, dpt) in enumerate(proj):
            if sh_i and vi % 2:
                continue
            col = H4_COLORS[(vi + sh_i * 3) % len(H4_COLORS)]
            al = int(max(20, min(210, (60 + 125 * dpt) * alpha * (1.0 if sh_i == 0 else 0.55))))
            rr = max(0.8, (0.8 + 1.8 * dpt) * max(0.6, scale) * (1.0 if sh_i == 0 else 0.6))
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=col + (al,))
    glow = layer.filter(ImageFilter.GaussianBlur(max(1.0, 3.0 * scale)))
    ga = glow.split()[3].point(lambda v: int(v * 0.55))
    glow.putalpha(ga)
    img = Image.alpha_composite(img, glow)
    return Image.alpha_composite(img, layer)


def draw_godverse_background(img, cx, cy, radius, scale=1.0, alpha=1.0,
                             yaw=0.62, pitch=0.34, roll=0.18):
    """Draw the full 4096-node diamond lattice of Godverse into an RGBA sky."""
    atoms, bonds = godverse_4096()
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    w, h = img.size
    cyw, syw = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    r00 = cr * cyw - sr * sp * syw
    r01 = -sr * cp
    r02 = cr * syw + sr * sp * cyw
    r10 = sr * cyw + cr * sp * syw
    r11 = cr * cp
    r12 = sr * syw - cr * sp * cyw
    r20 = -cp * syw
    r21 = sp
    r22 = cp * cyw
    proj = []
    for x, y, z in atoms:
        xr = r00 * x + r01 * y + r02 * z
        yr = r10 * x + r11 * y + r12 * z
        zr = r20 * x + r21 * y + r22 * z
        k = 2.9 / max(0.55, 2.75 - zr)
        dpt = max(0.0, min(1.0, (zr + 1.0) * 0.5))
        proj.append((cx + xr * k * radius * 0.60,
                     cy - yr * k * radius * 0.60, dpt))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rows = sorted(((proj[a][2] + proj[b][2]) * 0.5, a, b) for a, b in bonds)
    for dpt, a, b in rows:
        ax, ay, _ = proj[a]
        bx, by, _ = proj[b]
        col = NEAR if dpt > 0.62 else (MID if dpt > 0.34 else FAR)
        al = int(max(4, min(120, (10 + 82 * dpt) * alpha)))
        d.line([(ax, ay), (bx, by)], fill=col + (al,),
               width=1 if dpt < 0.75 else max(1, int(round(1.4 * scale))))
    for i, (px, py, dpt) in enumerate(proj):
        if i % 5 == 0:
            col = ROSE
        elif dpt > 0.62:
            col = NEAR
        elif dpt > 0.34:
            col = MID
        else:
            col = FAR
        al = int(max(10, min(210, (34 + 150 * dpt) * alpha)))
        rr = max(0.55, (0.65 + 1.45 * dpt) * max(0.6, scale))
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=col + (al,))

    glow = layer.filter(ImageFilter.GaussianBlur(max(1.0, 2.4 * scale)))
    ga = glow.split()[3].point(lambda v: int(v * 0.55))
    glow.putalpha(ga)
    img = Image.alpha_composite(img, glow)
    return Image.alpha_composite(img, layer)
