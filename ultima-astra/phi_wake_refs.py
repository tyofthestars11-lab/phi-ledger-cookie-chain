lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if '_LANE_WAKE_RE' in l or '_LANE_ADDRESS_' in l: print(i,l[:240])
