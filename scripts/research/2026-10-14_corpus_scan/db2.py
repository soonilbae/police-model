import sqlite3, sys, json
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
for src in ("kci","doaj"):
    for r in db.execute("select id,meta,domains,score,journal from records where source=? and selected=1 limit 2",(src,)):
        m=json.loads(r[1]); print(r[0], r[2], r[3], r[4]); print({k:(v[:150] if isinstance(v,str) else v) for k,v in m.items()})
print(db.execute("select source,count(*) from records where selected=1 and ft_status is null group by 1").fetchall())
print(db.execute("select ft_error,count(*) from records where ft_status in ('not_pdf','error') group by 1 order by 2 desc limit 10").fetchall())
