import sys, glob, os, re, collections, json
import pyarrow.parquet as pq
d = sys.argv[1]; dp = sys.argv[2]; out = sys.argv[3]
files = sorted(glob.glob(os.path.join(d, "data", "*.parquet")))
t = pq.ParquetFile(files[0]).schema_arrow
print("schema", t)
import pandas as pd
df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
print("rows", len(df))
for c in df.columns:
    s = df[c]
    nn = s.notna() & (s.astype(str).str.strip() != "")
    ch = s[nn].astype(str).str.len().sum() if s.dtype == object else 0
    print(f"  {c}: nonempty={nn.sum()} chars={ch}")
print(df["데이터출처명"].value_counts().to_dict())
print(df["사건종류명"].value_counts().to_dict())
lvl = df["법원명"].fillna("").map(lambda x: "대법원" if x == "대법원" else ("미상" if not x else "하급심"))
print(pd.crosstab(lvl, df["사건종류명"]).to_dict())
y = df["선고일자"].fillna(0).astype("int64").astype(str).str[:4]
print("year min/max (non0)", y[y != "0"].min(), y[y != "0"].max(), "zero", (y == "0").sum())
print("empty 전문", (df["전문"].fillna("").str.len() == 0).sum())
# compare with data_prec
dpk = {}
for line in open(os.path.join(dp, "precedents.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    dpk[int(r["판례일련번호"])] = (len(r["판례내용"] or ""), r["판례내용"] or "", r["선고일자"])
ids = set(df["판례정보일련번호"].astype(int))
print("hf ids", len(ids), "dp ids", len(dpk), "inter", len(ids & dpk.keys()), "hf-only", len(ids - dpk.keys()), "dp-only", len(dpk.keys() - ids))
rem = pd.read_csv(os.path.join(d, "removed_ids.csv"))
remids = set(rem["판례정보일련번호"].astype(int))
print("removed reasons", rem["사유"].value_counts().to_dict(), "removed∩dp", len(remids & dpk.keys()))
dponly = dpk.keys() - ids
print("dp-only not in removed", len(dponly - remids))
# space-glue diff: compare body lengths and whitespace counts
diffs = collections.Counter(); glued = 0; ex = []
sub = df.sample(3000, random_state=0)
for pid, body in zip(sub["판례정보일련번호"].astype(int), sub["전문"].fillna("")):
    if pid not in dpk: continue
    a = dpk[pid][1]
    na = re.sub(r"\s", "", a); nb = re.sub(r"\s", "", body)
    same = na == nb
    diffs["nonspace_same" if same else "nonspace_diff"] += 1
    sa = len(re.findall(r"\s", a)); sb = len(re.findall(r"\s", body))
    if sb > sa: diffs["hf_more_spaces"] += 1; glued += sb - sa
    if not same and len(ex) < 2: ex.append((pid, len(a), len(body)))
print("hf vs dp body compare (n=3000 sample)", diffs, "extra spaces total", glued, ex)
pd.DataFrame({"pid": df["판례정보일련번호"].astype(int), "court": df["법원명"].fillna(""), "caseno": df["사건번호"].fillna("").str.replace(r"\s", "", regex=True), "date": df["선고일자"].fillna(0).astype("int64").astype(str)}).to_csv(os.path.join(out, "hf_keys.tsv"), sep="\t", index=False)
