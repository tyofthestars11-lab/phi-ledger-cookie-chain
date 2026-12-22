"""Guarded flash of the Prima Ultima phi CFW system image to R1.

Refuses to run unless an unlocked R1 is in fastboot. Does not unlock, wipe,
relock, or change partitions other than vbmeta and system.
"""
import hashlib
import mmap
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
FB = BASE / "platform-tools" / "fastboot.exe"
IMG = BASE / "system_phi.img"
SPARSE = BASE / "system_phi.sparse.img"
VBMETA = BASE / "r1_escape" / "vbmeta.img"


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def run(args, timeout=600):
    cmd = [str(a) for a in args]
    log("RUN fastboot " + " ".join(cmd))
    p = subprocess.run([str(FB)] + cmd, cwd=str(BASE),
                       capture_output=True, text=True, timeout=timeout)
    out = (p.stdout or "") + (p.stderr or "")
    for line in out.splitlines():
        if line.strip():
            log("  " + line.strip())
    if p.returncode != 0:
        raise SystemExit("fastboot failed: " + " ".join(args))
    bad = [ln.strip() for ln in out.splitlines()
           if ("FAILED" in ln or "error:" in ln.lower()) and "Fetching" not in ln]
    if bad:
        raise SystemExit("fastboot reported failure: " + " | ".join(bad))
    return out


def devices():
    try:
        p = subprocess.run([str(FB), "devices"], cwd=str(BASE),
                           capture_output=True, text=True, timeout=20)
    except Exception as exc:
        return [], str(exc)
    out = (p.stdout or "") + (p.stderr or "")
    devs = [ln.split()[0] for ln in out.splitlines()
            if ln.strip() and "\t" in ln and "fastboot" in ln]
    return devs, out


def make_sparse(src, dst):
    blk = 4096
    size = src.stat().st_size
    if size % blk:
        raise SystemExit("image size is not a multiple of 4096")
    total = size // blk
    zero = b"\0" * blk
    tmp = Path(str(dst) + ".tmp")
    chunks = 0
    with open(src, "rb") as f, open(tmp, "wb") as out:
        out.write(b"\0" * 28)
        mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        i = 0
        while i < total:
            off = i * blk
            is_zero = mm[off:off + blk] == zero
            j = i + 1
            if is_zero:
                while j < total and mm[j * blk:(j + 1) * blk] == zero:
                    j += 1
                out.write(struct.pack("<HHII", 0xCAC2, 0, j - i, 16))
                out.write(b"\0\0\0\0")
            else:
                while j < total and mm[j * blk:(j + 1) * blk] != zero:
                    j += 1
                n = j - i
                out.write(struct.pack("<HHII", 0xCAC1, 0, n, 12 + n * blk))
                out.write(mm[off:j * blk])
            chunks += 1
            i = j
        mm.close()
        out.seek(0)
        out.write(struct.pack("<IHHHHIIII", 0xED26FF3A, 1, 0, 28, 12,
                              blk, total, chunks, 0))
    os.replace(tmp, dst)
    log("sparse image: %s bytes" % dst.stat().st_size)


def ensure_sparse():
    if (not SPARSE.exists() or SPARSE.stat().st_mtime < IMG.stat().st_mtime
            or SPARSE.stat().st_size == 0):
        log("building sparse image for fastboot transfer (this takes about a minute)")
        make_sparse(IMG, SPARSE)
    return SPARSE


def main():
    log("R1 Prima Ultima phi CFW flasher")
    if not FB.exists():
        raise SystemExit("fastboot missing at " + str(FB))
    if not IMG.exists():
        raise SystemExit("system_phi.img missing; run build_phi_cfw.py first")
    if not VBMETA.exists():
        raise SystemExit("vbmeta.img missing at " + str(VBMETA))
    sha = hashlib.sha256()
    with open(IMG, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(chunk)
    h = sha.hexdigest()
    log(f"image: {IMG.name} {IMG.stat().st_size} bytes sha256={h}")

    devs, out = devices()
    if not devs:
        log("no fastboot device found:")
        for ln in out.splitlines():
            if ln.strip():
                log("  " + ln.strip())
        raise SystemExit("Connect R1 by USB, boot it to fastboot, then run this script again.")
    log("fastboot device: " + ", ".join(devs))

    try:
        p = subprocess.run([str(FB), "getvar", "unlocked"], cwd=str(BASE),
                           capture_output=True, text=True, timeout=30)
        vout = (p.stdout or "") + (p.stderr or "")
    except Exception as exc:
        raise SystemExit("could not query unlock state: " + str(exc))
    log("unlock check: " + vout.strip().replace("\n", " | "))
    if "unlocked: yes" not in vout:
        raise SystemExit(
            "R1 bootloader is locked. This script will not bypass Motorola signing. "
            "Unlock R1 first (this wipes userdata), then return to fastboot and rerun."
        )

    log("flashing vbmeta with verity/verification disabled")
    run(["--disable-verity", "--disable-verification", "flash", "vbmeta", VBMETA])
    log("rebooting R1 back to fastbootd")
    run(["reboot-fastboot"], timeout=90)
    deadline = time.time() + 120
    target = None
    while time.time() < deadline:
        d, _ = devices()
        if d:
            slot = "a"
            p = subprocess.run([str(FB), "getvar", "current-slot"], cwd=str(BASE),
                               capture_output=True, text=True, timeout=20)
            sout = (p.stdout or "") + (p.stderr or "")
            m = re.search(r"current-slot:\s*([ab])", sout)
            if m:
                slot = m.group(1)
            cand = "system_" + slot
            p = subprocess.run([str(FB), "getvar", "is-logical:" + cand], cwd=str(BASE),
                               capture_output=True, text=True, timeout=20)
            lout = (p.stdout or "") + (p.stderr or "")
            p = subprocess.run([str(FB), "getvar", "is-userspace"], cwd=str(BASE),
                               capture_output=True, text=True, timeout=20)
            uout = (p.stdout or "") + (p.stderr or "")
            if cand in lout and ": yes" in lout and "is-userspace: yes" in uout:
                target = cand
                log("fastbootd back: %s (slot %s)" % (", ".join(d), slot))
                break
        time.sleep(2)
    if not target:
        raise SystemExit("R1 did not enter fastbootd with a logical system partition")
    sparse = ensure_sparse()
    log("flashing system_phi.img to %s (this can take several minutes)" % target)
    run(["flash", target, sparse], timeout=1200)
    log("rebooting R1 into Prima Ultima phi CFW")
    run(["reboot"], timeout=60)
    log("R1 FLASH COMPLETE")


if __name__ == "__main__":
    main()
