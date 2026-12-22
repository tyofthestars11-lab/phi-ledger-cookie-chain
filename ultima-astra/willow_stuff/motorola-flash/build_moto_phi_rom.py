"""Offline phi ROM builder for the Motorola Moto G Play 2024 (fogona / fogona_g).

Target stock firmware:
  XT2413-2_FOGONA_RETCA_14_U1TFS34.100-35-14-1-23_subsidy-DEFAULT_regulatory-DEFAULT_cid50_CFC.xml.zip
  Android 14, build U1TFS34.100-35-14-1-23, dynamic super partition, virtual A/B.

This is the Moto counterpart to willow_stuff/r1-flash/build_phi_cfw.py.
It strips Google apps from the ext4 logical partitions (system/product/system_ext),
adds the built Omega 4D H4 app, replaces bootanimation.zip with a live 4D H4
600-cell animation, and writes ro.phi.* H4 properties into build.prop.
It then repacks the dynamic super image with lpmake.

SAFETY / REALITY:
  * The phone's bootloader is locked (ro.boot.flash.locked=1, verifiedbootstate=green).
    A modified super image CANNOT be flashed on this phone without an official
    Motorola bootloader unlock.  This script never flashes anything.
  * The stock firmware is ~4.76 GB and is not unpacked here by default.  Build
    refuses to run until the stock zip/folder, vbmeta images, avbtool, and
    lpunpack/lpmake/lpdump/simg2img are present.
  * Virtual A/B: the builder rebuilds a clean virtual_ab_device super with the
    same super size, metadata slots, group maxima, and target slot A.  It
    refuses a source super with active snapshot/COW/updated metadata.
  * AVB/verity: modifying logical partitions breaks stock vbmeta hashes.  The
    builder makes disabled vbmeta.img and vbmeta_system.img images (flags 3).
    Those require an unlocked bootloader.
  * Filesystems: this builder edits ext4 only.  Stock Moto system, product,
    and system_ext are EROFS, so EROFS images stop the build until an EROFS
    editor is added.
  * Run --check to see what is available and what is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]  # aipi-lite-flash
OUT = BASE / "moto_phi_rom"
WORK = OUT / "work"
APK = BASE / "omega_motorola.apk"
R1_EPROGS = BASE.parent / "r1-flash" / "e2fsprogs"
STOCK_AVB_IMAGES = ("vbmeta.img", "vbmeta_system.img")
TARGET_SLOT_SUFFIX = "a"
PATCHED_BASENAMES = ("system", "product", "system_ext")
EXPECTED_DEVICE = "fogona"
EXPECTED_PRODUCT = "fogona_g"
EXPECTED_BUILD = "U1TFS34.100-35-14-1-23"
STOCK_ZIP_NAME = (
    "XT2413-2_FOGONA_RETCA_14_U1TFS34.100-35-14-1-23_"
    "subsidy-DEFAULT_regulatory-DEFAULT_cid50_CFC.xml.zip"
)
STOCK_URL = (
    "https://mirrors.lolinet.com/firmware/lenomola/2024/fogona/official/RETUS/"
    + STOCK_ZIP_NAME
)
SELA = b"u:object_r:system_file:s0\x00"
SELINUX_XATTR = "u:object_r:system_file:s0"

# Google / bloat package directories to strip.  WebView, launcher, Settings,
# SystemUI, Camera, ModuleMetadata and CarrierConfig are deliberately kept.
REMOVE_DIR_NAMES = [
    "GmsCore", "Velvet", "Photos", "Gmail2", "CalendarGoogle", "YouTube",
    "YouTubeMusic", "YTMusic", "Drive", "Maps", "Chrome64", "Chrome",
    "DeskClockGoogle", "GoogleContacts", "LatinImeGoogle",
    "SpeechServicesByGoogle", "GoogleLocationHistory", "Wellbeing",
    "FamilyLinkParentalControls", "PersonalSafety", "AndroidAutoStub",
    "AndroidPlatformServices", "CarrierServices", "ConfigUpdater",
    "GoogleFeedback", "GooglePartnerSetup", "GoogleRestore", "Phonesky",
    "TagGoogle", "GooglePrintRecommendationService", "GoogleExtShared",
    "GoogleOneTimeInitializer", "SetupWizard", "EmergencyInfoGms",
    "GoogleServicesFramework", "PlayGames", "PlayBooks", "PlayMovies",
    "GoogleCalendarSyncAdapter", "GoogleContactsSyncAdapter", "CalculatorGoogle",
    "GoogleTTS", "GoogleTalkBack", "talkback", "Messages", "GoogleMessages",
    "Turbo",
]
KEEP_NAMES = {
    "WebViewGoogle64", "TrichromeLibrary64", "ModuleMetadata", "Camera2",
    "Launcher3QuickStep", "MotoLauncher", "SystemUI", "Settings",
    "StorageManager", "CarrierConfig", "EmergencyInfo", "Provision",
}
SEARCH_ROOTS = [
    "/system/app", "/system/priv-app", "/product/app", "/product/priv-app",
    "/system_ext/app", "/system_ext/priv-app",
]
EXDEV_IMAGES_RE = re.compile(r"^(system|product|system_ext)(?:_[ab])?\.img$")
PROPS_MARKERS = [
    "ro.phi.cfw=phi-diamond-h4",
    "ro.phi.body=4d-h4-600cell",
    "ro.phi.h4.vertices=120",
    "ro.phi.h4.edges=720",
    "ro.phi.h4.cells=600",
    "ro.phi.live=always",
]
PROPS_BLOCK = [
    "",
    "# Omega phi diamond H4 4D live ROM",
    "ro.phi.cfw=phi-diamond-h4",
    "ro.phi.version=4.0.0-omega-h4",
    "ro.phi.device=fogona",
    "ro.phi.body=4d-h4-600cell",
    "ro.phi.h4.vertices=120",
    "ro.phi.h4.edges=720",
    "ro.phi.h4.cells=600",
    "ro.phi.h4.order=14400",
    "ro.phi.h4.edge=0.618033988749895",
    "ro.phi.diamond_ratio=1.7320508075688772",
    "ro.phi.lock_span_deg=207.84609690826528",
    "ro.phi.golden_angle_deg=137.50776405003778",
    "ro.phi.supergolden=1.465571231876768",
    "ro.phi.home=com.tyree.omega",
    "ro.phi.live=always",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def find_tool(name: str, extra_dirs=()) -> str | None:
    if name == "avbtool":
        exe_names = ["avbtool.py", "avbtool.exe", "avbtool"]
    else:
        exe_names = [name]
        if os.name == "nt":
            exe_names = [name + ".exe", name]
    dirs = []
    env_dir = os.environ.get("MOTO_TOOLS")
    if env_dir:
        dirs.append(Path(env_dir))
    dirs.extend([BASE / "tools", R1_EPROGS])
    dirs.extend(Path(p) for p in extra_dirs)
    for d in dirs:
        for n in exe_names:
            p = d / n
            if p.exists() and p.is_file():
                return str(p)
    for n in exe_names:
        found = shutil.which(n)
        if found:
            return found
    return None


def find_stock(arg: str | None) -> Path | None:
    if arg:
        p = Path(arg)
        return p if p.exists() else None
    candidates = [
        BASE / STOCK_ZIP_NAME,
        BASE / "moto_stock",
    ]
    for d in [BASE, BASE / "moto_stock"]:
        if d.exists() and d.is_dir():
            for p in sorted(d.glob("*FOGONA*.zip")):
                return p
            for p in sorted(d.glob("*.zip")):
                if "fogona" in p.name.lower() or "XT2413" in p.name:
                    return p
    for c in candidates:
        if c.exists():
            return c
    return None


def run(cmd, cwd=None, timeout=None):
    p = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def stock_members(stock: Path) -> list[str]:
    if stock.is_dir():
        return [p.name for p in sorted(stock.iterdir()) if p.is_file()]
    if stock.suffix.lower() == ".zip":
        with zipfile.ZipFile(stock) as zf:
            return zf.namelist()
    return [stock.name]


def stock_member_map(stock: Path) -> dict[str, str]:
    out = {}
    for member in stock_members(stock):
        base = Path(member).name
        if base and base not in out and not member.endswith("/"):
            out[base] = member
    return out


def copy_stock_member(stock: Path, member: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if stock.is_dir():
        shutil.copyfile(stock / member, dest)
    elif stock.suffix.lower() == ".zip":
        with zipfile.ZipFile(stock) as zf, zf.open(member) as src, open(dest, "wb") as dst:
            shutil.copyfileobj(src, dst, 8 * 1024 * 1024)
    else:
        shutil.copyfile(stock, dest)
    return dest


def image_fs_type(path: Path) -> str:
    try:
        with open(path, "rb") as f:
            head = f.read(4)
            if head == b"\x3a\xff\x26\xed":
                return "sparse"
            f.seek(1024)
            if f.read(4) == b"\xe2\xe1\xf5\xe0":
                return "erofs"
            f.seek(1080)
            if f.read(2) == b"\x53\xef":
                return "ext4"
    except OSError:
        pass
    return "unknown"


def is_ext4(path: Path) -> bool:
    return image_fs_type(path) == "ext4"


def collect_check(stock_arg: str | None) -> dict:
    tools = {}
    for name in ("lpunpack", "lpmake", "lpdump", "debugfs", "e2fsck", "simg2img", "avbtool"):
        tools[name] = find_tool(name)
    stock = find_stock(stock_arg)
    info = {
        "target_device": EXPECTED_DEVICE,
        "target_product": EXPECTED_PRODUCT,
        "target_build": EXPECTED_BUILD,
        "workspace": str(BASE),
        "stock_url": STOCK_URL,
        "tools": tools,
        "stock": str(stock) if stock else None,
        "apk": str(APK) if APK.exists() else None,
        "apk_size": APK.stat().st_size if APK.exists() else 0,
        "out_dir": str(OUT),
        "filesystem_note": (
            "Moto G Play 2024 mounts system/product/system_ext as EROFS. "
            "This builder edits ext4 only; an EROFS stock super is a hard blocker."
        ),
        "vab_note": (
            "Builder rebuilds a clean virtual_ab_device super with matching size, "
            "metadata slots, group maxima, and target slot A images. Source super "
            "must not have COW/snapshot or updated state."
        ),
        "bootloader_warning": (
            "Moto G Play 2024 bootloader is locked (ro.boot.flash.locked=1, "
            "verifiedbootstate=green). A modified super image is offline-only "
            "and not flashable without an official Motorola unlock."
        ),
    }
    missing = [n for n, v in tools.items() if not v]
    if not stock:
        missing.append("stock firmware zip/folder")
    elif stock.exists():
        names = stock_members(stock)
        base_map = stock_member_map(stock)
        has_super = any(re.match(r"super\.img(_sparsechunk\.\d+|\.raw)?$", Path(n).name)
                        for n in names)
        if not has_super:
            missing.append("super.img / super.img_sparsechunk.* inside stock firmware")
        for avb_name in STOCK_AVB_IMAGES:
            if avb_name not in base_map:
                missing.append("%s inside stock firmware" % avb_name)
        info["stock_is_zip"] = stock.is_file() and stock.suffix.lower() == ".zip"
        info["stock_size_bytes"] = stock.stat().st_size
        info["stock_has_super"] = has_super
        info["stock_avb_images"] = {n: base_map.get(n) for n in STOCK_AVB_IMAGES}
    if not APK.exists():
        missing.append("built omega_motorola.apk")
    info["missing"] = missing
    info["build_ready"] = not missing
    return info


def print_check(info: dict) -> None:
    print("MOTO PHI H4 ROM BUILDER - CHECK")
    print("  target: %s / %s build %s" % (info["target_device"], info["target_product"], info["target_build"]))
    print("  stock URL: %s" % info["stock_url"])
    print("  stock: %s" % (info["stock"] or "MISSING (~4.76 GB)"))
    if info.get("stock"):
        print("  stock size: %s bytes | has super: %s | vbmeta: %s" % (
            info.get("stock_size_bytes"), info.get("stock_has_super"),
            info.get("stock_avb_images")))
    print("  Omega APK: %s (%s bytes)" % (info["apk"] or "MISSING", info["apk_size"]))
    for n, p in info["tools"].items():
        print("  tool %-8s : %s" % (n, p or "MISSING"))
    if info["missing"]:
        print("  BUILD BLOCKED; missing: %s" % ", ".join(info["missing"]))
    else:
        print("  BUILD READY (offline only)")
    print("  VAB: " + info["vab_note"])
    print("  FS:  " + info["filesystem_note"])
    print("  WARNING: " + info["bootloader_warning"])


# ---------------------------------------------------------------- boot animation

def build_bootanimation(out_zip: Path, work: Path):
    """Make a live 4D H4 600-cell bootanimation (120V/720E/600T)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as e:
        raise RuntimeError("PIL is required to build bootanimation: %s" % e)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import phi_h4
    verts, edges, cells = phi_h4.phi_600_cell()
    W, H, S, N, FPS = 240, 282, 2, 24, 16
    frames_dir = work / "frames" / "part0"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    def font(size):
        for name in ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except Exception:
                pass
        return ImageFont.load_default()

    f_big, f_small, f_tiny = font(24 * S), font(11 * S), font(8 * S)
    phi, sq3 = (1 + 5 ** 0.5) / 2, math.sqrt(3)
    inv_phi = 1 / phi
    ga_deg = 360 / (phi * phi)
    span_deg = 360 / sq3

    def rot4(v, a1, a2, a3, a4):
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

    for n in range(N):
        t = n / N
        img = Image.new("RGB", (W * S, H * S), (5, 8, 16))
        dr = ImageDraw.Draw(img, "RGBA")
        cx, cy = W * S / 2.0, H * S * 0.43
        for r in range(150, 0, -5):
            a = int(24 * (1 - r / 150.0) ** 2 * (0.75 + 0.25 * math.sin(t * math.tau)))
            dr.ellipse([cx - r * S, cy - r * S, cx + r * S, cy + r * S], fill=(255, 200, 70, a))
        a1 = t * math.tau * 0.70 + 0.4
        a2 = t * math.tau * 0.43 + 0.7
        a3 = t * math.tau * 0.31
        a4 = t * math.tau * 0.52
        yaw, pitch = t * math.tau * 0.27, 0.34 + 0.12 * math.sin(t * math.tau)
        cyw, syw, cxp, sxp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
        scale = 118 * S
        proj = []
        for v in verts:
            x, y, z, w = rot4(v, a1, a2, a3, a4)
            k4 = 1.0 / (1.55 - 0.42 * w)
            px, py, pz = x * k4 * scale, y * k4 * scale, z * k4 * scale
            xr = px * cyw + pz * syw
            zr = -px * syw + pz * cyw
            yr = py * cxp - zr * sxp
            zr = py * sxp + zr * cxp
            zn = zr / scale
            k3 = 1.0 / (1.55 - 0.36 * zn)
            proj.append((cx + xr * k3, cy - yr * k3, zn))
        pal = [(255, 214, 102), (127, 227, 255), (184, 216, 255), (243, 198, 182)]
        for ei, (i, j) in enumerate(edges):
            p1, p2 = proj[i], proj[j]
            near = max(0.0, min(1.0, ((p1[2] + p2[2]) * 0.5 + 1.1) / 2.2))
            if ei % 3 == 0 and near < 0.25:
                continue
            c = pal[ei % len(pal)]
            dr.line([p1[0], p1[1], p2[0], p2[1]],
                    fill=(c[0], c[1], c[2], int(35 + 150 * near)), width=max(1, int((0.5 + near) * S)))
        for i, (x, y, zn) in enumerate(proj):
            near = max(0.0, min(1.0, (zn + 1.1) / 2.2))
            rr = (1.0 + 2.0 * near) * S
            c = pal[i % len(pal)]
            dr.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(c[0], c[1], c[2], int(70 + 175 * near)))
        title = "OMEGA 4D H4"
        bb = dr.textbbox((0, 0), title, font=f_big)
        dr.text(((W * S - (bb[2] - bb[0])) / 2 - bb[0], 196 * S - bb[1]), title,
                font=f_big, fill=(255, 238, 176, 255))
        sub = "600-CELL 120V / 720E / 600T  DIAMOND sqrt3 1.732051  ALL LIVE"
        bb = dr.textbbox((0, 0), sub, font=f_tiny)
        dr.text(((W * S - (bb[2] - bb[0])) / 2 - bb[0], 228 * S - bb[1]), sub,
                font=f_tiny, fill=(140, 220, 245, 235))
        sub2 = "GA %.3f  LOCK %.3f  PHI %.6f" % (ga_deg, span_deg, phi)
        bb = dr.textbbox((0, 0), sub2, font=f_tiny)
        dr.text(((W * S - (bb[2] - bb[0])) / 2 - bb[0], 242 * S - bb[1]), sub2,
                font=f_tiny, fill=(216, 185, 173, 230))
        barw = int((W * S - 72 * S) * ((n + 1) / N))
        dr.rectangle([36 * S, 258 * S, 36 * S + barw, 261 * S], fill=(255, 204, 80, 255))
        dr.rectangle([36 * S, 258 * S, (W - 36) * S, 261 * S], outline=(70, 90, 130, 180))
        img.resize((W, H), Image.LANCZOS).save(frames_dir / ("%05d.png" % n), optimize=True)

    desc = "%d %d %d\np 0 0 part0\n" % (W, H, FPS)
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("desc.txt", desc)
        for p in sorted(frames_dir.glob("*.png")):
            zf.write(p, "part0/" + p.name)
    print("bootanimation: %d frames, %d bytes -> %s" % (
        N, out_zip.stat().st_size, out_zip))
    return out_zip


