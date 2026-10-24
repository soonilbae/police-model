import sys, json, re, os
data, lkr = sys.argv[1:3]
names = {"형법": "kr/형법/법률.md", "경찰관 직무집행법": "kr/경찰관직무집행법/법률.md", "형사소송법": "kr/형사소송법/법률.md"}
for line in open(os.path.join(data, "laws.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    if r["법령명"] not in names: continue
    md = open(os.path.join(lkr, names[r["법령명"]]), encoding="utf-8").read()
    md = md[md.find("\n---", 3) + 4:]
    a = "".join(x["text"] for x in r["조문"]); b_ = "".join(x["text"] for x in r["부칙"]); t = "".join(x["text"] for x in r["별표"])
    ns = lambda x: re.sub(r"[\s#*\\]", "", x)
    mdn = ns(md)
    print(r["법령명"], "data조문 ns", len(ns(a)), "부칙", len(ns(b_)), "별표", len(ns(t)), "md ns", len(mdn), "md has 부칙?", "부칙" in md, md.count("##### 제"))
    # sample article present in md?
    miss = 0
    for x in r["조문"]:
        if x["조문여부"] != "조문": continue
        k = ns(x["text"])[10:60]
        if k and k not in mdn: miss += 1
    print("  data articles not found in md:", miss, "of", sum(1 for x in r["조문"] if x["조문여부"]=="조문"))
    # find md-only content: 
    idx = md.find("## 부칙"); print("  md 부칙 heading pos", idx, md[-300:].replace("\n"," | ")[:300])
