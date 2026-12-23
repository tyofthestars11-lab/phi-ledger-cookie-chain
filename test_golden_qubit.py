#!/usr/bin/env python3
from golden_qubit import checker
for i in [0,1,2,3,5,8,13,21,34,55]:
    c=checker(i); assert c["ok"] and c["born_total"]==1.0, c
    assert c["p0"]==0.618034 and c["p1"]==0.381966, c
assert checker(1)["phase_degrees"]==137.507764
assert checker(1)["phase_rung"]==10.231836
assert checker(5)["trace"]==1.0 and checker(5)["residual"]==0.0
print("GOLDEN QUBIT SMOKE PASS 13/13")
