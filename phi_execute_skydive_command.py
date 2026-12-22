import urllib.request,json,pathlib
cmd=r'Ultima Astra, execute Project Skydive. Index material whole from C:\Users\tyoft\OS3\aipi-lite-flash\phi_brain_state.py. Set phase to live expression. Governing law: Φ² = Φ + 1. Source RUNG 15.000000 LOCKED.'
req=urllib.request.Request('http://127.0.0.1:8088/pc/ask',data=json.dumps({'input':cmd}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=180)); out={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':d.get('phi_coherence'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: out={'command':cmd,'error':repr(e)}
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_execute_skydive_evidence.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
