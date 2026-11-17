"""T4 라벨 교차 점검: 원천 문장의 키워드 대 산출 라벨(독립 키워드 규칙; 도구 정규식 아님)"""
import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
out = {}
for r in recs("sft"):
    if r["id"].startswith("disposition_labels:"):
        out[r["meta"]["qa_ref"]["qa_id"]] = r
KW = {
    "항소기각": r"항소(를|도|가)?[^.]{0,40}기각", "상고기각": r"상고[^.]{0,30}기각", "원심파기": r"파기", "원판결취소": r"(원심|제1심|원|1심)\s?(판결|판)[^.]{0,30}취소",
    "징역": r"징역", "금고": r"금고", "벌금": r"벌금", "집행유예": r"집행을\s?유예", "선고유예": r"선고를\s?유예", "무죄": r"무죄", "몰수": r"몰수", "추징": r"추징",
    "청구기각": r"청구[^.]{0,30}기각", "각하": r"각하",
}
miss = Counter(); extra = Counter(); ex = {}
n = 0
for q, r in out.items():
    labs = {x.strip() for x in r["messages"][-1]["content"].split(",")}
    txt = "\n".join(inp[q]["metadata"]["src"]["disposalcontent"])
    n += 1
    for l, pat in KW.items():
        has = re.search(pat, txt) is not None
        if has and l not in labs:
            miss[l] += 1; ex.setdefault(("miss", l), []).append(q)
        if (not has) and l in labs:
            extra[l] += 1; ex.setdefault(("extra", l), []).append(q)
print("records", n)
print("키워드 있는데 라벨 없음:", dict(miss))
print("라벨 있는데 키워드 없음:", dict(extra))
dist = Counter()
for r in out.values():
    for x in r["messages"][-1]["content"].split(","): dist[x.strip()] += 1
print(dist)
for k, v in ex.items():
    print("==", k, len(v))
    for q in v[:3]:
        print("   ", q[-30:], "|", " / ".join(s.strip().replace("\n", " ")[:90] for s in inp[q]["metadata"]["src"]["disposalcontent"])[:400], "=>", out[q]["messages"][-1]["content"])
