# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K·R·SR)
"""교사 생각 켬 `srt-1`(respgen.md §34.3 — 계약 상수) 의 판정·옮겨 담기 — 판 5 `qanswer`(§35.12 ① ② — R-qg3)가 1차(srj-1)·2차(srw-3 답 줄 가지) 앞뒤에 씀.

〔R-qg3 — 구현 위치〕 §34 의 구현 회차 R-srt(selfrw 갈래 teacher_thinking)는 아직 없다. 이 모듈은 §34.3 ③~⑤ 를 **답 줄 기록 한 갈래**로 옮긴 것이고,
selfrw 의 채택 함수(selfrules.accept_rejection · accept)를 그대로 부른다(복제하지 않음). R-srt 가 selfrw 에 같은 규칙을 넣을 때는 이 모듈을
불러 쓰면 된다(상수 SRT_* · SRW_HIDDEN_CITE_V3 · trim_thought · judge).

판정 순서(처음 걸린 하나 — §34.3 ③ 앞 판정 → 지금 채택 순서 → ④ 옮겨 담기 → ⑤ 이어 판정):
  prompt_too_long(엔진에 보내지 않음) → too_long(출력이 think_max_new 에서 잘림 — 닫히지 않은 생각 칸 포함) → think_leak(생각 칸 둘 이상) →
  think_leak(보이는 글 A 에 생각 표지·특수 토큰 글자) → too_long(A 의 학생 토큰 > max_new) → [1차 srj-1 accept_rejection | 2차 srw-3 accept(답 줄 가지)]
  → think_leak(생각 글 P 에 특수 토큰 글자 — 지우지 않음) → too_long(새 응답 학생 토큰 > SRT_RESPONSE_MAX_V1) → cites_hidden_context(V3 — 새 응답 전체,
  답 줄 뺀 글) → lang(답 줄 뺀 새 응답의 한글 몫 < RW_MIN_HANGUL_V1 — 사용자 턴이 한글일 때) → seq_over(학생 학습 렌더 토큰 > seq_len).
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


def compose(
    rec: Mapping[str, Any],
    row: Mapping[str, Any],
    stage: int,
    *,
    max_new: int,
    kind: str = "answer_line",
    facts_keep_min: float = 1.0,
) -> Composed:
    """생성 줄 하나(raw = 보이는 글 A · think = 엔진이 떼어 낸 생각 칸 목록 · truncated · think_unclosed · a_tokens) → 새 응답까지.
    stage 1 = srj-1(accept_rejection) · stage 2 = srw-3 — kind answer_line(qanswer·selfrw 답 줄 기록 — 사실 보존은 쓰이지 않음) |
    free(R-srt — selfrw 자유 글 가지: facts_keep_min 으로 사실 보존을 A 로 — 34.3 ⑤ 「최종 답 글 A′ 만으로」, 자유 글은 A′ = A)."""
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
) -> Composed:
    """compose → 새 응답 길이(SRT_RESPONSE_MAX_V1) → 숨은 근거 V3 → lang → seq_over. 통과면 reason None.
    qanswer(기본) = 답 줄 기록 · 꼴 P 언제나 · lang 기준 = 사용자 턴의 한글 몫. R-srt(selfrw) = kind·passage 는 지금 규칙, lang 기준 =
    lang_ref(지금 규칙의 참고 글 — 답 줄 기록은 원 응답의 풀이, 자유 글은 원 응답)의 한글 몫 · 그 글에 글자가 없으면(답 줄뿐인 원 응답) 사용자 턴."""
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
        c = compose(rec, x, st, max_new=max_new, kind=kind, facts_keep_min=facts_keep_min)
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