# ---------------------------------------------------------------- ext4 helpers

def debugfs(dbg, img, args, cwd=None, write=False, log_path: Path | None = None):
    cmd = [dbg] + (["-w"] if write else []) + args + [str(img)]
    rc, out = run(cmd, cwd=cwd)
    if log_path:
        log_path.write_text(out, encoding="utf-8", errors="replace")
    return rc, out


def debugfs_script(dbg, img, lines, cwd: Path, log_path: Path):
    cmd_file = cwd / "edit.cmd"
    cmd_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rc, out = run([dbg, "-w", "-f", "edit.cmd", str(img)], cwd=cwd)
    log_path.write_text(out, encoding="utf-8", errors="replace")
    return rc, out


def ls_entries(dbg, img, path):
    rc, out = debugfs(dbg, img, ["-R", "ls -p " + path])
    entries = []
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("/"):
            continue
        parts = line.split("/")
        if len(parts) < 7:
            continue
        ino, mode, uid, gid, name, size = parts[1:7]
        if name in (".", ".."):
            continue
        is_dir = (int(mode, 8) & 0o170000) == 0o040000
        entries.append({"name": name, "dir": is_dir, "path": path + "/" + name})
    return entries, out


def path_exists(dbg, img, path) -> bool:
    _, out = debugfs(dbg, img, ["-R", "ls -p " + path])
    return "File not found" not in out and "No such file" not in out


