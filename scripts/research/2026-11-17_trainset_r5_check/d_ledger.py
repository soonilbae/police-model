import sys, json, hashlib, os
O = "/tmp/ts5r5/root/output/trainset/"
runs = ["trainset-rule-table-sheet/2555b75582e3", "law-trainset-sft/603307a66206", "law-trainset-sft/554f061ae019", "law-trainset-rl/80b240efb007",
        "aihub-019-trainset-sft/64b04fdd63d9", "aihub-019-trainset-rl/fc2e35f6b129"]
for r in runs:
    d = O + r + "/"
    man = json.load(open(d + "manifest.json"))
    m = json.load(open(d + "measures.json"))
    bad = []
    tot = 0
    for f in man["files"]:
        p = d + f["path"]
        if not os.path.exists(p):
            bad.append(("없음", f["path"]))
            continue
        b = open(p, "rb").read()
        tot += len(b)
        if hashlib.sha256(b).hexdigest() != f["sha256"] or len(b) != f["size"]:
            bad.append(("sha/크기 불일치", f["path"]))
    print("==", r, "파일", len(man["files"]), "바이트", tot, "매니페스트 대조", bad or "일치", "type", man["type"], "version", man.get("version"))
    led = (m.get("trainset.ledger") or {})
    if led:
        for k, v in led.get("by_input", {}).items():
            s = v["in"] - v["out"] - sum(v["dropped"].values())
            nz = {a: b for a, b in v["dropped"].items() if b}
            print("  ", k, "in", v["in"], "out", v["out"], "dropped", sum(v["dropped"].values()), "잔차", s, nz if len(nz) <= 6 else "...")
        print("   총계 in", led.get("in"), "out", led.get("out"), "dropped", sum((led.get("dropped") or {}).values()))
    rv = m.get("trainset.review")
    if rv:
        for task, x in rv.items():
            print("   review", task, {k: (v if k not in ("judges",) else {j: {kk: vv for kk, vv in jj.items() if kk in ("lines", "verdicts")} for j, jj in v.items()}) for k, v in x.items() if k in ("status", "passed", "rows", "reviewers", "reviewers_required", "form", "judges", "holidays_ok", "rules_adopted", "rules_rejected", "sheet", "reason")})
    rc = m.get("trainset.rule_calc")
    if rc:
        print("   rule_calc 키", list(rc), "versions", rc.get("versions"), "규칙 수", len(rc.get("rules", {})))
        print("   rule_calc 규칙 하나", json.dumps(next(iter(rc["rules"].values())), ensure_ascii=False)) if rc.get("rules") else print("   rule_calc(시트)", json.dumps({k: v for k, v in rc.items() if k != "versions"}, ensure_ascii=False)[:400])
    print("   sheet_rows", m.get("trainset.sheet_rows"))
    print("   items", json.dumps(m.get("trainset.items"), ensure_ascii=False)[:600])
