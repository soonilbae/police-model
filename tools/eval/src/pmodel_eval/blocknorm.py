# SPDX-License-Identifier: Apache-2.0
"""차단목록 파생 층의 정규화 `norm` 판 1(docs/tools/pbench.md §4.3). 소비자 mix 가 같은 함수의 사본을 갖는다(대조 시험 PB-10).

판 1: NFC → str.casefold() → 유니코드 공백(str.isspace) 전부 지움 → 유니코드 범주 P*(문장부호) 글자 지움.
v1 교훈(dsm/pipeline/dsm_core/blocklist.py 머리말): 정규화 한 글자가 쓰는 쪽과 읽는 쪽에서 갈리면 차단이 조용히 0 이 된다 —
그래서 판 이름(`NORM_VERSION`)을 blocklist.json 에 적고 소비자는 모르는 판을 거부한다.
"""

from __future__ import annotations

import hashlib
import unicodedata

NORM_VERSION = "norm-1"
SEP = "␞"  # ␞ — 질문과 정답을 잇는 자리표(정규화 뒤에 붙임)
KEY_RULE = "sha256(norm(question)) | sha256(norm(question) + '␞' + norm(answer.text))"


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


TITLE_KEY_RULE = " | sha256('title_answer␞' + norm(title) + '␞' + norm(answer.text))"


norm1 = norm  # 계약 이름 「norm-1」의 별칭(시험·소비자 사본이 이 이름으로 찾음)
