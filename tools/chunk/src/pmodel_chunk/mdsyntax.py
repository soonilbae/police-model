# SPDX-License-Identifier: Apache-2.0
"""md-v1 방언 구조 판정(types dialect.md_v1_syntax) — derive/pbench typechecks.py 의 해당 함수 사본(코드 줄 바이트 같음). 조각 경계(표·코드 블록 안 쪼개지 않기)와 산출 postcheck 가 함께 씀."""

from __future__ import annotations

import re

_HEAD_LINE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]|$)")
_FENCE_ANY = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
_TABLE_SEP = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")
_LIST_ITEM = re.compile(r"^((?:  )*)- ")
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


def fence_states(lines: list[str]) -> tuple[list[str | None], bool, list[tuple[int, int, str]]]:
    """줄마다 울타리 상태("open"·"in"·"close"·None), 닫히지 않은 울타리가 남았나, 울타리 블록 [(여는 줄, 닫는 줄, 정보 문자열)]."""
    out: list[str | None] = []
    blocks: list[tuple[int, int, str]] = []
    cols: list[int] = []
    fence: tuple[str, int, int, int, str] | None = None
    for i, ln in enumerate(lines):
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
                blocks.append((fence[3], i, fence[4]))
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
            fence = (m.group(2)[0], len(m.group(2)), base, i, m.group(3).strip())
            continue
        if _LIST_ITEM.match(ln):
            cols.append(lead + 2)
        out.append(None)
    return out, fence is not None, blocks


def _breaks_table(line: str) -> bool:
    return bool(_BLOCK_START.match(line.lstrip(" ") if line.startswith("  ") else line))


def dialect_problems(text: str) -> list[str]:
    out: list[str] = []
    lines = text.split("\n")
    states, unclosed, _ = fence_states(lines)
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

