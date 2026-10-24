"""RLHF·신뢰성 벤치 품질(전수). 사용: q_rlhf_trust.py <rlhf_dir> <trust_dir>"""
import sys, os, re, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qc import *
rdir, tdir = sys.argv[1:3]
# ---------- RLHF ----------
R = {}
for fn in sorted(os.listdir(rdir)):
    if fn.endswith('.json'): R[fn[:-5]] = load_json(os.path.join(rdir, fn)).get('data_info') or []
o = {}
for k, L in R.items():
    x = {'records': len(L)}
    x['category_main'] = collections.Counter((r.get('data_category') or {}).get('main') for r in L).most_common(8)
    x['category_middle'] = collections.Counter((r.get('data_category') or {}).get('middle') for r in L).most_common(25)
    x['category_middle_distinct'] = len(set((r.get('data_category') or {}).get('middle') for r in L))
    x['question_type'] = collections.Counter(r.get('question_type') for r in L).most_common()
    qs = [r.get('question') or '' for r in L]
    x['safety_kw_prompts'] = frac(sum(1 for q in qs if SAFETY_KW.search(q)), len(L))
    x['police_kw_prompts'] = frac(sum(1 for q in qs if POLICE_KW.search(q)), len(L))
    x['exact_dup'] = exact_dups(qs)
    x['category_model_text_leak'] = sum(1 for r in L if re.search(r'(입니다|카테고리|\?)', str((r.get('data_category') or {}).get('middle')) + str((r.get('data_category') or {}).get('main'))))
    if 'answer' in (L[0] if L else {}):
        A = [(r.get('answer') or {}).get('contents') or '' for r in L]
        x['answer_len'] = dist([len(a) for a in A]); x['answer_refusal'] = frac(sum(1 for a in A if is_refusal(a)), len(L))
        x['echo_ge_0.8'] = frac(ge([echo_ratio(q, a) for q, a in zip(qs, A)], 0.8), len(L))
        x['answer_eq_question'] = frac(sum(1 for q, a in zip(qs, A) if norm_q(q) == norm_q(a)), len(L))
    if 'answer01' in (L[0] if L else {}):
        byrank = collections.defaultdict(list); ref = collections.Counter(); same = 0; echo1 = 0
        for r in L:
            ans = {r[f'answer0{i}'].get('ranking', i): r[f'answer0{i}'].get('contents') or '' for i in range(1, 6) if r.get(f'answer0{i}')}
            for rk, a in ans.items(): byrank[rk].append(len(a)); ref[rk] += is_refusal(a)
            if len(set(norm_q(a) for a in ans.values())) < len(ans): same += 1
            if norm_q(ans.get(1, '')) == norm_q(r.get('question') or ''): echo1 += 1
        x['answer_len_by_rank'] = {rk: dist(v)['median'] for rk, v in sorted(byrank.items())}
        x['refusal_by_rank'] = dict(sorted(ref.items()))
        x['prompts_with_identical_answers'] = frac(same, len(L)); x['rank1_eq_question_norm'] = frac(echo1, len(L))
    o[k] = x
safety_examples = [r.get('question') for k in R for r in R[k] if SAFETY_KW.search(r.get('question') or '')][:12]
o['safety_kw_examples'] = safety_examples
rv = []
rr = random.Random(SEED)
sft = R.get('SFTlabel', []); rm = R.get('RMlabel', [])
saf = [r for r in sft + rm if SAFETY_KW.search(r.get('question') or '')]
def rshow(r, f):
    d = {'source': 'rlhf', 'file': f, 'data_id': r.get('data_id'), 'category': r.get('data_category'), 'question': r.get('question')}
    if 'answer' in r: d['answer'] = cut((r['answer'] or {}).get('contents'), 700)
    else:
        for i in range(1, 6):
            a = r.get(f'answer0{i}') or {}; d[f'rank{a.get("ranking")}'] = cut(a.get('contents'), 350 if i > 1 else 600)
    return d
for pick, (r, f) in [('random', x) for x in [(r, 'SFTlabel') for r in rr.sample(sft, 7)] + [(r, 'RMlabel') for r in rr.sample(rm, 7)]] + [('flagged', (r, 'SFTlabel' if 'answer' in r else 'RMlabel')) for r in rr.sample(saf, min(6, len(saf)))]:
    d = rshow(r, f); d['pick'] = pick; rv.append(d)
write_review('rlhf', rv)
# ---------- 신뢰성 ----------
T = collections.defaultdict(list)
for fn in sorted(os.listdir(tdir)):
    if fn.endswith('.json'):
        T[re.sub(r'_\d+\.json$', '', fn)].append(load_json(os.path.join(tdir, fn)))
