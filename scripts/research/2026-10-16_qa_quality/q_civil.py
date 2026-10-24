"""민사법 LLM QA·요약 품질. 사용: q_civil.py <dataset_dir> <split_ms.json>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
ddir, smap_p = sys.argv[1:3]
smap = load_json(smap_p)
AK = {'판결문': 'prec', '심결례': 'decision', '유권해석': 'interp', '법령': 'law'}
TK = {'질의응답': 'qa', '요약': 'sum'}
pat = re.compile(r'^민사법_(판결문|심결례|유권해석|법령)_(질의응답|요약)_(\d+)\.json$')
recs = collections.defaultdict(list)
for fn in sorted(os.listdir(ddir)):
    m = pat.match(fn)
    if not m: continue
    k = f'civil_{AK[m.group(1)]}_{TK[m.group(2)]}'
    recs[k].append((fn, smap.get(fn, ['?'])[0]))
def best_window(ans, passage, w=600):
    if not passage: return None
    A = re.sub(r'\s', '', ans); g = {A[i:i + 4] for i in range(len(A) - 3)}
    best, bi = -1, 0
    for i in range(0, max(1, len(passage) - w // 2), w // 3):
        ch = re.sub(r'\s', '', passage[i:i + w]); s = sum(1 for x in g if x in ch)
        if s > best: best, bi = s, i
    return passage[bi:bi + w]
out = {'subs': {}}
for sub, L in recs.items():
    isqa = sub.endswith('_qa')
    # 라벨 전수(질문·답만), 원문 대조는 표본
    R = []
    for fn, sp in L:
        d = load_json(os.path.join(ddir, fn)); info, t = d.get('info', {}), d.get('taskinfo', {})
        R.append(dict(fn=fn, split=sp, q=t.get('input'), a=t.get('output') or '', ic=t.get('instruction_case'), instr=t.get('instruction'),
                      casetype=info.get('casetype'), dtype=info.get('document_type'), result=info.get('result'), statute=info.get('statute_name'),
                      casenames=info.get('casenames')))
    o = {'records': len(R)}; A = [r['a'] for r in R]; alen = [len(a) for a in A]
    o['answer_len'] = dist(alen); o['answer_le5'] = frac(le(alen, 5), len(R)); o['answer_ge1000'] = frac(ge(alen, 1000), len(R))
    o['instruction_case'] = collections.Counter(r['ic'] for r in R).most_common()
    o['casetype'] = collections.Counter(r['casetype'] for r in R).most_common()
    o['document_type'] = collections.Counter(r['dtype'] for r in R).most_common(8)
    o['result'] = collections.Counter(r['result'] for r in R).most_common()
    if isqa:
        Q = [r['q'] or '' for r in R]; fl = [ctx_flags(q) for q in Q]
        o['ctx_rule_hits'] = {k: frac(sum(1 for f in fl if k in f), len(R)) for k in CTX_RULES}
        o['ctx_any'] = frac(sum(1 for f in fl if f), len(R))
        o['closed_book_lenient'] = frac(sum(1 for q in Q if closed_book_ok(q)), len(R))
        o['closed_book_strict'] = frac(sum(1 for q in Q if closed_book_ok(q, True)), len(R))
        er = [echo_ratio(q, a) for q, a in zip(Q, A)]; o['echo_ratio'] = dist(er); o['echo_ge_0.8'] = frac(ge(er, 0.8), len(R))
        o['exact_dup'] = exact_dups(Q); o['exact_dup_qa'] = exact_dups([q + '||' + a for q, a in zip(Q, A)])
        o['answer_polarity_start'] = collections.Counter(polarity_start(a) for a in A).most_common()
    S = strat_sample(R, key=lambda r: (r['split'], r['ic']), k=500)
    cov, c4, ent, qcov = [], [], [], []
    for r in S:
        d = load_json(os.path.join(ddir, r['fn'])); sen = d['taskinfo'].get('sentences')
        T = '\n'.join(sen) if isinstance(sen, list) else (sen or '')
        r['_src'] = T; r['_c4'] = char4_overlap(r['a'], T); r['_cov'] = answer_token_coverage(r['a'], T); r['_ent'] = entity_grounding(r['a'], T)
        cov.append(r['_cov']); c4.append(r['_c4']); ent.append(r['_ent'])
        if isqa: r['_qcov'] = answer_token_coverage(r['q'] or '', T); qcov.append(r['_qcov'])
    o['grounding'] = {'scope': f'stratified sample {len(S)} (split×instruction_case)', 'answer_token_coverage': dist(cov), 'answer_char4_overlap': dist(c4),
                      'char4_lt_0.3': frac(sum(1 for x in c4 if x is not None and x < 0.3), len(c4)), 'char4_lt_0.5': frac(sum(1 for x in c4 if x is not None and x < 0.5), len(c4)),
                      'entity_grounding': dist(ent), 'entity_all_found': frac(sum(1 for x in ent if x == 1.0), sum(1 for x in ent if x is not None)),
                      'question_token_coverage': dist(qcov) if qcov else None}
    gb = collections.defaultdict(list)
    for r in S: gb[r['ic']].append(r['_c4'])
    o['grounding_by_instruction_case'] = {k: dist(v) for k, v in gb.items()}
    if isqa: o['near_dup'] = near_dups([r['q'] or '' for r in R], [R.index(r) for r in S])
    flagged = [r for r in S if (r['_c4'] or 0) < 0.4]
    rv = []
    for pick, r in pick_review(S, flagged):
        rv.append({'source': sub, 'pick': pick, 'file': r['fn'], 'split': r['split'], 'meta': {'instruction_case': r['ic'], 'casetype': r['casetype'], 'document_type': r['dtype'], 'statute': r['statute'], 'casenames': r['casenames']},
                   'instruction': r['instr'], 'question': r['q'], 'answer': r['a'], 'metrics': {'ctx': ctx_flags(r['q'] or ''), 'char4': r['_c4'], 'qcov': r.get('_qcov')},
                   'evidence': cut(best_window(r['a'], r['_src']), 900)})
    write_review(sub, rv); out['subs'][sub] = o; print(sub, len(R), flush=True)
write_part('civil', out)
