import sys, glob
from collections import Counter
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-abfc9a068ba16c88b/scripts/research/2026-11-17_trainset_r5_check")
from lib import *
R = "/tmp/ts5r5/root/output/"
sft = [r for p in sorted(glob.glob(R + "trainset/aihub-019-trainset-sft/64b04fdd63d9/records/*.zst")) for r in zjson(p)]
rl = [r for p in sorted(glob.glob(R + "trainset/aihub-019-trainset-rl/fc2e35f6b129/records/*.zst")) for r in zjson(p)]
us = [u for p in sorted(glob.glob(R + "pbench/id-registry-v01/a2c512702d56/units/*.zst")) for u in zjson(p)]
u19 = [u for u in us if "aihub_019" in str(u.get("source")) or "aihub_019" in str(u.get("doc_id")) or "aihub_019" in str(u.get("unit_id"))]
print("registry 단위 중 019", len(u19), Counter((u["kind"], u["reason"]) for u in u19))
docs = {u["doc_id"] for u in u19 if u.get("doc_id")}
unit_ids = {u["unit_id"] for u in u19}
groups = {u["group_id"] for u in u19 if u.get("group_id")}
hit_doc = [r for r in sft + rl if r["meta"]["source_doc_id"] in docs]
hit_rec = [r for r in sft + rl if ("record:" + (r["meta"].get("qa_ref") or {}).get("qa_id", "")) in unit_ids or ("record:" + r["id"]) in unit_ids]
hit_grp = [r for r in sft + rl if r["meta"].get("group_id") in groups]
print("산출 중 보존 문서 일치", len(hit_doc), "보존 기록 일치", len(hit_rec), "보존 그룹 일치", len(hit_grp))
print("split 값", Counter(r["meta"]["split"] for r in sft + rl))
print(u19[0])
print(u19[300])
qa = {(r["meta"].get("qa_ref") or {}).get("qa_id") for r in sft + rl}
uu = {u["unit_id"].split("record:", 1)[-1] for u in u19}
print("qa_id 일치", len(qa & uu), list(uu)[:2], list(qa)[:2])
print("문서 일치", len({r["meta"]["source_doc_id"] for r in sft + rl} & docs))
