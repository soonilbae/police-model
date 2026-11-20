# vendored from: packages/pmodel-verify/src/pmodel_verify/mrc.py
# sha256: b83b252084908dee759caec086e2517f0759418630a741d06e6d65c2123b7fd9
# SPDX-License-Identifier: Apache-2.0
"""`mrc-1` — 기계독해 스팬·「답 없음」(trainset 계약 §6.1 T3, 갈래 exact_match).

기대가 스팬(글 하나 또는 여럿)이면 답 줄이 `text` 정규화 뒤 그 가운데 하나와 같아야 함(「답 없음」 답은 불일치).
기대가 「답 없음」(인수 `unanswerable = true` 또는 기대 글이 고정 문구 `abstain-1`)이면 답 줄이 그 고정 문구여야 함.
「늘 답 없음」 전략의 기대 보상은 실행 몫 규칙(생산자 계약 §6.3)이 0.25 미만으로 묶음 — 이 검증기는 과제 하나만 봄.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import answer_line as _al
from . import norms as _n
from .registry import VerifyResult

DEPS = ("norms.py", "answer_line.py")
ANSWER_FORMAT = "답: <지문 스팬> | 답: " + _n.ABSTAIN_1

ABSTAIN = "abstain"


def parse(answer: str, args: Mapping[str, Any] | None = None) -> str | None:
    """답 줄 → `abstain`(고정 문구) 또는 정규화한 스팬 글. 답 줄이 없으면 None."""
    line = _al.extract(answer)
    if line is None:
        return None
    if _n.is_abstain(line):
        return ABSTAIN
    return _n.text_norm(line) or None


def _unanswerable(expected: Any, args: Mapping[str, Any] | None) -> bool:
    if (args or {}).get("unanswerable") is True:
        return True
    return isinstance(expected, str) and _n.is_abstain(expected)


def _spans(expected: Any) -> set[str]:
    xs = [expected] if isinstance(expected, str) else list(expected or [])
    return {t for t in (_n.text_norm(str(x)) for x in xs) if t}


def verify(answer: str, expected: Any, args: Mapping[str, Any] | None = None) -> VerifyResult:
    unans = _unanswerable(expected, args)
    spans = set() if unans else _spans(expected)
    if not unans and not spans:
        return VerifyResult(False, 0.0, {"reason": "expected_unparsed"})
    got = parse(answer)
    if got is None:
        return VerifyResult(False, 0.0, {"reason": "no_answer_line"})
    ok = got == ABSTAIN if unans else (got != ABSTAIN and got in spans)
    return VerifyResult(ok, 1.0 if ok else 0.0, {"unanswerable": unans})


def gold(expected: Any, args: Mapping[str, Any] | None = None) -> str:
    if _unanswerable(expected, args):
        return f"답: {_n.ABSTAIN_1}"
    first = expected if isinstance(expected, str) else list(expected)[0]
    return f"답: {first}"
