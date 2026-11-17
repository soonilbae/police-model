import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter, defaultdict
for name, d in [("admin", "ingest/aihub-admin-qa/926dc93a912f"), ("crim", "ingest/aihub-criminal-qa/6e1e8df4a628")]:
    grp = defaultdict(list); unres = 0; sub = Counter(); allrec = []
    for p in sorted(glob.glob(f"{REAL}/{d}/records/*.zst")):
        for r in iter_zst(p):
            s = r["metadata"].get("subset")
            if s in ("interp_qa", "interp_sum"):
                sub[s] += 1
                ref = r.get("doc_ref") or {}
                if ref.get("resolved"):
                    grp[ref["doc_id"]].append(r)
                else:
                    unres += 1
    n_res = sum(len(v) for v in grp.values())
    rep = n_res - len(grp)
    print(name, "interp 기록", dict(sub), "해결", n_res, "미해결", unres, "고유 문서", len(grp), "→ 반복", rep, "| 후보", n_res + unres)
    # 같은 문서 기록들 : 몇 개 / qa 와 sum 섞임 / 정답 같은지
    c = Counter(); show = 0
    for d_, rs in grp.items():
        rs.sort(key=lambda x: x["id"])
        if len(rs) > 1:
            c["multi_doc"] += 1
            c["has_both_kinds"] += len({x["metadata"]["subset"] for x in rs}) > 1
            c["first_is_qa"] += rs[0]["metadata"]["subset"] == "interp_qa"
            if show < 2:
                show += 1
                for x in rs[:3]:
                    print("   ", x["id"], x["metadata"]["subset"], "|", str((x.get("prompt") or {}).get("question") or x.get("answer", {}).get("text"))[:90].replace("\n", " "))
    print("  ", dict(c), "문서당 기록수 분포", Counter(len(v) for v in grp.values()).most_common(6))