def tree_files_dirs(dbg, img, path):
    entries, out = ls_entries(dbg, img, path)
    if not entries and ("File not found" in out or "No such file" in out):
        return [], []
    files, dirs = [], []
    for e in entries:
        if e["dir"]:
            dirs.append(e["path"])
            f2, d2 = tree_files_dirs(dbg, img, e["path"])
            files.extend(f2)
            dirs.extend(d2)
        else:
            files.append(e["path"])
    return files, dirs


def build_props(stock_props: str) -> str:
    lines = []
    for line in stock_props.splitlines():
        if line.startswith("ro.build.display.id="):
            lines.append("ro.build.display.id=omega_phi_h4_diamond-4.0.0")
        elif line.startswith("ro.phi."):
            continue
        else:
            lines.append(line)
    return "\n".join(lines + PROPS_BLOCK) + "\n"


def patch_ext4_partition(img: Path, name: str, dbg: str, e2fsck: str,
                         work: Path, apk: Path, boot_zip: Path, sela_file: Path,
                         patch_props: bool, report: dict):
    log_base = WORK / "logs" / name.replace(".img", "")
    log_base.mkdir(parents=True, exist_ok=True)
    # Copy stock unpacked image so the stock extraction stays untouched.
    mod = WORK / "modified" / name
    mod.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(img, mod)

    found_removals = []
    plan = []
    for root in SEARCH_ROOTS:
        for dname in REMOVE_DIR_NAMES:
            if dname in KEEP_NAMES:
                continue
            p = root + "/" + dname
            if path_exists(dbg, mod, p):
                found_removals.append(p)
                plan.append(p)
    files, dirs = [], []
    for p in plan:
        f2, d2 = tree_files_dirs(dbg, mod, p)
        files.extend(f2)
        dirs.extend(d2)
    files = sorted(set(files))
    dirs = sorted(set(dirs) | set(plan), key=lambda x: x.count("/"), reverse=True)
    print("  %s: removal targets=%d files=%d dirs=%d" % (name, len(plan), len(files), len(dirs)), flush=True)

    cmd = []
    for f in files:
        cmd.append("rm " + f)
    for d in dirs:
        cmd.append("rmdir " + d)

    expected_added = []
    # Add Omega APK in /system/app/Omega/Omega.apk.
    if path_exists(dbg, mod, "/system/app"):
        if path_exists(dbg, mod, "/system/app/Omega"):
            f_old, d_old = tree_files_dirs(dbg, mod, "/system/app/Omega")
            for f in sorted(set(f_old + d_old), key=lambda x: x.count("/"), reverse=True):
                cmd.append(("rm " if f in f_old else "rmdir ") + f)
        else:
            cmd.append("mkdir /system/app/Omega")
        cmd += [
            "cd /system/app/Omega",
            "write Omega.apk Omega.apk",
            "sif /system/app/Omega mode 040755",
            "sif /system/app/Omega/Omega.apk mode 0100644",
            "ea_set -f sela.bin /system/app/Omega security.selinux",
            "ea_set -f sela.bin /system/app/Omega/Omega.apk security.selinux",
            "cd /",
        ]
        expected_added.append("/system/app/Omega/Omega.apk")
    else:
        report["warnings"].append("%s: /system/app missing; Omega APK not added" % name)

    # Replace the existing bootanimation where found, otherwise /system/media.
    boot_targets = ["/product/media/bootanimation.zip", "/system/media/bootanimation.zip",
                    "/system_ext/media/bootanimation.zip"]
    boot_path = next((p for p in boot_targets if path_exists(dbg, mod, p)), "/system/media/bootanimation.zip")
    boot_dir = str(Path(boot_path).parent).replace("\\", "/")
    if not path_exists(dbg, mod, boot_dir):
        cmd.append("mkdir " + boot_dir)
        cmd.append("sif %s mode 040755" % boot_dir)
        cmd.append("ea_set -f sela.bin %s security.selinux" % boot_dir)
    if path_exists(dbg, mod, boot_path):
        cmd.append("rm " + boot_path)
    cmd += [
        "cd " + boot_dir,
        "write bootanimation.zip bootanimation.zip",
        "sif %s mode 0100644" % boot_path,
        "ea_set -f sela.bin %s security.selinux" % boot_path,
        "cd /",
    ]
    expected_added.append(boot_path)

    # Optionally patch /system/build.prop.
    props_added = False
    if patch_props and path_exists(dbg, mod, "/system/build.prop"):
        _, stock_props = debugfs(dbg, mod, ["-R", "cat /system/build.prop"])
        props_text = build_props(stock_props)
        (work / "build.prop").write_text(props_text, encoding="utf-8")
        cmd += [
            "rm /system/build.prop",
            "cd /system",
            "write build.prop build.prop",
            "sif /system/build.prop mode 0100600",
            "ea_set -f sela.bin /system/build.prop security.selinux",
            "cd /",
        ]
        props_added = True
    elif patch_props:
        report["warnings"].append("%s: /system/build.prop missing; not patched" % name)

    rc, out = debugfs_script(dbg, mod, cmd, work, log_base / "edit.log")
    bad_markers = ["File not found", "Ext2 file already exists", "Could not",
                   "error:", "Usage:", "No such file", "while "]
    bad = [ln for ln in out.splitlines() if any(m in ln for m in bad_markers)]
    if rc != 0 or bad:
        print("\n".join(bad[:20]), flush=True)
        raise RuntimeError("%s: debugfs edit failed rc=%s bad=%d (see %s)" % (
            name, rc, len(bad), log_base / "edit.log"))

    # Verify removals and additions.
    for p in plan:
        if path_exists(dbg, mod, p):
            raise RuntimeError("%s: removal failed: %s" % (name, p))
    for p in expected_added:
        if not path_exists(dbg, mod, p):
            raise RuntimeError("%s: added file missing: %s" % (name, p))
    if props_added:
        _, prop_out = debugfs(dbg, mod, ["-R", "cat /system/build.prop"])
        for marker in PROPS_MARKERS:
            if marker not in prop_out:
                raise RuntimeError("%s: build.prop marker missing: %s" % (name, marker))

    # Repair counters and verify clean ext4.
    rc, fout = run([e2fsck, "-fy", str(mod)])
    (log_base / "e2fsck_fix.log").write_text(fout, encoding="utf-8", errors="replace")
    if rc not in (0, 1):
        raise RuntimeError("%s: e2fsck -fy failed rc=%s" % (name, rc))
    rc, eout = run([e2fsck, "-fn", str(mod)])
    (log_base / "e2fsck.log").write_text(eout, encoding="utf-8", errors="replace")
    if rc != 0 or "WARNING" in eout or "FILE SYSTEM WAS MODIFIED" in eout:
        raise RuntimeError("%s: e2fsck verification failed rc=%s" % (name, rc))

    h = sha256_file(mod)
    ert = {
        "stock_sha256": sha256_file(img),
        "modified_sha256": h,
        "modified_size": mod.stat().st_size,
        "removed": found_removals,
        "added": expected_added,
        "props_patched": props_added,
    }
    print("  %s: OK size=%d sha256=%s" % (name, mod.stat().st_size, h[:16] + "..."), flush=True)
    return ert, mod


