"""형사법(HS)·행정법(HJ) LLM QA·SUM 품질. 사용: q_lawllm.py <dataset_dir> <split_map.json> <HS|HJ>"""
import sys, os, re, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
ddir, smap_p, DS = sys.argv[1:4]
csv.field_size_limit(10**9)
smap = load_json(smap_p)
AK = {'B': 'law', 'P': 'prec', 'K': 'decision', 'H': 'interp'}
pat = re.compile(r'^(HS|HJ)_([BPKH])_(\d+)_(QA|SUM)_(\d+)\.json$')
src = os.path.join(ddir, 'source')
srcidx = {}
for d in sorted(os.listdir(src)):
    p = os.path.join(src, d)
    if not os.path.isdir(p): continue
    for f in os.listdir(p):
        m = re.match(r'^(HS|HJ)_([BPKH])_(\d+)\.csv$', f)
        if m: srcidx.setdefault((m.group(2), m.group(3)), os.path.join(p, f))
cache = {}
def rows(kind, did):
    k = (kind, did)
    if k not in cache:
        p = srcidx.get(k)
        if not p: cache[k] = None
        else:
            with open(p, encoding='utf-8-sig', errors='replace', newline='') as f:
                r = list(csv.reader(f))
            cache[k] = r[1:]
        if len(cache) > 6000: cache.pop(next(iter(cache)))
    return cache[k]
def text_of(rs): return '\n'.join(r[-1] for r in rs if r)

def article_text(rs, sm):
    """법령 CSV 에서 smClass 조문(첫 등장, 조문 행부터 다음 조문 행 전까지)."""
    out = []; on = False; found = False
    for r in rs:
        if len(r) < 3: continue
        c = r[-1]; kind = r[-3]
        if kind == '조문' and re.match(r'제\d+조', c):
            if found and on: break
            on = c.startswith(sm + '(') or c.startswith(sm + ' ') or c == sm
            if on: found = True
        if on: out.append(c)
    return '\n'.join(out) if found else None

