lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if 'lane_memory' in l and ('health' in l or ':' in l):
  print(i,l[:240])
