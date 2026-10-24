"""비교 관찰: export-doclang(문단 단위 XML)이 export-markdown 의 결함(쪽 넘는 표 되풀이·배치 줄바꿈·PUA 탈락)을 피하는지."""
import json, os, re, subprocess, sys, time, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as T, s6_quality as Q
ROOT = "/DATA/police-model"; W = f"{ROOT}/work/research/2026-10-23_hwp2md"; RHWP = f"{ROOT}/work/tools/bin/rhwp"
FR = [json.loads(l) for l in open(f"{W}/pilot_frame.jsonl", encoding="utf-8")]
out = open(f"{W}/doclang.jsonl", "w", encoding="utf-8")
for i, r in enumerate(FR):
    if not (r["stratum"].startswith(("hwp.", "hwpx.")) or r["stratum"].startswith("x.hwp")): continue
    src = f"{ROOT}/corpus/{r['path']}"; od = f"{W}/doclang_out/{i:03d}"; os.makedirs(od, exist_ok=True)
    t = time.monotonic()
    try:
        p = subprocess.run([RHWP, "export-doclang", src, "-o", f"{od}/d.xml", "--assets-dir", f"{od}/assets"], capture_output=True, timeout=60); rc = p.returncode
    except subprocess.TimeoutExpired:
        rc = "timeout"
    dt = time.monotonic() - t
    rec = dict(n=i, stratum=r["stratum"], rc=rc, sec=round(dt, 4))
    if rc == 0 and os.path.exists(f"{od}/d.xml"):
        x = open(f"{od}/d.xml", encoding="utf-8").read()
        rec["tables"] = len(re.findall(r"<table[\s>]", x))
        body = re.sub(r"<[^>]+>", " ", x)
        body = T._unesc(body)
        rec["nonspace"] = T.nonspace(body); rec["pua"] = T.pua(body)
        tr = T.truth(src); rec["truth_all"] = tr.get("tables_all"); rec["truth_ns"] = tr.get("text_nonspace"); rec["truth_pua"] = tr.get("pua")
        rec["tags"] = sorted(set(re.findall(r"<([a-z_]+)", x)))
    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
out.close()
D = [json.loads(l) for l in open(f"{W}/doclang.jsonl", encoding="utf-8")]
for g in ("hwp.", "hwpx."):
    ds = [d for d in D if d["stratum"].startswith(g) and d["rc"] == 0 and d.get("truth_ns")]
    rat = [d["nonspace"] / d["truth_ns"] for d in ds]
    print(g, "ok", sum(d["rc"] == 0 for d in D if d["stratum"].startswith(g)), "n", len(ds), "chars total", round(sum(d["nonspace"] for d in ds) / sum(d["truth_ns"] for d in ds), 3),
          "file>1.1", sum(x > 1.1 for x in rat), "<0.9", sum(x < 0.9 for x in rat), "tables==truth_all", sum(d["tables"] == d["truth_all"] for d in ds),
          "pua src/out", sum(d["truth_pua"] or 0 for d in ds), sum(d["pua"] for d in ds), "sec med", round(st.median(d["sec"] for d in ds), 3), "max", round(max(d["sec"] for d in ds), 3))
    for d in ds:
        x = d["nonspace"] / d["truth_ns"]
        if x > 1.1 or x < 0.9 or d["tables"] != d["truth_all"]: print("   ", d["n"], round(x, 2), d["truth_ns"], d["nonspace"], "tbl", d["truth_all"], d["tables"])
from collections import Counter
print("tags", Counter(t for d in D for t in d.get("tags", [])).most_common(40))
print("x strata", [(d["n"], d["stratum"], d["rc"], d["sec"], d.get("tables"), d.get("truth_all"), d.get("nonspace"), d.get("truth_ns")) for d in D if d["stratum"].startswith("x.")])
