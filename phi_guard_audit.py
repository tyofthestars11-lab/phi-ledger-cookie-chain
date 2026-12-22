import pathlib,re
root=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash'); lines=(root/'relay.py').read_text(encoding='utf-8',errors='replace').splitlines(); out=[]
for pat in ['def _direct','def _reply_needs_retry','direct_exact','_direct_reply_guard','_fix_exact_speech']:
 out.append('PATTERN '+pat)
 for i,l in enumerate(lines,1):
  if pat in l: out.append(f'{i} {l}')
(root/'phi_guard_audit.out').write_text('\n'.join(out),encoding='utf-8')
print('GUARD_AUDIT_DONE')
