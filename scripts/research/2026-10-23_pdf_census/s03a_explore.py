"""탐색: 부분/전체 scan_raw 의 쪽 지표 분포(문턱 정하기 전 확인용)."""
import sys, json, collections
sys.path.insert(0, "/DATA/police-model/scripts/research/2026-10-23_pdf_census")
from census_rules import page_class, file_verdict, page_rows, TH
st = collections.Counter(); pc = collections.Counter(); fv = collections.Counter()
chist = collections.Counter(); covlow = collections.Counter(); badh = collections.Counter()
for l in open(sys.argv[1]):
    r = json.loads(l); st[(r["source"], r["status"])] += 1
    if r["status"] != "ok": continue
    rows = page_rows(r["p"]); cls = [page_class(m) for m in rows]
    for m, c in zip(rows, cls):
        pc[(r["source"], c)] += 1
        b = min(m["c"] // 10 * 10, 300) if m["c"] < 300 else 300
        chist[(r["source"], b)] += 1
        if m["c"] < 100: covlow[(r["source"], m["c"] < 30, m["cov"] // 10 * 10)] += 1
        if m["c"] >= 30: badh[(r["source"], round(m["bad"] / m["c"], 2) // 0.02 * 0.02 if m["bad"] else 0)] += 1
    fv[(r["source"], file_verdict(cls))] += 1
print(st); print(sorted(fv.items())); print(sorted(pc.items()))
print("chist", sorted(chist.items()))
print("covlow", sorted(covlow.items()))
print("bad", sorted((k, v) for k, v in badh.items() if k[1] > 0))
