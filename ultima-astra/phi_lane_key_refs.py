lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if 'def lane_key' in l: print(i); print('\n'.join(lines[i-1:i+25]))
