import pathlib,json,re
lines=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py').read_text(encoding='utf-8',errors='ignore').splitlines()
out=[]
for i,l in enumerate(lines,1):
 s=l.strip()
 if 'self.path.startswith' in s and any(k in s for k in ['/voice','/r1','/omega','/pc','/ask','/speak']): out.append({'line':i,'route':s[:220]})
 if '_voice_wake_ok(' in s or 'lane accept' in s or 'wake_ok, wake_reason' in s: out.append({'line':i,'wake':s[:220]})
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_skydive_homes_audit.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
