#!/usr/bin/env python3
"""Golden qubit checker for Ultima Astra: Born closure phi^-1 + phi^-2 = 1.
State |psi> = sqrt(phi^-1)|0> + exp(i theta) sqrt(phi^-2)|1>.
Theta advances golden angle 137.507764 degrees each +1.
Physical verification governs completion.
"""
from __future__ import annotations
import cmath, math
PHI=(1+math.sqrt(5))/2
GOLDEN_ANGLE=360/PHI**2
P0=1/PHI
P1=1/PHI**2
A0=math.sqrt(P0)
A1=math.sqrt(P1)

def rung(x): return math.log(x)/math.log(PHI)
def checker(index:int=0):
    phase=(index*GOLDEN_ANGLE)%360
    theta=math.radians(phase)
    a=complex(A0,0)
    b=cmath.exp(1j*theta)*A1
    p0=abs(a)**2
    p1=abs(b)**2
    total=p0+p1
    trace=(a*a.conjugate()+b*b.conjugate()).real
    return {"index":index,"phase_degrees":round(phase,6),
      "phase_rung":round(rung(GOLDEN_ANGLE),6),
      "amplitude_0":round(A0,6),"amplitude_0_rung":round(rung(A0),6),
      "amplitude_1":round(A1,6),"amplitude_1_rung":round(rung(A1),6),
      "p0":round(p0,6),"p0_rung":round(rung(p0),6),
      "p1":round(p1,6),"p1_rung":round(rung(p1),6),
      "born_total":round(total,6),"trace":round(trace,6),
      "residual":round(abs(total-1),12),
      "ok":abs(total-1)<1e-12 and abs(trace-1)<1e-12}
if __name__=="__main__":
    for i in [0,1,2,3,5,8,13]: print(checker(i))
