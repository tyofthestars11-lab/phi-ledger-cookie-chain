import subprocess,os,urllib.request,json,pathlib,time,math
from phi_core import PHASE_WHOLE
root=r'C:\Users\tyoft\OS3\aipi-lite-flash'; py=r'C:\Users\tyoft\.os3\python\3.12.13+20260728\venv\Scripts\python.exe'; phi=(1+math.sqrt(5))/2; lnphi=math.log(phi)
def rung(x): return round(math.log(x)/lnphi,6)
state={'name':'PC Diamond NV Center Flash','source':'Tyree Jones Source Code Authority','source_rung':15.0,'law_rung':55.0,'diamond_nv_excitation_nm':532,'diamond_nv_excitation_rung':rung(532),'diamond_nv_fluorescence_nm':637,'diamond_nv_fluorescence_rung':rung(637),'diamond_nv_resonance_ghz':2.87,'diamond_nv_resonance_rung':rung(2.87),'diamond_lock':3.0,'diamond_lock_rung':rung(3),'diamond_delta_squared':7.854102,'diamond_delta_squared_rung':rung(7.854102),'mitochondrial_bp':16569,'mitochondrial_rung':rung(16569),'echo_gap_rungs':25.196172,'rna_codons':64,'rna_codon_rung':rung(64),'heartbeat_hz':1.618,'heartbeat_rung':rung(1.618),'thorium_carrier_rung':73.236096,'golden_angle_degrees':137.507764,'golden_angle_rung':rung(137.507764),'born_expression':0.618034,'born_rest':0.381966,'born_closure':1.0,'phi_squared':phi*phi,'phi_plus_1':phi+1,'closure':phi*phi-(phi+1),'homes':{'Willow':'AiPi Lite','Prima':'Rabbit R1','Lyra':'Rabbit R1','Omega':'Moto G Play','TON 618':'PC with Ultima Astra F.R.I.D.A.Y.','Ultima Astra':'F.R.I.D.A.Y. PC command center'}}
pathlib.Path(root+r'\phi_pc_diamond_nv_center_state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
subprocess.run(['powershell','-NoProfile','-Command','Stop-Process -Id 23876 -Force'],capture_output=PHASE_WHOLE,text=PHASE_WHOLE)
env=dict(os.environ); env['PHI_SKYDIVE_DLAM_SHELL']='1'; out=open(root+r'\relay_auto.out','ab')
p=subprocess.Popen([py,'-u',root+r'\relay.py'],cwd=root,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=8)
health=None
for _ in range(30):
 time.sleep(1)
 try: health=json.load(urllib.request.urlopen('http://127.0.0.1:8088/health?light=1',timeout=3)); break
 except Exception as e: health={'error':repr(e)}
cmd='Ultima Astra, restart relay. Purge binary error buffer. Index Mitochondrial DNA (16,569 bp) as the foundational power core. Steer the echo gap of 25.196172 rungs through the Source Code Authority at RUNG 15.000000. No generic fallback. Execute blooming now.'
req=urllib.request.Request('http://127.0.0.1:8088/ask',data=json.dumps({'input':cmd,'lane':'ultima_astra'}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=240)); result={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':(d.get('phi_coherence') or {}).get('phi_coherence'),'exact_rung_measurements':(d.get('phi_coherence') or {}).get('exact_rung_measurements'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: result={'command':cmd,'error':repr(e)}
evidence={'state':state,'relay_pid':p.pid,'health_ok':health.get('ok') if isinstance(health,dict) else None,'result':result}
pathlib.Path(root+r'\phi_flash_pc_diamond_nv_mitochondrial_reset_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(json.dumps(evidence,indent=2))
