import json, glob, zstandard, io, collections
R = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/mxs/shadow/out/'
W = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/research/2026-11-18_mix_d2_0532/'


def rd(p):
    with open(p, 'rb') as f:
        return [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf8')]


rs = rd(glob.glob(R + 'trainset/law-rl/*/records/*.zst')[0])
drop = json.load(open(W + 'drop_rl-dry-new-t.json'))
dk = collections.Counter(d[0] for d in drop)
print(len(dk), 'keys with drops;', dk.most_common(3))
for ek in [dk.most_common(1)[0][0], dk.most_common()[-1][0]]:
    g = [r for r in rs if r['meta']['exposure_key'] == ek]
    dids = {d[2] for d in drop if d[0] == ek}
    print('== key', ek, 'n', len(g), 'dropped', len(dids))
    print(collections.Counter(r['meta']['task']['form'] for r in g if r['id'] in dids), collections.Counter(r['meta']['task']['form'] for r in g if r['id'] not in dids))
    for tag, sel in (('KEPT', [r for r in g if r['id'] not in dids][:3]), ('DROPPED', [r for r in g if r['id'] in dids][:4])):
        for r in sel:
            print(tag, r['id'], '|', r['messages'][0]['content'][:230].replace('\n', ' / '), '| exp:', r['meta']['reward']['expected'])
