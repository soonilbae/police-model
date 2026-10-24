import sys, os, json, random, re, collections
base = sys.argv[1]; sc = sys.argv[2]
nos = set()
for l in open(os.path.join(sc, "dp_keys.tsv"), encoding="utf-8"):
    a = l.split("\t"); nos.add(a[3])
def find(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("caseNo", "사건번호", "caseNoID", "case_no") and isinstance(v, str): acc.append(v)
            else: find(v, acc)
    elif isinstance(o, list):
        for v in o: find(v, acc)
for d in sys.argv[3:]:
    p = os.path.join(base, d); fl = os.listdir(p); random.seed(0); smp = random.sample(fl, min(3000, len(fl)))
    c = collections.Counter(); types = collections.Counter()
    for f in smp:
        try: o = json.load(open(os.path.join(p, f), encoding="utf-8"))
        except Exception: c["bad"] += 1; continue
        acc = []; find(o, acc)
        types[(o.get("info") or {}).get("courtType") or (o.get("info") or {}).get("DocuType")] += 1
        if not acc: c["no_caseno"] += 1; continue
        cn = re.sub(r"\s", "", acc[0])
        c["hit" if cn in nos else "miss"] += 1
    print(d[:30], len(fl), dict(c), types.most_common(5))
