"""Step8: fresh holdout sample (after rule revision v2), excluding dev sample ids."""
import pandas as pd, json
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
r=pd.read_parquet(f'{OUT}/relevance.parquet')
dev=set(pd.read_parquet(f'{OUT}/val_sample_raw.parquet').id)
r=r[~r.id.isin(dev)]
m=pd.read_parquet(f'{OUT}/meta.parquet')[['id','title_en','keywords','abstract','abstract_en']]
q=pd.read_parquet(f'{OUT}/quality.parquet')[['id','first_txt']]
parts=[]
for (src,band,t),g in r.groupby(['source','bandx','tier']):
    parts.append(g.sample(min(3 if src=='kci' else 2,len(g)),random_state=42))
s=pd.concat(parts).merge(m,on='id').merge(q,on='id',how='left').sample(frac=1,random_state=3).reset_index(drop=True)
s['vid']=s.index+1000
s.to_parquet(f'{OUT}/holdout_raw.parquet',index=False)
json.dump({f"{a}|{b}|{t}":int(v) for (a,b,t),v in r.groupby(['source','bandx','tier']).size().items()},open(f'{OUT}/holdout_strata_counts.json','w'))
with open(f'{OUT}/holdout_blind.txt','w') as f:
    for x in s.itertuples():
        ab=(x.abstract or '')[:260]
        if len(ab)<80: ab=(x.abstract_en or '')[:260] or ('[FP] '+str(x.first_txt or '')[:260].replace('\n',' '))
        f.write(f"#{x.vid} [{x.source}] {x.category} | {x.journal} | {x.title[:110]} / {x.title_en[:80]}\nKW: {x.keywords[:90]}\nAB: {ab}\n\n")
print(len(s))
