# SPDX-License-Identifier: Apache-2.0
"""조문 헤딩 읽기와 적격 판정 `article_eligible` — docs/tools/derive.md §3.1(pbench.md §3.2 의 item_sample 이 같은 판정을 씀).

이 파일은 pbench·derive 에 **바이트 그대로 같은 사본**으로 들어간다(대조 시험 PB-09 — test-engineer, 그리고 각 도구 단위 시험
`test_shared_modules_identical`). 고르는 규칙은 렌더러가 원천 조문 필드로 쓴 구조(헤딩의 조 번호·제목, 본문의 「삭제」 표기)만 읽는다 —
문장 뜻을 판정하지 않는다.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

#: 헤딩 꼴(붙임·한 칸·두 칸·제목 없음 — 사실표 §2.1·§2.3). 계약 문안 그대로.
HEADING = re.compile(r"^## (제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)[ \t]*(?:\((.+)\))?[ \t]*$")
#: 범용 제목 목록 판 1(계약 상수 — 「거의 모든 법령에 있어 번호가 뻔한 제목」을 거르는 쉬움 거름, 관련성 판정이 아님)
GENERIC_TITLES_V1 = (
    "목적",
    "정의",
    "벌칙",
    "과태료",
    "양벌규정",
    "시행일",
    "적용 범위",
    "적용범위",
    "다른 법률과의 관계",
    "권한의 위임",
    "권한의 위임·위탁",
    "규제의 재검토",
    "벌칙 적용에서 공무원 의제",
)
MIN_ELIGIBLE_PER_DOC = 4  # ⑥ 오답 보기 셋이 필요
#: 부적격 사유(장부 dropped 의 이름 — derive.md §6). 판정 순서 = 이 순서(앞의 사유가 먼저 걸림)
REASONS = (
    "no_title",
    "deleted",
    "duplicate_key",
    "duplicate_title",
    "generic_title",
    "too_few_articles",
)


@dataclass(frozen=True)
class Article:
    key: str  # 공백을 지운 `제N조` / `제N조의M`
    title: str | None  # 괄호 안(앞뒤 공백 제거·NFC), 없으면 None
    body: str  # 헤딩 뒤 ~ 다음 `## ` 줄 앞(앞뒤 공백 제거)
    reason: str | None  # None = 적격, 아니면 REASONS 의 하나


def parse(text: str) -> list[tuple[str, str | None, str]]:
    """본문 → [(조 열쇠, 제목|None, 조 본문)] 원천 순서."""
    out: list[tuple[str, str | None, list[str]]] = []
    cur: tuple[str, str | None, list[str]] | None = None
    for ln in text.split("\n"):
        if ln.startswith("## "):
            m = HEADING.match(ln)
            if cur is not None:
                out.append(cur)
                cur = None
            if m:
                key = re.sub(r"\s+", "", m.group(1))
                title = m.group(4)
                title = (
                    unicodedata.normalize("NFC", title.strip())
                    if title is not None and title.strip()
                    else None
                )
                cur = (key, title, [])
            continue
        if cur is not None:
            cur[2].append(ln)
    if cur is not None:
        out.append(cur)
    return [(k, t, "\n".join(b).strip()) for k, t, b in out]


def judge(text: str) -> list[Article]:
    """문서의 조문마다 적격 판정(①~⑥). ⑥ 은 ①~⑤ 를 통과한 조가 문서에 MIN_ELIGIBLE_PER_DOC 개 이상일 때만 적격."""
    arts = parse(text)
    keys = [k for k, _, _ in arts]
    titles = [t for _, t, _ in arts if t is not None]
    first: list[str | None] = []
    for k, t, b in arts:
        if t is None:
            first.append("no_title")
        elif not b or b.startswith("삭제"):
            first.append("deleted")
        elif keys.count(k) > 1:
            first.append("duplicate_key")
        elif titles.count(t) > 1:
            first.append("duplicate_title")
        elif t in GENERIC_TITLES_V1:
            first.append("generic_title")
        else:
            first.append(None)
    enough = sum(r is None for r in first) >= MIN_ELIGIBLE_PER_DOC
    return [
        Article(k, t, b, r if r is not None else (None if enough else "too_few_articles"))
        for (k, t, b), r in zip(arts, first, strict=True)
    ]


def eligible_keys(text: str) -> list[str]:
    """article_eligible(doc, 열쇠) 가 참인 조 열쇠들(원천 순서)."""
    return [a.key for a in judge(text) if a.reason is None]


def article_eligible(text: str, key: str) -> bool:
    return key in eligible_keys(text)
