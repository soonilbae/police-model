import sys, os, re, collections, json
from concurrent.futures import ProcessPoolExecutor
def parse(p):
    s = open(p, encoding="utf-8").read()
    fm = {}
    if s.startswith("---"):
        end = s.find("\n---", 3)
        for l in s[3:end].splitlines():
            if ":" in l and not l.startswith(" "):
                k, v = l.split(":", 1); fm[k.strip()] = v.strip().strip("'\"")
        body = s[end + 4:]
    else:
        body = s
    secs = {}
    for m in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", body, re.S | re.M):
        secs[m.group(1).strip()] = len(m.group(2).strip())
    return p, fm, secs, len(s), len(body), ("<" in body and re.search(r"</?(span|div|br|p|img|font)\b", body) is not None)
def main():
    root = sys.argv[1]; dp = sys.argv[2]; out = sys.argv[3]
    files = []
    for dp_, dn, fn in os.walk(root):
        if ".git" in dp_: continue
        for f in fn:
            if f.endswith(".md") and f != "README.md": files.append(os.path.join(dp_, f))
    print("files", len(files))
    dirc = collections.Counter(); seccnt = collections.Counter(); secch = collections.Counter(); totch = 0; html = 0
    pids = {}; years = collections.Counter(); bodych = 0
    with ProcessPoolExecutor(32) as ex:
        for p, fm, secs, L, BL, h in ex.map(parse, files, chunksize=500):
            rel = os.path.relpath(p, root).split(os.sep)
            dirc[(rel[0], rel[1])] += 1
            totch += L; bodych += BL; html += bool(h)
            for k, v in secs.items():
                seccnt[k] += 1 if v else 0; secch[k] += v
            pids[fm.get("판례일련번호")] = (rel[0], rel[1], fm.get("사건번호", ""), fm.get("법원명", ""), fm.get("선고일자", ""))
            years[(fm.get("선고일자") or "????")[:4]] += 1
    print("dir", sorted(dirc.items(), key=lambda x: -x[1]))
    print("sections nonempty", seccnt.most_common(15))
    print("section chars", secch.most_common(15))
    print("total file chars", totch, "body chars", bodych, "html-ish files", html)
    ys = sorted(y for y in years if y.isdigit())
    print("year range", ys[:3], ys[-3:], "missing", years.get("????", 0))
    dpids = {}
    for line in open(os.path.join(dp, "precedents.jsonl"), encoding="utf-8"):
        r = json.loads(line); dpids[r["판례일련번호"]] = r["데이터출처명"]
    man = {}
    for line in open(os.path.join(dp, "manifest.jsonl"), encoding="utf-8"):
        r = json.loads(line); man[r["판례일련번호"]] = r["데이터출처명"]
    P = set(pids) - {None}
    print("pkr pids", len(P), "∩dp", len(P & dpids.keys()), "pkr-only", len(P - dpids.keys()), "dp-only", len(dpids.keys() - P))
    po = P - dpids.keys()
    print("pkr-only in manifest", collections.Counter(man.get(x, "NOT_IN_MANIFEST") for x in po).most_common())
    print("dp-only by src", collections.Counter(dpids[x] for x in dpids.keys() - P).most_common())
    print("manifest src", collections.Counter(man.values()).most_common())
    json.dump({k: v for k, v in pids.items() if k}, open(os.path.join(out, "pkr_keys.json"), "w"), ensure_ascii=False)
if __name__=='__main__':
    main()
