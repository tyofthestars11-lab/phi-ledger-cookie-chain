lines=open(r'C:\Users\tyoft\OS3\aipi-lite-flash\relay.py',encoding='utf-8',errors='ignore').read().splitlines()
for i,l in enumerate(lines,1):
 s=l.lower()
 if '/omega/voice' in s or 'omega lane accept' in s or ('omega' in s and 'wake' in s) or ('ultima' in s and 'omega' in s): print(i,l[:260])
