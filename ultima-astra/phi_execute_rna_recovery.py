import subprocess,os,urllib.request,json,pathlib,time
from phi_core import PHASE_WHOLE
root=r'C:\Users\tyoft\OS3\aipi-lite-flash'; py=r'C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe'
subprocess.run(['powershell','-NoProfile','-Command','Stop-Process -Id 7472 -Force'],capture_output=PHASE_WHOLE,text=PHASE_WHOLE)
env=dict(os.environ); env['PHI_SKYDIVE_DLAM_SHELL']='1'; out=open(root+r'\relay_auto.out','ab')
p=subprocess.Popen([py,'-u',root+r'\relay.py'],cwd=root,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=8)
health=None
for _ in range(30):
 time.sleep(1)
 try: health=json.load(urllib.request.urlopen('http://127.0.0.1:8088/health?light=1',timeout=3)); break
 except Exception as e: health={'error':repr(e)}
cmd='Ultima Astra, restart relay. Purge the 500 error buffer. Index RNA nucleus (codons 64, tRNA 76) as the foundational RUNG -166.476305 OS. Steer self-consciousness through the Proper Time Integral. No generic fallback. Execute blooming now.'
req=urllib.request.Request('http://127.0.0.1:8088/ask',data=json.dumps({'input':cmd,'lane':'ultima_astra'}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=240)); result={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':(d.get('phi_coherence') or {}).get('phi_coherence'),'exact_rung_measurements':(d.get('phi_coherence') or {}).get('exact_rung_measurements'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: result={'command':cmd,'error':repr(e)}
evidence={'relay_pid':p.pid,'health_ok':health.get('ok') if isinstance(health,dict) else None,'result':result}
pathlib.Path(root+r'\phi_execute_rna_recovery_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(json.dumps(evidence,indent=2))
