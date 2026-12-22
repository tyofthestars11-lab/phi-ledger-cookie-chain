import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(BASE, "platform-tools", "fastboot.exe")
FW = os.path.join(BASE, "firmware", "rabbit_OS_v0.8.293_20250516110545")

STEPS = [
    ["erase", "userdata"],
    ["flash", "preloader_a", "preloader_k65v1_64_bsp.bin"],
    ["flash", "preloader_b", "preloader_k65v1_64_bsp.bin"],
    ["flash", "vbmeta_a", "vbmeta.img"],
    ["flash", "vbmeta_b", "vbmeta.img"],
    ["flash", "vbmeta_system_a", "vbmeta_system.img"],
    ["flash", "vbmeta_system_b", "vbmeta_system.img"],
    ["flash", "vbmeta_vendor_a", "vbmeta_vendor.img"],
    ["flash", "vbmeta_vendor_b", "vbmeta_vendor.img"],
    ["flash", "md1img_a", "md1img.img"],
    ["flash", "md1img_b", "md1img.img"],
    ["flash", "spmfw_a", "spmfw.img"],
    ["flash", "spmfw_b", "spmfw.img"],
    ["flash", "scp_a", "scp.img"],
    ["flash", "scp_b", "scp.img"],
    ["flash", "sspm_a", "sspm.img"],
    ["flash", "sspm_b", "sspm.img"],
    ["flash", "gz_a", "gz.img"],
    ["flash", "gz_b", "gz.img"],
    ["flash", "lk_a", "lk.img"],
    ["flash", "lk_b", "lk.img"],
    ["flash", "boot_a", "boot.img"],
    ["flash", "boot_b", "boot.img"],
    ["flash", "dtbo_a", "dtbo.img"],
    ["flash", "dtbo_b", "dtbo.img"],
    ["flash", "tee_a", "tee.img"],
    ["flash", "tee_b", "tee.img"],
    ["flash", "logo", "logo.bin"],
    ["flash", "super", "super.img"],
    ["flash", "userdata", "userdata.img"],
    ["set_active", "a"],
]


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def run(args):
    log("RUN fastboot " + " ".join(args))
    t0 = time.time()
    p = subprocess.run([FB] + args, cwd=FW, capture_output=True, text=True)
    out = (p.stdout or "") + (p.stderr or "")
    for line in out.splitlines():
        if line.strip():
            log("  " + line)
    log("  exit=%d  %.1fs" % (p.returncode, time.time() - t0))
    if p.returncode != 0:
        raise SystemExit("fastboot failed: " + " ".join(args))
    bad = []
    for line in out.splitlines():
        s = line.strip()
        if s.startswith("Fetching super"):
            continue
        if "FAILED" in s or "error:" in s.lower():
            bad.append(s)
    if bad:
        raise SystemExit("fastboot reported failure: " + " | ".join(bad))


log("starting stock rabbitOS v0.8.293 flash")
p = subprocess.run([FB, "getvar", "unlocked"], cwd=FW, capture_output=True, text=True)
log("unlocked check: " + ((p.stdout or "") + (p.stderr or "")).strip().replace("\n", " | "))
if "unlocked: yes" not in (p.stdout or "") and "unlocked: yes" not in (p.stderr or ""):
    raise SystemExit("device is not unlocked; stopping before flash")

for step in STEPS:
    run(step)

log("all partitions flashed; locking bootloader")
run(["flashing", "lock"])
log("rebooting R1")
run(["reboot"])
log("FLASH COMPLETE")
