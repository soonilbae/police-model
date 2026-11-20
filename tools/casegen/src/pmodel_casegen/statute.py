# SPDX-License-Identifier: Apache-2.0
"""현행 법령 읽기(결정적, docs/tools/casegen.md §4.3·§5.4) — 법령 정제 문서(`statute` 입력 — 현행 판)의 조 글·개정 꼬리표.

- 법령 이름 = 원천 칸 `metadata.src.법령명_한글`(공백 뺀 글이 열쇠 — `article-1` 과 같은 꼴).
- 조 = `## 제N조[의M](제목)` 머리 아래 글(다음 `##` 머리 앞까지, 끝의 편·장·절·관 제목 줄은 뗌).
- 개정 꼬리표 = 법령 정제 문서의 원천 표기 `metadata.amend_tags[{anchor, kind, tag}]`(정제가 본문에서 떼어 메타로 옮긴 `<개정 YYYY.M.D>`·`[제목개정 …]` — ㉠ law-clean 5d7fc3014a2d 형법 355 줄).
  본문에 꼬리표가 남은 판(옛 반입)도 같이 읽음. 조 열쇠 = anchor 의 첫 낱말(「제328조 ①」→「제328조」).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .judgment import law_key

_ART_HEAD = re.compile(
    r"(?m)^##[ \t]*(제\s*\d+\s*조(?:\s*의\s*\d+)?)[ \t]*(?:\(([^\n]*?)\))?[ \t]*$"
)
_STRUCT = re.compile(r"^\s*제\s*\d+\s*(?:편|장|절|관)(?:\s|$)")
_TAG_DATE = re.compile(r"((?:19|20)\d{2})\s*[.년]\s*(\d{1,2})\s*[.월]\s*(\d{1,2})")
_INLINE_TAG = re.compile(r"[<\[]([^<>\[\]\n]{0,12}개정[^<>\[\]\n]{0,40})[>\]]")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def art_norm(a: str) -> str:
    """「제 5 조의 3」→「제5조의3」."""
    m = re.match(r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?", a)
    if not m:
        return re.sub(r"\s+", "", a)
    return f"제{int(m.group(1))}조" + (f"의{int(m.group(2))}" if m.group(2) else "")


@dataclass(frozen=True)
class Article:
    law: str  #: 법령 이름(공백 뺌)
    art: str  #: 「제N조[의M]」
    title: str
    doc_id: str
    start: int  #: 조 글(머리 줄 다음)의 법령 문서 좌표
    end: int
    body: str

    @property
    def key(self) -> str:
        return f"{self.law}|{self.art}"

    @property
    def deleted(self) -> bool:
        return self.body.strip().startswith("삭제")


@dataclass
class LawDoc:
    doc_id: str
    name: str  #: 원천 이름(공백 그대로)
    text: str
    articles: dict[str, Article] = field(default_factory=dict)
    amend: dict[str, list[int]] = field(
        default_factory=dict
    )  #: 조 → 개정 꼬리표 날짜(YYYYMMDD) 목록


def _tag_dates(tag: str) -> list[int]:
    return [int(f"{int(y):04d}{int(m):02d}{int(d):02d}") for y, m, d in _TAG_DATE.findall(tag)]


def law_name_of(row: Mapping[str, Any]) -> str:
    """법령 문서 → 이름 열쇠(원천 칸 법령명_한글, 공백 뺌 NFC). 없으면 빈 글."""
    src = ((row.get("metadata") or {}).get("src")) or {}
    return law_key(str(src.get("법령명_한글") or ""))


def is_addenda(row: Mapping[str, Any]) -> bool:
    """부칙 문서 — 원천 칸 `metadata.doc_kind` 가 `*_addenda`(법령 정제가 본문과 따로 낸 부칙 문서)."""
    return str(((row.get("metadata") or {}).get("doc_kind")) or "").endswith("addenda")


def parse_law(row: Mapping[str, Any]) -> LawDoc | None:
    src = ((row.get("metadata") or {}).get("src")) or {}
    name = str(src.get("법령명_한글") or "").strip()
    if not name:
        return None
    text = nfc(str(row.get("text") or ""))
    law = law_key(name)
    doc = LawDoc(str(row["id"]), nfc(name), text)
    heads = list(_ART_HEAD.finditer(text))
    for i, m in enumerate(heads):
        a = m.end() + 1 if m.end() < len(text) and text[m.end()] == "\n" else m.end()
        b = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        nxt = text.find("\n## ", a)
        if 0 <= nxt < b:
            b = nxt
        body = text[a:b]
        lines = body.split("\n")
        while lines and (not lines[-1].strip() or _STRUCT.match(lines[-1])):
            lines.pop()
        body = "\n".join(lines)
        while body.startswith("\n"):
            body, a = body[1:], a + 1
        art = art_norm(m.group(1))
        if art in doc.articles and not doc.articles[art].deleted:
            continue  # 같은 조 머리가 둘(부칙 등) — 앞의 「삭제」 아닌 것
        doc.articles[art] = Article(
            law, art, (m.group(2) or "").strip(), doc.doc_id, a, a + len(body), body
        )
        for t in _INLINE_TAG.findall(body):
            doc.amend.setdefault(art, []).extend(_tag_dates(t))
    for t in ((row.get("metadata") or {}).get("amend_tags")) or []:
        anchor = str((t or {}).get("anchor") or "")
        art = art_norm(anchor.split(" ")[0]) if anchor else ""
        if art.startswith("제"):
            doc.amend.setdefault(art, []).extend(_tag_dates(str(t.get("tag") or "")))
    return doc


@dataclass
class StatuteIndex:
    """법령 이름(공백 뺌) → 법령 문서. 같은 이름이 여럿이면 id 가 큰 쪽(공포가 늦은 현행 판 — 법령키 = 법령ID + 공포일자 + 공포번호)."""

    laws: dict[str, LawDoc] = field(default_factory=dict)

    names_all: set[str] = field(
        default_factory=set
    )  #: 입력에 있는 모든 법령 이름(공백 뺌) — 해당 법조의 이름 꼬리 대조용

    @classmethod
    def of(cls, rows: Iterable[Mapping[str, Any]], want: set[str] | None = None) -> StatuteIndex:
        """`want`(공백 뺀 법령 이름) 가 주어지면 그 법령만 조를 읽음(나머지는 이름만 — 메모리)."""
        ix = cls()
        for r in rows:
            nm = law_name_of(r)
            if not nm:
                continue
            ix.names_all.add(nm)
            if want is not None and nm not in want:
                continue
            if is_addenda(r):
                continue  # 부칙 문서(같은 법령 이름 — 시행일·경과조치)는 조 글의 정본이 아님
            d = parse_law(r)
            if d is None:
                continue
            key = law_key(d.name)
            cur = ix.laws.get(key)
            if cur is None or d.doc_id > cur.doc_id:
                ix.laws[key] = d
        return ix

    def names(self) -> list[str]:
        return sorted(self.laws)

    def article(self, key: str) -> Article | None:
        law, _, art = key.partition("|")
        d = self.laws.get(law)
        a = d.articles.get(art) if d is not None else None
        return a if a is not None and not a.deleted else None

    def revised_after(self, key: str, decided: int | None) -> bool:
        """그 조의 개정 꼬리표 날짜 가운데 판결 선고일보다 뒤가 있나(선고일 모르면 보수적으로 참)."""
        law, _, art = key.partition("|")
        d = self.laws.get(law)
        if d is None:
            return True
        ds = d.amend.get(art) or []
        if decided is None:
            return bool(ds)
        return any(x > decided for x in ds)


__all__ = ["Article", "LawDoc", "StatuteIndex", "art_norm", "law_name_of", "parse_law"]
