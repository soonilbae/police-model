import sys, os, glob, re, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src")
from common import *
from collections import Counter
from pmodel_trainset import disposal as DP
REASON = re.compile(r"(이유\s*없|받아들일\s*수\s*없|정당하|타당하|인정되지|인정할|부당하|따라서|그렇다면|살피건대|판단된다|보인다|것이다\.?$|하였다\.?$|있다\.?$|없다\.?$)")
c = Counter(); samples = []; sh = []
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        s = r["metadata"]["src"]
        labs, miss = DP.labels_of(s.get("disposalcontent"))
        if not miss: continue
        f = str(s["caseField"])
        c["rec_" + f] += 1
        for m in miss:
            kind = "reason" if (REASON.search(m) and len(m) > 40) else ("long" if len(m) > 120 else "short")
            c["sent_" + kind] += 1
            if kind == "short": sh.append((r["id"], m.strip()[:110]))
        samples.append((r["id"], f, [m.strip()[:90] for m in miss][:2]))
print(dict(c))
samples.sort(key=lambda x: hashlib.sha256(("um:" + x[0]).encode()).hexdigest())
for x in samples[:18]: print(x)
print("--- 짧은 미매핑 문장 상위")
cc = Counter(re.sub(r"\d+|[0-9,]+", "#", m)[:50] for _, m in sh)
print(cc.most_common(25))
