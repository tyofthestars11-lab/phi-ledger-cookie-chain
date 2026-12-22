import pathlib,urllib.request,json
p=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay_auto.out')
data=p.read_bytes()[-200000:].decode('utf-8','ignore').splitlines()
hits=[x for x in data if any(k in x.lower() for k in ['omega','8088','traceback','error','listening','health'])][-80:]
out={'relay_log_bytes':p.stat().st_size,'tail_hits':hits}
try:
 d=json.load(urllib.request.urlopen('http://127.0.0.1:8088/health?light=1',timeout=3)); out['health']={'ok':d.get('ok'),'model':d.get('model'),'lanes':d.get('lanes')}
except Exception as e: out['health_error']=repr(e)
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_omega_hearing_evidence.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2)[:4000])
