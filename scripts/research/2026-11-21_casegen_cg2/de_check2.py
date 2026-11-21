"""CG2 항목 4: 정답 위치 섞기 — 장부 호출 응답(모델 원래 순서)과 레코드 대조, 순열 독립 재계산."""
import hashlib
import re
import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *

rec = LD(P_REC, "records"); units = LD(P_UNI, "units"); calls = LD(P_UNI, "calls")
byk = {c["call_key"]: c for c in calls}
uby = {u["id"]: u for u in units}
SEED = 7
CIRC = "①②③④"
F_ = []
def bad(m): F_.append(m); print("FAIL", m)
def H(s): return hashlib.sha256(s.encode()).hexdigest()

stat = Counter(); orig_pos = Counter(); new_pos = Counter(); ident = 0; ch = 0
for r in rec:
    cid = r["meta"]["case"]["case_id"]; u = uby[cid]
    qa = [a for a in u["attempts"] if a["step"] == "questions" and a["call_keys"]][-1]
    obj = json.loads(byk[qa["call_keys"][-1]]["response"]["raw"]["choices"][0]["message"]["content"])
    i = int(r["id"].rsplit("#", 1)[1].split("-", 1)[0])
    q = obj["questions"][i - 1]
    c = r["meta"]["case"]
    if q["form"] != c["form"]: bad("form 다름 " + r["id"]); continue
    if c["answer_kind"] != "choice":
        # 비객관식: 보기 없음, 정답 글 같음
        if c["options"] or q["options"]: bad("비객관식에 보기 " + r["id"])
        stat["non_choice"] += 1
        continue
    ch += 1
    o_old = q["options"]; a_old = int(q["answer"]) - 1
    o_new = c["options"]; a_new = int(c["answer"]) - 1
    # 보기 글 순열
    if sorted(o_old) != sorted(o_new) or len(o_new) != 4: bad("보기 글 집합이 다름 " + r["id"])
    if o_new[a_new] != o_old[a_old]: bad("정답 보기 글이 다름 " + r["id"])
    # 독립 순열
    order = sorted(range(4), key=lambda k: H(f"cg-pos:{SEED}:{cid}:{i}:{k}"))
    exp_new = [o_old[k] for k in order]
    if exp_new == o_new: stat["perm_matches_independent"] += 1
    elif o_new == o_old: stat["unshuffled(원래 순서)"] += 1; print("  섞이지 않음", r["id"], "rationale:", q["rationale"][:60])
    else: stat["perm_differs"] += 1; bad("독립 순열과 다름 " + r["id"])
    if o_new == o_old: ident += 1
    # 사용자 턴의 보기 줄과 답 줄
    ut = r["messages"][0]["content"]
    lines = [l for l in ut.split("\n") if l[:1] in CIRC and l[1:2] == " "]
    if [l[2:] for l in lines] != o_new: bad("user 턴 보기 순서 != meta options " + r["id"])
    last = r["messages"][1]["content"].strip().split("\n")[-1]
    m = re.fullmatch(r"답: ([①②③④])", last)
    if not m or CIRC.index(m.group(1)) != a_new: bad("답 줄 != meta answer " + r["id"] + " " + last)
    orig_pos[a_old + 1] += 1; new_pos[a_new + 1] += 1
    # 풀이 속 원문자
    rat = r["messages"][1]["content"].rsplit("\n", 1)[0]
    stat["rationale_has_circled"] += bool(re.search("[①②③④]", rat))
    stat["orig_rationale_has_circled"] += bool(re.search("[①②③④]", q["rationale"]))
print("choice", ch, dict(stat))
print("원래 정답 위치", dict(sorted(orig_pos.items())), "새 정답 위치", dict(sorted(new_pos.items())))
print("measure casegen.answer_position", json.load(open(O + P_REC + "/measures.json"))["casegen.answer_position"])
print("섞이지 않은(원래 순서 그대로) 문항 수", ident, "/", ch)
print("FAILS", F_)
