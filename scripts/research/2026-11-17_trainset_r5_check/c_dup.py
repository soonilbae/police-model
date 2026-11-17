"""C: 019 중복 표시 문서의 독립 재계산 — 대표가 019 밖인 문서 수, 산출 T5·T8·T4 와의 대조."""
import sys, glob, json
from collections import Counter
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *

R = "/tmp/ts5r5/root/output/"
clean = zjson(R + "prep/aihub-019-clean/1348dd71beb3/documents/shard_000000.jsonl.zst")
own = {d["id"] for d in clean}
excl = {d["id"]: d["labels"]["exclude_reason"] for d in clean if d["labels"].get("exclude_reason")}
print("019 정제 문서", len(own), "exclude_reason 있는 문서", len(excl), Counter(excl.values()))
dupdocs = {}
nmarks = 0
other_why = Counter()
for p in sorted(glob.glob(R + "prep/clean-marks/9cb2b5758314/marks/shard_*.jsonl.zst")):
    for m in zjson(p):
        nmarks += 1
        if m.get("unit") == "doc" and m["id"] in own:
            d = m.get("dup")
            if d:
                dupdocs[m["id"]] = d
            other_why[(bool(d), bool(m.get("eval")), bool(m.get("hygiene")), tuple(m.get("flags") or ()))] += 1
print("표시 행", nmarks, "019 문서 중복 표시", len(dupdocs), "표시 조합", dict(other_why))
rep_in = {k for k, v in dupdocs.items() if v["rep_id"] in own}
rep_out = {k for k, v in dupdocs.items() if v["rep_id"] not in own}
print("대표가 019 안", len(rep_in), "밖", len(rep_out), "of_reserved", Counter(v["of_reserved"] for v in dupdocs.values()), "kind", Counter(v["kind"] for v in dupdocs.values()))
print("대표 밖 접두", Counter(dupdocs[k]["rep_id"].split(":")[0] for k in rep_out))
# 중복 문서 중 다른 빠짐(exclude_reason) 종류
print("중복 문서의 exclude_reason", Counter(excl.get(k) for k in dupdocs))
# 산출 레코드
SFT = R + "trainset/aihub-019-trainset-sft/64b04fdd63d9/records/"
RL = R + "trainset/aihub-019-trainset-rl/fc2e35f6b129/records/"
sft = [r for p in sorted(glob.glob(SFT + "*.zst")) for r in zjson(p)]
rl = [r for p in sorted(glob.glob(RL + "*.zst")) for r in zjson(p)]
print("SFT", len(sft), Counter(r["task_name"] for r in sft), "RL", len(rl), Counter(r["task_name"] for r in rl))
for name, rs in (("sft", sft), ("rl", rl)):
    c = Counter()
    for r in rs:
        did = r["meta"]["source_doc_id"]
        c[(r["task_name"], "대표밖중복" if did in rep_out else "대표안중복" if did in rep_in else "일반")] += 1
    print(name, dict(c))
# 중복 문서 중 T4 가 산출에 들어온 것
t4 = [r for r in sft if r["task_name"] == "disposition_labels" and r["meta"]["source_doc_id"] in dupdocs]
print("T4 SFT 중 중복 문서 기록 수", len(t4))
# 평가 겹침·보존 흔적: 산출 중복 재사용 레코드의 문서 표시
evdocs = set()
for p in sorted(glob.glob(R + "prep/clean-marks/9cb2b5758314/marks/shard_*.jsonl.zst")):
    for m in zjson(p):
        if m.get("unit") == "doc" and m["id"] in own and (m.get("eval") or m.get("hygiene") or m.get("flags")):
            evdocs.add(m["id"])
print("019 문서 중 eval/hygiene/flags 표시", len(evdocs))
reused = [r for r in sft if r["task_name"] != "disposition_labels" and r["meta"]["source_doc_id"] in rep_out]
print("재사용(중복·대표밖) T5·T8 SFT 레코드", Counter(r["task_name"] for r in reused), "그중 eval/hygiene 표시 문서", sum(1 for r in reused if r["meta"]["source_doc_id"] in evdocs))
json.dump({"rep_out": sorted(rep_out), "rep_in": sorted(rep_in)}, open("/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check/out/c_dupdocs.json", "w"))

allout = [r for r in sft + rl if r["meta"]["source_doc_id"] in evdocs]
print("전체 산출 중 eval/hygiene 표시 문서 기록", len(allout), Counter(r["task_name"] for r in allout))

print("대표가 019 안인 중복 표시 중 자기 자신이 대표", sum(1 for k in rep_in if dupdocs[k]["rep_id"] == k), "/", len(rep_in))
