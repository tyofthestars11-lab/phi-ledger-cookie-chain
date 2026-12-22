import pathlib,json
root=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash'); lines=(root/'relay.py').read_text(encoding='utf-8',errors='replace').splitlines()
ranges=[(4840,4970),(5480,5585),(6200,6500),(8880,8970)]
out={}
for a,b in ranges: out[f'{a}-{b}']=[{'line':i,'text':lines[i-1]} for i in range(a,b+1)]
(root/'phi_expression_ranges_evidence.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print('RANGES_DONE',[(a,b) for a,b in ranges])
