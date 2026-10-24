"""Check that geometric re-extraction keeps the same non-space char sequence as get_text()
(order preservation), on normal + nospace KCI docs. Also collect producer stats."""
import sys, json, re
from multiprocessing import Pool
import pandas as pd, pymupdf
from common import geom_page, default_page, toklen
WS=re.compile(r"\s+")
def run(a):
    id_,path=a
    try:
        d=pymupdf.open(path)
        prod=(d.metadata.get('producer') or '')[:40]
        n=d.page_count; res=[]
        for i in range(n):
            pg=d[i]; raw=pg.get_text('rawdict')
            a_=default_page(pg); b=geom_page(pg,rawdict=raw)
            sa=WS.sub('',a_); sb=WS.sub('',b)
            res.append((sa==sb, len(sa), toklen(a_), toklen(b)))
        eq=sum(r[0] for r in res); 
        return dict(id=id_,producer=prod,pages=n,pages_eq=eq,chars=sum(r[1] for r in res),
                    tl_def=toklen_mean(res,2),tl_geo=toklen_mean(res,3))
    except Exception as e:
        return dict(id=id_,err=str(e)[:80])
def toklen_mean(res,k):
    w=[r[1] for r in res]; return sum(r[k]*r[1] for r in res)/max(sum(w),1)
if __name__=='__main__':
    q=pd.read_parquet('/DATA/police-model/work/research/2026-10-15_spacing/kci_ko_index.parquet')
    ns=q[q.qflags.str.contains('nospace')].sample(300,random_state=7)
    ok=q[(q.qflags=='')&q.toklen.between(2.6,3.4)].sample(300,random_state=7)
    args=[(r.id,r.path) for r in pd.concat([ns,ok]).itertuples()]
    with Pool(100) as p: out=p.map(run,args,chunksize=1)
    df=pd.DataFrame(out); df['grp']=['nospace']*300+['normal']*300
    df.to_parquet('/DATA/police-model/work/research/2026-10-15_spacing/s01_order_check.parquet')
    df['all_eq']=df.pages_eq==df.pages
    print(df.groupby('grp')[['all_eq','tl_def','tl_geo']].mean())
    print(df[df.grp=='nospace'].producer.str.split(' ').str[0].value_counts().head(12))
    print(df[df.grp=='normal'].producer.str.split(' ').str[0].value_counts().head(12))
