# SPDX-License-Identifier: Apache-2.0
"""입력 clean_text_jsonl 경계 검사에 쓰는 본문 꼴 검사 — 코드 울타리·괘선 블록 세기(table.box_normalized)·PII 표지 세기
(pii.masking_applied 의 꼴 — 탐지 함수 재실행은 생산자 prep 의 postcheck 몫, D2-0189 ⑦)·방언 v1 구조(dialect.md_v1_syntax).

규칙의 정본은 prep `pmodel_prep/textrules.py` 의 같은 이름 함수(울타리·괘선 블록·표지·방언 부분)이고 이 파일은 그 부분 발췌다
(PII 탐지 규칙·표 정규화는 두지 않음). 같은 입력에 같은 답을 내는지는 mix 단위 시험이 본다. stdlib 만.
"""

from __future__ import annotations

import re

PII_RULES = "pii-1"

_FENCE_ANY = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
_LIST_ITEM = re.compile(r"^((?:  )*)- ")


def fence_states(lines: list[str]) -> tuple[list[str | None], list[int], bool]:
    """줄마다 울타리 상태("open"·"in"·"close"·None), 여는 줄마다 컨테이너 열(목록 항목 안이면 그 이어 쓰기 들여쓰기),
    「닫히지 않은 울타리가 남았나」. 규칙은 ingest 의 방언 검사(docs/tools/ingest.md §4.1 공백 규칙)와 같다."""
    out: list[str | None] = []
    bases: list[int] = []
    cols: list[int] = []
    fence: tuple[str, int, int] | None = None
    for ln in lines:
        if fence is not None:
            m = _FENCE_ANY.match(ln)
            if (
                m
                and m.group(2)[0] == fence[0]
                and len(m.group(2)) >= fence[1]
                and not m.group(3).strip()
                and fence[2] <= len(m.group(1)) <= fence[2] + 3
            ):
                out.append("close")
                fence = None
            else:
                out.append("in")
            continue
        if not ln.strip():
            out.append(None)
            continue
        lead = len(ln) - len(ln.lstrip(" "))
        cols = [c for c in cols if c <= lead]
        base = cols[-1] if cols else 0
        m = _FENCE_ANY.match(ln)
        if m and lead - base <= 3:
            out.append("open")
            fence = (m.group(2)[0], len(m.group(2)), base)
            bases.append(base)
            continue
        if _LIST_ITEM.match(ln):
            cols.append(lead + 2)
        out.append(None)
    return out, bases, fence is not None


def is_box(ch: str) -> bool:
    return "─" <= ch <= "╿"


def has_box(s: str) -> bool:
    return any(is_box(c) for c in s)


def box_blocks(text: str) -> list[tuple[int, int, int]]:
    """정규화 대상 블록 — ```text 울타리 가운데 U+2500–U+257F 글자가 든 줄이 있는 것. (여는 줄, 닫는 줄, 들여쓰기 칸)."""
    lines = text.split("\n")
    states, _bases, _ = fence_states(lines)
    out: list[tuple[int, int, int]] = []
    i = 0
    while i < len(lines):
        if states[i] == "open":
            m = _FENCE_ANY.match(lines[i])
            j = i + 1
            while j < len(lines) and states[j] == "in":
                j += 1
            closed = j < len(lines) and states[j] == "close"
            if (
                closed
                and m
                and m.group(3).strip() == _INFO_TEXT
                and any(has_box(lines[k]) for k in range(i + 1, j))
            ):
                out.append((i, j, len(m.group(1))))
            i = j + 1
            continue
        i += 1
    return out


_INFO_TEXT = "text"
_MARKER = re.compile(r"\[PII:([a-z_]+)\]")


def marker_counts(text: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for m in _MARKER.finditer(text):
        out[m.group(1)] = out.get(m.group(1), 0) + 1
    return out


# ───────────────────────────── 방언 v1 구조(dialect.md_v1_syntax) ─────────────────────────────

_HEAD_LINE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]|$)")
_TABLE_SEP = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")
_HTML_BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|"
    "fieldset|figcaption|figure|footer|form|frame|frameset|h1|h2|h3|h4|h5|h6|head|header|hr|html|iframe|legend|li|link|"
    "main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|"
    "title|tr|track|ul"
)
_HTML_BLOCK = (
    r"<(?:script|pre|style|textarea)(?:[\s>]|$)|<!--|<\?|<![A-Za-z]|<!\[CDATA\[|"
    rf"</?(?:{_HTML_BLOCK_TAGS})(?:[\s/>]|/>|$)"
)
_BLOCK_START = re.compile(
    r"^ {0,3}(?:#{1,6}(?:[ \t]|$)|>|[-+*](?:[ \t]|$)|\d{1,9}[.)](?:[ \t]|$)|(?i:"
    + _HTML_BLOCK
    + r")"
    r"|(?:`{3,}|~{3,})|(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$)"
)


def _pipes(line: str) -> int:
    return len(re.findall(r"(?<!\\)\|", line))


def _breaks_table(line: str) -> bool:
    return bool(_BLOCK_START.match(line.lstrip(" ") if line.startswith("  ") else line))


def dialect_problems(text: str) -> list[str]:
    """types.toml dialect.md_v1_syntax (a)~(d) — ingest 의 같은 검사(docs/tools/ingest.md §4.1)와 같은 규칙."""
    out: list[str] = []
    lines = text.split("\n")
    states, _bases, unclosed = fence_states(lines)
    prev = ""
    for i, ln in enumerate(lines):
        if states[i] is None:
            h = _HEAD_LINE.match(ln)
            if h and len(h.group(1)) > 3:
                out.append(f"(a) 헤딩 깊이 {len(h.group(1))}: {ln[:40]!r}")
            if _TABLE_SEP.match(ln.strip()) and prev.strip().startswith("|"):
                ncol = _pipes(prev.strip())
                if _pipes(ln.strip()) != ncol:
                    out.append(f"(c) 표 구분 줄 열 수 다름: {prev[:40]!r}")
                j = i + 1
                while j < len(lines) and states[j] is None and lines[j].strip().startswith("|"):
                    if _pipes(lines[j].strip()) != ncol:
                        out.append(f"(c) 표 행 열 수 다름: {lines[j][:40]!r}")
                        break
                    j += 1
                else:
                    lead = len(ln) - len(ln.lstrip(" "))
                    if (
                        j < len(lines)
                        and states[j] is None
                        and lines[j].strip()
                        and not _breaks_table(lines[j])
                        and len(lines[j]) - len(lines[j].lstrip(" ")) >= lead
                    ):
                        out.append(f"(c) 표 바로 뒤에 빈 줄 없이 붙은 줄: {lines[j][:40]!r}")
        prev = ln
    if unclosed:
        out.append("(b) 코드 울타리 짝이 맞지 않음")
    if "<!--" in text:
        out.append("(d) HTML 주석/쪽 표식")
    return out
