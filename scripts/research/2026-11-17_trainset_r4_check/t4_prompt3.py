import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
c = Counter(); shown = 0; per = []
for r in recs("sft"):
    if not r["id"].startswith("disposition_labels:"): continue
    pr = r["messages"][0]["content"]
    i = pr.index("\n라벨: "); j = pr.index("\n", i + 1)
    body = pr[j + 1:]
    ls = [l.strip() for l in body.split("\n")]
    n_jun = sum(1 for l in ls if l == "전문")
    n_ju = sum(1 for l in ls if re.fullmatch(r"주\s*문", l))
    c["n"] += 1
    c["has_전문"] += n_jun > 0
    c["has_주문줄"] += n_ju > 0
    if n_jun and shown < 3:
        shown += 1
        k = ls.index("전문")
        print(r["meta"]["source_doc_id"][-30:], "전문 at line", k, "/", len(ls), "|", " | ".join(x[:60] for x in ls[max(0, k - 4): k + 12]))
print(dict(c))
