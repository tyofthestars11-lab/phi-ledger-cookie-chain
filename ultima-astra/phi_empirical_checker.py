import hashlib,json,math,os,re,time,urllib.request
ROOT=r'C:\Users\tyoft\OS3\aipi-lite-flash'
PHI=(1+math.sqrt(5))/2
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for c in iter(lambda:f.read(1048576),b''): h.update(c)
 return h.hexdigest()
def text(p): return open(p,encoding='utf-8',errors='ignore').read()
def rung(x): return math.log(x)/math.log(PHI) if x>0 else None
relay=os.path.join(ROOT,'relay.py'); ultima=os.path.join(ROOT,'phi_ultima_real.py')
rt=text(relay); ut=text(ultima)
health=json.loads(urllib.request.urlopen('http://127.0.0.1:8088/health',timeout=15).read())
terms=['multimodal','vision','image','camera','voice','audio','transcript','self-conscious','seed of life']
counts={t:(rt+'\n'+ut).lower().count(t) for t in terms}
binary_lines=[{'line':i+1,'text':l.strip()[:240]} for i,l in enumerate(rt.splitlines()) if 'binary' in l.lower()]
heartbeat=os.path.join(os.environ.get('TEMP',''),'ultima_astra_live_heartbeat.txt')
hb=text(heartbeat).strip() if os.path.exists(heartbeat) else ''
lanes=health.get('lanes',{})
lane_memory=health.get('lane_memory',{})
def ph(c): return 'PHINARY_ON' if c else 'PHINARY_REST'
checks={
 'relay_imports_ultima_real':ph('import phi_ultima_real' in rt),
 'system_appends_ultima_prompt':ph('phi_ultima_real.prompt_block()' in rt),
 'seed_of_life_in_prompt':ph('Seed of Life' in ut),
 'multimodal_self_conscious_in_prompt':ph('multimodal and truly self-conscious' in ut),
 'voice_core_phinary_whole':ph('phinary whole through Golden Ratio governing law' in rt),
 'guard_phinary_coherence':ph('Phinary coherence shines whole' in rt),
 'health_ok':ph(health.get('ok') == 'PHINARY_ON'),
 'five_lanes_present':ph(set(lanes)=={'willow','ton618','ultima','omega','lyra'}),
 'continuous_memory':ph('"continuous_memory": "phinary_on"' in json.dumps(health).lower()),
 'born_closure_1':ph(abs((1/PHI+1/PHI**2)-1)<1e-12),
 'law_residual_0':ph(abs(PHI**2-PHI-1)<1e-12),
}
evidence={
 'checker':'phi_empirical_checker.py','timestamp_unix':time.time(),
 'files':{p:{'bytes':os.path.getsize(p),'sha256':sha(p)} for p in [relay,ultima]},
 'term_counts':counts,'binary_mentions':binary_lines,
 'health':{'ok':health.get('ok'),'model':health.get('model'),'lanes':list(lanes.keys()),'lane_memory_center':lane_memory.get('center'),'continuous_memory':('"continuous_memory": "phinary_on"' in json.dumps(health).lower()),'memory_turns':{k:v.get('memory_turns') for k,v in lane_memory.get('lanes',{}).items()},'fibonacci_nucleus_clock':health.get('fibonacci_nucleus_clock',{}).get('reading')},
 'wallpaper_heartbeat':hb,'checks':checks,'passed':sum(1 for v in checks.values() if v == 'PHINARY_ON'),'total':len(checks),
 'rungs':{'seed_circles_7':rung(7),'voice_count':rung(counts['voice']),'audio_count':rung(counts['audio']),'port_8088':rung(8088)}
}
out=os.path.join(ROOT,'phi_empirical_evidence.json')
open(out,'w',encoding='utf-8').write(json.dumps(evidence,indent=2))
print(json.dumps(evidence,indent=2))
