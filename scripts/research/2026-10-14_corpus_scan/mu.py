import sys, os, gzip, json, re, statistics as st
from collections import Counter
mdir, tdir = sys.argv[1], sys.argv[2]
types=Counter(); rows=[]
for f in sorted(os.listdir(mdir)):
    d=json.load(gzip.open(os.path.join(mdir,f)))
    pages=d.get("pages",[])
    for p in pages:
        for b in p.get("blocks",[]): types[b.get("type")]+=1
    name=f.replace(".json.gz",".md")
    tp=os.path.join(tdir,name)
    t=open(tp).read() if os.path.exists(tp) else ""
    rows.append((name,len(pages),len(t),t.count("<table"),t.count("$$"),len(re.findall(r"\$[^$\n]{1,80}\$",t)),bool(re.search(r"(?im)^#*\s*references\s*$",t)),len(re.findall(r"(?m)^#",t)), t.count("![")))
print("top keys", list(d.keys())[:20]); print("page keys", list(pages[0].keys())[:20] if pages else None)
print("block types", types.most_common())
pp=[r[2]/r[1] for r in rows if r[1]]
print("n",len(rows),"pages tot",sum(r[1] for r in rows),"chars tot",sum(r[2] for r in rows),"chars/page mean %.0f median %.0f"%(st.mean(pp),st.median(pp)),"chars/paper median",st.median(r[2] for r in rows))
print("with tables",sum(r[3]>0 for r in rows),"tables",sum(r[3] for r in rows),"display math",sum(r[4]>0 for r in rows),"inline math docs",sum(r[5]>0 for r in rows),"refs heading left",sum(r[6] for r in rows),"img refs",sum(r[8] for r in rows))
for r in rows[:60]: print(r)
