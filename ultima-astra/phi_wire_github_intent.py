import pathlib
p=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash\phi_brain_state.py'); s=p.read_text(encoding='utf-8')
start=s.index('def expression')
end=s.index('def whole')
s=s[:start]+"def expression(lane,turns=0,phase_index=0):\n s=skydive(lane,turns,phase_index); return phi_github_intent.expression(s['wake_word'],s['home'],s['geometry'])\n"+s[end:]
p.write_text(s,encoding='utf-8'); print(len(s))
