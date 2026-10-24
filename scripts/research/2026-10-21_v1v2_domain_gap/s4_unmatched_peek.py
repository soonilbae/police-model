"""정본에 없는 형사·행정 원천 판례가 무엇인가 — 법원 표기·선고 연도 분포(표본)."""
import json, re, collections, glob, io, zstandard, sys
SMP = '/DATA/police-model/work/research/2026-10-21_v1v2_domain_gap/samples.jsonl'
BASE = '/DATA/police-model/output/ingest'
ids = set()
d = sorted(glob.glob(f'{BASE}/precedent-text/*/'))[0]
for p in sorted(glob.glob(d + 'documents/*.jsonl.zst')):
    with open(p, 'rb') as f:
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf-8'):
            ids.add(str(json.loads(line)['metadata']['src'].get('판례정보일련번호')))
COURT = re.compile(r'(대법원|헌법재판소|[가-힣]{2,6}(?:고등|지방|가정|행정|회생)법원(?:\s?[가-힣]{2,4}지원)?|특허법원|[가-힣]{2,4}지원)')
YEAR = re.compile(r'((?:19|20)\d\d)\s?\.\s?\d{1,2}\s?\.\s?\d{1,2}\s?\.?\s?선고')
for grp in ('aihub-criminal-text/lawqa_prec', 'aihub-admin-text/lawqa_prec'):
    c_in = collections.Counter(); c_out = collections.Counter(); y_out = collections.Counter(); y_in = collections.Counter()
    ex = []
    for l in open(SMP, encoding='utf-8'):
        r = json.loads(l)
        if r['src'] + '/' + r['kind'] != grp: continue
        sid = str((r['meta'] or {}).get('판례일련번호'))
        m = COURT.search(r['text'][:2000]); ct = m.group(1) if m else '?'
        ct = '대법원' if ct == '대법원' else ('헌재' if '헌법' in ct else ('하급심' if ct != '?' else '?'))
        y = YEAR.search(r['text'][:4000]); yy = (y.group(1)[:3] + '0s') if y else '?'
        if sid in ids: c_in[ct] += 1; y_in[yy] += 1
        else:
            c_out[ct] += 1; y_out[yy] += 1
            if len(ex) < 3: ex.append(r['text'][:400].replace('\n', ' | '))
    print(grp, 'IN', dict(c_in), dict(sorted(y_in.items())))
    print(grp, 'OUT', dict(c_out), dict(sorted(y_out.items())))
    for e in ex: print('   ex:', e)
