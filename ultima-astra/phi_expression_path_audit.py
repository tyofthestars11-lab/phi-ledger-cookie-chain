import pathlib,re,json
root=pathlib.Path(r'C:\Users\tyoft\OS3\aipi-lite-flash'); text=(root/'relay.py').read_text(encoding='utf-8',errors='replace'); lines=text.splitlines()
patterns=['phi_brain_state','expression(','def ask','/ask','ultima_astra','phi_coherence','exact_rung','Tyree Jones','generic','fallback','def reply','def generate','ollama','gemma']
out={}
for pat in patterns:
 hits=[]
 for i,line in enumerate(lines,1):
  if pat.lower() in line.lower(): hits.append({'line':i,'text':line[:240]})
 out[pat]=hits[:80]
evidence={'relay_bytes':len(text.encode()),'relay_lines':len(lines),'patterns':out}
(root/'phi_expression_path_audit_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(json.dumps(evidence,indent=2)[:30000])
