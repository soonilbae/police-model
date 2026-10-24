"""형사법(HS)·행정법(HJ) LLM 라벨 프로파일. 사용: p_lawllm.py <dataset_dir> <split_map.json> <HS|HJ> <outdir>"""
import sys, os, re, collections, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

ddir, smap_p, DS, outdir = sys.argv[1:5]
csv.field_size_limit(10**9)
smap = load_json(smap_p)
KIND = {'B': '법령', 'P': '판결문', 'K': '결정례', 'H': '해석례'}
AK = {'B': 'law', 'P': 'prec', 'K': 'decision', 'H': 'interp'}
pat = re.compile(r'^(HS|HJ)_([BPKH])_(\d+)_(QA|SUM)_(\d+)\.json$')
files = sorted(f for f in os.listdir(ddir) if pat.match(f))
src = os.path.join(ddir, 'source')

# 원천 CSV 색인: (kind, id) -> (split, path)
srcidx = {}
for d in sorted(os.listdir(src)) if os.path.isdir(src) else []:
    p = os.path.join(src, d)
    if not os.path.isdir(p): continue
    sp = 'Training' if d.startswith('TS_') else 'Validation'
    for f in os.listdir(p):
        m = re.match(r'^(HS|HJ)_([BPKH])_(\d+)\.csv$', f)
        if m: srcidx.setdefault((m.group(2), m.group(3)), []).append((sp, os.path.join(p, f)))

srclen_cache = {}
def srclen(kind, did):
    k = (kind, did)
    if k in srclen_cache: return srclen_cache[k]
    ent = srcidx.get(k)
    if not ent: srclen_cache[k] = None; return None
    n = 0; secs = collections.Counter()
    with open(ent[0][1], encoding='utf-8', errors='replace', newline='') as f:
        r = csv.reader(f); hdr = next(r, None)
        for row in r:
            if row: n += len(row[-1]); secs[row[-3] if len(row) >= 3 else '?'] += 1
    srclen_cache[k] = (n, secs)
    return srclen_cache[k]

subs = collections.OrderedDict()
def S(key):
    if key not in subs:
        subs[key] = dict(files=0, schema=Schema(), split=collections.Counter(), docs=collections.Counter(),
                         instr=collections.Counter(), qlen=Dist(), alen=Dist(), owc=Dist(), lwc=Dist(),
                         fullText=collections.Counter(), sentenceType=collections.Counter(), smClass_nonempty=0,
                         smClass_in_output=0, title_in_q=0, deictic=0, ctx_broad=0, dupq=collections.Counter(), dupqa=collections.Counter(),
                         src_found=0, src_split_x=collections.Counter(), srclen=Dist(), courtName=collections.Counter(),
                         caseType=collections.Counter(), ministry=collections.Counter(), polarity=collections.Counter(),
                         res=Reservoir(), parse_err=[], label_keys=collections.Counter(), info_keys=collections.Counter())
    return subs[key]

