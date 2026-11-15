# vendored from: packages/pmodel-verify/src/pmodel_verify/set_f1.py
# sha256: 79734b8ff2f743505772779edeb5edde2d7d32e37e40bdd9af29ee55a90466f6
# SPDX-License-Identifier: Apache-2.0
"""`set-f1-1` — 답 줄을 항목으로 갈라 정규화 열쇠 집합의 F1(trainset 계약 §6.1, 갈래 set_f1).

인수 `item` ∈ {article, label, charge}. match = F1 이 1, score = F1(정밀도 포함 — 항목을 많이 늘어놓으면 점수가 떨어짐).
기대 값은 항목 목록 또는 같은 꼴로 가를 글.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import answer_line as _al
from . import norms as _n
from .registry import VerifyResult

DEPS = ("norms.py", "answer_line.py")
ANSWER_FORMAT = "답: <항목>, <항목>, …"
ITEMS = ("article", "label", "charge")


def _item_of(args: Mapping[str, Any] | None) -> str:
    item = str((args or {}).get("item", ""))
    if item not in ITEMS:
        raise ValueError(f"set-f1-1: 인수 item = {item!r} — {' | '.join(ITEMS)} 가운데 하나")
    return item


def parse(answer: str, args: Mapping[str, Any] | None = None) -> set[str] | None:
    """답 줄 → 항목 열쇠 집합(답 줄이 없거나 항목이 하나도 없으면 None) — format-1 이 같은 함수를 씀."""
    line = _al.extract(answer)
    if line is None:
        return None
    keys = _n.item_keys(line, _item_of(args))
    return keys or None


def verify(answer: str, expected: Any, args: Mapping[str, Any] | None = None) -> VerifyResult:
    item = _item_of(args)
    want = _n.item_keys(expected, item)
    if not want:
        return VerifyResult(False, 0.0, {"item": item, "reason": "expected_unparsed"})
    line = _al.extract(answer)
    if line is None:
        return VerifyResult(False, 0.0, {"item": item, "reason": "no_answer_line"})
    got = _n.item_keys(line, item)
    score = _n.f1(got, want)
    return VerifyResult(score == 1.0, score, {"item": item, "n_got": len(got), "n_want": len(want)})


def gold(expected: Any, args: Mapping[str, Any] | None = None) -> str:
    _item_of(args)
    return "답: " + (expected if isinstance(expected, str) else ", ".join(expected))
