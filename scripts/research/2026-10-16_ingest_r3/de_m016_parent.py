"""016 qa manifest 의 parents.text(옛 판)와 현재 text 의 차이가 QA 스팬에 닿나.
사용: cd /tmp && python3 -I <this> <옛 text id> <현재 text id> <qa id>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from de_common import *
old, new, qa = sys.argv[1:4]
A = {d["id"]: d["text"] for d in iter_art("aihub-mrc016-text", old, "documents")}
B = {d["id"]: d["text"] for d in iter_art("aihub-mrc016-text", new, "documents")}
diff = [k for k in B if A.get(k) != B[k]]
print("docs", len(A), len(B), "changed", len(diff), "only_new", len(set(B) - set(A)))
for k in diff[:5]:
    a, b = A[k], B[k]
    i = next(i for i in range(min(len(a), len(b))) if a[i] != b[i]) if a[:min(len(a), len(b))] != b[:min(len(a), len(b))] else min(len(a), len(b))
    print(" ", k, repr(a[i - 40:i + 40]), "=>", repr(b[i - 40:i + 40]))
ds = set(diff); bad_old = bad_new = touch = 0
for r in iter_art("aihub-mrc016-qa", qa, "records"):
    did = r["doc_ref"]["doc_id"]
    if did not in ds: continue
    touch += 1
    for sp in r["answer"]["spans"] + r["answer"]["plausible_spans"] + [e for e in r["evidence"] if e["start"] is not None]:
        if A[did][sp["start"]:sp["end"]] != sp["text"]: bad_old += 1
        if B[did][sp["start"]:sp["end"]] != sp["text"]: bad_new += 1
print("qa_on_changed_docs", touch, "span_mismatch_vs_old", bad_old, "vs_current", bad_new)
