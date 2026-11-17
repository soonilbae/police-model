import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
def norm(s): return re.sub(r"\s+", "", s)
want = sys.argv[1:]
k = {"head": 0, "dispo": 0, "juman": 0}
for r in recs("sft"):
    if not r["id"].startswith("disposition_labels:"): continue
    q = r["meta"]["qa_ref"]["qa_id"]
    pr = r["messages"][0]["content"]
    i = pr.index("\n라벨: "); j = pr.index("\n", i + 1)
    body = pr[j + 1:]
    nb = norm(body)
    if "dispo" in want and k["dispo"] < 5:
        sents = [s for s in inp[q]["metadata"]["src"]["disposalcontent"] if len(norm(s)) >= 20]
        for s in sents:
            if norm(s) in nb:
                k["dispo"] += 1
                pos = nb.index(norm(s))
                print("DISPO", q[-24:], "sent:", s.strip()[:80], "| body pos", pos, "of", len(nb), "| first-line:", body.strip()[:40].replace("\n", "|"))
                print("   ctx:", body[max(0, body.find(s.strip()[:15]) - 100): body.find(s.strip()[:15]) + 60].replace("\n", "|"))
                break
    if "head" in want and k["head"] < 5 and re.search(r"(법원|지원)\s*\d{4}\.\s*\d+\.\s*\d+\.\s*선고.*판결", body[:600]):
        k["head"] += 1
        print("HEAD", q[-24:], body[:350].replace("\n", "|"))
    if "juman" in want and k["juman"] < 3 and any(re.fullmatch(r"\s*주\s*문\s*", l) for l in body.split("\n")):
        k["juman"] += 1
        ls = body.split("\n")
        idx = [n for n, l in enumerate(ls) if re.fullmatch(r"\s*주\s*문\s*", l)][0]
        print("JUMAN", q[-24:], "line", idx, "/", len(ls), "|", " | ".join(l[:50] for l in ls[max(0, idx - 2): idx + 3]), "|| first:", ls[0][:30])
