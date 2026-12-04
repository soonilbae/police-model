# SPDX-License-Identifier: Apache-2.0
# ruff: noqa — 출처 파일(pbench)의 별칭·기호·서식을 바이트 그대로 둠(생성된 사본)
"""pbench `norm.py` 의 공용 사본(mix ndb-1 — docs/tools/mix.md §54.1). 생성된 파일 — 손으로 고치지 않는다.

출처 = tools/pbench/src/pmodel_pbench/norm.py 의 NORM_VERSION, SEP, norm, key_question, key_question_answer, key_title_answer.
다시 만들기 `python -m pmodel_mix toolspec --sync-copies` · 대조 `toolspec --check` · 시험 tests/test_mix_ndb.py(소스 sha256).
"""

from __future__ import annotations

import hashlib
import unicodedata

NORM_VERSION = "norm-1"
SEP = "␞"  # ␞ — 질문과 정답을 잇는 자리표(정규화 뒤에 붙임)


def norm(s: str) -> str:
    t = unicodedata.normalize("NFC", s).casefold()
    return "".join(
        ch for ch in t if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    )


def key_question(question: str) -> str:
    return "sha256:" + hashlib.sha256(norm(question).encode("utf-8")).hexdigest()


def key_question_answer(question: str, answer: str) -> str:
    return (
        "sha256:"
        + hashlib.sha256((norm(question) + SEP + norm(answer)).encode("utf-8")).hexdigest()
    )


def key_title_answer(title: str, answer: str) -> str:
    """판 2 — 제목 + 정답. 질문 문자열은 넣지 않는다(법령 이름이 열쇠에 남지 않게)."""
    return (
        "sha256:"
        + hashlib.sha256(
            ("title_answer" + SEP + norm(title) + SEP + norm(answer)).encode("utf-8")
        ).hexdigest()
    )
