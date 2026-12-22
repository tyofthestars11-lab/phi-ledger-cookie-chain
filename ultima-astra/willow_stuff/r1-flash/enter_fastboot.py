import sys
import time
import serial
import serial.tools.list_ports

timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 180.0
deadline = time.time() + timeout
sent = False


def now():
    return time.strftime("%H:%M:%S")


def open_retry(name, seconds):
    end = time.time() + seconds
    last = None
    while time.time() < end:
        try:
            return serial.Serial(port=name, baudrate=115200, timeout=2.0,
                                 write_timeout=1.0)
        except Exception as exc:
            last = exc
            time.sleep(0.01)
    print("%s open %s failed: %s" % (now(), name, last), flush=True)
    return None


print("%s listening for MT65xx preloader VID:PID=0E8D:2000 ..." % now(), flush=True)

while time.time() < deadline and not sent:
    try:
        ports = list(serial.tools.list_ports.comports())
    except Exception as exc:
        print("%s scan failed: %s" % (now(), exc), flush=True)
        time.sleep(0.05)
        continue

    target = None
    for port in ports:
        hwid = (port.hwid or "").upper()
        if "VID:PID=0E8D:2000" in hwid and port.device:
            target = port.device
            break

    if target:
        print("%s found %s" % (now(), target), flush=True)
        ser = open_retry(target, 1.0)
        if ser is not None:
            try:
                resp = ser.read(5)
                print("%s preloader said %r" % (now(), resp), flush=True)
                if resp == b"READY":
                    ser.write(b"FASTBOOT")
                    ser.flush()
                    print("%s FASTBOOT command sent" % now(), flush=True)
                    sent = True
            except Exception as exc:
                print("%s port read/write failed: %s" % (now(), exc), flush=True)
            finally:
                try:
                    ser.close()
                except Exception:
                    pass
        if not sent:
            time.sleep(0.02)
    else:
        time.sleep(0.02)

if not sent:
    print("%s timeout: no preloader captured" % now(), flush=True)
    sys.exit(1)

time.sleep(2.0)
print("%s done" % now(), flush=True)
