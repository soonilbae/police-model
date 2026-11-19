# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, E501 — 모듈 한 글자 별칭(VN); 원본 줄 그대로
"""trainset `doctasks.py` 의 판례 구간·참조조문 열쇠 함수 **기계 사본**(docs/tools/eval.md §21.3.2 ⑤ — trainset 코드는 고치지 않음).

아래 이름의 소스는 `tools/trainset/src/pmodel_trainset/doctasks.py` 의 같은 이름 정의와 글자 하나 다르지 않다(시험
`tests/test_eval_heldsuite.py::test_trainset_copies_identical` 이 ast 로 잘라 대조 — 원본이 바뀌면 실패해 알림).
사본 이름: MARKS · SECTION · REF_ENUM · LAW_NAME_OK · LAW_NAME_END · LAW_NAME_CUT · section · law_name · reference_keys · render_keys.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from ._vendor.pmodel_verify import norms as VN

MARKS = "가나다라마바사아자차카타파하"


SECTION = {
    name: re.compile(rf"(?:^|\n)## {name}\n(.*?)(?=\n## |\Z)", re.S)
    for name in ("판시사항", "판결요지", "참조조문")
}


REF_ENUM = re.compile(rf"\[\d+\]|(?<![가-힣])[{MARKS}]\.")


LAW_NAME_OK = re.compile(r"^[가-힣A-Za-z0-9·ㆍ]{2,40}$")


LAW_NAME_END = ("법", "법률", "령", "규칙", "규정", "조례", "협약", "조약", "협정")


LAW_NAME_CUT = ("및", "또는")


def section(text: str, name: str) -> str | None:
    m = SECTION[name].search(text)
    if m is None:
        return None
    body = m.group(1).strip()
    return body or None


def law_name(doc: Mapping[str, Any]) -> str:
    return ((doc.get("metadata") or {}).get("src") or {}).get("법령명_한글") or ""


def reference_keys(text: str) -> tuple[list[str], str | None]:
    """참조조문 글 → (`article-1` 열쇠 목록 — 정렬·중복 없음, 강화학습 보류 사유 | None)."""
    cleaned = REF_ENUM.sub(" / ", text)
    keys = sorted(set(VN.article_keys(cleaned)))
    if not keys:
        return keys, "reference_unparsed"
    names = {k.split("|", 1)[0] for k in keys}
    if any(not LAW_NAME_OK.match(n) or not n.endswith(LAW_NAME_END) for n in names):
        return keys, "reference_unparsed"
    compact = "".join(cleaned.split())
    if any(cut + n in compact for n in names for cut in LAW_NAME_CUT):
        return (
            keys,
            "reference_unparsed",
        )  # 이름이 「및」·「또는」에서 잘렸을 수 있음 — 정답 열쇠로 쓰지 않음
    return keys, None


def render_keys(keys: list[str]) -> list[str]:
    """열쇠 → 「법령 이름 제N조」(정답 렌더 — 검증기 set-f1-1(article) 가 같은 열쇠로 다시 읽음)."""
    return [k.replace("|", " ", 1) for k in keys]
