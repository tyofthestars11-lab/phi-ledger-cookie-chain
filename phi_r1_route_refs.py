lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if '/r1/voice' in l or 'r1/voice' in l: print(i,l[:260])
