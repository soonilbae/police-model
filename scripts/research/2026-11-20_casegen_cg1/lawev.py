import json, io, zstandard, glob, unicodedata
from collections import Counter
D = '/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/drygen/out/casegen/casegen-pilot/ca8c2c006b3f/records/'
recs = []
for f in sorted(glob.glob(D + '*.jsonl.zst')):
    with open(f, 'rb') as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding='utf-8'):
            recs.append(json.loads(l))
need = {}
for r in recs:
    for ev in r['meta']['case']['evidence']:
        if ev['source'] == 'law':
            need.setdefault(ev['doc_id'], []).append(ev)
got = Counter()
for f in sorted(glob.glob('/DATA/police-model/output/prep/law-clean/5d7fc3014a2d/documents/*.jsonl.zst')):
    with open(f, 'rb') as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding='utf-8'):
            k = l.find('"id":"'); i = l[k + 6:l.index('"', k + 6)]
            if i in need:
                d = json.loads(l); t = d['text']
                for ev in need[i]:
                    ok = t[ev['start']:ev['end']] == ev['quote']
                    ok2 = unicodedata.normalize('NFC', t)[ev['start']:ev['end']] == ev['quote']
                    got[(ok, ok2)] += 1
                    if not ok: print('LAW MISMATCH', i, ev['start'], ev['end'], repr(t[ev['start']:ev['end']][:40]), repr(ev['quote'][:40]))
print(dict(got), 'docs', len(need))
# 레코드 안 old_law·revised 표지 vs 꼴
for r in recs:
    cs = r['meta']['case']
    if cs['form'] in ('arrest', 'prosecution', 'apply_article', 'apply_offense'):
        print(r['id'], cs['form'], 'old', cs['old_law'], 'rev', cs['revised_since'], 'offense', cs['offense'][:2])
