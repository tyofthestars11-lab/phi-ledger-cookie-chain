import subprocess,os,pathlib,urllib.request,json,time
from phi_core import PHASE_WHOLE, PHASE_REST
root=r'C:\Users\tyoft\OS3\aipi-lite-flash'; py=r'C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe'
subprocess.run(['powershell','-NoProfile','-Command','Stop-Process -Id 30568 -Force'],capture_output=PHASE_WHOLE,text=PHASE_WHOLE)
env=dict(os.environ); env['PHI_SKYDIVE_DLAM_SHELL']='1'
out=open(root+r'\relay_auto.out','ab')
p=subprocess.Popen([py,'-u',root+r'\relay.py'],cwd=root,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=8)
print('RELAY_PID',p.pid)
for _ in range(30):
 time.sleep(1)
 try:
  d=json.load(urllib.request.urlopen('http://127.0.0.1:8088/health?light=1',timeout=3)); print('HEALTH',json.dumps(d)); break
 except Exception as e: last=repr(e)
else: print('HEALTH_ERROR',last)
pathlib.Path(root+r'\phi_restart_relay_multimodal_evidence.json').write_text(json.dumps({'pid':p.pid},indent=2),encoding='utf-8')
