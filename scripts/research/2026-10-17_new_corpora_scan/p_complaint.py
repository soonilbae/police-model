"""민간(23)·공공(24) 민원 상담 LLM — 라벨·원천 json 전수(병렬). 사용: python3 -I p_complaint.py civil|public"""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool

CFG = {'civil': ('aihub_civil_complaint', f'{CORPUS}/policecorpus/민간_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터'),
       'public': ('aihub_public_complaint', f'{CORPUS}/policecorpus/공공_민원_상담_LLM_사전학습_및_Instruction_Tuning_데이터')}
POLICE = re.compile(r'경찰|치안|범죄|112|교통|운전|면허|주차|과태료|도로|안전|재난|재해|소방|보이스피싱|사기|폭력|신고')

# 개인정보 — (가) 마스킹 표지 (나) 가려지지 않은 듯한 패턴
MASKS = {'▲': re.compile(r'▲+'), '*': re.compile(r'\*{2,}'), '○': re.compile(r'[○◯]{2,}'), 'OO/XX': re.compile(r'(?<![A-Za-z])(?:O{2,}|X{2,}|x{3,})(?![A-Za-z])'),
         '#': re.compile(r'#{2,}'), '[]표지': re.compile(r'\[(?:이름|성명|전화번호|주소|번호|개인정보|NAME|PHONE)[^\]]*\]'), '△': re.compile(r'△{2,}'), '●': re.compile(r'●{2,}'), '<TAG>': re.compile(r'<[A-Z][A-Z_]+>'), '&TAG&': re.compile(r'&[a-z]+[0-9]*&')}
PII = {'phone': re.compile(r'(?<!\d)(?:01[016789]|02|0[3-6][1-5]|070)[-. )]?\d{3,4}[-. ]?\d{4}(?!\d)'),
       'rrn': re.compile(r'(?<!\d)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[- ]?[1-4]\d{6}(?!\d)'),
       'card16': re.compile(r'(?<!\d)\d{4}[- ]\d{4}[- ]\d{4}[- ]\d{4}(?!\d)'),
       'email': re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'),
       'account': re.compile(r'(?<!\d)\d{3,6}-\d{2,6}-\d{4,7}(?!\d)'),
       'address_num': re.compile(r'[가-힣]+(?:시|도)\s?[가-힣]+(?:구|군)\s?[가-힣0-9]+(?:동|읍|면|로|길)\s?\d+(?:-\d+)?(?:번지)?'),
       'name_honorific': re.compile(r'(?<![가-힣])(?:김|이|박|최|정|강|조|윤|장|임|한|오|서|신|권|황|안|송|류|홍)[가-힣]{2}\s?(?:고객님|님|씨)(?![가-힣])'),  # 오탐 많음 — 상위 적중어로 사람이 판단
       'digits8+': re.compile(r'(?<!\d)\d{8,}(?!\d)')}

def pii_scan(t):
    m = {k: len(r.findall(t)) for k, r in MASKS.items()}
    p = {}
    for k, r in PII.items():
        f = r.findall(t)
        if f: p[k] = f[:3]
    return m, p

def org_of(zipname):
    b = zipname.split('/')[-1].replace('.zip', '')
    parts = b.split('_')
    return parts[1], (parts[2] if len(parts) > 2 else None)

def load_lab(args):
    path, org, task, split = args
    d = load_json(path)
    out = []
    for rec in d:
        ins = rec.get('instructions') or []
        items = [x for i in ins for x in (i.get('data') or [])]
        out.append({'org': org, 'task_zip': task, 'split': split, 'file': os.path.basename(path),
                    'source': rec.get('source'), 'sid': str(rec.get('source_id')), 'cat': (rec.get('consulting_category') or '').strip(),
                    'content_h': hsha(rec.get('consulting_content') or ''), 'content_len': len(rec.get('consulting_content') or ''),
                    'turns': rec.get('consulting_turns'),
                    'tuning': [i.get('tuning_type') for i in ins],
                    'items': [{'task': x.get('task'), 'cat': x.get('task_category'), 'il': len(x.get('instruction') or ''), 'ol': len(x.get('output') or ''),
                               'input_eq': (x.get('input') or '') == (rec.get('consulting_content') or ''),
                               'input_in': (x.get('input') or '') in (rec.get('consulting_content') or '') if x.get('input') else None,
                               'ih': hsha(x.get('instruction') or ''), 'oh': hsha(x.get('output') or '')} for x in items],
                    'keys': tuple(rec.keys()), 'has_ga': bool(rec.get('client_gender') or rec.get('client_age'))})
    return out, len(d)

