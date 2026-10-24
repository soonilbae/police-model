"""AI Hub RAG(초거대AI) 프로파일. 사용: p_rag.py <dataset_dir> <outdir> [workers]"""
import sys, os, re, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from multiprocessing import Pool
POL = re.compile(r'(경찰|수사|범죄|형사|피의자|검거|112|치안|교통사고|음주운전|체포)')
def eoj_overlap(a, ctx):
    ws = [w for w in re.findall(r'[가-힣A-Za-z0-9]{2,}', a)]
    if not ws: return None
    return round(sum(1 for w in ws if w in ctx) / len(ws), 2)
def one(path):
    fn = os.path.basename(path)
    d = load_json(path)
    r = dict(file=fn, docs=0, chunks=0, qas=0, schema_doc=Schema(), schema_chunk=Schema(), schema_qa=Schema(), qa_per_chunk=collections.Counter(),
             qlen=Dist(), alen=Dist(), clen=Dist(), inst=collections.Counter(), ccl=collections.Counter(), cat=collections.Counter(), src=collections.Counter(),
             overlap=Dist(), pol_q=0, dupq=collections.Counter(), docfile=set(), res=[])
    rng = random.Random(hash(fn) & 0xffffffff)
    for doc in d:
        r['docs'] += 1; r['schema_doc'].add({k: v for k, v in doc.items() if k != 'contents'})
        r['inst'][doc.get('data_institution')] += 1; r['ccl'][doc.get('data_ccl')] += 1
        c = doc.get('data_category') or {}; r['cat'][f"{c.get('main')}/{c.get('middle')}"] += 1
        r['src'][(doc.get('data_file') or '').split('/')[0]] += 1
        for ch in doc.get('contents') or []:
            r['chunks'] += 1; r['schema_chunk'].add({k: v for k, v in ch.items() if k != 'QA'})
            t = ch.get('text') or ''; r['clen'].add(len(t)); qas = ch.get('QA') or []; r['qa_per_chunk'][len(qas)] += 1
            for i, qa in enumerate(qas):
                r['qas'] += 1; r['schema_qa'].add(qa)
                q, a = qa.get('question') or '', qa.get('answer') or ''
                r['qlen'].add(len(q)); r['alen'].add(len(a)); r['dupq'][h8(q)] += 1
                if POL.search(q): r['pol_q'] += 1
                if r['qas'] % 20 == 0: r['overlap'].add(eoj_overlap(a, t))
            if rng.random() < 0.002 and len(r['res']) < 3:
                r['res'].append({'_file': fn, 'doc': {k: v for k, v in doc.items() if k != 'contents'}, 'chunk': trunc(ch, 2500), '_chunks_in_doc': len(doc.get('contents') or [])})
    r['dupq'] = dict(r['dupq'])
    return r
if __name__ == '__main__':
    ddir, outdir = sys.argv[1:3]; nw = int(sys.argv[3]) if len(sys.argv) > 3 else 16
    files = sorted(os.path.join(ddir, f) for f in os.listdir(ddir) if f.endswith('.json'))
    groups = {'rag_SL': 'SL', 'rag_WL': 'WL'}
    agg = {g: None for g in groups}
    allq = collections.Counter()
    res = []
    with Pool(nw) as pool:
        for r in pool.imap_unordered(one, files):
            g = 'rag_SL' if r['file'].startswith('SL') else 'rag_WL'
            a = agg[g]
            if a is None: agg[g] = a = dict(files=0, docs=0, chunks=0, qas=0, schema_doc=Schema(), schema_chunk=Schema(), schema_qa=Schema(), qa_per_chunk=collections.Counter(),
                                          qlen=Dist(), alen=Dist(), clen=Dist(), inst=collections.Counter(), ccl=collections.Counter(), cat=collections.Counter(), src=collections.Counter(),
                                          overlap=Dist(), pol_q=0, dupq_extra=0, res=[])
            a['files'] += 1
            for k in ('docs', 'chunks', 'qas', 'pol_q'): a[k] += r[k]
            for k in ('qa_per_chunk', 'inst', 'ccl', 'cat', 'src'): a[k].update(r[k])
            for k in ('qlen', 'alen', 'clen', 'overlap'): a[k].v.extend(r[k].v)
            for k in ('schema_doc', 'schema_chunk', 'schema_qa'):
                a[k].n += r[k].n
                for p, c in r[k].c.items(): a[k].c[p].update(c)
            allq.update(r['dupq']); a['res'].extend(r['res'])
            print('.', end='', flush=True)
    out = {'dir': ddir, 'files': len(files), 'subs': {}}
    samples = {}
    rr = random.Random(SEED)
    for g, a in agg.items():
        o = {}
        for k, v in a.items():
            if k == 'res': continue
            if isinstance(v, collections.Counter): o[k] = top(v, 30)
            elif hasattr(v, 'out'): o[k] = v.out()
            else: o[k] = v
        o['records'] = a['qas']
        out['subs'][g] = o
        samples[g] = rr.sample(a['res'], min(5, len(a['res'])))
    out['dup_question_extra_all'] = sum(v - 1 for v in allq.values() if v > 1)
    write_part(outdir, 'rag', out, samples)
    print('\ndone', {g: (o['docs'], o['chunks'], o['qas']) for g, o in out['subs'].items()})
