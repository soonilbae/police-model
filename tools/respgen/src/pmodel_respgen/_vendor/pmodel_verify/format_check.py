# vendored from: packages/pmodel-verify/src/pmodel_verify/format_check.py
# sha256: f81cde216be31abff7d6e02956e49c91e39b13700f51b5423d83454b0120c1b3
# SPDX-License-Identifier: Apache-2.0
"""`format-1` — 형식 보상(대조 갈래 전용 — config `rl.control_arms` 의 format_reward, trainset 계약 §6.1).

답 줄이 있고 그 과제의 꼴로 읽히면 1(정답 여부와 무관), 아니면 0. 인수 `of` = 대상 검증기 이름(exact-1·set-f1-1·issue-1·mrc-1·mcq-1),
`of_args` = 그 검증기의 인수. 읽기 규칙은 대상 검증기의 `parse` 를 그대로 씀. 기대 값은 보지 않음.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from . import exact as _exact
from . import issue as _issue
from . import mcq as _mcq
from . import mrc as _mrc
from . import set_f1 as _set
from .registry import VerifyResult

DEPS = (
    "norms.py",
    "answer_line.py",
    "exact.py",
    "set_f1.py",
    "issue.py",
    "mrc.py",
    "mcq.py",
)
ANSWER_FORMAT = "답: <대상 과제의 꼴>"
PARSERS: Mapping[str, Callable[[str, Mapping[str, Any] | None], object]] = {
    "exact-1": _exact.parse,
    "set-f1-1": _set.parse,
    "issue-1": _issue.parse,
    "mrc-1": _mrc.parse,
    "mcq-1": _mcq.parse,
}


def _target(args: Mapping[str, Any] | None) -> tuple[str, Mapping[str, Any]]:
    a = args or {}
    of = str(a.get("of", ""))
    if of not in PARSERS:
        raise ValueError(f"format-1: 인수 of = {of!r} — {' | '.join(PARSERS)} 가운데 하나")
    return of, a.get("of_args") or {}


def verify(answer: str, expected: Any, args: Mapping[str, Any] | None = None) -> VerifyResult:
    of, of_args = _target(args)
    ok = PARSERS[of](answer, of_args) is not None
    return VerifyResult(ok, 1.0 if ok else 0.0, {"of": of})


def gold(expected: Any, args: Mapping[str, Any] | None = None) -> str:
    of, of_args = _target(args)
    mod = {"exact-1": _exact, "set-f1-1": _set, "issue-1": _issue, "mrc-1": _mrc, "mcq-1": _mcq}[of]
    return mod.gold(expected, of_args)
