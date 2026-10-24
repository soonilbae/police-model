"""016: 설명서 「지문 1건에 질문-답변 2건이 1세트」(쌍둥이 재서술 질문) — VL 문항의 쌍둥이(같은 문맥·같은 답)가 TL 에 있나. 인자: <016 디렉터리> <out.json>"""
import json, sys, os, hashlib
from collections import Counter, defaultdict
d, out = sys.argv[1], sys.argv[2]
types = ["span_extraction", "span_extraction_how", "tableqa", "text_entailment", "multiple_choice", "unanswerable"]
def load(split, t):
    data = json.load(open(os.path.join(d, f"{split}_{t}.json"), encoding="utf-8-sig"))["data"]
    for doc in data:
        for p in doc["paragraphs"]:
            h = hashlib.md5(p["context"].encode()).hexdigest()
            for q in p["qas"]:
                a = q.get("answers") or q.get("answer") or {}
                yield h, q["question"].strip(), (a.get("text") or "").strip(), q.get("qa_type")
res = {}
for t in types:
    tl = defaultdict(list)
    for h, qq, a, qt in load("TL", t): tl[h].append((qq, a))
    n = ctx_in = twin = sameq = 0
    qtypes = Counter()
    for h, qq, a, qt in load("VL", t):
        n += 1; qtypes[qt] += 1
        if h in tl:
            ctx_in += 1
            if any(a2 == a for _, a2 in tl[h]): twin += 1
            if any(q2 == qq for q2, _ in tl[h]): sameq += 1
    res[t] = {"vl_qa": n, "vl_qa_context_in_tl": ctx_in, "vl_qa_same_answer_in_tl_same_context": twin,
              "vl_qa_identical_question_in_tl": sameq, "qa_type_values": dict(qtypes)}
    print(t, res[t])
json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
