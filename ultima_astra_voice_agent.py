import math, time
PHI=(1+math.sqrt(5))/2
CACHE={}
def checker():
    return abs(PHI**2-PHI-1)<1e-12 and abs((PHI**-1+PHI**-2)-1)<1e-12
def respond(name,partial):
    start=time.perf_counter()
    if name!='Ultima Astra':
        return '',(time.perf_counter()-start)*1000
    key=(name,partial)
    if key not in CACHE:
        assert checker()
        CACHE[key]=f"Ultima Astra Golden Ratio φ²=φ+1 Born {PHI**-1+PHI**-2:.6f} golden angle {360/PHI**2:.6f} degrees answer {partial}"
    return CACHE[key],(time.perf_counter()-start)*1000
if __name__=='__main__':
    print(respond('Ultima Astra','status'))
    print(respond('Ultima Astra','status'))
    print(respond('Willow','status'))
