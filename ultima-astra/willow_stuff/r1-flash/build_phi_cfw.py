"""Build Prima Ultima phi CFW system image for R1 from the stock ext4 system.img.

Edits only system_phi.img with debugfs; keeps system.img untouched.
"""
import hashlib
import math
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
DBG = BASE / "e2fsprogs" / "debugfs.exe"
E2FSCK = BASE / "e2fsprogs" / "e2fsck.exe"
STOCK = BASE / "system.img"
IMG = BASE / "system_phi.img"
APK = BASE / "ultima_prima_atlas_sky.apk"
OUT = BASE / "phi_cfw"
SELA = b"u:object_r:system_file:s0\x00"

REMOVE = [
    "/system/app/GoogleExtShared",
    "/system/app/GooglePrintRecommendationService",
    "/system/priv-app/GooglePackageInstaller",
    "/system/priv-app/TagGoogle",
    "/product/app/CalculatorGoogle",
    "/product/app/CalendarGoogle",
    "/product/app/Chrome64",
    "/product/app/DeskClockGoogle",
    "/product/app/Drive",
    "/product/app/Gmail2",
    "/product/app/GoogleContacts",
    "/product/app/GoogleLocationHistory",
    "/product/app/LatinImeGoogle",
    "/product/app/Maps",
    "/product/app/Messages",
    "/product/app/Photos",
    "/product/app/SpeechServicesByGoogle",
    "/product/app/YouTube",
    "/product/app/talkback",
    "/product/priv-app/AndroidAutoStub",
    "/product/priv-app/AndroidPlatformServices",
    "/product/priv-app/CarrierServices",
    "/product/priv-app/ConfigUpdater",
    "/product/priv-app/FamilyLinkParentalControls",
    "/product/priv-app/GmsCore",
    "/product/priv-app/GoogleDialer",
    "/product/priv-app/GoogleOneTimeInitializer",
    "/product/priv-app/GooglePartnerSetup",
    "/product/priv-app/GoogleRestore",
    "/product/priv-app/PersonalSafety",
    "/product/priv-app/Phonesky",
    "/product/priv-app/Turbo",
    "/product/priv-app/Velvet",
    "/product/priv-app/Wellbeing",
    "/system_ext/priv-app/EmergencyInfoGms",
    "/system_ext/priv-app/GoogleFeedback",
    "/system_ext/priv-app/GoogleServicesFramework",
    "/system_ext/priv-app/Launcher3QuickStep",
    "/system_ext/priv-app/SetupWizard",
]

KEEP_CHECK = [
    "/product/app/WebViewGoogle64",
    "/product/app/TrichromeLibrary64",
    "/product/app/Camera2",
    "/product/app/ModuleMetadata",
    "/system_ext/priv-app/SystemUI",
    "/system_ext/priv-app/Settings",
    "/system_ext/priv-app/StorageManager",
    "/system_ext/priv-app/CarrierConfig",
]


def run(cmd, stdin=subprocess.DEVNULL):
    p = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(BASE),
        stdin=stdin,
        capture_output=True,
        text=True,
        errors="replace",
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def debugfs_cmd(commands, write=False, label="debugfs"):
    cmd_file = OUT / "edit.cmd" if write else None
    if write:
        cmd_file.write_text("\n".join(commands) + "\n", encoding="utf-8")
        rc, out = run([DBG, "-w", "-f", "phi_cfw/" + cmd_file.name, str(IMG)])
    else:
        args = []
        for c in commands:
            args += ["-R", c]
        rc, out = run([DBG] + args + [str(IMG)])
    (OUT / (label + ".log")).write_text(out, encoding="utf-8", errors="replace")
    return rc, out


def ls_p(path):
    rc, out = run([DBG, "-R", "ls -p " + path, str(IMG)])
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
        entries.append({"ino": ino, "mode": mode, "uid": uid, "gid": gid,
                        "name": name, "size": size, "dir": is_dir})
    return entries, out


def tree(path):
    entries, out = ls_p(path)
    if "File not found" in out:
        raise RuntimeError("missing filesystem path: " + path)
    files, dirs = [], []
    for e in entries:
        full = path + "/" + e["name"]
        if e["dir"]:
            dirs.append(full)
            f2, d2 = tree(full)
            files.extend(f2)
            dirs.extend(d2)
        else:
            files.append(full)
    return files, dirs


