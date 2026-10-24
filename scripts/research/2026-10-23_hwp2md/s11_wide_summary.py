import json, statistics as st
from collections import Counter
W = "/DATA/police-model/work/research/2026-10-23_hwp2md"
R = [json.loads(l) for l in open(f"{W}/wide.jsonl", encoding="utf-8")]
def q(xs, p): xs = sorted(xs); return xs[min(len(xs)-1, int(p*(len(xs)-1)))]
for s in sorted(Counter(r["set"] for r in R)):
    rs = [r for r in R if r["set"] == s]
    ok = [r for r in rs if r["md_rc"] == 0]
    line = [s, "n", len(rs), "md ok", len(ok), "fail", sum(r["md_rc"] not in (0, "timeout") for r in rs), "timeout", sum(r["md_rc"] == "timeout" for r in rs),
            "md<50", sum(1 for r in ok if r.get("md_ns", 0) < 50), "md==0", sum(1 for r in ok if r.get("md_ns", 0) == 0)]
    tr = [r for r in ok if r.get("truth_ns")]
    if tr:
        line += ["src<50", sum(1 for r in rs if r.get("truth_ns") is not None and r["truth_ns"] < 50),
                 "chars md/src total", round(sum(r["md_ns"] for r in tr) / sum(r["truth_ns"] for r in tr), 3),
                 "raw(no span merge)", round(sum(r["md_ns_raw"] for r in tr) / sum(r["truth_ns"] for r in tr), 3),
                 "file ratio<0.9", sum(1 for r in tr if r["md_ns"] / r["truth_ns"] < 0.9), ">1.1", sum(1 for r in tr if r["md_ns"] / r["truth_ns"] > 1.1)]
        tt = [r for r in ok if r.get("truth_all") is not None]
        line += ["tables md==src(all)", sum(r["md_tables"] == r["truth_all"] for r in tt), "/", len(tt), "raw", sum(r["md_tables_raw"] == r["truth_all"] for r in tt),
                 "src tables", sum(r["truth_all"] for r in tt), "md", sum(r["md_tables"] for r in tt), "md_raw", sum(r["md_tables_raw"] for r in tt)]
    ts = [r["md_sec"] for r in rs]
    line += ["md sec med", round(st.median(ts), 4), "p95", round(q(ts, .95), 3), "max", round(max(ts), 2), "sum", round(sum(ts), 1)]
    dl = [r for r in rs if "dl_rc" in r]
    if dl:
        dok = [r for r in dl if r["dl_rc"] == 0]
        line += ["| doclang ok", len(dok), "/", len(dl), "dl<50", sum(1 for r in dok if r["dl_ns"] < 50)]
        dt = [r for r in dok if r.get("truth_ns")]
        if dt:
            line += ["dl chars/src", round(sum(r["dl_ns"] for r in dt) / sum(r["truth_ns"] for r in dt), 3), "dl tables==src", sum(r["dl_tables"] == r["truth_all"] for r in dok if r["truth_all"] is not None),
                     "dl<0.9", sum(1 for r in dt if r["dl_ns"] / r["truth_ns"] < 0.9), "dl>1.1", sum(1 for r in dt if r["dl_ns"] / r["truth_ns"] > 1.1)]
        line += ["dl sec med", round(st.median(r["dl_sec"] for r in dl), 4), "p95", round(q([r["dl_sec"] for r in dl], .95), 3), "max", round(max(r["dl_sec"] for r in dl), 2), "sum", round(sum(r["dl_sec"] for r in dl), 1)]
    print(" ".join(map(str, line)))
    errs = Counter(r["md_err"][:90] for r in rs if r["md_rc"] != 0)
    if errs: print("   md errs", dict(errs))
    if dl:
        errs = Counter(r["dl_err"][:90] for r in dl if r["dl_rc"] != 0)
        if errs: print("   dl errs", dict(errs))
# 시간 외삽: 계통 표본(1/50) 합 × 50
for k in ("sys_hwp5", "sys_hwpx"):
    rs = [r for r in R if r["set"] == k]
    print(k, "extrapolated md sec x50", round(sum(r["md_sec"] for r in rs) * 50), "doclang", round(sum(r.get("dl_sec", 0) for r in rs) * 50),
          "size MB sample", round(sum(r["size"] for r in rs) / 1e6, 1))
# 계통 표본에서 md 쪽 비율 낮은 파일 몇
bad = sorted([r for r in R if r["set"].startswith("sys") and r["md_rc"] == 0 and r.get("truth_ns") and r["truth_ns"] >= 200], key=lambda r: r["md_ns"] / r["truth_ns"])[:8]
for r in bad: print("  low", r["id"][-40:], r["kind"], r["size"], r["truth_ns"], r["md_ns"], r.get("dl_ns"), "tbl", r["truth_all"], r["md_tables"], r.get("dl_tables"))
hi = sorted([r for r in R if r["set"].startswith("sys") and r["md_rc"] == 0 and r.get("truth_ns") and r["truth_ns"] >= 200], key=lambda r: -r["md_ns"] / r["truth_ns"])[:5]
for r in hi: print("  high", r["id"][-40:], r["kind"], r["size"], r["truth_ns"], r["md_ns"], r["md_ns_raw"], r.get("dl_ns"), "tbl", r["truth_all"], r["md_tables"], r["md_tables_raw"], r.get("dl_tables"))
