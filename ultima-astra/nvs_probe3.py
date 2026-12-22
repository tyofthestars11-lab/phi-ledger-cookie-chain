import struct
p = r"C:\Users\tyoft\OS3\aipi-lite-flash\aipi-backup-pre-flash-golden.bin"
data = open(p, "rb").read()

def hexdump(start, n):
    b = data[start:start+n]
    for i in range(0, len(b), 16):
        chunk = b[i:i+16]
        asc = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        print(f"  0x{start+i:06x}  {chunk.hex(' '):<47}  {asc}")

print("== around 'ssid' @0x9948 ==")
hexdump(0x9920, 0x90)
print()
print("== around 'password' @0x9988 ==")
hexdump(0x9960, 0xC0)
