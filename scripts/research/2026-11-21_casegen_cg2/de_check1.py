"""CG2 항목 1~3: 첫 보기 시트 대사·탈락 사건 행·서명 줄 — 도구 함수 없이 독립 셈."""
import re
import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/scripts/research/2026-11-21_casegen_cg2")
from de_common import *

PREC = Path("/DATA/police-model/output/prep/precedent-clean/202ba460530d/documents")
rec = LD(P_REC, "records"); units = LD(P_UNI, "units"); calls = LD(P_UNI, "calls")
rows = LD(P_SHT, "rows"); key = LD(P_SHT, "key")
sheet = json.load(open(O + P_SHT + "/sheet.json"))
forms = [json.loads(x)["row_id"] for x in open(O + P_SHT + "/form/judgments.jsonl", encoding="utf-8") if x.strip()]
byk = {c["call_key"]: c for c in calls}
F_ = []  # 실패
def bad(m): F_.append(m); print("FAIL", m)

# --- 1. 대사
print("units status", Counter(u["status"] for u in units), "dropped lists:", sum(1 for u in units if u.get("dropped")))
exp_ids = []
for u in units:
    st = u["status"]
    if st == "generated":
        exp_ids += u["piece_ids"]
    elif st == "check_failed":
        if u.get("dropped"):
            exp_ids += [i for d in u["dropped"] for i in d.get("ids") or []]
        else:
            exp_ids.append(u["id"] + "#case")
    elif st in ("gen_failed", "skipped"):
        pass
    else:
        bad("unknown status " + st)
    # generated 에도 dropped 가 있으면 그 문항 행도 기대
    if st == "generated" and u.get("dropped"):
        exp_ids += [i for d in u["dropped"] for i in d.get("ids") or []]
rids = [r["row_id"] for r in rows]; kids = [k["row_id"] for k in key]
print("expected rows", len(exp_ids), "sheet rows", len(rows), "key", len(key), "forms", len(forms))
if sorted(exp_ids) != sorted(rids): bad("row_id 집합 불일치 %s" % (set(exp_ids) ^ set(rids)))
if rids != kids: bad("rows·key 순서 다름")
if rids != forms: bad("form/judgments 순서·집합 다름")
if len(set(rids)) != len(rids): bad("row_id 중복")
cnt = sheet["counts"]
if sum(cnt.values()) != len(rows): bad("counts 합 %s != rows %s" % (sum(cnt.values()), len(rows)))
kc = Counter(r["kind"] for r in rows)
if kc["accepted"] != cnt["accepted"] or kc["rejected_c1"] + kc["dropped"] != cnt["rejected_c1"] or kc["rejected_c2"] != cnt["rejected_c2"]:
    bad("counts 종류 불일치 %s %s" % (kc, cnt))
if len(rec) != kc["accepted"]: bad("레코드 수 != accepted 행")
if set(r["id"] for r in rec) != {r["row_id"] for r in rows if r["kind"] == "accepted"}: bad("accepted row_id != 레코드 id")
print("sheet counts", cnt, "row kinds", dict(kc))
meas = json.load(open(O + P_SHT + "/measures.json"))["casegen.sheet_rows"]
print("measure sheet_rows", meas)
if meas["rows"] != len(rows): bad("measure rows")

# 레코드 글 대 accepted 행
by_id = {r["id"]: r for r in rec}
nbad = 0
for r, k in zip(rows, key):
    if r["kind"] != "accepted":
        continue
    R = by_id[r["row_id"]]
    u = R["messages"][0]["content"]
    m = re.fullmatch(r"<기록>\n(.*)\n</기록>\n\n(.*)", u, re.S)
    rr, qq = m.group(1), m.group(2)
    if r["record"] != rr or r["question"] != qq or r["response"] != R["messages"][1]["content"]:
        nbad += 1; print("  accepted 글 불일치", r["row_id"], r["record"] == rr, r["question"] == qq)
    c = R["meta"]["case"]
    if k["gold"] != c["gold"] or k["answer"] != c["answer"] or k["record_id"] != R["id"]:
        bad("key 칸 불일치 " + r["row_id"])
    if r["form"] != c["form"]: bad("form 불일치 " + r["row_id"])
    if k["unit_key"] != R["meta"]["gen"]["unit_key"]: bad("unit_key 불일치 " + r["row_id"])
    # changes: 모델 몫 additions
    for a in c["additions"]:
        if "[모델이 더함] " + a not in r["changes"]: bad("additions 누락 " + r["row_id"])
    for nm in re.findall(r"→ ([가-힣]{2,4})", r["changes"].split("\n")[0]):
        pass
if nbad: bad("accepted 글 불일치 %d" % nbad)
else: print("PASS accepted 75 행 record·question·response == 레코드 user/assistant 글, key gold·answer·record_id·unit_key 일치")

# --- 2. 탈락 사건 행
def render_docs(docs):
    return "\n\n".join("[서류 %d] %s\n%s" % (i, d["name"], d["text"]) for i, d in enumerate(docs, 1))
