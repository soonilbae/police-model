"""12b. 115 참조조문 보류 사유 3분(키 없음 / 이름 꼴 불량 / 및·또는 잘림)과 불량 이름 상위 꼴"""
import sys, os, re, glob, json, collections
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a90b9dcd7c124dabc/tools/trainset/src")
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from pmodel_trainset import doctasks as D
from pmodel_trainset._vendor.pmodel_verify import norms as VN
c = collections.Counter(); bad_names = collections.Counter(); cut_names = collections.Counter()
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-115-qa/2369d81d2adc/records/*.zst")):
    for r in iter_jsonl_zst(p):
        if r["metadata"]["subset"] != "issue_qa": continue
        refs = str(r["metadata"]["src"].get("reference_rules") or "").strip()
        if not refs: c["no_refs"] += 1; continue
        cleaned = D.REF_ENUM.sub(" / ", refs)
        keys = sorted(set(VN.article_keys(cleaned)))
        if not keys: c["A_no_keys"] += 1; continue
        names = {k.split("|", 1)[0] for k in keys}
        bad = [n for n in names if not D.LAW_NAME_OK.match(n) or not n.endswith(D.LAW_NAME_END)]
        if bad:
            c["B_bad_name"] += 1
            c["B_all_names_bad"] += len(bad) == len(names)
            for n in bad: bad_names[n[-6:] if len(n) > 6 else n] += 1
            continue
        compact = "".join(cleaned.split())
        cut = [n for n in names for k in D.LAW_NAME_CUT if k + n in compact]
        if cut: c["C_cut"] += 1; [cut_names.update([n]) for n in cut[:1]]; continue
        c["parsed"] += 1
print(dict(c)); print("불량 이름 꼴(끝 6자) 상위", bad_names.most_common(15)); print("잘림 의심 이름 상위", cut_names.most_common(8))
