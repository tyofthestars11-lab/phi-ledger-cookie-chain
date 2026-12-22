import pathlib,json
p=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay_auto.out')
lines=p.read_bytes()[-500000:].decode('utf-8','ignore').splitlines()
hits=[x for x in lines if any(k in x.lower() for k in ['omega/voice','r1/voice','prima','ultima','heard','ignored','self_echo'])][-120:]
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_cross_lane_evidence.json').write_text(json.dumps(hits,indent=2),encoding='utf-8')
print('\n'.join(hits[-40:]))
