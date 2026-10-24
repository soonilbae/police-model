"""Safe tar intake: list, check, extract regular files with sha256, write records.
usage: python3 -I tar_intake.py TAR DEST INTAKE_DIR [--byproduct NAME=RECORDNAME ...] [--list-only]
"""
import sys, os, tarfile, hashlib, json, unicodedata, time, stat, collections

def main():
    args = sys.argv[1:]
    list_only = '--list-only' in args
    args = [a for a in args if a != '--list-only']
    byp = {}
    rest = []
    i = 0
    while i < len(args):
        if args[i] == '--byproduct':
            k, v = args[i+1].split('=', 1); byp[k] = v; i += 2
        else:
            rest.append(args[i]); i += 1
    tarp, dest, intake = rest
    os.makedirs(intake, exist_ok=True)
    st0 = os.stat(tarp)
    bad = []
    rows = []
    with tarfile.open(tarp, 'r:') as tf:
        members = tf.getmembers()
    for m in members:
        n = m.name
        kind = 'file' if m.isreg() else 'dir' if m.isdir() else 'symlink' if m.issym() else 'hardlink' if m.islnk() else 'other'
        reason = []
        if n.startswith('/') or n.startswith('\\'): reason.append('absolute')
        parts = n.replace('\\', '/').split('/')
        if '..' in parts: reason.append('dotdot')
        if kind in ('symlink', 'hardlink', 'other'): reason.append(kind)
        if unicodedata.normalize('NFC', n) != n: reason.append('non-nfc')
        if reason: bad.append((n, reason))
        rows.append((n, kind, m.size, oct(m.mode), time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(m.mtime)), m.uname, m.gname, m.linkname, ';'.join(reason)))
    with open(os.path.join(intake, 'tar_members.tsv'), 'w') as f:
        f.write('tar_path\tkind\tsize\tmode\tmtime_utc\tuname\tgname\tlinkname\tflag\n')
        for r in rows: f.write('\t'.join(map(str, r)) + '\n')
    pre = {'tar': tarp, 'size': st0.st_size, 'mtime_ns': st0.st_mtime_ns, 'members': len(rows),
           'kinds': dict(collections.Counter(r[1] for r in rows)), 'unsafe': bad}
    json.dump(pre, open(os.path.join(intake, 'tar_check_pre.json'), 'w'), ensure_ascii=False, indent=1)
    if bad:
        print('UNSAFE members — refusing to extract', bad[:20]); sys.exit(3)
    if list_only:
        print(json.dumps(pre, ensure_ascii=False)); return
    if os.path.exists(dest) and any(e.name != '_intake' for e in os.scandir(dest)):
        print('dest not empty'); sys.exit(4)
    os.makedirs(dest, exist_ok=True)
    out = []; skipped = []
    t0 = time.time()
    with tarfile.open(tarp, 'r:') as tf:
        for m in tf:
            if not m.isreg():
                continue
            if m.name in byp:
                target = os.path.join(intake, byp[m.name]); rel = None
            else:
                rel = m.name
                target = os.path.join(dest, rel)
            real = os.path.realpath(target)
            base = os.path.realpath(intake if rel is None else dest)
            assert real.startswith(base + os.sep), target
            os.makedirs(os.path.dirname(target), exist_ok=True)
            src = tf.extractfile(m)
            h = hashlib.sha256(); n = 0
            with open(target, 'xb') as w:
                while True:
                    b = src.read(1 << 20)
                    if not b: break
                    h.update(b); w.write(b); n += len(b)
            assert n == m.size, (m.name, n, m.size)
            os.utime(target, (m.mtime, m.mtime))
            os.chmod(target, 0o444)
            if rel is None:
                skipped.append((m.name, m.size, 'byproduct (processing checkpoint, not a manual) — copied to _intake/' + byp[m.name], h.hexdigest()))
            else:
                out.append((rel, m.name, m.size, h.hexdigest()))
    # post: re-read from disk independently
    def head(p):
        with open(p, 'rb') as f: return f.read(8)
    final = []
    mism = 0
    magic = collections.Counter()
    for rel, tp, size, sha in out:
        p = os.path.join(dest, rel)
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
        dsz = os.path.getsize(p)
        ok = (h.hexdigest() == sha and dsz == size)
        if not ok: mism += 1
        hd = head(p)
        mg = 'pdf' if hd.startswith(b'%PDF') else 'zip' if hd.startswith(b'PK\x03\x04') else 'gzip' if hd.startswith(b'\x1f\x8b') else 'hwp-ole' if hd.startswith(b'\xd0\xcf\x11\xe0') else '7z' if hd.startswith(b"7z\xbc\xaf") else 'rar' if hd.startswith(b'Rar!') else 'other:' + hd[:4].hex()
        magic[mg] += 1
        ext = os.path.splitext(rel)[1].lower().lstrip('.')
        final.append((rel, tp, size, sha, ext, mg, 'ok' if ok else 'MISMATCH'))
    with open(os.path.join(intake, 'members.tsv'), 'w') as f:
        f.write('path\ttar_path\tsize\tsha256\text\tmagic\tverify\n')
        for r in final: f.write('\t'.join(map(str, r)) + '\n')
    with open(os.path.join(intake, 'skipped.tsv'), 'w') as f:
        f.write('tar_path\tsize\treason\tsha256\n')
        for r in skipped: f.write('\t'.join(map(str, r)) + '\n')
    with open(os.path.join(intake, 'sha256sums.txt'), 'w') as f:
        for r in final: f.write(f'{r[3]}  {r[0]}\n')
    st1 = os.stat(tarp)
    ext_c = collections.Counter(r[4] for r in final)
    ext_b = collections.Counter()
    for r in final: ext_b[r[4]] += r[2]
    disk_files = sum(len(fs) for d, _, fs in os.walk(dest) if '_intake' not in os.path.relpath(d, dest).split(os.sep))
    summ = {'dest': dest, 'files': len(final), 'bytes': sum(r[2] for r in final), 'ext_count': dict(ext_c), 'ext_bytes': dict(ext_b),
            'magic': dict(magic), 'verify_mismatch': mism, 'disk_files': disk_files, 'skipped': len(skipped),
            'tar_regular_files': sum(1 for r in rows if r[1] == 'file'),
            'size_min': min(r[2] for r in final), 'size_max': max(r[2] for r in final),
            'zero_byte': sum(1 for r in final if r[2] == 0),
            'sha_unique': len(set(r[3] for r in final)),
            'elapsed_s': round(time.time() - t0, 1),
            'tar_unchanged': (st1.st_size, st1.st_mtime_ns) == (st0.st_size, st0.st_mtime_ns)}
    json.dump(summ, open(os.path.join(intake, 'intake_summary.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))

main()
