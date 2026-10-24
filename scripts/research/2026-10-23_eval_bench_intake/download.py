"""manifest.eval-2026-10-23.json 계획대로 평가 벤치 파일을 내려받고 검증한다(게시판 22번, 승인 D2-0168 ②).

사용: python3 -I download.py --dest /DATA/raw-data-agent [--only a,b] [--retries 4]
  - 파일마다 고정 리비전 URL 로 받는다: HF = https://huggingface.co/datasets/<repo>/resolve/<sha>/<path>,
    GitHub = https://raw.githubusercontent.com/<repo>/<sha>/<path>. .part 에 받고 검증 뒤 이름을 바꾼다.
  - 검증: 크기 + (LFS 면 sha256, 아니면 git blob sha1). 실패면 지우고 재시도.
  - 결과(2026-10-18 내려받기와 같은 꼴): <dest>/<name>/checksums.sha256(sha256sum -c 형식, extras 포함),
    <dest>/<name>/_download_status.json, <dest>/_state/verified.jsonl 에 덧붙임, 로그는 표준 출력(호출 쪽이 _logs/ 로).
  - 이미 있는 파일이 계획과 맞으면 다시 받지 않는다(이어받기). 표준 라이브러리만. 받은 파일은 열어 해석하지 않는다(해시만).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = {"User-Agent": "police-model eval-bench downloader (2026-10-23)"}
MANIFEST = "manifest.eval-2026-10-23.json"


def log(msg: str) -> None:
    print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


def hashes(p: Path):
    h256, h1 = hashlib.sha256(), hashlib.sha1()
    size = p.stat().st_size
    h1.update(f"blob {size}\0".encode())
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h256.update(b)
            h1.update(b)
    return h256.hexdigest(), h1.hexdigest()


def verify(p: Path, ent):
    if not p.exists():
        return False, None, "missing"
    if p.stat().st_size != ent["size"]:
        return False, None, f"size {p.stat().st_size} != {ent['size']}"
    s256, s1 = hashes(p)
    if ent.get("sha256") and s256 != ent["sha256"]:
        return False, s256, "sha256 mismatch"
    if not ent.get("sha256") and s1 != ent["git_blob_sha1"]:
        return False, s256, "git blob sha1 mismatch"
    return True, s256, "ok"


def url_of(src) -> str:
    q = urllib.parse.quote(src["path"])
    if src["kind"] == "hf":
        return f"https://huggingface.co/datasets/{src['repo']}/resolve/{src['revision']}/{q}"
    return f"https://raw.githubusercontent.com/{src['repo']}/{src['revision']}/{q}"


def fetch(url: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(part, "wb") as f:
        for b in iter(lambda: r.read(1 << 20), b""):
            f.write(b)
    part.replace(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--retries", type=int, default=4)
    a = ap.parse_args()
    dest = Path(a.dest).resolve()
    m = json.loads((dest / MANIFEST).read_text(encoding="utf-8"))
    only = {x for x in a.only.split(",") if x}
    state = dest / "_state" / "verified.jsonl"
    state.parent.mkdir(exist_ok=True)
    summary = {}
    for ds in m["datasets"]:
        if only and ds["name"] not in only:
            continue
        root = dest / ds["name"]
        root.mkdir(exist_ok=True)
        started = datetime.now(timezone.utc).isoformat()
        results, extras_res = [], []
        for ent in ds["files"]:
            p = root / ent["path"]
            if (root.resolve() not in p.resolve().parents) or ".." in ent["path"].split("/"):
                raise SystemExit(f"목적지 밖 경로 거부: {ent['path']}")
            ok, s256, why = verify(p, ent)
            att, errs = 0, []
            while not ok and att < a.retries:
                att += 1
                try:
                    t0 = time.time()
                    fetch(url_of(ent["src"]), p)
                    ok, s256, why = verify(p, ent)
                    if ok:
                        log(f"[{ds['name']}] OK {ent['path']} {ent['size']} B {time.time()-t0:.1f}s (시도 {att})")
                    else:
                        errs.append(f"attempt {att}: verify {why}")
                        log(f"[{ds['name']}] 검증 실패 {ent['path']}: {why}")
                        p.unlink(missing_ok=True)
                except Exception as e:  # noqa: BLE001
                    errs.append(f"attempt {att}: {type(e).__name__}: {str(e)[:200]}")
                    log(f"[{ds['name']}] 오류 {ent['path']} 시도 {att}: {type(e).__name__}: {str(e)[:200]}")
                if not ok:
                    time.sleep(3 * att)
            if ok and att == 0:
                log(f"[{ds['name']}] 이미 있음(검증 통과) {ent['path']}")
            if ok:
                st = p.stat()
                with open(state, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"file": str(p), "size": st.st_size, "mtime": int(st.st_mtime), "sha256": s256}) + "\n")
            results.append(dict(path=ent["path"], ok=ok, sha256=s256, attempts=att, errors=errs))
        for ex in ds.get("extras", []):
            p = root / ex["dest"]
            okx, err = p.exists() and p.stat().st_size > 0, None
            for att in range(1, a.retries + 1):
                if okx:
                    break
                try:
                    fetch(ex["url"], p)
                    okx = p.stat().st_size > 0
                    log(f"[{ds['name']}] extra OK {ex['dest']} ← {ex['url']}")
                except Exception as e:  # noqa: BLE001
                    err = f"{type(e).__name__}: {e}"
                    time.sleep(3 * att)
            extras_res.append(dict(ex, ok=okx, error=err, sha256=hashes(p)[0] if okx else None))
        lines = [f"{r['sha256']}  {r['path']}" for r in sorted(results, key=lambda r: r["path"]) if r["ok"]]
        lines += [f"{e['sha256']}  {e['dest']}" for e in extras_res if e["ok"]]
        (root / "checksums.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
        bad = [r for r in results if not r["ok"]] + [e for e in extras_res if not e["ok"]]
        okf = [r for r in results if r["ok"]]
        sizes = {f["path"]: f["size"] for f in ds["files"]}
        st = dict(name=ds["name"], repo=ds["repo"], revision=ds["revision"],
                  sources=[dict(kind=s["kind"], repo=s["repo"], revision=s["revision"]) for s in ds["sources"]],
                  status="complete" if not bad else ("partial" if okf else "failed"),
                  planned_files=len(ds["files"]), ok_files=len(okf), failed_files=len(bad),
                  ok_bytes=sum(sizes[r["path"]] for r in okf),
                  retried=[r for r in results if r["attempts"] > 1 or not r["ok"]],
                  extras=extras_res, started=started, finished=datetime.now(timezone.utc).isoformat())
        (root / "_download_status.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"[{ds['name']}] 완료 판정: {st['status']} {st['ok_files']}/{st['planned_files']} 파일 {st['ok_bytes']} B, extras {sum(e['ok'] for e in extras_res)}/{len(extras_res)}")
        summary[ds["name"]] = st["status"]
    log("요약: " + json.dumps(summary, ensure_ascii=False))
    done = all(v == "complete" for v in summary.values())
    log("ALL_DONE" if done else "ALL_DONE_WITH_FAILURES")
    return 0 if done else 2


if __name__ == "__main__":
    sys.exit(main())
