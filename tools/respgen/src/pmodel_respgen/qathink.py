# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K·R·SR)
"""교사 생각 켬 `srt-1`(respgen.md §34.3 — 계약 상수) 의 판정·옮겨 담기 — 판 5 `qanswer`(§35.12 ① ② — R-qg3)가 1차(srj-1)·2차(srw-3 답 줄 가지) 앞뒤에 씀.

〔R-qg3 — 구현 위치〕 §34 의 구현 회차 R-srt(selfrw 갈래 teacher_thinking)는 아직 없다. 이 모듈은 §34.3 ③~⑤ 를 **답 줄 기록 한 갈래**로 옮긴 것이고,
selfrw 의 채택 함수(selfrules.accept_rejection · accept)를 그대로 부른다(복제하지 않음). R-srt 가 selfrw 에 같은 규칙을 넣을 때는 이 모듈을
불러 쓰면 된다(상수 SRT_* · SRW_HIDDEN_CITE_V3 · trim_thought · judge).

판정 순서 `srt-1`(처음 걸린 하나 — §34.13 ② 이 정정한 코드 순서: 앞 판정 → 지금 채택 → 옮겨 담기 → 이어 판정):
  prompt_too_long(엔진에 보내지 않음) → too_long(출력이 think_max_new 에서 잘림 — 닫히지 않은 생각 칸 포함) → think_leak(생각 칸 둘 이상) →
  think_leak(보이는 글 A 에 생각 표지·특수 토큰 글자) → too_long(A 의 학생 토큰 > max_new) → [1차 srj-1 accept_rejection | 2차 srw-3 accept(답 줄 가지 ·
  자유 글 가지 — 사실 보존·V2 숨은 근거를 A 로)] → think_leak(생각 글 P 에 특수 토큰 글자 — 지우지 않음) → too_long(새 응답 학생 토큰 > SRT_RESPONSE_MAX_V1)
  → cites_hidden_context(V3 — 새 응답 전체, 답 줄 뺀 글) → lang(답 줄 뺀 새 응답의 한글 몫 < RW_MIN_HANGUL_V1 — 기준 글이 한글일 때) → seq_over(학생 학습 렌더 토큰 > seq_len).
  새 응답 = P + 빈 줄 + A′(P 가 비면 A′).
판정 순서 `srt-2`(§34.13 ④ — 계약 상수 SRT2_ORDER_V1 의 차례 0~9 와 같음 · 새 응답 = A′ 만, P 는 학습 글·기록 밖):
  0 prompt_too_long → 1 too_long(잘림·안 닫힌 칸) → 2 think_leak(칸 둘 이상) → 3 think_leak(A 에 생각 표지·특수 글자 — 생각 글에 대해 판정하는 것은 이것 하나뿐)
  → 4 too_long(A > max_new) → 5 지금 채택(1차 accept_rejection · 2차 accept 답 줄·자유 글 가지) → 6 too_long(A′ > SRT_RESPONSE_MAX_V1)
  → 7 cites_hidden_context(V3 — A′ 의 풀이 부분) → 8 lang(A′ 의 풀이 부분) → 9 seq_over.
  P 를 보던 srt-1 판정 셋(P 특수 글자 · V3 · lang 의 P 몫)은 thought_diag 의 셈으로만 남음(measure diag — 판정 아님).
학생 토큰 셈(a_tokens · resp_tokens · thought_tokens · rsn_tokens · train_tokens)은 생성 줄(호출 장부)에 실려 있어야 한다 — 사후 검사가 엔진 없이
같은 판정을 다시 낸다(qgen 장부 규칙과 같음).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import consts as K
from . import rewrite as R
from . import selfrules as SR

SRT_RULE_ID = "srt-1"
#: §34.3 ④ ⓓ — 디코드 뒤 남으면 안 되는 특수 토큰 글자(지우지 않고 think_leak)
SRT_SPECIAL_V1 = ("<|channel>", "<channel|>", "<|think|>", "<|turn>", "<turn|>", "<bos>", "<eos>")
#: §34.3 ④ — 새 응답(생각 글 + 빈 줄 + 보이는 답) 학생 토큰 상한(평가 정본 GEN_MAX_V1 2,048 의 3/4)
SRT_RESPONSE_MAX_V1 = 1536
#: §34.3 ⑤ — 숨은 근거 인용 V3 = V2 + 2차 프롬프트 칸 표지 + 영어 꼴(대소문자 무시)
SRW_HIDDEN_CITE_V3_ID = "SRW_HIDDEN_CITE_V3"
SRW_HIDDEN_CITE_V3_EXTRA: Mapping[str, tuple[str, ...]] = {
    "label": (
        r"\[정답\]",
        r"\[참고\s*풀이\]",
        r"\[근거\]",
        r"(?i)given\s+answer",
        r"(?i)the\s+answer\s+is\s+given",
        r"(?i)reference\s+solution",
        r"(?i)provided\s+answer",
    ),
}
_V3_EXTRA = {g: tuple(re.compile(x) for x in pats) for g, pats in SRW_HIDDEN_CITE_V3_EXTRA.items()}
_LABEL = re.compile(r"^\s*thought\b[ \t]*\n?", re.I)
_BLANKS = re.compile(r"\n(?:[ \t]*\n){3,}")
SRT_CONST_VERSIONS: Mapping[str, Any] = {
    "rule": SRT_RULE_ID,
    "special": list(SRT_SPECIAL_V1),
    "response_max": SRT_RESPONSE_MAX_V1,
    "hidden_cite": SRW_HIDDEN_CITE_V3_ID,
    "hidden_cite_extra": {g: list(v) for g, v in SRW_HIDDEN_CITE_V3_EXTRA.items()},
    "base_hidden_cite": K.SRW_HIDDEN_CITE_ID,
    "min_hangul": K.RW_MIN_HANGUL_V1,
    "rationale": K.RSN_RULE_ID,
    "rationale_cuts": list(K.RSN_CUTS_V1),
}

#: §34.13 — 판정 판 2(생각 글은 학습 글에서 빼고 검사는 보이는 답 글에만). think_rule(selfrw)·answer_rule(qanswer)을 준 run 만
SRT2_RULE_ID = "srt-2"
#: §34.13 ④ 판정 차례 0~9 의 이름(계약 상수 — compose·judge 의 차례와 같아야 함 · Composed.stage = 이 목록의 자리)
SRT2_ORDER_V1 = (
    "prompt_too_long",  # 0 프롬프트 — 문맥 − think_max_new 초과(보내지 않음)
    "output_cut",  # 1 출력 전체 — think_max_new 에서 잘림 · 생각 칸 닫히지 않음 → too_long
    "multi_channel",  # 2 생각 칸 둘 이상 → think_leak
    "visible_think_leak",  # 3 A 에 생각 표지·특수 글자 → think_leak(생각 글에 대해 판정하는 것은 이것 하나뿐)
    "visible_max_new",  # 4 A 학생 토큰 > max_new → too_long
    "accept",  # 5 지금 채택(1차 accept_rejection · 2차 accept 답 줄·자유 글 가지 — 사실 보존·V2 를 A′ 로)
    "response_max",  # 6 A′ 학생 토큰 > SRT_RESPONSE_MAX_V1 → too_long
    "hidden_cite_v3",  # 7 A′ 의 풀이 부분 — SRW_HIDDEN_CITE_V3 → cites_hidden_context
    "lang",  # 8 A′ 의 풀이 부분 — 한글 몫 < RW_MIN_HANGUL_V1 → lang
    "seq_over",  # 9 학생 학습 렌더 > seq_len → seq_over
)
SRT2_CONST_VERSIONS: Mapping[str, Any] = {
    "rule": SRT2_RULE_ID,
    "order": list(SRT2_ORDER_V1),
    "special": list(SRT_SPECIAL_V1),
    "response_max": SRT_RESPONSE_MAX_V1,
    "hidden_cite": SRW_HIDDEN_CITE_V3_ID,
    "hidden_cite_extra": {g: list(v) for g, v in SRW_HIDDEN_CITE_V3_EXTRA.items()},
    "base_hidden_cite": K.SRW_HIDDEN_CITE_ID,
    "min_hangul": K.RW_MIN_HANGUL_V1,
    "rationale": K.RSN_RULE_ID,
    "rationale_cuts": list(K.RSN_CUTS_V1),
}
SRT_RULES = (SRT_RULE_ID, SRT2_RULE_ID)


def const_versions(rule: str) -> Mapping[str, Any]:
    """규칙 판의 상수 사전 — srt-1 = SRT_CONST_VERSIONS(그대로) · srt-2 = SRT2_CONST_VERSIONS(그 run 의 logs/contract_constants.json 에만)."""
    return SRT2_CONST_VERSIONS if rule == SRT2_RULE_ID else SRT_CONST_VERSIONS


def trim_thought(t: str) -> str:
    """§34.3 ④ 다듬기 넷 가운데 ⓐ~ⓒ — 앞 이름표 `thought` 와 그 줄바꿈 지움 · NFC · 앞뒤 공백 · 빈 줄 셋 이상 연속 → 둘. 번역·요약·고침 없음."""
    x = _LABEL.sub("", t, count=1)
    x = unicodedata.normalize("NFC", x).strip()
    return _BLANKS.sub("\n\n\n", x)


def has_special(text: str) -> bool:
    return any(s in text for s in SRT_SPECIAL_V1)


def hidden_cites_v3(text: str, user: str, *, passage: bool = True) -> tuple[str, ...]:
    """SRW_HIDDEN_CITE_V3 — srw-cite-1(V2, 꼴 passage 포함 — 근거가 학습자에게 보이지 않는 답 줄 기록) + 추가 표지. 맞은 조각이 사용자 턴에 있으면 걸지 않음.
    passage(R-srt — selfrw): 꼴 P 를 볼지 — selfrw 는 지금 규칙(답 줄 기록은 근거 종류 ≠ turn · 자유 글은 언제나) 그대로, qanswer 는 언제나(기본)."""
    hit = list(SR.hidden_cites(text, user, passage=passage))
    t = unicodedata.normalize("NFC", text)
    u = re.sub(r"\s+", "", unicodedata.normalize("NFC", user)).lower()
    for g, pats in _V3_EXTRA.items():
        if g in hit:
            continue
        if any(
            re.sub(r"\s+", "", m.group(0)).lower() not in u for rx in pats for m in rx.finditer(t)
        ):
            hit.append(g)
    return tuple(hit)


def hidden_cite_spans_v3(
    text: str, user: str, *, passage: bool = True, extra: bool = True
) -> list[tuple[str, str]]:
    """hidden_cites_v3 와 같은 규칙으로 걸린 조각 [(꼴, 조각 NFC)] — 사용자 턴에 있는 조각은 빼고 나온 차례(같은 꼴·같은 조각은 한 번).
    srt-2 보고 hit · 진단 셈 전용 — 판정 자체는 hidden_cites_v3(바뀌지 않음)."""
    t = unicodedata.normalize("NFC", text)
    u2 = SR._squeeze(user)  # V2 꼴 — SR.hidden_cites 와 같은 비교
    u3 = re.sub(
        r"\s+", "", unicodedata.normalize("NFC", user)
    ).lower()  # V3 추가 표지 — hidden_cites_v3 와 같은 비교
    out: list[tuple[str, str]] = []
    for g, pats in SR._HIDDEN.items():
        if g == "passage" and not passage:
            continue
        for rx in pats:
            for m in rx.finditer(t):
                if SR._squeeze(m.group(0)) not in u2 and (g, m.group(0)) not in out:
                    out.append((g, m.group(0)))
    for g, pats in _V3_EXTRA.items() if extra else ():
        for rx in pats:
            for m in rx.finditer(t):
                if re.sub(r"\s+", "", m.group(0)).lower() not in u3 and (g, m.group(0)) not in out:
                    out.append((g, m.group(0)))
    return out


@dataclass(frozen=True)
class Composed:
    """앞 판정 + 지금 채택 + 옮겨 담기까지(학생 토큰 셈 앞). reason 이 있으면 거기서 멈춤."""

    reason: str | None
    new: str | None = None  # 새 응답(P + 빈 줄 + A′ 또는 A′)
    thought: str = ""  # 다듬은 생각 글 P
    #: multi_channel · special_left · thought_empty · truncated · unclosed(R-srt — 닫히지 않은 칸) · visible_marker(R-srt — A 에 생각 표지)
    #: · too_long_response
    flags: tuple[str, ...] = ()
    #: R-srt(selfrw — measure 셈 재료, qanswer 는 읽지 않음): 지금 채택 함수의 판정(A 로 — 대조 방법·사실 보존·V2 걸린 꼴) ·
    #: 숨은 근거 인용 검사까지 왔나 · 걸린 꼴(V2 의 A 판정 또는 V3 의 새 응답 판정)
    verdict: Any = None
    cite_checked: bool = False
    cite_groups: tuple[str, ...] = ()
    #: R-thsplit(srt-2 만 값 — srt-1 은 None·빈 튜플): 처음 걸린 차례(SRT2_ORDER_V1 의 자리 0~9 · 통과면 None) · 걸린 조각
    #: [(차례, 꼴, 조각)] — 차례 3 = A 의 생각 표지·특수 글자, 5·7 = 숨은 근거 꼴(보고 outcomes hit · 진단용)
    stage: int | None = None
    hits: tuple[tuple[int, str, str], ...] = ()


def compose(
    rec: Mapping[str, Any],
    row: Mapping[str, Any],
    stage: int,
    *,
    max_new: int,
    kind: str = "answer_line",
    facts_keep_min: float = 1.0,
    rule: str = SRT_RULE_ID,
) -> Composed:
    """생성 줄 하나(raw = 보이는 글 A · think = 엔진이 떼어 낸 생각 칸 목록 · truncated · think_unclosed · a_tokens) → 새 응답까지.
    stage 1 = srj-1(accept_rejection) · stage 2 = srw-3 — kind answer_line(qanswer·selfrw 답 줄 기록 — 사실 보존은 쓰이지 않음) |
    free(R-srt — selfrw 자유 글 가지: facts_keep_min 으로 사실 보존을 A 로 — 34.3 ⑤ 「최종 답 글 A′ 만으로」, 자유 글은 A′ = A)."""
    if rule == SRT2_RULE_ID:
        return _compose2(rec, row, stage, max_new=max_new, kind=kind, facts_keep_min=facts_keep_min)
    if row.get("skipped"):
        return Composed(str(row["skipped"]))
    think = list(row.get("think") or [])
    a = str(row.get("raw") or "")
    unclosed, trunc = bool(row.get("think_unclosed")), bool(row.get("truncated"))
    if unclosed or trunc:  # 34.3 ③ — 칸이 닫히지 않음 · 상한에서 잘림 → too_long
        return Composed(
            "too_long",
            flags=(*(("unclosed",) if unclosed else ()), *(("truncated",) if trunc else ())),
        )
    if len(think) > 1:
        return Composed("think_leak", flags=("multi_channel",))
    if SR.strip_thought(a, None).marker or has_special(a):
        return Composed(
            "think_leak", flags=("special_left",) if has_special(a) else ("visible_marker",)
        )
    if int(row["a_tokens"]) > int(max_new):
        return Composed("too_long")
    if stage == 1:
        v = SR.accept_rejection(rec, a, None, truncated=False)
    else:
        v = SR.accept(rec, kind, a, None, truncated=False, facts_keep_min=facts_keep_min)
    if not v.ok or v.text is None:
        return Composed(
            v.reason or "empty", verdict=v, cite_checked=v.cite_checked, cite_groups=v.cite_groups
        )
    p = trim_thought(think[0]) if think else ""
    if has_special(p):
        return Composed("think_leak", flags=("special_left",), verdict=v)
    new = f"{p}\n\n{v.text}" if p else v.text
    return Composed(None, new, p, () if p else ("thought_empty",), verdict=v)


def _visible_marks(a: str) -> tuple[tuple[int, str, str], ...]:
    """차례 3 의 걸린 표지(보고 hit) — A 에 남은 <think>·</think> 와 SRT_SPECIAL_V1 글자."""
    t = unicodedata.normalize("NFC", a)
    return tuple(
        (3, "special" if m in SRT_SPECIAL_V1 else "marker", m)
        for m in ("<think>", "</think>", *SRT_SPECIAL_V1)
        if m in t
    )


def _compose2(
    rec: Mapping[str, Any],
    row: Mapping[str, Any],
    stage: int,
    *,
    max_new: int,
    kind: str,
    facts_keep_min: float,
) -> Composed:
    """srt-2 의 차례 0~5(§34.13 ④) — 새 응답 = A′ 만(P 는 학습 글 밖 · thought 칸은 학생 토큰 셈 재료로만). P 의 특수 글자는 판정하지 않음(thought_diag)."""
    if row.get("skipped"):
        return Composed(str(row["skipped"]), stage=0)
    think = list(row.get("think") or [])
    a = str(row.get("raw") or "")
    unclosed, trunc = bool(row.get("think_unclosed")), bool(row.get("truncated"))
    if unclosed or trunc:  # 1 — 잘림 · 안 닫힌 칸
        return Composed(
            "too_long",
            flags=(*(("unclosed",) if unclosed else ()), *(("truncated",) if trunc else ())),
            stage=1,
        )
    if len(think) > 1:  # 2
        return Composed("think_leak", flags=("multi_channel",), stage=2)
    if SR.strip_thought(a, None).marker or has_special(
        a
    ):  # 3 — 생각 글에 대해 판정하는 유일한 차례(A 에 섞임)
        return Composed(
            "think_leak",
            flags=("special_left",) if has_special(a) else ("visible_marker",),
            stage=3,
            hits=_visible_marks(a),
        )
    if int(row["a_tokens"]) > int(max_new):  # 4
        return Composed("too_long", stage=4)
    if stage == 1:  # 5 — 지금 채택 그대로(A 로)
        v = SR.accept_rejection(rec, a, None, truncated=False)
    else:
        v = SR.accept(rec, kind, a, None, truncated=False, facts_keep_min=facts_keep_min)
    if not v.ok or v.text is None:
        return Composed(
            v.reason or "empty",
            verdict=v,
            cite_checked=v.cite_checked,
            cite_groups=v.cite_groups,
            stage=5,
        )
    p = trim_thought(think[0]) if think else ""
    return Composed(None, v.text, p, () if p else ("thought_empty",), verdict=v)


def judge(
    rec: Mapping[str, Any],
    row: Mapping[str, Any],
    stage: int,
    *,
    max_new: int,
    seq_len: int,
    kind: str = "answer_line",
    facts_keep_min: float = 1.0,
    passage: bool = True,
    lang_ref: str | None = None,
    rule: str = SRT_RULE_ID,
) -> Composed:
    """compose → 새 응답 길이(SRT_RESPONSE_MAX_V1) → 숨은 근거 V3 → lang → seq_over. 통과면 reason None.
    qanswer(기본) = 답 줄 기록 · 꼴 P 언제나 · lang 기준 = 사용자 턴의 한글 몫. R-srt(selfrw) = kind·passage 는 지금 규칙, lang 기준 =
    lang_ref(지금 규칙의 참고 글 — 답 줄 기록은 원 응답의 풀이, 자유 글은 원 응답)의 한글 몫 · 그 글에 글자가 없으면(답 줄뿐인 원 응답) 사용자 턴."""
    if rule == SRT2_RULE_ID:
        return _judge2(rec, row, stage, max_new=max_new, seq_len=seq_len, kind=kind, facts_keep_min=facts_keep_min,
                       passage=passage, lang_ref=lang_ref)  # fmt: skip
    c = compose(rec, row, stage, max_new=max_new, kind=kind, facts_keep_min=facts_keep_min)
    if c.reason is not None or c.new is None:
        return c
    v = c.verdict
    if int(row["resp_tokens"]) > SRT_RESPONSE_MAX_V1:
        return Composed("too_long", flags=(*c.flags, "too_long_response"), verdict=v)
    user = SR.turns(rec)[0]  # type: ignore[index]
    body = SR.rationale_text(c.new, kind)
    cited = hidden_cites_v3(body, user, passage=passage)
    if cited:
        return Composed(
            "cites_hidden_context", flags=c.flags, verdict=v, cite_checked=True, cite_groups=cited
        )
    us = R.hangul_share(user) if lang_ref is None else R.hangul_share(lang_ref)
    if us is None and lang_ref is not None:
        us = R.hangul_share(user)
    bs = R.hangul_share(body)
    if us is not None and us >= K.RW_MIN_HANGUL_V1 and bs is not None and bs < K.RW_MIN_HANGUL_V1:
        return Composed("lang", flags=c.flags, verdict=v, cite_checked=True)
    if int(row["train_tokens"]) > int(seq_len):
        return Composed("seq_over", flags=c.flags, verdict=v, cite_checked=True)
    return Composed(None, c.new, c.thought, c.flags, verdict=v, cite_checked=True)


def _judge2(
    rec: Mapping[str, Any], row: Mapping[str, Any], stage: int, *, max_new: int, seq_len: int, kind: str, facts_keep_min: float,
    passage: bool, lang_ref: str | None,
) -> Composed:  # fmt: skip
    """srt-2 의 차례 6~9(§34.13 ④ — 떨어져도 new = A′ 를 실어 보냄: 보고 outcomes cand 재료 · 채택은 reason None 만 봄) — 대상은 A′(답 줄 기록 = 답 줄 뺀 풀이 부분 · 자유 글 = 전부). lang 기준 글은 srt-1 과 같음(§34.12 ② 1)."""
    c = _compose2(rec, row, stage, max_new=max_new, kind=kind, facts_keep_min=facts_keep_min)
    user = SR.turns(rec)[0]  # type: ignore[index]
    if c.reason is not None or c.new is None:
        if (
            c.stage == 5 and c.reason == "cites_hidden_context"
        ):  # 보고 hit — 지금 채택의 V2 가 본 A 의 풀이 부분(진단용 조각)
            body5 = SR.rationale_text(str(row.get("raw") or ""), kind)
            return Composed(c.reason, c.new, c.thought, c.flags, c.verdict, c.cite_checked, c.cite_groups, stage=5,
                            hits=tuple((5, g, t) for g, t in hidden_cite_spans_v3(body5, user, passage=passage, extra=False)))  # fmt: skip
        return c
    v = c.verdict
    if int(row["resp_tokens"]) > SRT_RESPONSE_MAX_V1:  # 6
        return Composed(
            "too_long", c.new, c.thought, (*c.flags, "too_long_response"), verdict=v, stage=6
        )
    body = SR.rationale_text(c.new, kind)
    cited = hidden_cites_v3(body, user, passage=passage)
    if cited:  # 7
        return Composed("cites_hidden_context", c.new, c.thought, c.flags, verdict=v, cite_checked=True, cite_groups=cited, stage=7,
                        hits=tuple((7, g, t) for g, t in hidden_cite_spans_v3(body, user, passage=passage)))  # fmt: skip
    us = R.hangul_share(user) if lang_ref is None else R.hangul_share(lang_ref)
    if us is None and lang_ref is not None:
        us = R.hangul_share(user)
    bs = R.hangul_share(body)
    if (
        us is not None and us >= K.RW_MIN_HANGUL_V1 and bs is not None and bs < K.RW_MIN_HANGUL_V1
    ):  # 8
        return Composed("lang", c.new, c.thought, c.flags, verdict=v, cite_checked=True, stage=8)
    if int(row["train_tokens"]) > int(seq_len):  # 9
        return Composed(
            "seq_over", c.new, c.thought, c.flags, verdict=v, cite_checked=True, stage=9
        )
    return Composed(None, c.new, c.thought, c.flags, verdict=v, cite_checked=True)


def thought_diag(
    rec: Mapping[str, Any], row: Mapping[str, Any], *, passage: bool = True
) -> dict[str, Any] | None:
    """srt-2 진단 셈 하나(§34.13 ⑥ diag — 판정 아님): 닫힌 생각 칸이 하나인 생성의 다듬은 생각 글 P 에 srt-1 이 보던 셋을 걸었다면 —
    v3 = 걸렸을 꼴(SRW_HIDDEN_CITE_V3 · 꼴 P 는 그 기록의 지금 규칙) · lang_low = P 한글 몫 < RW_MIN_HANGUL_V1(글자 없으면 None) ·
    special = P 에 SRT_SPECIAL_V1 글자. 칸이 없거나·둘 이상·안 닫힘·잘림·보내지 않음이면 None(P 가 정의되지 않음 — 셈 밖)."""
    think = list(row.get("think") or [])
    if row.get("skipped") or row.get("think_unclosed") or row.get("truncated") or len(think) != 1:
        return None
    p = trim_thought(str(think[0]))
    user = SR.turns(rec)[0]  # type: ignore[index]
    hs = R.hangul_share(p)
    return {"v3": hidden_cites_v3(p, user, passage=passage), "lang_low": None if hs is None else hs < K.RW_MIN_HANGUL_V1,
            "special": has_special(p)}  # fmt: skip


def count_texts(rec: Mapping[str, Any], c: Composed, kind: str = "answer_line") -> dict[str, Any]:
    """학생 토큰으로 셀 글(옮겨 담기를 지난 것만) — 새 응답 · 생각 글 · 풀이(답 줄 기록은 답 줄 뺀 새 응답 · 자유 글은 새 응답 전부 — rsn-1) · 학습 렌더 대화."""
    assert c.new is not None
    user = SR.turns(rec)[0]  # type: ignore[index]
    return {"resp": c.new, "thought": c.thought, "rsn": SR.rationale_text(c.new, kind),
            "chat": [{"role": "user", "content": user}, {"role": "assistant", "content": c.new}]}  # fmt: skip


def annotate(
    rows: Sequence[tuple[Mapping[str, Any], dict[str, Any], int]],
    *,
    max_new: int,
    count: Any,
    chat_lens: Any,
    kind_of: Any = None,
    facts_keep_min: float = 1.0,
    rule: str = SRT_RULE_ID,
) -> None:
    """생성 줄에 학생 토큰 셈을 실음(제자리) — a_tokens(보이는 글 A) 먼저, 옮겨 담기를 지난 줄만 resp·thought·rsn·train. count·chat_lens = 학생 토크나이저.
    kind_of(rec) → answer_line | free(R-srt — selfrw 자유 글 가지; 없으면 모두 답 줄 기록 — qanswer)."""
    live = [(rec, x, st) for rec, x, st in rows if not x.get("skipped")]
    if not live:
        return
    for (_rec, x, _st), n in zip(
        live, count([str(x.get("raw") or "") for _r, x, _s in live]), strict=True
    ):
        x["a_tokens"] = int(n)
    done: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for rec, x, st in live:
        kind = "answer_line" if kind_of is None else str(kind_of(rec))
        c = compose(
            rec, x, st, max_new=max_new, kind=kind, facts_keep_min=facts_keep_min, rule=rule
        )
        if c.reason is None and c.new is not None:
            done.append((x, count_texts(rec, c, kind)))
    if not done:
        return
    resp = count([t["resp"] for _x, t in done])
    th = count([t["thought"] for _x, t in done])
    rs = count([t["rsn"] for _x, t in done])
    tr = chat_lens([t["chat"] for _x, t in done])
    for (x, _t), a, b, c2, d in zip(done, resp, th, rs, tr, strict=True):
        x.update(resp_tokens=int(a), thought_tokens=int(b), rsn_tokens=int(c2), train_tokens=int(d))
