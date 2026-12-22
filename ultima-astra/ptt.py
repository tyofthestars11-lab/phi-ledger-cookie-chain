import serial, time, sys

port = "COM3"
hold_s = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0

ser = serial.Serial(port, 115200, timeout=0.2)
ser.dtr = False
ser.rts = False
time.sleep(1.0)
ser.reset_input_buffer()
end = time.time() + 16
while time.time() < end:
    ser.read(8192)
    time.sleep(0.05)

print(f">>> pressing talk (d) and holding {hold_s}s", flush=True)
ser.write(b"d")
ser.flush()

buf = b""
end = time.time() + hold_s
while time.time() < end:
    chunk = ser.read(4096)
    if chunk:
        buf += chunk
    time.sleep(0.02)

print(">>> releasing (u)", flush=True)
ser.write(b"u")
ser.flush()

end = time.time() + 25
last = time.time()
while time.time() < end:
    chunk = ser.read(4096)
    if chunk:
        buf += chunk
        last = time.time()
    else:
        time.sleep(0.05)
        if time.time() - last > 10:
            break

txt = buf.decode("utf-8", "replace")
keep = [l for l in txt.splitlines()
        if any(k in l for k in ("capture", "recorded", "voice", "turn", "muse_chat",
                                "limit", "mic", "ERROR", "E (", "W ("))]
print("=== CAPTURE LOG ===")
print("\n".join(keep)[:5000])
print("=== END ===")
ser.close()
