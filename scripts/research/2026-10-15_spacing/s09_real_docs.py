"""REAL spacing-loss docs: 100 random KCI nospace PDFs, all pages.
Methods per page: default text layer, geo (rawdict gap 0.15), qs3 on default, kiwi on default,
hybrid = geo + qs3 only on lines the line detector flags (still long eojeols after geo).
Proxies: hangul eojeol mean length, vocab-hit rate (share of hangul eojeols attested in the clean
KCI corpus vocabulary), geo-vs-model boundary agreement. Timing per method (CPU s)."""
import os, sys, time, random, re
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL','3'); os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['TF_NUM_INTRAOP_THREADS']='1'; os.environ['TF_NUM_INTEROP_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
import pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
from common import geom_page, default_page, eojeol_len, boundaries, HG_CHAR
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
_m={}
def models():
    if not _m:
        import pymupdf
        from quickspacer import Spacer
        from kiwipiepy import Kiwi
        from arbiter import Arbiter
        _m['qs']=Spacer(level=3); _m['kiwi']=Kiwi(); _m['ab']=Arbiter.load(f'{OUT}/arbiter_counts.pkl')
    return _m
def qs(t):
    lines=t.split('\n'); idx=[i for i,l in enumerate(lines) if l.strip()]
    if idx:
        out=models()['qs'].space([lines[i] for i in idx])
        for i,o in zip(idx,out): lines[i]=o
    return '\n'.join(lines)
def line_flag(l, maxlen=6.0):
    toks=[w for w in l.split() if HG_CHAR.search(w)]
    if not toks: return False
    hg=sum(len(w) for w in toks)
    return hg>=8 and hg/len(toks)>maxlen
def hybrid(t):
    lines=t.split('\n'); idx=[i for i,l in enumerate(lines) if line_flag(l)]
    if idx:
        out=models()['qs'].space([lines[i] for i in idx])
        for i,o in zip(idx,out): lines[i]=models()['ab'](o)
    return '\n'.join(lines), len(idx)
def vocab_rate(t):
    uni=models()['ab'].uni
    toks=[re.sub(r'^[^가-힣]+|[^가-힣]+$','',w) for w in t.split()]
    toks=[w for w in toks if w and HG_CHAR.search(w)]
    # strip trailing punctuation-only; count attested
    return sum(uni.get(w,0)>=2 for w in toks)/max(len(toks),1), len(toks)
def agree(a,b):
    ac,asp,an=boundaries(a); bc,bsp,bn=boundaries(b)
    if ac!=bc: return None
    asp-=an; bsp-=an; tp=len(asp&bsp); return 2*tp/max(len(asp)+len(bsp),1)
def run(a):
    id_,path=a; rows=[]
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    try: d=pymupdf.open(path)
    except Exception: return rows
    prod=(d.metadata.get('producer') or '')[:30]
    for pg in d:
        r=dict(id=id_,page=pg.number,producer=prod)
        t0=time.process_time(); de=default_page(pg); r['t_default']=time.process_time()-t0
        t0=time.process_time(); raw=pg.get_text('rawdict'); ge=geom_page(pg,rawdict=raw); r['t_geo']=time.process_time()-t0
        r['nchar']=len(de)
        if len(de.strip())<50: continue
        t0=time.process_time(); q=qs(de); r['t_qs']=time.process_time()-t0
        t0=time.process_time(); k=models()['kiwi'].space(de); r['t_kiwi']=time.process_time()-t0
        t0=time.process_time(); h,nf=hybrid(ge); r['t_hyb']=time.process_time()-t0; r['hyb_lines']=nf
        r['lines']=ge.count('\n')
        for name,t in (('default',de),('geo',ge),('qs',q),('kiwi',k),('hyb',h)):
            r[f'el_{name}']=eojeol_len(t); r[f'vr_{name}'],r[f'nt_{name}']=vocab_rate(t)
        r['agree_geo_qs']=agree(ge,q); r['agree_geo_kiwi']=agree(ge,k); r['agree_qs_kiwi']=agree(q,k)
        r['txt_default']=de; r['txt_geo']=ge; r['txt_qs']=q; r['txt_hyb']=h
        rows.append(r)
    return rows
if __name__=='__main__':
    q=pd.read_parquet(f'{OUT}/kci_ko_index.parquet')
    ns=q[q.qflags.str.contains('nospace')].sample(100,random_state=2026)
    with Pool(100) as p: res=p.map(run,[(r.id,r.path) for r in ns.itertuples()],chunksize=1)
    df=pd.DataFrame([x for r in res for x in r]); df.to_parquet(f'{OUT}/s09_real_pages.parquet')
    print(len(df),'pages',df.id.nunique(),'docs')
