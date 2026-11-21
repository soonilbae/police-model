"""rl 음성 대조(메모리 안): 모델 답을 바꿔도 expected 불변, gold 를 바꾸면 따라감, gold 없음은 no_gold."""
import copy
import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/tools/casegen/src")
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *
from pmodel_casegen import rltasks as RT

rec = LD(P_REC, "records")
base, info = RT.build(rec, seed=7, limit=1000)
bx = {t["id"]: t["meta"]["reward"]["expected"] for t in base}
r2 = copy.deepcopy(rec)
for r in r2:
    c = r["meta"]["case"]
    if c["answer_kind"] in ("amount", "date", "set"):
        c["answer"] = "틀린 모델 답 99원"
        r["messages"][1]["content"] = "풀이\n답: 틀린 모델 답 99원"
t2, i2 = RT.build(r2, seed=7, limit=1000)
same = {t["id"]: t["meta"]["reward"]["expected"] for t in t2} == bx
print("모델 답 변조 -> expected 불변:", same, "과제수", len(t2))
r3 = copy.deepcopy(rec)
n = 0
for r in r3:
    g = r["meta"]["case"]["gold"]
    if g and g.get("kind") == "amount":
        g["value"] += 1; n += 1
t3, i3 = RT.build(r3, seed=7, limit=1000)
x3 = {t["id"]: t["meta"]["reward"]["expected"] for t in t3}
print("gold 변조 %d 건 -> expected 따라감:" % n, all(x3[k] == str(int(bx[k][:-1]) + 1) + "원" for k in x3 if k in bx and bx[k].endswith("원")))
r4 = copy.deepcopy(rec)
for r in r4:
    if r["meta"]["case"]["answer_kind"] == "amount":
        r["meta"]["case"]["gold"] = None
t4, i4 = RT.build(r4, seed=7, limit=1000)
print("gold 없음 ->", i4["dropped"].get("amount_lookup"), "과제", len(t4))
# 객관식(skeleton 이지만 choice)이 섞이는지: apply_offense/arrest/concurrence/prosecution
print("choice+skeleton 꼴 과제 포함 여부:", [t["id"] for t in base if t["meta"]["task"]["form"] in ("apply_offense", "arrest", "concurrence", "prosecution")])
# limit 이 chance 를 바꾸는지
t5, i5 = RT.build(rec, seed=7, limit=3)
print("limit=3 chance", i5["chance"], "tasks", i5["tasks"], "dropped chance_too_high", {f: d.get("chance_too_high") for f, d in i5["dropped"].items() if d.get("chance_too_high")})
