import sys, os, json, hashlib, unicodedata
members, origin, srcdir, out = sys.argv[1:]
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
m = {}
for i, l in enumerate(open(members)):
    if i == 0: continue
    c = l.rstrip('\n').split('\t'); m[c[1].split('/', 1)[1]] = (int(c[2]), c[3])
o = {}
for l in open(origin):
    d = json.loads(l); n = d['origin'].split('/')[-1]
    o[n] = d
src = {unicodedata.normalize('NFC', e): os.path.join(srcdir, e) for e in os.listdir(srcdir)}
res = dict(members=len(m), v1_origin_rows=len(o), raid_files=len(src))
res['v1_sha_match'] = sum(1 for k, v in m.items() if o.get(k, {}).get('sha256') == v[1])
res['v1_sha_mismatch'] = [k for k, v in m.items() if k in o and o[k].get('sha256') and o[k]['sha256'] != v[1]]
res['v1_no_sha'] = sorted([k for k in m if k not in o or not o[k].get('sha256')])
res['v1_no_sha_roles'] = {k: o.get(k, {}).get('role', 'absent') for k in res['v1_no_sha']}
res['in_v1_not_members'] = sorted(set(o) - set(m))
res['raid_sha_match'] = 0; res['raid_mismatch'] = []
for k, v in m.items():
    p = src.get(k)
    if p and sha(p) == v[1]: res['raid_sha_match'] += 1
    else: res['raid_mismatch'].append(k)
res['raid_not_members'] = sorted(set(src) - set(m))
json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: (v if not isinstance(v, (list, dict)) or len(v) < 12 else f'{len(v)} items') for k, v in res.items()}, ensure_ascii=False, indent=1))
