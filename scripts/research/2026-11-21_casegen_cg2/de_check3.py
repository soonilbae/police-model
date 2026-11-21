"""CG2 항목 5: rl — expected 출처·검증기 렌더·꼴 섞임·chance·수지(독립)."""
import re
import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/packages/pmodel-verify/src")
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *
import pmodel_verify as PV

rec = {r["id"]: r for r in LD(P_REC, "records")}
rl = LD(P_RL, "records")
calls = {c["call_key"]: c for c in LD(P_UNI, "calls")}
units = {u["id"]: u for u in LD(P_UNI, "units")}
meas = json.load(open(O + P_RL + "/measures.json"))["casegen.rl"]
F_ = []
def bad(m): F_.append(m); print("FAIL", m)

# 수지
dropped_total = sum(sum(v.values()) for v in meas["dropped"].values())
print("records_in", meas["records_in"], "tasks", meas["tasks"], "dropped", dropped_total)
if dropped_total + meas["tasks"] != meas["records_in"] or meas["records_in"] != len(rec) or meas["tasks"] != len(rl):
    bad("수지")
# 독립 분류
exp_drop = Counter(); exp_tasks = []
byform_sets = defaultdict = {}
for r in rec.values():
    c = r["meta"]["case"]
    if c["answer_fixed_by"] != "skeleton" or c["answer_kind"] not in ("short", "set", "date", "amount"):
        exp_drop[(c["form"], "not_rl_form")] += 1
    else:
        exp_tasks.append(r)
got_drop = {(f, k): n for f, d in meas["dropped"].items() for k, n in d.items() if k == "not_rl_form"}
if dict(exp_drop) != got_drop: bad("not_rl_form 분류 불일치 %s vs %s" % (dict(exp_drop), got_drop))
# chance
from itertools import combinations
sets = [tuple(sorted(r["meta"]["case"]["gold"]["keys"])) for r in exp_tasks if r["meta"]["case"]["answer_kind"] == "set"]
print("조문 집합", len(sets), Counter(sets).most_common(2))
def f1(a, b):
    a, b = set(a), set(b)
    i = len(a & b)
    if not i: return 0.0
    p, rr = i / len(a), i / len(b)
    return 2 * p * rr / (p + rr)
# 모든 후보 상수 답(실제 나온 집합들 + 조 하나씩)에서 최선
cands = set(sets) | {(k,) for s in sets for k in s}
best = max(cands, key=lambda cnd: sum(f1(cnd, s) for s in sets))
bestv = sum(f1(best, s) for s in sets) / len(sets)
common = Counter(sets).most_common(1)[0][0]
commonv = sum(f1(common, s) for s in sets) / len(sets)
print("최선 상수 답", best, round(bestv, 6), "| 가장 흔한 집합", common, round(commonv, 6), "| measure", meas["chance"])
if abs(commonv - meas["chance"]["apply_article"]) > 1e-5: bad("chance apply_article 불일치")
if max(meas["chance"].values()) != meas["chance"]["apply_article"] or meas["chance_max"] != 0.25: bad("chance_max")
print("0.25 문턱 위 꼴", [f for f, v in meas["chance"].items() if v >= meas["chance_max"]], "| 과제 task.chance 최댓값", max(t["meta"]["task"]["chance"] for t in rl))
# 과제 검사
REG = PV.REGISTRY
for t in rl:
    R = rec[t["id"]]; c = R["meta"]["case"]; rw = t["meta"]["reward"]; g = c["gold"]
    # user 턴
    if len(t["messages"]) != 1 or t["messages"][0]["role"] != "user" or t["messages"][0]["content"] != R["messages"][0]["content"]:
        bad("프롬프트가 레코드 user 턴과 다름 " + t["id"])
    # 꼴
    if c["answer_kind"] == "choice" or t["meta"]["task"]["form"] != c["form"] or "①" in t["messages"][0]["content"].split("</기록>")[1]:
        bad("객관식 섞임 " + t["id"])
    # expected 출처 = gold
    if g["kind"] == "amount":
        exp, ref, args = f'{g["value"]}원', "exact-1", {"norm": "number"}
    elif g["kind"] == "date":
        exp, ref, args = g["value"], "exact-1", {"norm": "date"}
    elif g["kind"] == "articles":
        exp = [k.replace("|", " ") for k in g["keys"]]; ref, args = "set-f1-1", {"item": "article"}
    else:
        bad("알 수 없는 gold " + str(g)); continue
    if rw["expected"] != exp or rw["verifier_ref"] != ref or rw["args"] != args:
        bad("expected/검증기 불일치 " + t["id"] + " " + str(rw["expected"]) + " vs " + str(exp))
    # 렌더 통과
    vi = REG[rw["verifier_ref"]]
    ans = vi.gold(rw["expected"], rw["args"])
    res = vi.fn(ans, rw["expected"], rw["args"])
    # 모델이 낼 법한 꼴(레코드 assistant 의 마지막 줄)도 통과?
    last = R["messages"][1]["content"].strip().split("\n")[-1]
    res2 = vi.fn(last, rw["expected"], rw["args"])
    # 오답은 실패?
    wrong = {"amount": "답: 1원", "date": "답: 2001. 1. 1.", "articles": "답: 형법 제1조"}[g["kind"]]
    res3 = vi.fn(wrong, rw["expected"], rw["args"])
    print(t["id"].split(":", 1)[1], "gold", json.dumps(g, ensure_ascii=False), "| expected", rw["expected"], "| 정답렌더", res.match, "| 레코드 마지막 줄", repr(last), res2.match, "| 오답 거부", not res3.match)
    if not res.match or res3.match: bad("검증기 렌더 " + t["id"])
    if rw["verifier_sha256"] != vi.source_sha256: bad("sha 불일치 " + t["id"] + " %s != %s" % (rw["verifier_sha256"][:8], vi.source_sha256[:8]))
    # gold 가 원천(기록·장부 요청 꼴 계획)에 있는가: 금액은 기록 서류에, 날짜는 요청의 정답 칸에
    if g["kind"] == "amount":
        s = f'{g["value"]:,}원'
        if s not in R["messages"][0]["content"]: bad("금액이 기록에 없음 " + t["id"])
    # meta.case.gold 대 장부 요청의 꼴 계획 — 독립 출처
    u = units[c["case_id"]]
    qa = [a for a in u["attempts"] if a["step"] == "questions" and a["call_keys"]][-1]
    req = calls[qa["call_keys"][-1]]["request"]["messages"][-1]["content"]
    i = int(t["id"].rsplit("#", 1)[1].split("-", 1)[0])
    line = [l for l in req.split("\n") if l.startswith("Q%d. " % i)][0]
    print("   꼴 계획 줄:", line[:160])
    # task.* 칸
    if t["meta"]["task"]["family"] != "case" or t["meta"]["task"]["share_tags"] != ["casegen"]: bad("task 칸")
    if t["meta"]["task"]["chance"] != meas["chance"].get(c["form"]): bad("task.chance != measure " + t["id"])
print("FAILS", F_)
