"""Step5: stratified validation sample (blind to tier) -> val_sample.parquet + val_blind.txt"""
import pandas as pd, numpy as np
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
r=pd.read_parquet(f'{OUT}/relevance.parquet')
m=pd.read_parquet(f'{OUT}/meta.parquet')[['id','title_en','keywords','abstract','abstract_en']]
q=pd.read_parquet(f'{OUT}/quality.parquet')[['id','first_txt']]
parts=[]
for (src,band,t),g in r.groupby(['source','bandx','tier']):
    n = 8 if src=='kci' else 5
    if src=='kci' and band in ('6-10','3-6') and t in ('B','C'): n = 12
    parts.append(g.sample(min(n,len(g)),random_state=20261015))
s=pd.concat(parts).merge(m,on='id').merge(q,on='id',how='left')
s=s.sample(frac=1,random_state=7).reset_index(drop=True); s['vid']=s.index
s.to_parquet(f'{OUT}/val_sample_raw.parquet',index=False)
with open(f'{OUT}/val_blind.txt','w') as f:
    for x in s.itertuples():
        ab=(x.abstract or '')[:280]
        if len(ab)<80: ab=(x.abstract_en or '')[:280] or ('[FP] '+str(x.first_txt or '')[:280].replace('\n',' '))
        f.write(f"#{x.vid} [{x.source}] {x.category} | {x.journal} | {x.title} / {x.title_en[:100]}\nKW: {x.keywords[:100]}\nAB: {ab}\n\n")
print(len(s), s.groupby(['source']).size().to_dict())
