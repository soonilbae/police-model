import sys, glob, json
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
R = "/tmp/ts5r5/root/output/"
rep_out = set(json.load(open("/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check/out/c_dupdocs.json"))["rep_out"])
sft = [r for p in sorted(glob.glob(R + "trainset/aihub-019-trainset-sft/64b04fdd63d9/records/*.zst")) for r in zjson(p)]
for t in ("charge_names", "reference_articles"):
    xs = [r for r in sft if r["task_name"] == t and r["meta"]["source_doc_id"] in rep_out]
    for r in xs[:2]:
        print("──", r["id"], r["meta"]["context"], r["meta"].get("task"))
        print("USER:", r["messages"][0]["content"][:700].replace("\n", "⏎"))
        print("ASSIST:", r["messages"][1]["content"][:300])
