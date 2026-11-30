# SPDX-License-Identifier: Apache-2.0
"""차단목록 파생 층 열쇠 — 정규화 `norm-1`(docs/tools/pbench.md §4.3 의 문안 사본; pbench 사본과 결과가 같은지는 시험 PB-10).

norm-1: NFC → str.casefold() → 유니코드 공백(str.isspace) 전부 지움 → 유니코드 범주 P*(문장부호) 글자 지움.
열쇠: question = "sha256:" + sha256(norm(question)), question_answer = "sha256:" + sha256(norm(question) + "␞" + norm(answer)) — UTF-8.
판 2(D2-0230): title_answer = "sha256:" + sha256("title_answer" + "␞" + norm(title) + "␞" + norm(answer)) — 질문 문자열은 쓰지 않음
(pbench `norm.key_title_answer` 와 같은 규칙의 사본 — 시험 MX-08).
"""

from __future__ import annotations

import hashlib
import unicodedata

NORM_VERSION = "norm-1"
KNOWN_NORMS = (NORM_VERSION,)
SEP = "␞"  # ␞


def norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


def _h(s: str) -> str:
    return "sha256:" + hashlib.sha256(s.encode("utf-8")).hexdigest()


def keys(question: str, answer: str, title: str | None = None) -> dict[str, str]:
    """{kind: key} — kind ∈ {question, question_answer} + (title 이 공백 뒤 비지 않은 문자열이면) title_answer."""
    q = norm(question)
    out = {"question": _h(q), "question_answer": _h(q + SEP + norm(answer))}
    if isinstance(title, str) and title.strip():
        out["title_answer"] = _h("title_answer" + SEP + norm(title) + SEP + norm(answer))
    return out
