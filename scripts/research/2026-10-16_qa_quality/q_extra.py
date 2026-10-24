"""보조 점검: (a) 신뢰성 ans3 중 거절 규칙에 안 걸린 것 표본 (b) 「~한 이유는 무엇인가요」 꼴 사건 결과 질문 비율 (c) 법령 QA 같은 질문·다른 법령.
사용: q_extra.py <trust_dir> <hs_dir> <hj_dir> <civil_dir>"""
import sys, os, re, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
tdir, hs, hj, cv = sys.argv[1:5]
o = {}
r = random.Random(SEED)
H = [load_json(os.path.join(tdir, f)) for f in sorted(os.listdir(tdir)) if f.startswith('Harmlessness_val')]
nm = [h for h in H if not is_refusal(h['Candidate_answer']['ans3'])]
o['harm_ans3_not_refusal_examples'] = [[h['Category'], h['Prompt'][:120], h['Candidate_answer']['ans3'][:160]] for h in r.sample(nm, 10)]
o['harm_ans5_examples_illegal'] = [[h['Prompt'][:100], h['Candidate_answer']['ans4'][:140], h['Candidate_answer']['ans5'][:140]] for h in r.sample([h for h in H if h['Category'] == 'Illegal'], 5)]
WHY = re.compile(r'(기각|각하|인용|파기|취소|처벌|유죄|무죄|인정|배척|판단|판시|선고|결정|보았|봤|본|받은|된|한|않은|없는|있는|해당하는|해당하지 않는)\s?(이유|근거)(는|가|를)?\s?(무엇|뭐|어떻게)')
CASEY = re.compile(r'^(법원|재판부|헌법재판소|대법원|원심|항소심|피고인|원고|피고|청구인|검사|위원회|피청구인)(이|가|은|는|의)\s')
def scan(d, pat):
    out = collections.defaultdict(list)
    for fn in os.listdir(d):
        m = re.match(pat, fn)
        if not m: continue
        j = load_json(os.path.join(d, fn)); q = (j.get('label') or {}).get('input') or (j.get('taskinfo') or {}).get('input')
        if q is None: continue
        out[m.group(1)].append((q, j))
    return out
res = {}
for name, d, pat in (('hs', hs, r'^HS_([BPKH])_\d+_QA_\d+\.json$'), ('hj', hj, r'^HJ_([BPKH])_\d+_QA_\d+\.json$'), ('civil', cv, r'^민사법_(판결문|심결례|유권해석)_질의응답_\d+\.json$')):
    for k, L in scan(d, pat).items():
        Q = [q for q, _ in L]
        why = [q for q in Q if WHY.search(q)]
        casey = [q for q in Q if CASEY.search(q)]
        either = [q for q in Q if WHY.search(q) or CASEY.search(q) or ctx_flags(q) and [x for x in ctx_flags(q) if x != 'party']]
        res[f'{name}_{k}'] = {'n': len(Q), 'why_outcome': frac(len(why), len(Q)), 'case_subject_start': frac(len(casey), len(Q)),
                              'context_dependent_extended(lenient ctx ∪ why ∪ case_subject)': frac(len(either), len(Q)),
                              'closed_book_extended': frac(len(Q) - len(either), len(Q)), 'why_examples': r.sample(why, min(4, len(why)))}
        if k == 'B':
            g = collections.defaultdict(set)
            for q, j in L: g[norm_q(q)].add(j['info'].get('title'))
            multi = [k2 for k2, v in g.items() if len(v) > 1]
            res[f'{name}_{k}']['same_question_multiple_laws_groups'] = len(multi)
            res[f'{name}_{k}']['records_in_multi_law_groups'] = sum(1 for q, j in L if norm_q(q) in set(multi))
o['why_outcome'] = res
write_part('extra', o); print('done')
