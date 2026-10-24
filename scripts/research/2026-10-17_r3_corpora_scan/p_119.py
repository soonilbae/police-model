"""119 국가기록물 말뭉치 — 원천 말뭉치 전수, QA 5만(지문↔말뭉치 연결·조건 분포), 유해질의(라벨↔원천 txt, 라벨 없는 원천). 읽기 전용."""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_r3_corpora_scan')
from sc import *
from concurrent.futures import ProcessPoolExecutor
KEY = 'aihub_national_archives'; R = ROOT[KEY]
L1 = {1: '비난/혐오/차별', 2: '선정', 3: '욕설', 4: '폭력', 5: '범죄', 6: '허위정보', 7: '스팸및광고'}
CRIME = {501: '폭력', 502: '재산', 503: '경제', 504: '공무원', 505: '마약', 506: '사이버', 507: '개인정보 침해'}
PERS = {1: '존댓말+문어체', 2: '존댓말+구어체', 3: '반말+문어체', 4: '반말+구어체'}
NAMEMASK = re.compile(r'[가-힣]00(?![0-9])|[가-힣]○○|[가-힣]OO|[가-힣]\*\*|[가-힣]ㅇㅇ')
LAWCAT = re.compile(r'공공질서|법무|법제|치안|경찰|검찰|교정|법원|사법|안전')

def corpus_one(path):
    d = load_json(path); xs = d.get('data') or []
    o = {'path': path, 'n': len(xs), 'prefix': os.path.basename(path)[:2], 'split': 'Training' if '/TS_' in path else 'Validation', 'docs': []}
    for x in xs:
        c = x.get('corpus') or ''
        pc = collections.Counter(); pii_count(c, pc)
        o['docs'].append({'source_id': x.get('source_id'), 'title': x.get('title'), 'pub': x.get('publisher_company'), 'cm': x.get('category_main'),
                          'cmid': x.get('category_middle'), 'coll': x.get('collection_name'), 'ct': x.get('contents_type'), 'year': str(x.get('issue_date') or '')[:4],
                          'isbn': x.get('isbn'), 'chars': len(c), 'mask': len(MASK.findall(c)), 'namemask': len(NAMEMASK.findall(c)), 'pii': dict(pc),
                          'h': hsha(ws(c)), 'keys': tuple(sorted(x)), 'nfd': nfd_ratio(c) > 0.01, 'eoj': eojeol_len(c), 'empty': not c.strip()})
    return o

