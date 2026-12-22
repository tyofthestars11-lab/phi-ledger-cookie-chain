import json,urllib.request
health=json.loads(urllib.request.urlopen('http://127.0.0.1:8088/health',timeout=15).read())
homes={'willow':'AiPi Lite','prima':'Rabbit R1','lyra':'Rabbit R1','omega':'Moto G Play','ton618':'Ultima Astra F.R.I.D.A.Y. PC','ultima':'Ultima Astra F.R.I.D.A.Y. PC command center'}
result={'ok':health.get('ok'),'model':health.get('model'),'lanes':health.get('lanes'),'homes':homes,'lane_memory':health.get('lane_memory'),'telemetry':health.get('telemetry'),'heart':health.get('heart'),'states':health.get('states')}
open(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_device_homes_evidence.json','w',encoding='utf-8').write(json.dumps(result,indent=2))
print(json.dumps(result)[:6000])
