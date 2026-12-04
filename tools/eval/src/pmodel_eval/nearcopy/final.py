# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N803, N806, SIM300 — 출처 파일의 별칭·기호를 바이트 그대로 둠
"""pbench `final.py` 의 공용 사본(eval leakprint — docs/tools/eval.md §48.2 ①). 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/final.py 의 sha, compare_key.
상수 줄·함수 소스가 출처와 한 글자도 다르지 않아야 한다 — 시험 tests/test_leakprint.py::test_copies_equal_pbench_source(sha256 대조).
"""

from __future__ import annotations

import hashlib

from . import norm as N
from . import qaunits as Q


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def compare_key(question: str, options: list[str], *, exam: bool) -> str:
    """§20.3 ③ 대조 글의 정규화 해시 — 기출 = 줄기 + 정렬한 보기(norm-1), 그 밖 = 질문. S1 은 정확 일치 열쇠로만 씀."""
    if exam:
        text = N.norm(question) + Q.Q_SEP + Q.OPT_SEP.join(sorted(N.norm(o) for o in options))
    else:
        text = N.norm(question)
    return "sha256:" + sha(text)
