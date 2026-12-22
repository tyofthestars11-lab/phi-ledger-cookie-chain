lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if 'def produce_turn' in l or 'phi_brain_state' in l or 'brain_state' in l: print(i,l[:260])
