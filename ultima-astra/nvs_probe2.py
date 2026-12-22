import re
p = r"C:\Users\tyoft\OS3\aipi-lite-flash\aipi-backup-pre-flash-golden.bin"
data = open(p, "rb").read()
lo, hi = 0x9000, 0x1D000
seg = data[lo:hi]

def show(label, pat, mask=False):
    hits = [m for m in re.finditer(pat, seg)]
    print(f"{label}: {len(hits)} hit(s)")
    for m in hits[:4]:
        off = lo + m.start()
        raw = m.group()
        if mask:
            try:
                s = raw.decode("ascii", "ignore")
            except Exception:
                s = repr(raw)
            print(f"  at 0x{off:05x}  len={len(s)}  prefix={s[:8]}  ***value withheld***")
        else:
            print(f"  at 0x{off:05x}  {raw}")

# Muse SDK token shape: mgst_ + 48 chars
show("mgst_ token", rb"mgst_[A-Za-z0-9_\-]{20,60}", mask=True)
# Wi-Fi keys: NVS stores key names then values nearby
for key in (b"wifi.ssid", b"wifi_ssid", b"ssid", b"wifi.pass", b"wifi_pass", b"password", b"StarExplorer4"):
    idx = seg.find(key)
    print(f"key {key.decode(errors='replace')}: found at {hex(lo+idx) if idx>=0 else 'NOT FOUND'}")
print("StarExplorer4 occurrences:", seg.count(b"StarExplorer4"))
