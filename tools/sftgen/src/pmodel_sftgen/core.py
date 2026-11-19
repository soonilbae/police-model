# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(FC·C)
"""꼴별 코드 고정 핵심 찾기(span 플러그인 `sg.core` 의 몸 — docs/tools/sftgen.md §5.1 표).

꼴마다 정답의 핵심을 **조각 글에서 코드가** 고정한다(모델이 정하지 않음 — 원칙 9 ①):
- `definition` → `term`: 따옴표 용어 + 「~(이)란 / ~(이)라 함은 … 말한다·뜻한다」 정의 문장(엔진 `factcheck.defined_terms` 와 같은 꼴)
- `procedure_order` → `steps`: 번호 있는 목록(줄 머리 ①②·1. 2.·가. 나. — 마크다운 목록 구조, 줄 안에 이어 붙은 1. 2. 3. 도)의 원소 순서(3개 이상)
- `requirement_list` → `set`: 「다음 각 호·다음 각 목·다음과 같·다음의 어느·다음 사항」 뒤 목록 원소 집합(2개 이상)
- `situation_to_rule` → `rule`: 의무·허용·금지 양태가 있는 규칙 문장 + 규정 열쇠(법령·행정규칙 = 원천 필드 이름 + 조 머리, 그 밖 = 가장 가까운 마크다운 머리)
- `two_span_compare` → `pair`: 같은 조각 안 같은 종류 두 구간(이웃한 두 조 머리 또는 같은 깊이 이웃 두 마크다운 머리)
- `explanatory` → `none`: 핵심 없음(조각 전체 — 근거 대조만)

목록 앞 머리가 「순서」를 뜻하는지 같은 내용 낱말 표지는 `lead_order_word` 로 기록하고, 판 3(묶음 1.2 — D2-0539 감사)부터 자리 계획이
`formfit.unfit` 으로 꼴에 맞지 않는 핵심(순서 표지 없는 절차 목록·잘린 조각에 기댄 핵심)을 거른다(규칙 파일 `form_rules.yaml`).
상수(`STEP_MIN`·`KEY_WORDS`·길이 범위)는 사람 값이 아니라 검사 정의다(계약 §8 끝) — `CORE_RULE` 판 이름이 검사 쪽 지문에 든다.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from ._vendor.pmodel_gen import factcheck as FC

CORE_RULE = "sg-core-3"  # 판 3(묶음 1.2): 핵심 후보를 formfit 규칙(form_rules.yaml sg-fit-1)으로 거름 — 절차 순서 표지·잘린 조각
STEP_MIN = 3  # 절차 순서 원소 하한
SET_MIN = 2  # 요건 원소 하한
KEY_WORDS = 2  # 원소 열쇠 어구 = 앞쪽 내용 낱말 이만큼
RULE_SENT_CHARS = (20, 400)
PAIR_BODY_MIN = 40
ELEMENT_MAX_CHARS = 200
TERM_MAX = 30

_LIST_LINE = re.compile(
    r"^(?P<indent>[ \t]*)(?:[-*][ \t]+)?(?P<mark>(?P<num>\d{1,2})[.)]|(?P<circ>[①-⑳])|(?P<han>[가-하])[.)])[ \t]*(?P<body>\S.*)$"
)
_INLINE_ENUM = re.compile(r"(?:(?<=^)|(?<=\s)|(?<=[.다]))(?P<num>[1-9])\.\s?(?=[가-힣「“\"(])")
_REQ_LEAD = re.compile(r"다음\s*각\s*(?:호|목)|다음과\s*같|다음의\s*(?:어느|각|사항)|다음\s*사항")
_ORDER_WORD = re.compile(r"순서|절차|단계|순으로|차례")
_HEAD = re.compile(r"^(?P<hashes>#{1,6})[ \t]+(?P<title>.+?)[ \t]*$", re.M)
_ARTICLE_HEAD = re.compile(
    r"^#{1,6}[ \t]+(?P<title>제\s?\d+\s?조(?:의\s?\d+)?(?:\s?\([^)\n]{0,60}\))?)", re.M
)
_ARTICLE_KEY = re.compile(r"제\s?(\d+)\s?조(?:의\s?(\d+))?")
_DEF_SENT = re.compile(
    r"[“\"「‘'](?P<term>[^”\"」’'\n]{1,30})[”\"」’']\s*(?:이)?(?:란|라\s*함은|라고\s*함은|이라\s*함은|이란)[^.\n]{2,300}?(?:말한다|뜻한다|이른다)"
)
_SENT = re.compile(r"[^.\n]+(?:다\.|다$|\.)", re.M)
_LEAD_MARK = re.compile(r"^\s*(?:[-*]\s+)?(?:[①-⑳]|\d{1,2}[.)]|[가-하][.)])?\s*")
_STOP = frozenset(
    {
        "및",
        "또는",
        "등",
        "그",
        "이",
        "경우",
        "때",
        "것",
        "수",
        "있는",
        "하는",
        "한다",
        "다음",
        "각",
        "해당",
        "관한",
        "관하여",
        "따른",
        "위한",
    }
)
_WORD = re.compile(r"[가-힣A-Za-z0-9]{2,}")
_JOSA_TAIL = re.compile(
    r"(?:으로써|으로서|에게서|으로|에서|에게|까지|부터|이나|이며|이고|이다|하여|하고|하는|한다|에는|에도|과|와|을|를|이|가|은|는|의|에|로|도|만)$"
)


@dataclass(frozen=True)
class Core:
    """한 자리의 코드 고정 핵심 — `spans` 는 조각 글 기준 코드포인트 반열린 구간, `start`·`end` 는 그 합(자리 id·레코드 id 에 듦)."""

    form: str
    kind: str  # term | steps | set | rule | pair | none
    start: int
    end: int
    spans: tuple[tuple[int, int], ...]
    key: str | None = None
    elements: tuple[str, ...] = ()
    keys: tuple[str, ...] = ()  # 원소마다 열쇠 어구(응답 대조 재료)
    extra: dict[str, Any] = field(default_factory=dict, hash=False, compare=False)

    def as_record(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "kind": self.kind,
            "spans": [{"start": a, "end": b} for a, b in self.spans],
        }
        if self.key is not None:
            d["key"] = self.key
        if self.elements:
            d["elements"] = list(self.elements)
        return d


def key_phrase(text: str, n: int = KEY_WORDS) -> str:
    """원소 글의 열쇠 어구 — 앞쪽 내용 낱말 n 개(조사 떼고, 너무 흔한 말 빼고)를 공백으로 이음. 응답에 이 낱말들이 모두 나와야 그 원소가 나온 것으로 셈."""
    words: list[str] = []
    for m in _WORD.finditer(text):
        w = _JOSA_TAIL.sub("", m.group(0))
        if len(w) < 2 or w in _STOP or w.isdigit():
            continue
        words.append(w)
        if len(words) >= n:
            break
    return " ".join(words)


def phrase_in(phrase: str, text: str) -> int:
    """열쇠 어구의 낱말이 모두 글에 있으면 첫 낱말이 처음 나오는 위치(공백 무시), 아니면 -1."""
    t = "".join(text.split())
    words = phrase.split()
    if not words:
        return -1
    pos = [t.find(w) for w in words]
    return pos[0] if all(p >= 0 for p in pos) else -1


# ───────────────────────────── 목록 ─────────────────────────────


@dataclass(frozen=True)
class ListBlock:
    start: int
    end: int
    items: tuple[tuple[int, int], ...]  # 원소 몸 구간
    style: str  # num | circ | han | inline
    lead: str  # 목록 앞 이끄는 글(바로 앞 줄 또는 같은 줄의 앞부분)


_HAN_ORDER = "가나다라마바사아자차카타파하"


def _han_index(ch: str) -> int:
    return _HAN_ORDER.find(ch) + 1


def list_blocks(text: str) -> list[ListBlock]:
    """줄 머리 목록 블록(같은 꼴·같은 들여쓰기·1 부터 차례로 오름) + 한 줄 안에 이어 붙은 「1. … 2. … 3. …」."""
    out: list[ListBlock] = []
    lines: list[tuple[int, int, str]] = []
    pos = 0
    for ln in text.split("\n"):
        lines.append((pos, pos + len(ln), ln))
        pos += len(ln) + 1
    cur: list[tuple[int, int, str, int, str]] = []  # (몸 시작, 줄 끝, 꼴, 값, 들여쓰기)
    lead_of: str = ""

    def flush() -> None:
        nonlocal cur
        if len(cur) >= SET_MIN:
            out.append(
                ListBlock(
                    cur[0][0],
                    cur[-1][1],
                    tuple((a, b) for a, b, _s, _v, _i in cur),
                    cur[0][2],
                    lead_of,
                )
            )
        cur = []

    prev_text = ""
    for s, e, ln in lines:
        m = _LIST_LINE.match(ln)
        if m:
            style = "num" if m.group("num") else ("circ" if m.group("circ") else "han")
            val = (
                int(m.group("num"))
                if style == "num"
                else (
                    ord(m.group("circ")) - ord("①") + 1
                    if style == "circ"
                    else _han_index(m.group("han"))
                )
            )
            indent = m.group("indent")
            body_s = s + m.start("body")
            if cur and style == cur[-1][2] and indent == cur[-1][4] and val == cur[-1][3] + 1:
                cur.append((body_s, e, style, val, indent))
                prev_text = ln
                continue
            if cur and len(indent) > len(cur[-1][4]):
                prev_text = ln  # 더 깊은 하위 목록 줄은 윗 원소에 딸린 것으로 보고 건너뜀
                continue
            flush()
            if val == 1:
                lead_of = prev_text
                cur = [(body_s, e, style, val, indent)]
            prev_text = ln
            continue
        if ln.strip():
            flush()
        prev_text = ln if ln.strip() else prev_text
    flush()
    # 한 줄 안에 이어 붙은 번호(「…분장한다.1. A2. B3. C」)
    for s, _e, ln in lines:
        ms = [m for m in _INLINE_ENUM.finditer(ln)]
        seq: list[re.Match[str]] = []
        for m in ms:
            v = int(m.group("num"))
            if v == len(seq) + 1:
                seq.append(m)
            elif v == 1:
                seq = [m]
        if len(seq) >= SET_MIN and not _LIST_LINE.match(ln):
            items = []
            for i, m in enumerate(seq):
                a = s + m.end()
                b = s + (seq[i + 1].start() if i + 1 < len(seq) else len(ln))
                items.append((a, b))
            out.append(
                ListBlock(items[0][0], items[-1][1], tuple(items), "inline", ln[: seq[0].start()])
            )
    return sorted(out, key=lambda b: (b.start, b.end))


def _elements(text: str, block: ListBlock) -> tuple[tuple[str, ...], tuple[str, ...]]:
    els = tuple(text[a:b].strip()[:ELEMENT_MAX_CHARS] for a, b in block.items)
    return els, tuple(key_phrase(x) for x in els)


def _list_core(form: str, kind: str, text: str, block: ListBlock, n_min: int) -> Core | None:
    els, keys = _elements(text, block)
    if len(els) < n_min or any(not k for k in keys) or len(set(keys)) != len(keys):
        return None  # 열쇠 어구가 비거나 겹치면 원소를 가를 수 없음 — 자리를 짓지 않음
    return Core(
        form,
        kind,
        block.start,
        block.end,
        tuple(block.items),
        None,
        els,
        keys,
        {
            "style": block.style,
            "lead_order_word": bool(_ORDER_WORD.search(block.lead)),
            "lead": block.lead,  # 목록 앞 줄(절차 순서 꼴 배정 — formfit.order_evidence)
        },
    )


def find_steps(text: str, *, regulation: bool = False) -> list[Core]:
    """법령·행정규칙의 원문자(①②)는 조의 항이지 절차 단계가 아니라 뺌(원천 렌더 구조 — 항 머리)."""
    return [
        c
        for b in list_blocks(text)
        if not (regulation and b.style == "circ")
        and (c := _list_core("procedure_order", "steps", text, b, STEP_MIN)) is not None
    ]


def find_sets(text: str) -> list[Core]:
    out = []
    for b in list_blocks(text):
        if not _REQ_LEAD.search(b.lead):
            continue
        c = _list_core("requirement_list", "set", text, b, SET_MIN)
        if c is not None:
            out.append(c)
    return out


# ───────────────────────────── 정의 ─────────────────────────────


def find_terms(text: str) -> list[Core]:
    out = []
    for m in _DEF_SENT.finditer(text):
        term = m.group("term").strip()
        if not term or len(term) > TERM_MAX:
            continue
        a, b = m.start(), m.end()
        out.append(Core("definition", "term", a, b, ((a, b),), term, (text[a:b],), (term,)))
    return out


# ───────────────────────────── 규칙·두 곳 ─────────────────────────────


def headings(text: str) -> list[tuple[int, int, int, str]]:
    """마크다운 머리 (시작, 끝, 깊이, 제목)."""
    return [
        (m.start(), m.end(), len(m.group("hashes")), m.group("title").strip())
        for m in _HEAD.finditer(text)
    ]


def article_at(text: str, pos: int) -> str | None:
    """pos 앞 가장 가까운 조 머리의 조 열쇠(「제N조」·「제N조의M」 — 원천 렌더 구조 `## 제N조(…)`)."""
    best = None
    for m in _ARTICLE_HEAD.finditer(text):
        if m.start() > pos:
            break
        k = _ARTICLE_KEY.search(m.group("title"))
        if k:
            best = f"제{k.group(1)}조" + (f"의{k.group(2)}" if k.group(2) else "")
    return best


def first_article(text: str) -> str | None:
    """조각 안 첫 조 머리의 조 열쇠(없으면 None)."""
    for m in _ARTICLE_HEAD.finditer(text):
        k = _ARTICLE_KEY.search(m.group("title"))
        if k:
            return f"제{k.group(1)}조" + (f"의{k.group(2)}" if k.group(2) else "")
    return None


def heading_at(text: str, pos: int) -> str | None:
    best = None
    for s, _e, _d, title in headings(text):
        if s > pos:
            break
        best = title
    return best


def find_rules(
    text: str, *, law_name: str | None, regulation: bool, terms: Sequence[str]
) -> list[Core]:
    out = []
    for m in _SENT.finditer(text):
        a, b = m.start(), m.end()
        sent = text[a:b]
        lo, hi = RULE_SENT_CHARS
        if not lo <= len(sent.strip()) <= hi or sent.lstrip().startswith(("#", "|")):
            continue
        mods = FC.modality_classes(sent)
        if not mods:
            continue
        if regulation:
            art = article_at(text, a)
            if not law_name or not art:
                continue
            key = f"「{law_name}」 {art}"
        else:
            h = heading_at(text, a)
            if not h:
                continue
            key = h
        thr = bool(FC.boundary_pairs(sent, terms))
        a2 = a + _LEAD_MARK.match(sent).end()  # 줄 머리 목록 표지(「- ③」)는 규칙 문장에서 뺌
        if b - a2 < lo:
            continue
        out.append(
            Core(
                "situation_to_rule",
                "rule",
                a2,
                b,
                ((a2, b),),
                key,
                (text[a2:b],),
                (key,),
                {"modality": sorted(mods), "rule_threshold": thr},
            )
        )
    return out


def _sections(text: str, regulation: bool) -> list[tuple[int, int, int, str]]:
    """(머리 시작, 몸 시작, 몸 끝, 제목) — 법령·행정규칙은 조 머리, 그 밖은 같은 깊이 마크다운 머리."""
    if regulation:
        heads = [(m.start(), m.end(), m.group("title")) for m in _ARTICLE_HEAD.finditer(text)]
        out = []
        for i, (s, e, t) in enumerate(heads):
            end = heads[i + 1][0] if i + 1 < len(heads) else len(text)
            out.append((s, e, end, t))
        return out
    hs = headings(text)
    out = []
    for i, (s, e, d, t) in enumerate(hs):
        nxt = next((h for h in hs[i + 1 :] if h[2] <= d), None)
        end = nxt[0] if nxt else len(text)
        out.append((s, e, end, f"{d}|{t}"))
    return out


def find_pairs(text: str, *, regulation: bool) -> list[Core]:
    secs = _sections(text, regulation)
    out = []
    for (h1, a1, b1, t1), (h2, a2, b2, t2) in zip(secs, secs[1:], strict=False):
        if not regulation and t1.split("|", 1)[0] != t2.split("|", 1)[0]:
            continue
        body1, body2 = text[a1:b1].strip(), text[a2:b2].strip()
        if len(body1) < PAIR_BODY_MIN or len(body2) < PAIR_BODY_MIN:
            continue
        n1, n2 = t1.split("|", 1)[-1], t2.split("|", 1)[-1]
        # 「(1) 형법…」처럼 번호가 앞선 머리는 조 괄호 제목이 아님 — 법령·행정규칙(조 머리)만 괄호 제목을 꺼냄(판 2: 안 그러면 「1」만 남아 열쇠가 머리 전체로 떨어짐)
        s1, s2 = (_strip_article(n1), _strip_article(n2)) if regulation else (n1, n2)
        k1, k2 = key_phrase(s1) or n1, key_phrase(s2) or n2
        if k1 == k2:
            continue
        # 구간 = 머리 줄 + 몸(근거 인용이 머리 줄의 제목을 옮겨도 구간과 겹침)
        e1 = a1 + len(text[a1:b1].rstrip())
        e2 = a2 + len(text[a2:b2].rstrip())
        out.append(
            Core("two_span_compare", "pair", h1, e2, ((h1, e1), (h2, e2)), None, (n1, n2), (k1, k2))
        )
    return out


def _strip_article(title: str) -> str:
    """「제3조(관련업무의 처리)」 → 「관련업무의 처리」(괄호 제목이 있으면 그것, 없으면 그대로)."""
    m = re.search(r"\(([^)]+)\)", title)
    return m.group(1) if m else title


def find_cores(
    form: str, text: str, *, law_name: str | None, regulation: bool, terms: Iterable[str]
) -> list[Core]:
    if form == "definition":
        return find_terms(text)
    if form == "procedure_order":
        return find_steps(text, regulation=regulation)
    if form == "requirement_list":
        return find_sets(text)
    if form == "situation_to_rule":
        return find_rules(text, law_name=law_name, regulation=regulation, terms=tuple(terms))
    if form == "two_span_compare":
        return find_pairs(text, regulation=regulation)
    if form == "explanatory":
        return [Core("explanatory", "none", 0, len(text), ((0, len(text)),))]
    raise ValueError(f"모르는 꼴 {form!r}")


def order_ok(answer: str, keys: Sequence[str]) -> tuple[bool, list[str]]:
    """열쇠 어구가 모두 응답에 나오고 나온 순서가 원문 순서인가 — (맞음, 빠진 열쇠). 순서는 앞 열쇠가 나온 자리 뒤에서 다음 열쇠의 첫 낱말을 찾아 봄
    (응답 머리의 문서 이름 등에 같은 낱말이 먼저 나와도 순서를 잘못 읽지 않게)."""
    missing = [k for k in keys if phrase_in(k, answer) < 0]
    if missing:
        return False, missing
    t = "".join(answer.split())
    pos = -1
    for k in keys:
        w = k.split()[0]
        nxt = t.find(w, pos + 1)
        if nxt < 0:
            return False, []
        pos = nxt
    return True, []


def all_present(answer: str, keys: Sequence[str]) -> list[str]:
    return [k for k in keys if phrase_in(k, answer) < 0]


__all__ = [
    "CORE_RULE",
    "Core",
    "all_present",
    "article_at",
    "find_cores",
    "heading_at",
    "headings",
    "key_phrase",
    "list_blocks",
    "order_ok",
    "phrase_in",
]
