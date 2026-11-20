import json, zstandard, glob, io
P = '/home/knpu/.claude/jobs/e23e1d7f/tmp/cg1/dry/planned.jsonl'
OUT = '/DATA/police-model/.claude/worktrees/agent-a4a1080066c499dd6/work/research/2026-11-20_casegen_cg1/docs.json'
rows = [json.loads(l) for l in open(P)]
ids = {r['id'] for r in rows}
docs = {}
for f in sorted(glob.glob('/DATA/police-model/output/prep/precedent-clean/202ba460530d/documents/*.jsonl.zst')):
    with open(f, 'rb') as fh:
        r = zstandard.ZstdDecompressor().stream_reader(fh)
        for l in io.TextIOWrapper(r, encoding='utf-8'):
            k = l.find('"id":"')
            i = l[k + 6:l.index('"', k + 6)]
            if i in ids:
                docs[i] = json.loads(l)
json.dump(docs, open(OUT, 'w'), ensure_ascii=False)
print(len(docs), len(ids))
