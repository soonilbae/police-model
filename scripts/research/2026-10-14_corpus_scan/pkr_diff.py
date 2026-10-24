import sys, os, json, re, random, difflib
root, dp = sys.argv[1:3]
dpids = {}
for line in open(os.path.join(dp, "precedents.jsonl"), encoding="utf-8"):
    r = json.loads(line); dpids[r["판례일련번호"]] = r
fl = []
for dpath, dn, fn in os.walk(root):
    if ".git" in dpath: continue
    fl += [os.path.join(dpath, f) for f in fn if f.endswith(".md") and f != "README.md"]
random.seed(3); n = 0; shown = 0; lens = []
for fp in random.sample(fl, 600):
    s = open(fp, encoding="utf-8").read()
    m = re.search(r"판례일련번호: '?(\d+)", s); p = m.group(1)
    if p not in dpids: continue
    b = re.search(r"^## 판례내용\n(.*)", s, re.S | re.M); b = b.group(1).strip() if b else ""
    a = dpids[p]["판례내용"]
    ns = lambda x: re.sub(r"\s", "", x)
    if ns(a) != ns(b):
        n += 1; lens.append((len(ns(a)), len(ns(b))))
        if shown < 3:
            sm = difflib.SequenceMatcher(None, ns(a), ns(b), autojunk=False)
            for op in sm.get_opcodes():
                if op[0] != "equal":
                    print(p, op[0], repr(ns(a)[op[1]:op[2]][:60]), "->", repr(ns(b)[op[3]:op[4]][:60])); shown += 1; break
print("diff", n, lens[:10])
