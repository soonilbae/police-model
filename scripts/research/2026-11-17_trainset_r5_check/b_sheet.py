import sys, json, hashlib, re, datetime as dt
from collections import Counter, defaultdict
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *

b = OUT + "/trainset-rule-table-sheet/2555b75582e3/"
rows = zjson(b + "rows/shard_000000.jsonl.zst")
key = zjson(b + "key/shard_000000.jsonl.zst")
form = [json.loads(l) for l in open(b + "form/judgments.jsonl", encoding="utf-8")]
hs = holiday_set()
laws = law_docs()
cache = {}


def art(law, a):
    if law not in cache:
        cache[law] = articles(laws[law][0]["text"])
    return cache[law].get(a)


kinds = Counter(r["kind"] for r in rows)
print("행 수", len(rows), "종류", dict(kinds), "key", len(key))
ids = [r["row_id"] for r in rows]
print("row_id 겹침", len(ids) - len(set(ids)), "key/rows row_id 같음", ids == [k["row_id"] for k in key], "form row_id 같음", ids == [f["row_id"] for f in form])
print("form 꼴", Counter(tuple(sorted(f)) for f in form), "form 값 전부 빈칸", all(all(v == "" for k, v in f.items() if k != "row_id") for f in form))
# 규칙 근거 sha
badsha = 0
nev = 0
for r in rows:
    if r["kind"] != "rule":
        continue
    for ev in r["evidence"]:
        nev += 1
        t = art(ev["law"], ev["article"])
        sha = hashlib.sha256(t.encode("utf-8")).hexdigest() if t is not None else None
        if sha != ev["sha256"] or (t or "") != unicodedata.normalize("NFC", ev["text"]).strip():
            # 텍스트는 편·장·절 줄을 뗐을 수 있음 → sha 는 원문 조 글 기준, text 는 따로
            pass
        if sha != ev["sha256"]:
            badsha += 1
            print("sha 불일치", ev["law"], ev["article"])
        if hashlib.sha256(ev["text"].encode("utf-8")).hexdigest() != ev["sha256"]:
            print("  (evidence.text 자체의 sha ≠ 명시 sha)", ev["law"], ev["article"])
print("규칙 근거 조", nev, "sha 불일치", badsha)
# 풀이 예시
ex = defaultdict(list)
for r, k in zip(rows, key):
    if r["kind"] == "example":
        ex[r["rule_id"]].append((r, k))
rules = [r["rule_id"] for r in rows if r["kind"] == "rule"]
print("규칙", len(rules), "풀이 예시 규칙별", {k: len(v) for k, v in ex.items()})
nbad = 0
for rid, lst in ex.items():
    ext_n = 0
    for r, k in lst:
        d0 = dt.date.fromisoformat(k["start"])
        end, e = ind_calc(rid, d0, hs)
        if end.isoformat() != k["expected"]:
            nbad += 1
        if e > 0:
            ext_n += 1
        if not r["claim"].endswith("답: " + end.isoformat()):
            nbad += 1
        used = r["evidence"][0]["closed_days"]
        if e > 0 and len(used) != e:
            nbad += 1
    if ext_n < 1:
        print("연장 예 없음:", rid)
print("풀이 예시 독립 재계산 불일치", nbad, "연장 예 없는 규칙 수", sum(1 for rid, lst in ex.items() if not any(ind_calc(rid, dt.date.fromisoformat(k['start']), hs)[1] > 0 for _r, k in lst)))
print("공휴일 행 key", [(k["rule_id"], k["expected"][:8]) for r, k in zip(rows, key) if r["kind"] == "holidays"])
# 규칙 행: 수치 vs 독립 표
for r in rows:
    if r["kind"] != "rule":
        continue
    m = re.search(r"— (.+) (\d+)(일|개월|년)", r["claim"].split("\n")[0])
    v, u = RULE_IND[r["rule_id"]]
    ok = int(m.group(2)) == v and {"일": "day", "년": "year"}[m.group(3)] == u
    print(r["rule_id"], "수치 일치" if ok else "수치 불일치!", "|", m.group(1))
# 공휴일 행의 claim 이 표와 같은가(날짜 집합)
for r in rows:
    if r["kind"] == "holidays":
        ds = set(re.findall(r"- (\d{4}-\d{2}-\d{2})\(", r["claim"]))
        y = r["rule_id"].split("-")[1]
        print(r["rule_id"], len(ds), ds == {d for d in MINE if d.startswith(y)})
