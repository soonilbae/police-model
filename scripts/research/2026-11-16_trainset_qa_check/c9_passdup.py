"""9. 지문 문서 표시 「중복」(passage:duplicate) 독립 점검. 인자: 원천(aihub-mrc016|aihub-mrc151|aihub-115) 청정id QAid"""
import sys, os, re, glob, json, collections, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from common import *
src, clean, qaid = sys.argv[1], sys.argv[2], sys.argv[3]
srckey = src.replace("-", "_")
MK = f"{REAL}/prep/clean-marks/9cb2b5758314/marks"
marks = {}
for p in sorted(glob.glob(MK + "/*.zst")):
    for m in iter_jsonl_zst(p):
        if m["source"] == srckey and m["unit"] == "doc": marks[m["id"]] = m
dupdoc = {k: m for k, m in marks.items() if m.get("dup") and (m["dup"]["of_reserved"] or m["dup"]["rep_id"] != k)}
print("표시 문서", len(marks), "그중 중복(대표 아님)", len(dupdoc), collections.Counter((m["dup"]["kind"], m["dup"]["of_reserved"]) for m in dupdoc.values()))
js = sorted(m["dup"]["jaccard"] for m in dupdoc.values() if m["dup"].get("jaccard") is not None)
if js: print("jaccard 분위 0/10/50/90/100:", [js[int(len(js) * q / 100) if q < 100 else -1] for q in (0, 10, 50, 90, 100)])
# 문서 글
need = set(dupdoc) | {m["dup"]["rep_id"] for m in dupdoc.values()}
txt = {}
for p in sorted(glob.glob(f"{REAL}/prep/{src}-clean/{clean}/documents/*.zst")):
    for d in iter_jsonl_zst(p):
        if d["id"] in need: txt[d["id"]] = d["text"]
# QA
byd = collections.defaultdict(list)
for p in sorted(glob.glob(f"{REAL}/ingest/{src}-qa/{qaid}/records/*.zst")):
    for r in iter_jsonl_zst(p):
        did = (r.get("doc_ref") or {}).get("doc_id")
        if did in dupdoc:
            a = r["answer"]
            byd[did].append((r["id"], r["prompt"]["question"], [s["text"].strip() for s in a["spans"]], a["unanswerable"], r["metadata"]["subset"]))
nqa = sum(len(v) for v in byd.values())
print("중복 지문 QA 기록", nqa, "문서", len(byd))
# 지문 글이 대표 글과 같은가
same_exact = sub = 0; spans_in_rep = spans_tot = 0; same_src_doc = 0
ex = []
for did, lst in byd.items():
    rep = dupdoc[did]["dup"]["rep_id"]
    a, b = txt.get(did), txt.get(rep)
    if a is None or b is None: continue
    if a == b: same_exact += 1
    elif " ".join(a.split()) in " ".join(b.split()) or " ".join(b.split()) in " ".join(a.split()): sub += 1
    if did.split(":")[1] == rep.split(":")[1]: same_src_doc += 1
    for qid_, q, spans, una, sub_ in lst:
        if spans:
            spans_tot += 1
            if any(s in b for s in spans): spans_in_rep += 1
    if len(ex) < 3 and lst and lst[0][2]:
        ex.append((did, rep, dupdoc[did]["dup"]["jaccard"], len(a), len(b), lst[0][1], lst[0][2][:1]))
print("문서쌍 완전 같음", same_exact, "한쪽이 다른 쪽에 포함", sub, "(문서 총", len(byd), ") 같은 원천 문서 id", same_src_doc)
print("스팬 답 있는 QA", spans_tot, "그 답이 대표 문서 글에 있음", spans_in_rep)
for e in ex: print(e)
# 대표 문서의 QA 가 같은 질문을 가지는가(기록 자체 중복?)
repq = collections.defaultdict(set)
need_rep = {dupdoc[d]["dup"]["rep_id"] for d in byd}
for p in sorted(glob.glob(f"{REAL}/ingest/{src}-qa/{qaid}/records/*.zst")):
    for r in iter_jsonl_zst(p):
        did = (r.get("doc_ref") or {}).get("doc_id")
        if did in need_rep: repq[did].add(" ".join(r["prompt"]["question"].split()))
dupq = tot = 0
for did, lst in byd.items():
    rq = repq.get(dupdoc[did]["dup"]["rep_id"], set())
    for _, q, *_ in lst:
        tot += 1
        if " ".join(q.split()) in rq: dupq += 1
print("중복 지문 QA 중 같은 질문이 대표 문서 QA 에도 있음", dupq, "/", tot)