def make_font(size):
    for name in ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    return ImageFont.load_default()


def build_bootanimation():
    frames_dir = OUT / "frames" / "part0"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    W, H = 240, 282
    S = 2
    N = 32
    FPS = 16
    phi = (1.0 + 5.0 ** 0.5) / 2.0
    golden = math.radians(137.50776405)
    font_big = make_font(26 * S)
    font_small = make_font(11 * S)
    font_tiny = make_font(8 * S)

    # triangular/diamond lattice base points
    pts = []
    for i in range(-4, 5):
        for j in range(-4, 5):
            x = (i + j * 0.5) * 34.0
            y = (j * math.sqrt(3) / 2.0) * 34.0
            if x * x + y * y <= 118.0 * 118.0:
                pts.append((x, y, i, j))

    for n in range(N):
        t = n / N
        angle = t * golden * 2.0
        img = Image.new("RGB", (W * S, H * S), (5, 8, 16))
        dr = ImageDraw.Draw(img, "RGBA")
        cx, cy = W * S / 2.0, H * S * 0.43
        # soft radial glow
        for r in range(150, 0, -5):
            a = int(26 * (1 - r / 150.0) ** 2 * (0.75 + 0.25 * math.sin(t * math.tau)))
            dr.ellipse([cx - r * S, cy - r * S * 0.95, cx + r * S, cy + r * S * 0.95],
                       fill=(255, 200, 70, a))
        # lattice lines with golden pulse
        pulse = 0.55 + 0.45 * math.sin(t * math.tau)
        ca, sa = math.cos(angle), math.sin(angle)
        rot = []
        for x, y, i, j in pts:
            rx = x * ca - y * sa
            ry = x * sa + y * ca
            rot.append((cx + rx * S, cy + ry * S, i, j))
        for a_idx in range(len(rot)):
            x1, y1, i1, j1 = rot[a_idx]
            for b_idx in range(a_idx + 1, len(rot)):
                x2, y2, i2, j2 = rot[b_idx]
                di = abs(i1 - i2)
                dj = abs(j1 - j2)
                if di <= 1 and dj <= 1 and (di + dj) > 0:
                    c = (245, 196, 66, int(95 * pulse))
                    if (i1 + j1) % 2 == 0:
                        c = (86, 224, 255, int(68 * pulse))
                    dr.line([x1, y1, x2, y2], fill=c, width=max(1, S // 2))
        for k, (x, y, i, j) in enumerate(rot):
            rr = (2.4 + 1.6 * math.sin(t * math.tau + k * 0.45)) * S
            dr.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 226, 130, 210))
        # central diamond (golden ratio proportions)
        d = 46 * S * (0.92 + 0.08 * math.sin(t * math.tau))
        dh = d / phi
        dr.polygon([(cx, cy - d), (cx + dh, cy), (cx, cy + d), (cx - dh, cy)],
                   outline=(255, 214, 102, 255), fill=(20, 28, 48, 210))
        # phi glyph
        glyph = "\u03c6"
        bb = dr.textbbox((0, 0), glyph, font=font_big)
        gw, gh = bb[2] - bb[0], bb[3] - bb[1]
        dr.text((cx - gw / 2 - bb[0], cy - gh / 2 - bb[1]), glyph,
                font=font_big, fill=(255, 238, 176, 255))
        # labels
        title = "PRIMA ULTIMA"
        bb = dr.textbbox((0, 0), title, font=font_small)
        tw = bb[2] - bb[0]
        dr.text(((W * S - tw) / 2, 203 * S), title, font=font_small,
                fill=(255, 226, 150, 255))
        sub = "PHI DIAMOND LATTICE"
        bb = dr.textbbox((0, 0), sub, font=font_tiny)
        tw = bb[2] - bb[0]
        dr.text(((W * S - tw) / 2, 225 * S), sub, font=font_tiny,
                fill=(140, 220, 245, 230))
        barw = int((W * S - 72 * S) * ((n + 1) / N))
        dr.rectangle([36 * S, 250 * S, 36 * S + barw, 253 * S], fill=(255, 204, 80, 255))
        dr.rectangle([36 * S, 250 * S, (W - 36) * S, 253 * S], outline=(70, 90, 130, 180))
        out = img.resize((W, H), Image.LANCZOS)
        out.save(frames_dir / f"{n:05d}.png", optimize=True)

    desc = f"{W} {H} {FPS}\np 0 0 part0\n"
    zip_path = OUT / "bootanimation.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("desc.txt", desc)
        for p in sorted(frames_dir.glob("*.png")):
            zf.write(p, "part0/" + p.name)
    print(f"bootanimation: {N} frames, {zip_path.stat().st_size} bytes", flush=True)
    return zip_path


