"""023 국회 회의록 기반 지식검색 — LAB json·SLAB json·원천 xlsx 전수(병렬). 사용: python3 -I p_023.py (openpyxl 필요)"""
import sys; sys.path.insert(0, '/DATA/police-model/scripts/research/2026-10-17_new_corpora_scan')
from sc import *
from multiprocessing import Pool
import warnings

KEY = 'aihub_assembly'
ROOT = f'{CORPUS}/replay/국회_회의록_기반_지식검색_데이터'
SAFETY = re.compile(r'행정안전|안전행정|행정자치|내무|치안|경찰|재해|재난|안전')

def read_xlsx(p):
    import openpyxl
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        wb = openpyxl.load_workbook(p, read_only=True)
        out = {'sheets': [ws.title for ws in wb.worksheets]}
        ws = wb.worksheets[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
    out['header'] = rows[0] if rows else None
    out['rows'] = rows[1:]
    return out

def work(args):
    lp, sp = args
    L = load_json(lp)
    r = {'lab': os.path.basename(lp)}
    try:
        X = read_xlsx(sp)
    except Exception as e:
        r['xlsx_err'] = repr(e)[:200]; X = None
    q = (L.get('question') or {}).get('comment') or ''
    a = (L.get('answer') or {}).get('comment') or ''
    ctx = L.get('context') or ''
    r.update(qna_type=L.get('qna_type'), meeting=L.get('meeting_name'), committee=L.get('committee_name'),
             gen=L.get('generation_number'), year=(re.match(r'(\d{4})', L.get('date') or '') or [None, None])[1],
             conf=L.get('conference_number'), law=bool(L.get('law')),
             ctx_len=len(ctx), q_len=len(q), a_len=len(a), learn_len=len(L.get('context_learn') or ''),
             sq_len=len((L.get('context_summary') or {}).get('summary_q') or ''),
             sa_len=len((L.get('context_summary') or {}).get('summary_a') or ''),
             ctx_eq_qa=ws(ctx) == ws(q + ' ' + a), ctx_h=hsha(ws(ctx)), qa_h=hsha(ws(q) + '|' + ws(a)),
             original_kind='url' if (L.get('original') or '').startswith('http') else ('empty' if not L.get('original') else 'text'),
             filename_match=(L.get('filename') == os.path.basename(sp)))
    if X:
        rows = X['rows']
        qa_col = [str(x[0]) if x and x[0] is not None else '' for x in rows]
        texts = [str(x[15]) if len(x) > 15 and x[15] is not None else '' for x in rows]
        r['x_ncol'] = len(X['header'] or []); r['x_nrows'] = len(rows); r['x_pattern'] = ''.join(c[:1] for c in qa_col)
        r['x_sheets'] = len(X['sheets'])
        xq = ' '.join(t for c, t in zip(qa_col, texts) if c.startswith('Q'))
        xa = ' '.join(t for c, t in zip(qa_col, texts) if c.startswith('A'))
        xall = ' '.join(texts)
        r['x_chars'] = len(xall)
        r['rel_q'] = cmp_text(q, xq); r['rel_a'] = cmp_text(a, xa); r['rel_ctx'] = cmp_text(ctx, xall)
        r['x_header'] = '|'.join(str(h) for h in (X['header'] or []))
    return r

def slab(p):
    d = load_json(p)
    return {'id': d.get('id'), 'meeting': d.get('meeting_name'), 'committee': d.get('committee_name'),
            'speaking_count': d.get('speaking_count'), 'token_count': d.get('token_count'), 'keys': tuple(d.keys())}

def main():
    rows = members(ROOT)
    lab = {}; src = {}; sl = []; split = {}
    for r in rows:
        b = os.path.basename(r['path'])
        if b.startswith('SLAB_'): sl.append(f'{ROOT}/{r["path"]}'); continue
        stem = re.sub(r'^(LAB|SRC)_', '', os.path.splitext(b)[0])
        (lab if r['kind'] == '라벨' else src)[stem] = r
        split[(r['kind'], stem)] = r['split']
    both = sorted(set(lab) & set(src))
    with Pool(64) as p:
        res = p.map(work, [(f'{ROOT}/{lab[s]["path"]}', f'{ROOT}/{src[s]["path"]}') for s in both], chunksize=32)
        sres = p.map(slab, sl, chunksize=64)
    for r, s in zip(res, both):
        r['split'] = lab[s]['split']; r['src_split'] = src[s]['split']
    C = lambda k: collections.Counter(r.get(k) for r in res)
    conf_split = collections.defaultdict(set)
    for r in res: conf_split[r['conf']].add(r['split'])
    ctxh = collections.Counter(r['ctx_h'] for r in res); qah = collections.Counter(r['qa_h'] for r in res)
    rnd = random.Random(SEED); s200 = rnd.sample(range(len(res)), 200)
    committees = collections.Counter(r['committee'] for r in res)
    safety_pairs = sum(v for k, v in committees.items() if k and SAFETY.search(k))
    meet_conf = {}
    for r in res: meet_conf[r['conf']] = r['committee']
    safety_meet = sum(1 for c in meet_conf.values() if c and SAFETY.search(c))
    D = {k: Dist() for k in ['ctx_len', 'q_len', 'a_len', 'learn_len', 'sq_len', 'sa_len', 'x_nrows', 'x_chars']}
    for r in res:
        for k in D: D[k].add(r.get(k))
    slab_conf = set(x['id'] for x in sres)
    part = {
        'key': KEY, 'root': ROOT,
        'files': {'LAB': len(lab), 'SRC_xlsx': len(src), 'paired': len(both), 'SLAB': len(sl)},
        'split_LAB': dict(C('split')), 'split_mismatch_lab_src': sum(1 for r in res if r['split'] != r['src_split']),
        'xlsx_err': sum(1 for r in res if 'xlsx_err' in r), 'xlsx_header': top(C('x_header'), 3), 'xlsx_sheets': dict(C('x_sheets')),
        'xlsx_row_pattern': top(C('x_pattern'), 10),
        'rel_question_vs_xlsxQ_all': dict(C('rel_q')), 'rel_answer_vs_xlsxA_all': dict(C('rel_a')),
        'rel_context_vs_xlsx_all': dict(C('rel_ctx')),
        'rel_sample200': {'q': dict(collections.Counter(res[i].get('rel_q') for i in s200)),
                          'a': dict(collections.Counter(res[i].get('rel_a') for i in s200)),
                          'ctx': dict(collections.Counter(res[i].get('rel_ctx') for i in s200))},
        'context_eq_q_plus_a': dict(C('ctx_eq_qa')), 'original_kind': dict(C('original_kind')), 'filename_match': dict(C('filename_match')),
        'qna_type': dict(C('qna_type')), 'meeting_name': top(C('meeting'), 10), 'generation': sorted(C('gen').items(), key=lambda x: str(x[0])),
        'year': sorted(C('year').items(), key=lambda x: str(x[0])), 'law_nonempty': dict(C('law')),
        'committee_top': top(committees, 40), 'committee_n': len(committees),
        'safety_committee_pairs': safety_pairs, 'safety_committee_meetings': safety_meet, 'meetings_with_pairs': len(meet_conf),
        'safety_committee_list': top(collections.Counter({k: v for k, v in committees.items() if k and SAFETY.search(k)}), 40),
        'dist': {k: v.out() for k, v in D.items()},
        'chars_total': {k: sum(r.get(k) or 0 for r in res) for k in ['ctx_len', 'q_len', 'a_len', 'learn_len', 'sq_len', 'sa_len', 'x_chars']},
        'dup': {'context_dup_extra': sum(v - 1 for v in ctxh.values() if v > 1), 'qa_dup_extra': sum(v - 1 for v in qah.values() if v > 1),
                'meetings_in_both_splits': sum(1 for v in conf_split.values() if len(v) > 1), 'meetings': len(conf_split)},
        'slab': {'n': len(sres), 'keys': top(collections.Counter(x['keys'] for x in sres), 3),
                 'meeting': top(collections.Counter(x['meeting'] for x in sres), 10),
                 'token_count': Dist(), 'conf_with_LAB': len(slab_conf & set(meet_conf)), 'LAB_conf_without_SLAB': len(set(meet_conf) - slab_conf)},
        'bytes': {'src_xlsx': sum(int(src[s]['size']) for s in src), 'LAB': sum(int(lab[s]['size']) for s in lab),
                  'SLAB': sum(int(r['size']) for r in rows if os.path.basename(r['path']).startswith('SLAB_'))},
    }
    td = Dist()
    for x in sres: td.add(x['token_count'])
    part['slab']['token_count'] = td.out()
    write_part(KEY, part)
    rnd = random.Random(SEED + 1); pick = rnd.sample(both, 5); smp = []
    for s in pick:
        X = read_xlsx(f'{ROOT}/{src[s]["path"]}')
        smp.append({'label_path': lab[s]['path'], 'label': trunc(load_json(f'{ROOT}/{lab[s]["path"]}'), 800),
                    'source_path': src[s]['path'], 'source_xlsx': trunc({'header': X['header'], 'rows': X['rows']}, 800)})
    smp.append({'slab_path': sl[0], 'slab': load_json(sl[0])})
    write_samples(KEY, smp)
    tp = rnd.sample(both, 300)
    write_tok_input(KEY, [load_json(f'{ROOT}/{lab[s]["path"]}').get('context') or '' for s in tp])
    print(json.dumps({k: v for k, v in part.items() if k not in ('committee_top',)}, ensure_ascii=False, indent=0, default=str)[:7000])

if __name__ == '__main__':
    main()
