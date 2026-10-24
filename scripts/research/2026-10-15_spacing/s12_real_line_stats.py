"""Real-doc line phenomena on s09 geo text: letter-spaced lines (v1 rule) and line-end joins
(share of hangul-hangul line ends that the qs3 seam model says are mid-word)."""
import os, sys, re, random
os.environ['TF_CPP_MIN_LOG_LEVEL']='3'; os.environ['CUDA_VISIBLE_DEVICES']=''
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
from common import HG_CHAR
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
d=pd.read_parquet(f'{OUT}/s09_real_pages.parquet'); d=d[d.nt_geo>=150]
g=pd.read_parquet(f'{OUT}/gold_pages.parquet')
def is_ls(l):
    t=l.strip().split(' '); return len(t)>=3 and all(len(x)==1 for x in t) and HG_CHAR.search(l)
for name,ser in (('real_geo',d.txt_geo),('gold',g.gold)):
    lines=[l for t in ser for l in t.split('\n') if l.strip()]
    ls=[l for l in lines if is_ls(l)]
    print(name,'lines',len(lines),'letter-spaced',len(ls),'per1k',round(len(ls)/len(lines)*1000,2),ls[:12])
from quickspacer import Spacer
sp=Spacer(level=3); rng=random.Random(1); seams=[]
for t in d.txt_geo.sample(300,random_state=1):
    L=[l for l in t.split('\n') if l.strip()]
    for a,b in zip(L,L[1:]):
        if len(a)>15 and len(b)>15 and '가'<=a.rstrip()[-1]<='힣' and '가'<=b.lstrip()[0]<='힣': seams.append((a.rstrip(),b.lstrip()))
inp=[a[-20:]+b[:20] for a,b in seams]; out=sp.space(inp)
def seam_space(o,n):
    c=0
    for i,ch in enumerate(o):
        if ch!=' ':
            if c==n: return o[i-1]==' '
            c+=1
    return False
res=[seam_space(o,len(a[-20:].replace(' ',''))) for o,(a,b) in zip(out,seams)]
print('hangul-hangul seams',len(res),'model says word boundary',round(sum(res)/len(res),3),'mid-word',round(1-sum(res)/len(res),3))
ex=[(a[-8:],b[:8],r) for (a,b),r in zip(seams[:15],res[:15])]; print(ex)