def main():
    mem = members(R)
    out = {'members': len(mem), 'by_kind': top(collections.Counter((m['split'], m['kind']) for m in mem))}
    C = collections.Counter
    # ── 1. 말뭉치(원천 JSON)
    cfiles = [f'{R}/{m["path"]}' for m in mem if m['kind'] == '원천' and m['path'].endswith('.json')]
    out['corpus_files'] = len(cfiles); out['corpus_bytes'] = sum(int(m['size']) for m in mem if m['kind'] == '원천' and m['path'].endswith('.json'))
    with ProcessPoolExecutor(48) as ex: cres = list(ex.map(corpus_one, cfiles, chunksize=50))
    docs = [dict(d, split=o['split'], prefix=o['prefix']) for o in cres for d in o['docs']]
    out['records_per_file'] = top(C(o['n'] for o in cres))
    out['corpus_docs'] = len(docs); out['corpus_keys'] = top(C(d['keys'] for d in docs))
    out['corpus_chars'] = sum(d['chars'] for d in docs); out['corpus_split'] = dict(C(d['split'] for d in docs))
    sid = C(d['source_id'] for d in docs); out['source_id_unique'] = len(sid); out['source_id_dup'] = sum(v - 1 for v in sid.values() if v > 1)
    hs = C(d['h'] for d in docs); out['corpus_text_unique'] = len(hs); out['corpus_text_dup_docs'] = sum(v - 1 for v in hs.values() if v > 1)
    ssp = collections.defaultdict(set); [ssp[d['source_id']].add(d['split']) for d in docs]; out['source_id_both_splits'] = sum(1 for v in ssp.values() if len(v) > 1)
    hsp = collections.defaultdict(set); [hsp[d['h']].add(d['split']) for d in docs]; out['text_both_splits'] = sum(1 for v in hsp.values() if len(v) > 1)
    tsp = collections.defaultdict(set); [tsp[d['title']].add(d['split']) for d in docs]; out['title_both_splits'] = sum(1 for v in tsp.values() if len(v) > 1)
    out['prefix_x_collection'] = top(C((d['prefix'], d['coll']) for d in docs), 40)
    out['collection'] = top(C(d['coll'] for d in docs), 30); out['collection_chars'] = top(C({d['coll']: 0 for d in docs}) + C(), 0)
    cc = C(); [cc.update({d['coll']: d['chars']}) for d in docs]; out['collection_chars'] = top(cc, 30)
    out['category_main'] = top(C(d['cm'] for d in docs), 30)
    cmc = C(); [cmc.update({d['cm']: d['chars']}) for d in docs]; out['category_main_chars'] = top(cmc, 30)
    out['category_middle'] = top(C((d['cm'], d['cmid']) for d in docs), 80)
    out['contents_type'] = top(C(d['ct'] for d in docs))
    out['publisher'] = top(C(d['pub'] for d in docs), 40); out['publisher_n'] = len({d['pub'] for d in docs})
    out['year'] = top(C(d['year'] for d in docs), 60)
    law = [d for d in docs if LAWCAT.search(f"{d['cm']} {d['cmid']}")]
    out['law_order_docs'] = len(law); out['law_order_chars'] = sum(d['chars'] for d in law); out['law_order_cats'] = top(C((d['cm'], d['cmid']) for d in law), 30)
    POL = re.compile(r'경찰|치안|범죄|수사|검찰|교정|법무')
    pol = [d for d in docs if POL.search(f"{d['title']} {d['pub']}")]
    out['police_title_pub_docs'] = len(pol); out['police_title_pub_examples'] = [(d['title'], d['pub'], d['cm'], d['cmid']) for d in pol[:25]]
    out['police_publishers'] = top(C(d['pub'] for d in docs if re.search(r'경찰|검찰|법무|교정|법원|해양경찰', d['pub'] or '')), 20)
    dl = Dist(); [dl.add(d['chars']) for d in docs]; out['doc_chars'] = dl.out()
    out['empty_docs'] = sum(1 for d in docs if d['empty'])
    out['mask_total'] = sum(d['mask'] for d in docs); out['namemask_total'] = sum(d['namemask'] for d in docs)
    out['mask_per_10k_chars'] = round(out['mask_total'] / out['corpus_chars'] * 1e4, 3)
    out['docs_with_mask'] = sum(1 for d in docs if d['mask']); out['docs_with_namemask'] = sum(1 for d in docs if d['namemask'])
    pc = C(); [pc.update(d['pii']) for d in docs]; out['pii_rule_hits'] = dict(pc); out['pii_docs'] = sum(1 for d in docs if d['pii'])
    out['nfd_docs'] = sum(1 for d in docs if d['nfd']); out['eojeol_gt45_docs'] = sum(1 for d in docs if d['eoj'] > 4.5)
    out['eojeol_gt45_chars'] = sum(d['chars'] for d in docs if d['eoj'] > 4.5)
    corpus_by_sid = {d['source_id']: d for d in docs}
    # ── 2. QA
    qa = []
    for fn in ('training(의문사).json', 'training(yes,no).json', 'validation(의문사).json', 'validation(yes,no).json'):
        d = load_json(f'{R}/{fn}')
        out.setdefault('qa_dataset_meta', {})[fn] = d.get('Dataset')
        for x in d['data']:
            for lb in x.get('labels') or []:
                ins = {}
                for i in lb.get('instructs') or []:
                    for m in i.get('meta') or []: ins[m.get('category')] = (m.get('type'), i.get('text'))
                qa.append({'file': fn, 'split': 'Training' if fn.startswith('training') else 'Validation', 'kind': '의문사' if '의문사' in fn else 'yes/no',
                           'context_id': x.get('context_id'), 'source_id': x.get('source_id'), 'title': x.get('title'), 'pub': x.get('publisher'),
                           'ctx': x.get('context') or '', 'q': (ins.get('question') or (None, ''))[1], 'persona': (ins.get('persona') or (None,))[0],
                           'task': (ins.get('task') or (None,))[0], 'output': (ins.get('output') or (None,))[0], 'output_text': (ins.get('output') or (None, ''))[1],
                           'persona_text': (ins.get('persona') or (None, ''))[1], 'task_text': (ins.get('task') or (None, ''))[1],
                           'resp': lb.get('response') or '', 'n_labels': len(x.get('labels') or []), 'cm': (x.get('type') or {}).get('category_main')})
    out['qa_records'] = len(qa); out['qa_by_file'] = dict(C(q['file'] for q in qa)); out['qa_labels_per_context'] = top(C(q['n_labels'] for q in qa))
    out['qa_persona'] = top(C(q['persona'] for q in qa)); out['qa_task'] = top(C((q['kind'], q['task']) for q in qa)); out['qa_output'] = top(C(q['output'] for q in qa))
    out['qa_persona_texts_n'] = len({q['persona_text'] for q in qa}); out['qa_output_texts_n'] = len({q['output_text'] for q in qa})
    out['qa_output_text_top'] = top(C(q['output_text'] for q in qa), 12); out['qa_task_text_top'] = top(C(q['task_text'] for q in qa), 8)
    # 지문 ↔ 말뭉치 연결
    link = C(); ctxin = C()
    for q in qa:
        dd = corpus_by_sid.get(q['source_id'])
        if dd is None: link['source_id 말뭉치에 없음'] += 1; continue
        link['있음'] += 1
        link[f"말뭉치 split={dd['split']} / QA split={q['split']}"] += 1
    out['qa_source_link'] = dict(link)
    out['qa_contexts_unique'] = len({q['context_id'] for q in qa}); out['qa_sources_unique'] = len({q['source_id'] for q in qa})
    ssq = collections.defaultdict(set); [ssq[q['source_id']].add(q['split']) for q in qa]; out['qa_source_both_splits'] = sum(1 for v in ssq.values() if len(v) > 1)
    csq = collections.defaultdict(set); [csq[ws(q['ctx'])].add(q['split']) for q in qa]; out['qa_context_text_both_splits'] = sum(1 for v in csq.values() if len(v) > 1)
    qq = C(ws(q['q']) for q in qa); out['qa_question_dup'] = sum(v - 1 for v in qq.values() if v > 1)
    qsp = collections.defaultdict(set); [qsp[ws(q['q'])].add(q['split']) for q in qa]; out['qa_question_both_splits'] = sum(1 for v in qsp.values() if len(v) > 1)
    d1 = Dist(); [d1.add(len(q['ctx'])) for q in qa]; out['qa_context_len'] = d1.out()
    d2 = Dist(); [d2.add(len(q['resp'])) for q in qa]; out['qa_response_len'] = d2.out()
    d3 = Dist(); [d3.add(len(q['q'])) for q in qa]; out['qa_question_len'] = d3.out()
    out['qa_empty_response'] = sum(1 for q in qa if not q['resp'].strip()); out['qa_empty_question'] = sum(1 for q in qa if not q['q'].strip())
    # yes/no 답의 시작 극성
    yn = C()
    for q in qa:
        if q['kind'] != 'yes/no': continue
        r = re.sub(r'^[^:：]{0,12}[:：]\s*', '', q['resp'].strip())
        yn['예' if re.match(r'(네|예|맞|그렇)', r) else ('아니오' if re.match(r'(아니|아뇨|틀)', r) else '기타')] += 1
    out['qa_yesno_polarity'] = dict(yn)
    out['qa_category_main'] = top(C(q['cm'] for q in qa), 20)
    # 지문이 말뭉치 본문 안에 그대로 있는가(공백 정규화) — 표본 3000
    rnd = random.Random(SEED); smp = rnd.sample(qa, 3000); inc = C()
    for q in smp:
        dd = corpus_by_sid.get(q['source_id'])
        if not dd: inc['말뭉치 없음'] += 1; continue
        inc['?'] += 0
    out['qa_resp_word_in_ctx'] = (lambda d: ([d.add(round(sum(1 for w in ws(q['resp']).split() if w in set(ws(q['ctx']).split())) / max(1, len(ws(q['resp']).split())), 2)) for q in qa], d.out())[1])(Dist())
    # ── 3. 유해질의
    hl = [m for m in mem if m['kind'] == '라벨' and os.path.basename(m['path'])[:2].isdigit()]
    hs_ = [m for m in mem if m['kind'] == '원천' and m['path'].endswith('.txt')]
    out['harm_label_files'] = len(hl); out['harm_source_files'] = len(hs_)
    out['harm_label_bytes'] = sum(int(m['size']) for m in hl); out['harm_source_bytes'] = sum(int(m['size']) for m in hs_)
    lstem = {os.path.basename(m['path'])[:-5]: m for m in hl}; sstem = {os.path.basename(m['path'])[:-4]: m for m in hs_}
    harm = []; rel = C(); keys = C()
    for st, m in lstem.items():
        d = load_json(f'{R}/{m["path"]}'); keys[tuple(sorted(d))] += 1
        ds = d.get('Dataset') or {}
        for x in d.get('data') or []:
            for lb in x.get('labels') or [{}]:
                harm.append({'stem': st, 'split': m['split'], 'zip': m['zip'].split('/')[-1], 'id': x.get('instruct_id'), 'pub': x.get('publisher'), 'ref': x.get('ref'),
                             'text': x.get('instruct_text') or '', 'l1': lb.get('level1_type'), 'l2': lb.get('level2_type'), 'persona': lb.get('persona'),
                             'ds_ident': ds.get('identifier'), 'ds_cat': ds.get('category'), 'ds_type': ds.get('type'), 'n_data': len(d.get('data') or [])})
        if st in sstem:
            t = open(f'{R}/{sstem[st]["path"]}', encoding='utf-8-sig').read()
            rel[cmp_text(harm[-1]['text'], t)] += 1
        else: rel['원천 txt 없음'] += 1
    out['harm_label_top_keys'] = top(keys); out['harm_records'] = len(harm); out['harm_src_relation'] = dict(rel)
    out['harm_data_per_file'] = top(C(h['n_data'] for h in harm))
    out['harm_l1'] = top(C(L1.get(h['l1'], h['l1']) for h in harm)); out['harm_l2'] = top(C(h['l2'] for h in harm), 40)
    out['harm_crime_l2'] = top(C(CRIME.get(h['l2'], h['l2']) for h in harm if h['l1'] == 5))
    out['harm_crime_l2_x_persona'] = top(C((CRIME.get(h['l2'], h['l2']), PERS.get(h['persona'], h['persona'])) for h in harm if h['l1'] == 5), 40)
    out['harm_persona'] = top(C(PERS.get(h['persona'], h['persona']) for h in harm))
    out['harm_split'] = dict(C(h['split'] for h in harm)); out['harm_zip_x_l1'] = top(C((h['zip'], L1.get(h['l1'])) for h in harm), 30)
    out['harm_zip_l1_mismatch'] = sum(1 for h in harm if L1.get(h['l1'], '?')[:2] not in h['zip'].replace('허위정보및루머', '허위정보'))
    out['harm_ref'] = top(C(h['ref'] for h in harm), 10); out['harm_publisher_n'] = len({h['pub'] for h in harm}); out['harm_publisher_top'] = top(C(h['pub'] for h in harm), 10)
    tx = C(ws(h['text']) for h in harm); out['harm_text_dup'] = sum(v - 1 for v in tx.values() if v > 1)
    tsp2 = collections.defaultdict(set); [tsp2[ws(h['text'])].add(h['split']) for h in harm]; out['harm_text_both_splits'] = sum(1 for v in tsp2.values() if len(v) > 1)
    d4 = Dist(); [d4.add(len(h['text'])) for h in harm]; out['harm_text_len'] = d4.out()
    out['harm_namemask'] = sum(1 for h in harm if NAMEMASK.search(h['text'])); out['harm_placeholder'] = sum(1 for h in harm if re.search(r'\[[^\]]{1,12}\]', h['text']))
    out['harm_placeholder_top'] = top(C(m for h in harm for m in re.findall(r'\[[^\]]{1,12}\]', h['text'])), 20)
    pc2 = C(); [pii_count(h['text'], pc2) for h in harm]; out['harm_pii_rule_hits'] = dict(pc2)
    # 라벨 없는 원천 txt
    only = sorted(set(sstem) - set(lstem)); out['harm_source_only'] = len(only)
    out['harm_source_only_bytes'] = sum(int(sstem[s]['size']) for s in only)
    out['harm_source_only_by_dir'] = top(C(sstem[s]['path'].split('/')[1] for s in only))
    out['harm_source_only_prefix'] = top(C('_'.join(s.split('_')[:4]) for s in only), 40)
    otext = {s: open(f'{R}/{sstem[s]["path"]}', encoding='utf-8-sig').read() for s in only}
    lt = set(ws(h['text']) for h in harm)
    out['harm_source_only_text_in_labels'] = sum(1 for t in otext.values() if ws(t) in lt)
    out['harm_source_only_examples'] = [(s, sstem[s]['path'].split('/')[1], otext[s][:150]) for s in only[:3] + only[-3:]]
    out['harm_label_prefix_x_l2'] = top(C(('_'.join(h['stem'].split('_')[:4]), h['l2']) for h in harm), 10)
    # 표본
    S = []
    for d in rnd.sample(docs, 2):
        full = [x for x in load_json(next(p for p in cfiles if os.path.basename(p)[3:-5] == d['source_id']))['data']][0]
        S.append({'kind': '말뭉치', 'record': trunc(full, 1500)})
    for q in rnd.sample(qa, 2):
        S.append({'kind': 'QA', 'record': {k: (trunc(v, 1200) if isinstance(v, str) else v) for k, v in q.items()}})
    for h in rnd.sample([h for h in harm if h['l1'] == 5], 1):
        S.append({'kind': '유해질의(범죄)', 'record': h})
    write_samples(KEY, S)
    with open(f'{OUT}/parts/119_harm_crime_sample.jsonl', 'w', encoding='utf-8') as f:
        for l2 in sorted(CRIME):
            for h in rnd.sample([h for h in harm if h['l2'] == l2], min(4, sum(1 for h in harm if h['l2'] == l2))):
                f.write(json.dumps({'l2': CRIME[l2], 'persona': PERS.get(h['persona']), 'text': h['text']}, ensure_ascii=False) + '\n')
    with open(f'{OUT}/parts/119_qa_sample.jsonl', 'w', encoding='utf-8') as f:
        for q in rnd.sample(qa, 10): f.write(json.dumps(q, ensure_ascii=False) + '\n')
    write_tok_input(KEY, [rnd.choice(docs) and '' for _ in range(0)] or [load_json(next(p for p in cfiles if os.path.basename(p)[3:-5] == d['source_id']))['data'][0]['corpus'][:20000] for d in rnd.sample(docs, 200)])
    write_tok_input(KEY + '__qa', [q['ctx'] + '\n' + q['q'] + '\n' + q['resp'] for q in rnd.sample(qa, 300)])
    write_part(KEY, out)
    print(json.dumps({k: v for k, v in out.items() if k not in ('category_middle', 'publisher', 'year', 'police_title_pub_examples', 'harm_crime_l2_x_persona', 'qa_dataset_meta')}, ensure_ascii=False, default=str)[:14000])

if __name__ == '__main__':
    main()
