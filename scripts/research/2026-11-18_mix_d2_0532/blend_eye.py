import glob, io, json, zstandard, os
import numpy as np
S = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/mxs/shadow/out/'
d = glob.glob(S + 'mix/blend-dry-new/*/')[0]
with open(d + 'docs.jsonl.zst', 'rb') as f:
    docs = [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf8')]
print('docs', len(docs), 'keys', list(docs[0]))
import random
for x in docs[:2] + docs[len(docs) // 2:len(docs) // 2 + 1] + docs[-1:]:
    print(json.dumps(x, ensure_ascii=False)[:500])
for n in ('main', 'anneal'):
    print(n, 'bin bytes', os.path.getsize(d + f'data/{n}.bin'), 'idx bytes', os.path.getsize(d + f'data/{n}.idx'))
print(open(d + 'blend.json').read()[:1200])
print(open(d + 'data/main.idx', 'rb').read(64))
