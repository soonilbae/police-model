# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N803, N806, SIM300 — 출처 파일의 별칭·기호를 바이트 그대로 둠
"""pbench `gen.py` 의 공용 사본(eval leakprint — docs/tools/eval.md §48.2 ①). 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/gen.py 의 _strip_by_hash.
상수 줄·함수 소스가 출처와 한 글자도 다르지 않아야 한다 — 시험 tests/test_leakprint.py::test_copies_equal_pbench_source(sha256 대조).
"""

from __future__ import annotations

from typing import Any

from . import near as NR


def _strip_by_hash(
    stem: str, aff: tuple[dict[str, Any] | None, dict[str, Any] | None]
) -> str | None:
    """색인에 적힌 틀 조각 해시(글자 수 + sha256)와 맞는 머리·꼬리를 떼서 돌려줌 — 맞는 것이 없거나 다 지워지면 None."""
    head, tail = aff
    s = stem
    cut = False
    if head and len(s) >= head["chars"] and NR.sha(s[: head["chars"]]) == head["sha256"]:
        s = s[head["chars"] :]
        cut = True
    if tail and len(s) >= tail["chars"] and NR.sha(s[len(s) - tail["chars"] :]) == tail["sha256"]:
        s = s[: len(s) - tail["chars"]]
        cut = True
    return s if cut and s else None
