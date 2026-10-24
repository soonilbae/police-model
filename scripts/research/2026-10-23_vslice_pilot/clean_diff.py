# SPDX-License-Identifier: Apache-2.0
"""정제 전후 대조: PII 가린 자리(원문·앞뒤 문맥), 표 바꾼 블록, 바뀌지 않은 괘선 블록 표본.
사용: .venv/bin/python -I clean_diff.py <root> <out_dir>"""
import difflib, io, json, re, sys
from collections import Counter
from pathlib import Path
import zstandard

REPO = Path("/DATA/police-model")
root = Path(sys.argv[1]) / "output"
od = Path(sys.argv[2]); od.mkdir(parents=True, exist_ok=True)


def rows_dir(d):
    out = []
    for p in sorted((d / "documents").glob("*.jsonl.zst")):
        with p.open("rb") as f:
            out += [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")]
    return out


def one(base, tool, name):
    return next(x for x in (base / tool / name).iterdir() if (x / "manifest.json").is_file())


BOX = re.compile(r"[─-╿]")
summary = {}
for src in ("law", "precedent", "admrul"):
    clean = {r["id"]: r for r in rows_dir(one(root, "prep", f"{src}-clean"))}
    want = set(clean)
    orig = {}
    for r in rows_dir(one(REPO / "output", "ingest", f"{src}-text")):
        if r["id"] in want:
            orig[r["id"]] = r
    pii, tables, other = [], [], []
    for i, c in clean.items():
        a, b = orig[i]["text"], c["text"]
        if a == b:
            continue
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        for op, a0, a1, b0, b1 in sm.get_opcodes():
            if op == "equal":
                continue
            new = b[b0:b1]; old = a[a0:a1]
            if "[PII:" in new and not BOX.search(old):
                pii.append({"doc": i, "old": old, "new": new, "ctx": a[max(0, a0 - 60):a1 + 60]})
            elif BOX.search(old):
                tables.append({"doc": i, "old": old[:3000], "new": new[:3000]})
            else:
                other.append({"doc": i, "op": op, "old": old[:300], "new": new[:300]})
    (od / f"{src}_pii.json").write_text(json.dumps(pii, ensure_ascii=False, indent=1), encoding="utf-8")
    (od / f"{src}_tables.json").write_text(json.dumps(tables, ensure_ascii=False, indent=1), encoding="utf-8")
    (od / f"{src}_other.json").write_text(json.dumps(other, ensure_ascii=False, indent=1), encoding="utf-8")
    labels = Counter((r["labels"].get("exclude_reason")) for r in clean.values())
    meta_same = sum(1 for i in clean if clean[i]["metadata"] == orig[i]["metadata"])
    summary[src] = {"docs": len(clean), "changed_docs": sum(1 for i in clean if clean[i]["text"] != orig[i]["text"]),
                    "pii_spans": len(pii), "pii_by_new": dict(Counter(re.sub(r".*\[PII:(\w+)\].*", r"\1", p["new"], flags=re.S) for p in pii)),
                    "table_edits": len(tables), "other_edits": len(other), "exclude": dict(labels), "metadata_same": meta_same}
print(json.dumps(summary, ensure_ascii=False, indent=1))
(od / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
