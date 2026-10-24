"""manifest.json 계획대로 파일을 내려받고 검증한다(이어받기 가능).

사용: python -I download.py --dest /DATA/raw-data-agent [--only a,b] [--workers 12] [--retries 6]
  - HF 파일: hf_hub_download(revision 고정, local_dir=<dest>/<name>) — 중단된 파일은
    <dest>/<name>/.cache/huggingface/download/*.incomplete 에서 이어받음.
  - GitHub 파일: raw.githubusercontent.com/<repo>/<sha>/<path> 를 .part 로 받고 Range 로 이어받음.
  - 검증: 크기 + (LFS 면 sha256, 아니면 git blob sha1). 실패 시 지우고 재시도(지수 대기).
  - 결과: <dest>/<name>/checksums.sha256(파일별 sha256, sha256sum -c 형식),
          <dest>/<name>/_download_status.json(파일 수·바이트·실패·재시도).
  - 이미 검증된 파일(크기·mtime 이 <dest>/_state/verified.jsonl 과 같음)은 다시 해시하지 않음.
내려받은 파일은 열어 해석하지 않는다(해시만). 압축 해제 없음.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import threading
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "120")
os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "60")
from huggingface_hub import hf_hub_download  # noqa: E402

LOCK = threading.Lock()


def log(msg):
    with LOCK:
        print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


def hashes(path: Path):
    h256, h1 = hashlib.sha256(), hashlib.sha1()
    size = path.stat().st_size
    h1.update(f"blob {size}\0".encode())
    with open(path, "rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h256.update(b)
            h1.update(b)
    return h256.hexdigest(), h1.hexdigest()


class State:
    def __init__(self, dest: Path):
        self.p = dest / "_state" / "verified.jsonl"
        self.p.parent.mkdir(parents=True, exist_ok=True)
        self.d = {}
        if self.p.exists():
            for line in self.p.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.d[r["file"]] = r

    def get(self, fp: Path):
        r = self.d.get(str(fp))
        if r and fp.exists():
            st = fp.stat()
            if st.st_size == r["size"] and int(st.st_mtime) == r["mtime"]:
                return r["sha256"]
        return None

    def put(self, fp: Path, sha256):
        st = fp.stat()
        r = {"file": str(fp), "size": st.st_size, "mtime": int(st.st_mtime), "sha256": sha256}
        with LOCK:
            self.d[str(fp)] = r
            with open(self.p, "a") as f:
                f.write(json.dumps(r) + "\n")


def verify(fp: Path, ent):
    if not fp.exists():
        return False, None, "missing"
    if fp.stat().st_size != ent["size"]:
        return False, None, f"size {fp.stat().st_size} != {ent['size']}"
    s256, s1 = hashes(fp)
    if ent.get("sha256") and s256 != ent["sha256"]:
        return False, s256, "sha256 mismatch"
    if not ent.get("sha256") and ent.get("git_blob_sha1") and s1 != ent["git_blob_sha1"]:
        return False, s256, "git blob sha1 mismatch"
    return True, s256, "ok"


def gh_fetch(url, fp: Path):
    part = fp.with_name(fp.name + ".part")
    fp.parent.mkdir(parents=True, exist_ok=True)
    have = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    with urllib.request.urlopen(req, timeout=120) as r:
        mode = "ab" if (have and r.status == 206) else "wb"
        with open(part, mode) as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
    part.replace(fp)


def do_file(ds, ent, root: Path, state: State, retries):
    fp = root / ent["path"]
    cached = state.get(fp)
    if cached and (not ent.get("sha256") or cached == ent["sha256"]):
        return {"path": ent["path"], "ok": True, "sha256": cached, "attempts": 0, "skipped": True}
    if fp.exists():
        ok, s256, why = verify(fp, ent)
        if ok:
            state.put(fp, s256)
            return {"path": ent["path"], "ok": True, "sha256": s256, "attempts": 0, "skipped": True}
        log(f"[{ds['name']}] 기존 파일 불일치({why}) → 다시 받음: {ent['path']}")
        fp.unlink()
    errs = []
    for att in range(1, retries + 1):
        try:
            t0 = time.time()
            if ds["kind"] == "hf":
                hf_hub_download(ds["repo"], ent["path"], repo_type="dataset", revision=ds["revision"],
                                local_dir=str(root))
            else:
                url = f"https://raw.githubusercontent.com/{ds['repo']}/{ds['revision']}/{ent['path']}"
                gh_fetch(url, fp)
            ok, s256, why = verify(fp, ent)
            if ok:
                state.put(fp, s256)
                dt = time.time() - t0
                log(f"[{ds['name']}] OK {ent['path']} {ent['size']/1e6:.1f} MB {dt:.0f}s (시도 {att})")
                return {"path": ent["path"], "ok": True, "sha256": s256, "attempts": att, "errors": errs}
            errs.append(f"attempt {att}: verify {why}")
            log(f"[{ds['name']}] 검증 실패 {ent['path']}: {why}")
            if fp.exists():
                fp.unlink()
        except Exception as e:  # noqa: BLE001
            errs.append(f"attempt {att}: {type(e).__name__}: {str(e)[:300]}")
            log(f"[{ds['name']}] 오류 {ent['path']} 시도 {att}: {type(e).__name__}: {str(e)[:200]}")
        time.sleep(min(300, 5 * 2 ** (att - 1)) + random.random() * 3)
    return {"path": ent["path"], "ok": False, "sha256": None, "attempts": retries, "errors": errs}


def do_extra(ex, root: Path, retries):
    fp = root / ex["dest"]
    if fp.exists() and fp.stat().st_size > 0:
        return {"dest": ex["dest"], "url": ex["url"], "ok": True}
    err = None
    for att in range(1, retries + 1):
        try:
            req = urllib.request.Request(ex["url"], headers={"User-Agent": "Mozilla/5.0 (police-model downloader)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            tmp = fp.with_name(fp.name + ".part")
            tmp.write_bytes(data)
            tmp.replace(fp)
            return {"dest": ex["dest"], "url": ex["url"], "ok": True}
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
            time.sleep(3 * att)
    return {"dest": ex["dest"], "url": ex["url"], "ok": False, "error": err}


def finalize(ds, root: Path, results, extras_res, started):
    ok = [r for r in results if r["ok"]]
    bad = [r for r in results if not r["ok"]]
    lines = []
    for r in sorted(ok, key=lambda x: x["path"]):
        lines.append(f"{r['sha256']}  {r['path']}")
    for ex in extras_res:
        if ex["ok"]:
            s256, _ = hashes(root / ex["dest"])
            lines.append(f"{s256}  {ex['dest']}")
    (root / "checksums.sha256").write_text("\n".join(lines) + "\n")
    sizes = {f["path"]: f["size"] for f in ds["files"]}
    st = {
        "name": ds["name"], "repo": ds["repo"], "revision": ds["revision"],
        "status": "complete" if not bad else ("partial" if ok else "failed"),
        "planned_files": len(ds["files"]), "ok_files": len(ok), "failed_files": len(bad),
        "ok_bytes": sum(sizes[r["path"]] for r in ok),
        "retried": [{"path": r["path"], "attempts": r["attempts"], "errors": r.get("errors", [])}
                    for r in results if r.get("attempts", 0) > 1 or not r["ok"]],
        "extras": extras_res,
        "started": started, "finished": datetime.now(timezone.utc).isoformat(),
    }
    (root / "_download_status.json").write_text(json.dumps(st, ensure_ascii=False, indent=1))
    log(f"[{ds['name']}] 완료 판정: {st['status']} {st['ok_files']}/{st['planned_files']} 파일 {st['ok_bytes']/1e9:.2f} GB")
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--retries", type=int, default=6)
    a = ap.parse_args()
    dest = Path(a.dest).resolve()
    m = json.loads((dest / "manifest.json").read_text())
    only = set(x for x in a.only.split(",") if x)
    dss = [d for d in m["datasets"] if not only or d["name"] in only]
    dss.sort(key=lambda d: d["planned_bytes"])  # 작은 것부터
    state = State(dest)
    started = datetime.now(timezone.utc).isoformat()
    log(f"시작: {len(dss)} 데이터셋, {sum(d['planned_bytes'] for d in dss)/1e9:.2f} GB, workers={a.workers}")
    results = {d["name"]: [] for d in dss}
    pending = {d["name"]: len(d["files"]) for d in dss}
    allst = []
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {}
        for d in dss:
            root = dest / d["name"]
            root.mkdir(parents=True, exist_ok=True)
            for ent in d["files"]:
                futs[ex.submit(do_file, d, ent, root, state, a.retries)] = d
        for fu in as_completed(futs):
            d = futs[fu]
            try:
                r = fu.result()
            except Exception:  # noqa: BLE001
                r = {"path": "?", "ok": False, "errors": [traceback.format_exc()[-500:]], "attempts": 0}
            results[d["name"]].append(r)
            pending[d["name"]] -= 1
            if pending[d["name"]] == 0:
                root = dest / d["name"]
                exres = [do_extra(x, root, a.retries) for x in d.get("extras", [])]
                allst.append(finalize(d, root, results[d["name"]], exres, started))
    summ = {s["name"]: s["status"] for s in allst}
    log("요약: " + json.dumps(summ, ensure_ascii=False))
    log("ALL_DONE" if all(v == "complete" for v in summ.values()) else "ALL_DONE_WITH_FAILURES")
    return 0 if all(v == "complete" for v in summ.values()) else 2


if __name__ == "__main__":
    sys.exit(main())
