import sys, glob, json
from collections import Counter
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
R = "/tmp/ts5r5/root/output/"
clean = zjson(R + "prep/aihub-019-clean/1348dd71beb3/documents/shard_000000.jsonl.zst")
own = {d["id"] for d in clean}
ev = {}
for p in sorted(glob.glob(R + "prep/clean-marks/9cb2b5758314/marks/shard_*.jsonl.zst")):
    for m in zjson(p):
        if m.get("unit") == "doc" and m["id"] in own and m.get("eval"):
            ev[m["id"]] = m["eval"]
print(len(ev), Counter(json.dumps(v, ensure_ascii=False, sort_keys=True)[:160] for v in ev.values()).most_common(5))
sft = [r for p in sorted(glob.glob(R + "trainset/aihub-019-trainset-sft/64b04fdd63d9/records/*.zst")) for r in zjson(p)]
out = [r for r in sft if r["meta"]["source_doc_id"] in ev]
print(Counter(r["task_name"] for r in out))
for r in out[:3]:
    print(r["id"], json.dumps(ev[r["meta"]["source_doc_id"]], ensure_ascii=False)[:300])

print("산출 기록의 eval 종류", Counter(ev[r["meta"]["source_doc_id"]]["kind"] for r in out), "문서 eval 종류", Counter(v["kind"] for v in ev.values()))
