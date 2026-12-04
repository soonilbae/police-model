# SPDX-License-Identifier: Apache-2.0
# ruff: noqa — 출처 파일(pbench)의 별칭·기호·서식을 바이트 그대로 둠(생성된 사본)
"""pbench `final.py` 의 공용 사본(mix ndb-1 — docs/tools/mix.md §54.1). 생성된 파일 — 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/final.py 의 sha, compare_key.
다시 만들기 `python -m pmodel_mix toolspec --sync-copies` · 대조 `toolspec --check` · 시험 tests/test_mix_ndb.py(소스 sha256).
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