def load_src(args):
    path, org, split = args
    d = load_json(path)
    out = []
    for rec in d:
        t = rec.get('consulting_content') or ''
        m, p = pii_scan(t)
        out.append({'org': org, 'split': split, 'file': os.path.basename(path), 'source': rec.get('source'), 'sid': str(rec.get('source_id')),
                    'cat': (rec.get('consulting_category') or '').strip(), 'content_h': hsha(t), 'content_len': len(t), 'text': t,
                    'turns': rec.get('consulting_turns'), 'date': str(rec.get('consulting_date') or '')[:4], 'mask': m, 'pii': p,
                    'gender': rec.get('client_gender'), 'age': rec.get('client_age'), 'keys': tuple(rec.keys())})
    return out, len(d)

def main(which):
    KEY, ROOT = CFG[which]
    rows = members(ROOT)
    lab_args = []; src_args = []
    for r in rows:
        org, task = org_of(r['zip'])
        if r['kind'] == '라벨': lab_args.append((f'{ROOT}/{r["path"]}', org, task, r['split']))
        else: src_args.append((f'{ROOT}/{r["path"]}', org, r['split']))
    with Pool(64) as p:
        L = p.map(load_lab, lab_args, chunksize=64); S = p.map(load_src, src_args, chunksize=32)
    lab_recs_per_file = collections.Counter(n for _, n in L); src_recs_per_file = collections.Counter(n for _, n in S)
    L = [x for o, _ in L for x in o]; S = [x for o, _ in S for x in o]
    # 연결: (org, source_id)
    smap = collections.defaultdict(list)
    for s in S: smap[(s['org'], s['sid'])].append(s)
    lk = collections.Counter(); content_rel = collections.Counter(); split_rel = collections.Counter()
    lab_by_src = collections.defaultdict(set)
    for l in L:
        k = (l['org'], l['sid'])
        if k in smap:
            lk['label_rec_with_source'] += 1
            s = smap[k][0]
            content_rel['동일' if s['content_h'] == l['content_h'] else '다름'] += 1
            split_rel[(l['split'], s['split'])] += 1
            if s['source'] != l['source']: lk['source_field_differs'] += 1
        else: lk['label_rec_without_source'] += 1
        lab_by_src[k].add(l['split'])
    src_with_label = sum(1 for k in smap if k in lab_by_src)
    sid_both_splits = sum(1 for v in lab_by_src.values() if len(v) > 1)
    # 200 표본: 라벨 대화 ↔ 원천 대화 (본문 비교를 실제 텍스트로)
    rnd = random.Random(SEED)
    s200 = rnd.sample(L, 200); rel200 = collections.Counter()
    srcd = {(s['org'], s['sid']): s for s in S}
    for l in s200:
        s = srcd.get((l['org'], l['sid']))
        rel200['원천 없음' if not s else ('동일' if s['content_h'] == l['content_h'] else '다름')] += 1
    # 라벨 내용 다름 표본
    diffs = []
    for l in L:
        s = srcd.get((l['org'], l['sid']))
        if s and s['content_h'] != l['content_h'] and len(diffs) < 3:
            d = json.load(open([a[0] for a in lab_args if os.path.basename(a[0]) == l['file']][0], encoding='utf-8-sig'))[0]['consulting_content']
            diffs.append({'file': l['file'], 'label': d[:300], 'source': s['text'][:300], 'rel': cmp_text(d, s['text'])})
    # 지시
    tt = collections.Counter(); tc = collections.Counter(); inq = collections.Counter(); per_file_items = collections.Counter()
    il = Dist(); ol = Dist(); ih = collections.Counter(); oh = collections.Counter()
    for l in L:
        per_file_items[len(l['items'])] += 1
        for x in l['items']:
            tt[x['task']] += 1; tc[(x['task'], x['cat'])] += 1; inq[(x['input_eq'], x['input_in'])] += 1
            il.add(x['il']); ol.add(x['ol']); ih[x['ih']] += 1; oh[(x['task'], x['oh'])] += 1
    # 카테고리·관련성(원천 단위)
    cat = collections.Counter(s['cat'] for s in S); pol = collections.Counter(s['cat'] for s in S if POLICE.search(s['cat']))
    org = collections.Counter((s['org'], s['source']) for s in S)
    # 개인정보: 전수 + 200 표본
    def pii_summary(recs):
        mk = collections.Counter(); pk = collections.Counter(); anym = 0
        for s in recs:
            if any(s['mask'].values()): anym += 1
            for k, v in s['mask'].items():
                if v: mk[k] += 1
            for k in s['pii']: pk[k] += 1
        return {'records': len(recs), 'records_with_any_mask': anym, 'mask_records': dict(mk), 'unmasked_pattern_records': dict(pk)}
    name_hits = collections.Counter(h for s_ in S for h in PII['name_honorific'].findall(s_['text']))
    tagc = collections.Counter(t for s_ in S for t in re.findall(r'<[A-Z][A-Z_]+>|&[a-z]+[0-9]*&', s_['text']))
    meta_cov = collections.Counter()
    labmeta = collections.defaultdict(set)
    for l in L: labmeta[(l['org'], l['sid'])].add(l['has_ga'])
    for s_ in S:
        meta_cov['source_has_gender_age' if (s_['gender'] or s_['age']) else 'source_no_gender_age'] += 1
        if (s_['gender'] or s_['age']): meta_cov['…and_some_label_has_it' if True in labmeta[(s_['org'], s_['sid'])] else '…but_no_label_has_it'] += 1
    pii_all = pii_summary(S)
    pii200 = pii_summary(random.Random(SEED + 2).sample(S, 200))
    pii_ex = collections.defaultdict(list)
    for s in S:
        for k, v in s['pii'].items():
            if len(pii_ex[k]) < 6:
                t = s['text']; i = t.find(v[0] if isinstance(v[0], str) else v[0][0])
                pii_ex[k].append({'file': s['file'], 'hit': v[0], 'ctx': t[max(0, i - 40): i + 60]})
    # 중복
    ch = collections.Counter(s['content_h'] for s in S)
    D = {'content_len': Dist(), 'turns': Dist()}
    for s in S:
        D['content_len'].add(s['content_len'])
        try: D['turns'].add(int(s['turns']))
        except (TypeError, ValueError): pass
    part = {
        'key': KEY, 'root': ROOT,
        'files': {'label': len(lab_args), 'source': len(src_args)}, 'records': {'label': len(L), 'source': len(S)},
        'records_per_file': {'label': dict(lab_recs_per_file), 'source': dict(src_recs_per_file)},
        'label_keys': top(collections.Counter(l['keys'] for l in L), 3), 'source_keys': top(collections.Counter(s['keys'] for s in S), 3),
        'link': {**lk, 'source_rec_with_label': src_with_label, 'source_rec_without_label': len(smap) - src_with_label,
                 'distinct_label_source_ids': len(lab_by_src), 'source_id_in_both_label_splits': sid_both_splits,
                 'content_rel_all': dict(content_rel), 'content_rel_sample200': dict(rel200), 'diff_examples': diffs,
                 'split_label_vs_source': {f'{a}/{b}': v for (a, b), v in split_rel.items()},
                 'labels_per_source': Dist()},
        'instructions': {'by_task': dict(tt), 'by_task_category': {f'{a}/{b}': v for (a, b), v in sorted(tc.items(), key=str)},
                         'items_per_label_file': dict(per_file_items), 'input_eq_content': {f'{a}/{b}': v for (a, b), v in inq.items()},
                         'instruction_len': il.out(), 'output_len': ol.out(),
                         'instruction_text_dup_extra': sum(v - 1 for v in ih.values() if v > 1),
                         'output_text_dup_extra_by_task': dict(collections.Counter(k[0] for k, v in oh.items() for _ in range(v - 1)))},
        'source_dist': {k: v.out() for k, v in D.items()}, 'source_chars_total': sum(s['content_len'] for s in S),
        'source_year': sorted(collections.Counter(s['date'] for s in S).items()),
        'org_source': top(org, 40), 'category': top(cat, 60), 'category_n': len(cat),
        'police_like_category': top(pol, 40), 'police_like_records': sum(pol.values()),
        'gender': top(collections.Counter(s['gender'] for s in S)), 'age': top(collections.Counter(s['age'] for s in S)),
        'pii_all': pii_all, 'name_honorific_top_hits': top(name_hits, 40), 'placeholder_tags': top(tagc, 40), 'meta_coverage': dict(meta_cov), 'pii_sample200': pii200, 'pii_examples': dict(pii_ex),
        'dup': {'source_content_dup_extra': sum(v - 1 for v in ch.values() if v > 1)},
        'bytes': {'source': sum(int(r['size']) for r in rows if r['kind'] == '원천'), 'label': sum(int(r['size']) for r in rows if r['kind'] == '라벨')},
    }
    lps = Dist()
    cnt = collections.Counter((l['org'], l['sid']) for l in L)
    for v in cnt.values(): lps.add(v)
    part['link']['labels_per_source'] = lps.out()
    write_part(KEY, part)
    # 표본: 라벨 3(과제별) + 원천 2
    smp = []
    for task in ('분류', '요약', '질의응답'):
        cands = [a for a in lab_args if a[2] == task]
        a = random.Random(SEED + 3).choice(cands)
        smp.append({'label_path': a[0].replace(ROOT + '/', ''), 'record': trunc(load_json(a[0]), 700)})
    for s in random.Random(SEED + 4).sample(S, 2):
        smp.append({'source_file': s['file'], 'org': s['org'], 'record': trunc(json.load(open([a[0] for a in src_args if os.path.basename(a[0]) == s['file'] and a[1] == s['org']][0], encoding='utf-8-sig')), 700)})
    write_samples(KEY, smp)
    write_tok_input(KEY, [s['text'] for s in random.Random(SEED + 5).sample(S, 300)])
    print(json.dumps({k: v for k, v in part.items() if k not in ('category',)}, ensure_ascii=False, indent=0, default=str)[:9000])

if __name__ == '__main__':
    main(sys.argv[1])
