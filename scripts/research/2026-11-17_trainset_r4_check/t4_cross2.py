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
pat = re.compile(r"(기각|취소|각하)(하는|할)\s?(바|것인바|것이므로)|(기각|취소|각하)하는\s?것으로")
c = Counter(); ex = []
for q, r in out.items():
    labs = {x.strip() for x in r["messages"][-1]["content"].split(",")}
    for s in inp[q]["metadata"]["src"]["disposalcontent"]:
        m = pat.search(s)
        if m:
            kind = m.group(1) or m.group(4)
            c[kind] += 1
            ex.append((q, kind, s.strip().replace("\n", " ")[:140], sorted(labs)))
print("sentences with 하는 바 / 하는 것으로 forms in kept records:", dict(c), "records", len({e[0] for e in ex}))
for e in ex[:14]:
    print(e[0][-26:], e[1], "|", e[2], "=>", e[3])
# 문장 길이 > 200 (이유 문장 섞임 의심) 가 든 산출 레코드
lg = Counter()
for q in out:
    ss = inp[q]["metadata"]["src"]["disposalcontent"]
    lg["has_long_sentence_gt250"] += any(len(s) > 250 for s in ss)
    lg["has_reason_marker"] += any(re.search(r"(이유 없|이유없|받아들일 수 없|정당하므로|인정되지 아니|타당하므로|부당하므로)", s) for s in ss)
print(lg, len(out))
# disposalform 독립성: 라벨 집합과 form 교차
cf = Counter()
for q, r in out.items():
    f = inp[q]["metadata"]["src"]["disposalform"]
    cf[f] += 1
print("disposalform 분포(산출)", cf)
# 같은 disposalcontent 에서 form 이 다른 쌍 라벨이 같은가 — form 과 라벨의 관계 표본
tab = {}
for q, r in out.items():
    f = inp[q]["metadata"]["src"]["disposalform"]
    tab.setdefault(r["messages"][-1]["content"], Counter())[f] += 1
for k, v in sorted(tab.items(), key=lambda kv: -sum(kv[1].values()))[:8]:
    print(k, dict(v))
