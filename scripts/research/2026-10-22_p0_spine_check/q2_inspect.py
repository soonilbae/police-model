"""smoke 산출물 규약 직접 측정: manifest 마지막 쓰기(mtime_ns)·files sha·디스크 집합·_partial/_tmp 잔재·spans 코드포인트·
_registry 정규 JSON·index 지우고 다시 만들기 digest."""
import hashlib, json, os, sqlite3, sys, unicodedata
from pathlib import Path
from pmodel_testing import smoke
root = Path(sys.argv[1]); out = root / "output"
for m in sorted(out.glob("*/*/*/manifest.json")):
    d = m.parent
    if any(p.startswith("_") for p in d.relative_to(out).parts): continue
    man = json.loads(m.read_text())
    others = [p for p in d.rglob("*") if p.is_file() and p != m]
    late = [p.name for p in others if p.stat().st_mtime_ns > m.stat().st_mtime_ns]
    bad = [f["path"] for f in man["files"] if hashlib.sha256((d / f["path"]).read_bytes()).hexdigest() != f["sha256"]
           or (d / f["path"]).stat().st_size != f["size"]]
    disk = {p.relative_to(d).as_posix() for p in others}
    listed = {f["path"] for f in man["files"]}
    print(d.relative_to(out), "manifest_last", not late, late, "sha_bad", bad,
          "unlisted", sorted(disk - listed), "missing", sorted(listed - disk))
print("residue _tmp:", [p.name for p in out.rglob("_tmp*")], "| *.tmp:", [str(p) for p in out.rglob("*.tmp")])
print("_partial dirs:", sorted(p.name[:12] for p in (out / "_partial").iterdir()) if (out / "_partial").exists() else None)
# spans
n = bad = nfd = 0; samples = []
for f in sorted(out.glob("stub-a/*/*/items/*.jsonl")):
    for ln in f.read_text(encoding="utf-8").splitlines():
        r = json.loads(ln)
        nfd += unicodedata.normalize("NFC", r["text"]) != r["text"]
        for s in r["spans"]:
            n += 1
            cp = r["text"][s["start"]:s["end"]] == s["text"]
            b = r["text"].encode()[s["start"]:s["end"]].decode("utf-8", "replace") == s["text"]
            bad += not cp
            if len(samples) < 3 and r["text"] != r["text"].encode().decode("ascii", "ignore"):
                samples.append((r["id"], s, "cp_ok", cp, "byte_would_match", b, "start_nonzero", s["start"] != 0))
print("spans", n, "cp_mismatch", bad, "text_not_NFC", nfd); [print(" ", x) for x in samples]
starts = sorted({json.loads(l)["spans"][0]["start"] for f in out.glob("stub-a/*/*/items/*.jsonl") for l in f.read_text().splitlines()})
print("distinct span starts", starts)
# registry
for j in sorted((out / "_registry").glob("*.jsonl")):
    lines = [l for l in j.read_text(encoding="utf-8").splitlines()]
    canon = [json.dumps(json.loads(l), ensure_ascii=False, sort_keys=True) == l for l in lines if l]
    print("registry", j.name, "lines", len(lines), "canonical", all(canon), sum(canon), "ends_nl", j.read_bytes().endswith(b"\n"))
    if lines: print("   first:", lines[0][:300])
