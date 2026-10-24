"""원본(/DATA/raw-data-agent/<이름>) 상태를 읽기만으로 확인한다 — 시작 조건(절차 §1.1·§1.2)과 원본 불변(§5.6).

  snapshot: 전 파일의 (상대경로, 크기, mtime_ns, inode) + checksums.sha256 파일 자체의 sha256 + *.incomplete 수
            + `--sha` 면 checksums.sha256 의 모든 항목을 다시 계산해 대조(sha256sum -c 와 같음).
  --compare PRE.json: 앞 스냅숏과 비교(크기·mtime·내용 해시 목록이 같아야 함; 하드 링크로 늘어난 링크 수는 허용).

실행: python3 -I raw_check.py --raw-dir /DATA/raw-data-agent/<이름> --out <json> [--sha] [--compare <pre.json>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CHUNK = 8 << 20


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sha", action="store_true")
    ap.add_argument("--compare", default=None)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    raw = Path(a.raw_dir).resolve()
    t0 = time.time()
    files = {}
    for root, dirs, fs in os.walk(raw, followlinks=False):
        for fn in fs:
            p = Path(root) / fn
            st = p.lstat()
            files[p.relative_to(raw).as_posix()] = [st.st_size, st.st_mtime_ns, st.st_ino]
    ck = raw / "checksums.sha256"
    entries = {}
    for line in ck.read_text(encoding="utf-8").splitlines():
        if line.strip():
            h, name = line.split(None, 1)
            entries[name.lstrip("*").strip()] = h.lower()
    out = dict(raw_dir=str(raw), at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), files=len(files),
               bytes=sum(v[0] for v in files.values()), incomplete=sum(1 for k in files if k.endswith(".incomplete")),
               checksums_file_sha256=sha256_file(ck), checksum_entries=len(entries),
               checksum_entries_missing_on_disk=sorted(k for k in entries if k not in files))
    if a.sha:
        def chk(item):
            k, h = item
            return k if (k not in files or sha256_file(raw / k) != h) else None
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            bad = [k for k in ex.map(chk, entries.items()) if k]
        out.update(sha_checked=len(entries), sha_mismatch=bad)
    st_path = raw / "_download_status.json"
    out["download_status"] = json.loads(st_path.read_text(encoding="utf-8")).get("status") if st_path.exists() else None
    out["listing"] = files
    ok = out["download_status"] == "complete" and out["incomplete"] == 0 and not out["checksum_entries_missing_on_disk"] and not out.get("sha_mismatch")
    if a.compare:
        pre = json.loads(Path(a.compare).read_text(encoding="utf-8"))
        changed = sorted(k for k in set(pre["listing"]) | set(files)
                         if (pre["listing"].get(k) or [None, None])[:2] != (files.get(k) or [None, None])[:2])
        out["compare"] = dict(pre=a.compare, pre_at=pre["at"], changed=changed[:50], changed_count=len(changed),
                              checksums_file_same=pre["checksums_file_sha256"] == out["checksums_file_sha256"])
        ok = ok and not changed and out["compare"]["checksums_file_same"]
    out["ok"] = ok
    out["seconds"] = round(time.time() - t0, 1)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "listing"}, ensure_ascii=False)[:1500])
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
