"""Build GOLD-by-construction set from correctly-spaced KCI PDFs.
200 docs (100 Acrobat/other producers, 100 Hancom/Haansoft/ezPDF — the producers that dominate
nospace docs), 2 body pages each. For every page store:
  gold      : default get_text, intra-line spaces normalised
  geo_<r>   : rawdict re-extraction with space glyphs DROPPED and gap threshold r*size
"""
import json, random, re
from multiprocessing import Pool
import pandas as pd, pymupdf
from common import geom_page, default_page, norm_line_spaces, toklen
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
RATIOS=[0.05,0.10,0.15,0.20,0.25,0.30,0.40]
WS=re.compile(r'\s+')
def prod_of(path):
    try: return (pymupdf.open(path).metadata.get('producer') or '')
    except Exception: return 'ERR'
def run(a):
    id_,path=a; rows=[]
    try:
        d=pymupdf.open(path); n=d.page_count
        cand=list(range(2,max(3,n-2)))
        random.Random(id_).shuffle(cand)
        for i in cand[:2]:
            if i>=n: continue
            pg=d[i]; raw=pg.get_text('rawdict')
            gold=norm_line_spaces(default_page(pg))
            if len(WS.sub('',gold))<300: continue
            r=dict(id=id_,page=i,gold=gold)
            for x in RATIOS: r[f'geo_{x:.2f}']=norm_line_spaces(geom_page(pg,ratio=x,keep_space_glyphs=False,rawdict=raw))
            rows.append(r)
    except Exception as e:
        pass
    return rows
if __name__=='__main__':
    q=pd.read_parquet(f'{OUT}/kci_ko_index.parquet')
    ok=q[(q.qflags=='')&q.toklen.between(2.6,3.4)&(q.pages>=6)].sample(1500,random_state=11)
    with Pool(100) as p: prods=p.map(prod_of,ok.path)
    ok['producer']=prods
    hk=ok.producer.str.contains('Hancom|Haansoft|ezPDF',case=False)
    sel=pd.concat([ok[hk].head(100),ok[~hk&(ok.producer!='ERR')].head(100)])
    sel['pgroup']=['hwp_family']*min(100,hk.sum())+['other']*100
    sel[['id','path','producer','pgroup','toklen']].to_parquet(f'{OUT}/gold_docs.parquet')
    with Pool(100) as p: res=p.map(run,[(r.id,r.path) for r in sel.itertuples()])
    rows=[x for r in res for x in r]
    df=pd.DataFrame(rows).merge(sel[['id','pgroup','producer']],on='id')
    df.to_parquet(f'{OUT}/gold_pages.parquet')
    print(len(sel),'docs',len(df),'pages', df.gold.str.len().sum(),'chars'); print(df.pgroup.value_counts())
