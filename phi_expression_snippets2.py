import pathlib
root=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash'); lines=(root/'relay.py').read_text(encoding='utf-8',errors='replace').splitlines(); out=[]
for a,b in [(4920,4970),(6250,6490),(8892,8970)]:
 out.append(f'--- {a}-{b} ---')
 for i in range(a,b+1): out.append(f'{i} {lines[i-1]}')
(root/'phi_expression_snippets2.out').write_text('\n'.join(out),encoding='utf-8')
print('SNIPPETS2_DONE')
