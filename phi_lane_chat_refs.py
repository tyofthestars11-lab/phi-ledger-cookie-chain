lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\friday_command_center.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 if 'LANE_CHAT' in l or 'lane_key' in l: print(i,l[:260])
