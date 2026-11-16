"""6. 민사 판결 문답: 지시 문구 잔존, 답의 조 인용(검사 공회전), 원천 지시 유형 분포."""
import sys, os, re, glob, json, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
ws = lambda s: "".join(str(s).split())
pat_instr = re.compile(r"(생성하시오|어절 이상|서술형으로|나열형으로|제시하시오|포함하여 .{0,12}생성)")
c = collections.Counter(); ex = []
for r in records("aihub-civil", "sft"):
    u = r["messages"][0]["content"]; a = r["messages"][1]["content"]
    c["n"] += 1
    if pat_instr.search(u): c["instr_phrase_in_user"] += 1; ex.append(u[:200]) if len(ex) < 3 else None
    if pat_instr.search(a): c["instr_phrase_in_ans"] += 1
    if re.search(r"제\s*\d+\s*조", a): c["ans_cites_article"] += 1
    if re.search(r"(민법|상법|법|령|규칙)\s*제\s*\d+\s*조", a): c["ans_cites_law_article"] += 1
    if "법" in a and re.search(r"제\d+조|제\d+항", a): c["ans_has_jo_hang"] += 1
    if re.search(r"<삭제>|○○|\[삭제\]", u): c["passage_has_redaction_mark"] += 1
    if re.search(r"(질문|문답)\s*[:：]", u.rsplit("질문:", 1)[0]): c["nested_qmark"] += 1
    c["ctx:" + r["meta"]["context"]["mode"]] += 1
print(json.dumps(c, ensure_ascii=False, sort_keys=True)); print(ex)
# 원천 기준 지시 유형 분포, 남은 것 vs 제외
QAID = "cac3f6bd185b"
ins = collections.Counter(); sub = collections.Counter(); ans_cite = collections.Counter()
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-civil-qa/{QAID}/records/*.zst")):
    for r in iter_jsonl_zst(p):
        m = r["metadata"]; sub[m["subset"]] += 1
        if m["subset"] != "judgment_qa": continue
        ic = (m.get("src") or {}).get("instruction_case")
        ins[str(ic)[:30]] += 1
        a = (r["answer"]["text"] or "")
        has = bool(re.search(r"제\s*\d+\s*조", a))
        ans_cite[(("법조문" in str(ic)), has)] += 1
print("서브셋", dict(sub))
print("지시 유형", ins.most_common(12))
print("(법조문 제시 case 여부, 답에 조 인용) →", dict(ans_cite))
