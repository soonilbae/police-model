import json, glob, re
from collections import Counter
import zstandard
d = zstandard.ZstdDecompressor()
raw = {}
for f in sorted(glob.glob('/DATA/police-model/output/prep/law-clean/5d7fc3014a2d/documents/*.zst')):
    with open(f, 'rb') as fh:
        buf = d.stream_reader(fh).read().decode()
    for line in buf.splitlines():
        r = json.loads(line)
        if r['metadata'].get('doc_kind') != 'law_main':
            continue
        raw[r['id']] = [l for l in r['text'].split('\n') if l.startswith('## ')]
cnt = Counter()
for line in open('/tmp/de6/law_cands.jsonl'):
    r = json.loads(line)
    if r['t'] != 'article_number':
        continue
    did = r['id'].split(':', 1)[1].rsplit(':', 1)[0]
    cnt[did] += 1
print(len(cnt), sum(cnt.values()))
for k, v in raw.items():
    if cnt.get(k, 0) != len(v):
        print(k, len(v), cnt.get(k, 0), v[:3])
