"""Read the gadget's own console for the autonomous receiver's log lines.

Opening COM3 resets the board, so this drains the boot, then watches for the
receiver's "auto:" lines and the voice task's "played autonomous turn" line.
"""

import re
import sys
import time

import serial

PORT = "COM3"
WATCH_SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 90

ser = serial.Serial(PORT, 115200, timeout=0.2)
try:
    ser.dtr = False
    ser.rts = False
except Exception:
    pass

print("open %s, draining boot" % PORT, flush=True)
t0 = time.time()
buf = b""
hits = []
while time.time() - t0 < WATCH_SECONDS:
    try:
        chunk = ser.read(4096)
    except Exception as e:
        print("read error: %r" % (e,), flush=True)
        break
    if chunk:
        buf += chunk
        text = chunk.decode("utf-8", "replace")
        for line in text.splitlines():
            if re.search(r"muse_auto|autonomous|played autonomous|muse_voice:|auto:",
                         line, re.I):
                print("DEVICE %s" % line.strip(), flush=True)
                hits.append(line.strip())
    # Drain any pending output quickly.
    if len(buf) > 200000:
        buf = buf[-100000:]
print("--- watched %.0fs, %d matching lines ---" % (WATCH_SECONDS, len(hits)), flush=True)
ser.close()
