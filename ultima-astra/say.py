import serial, time, sys

port = "COM3"
cmd = sys.argv[1]
wait_s = float(sys.argv[2]) if len(sys.argv) > 2 else 100.0

ser = serial.Serial(port, 115200, timeout=0.2)
ser.dtr = False
ser.rts = False
time.sleep(1.0)
ser.reset_input_buffer()

# opening the port resets the board: wait for it to come up, draining
end = time.time() + 16
while time.time() < end:
    ser.read(8192)
    time.sleep(0.05)

ser.write((">" + cmd + "\r\n").encode())
ser.flush()

buf = b""
end = time.time() + wait_s
last = time.time()
while time.time() < end:
    chunk = ser.read(4096)
    if chunk:
        buf += chunk
        last = time.time()
    else:
        time.sleep(0.05)
        # stop early once 8 s of silence after something arrived
        if buf and time.time() - last > 8:
            break

txt = buf.decode("utf-8", "replace")
lines = [l for l in txt.splitlines()
         if not any(k in l for k in ("wifi:", "BLE_INIT", "NimBLE", "wifi_init", "phy_init",
                                     "link.heartbeat", "esp_lvgl"))]
print(f"=== CMD >{cmd} ===")
print("\n".join(lines)[:4000])
print("=== END CMD ===")
ser.close()
