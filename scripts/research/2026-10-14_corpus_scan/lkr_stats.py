import sys, os, re, collections, json
root = sys.argv[1]; sc = sys.argv[2]; data = sys.argv[3]
kind = collections.Counter(); status = collections.Counter(); field = collections.Counter(); ch = 0; n = 0
ids = {}; fmkeys = collections.Counter(); bodych = 0; html = 0; byname = {}
heads = collections.Counter()
for dp, dn, fn in os.walk(os.path.join(root, "kr")):
    for f in fn:
        if not f.endswith(".md"): continue
        p = os.path.join(dp, f); s = open(p, encoding="utf-8").read(); n += 1
        end = s.find("\n---", 3); fm = {}
        for l in s[3:end].splitlines():
            if ":" in l and not l.startswith(" "):
                k, v = l.split(":", 1); fm[k.strip()] = v.strip().strip("'\""); fmkeys[k.strip()] += 1
        body = s[end + 4:]
        ch += len(s); bodych += len(body)
        for m in re.finditer(r"^(#+) ", body, re.M): heads[m.group(1)] += 1
        if re.search(r"</?(span|div|br|img|table)\b", body): html += 1
        kind[fm.get("법령구분")] += 1; status[fm.get("상태")] += 1; field[fm.get("법령분야")] += 1
        ids[fm.get("법령ID")] = (fm.get("법령MST"), fm.get("제목"), fm.get("시행일자"), len(body), os.path.relpath(p, root))
        byname[fm.get("제목")] = len(body)
print("files", n, "chars", ch, "body", bodych, "html files", html)
print("fm keys", fmkeys.most_common())
print("kind", kind.most_common()); print("status", status.most_common()); print("field", field.most_common(20))
print("heading levels", heads)
law = {}
for l in open(os.path.join(sc, "law_keys.tsv"), encoding="utf-8"):
    a = l.rstrip("\n").split("\t"); law[a[0]] = a
L = set(law); K = set(ids) - {None}
print("data ids", len(L), "lkr ids", len(K), "inter", len(L & K), "data-only", len(L - K), "lkr-only", len(K - L))
same_mst = sum(1 for i in L & K if law[i][1] == ids[i][0])
print("same MST among inter", same_mst)
do = list(L - K)[:8]; print("data-only examples", [(law[i][2], law[i][3]) for i in do])
print("data-only kinds", collections.Counter(law[i][3] for i in L - K).most_common(10))
ko = list(K - L)[:5]; print("lkr-only ex", [ids[i][1:3] for i in ko])
diffmst = [(law[i][2], law[i][1], ids[i][0], law[i][4], ids[i][2]) for i in L & K if law[i][1] != ids[i][0]][:6]
print("diff MST ex", diffmst)
for nm in ["형법", "형사소송법", "경찰관 직무집행법", "도로교통법"]:
    i = [k for k in law if law[k][2] == nm]
    if i: print(nm, "data 조문chars", law[i[0]][6], "lkr body", ids.get(i[0], (0, 0, 0, 0))[3])
