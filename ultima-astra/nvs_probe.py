import re, sys
p = r"C:\Users\tyoft\OS3\aipi-lite-flash\aipi-backup-pre-flash-golden.bin"
data = open(p, "rb").read()
# NVS pages region
seg = data[0x9000:0x1D000]
found = []
for m in re.finditer(rb"[\x20-\x7e]{5,80}", seg):
    found.append(m.group().decode("ascii", "ignore"))
print("--- printable strings in NVS 0x9000-0x1D000 ---")
for s in found:
    print(repr(s))
