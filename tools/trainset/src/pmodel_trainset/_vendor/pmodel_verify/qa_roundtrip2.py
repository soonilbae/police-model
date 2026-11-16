# vendored from: packages/pmodel-verify/src/pmodel_verify/qa_roundtrip2.py
# sha256: 28ec9185acd2049cb59850006ef382e0c0fadc6d95d9e0566f91508581de05d4
# SPDX-License-Identifier: Apache-2.0
"""`qa-roundtrip-2` — CPT 문답 왕복 일치 규칙 판 2(판 vf-3, trainset 구현 회차 2 보고의 결함 고침).

`qa-roundtrip-1` 과 다른 곳 **하나**: 답 앞 목록 기호를 떼는 규칙.
- 판 1 은 `[가-하][.)]` 범위(그 사이 **모든 음절**)를 기호로 보고 떼어 「참.」「예.」 같은 한 글자 + 마침표 답을 빈 글로 만들었다
  (참거짓 왕복이 늘 불일치 — 사전 검증 셋 `qa_roundtrip_1` 의 경계 항목에 박제).
- 판 2 는 열거 글자 열넷(「가나다라마바사아자차카타파하」 — derive 판시사항 분절과 같은 목록)·원문자 ①~⑳·「1.」「(1)」「1)」만 기호로 보고,
  **떼고 남는 글이 없으면 떼지 않는다**(「가.」「1.」 하나만 답한 경우 그 글자가 답).
나머지(정규화·꼴별 판정·덧붙임 20 글자)는 판 1 과 같다. 표준 라이브러리만, 다른 모듈에 기대지 않음(`DEPS` 없음 — 지문 = 이 파일 본문 sha).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

from .registry import VerifyResult

#: 왕복 답이 코드 정답을 품을 때 허용하는 덧붙임 글자 수(판 1 과 같은 계약 상수)
ROUNDTRIP_EXTRA_CHARS = 20
ANSWER_FORMAT = "<왕복 답 글 전체 — 답 줄 추출 없음>"
#: 목록 기호로 보는 열거 글자(판 2 — 범위가 아니라 목록)
MARKS = "가나다라마바사아자차카타파하"
_LEAD = re.compile(rf"^\s*(?:[①-⑳]|\(?\d{{1,2}}[.)]|[{MARKS}][.)])\s*")


def _norm1(s: str) -> str:
    """비교용 — NFC·소문자·공백·문장부호 제거(pbench·mix 의 norm-1 과 같은 규칙)."""
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


def strip_lead(s: str) -> str:
    """앞 목록 기호를 뗌 — 떼고 남는 글이 없으면 그대로(판 2)."""
    t = s.strip()
    m = _LEAD.match(t)
    if m is None:
        return t
    rest = t[m.end() :]
    return rest if rest.strip() else t


def _answer_norm(s: str) -> str:
    return _norm1(strip_lead(s))


def roundtrip_match(
    form: str, got: str, expected: str, *, options: Sequence[Mapping[str, str]] = ()
) -> bool:
    """왕복 답이 코드 정답과 맞는지 — 앞 기호 떼기만 판 1 과 다름(모듈 설명)."""
    g, e = _answer_norm(got), _answer_norm(expected)
    if form == "truefalse":
        return g.rstrip("다.") == e.rstrip("다.") and bool(g)
    if form == "application" and e in ("예", "아니오"):
        first = re.split(r"[\s.,。:;—\-]+", got.strip())[0] if got.strip() else ""
        yes = first in (
            "예",
            "네",
            "그렇다",
            "그렇습니다",
            "충족",
            "충족합니다",
            "해당",
            "해당합니다",
        )
        no = first in (
            "아니오",
            "아니요",
            "아니다",
            "아닙니다",
            "불충족",
            "충족하지",
            "해당하지",
            "아님",
        )
        return (yes and e == "예") or (no and e == "아니오")
    if form == "mcq4":
        key = next((o["key"] for o in options if _norm1(o["text"]) == e), None)
        if key and _norm1(got).startswith(_norm1(key)) and len(_norm1(got)) <= len(_norm1(key)) + 2:
            return True
    if form == "list_question":
        gi = [_answer_norm(x) for x in re.split(r"\n+", got.strip()) if x.strip()]
        ei = [_answer_norm(x) for x in re.split(r"\n+", expected.strip()) if x.strip()]
        return len(gi) == len(ei) and all(
            a and b and (a in b or b in a) for a, b in zip(gi, ei, strict=True)
        )
    if not g or not e:
        return False
    if g == e:
        return True
    if e in g:
        return len(g) - len(e) <= ROUNDTRIP_EXTRA_CHARS
    return g in e and len(g) >= 2 and len(g) >= 0.6 * len(e)


def verify(answer: str, expected: str, args: Mapping[str, Any] | None = None) -> VerifyResult:
    """등록 꼴 `fn(answer, expected, args) -> VerifyResult` — `args = {form, options?}`."""
    a = args or {}
    ok = roundtrip_match(
        str(a.get("form", "")), answer, expected, options=tuple(a.get("options") or ())
    )
    return VerifyResult(ok, 1.0 if ok else 0.0, {"form": a.get("form")})


def gold(expected: Any, args: Mapping[str, Any] | None = None) -> str:
    """정답 꼴 출력 = 기대 글 그대로(답 줄 없음)."""
    return str(expected)
