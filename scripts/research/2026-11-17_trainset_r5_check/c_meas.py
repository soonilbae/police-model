import json, sys
O = "/tmp/ts5r5/root/output/trainset/"
for n, p in (("sft", "aihub-019-trainset-sft/64b04fdd63d9"), ("rl", "aihub-019-trainset-rl/fc2e35f6b129")):
    m = json.load(open(O + p + "/measures.json"))
    print("==", n, list(m)[:40])
    for k in ("trainset.items", "trainset.chance"):
        print(k, json.dumps(m[k], ensure_ascii=False)[:1200])
    b = m["trainset.boundary"]
    print("boundary", json.dumps({k: v for k, v in b.items() if k not in ("by_task",)}, ensure_ascii=False)[:2500])
    print("by_task", json.dumps(b["by_task"], ensure_ascii=False)[:1500])
    l = m["trainset.ledger"]
    for kk, v in l["by_input"].items():
        d = {a: b2 for a, b2 in v["dropped"].items() if b2}
        print(kk, "in", v["in"], "out", v["out"], "dropped", d, "닫힘", v["in"] == v["out"] + sum(v["dropped"].values()))
    print("rest ledger keys", [k for k in l if k != "by_input"])