for u in units:
    if u["status"] != "check_failed":
        continue
    row = [r for r in rows if r["row_id"] == u["id"] + "#case"][0]
    k = [x for x in key if x["row_id"] == u["id"] + "#case"][0]
    print("탈락 사건", u["id"], u["stage"], "kind", row["kind"], "reasons", row["reasons"])
    exp_kind = "rejected_c2" if u["stage"] == "c2" else "rejected_c1"
    if row["kind"] != exp_kind: bad("탈락 종류 " + row["kind"])
    # reasons
    for a in u["attempts"]:
        for x in a["c1_failed"]:
            if not any(x["check"] in s and x.get("detail", "") in s and ("시도 %s" % a["attempt"]) in s for s in row["reasons"]):
                bad("c1_failed 누락 " + str(x))
    # 마지막 시도 호출 응답
    def last(step):
        att = [a for a in u["attempts"] if a["step"] == step and a["call_keys"]]
        return att, json.loads(byk[att[-1]["call_keys"][-1]]["response"]["raw"]["choices"][0]["message"]["content"])
    ratt, robj = last("render"); qatt, qobj = last("questions")
    print("  render attempts", [(a["attempt"], len(a["call_keys"])) for a in ratt], "questions attempts", [(a["attempt"], len(a["call_keys"])) for a in qatt])
    exp_rec = render_docs(robj["record"]["documents"])
    if row["record"] != exp_rec: bad("탈락 사건 record 글 불일치")
    parts = []
    for i, q in enumerate(qobj["questions"], 1):
        parts.append("Q%d [%s] " % (i, q["form"]) + "\n".join([q["question"]] + ["①②③④"[j] + " " + o for j, o in enumerate(q["options"])]))
    if row["question"] != "\n\n".join(parts): bad("탈락 사건 question 글 불일치")
    # 첫 시도와 다른지 (마지막 시도 응답에서 왔는지)
    first = json.loads(byk[qatt[0]["call_keys"][-1]]["response"]["raw"]["choices"][0]["message"]["content"])
    print("  첫 시도 질문과 마지막 시도 질문 같음?", first == qobj, "(같으면 마지막 시도 선택 여부를 이 건으로 구분 못 함)")
    # 응답 칸
    resp = "\n\n".join("Q%d " % i + (q["rationale"].strip()) for i, q in enumerate(qobj["questions"], 1))
    print("  response 앞부분:", row["response"][:200].replace("\n", "|"))
    print("  key:", {x: k[x] for x in ("status", "stage", "attempt", "kind", "answer", "record_id")}, "gold keys", list((k["gold"] or {})))
    # 키의 시도·단위키
    if k["attempt"] != qatt[-1]["attempt"] or k["unit_key"] != qatt[-1]["unit_key"]: bad("key 시도/단위키가 마지막 시도와 다름")
    # 사건 gold: 탈락 사건의 gold 칸이 문항 form 전부를 덮는가
    print("  gold forms", sorted((k["gold"] or {})), "ledger forms", u["forms"])

# --- 3. 서명 줄
SIG = re.compile(r"(재판장|부장판사|판사|대법관|법관|주심|사법보좌관)")
want = {r["case_id"] for r in rows}
src = {d["id"]: d["text"] for d in iter_shards(PREC) if d["id"] in want}
print("원천 판결", len(src), "시트 사건", len(want))
sigs = {}
for cid, t in src.items():
    ls = [l for l in t.split("\n") if SIG.search(l) and len(l) < 40]
    sigs[cid] = ls
print("원천 서명 후보 줄 총", sum(len(v) for v in sigs.values()), "예", list(sigs.items())[:3])
def sect(t, name):
    m = re.search(r"^### " + name + r"\s*$", t, re.M)
    if not m: return None
    nx = re.search(r"^#{1,3} ", t[m.end():], re.M)
    return t[m.end(): m.end() + nx.start()] if nx else t[m.end():]
leaks = 0
for r in rows:
    cid = r["case_id"]
    for fld in ("facts", "application"):
        for l in r[fld].split("\n"):
            if SIG.search(l) and re.fullmatch(r"\s*(?:\S+\s+)?(재판장|부장판사|판사|대법관)\s*[가-힣]{2,4}(\s+.*)?", l):
                leaks += 1; print("  서명 의심 줄", r["row_id"], fld, repr(l))
    # 원천 서명 줄의 이름이 시트 어딘가에 남았나(이름 토큰)
    for l in sigs.get(cid, []):
        names = re.findall(r"[가-힣]{3}", SIG.sub(" ", l))
        for nm in names:
            for fld in ("facts", "application", "record", "question", "response", "changes"):
                if nm in r[fld]:
                    leaks += 1; print("  서명 이름 남음", r["row_id"], fld, nm, "| 줄:", l)
print("서명 누출", leaks)
# facts/application 이 원천 절 − 서명 줄 과 같은가
mis = 0
for cid in want:
    r = [x for x in rows if x["case_id"] == cid][0]
    t = src[cid]
    for fld, name in (("facts", "범죄사실"), ("application", "법령의적용")):
        s = sect(t, name)
        if s is None:
            print("  절 없음", cid, name, repr(r[fld][:40])); continue
        exp = "\n".join(l for l in s.split("\n") if l not in sigs[cid])
        norm = lambda x: re.sub(r"\s+", " ", x).strip()
        if norm(exp) != norm(r[fld]):
            mis += 1; print("  절 본문 불일치", cid, fld, len(norm(exp)), len(norm(r[fld])))
print("facts·application 원천 절 불일치", mis)
# 하나 원문 보이기
cid = "prec:127779"
print("--- 127779 원천 끝 80자:", repr(src[cid][-80:]))
rr = [x for x in rows if x["case_id"] == cid][0]
print("--- 시트 application 끝:", repr(rr["application"][-80:]))
print("FAILS:", F_)
