"""Dump 20 random Korean pages from s09 for manual (agent) inspection: geo excerpt + geo/qs disagreements."""
import sys, os, random
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
from common import boundaries
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
d=pd.read_parquet(f'{OUT}/s09_real_pages.parquet'); k=d[d.nt_geo>=150].sample(20,random_state=20261015)
lines=[]
for r in k.itertuples():
    gc,gs,gn=boundaries(r.txt_geo); qc,qs_,qn=boundaries(r.txt_qs); s=''.join(gc)
    body=[l for l in r.txt_geo.split('\n') if len(l)>25]
    ex=' / '.join(body[3:7])[:300]
    diffs=[]
    if gc==qc:
        for i in sorted((gs^qs_)-gn):
            diffs.append(('+' if i in qs_ else '-')+s[max(0,i-4):i]+'|'+s[i:i+4])
    lines.append(f'### {r.id} p{r.page} el_geo={r.el_geo:.2f} agree={r.agree_geo_qs:.3f} ndiff={len(diffs)}\nGEO: {ex}\nQS-vs-GEO (+qs adds space, -qs removes): {" ".join(diffs[:25])}\n')
open(f'{OUT}/s10_manual_sample.txt','w').write('\n'.join(lines)); print('\n'.join(lines))
