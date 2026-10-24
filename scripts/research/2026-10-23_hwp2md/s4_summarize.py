import json, statistics as st
from collections import Counter, defaultdict
W = "/DATA/police-model/work/research/2026-10-23_hwp2md"
R = [json.loads(l) for l in open(f"{W}/engine_baseline.jsonl", encoding="utf-8")]
def q(xs, p):
    xs = sorted(xs); return xs[min(len(xs)-1, int(round(p*(len(xs)-1))))] if xs else None
def grp(r):
    s = r["stratum"]
    if s.startswith("hwp.") : return "HWP50"
    if s.startswith("hwpx."): return "HWPX50"
    return s
G = defaultdict(list)
for r in R: G[grp(r)].append(r)
print("group n ok fail timeout empty<50 med_s p95_s max_s")
for g, rs in G.items():
    ok = [r for r in rs if r["md_rc"] == 0]; fail = [r for r in rs if r["md_rc"] not in (0, "timeout")]
    to = [r for r in rs if r["md_rc"] == "timeout"]
    emp = [r for r in ok if r["md_nonspace"] < 50]
    ts = [r["md_sec"] for r in rs]
    print(g, len(rs), len(ok), len(fail), len(to), len(emp), round(st.median(ts),3), round(q(ts,.95),3), round(max(ts),3))
print()
# 표 보존 (HWP50 + HWPX50 + mismatch strata)
print("== 표 수 대조: truth_top / truth_all / rhwp_export_tables_top / rhwp_all / md_tables")
for g in ("HWP50", "HWPX50"):
    rs = [r for r in G[g] if r["md_rc"] == 0 and r["truth"].get("tables_top") is not None]
    tt = sum(r["truth"]["tables_top"] for r in rs); ta = sum(r["truth"]["tables_all"] for r in rs)
    rt = sum(r["rhwp_tables_top"] or 0 for r in rs); ra = sum(r.get("rhwp_tables_all") or 0 for r in rs)
    mt = sum(r["md_tables"] for r in rs)
    files_with_tables = sum(1 for r in rs if r["truth"]["tables_top"])
    eq_top = sum(1 for r in rs if r["truth"]["tables_top"] == r["rhwp_tables_top"])
    eq_all = sum(1 for r in rs if r["truth"]["tables_all"] == r.get("rhwp_tables_all"))
    md_lt = [r for r in rs if r["md_tables"] < r["truth"]["tables_top"]]
    md_gt = [r for r in rs if r["md_tables"] > r["truth"]["tables_top"]]
    print(g, "files", len(rs), "with_tables", files_with_tables, "truth_top", tt, "truth_all", ta, "rhwp_top", rt, "rhwp_all", ra, "md", mt,
          "| eq_top", eq_top, "eq_all", eq_all, "| md<truth_top files", len(md_lt), "md>truth_top", len(md_gt))
    for r in md_lt[:8]:
        print("   md<", r["n"], r["id"][-30:], r["truth"]["tables_top"], r["truth"]["tables_all"], r["rhwp_tables_top"], r["md_tables"], r["md_pages"])
print()
print("== 글자 수지: md_nonspace / truth_text_nonspace (파일별 비)")
for g in ("HWP50", "HWPX50"):
    rs = [r for r in G[g] if r["md_rc"] == 0 and r["truth"].get("text_nonspace")]
    ratios = sorted(r["md_nonspace"] / r["truth"]["text_nonspace"] for r in rs)
    print(g, "n", len(rs), "p05", round(q(ratios,.05),3), "p25", round(q(ratios,.25),3), "med", round(st.median(ratios),3), "p75", round(q(ratios,.75),3), "max", round(max(ratios),3))
    low = sorted(rs, key=lambda r: r["md_nonspace"] / r["truth"]["text_nonspace"])[:6]
    for r in low:
        print("   low", r["n"], r["id"][-28:], r["truth"]["text_nonspace"], r["md_nonspace"], round(r["md_nonspace"]/r["truth"]["text_nonspace"],3), "pua", r["truth"]["pua"], r["md_pua"])
    tot_s = sum(r["truth"]["text_nonspace"] for r in rs); tot_m = sum(r["md_nonspace"] for r in rs)
    print("   total", tot_s, tot_m, round(tot_m/tot_s,3), "| pua src", sum(r["truth"]["pua"] or 0 for r in rs), "pua md", sum(r["md_pua"] for r in rs),
          "| files src pua>0", sum(1 for r in rs if r["truth"]["pua"]), "| page_no lines", sum(r["md_page_no_lines"] for r in rs), "files", sum(1 for r in rs if r["md_page_no_lines"]),
          "| jamo", sum(r["md_jamo"] for r in rs), "nfc_changed", sum(1 for r in rs if r["md_nfc_changed"]), "html tags", sum(r["md_html"] for r in rs))
print()
print("== 빈 결과(<50자) 목록")
for r in R:
    if r["md_rc"] == 0 and r["md_nonspace"] < 50:
        print("  ", r["n"], r["stratum"], r["id"][-30:], "size", r["size"], "truth", r["truth"].get("text_nonspace"), "tables", r["truth"].get("tables_top"), "imgs", r.get("md_images"), "pages", r["md_pages"])
print("== 실패")
for r in R:
    if r["md_rc"] != 0:
        print("  ", r["n"], r["stratum"], r["id"][-30:], r["md_rc"], r["md_err"][:120].replace("\n"," "))
print("== 각주·미주: truth notes vs explain")
for r in R:
    tn = r["truth"].get("notes"); en = (r.get("ex_foot") or 0) + (r.get("ex_end") or 0)
    if tn or en:
        print("  ", r["n"], r["stratum"], "truth", tn, "explain", en, r["id"][-25:])
print("== hwp5 판·배포용·암호", Counter((r["truth"].get("kind"), r["truth"].get("distribution"), r["truth"].get("encrypted")) for r in R))
print("== explain format", Counter((r["stratum"].split(".")[0] if not r["stratum"].startswith("x.") else r["stratum"], r.get("ex_format")) for r in R))
print("== truth errors", [(r["n"], r["truth"].get("error")) for r in R if r["truth"].get("error")])
print("== md images", sum(r.get("md_images") or 0 for r in R), "files", sum(1 for r in R if r.get("md_images")))
# 시간 대 크기
ok = [r for r in R if r["md_rc"] == 0 and r["stratum"][:4] in ("hwp.", "hwpx")]
print("== sec per MB (HWP50+HWPX50)", round(sum(r["md_sec"] for r in ok) / (sum(r["size"] for r in ok)/1e6), 4), "total sec", round(sum(r["md_sec"] for r in ok),2), "MB", round(sum(r["size"] for r in ok)/1e6,1))
for r in R:
    if r["stratum"].endswith("largest"):
        print("  largest", r["n"], r["format"], r["size"], r["md_sec"], r["md_pages"], r["md_nonspace"], r["truth"].get("text_nonspace"), r["truth"].get("tables_top"), r["md_tables"])
