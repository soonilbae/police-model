import json, glob, os, zstandard, io, hashlib, collections, sys
SH = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/mxs/shadow'
ROOT = SH + '/out'
W = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/research/2026-11-18_mix_d2_0532'


def rd(p):
    with open(p, 'rb') as f:
        return [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf8')]


P = json.load(open(SH + '/run-rl-new-200-None/params.json'))['params']
out = sys.argv[1]
d = glob.glob(f'{ROOT}/mix/{out}/*/')[0]
recs = []
for f in sorted(glob.glob(d + 'records/*.zst')):
    recs += rd(f)
ins = []
for i, t in enumerate(P['tasks']):
    pd = t['path'].replace('<output>', ROOT)
    for f in sorted(glob.glob(pd + '/records/*.zst')):
        for r in rd(f):
            ins.append((f'tasks[{i}]', r))
print('input', len(ins), 'out', len(recs))
by = collections.defaultdict(list)
for k, r in ins:
    by[r['meta']['exposure_key']].append((hashlib.sha256(f"{P['seed']}:{k}\x1f{r['id']}".encode()).hexdigest(), k, r['id']))
keep = set(); drop = []; over = 0
for ek, l in by.items():
    l.sort()
    if len(l) > 30:
        over += 1; drop += [(ek, k, i) for _, k, i in l[30:]]
    keep |= {(k, i) for _, k, i in l[:30]}
outset = [(r['meta']['mix']['input'], r['id']) for r in recs]
print('keys', len(by), 'over', over, 'dropped', len(drop), 'expected kept', len(keep))
print('out==expected set', set(outset) == keep, 'dups', len(outset) - len(set(outset)))
c = collections.Counter(r['meta']['exposure_key'] for r in recs)
print('max per key', max(c.values()), 'keys at 30', sum(v == 30 for v in c.values()))
inmap = {(k, r['id']): r for k, r in ins}
bad = 0
for r in recs:
    o = json.loads(json.dumps(inmap[(r['meta']['mix']['input'], r['id'])]))
    a = json.loads(json.dumps(r)); a['meta'].pop('mix'); o['meta'].pop('mix', None)
    if a != o:
        bad += 1
print('records differing from input beyond meta.mix', bad)
bi = collections.Counter(k for _, k, _ in drop); print('dropped by input', dict(bi))
m = json.load(open(d + 'measures.json'))
print('measures tasks_per_exposure_key', m.get('mix.shares', {}).get('tasks_per_exposure_key') if isinstance(m.get('mix.shares'), dict) else [k for k in m if 'share' in k])
print('ledger dropped', m['mix.rl_ledger']['dropped'], 'in/out', m['mix.rl_ledger']['in'], m['mix.rl_ledger']['out'])
e = rd(d + 'exposure.jsonl.zst')
h = collections.Counter(x['count'] for x in e)
print('exposure file keys', len(e), 'hist', dict(h), 'measure', m['mix.exposure'])
# exposure from outputs for rl tasks
oc = collections.Counter(c.values()); print('out per-key hist', dict(oc))
os.makedirs(W, exist_ok=True)
json.dump(drop, open(f'{W}/drop_{out}.json', 'w'), ensure_ascii=False)
