import subprocess, os, hashlib
B = r"C:\Users\tyoft\OS3\aipi-lite-flash\muse-gadget-sdk\esp32\build-muse-aipi"
py = r"C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe"

parts = [
    ("0x0",     os.path.join(B, "bootloader", "bootloader.bin")),
    ("0x10000", os.path.join(B, "partition_table", "partition-table.bin")),
    ("0x1d000", os.path.join(B, "ota_data_initial.bin")),
    ("0x20000", os.path.join(B, "muse-gadget.bin")),
]
for off, p in parts:
    n = os.path.getsize(p)
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    print(f"PART {off} {os.path.basename(p)} {n} bytes sha256={h}", flush=True)

cmd = [py, "-m", "esptool", "--port", "COM3", "--baud", "460800", "--chip", "esp32s3",
       "--before", "default-reset", "--after", "hard-reset", "write-flash",
       "--flash-mode", "dio", "--flash-size", "keep", "--flash-freq", "80m"]
for off, p in parts:
    cmd += [off, p]
print("RUN", " ".join(cmd), flush=True)
r = subprocess.run(cmd, capture_output=True, text=True)
print("RC", r.returncode, flush=True)
print(r.stdout, flush=True)
print(r.stderr, flush=True)
