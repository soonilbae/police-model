"""증강 묶음(data_file 기준) 층화 표본: 원본(None) 대비 typeA/typeB 변형의 차이를 어절 정렬로 잼.
표본 = 기관별 원본 40개(증강이 있는 묶음만, seed 고정). 산출 parts/c3_aug.json, samples/aug_groups.jsonl"""
import sys, json, re, difflib, random, collections
sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_aihub121_scan')
from common import *
from load import load_rows
from concurrent.futures import ProcessPoolExecutor

NUM = re.compile(r'\d[\d,\.]*')
FLIP = [('증가', '감소'), ('상승', '하락'), ('확대', '축소'), ('늘어', '줄어'), ('가능', '불가능'), ('찬성', '반대'), ('승인', '거부'),
        ('허용', '금지'), ('합격', '불합격'), ('있습니다', '없습니다'), ('있다', '없다'), ('포함', '제외'), ('흑자', '적자'), ('최대', '최소'),
        ('이상', '이하'), ('전년', '내년'), ('개최', '취소'), ('남', '여'), ('동', '서'), ('북', '남')]
SENT = re.compile(r'(?<=[다요까])[\.\?!]\s')

def flip_hit(a, b):
    for x, y in FLIP:
        if (x in a and y in b and y not in a) or (y in a and x in b and x not in a):
            return f'{x}/{y}'
    return None

def compare(o, v):
    a, b = o.split(), v.split()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    ops = sm.get_opcodes()
    changed = 0; numchg = 0; flips = []; pos = []; pairs = []
    for t, i1, i2, j1, j2 in ops:
        if t == 'equal':
            continue
        changed += max(i2 - i1, j2 - j1)
        sa, sb = ' '.join(a[i1:i2]), ' '.join(b[j1:j2])
        if sorted(NUM.findall(sa)) != sorted(NUM.findall(sb)) and (NUM.search(sa) or NUM.search(sb)):
            if set(x.replace(',', '') for x in NUM.findall(sb)) - set(x.replace(',', '') for x in NUM.findall(o)):
                numchg += 1
        if t == 'replace' and (i2 - i1) <= 3:
            fh = flip_hit(sa, sb)
            if fh: flips.append((fh, sa, sb))
            if len(pairs) < 12: pairs.append((sa, sb))
        pos.append(i1 / max(1, len(a)))
    # 원본의 어절 중 변형에 그대로 남은 비율
    kept = sum(i2 - i1 for t, i1, i2, j1, j2 in ops if t == 'equal') / max(1, len(a))
    # 문장 단위: 원본 문장 중 변형에 그대로 있는 비율
    so = [s.strip() for s in SENT.split(o) if len(s.strip()) > 10]
    vs = re.sub(r'\s+', ' ', v)
    sent_kept = (sum(1 for s in so if re.sub(r'\s+', ' ', s) in vs) / len(so)) if so else None
    return dict(len_o=len(a), len_v=len(b), ratio=round(sm.ratio(), 4), kept=round(kept, 4), changed_eoj=changed,
                changed_rate=round(changed / max(1, len(a)), 4), num_fabricated_ops=numchg, flips=flips[:5], n_flips=len(flips),
                first_change=round(min(pos), 3) if pos else None, last_change=round(max(pos), 3) if pos else None,
                nl_o=o.count('\n'), nl_v=v.count('\n'), sent_kept=None if sent_kept is None else round(sent_kept, 3), pairs=pairs)

def fetch(args):
    path, want = args
    j = json.load(open(path, encoding='utf-8'))
    return [(r['data_file'], j['dataset_info']['augmentation_type'], j['dataset_info']['augmentation_id'], r['data_institution'], r['contents'])
            for r in j['data_info'] if r['data_file'] in want]

if __name__ == '__main__':
    df = load_rows()
    fam = df.groupby('data_file').agg(inst=('inst', 'first'), n=('data_id', 'size'), has_o=('aug_type', lambda s: (s == 'None').any()),
                                      n_o=('aug_type', lambda s: (s == 'None').sum()))
    fam = fam[(fam.has_o) & (fam.n > 1) & (fam.n_o == 1)]
    rnd = random.Random(20261017)
    pick = set()
    for inst, g in fam.groupby('inst'):
        ids = sorted(g.index); rnd.shuffle(ids); pick.update(ids[:40])
    sub = df[df.data_file.isin(pick)]
    jobs = []
    for rf, g in sub.groupby('rowfile'):
        d, f = rf.split('__'); jobs.append((f'{ROOT}/{d}/{f}.json', set(g.data_file)))
    with ProcessPoolExecutor(48) as ex:
        recs = [x for part in ex.map(fetch, jobs) for x in part]
    by = collections.defaultdict(list)
    for x in recs: by[x[0]].append(x)
    res = []; samples = []
    for k, rs in by.items():
        o = [r for r in rs if r[1] == 'None']
        if len(o) != 1: continue
        o = o[0]
        for r in rs:
            if r[1] == 'None': continue
            m = compare(o[4], r[4]); m.update(data_file=k, inst=o[3], inst_v=r[3], aug_type=r[1], aug_id=r[2]); res.append(m)
        if len(samples) < 400:
            samples.append({'data_file': k, 'inst': o[3], 'original': o[4][:1500],
                            'variants': [{'aug_type': r[1], 'aug_id': r[2], 'institution': r[3], 'text': r[4][:1500]} for r in sorted(rs, key=lambda r: r[2]) if r[1] != 'None']})
    json.dump(res, open(f'{PARTS}/c3_aug.json', 'w'), ensure_ascii=False)
    rnd.shuffle(samples)
    with open(f'{SAMPLES}/aug_groups.jsonl', 'w', encoding='utf-8') as fo:
        for s in samples[:12]: fo.write(json.dumps(s, ensure_ascii=False) + '\n')
    print(len(pick), len(res))
