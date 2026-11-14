# vendored from: packages/pmodel-verify/src/pmodel_verify/qa_roundtrip.py
# sha256: 6202225a1b76150b49e017a5e7d946ce3aed92424d9703dd1d5f884a7c81433d
# SPDX-License-Identifier: Apache-2.0
"""`qa-roundtrip-1` — CPT 문답 왕복 일치 규칙(옛 `qagen.qakit.roundtrip_match` 의 **동작 그대로**).

왕복 답이 코드 정답과 맞는지(계약 상수 — 정규화 `norm1` 뒤 같음, 구절 꼴은 포함 관계 허용).
span·value·mcq 꼴: 같거나, 한쪽이 다른 쪽에 들어 있고 짧은 쪽이 긴 쪽의 60% 이상(「6시간」 ↔ 「6시간으로 한다」). 참거짓: 「참」·「거짓」 일치.
객관식: 정답 보기의 글 또는 번호표(①~④). 목록: 항목 수가 같고 항목마다 정규화 글이 서로 들어 있음. 응용: 코드 정답 「예」·「아니오」 — 답의 첫 낱말만 봄.
표준 라이브러리만. 이 규칙을 바꾸려면 **새 이름**(`qa-roundtrip-2` …)으로 더한다 — 이름·판이 레코드 `verifier_ref` 에 남기 때문(엔진 설계 §E6).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

from .registry import VerifyResult

#: 왕복 답이 코드 정답을 품을 때 허용하는 덧붙임 글자 수(계약 상수 — 파일럿 분포로 다음 판 조정)
ROUNDTRIP_EXTRA_CHARS = 20


def _norm1(s: str) -> str:
    """비교용 — NFC·소문자·공백·문장부호 제거(pbench·mix 의 norm-1 과 같은 규칙)."""
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


def _answer_norm(s: str) -> str:
    return _norm1(re.sub(r"^\s*(?:[①-⑳]|\(?\d{1,2}[.)]|[가-하][.)])\s*", "", s.strip()))


def roundtrip_match(
    form: str, got: str, expected: str, *, options: Sequence[Mapping[str, str]] = ()
) -> bool:
    """왕복 답이 코드 정답과 맞는지 — 모듈 설명 참고."""
    g, e = _answer_norm(got), _answer_norm(expected)
    if form == "truefalse":
        return g.rstrip("다.") == e.rstrip("다.") and bool(g)
    if form == "application" and e in ("예", "아니오"):
        # 판 3.2 — 응용은 기준 충족 여부 판단(코드 정답 「예」·「아니오」). 첫 낱말만 보고 「아니요」·「네」·「충족합니다」도 같은 뜻으로 받음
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
    if (
        e in g
    ):  # 모델이 정답에 말을 덧붙임(「6시간으로 한다」) — 덧붙임이 20자 안일 때만(길게 늘어놓은 답에 우연히 든 경우는 불일치)
        return len(g) - len(e) <= ROUNDTRIP_EXTRA_CHARS
    return g in e and len(g) >= 2 and len(g) >= 0.6 * len(e)


def verify(answer: str, expected: str, args: Mapping[str, Any] | None = None) -> VerifyResult:
    """등록 꼴 `fn(answer, expected, args) -> VerifyResult` — `args = {form, options?}`."""
    a = args or {}
    ok = roundtrip_match(
        str(a.get("form", "")), answer, expected, options=tuple(a.get("options") or ())
    )
    return VerifyResult(ok, 1.0 if ok else 0.0, {"form": a.get("form")})