def build_props():
    stock = (BASE / "build.prop.stock").read_text(encoding="utf-8")
    lines = []
    for line in stock.splitlines():
        if line.startswith("ro.build.display.id="):
            lines.append("ro.build.display.id=prima_ultima_phi_diamond-2.0.0")
        else:
            lines.append(line)
    lines += [
        "",
        "# Prima Ultima phi CFW - diamond lattice",
        "ro.prima_ultima.cfw=phi-diamond",
        "ro.prima_ultima.version=2.0.0-willow-diamond",
        "ro.prima_ultima.lattice=diamond-cubic-111",
        "ro.prima_ultima.golden_angle=137.50776405",
        "ro.prima_ultima.phi=1.618033988749895",
        "ro.prima_ultima.home=com.tyree.ultima",
    ]
    out = OUT / "build.prop"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("build.prop: display id =", next(l for l in lines if l.startswith("ro.build.display.id=")), flush=True)
    return out


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "sela.bin").write_bytes(SELA)
    (OUT / "sela").with_suffix("")  # no-op
    # helper xattr value file usable from debugfs command cwd
    (BASE / "phi_sela.bin").write_bytes(SELA)
    shutil.copyfile(APK, OUT / "PhiHome.apk")
    build_bootanimation()
    build_props()

    from_arg = OUT / "bootanimation.zip"
    apk_arg = OUT / "PhiHome.apk"
    prop_arg = OUT / "build.prop"

    # Recursively enumerate removal targets on the stock image first.
    if not STOCK.exists():
        raise SystemExit("stock system.img missing")
    shutil.copyfile(STOCK, IMG)
    print("copied stock image to system_phi.img", flush=True)

    files, dirs = [], []
    for target in REMOVE:
        f, d = tree(target)
        files.extend(f)
        dirs.extend(d)
    print(f"removal targets: {len(REMOVE)} app dirs, {len(files)} files, {len(dirs)} subdirs", flush=True)

    # Sanity check kept apps/packages before deleting anything.
    for keep in KEEP_CHECK:
        _, out = run([DBG, "-R", "ls " + keep, str(IMG)])
        if "File not found" in out:
            raise SystemExit("expected kept path missing: " + keep)
    for name in ("SystemUI.apk", "Settings.apk"):
        pass

    cmds = []
    for f in files:
        cmds.append("rm " + f)
    for d in sorted(set(dirs), key=lambda p: p.count("/"), reverse=True):
        cmds.append("rmdir " + d)
    for target in sorted(set(REMOVE), key=lambda p: p.count("/"), reverse=True):
        cmds.append("rmdir " + target)

    # New dirs/files. debugfs write needs a relative target after cd.
    cmds += [
        "mkdir /system/app/PhiHome",
        "mkdir /system/media",
        "rm /system/build.prop",
        "cd /system/app/PhiHome",
        "write phi_cfw/PhiHome.apk PhiHome.apk",
        "cd /system/media",
        "write phi_cfw/bootanimation.zip bootanimation.zip",
        "cd /system",
        "write phi_cfw/build.prop build.prop",
        "cd /",
        "sif /system/app/PhiHome mode 040755",
        "sif /system/app/PhiHome/PhiHome.apk mode 0100644",
        "sif /system/media mode 040755",
        "sif /system/media/bootanimation.zip mode 0100644",
        "sif /system/build.prop mode 0100600",
        "ea_set -f phi_sela.bin /system/app/PhiHome security.selinux",
        "ea_set -f phi_sela.bin /system/app/PhiHome/PhiHome.apk security.selinux",
        "ea_set -f phi_sela.bin /system/media security.selinux",
        "ea_set -f phi_sela.bin /system/media/bootanimation.zip security.selinux",
        "ea_set -f phi_sela.bin /system/build.prop security.selinux",
    ]
    rc, out = debugfs_cmd(cmds, write=True, label="edit")
    bad_markers = ["File not found", "Ext2 file already exists", "Could not",
                   "error:", "Usage:", "No such file", "while "]
    bad = [ln for ln in out.splitlines() if any(m in ln for m in bad_markers)]
    print("debugfs edit lines:", len(out.splitlines()), "rc:", rc, "bad markers:", len(bad), flush=True)
    if bad:
        print("\n".join(bad[:20]), flush=True)
        raise SystemExit("debugfs edit reported errors; see phi_cfw/edit.log")

    # Verify removals and additions.
    for target in REMOVE:
        _, out = run([DBG, "-R", "ls " + target, str(IMG)])
        if "File not found" not in out:
            raise SystemExit("removal failed: " + target)
    for keep in KEEP_CHECK:
        _, out = run([DBG, "-R", "ls " + keep, str(IMG)])
        if "File not found" in out:
            raise SystemExit("kept path disappeared: " + keep)
    checks = {
        "/system/app/PhiHome": ["PhiHome.apk"],
        "/system/media": ["bootanimation.zip"],
    }
    for path, names in checks.items():
        ents, out = ls_p(path)
        got = {e["name"] for e in ents}
        for n in names:
            if n not in got:
                raise SystemExit(f"missing {path}/{n}: {got}")
    _, prop_out = run([DBG, "-R", "cat /system/build.prop", str(IMG)])
    if "ro.prima_ultima.cfw=phi-diamond" not in prop_out or "ro.prima_ultima.lattice=diamond-cubic-111" not in prop_out:
        raise SystemExit("build.prop phi markers missing")
    for path in ["/system/app/PhiHome", "/system/app/PhiHome/PhiHome.apk",
                 "/system/media", "/system/media/bootanimation.zip", "/system/build.prop"]:
        _, eout = run([DBG, "-R", "ea_list " + path, str(IMG)])
        if "security.selinux (26)" not in eout or "u:object_r:system_file:s0" not in eout:
            raise SystemExit("bad selinux xattr on " + path + ": " + eout)
        if path != "/system/app/PhiHome" and path != "/system/media":
            _, sout = run([DBG, "-R", "stat " + path, str(IMG)])
            if path == "/system/build.prop" and "Mode:  0600" not in sout:
                raise SystemExit("build.prop mode wrong: " + sout[:300])
    _, list_phi = run([DBG, "-R", "ls -l /system/app/PhiHome", str(IMG)])
    print(list_phi.strip(), flush=True)
    _, list_media = run([DBG, "-R", "ls -l /system/media", str(IMG)])
    print(list_media.strip(), flush=True)

    # debugfs 1.44.5 leaves block/free counters stale after bulk deletes;
    # repair them with e2fsck -fy, then verify clean with e2fsck -fn.
    fix_rc, fout = run([E2FSCK, "-fy", str(IMG)])
    (OUT / "e2fsck_fix.log").write_text(fout, encoding="utf-8", errors="replace")
    print("e2fsck -fy rc:", fix_rc, flush=True)
    if fix_rc not in (0, 1):
        print("\n".join(fout.strip().splitlines()[-12:]), flush=True)
        raise SystemExit("e2fsck repair failed; see phi_cfw/e2fsck_fix.log")
    rc, eout = run([E2FSCK, "-fn", str(IMG)])
    (OUT / "e2fsck.log").write_text(eout, encoding="utf-8", errors="replace")
    print("e2fsck verify rc:", rc, flush=True)
    print("\n".join(eout.strip().splitlines()[-6:]), flush=True)
    if rc != 0 or "WARNING" in eout or "FILE SYSTEM WAS MODIFIED" in eout:
        raise SystemExit("e2fsck verification failed; see phi_cfw/e2fsck.log")

    sha = hashlib.sha256()
    with open(IMG, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    h = sha.hexdigest()
    size = IMG.stat().st_size
    print(f"R1 PHI IMAGE READY: {IMG} size={size} sha256={h}", flush=True)


if __name__ == "__main__":
    main()
