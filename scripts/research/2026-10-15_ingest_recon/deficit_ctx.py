"""한글 결손 레코드에서 산출에 없는 원천 문맥 찾기(src_recon 의 정규화 재사용). 실행: INGEST_PICK=... python3 -I deficit_ctx.py law|admrul <키> [음절]"""
import sys, json, glob, io, re, os
from collections import Counter
import zstandard
src, key = sys.argv[1], sys.argv[2]; syl = sys.argv[3] if len(sys.argv) > 3 else None
argv = sys.argv; sys.argv = ['x', '/DATA/police-model/output/ingest', '/DATA/police-model/corpus', '/dev/null']
ns = {}; exec(open('/DATA/police-model/scripts/research/2026-10-15_ingest_recon/src_recon.py').read().split('R = {}')[0], ns)
PICK = ns['PICK']
if src == 'law':
    p = [p for p in glob.glob('/DATA/police-model/corpus/lawcorpus/data/raw/*.json') if json.load(open(p))['법령']['법령키'] == key][0]
    j = json.load(open(p))['법령']; parts = [x for t in ('조문', '부칙', '별표') if j.get(t) for x in ns['leaves'](j[t], None, [], None)]
    fld = '법령키'
else:
    j = json.load(open(glob.glob(f'/DATA/police-model/corpus/lawcorpus/admrul/raw/*_{key}.json')[0]))['AdmRulService']
    cj = j.get('조문내용'); parts = [x for x in (cj if isinstance(cj, list) else [cj]) if isinstance(x, str)] + [x for t in ('조문', '부칙', '별표') if j.get(t) for x in ns['leaves'](j[t], None, [], None)]
    fld = '행정규칙일련번호'
T = ''
for f in sorted(glob.glob(f'/DATA/police-model/output/ingest/{src}-text/{PICK[src + "-text"]}/documents/*.zst')):
    for ln in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f, 'rb')), encoding='utf-8'):
        d = json.loads(ln)
        if d['metadata']['src'].get(fld) == key: T += d['text'] + '\n'
O = re.sub(r'\s', '', ns['norm_out'](T)); shown = 0
for s in parts:
    n = ns['norm_src'](s)
    for m in re.finditer(r'[가-힣]{2,}', n):
        if syl and syl not in m.group(0): continue
        ctx = re.sub(r'\s', '', n[max(0, m.start() - 12):m.end() + 12])
        if ctx not in O and shown < 6: print(repr(n[max(0, m.start() - 60):m.end() + 40])); shown += 1
