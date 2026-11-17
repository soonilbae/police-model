import sys, os, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src")
from common import *
from collections import Counter
from pmodel_trainset import disposal as DP
END = re.compile(r"(취소한다|취소하고|이행하라|지급하라|지급한다|인도하라|말소하라|말소한다|말소등기절차를\s*이행하라|기각한다|선고한다|처한다|각하한다|인가한다|확인한다|변경한다|파기한다)\.?$")
c = Counter(); ex = Counter(); recs_gap = set(); allmiss = set()
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        s = r["metadata"]["src"]
        labs, miss = DP.labels_of(s.get("disposalcontent"))
        if not miss: continue
        allmiss.add(r["id"])
        for m in miss:
            mm = m.strip()
            if END.search(mm) and len(mm) < 200:
                c["주문꼴 끝말인데 미매핑"] += 1; recs_gap.add(r["id"])
                ex[END.search(mm).group(1)] += 1
print(dict(c), "기록", len(recs_gap), "/ 미매핑 기록", len(allmiss), ex.most_common(8))
# 미매핑 기록 가운데 미매핑 문장이 전부 주문꼴 끝말 짧은 것(= 표 보강으로 살릴 수 있는 쪽)
rec_only_gap = 0
for p in sorted(glob.glob(f"{REAL}/ingest/aihub-019-qa/b4891246465c/records/*.zst")):
    for r in iter_zst(p):
        s = r["metadata"]["src"]
        labs, miss = DP.labels_of(s.get("disposalcontent"))
        if miss and all(END.search(m.strip()) and len(m.strip()) < 200 for m in miss): rec_only_gap += 1
print("미매핑 문장이 전부 주문꼴인 기록", rec_only_gap)
