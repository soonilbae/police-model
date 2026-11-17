import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src/pmodel_trainset/_vendor")
from common import *
from pmodel_verify import norms as VN
inp = {}
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        inp[r["id"]] = r
SPL = re.compile(r"[,，、;；\n]")
sft = {r["meta"]["qa_ref"]["qa_id"]: r for r in recs("sft") if r["id"].startswith("charge_names:")}
rl = {r["meta"]["qa_ref"]["qa_id"] for r in recs("rl") if r["id"].startswith("charge_names:")}
for q in set(sft) - rl:
    s = inp[q]["metadata"]["src"]
    facts = "\n".join(x.strip() for x in s["facts"]["bsisFacts"] if x.strip())
    items = [x.strip() for x in SPL.split(VN.nfc(s["caseNm"])) if x.strip()]
    t = VN.key_norm(facts)
    if not any(k and k in t for k in (VN.key_norm(x) for x in items)):
        print("RL 에서 빠졌으나 사실에 노출 안 됨:", q, "| caseNm:", s["caseNm"], "| items:", items, "| facts head:", facts[:200].replace("\n", "|"))
        # sft 레코드의 meta 에 노출 표시가 있는가
        print(" meta keys:", {k: v for k, v in sft[q]["meta"].items() if k not in ("qa", "context")})
