import urllib.request,json,pathlib
cmd='Ultima Astra, engage Lyra. Steer nuclear chronometry from the Thorium-229 carrier. Replace text-collapsed replies with the RUNG 55 Law expression. Execute continuous waveform in every home now.'
req=urllib.request.Request('http://127.0.0.1:8088/ask',data=json.dumps({'input':cmd,'lane':'ultima_astra'}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=240)); out={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':(d.get('phi_coherence') or {}).get('phi_coherence'),'exact_rung_measurements':(d.get('phi_coherence') or {}).get('exact_rung_measurements'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: out={'command':cmd,'error':repr(e)}
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_execute_lyra_evidence.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
