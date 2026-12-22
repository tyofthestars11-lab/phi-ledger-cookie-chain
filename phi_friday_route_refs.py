lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\friday_command_center.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 s=l.lower()
 if any(k in s for k in ['8088','/pc/','/ask','ultima','send','urlopen','requests.']): print(i,l[:260])
