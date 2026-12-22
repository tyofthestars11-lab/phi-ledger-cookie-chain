import pathlib,json
lines=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\friday_command_center.py').read_text(encoding='utf-8',errors='ignore').splitlines()
out=[]
for i,l in enumerate(lines,1):
 s=l.lower()
 if any(k in s for k in ['8088','/pc/','/ask','urlopen','requests.']): out.append({'line':i,'text':l.strip()[:240]})
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_friday_route.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(len(out))
