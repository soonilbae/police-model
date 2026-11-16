import sys, json, glob, re
import zstandard
sys.path.insert(0, '/DATA/police-model/.claude/worktrees/agent-a706149f0f2c7f423/tools/trainset/src')
from pmodel_trainset import articles
d = zstandard.ZstdDecompressor()
n = 0
for f in sorted(glob.glob('/DATA/police-model/output/prep/law-clean/5d7fc3014a2d/documents/*.zst')):
    with open(f, 'rb') as fh:
        buf = d.stream_reader(fh).read().decode()
    for line in buf.splitlines():
        r = json.loads(line)
        if r['metadata'].get('doc_kind') != 'law_main':
            continue
        t = r['text']
        hs = [l for l in t.split('\n') if l.startswith('## ')]
        got = len(articles.parse(t))
        if got != len(hs):
            bad = [l for l in hs if not articles.HEADING.match(l)]
            print(r['id'], r['metadata']['src'].get('법령명_한글'), len(hs), got, bad)
