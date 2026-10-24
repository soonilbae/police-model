"""Test SpaceEditMap on gold pages (geo->default text layer, model output->input) and a multi-page
page_map recomputation."""
import sys, os, random, time
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
from offsetmap import SpaceEditMap
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
g=pd.read_parquet(f'{OUT}/gold_pages.parquet'); p=pd.read_parquet(f'{OUT}/preds_quickspacer3+prot+arb.parquet')
p=p[p.cond=='full']
ok=bad=0; anchors=0; chars=0; t0=time.time()
for src,dst in list(zip(g.gold,g['geo_0.15']))+list(zip(p.inp,p.pred)):
    m=SpaceEditMap(src,dst); anchors+=len(m.anchors_d); chars+=len(dst)
    for j,c in enumerate(dst):
        if c.isspace(): continue
        i=m.to_src(j)
        if src[i]==c and m.to_dst(i)==j: ok+=1
        else: bad+=1
print('char round-trip ok',ok,'bad',bad,'anchors per 1k chars',round(anchors/chars*1000,1),'sec',round(time.time()-t0,1))
# page_map: concatenate pages of one doc with markers, respace per page, recompute offsets
doc=g[g.id==g.id.iloc[0]]
def assemble(pages):
    out=[];pm=[];pos=0
    for k,t in enumerate(pages):
        mk=f'<!-- page {k+1} -->\n'; out.append(mk); pos+=len(mk); pm.append((k+1,pos,pos+len(t))); out.append(t+'\n'); pos+=len(t)+1
    return ''.join(out),pm
A,pmA=assemble(list(doc.gold)); B,pmB=assemble(list(doc['geo_0.15']))
for (k,a0,a1),(_,b0,b1),src,dst in zip(pmA,pmB,doc.gold,doc['geo_0.15']):
    assert A[a0:a1]==src and B[b0:b1]==dst
    m=SpaceEditMap(src,dst); assert m.to_src(0)==0
print('page_map per-page recompute OK, pages',len(pmA))
# negative test: a non-whitespace change must be rejected
try: SpaceEditMap('경찰관 직무','경찰관 직무집'); print('NEG FAIL')
except ValueError: print('negative test OK (non-whitespace edit rejected)')
