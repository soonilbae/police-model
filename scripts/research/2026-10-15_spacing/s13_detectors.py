"""Detector operating characteristics: page-level (needs geometric respacing) and line-level
(needs model after geo) on clean gold pages vs real nospace pages."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
from common import eojeol_len, HG_CHAR
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
g=pd.read_parquet(f'{OUT}/gold_pages.parquet'); d=pd.read_parquet(f'{OUT}/s09_real_pages.parquet')
def ntok(t): return sum(1 for w in t.split() if HG_CHAR.search(w))
def page_flag(t, thr, mintok=30):
    n=ntok(t); return n>=mintok and eojeol_len(t)>thr
for thr in (4.0,4.5,5.0,6.0):
    fg=g.gold.map(lambda t: page_flag(t,thr)).mean()
    real=d[d.txt_default.map(lambda t: ntok(t))>=0]
    fr=d.txt_default.map(lambda t: page_flag(t,thr)).mean()
    kor=d[d.nt_geo>=150]; frk=kor.txt_default.map(lambda t: page_flag(t,thr)).mean()
    fgeo=kor.txt_geo.map(lambda t: page_flag(t,thr)).mean()
    print(f'page thr {thr}: clean-gold flagged {fg:.4f} | real default flagged {fr:.4f} (korean pages {frk:.4f}) | real after geo flagged {fgeo:.4f}')
sys.path.insert(0,'.')
from s09_real_docs import line_flag
for mx in (5.0,6.0,7.0):
    gl=[l for t in g.gold for l in t.split('\n') if l.strip()]; rl=[l for t in d.txt_geo for l in t.split('\n') if l.strip()]
    print(f'line maxlen {mx}: clean-gold lines flagged {sum(line_flag(l,mx) for l in gl)/len(gl):.4f} | real-geo lines flagged {sum(line_flag(l,mx) for l in rl)/len(rl):.4f}')
