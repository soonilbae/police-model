# vendored from: packages/pmodel-verify/src/pmodel_verify/mcq.py
# sha256: 334f15c392231594510ddfbd1973f49e311e2e75f14169ff30406093752848ee
# SPDX-License-Identifier: Apache-2.0
"""`mcq-1` — 보기 문자 하나를 뽑아 정답 문자와 대조(trainset 계약 §6.1 — 보상에 쓰지 않음, 평가 채점·지시학습 점검만).

답 줄은 보기 문자 하나(「B」·「(B)」·「B.」·「2번」·「②」 — NFKC 로 원 숫자는 숫자) 또는 「<문자>. <보기 글>」.
보기 글을 함께 쓰면 인수 `options = [{key, text}…]` 가 있을 때 그 문자의 보기 글과 `text` 정규화 뒤 같아야 함.
문자가 둘이거나(「A 또는 B」·「A, B」) 문자 앞에 다른 글이 있으면 읽지 않음(불일치). 우연 정답률 = 1/보기 수.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Any

from . import answer_line as _al
from . import norms as _n
from .registry import VerifyResult

DEPS = ("norms.py", "answer_line.py")
ANSWER_FORMAT = "답: <보기 문자>"
_KO = "가나다라마바사아자차카타파하"
_CHOICE = re.compile(
    rf"^[(\[]?\s*([A-Za-z]|\d{{1,2}}|[{_KO}])\s*[)\]]?\s*(?:번)?\s*(?:[.．:：)]\s*(.*))?$"
)


def _key(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip().upper()


def parse_choice(line: str) -> tuple[str, str] | None:
    """(문자, 뒤 보기 글) — 읽히지 않으면 None."""
    t = unicodedata.normalize("NFKC", _n.nfc(line)).strip()
    m = _CHOICE.match(t)
    if not m:
        return None
    return m.group(1).upper(), (m.group(2) or "").strip()


def parse(answer: str, args: Mapping[str, Any] | None = None) -> str | None:
    line = _al.extract(answer)
    if line is None:
        return None
    c = parse_choice(line)
    return None if c is None else c[0]


def verify(answer: str, expected: Any, args: Mapping[str, Any] | None = None) -> VerifyResult:
    want = _key(str(expected))
    if not want:
        return VerifyResult(False, 0.0, {"reason": "expected_unparsed"})
    line = _al.extract(answer)
    if line is None:
        return VerifyResult(False, 0.0, {"reason": "no_answer_line"})
    c = parse_choice(line)
    if c is None:
        return VerifyResult(False, 0.0, {"reason": "answer_unparsed"})
    key, text = c
    if key != want:
        return VerifyResult(False, 0.0, {"got": key})
    opts = {
        _key(str(o.get("key", ""))): str(o.get("text", ""))
        for o in (args or {}).get("options") or []
    }
    if text and key in opts and _n.text_norm(text) != _n.text_norm(opts[key]):
        return VerifyResult(False, 0.0, {"got": key, "reason": "option_text_mismatch"})
    return VerifyResult(True, 1.0, {"got": key})


def gold(expected: Any, args: Mapping[str, Any] | None = None) -> str:
    return f"답: {expected}"
