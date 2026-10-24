"""읽기만: 형사·행정 법령 QA 의 group_id(법령) 합집합·교집합, cap 5 시 최소 법령 수, ICC별 ESS."""
import json, sys, math
from collections import Counter
sys.path.insert(0, "work/data-plan-v2")
from s2_scan_outputs import rows  # noqa: E402

per = {}
ex = {}
for name in ("aihub-criminal-qa", "aihub-admin-qa"):
    c = Counter(); samp = []
    for r in rows(name):
        if r["metadata"]["subset"] != "law_qa":
            continue
        if (r.get("triage") or {}).get("exclude_reason"):
            continue
        c[r["group_id"]] += 1
        if len(samp) < 3:
            samp.append(r["group_id"])
    per[name] = c; ex[name] = samp
def key(g):
    return str(g).split(":")[-1]
A = {key(g) for g in per["aihub-criminal-qa"]}; B = {key(g) for g in per["aihub-admin-qa"]}
out = {"samples": ex, "criminal": len(per["aihub-criminal-qa"]), "admin": len(per["aihub-admin-qa"]),
       "union_stripped": len(A | B), "inter_stripped": len(A & B),
       "items": sum(per["aihub-criminal-qa"].values()) + sum(per["aihub-admin-qa"].values())}
out["ess"] = {r: round(1000 / (1 + 4 * r), 1) for r in (0.05, 0.10, 0.20, 0.30)}
out["raw_needed_for_ess1000"] = {r: math.ceil(1000 * (1 + 4 * r)) for r in (0.05, 0.10, 0.20, 0.30)}
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False))
