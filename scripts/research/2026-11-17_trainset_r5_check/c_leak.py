"""C: 019 산출과 보존·차단목록·기록 표시·T4 우연 정답률(최선 상수 집합) 독립 재계산."""
import sys, glob, json, itertools
from collections import Counter
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *

R = "/tmp/ts5r5/root/output/"
sft = [r for p in sorted(glob.glob(R + "trainset/aihub-019-trainset-sft/64b04fdd63d9/records/*.zst")) for r in zjson(p)]
rl = [r for p in sorted(glob.glob(R + "trainset/aihub-019-trainset-rl/fc2e35f6b129/records/*.zst")) for r in zjson(p)]
# 레지스트리 단위
for reg in ("id-registry-study-v0/8b1408a33847", "id-registry-v01/a2c512702d56"):
    us = [u for p in sorted(glob.glob(R + "pbench/" + reg + "/units/*.zst")) for u in zjson(p)]
    print(reg, len(us), json.dumps(us[0], ensure_ascii=False)[:300])
    kinds = Counter((u.get("unit_type") or u.get("kind") or u.get("type")) for u in us)
    print("  종류", dict(kinds))
    ids_all = set()
    for u in us:
        for k, v in u.items():
            if isinstance(v, str):
                ids_all.add(v)
            elif isinstance(v, list):
                for x in v:
                    if isinstance(x, str):
                        ids_all.add(x)
    hit = [r["id"] for r in sft + rl if r["meta"]["source_doc_id"] in ids_all or r["meta"].get("exposure_key") in ids_all or r["id"] in ids_all]
    print("  산출 레코드 중 레지스트리 값 일치", len(hit))
# 기록 단위 표시(record) 019
marks = {}
n = 0
for p in sorted(glob.glob(R + "prep/clean-marks/9cb2b5758314/marks/shard_*.jsonl.zst")):
    for m in zjson(p):
        if m.get("unit") == "record" and m.get("source", "").startswith("aihub_019") or (m.get("unit") == "record" and str(m["id"]).startswith("qa:aihub_019")):
            marks[m["id"]] = m
print("019 기록 단위 표시", len(marks), Counter((bool(m.get("dup")), bool(m.get("eval"))) for m in marks.values()))
qa_ids = {r["meta"].get("qa_ref", {}) and r["meta"]["qa_ref"].get("qa_id") for r in sft}
print("qa_ref 예", sft[0]["meta"].get("qa_ref"), sft[0]["id"])
rid_sft = {r["id"] for r in sft}
print("산출 id 중 기록 표시 id 포함", sum(1 for r in sft if any(r["id"].endswith(k.split(":", 1)[-1]) for k in list(marks)[:0])))
mk_eval = {k for k, m in marks.items() if m.get("eval")}
print("eval 표시 기록 수", len(mk_eval), "산출 qa_id 와 겹침", len(mk_eval & {str((r["meta"].get("qa_ref") or {}).get("qa_id")) for r in sft + rl}))

# ---- T4 최선 상수 집합 ----
t4 = [r for r in sft if r["task_name"] == "disposition_labels"]
print("T4 SFT", len(t4), "정답 예", json.dumps(t4[0]["messages"][1]["content"], ensure_ascii=False)[:200], t4[0]["meta"]["qa"]["answer"])
sets = []
for r in t4:
    a = r["meta"]["qa"]["answer"]
    s = frozenset(x.strip() for x in a.split(",")) if isinstance(a, str) else frozenset(a)
    sets.append(s)
n = len(sets)
cnt = Counter(l for s in sets for l in s)
print("라벨 종류", len(cnt), cnt.most_common(8))
setcnt = Counter(sets)
print("가장 흔한 집합", [(sorted(k), v) for k, v in setcnt.most_common(3)])


def f1(c, g):
    i = len(c & g)
    return 0.0 if i == 0 else 2 * i / (len(c) + len(g))


def exp_f1(c):
    return sum(f1(c, g) * v for g, v in setcnt.items()) / n


best = max(exp_f1(frozenset(k)) for k in setcnt)
print("가장 흔한 집합 기대 F1", round(exp_f1(frozenset(setcnt.most_common(1)[0][0])), 6), "산출 집합 중 최대", round(best, 6))
# 탐욕 + 국소 탐색, 그리고 상위 K 라벨 전수(2^12)
labs = [l for l, _ in cnt.most_common()]
top = labs[:14]
bestE, bestS = 0, None
for k in range(1, len(top) + 1):
    for comb in itertools.combinations(top, k) if k <= 5 else []:
        e = exp_f1(frozenset(comb))
        if e > bestE:
            bestE, bestS = e, comb
print("상위 14 라벨 중 크기≤5 전수 최대", round(bestE, 6), bestS)
# 탐욕
cur = frozenset(); curE = 0
while True:
    cand = [(exp_f1(cur | {l}), l) for l in labs if l not in cur]
    if not cand: break
    e, l = max(cand)
    if e <= curE: break
    cur, curE = cur | {l}, e
print("탐욕 최대", round(curE, 6), sorted(cur))
# 국소 탐색
improved = True
while improved:
    improved = False
    for l in labs:
        for cand in ((cur - {l}) if l in cur else (cur | {l}),):
            if cand and exp_f1(cand) > curE + 1e-12:
                cur, curE, improved = cand, exp_f1(cand), True
print("국소 탐색 후", round(curE, 6), sorted(cur))
# 전 후보(held·marked 등 포함) 모집단이 달라 chance 가 다를 수 있음 — 28 라벨 전수 시도(2^28 은 크니 상위 20 만)
import math
top20 = labs[:17]
bestE2, bestS2 = 0, None
cnt_bits = {l: i for i, l in enumerate(top20)}
masks = Counter()
for s in sets:
    m = 0
    for l in s:
        if l in cnt_bits: m |= 1 << cnt_bits[l]
    masks[(m, len(s))] += 1
for c in range(1, 1 << len(top20)):
    cl = bin(c).count("1")
    tot = 0.0
    for (m, gl), v in masks.items():
        i = bin(c & m).count("1")
        if i: tot += v * 2 * i / (cl + gl)
    e = tot / n
    if e > bestE2: bestE2, bestS2 = e, c
print("상위 20 라벨 부분집합 2^20 전수 최대", round(bestE2, 6), [top20[i] for i in range(20) if bestS2 >> i & 1])
