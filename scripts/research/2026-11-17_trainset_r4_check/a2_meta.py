import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
seen = set()
for r in recs("sft"):
    t = r["id"].split(":")[0]
    if t in seen: continue
    seen.add(t)
    m = dict(r["meta"])
    print(t, "id=", r["id"])
    print(" keys:", list(r.keys()))
    print(" meta:", json.dumps(m, ensure_ascii=False)[:1800])
    print(" msgs:", [(x["role"], len(x["content"])) for x in r["messages"]])
    print(" ans:", r["messages"][-1]["content"][:300])
    print(" prompt-head:", r["messages"][0]["content"][:200].replace("\n", "|"))
    print(" prompt-tail:", r["messages"][0]["content"][-200:].replace("\n", "|"))
