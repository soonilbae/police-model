"""Train soyspacing CountSpace on correctly-spaced KCI text (1,500 docs NOT in gold set) — domain model."""
import pandas as pd, pymupdf, sys, os
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
from common import norm_line_spaces
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
def ext(p):
    try:
        d=pymupdf.open(p); return '\n'.join(norm_line_spaces(pg.get_text()) for pg in d)
    except Exception: return ''
if __name__=='__main__':
    q=pd.read_parquet(f'{OUT}/kci_ko_index.parquet'); g=set(pd.read_parquet(f'{OUT}/gold_docs.parquet').id)
    ok=q[(q.qflags=='')&q.toklen.between(2.6,3.4)&~q.id.isin(g)].sample(1500,random_state=99)
    with Pool(100) as p: txt=p.map(ext,ok.path)
    lines=[l for t in txt for l in t.split('\n') if len(l)>=10]
    open(f'{OUT}/soy_train.txt','w').write('\n'.join(lines)); print('lines',len(lines),sum(map(len,lines)))
    from soyspacing.countbase import CountSpace
    m=CountSpace(); m.train(f'{OUT}/soy_train.txt'); m.save_model(f'{OUT}/soyspacing_model.txt', json_format=False); print('saved')