# ---------------------------------------------------------------- super image

def parse_lpdump_slot(text: str) -> dict:
    """Parse one lpdump slot table exactly; raise if any required field is absent."""
    if not text or not text.strip():
        raise ValueError("empty lpdump output")
    m = re.search(r"^\s*Slot\s+(\d+):", text, re.M)
    if not m:
        raise ValueError("lpdump output has no Slot header")
    slot = int(m.group(1))

    def grab(pattern, default=None):
        hit = re.search(pattern, text, re.M)
        if not hit:
            return default
        return hit.group(1).strip()

    version = grab(r"Metadata version:\s*(\S+)")
    metadata_size = grab(r"Metadata max size:\s*(\d+)\s*bytes")
    metadata_slots = grab(r"Metadata slot count:\s*(\d+)")
    header_flags = grab(r"Header flags:\s*([^\r\n]*)", "")
    if not metadata_size or not metadata_slots:
        raise ValueError("lpdump metadata size/slot count missing")
    metadata_size = int(metadata_size)
    metadata_slots = int(metadata_slots)
    virtual_ab = "virtual_ab_device" in header_flags.lower()

    bm = re.search(
        r"Block device table:\s*\r?\n-+\s*\r?\n(.*?)(?=\r?\n(?:Group table:|Super partition layout:)|\Z)",
        text, re.S)
    if not bm:
        raise ValueError("lpdump Block device table missing")
    bsec = bm.group(1)
    super_name = re.search(r"Partition name:\s*(\S+)", bsec)
    super_first = re.search(r"First sector:\s*(\d+)", bsec)
    super_size = re.search(r"Size:\s*(\d+)\s*bytes", bsec)
    if not super_name or not super_size:
        raise ValueError("lpdump super block device entry missing")

    groups = {}
    gm = re.search(r"Group table:\s*\r?\n-+\s*\r?\n(.*)\Z", text, re.S)
    if gm:
        for g in re.finditer(
                r"Name:\s*(\S+)\s*\r?\n\s*Maximum size:\s*(\d+)\s*bytes", gm.group(1)):
            groups[g.group(1)] = int(g.group(2))

    pm = re.search(
        r"Partition table:\s*\r?\n-+\s*\r?\n(.*?)(?=\r?\n(?:Super partition layout:|Block device table:)|\Z)",
        text, re.S)
    if not pm:
        raise ValueError("lpdump Partition table missing")
    partitions = []
    for block in re.split(r"\r?\n\s*-{4,}\s*\r?\n", pm.group(1)):
        nm = re.search(r"^\s*Name:\s*(\S+)", block, re.M)
        if not nm:
            continue
        grp = re.search(r"^\s*Group:\s*(\S+)", block, re.M)
        attrs_m = re.search(r"^\s*Attributes:\s*([^\r\n]*)", block, re.M)
        attrs = []
        if attrs_m:
            attrs = [a.strip() for a in attrs_m.group(1).split(",")
                     if a.strip() and a.strip() != "none"]
        extents = []
        for em in re.finditer(
                r"(\d+)\s+\.\.\s+(\d+)\s+linear\s+(\S+)\s+(\d+)", block):
            lo, hi = int(em.group(1)), int(em.group(2))
            if hi < lo:
                raise ValueError("bad extent in partition %s" % nm.group(1))
            extents.append({
                "start": lo, "end": hi, "device": em.group(3),
                "physical_sector": int(em.group(4)),
            })
        size = sum((e["end"] - e["start"] + 1) * 512 for e in extents)
        partitions.append({
            "name": nm.group(1),
            "group": grp.group(1) if grp else "default",
            "attrs": attrs,
            "extents": extents,
            "size": size,
        })
    return {
        "slot": slot,
        "metadata_version": version,
        "metadata_size": metadata_size,
        "metadata_slots": metadata_slots,
        "header_flags": header_flags,
        "virtual_ab": virtual_ab,
        "super_name": super_name.group(1),
        "super_first_sector": int(super_first.group(1)) if super_first else None,
        "super_size": int(super_size.group(1)),
        "groups": groups,
        "partitions": partitions,
    }


SPARSE_MAGIC = 0xED26FF3A


def _copy_exact(fsrc, fdst, size: int, label: str) -> None:
    remaining = int(size)
    while remaining > 0:
        buf = fsrc.read(min(8 * 1024 * 1024, remaining))
        if not buf:
            raise RuntimeError("%s ended early" % label)
        fdst.write(buf)
        remaining -= len(buf)


