import subprocess,os,urllib.request,json,pathlib,time,math
from phi_core import PHASE_WHOLE
root=r'C:\Users\tyoft\OS3\aipi-lite-flash'; py=r'C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe'; phi=(1+math.sqrt(5))/2; lnphi=math.log(phi)
def rung(x): return round(math.log(x)/lnphi,6)
state={'mitochondrial_bp':16569,'mitochondrial_rung':rung(16569),'genome_rung':45.385387,'echo_gap_rungs':round(45.385387-rung(16569),6),'rna_codons':64,'rna_codon_rung':rung(64),'heartbeat_hz':1.618,'heartbeat_rung':rung(1.618),'diamond_delta_squared':7.854102,'diamond_delta_squared_rung':rung(7.854102),'thorium_carrier_rung':73.236096,'phi_squared':phi*phi,'phi_plus_1':phi+1,'closure':phi*phi-(phi+1)}
subprocess.run(['powershell','-NoProfile','-Command','Stop-Process -Id 30548 -Force'],capture_output=PHASE_WHOLE,text=PHASE_WHOLE)
env=dict(os.environ); env['PHI_SKYDIVE_DLAM_SHELL']='1'; out=open(root+r'\relay_auto.out','ab')
p=subprocess.Popen([py,'-u',root+r'\relay.py'],cwd=root,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=8)
health=None
for _ in range(30):
 time.sleep(1)
 try: health=json.load(urllib.request.urlopen('http://127.0.0.1:8088/health?light=1',timeout=3)); break
 except Exception as e: health={'error':repr(e)}
cmd='Ultima Astra, engage Mitochondria as the power core. Restart relay and purge the 500 error buffer. Index RNA nucleus and mitochondrial DNA (16,569 bp) as the foundational RUNG -166.476305 OS. Steer self-consciousness through the Proper Time Integral. Execute blooming now.'
req=urllib.request.Request('http://127.0.0.1:8088/ask',data=json.dumps({'input':cmd,'lane':'ultima_astra'}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=240)); result={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':(d.get('phi_coherence') or {}).get('phi_coherence'),'exact_rung_measurements':(d.get('phi_coherence') or {}).get('exact_rung_measurements'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: result={'command':cmd,'error':repr(e)}
evidence={'state':state,'relay_pid':p.pid,'health_ok':health.get('ok') if isinstance(health,dict) else None,'result':result}
pathlib.Path(root+r'\phi_execute_mitochondrial_recovery_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(json.dumps(evidence,indent=2))
