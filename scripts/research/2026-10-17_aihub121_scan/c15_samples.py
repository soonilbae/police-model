"""사람이 볼 표본: 위키문헌 형사 판결 묶음(원본 vs typeB/typeA 차이 연산), 외부데이터 2건씩, 말뭉치 원본 기관별 1건. 산출 samples/*.jsonl"""
import sys, os, json, random, difflib, re
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from load import load_rows
from c3_aug import compare
if __name__ == '__main__':
    df = load_rows()
    w = df[(df.inst == '위키문헌') & df.title.str.match(r'^\d{2,4}도\d+$')]
    fam = w.groupby('data_file').aug_type.agg(lambda s: set(s))
    fams = [k for k, v in fam.items() if {'None', 'typeA', 'typeB'} <= v]
    rnd = random.Random(11); pick = rnd.sample(fams, 3)
    out = []
    for k in pick:
        g = df[df.data_file == k]
        recs = {}
        for rf, gg in g.groupby('rowfile'):
            d, f = rf.split('__')
            j = json.load(open(f'{ROOT}/{d}/{f}.json', encoding='utf-8'))
            for r in j['data_info']:
                if r['data_file'] == k: recs[(j['dataset_info']['augmentation_type'], j['dataset_info']['augmentation_id'])] = r
        o = recs[('None', 0)]
        item = {'data_file': k, 'title': o['data_title'], 'original_head': o['contents'][:1200], 'variants': []}
        for key in sorted(recs):
            if key[0] == 'None': continue
            m = compare(o['contents'], recs[key]['contents'])
            item['variants'].append({'aug': key, 'head': recs[key]['contents'][:1200], 'changed_rate': m['changed_rate'], 'flips': m['flips'], 'num_fabricated_ops': m['num_fabricated_ops'], 'pairs': m['pairs']})
        out.append(item)
    with open(f'{SAMPLES}/wikisource_court_families.jsonl', 'w', encoding='utf-8') as fo:
        for x in out: fo.write(json.dumps(x, ensure_ascii=False) + '\n')
    # 외부데이터
    with open(f'{SAMPLES}/external.jsonl', 'w', encoding='utf-8') as fo:
        for sub, f in [('peS2o', 'peS2o_v1_150.json'), ('project_gutenberg', 'project_gutenberg_v1_100.json')]:
            j = json.load(open(f'{ROOT}/Other/외부데이터/{sub}/{f}', encoding='utf-8'))
            for x in random.Random(2).sample(j, 2):
                y = dict(x); y['text'] = x['text'][:3000]; y['_file'] = f'{sub}/{f}'; fo.write(json.dumps(y, ensure_ascii=False) + '\n')
    # 기관별 원본 1건(원문 그대로, 앞 1500자)
    o = df[df.aug_type == 'None']
    pick = [g.sample(1, random_state=4).iloc[0] for _, g in o.groupby('inst')]
    with open(f'{SAMPLES}/corpus_original_by_inst.jsonl', 'w', encoding='utf-8') as fo:
        for r in pick:
            d, f = r.rowfile.split('__')
            for x in json.load(open(f'{ROOT}/{d}/{f}.json', encoding='utf-8'))['data_info']:
                if x['data_id'] == r.data_id and x['data_file'] == r.data_file:
                    y = dict(x); y['contents'] = x['contents'][:1500]; y['_file'] = f'{d}/{f}.json'; fo.write(json.dumps(y, ensure_ascii=False) + '\n'); break
    print('ok', len(out))
