import sqlite3, sys, json, re
from collections import Counter, defaultdict
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
H=re.compile(r"[가-힣]")
def hr(s):
    if not s: return 0
    return len(H.findall(s))/max(1,len(s))
stats=defaultdict(Counter)
dom=defaultdict(Counter); domprim=defaultdict(Counter); nlab=defaultdict(Counter)
cat=Counter(); jr=Counter(); dup=Counter()
for rid,src,sel,oa,ft,meta,doms,score,tier in db.execute("select id,source,selected,open_access,ft_status,meta,domains,score,journal_tier from records where deleted=0"):
    m=json.loads(meta)
    a=m.get("abstract") or ""; ae=m.get("abstract_en") or ""
    k=(src,sel)
    s=stats[k]; s["n"]+=1
    # KCI 'abstract' Korean, abstract_en English; DOAJ abstract mostly english
    ko_ch=en_ch=0
    for t in (a,ae):
        if not t: continue
        if hr(t)>0.3: ko_ch+=len(t)
        else: en_ch+=len(t)
    if a or ae: s["has_abs"]+=1
    if ko_ch: s["has_ko_abs"]+=1
    if en_ch: s["has_en_abs"]+=1
    s["ko_chars"]+=ko_ch; s["en_chars"]+=en_ch
    if m.get("keywords"): s["has_kw"]+=1
    if m.get("title_en") and m.get("title") and m["title"]!=m["title_en"]: s["has_title_pair"]+=1
    if sel:
        d=json.loads(doms or "{}")
        tag=(src, "oa" if oa else "nonoa")
        nlab[src][len(d)]+=1
        for kk in d: dom[src][kk]+=1
        if d: domprim[src][max(d,key=d.get)]+=1
        else: domprim[src]["(none)"]+=1
        cat[(src,m.get("category",""))]+=1
        jr[(src,m.get("journal",""))]+=1
        if ft=="ok":
            s["pdf_ok"]+=1; s["pdf_ok_ko_chars"]+=ko_ch; s["pdf_ok_en_chars"]+=en_ch
            for kk in d: dom[src+"_pdf"][kk]+=1
            if d: domprim[src+"_pdf"][max(d,key=d.get)]+=1
        t=re.sub(r"\W+","",(m.get("title") or "").lower())
        dup[(t,m.get("year"))]+=1
for k,v in sorted(stats.items()): print(k, dict(v))
for k in dom: print("DOM",k, dom[k].most_common())
for k in domprim: print("PRIM",k, domprim[k].most_common())
for k in nlab: print("NLAB",k, sorted(nlab[k].items()))
print("CAT", cat.most_common(40))
print("JOUR", jr.most_common(60))
print("dup titles among selected", sum(v-1 for v in dup.values() if v>1))
