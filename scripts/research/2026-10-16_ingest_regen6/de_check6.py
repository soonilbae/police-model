"""판 6 산출 전수 점검 — 016 원천 문단 수지(문항 없는 문단), 016·115 qa 오프셋(스팬·근거) 코드포인트 일치, 표본 저장."""
import json, io, sys, glob, random, unicodedata
from pathlib import Path
from collections import Counter
import zstandard
O = Path('/DATA/police-model/output/ingest')
C = Path('/DATA/police-model/corpus/policecorpus/행정_문서_대상_기계독해_데이터')
W = Path('/DATA/police-model/work/research/2026-10-16_ingest_regen6')
def lines(p):
    with open(p,'rb') as f:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf-8'): yield json.loads(l)
res = {}
# (a) 016 원천 수지
c = Counter(); ctxkeys = set()
for f in sorted(C.glob('*.json')):
    d = json.load(open(f, encoding='utf-8'))
    for doc in d['data']:
        c['data'] += 1
        for para in doc['paragraphs']:
            c['paragraphs'] += 1
            qas = para.get('qas')
            if qas is None: c['para_qas_key_missing'] += 1
            if not qas: c['para_no_qa'] += 1
            c['qas'] += len(qas or [])
            ctxkeys.add((doc.get('doc_id'), str(para.get('context_id'))))
res['m016_source'] = dict(c, distinct_doc_context=len(ctxkeys))
print('016 source', res['m016_source'], file=sys.stderr)
def load_text(name, cid):
    t = {}
    for p in sorted((O/name/cid/'documents').glob('*.zst')):
        for d in lines(p): t[d['id']] = d['text']
    return t
def check_qa(name, cid, tname, tcid, nsamp=4):
    T = load_text(tname, tcid)
    st = Counter(); samp = []; bad = []; rnd = random.Random(6)
    for p in sorted((O/name/cid/'records').glob('*.zst')):
        for r in lines(p):
            st['records'] += 1
            if not r.get('doc_ref'): st['doc_ref_none'] += 1; continue
            did = r['doc_ref']['doc_id']; txt = T.get(did)
            if txt is None: st['doc_missing'] += 1; continue
            if r['triage']['exclude_reason']: st['excluded:'+r['triage']['exclude_reason']] += 1
            for kind, lst in (('span', r['answer']['spans']), ('evid', r['evidence'])):
                for s in lst:
                    if s.get('start') is None: st[kind+'_nooffset'] += 1; continue
                    st[kind+'_offset'] += 1
                    a, b = s['start'], s['end']
                    if not (0 <= a <= b <= len(txt)): st[kind+'_out_of_range'] += 1; bad.append((r['id'],kind,a,b,len(txt))); continue
                    if txt[a:b] == s['text']: st[kind+'_exact'] += 1
                    else:
                        st[kind+'_text_mismatch'] += 1
                        if len(bad) < 20: bad.append((r['id'], kind, s['text'][:60], txt[a:b][:60]))
                    if unicodedata.normalize('NFC', s['text']) != s['text']: st[kind+'_nonNFC'] += 1
            st['meth:'+str(r['metadata'].get('offset_method'))] += 1
            if rnd.random() < 0.00003 * (1 if name.endswith('016-qa') else 4) and len(samp) < nsamp:
                samp.append(r)
    # 표본 문맥
    out = []
    for r in samp:
        txt = T[r['doc_ref']['doc_id']]
        ctx = []
        for s in r['answer']['spans'] + r['evidence']:
            if s.get('start') is not None:
                ctx.append({'span_text': s['text'], 'doc_slice': txt[s['start']:s['end']], 'around': txt[max(0,s['start']-40):s['end']+40]})
        out.append({'rec': r, 'ctx': ctx, 'doc_len': len(txt)})
    return dict(stats=dict(st), bad=bad), out
r16, s16 = check_qa('aihub-mrc016-qa', '29d606d4788c', 'aihub-mrc016-text', '7a47f829093f')
res['m016_qa'] = r16; print('016 qa', r16, file=sys.stderr)
r115, s115 = check_qa('aihub-115-qa', '389a6d0f990c', 'aihub-115-text', '9791ec637bec')
res['p115_qa'] = r115; print('115 qa', r115, file=sys.stderr)
(W/'de_check6.json').write_text(json.dumps(res, ensure_ascii=False, indent=1))
(W/'de_check6_samples.json').write_text(json.dumps({'m016': s16, 'p115': s115}, ensure_ascii=False, indent=1))
