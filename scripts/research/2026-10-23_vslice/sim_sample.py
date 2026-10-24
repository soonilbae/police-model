"""--sample 크기 모의: 단위(법령=법령키, 판례=문서 id, 행정규칙=행정규칙일련번호)를 sha256(키) 순으로 앞 N개 고르면
각 단계 재료가 몇 개 나오나. 보존 배정은 sha256('holdout:'+키) 의 앞 8자리/2^32 < p 로 모의."""
import sys, pickle, hashlib, json, glob, io, re
from collections import Counter, defaultdict
import zstandard
out = sys.argv[1]
rows = pickle.load(open(out + "/rows.pkl", "rb"))
TPC = {"law_main": .567, "law_addenda": .640, "law_annex": .312, "precedent": .580,
       "admrul_main": .552, "admrul_addenda": .708, "admrul_annex": .328}
def h(s): return hashlib.sha256(s.encode()).hexdigest()
def hold(k, p): return int(h("holdout:" + k)[:8], 16) / 2**32 < p
# 판례 표지 수
marks = {}
for f in sorted(glob.glob("/DATA/police-model/output/ingest/precedent-text/*/documents/shard_*.jsonl.zst")):
    with open(f, "rb") as fh:
        for l in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8"):
            o = json.loads(l)
            m = re.search(r"## 판시사항\n\n(.*?)(?:\n## |\Z)", o["text"], re.S)
            marks[o["id"]] = len(re.findall(r"\((?:적극|소극)\)", m.group(1))) if m else 0
units = {}
g = defaultdict(list)
for r in rows["law"]: g[r.get("key")].append(r)
units["law"] = g
g = defaultdict(list)
for r in rows["admrul"]: g[r.get("ser") or r.get("key")].append(r)
units["admrul"] = g
units["precedent"] = {r["id"]: [r] for r in rows["precedent"]}
R = {}
for s, U in units.items():
    order = sorted(U, key=lambda k: h(str(k)))
    for N in (10, 20, 50, 100, 200):
        sel = order[:N]
        docs = [r for k in sel for r in U[k]]
        d = {"units": N, "docs": len(docs), "chars": sum(r["len"] for r in docs),
             "est_tokens": int(sum(r["len"] * TPC[r["k"]] for r in docs)),
             "max_doc_chars": max(r["len"] for r in docs),
             "excluded_docs": sum(1 for r in docs if r["ex"]),
             "dup_group_docs": sum(1 for r in docs if r["dg"])}
        if s in ("law", "admrul"):
            mains = [r for r in docs if r["k"].endswith("_main")]
            d["mains"] = len(mains)
            d["mains_with_articles"] = sum(1 for r in mains if r["arts"])
            d["titled_articles"] = sum(sum(1 for a in r["arts"] if a[1]) for r in mains)
            d["police_mains"] = sum(1 for r in mains if r.get("dept") and "경찰" in r["dept"])
        else:
            d["with_pansi"] = sum(1 for r in docs if r["has_pansi"])
            d["polarity_markers"] = sum(marks[r["id"]] for r in docs)
            d["with_ref"] = sum(1 for r in docs if r["ref"])
            d["with_jumun_pol"] = sum(1 for r in docs if r["pol"] and r["pol"] != ["주문없음"])
            d["criminal"] = sum(1 for r in docs if r["ctype"] == "형사")
        for p in (0.1, 0.2):
            hk = [k for k in sel if hold(str(k), p)]
            d[f"holdout_units@{p}"] = len(hk)
        R[f"{s}@{N}"] = d
json.dump(R, open(out + "/sim_sample.json", "w"), ensure_ascii=False, indent=1)
for k, v in R.items(): print(k, v)
