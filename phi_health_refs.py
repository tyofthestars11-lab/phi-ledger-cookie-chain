lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if '_health_light_payload' in l or '_health_full_payload' in l: print(i,l[:220])
