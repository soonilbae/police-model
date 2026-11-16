import zstandard, json, glob, re
from collections import Counter

d = zstandard.ZstdDecompressor()
C = Counter()
names = Counter()
nonart = Counter()
for f in sorted(glob.glob('/DATA/police-model/output/prep/law-clean/5d7fc3014a2d/documents/*.zst')):
    with open(f, 'rb') as fh:
        buf = d.stream_reader(fh).read().decode()
    for line in buf.splitlines():
        r = json.loads(line)
        k = r['metadata'].get('doc_kind')
        C['kind:' + str(k)] += 1
        ex = (r.get('labels') or {}).get('exclude_reason')
        if ex:
            C['excl:' + str(ex)] += 1
        if k != 'law_main':
            continue
        t = r['text']
        hs = [l for l in t.split('\n') if l.startswith('## ')]
        C['law_main_headings'] += len(hs)
        for l in hs:
            if re.match(r'^## 제\s*\d+\s*조', l):
                C['heading_art_loose'] += 1
            else:
                nonart[l[:20]] += 1
        names[r['metadata']['src'].get('법령명_한글')] += 1
print(json.dumps(C, ensure_ascii=False, indent=1))
print('nonart top', nonart.most_common(8))
print('distinct names', len(names), names.most_common(3))
