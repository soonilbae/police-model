"""Step9: evaluate v2 tiers on the holdout sample (weighted by stratum size)."""
import sys, json, pandas as pd
sys.path.insert(0,'/DATA/police-model/scripts/research/2026-10-15_doc_screen')
from s6_labels import HOLDOUT
OUT='/DATA/police-model/work/research/2026-10-15_doc_screen/kci'
s=pd.read_parquet(f'{OUT}/holdout_raw.parquet'); cnt=json.load(open(f'{OUT}/holdout_strata_counts.json'))
s['label']=s.vid.map(HOLDOUT); s['rel']=s.label.isin(['R','J']).astype(int)
g=s.groupby(['source','bandx','tier']).size()
s['w']=s.apply(lambda x: cnt[f"{x.source}|{x.bandx}|{x.tier}"]/g[(x.source,x.bandx,x.tier)],axis=1)
def pr(d,mask):
    tp=(d.w*mask*d.rel).sum(); fp=(d.w*mask*(1-d.rel)).sum(); fn=(d.w*(1-mask)*d.rel).sum()
    return dict(precision=round(tp/(tp+fp),3), recall=round(tp/(tp+fn),3), n=len(d))
res={}
for src in ['kci','doaj','all']:
    d=s if src=='all' else s[s.source==src]
    res[src]={'A+B':pr(d,d.tier.isin(['A','B']).astype(int)),'A':pr(d,(d.tier=='A').astype(int)),'baseline_selected':pr(d,(d.selected==1).astype(int)),'A+B+C':pr(d,d.tier.isin(['A','B','C']).astype(int))}
print(json.dumps(res,indent=1)); print(pd.crosstab([s.source,s.tier],s.label))
s.drop(columns=['first_txt']).to_parquet(f'{OUT}/holdout_labeled.parquet',index=False)
json.dump(res,open(f'{OUT}/validation_holdout.json','w'),indent=1)
for x in s[(s.tier.isin(['A','B']).astype(int)!=s.rel)].itertuples(): print('MISS',x.vid,x.source,x.bandx,x.tier,x.tier_reason,x.label,x.title[:60])
