"""T12 모집단 독립 점검: (1) 도구 판정 대 단순 독립 규칙의 불일치 (2) 판정 안 함 표본"""
import sys, os, glob, re, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/tools/trainset/src")
from common import *
from collections import Counter
from pmodel_trainset import interp as IP
W = "/DATA/police-model/.claude/worktrees/agent-a1bdea85386bec323/work/research/2026-11-17_trainset_r4_check"
docs = {}
for name, d in [("admin", "prep/aihub-admin-clean/b76a9c9b0334"), ("crim", "prep/aihub-criminal-clean/51649befdd65")]:
    for p in sorted(glob.glob(f"{REAL}/{d}/documents/*.zst")):
        for r in iter_zst(p):
            t = r["text"]
            if "## 질의요지" in t and "## 회답" in t:
                docs[r["id"]] = t
print("해석례 문서", len(docs))
res = {}
c = Counter()
for did, t in docs.items():
    pol, cue, q, a, fs = IP.judge_doc(t)
    res[did] = (pol, cue, q, a, fs)
    c[("pol", pol)] += 1
print(c)
# 독립 단순 규칙: 첫 문장 끝이 '없습니다/않습니다/아닙니다/아니합니다/없다/않다' -> NO ; '있습니다|됩니다|합니다|해당|포함' -> YES ; 그 밖 None
NEG = re.compile(r"(없습니다|않습니다|아닙니다|아니합니다|아니한다|없다|않는다|않다|아니다)\s*\.?$")
POS = re.compile(r"(있습니다|됩니다|합니다|한다|된다|있다)\s*\.?$")
def simple(fs):
    s = IP._WRAP.sub("다", fs.rstrip(" .").rstrip())
    if NEG.search(s): return "안 된다"
    if POS.search(s): return "된다"
    return None
dis = []
for did, (pol, cue, q, a, fs) in res.items():
    if pol is not None:
        sp = simple(fs)
        if sp != pol: dis.append((did, pol, sp, cue, fs[-90:]))
nj = sum(1 for v in res.values() if v[0] is not None)
print("판정된 문서", nj, "단순 규칙과 다른 것", len(dis))
cc = Counter((d[1], d[2], d[3]) for d in dis); print(cc.most_common(10))
for d in dis[:12]: print("  ", d)
# 판정 안 함 표본 — 질의·회답 모두 있고 근거가 '질의 가드' 인가 '회답 가드' 인가
und = [(did, v) for did, v in res.items() if v[0] is None and v[2] and v[3]]
reasons = Counter()
for did, (pol, cue, q, a, fs) in und:
    if not IP.single_yes_no(q): reasons["질의 가드(단일 예/아니오 아님)"] += 1
    elif IP._ANSWER_HEAD.search(a): reasons["회답 머리 줄"] += 1
    elif IP._CONDITIONAL.search(fs): reasons["조건 답"] += 1
    elif cue: reasons["시작어 " + cue + "/맞물림"] += 1
    else: reasons["시작어 없음"] += 1
print("판정 안 함 이유", reasons.most_common(12), "총", len(und))
und.sort(key=lambda x: hashlib.sha256(("und:" + x[0]).encode()).hexdigest())
with open(W + "/und_sample.txt", "w") as f:
    for did, (pol, cue, q, a, fs) in und[:40]:
        f.write(f"[{did}] cue={cue}\nQ: {q[-220:]}\nA: {fs[:260]}\n\n")
