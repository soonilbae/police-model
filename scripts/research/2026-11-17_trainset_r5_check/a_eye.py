import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
sft = zjson(OUT + "/law-trainset-sft/554f061ae019/records/shard_000000.jsonl.zst")
seen = {}
for r in sft:
    rid, t, sds = r["id"].rsplit(":", 3)[1:]
    a = r["messages"][1]["content"]
    ex = "그다음 날인" in a
    seen.setdefault(rid, {}).setdefault(ex, r)
for rid, d in seen.items():
    for ex in (False, True):
        r = d.get(ex)
        if not r:
            continue
        u = r["messages"][0]["content"].split("\n\n참고 조문")[0]
        a = r["messages"][1]["content"].split("\n")
        print(f"[{rid} 연장={ex}] {u}\n   " + "\n   ".join(a[1:-2]) + "\n   " + a[-1])
