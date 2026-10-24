"""016 출현 순번 불일치 재판정: 원천 쪽 출현에서 HTML 태그 안(<...> 속성값 등)과 엔티티 안을 빼고 다시 셈.
남는 불일치는 눈으로 본다. 사용: cd /tmp && python3 -I <this> <text id> <qa id>"""
import sys, os, json, re, unicodedata, collections, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
TXT, QA = sys.argv[1:3]
NFC = lambda s: unicodedata.normalize("NFC", s)
src = {}
for fn in sorted(os.listdir(os.path.join(CORPUS, D016))):
    for d in json.load(open(os.path.join(CORPUS, D016, fn), encoding="utf-8"))["data"]:
        for p in d["paragraphs"]:
            for q in p["qas"]:
                src[q["question_id"]] = (fn, p["context"], q)
TAG = re.compile(r"<[^<>]*>|&#?\w+;")
def occ_visible(S, T, s):
    masked = set()
    for m in TAG.finditer(S):
        masked.update(range(m.start(), m.end()))
    n = 0; i = S.find(T)
    while 0 <= i < s:
        if i not in masked: n += 1
        i = S.find(T, i + 1)
    return n
def occ(h, t, p):
    n = 0; i = h.find(t)
    while 0 <= i < p:
        n += 1; i = h.find(t, i + 1)
    return n
docs = {d["id"]: d["text"] for d in iter_art("aihub-mrc016-text", TXT, "documents")}
c = collections.Counter(); show = []
for r in iter_art("aihub-mrc016-qa", QA, "records"):
    fn, S, q = src[r["metadata"]["src_item_id"]]
    a = q["answers"]; T = a["text"]; s = a["answer_start"]
    sps = r["answer"]["spans"] or r["answer"]["plausible_spans"]
    if not sps or not T or S[s:s + len(T)] != T: continue
    text = docs[r["doc_ref"]["doc_id"]]; bo = text.index("\n\n") + 2
    sp = sps[0]
    k1 = occ(S, T, s); k2 = occ(text[bo:], NFC(T), sp["start"] - bo)
    if k1 == k2: continue
    c["raw_mismatch"] += 1
    kv = occ_visible(S, T, s)
    if kv == k2: c["explained_by_tag_or_entity"] += 1; continue
    c["unexplained"] += 1
    if len(show) < 12:
        show.append(dict(qid=r["metadata"]["src_item_id"], sub=fn, T=T, k_src=k1, k_src_visible=kv, k_out=k2, method=r["metadata"]["offset_method"],
                         src_ctx=S[max(0, s - 60):s + len(T) + 40], out_ctx=text[max(0, sp["start"] - 60):sp["end"] + 40]))
print(dict(c))
for x in show: print(json.dumps(x, ensure_ascii=False))
dump("m016_occ.json", {"counts": dict(c), "unexplained": show})
