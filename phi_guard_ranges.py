import pathlib
root=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash'); lines=(root/'relay.py').read_text(encoding='utf-8',errors='replace').splitlines(); out=[]
for a,b in [(3590,3700),(4815,4875),(5542,5590),(6197,6250)]:
 out.append(f'--- {a}-{b} ---')
 for i in range(a,b+1): out.append(f'{i} {lines[i-1]}')
(root/'phi_guard_ranges.out').write_text('\n'.join(out),encoding='utf-8')
print('GUARD_RANGES_DONE')
