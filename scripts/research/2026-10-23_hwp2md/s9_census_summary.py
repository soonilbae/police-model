import json, statistics as st
from collections import Counter
W = "/DATA/police-model/work/research/2026-10-23_hwp2md"
C = [json.loads(l) for l in open(f"{W}/truth_census.jsonl", encoding="utf-8")]
def q(xs, ps=(0.05, .25, .5, .75, .9, .95, .99, .999, 1.0)):
    xs = sorted(xs); return [xs[min(len(xs)-1, int(p*(len(xs)-1)))] for p in ps]
res = {}
res["n"] = len(C)
res["sniffed_kind_by_declared"] = Counter(f'{c["format"]}->{c["truth"]["kind"]}' for c in C)
res["errors"] = Counter((c["truth"]["kind"], c["truth"]["error"][:60]) for c in C if c["truth"].get("error"))
res["hwp5_flags"] = Counter(f'dist={c["truth"].get("distribution")}|enc={c["truth"].get("encrypted")}|comp={c["truth"].get("compressed")}' for c in C if c["truth"]["kind"] == "hwp5")
res["hwp5_versions"] = Counter(c["truth"].get("version", "?")[:3] for c in C if c["truth"]["kind"] == "hwp5")
res["hwpx_encrypted"] = sum(1 for c in C if c["truth"]["kind"] == "hwpx" and c["truth"].get("encrypted"))
el = [c for c in C if c["canonical"] and not c["exclude_reason"]]
res["eligible"] = len(el)
for k in ("hwp5", "hwpx", "hml", "hwp3", "docx", "xlsx", "drm", "other"):
    cs = [c for c in el if c["truth"]["kind"] == k]
    if not cs: continue
    ns = [c["truth"]["text_nonspace"] for c in cs if c["truth"].get("text_nonspace") is not None]
    res[f"{k}.files"] = len(cs); res[f"{k}.bytes"] = sum(c["size"] for c in cs)
    res[f"{k}.size_q(p05,25,50,75,90,95,99,99.9,max)"] = q([c["size"] for c in cs])
    if ns:
        res[f"{k}.text_measured"] = len(ns)
        res[f"{k}.text_zero"] = sum(1 for x in ns if x == 0)
        res[f"{k}.text_lt50"] = sum(1 for x in ns if x < 50)
        res[f"{k}.text_nonspace_total"] = sum(ns)
        res[f"{k}.text_q"] = q(ns)
        res[f"{k}.tables_top_total"] = sum(c["truth"]["tables_top"] or 0 for c in cs)
        res[f"{k}.tables_all_total"] = sum(c["truth"]["tables_all"] or 0 for c in cs)
        res[f"{k}.files_with_tables"] = sum(1 for c in cs if c["truth"].get("tables_top"))
        res[f"{k}.notes_total"] = sum(c["truth"].get("notes") or 0 for c in cs)
        res[f"{k}.files_with_notes"] = sum(1 for c in cs if c["truth"].get("notes"))
        res[f"{k}.pua_files"] = sum(1 for c in cs if c["truth"].get("pua"))
        res[f"{k}.pua_total"] = sum(c["truth"].get("pua") or 0 for c in cs)
        res[f"{k}.chars_per_KB_med"] = round(st.median(c["truth"]["text_nonspace"] / (c["size"] / 1024) for c in cs if c["truth"].get("text_nonspace") is not None), 1)
    res[f"{k}.size_buckets"] = Counter(("<32K" if c["size"] < 32768 else "<128K" if c["size"] < 131072 else "<1M" if c["size"] < 2**20 else "<10M" if c["size"] < 10*2**20 else "<100M" if c["size"] < 100*2**20 else ">=100M") for c in cs)
POL = {"경찰청", "해양경찰청"}
for name, f in (("police", lambda c: POL & set(c["orgs"])), ("biA", lambda c: c["biA"])):
    cs = [c for c in el if f(c)]
    res[f"{name}.files"] = Counter(c["truth"]["kind"] for c in cs)
    res[f"{name}.text_lt50"] = sum(1 for c in cs if (c["truth"].get("text_nonspace") or 0) < 50 and c["truth"].get("text_nonspace") is not None)
    res[f"{name}.text_total"] = sum(c["truth"].get("text_nonspace") or 0 for c in cs)
    res[f"{name}.tables_top"] = sum(c["truth"].get("tables_top") or 0 for c in cs)
res["by_org_police_kind"] = Counter((o, c["truth"]["kind"]) for c in el for o in c["orgs"] if o in POL)
res["census_sec_total"] = round(sum(c["truth"]["sec"] for c in C), 1)
json.dump({k: ({"|".join(map(str, kk)) if isinstance(kk, tuple) else kk: vv for kk, vv in v.items()} if isinstance(v, dict) else v) for k, v in res.items()}, open(f"{W}/census_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, v in res.items(): print(k, v if not isinstance(v, Counter) else dict(v.most_common(12)))
