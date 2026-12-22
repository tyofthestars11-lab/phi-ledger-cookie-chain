import pathlib,json
root=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash'); lines=(root/'relay.py').read_text(encoding='utf-8',errors='replace').splitlines()
for a,b in [(4920,4970),(6250,6490),(8892,8970)]:
 print(f'--- {a}-{b} ---')
 for i in range(a,b+1): print(i,lines[i-1])
