"""CG2 항목 4 보강: shuffle_choice 를 만들어 낸 풀이(원문자 포함·보기 번호 참조 포함)로 직접 — 가짜 엔진은 풀이에 원문자를 안 써서 dry 로는 안 닿는 경로."""
import hashlib
import itertools
import re
import sys
sys.path.insert(0, "/DATA/police-model/.claude/worktrees/agent-a5136c119fc187755/tools/casegen/src")
from pmodel_casegen import casecheck as CC
from pmodel_casegen import cgchk as G
from pmodel_casegen.cgtypes import Sent

CIRC = "①②③④"
def H(s): return hashlib.sha256(s.encode()).hexdigest()
idx = {"L1-1": Sent("L1-1", "law", "law:x", 0, 20, "① 사람을 기망하여 재물을 교부받은 자는 처벌한다.", "형법|제347조"),
       "J1": Sent("J1", "judgment", "prec:1", 0, 5, "피고인은 ②를 하였다.")}
opts = ("보기A는 틀리다", "보기B는 맞다", "보기C는 틀리다", "보기D는 틀리다")

def run(rat, ans="2", seed=7, unit="prec:1", qi=1, options=opts):
    q = CC.Question("Q1", "element_fact", "문", options, ans, (), rationale="")
    return G.shuffle_choice(q, rat, idx, seed=seed, unit_id=unit, qi=qi), q

order = sorted(range(4), key=lambda k: H(f"cg-pos:7:prec:1:1:{k}"))
newpos = {old: k for k, old in enumerate(order)}
print("순열(새 자리에 오는 옛 번호)", order)
fails = []
# T1: 원문자 풀이 — 정답 ②(보기B), ①③④ 는 오답. 풀이 속 모든 원문자가 같은 보기 글을 가리키는지.
rat = "①은 A 라서 틀리고 ②가 [L1-1] 에 맞아 정답이며 ③과 ④는 틀리다. [J1]"
q2, q = run(rat)
# 기대: 풀이에서 원문자 → 새 원문자, 그 뒤 법령 인용 속 ① 은 그대로
exp = re.sub("[①②③④]", lambda m: CIRC[newpos[CIRC.index(m.group(0))]], rat)
exp = exp.replace("[L1-1]", "「① 사람을 기망하여 재물을 교부받은 자는 처벌한다.」").replace("[J1]", "「피고인은 ②를 하였다.」")
print("T1 풀이:", q2.rationale)
if q2.rationale != exp: fails.append("T1 풀이 변환 불일치\n  기대 " + exp)
if q2.options[int(q2.answer) - 1] != opts[1]: fails.append("T1 정답 보기 글이 바뀜")
# 풀이 속 「②가 정답」 → 새 번호가 정답 번호인가
m = re.search(r"([①②③④])가 「", q2.rationale)
if CIRC.index(m.group(1)) + 1 != int(q2.answer): fails.append("T1 풀이 속 정답 원문자 != answer")
# 인용 안 ① ② 가 그대로
if "「① 사람을" not in q2.rationale or "「피고인은 ②를" not in q2.rationale: fails.append("T1 인용 속 항 번호가 바뀜")
# T2: 보기 숫자 참조는 섞지 않음
for rat, why in [("보기 2 가 정답이다. [J1]", "보기 N"), ("3번이 틀리다. 정답은 ②. [J1]", "N번"), ("형법 제347조① 에 따라 ②", "조 뒤 원문자")]:
    q2, q = run(rat)
    if q2 is not q and (q2.options != q.options or q2.answer != q.answer):
        fails.append("T2 섞지 않아야 하는데 섞음: " + why)
# T3: 단어 참조(두 번째·둘째 보기)는 걸러지지 않음 — 위험 확인
for rat in ["두 번째 보기가 정답이다. [J1]", "둘째 보기가 맞다. [J1]", "마지막 보기는 틀리다. [J1]", "(2) 가 정답이다. [J1]", "2) 가 정답이다 [J1]", "②번 이 정답 [J1]"]:
    q2, q = run(rat)
    shuffled = q2.options != q.options
    print("T3", repr(rat), "-> 섞음" if shuffled else "-> 안 섞음(보호)")
# T4: 풀이에 원문자 없고 전부 [J] — 순열 독립
q2, q = run("[J1] 의 문장에 비추어 보면 위 답이 맞습니다.")
if [q.options[i] for i in order] != list(q2.options): fails.append("T4 순열 불일치")
if q2.options[int(q2.answer) - 1] != opts[1]: fails.append("T4 정답 보기 글")
# T5: 어떤 순열에서도(24가지 seed 대체) 정답 보기 글·풀이 원문자 보존
bad = 0
for qi in range(1, 200):
    q2, q = run("정답은 ②이고 ①·③·④ 는 아니다.", qi=qi)
    o = sorted(range(4), key=lambda k: H(f"cg-pos:7:prec:1:{qi}:{k}")); npos = {old: kk for kk, old in enumerate(o)}
    ans_c = re.search(r"정답은 ([①②③④])", q2.rationale).group(1)
    if q2.options[CIRC.index(ans_c)] != opts[1] or q2.options[int(q2.answer) - 1] != opts[1]: bad += 1
    others = re.findall(r"([①②③④])·([①②③④])·([①②③④])", q2.rationale)[0]
    if [q2.options[CIRC.index(c)] for c in others] != [opts[0], opts[2], opts[3]]: bad += 1
print("T5 200 순열 불일치", bad)
if bad: fails.append("T5 순열 불일치 %d" % bad)
# T6: 객관식 아님/보기 4 아님/정답 비숫자 — 그대로
q = CC.Question("Q1", "f", "문", (), "형법 제1조", (), rationale="r", answer_kind="set")
if G.shuffle_choice(q, "r", idx, seed=7, unit_id="u", qi=1) is not q: fails.append("T6 비객관식 변경됨")
# T7: 정답 번호가 범위 밖
q = CC.Question("Q1", "f", "문", opts, "5", (), rationale="r")
if G.shuffle_choice(q, "r", idx, seed=7, unit_id="u", qi=1) is not q: fails.append("T7 정답 범위 밖 변경됨")
print("FAILS", fails)
