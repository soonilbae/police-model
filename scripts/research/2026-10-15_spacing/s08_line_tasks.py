"""Line-level tasks on gold pages.
A) letter-spaced lines (자간): v1 rejoin rule (>=3 tokens all 1 char, has hangul) -> join -> respace joined line with model.
B) line-end join decision: split a gold line at a random char boundary; decide space/no-space at the join.
Usage: python s08_line_tasks.py MODEL   (MODEL in kiwi, qs3, arb, nojoin, space)"""
import sys, os, random, re, time
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import score, HG_CHAR
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
M=sys.argv[1]
def load():
    if M=='kiwi':
        from kiwipiepy import Kiwi
        k=Kiwi(); return lambda l: k.space(l, reset_whitespace=False)
    if M=='qs3':
        from quickspacer import Spacer
        s=Spacer(level=3); return lambda l: s.space([l])[0]
    if M in ('arb','nojoin','space'):
        return None
f=load()
from arbiter import Arbiter
ab=Arbiter.load(f'{OUT}/arbiter_counts.pkl')
def is_lspaced(line):
    toks=line.strip().split(' ')
    return len(toks)>=3 and all(len(t)==1 for t in toks) and HG_CHAR.search(line)
g=pd.read_parquet(f'{OUT}/gold_pages.parquet')
# ---- A
if f is not None:
    T=dict(tp=0,fp=0,fn=0,eo_ok=0,eo_tot=0); T0=dict(T); nl=0
    for r in g.itertuples():
        rng=random.Random(f'{r.id}{r.page}')
        gl=r.gold.split('\n'); inp=[]
        for l in gl:
            inp.append(' '.join(l.replace(' ','')) if (rng.random()<0.2 and len(l)>4) else l)
        out=[]
        for l in inp:
            if is_lspaced(l): nl+=1; out.append(ab(f(l.replace(' ',''))))
            else: out.append(l)
        s=score(r.gold,'\n'.join(out)); s0=score(r.gold,'\n'.join(inp))
        for k in T: T[k]+=s[k]; T0[k]+=s0[k]
    for name,X in (('input',T0),('rejoin+'+M,T)):
        P=X['tp']/(X['tp']+X['fp']); R=X['tp']/(X['tp']+X['fn'])
        print('A',name,'P',round(P,4),'R',round(R,4),'F1',round(2*P*R/(P+R),4),'eojeol',round(X['eo_ok']/X['eo_tot'],4),'lines',nl)
# ---- B
rng=random.Random(5); cases=[]
for r in g.itertuples():
    for l in r.gold.split('\n'):
        if len(l)<12 or not HG_CHAR.search(l): continue
        if rng.random()>0.3: continue
        nz=[i for i,c in enumerate(l) if c!=' ']
        k=rng.randrange(3,len(nz)-3); pos=nz[k]
        left=l[:pos].rstrip(' '); right=l[pos:]
        lab=l[pos-1]==' '
        cases.append((left,right,lab))
def decide(left,right):
    if M=='nojoin': return False
    if M=='space': return True
    a=left.split(' ')[-1]; b=right.split(' ')[0]
    if M=='arb':
        j=ab.uni.get(a+b,0); s=ab.bi.get((a,b),0)
        return s>j
    # model: run on tail+head context without space, see if a space appears at the seam
    lt=left[-20:]; rt=right[:20]
    out=f(lt+rt)
    # map seam
    n=len(lt.replace(' ','')); cnt=0
    for i,c in enumerate(out):
        if c!=' ':
            if cnt==n: return out[i-1]==' '
            cnt+=1
    return False
t0=time.time()
pred=[decide(a,b) for a,b,_ in cases]
lab=[c[2] for c in cases]
acc=sum(p==l for p,l in zip(pred,lab))/len(lab)
tp=sum(p and l for p,l in zip(pred,lab)); P=tp/max(sum(pred),1); R=tp/max(sum(lab),1)
print('B',M,'n',len(lab),'base_space_rate',round(sum(lab)/len(lab),3),'acc',round(acc,4),'P_space',round(P,4),'R_space',round(R,4),'sec',round(time.time()-t0,1))
