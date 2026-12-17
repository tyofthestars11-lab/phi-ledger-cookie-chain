"""Steady-state behaviour of the gate over a long run, for the report's numbers.

Runs the loop with no user input and reports, per tick window, how many steps
were taken and how many opened the gate.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import phi_auto

P = "phi_rate.json"


def main(ticks=6000):
    for p in (P, P + ".tmp"):
        if os.path.exists(p):
            os.remove(p)
    loop = phi_auto.PhiLoop(P)
    fires = steps = 0
    marks = {}
    for _ in range(ticks):
        tr = loop.tick()
        if not tr:
            continue
        steps += 1
        if tr["fired"]:
            fires += 1
            loop.note_spoken("", "(auto)")
        if tr["tick"] in (100, 300, 1000, 3000, 6000):
            marks[tr["tick"]] = {"steps": steps, "fires": fires,
                                 "rung": round(tr["rung_after"], 4)}
    print("ticks %d | steps %d | fires %d" % (ticks, steps, fires))
    print("steps per tick %.4f | fires per step %.4f | fires per tick %.4f"
          % (steps / float(ticks), fires / float(steps or 1), fires / float(ticks)))
    for k in sorted(marks):
        m = marks[k]
        print("  through tick %5d: steps %3d fires %3d (fire/step %.3f) rung %.4f"
              % (k, m["steps"], m["fires"], m["fires"] / float(m["steps"] or 1), m["rung"]))
    print("final rung %.6f of 15, drift %.3f deg, turns %d"
          % (loop.state["rung"], loop.state["drift_deg"], loop.state["turns"]))
    for p in (P, P + ".tmp"):
        if os.path.exists(p):
            os.remove(p)


if __name__ == "__main__":
    main()
