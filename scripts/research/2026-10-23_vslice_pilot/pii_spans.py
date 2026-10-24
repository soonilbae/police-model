# SPDX-License-Identifier: Apache-2.0
"""가린 자리 [PII:<범주>] 마다 원문 글자를 앞뒤 문맥으로 되찾음(빠른 판 — difflib 없음). 범주별 표본을 해시 순으로.
사용: .venv/bin/python -I pii_spans.py <root> <out.json> [표본 수]"""
import hashlib, io, json, re, sys
from pathlib import Path
import zstandard
REPO = Path("/DATA/police-model")
root = Path(sys.argv[1]) / "output"; K = int(sys.argv[3]) if len(sys.argv) > 3 else 8
MK = re.compile(r"\[PII:(\w+)\]")


def rows_dir(d):
    for p in sorted((d / "documents").glob("*.jsonl.zst")):
        with p.open("rb") as f:
            for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
                yield json.loads(l)


def one(base, tool, name):
    return next(x for x in (base / tool / name).iterdir() if (x / "manifest.json").is_file())


res = {}
for src in ("law", "precedent", "admrul"):
    clean = {r["id"]: r["text"] for r in rows_dir(one(root, "prep", f"{src}-clean")) if "[PII:" in r["text"]}
    orig = {r["id"]: r["text"] for r in rows_dir(one(REPO / "output", "ingest", f"{src}-text")) if r["id"] in clean}
    spans = []
    for i, c in clean.items():
        o = orig[i]
        for m in MK.finditer(c):
            pre = MK.sub("", c[max(0, m.start() - 30):m.start()])
            post = c[m.end():m.end() + 12]
            post = post[:post.find("[PII:")] if "[PII:" in post else post
            a = o.find(pre) if pre else -1
            if a < 0:
                spans.append({"doc": i, "cat": m.group(1), "old": None}); continue
            a += len(pre)
            b = o.find(post, a) if post else a + 20
            old = o[a:b] if 0 <= b - a <= 60 else None
            spans.append({"doc": i, "cat": m.group(1), "old": old, "ctx": o[max(0, a - 30):a + 60]})
    by = {}
    for s in spans:
        by.setdefault(s["cat"], []).append(s)
    res[src] = {c: {"n": len(L), "sample": sorted(L, key=lambda s: hashlib.sha256((s["doc"] + str(s["old"])).encode()).hexdigest())[:K]} for c, L in by.items()}
Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for src, v in res.items():
    for c, x in v.items():
        print(f"== {src} {c} {x['n']}")
        for s in x["sample"]:
            print("   ", repr(s["old"]), "|", repr((s.get("ctx") or "")[:95]))
