"""115 쟁점 QA·질의회신 QA 품질(전수). 사용: q_115.py <dataset_dir> <z115.json.prov>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
ddir, prov_p = sys.argv[1:3]
prov = load_json(prov_p)
files = sorted(os.listdir(ddir))
fset = set(files)
def zinfo(fn):
    z = prov.get(fn)
    if not z: return ('?', '?')
    b = os.path.basename(z[0])
    sp = 'Training' if b.startswith('TL_') else 'Validation' if b.startswith('VL_') else 'Other'
    return sp, re.sub(r'^(TL|VL)_\d+\.', '', b).replace('.zip', '')
WS = re.compile(r'\s+')
def nows(s): return WS.sub('', s or '')
issue, other = [], []
for fn in files:
    if fn.startswith('SbL_'): continue
    d = load_json(os.path.join(ddir, fn))
    if fn.startswith('Other_QA_'): other.append((fn, d)); continue
    issue.append((fn, d))
# ---------- 쟁점 QA ----------
o = {}
Q = []; byq = []
cls_ans = collections.defaultdict(collections.Counter)
pass_in = ctxt_in = pass_in_ctxt = 0; n_sbl = 0; rr_n = rr_art_ok = rr_law_ok = 0; rr_tok = 0
sbl_kind = collections.Counter(); split_cls = collections.Counter()
rv_pool = []
for fn, d in issue:
    sp, cl = zinfo(fn); split_cls[(sp, cl)] += 1
    sblp = os.path.join(ddir, 'SbL_' + fn)
    T = None
    if 'SbL_' + fn in fset:
        s = load_json(sblp); n_sbl += 1
        if '판례일련번호' in s:
            sbl_kind['prec'] += 1; T = '\n'.join(str(s.get(k) or '') for k in ('판시사항', '판결요지', '참조조문', '참조판례', '판례내용'))
        else:
            sbl_kind['adjud'] += 1; T = '\n'.join(str(s.get(k) or '') for k in ('재결요지', '주문', '청구취지', '이유'))
    TN = nows(T) if T else None
    sm = (d.get('Summary') or [{}])[0]
    ps, cx = sm.get('summ_pass') or '', sm.get('summ_contxt') or ''
    pi = ci = None
    if TN is not None:
        pi = nows(ps) in TN if ps else None; ci = nows(cx) in TN if cx else None
        pass_in += bool(pi); ctxt_in += bool(ci)
    if ps and cx and nows(ps) in nows(cx): pass_in_ctxt += 1
    rr = ((d.get('Reference_info') or {}).get('reference_rules') or '')
    rr_ok = None
    if rr and TN is not None:
        rr_n += 1
        arts = {re.sub(r'\s', '', m) for m in ART.findall(rr)}
        laws = {x for x in re.findall(r'([가-힣ㆍ·]{2,40}(?:법|법률|령|규칙))', rr)}
        a_ok = all(a in TN for a in arts) if arts else True
        l_ok = all(nows(l) in TN for l in laws) if laws else True
        rr_art_ok += a_ok; rr_law_ok += l_ok; rr_ok = a_ok and l_ok
        rr_tok += a_ok and l_ok
    for qa in d.get('jdgmnInfo') or []:
        q, a = qa.get('question') or '', qa.get('answer')
        cls_ans[cl][a] += 1; Q.append(q)
        rec = dict(fn=fn, split=sp, cls=cl, q=q, a=a, ps=ps, cx=cx, rr=rr, jdgmn=d.get('jdgmn') or '', pi=pi, ci=ci, rr_ok=rr_ok,
                   court=(d.get('info') or {}).get('courtType'), caseNm=(d.get('info') or {}).get('caseNm'))
        byq.append(rec)
N = len(byq)
ans = collections.Counter(r['a'] for r in byq)
o['questions'] = N; o['cases'] = len(issue); o['answer'] = ans.most_common()
o['majority_class_rate'] = round(100 * ans.most_common(1)[0][1] / N, 1)
o['answer_by_class'] = {k: dict(v) for k, v in cls_ans.items()}
o['majority_by_class'] = {k: round(100 * v.most_common(1)[0][1] / sum(v.values()), 1) for k, v in cls_ans.items()}
for sp in ('Training', 'Validation'):
    c = collections.Counter(r['a'] for r in byq if r['split'] == sp); o[f'answer_{sp}'] = dict(c)
crim = [r for r in byq if r['cls'].startswith('형사')]
o['criminal_questions'] = frac(len(crim), N); o['criminal_answer'] = collections.Counter(r['a'] for r in crim).most_common()
o['criminal_by_split'] = collections.Counter(r['split'] for r in crim).most_common()
o['cases_by_split_class'] = sorted([[f'{a}|{b}', v] for (a, b), v in split_cls.items()], key=lambda x: -x[1])
o['sbl_pair'] = frac(n_sbl, len(issue)); o['sbl_kind'] = dict(sbl_kind)
o['summ_pass_in_sbl'] = frac(pass_in, n_sbl); o['summ_contxt_in_sbl'] = frac(ctxt_in, n_sbl); o['summ_pass_in_contxt'] = frac(pass_in_ctxt, len(issue))
o['reference_rules_checked'] = rr_n; o['reference_rules_articles_in_sbl'] = frac(rr_art_ok, rr_n); o['reference_rules_lawnames_in_sbl'] = frac(rr_law_ok, rr_n); o['reference_rules_all_in_sbl'] = frac(rr_tok, rr_n)
fl = [ctx_flags(q) for q in Q]
o['ctx_rule_hits'] = {k: frac(sum(1 for f in fl if k in f), N) for k in CTX_RULES}
o['ctx_any'] = frac(sum(1 for f in fl if f), N)
o['closed_book_lenient'] = frac(sum(1 for q in Q if closed_book_ok(q)), N)
o['closed_book_strict'] = frac(sum(1 for q in Q if closed_book_ok(q, True)), N)
o['question_len'] = dist([len(q) for q in Q])
o['question_has_jeok_so'] = frac(sum(1 for q in Q if re.search(r'\((적극|소극)\)', q)), N)
o['question_from_jdgmn_prefix'] = frac(sum(1 for r in byq if r['jdgmn'] and nows(r['q'])[:30] and nows(r['q'])[:30] in nows(r['jdgmn'])), N)
o['question_in_summ_contxt_tokens'] = dist([answer_token_coverage(r['q'], r['cx']) for r in byq[::20]])
o['exact_dup'] = exact_dups(Q)
# 같은 정규화 질문인데 답이 다른 것(라벨 모순)
g = collections.defaultdict(set)
for r in byq: g[norm_q(r['q'])].add(r['a'])
o['dup_question_conflicting_answer_groups'] = sum(1 for v in g.values() if len(v) > 1)
S = strat_sample(byq, key=lambda r: (r['split'], r['cls']), k=500)
o['near_dup'] = near_dups(Q, [byq.index(r) for r in S])
# 부정 질문 표지와 답의 관계(질문이 「~하지 않은가」 꼴이면 극성이 뒤집힐 위험)
negq = [r for r in byq if re.search(r'(않|아니|없|못)[가-힣]{0,6}\?*\s*$', r['q'])]
o['negated_question_form'] = frac(len(negq), N); o['negated_question_answer'] = collections.Counter(r['a'] for r in negq).most_common()
o['court_type'] = collections.Counter(r['court'] for r in byq).most_common()
rl = collections.Counter()
for fn, d in issue:
    rr = ((d.get('Reference_info') or {}).get('reference_rules') or '')
    first = re.split(r'\s*제\s?\d', rr)[0].strip().lstrip('구 ').strip()
    if first: rl[first[:30]] += 1
o['reference_rules_first_law_top'] = rl.most_common(25)
o['reference_rules_police_core_cases'] = frac(sum(v for k, v in rl.items() if is_core_police_law(k)), len(issue))
o['reference_rules_police_broad_cases'] = frac(sum(v for k, v in rl.items() if is_police_law(k)), len(issue))
flagged = [r for r in S if ctx_flags(r['q']) or r['a'] == '불명' or r['pi'] is False or r['rr_ok'] is False]
rv = []
for pick, r in pick_review(S, flagged):
    rv.append({'source': 'p115_issue_qa', 'pick': pick, 'file': r['fn'], 'split': r['split'], 'meta': {'class': r['cls'], 'court': r['court'], 'caseNm': r['caseNm'], 'reference_rules': r['rr']},
               'question': r['q'], 'answer': r['a'], 'jdgmn': cut(r['jdgmn'], 500), 'summ_pass': cut(r['ps'], 500), 'summ_contxt': cut(r['cx'], 700),
               'metrics': {'ctx': ctx_flags(r['q']), 'pass_in_sbl': r['pi'], 'ctxt_in_sbl': r['ci'], 'rr_in_sbl': r['rr_ok']}})
write_review('p115_issue_qa', rv)
# ---------- 질의회신 ----------
p = {}
R = [dict(fn=fn, **{k: d.get(k) for k in ('id', 'title', 'question', 'answer', 'commentary', 'keyword', 'reference_rules', 'reference_court_case', 'reference_general')}) for fn, d in other]
M = len(R); Qo = [r['question'] or '' for r in R]; Ao = [r['answer'] or '' for r in R]
p['records'] = M
pol = collections.Counter(polarity_start(a) for a in Ao); p['answer_polarity_start'] = pol.most_common()
yn = pol['yes'] + pol['no']; p['polar_majority_rate'] = round(100 * max(pol['yes'], pol['no']) / max(1, yn), 1)
al = [len(a) for a in Ao]; p['answer_len'] = dist(al); p['answer_le5'] = frac(le(al, 5), M); p['answer_le10'] = frac(le(al, 10), M)
p['answer_eq_256'] = frac(sum(1 for x in al if x == 256), M); p['question_eq_256'] = frac(sum(1 for q in Qo if len(q) == 256), M)
p['answer_truncated_like'] = frac(sum(1 for a in Ao if len(a) >= 250 and not re.search(r'[.다요함음됨)」"]\s*$', a)), M)
er = [echo_ratio(q, a) for q, a in zip(Qo, Ao)]; p['echo_ratio'] = dist(er); p['echo_ge_0.8'] = frac(ge(er, 0.8), M)
cg = [answer_token_coverage(a, r['commentary'] or '') for a, r in zip(Ao, R) if r['commentary']]
p['answer_tokens_in_commentary'] = dist(cg); p['answer_in_commentary_lt_0.3'] = frac(sum(1 for x in cg if x is not None and x < 0.3), len(cg))
p['commentary_present'] = frac(sum(1 for r in R if r['commentary']), M)
rrc = [(r['reference_rules'], r['commentary']) for r in R if r['reference_rules'] and r['commentary']]
p['ref_article_in_commentary'] = frac(sum(1 for rr, c in rrc if any(re.sub(r'\s', '', m) in nows(c) for m in ART.findall(rr))), len(rrc))
fl = [ctx_flags(q) for q in Qo]
p['ctx_rule_hits'] = {k: frac(sum(1 for f in fl if k in f), M) for k in CTX_RULES}
p['ctx_any'] = frac(sum(1 for f in fl if f), M)
p['closed_book_lenient'] = frac(sum(1 for q in Qo if closed_book_ok(q)), M)
p['exact_dup'] = exact_dups(Qo); p['exact_dup_qa'] = exact_dups([q + '||' + a for q, a in zip(Qo, Ao)])
g = collections.defaultdict(set)
for q, a in zip(Qo, Ao): g[norm_q(q)].add(norm_q(a))
p['dup_question_different_answer_groups'] = sum(1 for v in g.values() if len(v) > 1)
So = strat_sample(R, key=lambda r: bool(r['reference_general']), k=500)
p['near_dup'] = near_dups(Qo, [R.index(r) for r in So])
rl = collections.Counter()
for r in R:
    first = re.split(r'\s*제\s?\d', r['reference_rules'] or '')[0].strip()
    if first: rl[first[:30]] += 1
p['reference_rules_first_law_top'] = rl.most_common(25)
p['police_core'] = frac(sum(v for k, v in rl.items() if is_core_police_law(k) or k in ('도로교통법', '형법', '형사소송법')), M)
p['police_broad'] = frac(sum(v for k, v in rl.items() if is_police_law(k)), M)
p['triplet_q_a_commentary_ref'] = frac(sum(1 for r in R if r['question'] and r['answer'] and r['commentary'] and r['reference_rules']), M)
flagged = [r for r in So if len(r['answer'] or '') <= 10 or (r['commentary'] and (answer_token_coverage(r['answer'] or '', r['commentary']) or 0) < 0.3) or ctx_flags(r['question'] or '')]
rv = []
for pick, r in pick_review(So, flagged):
    rv.append({'source': 'p115_qna_other', 'pick': pick, 'file': r['fn'], 'meta': {'title': r['title'], 'reference_rules': r['reference_rules'], 'reference_general': r['reference_general']},
               'question': r['question'], 'answer': r['answer'], 'commentary': cut(r['commentary'], 700),
               'metrics': {'ctx': ctx_flags(r['question'] or ''), 'ans_in_comm': answer_token_coverage(r['answer'] or '', r['commentary'] or '') if r['commentary'] else None}})
write_review('p115_qna_other', rv)
write_part('p115', {'issue_qa': o, 'qna_other': p})
print('done', N, M)
