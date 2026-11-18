import os, glob, hashlib, json
M = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/mxs/shadow/out/mix/'


def tree(d):
    o = {}
    for r, _, fs in os.walk(d):
        for f in fs:
            rel = os.path.relpath(os.path.join(r, f), d)
            if rel in ('manifest.json', 'measures.json') or rel.startswith('logs'):
                continue
            o[rel] = hashlib.sha256(open(os.path.join(r, f), 'rb').read()).hexdigest()
    return o


def one(n):
    return glob.glob(M + n + '/*/')[0]


for a, b in [('rl-dry-base-0-t', 'rl-dry-new-1000000-t'), ('rl-dry-base-0-p', 'rl-dry-new-1000000-p'), ('sft-dry-base', 'sft-dry-new'), ('blend-dry-base', 'blend-dry-new')]:
    ta, tb = tree(one(a)), tree(one(b))
    print(a, b, 'files', len(ta), len(tb), 'equal', ta == tb, 'bytes', sum(os.path.getsize(os.path.join(one(a), k)) for k in ta))
    ma, mb = json.load(open(one(a) + 'manifest.json')), json.load(open(one(b) + 'manifest.json'))
    print('  content_id', ma.get('content_id'), mb.get('content_id'), os.path.basename(one(a).rstrip('/')), os.path.basename(one(b).rstrip('/')))
mp = json.load(open(one('rl-dry-new-p') + 'measures.json'))
print('p ledger', mp['mix.rl_ledger']['dropped'], mp['mix.rl_ledger']['in'], mp['mix.rl_ledger']['out'], mp['mix.exposure'])
print('p shares', {k: v for k, v in mp.get('mix.shares', {}).items() if 'tasks' in k or 'exposure' in k})
m1 = json.load(open(one('rl-dry-new-1000000-t') + 'measures.json'))
print('cap-off shares', m1['mix.shares'].get('tasks_per_exposure_key'), m1['mix.rl_ledger']['dropped']['exposure_cap'])
