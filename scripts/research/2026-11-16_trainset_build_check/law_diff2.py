import json, glob, re
import zstandard
d = zstandard.ZstdDecompressor()
want = {'law:0006032025122321215', 'law:0050772026093036736'}
raw = {}
for f in sorted(glob.glob('/DATA/police-model/output/prep/law-clean/5d7fc3014a2d/documents/*.zst')):
    with open(f, 'rb') as fh:
        buf = d.stream_reader(fh).read().decode()
    for line in buf.splitlines():
        r = json.loads(line)
        if r['id'] in want:
            raw[r['id']] = r['text']
ids = {}
for line in open('/tmp/de6/law_cands.jsonl'):
    r = json.loads(line)
    if r['t'] != 'article_number':
        continue
    did = r['id'].split(':', 1)[1].rsplit(':', 1)[0]
    if did in want:
        ids.setdefault(did, []).append(r['id'].rsplit(':', 1)[1])
for k, t in raw.items():
    got = set(ids[k])
    for h in [l for l in t.split('\n') if l.startswith('## ')]:
        m = re.match(r'^## (제\s*\d+\s*조(?:\s*의\s*\d+)?)', h)
        key = re.sub(r'\s+', '', m.group(1))
        if key not in got:
            i = t.index(h)
            print(k, 'missing', repr(t[i:i + 200]))