NEG = re.compile(r'(없습니다|아닙니다|않습니다|불가능|할 수 없|볼 수 없|해당하지 않)')
POS = re.compile(r'(있습니다|됩니다|해당합니다|가능합니다|봐야 합니다|보아야 합니다)')
for fn in files:
    m = pat.match(fn); kind, did, task = m.group(2), m.group(3), m.group(4)
    s = S(f'{DS.lower()}_{AK[kind]}_{task.lower()}')
    s['files'] += 1
    try: d = load_json(os.path.join(ddir, fn))
    except Exception as e: s['parse_err'].append([fn, repr(e)[:100]]); continue
    s['schema'].add(d)
    info, lab = d.get('info', {}), d.get('label', {})
    s['info_keys'][tuple(info.keys())] += 1; s['label_keys'][tuple(lab.keys())] += 1
    sp = smap.get(fn, ['?'])[0]; s['split'][sp] += 1
    s['docs'][did] += 1
    s['instr'][lab.get('instruction', '')] += 1
    q, a = lab.get('input'), lab.get('output', '')
    if q is not None: s['qlen'].add(len(q)); s['dupq'][h8(q)] += 1; s['dupqa'][h8(q + '\x00' + a)] += 1
    s['alen'].add(len(a or ''))
    for k, dist in (('originwordCnt', 'owc'), ('labelwordCnt', 'lwc')):
        try: s[dist].add(int(lab.get(k)))
        except Exception: pass
    s['fullText'][info.get('fullText')] += 1; s['sentenceType'][info.get('sentenceType')] += 1
    sm = info.get('smClass') or ''
    if sm:
        s['smClass_nonempty'] += 1
        if sm in (a or ''): s['smClass_in_output'] += 1
    if kind == 'B' and q and info.get('title') and info['title'] in q: s['title_in_q'] += 1
    if q and DEICTIC.search(q): s['deictic'] += 1
    if q and CTX_BROAD.search(q): s['ctx_broad'] += 1
    s['courtName'][info.get('courtName')] += 1 if kind == 'P' else 0
    s['caseType'][info.get('caseTypeName') or info.get('caseCode')] += 1 if kind in 'PK' else 0
    if kind == 'B': s['ministry'][info.get('ministry')] += 1
    if kind == 'H' and task == 'QA':
        first = re.split(r'(?<=다)\.\s', a or '', maxsplit=1)[0]
        n_, p_ = bool(NEG.search(first)), bool(POS.search(first))
        s['polarity']['neg' if n_ and not p_ else 'pos' if p_ and not n_ else 'mixed' if n_ else 'none'] += 1
    sl = srclen(kind, did)
    if sl:
        s['src_found'] += 1
        s['src_split_x'][f'label={sp}|src={"/".join(sorted(set(x[0] for x in srcidx[(kind, did)])))}'] += 1
    s['res'].add(lambda: {'_file': fn, '_split': sp, '_src_csv': [os.path.relpath(x[1], ddir) for x in srcidx.get((kind, did), [])], **trunc(d)})

# 원천 길이는 문서 단위로
out = {'dataset': DS, 'dir': ddir, 'label_files': len(files), 'source_csv_docs': len(srcidx),
       'source_csv_by_dir': dict(collections.Counter(os.path.basename(os.path.dirname(v[0][1])) for v in srcidx.values())), 'subs': {}}
samples = {}
for k, s in subs.items():
    kind = [kk for kk, vv in AK.items() if '_'+vv+'_' in k][0]
    sld = Dist(); secs = collections.Counter()
    for did in s['docs']:
        r = srclen_cache.get((kind, did))
        if r: sld.add(r[0]); secs.update(r[1])
    o = {kk: (vv.out() if hasattr(vv, 'out') else vv) for kk, vv in s.items() if kk not in ('res', 'docs', 'dupq', 'dupqa', 'instr', 'srclen')}
    o['records'] = s['files'] - len(s['parse_err'])
    o['unique_docs'] = len(s['docs'])
    o['records_per_doc'] = Dist(); [o['records_per_doc'].add(v) for v in s['docs'].values()]; o['records_per_doc'] = o['records_per_doc'].out()
    o['instruction_distinct'] = len(s['instr']); o['instruction_top'] = top(s['instr'], 8)
    o['dup_question_extra'] = sum(v - 1 for v in s['dupq'].values() if v > 1)
    o['dup_qa_extra'] = sum(v - 1 for v in s['dupqa'].values() if v > 1)
    o['source_doc_len_chars'] = sld.out(); o['source_sections_rows'] = top(secs, 15)
    for c in ('split', 'fullText', 'sentenceType', 'courtName', 'caseType', 'ministry', 'polarity', 'src_split_x'):
        o[c] = top(+s[c] if c in ('courtName', 'caseType') else s[c], 15)
    o['info_keys'] = [[list(kk), v] for kk, v in s['info_keys'].most_common(5)]
    o['label_keys'] = [[list(kk), v] for kk, v in s['label_keys'].most_common(5)]
    out['subs'][k] = o
    samples[k] = s['res'].items
write_part(outdir, DS.lower(), out, samples)
print('done', DS, {k: v['records'] for k, v in out['subs'].items()})
