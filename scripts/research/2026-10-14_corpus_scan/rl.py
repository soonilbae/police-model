import json, sys, re, collections
c = collections.Counter(); ct = collections.Counter(); ju = collections.Counter()
for l in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(l); p = r.get("판시사항") or ""; t = r.get("사건종류명")
    k = len(re.findall(r"\((적극|소극)\)", p))
    if k: c["recs"] += 1; c["items"] += k; ct[t] += k
    b = r.get("판례내용") or ""
    m = re.search(r"【주\s*문】\s*(.{0,80})", b, re.S)
    if m and t == "형사":
        s = m.group(1)
        lab = "상고기각" if "상고를 기각" in s else "파기" if "파기" in s else "무죄" if "무죄" in s else "항소기각" if "항소를 기각" in s else "징역/벌금" if re.search(r"징역|벌금|금고", s) else "other"
        ju[lab] += 1
print("적극/소극 tagged", dict(c), ct.most_common(6))
print("형사 주문 label", ju.most_common())
