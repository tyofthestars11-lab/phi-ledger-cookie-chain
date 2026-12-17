import subprocess, sys, hashlib, os
out = r"C:\Users\tyoft\OS3\aipi-lite-flash\aipi-backup-pre-flash-golden.bin"
py = r"C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe"
cmd = [py, "-m", "esptool", "--port", "COM3", "--baud", "460800", "--chip", "esp32s3",
       "read_flash", "0", "0x1000000", out]
print("RUN", " ".join(cmd), flush=True)
r = subprocess.run(cmd, capture_output=True, text=True)
print("RC", r.returncode, flush=True)
print(r.stdout[-3000:], flush=True)
print(r.stderr[-3000:], flush=True)
if os.path.exists(out):
    sz = os.path.getsize(out)
    h = hashlib.sha256()
    with open(out, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    print("SIZE", sz, flush=True)
    print("SHA256", h.hexdigest(), flush=True)
