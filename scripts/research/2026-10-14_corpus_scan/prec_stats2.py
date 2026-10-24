import json, sys, re, collections, os
base = sys.argv[1]
F = ["사건명","사건번호","선고일자","선고","법원명","판결유형","판시사항","판결요지","참조조문","참조판례","판례내용"]
nullc = collections.Counter(); srcbody = collections.defaultdict(lambda: [0, 0, 0]);
date_samples = collections.Counter()
crim_names = collections.Counter(); stub = collections.Counter(); anon = 0; rrn = 0
lawref = collections.Counter()
samples = {}
arts = re.compile(r"([가-힣A-Za-z·ㆍ\s]{1,40}?(?:법|령|규칙))\s*제(\d+)조")
for line in open(os.path.join(base, "precedents.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    s = r["데이터출처명"]
    for k in F:
        if (r.get(k) or "").strip() == "null": nullc[(s, k)] += 1
    b = r.get("판례내용") or ""
    sb = srcbody[s]; sb[0] += 1; sb[1] += len(b); sb[2] += (len(b) < 300)
    if len(date_samples) < 50: date_samples[(s, r["선고일자"][:6])] += 1
    if r.get("사건종류명") == "형사":
        nm = re.split(r"[·,ㆍ]", r.get("사건명") or "")[0].strip()
        crim_names[nm] += 1
        for m in arts.finditer(r.get("참조조문") or ""):
            lawref[m.group(1).strip().split()[-1]] += 1
    if "○○○" in b or "OOO" in b or re.search(r"[가-힣]○○", b): anon += 1
    if re.search(r"\d{6}-[1-4]\d{6}", b): rrn += 1
    if len(b) < 300 and len(stub) < 5: stub[(s, b[:150])] += 1
    key = (s, r.get("사건종류명"))
    if key not in samples and r.get("판시사항") and r.get("판결요지"):
        samples[key] = r
print("null literal", sorted(nullc.items(), key=lambda x: -x[1])[:20])
for s, v in srcbody.items(): print("src", s, "n", v[0], "bodychars", v[1], "avg", v[1] // v[0], "lt300", v[2])
print("date samples", date_samples.most_common(10))
print("crim 사건명 top", crim_names.most_common(40))
print("crim 참조조문 laws top", lawref.most_common(30))
print("anon markers", anon, "rrn-like", rrn)
print("stubs", list(stub))
for k, r in list(samples.items())[:4]:
    print("SAMPLE", k, r["사건번호"], r["선고일자"], r["법원명"], r["사건명"][:40])
    for f in ("판시사항", "판결요지", "참조조문", "참조판례", "판례내용"):
        print("  ", f, ":", (r.get(f) or "")[:200].replace("\n", " / "))
