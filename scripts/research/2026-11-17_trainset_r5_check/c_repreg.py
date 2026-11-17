import sys, glob, json
from collections import Counter
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
R = "/tmp/ts5r5/root/output/"
rep = {}
own = {d["id"] for d in zjson(R + "prep/aihub-019-clean/1348dd71beb3/documents/shard_000000.jsonl.zst")}
for p in sorted(glob.glob(R + "prep/clean-marks/9cb2b5758314/marks/shard_*.jsonl.zst")):
    for m in zjson(p):
        if m.get("unit") == "doc" and m["id"] in own and m.get("dup") and m["dup"]["rep_id"] != m["id"]:
            rep[m["id"]] = m["dup"]["rep_id"]
print("대표 밖 중복 문서", len(rep), "대표 서로 다른 수", len(set(rep.values())))
for regname in ("id-registry-study-v0/8b1408a33847", "id-registry-v01/a2c512702d56"):
    us = [u for p in sorted(glob.glob(R + "pbench/" + regname + "/units/*.zst")) for u in zjson(p)]
    docs = {u["doc_id"] for u in us if u["kind"] == "doc"}
    docs2 = {u["doc_id"] for u in us}
    reasons = Counter(u["reason"] for u in us)
    print(regname, "문서 단위", len(docs), "전체 doc_id", len(docs2), reasons)
    hit = [d for d, r in rep.items() if r in docs2 or r in docs]
    print("  대표가 보존 목록에 있는 중복 문서 수", len(hit))
    # 대표 문서가 판례일 때 prec:ID → group:ID
    groups = {u["group_id"] for u in us if u.get("group_id")}
    hitg = [d for d, r in rep.items() if r.startswith("prec:") and ("group:" + r.split(":", 1)[1]) in groups]
    print("  대표 prec 의 group 이 보존 group 에 있는 중복 문서 수", len(hitg))
