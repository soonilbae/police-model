import json, glob
from collections import Counter
import zstandard
d = zstandard.ZstdDecompressor()


def load(p):
    out = []
    for f in sorted(glob.glob(p + '/units/*')):
        if f.endswith('.zst'):
            with open(f, 'rb') as fh:
                buf = d.stream_reader(fh).read().decode()
        else:
            buf = open(f).read()
        out += [json.loads(l) for l in buf.splitlines() if l.strip()]
    return out


a = load('/DATA/police-model/output/pbench/id-registry-study-v0/8b1408a33847')
b = load('/DATA/police-model/output/pbench/id-registry-v01/a2c512702d56')
print(len(a), len(b), list(a[0].keys()))
print(a[0])


def key(u):
    return (u.get('unit_id'), u.get('kind'), u.get('doc_id'), u.get('item_key'), u.get('train_policy'), u.get('group_id'))


ka = {key(u) for u in a}
kb = {key(u) for u in b}
print('v0 not in v0.1', len(ka - kb), 'v0.1 not in v0', len(kb - ka))
extra = [u for u in b if key(u) not in ka]
print(Counter((u.get('kind'), (u.get('doc_id') or '')[:5]) for u in extra).most_common(8))
print(Counter((u.get('kind'), (u.get('doc_id') or '').split(':')[0]) for u in a).most_common(10))
