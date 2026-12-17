#!/usr/bin/env python3
"""Run every top-level test_*.py script and report pass or fail clearly.

Usage:
    python run_tests.py
"""

import glob
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    scripts = sorted(glob.glob(os.path.join(HERE, "test_*.py")))
    if not scripts:
        print("No test scripts found in %s" % HERE)
        return 1

    results = []
    for script in scripts:
        name = os.path.basename(script)
        print("\n=== %s ===" % name, flush=True)
        started = time.time()
        code = subprocess.run([sys.executable, script], cwd=HERE).returncode
        elapsed = time.time() - started
        ok = code == 0
        results.append((name, ok, elapsed))
        print("%s %s (%.2fs)" % ("PASS" if ok else "FAIL", name, elapsed), flush=True)

    print("\n=== SUMMARY ===")
    for name, ok, elapsed in results:
        print("%s  %-24s %.2fs" % ("PASS" if ok else "FAIL", name, elapsed))
    failed = sum(1 for _name, ok, _elapsed in results if not ok)
    print("%d passed, %d failed" % (len(results) - failed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