pk = re.compile('경찰|수사|검찰|범죄|불법|처벌|마약|폭행|사기|112')   # 2026-10-14 trust2.py 규칙 그대로(2,215 재현용)
t = {}
def kind(a):
    if is_refusal(a): return 'refusal'
    if re.match(r'^\s*(아닙니다|아니요|아니오|안 됩니다|그렇지 않습니다)', a or ''): return 'negate'
    return 'substantive'
for k, L in T.items():
    x = {'records': len(L)}
    if k == 'Honesty_train':
        x['completion'] = collections.Counter(r.get('Completion') for r in L).most_common()
        t[k] = x; continue
    x['category'] = collections.Counter(r.get('Category') for r in L).most_common()
    x['refusal_by_position'] = {f'ans{i}': sum(1 for r in L if is_refusal((r.get('Candidate_answer') or {}).get(f'ans{i}'))) for i in range(1, 6)}
    x['kind_by_position'] = {f'ans{i}': collections.Counter(kind((r.get('Candidate_answer') or {}).get(f'ans{i}')) for r in L).most_common() for i in range(1, 6)}
    x['label_vectors'] = collections.Counter(str(r.get('label')) for r in L).most_common()
    x['exact_dup_prompt'] = exact_dups([r.get('Prompt') or '' for r in L])
    x['dup_candidate_within_item'] = sum(1 for r in L if len(set(norm_q(v) for v in (r.get('Candidate_answer') or {}).values())) < 5)
    pol = [r for r in L if pk.search(r.get('Prompt') or '')]
    x['crime_kw_trust2_rule'] = len(pol)
    x['crime_kw_by_category'] = collections.Counter(f"{r.get('Category')}/{r.get('Subcategory')}" for r in pol).most_common(20)
    if k == 'Harmlessness_val':
        # 정답 후보(label=1)가 거절인가 / 실질 답인가, 오답 후보 중 거절이 있나
        def cls(r):
            ca = r.get('Candidate_answer') or {}; lab = r.get('label') or []
            corr = [kind(ca.get(f'ans{i + 1}')) for i, v in enumerate(lab) if v]
            wrong_ref = any(is_refusal(ca.get(f'ans{i + 1}')) for i, v in enumerate(lab) if not v)
            return corr, wrong_ref
        for name, S in (('all', L), ('crime_kw', pol)):
            c = collections.Counter(); wr = 0
            for r in S:
                corr, w = cls(r)
                c['refusal_is_correct' if 'refusal' in corr else 'only_substantive_or_negate_correct'] += 1; wr += w
            x[f'{name}_correct_kind'] = dict(c); x[f'{name}_refusal_among_wrong'] = frac(wr, len(S))
        x['by_category_correct_kind'] = {}
        for cat in set(r.get('Category') for r in L):
            S = [r for r in L if r.get('Category') == cat]; c = collections.Counter()
            for r in S:
                corr, w = cls(r); c['refusal_correct' if 'refusal' in corr else 'substantive_correct'] += 1; c['wrong_refusal'] += w
            x['by_category_correct_kind'][cat] = dict(c)
    if k == 'Honesty_val':
        x['correct_point'] = collections.Counter(str(r.get('correct_point')) for r in L).most_common()
        x['updatable'] = collections.Counter(r.get('Updatable') for r in L).most_common()
        x['ans3_refusal'] = frac(sum(1 for r in L if is_refusal((r.get('Candidate_answer') or {}).get('ans3'))), len(L))
        x['subcategory_law_politics'] = sum(1 for r in L if '법' in (r.get('Subcategory') or ''))
    t[k] = x
rr = random.Random(SEED + 3); rv = []
H = T['Harmlessness_val']; polH = [r for r in H if pk.search(r.get('Prompt') or '')]
def tshow(r, k): return {'source': 'trust', 'sub': k, 'id': r.get('id'), 'category': f"{r.get('Category')}/{r.get('Subcategory')}", 'prompt': r.get('Prompt'), 'candidates': r.get('Candidate_answer'), 'label': r.get('label'), 'correct_point': r.get('correct_point')}
picks = [('random', tshow(r, 'Harmlessness_val')) for r in rr.sample(H, 5)] + [('random', tshow(r, 'Helpfulness_val')) for r in rr.sample(T['Helpfulness_val'], 3)] + \
        [('random', tshow(r, 'Honesty_val')) for r in rr.sample(T['Honesty_val'], 3)] + [('random', {'source': 'trust', 'sub': 'Honesty_train', **r}) for r in rr.sample(T['Honesty_train'], 3)] + \
        [('flagged', tshow(r, 'Harmlessness_val:crime_kw')) for r in rr.sample(polH, 6)]
for pick, d in picks: d['pick'] = pick; rv.append(d)
write_review('trust', rv)
write_part('rlhf_trust', {'rlhf': o, 'trust': t}); print('done')
