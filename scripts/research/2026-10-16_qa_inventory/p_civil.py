"""민사법 LLM 라벨 프로파일. 사용: p_civil.py <dataset_dir> <split_ms.json> <outdir>"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ddir, smap_p, outdir = sys.argv[1:4]
smap = load_json(smap_p)
AK = {'판결문': 'prec', '심결례': 'decision', '유권해석': 'interp', '법령': 'law'}
TK = {'질의응답': 'qa', '요약': 'sum'}
pat = re.compile(r'^민사법_(판결문|심결례|유권해석|법령)_(질의응답|요약)_(\d+)\.json$')
files = sorted(os.listdir(ddir)); other = [f for f in files if not pat.match(f)]
subs = collections.OrderedDict()
docfp = collections.defaultdict(set)   # doc_id -> 원문 지문 집합(같은 문서가 레코드마다 같은 원문을 싣는지)
docsub = collections.defaultdict(set)
def S(k):
    if k not in subs:
        subs[k] = dict(files=0, schema=Schema(), split=collections.Counter(), docs=collections.Counter(), instr=collections.Counter(),
                       instr_case=collections.Counter(), qlen=Dist(), alen=Dist(), ctxlen=Dist(), ctx_type=collections.Counter(),
                       deictic=0, ctx_broad=0, dupq=collections.Counter(), doc_class=collections.Counter(), document_type=collections.Counter(),
                       casetype=collections.Counter(), court=collections.Counter(), taskType=collections.Counter(), result=collections.Counter(),
                       police=0, res=Reservoir(), parse_err=[], info_keys=collections.Counter(), task_keys=collections.Counter())
    return subs[k]
POL = re.compile(r'(경찰|수사|구금|유치장|체포|검문|피의자)')
for fn in files:
    m = pat.match(fn)
    if not m: continue
    k = f'civil_{AK[m.group(1)]}_{TK[m.group(2)]}'; s = S(k); s['files'] += 1
    try: d = load_json(os.path.join(ddir, fn))
    except Exception as e: s['parse_err'].append([fn, repr(e)[:100]]); continue
    s['schema'].add(d)
    info, t = d.get('info', {}), d.get('taskinfo', {})
    s['info_keys'][tuple(info)] += 1; s['task_keys'][tuple(t)] += 1
    sp = smap.get(fn, ['?'])[0]; s['split'][sp] += 1
    did = info.get('doc_id') or info.get('statute_name') or '?'
    s['docs'][did] += 1; docsub[did].add(k)
    sen = t.get('sentences'); s['ctx_type'][tname(sen)] += 1
    ctx = '\n'.join(sen) if isinstance(sen, list) else (sen or '')
    s['ctxlen'].add(len(ctx)); docfp[(k.split('_')[1], did)].add(h8(ctx))
    if POL.search(ctx): s['police'] += 1
    s['instr'][t.get('instruction')] += 1; s['instr_case'][t.get('instruction_case')] += 1
    q, a = t.get('input'), t.get('output') or ''
    if q is not None:
        s['qlen'].add(len(q)); s['dupq'][h8(q)] += 1
        if DEICTIC.search(q): s['deictic'] += 1
        if CTX_BROAD.search(q): s['ctx_broad'] += 1
    s['alen'].add(len(a))
    for c in ('doc_class', 'document_type', 'casetype', 'taskType', 'result'): s[c][info.get(c)] += 1
    s['court'][info.get('normalized_court') or info.get('response_institute')] += 1
    s['res'].add(lambda: {'_file': fn, '_split': sp, **trunc(d, 1500)})
out = {'dir': ddir, 'files_total': len(files), 'nonmatching_files': other[:20], 'subs': {}}
samples = {}
for k, s in subs.items():
    o = {kk: (vv.out() if hasattr(vv, 'out') else vv) for kk, vv in s.items() if kk not in ('res', 'docs', 'dupq', 'instr', 'instr_case') and not isinstance(vv, collections.Counter)}
    for kk, vv in s.items():
        if isinstance(vv, collections.Counter) and kk not in ('docs', 'dupq', 'instr', 'info_keys', 'task_keys'): o[kk] = top(vv, 12)
    o['info_keys'] = [[list(a), b] for a, b in s['info_keys'].most_common(4)]; o['task_keys'] = [[list(a), b] for a, b in s['task_keys'].most_common(4)]
    o['records'] = s['files'] - len(s['parse_err']); o['unique_docs'] = len(s['docs'])
    r = Dist(); [r.add(v) for v in s['docs'].values()]; o['records_per_doc'] = r.out()
    o['instruction_distinct'] = len(s['instr']); o['instruction_top'] = top(s['instr'], 6); o['instruction_case'] = top(s['instr_case'], 10)
    o['dup_question_extra'] = sum(v - 1 for v in s['dupq'].values() if v > 1)
    kind = k.split('_')[1]
    o['docs_with_multiple_ctx_variants'] = sum(1 for did in s['docs'] if len(docfp[(kind, did)]) > 1)
    out['subs'][k] = o; samples[k] = s['res'].items
# QA 와 요약이 같은 문서를 공유하는가
share = collections.Counter()
for did, ks in docsub.items(): share[' & '.join(sorted(ks))] += 1
out['doc_sharing_between_subs'] = top(share, 20)
# 고유 원문 글자 수(문서 단위, 첫 지문 길이로 근사하지 않고 sub 별 지문 집합의 첫 값 길이를 재지 않음 → 레코드 ctxlen 과 docs 로 별도 보고)
write_part(outdir, 'civil', out, samples)
print('done', {k: v['records'] for k, v in out['subs'].items()})
