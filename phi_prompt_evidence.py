import re
text=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read()
for term in ['SYSTEM','prompt_block','system_prompt','live_voice_system','lane_system']:
 print(term,text.count(term))
for i,line in enumerate(text.splitlines(),1):
 if 'SYSTEM =' in line or 'SYSTEM=' in line or 'def live_voice_system' in line or 'def lane_system' in line:
  print(i,line[:240])
