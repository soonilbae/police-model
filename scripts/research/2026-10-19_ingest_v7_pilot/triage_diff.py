"""판 6 대 판 7 표본 문서의 triage 차이(dup_group 등)와 표본 분포. python3 -I."""
import glob
import json
import sys
from collections import Counter

sys.path.insert(0, "/DATA/police-model/scripts/research/2026-10-19_ingest_v7_pilot")
from verify_io import jl  # noqa: E402

T7 = "/DATA/police-model/work/ingest/v7/pilot/out/ingest/law-text/e43ab2d17d06"
T6 = "/DATA/police-model/output/ingest/law-text/e0a3d780bb69"
d7 = {d["id"]: d for s in sorted(glob.glob(f"{T7}/documents/*.zst")) for d in jl(s)}
pairs = []
for s in sorted(glob.glob(f"{T6}/documents/*.zst")):
    for d in jl(s):
        if d["id"] in d7 and d["metadata"]["triage"] != d7[d["id"]]["metadata"]["triage"]:
            pairs.append((d["id"], d["metadata"]["triage"], d7[d["id"]]["metadata"]["triage"]))
print("triage 다름", len(pairs))
for p in pairs[:4]:
    print(json.dumps(p, ensure_ascii=False))
print("판6 쪽 모양", Counter(json.dumps(a, sort_keys=True)[:120] for _, a, _ in pairs).most_common(3))
print("판7 쪽 모양", Counter(json.dumps(b, sort_keys=True)[:120] for _, _, b in pairs).most_common(3))
dg7 = Counter(d["metadata"]["triage"]["dup_group"] for d in d7.values() if d["metadata"]["triage"]["dup_group"])
print("판7 dup_group 수", len(dg7), "문서", sum(dg7.values()))
ex7 = Counter(d["metadata"]["triage"]["exclude_reason"] for d in d7.values())
print("판7 exclude_reason", ex7)
fl7 = Counter(f for d in d7.values() for f in d["metadata"]["triage"]["flags"])
print("판7 flags", fl7)
# 표본 파일 번호(파일 이름 앞 6자리) 분포 — 십분위
nums = sorted(int(d["metadata"]["raw_file_id"].split("/")[-1].split("_")[0]) for d in d7.values() if d["metadata"]["doc_kind"] == "law_main")
print("법령ID 십분위", [nums[int(i * (len(nums) - 1) / 10)] for i in range(11)])
lens = sorted(len(d["text"]) for d in d7.values())
print("본문 길이 최소·중앙·최대", lens[0], lens[len(lens) // 2], lens[-1], "빈 본문", sum(x == 0 for x in lens))
