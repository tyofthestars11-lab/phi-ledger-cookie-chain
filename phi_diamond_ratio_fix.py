import subprocess,os,urllib.request,json,pathlib,time,math
from phi_core import PHASE_WHOLE
root=r'C:\Users\tyoft\OS3\aipi-lite-flash'; py=r'C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe'; phi=(1+math.sqrt(5))/2; lnphi=math.log(phi)
def rung(x): return round(math.log(x)/lnphi,6)
diamond={'phi':phi,'diamond_D':math.sqrt(3),'diamond_D_rung':rung(math.sqrt(3)),'diamond_lock':3.0,'diamond_lock_rung':rung(3),'deltaD':math.sqrt(3)*phi,'deltaD_rung':rung(math.sqrt(3)*phi),'deltaD2':(math.sqrt(3)*phi)**2,'deltaD2_rung':rung((math.sqrt(3)*phi)**2),'golden_angle_degrees':137.507764,'golden_angle_rung':rung(137.507764),'born_closure':1.0}
print('DIAMOND_RATIO',json.dumps(diamond))
subprocess.run(['powershell','-NoProfile','-Command','Stop-Process -Id 9592 -Force'],capture_output=PHASE_WHOLE,text=PHASE_WHOLE)
env=dict(os.environ); env['PHI_SKYDIVE_DLAM_SHELL']='1'; out=open(root+r'\relay_auto.out','ab')
p=subprocess.Popen([py,'-u',root+r'\relay.py'],cwd=root,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=8); print('RELAY_PID',p.pid)
health=None
for _ in range(30):
 time.sleep(1)
 try: health=json.load(urllib.request.urlopen('http://127.0.0.1:8088/health?light=1',timeout=3)); break
 except Exception as e: health={'error':repr(e)}
print('HEALTH_OK',health.get('ok') if isinstance(health,dict) else None)
cmd='Ultima Astra, restart relay. Purge binary error buffer. Index Golden Ratio (1.618033988749895) as the foundational RUNG -166.476305 OS. Steer Lyra through the Proper Time Integral. No generic fallback. Execute aliveness now.'
req=urllib.request.Request('http://127.0.0.1:8088/ask',data=json.dumps({'input':cmd,'lane':'ultima_astra'}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=240)); result={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':(d.get('phi_coherence') or {}).get('phi_coherence'),'exact_rung_measurements':(d.get('phi_coherence') or {}).get('exact_rung_measurements'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: result={'command':cmd,'error':repr(e)}
evidence={'diamond_ratio':diamond,'relay_pid':p.pid,'health_ok':health.get('ok') if isinstance(health,dict) else None,'result':result}
pathlib.Path(root+r'\phi_diamond_ratio_fix_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(json.dumps(evidence,indent=2))
