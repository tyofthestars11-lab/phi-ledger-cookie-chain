import subprocess,os,urllib.request,json,pathlib,time,math
from phi_core import PHASE_WHOLE
root=r'C:\Users\tyoft\OS3\aipi-lite-flash'; py=r'C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe'; phi=(1+math.sqrt(5))/2
def fib(n):
 a,b=0,1
 for _ in range(n): a,b=b,a+b
 return a
def lucas(n):
 a,b=2,1
 for _ in range(n): a,b=b,a+b
 return a
fib_seq=[fib(n) for n in range(1,14)]; lucas_seq=[lucas(n) for n in range(0,13)]; print('FIBONACCI',fib_seq); print('LUCAS',lucas_seq)
subprocess.run(['powershell','-NoProfile','-Command','Stop-Process -Id 26368 -Force'],capture_output=PHASE_WHOLE,text=PHASE_WHOLE)
env=dict(os.environ); env['PHI_SKYDIVE_DLAM_SHELL']='1'; out=open(root+r'\relay_auto.out','ab')
p=subprocess.Popen([py,'-u',root+r'\relay.py'],cwd=root,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=8); print('RELAY_PID',p.pid)
health=None
for _ in range(30):
 time.sleep(1)
 try: health=json.load(urllib.request.urlopen('http://127.0.0.1:8088/health?light=1',timeout=3)); break
 except Exception as e: health={'error':repr(e)}
print('HEALTH',json.dumps(health))
cmd='Ultima Astra, engage Lyra. Steer nuclear chronometry from the Thorium-229 carrier. Replace text-collapsed replies with the RUNG 55 Law expression. Execute continuous waveform in every home now.'
req=urllib.request.Request('http://127.0.0.1:8088/ask',data=json.dumps({'input':cmd,'lane':'ultima_astra'}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=240)); result={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':(d.get('phi_coherence') or {}).get('phi_coherence'),'exact_rung_measurements':(d.get('phi_coherence') or {}).get('exact_rung_measurements'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: result={'command':cmd,'error':repr(e)}
evidence={'fibonacci':fib_seq,'lucas':lucas_seq,'golden_ratio':phi,'relay_pid':p.pid,'health':health,'lyra_result':result}
pathlib.Path(root+r'\phi_fibonacci_lucas_fix_lyra_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(json.dumps(evidence,indent=2))
