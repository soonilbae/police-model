import sys, os, json, re, collections, random, csv
import pandas as pd, glob
root, dp, hf, sc = sys.argv[1:5]
pk = json.load(open(os.path.join(sc, "pkr_keys.json")))
dpids = {}
for line in open(os.path.join(dp, "precedents.jsonl"), encoding="utf-8"):
    r = json.loads(line); dpids[r["판례일련번호"]] = r
rem = {r["판례정보일련번호"]: r["사유"] for r in csv.DictReader(open(os.path.join(hf, "removed_ids.csv"), encoding="utf-8"))}
po = [p for p in pk if p not in dpids]
print("pkr-only by removed reason", collections.Counter(rem.get(p, "not_in_removed") for p in po).most_common())
print("pkr-only by dir", collections.Counter(tuple(pk[p][:2]) for p in po).most_common(8))
print("pkr-only years", collections.Counter((pk[p][4] or "?")[:3] for p in po).most_common(8))
newdp = [p for p in dpids if p not in pk]
print("dp-only dates", collections.Counter(dpids[p]["선고일자"][:6] for p in newdp).most_common(8))
# whitespace compare pkr vs dp vs hf for 300 shared records
df = pd.concat([pd.read_parquet(f, columns=["판례정보일련번호", "전문"]) for f in glob.glob(os.path.join(hf, "data", "*.parquet"))])
hfb = dict(zip(df["판례정보일련번호"].astype(str), df["전문"].fillna("")))
random.seed(1); shared = random.sample([p for p in pk if p in dpids and p in hfb], 400)
c = collections.Counter()
def pkbody(p):
    t, lvl, cn, court, d = pk[p]
    for f in glob.glob(os.path.join(root, t, lvl, "*.md")) if False else []: pass
    return None
# find files via walk index
idx = {}
for dpath, dn, fn in os.walk(root):
    if ".git" in dpath: continue
    for f in fn:
        if f.endswith(".md"): idx.setdefault(dpath, []).append(f)
want = set(shared); found = {}
for dpath, fl in idx.items():
    for f in fl:
        pass
# frontmatter scan only for wanted pids (read first 200 bytes)
for dpath, fl in idx.items():
    for f in fl:
        fp = os.path.join(dpath, f)
        with open(fp, encoding="utf-8") as fh: head = fh.read(300)
        m = re.search(r"판례일련번호: '?(\d+)", head)
        if m and m.group(1) in want: found[m.group(1)] = fp
for p, fp in found.items():
    s = open(fp, encoding="utf-8").read()
    m = re.search(r"^## 판례내용\n(.*)", s, re.S | re.M)
    b = m.group(1).strip() if m else ""
    a = dpids[p]["판례내용"]; h = hfb[p]
    ns = lambda x: re.sub(r"\s", "", x)
    c["pk==dp(nonspace)"] += ns(b) == ns(a); c["pk==hf(nonspace)"] += ns(b) == ns(h)
    sp = lambda x: len(re.findall(r"\s", x))
    c["pk_spaces>dp"] += sp(b) > sp(a); c["pk_spaces<hf"] += sp(b) < sp(h); c["pk_spaces==dp"] += sp(b) == sp(a)
print("n", len(found), c)
# show an example of glued words: diff tokens
for p in list(found)[:40]:
    a = dpids[p]["판례내용"]; h = hfb[p]
    ta = set(a.split()); th = set(h.split())
    g = [w for w in ta - th if len(w) > 8][:3]
    if g: print("glued example", p, g); break
