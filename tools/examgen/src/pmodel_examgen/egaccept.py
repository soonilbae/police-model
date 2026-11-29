# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(R)
"""채택 규칙 판 2 `eg-accept-2`(docs/tools/examgen.md §20.11 ③ — 고침 2회차, 장부 D2-0782·D2-0784) — 거짓 보기 하나의 판단을 짓는 **순수 함수**.

생성 run(검사 `eg.assess_*`·`eg.easy_vote` + 판정 결정 훅 `eg.judge_decide`) · 보정(`calib`) · 사후 검사(`checks` — 장부에서 다시 셈)가 모두 이 모듈을 부른다
(§20.3 ② 「생성 run 과 보정이 같은 함수」). 재료: **A1** = 눈 가린 판정 단계 첫 호출 · **A2** = 같은 요청 바이트의 둘째 호출(배정 「r1」 씨앗 — 엔진 gc-16
`steps[].votes`) · **J** = 판정 칸(교차 판정 모델 · 도구 반복).

- (가) 경성 탈락 — A1 `label ≠ false` · `made_true_by ≠ []` · `codes.na`·`codes.sa`(칸을 못 읽으면 탈락) / J 점검 항목 1·3·6·10 「아니오」(이유 not_false·true_elsewhere·
  not_self_contained·stale_anchor) · `codes.na`·`codes.sa` · 코드 대조 `label ≠ false`(c2.eg_label)·`made_true_by ≠ []`(c2.eg_elsewhere).
- (나) 쉬움 표 — [A1 codes.ba] + [A2 codes.ba] + [J 쉬움 = 이유 implausible·easy_contradiction 또는 codes.ba] ≥ 2 면 탈락(`eg.easy_vote` · 판정 칸에서는 `c2.eg.easy_vote`).
- (다) 기록만 — `EG_FLAGS_V1`(레코드 `gen.flags` · measure `examgen.flags`). 탈락시키지 않는다.
- (라) 미판정 — A1·A2·J 형식 실패(c1.* · c2.parse · c2.judge_incomplete)와 전송 결함. 판단은 Kleene 3값(참이 정해지면 참, 모르는 칸이 남으면 None).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from . import egrules as R
from ._vendor.pmodel_gen.quotes import verify_quote

#: 채택 규칙 판(보정 보고 `accept_rule` · 고침 횟수 = 판정 프롬프트 판 차 + (이 판 − 1) — 계약 §20.11 ⑦). 첫 판 eg-accept-1 = EJ1~EJ2 의 「두 판정 AND + codes 모두 거짓」
ACCEPT_RULE = "eg-accept-2"
ACCEPT_RULE_FIRST = "eg-accept-1"
#: 결함 코드별 질문 칸(계약 §20.2 — 코드 뜻의 정본 trainset §22.32.1 ①). 순서 = 계약 표
CODE_KEYS: tuple[str, ...] = ("ga", "na", "ma", "ba", "sa")
#: 경성 탈락 코드 칸((나) 혼자 읽힘 · (사) 원문 낡음 — 정답 결함)
HARD_CODES: frozenset[str] = frozenset({"na", "sa"})
#: 판정 칸 이유 — 경성(점검 항목 1 is_false · 3 not_true_elsewhere · 6 self_contained · 10 anchor_current)
J_HARD_REASONS: frozenset[str] = frozenset(
    {"not_false", "true_elsewhere", "not_self_contained", "stale_anchor"}
)
#: 판정 칸 이유 — 쉬움 표(점검 항목 5 plausible · 7 no_inner_contradiction)
J_EASY_REASONS: frozenset[str] = frozenset({"implausible", "easy_contradiction"})
#: 판정 칸 이유 → 기록만 표지(점검 항목 2·4·8·9)
J_REASON_FLAGS: Mapping[str, str] = {
    "multi_point": "judge_multi_point",
    "trivial_change": "judge_trivial",
    "trivial_or_synonym": "judge_trivial",
    "broad_narrow": "judge_broad_narrow",
}
#: 닫힌 표지 목록(계약 §20.11 ③ (다)) — 레코드 gen.flags 는 이 가운데 켜진 것(정렬)
EG_FLAGS_V1: tuple[str, ...] = (
    "assess_point_miss",
    "assess_quote_miss",
    "assess_ga",
    "assess_ma",
    "judge_point_miss",
    "judge_quote_miss",
    "judge_source",
    "judge_multi_point",
    "judge_trivial",
    "judge_broad_narrow",
    "judge_ga",
    "judge_ma",
    "easy_vote_1",
)
#: 눈 가린 판정 단계 경성 검사 이름(차례 = checks.yaml)
A_HARD_CHECKS: tuple[str, ...] = ("eg.assess_false", "eg.assess_elsewhere", "eg.assess_codes")
EASY_VOTE = "eg.easy_vote"
C2_EASY_VOTE = "c2.eg.easy_vote"
#: 판정 칸 경성 결과(판정 결정 훅이 돌려줌) — verdict fail 의 경성 이유는 판정 결과 「fail」 그대로(단위 줄 이유 c2.verdict_fail)
J_HARD_OUTCOMES: tuple[str, ...] = ("fail", "c2.eg_label", "c2.eg_elsewhere", "c2.eg_codes")
#: 판정 칸 미판정 결과(최종 답 꼴을 못 읽음 · 도구 반복 상한) — 훅을 부르지 않음
J_UNJUDGED: tuple[str, ...] = ("c2.parse", "c2.judge_incomplete")
#: 보정 예측의 표 표지(assess.reasons 에 남김 — calib.report_matches 가 예측만으로 다시 셈)
VOTE_A1 = "vote.a1"
VOTE_A2 = "vote.a2"
#: 표지가 원천 점검 세 칸을 볼 때 쓰는 이름(판정 칸 src_<이름>)
VET_ITEMS = ("standalone", "current_fact", "intact")


def rule_number(rule: str) -> int:
    """「eg-accept-<N>」 → N(못 읽으면 1)."""
    m = re.search(r"-(\d+)$", str(rule or ""))
    return int(m.group(1)) if m else 1


def codes_flagged(out: Mapping[str, Any] | None) -> list[str] | None:
    """codes 칸 → 참인 코드 목록(CODE_KEYS 순). 칸이 없거나 다섯 칸이 모두 bool 이 아니면 None — 「재지 못함」은 통과가 아님."""
    c = (out or {}).get("codes")
    if not isinstance(c, Mapping) or any(not isinstance(c.get(k), bool) for k in CODE_KEYS):
        return None
    return [k for k in CODE_KEYS if c[k]]


def ba_vote(out: Mapping[str, Any] | None) -> bool | None:
    """눈 가린 판정 답의 쉬움 표(codes.ba). 칸을 못 읽으면 None."""
    got = codes_flagged(out)
    return None if got is None else "ba" in got


def assess_hard(a1: Mapping[str, Any] | None) -> str | None:
    """A1 경성 탈락 — 처음 걸린 검사 이름(A_HARD_CHECKS 차례) 또는 None."""
    a = a1 or {}
    if a.get("label") != "false":
        return "eg.assess_false"
    if a.get("made_true_by") != []:
        return "eg.assess_elsewhere"
    got = codes_flagged(a)
    if got is None or HARD_CODES & set(got):
        return "eg.assess_codes"
    return None


def assess_vote_problem(votes: Sequence[Mapping[str, Any] | None]) -> str | None:
    """눈 가린 판정 단계 쉬움 표(`eg.easy_vote` — A1·A2 모두 ba 면 탈락, 판정을 부르지 않음). 둘째 답의 codes 를 못 읽으면 표를 셀 수 없어 탈락. 어기면 까닭 글."""
    for k, v in enumerate(votes):
        if ba_vote(v) is None:
            return f"반복 {k} 답의 codes 다섯 칸을 읽지 못함 — 쉬움 표를 셀 수 없음"
    if len(votes) >= 2 and all(ba_vote(v) for v in votes):
        return f"눈 가린 판정 {len(votes)} 번 모두 codes.ba(쉬움) — 쉬움 표 {len(votes)}"
    return None


def judge_easy(j: Mapping[str, Any] | None) -> bool:
    """판정 칸 쉬움 신호(이유 implausible·easy_contradiction 또는 codes.ba)."""
    o = j or {}
    rs = {str(r) for r in (o.get("reasons") or [])}
    return bool(rs & J_EASY_REASONS) or "ba" in (codes_flagged(o) or [])


def judge_hard(j: Mapping[str, Any] | None) -> str | None:
    """판정 칸 경성 탈락 결과 이름(J_HARD_OUTCOMES) 또는 None — 이유 경성 → fail · label → c2.eg_label · made_true_by → c2.eg_elsewhere · codes na·sa(못 읽음 포함) → c2.eg_codes."""
    o = j or {}
    rs = {str(r) for r in (o.get("reasons") or [])}
    if rs & J_HARD_REASONS:
        return "fail"
    if o.get("label") != "false":
        return "c2.eg_label"
    if o.get("made_true_by") != []:
        return "c2.eg_elsewhere"
    got = codes_flagged(o)
    if got is None or HARD_CODES & set(got):
        return "c2.eg_codes"
    return None


def vote_count(votes: Iterable[bool | None]) -> int:
    return sum(1 for v in votes if v is True)


def decide_judge(
    j: Mapping[str, Any] | None, assess_votes: Sequence[Mapping[str, Any] | None]
) -> str:
    """판정 결정 훅의 몸(`eg.judge_decide` — 엔진 gc-16 plugins.judge_decide): J 경성 → 그 이름 · 표(A 답들의 ba + J 쉬움) ≥ 2 → c2.eg.easy_vote · 그 밖 pass.
    판정 답을 읽은 경우에만 부른다(c2.parse·c2.judge_incomplete 는 엔진이 그대로 둠). 기록만 항목(인용 재대조 실패·point 밖·원문 점검·항목 2·4·8·9·가·마)은 pass."""
    hard = judge_hard(j)
    if hard is not None:
        return hard
    n = vote_count(ba_vote(a) for a in assess_votes) + (1 if judge_easy(j) else 0)
    return C2_EASY_VOTE if n >= 2 else "pass"


def _or3(*xs: bool | None) -> bool | None:
    """Kleene 논리합 — 참이 하나라도 있으면 참, 모르는 것이 남으면 None, 모두 거짓이면 거짓."""
    if any(x is True for x in xs):
        return True
    if any(x is None for x in xs):
        return None
    return False


def at_least_two(votes: Sequence[bool | None]) -> bool | None:
    """표 ≥ 2 의 3값 — 아는 참이 2 이상이면 참, 아는 참 + 모르는 수 < 2 면 거짓, 그 밖 None."""
    yes = sum(1 for v in votes if v is True)
    unk = sum(1 for v in votes if v is None)
    if yes >= 2:
        return True
    if yes + unk < 2:
        return False
    return None


def combine(
    *,
    a1_hard: bool | None,
    a2_unreadable: bool | None,
    votes: Sequence[bool | None],
    j_hard: bool | None,
) -> dict[str, bool | None]:
    """판 2 판단의 셋 — `assess` 몫(A1 경성 ∨ A2 codes 못 읽음 ∨ A1·A2 모두 ba) · `judge` 몫(J 경성 ∨ J 쉬움 — 「단독 신호」) · `rejected`(경성 ∨ 표 ≥ 2).
    `votes` = [A1 ba, A2 ba, J 쉬움] — 미판정이면 그 칸 None. 둘의 합집합이 `rejected` 와 같지 않을 수 있다(A 한 표 + J 쉬움)."""
    va1, va2, vj = (list(votes) + [None, None, None])[:3]
    both_a: bool | None
    if va1 is False or va2 is False:
        both_a = False
    elif va1 is True and va2 is True:
        both_a = True
    else:
        both_a = None
    a_share = _or3(a1_hard, a2_unreadable, both_a)
    j_share = _or3(j_hard, vj)
    rejected = _or3(a1_hard, a2_unreadable, j_hard, at_least_two([va1, va2, vj]))
    return {"assess": a_share, "judge": j_share, "rejected": rejected}


# ───────────────────────────── 기록만 표지(고친 기계 셈) ─────────────────────────────


def _nows(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s or ""))


def quote_found(quote: str, source: str) -> bool:
    """고친 quote 셈(§20.11 ③ (다)) — 엔진 verify_quote(NFC·공백 정규화) **또는** 공백을 모두 지운 포함 관계(Qwen 이 「1 년」처럼 띄어쓰기를 넣어 인용해도 찾음). 빈 인용은 못 찾음."""
    q = _nows(quote)
    if not q:
        return False
    return q in _nows(source) or bool(verify_quote(quote, source)["found"])


def point_miss(anchor: str, statement: str, out: Mapping[str, Any] | None) -> bool:
    """고친 point 셈 — label = false 인 답의 point 가 진술의 **최소 구간** `at_new`(공통 앞뒤를 걷은 구간)와 겹치지 않음. `diff.ok`(한 조각)를 요구하지 않는다
    (두 조각 차이인 규칙판 보기에서 point 가 맞아도 떨어지던 결함 — §20.11 ① T6). label 이 false 가 아니면 거짓(경성이 이미 가름)."""
    o = out or {}
    if o.get("label") != "false":
        return False
    d = R.diff(anchor, statement)
    return not R.point_overlaps(statement, str(o.get("point") or ""), d.at_new)


def quote_miss(verdict: str | None, quotes: Sequence[Mapping[str, Any]] | None) -> bool:
    """판정 칸 인용 재대조 실패(c2.no_quote·c2.quote_missing 과 같은 셈) — verdict pass 인데 인용이 없거나 원문에서 못 찾은 것이 있음."""
    if verdict != "pass":
        return False
    qs = list(quotes or [])
    return not qs or not all(bool(q.get("found")) for q in qs)


def source_problem(j: Mapping[str, Any] | None) -> list[str]:
    o = j or {}
    return [k for k in VET_ITEMS if o.get(f"src_{k}") is not True]


def flags_of(
    *,
    anchor: str,
    statement: str,
    a1: Mapping[str, Any] | None,
    a2: Mapping[str, Any] | None,
    j: Mapping[str, Any] | None,
    j_quote_miss: bool,
    true_vet: bool,
) -> list[str]:
    """기록만 표지(EG_FLAGS_V1 가운데 켜진 것 — 정렬). 채택 레코드의 `gen.flags` · postcheck 재계산이 같은 함수."""
    a = a1 or {}
    jj = j or {}
    on: set[str] = set()
    if point_miss(anchor, statement, a):
        on.add("assess_point_miss")
    if not quote_found(str(a.get("quote") or ""), anchor):
        on.add("assess_quote_miss")
    ac = set(codes_flagged(a) or [])
    if "ga" in ac:
        on.add("assess_ga")
    if "ma" in ac:
        on.add("assess_ma")
    if point_miss(anchor, statement, jj):
        on.add("judge_point_miss")
    if j_quote_miss:
        on.add("judge_quote_miss")
    if true_vet and source_problem(jj):
        on.add("judge_source")
    for r in jj.get("reasons") or []:
        f = J_REASON_FLAGS.get(str(r))
        if f:
            on.add(f)
    jc = set(codes_flagged(jj) or [])
    if "ga" in jc:
        on.add("judge_ga")
    if "ma" in jc:
        on.add("judge_ma")
    if vote_count([ba_vote(a), ba_vote(a2), judge_easy(jj)]) == 1:
        on.add("easy_vote_1")
    return sorted(on)


def votes_class(a1: bool | None, a2: bool | None, j: bool | None) -> str | None:
    """measure `examgen.votes` 의 칸 — a2(A 두 표) · a1_j(A 한 표 + J) · a1_only · j_only · none. A 둘이 모두 ba 가 아닌데 J 를 모르면 None(세지 않음)."""
    if a1 is None or a2 is None:
        return None
    na = int(a1) + int(a2)
    if na == 2:
        return "a2"
    if j is None:
        return None
    if na == 1:
        return "a1_j" if j else "a1_only"
    return "j_only" if j else "none"


VOTES_KEYS = ("a2", "a1_j", "a1_only", "j_only", "none")


__all__ = [
    "ACCEPT_RULE",
    "ACCEPT_RULE_FIRST",
    "A_HARD_CHECKS",
    "C2_EASY_VOTE",
    "CODE_KEYS",
    "EASY_VOTE",
    "EG_FLAGS_V1",
    "J_EASY_REASONS",
    "J_HARD_OUTCOMES",
    "J_HARD_REASONS",
    "J_UNJUDGED",
    "VOTES_KEYS",
    "VOTE_A1",
    "VOTE_A2",
    "assess_hard",
    "assess_vote_problem",
    "at_least_two",
    "ba_vote",
    "codes_flagged",
    "combine",
    "decide_judge",
    "flags_of",
    "judge_easy",
    "judge_hard",
    "point_miss",
    "quote_found",
    "quote_miss",
    "rule_number",
    "source_problem",
    "vote_count",
    "votes_class",
]
