"""016·151 MRC 품질(전수). 사용: q_mrc.py <dataset_dir> <key>"""
import sys, os, re, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
ddir, KEY = sys.argv[1:3]
files = sorted(f for f in os.listdir(ddir) if f.endswith('.json'))
Q = collections.defaultdict(list)
docs = {}
for fn in files:
    m = re.match(r'^(TL|VL)_(.+)\.json$', fn); sp = 'Training' if m.group(1) == 'TL' else 'Validation'; typ = m.group(2)
    d = load_json(os.path.join(ddir, fn))
    for doc in d.get('data', []):
        did = doc.get('doc_id'); docs[did] = (doc.get('doc_title') or '', doc.get('doc_source') or '', str((doc.get('doc_class') or {}).get('code') or (doc.get('doc_class') or {}).get('class') or ''))
        for p in doc.get('paragraphs', []):
            ctx = p.get('context') or ''
            full = ctx + ''.join((t.get('table') or '') for t in (p.get('tbs') or []))
            for q in p.get('qas') or []:
                a = q.get('answer') if 'answer' in q else q.get('answers')
                if isinstance(a, list): a = a[0] if a else {}
                a = a or {}
                Q[typ].append(dict(split=sp, did=did, cid=p.get('context_id'), ctx=full, q=q.get('question') or '', a=a.get('text') or '', st=a.get('answer_start'),
                                   ops=a.get('options'), clue=a.get('clue_text'), imp=q.get('is_impossible'), qid=q.get('question_id')))
out = {'key': KEY, 'types': {}}
allrv = []
for typ, R in Q.items():
    o = {'qas': len(R)}; N = len(R)
    qov = [answer_token_coverage(r['q'], r['ctx']) for r in R]
    o['question_tokens_in_context'] = dist(qov); o['question_tokens_all_in_context'] = frac(sum(1 for x in qov if x == 1.0), N)
    al = [len(r['a']) for r in R]; o['answer_len'] = dist(al); o['answer_le5'] = frac(le(al, 5), N); o['answer_ge100'] = frac(ge(al, 100), N)
    o['answer_in_question'] = frac(sum(1 for r in R if r['a'] and r['a'] not in ('Yes', 'No') and answer_in_question(r['q'], r['a'])), N)
    fl = [ctx_flags(r['q']) for r in R]
    o['ctx_rule_hits'] = {k: frac(sum(1 for f in fl if k in f), N) for k in CTX_RULES}
    o['closed_book_lenient_rule'] = frac(sum(1 for r in R if closed_book_ok(r['q'])), N)
    o['doc_specific_question'] = frac(sum(1 for r in R if re.search(r'(이 문서|위 문서|본 문서|이 글|위 글|위 표|이 표|해당 문서|이 보고서|본 보고서|이번|올해|지난해|금년|작년|이 사업|본 사업|해당 사업)', r['q'])), N)
    o['exact_dup'] = exact_dups([r['q'] for r in R])
    g = collections.defaultdict(set)
    for r in R: g[norm_q(r['q'])].add(norm_q(r['a']))
    o['dup_question_different_answer_groups'] = sum(1 for v in g.values() if len(v) > 1)
    # 같은 문맥 안 질문 쌍 근접(패러프레이즈) 비율
    byc = collections.defaultdict(list)
    for r in R: byc[r['cid']].append(r)
    pairs = sim = 0
    for v in byc.values():
        if len(v) == 2:
            pairs += 1; sim += jaccard(char_ngrams(v[0]['q']), char_ngrams(v[1]['q'])) >= 0.5 or norm_q(v[0]['a']) == norm_q(v[1]['a'])
    o['context_pairs'] = pairs; o['context_pair_same_answer_or_similar_q'] = frac(sim, pairs)
    S = strat_sample(R, key=lambda r: r['split'], k=500)
    o['near_dup'] = near_dups([r['q'] for r in R], [R.index(r) for r in S])
    if typ in ('text_entailment',):
        c = collections.Counter(r['a'] for r in R); o['label'] = c.most_common(); o['majority_class_rate'] = round(100 * c.most_common(1)[0][1] / N, 1)
        o['clue_tokens_in_question'] = dist([answer_token_coverage(r['clue'] or '', r['q']) for r in R[::10]])
        neg = [r for r in R if re.search(r'(않|아니|없|못)', r['q'])]
        o['negation_in_question'] = frac(len(neg), N); o['negation_question_label'] = collections.Counter(r['a'] for r in neg).most_common()
    if typ == 'multiple_choice':
        pos = collections.Counter(); longest = 0; ok = 0; inctx = collections.Counter(); n4 = 0
        for r in R:
            ops = r['ops'] or []
            if r['a'] in ops:
                i = ops.index(r['a']); pos[i] += 1; ok += 1
                lb = longest_option_is_answer(ops, i); longest += bool(lb)
                for j, op in enumerate(ops):
                    inctx['answer' if j == i else 'distractor'] += (op in r['ctx'])
                n4 += 1
        o['answer_position'] = sorted(pos.items()); o['answer_is_unique_longest'] = frac(longest, ok)
        o['answer_option_verbatim_in_context'] = frac(inctx['answer'], n4); o['distractor_verbatim_in_context'] = frac(inctx['distractor'], 3 * n4)
        o['chance_if_shuffled_pct'] = 25.0
    if typ == 'unanswerable':
        o['plausible_answer_in_context'] = frac(sum(1 for r in R if r['a'] and r['a'] in r['ctx']), N)
    if typ in ('text_entailment', 'multiple_choice'):
        o['clue_present'] = frac(sum(1 for r in R if r['clue']), N)
    # 도메인(문서 단위)
    dids = set(r['did'] for r in R)
    o['docs'] = len(dids)
    o['police_kw_docs_title'] = frac(sum(1 for d in dids if POLICE_KW.search(docs[d][0])), len(dids))
    o['police_kw_docs_title_or_source'] = frac(sum(1 for d in dids if POLICE_KW.search(docs[d][0] + ' ' + docs[d][1])), len(dids))
    o['police_kw_qas_question_or_context'] = frac(sum(1 for r in R if POLICE_KW.search(r['q'])), N)
    o['police_source_top'] = collections.Counter(docs[d][1] for d in dids if re.search(r'(경찰|소방|행정안전|안전행정|국민안전|재난|법무|검찰|해양경찰)', docs[d][1])).most_common(12)
    # 검토 후보
    for r in S: r['_typ'] = typ
    if typ == 'unanswerable': fl_ = [r for r in S if answer_token_coverage(r['q'], r['ctx']) == 1.0]
    elif typ == 'text_entailment': fl_ = [r for r in S if r['a'] == 'Yes' and r['clue'] and (answer_token_coverage(r['q'], r['clue']) or 0) < 0.5]
    elif typ == 'multiple_choice': fl_ = [r for r in S if r['ops'] and r['a'] in r['ops'] and longest_option_is_answer(r['ops'], r['ops'].index(r['a']))]
    else: fl_ = [r for r in S if len(r['a']) >= 60 or answer_in_question(r['q'], r['a'])]
    allrv.append((typ, S, fl_))
    out['types'][typ] = o; print(typ, N, flush=True)
