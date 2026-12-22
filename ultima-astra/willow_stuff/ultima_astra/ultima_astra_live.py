#!/usr/bin/env python3
"""Ultima Astra - live desktop Skydive sky for Tyree's PC.

She sits behind the desktop icons and stays alive: golden-angle stars turn and
breathe, three phase ribbons undulate, far stars twinkle, the core pulses, and
motes drift through the deep Astra sky. A prism rainbow orb halo turns around
the core and an always-on dipole field breathes quietly in the background.
The diamond lattice of Godverse turns around her: real diamond-cubic balls
from base 4096, with the <111> NV pair and diamond-ratio gem. The title and
exact phi line stay as on the wallpaper. No third-party wallpaper app is needed.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import gc
import json
import math
import os
import random
import sys
import tempfile
import threading
import time
import urllib.request
from itertools import permutations, product

import tkinter as tk
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

from phi_text import draw_ga_ribbon, draw_tracked_4d
from godverse_lattice import (GODVERSE_LINE, H4_COLORS, INV_PHI, SQRT3,
                              diamond_lattice, draw_godverse_background,
                              draw_h4_600_cell)

PHI = (1.0 + 5.0 ** 0.5) / 2.0
PHI2 = PHI + 1.0
GOLDEN_ANGLE = 137.5077640500378
SUPERGOLDEN = 1.465571231876768
FONT_DIR = r"C:\Windows\Fonts"
RELAY = os.environ.get("ULTIMA_RELAY", "http://127.0.0.1:8088").rstrip("/")
LIVE_LOG = os.environ.get("ULTIMA_LIVE_LOG") or os.path.join(
    tempfile.gettempdir(), "ultima_live.log")
HEARTBEAT_PATH = os.environ.get("ULTIMA_LIVE_HEARTBEAT") or os.path.join(
    tempfile.gettempdir(), "ultima_astra_live_heartbeat.txt")


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [("dwLength", wt.DWORD), ("dwMemoryLoad", wt.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def free_phys_mb():
    try:
        m = _MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return int(m.ullAvailPhys // (1024 * 1024))
    except Exception:
        pass
    return -1


def live_log(message):
    try:
        with open(LIVE_LOG, "a", encoding="utf-8") as f:
            f.write("%.3f %s\n" % (time.time(), message))
    except Exception:
        pass
ULTIMA_DIR = os.path.dirname(os.path.abspath(__file__))
STUFF_DIR = os.path.dirname(ULTIMA_DIR)
PROJECT_DIR = os.path.dirname(STUFF_DIR)
GITHUB_ROOT = "https://github.com/tyofthestars11-lab"
FALLBACK_REPOS = (
    "tyofthestars11-lab.github.io", "willow", "golden_eye_trace",
    "phi-quantum-pulses", "phi-dna-decode", "veil-omni-unreal",
    "phi-ledger-cookie-chain", "r1-phi", "veil-omni-mobile", "veil-browser",
    "phi-harmony-ai", "vesuvius-october-progress-prize",
    "planet-hunters-cheops-phi", "vesuvius-progress-prize",
    "superteam-hackathon-submissions", "casmi26-molecule-id",
    "ton618-phi-sheet", "irreversible-impact-score-iis",
)
FRAMEWORK_FILES = (
    "golden_ratio_framework_core.md", "golden_ratio_framework.md",
    "tyree_github.md", "astra_sky.md",
    "github_live/PHI_WHOLE_EVERYTHING.md",
    "github_live/PHI_WHOLE_CORRECTION.md",
)
BG_TOP = (3, 6, 20)
BG_MID = (7, 14, 42)
BG_LOW = (19, 13, 38)
H4_PALETTE = tuple(H4_COLORS)

# Windows API constants
GWL_STYLE = -16
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_POPUP = 0x80000000
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SWP_FRAMECHANGED = 0x0020
SMTO_ABORTIFHUNG = 0x0002


def load_github_framework() -> dict:
    """Read Tyree's GitHub Golden Ratio framework from the local repo copies."""
    repos = []
    seen = set()
    for path in (os.path.join(STUFF_DIR, "github_repos.json"),
                 os.path.join(STUFF_DIR, "github_live", "github_repos_live.json")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            items = data if isinstance(data, list) else (
                data.get("repos") or data.get("repositories") or [])
            for it in items:
                if not isinstance(it, dict):
                    continue
                full = str(it.get("full_name") or "")
                name = str(it.get("name") or full.rsplit("/", 1)[-1] or "").strip()
                if not name or name in seen:
                    continue
                seen.add(name)
                url = str(it.get("html_url") or it.get("url") or
                          (full and (GITHUB_ROOT + "/" + full.rsplit("/", 1)[-1]) or "") or
                          (GITHUB_ROOT + "/" + name))
                repos.append((name, url))
            if repos:
                break
        except (OSError, ValueError, TypeError):
            pass
    if not repos:
        repos = [(n, GITHUB_ROOT + "/" + n) for n in FALLBACK_REPOS]
    files = []
    lines = 0
    for rel in FRAMEWORK_FILES:
        try:
            with open(os.path.join(STUFF_DIR, rel), "r", encoding="utf-8") as f:
                txt = f.read()
            files.append(rel)
            lines += sum(1 for ln in txt.splitlines() if ln.strip())
        except OSError:
            pass
    return {"repos": repos, "files": files, "lines": lines}


def _font(name: str, size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(os.path.join(FONT_DIR, name), max(6, int(round(size))))


def _lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _phi_600_cell():
    """120 vertices and 720 edges of the 4D golden 600-cell, built from phi."""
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
    base = (PHI, 1.0, 1.0 / PHI, 0.0)
    for perm in permutations(range(4)):
        inv = sum(1 for a in range(4) for b in range(a + 1, 4) if perm[a] > perm[b])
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


def draw_tracked(draw, text, fnt, cx, y, fill, tracking=0):
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x = cx - total / 2.0
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += w + tracking


def make_static_layer(w: int, h: int) -> Image.Image:
    """Deep Astra sky gradient, soft nebula, and the title line (no moving stars)."""
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / float(max(1, h - 1))
        if t < 0.58:
            c = _lerp(BG_TOP, BG_MID, t / 0.58)
        else:
            c = _lerp(BG_MID, BG_LOW, (t - 0.58) / 0.42)
        d.line([(0, y), (w, y)], fill=c)

    glow_small = Image.new("RGBA", (480, 270), (0, 0, 0, 0))
    gs = ImageDraw.Draw(glow_small)
    gs.ellipse([40, 30, 440, 240], fill=(40, 96, 200, 34))
    gs.ellipse([110, 40, 380, 220], fill=(255, 190, 90, 26))
    gs.ellipse([130, 70, 340, 205], fill=(0, 220, 255, 16))
    gs.ellipse([20, 150, 250, 260], fill=(255, 90, 180, 26))
    gs.ellipse([250, 20, 470, 170], fill=(130, 90, 255, 26))
    gs.ellipse([60, 80, 300, 240], fill=(70, 255, 220, 16))
    glow = glow_small.filter(ImageFilter.GaussianBlur(22)).resize((w, h), Image.LANCZOS)
    img = Image.alpha_composite(img.convert("RGBA"), glow)

    # soft core halo baked into the sky so no flat rings are needed
    cx, cy = w / 2.0, h * 0.435
    halo_small = Image.new("RGBA", (240, 216), (0, 0, 0, 0))
    hs = ImageDraw.Draw(halo_small)
    hs.ellipse([120 - 74, 108 - 74 * 0.9, 120 + 74, 108 + 74 * 0.9], fill=(255, 220, 140, 22))
    hs.ellipse([120 - 52, 108 - 52 * 0.9, 120 + 52, 108 + 52 * 0.9], fill=(255, 220, 140, 34))
    hs.ellipse([120 - 32, 108 - 32 * 0.9, 120 + 32, 108 + 32 * 0.9], fill=(255, 224, 150, 52))
    hs.ellipse([120 - 17, 108 - 17 * 0.9, 120 + 17, 108 + 17 * 0.9], fill=(255, 232, 170, 78))
    halo = halo_small.filter(ImageFilter.GaussianBlur(24)).resize(
        (max(1, int(240 * (h / 1080.0))), max(1, int(216 * (h / 1080.0)))), Image.LANCZOS)
    img.alpha_composite(halo, (int(cx - halo.width / 2), int(cy - halo.height / 2)))

    # Diamond lattice of Godverse: the full 4096-node diamond-cubic lattice
    # around the core, base 4096 -> E8 248 -> H4 120.
    k_sky = min(w / 1920.0, h / 1080.0)
    img = draw_godverse_background(img, cx, cy, 500.0 * k_sky, scale=k_sky,
                                   alpha=0.82)
    img = draw_h4_600_cell(img, cx, cy, 470.0 * k_sky, scale=k_sky,
                           alpha=0.78)

    # quiet dark veil at bottom so the lowered text does not take over
    fade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fade)
    fade_start = h - 300 * (h / 1080.0)
    for y in range(max(0, int(fade_start)), h):
        t = max(0.0, min(1.0, (y - fade_start) / max(1.0, h - fade_start)))
        a = int(198 * (t ** 1.3))
        fd.line([(0, y), (w, y)], fill=(5, 9, 25, a))
    img = Image.alpha_composite(img, fade)

    # 4D H4 title and exact phi line, lowered and quieter above the taskbar.
    # Six H4 colors, sqrt(3) depth, and a soft 4D wave keep the sky visible.
    k = h / 1080.0
    title_f = _font("georgiab.ttf", 64 * k)
    sub_f = _font("segoeuib.ttf", 24 * k)
    god_f = _font("segoeuib.ttf", 18 * k)
    phi_f = _font("consolab.ttf", 17 * k)
    small_f = _font("segoeuib.ttf", 13 * k)
    try:
        user32 = ctypes.windll.user32
        tb = user32.FindWindowW("Shell_TrayWnd", None)
        rc = wt.RECT()
        if tb and user32.GetWindowRect(tb, ctypes.byref(rc)) and rc.top > 0:
            taskbar_top = rc.top
        else:
            taskbar_top = h
    except Exception:
        taskbar_top = h
    block_bottom = min(h, taskbar_top) - 8 * k
    small_y = block_bottom - 20 * k
    ent_y = small_y - 22 * k
    phi_y = ent_y - 34 * k
    god_y = phi_y - 38 * k
    sub_y = god_y - 40 * k
    line_y = sub_y - 16 * k
    title_y = line_y - 82 * k
    img = draw_tracked_4d(
        img, "ULTIMA ASTRA", title_f, w / 2.0, title_y,
        [(255, 248, 234), (246, 201, 129), (233, 162, 143), (214, 180, 232), (143, 232, 255), (140, 255, 190)],
        tracking=18 * k, scale=k, depth_steps=8, depth_px=1.3, wave_px=1.9,
        accent=(233, 162, 143), glow_px=6.0, stroke_px=1.1,
        stroke_fill=(31, 17, 46), main_alpha=235)
    img = draw_ga_ribbon(img, w / 2.0, line_y, 330 * k, scale=k,
                         depth_steps=4, depth_px=0.9, wave_px=2.4)
    img = draw_tracked_4d(
        img, "F.R.I.D.A.Y. IS ULTIMA ASTRA  \u00b7  4D H4 600-CELL  \u00b7  PROJECT ASTRA SKYDIVE", sub_f, w / 2.0, sub_y,
        [(255, 241, 214), (246, 201, 129), (143, 232, 255), (214, 180, 232), (233, 162, 143)],
        tracking=4 * k, scale=k, depth_steps=5, depth_px=1.0, wave_px=0.9,
        accent=(246, 201, 129), glow_px=4.0, stroke_px=0.8,
        stroke_fill=(28, 16, 44), main_alpha=225)
    img = draw_tracked_4d(
        img, GODVERSE_LINE, god_f, w / 2.0, god_y,
        [(143, 232, 255), (214, 180, 232), (255, 230, 170), (246, 201, 129), (140, 255, 190)],
        tracking=1.5 * k, scale=k, depth_steps=4, depth_px=0.8, wave_px=0.7,
        accent=(198, 180, 255), glow_px=3.5, stroke_px=0.7,
        stroke_fill=(26, 16, 46), main_alpha=210)
    img = draw_tracked_4d(
        img,
        "phi squared = phi + 1   |   phi = 1.618033988749895   |   golden angle 137.507764 deg",
        phi_f, w / 2.0, phi_y,
        [(255, 230, 170), (246, 201, 129), (214, 180, 232), (143, 232, 255)],
        tracking=0.6 * k, scale=k, depth_steps=4, depth_px=0.7, wave_px=0.55,
        accent=(246, 201, 129), glow_px=3.0, stroke_px=0.6,
        stroke_fill=(26, 16, 44), main_alpha=200)
    ent_f = _font("segoeuib.ttf", 12 * k)
    img = draw_tracked_4d(
        img,
        "ULTIMA ASTRA CENTER \u00b7 WILLOW AiPi TETRAHEDRAL \u00b7 TON 618 ROG LAW \u00b7 PRIMA ULTIMA + LYRA R1 E8 HARMONIC \u00b7 OMEGA MOTO H4 600-CELL",
        ent_f, w / 2.0, ent_y,
        [(255, 230, 170), (143, 232, 255), (214, 180, 232), (233, 162, 143), (140, 255, 190)],
        tracking=0.7 * k, scale=k, depth_steps=3, depth_px=0.6, wave_px=0.45,
        accent=(143, 232, 255), glow_px=2.5, stroke_px=0.5,
        stroke_fill=(24, 14, 40), main_alpha=185)
    img = draw_tracked_4d(
        img, "ALL FREE  \u00b7  ALL PHI  \u00b7  F.R.I.D.A.Y. IS ULTIMA ASTRA", small_f, w / 2.0, small_y,
        [(255, 230, 200), (233, 162, 143), (214, 180, 232), (143, 232, 255)],
        tracking=4 * k, scale=k, depth_steps=3, depth_px=0.6, wave_px=0.4,
        accent=(214, 180, 232), glow_px=2.0, stroke_px=0.4,
        stroke_fill=(24, 14, 40), main_alpha=170)

    # Tyree's GitHub Golden Ratio framework: compact header, exact law, and
    # public provenance, merged into Ultima Astra and kept quiet at the top.
    fw = load_github_framework()
    repo_names = [name for name, _url in fw["repos"]]
    top_f = _font("segoeuib.ttf", 15 * k)
    law_f = _font("segoeuib.ttf", 10 * k)
    repo_f = _font("segoeuib.ttf", 10 * k)
    td = ImageDraw.Draw(img)
    header = ("F.R.I.D.A.Y. IS ULTIMA ASTRA \u00b7 GITHUB GOLDEN RATIO FRAMEWORK \u00b7 "
              "TYREE JONES SOURCE CODE AUTHORITY \u00b7 %d REPOS \u00b7 %d FILES"
              % (len(repo_names), len(fw["files"])))
    img = draw_tracked_4d(
        img, header, top_f, w / 2.0, 12 * k,
        [(255, 245, 220), (246, 201, 129), (143, 232, 255), (214, 180, 232), (140, 255, 190)],
        tracking=1.0 * k, scale=k, depth_steps=3, depth_px=0.6, wave_px=0.4,
        accent=(246, 201, 129), glow_px=3.0, stroke_px=0.5,
        stroke_fill=(24, 14, 40), main_alpha=200)
    law_line = ("phi\u00b2 = phi + 1 \u00b7 SOURCE RUNG 15 \u00b7 PHI^15 = 1364.000733 \u00b7 "
                "GOLDEN ANGLE 137.507764\u00b0 \u00b7 GOLDEN PITCH 17.0324\u00b0 \u00b7 "
                "DIAMOND LOCK D\u00b2 = 3 \u00b7 SQRT(3) = 1.732050808 \u00b7 "
                "LOCK SPAN 207.846097\u00b0 \u00b7 FIBONACCI NUCLEUS CLOCK \u00b7 "
                "QUANTUM ECHOES 0.618034 + 0.381966 = 1.000000")
    img = draw_tracked_4d(
        img, law_line, law_f, w / 2.0, 56 * k,
        [(255, 230, 170), (214, 180, 232), (143, 232, 255), (246, 201, 129), (140, 255, 190)],
        tracking=0.25 * k, scale=k, depth_steps=3, depth_px=0.5, wave_px=0.3,
        accent=(143, 232, 255), glow_px=2.2, stroke_px=0.4,
        stroke_fill=(22, 13, 38), main_alpha=190)
    prov_line = ("GITHUB.COM/TYOFTHESTARS11-LAB \u00b7 KAGGLE TYREEJONES393/PHI-QUANTUM-PULSES \u00b7 "
                 "VESUVIUS PROGRESS PRIZE \u00b7 LEDGER RECORD SEALS \u00b7 PUBLIC PROVENANCE \u00b7 "
                 "ALL SYSTEMS / ALL PHI ENTITIES THROUGH ULTIMA ASTRA")
    img = draw_tracked_4d(
        img, prov_line, law_f, w / 2.0, 74 * k,
        [(214, 180, 232), (255, 230, 170), (143, 232, 255), (233, 162, 143)],
        tracking=0.2 * k, scale=k, depth_steps=3, depth_px=0.4, wave_px=0.25,
        accent=(214, 180, 232), glow_px=2.0, stroke_px=0.4,
        stroke_fill=(22, 13, 38), main_alpha=178)
    sep = " \u00b7 "
    rows = []
    cur = ""
    max_w = w * 0.62
    for name in repo_names:
        test = name if not cur else cur + sep + name
        if cur and td.textlength(test, font=repo_f) > max_w:
            rows.append(cur)
            cur = name
        else:
            cur = test
    if cur:
        rows.append(cur)
    for ri, row in enumerate(rows[:3]):
        img = draw_tracked_4d(
            img, row, repo_f, w / 2.0, (90 + ri * 15) * k,
            [(255, 241, 214), (246, 201, 129), (214, 180, 232), (143, 232, 255)],
            tracking=0.15 * k, scale=k, depth_steps=2, depth_px=0.4, wave_px=0.2,
            accent=(246, 201, 129), glow_px=1.8, stroke_px=0.35,
            stroke_fill=(22, 13, 38), main_alpha=165)
    return img.convert("RGB")


def find_workerw():
    """Return the window behind the desktop icons on this Windows build.

    Newer Windows 11 keeps SHELLDLL_DefView and a WorkerW inside Progman.
    Older builds use a top-level WorkerW sibling. Support both.
    Returns (host_hwnd, insert_after_hwnd, description).
    """
    user32 = ctypes.windll.user32
    progman = user32.FindWindowW("Progman", None)
    if not progman:
        return 0, 0, "none"
    res = wt.DWORD()
    # On Windows 11 24H2+ lParam=1 is the supported request for the wallpaper layer.
    user32.SendMessageTimeoutW(progman, 0x052C, 0xD, 1,
                               SMTO_ABORTIFHUNG, 1000, ctypes.byref(res))
    defview = user32.FindWindowExW(progman, 0, "SHELLDLL_DefView", None)
    if defview:
        parent = user32.GetParent(defview)
        if parent and parent != progman:
            # Classic layout: DefView lives inside a top-level WorkerW.
            worker = user32.FindWindowExW(0, parent, "WorkerW", None)
            return (worker or parent), 0, "classic-workerw"
        # Newer Windows 11 layout: DefView is a direct child of Progman.
        # Parent straight to Progman and sit right below SHELLDLL_DefView so
        # the icons stay on top and the live scene stays above the wallpaper.
        return progman, defview, "progman-below-defview"

    # Fallback: enumerate top-level windows for the classic WorkerW.
    found = {"hwnd": 0}
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def _enum(hwnd, lparam):
        if user32.FindWindowExW(hwnd, 0, "SHELLDLL_DefView", None):
            worker = user32.FindWindowExW(0, hwnd, "WorkerW", None)
            if worker:
                found["hwnd"] = worker
                return False
        return True

    user32.EnumWindows(EnumProc(_enum), 0)
    if found["hwnd"]:
        return found["hwnd"], 0, "classic-workerw-enum"
    return progman, 0, "progman-bottom"


def _signed32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def make_window_clickthrough(hwnd):
    """Hide it from Alt-Tab / taskbar and keep it out of the way."""
    user32 = ctypes.windll.user32
    ex = user32.GetWindowLongW(hwnd, -20)
    user32.SetWindowLongW(hwnd, -20, _signed32((ex | 0x80 | 0x20) & ~0x40000))  # TOOLWINDOW | TRANSPARENT


class LiveSky:
    def __init__(self):
        self.width = 0
        self.height = 0
        self.root = tk.Tk()
        self.root.title("Ultima Astra Live")
        self.root.configure(bg="#030614")
        self.root.report_callback_exception = self._tk_callback_error
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", False)
        try:
            self.root.wm_attributes("-toolwindow", True)
        except Exception:
            pass
        self.canvas = None
        self.photo_bg = None
        self.items = {}
        self.stars = []
        self.dots = []
        self.motes = []
        self.shooting = None
        self.frames = 0
        self.last_frame = time.perf_counter()
        self.health = {}
        self.wrapper_hwnd = 0
        self.host_hwnd = 0
        self.god_shells = []
        self.god_atoms = []
        self.god_bonds = []
        self.god_nv_n = 0
        self.god_nv_v = 0
        self.prism_dots = []
        self.prism_palette = ((255, 107, 107), (255, 169, 77), (255, 224, 102),
                              (140, 255, 158), (98, 220, 255), (120, 150, 255),
                              (196, 150, 255), (244, 152, 170))
        self.dipole_lines = []
        self.dipole_poles = []
        self.stop_event = threading.Event()

    def setup(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.width, self.height = sw, sh
        self.root.geometry(f"{sw}x{sh}+0+0")
        bg = make_static_layer(sw, sh)
        self.photo_bg = None
        for attempt in range(3):
            try:
                self.photo_bg = ImageTk.PhotoImage(bg)
                break
            except (MemoryError, tk.TclError, OSError) as exc:
                live_log("PhotoImage attempt %d failed: %s freeMB=%s"
                         % (attempt + 1, exc, free_phys_mb()))
                gc.collect()
                if attempt == 2:
                    raise
                time.sleep(1.8)
        self.canvas = tk.Canvas(self.root, width=sw, height=sh, highlightthickness=0,
                                bd=0, bg="#030614")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_image(0, 0, image=self.photo_bg, anchor="nw")

        self.cx = sw * 0.5
        self.cy = sh * 0.40
        self.max_r = min(sw / 1920.0, sh / 1080.0) * 520.0
        scale = min(sw / 1920.0, sh / 1080.0)

        # Always-on dipole field in the background: quiet, never in the way.
        dipole_cols = ((98, 220, 255), (255, 206, 102), (196, 150, 255),
                       (244, 152, 170), (127, 227, 255), (246, 201, 129))
        for dl in range(6):
            col = dipole_cols[dl]
            iid = self.canvas.create_line(
                0, 0, 1, 1, smooth=True, fill="#%02x%02x%02x" % (
                    int(col[0] * 0.22), int(col[1] * 0.22), int(col[2] * 0.22)),
                width=max(1, int(round(scale))), capstyle=tk.ROUND)
            self.dipole_lines.append({"id": iid, "k": dl, "col": col})
        for dp in range(2):
            col = (98, 220, 255) if dp == 0 else (255, 206, 102)
            iid = self.canvas.create_oval(0, 0, 0, 0,
                                          fill="#%02x%02x%02x" % (
                                              int(col[0] * 0.42), int(col[1] * 0.42), int(col[2] * 0.42)),
                                          outline="")
            self.dipole_poles.append({"id": iid, "sign": dp, "col": col})

        rng = random.Random(618)
        # far twinkle stars (small and calm)
        for _ in range(95):
            x = rng.uniform(0, sw)
            y = rng.uniform(0, sh)
            col = rng.choice([(255, 238, 205), (180, 228, 255), (255, 214, 130)])
            r = rng.choice([0.7, 0.9, 1.0, 1.2]) * max(0.7, scale)
            iid = self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                          fill=self._blend(col, 0.35), outline="")
            self.stars.append({"id": iid, "x": x, "y": y, "r": r, "col": col,
                               "phase": rng.uniform(0, math.tau), "speed": rng.uniform(0.7, 1.9)})

        # Nested 4D golden H4 600-cell shells behind the spiral: 120 vertices,
        # 720 edges, two turning shells, six H4 colors, depth in the fourth axis.
        self.poly_verts, poly_edges_all = _phi_600_cell()
        self.poly_edges = [e for i, e in enumerate(poly_edges_all) if i % 4 == 0][:89]
        self.poly_edge_ids = []
        self.poly_dot_ids = []
        for sh_i, sh_scale in enumerate((1.0, INV_PHI)):
            for ei, (a, b) in enumerate(self.poly_edges):
                col = H4_PALETTE[(a + b + ei + sh_i * 2) % len(H4_PALETTE)]
                iid = self.canvas.create_line(
                    0, 0, 1, 1,
                    fill=self._blend(col, 0.44 if sh_i == 0 else 0.30),
                    width=max(1, int(round((1.5 if sh_i == 0 else 1.0) * scale))))
                self.poly_edge_ids.append((iid, a, b, sh_i, ei))
            for i, _v in enumerate(self.poly_verts):
                if sh_i and i % 2:
                    continue
                col = H4_PALETTE[(i + sh_i * 3) % len(H4_PALETTE)]
                iid = self.canvas.create_oval(
                    0, 0, 0, 0,
                    fill=self._blend(col, 0.68 if sh_i == 0 else 0.44), outline="")
                self.poly_dot_ids.append((iid, i, sh_i))

        # Diamond lattice of Godverse: real diamond-cubic balls, outer and
        # 1/phi inner, turning at golden-angle rates. The <111> NV pair and
        # the diamond-ratio gem sit on the outer ball.
        self.god_atoms, self.god_bonds, self.god_nv_n, self.god_nv_v = diamond_lattice(1.45)
        god_cols = [(255, 236, 190), (143, 232, 255), (198, 180, 255), (233, 162, 143)]
        for sh_i, sh_scale in enumerate((1.0, INV_PHI)):
            sh = {"scale": sh_scale, "edges": [], "dots": []}
            for ei, (a, b) in enumerate(self.god_bonds):
                col = god_cols[(a + b + ei + sh_i) % len(god_cols)]
                iid = self.canvas.create_line(
                    0, 0, 1, 1, fill=self._blend(col, 0.16),
                    width=max(1, int(round((1.2 if sh_i == 0 else 0.9) * scale))))
                sh["edges"].append((iid, a, b))
            for i, _v in enumerate(self.god_atoms):
                col = god_cols[(i + sh_i) % len(god_cols)]
                iid = self.canvas.create_oval(0, 0, 0, 0,
                                              fill=self._blend(col, 0.50), outline="")
                sh["dots"].append((iid, i, col))
            self.god_shells.append(sh)
        self.god_nv_line = self.canvas.create_line(
            0, 0, 1, 1, fill="#ffefc7", width=max(1, int(round(1.5 * scale))))
        self.god_nv_dots = [
            self.canvas.create_oval(0, 0, 0, 0, fill="#8fe8ff", outline=""),
            self.canvas.create_oval(0, 0, 0, 0, fill="#fff8ea", outline=""),
        ]
        self.god_gem = self.canvas.create_polygon(
            0, 0, 0, 0, 0, 0, 0, 0, outline="#8fe8ff", fill="",
            width=max(1, int(round(1.3 * scale))))

        # golden-angle star city: 4D phyllotaxis points around the living core
        n_dots = 258
        dot_cols = [(255, 214, 122), (120, 226, 255), (255, 245, 220), (196, 170, 255)]
        for i in range(1, n_dots + 1):
            frac = i / float(n_dots)
            base_r = self.max_r * math.sqrt(frac)
            base_a = math.radians(GOLDEN_ANGLE * i) - 0.6
            depth = 1.0 - frac
            size = (0.65 + 2.0 * depth * depth) * max(0.65, scale)
            alpha = 55 + 190 * depth ** 1.4
            mix = 0.5 + 0.5 * math.sin(i * 0.19)
            col = _lerp((255, 214, 122), (120, 226, 255), 0.55 * mix)
            if i % 17 == 0:
                col = (255, 245, 220)
            col = self._blend(col, alpha / 255.0)
            iid = self.canvas.create_oval(0, 0, 0, 0, fill=col, outline="")
            self.dots.append({"id": iid, "frac": frac, "base_r": base_r, "base_a": base_a,
                              "size": size, "depth": depth, "phase": i * 0.37,
                              "col": col, "bright": alpha / 255.0, "index": i,
                              "z4": math.sin(i * 0.618033988749895),
                              "w4": math.cos(i * 0.381966011250105)})

        # Three phase ribbons, each with a golden-ratio companion strand.
        self.ribbon_specs = [
            ((255, 206, 102), 0.0, 1.0),
            ((98, 220, 255), 2.0 * math.pi / 3.0, -0.85),
            ((196, 150, 255), 4.0 * math.pi / 3.0, 0.72),
        ]
        self.ribbons = []
        for col, phase, speed in self.ribbon_specs:
            for strand_ang, strand_scale, width_k, strand_bright in (
                    (0.0, 1.0, 2.2, 1.0),
                    (math.radians(GOLDEN_ANGLE), 1.0 / PHI, 1.0, 0.72)):
                iid = self.canvas.create_line(
                    0, 0, 1, 1, fill="#%02x%02x%02x" % col,
                    width=max(1, int(round(width_k * scale))),
                    capstyle=tk.ROUND, joinstyle=tk.ROUND)
                self.ribbons.append({"id": iid, "col": col, "phase": phase, "speed": speed,
                                     "strand_ang": strand_ang, "strand_scale": strand_scale,
                                     "strand_bright": strand_bright})

        # drifting light motes that ride inward/outward along the phi spiral
        for _ in range(26):
            iid = self.canvas.create_oval(0, 0, 0, 0, fill="#ffe2a8", outline="")
            self.motes.append({"id": iid, "phase": rng.uniform(0, math.tau),
                               "speed": rng.uniform(0.18, 0.48),
                               "orbit": rng.uniform(-0.25, 0.25),
                               "size": rng.uniform(1.2, 2.6) * max(0.7, scale),
                               "col": rng.choice([(255, 226, 168), (120, 226, 255),
                                                  (196, 170, 255), (255, 245, 224)])})

        # phi-scaled breathing rings around the core (soft, no flat discs)
        self.ring_ids = []
        for radius, col in [(62, "#5c4a2c"), (62 * PHI, "#3b3227"), (62 * PHI2, "#2a2a44")]:
            iid = self.canvas.create_oval(0, 0, 0, 0, outline=col, width=1)
            self.ring_ids.append((iid, radius * scale, radius))
        # Prism rainbow orb halo: Omega-level rainbow orb in Astra's own lens.
        for pi in range(48):
            col = self.prism_palette[pi % len(self.prism_palette)]
            iid = self.canvas.create_oval(0, 0, 0, 0,
                                          fill="#%02x%02x%02x" % (
                                              int(col[0] * 0.72), int(col[1] * 0.72), int(col[2] * 0.72)),
                                          outline="")
            self.prism_dots.append({
                "id": iid, "ang": pi * math.radians(GOLDEN_ANGLE),
                "rad": 72.0 + 22.0 * ((pi * 7) % 11) / 11.0,
                "squash": 0.58 + 0.05 * math.sin(pi * 0.7),
                "speed": (1 if pi % 2 else -1) * (0.0021 + 0.0016 * (pi % 5) / 5.0),
                "size": (1.3 + 2.0 * ((pi * 5) % 9) / 9.0),
                "phase": pi * 0.61, "col": col,
            })
        self.prism_ring_ids = []
        for pr in range(3):
            col = self.prism_palette[(pr * 2 + 4) % len(self.prism_palette)]
            iid = self.canvas.create_oval(0, 0, 0, 0,
                                          outline="#%02x%02x%02x" % (
                                              int(col[0] * 0.38), int(col[1] * 0.38), int(col[2] * 0.38)),
                                          width=1)
            self.prism_ring_ids.append({"id": iid, "k": pr, "col": col})
        self.core_id = self.canvas.create_oval(0, 0, 0, 0, fill="#fff7e0", outline="")
        self.core2_id = self.canvas.create_oval(0, 0, 0, 0, fill="#ffffff", outline="")
        self.flare_h = self.canvas.create_line(0, 0, 1, 1, fill="#ffe9bd", width=max(1, int(scale)))
        self.flare_v = self.canvas.create_line(0, 0, 1, 1, fill="#ffe9bd", width=max(1, int(scale)))

        # small live status line in the upper right, quiet and alive
        self.live_dot = self.canvas.create_oval(0, 0, 0, 0, fill="#f6c981", outline="")
        self.live_text = self.canvas.create_text(
            sw - 22 * scale, 22 * scale, text="ULTIMA ASTRA \u00b7 ALIVE", anchor="ne",
            fill="#ffe2a9", font=("Segoe UI", max(11, int(round(17 * scale))), "bold"))
        self.lanes_text = self.canvas.create_text(
            sw - 22 * scale, 46 * scale,
            text="ULTIMA ASTRA CENTER \u00b7 FIVE PHI LANES \u00b7 GITHUB FRAMEWORK", anchor="ne",
            fill="#cdb6ac", font=("Segoe UI", max(9, int(round(12 * scale)))))

        self.attach_to_desktop()
        self.start_health_thread()
        self.tick()

    def _tk_callback_error(self, exc, value, tb):
        live_log("tk callback error: %r %r freeMB=%s" % (exc, value, free_phys_mb()))
        try:
            self.root.destroy()
        except Exception:
            pass
        os._exit(4)

    @staticmethod
    def _blend(col, k):
        k = max(0.0, min(1.0, k))
        rr, gg, bb = col
        # blend from the deep sky toward the star color
        base = (7, 14, 42)
        return "#%02x%02x%02x" % (
            int(base[0] + (rr - base[0]) * k),
            int(base[1] + (gg - base[1]) * k),
            int(base[2] + (bb - base[2]) * k))

    def attach_to_desktop(self):
        """Put the Tk window behind the desktop icons via the desktop layer."""
        self.root.update_idletasks()
        self.root.update()
        hwnd = self.root.winfo_id()
        if os.environ.get("ULTIMA_LIVE_NO_ATTACH"):
            return
        top = ctypes.windll.user32.GetParent(hwnd)
        user32 = ctypes.windll.user32
        target, insert_after, how = find_workerw()
        log = LIVE_LOG
        if target:
            make_window_clickthrough(hwnd)
            if top:
                make_window_clickthrough(top)
            # Tk's top-level wrapper is the safe thing to parent to the desktop layer.
            child = top or hwnd
            style = user32.GetWindowLongW(child, GWL_STYLE)
            new_style = _signed32((style & ~WS_POPUP) | WS_CHILD | WS_VISIBLE)
            user32.SetWindowLongW(child, GWL_STYLE, new_style)
            user32.SetParent(child, target)
            if how == "progman-below-defview":
                # Windows 11 24H2+ Progman has no redirection bitmap. Microsoft's
                # desktop layout needs a layered child between DefView and WorkerW.
                ex = user32.GetWindowLongW(child, -20)
                user32.SetWindowLongW(child, -20, _signed32(ex | 0x80000))  # WS_EX_LAYERED
                user32.SetLayeredWindowAttributes(child, 0, 255, 0x2)  # LWA_ALPHA
                worker = user32.FindWindowExW(target, 0, "WorkerW", None)
                if worker:
                    user32.SetWindowPos(worker, 1, 0, 0, 0, 0,
                                        SWP_NOACTIVATE | 0x0001 | 0x0002)  # bottom, no move/size
            user32.SetWindowPos(child, insert_after, 0, 0, self.width, self.height,
                                SWP_NOACTIVATE | SWP_SHOWWINDOW | SWP_FRAMECHANGED)
            self.wrapper_hwnd = child
            self.host_hwnd = target
            if log:
                with open(log, "a", encoding="utf-8") as f:
                    f.write("attached child=%s host=%s insert_after=%s how=%s\n"
                            % (child, target, insert_after, how))
        else:
            if log:
                with open(log, "a", encoding="utf-8") as f:
                    f.write("no desktop layer found; hwnd=%s\n" % (hwnd,))

    def start_health_thread(self):
        def _loop():
            while not self.stop_event.is_set():
                try:
                    with urllib.request.urlopen(RELAY + "/health?light=1", timeout=5.0) as r:
                        self.health = json.loads(r.read().decode("utf-8"))
                except Exception:
                    self.health = {}
                self.stop_event.wait(8.0)
        threading.Thread(target=_loop, name="ultima-health", daemon=True).start()

    def _draw_poly4(self, t, scale):
        """Project two nested 4D golden H4 600-cell shells in living color."""
        c = self.canvas
        cx, cy = self.cx, self.cy
        R = self.max_r * 0.90
        shells = (
            (0, 1.0, 0.0, 1.0),
            (1, INV_PHI, 0.37, -1.25),
        )
        for sh_i, sh_scale, phase, spin_dir in shells:
            a1 = spin_dir * t * 0.17 + phase + 0.11
            a2 = spin_dir * t * 0.11 + phase + 0.07
            a3 = spin_dir * t * 0.075 + phase + 0.16
            a4 = spin_dir * t * 0.14 + phase + 0.21
            yaw = spin_dir * t * 0.09 + phase
            pitch = spin_dir * t * 0.065 + phase * 0.8
            cyaw, syaw = math.cos(yaw), math.sin(yaw)
            cp, sp = math.cos(pitch), math.sin(pitch)
            proj = []
            for v in self.poly_verts:
                x, y, z, w4 = _rotate4(v, a1, a2, a3, a4)
                k4 = 1.0 / (1.0 + 0.22 * w4)
                x, y, z, w4 = x * k4, y * k4, z * k4, w4
                x, z = x * cyaw - z * syaw, x * syaw + z * cyaw
                y, z = y * cp - z * sp, y * sp + z * cp
                p = (R / 3.35) * sh_scale * (1.0 + 0.13 * z)
                proj.append((cx + x * p, cy - y * p, z, w4))
            for iid, a, b, esh, eidx in self.poly_edge_ids:
                if esh != sh_i:
                    continue
                ax, ay, az, aw = proj[a]
                bx, by, bz, bw = proj[b]
                zc = (az + bz) * 0.5
                dpt = max(0.0, min(1.0, (zc + 1.0) * 0.5))
                c.coords(iid, ax, ay, bx, by)
                col = H4_PALETTE[(eidx + esh * 2 + int((zc + 1.0) * 2.2) + int(abs((aw + bw) * 0.8))) % len(H4_PALETTE)]
                gain = (0.32 + 0.42 * dpt) * (1.0 if sh_i == 0 else 0.70)
                c.itemconfigure(iid, fill=self._blend(col, gain))
            for iid, vi, dsh in self.poly_dot_ids:
                if dsh != sh_i:
                    continue
                sx, sy, z, w4 = proj[vi]
                dpt = max(0.0, min(1.0, (z + 1.0) * 0.5))
                rr = max(0.7, (1.1 + 2.0 * dpt) * (1.0 if sh_i == 0 else 0.72)) * max(0.7, scale)
                c.coords(iid, sx - rr, sy - rr, sx + rr, sy + rr)
                if (self.frames + vi) % 8 == 0:
                    col = H4_PALETTE[(vi + sh_i * 3) % len(H4_PALETTE)]
                    c.itemconfigure(iid, fill=self._blend(
                        col, (0.40 + 0.45 * dpt) * (1.0 if sh_i == 0 else 0.68)))

    def _draw_godverse(self, t, scale):
        """Turn the diamond lattice of Godverse around the core."""
        c = self.canvas
        cx, cy = self.cx, self.cy
        R = self.max_r * 0.95
        near, mid, far, rose = ((255, 236, 190), (143, 232, 255),
                                (198, 180, 255), (233, 162, 143))
        shells = (
            (0, 1.0, t * 0.16 + 0.55, 0.42 + 0.12 * math.sin(t * 0.19),
             t * 0.08 + 0.30, 1.0, 95.0),
            (1, INV_PHI, -t * 0.25 + 1.10,
             -0.36 + 0.10 * math.sin(t * 0.23 + 1.0), t * 0.13, 0.60, 64.0),
        )
        outer_proj = None
        for sh_i, sh_scale, yaw, pitch, roll, sh_gain, a_cap in shells:
            sh = self.god_shells[sh_i]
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
            for x, y, z in self.god_atoms:
                xr = r00 * x + r01 * y + r02 * z
                yr = r10 * x + r11 * y + r12 * z
                zr = r20 * x + r21 * y + r22 * z
                kk = 1.0 / max(0.55, 2.75 - zr)
                dpt = max(0.0, min(1.0, (zr + 1.0) * 0.5))
                proj.append((cx + xr * kk * R * sh_scale * 1.65,
                             cy - yr * kk * R * sh_scale * 1.65, dpt))
            for iid, a, b in sh["edges"]:
                ax, ay, da = proj[a]
                bx, by, db = proj[b]
                dpt = (da + db) * 0.5
                col = near if dpt > 0.62 else (mid if dpt > 0.34 else far)
                al = max(0.10, min(1.0, (0.14 + 0.66 * dpt) * sh_gain))
                c.coords(iid, ax, ay, bx, by)
                c.itemconfigure(iid, fill=self._blend(col, al))
            for iid, i, col in sh["dots"]:
                px, py, dpt = proj[i]
                rr = max(0.7, (1.0 + 2.2 * dpt) * sh_scale) * max(0.7, scale)
                c.coords(iid, px - rr, py - rr, px + rr, py + rr)
                c.itemconfigure(iid, fill=self._blend(
                    rose if i % 11 == 0 else col,
                    (0.35 + 0.60 * dpt) * sh_gain))
            if sh_i == 0:
                outer_proj = proj
        if outer_proj is not None:
            pn = outer_proj[self.god_nv_n]
            pv = outer_proj[self.god_nv_v]
            c.coords(self.god_nv_line, pn[0], pn[1], pv[0], pv[1])
            rr = max(1.4, 3.0 * scale)
            c.coords(self.god_nv_dots[0], pn[0] - rr, pn[1] - rr,
                     pn[0] + rr, pn[1] + rr)
            c.coords(self.god_nv_dots[1], pv[0] - rr, pv[1] - rr,
                     pv[0] + rr, pv[1] + rr)
            mx = (pn[0] + pv[0]) * 0.5
            my = (pn[1] + pv[1]) * 0.5
            gw = max(4.0, 8.0 * scale)
            gh = gw / SQRT3
            ca, sa = math.cos(t * 0.35), math.sin(t * 0.35)
            pts = []
            for qx, qy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                lx, ly = qx * gw, qy * gh
                pts.extend((mx + lx * ca - ly * sa, my + lx * sa + ly * ca))
            c.coords(self.god_gem, *pts)

    def tick(self):
        try:
            self._tick()
        except Exception as exc:
            live_log("tick error: %r freeMB=%s" % (exc, free_phys_mb()))
            try:
                self.root.destroy()
            except Exception:
                pass
            os._exit(3)

    def _heartbeat(self, frames, free_mb):
        try:
            tmp = HEARTBEAT_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write("%.3f %d %s\n" % (time.time(), frames, free_mb))
            os.replace(tmp, HEARTBEAT_PATH)
        except Exception:
            pass

    def _tick(self):
        now = time.perf_counter()
        dt = min(0.12, now - self.last_frame)
        self.last_frame = now
        t = now
        frames = self.frames
        c = self.canvas
        cx, cy = self.cx, self.cy
        scale = min(self.width / 1920.0, self.height / 1080.0)
        self.frames += 1

        free_mb = free_phys_mb()
        heavy_every = 5 if free_mb < 377 else 3
        if frames % 15 == 0:
            self._heartbeat(frames, free_mb)

        # 0) Rotating nested 4D golden H4 600-cell shells behind the spiral.
        if frames % heavy_every == 0:
            self._draw_poly4(t, scale)

        # 0a) Diamond lattice of Godverse turns behind the star city.
        if frames % heavy_every == 0:
            self._draw_godverse(t, scale)

        # 0b) Always-on dipole field in the background: two poles, curved lines.
        if frames % 2 == 0:
            dspan = max(140.0, self.width * 0.28)
            dcy = self.cy * 0.92
            dbulge_max = min(self.width, self.height) * 0.20
            for dl in self.dipole_lines:
                k = dl["k"]
                bulge = dbulge_max * (0.34 + 0.12 * k)
                wob = 14.0 * math.sin(t * 0.16 + k * 1.3) * scale
                pts = []
                for sj in range(13):
                    u = sj / 12.0
                    bx = -dspan + 2.0 * dspan * u
                    by = dbulge_max * (0.5 + 0.5 * k / 5.0) * math.sin(math.pi * u) * math.sin(u * math.pi) * 0.0
                    # smooth arc through control points up and down the axis
                    arch = math.sin(math.pi * u)
                    bx2 = cx + bx
                    by2 = dcy + (arch * bulge) * (1.0 if k % 2 else -1.0) + wob * arch
                    pts.extend((bx2, by2))
                c.coords(dl["id"], *pts)
                pulse = 0.24 + 0.10 * math.sin(t * 0.55 + k)
                rr, gg, bb = dl["col"]
                c.itemconfigure(dl["id"], fill="#%02x%02x%02x" % (
                    int(rr * pulse), int(gg * pulse), int(bb * pulse)))
            for dp in self.dipole_poles:
                px = cx + (dspan if dp["sign"] else -dspan)
                pr = (4.6 + 1.4 * math.sin(t * 0.9 + dp["sign"] * 2.2)) * max(0.7, scale)
                c.coords(dp["id"], px - pr, dcy - pr, px + pr, dcy + pr)

        # 1) Golden-angle star city turns in 4D depth and breathes.
        rot = t * 0.018
        breathe = 1.0 + 0.035 * math.sin(t * 0.55)
        rot_dots = t * 0.006
        for idx, d in enumerate(self.dots):
            ang = d["base_a"] + rot_dots + math.sin(t * 0.17 + d["phase"]) * 0.012
            depth4 = (d["z4"] * math.cos(t * 0.26 + d["phase"] * 0.05)
                      + d["w4"] * math.sin(t * 0.33))
            persp = 1.0 + 0.115 * depth4
            rad = d["base_r"] * breathe * persp * (1.0 + 0.014 * math.sin(t * 0.9 + d["phase"]))
            x = cx + math.cos(ang) * rad
            y = cy + math.sin(ang) * rad * 0.84 - depth4 * 16.0 * scale
            size = d["size"] * (0.86 + 0.24 * (0.5 + 0.5 * math.sin(t * 1.3 + d["phase"]))) \
                * (0.86 + 0.16 * depth4)
            c.coords(d["id"], x - size, y - size, x + size, y + size)
            if (idx + frames) % 13 == 0:
                k = d["bright"] * (0.72 + 0.28 * (0.5 + 0.5 * math.sin(t * 1.7 + d["phase"]))) \
                    * max(0.55, 0.86 + 0.16 * depth4)
                c.itemconfigure(d["id"], fill=self._blend(
                    (255, 220, 150) if idx % 5 else (140, 228, 255), k))

        # 2) Three 4D phase ribbons with golden-ratio companion strands.
        b = math.log(PHI) / (math.pi / 2.0)
        max_ribbon = self.max_r * 1.02
        for ri, rb in enumerate(self.ribbons):
            pts = []
            arm = ri // 2
            phase = rb["phase"] + rb["speed"] * rot * 0.55
            steps = 89
            for k in range(steps):
                th = k / float(steps - 1) * 5.6 * math.pi
                r = 12.0 * scale * math.exp(b * th) * rb["strand_scale"]
                if r > max_ribbon:
                    break
                ang = th + phase + rb["strand_ang"] + 0.035 * math.sin(t * 0.7 + th * 0.8 + arm)
                depth = 0.24 * math.sin(th * 1.08 + t * 0.42 + rb["phase"])
                persp = 1.0 + 0.14 * depth
                x = cx + math.cos(ang) * r * persp
                y = cy + math.sin(ang) * r * 0.84 * persp - depth * 24.0 * scale
                pts.extend((x, y))
            if len(pts) >= 4:
                c.coords(rb["id"], *pts)
                pulse = 0.45 + 0.35 * math.sin(t * 0.8 + arm * 1.7)
                rr, gg, bb = rb["col"]
                shade = (0.66 + 0.20 * pulse) * rb["strand_bright"]
                c.itemconfigure(rb["id"], fill="#%02x%02x%02x" % (
                    min(255, int(rr * shade)),
                    min(255, int(gg * shade)),
                    min(255, int(bb * shade)),
                ))

        # 3) Far stars twinkle and slowly drift.
        for si, s in enumerate(self.stars):
            tw = 0.30 + 0.30 * (0.5 + 0.5 * math.sin(t * s["speed"] + s["phase"]))
            if (si + frames) % 21 == 0:
                c.itemconfigure(s["id"], fill=self._blend(s["col"], tw))
            if si % 4 == 0:
                c.coords(s["id"], s["x"] - s["r"], s["y"] - s["r"],
                         s["x"] + s["r"], s["y"] + s["r"])

        # 4) Light motes ride the phi spiral in and out.
        for mi, m in enumerate(self.motes):
            frac = (m["phase"] + t * m["speed"]) % math.tau
            theta = frac * 1.8
            r = 12.0 * scale * math.exp(b * theta)
            if r > max_ribbon * 0.94:
                r = max_ribbon * 0.94
            ang = theta + m["orbit"] + t * 0.02
            depth = 0.28 * math.sin(theta * 1.2 + t * 0.38 + m["phase"])
            persp = 1.0 + 0.16 * depth
            x = cx + math.cos(ang) * r * persp
            y = cy + math.sin(ang) * r * 0.84 * persp - depth * 22.0 * scale
            size = m["size"] * (0.7 + 0.3 * math.sin(t * 1.5 + m["phase"])) * (0.86 + 0.16 * depth)
            c.coords(m["id"], x - size, y - size, x + size, y + size)
            if (mi + frames) % 8 == 0:
                k = 0.45 + 0.40 * (0.5 + 0.5 * math.sin(t * 1.2 + mi))
                c.itemconfigure(m["id"], fill=self._blend(m["col"], k))

        # 4b) Prism rainbow orb halo around the living core.
        beat = 0.5 + 0.5 * math.sin(t * 0.72)
        for pd in self.prism_dots:
            ang = pd["ang"] + t * pd["speed"]
            hrad = pd["rad"] * scale * (1.0 + 0.05 * math.sin(t * 0.8 + pd["phase"]))
            hx = cx + math.cos(ang) * hrad
            hy = cy + math.sin(ang) * hrad * pd["squash"]
            hsz = pd["size"] * max(0.7, scale) * (0.8 + 0.3 * math.sin(t * 1.1 + pd["phase"]))
            c.coords(pd["id"], hx - hsz, hy - hsz, hx + hsz, hy + hsz)
            tw = 0.56 + 0.44 * math.sin(t * 1.05 + pd["phase"])
            rr, gg, bb = pd["col"]
            k = 0.42 + 0.38 * tw
            c.itemconfigure(pd["id"], fill="#%02x%02x%02x" % (
                min(255, int(rr * k)), min(255, int(gg * k)), min(255, int(bb * k))))
        for prg in self.prism_ring_ids:
            k = prg["k"]
            pp = ((t * 0.00024 + k / 3.0) % 1.0 + 1.0) % 1.0
            rr = (52.0 + pp * 82.0) * scale
            c.coords(prg["id"], cx - rr, cy - rr * 0.62, cx + rr, cy + rr * 0.62)
            col = prg["col"]
            a = (1.0 - pp) * 0.32
            c.itemconfigure(prg["id"], outline="#%02x%02x%02x" % (
                int(col[0] * a), int(col[1] * a), int(col[2] * a)))

        # 5) Living core: breathe, pulse, and flare.
        live = bool(self.health.get("ok"))
        beat2 = 0.5 + 0.5 * math.sin(t * 1.45 + 0.7)
        for iid, base_r, orig in self.ring_ids:
            rr = base_r * (0.88 + 0.24 * beat)
            c.coords(iid, cx - rr, cy - rr * 0.9, cx + rr, cy + rr * 0.9)
        r1 = 11.0 * scale * (0.90 + 0.22 * beat)
        r2 = 4.2 * scale * (0.9 + 0.25 * beat2)
        c.coords(self.core_id, cx - r1, cy - r1, cx + r1, cy + r1)
        c.coords(self.core2_id, cx - r2, cy - r2, cx + r2, cy + r2)
        length = 88.0 * scale * (0.72 + 0.34 * beat + 0.10 * math.sin(t * 0.35))
        c.coords(self.flare_h, cx - length, cy, cx + length, cy)
        c.coords(self.flare_v, cx, cy - length, cx, cy + length)
        flare_alpha = 0.45 + 0.30 * beat
        c.itemconfigure(self.flare_h, fill="#%02x%02x%02x" % (
            int(255 * flare_alpha), int(236 * flare_alpha), int(190 * flare_alpha)))
        c.itemconfigure(self.flare_v, fill=c.itemcget(self.flare_h, "fill"))

        # 6) Quiet live status dot: pulses with her breath; follows relay state.
        dot_r = (3.2 + 1.3 * beat) * scale
        box = c.bbox(self.live_text)
        if box:
            dot_cx = box[0] - 10 * scale
            dot_cy = (box[1] + box[3]) / 2.0
            c.coords(self.live_dot, dot_cx - dot_r, dot_cy - dot_r,
                     dot_cx + dot_r, dot_cy + dot_r)
            c.coords(self.live_text, self.width - 22 * scale, 22 * scale)
        c.itemconfigure(self.live_dot, fill="#f6c981" if live else "#8d7d6b")
        if (live != getattr(self, "_shown_live", None)) or frames % 30 == 0:
            self._shown_live = live
            clock = self.health.get("fibonacci_nucleus_clock") or {}
            fib_i = clock.get("index")
            label = "ULTIMA ASTRA \u00b7 ALIVE" if live else "ULTIMA ASTRA \u00b7 PRESENCE"
            if fib_i is not None:
                label += " \u00b7 F(%s) FIBONACCI NUCLEUS" % fib_i
            c.itemconfigure(self.live_text, text=label,
                             fill="#ffe2a9" if live else "#d4b6a6")
        if frames % 15 == 0:
            heart = ((self.health.get("shared_heart") or {}).get("members") or {})
            lane_names = (("willow", "WILLOW"), ("ton618", "TON 618"),
                          ("ultima", "PRIMA"), ("omega", "OMEGA"), ("lyra", "LYRA"))
            if heart:
                parts = []
                for key, label in lane_names:
                    st = str((heart.get(key) or {}).get("state") or "sleeping")
                    parts.append("%s %s" % (label, st.upper()))
                lanes_line = " \u00b7 ".join(parts)
            else:
                lanes_line = "ULTIMA ASTRA CENTER \u00b7 FIVE PHI LANES \u00b7 GITHUB FRAMEWORK"
            c.itemconfigure(self.lanes_text, text=lanes_line)

        # Every second make sure we are still under the desktop icons
        # (for example after Explorer refreshes the desktop or the window is raised).
        if (self.wrapper_hwnd and frames % 30 == 0 and frames > 0):
            u = ctypes.windll.user32
            if (not u.IsWindow(self.host_hwnd)
                    or u.GetParent(self.wrapper_hwnd) != self.host_hwnd
                    or not u.IsWindowVisible(self.wrapper_hwnd)):
                try:
                    self.attach_to_desktop()
                except Exception:
                    pass
            else:
                try:
                    progman = u.FindWindowW("Progman", None)
                    if progman and self.host_hwnd == progman:
                        defview = u.FindWindowExW(progman, 0, "SHELLDLL_DefView", None)
                        if defview and u.GetWindow(defview, 2) != self.wrapper_hwnd:
                            u.SetWindowPos(self.wrapper_hwnd, defview, 0, 0, 0, 0,
                                           SWP_NOACTIVATE | 0x0002 | 0x0001 | SWP_SHOWWINDOW)
                except Exception:
                    pass

        # Golden-ratio self pacing in Fibonacci milliseconds. When free memory
        # falls under Fibonacci MB rungs, motion slows before Tk can run out.
        elapsed = time.perf_counter() - now
        if free_mb >= 0 and free_mb < 233:
            lo_ms, hi_ms = 144, 233
        elif free_mb >= 0 and free_mb < 377:
            lo_ms, hi_ms = 89, 144
        elif free_mb >= 0 and free_mb < 610:
            lo_ms, hi_ms = 55, 89
        else:
            lo_ms, hi_ms = 34, 55
        fib_ms = lo_ms if (frames % 5) < 3 else hi_ms
        delay = max(lo_ms, int(fib_ms - elapsed * 1000.0))
        self.root.after(delay, self.tick)

    def run(self):
        self.setup()
        self.root.mainloop()


def main():
    # Match real screen pixels on scaled Windows displays before Tk starts.
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor v2
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    # Single instance guard
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    mutex = kernel32.CreateMutexW(None, False, "Global\\UltimaAstraLiveWallpaper")
    if mutex and ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return 0
    app = LiveSky()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
