"""Classify model false-positive spaces on clean text (cond=none): noun|noun compound split (style
variant allowed for 전문용어, 한글 맞춤법 제50항) vs other (grammatical error)."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
from kiwipiepy import Kiwi
from common import boundaries
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
k=Kiwi()
for M in ['kiwi_page','quickspacer3','pykospacing']:
    p=pd.read_parquet(f'{OUT}/preds_{M}.parquet'); p=p[p.cond=='none'].head(150)
    c=collections.Counter()
    for r in p.itertuples():
        gc,gs,gn=boundaries(r.inp); pc,ps,pn=boundaries(r.pred)
        fps=ps-gs-gn
        if not fps: continue
        s=''.join(gc)
        # morph boundaries on nospace-indexed string: analyse each gold eojeol
        toks=k.tokenize(r.inp)
        # map char offsets in inp -> nospace index
        idx=[];n=0
        for ch in r.inp:
            idx.append(n)
            if not ch.isspace(): n+=1
        idx.append(n)
        starts={}
        for t in toks:
            starts[idx[t.start]]=t.tag
        ends={}
        for t in toks: ends[idx[t.start+t.len]]=t.tag
        for i in fps:
            a=ends.get(i); b=starts.get(i)
            if a is None or b is None: c['mid-morpheme']+=1
            elif (a.startswith('NN') or a in('XR','SL','SN','XSN')) and (b.startswith('NN') or b in('XR','SL','SN','XPN')): c['noun|noun']+=1
            else: c['other']+=1
    tot=sum(c.values()); print(M, tot, {kk:round(v/tot,3) for kk,v in c.items()})
