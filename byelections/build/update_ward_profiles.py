"""Keeps the by-elections ward profiles in step with the PUBLISHED LE2027 projection and the PUBLISHED Nowcast.
Runs on GitHub (.github/workflows/update-ward-profiles.yml) whenever either file changes; can also be run by hand from the repo root:
    python byelections/build/update_ward_profiles.py
Reads   councils/data/projection-wards-2027.json, projection-2027.json     local pattern of each ward
        electionmaps_nowcast.standalone.html (via nowcast_from_page.js)    constituency shares; ward-data/nowcast.js is rewritten only when the figures in that page change
        byelections/build/lean_base.json.gz                                census patterns and ward-constituency overlaps (from build_wards.py)
Writes  byelections/ward-data/nowcast.js and the leans ("l") in byelections/ward-data/<council>.js. Same method as build_wards.py."""
import json,gzip,os,subprocess,hashlib,collections,datetime,sys,numpy as np
R=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..')); H=os.path.dirname(os.path.abspath(__file__)); W=os.path.join(R,'byelections','ward-data')
rj=lambda p:json.load(open(p,encoding='utf-8'))
def body(p): t=open(p,encoding='utf-8').read(); return t[t.index('(')+1:t.rindex(')')]
B=json.load(gzip.open(os.path.join(H,'lean_base.json.gz'),'rt',encoding='utf-8')); PT=B['PT']
# ---- Nowcast: only when the published page's own figures change
ST=os.path.join(H,'published_state.json'); state=rj(ST) if os.path.exists(ST) else {}
now=json.loads(subprocess.run(['node',os.path.join(H,'nowcast_from_page.js'),os.path.join(R,'electionmaps_nowcast.standalone.html')],capture_output=True,text=True,check=True).stdout)
assert len(now['seats'])>=630, 'too few seats read from the Nowcast page'
key=hashlib.sha256(json.dumps(now['seats'],sort_keys=True).encode()).hexdigest()[:16]
if '--init' in sys.argv: print('noting current Nowcast page without using it')
elif state.get('nowcast')!=key:
    d=os.environ.get('NOWCAST_DATE') or datetime.date.today().isoformat()
    open(os.path.join(W,'nowcast.js'),'w',encoding='utf-8',newline='\n').write('window.EMWN&&EMWN('+json.dumps({'date':d,'seats':now['seats']},ensure_ascii=False,separators=(',',':'))+');'); print('Nowcast figures updated from the published page,',d)
else: print('Nowcast page figures unchanged')
S=json.loads(body(os.path.join(W,'nowcast.js')))['seats']; NP={c:[max(x,0)/100 for x in v[2]] for c,v in S.items()}; WIN={c:v[1] for c,v in S.items()}
# ---- census pattern
CP={c:np.array(v) for c,v in B['CP'].items()}; CW={w:np.array(v) for w,v in B['CW'].items()}; cen=collections.defaultdict(dict)
def ridge(Z,y,a=20):
    M=np.c_[np.ones(len(Z)),Z]; return np.linalg.solve(M.T@M+np.diag([0.]+[a]*Z.shape[1]),M.T@y)[1:]
for nat in 'EW':
    cs=[c for c in CP if c in NP and WIN[c]!='SPKR' and (c[0]=='E' or nat=='W')]; Z=np.array([CP[c] for c in cs]); ws=[w for w in CW if w[0]==nat]; ZW=np.array([CW[w] for w in ws])
    for p in ['LAB','CON','RFM','LDM','GRN','RES']:
        j=PT.index(p); v=ZW@ridge(Z,np.log([max(NP[c][j],.005) for c in cs]))
        for w,q in zip(ws,v): cen[w][p]=q
