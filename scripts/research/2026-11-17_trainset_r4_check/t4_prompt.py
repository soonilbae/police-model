import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
def norm(s): return re.sub(r"\s+", "", s)
c = Counter(); ex = {}
first_lines = Counter()
for run in ("sft", "rl"):
    for r in recs(run):
        if not r["id"].startswith("disposition_labels:"): continue
        q = r["meta"]["qa_ref"]["qa_id"]
        pr = r["messages"][0]["content"]
        # 라벨 목록 줄 뒤 판결문
        i = pr.index("\n라벨: ")
        j = pr.index("\n", i + 1)
        body = pr[j + 1:]
        # 끝 지시 줄
        tail = body.rstrip().split("\n")[-1]
        c[run + ":n"] += 1
        lines = [l for l in body.split("\n") if l.strip()]
        first_lines[re.sub(r"\s+", "", lines[1] if len(lines) > 1 else "")[:12] if lines[0].startswith("#") else re.sub(r"\s+", "", lines[0])[:12]] += 1 if run == "sft" else 0
        if re.search(r"^#\s", body, re.M) and body.lstrip().startswith("#"):
            c[run + ":starts_with_heading"] += 1; ex.setdefault("heading", []).append(q)
        if any(re.fullmatch(r"\s*주\s*문\s*", l) for l in body.split("\n")):
            c[run + ":has_주문_line"] += 1; ex.setdefault("juman", []).append(q)
        nb = norm(body)
        sents = [norm(s) for s in inp[q]["metadata"]["src"]["disposalcontent"] if len(norm(s)) >= 20]
        hit = sum(1 for s in sents if s in nb)
        if sents and hit:
            c[run + ":disposal_sentence_in_prompt"] += 1; ex.setdefault("dispo", []).append((q, hit, len(sents)))
        # 문서 머리(사건명 줄) 흔적
        if re.search(r"(법원|지원)\s*\d{4}\.\s*\d+\.\s*\d+\.\s*선고.*판결", body[:600]):
            c[run + ":header_line_in_first600"] += 1; ex.setdefault("head", []).append(q)
        if "라벨:" in body: c[run + ":라벨_again"] += 1
print(dict(c))
print("첫 줄 상위:", first_lines.most_common(12))
for k, v in ex.items():
    print(k, len(v), v[:4])
