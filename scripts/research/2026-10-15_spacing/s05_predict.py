"""Run a spacing method on gold-derived inputs. Usage: python s05_predict.py METHOD [NPROC]
Conditions: full (all intra-line spaces removed), partial50 (each space kept p=0.5),
none (gold unchanged -> over-correction check), lspace (20% of lines letter-spaced),
geo (geo_0.15 output as input -> hybrid refinement)
Writes preds_<METHOD>.parquet with per-page prediction and CPU seconds."""
import sys, time, random, re, os
import pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
from common import strip_spaces
OUT='/DATA/police-model/work/research/2026-10-15_spacing'
M=sys.argv[1]; _parts=M.split('+'); BASE=_parts[0]; OPTS=_parts[1:]; NP=int(sys.argv[2]) if len(sys.argv)>2 else 32
_impl=None
def lspace(text,rng):
    out=[]
    for line in text.split('\n'):
        if rng.random()<0.2 and len(line)>4:
            out.append(' '.join(line.replace(' ','')))
        else: out.append(line)
    return '\n'.join(out)
def make_inputs(r):
    rng=random.Random(f"{r['id']}{r['page']}")
    return dict(full=strip_spaces(r['gold']), partial50=strip_spaces(r['gold'],0.5,rng),
                none=r['gold'], lspace=lspace(r['gold'],rng), geo=r['geo_0.15'])
def get_impl():
    global _impl
    if _impl is not None: return _impl
    f=get_base()
    for o in OPTS:
        if o=='prot':
            from common import TermProtector
            tp=TermProtector(open(f'{OUT}/legal_terms.txt').read().split('\n'), min_len=3)
            f=(lambda g: (lambda t: tp(g(t))))(f)
        elif o=='arb':
            from arbiter import Arbiter
            ab=Arbiter.load(f'{OUT}/arbiter_counts.pkl')
            f=(lambda g: (lambda t: ab(g(t))))(f)
    _impl=f
    return _impl
def get_base():
    global _impl
    M=BASE
    if M=='identity': return lambda t: t
    if M.startswith('kiwi'):
        from kiwipiepy import Kiwi
        k=Kiwi(num_workers=0)
        if M=='kiwi_page':        f=lambda t: k.space(t, reset_whitespace=False)
        elif M=='kiwi_lines':     f=lambda t: '\n'.join(k.space(l, reset_whitespace=False) for l in t.split('\n'))
        elif M=='kiwi_lines_reset': f=lambda t: '\n'.join(k.space(l, reset_whitespace=True) for l in t.split('\n'))
        elif M=='kiwi_dict':
            for w in open(f'{OUT}/legal_terms.txt').read().split('\n'):
                if ' ' not in w and len(w)>=3: k.add_user_word(w,'NNP',0.0)
            f=lambda t: k.space(t, reset_whitespace=False)
        elif M=='kiwi_page_tol':
            k.global_config.space_tolerance=2
            f=lambda t: k.space(t, reset_whitespace=False)
        elif M=='kiwi_para':
            # join lines of a page into one stream with newline sentinels kept by mapping
            f=kiwi_para(k)
        return f
    elif M=='pykospacing':
        from pykospacing import Spacing
        s=Spacing()
        _impl=lambda t: '\n'.join(s(l) if l.strip() else l for l in t.split('\n'))
    elif M=='pykospacing_page':
        from pykospacing import Spacing
        s=Spacing(); _impl=lambda t: s(t)
    elif M.startswith('quickspacer'):
        from quickspacer import Spacer
        lv=int(M[-1]); sp=Spacer(level=lv)
        _impl=lambda t: '\n'.join(sp.space([l.replace(' ','') if False else l for l in t.split('\n')]))
    elif M.startswith('soy'):
        from soyspacing.countbase import CountSpace
        m=CountSpace(); m.load_model(f'{OUT}/soyspacing_model.txt', json_format=False)
        def f(t):
            res=[]
            for l in t.split('\n'):
                if not l.strip(): res.append(l); continue
                s,_=m.correct(l.replace(' ',''), force_abs_threshold=0.3, nonspace_threshold=-0.3, space_threshold=0.3, min_count=10)
                res.append(s)
            return '\n'.join(res)
        _impl=f
    elif M=='onnx_roberta':
        from onnx_spacer import OnnxSpacer
        sp=OnnxSpacer(); _impl=lambda t: '\n'.join(sp(l) if l.strip() else l for l in t.split('\n'))
    return _impl
def kiwi_para(k):
    def f(t):
        # page as one string; newline replaced by a protected sentinel char that kiwi treats as punctuation-like
        lines=t.split('\n')
        joined=' '.join(lines)
        out=k.space(joined, reset_whitespace=False)
        return out.replace('  ',' ').replace('  ',' ').replace(' ','\n')
    return f
def run(r):
    f=get_impl(); res=[]
    for cond,inp in make_inputs(r).items():
        t0=time.process_time()
        try: pred=f(inp)
        except Exception as e: pred='__ERR__'+str(e)[:100]
        res.append(dict(id=r['id'],page=r['page'],cond=cond,inp=inp,pred=pred,cpu=time.process_time()-t0,nchar=len(inp)))
    return res
if __name__=='__main__':
    df=pd.read_parquet(f'{OUT}/gold_pages.parquet')
    recs=df.to_dict('records')
    if NP<=1:
        out=[x for r in recs for x in run(r)]
    else:
        with Pool(NP) as p: out=[x for rr in p.map(run,recs,chunksize=2) for x in rr]
    pd.DataFrame(out).to_parquet(f'{OUT}/preds_{M}.parquet'); print('done',M,len(out))
