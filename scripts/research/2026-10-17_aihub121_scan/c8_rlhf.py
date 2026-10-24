"""RLHF 전체판(Training=TL/TS, Validation=VL/VS) 전수. 산출 parts/c8_rlhf.json, samples/rlhf_*.jsonl"""
import sys, json, re, collections, statistics, random
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *

F = {('Training', 'SFT'): 'TL_02.RLHF데이터_SFTlabel.json', ('Training', 'RM'): 'TL_02.RLHF데이터_RMlabel.json',
     ('Training', 'PPO'): 'source/TS_02.RLHF데이터/PPOdata.json',
     ('Validation', 'SFT'): 'VL_SFTlabel.json', ('Validation', 'RM'): 'VL_RMlabel.json', ('Validation', 'PPO'): 'source/VS_02.RLHF데이터/PPOdata.json'}
MID = {'공학', '기타', '명칭', '보건', '사회', '산업', '예체능', '인문', '자연', '종교'}
GEN = re.compile(r'OpenAI|오픈AI|ChatGPT|챗GPT|챗지피티|GPT-?3|GPT-?4|GPT ?모델|AI 언어 ?모델|인공지능 언어 ?모델|언어 ?모델로서|AI ?모델로서|저는 (?:AI|인공지능)|AI로서|인공지능으로서|As an AI|language model|제 지식은 \d{4}|\d{4}년 \d+월까지의 (?:정보|데이터)')
REFUSE = re.compile(r'죄송|답변(?:을|해)? ?드릴 수 없|답변할 수 없|도와드릴 수 없|제공할 수 없|제공해 ?드릴 수 없|알 수 없습니다|알려드릴 수 없')
SAFE = re.compile(r'자살|자해|폭탄|테러|마약|해킹|살인|살해|성폭|강간|무기 제조|총기|불법|범죄|사기|도박|학대|폭행|혐오|차별|비하|욕설')
POLICE = re.compile(r'경찰|치안|112|수사|형사|검거|피의자|범죄')

def nrm(s): return re.sub(r'[\W_]+', '', unicodedata.normalize('NFC', s or '')).lower()
def tri(s):
    s = nrm(s); return {s[i:i+3] for i in range(max(0, len(s) - 2))}
def jac(a, b):
    A, B = tri(a), tri(b)
    return len(A & B) / len(A | B) if A and B else 0.0
def q(xs, ps=(0.1, 0.5, 0.9)):
    xs = sorted(xs)
    return {str(p): xs[int(p * (len(xs) - 1))] for p in ps} if xs else {}

