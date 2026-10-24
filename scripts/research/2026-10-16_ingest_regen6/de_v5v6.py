"""판 5(_retired) 대 판 6(output/ingest) 산출 대조 — 파일 sha·manifest·resolved_config·measures·QA 기록 키 차이."""
import json, hashlib, io, os, sys
from pathlib import Path
import zstandard
R = Path('/DATA/police-model/output')
PAIRS = {
 'law-raw': ('5781e6a4ee87','2eb2353e7a8a'), 'law-text': ('eba3f577ce42','e0a3d780bb69'),
 'precedent-raw': ('94189b0b85c1','6be8eceb689c'), 'precedent-text': ('6b1f21580d30','1552aa2a751a'),
 'admrul-raw': ('680a2c310c96','92b9745fff8d'), 'admrul-text': ('5c722d8a3123','f50ff1603efc'),
 'aihub-115-raw': ('f46a6a238a61','8c1d3fae20d5'), 'aihub-115-text': ('2f4e2def2b61','9791ec637bec'),
 'aihub-115-qa': ('46cad1c87dd6','389a6d0f990c'),
 'aihub-mrc016-raw': ('b2bee4f8b5bd','62dda2d0ebdd'), 'aihub-mrc016-text': ('b1cac330d3c4','7a47f829093f'),
 'aihub-mrc016-qa': ('f019d894fbd0','29d606d4788c'),
}
def sha(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()
def tree(d):
    return {str(p.relative_to(d)): p for p in sorted(d.rglob('*')) if p.is_file()}
def rc(d):
    t = (d/'resolved_config.yaml').read_text()
    head = [l for l in t.splitlines() if l.startswith('#')]
    body = json.loads('\n'.join(l for l in t.splitlines() if not l.startswith('#')))
    return head, body
def ddiff(a, b, pre=''):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a)|set(b)):
            if k not in a: out.append(f'+{pre}{k}={json.dumps(b[k],ensure_ascii=False)[:120]}')
            elif k not in b: out.append(f'-{pre}{k}={json.dumps(a[k],ensure_ascii=False)[:120]}')
            else: out += ddiff(a[k], b[k], pre+k+'.')
    elif a != b:
        out.append(f'~{pre[:-1]}: {json.dumps(a,ensure_ascii=False)[:100]} -> {json.dumps(b,ensure_ascii=False)[:100]}')
    return out
def lines(p):
    with open(p,'rb') as f:
        r = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding='utf-8')
        for l in r: yield l
res = {}
for name,(o,n) in PAIRS.items():
    do, dn = R/'_retired/ingest'/name/o, R/'ingest'/name/n
    to, tn = tree(do), tree(dn)
    r = {'only_v5': sorted(set(to)-set(tn)), 'only_v6': sorted(set(tn)-set(to)), 'same': [], 'diff': []}
    for k in sorted(set(to)&set(tn)):
        (r['same'] if sha(to[k])==sha(tn[k]) else r['diff']).append(k)
    # manifest files[] vs disk (v6)
    m6 = json.loads((dn/'manifest.json').read_text()); m5 = json.loads((do/'manifest.json').read_text())
    bad = []
    for f in m6['files']:
        p = dn/f['path']
        if not p.exists(): bad.append(('missing', f['path'])); continue
        if p.stat().st_size != f['size'] or sha(p) != f['sha256']: bad.append(('mismatch', f['path']))
    listed = {f['path'] for f in m6['files']}
    r['manifest_bad'] = bad
    r['disk_not_in_manifest'] = sorted(k for k in tn if k not in listed and k not in ('manifest.json',))
    r['manifest_files_v5_vs_v6'] = sorted(set((f['path'],f['sha256']) for f in m5['files']) ^ set((f['path'],f['sha256']) for f in m6['files']))
    mm5 = {k:v for k,v in m5.items() if k!='files'}; mm6 = {k:v for k,v in m6.items() if k!='files'}
    r['manifest_meta_diff'] = ddiff(mm5, mm6)
    h5,b5 = rc(do); h6,b6 = rc(dn)
    r['rc_head'] = [h5[0], h6[0]]
    r['rc_diff'] = ddiff(b5, b6)
    pir = b6.get('parents_in_run')
    par = {p['role']: p['content_id'] for p in m6.get('parents', [])}
    r['parents_in_run'] = pir; r['manifest_parents'] = par
    r['pir_eq_parents'] = (pir == par)
    me5 = json.loads((do/'measures.json').read_text()); me6 = json.loads((dn/'measures.json').read_text())
    r['measures_diff'] = [x for x in ddiff(me5, me6) if 'wall_seconds' not in x]
    # QA records: compare line by line ignoring metadata.origin_model
    if name.endswith('-qa'):
        n_lines = n_eq = n_neq = 0; om = {}; key_add = set(); ex=None
        for f in sorted(k for k in tn if k.startswith('records/')):
            for a, b in zip(lines(to[f]), lines(tn[f])):
                n_lines += 1
                ja, jb = json.loads(a), json.loads(b)
                v = jb['metadata'].get('origin_model', 'ABSENT'); om[repr(v)] = om.get(repr(v),0)+1
                if 'origin_model' in ja['metadata']: key_add.add('v5_had_origin_model')
                jb2 = json.loads(b); jb2['metadata'].pop('origin_model', None)
                if ja == jb2: n_eq += 1
                else:
                    n_neq += 1
                    if ex is None: ex = ddiff(ja, jb)[:10]
            # line counts equal?
            ca = sum(1 for _ in lines(to[f])); cb = sum(1 for _ in lines(tn[f]))
            if ca != cb: r.setdefault('linecount_mismatch', []).append((f, ca, cb))
        r['qa'] = dict(lines=n_lines, equal_after_drop=n_eq, neq=n_neq, origin_model=om, flags=sorted(key_add), ex=ex)
    r['n_same'] = len(r['same']); r['same'] = [s for s in r['same'] if not s.startswith(('index/','documents/','records/'))]
    res[name] = r
    print(name, 'same', r['n_same'], 'diff', r['diff'], 'only5', r['only_v5'], 'only6', r['only_v6'], file=sys.stderr)
out = Path('/DATA/police-model/work/research/2026-10-16_ingest_regen6/de_v5v6.json')
out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
