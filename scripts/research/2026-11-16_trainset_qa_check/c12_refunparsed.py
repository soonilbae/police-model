"""12. 115 강화학습 참조조문 보류(reference_unparsed) 독립 점검: 보류 기록의 참조조문 글 꼴 분류 + 표본, 보류 안 된 것과 극성/형사 비율 비교."""
import sys, os, re, glob, json, collections, random, hashlib
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a90b9dcd7c124dabc/tools/trainset/src")
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from pmodel_trainset import doctasks as D
from pmodel_trainset._vendor.pmodel_verify import norms as VN
rows = []
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-115-qa/2369d81d2adc/records/*.zst")):
    for r in iter_jsonl_zst(p):
        if r["metadata"]["subset"] != "issue_qa": continue
        s = r["metadata"]["src"]
        refs = str(s.get("reference_rules") or "").strip()
        crim = str(s.get("class_name") or "").startswith("형사")
        rows.append((r["id"], refs, crim, r["answer"]["polarity"], s.get("class_name")))
print("issue_qa", len(rows))
c = collections.Counter(); ex = collections.defaultdict(list)
for qid, refs, crim, pol, cn in rows:
    if not refs: c["no_refs"] += 1; continue
    keys, why = D.reference_keys(refs)
    cl = "unparsed" if why else "parsed"
    c[cl] += 1; c[(cl, "crim" if crim else "nocrim")] += 1
    if why:
        # 꼴 분류
        t = "other"
        if "규율" in refs: t = "규율"
        elif refs.startswith("현행"): t = "현행"
        elif re.match(r"^구\s*.+\(.*개정되기\s*전의\s*것\)", refs): t = "구(개정되기전)"
        elif re.search(r"제\s*\d+\s*조", refs) is None: t = "조번호없음"
        elif re.search(r"[가-힣]법\s*제|령\s*제|규칙\s*제|규정\s*제", refs): t = "법령이름있음인데실패"
        c[("type", t)] += 1
        if len(ex[t]) < 6 and int(hashlib.sha256(qid.encode()).hexdigest()[:4], 16) % 7 == 0: ex[t].append(refs[:160])
print(json.dumps({str(k): v for k, v in c.items()}, ensure_ascii=False))
for t, l in ex.items(): print("##", t, *l, sep="\n  ")
