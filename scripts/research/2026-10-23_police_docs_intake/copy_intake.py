"""읽기 전용 원본 디렉터리 → corpus 복사(이름 NFC, 원본·복사본·v1 원본 목록 sha256 대조, 복사본 chmod a-w) + _intake 기록.
usage: python3 -I copy_intake.py --dest DEST --spec SRC_DIR=DEST_SUBDIR=ORIGIN_PREFIX [--spec ...]
         [--origin-jsonl FILE]... [--skip REGEX=REASON]... [--include-list FILE] [--include-reason TEXT] [--limit N] [--manifest JSON]
  SRC_DIR 아래를 재귀로 훑는다. REGEX 는 DEST_SUBDIR 기준 상대경로(NFC)에 맞춘다. --include-list(한 줄에 DEST_SUBDIR/이름)를 주면
  그 목록 밖 파일은 건너뜀(사유 --include-reason). 목적지(_intake 제외)가 비어 있지 않으면 거부. 압축 파일·링크·장치 파일·`..` 는 거부.
"""
import sys, os, stat, hashlib, json, unicodedata, shutil, collections, argparse, re
N = lambda s: unicodedata.normalize('NFC', s)
ARCH = ('.zip', '.gz', '.tgz', '.tar', '.7z', '.bz2', '.xz', '.zst', '.rar', '.egg', '.alz')
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
ap = argparse.ArgumentParser()
ap.add_argument('--dest', required=True); ap.add_argument('--spec', action='append', required=True)
ap.add_argument('--origin-jsonl', action='append', default=[]); ap.add_argument('--skip', action='append', default=[])
ap.add_argument('--include-list'); ap.add_argument('--include-reason', default='목록 밖')
ap.add_argument('--limit', type=int); ap.add_argument('--manifest')
a = ap.parse_args()
dest = a.dest; intake = os.path.join(dest, '_intake')
os.makedirs(intake, exist_ok=True)
if any(e.name != '_intake' for e in os.scandir(dest)): sys.exit(f'dest not empty: {dest}')
origin = {}
for oj in a.origin_jsonl:
    for l in open(oj, encoding='utf-8'):
        d = json.loads(l)
        if d.get('sha256'): origin[N(d['origin'])] = d
skips = [(re.compile(x.split('=', 1)[0]), x.split('=', 1)[1]) for x in a.skip]
incl = None
if a.include_list:
    incl = {N(l.strip()) for l in open(a.include_list, encoding='utf-8') if l.strip()}
plan = []
for spec in a.spec:
    src, sub, opre = spec.split('=')
    for dp, dn, fn in os.walk(src):
        dn.sort()
        for e in sorted(fn):
            p = os.path.join(dp, e)
            st = os.lstat(p)
            if not stat.S_ISREG(st.st_mode): sys.exit(f'non-regular {p}')
            relsrc = os.path.relpath(p, src)
            if relsrc.startswith('..') or os.path.isabs(relsrc): sys.exit(f'path escape {p}')
            rel = os.path.join(sub, N(relsrc))
            if any(part in ('', '.', '..') for part in rel.split('/')): sys.exit(f'bad name {rel!r}')
            if rel.lower().endswith(ARCH): sys.exit(f'archive file in source (unexpected): {p}')
            plan.append((p, rel, st, N(os.path.join(opre, relsrc)), relsrc != N(relsrc)))
