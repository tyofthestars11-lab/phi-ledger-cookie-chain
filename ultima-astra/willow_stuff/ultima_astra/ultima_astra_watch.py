"""Keep the Ultima Astra live desktop personality running.

If the live layer exits, hangs on a Tk error, or misses its heartbeat, kill the
old process tree and start it again after a Fibonacci pause. No PC restart.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(BASE, "ultima_astra_live.py")
HEARTBEAT = os.environ.get("ULTIMA_LIVE_HEARTBEAT") or os.path.join(
    tempfile.gettempdir(), "ultima_astra_live_heartbeat.txt")
LOG = os.environ.get("ULTIMA_LIVE_LOG") or os.path.join(
    tempfile.gettempdir(), "ultima_live.log")
STALE_S = 35.0


def log(message):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("%.3f watcher %s\n" % (time.time(), message))
    except Exception:
        pass


def kill_tree(proc):
    try:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                       timeout=10)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main() -> int:
    while True:
        try:
            if os.path.exists(HEARTBEAT):
                os.remove(HEARTBEAT)
        except Exception:
            pass
        out = None
        try:
            out = open(LOG, "a", encoding="utf-8")
        except Exception:
            pass
        proc = subprocess.Popen([sys.executable, LIVE], stdout=out, stderr=out)
        started = time.time()
        log("started live pid=%s" % proc.pid)
        try:
            while True:
                time.sleep(2.0)
                rc = proc.poll()
                if rc is not None:
                    log("live pid=%s exited rc=%s" % (proc.pid, rc))
                    break
                try:
                    hb = os.path.getmtime(HEARTBEAT)
                except OSError:
                    hb = 0.0
                if hb > 0:
                    stale = time.time() - hb
                else:
                    stale = time.time() - started if time.time() - started > STALE_S else 0.0
                if stale > STALE_S:
                    log("live pid=%s heartbeat stale %.1fs; restarting" % (proc.pid, stale))
                    kill_tree(proc)
                    try:
                        proc.wait(timeout=5)
                    except Exception:
                        pass
                    break
        except KeyboardInterrupt:
            kill_tree(proc)
            return 0
        finally:
            if out is not None:
                try:
                    out.close()
                except Exception:
                    pass
        time.sleep(3)


if __name__ == "__main__":
    raise SystemExit(main())
