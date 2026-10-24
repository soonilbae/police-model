"""022 요약문 및 레포트 생성 — 라벨·원천 전수 파싱, 원천 중복 판정, 분포, 요약 성질, split 누출. 읽기 전용."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
from concurrent.futures import ProcessPoolExecutor
KEY = 'aihub_summary_report'; R = ROOT[KEY]

def sents(s):
    return [x.strip() for x in re.split(r'(?<=[.?!다])\s+|\n', s or '') if len(x.strip()) >= 8]

def one(row):
    p = f'{R}/{row["path"]}'
    sp = f'{R}/source/{"TS1" if row["split"] == "Training" else "VS1"}/{os.path.basename(row["path"])}'
    o = {'path': row['path'], 'split': row['split'], 'sub': row['member'].split('/')[1] if row['member'].count('/') >= 2 else '-',
         'dtfolder': row['member'].split('/')[0]}
    try:
        L = load_json(p)
    except Exception as e:
        o['err'] = f'label {e}'; return o
    try:
        S = load_json(sp) if os.path.exists(sp) else None
    except Exception as e:
        S = None; o['src_err'] = str(e)
    a = L.get('Meta(Acqusition)') or {}; r = L.get('Meta(Refine)') or {}; n = L.get('Annotation') or {}
    o['keys'] = sorted(L); o['akeys'] = sorted(n)
    for k in ('doc_id', 'doc_category', 'doc_type', 'doc_name', 'author', 'publisher', 'publisher_year', 'doc_origin'):
        o[k] = a.get(k)
    o['passage_id'] = r.get('passage_id'); P = r.get('passage') or ''
    o['plen'] = len(P); o['pcnt'] = r.get('passage_Cnt'); o['phash'] = hsha(ws(P))
    for k in ('summary1', 'summary2', 'summary3'):
        v = n.get(k); o[k + '_len'] = len(v) if isinstance(v, str) else None
    s1 = n.get('summary1') or ''; s2 = n.get('summary2'); s3 = n.get('summary3')
    o['s1_nsent'] = len([x for x in re.split(r'(?<=[.?!])\s+', s1.strip()) if x])
    # 생성요약 summary1 의 원문 복사 정도: 원문에 그대로 있는가, 문장 포함
    o['s1_in_passage'] = ws(s1) in ws(P) if s1 else None
    pw = set(ws(P).split()); s1w = ws(s1).split()
    o['s1_word_in_p'] = round(sum(1 for w in s1w if w in pw) / len(s1w), 3) if s1w else None
    # 추출요약 summary2/3: 문장이 원문에 있는가
    for k, v in (('summary2', s2), ('summary3', s3)):
        if isinstance(v, str) and v.strip():
            ss = sents(v); hit = sum(1 for x in ss if ws(x) in ws(P))
            o[k + '_sent_hit'] = (hit, len(ss)); o[k + '_ns_in_p'] = nospace(v) in nospace(P)
    o['nfd'] = nfd_ratio(P) > 0.01; o['eoj'] = eojeol_len(P)
    pc = collections.Counter(); pii_count(P, pc); o['pii'] = dict(pc)
    o['mask'] = len(MASK.findall(P))
    # 원천 대조
    if S is None: o['src'] = '원천 없음'
    else:
        Lw = {k: v for k, v in L.items() if k != 'Annotation'}
        if Lw == S: o['src'] = '라벨−Annotation = 원천(완전 동일)'
        else:
            sa = S.get('Meta(Acqusition)'); sr = S.get('Meta(Refine)') or {}
            rel = cmp_text(P, sr.get('passage') or '')
            o['src'] = f'다름: meta {"같음" if sa == a else "다름"}, passage {rel}, srckeys {sorted(S)}'
    o['s1'] = s1; o['s2'] = s2; o['s3'] = s3; o['P'] = P
    return o

def main():
    rows = [r for r in members(R) if r['kind'] == '라벨']
    srcrows = [r for r in members(R) if r['kind'] == '원천']
    with ProcessPoolExecutor(48) as ex:
        res = list(ex.map(one, rows, chunksize=500))
    out = {'label_files': len(rows), 'source_files': len(srcrows),
           'label_bytes': sum(int(r['size']) for r in rows), 'source_bytes': sum(int(r['size']) for r in srcrows)}
    errs = [r for r in res if 'err' in r]; out['label_parse_errors'] = len(errs)
    res = [r for r in res if 'err' not in r]
    C = collections.Counter
    out['top_keys'] = top(C(tuple(r['keys']) for r in res)); out['annot_keys'] = top(C(tuple(r['akeys']) for r in res))
    out['src_relation'] = top(C(r['src'] for r in res))
    lab_names = set(os.path.basename(r['path']) for r in rows)
    src_names = set(os.path.basename(r['path']) for r in srcrows)
    out['src_only_names'] = len(src_names - lab_names); out['label_only_names'] = len(lab_names - src_names)
    out['split'] = dict(C(r['split'] for r in res))
    out['doc_type'] = top(C(r['doc_type'] for r in res)); out['sub'] = top(C((r['dtfolder'], r['sub']) for r in res), 40)
    out['dtfolder_vs_doctype_mismatch'] = sum(1 for r in res if r['dtfolder'].split('.')[-1] != r['doc_type'])
    out['doc_category'] = top(C(r['doc_category'] for r in res))
    out['doc_origin'] = top(C((r['doc_type'], r['doc_origin']) for r in res), 60)
    out['publisher'] = top(C((r['doc_type'], r['publisher']) for r in res), 60)
    out['publisher_year'] = top(C(str(r['publisher_year'])[:4] for r in res), 40)
    docs = collections.defaultdict(list)
    for r in res: docs[r['doc_id']].append(r)
    out['docs'] = len(docs); out['passages_per_doc'] = Dist(); [out['passages_per_doc'].add(len(v)) for v in docs.values()]
    out['passages_per_doc'] = out['passages_per_doc'].out()
    out['docs_by_type'] = top(C(v[0]['doc_type'] for v in docs.values()))
    # split 누출: 같은 doc_id / 같은 passage 해시가 양쪽
    dsp = collections.defaultdict(set); psp = collections.defaultdict(set)
    for r in res: dsp[r['doc_id']].add(r['split']); psp[r['phash']].add(r['split'])
    out['docs_both_splits'] = sum(1 for v in dsp.values() if len(v) > 1)
    out['docs_both_splits_by_type'] = top(C(docs[d][0]['doc_type'] for d, v in dsp.items() if len(v) > 1))
    out['passage_hash_both_splits'] = sum(1 for v in psp.values() if len(v) > 1)
    ph = C(r['phash'] for r in res); out['passage_unique'] = len(ph); out['passage_dup_records'] = sum(v - 1 for v in ph.values() if v > 1)
    # 같은 passage 가 20per·2~3sent 양쪽에 있는가(같은 원문에 두 종류 요약)
    pid = collections.defaultdict(set)
    for r in res: pid[r['passage_id']].add(r['sub'])
    out['passage_id_unique'] = len(pid); out['passage_id_both_subs'] = sum(1 for v in pid.values() if len(v) > 1)
    out['passage_len'] = Dist(); [out['passage_len'].add(r['plen']) for r in res]; out['passage_len'] = out['passage_len'].out()
    out['passage_len_by_type'] = {t: (lambda d: ([d.add(r['plen']) for r in res if r['doc_type'] == t], d.out())[1])(Dist()) for t, _ in C(r['doc_type'] for r in res).items()}
    out['passage_cnt_mismatch'] = sum(1 for r in res if r['pcnt'] is not None and r['pcnt'] != r['plen'])
    upchars = {}; 
    for r in res: upchars[r['phash']] = r['plen']
    out['unique_passage_chars'] = sum(upchars.values()); out['all_passage_chars'] = sum(r['plen'] for r in res)
    for k in ('summary1', 'summary2', 'summary3'):
        d = Dist(); [d.add(r[k + '_len']) for r in res]; out[k + '_len'] = d.out()
        out[k + '_present'] = sum(1 for r in res if r[k + '_len'])
    out['summary_chars'] = sum((r['summary1_len'] or 0) + (r['summary2_len'] or 0) + (r['summary3_len'] or 0) for r in res)
    out['s2_s3_combo'] = top(C((r['sub'], bool(r['summary2_len']), bool(r['summary3_len'])) for r in res))
    out['s1_nsent'] = top(C(r['s1_nsent'] for r in res))
    out['s1_verbatim_in_passage'] = sum(1 for r in res if r['s1_in_passage'])
    d = Dist(); [d.add(r['s1_word_in_p']) for r in res]; out['s1_word_overlap'] = d.out()
    for k in ('summary2', 'summary3'):
        xs = [r for r in res if k + '_sent_hit' in r]
        out[k + '_extractive'] = {'n': len(xs), 'all_sents_in_passage': sum(1 for r in xs if r[k + '_sent_hit'][0] == r[k + '_sent_hit'][1]),
                                  'nospace_substring': sum(1 for r in xs if r[k + '_ns_in_p'])}
    # summary3 = 20% 비율 확인
    rat = Dist(); [rat.add(round(r['summary3_len'] / r['plen'], 2)) for r in res if r['summary3_len'] and r['plen']]
    out['summary3_ratio'] = rat.out()
    out['s1_dup_records'] = sum(v - 1 for v in C(ws(r['s1']) for r in res).values() if v > 1)
    out['nfd_records'] = sum(1 for r in res if r['nfd']); out['eojeol_gt45'] = sum(1 for r in res if r['eoj'] > 4.5)
    pc = C(); [pc.update(r['pii']) for r in res]; out['pii_rule_hits'] = dict(pc)
    out['pii_records'] = sum(1 for r in res if r['pii']); out['mask_records'] = sum(1 for r in res if r['mask'])
    out['mask_by_type'] = top(C(r['doc_type'] for r in res if r['mask']))
    out['empty_passage'] = sum(1 for r in res if r['plen'] == 0); out['empty_s1'] = sum(1 for r in res if not r['summary1_len'])
    # 치안 키워드(원문)
    KW = re.compile(r'경찰|치안|범죄|수사|112|피해자|검찰|교통사고|실종|폭력|마약|사기')
    out['police_kw_records'] = sum(1 for r in res if KW.search(r['P'])); out['police_kw_by_type'] = top(C(r['doc_type'] for r in res if KW.search(r['P'])))
    out['police_strict_records'] = sum(1 for r in res if re.search(r'경찰|치안', r['P']))
    # 공공 문서 이름(016 대조용)
    with open(f'{OUT}/parts/022_docs.tsv', 'w', encoding='utf-8') as f:
        for d, v in docs.items():
            f.write('\t'.join([d, v[0]['doc_type'] or '', v[0]['doc_origin'] or '', str(v[0]['publisher'] or ''), str(v[0]['publisher_year'] or ''), (v[0]['doc_name'] or '').replace('\t', ' ')]) + '\n')
    # 표본: 5건(무작위) + 생성요약 품질 검토용 20건(유형 층화 2건씩)
    rnd = random.Random(SEED)
    smp = rnd.sample(res, 5)
    write_samples(KEY, [{'file': s['path'], 'split': s['split'], 'sub': s['sub'], 'doc_type': s['doc_type'], 'doc_name': s['doc_name'],
                         'doc_origin': s['doc_origin'], 'publisher': s['publisher'], 'passage': s['P'], 'summary1': s['s1'], 'summary2': s['s2'], 'summary3': s['s3']} for s in smp])
    rev = []
    for t, _ in sorted(C(r['doc_type'] for r in res).items()):
        xs = [r for r in res if r['doc_type'] == t]
        for s in rnd.sample(xs, 2):
            rev.append({'file': s['path'], 'doc_type': t, 'passage': s['P'], 'summary1': s['s1'], 'summary2': s['s2'], 'summary3': s['s3']})
    with open(f'{OUT}/parts/022_s1_review20.jsonl', 'w', encoding='utf-8') as f:
        for x in rev: f.write(json.dumps(x, ensure_ascii=False) + '\n')
    # 토큰 실측 입력: 고유 원문 400 + 요약 400
    write_tok_input(KEY, [s['P'] for s in rnd.sample(res, 400)])
    write_tok_input(KEY + '__summary', [s['s1'] + '\n' + (s['s2'] or s['s3'] or '') for s in rnd.sample(res, 400)])
    # 원천 대조가 다른 것 표본
    out['src_diff_examples'] = [{'path': r['path'], 'rel': r['src']} for r in res if not r['src'].startswith('라벨−')][:20]
    out['errors'] = [r['err'] for r in errs][:10]
    write_part(KEY, out)
    print(json.dumps({k: v for k, v in out.items() if k not in ('doc_origin', 'publisher', 'publisher_year', 'passage_len_by_type')}, ensure_ascii=False, indent=0, default=str)[:7000])

if __name__ == '__main__':
    main()
