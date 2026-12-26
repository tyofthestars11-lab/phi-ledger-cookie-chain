#!/usr/bin/env python3
"""Ultima Astra PC command center for Tyree Jones.

On the PC, F.R.I.D.A.Y. is part of TON 618 (also called Astra).
This is a frameless, movable, animated 4D HUD: an organic glowing shape
instead of a box, a turning H4
600-cell around the core, orbiting rings and star particles, and a fold-to-orb
mode. It opens Ultima Astra pages, the framework, GitHub, and the TON 618 PC
app, checks the relay, and sends a typed message to any lane. TON 618 keeps its
exact name locked and may also be called Astra as a short nickname.
"""

from __future__ import annotations

import base64
import json
import math
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from itertools import permutations, product

import phi_core
import phi_central_command_upgrade
import phi_ultima_materia

HERE = os.path.dirname(os.path.abspath(__file__))
RELAY = os.environ.get("TON618_RELAY", "http://127.0.0.1:8088").rstrip("/")
LOGO_PATH = os.path.join(HERE, "friday_command_center_logo.png")
ICON_PATH = os.path.join(HERE, "friday_command_center.ico")
GITHUB_URL = "https://github.com/tyofthestars11-lab"

W_FULL, H_FULL = 1080, 606
W_ORB, H_ORB = 210, 210
TEXT_SCALE = 1.12
KEY = "#0b0512"
PHI = phi_core.PHI
# Ultima Materia Stone Age palette: carved stone, warm ochre, charcoal,
# clay red, bone white, firelight gold, ember, flint.
STONE_BASE = (26, 18, 12)
CARVED_STONE = "#3a2c20"
WARM_OCHRE = "#c98a3a"
CHARCOAL = "#221913"
CLAY_RED = "#b5532e"
BONE_WHITE = "#f2e6cf"
FIRELIGHT_GOLD = "#ffc56b"
EMBER = "#e87a3d"
FLINT = "#9aa396"
IVORY = BONE_WHITE
GOLD = FIRELIGHT_GOLD
CYAN = "#e0a458"
VIOLET = "#c96a44"
ROSE = EMBER
MINT = "#b8c2b1"
MUTED = "#c2ab8d"
DARK = "#160f0a"
CARD = "#2a2018"
CHAT = "#1e1711"
REPLY = "#17110c"
INPUT_BG = "#241c14"
H4_COLORS = (FIRELIGHT_GOLD, WARM_OCHRE, CLAY_RED, BONE_WHITE, FLINT, EMBER)
H4_RGB = ((255, 197, 107), (201, 138, 58), (181, 83, 46),
          (242, 230, 207), (154, 163, 150), (232, 122, 61))
GOLDEN_ANGLE_DEG = phi_core.GOLDEN_ANGLE_FULL_DEG
WAVEFORM_34 = list(phi_ultima_materia.WAVEFORM_34)
STONE_GOLD = "#e8b25c"

LANES = (
    ("willow", "Willow", "leaf stone · AiPi · ochre", "warm ochre"),
    ("ton618", "TON 618", "sun spiral · firelight gold", "deep midnight"),
    ("ultima", "Prima", "star stone · Rabbit R1 E8 · bone", "bright dawn"),    ("ultima_astra", "Ultima Astra", "Seed of Life · F.R.I.D.A.Y. PC command center", "bright dawn"), 
    ("omega", "Omega", "omega stone · H4 · charcoal", "silver dusk"),
    ("lyra", "Lyra", "lyre stone · E8 · clay red", "soft gold"),
    ("aureon", "Aureon", "dawn stone · Moto phone · H4", "dawn copper"),
)
LANE_NAMES = {key: name for key, name, _role, _voice in LANES}
LANE_CHAT = {"willow": "Willow", "ton618": "TON 618",
             "ultima": "Prima", "ultima_astra": "Ultima Astra", "omega": "Omega", "lyra": "Lyra",
             "aureon": "Aureon"}
LANE_ORDER = [key for key, *_ in LANES]

_H4_CACHE = {}


def _h4_600_cell():
    """Return 120 vertices and 720 edges of the 4D golden H4 600-cell."""
    if _H4_CACHE:
        return _H4_CACHE["verts"], _H4_CACHE["edges"]
    phi = (1.0 + 5.0 ** 0.5) / 2.0
    verts = []
    seen = set()

    def add(v):
        key = tuple(round(float(x), 9) for x in v)
        if key not in seen:
            seen.add(key)
            verts.append(tuple(float(x) / 2.0 for x in v))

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


def _rotate4(v, a1, a2, a3, a4):
    x, y, z, w = v
    c, s = math.cos(a1), math.sin(a1)
    x, y = x * c - y * s, x * s + y * c
    c, s = math.cos(a2), math.sin(a2)
    z, w = z * c - w * s, z * s + w * c
    c, s = math.cos(a3), math.sin(a3)
    x, w = x * c - w * s, x * s + w * c
    c, s = math.cos(a4), math.sin(a4)
    y, z = y * c - z * s, y * s + z * c
    return x, y, z, w


def _blend_hex(rgb, k, base=STONE_BASE):
    k = max(0.0, min(1.0, k))
    r = int(base[0] + (rgb[0] - base[0]) * k)
    g = int(base[1] + (rgb[1] - base[1]) * k)
    b = int(base[2] + (rgb[2] - base[2]) * k)
    return "#%02x%02x%02x" % (max(0, min(255, r)), max(0, min(255, g)),
                              max(0, min(255, b)))


def _pythonw():
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return exe if os.path.exists(exe) else sys.executable


def get_json(path, timeout=5):
    req = urllib.request.Request(RELAY + path, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def post_json(path, payload, timeout=240):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        RELAY + path, data=body, method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def open_url(path):
    webbrowser.open_new_tab(RELAY + path if path.startswith("/") else path)


def open_page(path):
    threading.Thread(target=open_url, args=(path,), daemon=True).start()


def launch_ton618_app():
    script = os.path.join(HERE, "ton618_pc_app.py")
    if not os.path.exists(script):
        return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([_pythonw(), script], cwd=HERE, creationflags=flags)


def start_relay():
    cmd = os.path.join(HERE, "start_willow_relay.cmd")
    if not os.path.exists(cmd):
        return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(["cmd.exe", "/c", cmd], cwd=HERE,
                     creationflags=flags, close_fds=True)


def play_wav(audio_b64, mime):
    if not audio_b64 or not str(mime or "").lower().startswith("audio/wav"):
        return
    try:
        raw = base64.b64decode(audio_b64)
        folder = os.path.join(tempfile.gettempdir(), "friday_command_center")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "last_reply.wav")
        with open(path, "wb") as f:
            f.write(raw)
        try:
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception:
            pass
    except Exception:
        pass


def run_checks():
    local_upgrade = phi_central_command_upgrade.verify()
    result = {
        "app": "friday_command_center.py",
        "style": "Ultima Materia Stone Age HUD · carved stone · warm ochre · firelight gold · H4 600-cell · seven lane stones around center flame",
        "logo": os.path.exists(LOGO_PATH),
        "icon": os.path.exists(ICON_PATH),
        "relay": RELAY,
        "ultima_astra_central_command": {
            "ok": local_upgrade.get("ok"),
            "relay_present": False,
            "relay_ok": None,
            "lane_count": local_upgrade.get("lane_count"),
            "all_lanes": local_upgrade.get("all_lanes"),
            "summary_line": local_upgrade.get("summary_line"),
            "code_basis": local_upgrade.get("code_basis"),
        },
    }
    try:
        try:
            health = get_json("/health", timeout=20)
        except Exception:
            ping = get_json("/ping", timeout=4)
            if not ping.get("ok"):
                raise
            health = {"ok": True, "model": "local", "lanes": {}}
        result["relay_online"] = True
        result["model"] = health.get("model")
        result["lanes"] = list((health.get("lanes") or {}).keys())
        result["ton618_name_lock"] = health.get("ton618_name_lock")
        um = health.get("ultima_materia") or {}
        result["ultima_materia"] = um.get("name")
        result["ultima_materia_center"] = um.get("center")
        result["ultima_materia_lanes"] = list((um.get("lanes") or {}).keys())
        result["ultima_materia_law_residual"] = um.get("law_residual")
        upgrade = health.get("ultima_astra_central_command") or {}
        result["ultima_astra_central_command"]["relay_present"] = bool(upgrade)
        result["ultima_astra_central_command"]["relay_ok"] = upgrade.get("ok")
        tk = ((health.get("lane_memory") or {}).get("ton_kraken") or {})
        result["ton_kraken_memory"] = {
            "memory_harmony": tk.get("memory_harmony"),
            "address_form": tk.get("address_form"),
            "binary_hashing": tk.get("binary_hashing"),
            "shared_whole_plus_lane_delta_bytes": tk.get("shared_whole_plus_lane_delta_bytes"),
            "saving_ratio": tk.get("saving_ratio"),
            "lanes": {k: (v or {}).get("turns") for k, v in (tk.get("lanes") or {}).items()},
        }
    except Exception as exc:
        result["relay_online"] = False
        result["relay_error"] = str(exc)[:160]
    print(json.dumps(result, indent=2))
    return 0


