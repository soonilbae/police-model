"""7. MRC 독립 대조(원천 QA 와 id 조인): 답 대응·보기 변환·선호 쌍 재료·chance·답 없음 몫. 인자: 원천"""
import sys, os, re, glob, json, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
QA = {"aihub-mrc016": "4a20afd47c07", "aihub-mrc151": "3fb4caa9da08", "aihub-news-mrc": "d29454cbd011"}
src = sys.argv[1]
q = {}
for p in sorted(glob.glob(f"{REAL}/ingest/{src}-qa/{QA[src]}/records/*.zst")):
    for r in iter_jsonl_zst(p):
        a = r["answer"]
        q[r["id"]] = dict(sub=r["metadata"]["subset"], spans=[s["text"].strip() for s in a["spans"]], pol=a["polarity"], ci=a["choice_index"],
                          una=a["unanswerable"], plaus=[s["text"].strip() for s in a["plausible_spans"]],
                          opts=[o["text"].strip() for o in (r["prompt"].get("options") or [])], q=(r["prompt"]["question"] or "").strip())
c = collections.Counter(); ex = collections.defaultdict(list)
for kind in ["sft", "rl", "pref"]:
    for r in records(src, kind):
        m = r["meta"]; t = r["task_name"]; qid = m["qa_ref"]["qa_id"]; v = q[qid]
        if kind == "pref":
            pk = m["pair"]["kind"]; ch = r["chosen"][0]["content"]; rj = r["rejected"][0]["content"]
            c[f"pref:{pk}:n"] += 1
            if pk == "abstain_preferred":
                if not v["una"]: c["pref:abs:src_not_unanswerable"] += 1
                if rj.strip() not in v["plaus"]: c["pref:abs:rejected_not_in_plausible"] += 1
                if ch != "답 없음": c["pref:abs:chosen_not_abstain"] += 1
            else:
                if v["una"]: c["pref:ans:src_is_unanswerable"] += 1
                if ch.strip() not in v["spans"]: c["pref:ans:chosen_not_src_span"] += 1
                if rj != "답 없음": c["pref:ans:rejected_not_abstain"] += 1
            ps = r["prompt"][0]["content"]
            if v["q"] not in ps: c["pref:question_not_in_prompt"] += 1
            if ch.strip() in ps and pk == "abstain_preferred": c["pref:abs:chosen_in_prompt"] += 1
            if rj.strip() in ps: c[f"pref:{pk}:rejected_in_passage"] += 1
            c["pref:ek_ok"] += m["exposure_key"] == f"qa:{qid}"
            continue
        u = r["messages"][0]["content"]
        if kind == "sft":
            a = r["messages"][1]["content"]
            c[f"sft:{t}:n"] += 1
            if v["q"] not in u: c["sft:q_not_in_user"] += 1
            if t == "mrc_span":
                if a not in v["spans"]: c["sft:span_ans_not_src"] += 1
                if a in u: c["sft:span_in_user"] += 1
            elif t == "mrc_boolean":
                if {"yes": "예", "no": "아니오"}.get(v["pol"]) != a: c["sft:bool_mismatch"] += 1
            elif t == "mrc_choice":
                L, txt = a.split(". ", 1)
                if txt != v["opts"][v["ci"]]: c["sft:choice_text_ne_src"] += 1; ex["ch"].append(qid)
                # 보기 줄에서 글자 → 보기
                mm = re.search(rf"\n{L}\. (.*)\n", u)
                if not mm or mm.group(1) != txt: c["sft:choice_letter_line_ne"] += 1
                c["sft:choice_pos:" + L] += 1
                c["sft:choice_src_pos:" + str(v["ci"])] += 1
                if txt in u.split("\n질문:")[0]: c["sft:choice_ans_in_passage"] += 1
            elif t == "mrc_unanswerable":
                if a != "답 없음" or not v["una"]: c["sft:una_mismatch"] += 1
            c["sft:ek_ok"] += m["exposure_key"] == f"qa:{qid}"
        else:
            exp = m["reward"]["expected"]; ch = m["task"]["chance"]
            c[f"rl:{t}:n"] += 1; c["rl:chance:" + str(ch)] += 1
            if ch >= 0.25: c["rl:CHANCE_GE_025"] += 1
            if t == "mrc_choice":
                if exp != [v["opts"][v["ci"]]]: c["rl:choice_exp_ne_src"] += 1
                if "\nA. " in u: c["rl:choice_options_leaked_in_prompt"] += 1
            elif t == "mrc_span":
                if not set(exp) <= set(v["spans"]): c["rl:span_exp_not_src"] += 1
                if len(exp) < len(set(v["spans"])): c["rl:span_exp_fewer_than_src"] += 1
                if v["q"] not in u: c["rl:q_not_in_prompt"] += 1
            elif t == "mrc_unanswerable":
                if exp != "답 없음" or not v["una"]: c["rl:una_mismatch"] += 1
            if "\n질문:" not in u or not u.rstrip().endswith("꼴로 답을 적으십시오."): c["rl:tail_form_bad"] += 1
            c["rl:ek_ok"] += m["exposure_key"] == f"qa:{qid}"
print(src, json.dumps(c, ensure_ascii=False, sort_keys=True))
u = c.get(f"rl:mrc_unanswerable:n", 0); a = c.get("rl:mrc_span:n", 0); ch = c.get("rl:mrc_choice:n", 0)
if u: print(f"u={u} a(span)={a} choice={ch} 3u<a_total={3*u < a+ch} u/(u+a+choice)={u/(u+a+ch):.6f} u/(u+a)={u/(u+a):.6f}")
print({k: v[:3] for k, v in ex.items()})
