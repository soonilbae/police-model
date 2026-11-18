import glob, io, json, zstandard, struct, collections
import numpy as np
from tokenizers import Tokenizer
S = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/mxs/shadow/out/'
d = glob.glob(S + 'mix/blend-dry-new/*/')[0]
tok = Tokenizer.from_file(S + 'ckpt/model-tokenizer.qwen3-5-9b-base/7bb9ecaf2045/tokenizer/tokenizer.json')
with open(d + 'docs.jsonl.zst', 'rb') as f:
    docs = [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf8')]
for n in ('main', 'anneal'):
    b = open(d + f'data/{n}.idx', 'rb').read()
    cnt = struct.unpack('<Q', b[18:26])[0]
    sizes = np.frombuffer(b, dtype='<i4', count=cnt, offset=34)
    ptrs = np.frombuffer(b, dtype='<i8', count=cnt, offset=34 + 4 * cnt)
    dd = [x for x in docs if x['dataset'] == n]
    ds = sum(x['tokens'] for x in dd)
    print(n, 'seqs', cnt, 'docs.jsonl docs', len(dd), 'sum sizes', int(sizes.sum()), 'sum docs tokens', ds, 'match', int(sizes.sum()) == ds, 'per-doc sizes match', [int(s) for s in sizes[:200]] == [x['tokens'] for x in dd[:200]])
    mm = np.memmap(d + f'data/{n}.bin', dtype='<i4', mode='r')
    print(' bin ints', len(mm), 'max id', int(mm.max()), 'min', int(mm.min()))
    for i in ([0, 1] if n == 'main' else [0]):
        ids = mm[ptrs[i] // 4: ptrs[i] // 4 + sizes[i]].tolist()
        print(' --', n, i, dd[i]['doc_id'], dd[i]['kind'], 'ntok', len(ids), 'sep at end', ids[-1])
        print(tok.decode(ids[:-1])[:450].replace('\n', ' / '))
    # find one qa doc
    q = next((i for i, x in enumerate(dd) if x['qa_tokens']), None)
    if q is not None:
        ids = mm[ptrs[q] // 4: ptrs[q] // 4 + sizes[q]].tolist()
        print(' -- QA doc', n, q, dd[q]['doc_id'], dd[q]['qa_tokens'])
        print(tok.decode(ids[:-1])[-500:].replace('\n', ' / '))
print(collections.Counter((x['dataset'], x['kind']) for x in docs))
