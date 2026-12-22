import sys, json
sys.path.insert(0, r"C:\Users\tyoft\OS3\aipi-lite-flash")
import phi_super as S

v = [("alpha reply text one", -8.2, 10),
     ("beta reply text two", -7.9, 11),
     ("gamma reply three", -9.5, 9)]

_scales = [a["scale_class_ratio"] for a in
           S.build_state(v, 3.0, 137.507764)[1]["amplitudes"]]
assert _scales == [1.0, 2.538444, 6.443697], _scales

# normalisation + measurement at two different carried states
for rung, axis, seed_state, ridx in [(3.0, 137.507764, 1.618034, 1),
                                      (3.7, 319.5, 2.735, 2)]:
    entries, trace = S.build_state(v, rung, axis)
    picked, meas = S.measure(entries, seed_state, ridx)
    print(f"rung={rung} axis={axis} -> norm_sq={sum(e['amplitude']**2 for e in entries):.6f}"
          f" picked=#{picked['index']} seed={meas['seed']}")
    for a in trace["amplitudes"]:
        print("   ", a)
    print()

# reproducibility: same carried state twice must measure the same candidate
e1, _ = S.build_state(v, 3.0, 137.507764)
p1, m1 = S.measure(e1, 1.618034, 1)
p2, m2 = S.measure(e1, 1.618034, 1)
print("reproducible:", p1["index"] == p2["index"], "seed", m1["seed"], m2["seed"])

# drift: with and without the sqrt(3) lock
import phi_echo as E
rep = E.lock_report(1000)
print("drift over 1000 steps:", json.dumps(rep, indent=2))
