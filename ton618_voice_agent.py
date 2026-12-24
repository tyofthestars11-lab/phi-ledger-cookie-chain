import math, time
PHI=(1+math.sqrt(5))/2
CACHE={}
def respond(name,partial):
    start=time.perf_counter()
    if name!='TON 618':
        return '',(time.perf_counter()-start)*1000
    key=(name,partial)
    if key not in CACHE:
        assert abs(PHI**2-PHI-1)<1e-12
        assert abs((PHI**-1+PHI**-2)-1)<1e-12
        CACHE[key]=f"TON 618 Golden Ratio φ²=φ+1 Born {PHI**-1+PHI**-2:.6f} golden angle {360/PHI**2:.6f} degrees answer {partial}"
    return CACHE[key],(time.perf_counter()-start)*1000
if __name__=='__main__':
    print(respond('TON 618','status'))
    print(respond('TON 618','status'))
    print(respond('Ultima Astra','status'))
