import sys, os, re, collections
base, sc = sys.argv[1:3]
dp = {}
for l in open(os.path.join(sc, "dp_keys.tsv"), encoding="utf-8"):
    a = l.split("\t"); dp[a[0]] = (a[5], a[4][:4])
for d in sys.argv[3:]:
    fl = os.listdir(os.path.join(base, d))
    pref = collections.Counter(re.match(r"([A-Za-z]+_[A-Za-z]+)", f).group(1) if re.match(r"([A-Za-z]+_[A-Za-z]+)", f) else f[:6] for f in fl)
    pids = set()
    for f in fl:
        m = re.match(r"[A-Z]+_P_(\d+)_", f)
        if m: pids.add(m.group(1))
    hit = pids & dp.keys()
    print(d[:12], "files", len(fl), "prefixes", pref.most_common(6), "| distinct P ids", len(pids), "in data_prec", len(hit),
          "types", collections.Counter(dp[p][0] for p in hit).most_common(4), "max year", max((dp[p][1] for p in hit), default=None))
