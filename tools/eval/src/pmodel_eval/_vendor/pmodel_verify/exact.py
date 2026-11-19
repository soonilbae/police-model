# vendored from: packages/pmodel-verify/src/pmodel_verify/exact.py
# sha256: 008c6b96cfc5a8c3b14bbd376f23805d3ffcb7754cd8b6fb8db3ebbc594564f7
# SPDX-License-Identifier: Apache-2.0
"""`exact-1` — 답 줄을 정규화해 기대 값과 같으면 일치(trainset 계약 §6.1, 갈래 exact_match).

인수 `norm` ∈ {text, number, article, date}(공용 정규화 `norms.py`). 기대 값도 같은 정규화를 거침.
article: 답 줄의 조 언급이 정확히 하나여야 하고, 기대 열쇠에 법령 이름이 없으면(「제5조」) 조 부분만 대조.
date: 글 전체가 날짜 하나여야 함(연도 없음·없는 날·뒤 말 붙음·두 날짜는 불일치).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from . import answer_line as _al
from . import norms as _n
from .registry import VerifyResult

DEPS = ("norms.py", "answer_line.py")
ANSWER_FORMAT = "답: <값>"


def _text(s: str) -> str | None:
    return _n.text_norm(s) or None


NORMS: Mapping[str, Callable[[str], str | None]] = {
    "text": _text,
    "number": _n.num_norm,
    "article": _n.article_norm,
    "date": _n.date_norm,
}


def _norm_of(args: Mapping[str, Any] | None) -> str:
    norm = str((args or {}).get("norm", ""))
    if norm not in NORMS:
        raise ValueError(f"exact-1: 인수 norm = {norm!r} — {' | '.join(NORMS)} 가운데 하나")
    return norm


def parse(answer: str, args: Mapping[str, Any] | None = None) -> str | None:
    """답 줄 → 정규화 값(없거나 그 꼴로 읽히지 않으면 None) — format-1 이 같은 함수를 씀."""
    line = _al.extract(answer)
    return None if line is None else NORMS[_norm_of(args)](line)


def verify(answer: str, expected: Any, args: Mapping[str, Any] | None = None) -> VerifyResult:
    norm = _norm_of(args)
    want = NORMS[norm](str(expected))
    if want is None:
        return VerifyResult(False, 0.0, {"norm": norm, "reason": "expected_unparsed"})
    line = _al.extract(answer)
    if line is None:
        return VerifyResult(False, 0.0, {"norm": norm, "reason": "no_answer_line"})
    got = NORMS[norm](line)
    if got is None:
        return VerifyResult(False, 0.0, {"norm": norm, "reason": "answer_unparsed"})
    ok = _n.article_equal(got, want) if norm == "article" else got == want
    return VerifyResult(ok, 1.0 if ok else 0.0, {"norm": norm, "got": got})


def gold(expected: Any, args: Mapping[str, Any] | None = None) -> str:
    """기대 값을 정답 꼴 출력으로 렌더(생산자 postcheck `reward.gold_passes` 가 다시 돌림)."""
    _norm_of(args)
    return f"답: {expected}"
