"""Gold eval of geometric re-extraction (space glyphs dropped, gaps re-detected)."""
import pandas as pd
from common import score
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
df=pd.read_parquet(f'{OUT}/gold_pages.parquet')
rows=[]
for c in [c for c in df.columns if c.startswith('geo_')]:
    for g,sub in [('all',df)]+list(df.groupby('pgroup')):
        T=dict(tp=0,fp=0,fn=0,eo_ok=0,eo_tot=0); mism=0
        for gold,pred in zip(sub.gold,sub[c]):
            s=score(gold,pred)
            if s is None: mism+=1; continue
            for k in T: T[k]+=s[k]
        P=T['tp']/max(T['tp']+T['fp'],1); R=T['tp']/max(T['tp']+T['fn'],1)
        rows.append(dict(method=c,grp=g,P=round(P,4),R=round(R,4),F1=round(2*P*R/max(P+R,1e-9),4),eojeol_acc=round(T['eo_ok']/max(T['eo_tot'],1),4),char_mismatch_pages=mism,pages=len(sub)))
r=pd.DataFrame(rows); r.to_csv(f'{OUT}/s03_geo_gold.csv',index=False); print(r.to_string())
