import json, glob, io, re, zstandard, unicodedata, sys
from collections import Counter
files = sorted(glob.glob('/DATA/police-model/output/prep/precedent-clean/202ba460530d/documents/*.jsonl.zst'))
sel = files[:int(sys.argv[1])]
c = Counter(); heads_nofacts = Counter(); court = Counter(); ex = []
for f in sel:
    with open(f, 'rb') as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding='utf-8'):
            d = json.loads(l)
            src = d['metadata'].get('src') or {}
            if src.get('사건종류명') != '형사': continue
            c['criminal'] += 1
            t = unicodedata.normalize('NFC', d['text'])
            hs = [re.sub(r'\s+', '', m.group(2)) for m in re.finditer(r'(?m)^(#{3})[ \t]*([^\n]*)$', t)]
            hasf = any(h.startswith('범죄사실') for h in hs)
            hasapp = any(h.startswith('법령의적용') for h in hs)
            if not hasf:
                c['no_facts'] += 1
                c['no_facts_but_app'] += hasapp
                court[src.get('법원명')] += 1
                if hasapp and len(ex) < 8: ex.append((d['id'], hs[:12], len(t)))
                for h in hs: heads_nofacts[h[:14]] += 1
                c['no_facts_has_범죄사실_text'] += ('범죄사실' in t)
            else:
                c['facts'] += 1
print(dict(c))
print(court.most_common(6))
print(heads_nofacts.most_common(25))
for e in ex: print(e)