def best_window(ans, passage, w=600):
    if not passage: return None
    A = re.sub(r'\s', '', ans); g = {A[i:i + 4] for i in range(len(A) - 3)}
    best, bi = -1, 0
    for i in range(0, max(1, len(passage) - w // 2), w // 3):
        ch = re.sub(r'\s', '', passage[i:i + w]); s = sum(1 for x in g if x in ch)
        if s > best: best, bi = s, i
    return passage[bi:bi + w]

recs = collections.defaultdict(list)
for fn in sorted(os.listdir(ddir)):
    m = pat.match(fn)
    if not m: continue
    d = load_json(os.path.join(ddir, fn))
    kind, did, task = m.group(2), m.group(3), m.group(4)
    info, lab = d.get('info', {}), d.get('label', {})
    recs[f'{DS.lower()}_{AK[kind]}_{task.lower()}'].append(dict(fn=fn, kind=kind, did=did, task=task, split=smap.get(fn, ['?'])[0],
        q=lab.get('input'), a=lab.get('output') or '', instr=lab.get('instruction'), sm=info.get('smClass') or '', title=info.get('title'),
        ministry=info.get('ministry'), caseName=info.get('caseName'), caseNum=info.get('caseNum'), courtName=info.get('courtName'),
        caseType=info.get('caseTypeName') or info.get('caseCode'), sentenceType=info.get('sentenceType'), agenda=info.get('agenda'),
        qmin=info.get('questionMinName'), imin=info.get('interpreMinName')))

out = {'dataset': DS, 'subs': {}}
for sub, R in recs.items():
    o = {'records': len(R)}; isqa = R[0]['task'] == 'QA'
    A = [r['a'] for r in R]
    alen = [len(a) for a in A]
    o['answer_len'] = dist(alen); o['answer_le5'] = frac(le(alen, 5), len(R)); o['answer_ge1000'] = frac(ge(alen, 1000), len(R)); o['answer_ge1500'] = frac(ge(alen, 1500), len(R))
    o['empty_answer'] = sum(1 for a in A if not a.strip())
    o['sentenceType'] = collections.Counter(r['sentenceType'] for r in R).most_common()
    if isqa:
        Q = [r['q'] or '' for r in R]
        fl = [ctx_flags(q) for q in Q]
        o['ctx_rule_hits'] = {k: frac(sum(1 for f in fl if k in f), len(R)) for k in CTX_RULES}
        o['ctx_any'] = frac(sum(1 for f in fl if f), len(R))
        o['closed_book_lenient'] = frac(sum(1 for q in Q if closed_book_ok(q)), len(R))
        o['closed_book_strict'] = frac(sum(1 for q in Q if closed_book_ok(q, True)), len(R))
        er = [echo_ratio(q, a) for q, a in zip(Q, A)]
        o['echo_ratio'] = dist(er); o['echo_ge_0.8'] = frac(ge(er, 0.8), len(R))
        nov = [len(novel_tokens(q, a)) for q, a in zip(Q, A)]
        o['novel_tokens_le2'] = frac(le(nov, 2), len(R))
        o['exact_dup'] = exact_dups(Q)
        o['exact_dup_qa'] = exact_dups([q + '||' + a for q, a in zip(Q, A)])
        pol = collections.Counter(polarity_start(a) for a in A); o['answer_polarity_start'] = pol.most_common()
        o['question_yesno_form'] = frac(sum(1 for q in Q if re.search(r'(인가요|입니까|나요|습니까|할 수 있나|는가|ㄴ가)\??\s*$', q) and not re.search(r'(무엇|어떤|어떻게|언제|누구|왜|얼마|몇|어디|무슨)', q)), len(R))
    # 도메인
    if R[0]['kind'] == 'B':
        tc = collections.Counter(r['title'] for r in R)
        o['law_titles_distinct'] = len(tc); o['law_title_top'] = tc.most_common(25)
        o['police_law_records_broad'] = frac(sum(v for t, v in tc.items() if is_police_law(t)), len(R))
        o['police_law_records_core'] = frac(sum(v for t, v in tc.items() if is_core_police_law(t)), len(R))
        o['police_law_titles_core'] = sorted([[t, v] for t, v in tc.items() if is_core_police_law(t)], key=lambda x: -x[1])
        o['police_law_distinct_broad'] = sum(1 for t in tc if is_police_law(t))
        o['ministry_top'] = collections.Counter(r['ministry'] for r in R).most_common(12)
        o['ministry_police'] = frac(sum(1 for r in R if r['ministry'] and '경찰' in r['ministry']), len(R))
        o['title_in_question'] = frac(sum(1 for r in R if r['q'] and r['title'] and r['title'] in r['q']), len(R))
    if R[0]['kind'] == 'P':
        o['caseType'] = collections.Counter(r['caseType'] for r in R).most_common(10)
        o['court_top'] = collections.Counter(r['courtName'] for r in R).most_common(8)
    if R[0]['kind'] == 'H':
        o['question_ministry_top'] = collections.Counter(r['qmin'] for r in R).most_common(12)
        o['question_ministry_police'] = frac(sum(1 for r in R if r['qmin'] and '경찰' in r['qmin']), len(R))
    # 근거성: 원천 CSV 와 대조
    full = R[0]['kind'] == 'B' and isqa
    S = R if full else strat_sample(R, key=lambda r: r['split'], k=500)
    cov, c4, ent, qcov = [], [], [], []
    art_found = 0; art_missing_src = 0; art_c4 = []; art_ent_eq = 0; art_ent_n = 0; mism = []
    for r in S:
        rs = rows(r['kind'], r['did'])
        if rs is None: r['_src'] = None; continue
        T = text_of(rs)
        if full:
            at = article_text(rs, r['sm']); r['_art'] = at
            if at is None: art_missing_src += 0; r['_artc4'] = None
            else:
                art_found += 1; x = char4_overlap(r['a'], at); art_c4.append(x); r['_artc4'] = x
            arts = {re.sub(r'\s', '', m) for m in ART.findall(r['a'])}
            if arts:
                art_ent_n += 1
                if r['sm'] in arts: art_ent_eq += 1
            # 전체 법령 대비
            if len(cov) < 3000 or True:
                pass
        r['_cov'] = answer_token_coverage(r['a'], T); r['_c4'] = char4_overlap(r['a'], T); r['_ent'] = entity_grounding(r['a'], T)
        cov.append(r['_cov']); c4.append(r['_c4']); ent.append(r['_ent'])
        if isqa: qcov.append(answer_token_coverage(r['q'] or '', T))
        r['_src'] = T
    n_src = len(c4)
    o['grounding'] = {'scope': 'full' if full else f'stratified sample {len(S)} (split)', 'with_source': n_src, 'of': len(S),
                      'answer_token_coverage': dist(cov), 'answer_char4_overlap': dist(c4), 'char4_lt_0.3': frac(sum(1 for x in c4 if x is not None and x < 0.3), n_src),
                      'char4_lt_0.5': frac(sum(1 for x in c4 if x is not None and x < 0.5), n_src),
                      'entity_grounding': dist(ent), 'entity_all_found': frac(sum(1 for x in ent if x == 1.0), sum(1 for x in ent if x is not None)),
                      'question_token_coverage': dist(qcov) if qcov else None}
    if full:
        o['article_check'] = {'records_with_source': n_src, 'smClass_article_found_in_law_csv': frac(art_found, n_src),
                              'answer_vs_article_char4': dist(art_c4), 'article_char4_lt_0.3': frac(sum(1 for x in art_c4 if x < 0.3), len(art_c4)),
                              'article_char4_lt_0.5': frac(sum(1 for x in art_c4 if x < 0.5), len(art_c4)),
                              'answer_cites_article': art_ent_n, 'answer_cited_article_eq_smClass': frac(art_ent_eq, art_ent_n)}
        # 조문 불일치 규칙: 조문 찾음 & char4<0.3
        bad = [r for r in S if r.get('_artc4') is not None and r['_artc4'] < 0.3]
        o['article_check']['mismatch_by_split'] = collections.Counter(r['split'] for r in bad).most_common()
    if isqa:
        o['near_dup'] = near_dups([r['q'] or '' for r in R], [R.index(r) for r in (S if not full else strat_sample(R, key=lambda r: r['split'], k=500))])
    # few-shot: 형식 규칙성
    if isqa:
        o['answer_starts_lawname_article_pattern'] = frac(sum(1 for a in A if re.match(r'^\S.{0,40}?제\d+조.{0,30}?(에 따르면|에 의하면|에서는|은|는)', a)), len(R))
        o['answer_contains_ttareumyeon'] = frac(sum(1 for a in A if '따르면' in a[:80]), len(R))
        o['instruction_distinct'] = len(set(r['instr'] for r in R))
    # 검토 묶음
    if full:
        flagged = [r for r in S if r.get('_artc4') is not None and r['_artc4'] < 0.3]
    elif isqa:
        flagged = [r for r in S if r.get('_src') and (r['_c4'] or 0) < 0.4 or ctx_flags(r['q'] or '')]
    else:
        flagged = [r for r in S if r.get('_src') and (r['_c4'] or 0) < 0.4 or len(r['a']) >= 1000]
    pool = [r for r in S]
    rv = []
    for pick, r in pick_review(pool, flagged):
        ev = r.get('_art') if full else best_window(r['a'], r.get('_src'))
        rv.append({'source': sub, 'pick': pick, 'file': r['fn'], 'split': r['split'], 'meta': {k: r[k] for k in ('title', 'sm', 'caseName', 'caseNum', 'courtName', 'agenda', 'qmin') if r.get(k)},
                   'instruction': r['instr'], 'question': r['q'], 'answer': r['a'],
                   'metrics': {'ctx': ctx_flags(r['q'] or ''), 'char4': r.get('_c4'), 'art_char4': r.get('_artc4'), 'echo': echo_ratio(r['q'] or '', r['a']) if r['q'] else None},
                   'evidence': cut(ev, 900), 'src_found': r.get('_src') is not None})
    write_review(sub, rv)
    out['subs'][sub] = o
    print(sub, len(R), flush=True)
write_part(DS.lower(), out)
