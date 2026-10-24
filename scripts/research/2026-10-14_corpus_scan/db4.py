import sqlite3, sys, json, random
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
random.seed(1)
bands=[("kci",6,10),("kci",10,20),("kci",20,100),("doaj",6,10),("doaj",10,20),("doaj",20,1000)]
for src,lo,hi in bands:
    rows=db.execute("select title,journal,score,domains,json_extract(meta,'$.category') from records where source=? and selected=1 and journal_tier!='core' and score>=? and score<? order by random() limit 15",(src,lo,hi)).fetchall()
    print("=== ",src,lo,hi)
    for r in rows: print(" ",r[2],r[0][:80],"|",r[1][:30],"|",r[4],"|",r[3][:60])
print("=== kci core no-label")
for r in db.execute("select title,journal from records where source='kci' and selected=1 and domains='{}' order by random() limit 10"): print(" ",r)
print("=== kci 3-6 borderline")
for r in db.execute("select score,title,journal from records where source='kci' and selected=0 and score>=4.5 and score<6 order by random() limit 12"): print(" ",r)
