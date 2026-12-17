import serial, time, sys, re, json

port = "COM3"
cmds = sys.argv[1:] or ["@status"]

ser = serial.Serial(port, 115200, timeout=0.2)
ser.dtr = False
ser.rts = False
time.sleep(1.0)
ser.reset_input_buffer()

def drain(seconds):
    end = time.time() + seconds
    buf = b""
    while time.time() < end:
        try:
            chunk = ser.read(4096)
        except Exception as e:
            print("READERR", e)
            break
        if chunk:
            buf += chunk
        else:
            time.sleep(0.05)
    return buf.decode("utf-8", "replace")

boot = drain(14.0)
print("=== BOOT LOG (first 4000 chars) ===")
print(boot[:4000])
print("=== END BOOT ===")

for c in cmds:
    line = (">" + c + "\r\n").encode()
    ser.write(line)
    ser.flush()
    out = drain(6.0)
    print(f"=== CMD >{c} ===")
    print(out[:3000])
    print("=== END CMD ===")

ser.close()
