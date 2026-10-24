# SPDX-License-Identifier: Apache-2.0
"""표본 고르기(A3) 독립 재계산 + 전체 규모 사실(시점 분리 후보·경찰 소관·판시사항 표지).
사용: .venv/bin/python -I sample_recheck.py <root> <out.json>"""
import hashlib, io, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
import zstandard

REPO = Path("/DATA/police-model")
root = Path(sys.argv[1]) / "output"
KEY = {"law": "법령키", "precedent": "판례정보일련번호", "admrul": "행정규칙일련번호"}


def docs(src):
    d = next(x for x in (REPO / "output/ingest" / f"{src}-text").iterdir() if (x / "manifest.json").is_file())
    for p in sorted((d / "documents").glob("*.jsonl.zst")):
        with p.open("rb") as f:
            for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"):
                yield json.loads(l)


def h(prefix, k):
    return hashlib.sha256(f"{prefix}{k}".encode()).hexdigest()


def rows(d, sub):
    out = []
    for p in sorted((d / sub).glob("*.jsonl.zst")):
        with p.open("rb") as f:
            out += [json.loads(l) for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")]
    return out


def one(tool, name):
    return next(x for x in (root / tool / name).iterdir() if (x / "manifest.json").is_file())


MARK = re.compile(r"\((적극|소극)\)")
res = {}
units = {}
info = {}
for src in ("law", "precedent", "admrul"):
    u = defaultdict(list)
    ts, police, polar_ts, undated, dangi = [], set(), 0, 0, 0
    for r in docs(src):
        s = r["metadata"]["src"]
        k = str(s[KEY[src]])
        u[k].append(r["id"])
        if src == "precedent":
            dt = s.get("선고일자")
            if dt is None:
                undated += 1
                continue
            y = dt // 10000
            if y >= 4000:
                dt -= 2333 * 10000; dangi += 1
            if dt >= 20250701:
                ts.append(k)
                sec = r["text"].split("## 판시사항", 1)
                if len(sec) == 2:
                    body = sec[1].split("\n## ", 1)[0]
                    polar_ts += len(MARK.findall(body))
        if src == "law" and r["metadata"]["doc_kind"] == "law_main":
            if "경찰청" in [x.strip() for x in str(s.get("소관부처") or "").split(",")]:
                police.add(k)
    units[src] = u
    top = sorted(u, key=lambda k: h("sample:", k))[:50]
    info[src] = {"units": len(u), "docs": sum(map(len, u.values())), "top50": top,
                 "top50_docs": sum(len(u[k]) for k in top)}
    if src == "precedent":
        info[src].update({"time_split_full": len(ts), "time_split_in_top50": sorted(set(ts) & set(top)),
                          "undated_full": undated, "dangi_full": dangi, "polarity_markers_in_time_split_full": polar_ts,
                          "time_split_min_hash": sorted(ts, key=lambda k: h("sample:", k))[:3]})
    if src == "law":
        info[src].update({"police_statutes_full": len(police), "police_in_top50": sorted(police & set(top)),
                          "police_min_hash": sorted(police, key=lambda k: h("sample:", k))[:2]})

reg = rows(one("pbench", "id-registry-v0"), "units")
reg_docs = {u["doc_id"] for u in reg}
for src in ("law", "precedent", "admrul"):
    clean = rows(one("prep", f"{src}-clean"), "documents")
    ids = {r["id"] for r in clean}
    top_ids = {i for k in info[src]["top50"] for i in units[src][k]}
    extra = ids - top_ids
    extra_units = sorted({k for k, v in units[src].items() if set(v) & extra})
    info[src].update({"prep_docs": len(ids), "prep_minus_top50_docs": len(extra), "extra_units": extra_units,
                      "top50_minus_prep": len(top_ids - ids)})
    info[src].pop("top50")
res["sample"] = info
res["registry_docs"] = sorted(reg_docs)[:5]
Path(sys.argv[2]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
