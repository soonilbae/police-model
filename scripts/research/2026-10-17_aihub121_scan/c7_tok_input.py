"""토큰 표본 입력 생성: 말뭉치 원본(기관별 ≤200)·typeA 1000·typeB 1000, RLHF SFT 답 500·RM 후보 500·PPO 질문 500. 산출 tok_input/*.txt(\x1e 구분)"""
import sys, os, json, random, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from load import load_rows
from concurrent.futures import ProcessPoolExecutor
def fetch(args):
    path, want = args
    j = json.load(open(path, encoding='utf-8'))
    return [(r['data_id'], r['data_file'], r['contents']) for r in j['data_info'] if r['data_id'] in want]
if __name__ == '__main__':
    df = load_rows()
    o = df[df.aug_type == 'None']
    import pandas as pd
    parts = [pd.concat([g.sample(min(200, len(g)), random_state=1) for _, g in o.groupby('inst')]).assign(grp='orig')]
    for t in ['typeA', 'typeB']:
        parts.append(df[df.aug_type == t].sample(1000, random_state=1).assign(grp=t))
    import pandas as pd
    s = pd.concat(parts)
    jobs = []
    for rf, g in s.groupby('rowfile'):
        d, f = rf.split('__'); jobs.append((f'{ROOT}/{d}/{f}.json', set(g.data_id)))
    with ProcessPoolExecutor(48) as ex:
        got = {}
        for part in ex.map(fetch, jobs):
            for i, dfl, c in part: got[(i, dfl)] = c
    os.makedirs(f'{OUT}/tok_input', exist_ok=True)
    meta = []
    for grp, g in s.groupby('grp'):
        texts = [got[(r.data_id, r.data_file)][:20000] for r in g.itertuples() if (r.data_id, r.data_file) in got]
        open(f'{OUT}/tok_input/corpus_{grp}.txt', 'w', encoding='utf-8').write('\x1e'.join(texts))
        meta.append((grp, len(texts)))
    # 기관별 원본(가중 계수용)
    for inst, g in s[s.grp == 'orig'].groupby('inst'):
        texts = [got[(r.data_id, r.data_file)][:20000] for r in g.itertuples() if (r.data_id, r.data_file) in got]
        open(f'{OUT}/tok_input/inst_{inst.replace(" ", "_")}.txt', 'w', encoding='utf-8').write('\x1e'.join(texts))
    rnd = random.Random(1)
    sft = json.load(open(f'{ROOT}/TL_02.RLHF데이터_SFTlabel.json'))['data_info']
    rm = json.load(open(f'{ROOT}/TL_02.RLHF데이터_RMlabel.json'))['data_info']
    ppo = json.load(open(f'{ROOT}/source/TS_02.RLHF데이터/PPOdata.json'))['data_info']
    open(f'{OUT}/tok_input/rlhf_sft_answer.txt', 'w', encoding='utf-8').write('\x1e'.join(x['answer']['contents'] for x in rnd.sample(sft, 500)))
    open(f'{OUT}/tok_input/rlhf_rm_cand.txt', 'w', encoding='utf-8').write('\x1e'.join(x[f'answer0{rnd.randint(1,5)}']['contents'] for x in rnd.sample(rm, 500)))
    open(f'{OUT}/tok_input/rlhf_ppo_q.txt', 'w', encoding='utf-8').write('\x1e'.join(x['question'] for x in rnd.sample(ppo, 500)))
    print(meta)