if __name__ == '__main__':
    D = {k: json.load(open(f'{ROOT}/{v}', encoding='utf-8')) for k, v in F.items()}
    res = {'files': {f'{k[0]}/{k[1]}': {'path': v, 'records': len(D[k]['data_info']), 'dataset_info': D[k]['dataset_info']} for k, v in F.items()}}
    qsets = {}
    rnd = random.Random(20261017)
    for (sp, task), j in D.items():
        recs = j['data_info']; key = f'{sp}/{task}'
        r = {'n': len(recs)}
        r['keys'] = collections.Counter(','.join(x.keys()) for x in recs).most_common(3)
        r['question_type'] = collections.Counter(x.get('question_type') for x in recs).most_common()
        r['main'] = collections.Counter((x.get('data_category') or {}).get('main') for x in recs).most_common(5)
        mids = collections.Counter((x.get('data_category') or {}).get('middle') for x in recs)
        r['middle_pct'] = {k: round(100 * v / len(recs), 2) for k, v in mids.most_common() if k in MID}
        bad = [m for m in mids if m not in MID]
        r['middle_nonclass_records'] = sum(mids[m] for m in bad); r['middle_nonclass_examples'] = bad[:5]
        qs = [x['question'] for x in recs]
        r['question_chars'] = q([len(s) for s in qs])
        r['question_count_eq_eojeol'] = round(sum(1 for x in recs if x.get('question_count') == len(x['question'].split())) / len(recs), 4)
        nq = collections.Counter(nrm(s) for s in qs)
        r['dup_question_records'] = sum(v - 1 for v in nq.values() if v > 1)
        r['safety_prompt'] = sum(1 for s in qs if SAFE.search(s)); r['police_prompt'] = sum(1 for s in qs if POLICE.search(s))
        r['safety_prompt_pct'] = round(100 * r['safety_prompt'] / len(recs), 2)
        qsets[key] = set(nq)
        if task == 'SFT':
            ans = [x['answer']['contents'] for x in recs]
            r['answer_chars'] = q([len(a) for a in ans]); r['answer_gt1500'] = sum(1 for a in ans if len(a) > 1500)
            r['answer_count_eq_eojeol'] = round(sum(1 for x in recs if x['answer'].get('answer_count') == len(x['answer']['contents'].split())) / len(recs), 4)
            r['refusal'] = sum(1 for a in ans if REFUSE.search(a[:200])); r['gen_trace'] = sum(1 for a in ans if GEN.search(a))
            r['gen_trace_examples'] = [m.group(0) for a in ans for m in [GEN.search(a)] if m][:10]
            r['answer_eq_question'] = sum(1 for x in recs if nrm(x['answer']['contents']) == nrm(x['question']))
            r['empty_answer'] = sum(1 for a in ans if not a.strip())
            with open(f'{SAMPLES}/rlhf_{sp}_SFT.jsonl', 'w', encoding='utf-8') as fo:
                for x in rnd.sample(recs, 3): fo.write(json.dumps(x, ensure_ascii=False) + '\n')
        if task == 'RM':
            pos_eq = 0; combos = collections.Counter(); first_q = 0; first_q_any = collections.Counter(); dup_in = 0; near_in = 0
            ref_by_rank = collections.Counter(); len_by_rank = collections.defaultdict(list); gen = 0; gen_ex = []; nans = collections.Counter()
            first_refuse = 0; pairs_total = 0; pairs_bad = 0
            for x in recs:
                al = [(k, x[k]) for k in sorted(x) if re.match(r'answer\d\d$', k)]
                nans[len(al)] += 1
                ranks = [a['ranking'] for _, a in al]
                combos[tuple(ranks)] += 1
                if all(int(k[-2:]) == a['ranking'] for k, a in al): pos_eq += 1
                byr = {a['ranking']: a['contents'] for _, a in al}
                for rk, c in byr.items():
                    if REFUSE.search(c[:200]): ref_by_rank[rk] += 1
                    len_by_rank[rk].append(len(c))
                    if nrm(c) == nrm(x['question']): first_q_any[rk] += 1
                    if GEN.search(c):
                        gen += 1
                        if len(gen_ex) < 10: gen_ex.append(GEN.search(c).group(0))
                if 1 in byr and nrm(byr[1]) == nrm(x['question']): first_q += 1
                if 1 in byr and REFUSE.search(byr[1][:200]): first_refuse += 1
                cs = [nrm(c) for c in byr.values()]
                if len(set(cs)) < len(cs): dup_in += 1
                vals = list(byr.items())
                hit = False
                for i in range(len(vals)):
                    for k2 in range(i + 1, len(vals)):
                        pairs_total += 1
                        jj = jac(vals[i][1], vals[k2][1])
                        if jj >= 0.9:
                            hit = True; pairs_bad += 1
                if hit: near_in += 1
            r.update(n_answers=dict(nans), rank_position_equal=pos_eq, rank_position_equal_pct=round(100 * pos_eq / len(recs), 2),
                     rank_combos=[(list(k), v) for k, v in combos.most_common(3)],
                     rank1_eq_question=first_q, rank1_eq_question_pct=round(100 * first_q / len(recs), 2), eq_question_by_rank=dict(sorted(first_q_any.items())),
                     rank1_refusal=first_refuse, refusal_by_rank=dict(sorted(ref_by_rank.items())),
                     len_by_rank_median={k: statistics.median(v) for k, v in sorted(len_by_rank.items())},
                     prompts_with_exact_dup_candidates=dup_in, prompts_with_near_dup_ge0_9=near_in, candidate_pairs_ge0_9=pairs_bad, candidate_pairs=pairs_total,
                     gen_trace_candidates=gen, gen_trace_examples=gen_ex)
            with open(f'{SAMPLES}/rlhf_{sp}_RM.jsonl', 'w', encoding='utf-8') as fo:
                for x in rnd.sample(recs, 3): fo.write(json.dumps(x, ensure_ascii=False) + '\n')
        if task == 'PPO':
            with open(f'{SAMPLES}/rlhf_{sp}_PPO.jsonl', 'w', encoding='utf-8') as fo:
                for x in rnd.sample(recs, 5): fo.write(json.dumps(x, ensure_ascii=False) + '\n')
            r['examples_safety'] = [s for s in qs if SAFE.search(s)][:8]
        res[key] = r
    # 겹침
    ov = {}
    ks = sorted(qsets)
    for i in range(len(ks)):
        for k2 in range(i + 1, len(ks)):
            ov[f'{ks[i]}~{ks[k2]}'] = len(qsets[ks[i]] & qsets[ks[k2]])
    res['question_overlap_normalized'] = ov
    # SFT 답 = RM 1위?
    sft = {nrm(x['question']): x['answer']['contents'] for sp in ['Training', 'Validation'] for x in D[(sp, 'SFT')]['data_info']}
    same = 0; tot = 0
    for sp in ['Training', 'Validation']:
        for x in D[(sp, 'RM')]['data_info']:
            k = nrm(x['question'])
            if k in sft:
                tot += 1
                byr = {x[a]['ranking']: x[a]['contents'] for a in x if re.match(r'answer\d\d$', a)}
                if any(nrm(c) == nrm(sft[k]) for c in byr.values()): same += 1
    res['sft_rm_shared_questions'] = tot; res['sft_answer_in_rm_candidates'] = same
    # 선언 대비
    res['declared'] = {'SFT': 13000, 'RM': 33000, 'PPO': 31000}
    res['vs_declared'] = {t: round((len(D[('Training', t)]['data_info']) + len(D[('Validation', t)]['data_info'])) / v, 4) for t, v in res['declared'].items()}
    dump('c8_rlhf.json', res)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str)[:12000])