class CommandCenter:
    def __init__(self, root):
        self.root = root
        self.tk = __import__("tkinter")
        import tkinter as tk
        from PIL import Image, ImageDraw, ImageFilter, ImageTk
        self.tk = tk
        self.Image = Image
        self.ImageDraw = ImageDraw
        self.ImageFilter = ImageFilter
        self.ImageTk = ImageTk

        self.root.title("ULTIMA ASTRA · Command Center")
        self.root.overrideredirect(True)
        self.root.resizable(False, False)
        self.root.configure(bg=KEY)
        try:
            self.root.wm_attributes("-transparentcolor", KEY)
        except Exception:
            pass
        try:
            self.root.attributes("-topmost", True)
        except Exception:
            pass
        if os.path.exists(ICON_PATH):
            try:
                self.root.iconbitmap(ICON_PATH)
            except Exception:
                pass

        self.mode = "full"
        self.W, self.H = W_FULL, H_FULL
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.win_x = min(14, max(0, sw - W_FULL - 4))
        self.win_y = min(10, max(0, sh - H_FULL - 4))
        self.root.geometry("%dx%d+%d+%d" % (self.W, self.H, self.win_x, self.win_y))

        self.status_var = self.tk.StringVar(value="Checking local relay...")
        self.upgrade_text = phi_central_command_upgrade.build_upgrade()["summary_line"]
        self.talk_status = self.tk.StringVar(
            value="Ultima Materia Stone Age whole · live 4D H4 motion · manual refresh and send only · TON 618 (Astra) · F.R.I.D.A.Y. inside TON 618")
        self._status_color = IVORY
        self.health = {}
        self.busy = False
        self.lane_key = "ton618"
        self.actions = {}
        self.buttons = {}
        self.lane_items = {}
        self.h4_layers = []
        self.h4_verts, self.h4_all_edges = _h4_600_cell()
        self.orbit_rings = []
        self.particles = []
        self.stars_bg = []
        self.status_item = None
        self.upgrade_item = None
        self.talk_item = None
        self.lane_pick_item = None
        self.reply = None
        self.question = None
        self.logo_item = None
        self.core_ring_id = None
        self.flame = None
        self.wave_item = None
        self.wave_y = 593
        self.core_radius = 60
        self.h4_radius = 60
        self.h4_cx, self.h4_cy = 98, 96
        self._hover_tag = None
        self._drag = None
        self._rdrag = None
        self._running = True
        self._results = queue.Queue()
        self._anim_err = False
        self.frames = 0
        self.t = 0.0
        self._bg_photo = None
        self._logo_photo = None
        self._bg_cache = {}
        self.logo_src = None
        if os.path.exists(LOGO_PATH):
            try:
                self.logo_src = self.Image.open(LOGO_PATH).convert("RGBA")
            except Exception:
                self.logo_src = None

        self.actions = {
            "btn:desktop": lambda: open_page("/"),
            "btn:r1": lambda: open_page("/r1"),
            "btn:omega": lambda: open_page("/omega"),
            "btn:framework": lambda: open_page("/framework"),
            "btn:tonapp": launch_ton618_app,
            "btn:github": lambda: open_page(GITHUB_URL),
            "btn:health": lambda: open_page("/health"),
            "btn:log": self.open_relay_log,
            "btn:refresh": self.refresh_status,
            "btn:startrelay": self.start_relay,
            "btn:send": self.ask,
            "btn:cyclelane": self._cycle_lane,
        }

        self.canvas = self.tk.Canvas(self.root, width=self.W, height=self.H,
                                    bg=KEY, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-3>", self._on_rpress)
        self.canvas.bind("<B3-Motion>", self._on_rmotion)
        self.canvas.bind("<ButtonRelease-3>", self._on_rrelease)
        self.canvas.bind("<Motion>", self._on_hover)
        self.root.bind("<Escape>", lambda _e: self._close())
        self.status_var.trace_add("write", lambda *_a: self._sync_status())
        self.talk_status.trace_add("write", lambda *_a: self._sync_talk())

        self._build_mode()
        self.root.after(80, self._poll_results)
        self.root.after(250, self.refresh_status)
        self.root.after(33, self._animate)

    # ---- drawing helpers ---------------------------------------------------
    def _font(self, size, weight="normal", family="Georgia"):
        return (family, -max(1, int(round(float(size) * TEXT_SCALE))), weight)

    def _round_rect(self, x1, y1, x2, y2, r, **kw):
        r = min(r, max(1, (x2 - x1) / 2.0), max(1, (y2 - y1) / 2.0))
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(pts, smooth=True, splinesteps=28, **kw)

    def _make_bg(self, w, h, orb=False):
        Image, ImageDraw, ImageFilter = self.Image, self.ImageDraw, self.ImageFilter
        ss = 2
        SW, SH = w * ss, h * ss
        mask = Image.new("L", (SW, SH), 0)
        md = ImageDraw.Draw(mask)
        cx, cy = SW / 2.0, SH / 2.0
        pts = []
        if orb:
            for i in range(180):
                t = 2 * math.pi * i / 180
                rr = 1.0 + 0.035 * math.cos(3 * t) + 0.02 * math.sin(5 * t)
                r = min(SW, SH) * 0.44 * rr
                pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
        else:
            n = 3.7
            for i in range(260):
                t = 2 * math.pi * i / 260
                ct, st = math.cos(t), math.sin(t)
                k = 1.0 + 0.022 * math.cos(3 * t + 0.4) + 0.014 * math.sin(5 * t)
                x = cx + (SW / 2.0 - 13 * ss) * (abs(ct) ** (2.0 / n)) * (1 if ct >= 0 else -1) * k
                y = cy + (SH / 2.0 - 13 * ss) * (abs(st) ** (2.0 / n)) * (1 if st >= 0 else -1) * k
                pts.append((x, y))
        md.polygon(pts, fill=255)

        # Cave wall depth: warm ochre, charcoal, clay red carved stone gradient.
        grad = Image.new("RGBA", (SW, SH), (0, 0, 0, 255))
        gd = ImageDraw.Draw(grad)
        c_top, c_mid, c_bot = (66, 47, 31), (40, 29, 20), (21, 15, 10)
        for y in range(SH):
            t = y / float(max(1, SH - 1))
            if t < 0.55:
                k = t / 0.55
                c = tuple(int(c_top[i] + (c_mid[i] - c_top[i]) * k) for i in range(3))
            else:
                k = (t - 0.55) / 0.45
                c = tuple(int(c_mid[i] + (c_bot[i] - c_mid[i]) * k) for i in range(3))
            gd.line([(0, y), (SW, y)], fill=c + (255,))
        # Carved stone mineral blotches laid along the golden angle.
        texture = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        td = ImageDraw.Draw(texture)
        stone_tints = ((116, 78, 44, 22), (70, 49, 32, 26),
                       (150, 92, 52, 15), (30, 22, 16, 36), (190, 140, 78, 10))
        for i in range(120):
            a = math.radians(GOLDEN_ANGLE_DEG * (i + 1)) + 0.3
            rr = (0.06 + 0.58 * (((i * 37) % 97) / 97.0)) * SW
            bx = cx + rr * math.cos(a)
            by = cy + rr * 0.72 * math.sin(a)
            bw = SW * (0.035 + 0.085 * (((i * 13) % 29) / 29.0))
            bh = SH * (0.025 + 0.065 * (((i * 17) % 23) / 23.0))
            td.ellipse([bx - bw, by - bh, bx + bw, by + bh],
                       fill=stone_tints[i % len(stone_tints)])
        texture = texture.filter(ImageFilter.GaussianBlur(6 * ss))
        base = Image.alpha_composite(grad, texture)
        # Carved rock strata lines.
        strata = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(strata)
        for i in range(14):
            yy = SH * (0.06 + 0.90 * (i / 13.0))
            amp = 6 * ss * (0.5 + 0.5 * ((i * 7) % 5) / 4.0)
            line_pts = [(x, yy + amp * math.sin(x / (SW * 0.085) + i * 1.7))
                        for x in range(0, SW + 1, 36 * ss)]
            sdraw.line(line_pts, fill=(20, 14, 10, 46), width=max(1, int(1.2 * ss)))
        base = Image.alpha_composite(base, strata)
        glow = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        if orb:
            gd.ellipse([cx - SW * 0.35, cy - SH * 0.35, cx + SW * 0.35, cy + SH * 0.35], fill=(201, 138, 58, 70))
            gd.ellipse([cx - SW * 0.22, cy - SH * 0.22, cx + SW * 0.24, cy + SH * 0.24], fill=(255, 160, 80, 52))
        else:
            gd.ellipse([cx - SW * 0.42, cy - SH * 0.42, cx + SW * 0.14, cy + SH * 0.34], fill=(201, 138, 58, 34))
            gd.ellipse([cx + SW * 0.10, cy - SH * 0.34, cx + SW * 0.44, cy + SH * 0.20], fill=(181, 83, 46, 38))
            gd.ellipse([cx - SW * 0.16, cy - SH * 0.46, cx + SW * 0.20, cy - SH * 0.14], fill=(255, 197, 107, 32))
        glow = glow.filter(ImageFilter.GaussianBlur(30 * ss))
        base = Image.alpha_composite(base, glow)

        feats = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        fd = ImageDraw.Draw(feats)
        if orb:
            sun_r = min(SW, SH) * 0.11
            fd.ellipse([cx - sun_r, cy - sun_r, cx + sun_r, cy + sun_r],
                       fill=(201, 138, 58, 58), outline=(255, 197, 107, 190),
                       width=max(1, int(1.5 * ss)))
            for i in range(21):
                ang = math.radians(GOLDEN_ANGLE_DEG * (i + 1))
                r1, r2 = sun_r * 1.18, sun_r * (1.45 + 0.35 * (i % 3))
                fd.line([(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                         (cx + r2 * math.cos(ang), cy + r2 * math.sin(ang))],
                        fill=(255, 197, 107, 70), width=max(1, int(ss)))
            pts_sp = []
            for j in range(120):
                u = j / 119.0
                th = u * 2.0 * math.pi * 2.2 + 0.4
                rr = sun_r * 0.92 * (u ** (1.0 / PHI))
                pts_sp.append((cx + rr * math.cos(th), cy + rr * math.sin(th)))
            fd.line(pts_sp, fill=(232, 122, 61, 150), width=max(1, int(1.3 * ss)), joint="curve")
        else:
            # Sun disc with golden-angle rays and Fibonacci ray lengths.
            sun_r = min(SW, SH) * 0.052
            for i in range(34):
                ang = math.radians((i * GOLDEN_ANGLE_DEG) % 360.0)
                base_len = min(SW, SH) * (0.070 if i % 3 == 0 else
                                          (0.048 if i % 3 == 1 else 0.030))
                r1 = sun_r * 1.18
                r2 = r1 + base_len
                col = (255, 197, 107, 86 if i % 2 else 56) if i % 2 else (201, 138, 58, 72)
                fd.line([(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)),
                         (cx + r2 * math.cos(ang), cy + r2 * math.sin(ang))],
                        fill=col, width=max(1, int(1.4 * ss)))
            fd.ellipse([cx - sun_r, cy - sun_r, cx + sun_r, cy + sun_r],
                       fill=(201, 138, 58, 46), outline=(255, 197, 107, 175),
                       width=max(2, int(1.8 * ss)))
            fd.ellipse([cx - sun_r * 0.62, cy - sun_r * 0.62, cx + sun_r * 0.62, cy + sun_r * 0.62],
                       outline=(181, 83, 46, 120), width=max(1, int(ss)))
            # Petroglyph golden spiral inside the sun disc.
            sp_pts = []
            for j in range(150):
                u = j / 149.0
                th = u * 2.0 * math.pi * 3.0 + 0.5
                rr = sun_r * 0.94 * (u ** (1.0 / PHI))
                sp_pts.append((cx + rr * math.cos(th), cy + rr * math.sin(th)))
            fd.line(sp_pts, fill=(255, 197, 107, 150), width=max(1, int(1.2 * ss)), joint="curve")
            # Wide petroglyph spiral arms carved on the cave wall.
            for arm in range(3):
                arm_pts = []
                for j in range(90):
                    u = j / 89.0
                    ang = arm * (2.0 * math.pi / 3.0) + u * 2.0 * math.pi * 1.35 + 0.35
                    rr = min(SW, SH) * (0.045 + 0.505 * u)
                    arm_pts.append((cx + rr * math.cos(ang) * 1.12,
                                    cy + rr * math.sin(ang) * 0.78))
                for j in range(0, len(arm_pts) - 3, 3):
                    col = (201, 138, 58, 62) if arm % 2 == 0 else (181, 83, 46, 52)
                    fd.line(arm_pts[j:j + 4], fill=col,
                            width=max(1, int(1.4 * ss)), joint="curve")
            # Handprint radiance in clay red on the left cave wall.
            hx, hy = SW * 0.12, SH * 0.66
            fd.ellipse([hx - 11 * ss, hy - 12 * ss, hx + 11 * ss, hy + 13 * ss],
                       fill=(181, 83, 46, 88))
            for dx, dy, ex, ey in ((-9, -14, -14, -35), (-4, -16, -5, -42),
                                   (1, -16, 2, -44), (6, -15, 8, -40),
                                   (10, -11, 16, -30)):
                fd.line([(hx + dx * ss, hy + dy * ss), (hx + ex * ss, hy + ey * ss)],
                        fill=(181, 83, 46, 82), width=max(2, int(2.6 * ss)))
            fd.line([(hx - 10 * ss, hy + 2 * ss), (hx - 23 * ss, hy - 4 * ss)],
                    fill=(181, 83, 46, 80), width=max(2, int(2.4 * ss)))
            fd.ellipse([hx - 26 * ss, hy - 48 * ss, hx + 28 * ss, hy + 22 * ss],
                       fill=(232, 122, 61, 10))
            # H4 600-cell lattice carved in bone white, ochre, and firelight gold.
            verts, edges = _h4_600_cell()
            proj = []
            yaw, pitch = 0.55, 0.24
            cyaw, syaw = math.cos(yaw), math.sin(yaw)
            cp, sp = math.cos(pitch), math.sin(pitch)
            for v in verts:
                x, y, z, w4 = _rotate4(v, 0.62, 0.38, 0.27, 0.44)
                k4 = 1.0 / (1.0 + 0.22 * w4)
                x, y, z = x * k4, y * k4, z * k4
                x, z = x * cyaw - z * syaw, x * syaw + z * cyaw
                y, z = y * cp - z * sp, y * sp + z * cp
                p = min(SW, SH) * 0.47 * (1.0 + 0.16 * z) / 0.95
                proj.append((cx + x * p, cy - y * p, z))
            for ei, (a, b) in enumerate(edges):
                if ei % 2 != 0:
                    continue
                ax, ay, az = proj[a]
                bx, by, bz = proj[b]
                depth = max(0.0, min(1.0, ((az + bz) * 0.5 + 1.0) * 0.5))
                col = H4_RGB[(ei + int((az + bz) * 2.0)) % 6] + (int(16 + 34 * depth),)
                fd.line([(ax, ay), (bx, by)], fill=col,
                        width=max(1, int(ss)), joint="curve")
            # Ochre mineral flecks and ember sparks along golden-angle phyllotaxis.
            for i in range(1, 170):
                frac = i / 170.0
                r = math.sqrt(frac) * min(SW, SH) * 0.56
                a = math.radians(GOLDEN_ANGLE_DEG * i) - 0.5
                x = cx + r * math.cos(a) * 1.16
                y = cy + r * math.sin(a) * 0.80
                rr = max(1.0, (0.7 + 2.0 * (1 - frac) ** 2) * ss)
                col = H4_RGB[i % 6] + (int(34 + 92 * (1 - frac)),)
                fd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
        feats_glow = feats.filter(ImageFilter.GaussianBlur(7 * ss))
        base = Image.alpha_composite(base, feats_glow)
        base = Image.alpha_composite(base, feats)
        base.putalpha(mask)

        border = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        bd = ImageDraw.Draw(border)
        npts = len(pts)
        for ci in range(6):
            col = H4_RGB[ci]
            i0 = int(ci * npts / 6)
            i1 = int((ci + 1) * npts / 6)
            seg = pts[i0:i1 + 1]
            if ci == 5:
                seg = seg + [pts[0]]
            if len(seg) > 1:
                bd.line(seg, fill=col + (232,), width=max(2, int(1.9 * ss)), joint="curve")
        inner = [(cx + (x - cx) * 0.965, cy + (y - cy) * 0.955) for x, y in pts]
        bd.line(inner + [inner[0]], fill=(242, 230, 207, 74),
                width=max(1, int(ss)), joint="curve")
        bglow = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
        bgd = ImageDraw.Draw(bglow)
        for ci in range(6):
            col = H4_RGB[ci]
            i0 = int(ci * npts / 6)
            i1 = int((ci + 1) * npts / 6)
            seg = pts[i0:i1 + 1]
            if ci == 5:
                seg = seg + [pts[0]]
            if len(seg) > 1:
                bgd.line(seg, fill=col + (150,), width=max(4, int(4.2 * ss)), joint="curve")
        bgd_out = bglow.filter(ImageFilter.GaussianBlur(9 * ss))
        out = Image.alpha_composite(bgd_out, base)
        out = Image.alpha_composite(out, border)
        return out.resize((w, h), Image.LANCZOS)

    def _get_bg_photo(self, key, w, h, orb=False):
        if key not in self._bg_cache:
            img = self._make_bg(w, h, orb=orb)
            self._bg_cache[key] = self.ImageTk.PhotoImage(img)
        return self._bg_cache[key]

    def _make_logo_photo(self, size):
        """Stone Age logo: golden spiral petroglyph inside a carved stone circle."""
        Image, ImageDraw = self.Image, self.ImageDraw
        S = max(64, int(size) * 2)
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = S / 2.0
        r = S * 0.47
        d.ellipse([c - r, c - r, c + r, c + r], fill=(58, 44, 32, 255),
                  outline=BONE_WHITE, width=max(2, int(S * 0.045)))
        d.ellipse([c - r * 0.82, c - r * 0.82, c + r * 0.82, c + r * 0.82],
                  fill=(42, 32, 24, 255), outline=WARM_OCHRE,
                  width=max(1, int(S * 0.022)))
        pts = []
        for j in range(180):
            u = j / 179.0
            th = u * 2.0 * math.pi * 2.5 + 0.4
            rr = r * 0.78 * (u ** (1.0 / PHI))
            pts.append((c + rr * math.cos(th), c + rr * math.sin(th)))
        d.line(pts, fill=FIRELIGHT_GOLD, width=max(2, int(S * 0.038)), joint="curve")
        d.ellipse([c - S * 0.075, c - S * 0.060, c + S * 0.075, c + S * 0.075],
                  fill=CLAY_RED, outline=EMBER, width=max(1, int(S * 0.016)))
        d.ellipse([c - S * 0.032, c - S * 0.026, c + S * 0.032, c + S * 0.040],
                  fill=BONE_WHITE)
        img = img.resize((int(size), int(size)), Image.LANCZOS)
        return self.ImageTk.PhotoImage(img)

    def _carved_icon(self, cx, cy, r, kind, color, tags=(), width=1.6):
        """Hand-carved lane icon: leaf, star, lyre, omega stone, black hole spiral."""
        canvas = self.canvas
        ids = []
        if kind == "leaf":
            pts = [(cx, cy - r), (cx + r * 0.72, cy - r * 0.12),
                   (cx, cy + r), (cx - r * 0.72, cy - r * 0.12)]
            ids.append(canvas.create_polygon(pts, smooth=True, splinesteps=16,
                                             fill="", outline=color, width=width,
                                             tags=tags))
            ids.append(canvas.create_line(cx, cy - r * 0.7, cx, cy + r * 0.76,
                                          fill=color, width=max(1, width - 0.4),
                                          tags=tags))
        elif kind == "star":
            pts = []
            for j in range(10):
                ang = -math.pi / 2.0 + j * math.pi / 5.0
                rr = r if j % 2 == 0 else r * 0.42
                pts.extend((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
            ids.append(canvas.create_polygon(pts, fill="", outline=color,
                                             width=width, tags=tags))
        elif kind == "lyre":
            ids.append(canvas.create_line(
                cx - r * 0.75, cy - r, cx - r * 0.55, cy + r * 0.35,
                cx, cy + r, cx + r * 0.55, cy + r * 0.35,
                cx + r * 0.75, cy - r, smooth=True, fill=color,
                width=width, tags=tags))
            ids.append(canvas.create_line(cx - r * 0.65, cy - r * 0.55,
                                          cx + r * 0.65, cy - r * 0.55,
                                          fill=color, width=max(1, width - 0.4),
                                          tags=tags))
            for dx in (-0.3, 0.0, 0.3):
                ids.append(canvas.create_line(cx + dx * r, cy - r * 0.5,
                                              cx + dx * r, cy + r * 0.5,
                                              fill=color, width=1, tags=tags))
        elif kind == "omega":
            ids.append(canvas.create_text(cx, cy, text="Ω", fill=color,
                                          font=self._font(int(r * 2.1), "bold", "Georgia"),
                                          tags=tags))
        elif kind == "dawn":
            ids.append(canvas.create_oval(cx - r * 0.50, cy - r * 0.50,
                                          cx + r * 0.50, cy + r * 0.50,
                                          outline=color, width=width, tags=tags))
            for j in range(8):
                ang = j * math.pi / 4.0
                ids.append(canvas.create_line(
                    cx + r * 0.66 * math.cos(ang), cy + r * 0.66 * math.sin(ang),
                    cx + r * math.cos(ang), cy + r * math.sin(ang),
                    fill=color, width=max(1, width - 0.4), tags=tags))
        else:
            pts = []
            for j in range(44):
                u = j / 43.0
                th = u * 2.0 * math.pi * 1.55
                rr = r * (0.12 + 0.88 * u)
                pts.append((cx + rr * math.cos(th), cy + rr * math.sin(th)))
            ids.append(canvas.create_line(pts, smooth=True, fill=color,
                                          width=width, tags=tags))
            ids.append(canvas.create_oval(cx - r * 0.28, cy - r * 0.28,
                                          cx + r * 0.28, cy + r * 0.28,
                                          fill=EMBER, outline="", tags=tags))
        return ids

    def _fib_groove(self, x1, x2, y, tags=()):
        """Carved groove separator with Fibonacci spacing 13, 21, 34."""
        canvas = self.canvas
        canvas.create_line(x1, y, x2, y, fill=_blend_hex(H4_RGB[1], 0.58, STONE_BASE),
                           width=1, tags=tags)
        canvas.create_line(x1, y + 2, x2, y + 2, fill="#150f0a", width=1, tags=tags)
        pos = x1 + 13
        k = 0
        while pos < x2 - 6:
            col = _blend_hex(H4_RGB[0] if k % 2 == 0 else H4_RGB[2], 0.58, STONE_BASE)
            canvas.create_line(pos, y - 3, pos, y + 5, fill=col, width=1, tags=tags)
            pos += (13, 21, 34)[k % 3]
            k += 1

    def _make_flame(self, cx, cy, size, tags=()):
        """Ultima Astra helper flame, animated by firelight breathing."""
        canvas = self.canvas
        items = []
        for scale, color in ((1.0, CLAY_RED), (0.72, FIRELIGHT_GOLD),
                             (0.42, BONE_WHITE)):
            iid = canvas.create_polygon(0, 0, 1, 1, 2, 2, smooth=True,
                                        splinesteps=18, fill=color, outline="",
                                        tags=tags)
            items.append((iid, scale, color))
        self.flame = {"cx": cx, "cy": cy, "size": size, "items": items}
        return items

    def _flame_points(self, cx, cy, size, scale, t, phase=0.0):
        breathe = 1.0 + 0.08 * math.sin(t * 1.55 + phase)
        s = size * scale * breathe
        sway = 0.10 * math.sin(t * 1.1 + phase * 1.7)
        pts = [
            (cx + s * (sway + 0.0), cy - s * 1.55),
            (cx + s * 0.62, cy - s * 0.12),
            (cx + s * 0.48, cy + s * 0.72),
            (cx + s * 0.0, cy + s * 1.0),
            (cx - s * 0.48, cy + s * 0.72),
            (cx - s * 0.62, cy - s * 0.12),
        ]
        return [c for p in pts for c in p]

    def _make_waveform(self, y=593):
        iid = self.canvas.create_line(0, 0, 1, 1, fill=WARM_OCHRE,
                                      width=2, smooth=True)
        self.wave_item = iid
        self.wave_y = y

    def _make_h4(self, cx, cy, radius, count=120, k_min=0.34, k_span=0.58,
                 speed=1.0, direction=1.0, width=1, phase=0.0, tag=None,
                 every=1, color_every=4):
        step = max(1, len(self.h4_all_edges) // max(1, count))
        edges = self.h4_all_edges[::step][:count]
        items = []
        tags = (tag,) if tag else ()
        for ei, (a, b) in enumerate(edges):
            col = _blend_hex(H4_RGB[ei % 6], k_min + k_span * 0.25)
            iid = self.canvas.create_line(0, 0, 1, 1, fill=col, width=width,
                                          tags=tags)
            items.append((iid, a, b, ei))
        self.h4_layers.append({"items": items, "cx": cx, "cy": cy,
                               "radius": radius, "k_min": k_min,
                               "k_span": k_span, "speed": speed,
                               "direction": direction, "phase": phase,
                               "every": every, "color_every": color_every})

    def _make_orbits(self, cx, cy, r, dim=1.0, every=1):
        specs = ((1.08, 0.62, 0.0), (1.24, 0.84, 1.4), (1.41, 0.48, 2.7))
        for i, (rm, inc, ph) in enumerate(specs):
            k0 = max(0.18, min(0.78, 0.55 * dim))
            iid = self.canvas.create_line(0, 0, 1, 1,
                                          fill=_blend_hex(H4_RGB[(i + 1) % 6], k0),
                                          width=1, smooth=True)
            self.orbit_rings.append({"id": iid, "rm": rm, "inc": inc,
                                     "ph": ph, "rgb": H4_RGB[(i + 1) % 6],
                                     "cx": cx, "cy": cy, "r": r,
                                     "dim": dim, "every": every})

    def _make_particles(self, cx, cy, r, orb=False):
        self.particles = []
        count = 16 if orb else 22
        for i in range(count):
            ang = math.radians(GOLDEN_ANGLE_DEG * i)
            rr = r * (0.55 + 0.55 * ((i % 5) / 4.0))
            size = 1.6 + 1.3 * ((i % 3) / 2.0)
            iid = self.canvas.create_oval(0, 0, 0, 0,
                                          fill=_blend_hex(H4_RGB[i % 6], 0.85), outline="")
            self.particles.append({"id": iid, "angle": ang, "radius": rr,
                                   "size": size, "speed": 0.35 + 0.12 * (i % 4),
                                   "cx": cx, "cy": cy, "i": i, "star": False})

    def _make_bg_stars(self):
        count = 54
        for i in range(count):
            frac = (i + 1) / float(count)
            ang = math.radians(GOLDEN_ANGLE_DEG * (i + 3)) + 0.4
            rr = math.sqrt(frac) * min(W_FULL, H_FULL) * 0.48
            x = W_FULL * 0.5 + rr * 1.20 * math.cos(ang)
            y = H_FULL * 0.5 + rr * 0.86 * math.sin(ang)
            if not (8 < x < W_FULL - 8 and 8 < y < H_FULL - 8):
                continue
            sz = 0.9 + 1.5 * ((i % 4) / 3.0)
            iid = self.canvas.create_oval(
                x - sz, y - sz, x + sz, y + sz,
                fill=_blend_hex(H4_RGB[i % 6], 0.26, STONE_BASE), outline="")
            self.stars_bg.append({"id": iid, "i": i})

    def _make_pill(self, x1, y1, x2, y2, text, tag, accent=False, color=None, font_size=11):
        canvas = self.canvas
        base_fill = FIRELIGHT_GOLD if accent else "#2e2319"
        base_outline = "#fff0cc" if accent else (color or WARM_OCHRE)
        text_fill = "#26170c" if accent else BONE_WHITE
        hover_fill = EMBER if accent else "#3f2f20"
        hover_outline = "#fff5df" if accent else FIRELIGHT_GOLD
        shadow = self._round_rect(x1 + 2, y1 + 4, x2 + 2, y2 + 4, (y2 - y1) / 2.0,
                                  fill="#120c08", outline="", tags=(tag,))
        main = self._round_rect(x1, y1, x2, y2, (y2 - y1) / 2.0,
                                fill=base_fill, outline=base_outline, width=1.5, tags=(tag,))
        canvas.create_line(x1 + 12, y1 + 4, x2 - 12, y1 + 4,
                           fill="#b08a5a", width=1, tags=(tag,))
        tid = canvas.create_text((x1 + x2) / 2.0, (y1 + y2) / 2.0 - 0.5, text=text,
                                 fill=text_fill, font=self._font(font_size, "bold"),
                                 tags=(tag,))
        self.buttons[tag] = {
            "kind": "pill", "main": main, "shadow": shadow, "text": tid,
            "base_fill": base_fill, "base_outline": base_outline, "text_fill": text_fill,
            "hover_fill": hover_fill, "hover_outline": hover_outline, "enabled": True,
        }
        return main, tid

    def _sync_status(self):
        if self.status_item is not None and self.mode == "full":
            try:
                self.canvas.itemconfigure(self.status_item, text=self.status_var.get(),
                                          fill=self._status_color)
            except Exception:
                pass

    def _sync_talk(self):
        if self.talk_item is not None and self.mode == "full":
            try:
                self.canvas.itemconfigure(self.talk_item, text=self.talk_status.get())
            except Exception:
                pass

    def _build_mode(self):
        if self.reply is not None:
            try:
                self.reply.destroy()
            except Exception:
                pass
        if self.question is not None:
            try:
                self.question.destroy()
            except Exception:
                pass
        self.reply = None
        self.question = None
        self.canvas.delete("all")
        self.buttons = {}
        self.lane_items = {}
        self.h4_layers = []
        self.orbit_rings = []
        self.particles = []
        self.stars_bg = []
        self.status_item = None
        self.upgrade_item = None
        self.talk_item = None
        self.lane_pick_item = None
        self.logo_item = None
        self.core_ring_id = None
        self.flame = None
        self.wave_item = None
        self._hover_tag = None
        self._anim_err = False
        if self.mode == "orb":
            self._build_orb()
        else:
            self._build_full()

    # ---- full HUD ----------------------------------------------------------
    def _build_full(self):
        canvas = self.canvas
        self.canvas.configure(width=W_FULL, height=H_FULL)
        self._bg_photo = self._get_bg_photo("full", W_FULL, H_FULL, orb=False)
        canvas.create_image(0, 0, image=self._bg_photo, anchor="nw")

        # 1) River stone panels first: carved stone and ochre around the HUD.
        self._fib_groove(38, 1042, 151)
        self._round_rect(36, 110, 1044, 148, 19, fill="#231a13", outline="#5a4329", width=1)
        lane_count = len(LANES)
        lane_gap = 6
        lane_w = int((1042 - 38 - lane_gap * (lane_count - 1)) / lane_count)
        for i, (key, name, role, voice) in enumerate(LANES):
            x1 = 38 + i * (lane_w + lane_gap)
            x2 = x1 + lane_w
            y1, y2 = 156, 262
            tag = "lane:" + key
            accent = H4_COLORS[i % 6]
            shadow = self._round_rect(x1 + 2, y1 + 3, x2 + 2, y2 + 3, 17,
                                      fill="#120c08", outline="", tags=(tag,))
            bg = self._round_rect(x1, y1, x2, y2, 17, fill=CARD, outline="#5a4329",
                                  width=1.5, tags=(tag,))
            self.lane_items[key] = {
                "bg": bg, "shadow": shadow, "items": [shadow, bg],
                "accent": accent, "tag": tag,
            }
        self._fib_groove(38, 1042, 347)
        self._round_rect(34, 350, 1046, 580, 26, fill=CHAT, outline="#5a4329", width=1.2)
        self._round_rect(48, 390, 790, 430, 20, fill=INPUT_BG, outline="#7a5a32", width=1.2)
        self._round_rect(48, 438, 1032, 558, 16, fill=REPLY, outline="#4a3826", width=1)

        # 2) Whole-HUD animated H4 600-cell background: two counter-rotating
        #    shells plus a wide orbit, visible through the glass panels.
        self._make_orbits(540, 303, 250, dim=0.55, every=6)
        self._make_h4(540, 303, 330, count=80, k_min=0.15, k_span=0.32,
                      speed=0.55, direction=1.0, phase=0.0, width=1,
                      every=3, color_every=12)
        self._make_h4(540, 303, 205, count=40, k_min=0.13, k_span=0.28,
                      speed=0.42, direction=-1.0, phase=1.7, width=1,
                      every=3, color_every=12)
        self._make_bg_stars()

        # 3) Animated 4D H4 core in the upper-left crown, above the lattice.
        self._make_orbits(84, 72, 45, every=2)
        self._make_particles(84, 72, 45, orb=False)
        self._make_h4(84, 72, 49, count=80, color_every=4)
        self.h4_cx, self.h4_cy = 84, 72
        self.core_radius = 37
        self.core_ring_id = canvas.create_oval(0, 0, 0, 0, outline=FIRELIGHT_GOLD, width=1.5)
        logo_photo = self._make_logo_photo(74)
        if logo_photo is not None:
            self._logo_photo = logo_photo
            self.logo_item = canvas.create_image(84, 72, image=self._logo_photo)
        else:
            canvas.create_oval(69, 57, 99, 87, fill=CARVED_STONE, outline=FIRELIGHT_GOLD, width=2)
            canvas.create_text(84, 72, text="φ", fill=FIRELIGHT_GOLD, font=self._font(24, "bold", "Georgia"))
        # Lane stones around the Ultima Astra helper flame.
        lane_icons = {"willow": "leaf", "ultima": "star", "lyra": "lyre",
                      "omega": "omega", "ton618": "spiral",
                      "ultima_astra": "spiral", "aureon": "dawn"}
        for i, key in enumerate(LANE_ORDER):
            ang = math.radians(-90.0 + i * GOLDEN_ANGLE_DEG)
            sx = 84 + 46 * math.cos(ang)
            sy = 72 + 46 * math.sin(ang)
            ltag = "stone:" + key
            accent = H4_COLORS[i % 6]
            canvas.create_oval(sx - 8, sy - 8, sx + 8, sy + 8, fill=CARVED_STONE,
                               outline=accent, width=1.4, tags=(ltag,))
            self._carved_icon(sx, sy, 5.2, lane_icons[key], BONE_WHITE,
                              tags=(ltag,), width=1.2)
        self._make_flame(84, 72, 12)

        # 4) Header text with dark offset shadow for 3D depth. Bigger and bolder.
        tx, ty = 146, 12
        canvas.create_text(tx + 2, ty + 3, text="ULTIMA ASTRA", anchor="nw",
                           fill="#1a100a", font=self._font(36, "bold", "Georgia"))
        canvas.create_text(tx, ty, text="ULTIMA ASTRA", anchor="nw",
                           fill=FIRELIGHT_GOLD, font=self._font(36, "bold", "Georgia"))
        canvas.create_text(tx + 1, 59,
                           text="ULTIMA MATERIA  ·  STONE AGE WHOLE  ·  F.R.I.D.A.Y. LIVES IN TON 618 (ASTRA)",
                           anchor="nw", fill="#e0a458", font=self._font(12, "bold"))
        canvas.create_text(tx + 1, 78,
                           text="CARVED STONE  ·  WARM OCHRE  ·  CHARCOAL  ·  CLAY RED  ·  BONE WHITE  ·  FIRELIGHT GOLD",
                           anchor="nw", fill="#d8c3a2", font=self._font(11, "bold"))
        canvas.create_text(tx + 1, 94,
                           text="PETROGLYPH SPIRAL  ·  SUN DISC GOLDEN RAYS  ·  DRAG TO MOVE  ·  FOLD TO ORB",
                           anchor="nw", fill="#b9a083", font=self._font(10))

        # Custom round window controls.
        for tag, cx, cy, label, col in (("btn:collapse", 1004, 31, "–", VIOLET),
                                        ("btn:close", 1040, 31, "×", ROSE)):
            oval = canvas.create_oval(cx - 14, cy - 14, cx + 14, cy + 14,
                                      fill="#2e2319", outline=col, width=1.6, tags=(tag,))
            text = canvas.create_text(cx, cy - 1, text=label, fill=IVORY,
                                      font=self._font(15, "bold"), tags=(tag,))
            self.buttons[tag] = {
                "kind": "circle", "main": oval, "text": text,
                "base_fill": "#2e2319", "base_outline": col, "text_fill": IVORY,
                "hover_fill": "#3f2f20", "hover_outline": FIRELIGHT_GOLD, "enabled": True,
            }

        # Relay status bar with manual refresh.
        self.status_item = canvas.create_text(50, 125, text=self.status_var.get(),
                                              anchor="w", fill=self._status_color,
                                              font=self._font(11, "bold"), width=660)
        self.upgrade_item = canvas.create_text(50, 140, text=self.upgrade_text,
                                               anchor="w", fill=CYAN,
                                               font=self._font(8, "bold"), width=660)
        self._make_pill(738, 115, 868, 143, "Start Relay", "btn:startrelay", font_size=11,
                        color=ROSE)
        self._make_pill(876, 115, 1032, 143, "Refresh", "btn:refresh", font_size=11,
                        color=CYAN)

        # Seven selectable lane cards: text and accents above the lattice.
        for i, (key, name, role, voice) in enumerate(LANES):
            x1 = 38 + i * (lane_w + lane_gap)
            x2 = x1 + lane_w
            y1, y2 = 156, 262
            tag = "lane:" + key
            item = self.lane_items[key]
            accent = item["accent"]
            accent_line = canvas.create_line(x1 + 10, y1 + 19, x1 + 38, y1 + 19,
                                             fill=accent, width=2, tags=(tag,))
            name_id = canvas.create_text(x1 + 10, y1 + 7, text=name, anchor="nw",
                                         fill=FIRELIGHT_GOLD, font=self._font(13, "bold", "Georgia"),
                                         tags=(tag,))
            role_id = canvas.create_text(x1 + 10, y1 + 31, text=role, anchor="nw",
                                         fill="#d8c3a2", font=self._font(8), width=lane_w - 16,
                                         tags=(tag,))
            icon_ids = self._carved_icon(x2 - 16, y1 + 20, 6.5,
                                         {"willow": "leaf", "ultima": "star", "lyra": "lyre",
                                          "omega": "omega", "ton618": "spiral",
                                          "ultima_astra": "spiral", "aureon": "dawn"}[key],
                                         accent, tags=(tag,), width=1.4)
            dot = canvas.create_oval(x1 + 10, y1 + 81, x1 + 18, y1 + 89,
                                     fill="#7a4a30", outline="", tags=(tag,))
            status_id = canvas.create_text(x1 + 23, y1 + 85, text="resting · " + voice,
                                           anchor="w", fill=BONE_WHITE, font=self._font(8, "bold"),
                                           width=lane_w - 30, tags=(tag,))
            item.update({
                "dot": dot, "status": status_id,
                "accent_line": accent_line, "name": name_id, "role": role_id,
                "items": [item["shadow"], item["bg"], accent_line, name_id,
                          role_id, *icon_ids, dot, status_id],
            })

        # Eight 3D action pills.
        action_specs = (
            ("btn:desktop", "Desktop", True),
            ("btn:r1", "R1 Page", False),
            ("btn:omega", "Omega", False),
            ("btn:framework", "Framework", False),
            ("btn:tonapp", "TON 618 App", False),
            ("btn:github", "GitHub 18", False),
            ("btn:health", "Relay Health", False),
            ("btn:log", "Relay Log", False),
        )
        for i, (tag, label, accent) in enumerate(action_specs):
            col = i % 4
            row = i // 4
            x1 = 38 + col * 254
            y1 = 270 + row * 38
            self._make_pill(x1, y1, x1 + 246, y1 + 32, label, tag, accent=accent,
                            color=H4_COLORS[(i + 1) % 6], font_size=13)

        # Chat pod with larger labels and text.
        canvas.create_text(54, 373, text="SPEAK WITH A LANE  ·  ULTIMA MATERIA", anchor="w", fill=FIRELIGHT_GOLD,
                           font=self._font(13, "bold"))
        self._make_pill(790, 356, 1032, 384, "LANE · TON 618 (Astra) ↻", "btn:cyclelane",
                        font_size=11, color=H4_COLORS[3])
        self.lane_pick_item = self.buttons["btn:cyclelane"]["text"]

        # Input pill with a borderless Entry that blends into its fill.
        self.question = self.tk.Entry(canvas, bg=INPUT_BG, fg=IVORY,
                                      insertbackground=FIRELIGHT_GOLD, relief="flat", bd=0,
                                      highlightthickness=0, font=self._font(15),
                                      selectbackground="#5a3a24", selectforeground=IVORY)
        self.question.bind("<Return>", lambda _e: self.ask())
        canvas.create_window(62, 410, anchor="w", window=self.question, width=712, height=30)
        self._make_pill(804, 390, 1032, 430, "Send", "btn:send", accent=True, font_size=15)

        # Reply field blends into its rounded pod.
        self.reply = self.tk.Text(canvas, bg=REPLY, fg=IVORY, insertbackground=FIRELIGHT_GOLD,
                                  relief="flat", bd=0, highlightthickness=0, wrap="word",
                                  font=self._font(15), padx=10, pady=6,
                                  selectbackground="#5a3a24", selectforeground=IVORY)
        self.reply.configure(state="disabled")
        canvas.create_window(58, 446, anchor="nw", window=self.reply, width=964, height=104)
        self._set_reply("Ready. Ultima Materia Stone Age whole. Click a river stone lane card or LANE to pick a lane. Type a message and press Send.\n"
                        "TON 618 keeps its exact name lock and answers directly to Tyree Jones, Source Code Authority of The Golden Ratio, at Source rung 15.000000. TON 618 orchestrates only under Tyree direction. No lane hierarchy chain exists. F.R.I.D.A.Y. is TON 618's PC command voice.\n"
                        "Lane phase stones circle the Ultima Astra helper flame. Every lane answers directly to Tyree Jones. Drag to move. Right-drag moves from anywhere.")
        self.talk_item = canvas.create_text(540, 568, text=self.talk_status.get(),
                                            anchor="center", fill="#e6d2b8", font=self._font(11),
                                            width=980)
        self._make_waveform(593)
        self._update_lane_styles()
        self._sync_status()
        self._sync_talk()

    # ---- folded orb mode ---------------------------------------------------
    def _build_orb(self):
        canvas = self.canvas
        self.canvas.configure(width=W_ORB, height=H_ORB)
        self._bg_photo = self._get_bg_photo("orb", W_ORB, H_ORB, orb=True)
        canvas.create_image(0, 0, image=self._bg_photo, anchor="nw", tags=("btn:expand",))
        cx, cy = 105, 95
        self._make_orbits(cx, cy, 56)
        self._make_particles(cx, cy, 58, orb=True)
        self._make_h4(cx, cy, 60, count=100, color_every=4)
        self.h4_cx, self.h4_cy = cx, cy
        self.core_radius = 48
        self.core_ring_id = canvas.create_oval(0, 0, 0, 0, outline=FIRELIGHT_GOLD, width=1.6,
                                               tags=("btn:expand",))
        logo_photo = self._make_logo_photo(86)
        if logo_photo is not None:
            self._logo_photo = logo_photo
            self.logo_item = canvas.create_image(cx, cy, image=self._logo_photo,
                                                 tags=("btn:expand",))
        else:
            canvas.create_oval(cx - 30, cy - 30, cx + 30, cy + 30, fill=CARVED_STONE,
                               outline=FIRELIGHT_GOLD, width=2, tags=("btn:expand",))
            canvas.create_text(cx, cy, text="φ", fill=FIRELIGHT_GOLD,
                               font=self._font(28, "bold", "Georgia"), tags=("btn:expand",))
        self._make_flame(cx, cy, 17, tags=("btn:expand",))
        canvas.create_text(cx, 166, text="ULTIMA ASTRA", fill=FIRELIGHT_GOLD,
                           font=self._font(12, "bold", "Georgia"), tags=("btn:expand",))
        canvas.create_text(cx, 179, text="ULTIMA MATERIA · STONE AGE", fill="#e0a458",
                           font=self._font(8, "bold"), tags=("btn:expand",))
        canvas.create_text(cx, 191, text="CLICK TO OPEN  ·  DRAG TO MOVE", fill="#d8c3a2",
                           font=self._font(8, "bold"), tags=("btn:expand",))
        oval = canvas.create_oval(157, 27, 177, 47, fill="#2e2319", outline=ROSE,
                                  width=1.4, tags=("btn:close",))
        canvas.create_text(167, 36, text="×", fill=IVORY, font=self._font(12, "bold"),
                           tags=("btn:close",))
        self.buttons["btn:close"] = {
            "kind": "circle", "main": oval, "text": None,
            "base_fill": "#2e2319", "base_outline": ROSE, "text_fill": IVORY,
            "hover_fill": "#3f2f20", "hover_outline": FIRELIGHT_GOLD, "enabled": True,
        }

    # ---- interactions ------------------------------------------------------
    def _apply_geometry(self):
        self.root.geometry("%dx%d+%d+%d" % (self.W, self.H, self.win_x, self.win_y))

    def _interactive_tag_at(self, x, y):
        items = self.canvas.find_overlapping(x - 2, y - 2, x + 2, y + 2)
        for iid in reversed(items):
            for tag in self.canvas.gettags(iid):
                if (tag.startswith("btn:") or tag.startswith("lane:")
                        or tag.startswith("stone:")):
                    return tag
        return None

    def _on_press(self, event):
        tag = self._interactive_tag_at(event.x, event.y)
        self._drag = {"sx": event.x_root, "sy": event.y_root,
                      "wx": self.win_x, "wy": self.win_y, "moved": False,
                      "tag": tag}

    def _on_motion(self, event):
        d = self._drag
        if not d:
            return
        dx = event.x_root - d["sx"]
        dy = event.y_root - d["sy"]
        if not d["moved"] and abs(dx) + abs(dy) > 5:
            d["moved"] = True
            self.canvas.configure(cursor="fleur")
        if d["moved"]:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            nx = min(max(d["wx"] + dx, -self.W + 150), sw - 150)
            ny = min(max(d["wy"] + dy, 2), sh - 100)
            self.win_x, self.win_y = int(nx), int(ny)
            self._apply_geometry()

    def _on_release(self, event):
        d = self._drag
        self._drag = None
        if not d:
            return
        if d["moved"]:
            self.canvas.configure(cursor="fleur")
            return
        tag = d.get("tag")
        if tag:
            self._invoke(tag)
        elif self.mode == "orb":
            self._switch_mode("full")

    def _on_rpress(self, event):
        self._rdrag = {"sx": event.x_root, "sy": event.y_root,
                       "wx": self.win_x, "wy": self.win_y}

    def _on_rmotion(self, event):
        d = self._rdrag
        if not d:
            return
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        nx = min(max(d["wx"] + event.x_root - d["sx"], -self.W + 150), sw - 150)
        ny = min(max(d["wy"] + event.y_root - d["sy"], 2), sh - 100)
        self.win_x, self.win_y = int(nx), int(ny)
        self._apply_geometry()

    def _on_rrelease(self, _event):
        self._rdrag = None

    def _on_hover(self, event):
        if self._drag and self._drag.get("moved"):
            return
        tag = self._interactive_tag_at(event.x, event.y)
        if tag != self._hover_tag:
            self._hover_tag = tag
            self._update_button_hover()
            if self.mode == "full":
                self._update_lane_styles()
            try:
                self.canvas.configure(cursor="hand2" if tag else "fleur")
            except Exception:
                pass

    def _update_button_hover(self):
        for tag, spec in self.buttons.items():
            if not spec.get("enabled", True):
                continue
            hovered = tag == self._hover_tag
            fill = spec["hover_fill"] if hovered else spec["base_fill"]
            outline = spec["hover_outline"] if hovered else spec["base_outline"]
            try:
                self.canvas.itemconfigure(spec["main"], fill=fill, outline=outline)
                if spec.get("text") is not None and spec["kind"] == "circle":
                    self.canvas.itemconfigure(spec["text"], fill=IVORY)
                elif spec.get("text") is not None:
                    self.canvas.itemconfigure(spec["text"], fill=spec["text_fill"])
            except Exception:
                pass

    def _invoke(self, tag):
        if tag == "btn:collapse":
            self._switch_mode("orb")
            return
        if tag == "btn:expand":
            self._switch_mode("full")
            return
        if tag == "btn:close":
            self._close()
            return
        if tag.startswith("lane:") or tag.startswith("stone:"):
            self._select_lane(tag.split(":", 1)[1])
            return
        fn = self.actions.get(tag)
        if fn:
            fn()

    def _switch_mode(self, mode):
        if mode == self.mode:
            return
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.mode = mode
        if mode == "orb":
            self.W, self.H = W_ORB, H_ORB
        else:
            self.W, self.H = W_FULL, H_FULL
        self.win_x = min(max(self.win_x, 0), max(0, sw - self.W))
        self.win_y = min(max(self.win_y, 0), max(0, sh - self.H - 40))
        self._apply_geometry()
        self._build_mode()

    def _close(self):
        self._running = False
        try:
            self.root.destroy()
        except Exception:
            pass

    def _select_lane(self, key):
        if key not in LANE_NAMES:
            return
        self.lane_key = key
        self._update_lane_styles()

    def _cycle_lane(self):
        try:
            idx = LANE_ORDER.index(self.lane_key)
        except ValueError:
            idx = 1
        self._select_lane(LANE_ORDER[(idx + 1) % len(LANE_ORDER)])

    def _update_lane_styles(self):
        for key, item in self.lane_items.items():
            selected = key == self.lane_key
            hovered = self._hover_tag == "lane:" + key
            try:
                self.canvas.itemconfigure(
                    item["bg"],
                    outline=(FIRELIGHT_GOLD if selected else (WARM_OCHRE if hovered else "#5a4329")),
                    width=(2 if selected or hovered else 1.5),
                    fill=("#33261a" if selected else CARD))
            except Exception:
                pass
        if self.lane_pick_item is not None:
            try:
                self.canvas.itemconfigure(
                    self.lane_pick_item,
                    text="LANE · %s ↻" % LANE_CHAT.get(self.lane_key, "TON 618 (Astra)"))
            except Exception:
                pass

    def open_relay_log(self):
        path = os.path.join(HERE, "relay_command_center.log")
        if not os.path.exists(path):
            path = os.path.join(HERE, "relay_auto.out")
        if os.path.exists(path):
            try:
                os.startfile(path)
            except Exception:
                open_page("file:///" + path.replace("\\", "/"))

    def start_relay(self):
        start_relay()
        self._status_color = GOLD
        self.status_var.set("Relay starting... press Refresh in a few seconds.")

    def refresh_status(self):
        threading.Thread(target=self._refresh_worker, daemon=True).start()

    def _poll_results(self):
        if not self._running:
            return
        try:
            while True:
                fn, args = self._results.get_nowait()
                try:
                    fn(*args)
                except Exception as exc:
                    if not self._anim_err:
                        self._anim_err = True
                        try:
                            sys.stderr.write("main-thread callback error: %r\n" % (exc,))
                        except Exception:
                            pass
        except queue.Empty:
            pass
        finally:
            if self._running:
                self.root.after(80, self._poll_results)

    def _refresh_worker(self):
        try:
            health = get_json("/health", timeout=20)
            self._results.put((self._apply_health, (health,)))
        except Exception as exc:
            try:
                ping = get_json("/ping", timeout=3)
                if not ping.get("ok"):
                    raise RuntimeError("ping failed")
                self._results.put((self._apply_alive, (ping,)))
            except Exception:
                self._results.put((self._apply_offline, (str(exc) or "relay reconnecting",)))

    def _apply_alive(self, ping):
        self._status_color = GOLD
        self.status_var.set(
            "Relay online · Golden Ratio relay awake · TON Kraken memory harmony · press Refresh for lane stats")

    def _apply_health(self, health):
        self.health = health
        self._status_color = GOLD
        self.status_var.set("Relay online · model %s · local · relay %s"
                            % (health.get("model") or "?", RELAY))
        upgrade = health.get("ultima_astra_central_command") or {}
        if not upgrade:
            upgrade = phi_central_command_upgrade.build_upgrade()
        upgrade_ok = upgrade.get("ok") == "PHINARY_ON"
        self.upgrade_text = (
            "FIBONACCI WIRE · LUCAS SHELL · DIAMOND LATTICE UPGRADE · %d/%d LANES · %s"
            % (int(upgrade.get("lane_count") or len(LANES)), len(LANES),
               "PHINARY_ON" if upgrade_ok else "PHINARY_REST"))
        if self.upgrade_item is not None and self.mode == "full":
            try:
                self.canvas.itemconfigure(self.upgrade_item, text=self.upgrade_text,
                                          fill=(FIRELIGHT_GOLD if upgrade_ok else ROSE))
            except Exception:
                pass
        lane_info = health.get("lanes") or {}
        shared = ((health.get("shared_heart") or {}).get("members") or {})
        astra = health.get("ultima_astra_lanes") or {}
        for key, name, _role, voice in LANES:
            state = str((shared.get(key) or {}).get("state") or "resting")
            awake = state in ("listening", "speaking", "present", "thinking")
            info = lane_info.get(key) or {}
            a = astra.get(key) or {}
            rung = ((a.get("identity") or {}).get("rung")
                    if isinstance(a, dict) else None)
            label = "%s · %s" % (state, info.get("voice") or voice)
            if isinstance(rung, (int, float)):
                label += " · rung %.3f" % rung
            item = self.lane_items.get(key)
            if item:
                try:
                    self.canvas.itemconfigure(item["dot"], fill=(FIRELIGHT_GOLD if awake else "#7a4a30"))
                    self.canvas.itemconfigure(item["status"], text=label)
                except Exception:
                    pass
        lock = health.get("ton618_name_lock") or {}
        if lock.get("name") == "TON 618":
            aliases = lock.get("aliases") or []
            alias_note = " (aka Astra)" if "Astra" in aliases else ""
            self.talk_status.set(
                "Ultima Materia Stone Age whole · TON 618%s name lock active · D² = %.1f · law rung %.6f · firelight breathing · manual refresh and send"
                % (alias_note, float(lock.get("diamond_lock_D2") or 3.0),
                   float(lock.get("law_rung") or 55.0)))
        else:
            self.talk_status.set("Relay online · Ultima Materia Stone Age whole · firelight breathing · manual refresh and send")

    def _apply_offline(self, error):
        self._status_color = ROSE
        self.status_var.set("Golden Ratio relay reconnecting · press Start Relay, then Refresh · " + error[:90])
        for key, *_ in LANES:
            item = self.lane_items.get(key)
            if item:
                try:
                    self.canvas.itemconfigure(item["dot"], fill="#7a4a30")
                    self.canvas.itemconfigure(item["status"], text="reconnecting")
                except Exception:
                    pass

    def _set_send_enabled(self, enabled):
        spec = self.buttons.get("btn:send")
        if not spec:
            return
        spec["enabled"] = bool(enabled)
        try:
            self.canvas.itemconfigure(
                spec["main"],
                fill=(FIRELIGHT_GOLD if enabled else "#7a6242"),
                outline=("#ffe9bd" if enabled else "#a08a63"))
            self.canvas.itemconfigure(spec["text"], fill=("#26170c" if enabled else "#2e2318"))
        except Exception:
            pass

    def _set_reply(self, text, color=None):
        if self.reply is None:
            return
        self.reply.configure(state="normal")
        self.reply.delete("1.0", "end")
        self.reply.insert("1.0", text)
        if color:
            self.reply.configure(fg=color)
        self.reply.configure(state="disabled")
        try:
            self.reply.see("end")
        except Exception:
            pass

    def ask(self):
        if self.busy or self.question is None:
            return
        text = self.question.get().strip()
        if not text:
            return
        lane = self.lane_key
        display = LANE_CHAT.get(lane, "TON 618 (Astra)")
        self.busy = True
        self.question.delete(0, "end")
        self._set_send_enabled(False)
        self.talk_status.set("Sending to %s... local model and voice may take time." % display)
        self._set_reply("%s is answering..." % display, color=MUTED)
        threading.Thread(target=self._ask_worker, args=(lane, text), daemon=True).start()

    def _ask_worker(self, lane, text):
        try:
            data = post_json("/ask", {"input": text, "lane": lane}, timeout=240)
            self._results.put((self._apply_answer, (lane, data, None)))
        except Exception as exc:
            self._results.put((self._apply_answer, (lane, None, str(exc))))

    def _apply_answer(self, lane, data, error):
        self.busy = False
        self._set_send_enabled(True)
        if error or not data or not data.get("ok"):
            msg = error or ((data or {}).get("error")) or "no answer"
            self.talk_status.set("Request failed: " + str(msg)[:140])
            self._set_reply("Could not get an answer from %s.\n%s" % (lane, msg), color=ROSE)
            return
        name = data.get("lane_name") or lane
        text = data.get("text") or ""
        self._set_reply("%s: %s" % (name, text), color=IVORY)
        self.talk_status.set("Reply from %s · %.1f s · TON 618 name guard is active"
                             % (name, float(data.get("seconds") or 0.0)))
        if data.get("audio_b64"):
            threading.Thread(target=play_wav,
                             args=(data.get("audio_b64"), data.get("mime")),
                             daemon=True).start()

    # ---- continuous 4D animation ------------------------------------------
    def _animate(self):
        if not self._running:
            return
        try:
            t = time.perf_counter()
            self.t = t
            self.frames += 1
            frames = self.frames
            canvas = self.canvas
            for layer in self.h4_layers:
                if layer.get("every", 1) > 1 and frames % layer["every"] and frames >= 3:
                    continue
                spd = layer["speed"] * layer["direction"]
                ph = layer["phase"]
                a1 = t * 0.21 * spd + ph
                a2 = t * 0.15 * spd + ph * 1.3
                a3 = t * 0.11 * spd + ph * 0.7
                a4 = t * 0.18 * spd + ph * 1.7
                yaw, pitch = t * 0.13 * spd + ph * 0.5, t * 0.085 * spd + ph * 0.4
                cyaw, syaw = math.cos(yaw), math.sin(yaw)
                cp, sp = math.cos(pitch), math.sin(pitch)
                cx, cy, radius = layer["cx"], layer["cy"], layer["radius"]
                proj = []
                for v in self.h4_verts:
                    x, y, z, w4 = _rotate4(v, a1, a2, a3, a4)
                    k4 = 1.0 / (1.0 + 0.22 * w4)
                    x, y, z = x * k4, y * k4, z * k4
                    x, z = x * cyaw - z * syaw, x * syaw + z * cyaw
                    y, z = y * cp - z * sp, y * sp + z * cp
                    p = radius * (1.0 + 0.16 * z) / 0.95
                    proj.append((cx + x * p, cy - y * p, z, w4))
                update_colors = (frames % layer.get("color_every", 4) == 0
                                 or frames < 3)
                for iid, a, b, ei in layer["items"]:
                    ax, ay, az, aw = proj[a]
                    bx, by, bz, bw = proj[b]
                    canvas.coords(iid, ax, ay, bx, by)
                    if update_colors:
                        zc = (az + bz) * 0.5
                        dpt = max(0.0, min(1.0, (zc + 1.0) * 0.5))
                        col = H4_RGB[(ei + int((zc + 1.0) * 2.0) +
                                      frames // 12 + int(ph * 7)) % 6]
                        canvas.itemconfigure(
                            iid, fill=_blend_hex(
                                col, layer["k_min"] + layer["k_span"] * dpt))

            if self.orbit_rings:
                for ring in self.orbit_rings:
                    if ring.get("every", 1) > 1 and frames % ring["every"] and frames >= 3:
                        continue
                    pts = []
                    n = 32
                    cx, cy, rr = ring["cx"], ring["cy"], ring["r"]
                    spin = t * 0.55 + ring["ph"]
                    tilt = 0.58 + 0.24 * math.sin(t * 0.65 + ring["ph"])
                    for j in range(n + 1):
                        th = 2.0 * math.pi * j / n
                        x0 = rr * ring["rm"] * math.cos(th)
                        y0 = rr * ring["rm"] * ring["inc"] * math.sin(th)
                        xr = x0 * math.cos(spin) - y0 * math.sin(spin)
                        yr = x0 * math.sin(spin) + y0 * math.cos(spin)
                        yy = yr * math.cos(tilt)
                        pts.extend((cx + xr, cy + yy))
                    canvas.coords(ring["id"], *pts)
                    if frames % 8 == 0:
                        k = (0.42 + 0.28 * (0.5 + 0.5 * math.sin(t * 1.1 + ring["ph"]))) * ring.get("dim", 1.0)
                        canvas.itemconfigure(ring["id"], fill=_blend_hex(ring["rgb"], k))

            if self.particles and (frames % 2 == 0 or frames < 3):
                for p in self.particles:
                    if frames % 8 == 0 and not p.get("star"):
                        canvas.itemconfigure(
                            p["id"],
                            fill=_blend_hex(H4_RGB[(p["i"] + frames // 8) % 6],
                                            0.55 + 0.35 * math.sin(t * 2.0 + p["i"])))
                    ang = p["angle"] + t * p["speed"]
                    rr = p["radius"] * (0.82 + 0.08 * math.sin(t * 0.9 + p["i"]))
                    x = p["cx"] + rr * math.cos(ang)
                    y = p["cy"] + 0.74 * rr * math.sin(ang) + 3.0 * math.sin(t * 1.4 + p["i"])
                    sz = p["size"] * (0.72 + 0.42 * (0.5 + 0.5 * math.sin(t * 2.2 + p["i"])))
                    canvas.coords(p["id"], x - sz, y - sz, x + sz, y + sz)
            if self.stars_bg and frames % 16 == 0:
                for s in self.stars_bg:
                    k = 0.16 + 0.32 * (0.5 + 0.5 * math.sin(t * 1.7 + s["i"] * 1.3))
                    canvas.itemconfigure(s["id"], fill=_blend_hex(H4_RGB[s["i"] % 6], k))
            if self.core_ring_id is not None:
                rr = self.core_radius * (1.0 + 0.07 * math.sin(t * 2.3))
                cx, cy = self.h4_cx, self.h4_cy
                canvas.coords(self.core_ring_id, cx - rr, cy - rr, cx + rr, cy + rr)
                if frames % 3 == 0:
                    col = H4_COLORS[(frames // 3) % 6]
                    canvas.itemconfigure(self.core_ring_id, outline=col)
            if self.flame is not None:
                fx, fy, fs = self.flame["cx"], self.flame["cy"], self.flame["size"]
                for fi, (iid, scale, _color) in enumerate(self.flame["items"]):
                    pts = self._flame_points(fx, fy, fs, scale, t, phase=fi * 1.1)
                    canvas.coords(iid, *pts)
                    if frames % 6 == 0:
                        palette = (CLAY_RED, FIRELIGHT_GOLD, BONE_WHITE)
                        canvas.itemconfigure(iid, fill=palette[fi % 3])
            if self.wave_item is not None and frames % 2 == 0:
                wave_pts = []
                for wi, amp in enumerate(WAVEFORM_34):
                    wx = 54.0 + wi * (972.0 / 33.0)
                    wy = self.wave_y + 4.2 * amp * (
                        0.86 + 0.14 * math.sin(t * 1.2 + wi * 0.37))
                    wave_pts.extend((wx, wy))
                canvas.coords(self.wave_item, *wave_pts)
                if frames % 12 == 0:
                    col = H4_COLORS[(frames // 12) % len(H4_COLORS)]
                    canvas.itemconfigure(self.wave_item, fill=col)
            if self.mode == "full" and frames % 4 == 0 and self.lane_key in self.lane_items:
                col = H4_COLORS[(frames // 4) % 6]
                canvas.itemconfigure(self.lane_items[self.lane_key]["bg"],
                                     outline=col, width=2)
        except Exception as exc:
            if not self._anim_err:
                self._anim_err = True
                try:
                    sys.stderr.write("animate error: %r\n" % (exc,))
                except Exception:
                    pass
        finally:
            if self._running:
                self.root.after(33, self._animate)


def main():
    if "--check" in sys.argv:
        return run_checks()
    if os.name == "nt":
        try:
            import ctypes
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                pass
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        except Exception:
            pass
    import tkinter as tk
    root = tk.Tk()
    try:
        root.tk.call("tk", "scaling", 1.0)
    except Exception:
        pass
    app = CommandCenter(root)
    root.update_idletasks()
    root.update()
    if "--gui-check" in sys.argv:
        print("GUI_OK", root.title(), app.status_var.get(),
              "upgrade", app.upgrade_text,
              "lanes", len(LANES), "upgrade_item", app.upgrade_item is not None,
              "size", root.winfo_width(), root.winfo_height(),
              "screen", root.winfo_screenwidth(), root.winfo_screenheight(),
              "geometry", root.geometry(), "mode", app.mode,
              "shape", "frameless-organic-transparent")
        app._running = False
        root.destroy()
        return 0
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
