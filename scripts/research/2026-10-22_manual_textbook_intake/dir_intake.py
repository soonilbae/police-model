"""Copy a read-only source dir into corpus with NFC names, sha256 verify against source and v1 origin.jsonl.
usage: python3 -I dir_intake.py DEST INTAKE ORIGIN_JSONL_PREFIXMAP... where each spec is SRC_DIR=DEST_SUBDIR=ORIGIN_JSONL=ORIGIN_PREFIX
"""
import sys, os, hashlib, json, unicodedata, shutil, collections, time
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
dest, intake, *specs = sys.argv[1:]
os.makedirs(intake, exist_ok=True)
if any(e.name != '_intake' for e in os.scandir(dest)): sys.exit('dest not empty')
rows = []; pre = []
for spec in specs:
    src, sub, oj, opre = spec.split('=')
    origin = {}
    for l in open(oj):
        d = json.loads(l)
        if d.get('sha256'): origin[unicodedata.normalize('NFC', d['origin'])] = d
    for e in sorted(os.listdir(src)):
        p = os.path.join(src, e)
        st = os.lstat(p)
        import stat as S
        if not S.S_ISREG(st.st_mode): sys.exit(f'non-regular {p}')
        n = unicodedata.normalize('NFC', e)
        if '/' in n or n.startswith('.'): sys.exit(f'bad name {e!r}')
        s0 = sha(p)
        pre.append((p, st.st_size, st.st_mtime_ns, s0))
        rel = os.path.join(sub, n)
        t = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copyfile(p, t)
        os.utime(t, ns=(st.st_atime_ns, st.st_mtime_ns))
        s1 = sha(t)
        o = origin.get(unicodedata.normalize('NFC', os.path.join(opre, e)))
        with open(t, 'rb') as f: hd = f.read(5)
        os.chmod(t, 0o444)
        rows.append(dict(path=rel, src_path=p, src_name_nfd=(n != e), size=st.st_size, sha256=s1, src_sha256=s0,
                         v1_origin_sha256=(o or {}).get('sha256', ''), v1_pages=(o or {}).get('pages', ''),
                         ext=os.path.splitext(n)[1].lower().lstrip('.'), magic='pdf' if hd.startswith(b'%PDF') else hd.hex(),
                         verify='ok' if (s0 == s1 and o and o['sha256'] == s1) else 'MISMATCH'))
post = [(p, os.stat(p).st_size, os.stat(p).st_mtime_ns) for p, *_ in pre]
cols = list(rows[0].keys())
with open(os.path.join(intake, 'members.tsv'), 'w') as f:
    f.write('\t'.join(cols) + '\n')
    for r in rows: f.write('\t'.join(str(r[c]) for c in cols) + '\n')
with open(os.path.join(intake, 'sha256sums.txt'), 'w') as f:
    for r in rows: f.write(f"{r['sha256']}  {r['path']}\n")
summ = dict(dest=dest, files=len(rows), bytes=sum(r['size'] for r in rows),
            by_subdir={k: dict(files=sum(1 for r in rows if r['path'].startswith(k + '/')), bytes=sum(r['size'] for r in rows if r['path'].startswith(k + '/'))) for k in sorted({r['path'].split('/')[0] for r in rows})},
            ext_count=dict(collections.Counter(r['ext'] for r in rows)), magic=dict(collections.Counter(r['magic'] for r in rows)),
            verify_mismatch=sum(r['verify'] != 'ok' for r in rows), nfd_renamed=sum(r['src_name_nfd'] for r in rows),
            source_unchanged=all(a[1:3] == b[1:3] for a, b in zip(pre, post)), sha_unique=len({r['sha256'] for r in rows}))
json.dump(summ, open(os.path.join(intake, 'intake_summary.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(summ, ensure_ascii=False, indent=1))
