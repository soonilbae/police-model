"""Step7: compare tiers vs manual labels; weighted precision/recall -> val_sample_labeled.parquet, validation.json"""
import sys, json, pandas as pd, numpy as np
sys.path.insert(0,'/DATA/police-model/scripts/research/2026-10-15_doc_screen')
from s6_labels import LABELS
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
s=pd.read_parquet(f'{OUT}/val_sample_raw.parquet')
r=pd.read_parquet(f'{OUT}/relevance.parquet')
# re-attach CURRENT tiers (in case relevance rules were revised after sampling)
s=s.drop(columns=['tier','tier_reason']).merge(r[['id','tier','tier_reason']],on='id')
s['label']=s.vid.map(LABELS)
pop=r.groupby(['source','bandx','tier_s']).size() if 'tier_s' in r else None
# strata were defined by the tier at sampling time -> keep that as stratum key
s0=pd.read_parquet(f'{OUT}/val_sample_raw.parquet')[['id','tier']].rename(columns={'tier':'tier_s'})
s=s.merge(s0,on='id')
r_s=pd.read_parquet(f'{OUT}/relevance_at_sampling.parquet') if False else None
popn=s.attrs.get('popn')
# population sizes per stratum, using sampling-time tiers stored in val_sample_raw
cnt=json.load(open(f'{OUT}/strata_counts.json'))
s['w']=s.apply(lambda x: cnt[f"{x.source}|{x.bandx}|{x.tier_s}"]/((s.source==x.source)&(s.bandx==x.bandx)&(s.tier_s==x.tier_s)).sum(),axis=1)
s['rel']=s.label.isin(['R','J']).astype(int)
s['pred']=s.tier.isin(['A','B']).astype(int)
s['base']=((s.selected==1)).astype(int)
def pr(df,col):
    tp=(df.w*(df[col]==1)*(df.rel==1)).sum(); fp=(df.w*(df[col]==1)*(df.rel==0)).sum(); fn=(df.w*(df[col]==0)*(df.rel==1)).sum()
    return dict(precision=round(tp/(tp+fp),3) if tp+fp else None, recall=round(tp/(tp+fn),3) if tp+fn else None, est_relevant=int(tp+fn), est_included=int(tp+fp))
res={}
for src in ['kci','doaj','all']:
    d=s if src=='all' else s[s.source==src]
    res[src]={'tiered(A+B)':pr(d,'pred'),'baseline(selected)':pr(d,'base')}
    d2=d.copy(); d2['predA']=(d2.tier=='A').astype(int); res[src]['A_only']=pr(d2,'predA')
    d2['predABC']=d2.tier.isin(['A','B','C']).astype(int); res[src]['A+B+C']=pr(d2,'predABC')
# unweighted confusion tier x label
conf=pd.crosstab([s.source,s.tier],s.label)
band=pd.crosstab([s.source,s.bandx,s.tier],s.label)
s.drop(columns=['first_txt']).to_parquet(f'{OUT}/val_sample_labeled.parquet',index=False)
json.dump(res,open(f'{OUT}/validation.json','w'),indent=1)
print(json.dumps(res,indent=1)); print(conf); print(band.to_string())
# disagreements
for x in s[(s.pred!=s.rel)].itertuples():
    print(f"MISS {x.vid} {x.source} {x.bandx} tier={x.tier}/{x.tier_reason} label={x.label} | {x.category} | {x.title[:70]}")
