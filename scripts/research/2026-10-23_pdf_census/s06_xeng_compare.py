"""교차 엔진 비교: PyMuPDF(scan_raw) 대 pypdfium2·pdfminer 의 쪽별 글자 수·(cid: 수 → 판정 일치 여부.
실행: python3 -I s06_xeng_compare.py <work dir>
"""
import sys, json, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from census_rules import TH
W = sys.argv[1]
ROOT = "/DATA/police-model/corpus/"
F = {json.loads(l)["path"]: json.loads(l) for l in open(f"{W}/census_files.jsonl")}
raw = {}
for l in open(f"{W}/scan_raw.jsonl"):
    r = json.loads(l); raw[r["path"]] = r
res = collections.defaultdict(dict)
for eng in ("pypdfium2", "pdfminer"):
    for l in open(f"{W}/xeng/{eng}.jsonl"):
        try:
            r = json.loads(l)
        except Exception:
            continue
        res[r["path"].replace(ROOT, "")][eng] = r
rows = []
agg = collections.Counter()
for path, e in res.items():
    f = F[path]; rr = raw.get(path, {})
    mu = rr.get("p", {}).get("c")
    for eng, r in e.items():
        key = (f["source"], f["verdict"], eng)
        if "c" not in r:
            agg[key + ("fail",)] += 1; continue
        if mu is None:
            agg[key + ("mupdf_broken_engine_ok",)] += 1
            rows.append(dict(path=path, engine=eng, verdict=f["verdict"], pages=len(r["c"]), note="mupdf 실패·이 엔진은 열림")); continue
        if len(r["c"]) != len(mu):
            agg[key + ("page_count_diff",)] += 1
        n = min(len(r["c"]), len(mu))
        low_mu = sum(1 for i in range(n) if mu[i] < TH["MIN_CHARS"])
        low_e = sum(1 for i in range(n) if r["c"][i] < TH["MIN_CHARS"])
        disagree = sum(1 for i in range(n) if (mu[i] < TH["MIN_CHARS"]) != (r["c"][i] < TH["MIN_CHARS"]))
        cid = sum(r["cid"]); ff = sum(r["fffd"])
        tot_mu, tot_e = sum(mu[:n]), sum(r["c"][:n])
        agg[key + ("files",)] += 1
        agg[key + ("pages",)] += n
        agg[key + ("textless_page_disagree",)] += disagree
        agg[key + ("cid_files",)] += cid > 0
        rows.append(dict(path=path, engine=eng, verdict=f["verdict"], pages=n, low_mupdf=low_mu, low_engine=low_e,
                         disagree=disagree, chars_mupdf=tot_mu, chars_engine=tot_e,
                         ratio=round(tot_e / tot_mu, 3) if tot_mu else None, cid=cid, fffd=ff,
                         hangul_ratio_mupdf=f.get("hangul_ratio")))
with open(f"{W}/xeng_compare.jsonl", "w") as fo:
    for r in rows:
        fo.write(json.dumps(r, ensure_ascii=False) + "\n")
out = collections.defaultdict(dict)
for k, v in agg.items():
    out["|".join(k[:3])][k[3]] = v
print(json.dumps(out, ensure_ascii=False, indent=0))