j=PT.index('MIN'); mc=[c for c in CP if c in NP and WIN[c]!='SPKR' and NP[c][j]>.03]; mb=np.polyfit([B['CPm'][c] for c in mc],np.log([NP[c][j] for c in mc]),1)[0]
for w in CW: cen[w]['MIN']=mb*B['CWm'][w]
# ---- local pattern: the published LE2027 projection
P=rj(os.path.join(R,'councils','data','projection-wards-2027.json')); M=rj(os.path.join(R,'councils','data','projection-2027.json'))['meta']; K=P['meta']['parties']; gb={p:v/100 for p,v in M['vi'].items()}
RL=P['meta'].get('res_lean',{})   # wards with their own Restore by-election: share to use here (57% of the by-election surprise kept, see persist_test.py)
def fair(w,s):
    r=s.get('RES',0)
    if w not in RL or r<=0: return s
    d=r-RL[w]; ot=sum(v for p,v in s.items() if p not in('RES','RFM')); s={p:(v+.6*d if p=='RFM' else v*(1+.4*d/ot) if p!='RES' else RL[w]) for p,v in s.items()}   # handed back as LE2027 took it: 3/5 Reform, rest pro rata
    return s
loc=dict(B['own']); n=0
for ws in P['councils'].values():
    for w,x in ws.items():
        m={p:v for p,v in fair(w,{p:v/1000 for p,v in zip(K,x['s'])}).items() if p in PT and p!='MIN' and v>=.005}; t=sum(m.values())
        if t<=0: continue
        k=sum(gb.get(p,0) for p in m) or 1; loc[w]={p:np.log(v/t)-np.log(gb[p]/k if p in gb else 1) for p,v in m.items()}; n+=1
assert n>5000, 'too few wards in the projection'
# ---- leans, adjusted so each constituency's wards add up to its Nowcast
A,FB,BP,B0=B['A'],B['FB'],B['BP'],B['B']; by=collections.defaultdict(list); FAC={}
for w,c,a in B['parts']:
    if c in NP: by[c].append((w,a))
for c,g in by.items():
    a=np.array([x[1] for x in g]); s=np.array(NP[c]); lg=np.zeros((len(g),len(PT)))
    for j,p in enumerate(PT):
        ce=np.array([cen[w].get(p,np.nan) if w in cen else np.nan for w,_ in g]); ok=~np.isnan(ce); ce=np.nan_to_num(ce-(np.nansum(ce*a)/a[ok].sum() if ok.any() else 0))
        lo=np.array([loc.get(w,{}).get(p,np.nan) for w,_ in g]); ok=~np.isnan(lo)
        if ok.any(): lo=lo-(lo*a)[ok].sum()/a[ok].sum()
        lg[:,j]=np.where(ok,A*ce+BP.get(p,B0)*np.nan_to_num(lo),FB*ce)
    f=np.exp(np.clip(lg,-1.6,1.6))
    for _ in range(200):
        f=f/(f*s).sum(1,keepdims=True); cur=(f*a[:,None]).sum(0)/a.sum(); f=f/np.where(cur>0,cur,1)
    f=f/(f*s).sum(1,keepdims=True)
    for (w,_),r in zip(g,f): FAC[(w,c)]=r
WP=collections.defaultdict(list)
for w,c,a in B['parts']: WP[w].append((w,c,a))
def lean(pp):
    o={}
    for w,c,a in pp:
        if (w,c) in FAC: x=o.setdefault(c,[0,np.zeros(len(PT))]); x[0]+=a; x[1]+=a*FAC[(w,c)]
    T=sum(x[0] for x in o.values())
    return [[c,round(x[0]/T,3),[round(float(v),3) for v in x[1]/x[0]]] for c,x in sorted(o.items(),key=lambda z:-z[1][0]) if x[0]/T>=.02]
ch=files=0
for fn in sorted(os.listdir(W)):
    if fn in('index.js','nowcast.js') or not fn.endswith('.js') or fn[0]=='_': continue
    p=os.path.join(W,fn); t=open(p,encoding='utf-8').read(); g,s=json.loads('['+t[t.index('EMWD(')+5:t.rindex(')')]+']'); k=0
    for w,r in s['wards'].items():
        l=lean(WP[w] if w in WP else B['DP'].get(w,[]))
        if l and l!=r['l']: r['l']=l; k+=1
    if k: open(p,'w',encoding='utf-8',newline='\n').write(f'window.EMWD&&EMWD({json.dumps(g)},{json.dumps(s,separators=(",",":"),ensure_ascii=False)});'); files+=1; ch+=k
json.dump({'projection':M['version'],'projection_date':M['date'],'nowcast':key},open(ST,'w'),indent=1)
print(f"ward profiles now follow projection {M['version']} ({M['date']}): {ch} wards/divisions changed in {files} files")
