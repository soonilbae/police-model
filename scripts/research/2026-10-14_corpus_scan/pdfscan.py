import sys, os, re, zlib, random, statistics as st
root=sys.argv[1]; nsample=int(sys.argv[2])
files={}
for src in ("kci","doaj"):
    L=[]
    for dp,_,fs in os.walk(os.path.join(root,src)):
        for f in fs:
            if f.endswith(".pdf"): L.append(os.path.join(dp,f))
    files[src]=L
    sz=sorted(os.path.getsize(p) for p in L)
    q=lambda x: sz[int(x*(len(sz)-1))]/1e6
    print(src, len(L), "total GB %.1f"%(sum(sz)/1e9), "p10 %.2f p50 %.2f p90 %.2f p99 %.2f max %.1f MB"%(q(.1),q(.5),q(.9),q(.99),q(1)))
STREAM=re.compile(rb"stream\r?\n(.*?)endstream", re.S)
def scan(p):
    b=open(p,"rb").read()
    blobs=[b]
    for m in STREAM.finditer(b):
        s=m.group(1)
        if len(s)>3_000_000: continue
        try: blobs.append(zlib.decompress(s))
        except Exception: pass
    pages=fonts=imgs=tounicode=textops=0
    for x in blobs:
        pages+=len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])",x))
        fonts+=len(re.findall(rb"/Type\s*/Font\b",x))
        imgs+=len(re.findall(rb"/Subtype\s*/Image\b",x))
        tounicode+=len(re.findall(rb"/ToUnicode\b",x))
        textops+=len(re.findall(rb"\bBT\b",x))
    prod=re.search(rb"/Producer\s*\((.{0,60}?)\)",b)
    return pages,fonts,imgs,tounicode,textops,(prod.group(1)[:40] if prod else b"")
random.seed(7)
for src in files:
    smp=random.sample(files[src], nsample)
    pg=[];notext=0;notu=0;prods={}
    for p in smp:
        pages,fonts,imgs,tu,bt,prod=scan(p)
        pg.append(pages)
        if bt==0 or fonts==0: notext+=1
        if tu==0: notu+=1
        k=prod.decode('latin1')[:20]; prods[k]=prods.get(k,0)+1
        if bt==0 or fonts==0: print("  NOTEXT?",p,pages,fonts,imgs)
    pg2=[x for x in pg if x>0]
    print(src,"sample",nsample,"pages mean %.1f median %s zero-detect %d"%(st.mean(pg2),st.median(pg2),len(pg)-len(pg2)),"no-text-layer",notext,"no-ToUnicode",notu)
    print("  producers",sorted(prods.items(),key=lambda x:-x[1])[:8])
