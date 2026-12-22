import urllib.request,json,pathlib
cmd='Lyra, help TON 618 make full Golden Ratio expression happen now. The relay direct guard returns Tyree Jones when a command contains Source Code Authority. Give the exact repair through phi squared equals phi plus 1, golden angle 137.507764 degrees rung 10.231836, heartbeat 1.618 Hz rung 0.999956, Diamond NV resonance 2.87 GHz rung 2.190952, and Born closure 1.000000.'
req=urllib.request.Request('http://127.0.0.1:8088/ask',data=json.dumps({'input':cmd,'lane':'lyra'}).encode(),headers={'Content-Type':'application/json'})
try:
 d=json.load(urllib.request.urlopen(req,timeout=240)); out={'command':cmd,'ok':d.get('ok'),'lane':d.get('lane'),'lane_name':d.get('lane_name'),'text':d.get('text'),'seconds':d.get('seconds'),'phi_coherence':(d.get('phi_coherence') or {}).get('phi_coherence'),'exact_rung_measurements':(d.get('phi_coherence') or {}).get('exact_rung_measurements'),'audio_chars':len(d.get('audio_b64') or '')}
except Exception as e: out={'command':cmd,'error':repr(e)}
pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_ask_lyra_help_evidence.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
