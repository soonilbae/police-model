# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, N803, N806, SIM300 — 출처 파일의 별칭·기호를 바이트 그대로 둠
"""pbench `final.py` 의 공용 사본(eval leakprint — docs/tools/eval.md §48.2 ①). 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/final.py 의 sha, eval_ref, item_unit_id, compare_key(eval_ref·item_unit_id = EV-leak2 — eval.md §50 ④ 식별식 통일).
상수 줄·함수 소스가 출처와 한 글자도 다르지 않아야 한다 — 시험 tests/test_leakprint.py::test_copies_equal_pbench_source(sha256 대조).
"""

from __future__ import annotations

import hashlib
from typing import Any

from . import norm as N
from . import qaunits as Q


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def eval_ref(unit_id: str) -> str:
    """prep §17.7 — sha256(평가 unit_id) 앞 12자. 평가 문항을 글 없이 가리킴."""
    return sha(unit_id)[:12]


def item_unit_id(it: dict[str, Any]) -> str:
    """eval_ref 의 재료 — 외부 문항은 평가 목록의 record 단위 id, 채점형 후보 문항은 문항 id(평가 목록 밖이라 단위가 따로 없고 id 가 과제까지 담아 유일함)."""
    return f"record:{it['id']}" if it.get("_role_kind") == "external" else str(it["id"])


def compare_key(question: str, options: list[str], *, exam: bool) -> str:
    """§20.3 ③ 대조 글의 정규화 해시 — 기출 = 줄기 + 정렬한 보기(norm-1), 그 밖 = 질문. S1 은 정확 일치 열쇠로만 씀."""
    if exam:
        text = N.norm(question) + Q.Q_SEP + Q.OPT_SEP.join(sorted(N.norm(o) for o in options))
    else:
        text = N.norm(question)
    return "sha256:" + sha(text)
