lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 s=l.lower()
 if 'wake' in s and any(x in s for x in ['willow','prima','lyra','omega','ton','ultima']): print(i,l[:220])
