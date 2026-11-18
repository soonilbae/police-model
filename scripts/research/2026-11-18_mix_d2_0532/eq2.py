import glob, io, json, zstandard, sys
sys.path.insert(0, '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/scripts/research/2026-11-18_mix_d2_0532')
M = '/DATA/police-model/.claude/worktrees/agent-a72f7e49b57316933/work/mxs/shadow/out/mix/'


def one(n):
    return glob.glob(M + n + '/*/')[0]


def raw(p):
    with open(p, 'rb') as f:
        return zstandard.ZstdDecompressor().stream_reader(f).read()


for a, b in [('rl-dry-base-0-t', 'rl-dry-new-1000000-t'), ('rl-dry-base-0-p', 'rl-dry-new-1000000-p')]:
    for rel in ['records/shard_000000.jsonl.zst', 'exposure.jsonl.zst']:
        x, y = raw(one(a) + rel), raw(one(b) + rel)
        pa, pb = open(one(a) + rel, 'rb').read(), open(one(b) + rel, 'rb').read()
        print(a, rel, 'compressed equal', pa == pb, 'decompressed equal', x == y, len(x), len(y))
        if x != y:
            la, lb = x.decode().split('\n'), y.decode().split('\n')
            print(' lines', len(la), len(lb), 'same set', sorted(la) == sorted(lb))
            n = 0
            for i, (u, v) in enumerate(zip(la, lb)):
                if u != v:
                    ju, jv = json.loads(u), json.loads(v)
                    ks = [k for k in set(ju) | set(jv) if ju.get(k) != jv.get(k)]
                    print(' first diff line', i, 'keys', ks)
                    if 'meta' in ks:
                        print('  meta diff keys', [k for k in set(ju['meta']) | set(jv['meta']) if ju['meta'].get(k) != jv['meta'].get(k)])
                        print('  A mix', ju['meta'].get('mix'), 'B mix', jv['meta'].get('mix'))
                    break
