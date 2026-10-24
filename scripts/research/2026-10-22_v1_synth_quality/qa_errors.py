"""v1 CPT 문항 표본의 기계 판정 가능한 오류 집계. 사용: python -I qa_errors.py <work_dir>"""
import collections, json, re, sys, os
SETS = ["precedent_qa", "law_qa", "academic_qa", "manual_qa", "book1_qa"]
NUM = re.compile(r"\d+(?:[.,]\d+)*")
def norm(s): return re.sub(r"[\s「」『』<>\[\]()·ㆍ⋅,.]", "", s or "")
def bg(s):
    s = norm(s); return collections.Counter(s[i:i+2] for i in range(len(s)-1))
def sim(a, b):
    A, B = bg(a), bg(b); return sum((A & B).values()) / max(1, sum(A.values()))
META = re.compile(r"(개정|신설|시행|전문개정|공포|제정)(되었|된|일|일자|시기|일시|한다|하였)|사건번호|죄명|선고일")
CASE_TRIVIA = re.compile(r"(원고|피고|피고인|피의자|피해자|참고인|소외|공소외)\s*\d*\s*(이|가|은|는|의|에게|로부터)?")
UNANCHORED_LAW = re.compile(r"^제\s*\d+조")
out = {}; ex = collections.defaultdict(list)
for s in SETS:
    c = collections.Counter(); n = 0
    for l in open(os.path.join(sys.argv[1], f"joined_{s}.jsonl"), encoding="utf-8"):
        x = json.loads(l); r = x["rec"]; p = r.get("parsed") or {}; src = x["src"]; f = r["format_id"]; n += 1
        q = p.get("question") or p.get("statement") or ""; a = p.get("answer") or p.get("correct") or p.get("label") or ""
        ev = p.get("evidence") or ""
        c["fmt_" + f] += 1
        flags = []
        if f == "f_truefalse":
            nq, ns = norm(q), norm(src)
            if a == "거짓" and nq and nq in ns: flags.append("tf_false_but_verbatim_in_src")
            elif a == "거짓" and sim(q, ev) >= 0.97 and set(NUM.findall(q)) <= set(NUM.findall(src)): flags.append("tf_false_but_near_identical")
            if a == "참" and set(NUM.findall(q)) - set(NUM.findall(src)): flags.append("tf_true_but_new_number")
            m = re.search(r"(\d{4}\.\s*\d{1,2}\.\s*\d{1,2})\S*\s*(에|자로)?\s*(개정|신설)", q)
            if m and a == "거짓" and norm(m.group(1)) in norm(ev): flags.append("tf_amend_date_present_but_false")
        if f == "f_mcq4":
            opts = r.get("options") or []
            if any(re.search(r"\de[+-]\d|년년|원원|\d\.0+원", o) for o in opts): flags.append("mcq_format_bug")
            if len(set(opts)) < len(opts): flags.append("mcq_dup_option")
            if opts and r.get("answer_index") is not None:
                ans = opts[r["answer_index"]]
                if "template" in p and norm(ans) not in norm(src):
                    # 정답 보기 안의 숫자가 원문에 없으면 정답 자체가 깨진 것
                    if set(NUM.findall(ans)) - set(NUM.findall(src)): flags.append("mcq_answer_not_supported")
            if "template" not in p and opts:
                kinds = [bool(NUM.search(o)) for o in opts]
                if len(set(kinds)) > 1: flags.append("mcq_mixed_type_distractors")
        if f == "f_why_how":
            if sim(a, q) >= 0.8: flags.append("why_circular")
            if sim(a, ev) >= 0.95 and not re.search(r"때문|위하|므로|이유|목적", a) and re.match(r"^\s*(왜|.*이유)", q): flags.append("why_restates_rule")
        if META.search(q): flags.append("meta_question")
        if UNANCHORED_LAW.search(q): flags.append("law_ref_without_law_name")
        if re.search(r"\d{1,3}(,\d{3})+\s*원|\d+\s*만\s*원", a) and CASE_TRIVIA.search(q): flags.append("case_amount_trivia")
        elif CASE_TRIVIA.search(q) and f in ("f_fact_lookup", "f_cloze_short", "f_truefalse", "f_mcq4") and s in ("precedent_qa", "manual_qa", "book1_qa"):
            flags.append("case_party_fact")
        if re.search(r"자료에 따르면|본문|위 글|이 판결|이 사건", q): flags.append("context_dependent")
        for fl in flags:
            c[fl] += 1; ex[(s, fl)].append((q[:90], a[:40]))
        if any(fl.startswith(("tf_", "mcq_format", "mcq_dup", "mcq_answer", "why_circular")) for fl in flags): c["ANY_ERROR"] += 1
        if any(fl in ("meta_question", "law_ref_without_law_name", "case_amount_trivia", "case_party_fact", "why_restates_rule") for fl in flags): c["ANY_LOWVALUE"] += 1
    out[s] = {"n": n, **{k: f"{v} ({100*v/n:.1f}%)" for k, v in sorted(c.items())}}
json.dump({"counts": out, "examples": {f"{k[0]}|{k[1]}": v[:4] for k, v in ex.items()}}, open(os.path.join(sys.argv[1], "qa_errors.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for s, v in out.items(): print(s, json.dumps(v, ensure_ascii=False))
