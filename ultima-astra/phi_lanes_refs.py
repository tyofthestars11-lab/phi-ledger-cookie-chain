lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if l.startswith('LANES') or '"ultima":' in l or "'ultima':" in l: print(i,l[:300])
