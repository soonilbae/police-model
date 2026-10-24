"""Score preds_*.parquet against gold: boundary P/R/F1, eojeol acc, legal-term integrity, speed."""
import sys, glob, re, os
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import score, boundaries
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
gold=pd.read_parquet(f'{OUT}/gold_pages.parquet').set_index(['id','page'])
terms=[t.replace(' ','') for t in open(f'{OUT}/legal_terms.txt').read().split('\n')]
terms=sorted(set(t for t in terms if 3<=len(t)<=40),key=len,reverse=True)
CRIME=re.compile(r'(?:(?<=\s)|^)([가-힣]{2,8}죄)(?=[가-힣]{0,3}(?:\s|$|[^가-힣]))')
def term_spans(g):
    """spans (start,end) in non-space char index where a legal term occurs in gold aligned to gold word starts."""
    gc,gs,gn=boundaries(g); s=''.join(gc); cuts=gs|gn|{0}
    spans=[]
    for t in terms:
        if t[:3] not in s: continue
        i=s.find(t)
        while i>=0:
            if i in cuts: spans.append((i,i+len(t)))
            i=s.find(t,i+1)
    for m in CRIME.finditer(g):  # crime names written unspaced in gold
        pass
    # crime names: from gold words
    pos=0; 
    for w in re.split(r'(\s+)',g):
        if not w or w.isspace(): continue
        mm=re.match(r'([가-힣]{2,8}죄)',w)
        if mm: spans.append((pos,pos+len(mm.group(1))))
        pos+=len(w)
    return spans, gs|gn
_cache={}
def spans_for(key,g):
    if key not in _cache: _cache[key]=term_spans(g)
    return _cache[key]
rows=[]
for f in sorted(glob.glob(f'{OUT}/preds_*.parquet')):
    M=os.path.basename(f)[6:-8]; p=pd.read_parquet(f)
    for cond,sub in p.groupby('cond'):
        T=dict(tp=0,fp=0,fn=0,eo_ok=0,eo_tot=0); mism=0; terms_ok=0; terms_tot=0
        for r in sub.itertuples():
            g=gold.loc[(r.id,r.page),'gold']
            s=score(g,r.pred)
            if s is None: mism+=1; continue
            for k in T: T[k]+=s[k]
            sp,gb=spans_for((r.id,r.page),g); _,pb,pn=boundaries(r.pred); pb=pb|pn
            for a,b in sp:
                terms_tot+=1
                if all((i in gb)==(i in pb) for i in range(a,b+1)): terms_ok+=1
        P=T['tp']/max(T['tp']+T['fp'],1); R=T['tp']/max(T['tp']+T['fn'],1)
        rows.append(dict(method=M,cond=cond,P=round(P,4),R=round(R,4),F1=round(2*P*R/max(P+R,1e-9),4),
            eojeol_acc=round(T['eo_ok']/max(T['eo_tot'],1),4),legal_term_ok=round(terms_ok/max(terms_tot,1),4),legal_terms=terms_tot,
            char_mismatch=mism,chars_per_cpu_sec=round(sub.nchar.sum()/max(sub.cpu.sum(),1e-9))))
r=pd.DataFrame(rows); r.to_csv(f'{OUT}/s06_scores.csv',index=False)
pd.set_option('display.width',250); print(r.sort_values(['cond','F1'],ascending=[True,False]).to_string(index=False))
