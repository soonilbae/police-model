"""SQuAD 모양 MRC(151 금융법률·016 행정문서) 프로파일. 사용: p_mrc.py <dataset_dir> <key> <outdir>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ddir, KEY, outdir = sys.argv[1:4]
files = sorted(f for f in os.listdir(ddir) if f.endswith('.json'))
out = {'dir': ddir, 'files': {}, 'subs': {}}
samples = {}
docs_by_split = collections.defaultdict(set); ctx_by_split = collections.defaultdict(set); ctxhash_by_split = collections.defaultdict(set)
qtext_by_split = collections.defaultdict(set)
agg = collections.OrderedDict()
for fn in files:
    m = re.match(r'^(TL|VL)_(.+)\.json$', fn); sp = 'Training' if m.group(1) == 'TL' else 'Validation'; typ = m.group(2)
    d = load_json(os.path.join(ddir, fn))
    k = f'{KEY}_{typ}'
    s = agg.setdefault(k, dict(files=[], split=collections.Counter(), doc_entries=0, docs=set(), contexts=set(), qas=0, schema_doc=Schema(), schema_qa=Schema(),
        qa_type=collections.Counter(), qlen=Dist(), alen=Dist(), ctxlen=Dist(), qa_per_ctx=Dist(), span_ok=0, span_ok_ctx_plus_table=0, span_bad=0, span_na=0, impossible=collections.Counter(),
        options_n=collections.Counter(), ans_in_options=0, ans_pos_in_options=collections.Counter(), clue=0, clue_in_ctx=0, cells=0, tbs=0, ans_text_top=collections.Counter(),
        doc_source=collections.Counter(), doc_class=collections.Counter(), dataset_meta=None, ctx_has_table_html=0, res=Reservoir(), dupq=collections.Counter()))
    s['files'].append(fn); s['dataset_meta'] = d.get('Dataset')
    for doc in d.get('data', []):
        s['doc_entries'] += 1; s['docs'].add(doc.get('doc_id')); docs_by_split[sp].add(doc.get('doc_id'))
        s['schema_doc'].add({kk: vv for kk, vv in doc.items() if kk != 'paragraphs'})
        s['doc_source'][doc.get('doc_source')] += 1
        dc = doc.get('doc_class') or {}; s['doc_class'][f"{dc.get('class')}/{dc.get('code')}"] += 1
        for p in doc.get('paragraphs', []):
            ctx = p.get('context') or ''; cid = p.get('context_id')
            s['contexts'].add(cid); ctx_by_split[sp].add(cid); ctxhash_by_split[sp].add(h8(ctx))
            s['ctxlen'].add(len(ctx)); qas = p.get('qas') or []; s['qa_per_ctx'].add(len(qas))
            if p.get('tbs'): s['tbs'] += 1
            if '<table' in ctx: s['ctx_has_table_html'] += 1
            for q in qas:
                s['qas'] += 1; s['split'][sp] += 1; s['schema_qa'].add(q)
                s['qa_type'][q.get('qa_type')] += 1
                qt = q.get('question') or ''; s['qlen'].add(len(qt)); s['dupq'][h8(qt)] += 1; qtext_by_split[sp].add(h8(qt))
                a = q.get('answer') if 'answer' in q else q.get('answers')
                if isinstance(a, list): a = a[0] if a else {}
                a = a or {}
                at = a.get('text') or ''; s['alen'].add(len(at))
                if len(at) <= 6: s['ans_text_top'][at] += 1
                st = a.get('answer_start')
                if 'is_impossible' in q: s['impossible'][q.get('is_impossible')] += 1
                if isinstance(st, int):
                    src_text = ctx
                    if ctx[st:st + len(at)] == at: s['span_ok'] += 1
                    else:
                        # 표 정답은 tbs 표 HTML 안 오프셋일 수 있다
                        cat = ctx + ''.join((t.get('table') or '') for t in (p.get('tbs') or []))
                        if p.get('tbs') and cat[st:st + len(at)] == at: s['span_ok_ctx_plus_table'] += 1
                        else: s['span_bad'] += 1
                else: s['span_na'] += 1
                ops = a.get('options')
                if ops:
                    s['options_n'][len(ops)] += 1
                    if at in ops: s['ans_in_options'] += 1; s['ans_pos_in_options'][ops.index(at)] += 1
                if a.get('clue_text'):
                    s['clue'] += 1
                    if a['clue_text'] in ctx: s['clue_in_ctx'] += 1
                if a.get('cell_coordinates'): s['cells'] += 1
                s['res'].add(lambda: {'_file': fn, '_split': sp, 'doc': {kk: vv for kk, vv in doc.items() if kk != 'paragraphs'},
                                      'paragraph': trunc({kk: vv for kk, vv in p.items() if kk != 'qas'}, 2500), 'qa': q, '_qas_in_paragraph': len(qas)})
    out['files'][fn] = {'bytes': os.path.getsize(os.path.join(ddir, fn))}
for k, s in agg.items():
    o = {}
    for kk, vv in s.items():
        if kk in ('res', 'dupq'): continue
        if isinstance(vv, set): o['unique_' + kk] = len(vv)
        elif isinstance(vv, collections.Counter): o[kk] = top(vv, 25)
        elif hasattr(vv, 'out'): o[kk] = vv.out()
        else: o[kk] = vv
    o['records'] = s['qas']; o['dup_question_extra'] = sum(v - 1 for v in s['dupq'].values() if v > 1)
    out['subs'][k] = o; samples[k] = s['res'].items
out['overlap'] = {'doc_id_train': len(docs_by_split['Training']), 'doc_id_val': len(docs_by_split['Validation']),
                  'doc_id_both': len(docs_by_split['Training'] & docs_by_split['Validation']),
                  'context_id_both': len(ctx_by_split['Training'] & ctx_by_split['Validation']),
                  'context_text_both': len(ctxhash_by_split['Training'] & ctxhash_by_split['Validation']),
                  'context_text_val': len(ctxhash_by_split['Validation']),
                  'question_text_both': len(qtext_by_split['Training'] & qtext_by_split['Validation'])}
write_part(outdir, KEY, out, samples)
print('done', KEY, {k: v['records'] for k, v in out['subs'].items()}, out['overlap'])