# 원천 전체 도메인
od = {}
od['docs'] = len(docs)
od['police_kw_title'] = frac(sum(1 for t, s, c in docs.values() if POLICE_KW.search(t)), len(docs))
od['police_kw_title_or_source'] = frac(sum(1 for t, s, c in docs.values() if POLICE_KW.search(t + ' ' + s)), len(docs))
od['police_agency_source'] = frac(sum(1 for t, s, c in docs.values() if re.search(r'(경찰|해양경찰)', s)), len(docs))
od['safety_agency_source'] = frac(sum(1 for t, s, c in docs.values() if re.search(r'(경찰|소방|행정안전|안전행정|국민안전|재난|법무|검찰)', s)), len(docs))
od['source_top'] = collections.Counter(s for t, s, c in docs.values()).most_common(20)
od['class_top'] = collections.Counter(c for t, s, c in docs.values()).most_common(15)
od['police_title_examples'] = [t for t, s, c in list(docs.values()) if POLICE_KW.search(t)][:15]
out['domain'] = od
# 검토 20건: 유형별로 고르게(임의 14 + 규칙 6)
r_ = random.Random(SEED + 7); rv = []
types = list(Q)
rand_alloc = {t: 14 // len(types) + (1 if i < 14 % len(types) else 0) for i, t in enumerate(types)}
flag_alloc = {t: 6 // len(types) + (1 if i < 6 % len(types) else 0) for i, t in enumerate(types)}
def show(r):
    ctx = r['ctx']; st = r['st'] if isinstance(r['st'], int) else (ctx.find(r['clue']) if r['clue'] else ctx.find(r['a']))
    w = ctx[max(0, (st or 0) - 350): (st or 0) + 450] if st and st >= 0 else ctx[:800]
    return w
for typ, S, fl_ in allrv:
    a = r_.sample(S, min(rand_alloc[typ], len(S))); ids = {id(x) for x in a}
    b = r_.sample([x for x in fl_ if id(x) not in ids], min(flag_alloc[typ], len([x for x in fl_ if id(x) not in ids])))
    for pick, rr in [('random', x) for x in a] + [('flagged', x) for x in b]:
        rv.append({'source': f'{KEY}', 'type': typ, 'pick': pick, 'qid': rr['qid'], 'split': rr['split'], 'doc_title': docs[rr['did']][0], 'doc_source': docs[rr['did']][1],
                   'question': rr['q'], 'answer': rr['a'], 'options': rr['ops'], 'is_impossible': rr['imp'], 'clue_text': cut(rr['clue'], 400), 'context_window': cut(show(rr), 900),
                   'metrics': {'q_in_ctx': answer_token_coverage(rr['q'], rr['ctx']), 'ctx': ctx_flags(rr['q'])}})
write_review(KEY, rv)
write_part(KEY, out); print('done')