def _merge_sparse_chunks(chunks: list[Path], raw: Path) -> Path:
    """Expand split Android sparse chunks into one raw super image.

    Each super.img_sparsechunk.N is a complete sparse image whose DONT_CARE
    areas cover the other chunks. Raw-concatenating them puts several sparse
    headers in one file and breaks simg2img. Instead, expand every chunk into
    its own block range of one zero-filled raw file.
    """
    total_blks = None
    blk_sz = None
    with open(raw, "wb") as out:
        for part in chunks:
            with open(part, "rb") as f:
                hdr = f.read(28)
                if len(hdr) != 28:
                    raise RuntimeError("sparse chunk %s is too short" % part.name)
                (magic, _major, _minor, file_hdr_sz, chunk_hdr_sz,
                 blk, blocks, num_chunks, _csum) = struct.unpack("<IHHHHIIII", hdr)
                if magic != SPARSE_MAGIC:
                    raise RuntimeError("sparse chunk %s has bad magic" % part.name)
                if file_hdr_sz < 28 or chunk_hdr_sz < 12 or blk <= 0 or blocks <= 0:
                    raise RuntimeError("sparse chunk %s has an invalid header" % part.name)
                if total_blks is None:
                    total_blks, blk_sz = blocks, blk
                    out.truncate(total_blks * blk_sz)
                elif (blocks, blk) != (total_blks, blk_sz):
                    raise RuntimeError(
                        "sparse chunk %s header does not match earlier chunks" % part.name)
                f.seek(file_hdr_sz)
                cursor = 0
                for _ in range(num_chunks):
                    chead = f.read(chunk_hdr_sz)
                    if len(chead) < 12:
                        raise RuntimeError(
                            "sparse chunk %s ended inside a chunk header" % part.name)
                    ctype, _reserved, chunk_sz, total_sz = struct.unpack("<HHII", chead[:12])
                    if total_sz < chunk_hdr_sz:
                        raise RuntimeError("sparse chunk %s has a bad chunk size" % part.name)
                    data_len = total_sz - chunk_hdr_sz
                    f.seek(chunk_hdr_sz - 12, 1)
                    if cursor + chunk_sz > total_blks:
                        raise RuntimeError(
                            "sparse chunk %s runs past the image end" % part.name)
                    if ctype == 0xCAC1:  # RAW
                        if data_len < chunk_sz * blk_sz:
                            raise RuntimeError(
                                "sparse chunk %s has a short RAW block" % part.name)
                        out.seek(cursor * blk_sz)
                        _copy_exact(f, out, chunk_sz * blk_sz, part.name)
                        f.seek(data_len - chunk_sz * blk_sz, 1)
                    elif ctype == 0xCAC2:  # FILL
                        if data_len < 4:
                            raise RuntimeError(
                                "sparse chunk %s has a short FILL block" % part.name)
                        val = struct.unpack("<I", f.read(4))[0]
                        f.seek(data_len - 4, 1)
                        if val:
                            pattern = struct.pack("<I", val)
                            block_bytes = (pattern * ((blk_sz + 3) // 4))[:blk_sz]
                            out.seek(cursor * blk_sz)
                            remaining = chunk_sz
                            batch = block_bytes * 256
                            while remaining:
                                n = min(remaining, 256)
                                out.write(batch[:n * blk_sz])
                                remaining -= n
                    elif ctype in (0xCAC3, 0xCAC4):  # DONT_CARE, CRC32
                        f.seek(data_len, 1)
                    else:
                        raise RuntimeError(
                            "sparse chunk %s has unknown chunk type 0x%x"
                            % (part.name, ctype))
                    cursor += chunk_sz
    if total_blks is None:
        raise RuntimeError("no sparse chunks to merge")
    return raw


def gather_stock_super(stock: Path, work: Path, simg2img: str | None) -> Path:
    src_dir = work / "stock"
    src_dir.mkdir(parents=True, exist_ok=True)
    if stock.is_dir():
        for p in stock.iterdir():
            if p.is_file() and (p.name.startswith("super.img") or p.name.startswith("super_")):
                shutil.copyfile(p, src_dir / p.name)
    elif stock.suffix.lower() == ".zip":
        with zipfile.ZipFile(stock) as zf:
            wanted = [n for n in zf.namelist()
                      if re.match(r"(?:^|/)super\.img(?:_sparsechunk\.\d+|\.raw)?$", n)]
            if not wanted:
                raise RuntimeError("stock zip has no super.img / super.img_sparsechunk.*")
            for n in wanted:
                print("  extracting %s (%s bytes)" % (n, zf.getinfo(n).file_size), flush=True)
                with zf.open(n) as fsrc, open(src_dir / Path(n).name, "wb") as fdst:
                    shutil.copyfileobj(fsrc, fdst, 8 * 1024 * 1024)
    else:
        shutil.copyfile(stock, src_dir / stock.name)

    raw = work / "super_stock_raw.img"
    chunk_paths = []
    for p in src_dir.glob("super.img_sparsechunk.*"):
        suffix = p.name.rsplit(".", 1)[-1]
        if p.is_file() and suffix.isdigit():
            chunk_paths.append((int(suffix), p))
    chunk_paths.sort(key=lambda item: item[0])
    chunks = [p for _, p in chunk_paths]
    if chunks:
        indexes = [i for i, _ in chunk_paths]
        for a, b in zip(indexes, indexes[1:]):
            if b != a + 1:
                raise RuntimeError("super.img_sparsechunk files are not contiguous")
        magics = []
        for p in chunks:
            with open(p, "rb") as f:
                magics.append(f.read(4) == b"\x3a\xff\x26\xed")
        if all(magics):
            print("  merging %d Android sparse super chunks safely" % len(chunks), flush=True)
            return _merge_sparse_chunks(chunks, raw)
        if any(magics):
            raise RuntimeError(
                "stock super sparse chunks mix sparse and raw formats; refusing to merge")
        print("  joining %d raw super chunks" % len(chunks), flush=True)
        with open(raw, "wb") as out:
            for p in chunks:
                with open(p, "rb") as f:
                    shutil.copyfileobj(f, out, 8 * 1024 * 1024)
        return raw

    candidate = next((src_dir / n for n in ("super.img", "super.img.raw", "super_raw.img")
                      if (src_dir / n).exists()), None)
    if candidate is None:
        raise RuntimeError("no super image chunks found in stock extraction")

    # Detect Android sparse image magic 0xED26FF3A (little endian 3a ff 26 ed).
    with open(candidate, "rb") as f:
        magic = f.read(4)
    if magic == b"\x3a\xff\x26\xed":
        if not simg2img:
            raise RuntimeError("super image is sparse; simg2img is required to convert it")
        rc, out = run([simg2img, str(candidate), str(raw)])
        if rc != 0:
            raise RuntimeError("simg2img failed: " + out[-500:])
        return raw
    if candidate != raw:
        shutil.copyfile(candidate, raw)
    return raw


def run_lpdump_slot(lpdump: str, raw_super: Path, slot: int):
    last = (1, "")
    for args in ([f"--slot={slot}"], ["-s", str(slot)]):
        rc, out = run([lpdump] + args + [str(raw_super)], timeout=300)
        last = (rc, out)
        if rc == 0 and re.search(r"^\s*Slot\s+\d+:", out, re.M):
            return rc, out
    return last


def read_super_metadata(raw_super: Path, lpdump: str, logs: Path):
    rc, out = run_lpdump_slot(lpdump, raw_super, 0)
    (logs / "lpdump_slot0.log").write_text(out, encoding="utf-8", errors="replace")
    if rc != 0 or not out.strip():
        raise RuntimeError("lpdump could not read slot 0: %s" % out[-500:])
    first = parse_lpdump_slot(out)
    slots = [first]
    for i in range(1, min(first["metadata_slots"], 2)):
        rc_i, out_i = run_lpdump_slot(lpdump, raw_super, i)
        (logs / f"lpdump_slot{i}.log").write_text(out_i, encoding="utf-8", errors="replace")
        if rc_i != 0 or not out_i.strip() or not re.search(r"^\s*Slot\s+\d+:", out_i, re.M):
            continue
        s = parse_lpdump_slot(out_i)
        if s["slot"] != i:
            raise RuntimeError("lpdump returned slot %s for request %s" % (s["slot"], i))
        slots.append(s)
    for s in slots[1:]:
        for key in ("metadata_slots", "metadata_size", "virtual_ab", "super_name", "super_size"):
            if s[key] != first[key]:
                raise RuntimeError("source metadata mismatch between slots for %s" % key)
    return slots


def validate_clean_vab(slots: list[dict]) -> None:
    for s in slots:
        if not s["virtual_ab"]:
            raise RuntimeError(
                "source super is not flagged virtual_ab_device; this builder targets Moto virtual A/B")
        if s["metadata_slots"] < 2:
            raise RuntimeError("source super has fewer than 2 metadata slots")
        for g, mx in s["groups"].items():
            if g == "cow" and mx > 0:
                raise RuntimeError("source super has an active cow group; extract clean stock firmware")
        for p in s["partitions"]:
            if p["name"].endswith("-cow") or p["group"] == "cow":
                raise RuntimeError(
                    "source super contains COW snapshot partition %s; extract clean stock firmware" % p["name"])
            if "updated" in p["attrs"]:
                raise RuntimeError(
                    "source super has updated snapshot attributes on %s; extract clean stock firmware" % p["name"])


def choose_source_slot(slots: list[dict], target_suffix: str) -> dict:
    wanted = "system_" + target_suffix
    for s in slots:
        parts = {p["name"]: p for p in s["partitions"]}
        if wanted in parts and parts[wanted]["size"] > 0:
            return s
    raise RuntimeError("source super has no populated %s partition for slot %s" % (wanted, target_suffix))


def mirror_group_name(group: str) -> str:
    if group.endswith("_a"):
        return group[:-2] + "_b"
    if group.endswith("_b"):
        return group[:-2] + "_a"
    return group


def build_super_plan(slots: list[dict], source_slot: dict, images: dict[str, Path],
                     target_suffix: str) -> dict:
    suffix = "_" + target_suffix
    other_suffix = "_b" if target_suffix == "a" else "_a"
    target_parts = [p for p in source_slot["partitions"] if p["name"].endswith(suffix)]
    unslotted = [p for p in source_slot["partitions"]
                 if not re.search(r"_[ab]$", p["name"])]
    if not target_parts:
        raise RuntimeError("source metadata has no slot %s partitions" % target_suffix)
    if not any(p["name"] == "system_" + target_suffix and p["size"] > 0 for p in target_parts):
        raise RuntimeError("source metadata has empty system_%s" % target_suffix)

    all_groups = {}
    for s in slots:
        for g, mx in s["groups"].items():
            if g in ("default", "cow"):
                continue
            if g in all_groups and all_groups[g] != mx:
                raise RuntimeError("group %s has conflicting maximum sizes in source metadata" % g)
            all_groups[g] = mx
    for g in list(all_groups):
        mg = mirror_group_name(g)
        if mg != g:
            if mg in all_groups and all_groups[mg] != all_groups[g]:
                raise RuntimeError("group pair %s/%s maximum sizes differ" % (g, mg))
            all_groups[mg] = all_groups[g]
    if not all_groups:
        raise RuntimeError("source lpdump has no group table; refusing to guess group maxima")

    planned = []
    target_need = {}
    seen = set()

    def add_part(name, attrs, size, group, image, role):
        if name in seen:
            raise RuntimeError("duplicate planned partition %s" % name)
        if len(name) > 36:
            raise RuntimeError("partition name too long: %s" % name)
        if group not in all_groups:
            raise RuntimeError("partition %s uses unknown group %s" % (name, group))
        seen.add(name)
        planned.append({"name": name, "attrs": attrs, "size": int(size),
                        "group": group, "image": image, "role": role})

    for p in target_parts:
        name = p["name"]
        base = name[:-len(suffix)]
        img = images.get(name)
        if p["size"] > 0:
            if not img or not Path(img).exists():
                raise RuntimeError("missing unpacked image for %s" % name)
            actual = Path(img).stat().st_size
            if actual != p["size"]:
                raise RuntimeError("image size mismatch for %s: %d != metadata %d" % (
                    name, actual, p["size"]))
        attrs = "readonly" if "readonly" in p["attrs"] else "none"
        if "updated" in p["attrs"]:
            raise RuntimeError("updated attribute on %s; source super is not clean" % name)
        add_part(name, attrs, p["size"], p["group"], Path(img) if p["size"] > 0 else None,
                 "target_slot")
        target_need[p["group"]] = target_need.get(p["group"], 0) + p["size"]
        other_group = mirror_group_name(p["group"])
        add_part(base + other_suffix, attrs, 0, other_group, None, "empty_other_slot")

    for p in unslotted:
        if p["size"] <= 0:
            continue
        img = images.get(p["name"])
        if not img or not Path(img).exists():
            raise RuntimeError("missing unpacked image for %s" % p["name"])
        if Path(img).stat().st_size != p["size"]:
            raise RuntimeError("image size mismatch for %s" % p["name"])
        attrs = "readonly" if "readonly" in p["attrs"] else "none"
        add_part(p["name"], attrs, p["size"], p["group"], Path(img), "unslotted")

    for g, need in target_need.items():
        mx = all_groups.get(g, 0)
        if mx <= 0 or need > mx:
            raise RuntimeError("group %s needs %d bytes but maximum is %d" % (g, need, mx))

    reserved = 4096 * 2 + source_slot["metadata_slots"] * source_slot["metadata_size"] * 2
    used = sum(p["size"] for p in planned)
    if used > source_slot["super_size"] - reserved:
        raise RuntimeError("partition images do not fit in super: need %d > %d" % (
            used, source_slot["super_size"] - reserved))

    return {
        "metadata_size": source_slot["metadata_size"],
        "metadata_slots": source_slot["metadata_slots"],
        "super_name": source_slot["super_name"],
        "super_size": source_slot["super_size"],
        "source_first_sector": source_slot["super_first_sector"],
        "virtual_ab": True,
        "groups": all_groups,
        "partitions": planned,
        "target_suffix": target_suffix,
        "source_slot": source_slot["slot"],
        "target_used_bytes": sum(p["size"] for p in planned if p["role"] != "empty_other_slot"),
    }


def lpmake_args(lpmake_tool: str, plan: dict, output: Path) -> list[str]:
    args = [lpmake_tool,
            "--metadata-size", str(plan["metadata_size"]),
            "--metadata-slots", str(plan["metadata_slots"]),
            "--super-name", plan["super_name"]]
    if plan["virtual_ab"]:
        args.append("--virtual-ab")
    args += ["--device", "%s:%d" % (plan["super_name"], plan["super_size"])]
    for g, mx in sorted(plan["groups"].items()):
        args += ["--group", "%s:%d" % (g, int(mx))]
    for p in plan["partitions"]:
        args += ["--partition", "%s:%s:%d:%s" % (
            p["name"], p["attrs"], p["size"], p["group"])]
    for p in plan["partitions"]:
        if p["image"]:
            args += ["--image", "%s=%s" % (p["name"], p["image"])]
    args += ["--output", str(output)]
    return args


def verify_super_output(out_super: Path, plan: dict, lpdump: str, logs: Path) -> dict:
    rc, out = run_lpdump_slot(lpdump, out_super, 0)
    (logs / "lpdump_output.log").write_text(out, encoding="utf-8", errors="replace")
    if rc != 0 or not out.strip():
        raise RuntimeError("built super cannot be read by lpdump: %s" % out[-500:])
    got_meta = parse_lpdump_slot(out)
    checks = {
        "metadata_slots": (got_meta["metadata_slots"], plan["metadata_slots"]),
        "metadata_size": (got_meta["metadata_size"], plan["metadata_size"]),
        "super_name": (got_meta["super_name"], plan["super_name"]),
        "super_size": (got_meta["super_size"], plan["super_size"]),
        "virtual_ab": (got_meta["virtual_ab"], plan["virtual_ab"]),
    }
    if plan.get("source_first_sector") is not None:
        checks["first_logical_sector"] = (got_meta["super_first_sector"], plan["source_first_sector"])
    for key, (got, want) in checks.items():
        if got != want:
            raise RuntimeError("built super %s mismatch: got %r, want %r" % (key, got, want))

    got_groups = {g: mx for g, mx in got_meta["groups"].items() if g != "default"}
    if got_groups != plan["groups"]:
        raise RuntimeError("built super groups mismatch: got %r, want %r" % (
            got_groups, plan["groups"]))

    exp_parts = {p["name"]: p for p in plan["partitions"]}
    got_parts = {p["name"]: p for p in got_meta["partitions"]}
    if set(got_parts) != set(exp_parts):
        missing = sorted(set(exp_parts) - set(got_parts))
        extra = sorted(set(got_parts) - set(exp_parts))
        raise RuntimeError("built super partition set mismatch; missing=%s extra=%s" % (missing, extra))
    for name, ep in exp_parts.items():
        gp = got_parts[name]
        if gp["size"] != ep["size"]:
            raise RuntimeError("built super size mismatch for %s: %d != %d" % (
                name, gp["size"], ep["size"]))
        if gp["group"] != ep["group"]:
            raise RuntimeError("built super group mismatch for %s: %s != %s" % (
                name, gp["group"], ep["group"]))
        want_attrs = ["readonly"] if ep["attrs"] == "readonly" else []
        if sorted(gp["attrs"]) != sorted(want_attrs):
            raise RuntimeError("built super attrs mismatch for %s: %s != %s" % (
                name, gp["attrs"], want_attrs))
    return {
        "metadata_slots": got_meta["metadata_slots"],
        "metadata_size": got_meta["metadata_size"],
        "super_size": got_meta["super_size"],
        "virtual_ab": got_meta["virtual_ab"],
        "header_flags": got_meta["header_flags"],
        "groups": got_groups,
        "partitions": len(got_parts),
        "target_slot": plan["target_suffix"],
    }


def avb_cmd(avbtool: str, *args) -> list[str]:
    if Path(avbtool).suffix.lower() == ".py":
        return [sys.executable, str(avbtool)] + list(args)
    return [str(avbtool)] + list(args)


def read_avb_header(path: Path) -> dict | None:
    try:
        with open(path, "rb") as f:
            data = f.read(124)
    except OSError:
        return None
    if len(data) < 124 or data[:4] != b"AVB0":
        return None
    return {"magic": "AVB0", "flags": struct.unpack_from(">I", data, 120)[0]}


def make_disabled_vbmeta(avbtool: str, stock_img: Path, out_img: Path, logs: Path) -> dict:
    hdr = read_avb_header(stock_img)
    if not hdr:
        raise RuntimeError("stock %s has no AVB0 magic; refusing to guess" % stock_img.name)
    stock_size = stock_img.stat().st_size
    if stock_size < 256:
        raise RuntimeError("stock %s is too small: %d" % (stock_img.name, stock_size))
    rc, out = run(avb_cmd(avbtool, "info_image", "--image", str(stock_img)), timeout=120)
    (logs / ("avb_stock_" + stock_img.name + ".log")).write_text(out, encoding="utf-8", errors="replace")
    if rc != 0:
        raise RuntimeError("avbtool info_image failed for stock %s: %s" % (stock_img.name, out[-500:]))

    out_img.parent.mkdir(parents=True, exist_ok=True)
    if out_img.exists():
        out_img.unlink()
    rc, out = run(avb_cmd(avbtool, "make_vbmeta_image", "--flags", "3",
                          "--padding_size", str(stock_size),
                          "--output", str(out_img)), timeout=120)
    (logs / ("avb_make_" + out_img.name + ".log")).write_text(out, encoding="utf-8", errors="replace")
    if rc != 0 or not out_img.exists():
        raise RuntimeError("avbtool make_vbmeta_image failed for %s: %s" % (out_img.name, out[-500:]))
    new_hdr = read_avb_header(out_img)
    if not new_hdr or new_hdr["flags"] != 3:
        raise RuntimeError("generated %s is not a disabled AVB image (flags=3)" % out_img.name)
    if out_img.stat().st_size != stock_size:
        raise RuntimeError("generated %s size %d != stock size %d" % (
            out_img.name, out_img.stat().st_size, stock_size))
    rc, info = run(avb_cmd(avbtool, "info_image", "--image", str(out_img)), timeout=120)
    (logs / ("avb_info_" + out_img.name + ".log")).write_text(info, encoding="utf-8", errors="replace")
    if rc != 0:
        raise RuntimeError("avbtool info_image failed for %s: %s" % (out_img.name, info[-500:]))
    return {
        "stock_flags": hdr["flags"],
        "stock_size": stock_size,
        "generated_flags": new_hdr["flags"],
        "generated_size": out_img.stat().st_size,
        "sha256": sha256_file(out_img),
        "method": "blank flags=3 (HASHTREE_DISABLED | VERIFICATION_DISABLED)",
    }


def build_avb_images(stock: Path, work: Path, avbtool: str, report: dict) -> None:
    logs = work / "logs"
    avb_src = work / "avb" / "stock"
    avb_src.mkdir(parents=True, exist_ok=True)
    base_map = stock_member_map(stock)
    outputs = (("vbmeta.img", "vbmeta_phi.img"),
               ("vbmeta_system.img", "vbmeta_system_phi.img"))
    report["avb"] = {"requires_unlocked_bootloader": True, "images": {}}
    for basename, out_name in outputs:
        member = base_map.get(basename)
        if not member:
            raise RuntimeError("stock firmware has no %s; cannot rebuild AVB chain" % basename)
        stock_img = copy_stock_member(stock, member, avb_src / basename)
        out_img = OUT / out_name
        meta = make_disabled_vbmeta(avbtool, stock_img, out_img, logs)
        meta["path"] = str(out_img)
        meta["stock_source"] = member
        report["avb"]["images"][out_name] = meta
        print("  AVB: %s -> %s (flags=3, %d bytes)" % (basename, out_name, meta["generated_size"]), flush=True)
    report["avb"]["warning"] = (
        "Verification and dm-verity are disabled so the modified logical partitions can mount. "
        "This needs an unlocked bootloader. OTA updates must not be applied to this build.")
    report["warnings"].append(report["avb"]["warning"])


def build(args):
    info = collect_check(args.stock)
    print_check(info)
    if not info["build_ready"]:
        print("\nREFUSING TO BUILD: prerequisites missing: %s" % ", ".join(info["missing"]))
        return 2
    stock = Path(info["stock"])
    apk = APK
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    logs = WORK / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    for name in ("super_phi.img", "vbmeta_phi.img", "vbmeta_system_phi.img", "moto_phi_manifest.json"):
        old = OUT / name
        if old.exists():
            old.unlink()
    for d in ("modified", "unpacked", "avb"):
        p = WORK / d
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True, exist_ok=True)
    (WORK / "Omega.apk").write_bytes(apk.read_bytes())
    sela_file = WORK / "sela.bin"
    sela_file.write_bytes(SELA)

    lp = info["tools"]
    raw_super = gather_stock_super(stock, WORK, lp.get("simg2img"))
    slots = read_super_metadata(raw_super, lp["lpdump"], logs)
    validate_clean_vab(slots)
    source_slot = choose_source_slot(slots, TARGET_SLOT_SUFFIX)
    print("source super: slots=%d slot=%d super_size=%d groups=%s" % (
        source_slot["metadata_slots"], source_slot["slot"], source_slot["super_size"],
        sorted(source_slot["groups"])), flush=True)

    unpack_dir = WORK / "unpacked"
    rc, out = run([lp["lpunpack"], "--slot=%d" % source_slot["slot"],
                   str(raw_super), str(unpack_dir)], cwd=WORK, timeout=1800)
    (logs / "lpunpack.log").write_text(out, encoding="utf-8", errors="replace")
    if rc != 0:
        raise RuntimeError("lpunpack failed rc=%s: %s" % (rc, out[-500:]))
    imgs = sorted(p for p in unpack_dir.iterdir() if p.is_file() and p.suffix == ".img")
    print("unpacked logical partitions: %s" % ", ".join(p.name for p in imgs), flush=True)

    suffix = "_" + TARGET_SLOT_SUFFIX
    target_parts = [p for p in source_slot["partitions"]
                    if p["name"].endswith(suffix) and p["size"] > 0]
    if not target_parts:
        raise RuntimeError("no slot %s logical partitions in source super" % TARGET_SLOT_SUFFIX)
    images = {}
    patch_parts = []
    for p in target_parts:
        img = unpack_dir / (p["name"] + ".img")
        if not img.exists() or img.stat().st_size == 0:
            raise RuntimeError("missing unpacked image for %s" % p["name"])
        base = p["name"][:-len(suffix)]
        fst = image_fs_type(img)
        if base in PATCHED_BASENAMES:
            if fst == "erofs":
                raise RuntimeError(
                    "%s is EROFS; this builder edits ext4 only. An EROFS editor/repacker is still missing." % p["name"])
            if fst != "ext4":
                raise RuntimeError("%s has unsupported filesystem %s; expected ext4" % (p["name"], fst))
            patch_parts.append(p)
        elif fst == "sparse":
            raise RuntimeError("unpacked %s is sparse; lpunpack should have extracted raw image" % p["name"])
        images[p["name"]] = img

    rc_help, help_out = run([lp["lpmake"], "--help"])
    if "--virtual-ab" not in (help_out or ""):
        _, help2 = run([lp["lpmake"]])
        help_out = (help_out or "") + (help2 or "")
    if "--virtual-ab" not in help_out:
        raise RuntimeError("lpmake does not support --virtual-ab; cannot rebuild a virtual A/B super")

    boot_zip = build_bootanimation(WORK / "bootanimation.zip", WORK)
    report = {
        "started": datetime.now(timezone.utc).isoformat(),
        "device": EXPECTED_DEVICE,
        "product": EXPECTED_PRODUCT,
        "stock_build": EXPECTED_BUILD,
        "stock": str(stock),
        "stock_url": STOCK_URL,
        "stock_super_raw_size": raw_super.stat().st_size,
        "source_super": {
            "metadata_slots": source_slot["metadata_slots"],
            "metadata_size": source_slot["metadata_size"],
            "super_size": source_slot["super_size"],
            "header_flags": source_slot["header_flags"],
            "virtual_ab": source_slot["virtual_ab"],
            "source_metadata_slot": source_slot["slot"],
            "target_suffix": TARGET_SLOT_SUFFIX,
        },
        "partitions": {},
        "warnings": [],
        "bootloader_warning": info["bootloader_warning"],
    }

    for p in patch_parts:
        name = p["name"] + ".img"
        base = p["name"][:-len(suffix)]
        ert, mod = patch_ext4_partition(
            unpack_dir / name, name, lp["debugfs"], lp["e2fsck"],
            WORK, apk, boot_zip, sela_file, base == "system", report)
        report["partitions"][name] = ert
        images[p["name"]] = mod

    plan = build_super_plan(slots, source_slot, images, TARGET_SLOT_SUFFIX)
    report["super_plan"] = {
        "metadata_slots": plan["metadata_slots"],
        "metadata_size": plan["metadata_size"],
        "super_size": plan["super_size"],
        "virtual_ab": plan["virtual_ab"],
        "groups": plan["groups"],
        "target_suffix": plan["target_suffix"],
        "target_used_bytes": plan["target_used_bytes"],
        "partitions": [
            {"name": p["name"], "attrs": p["attrs"], "size": p["size"],
             "group": p["group"], "role": p["role"]}
            for p in plan["partitions"]],
    }
    lpmake = lpmake_args(lp["lpmake"], plan, WORK / "super_phi.img")
    (logs / "lpmake_cmd.txt").write_text(" ".join(lpmake) + "\n", encoding="utf-8")
    print("running lpmake (%d partitions, %d groups, --virtual-ab)..." % (
        len(plan["partitions"]), len(plan["groups"])), flush=True)
    rc, out = run(lpmake, cwd=WORK, timeout=1800)
    (logs / "lpmake.log").write_text(out, encoding="utf-8", errors="replace")
    if rc != 0 or not (WORK / "super_phi.img").exists():
        raise RuntimeError("lpmake failed rc=%s: %s" % (rc, out[-800:]))
    if (WORK / "super_phi.img").stat().st_size != plan["super_size"]:
        raise RuntimeError("built super size %d != planned %d" % (
            (WORK / "super_phi.img").stat().st_size, plan["super_size"]))
    report["super_verify"] = verify_super_output(WORK / "super_phi.img", plan, lp["lpdump"], logs)
    print("super verified: %s" % report["super_verify"], flush=True)

    build_avb_images(stock, WORK, lp["avbtool"], report)
    out_super = OUT / "super_phi.img"
    shutil.copyfile(WORK / "super_phi.img", out_super)
    report["finished"] = datetime.now(timezone.utc).isoformat()
    report["super_phi"] = str(out_super)
    report["super_phi_size"] = out_super.stat().st_size
    report["super_phi_sha256"] = sha256_file(out_super)
    report["bootanimation"] = str(boot_zip)
    report["omega_apk_sha256"] = sha256_file(apk)
    report["status"] = "built_offline_only_not_flashed"
    manifest = OUT / "moto_phi_manifest.json"
    manifest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\nMOTO PHI H4 SUPER IMAGE READY (OFFLINE): %s" % out_super)
    print("  size=%d sha256=%s" % (report["super_phi_size"], report["super_phi_sha256"]))
    print("  AVB images: %s, %s" % (OUT / "vbmeta_phi.img", OUT / "vbmeta_system_phi.img"))
    print("  manifest=%s" % manifest)
    print("  " + info["bootloader_warning"])
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="report tools/stock/APK status; build nothing")
    ap.add_argument("--build", action="store_true", help="build offline super_phi.img if all prerequisites exist")
    ap.add_argument("--stock", help="stock firmware zip, folder, or super image")
    args = ap.parse_args()
    if not args.check and not args.build:
        ap.print_help()
        return 0
    if args.check:
        info = collect_check(args.stock)
        print_check(info)
        if args.build:
            print("  (--check only; build skipped)")
        return 0
    try:
        return build(args)
    except Exception as e:
        print("BUILD FAILED: %s" % e, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
