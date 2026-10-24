"""few-shot 후보·조문 인용 근거성. 사용: q_fewshot.py <hs_dir> <hj_dir> <civil_dir> <p115_dir> <split_hs> <split_hj> <split_ms>"""
import sys, os, re, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
hs, hj, cv, p115, shs, shj, sms = sys.argv[1:8]
csv.field_size_limit(10**9)
def fewshot_ok(q, a, qmax=150, amax=300):
    return bool(q) and bool(a) and len(q) <= qmax and len(a) <= amax and closed_book_ok_ext(q)
o = {}
# 형사·행정
for name, d, sp in (('hs', hs, shs), ('hj', hj, shj)):
    smap = load_json(sp)
    srcidx = {}
    for sd in os.listdir(os.path.join(d, 'source')):
        p = os.path.join(d, 'source', sd)
        if os.path.isdir(p):
            for f in os.listdir(p):
                m = re.match(r'^H[SJ]_([BPKH])_(\d+)\.csv$', f)
                if m: srcidx.setdefault((m.group(1), m.group(2)), os.path.join(p, f))
    by = collections.defaultdict(list)
    for fn in os.listdir(d):
        m = re.match(r'^H[SJ]_([BPKH])_(\d+)_QA_\d+\.json$', fn)
        if not m: continue
        j = load_json(os.path.join(d, fn)); by[m.group(1)].append((fn, m.group(2), j['label'].get('input') or '', j['label'].get('output') or '', j['info'].get('title')))
    for k, L in by.items():
        key = f'{name}_{ {"B":"law","P":"prec","K":"decision","H":"interp"}[k] }_qa'
        Q = [x[2] for x in L]; c = collections.Counter(norm_q(q) for q in Q)
        ok = [x for x in L if fewshot_ok(x[2], x[3]) and c[norm_q(x[2])] == 1]
        if k == 'B': ok_law = [x for x in ok if x[4] and x[4] in x[2]]
        x = {'records': len(L), 'fewshot_short_selfcontained_unique': frac(len(ok), len(L))}
        if k == 'B': x['fewshot_with_law_name_in_question'] = frac(len(ok_law), len(L))
        # 조문 인용 근거성(판결·결정례·해석례, 표본 500)
        if k != 'B':
            S = strat_sample(L, key=lambda x: smap.get(x[0], ['?'])[0], k=500); n = hit = 0
            for fn, did, q, a, t in S:
                p = srcidx.get((k, did))
                if not p: continue
                with open(p, encoding='utf-8-sig', errors='replace', newline='') as f:
                    T = '\n'.join(r[-1] for r in list(csv.reader(f))[1:] if r)
                v = article_cited_in(a, T)
                if v is None: continue
                n += 1; hit += v
            x['answers_citing_article_sample'] = n; x['cited_articles_all_in_source'] = frac(hit, n)
        o[key] = x
# 민사법
smap = load_json(sms)
by = collections.defaultdict(list)
for fn in os.listdir(cv):
    m = re.match(r'^민사법_(판결문|심결례|유권해석|법령)_질의응답_\d+\.json$', fn)
    if m: by[m.group(1)].append(fn)
for k, L in by.items():
    R = []
    for fn in L:
        j = load_json(os.path.join(cv, fn)); t = j['taskinfo']; R.append((fn, t.get('input') or '', t.get('output') or '', t.get('instruction_case')))
    c = collections.Counter(norm_q(r[1]) for r in R)
    ok = [r for r in R if fewshot_ok(r[1], r[2]) and c[norm_q(r[1])] == 1]
    x = {'records': len(R), 'fewshot_short_selfcontained_unique': frac(len(ok), len(R))}
    S = strat_sample(R, key=lambda r: (smap.get(r[0], ['?'])[0], r[3]), k=500); n = hit = 0; byic = collections.defaultdict(lambda: [0, 0])
    for fn, q, a, ic in S:
        j = load_json(os.path.join(cv, fn)); sen = j['taskinfo'].get('sentences'); T = '\n'.join(sen) if isinstance(sen, list) else (sen or '')
        v = article_cited_in(a, T)
        if v is None: continue
        n += 1; hit += v; byic[ic][0] += 1; byic[ic][1] += v
    x['answers_citing_article_sample'] = n; x['cited_articles_all_in_source'] = frac(hit, n)
    x['by_instruction_case'] = {kk: frac(vv[1], vv[0]) for kk, vv in byic.items()}
    o[f'civil_{k}_qa'] = x
# 115
iss = []; oth = []
for fn in os.listdir(p115):
    if fn.startswith('SbL_'): continue
    j = load_json(os.path.join(p115, fn))
    if fn.startswith('Other_QA_'): oth.append((j.get('question') or '', j.get('answer') or '', j.get('commentary')))
    else:
        for qa in j.get('jdgmnInfo') or []: iss.append((qa.get('question') or '', qa.get('answer')))
c = collections.Counter(norm_q(q) for q, a in iss)
o['p115_issue_qa'] = {'records': len(iss), 'fewshot_polar_selfcontained_unique_q_le150': frac(sum(1 for q, a in iss if a in ('긍정', '부정') and len(q) <= 150 and closed_book_ok_ext(q) and c[norm_q(q)] == 1), len(iss))}
c = collections.Counter(norm_q(q) for q, a, cm in oth)
o['p115_qna_other'] = {'records': len(oth), 'fewshot_short_selfcontained_unique_with_commentary': frac(sum(1 for q, a, cm in oth if cm and fewshot_ok(q, a) and c[norm_q(q)] == 1), len(oth))}
write_part('fewshot', o); print(json.dumps(o, ensure_ascii=False, indent=0))