rows, skipped, pre = [], [], []
for p, rel, st, okey, was_nfd in plan:
    reason = next((r for rx, r in skips if rx.search(rel)), None)
    if reason is None and incl is not None and rel not in incl: reason = a.include_reason
    s0 = sha(p); pre.append((p, st.st_size, st.st_mtime_ns))
    if reason:
        skipped.append(dict(raw_path=p, rel=rel, size=st.st_size, reason=reason, raw_sha256=s0)); continue
    if a.limit is not None and len(rows) >= a.limit:
        skipped.append(dict(raw_path=p, rel=rel, size=st.st_size, reason=f'pilot --limit {a.limit}', raw_sha256=s0)); continue
    t = os.path.join(dest, rel)
    os.makedirs(os.path.dirname(t), exist_ok=True)
    shutil.copyfile(p, t)
    os.utime(t, ns=(st.st_atime_ns, st.st_mtime_ns))
    s1 = sha(t)
    with open(t, 'rb') as f: hd = f.read(8)
    os.chmod(t, 0o444)
    o = origin.get(okey)
    ok = s0 == s1 and (o is None or o['sha256'] == s1)
    rows.append(dict(path=rel, src_path=p, src_name_nfd=was_nfd, size=st.st_size, sha256=s1, src_sha256=s0,
                     v1_origin_sha256=(o or {}).get('sha256', ''), v1_origin_role=(o or {}).get('role', ''), v1_pages=(o or {}).get('pages', ''),
                     ext=os.path.splitext(rel)[1].lower().lstrip('.'), magic='pdf' if hd.startswith(b'%PDF') else ('json' if hd.lstrip()[:1] in (b'[', b'{') else hd.hex()),
                     verify='ok' if ok else 'MISMATCH'))
post = [(p, os.stat(p).st_size, os.stat(p).st_mtime_ns) for p, *_ in pre]
def tsv(name, rs, cols):
    with open(os.path.join(intake, name), 'w', encoding='utf-8') as f:
        f.write('\t'.join(cols) + '\n')
        for r in rs: f.write('\t'.join(str(r[c]) for c in cols) + '\n')
if rows: tsv('members.tsv', rows, list(rows[0]))
if skipped: tsv('skipped.tsv', skipped, ['raw_path', 'rel', 'size', 'reason', 'raw_sha256'])
with open(os.path.join(intake, 'sha256sums.txt'), 'w', encoding='utf-8') as f:
    for r in rows: f.write(f"{r['sha256']}  {r['path']}\n")
g = collections.defaultdict(list)
for r in rows: g[r['sha256']].append(r['path'])
dups = [dict(sha256=k, n=len(v), paths=' | '.join(v)) for k, v in g.items() if len(v) > 1]
if dups: tsv('duplicates.tsv', dups, ['sha256', 'n', 'paths'])
subs = sorted({r['path'].split('/')[0] for r in rows})
summ = dict(dest=dest, files=len(rows), bytes=sum(r['size'] for r in rows), skipped=len(skipped), skipped_bytes=sum(s['size'] for s in skipped),
            skipped_reasons=dict(collections.Counter(s['reason'] for s in skipped)),
            by_subdir={k: dict(files=sum(1 for r in rows if r['path'].startswith(k + '/')), bytes=sum(r['size'] for r in rows if r['path'].startswith(k + '/'))) for k in subs},
            ext_count=dict(collections.Counter(r['ext'] for r in rows)), magic=dict(collections.Counter(r['magic'] for r in rows)),
            verify_mismatch=sum(r['verify'] != 'ok' for r in rows), v1_origin_matched=sum(bool(r['v1_origin_sha256']) for r in rows),
            nfd_renamed=sum(r['src_name_nfd'] for r in rows), source_unchanged=all(x[1:] == y[1:] for x, y in zip(pre, post)),
            sha_unique=len(g), same_bytes_extra_copies=sum(d['n'] - 1 for d in dups))
json.dump(summ, open(os.path.join(intake, 'intake_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
if a.manifest:
    m = json.load(open(a.manifest, encoding='utf-8'))
    m['result'] = {k: summ[k] for k in ('files', 'bytes', 'skipped', 'verify_mismatch', 'source_unchanged')}
    json.dump(m, open(os.path.join(intake, 'source_manifest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(summ, ensure_ascii=False, indent=1))
if summ['verify_mismatch'] or not summ['source_unchanged']: sys.exit('VERIFY FAILED')
