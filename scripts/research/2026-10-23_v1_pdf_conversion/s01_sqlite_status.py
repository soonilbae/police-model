"""v1 policecorpus corpus.sqlite 의 ft_status/text_status/ft_error 집계 (읽기 전용)."""
import sqlite3, sys, json, re
from collections import Counter
DB = "file:/DATA/police-model/corpus/policecorpus/data/corpus.sqlite?mode=ro"
c = sqlite3.connect(DB, uri=True)
out = {}
q = lambda s: c.execute(s).fetchall()
out["by_source_ft_text"] = [list(r) for r in q(
    "select source, ft_status, text_status, count(*), sum(text_chars) from records where selected=1 or ft_status is not null group by 1,2,3 order by 1,2,3")]
out["selected_by_source"] = [list(r) for r in q("select source, selected, count(*) from records group by 1,2")]
errs = Counter()
ex = {}
for src, e in q("select source, ft_error from records where ft_error is not null"):
    k = re.sub(r"\d+", "#", (e or ""))[:90]
    errs[(src, k)] += 1
    ex.setdefault((src, k), e[:200])
out["ft_error_top"] = [[s, k, n, ex[(s, k)]] for (s, k), n in errs.most_common(40)]
# text_chars distribution for ok
for src in [r[0] for r in q("select distinct source from records where text_status is not null")]:
    v = sorted(r[0] for r in q(f"select text_chars from records where source='{src}' and text_status is not null and text_chars is not null"))
    if v:
        n = len(v); out.setdefault("chars_quantiles", {})[src] = {p: v[min(n-1, int(n*p/100))] for p in (0, 1, 5, 25, 50, 75, 95, 99, 100)} | {"n": n}
json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
