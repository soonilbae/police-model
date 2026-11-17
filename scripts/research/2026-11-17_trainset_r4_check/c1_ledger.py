import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from collections import Counter
for run in ["sft", "rl", "pref", "crim", "admin"]:
    m = meas(run)
    L = m["trainset.ledger"]
    cnt = Counter()
    for r in recs(run) if run in ("sft", "rl", "pref", "crim", "admin") and os.path.isdir(f"{ROOT}/{RUNS[run]}/records") else []:
        t = r["id"].split(":")[0]
        ch = "rl" if run == "rl" else "sft"
        cnt[f"{t}.{ch}"] += 1
    print("==", run, "records", dict(cnt), "ledger top in/out", L.get("in"), L.get("out"), "sum dropped", sum(L["dropped"].values()))
    for k, v in L["by_input"].items():
        sd = sum(v["dropped"].values())
        nz = {a: b for a, b in v["dropped"].items() if b}
        print("  ", k, "in", v["in"], "out", v["out"], "sumdrop", sd, "closed", v["in"] == v["out"] + sd, "rec", cnt.get(k), nz)
    print("  other ledger keys:", [k for k in L if k not in ("by_input", "dropped")], {k: L[k] for k in L if k.startswith("qa")})
    print("  items:", json.dumps(m["trainset.items"], ensure_ascii=False)[:900])
