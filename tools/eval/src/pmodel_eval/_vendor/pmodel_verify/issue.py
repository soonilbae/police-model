# vendored from: packages/pmodel-verify/src/pmodel_verify/issue.py
# sha256: c6132376e8047fd45390fe7f62c305142c559c9e7e1969e493d81190a31b01eb
# SPDX-License-Identifier: Apache-2.0
"""`issue-1` — 쟁점 극성 + 참조조문 복합 보상(trainset 계약 §6.1 T1, 갈래 set_f1).

답 줄 꼴 「판단: 긍정|부정 / 참조조문: <조>, …」. 판단이 틀리거나 긍정·부정을 둘 다 쓰거나 아무것도 쓰지 않으면 0,
맞으면 참조조문 열쇠 집합의 F1(`set-f1-1` 의 article 과 같은 공용 정규화). match = 판단이 맞고 F1 이 1.
극성만으로는 우연 정답률이 50% 라 이 검증기는 언제나 참조조문을 함께 봄.
기대 값 = {polarity: 긍정|부정, articles: [조…]} 또는 같은 꼴의 글.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from . import answer_line as _al
from . import norms as _n
from .registry import VerifyResult

DEPS = ("norms.py", "answer_line.py")
ANSWER_FORMAT = "답: 판단: 긍정|부정 / 참조조문: <조>, …"
POLARITIES = ("긍정", "부정")
_REF = re.compile(r"참조\s*조문\s*[:：]")
_JUDGE = re.compile(r"판단\s*[:：]")


def _split(line: str) -> tuple[str, str]:
    """(판단 부분, 참조조문 부분)."""
    line = _n.nfc(line)
    m = _REF.search(line)
    head, refs = (line[: m.start()], line[m.end() :]) if m else (line, "")
    j = _JUDGE.search(head)
    if j:
        head = head[j.end() :]
    head = head.split("/", 1)[0]
    return head, refs


def _polarity(head: str) -> str | None:
    found = [p for p in POLARITIES if p in head]
    return found[0] if len(found) == 1 else None


def parse(answer: str, args: Mapping[str, Any] | None = None) -> tuple[str, set[str]] | None:
    """답 줄 → (극성, 참조조문 열쇠 집합). 답 줄이 없거나 극성이 하나로 정해지지 않으면 None."""
    line = _al.extract(answer)
    if line is None:
        return None
    head, refs = _split(line)
    pol = _polarity(head)
    return None if pol is None else (pol, _n.item_keys(refs, "article"))


def _expected(expected: Any) -> tuple[str | None, set[str]]:
    if isinstance(expected, Mapping):
        pol = str(expected.get("polarity", ""))
        arts = expected.get("articles") or []
        return (pol if pol in POLARITIES else None), _n.item_keys(arts, "article")
    head, refs = _split(str(expected))
    return _polarity(head), _n.item_keys(refs, "article")


def verify(answer: str, expected: Any, args: Mapping[str, Any] | None = None) -> VerifyResult:
    want_pol, want_arts = _expected(expected)
    if want_pol is None:
        return VerifyResult(False, 0.0, {"reason": "expected_unparsed"})
    line = _al.extract(answer)
    if line is None:
        return VerifyResult(False, 0.0, {"reason": "no_answer_line"})
    head, refs = _split(line)
    pol = _polarity(head)
    if pol is None:
        return VerifyResult(False, 0.0, {"reason": "polarity_undetermined"})
    if pol != want_pol:
        return VerifyResult(False, 0.0, {"reason": "polarity_wrong"})
    score = _n.f1(_n.item_keys(refs, "article"), want_arts)
    return VerifyResult(score == 1.0, score, {"polarity": pol})


def gold(expected: Any, args: Mapping[str, Any] | None = None) -> str:
    if isinstance(expected, Mapping):
        arts = expected.get("articles") or []
        return f"답: 판단: {expected.get('polarity')} / 참조조문: {', '.join(arts)}"
    return f"답: {expected}"
