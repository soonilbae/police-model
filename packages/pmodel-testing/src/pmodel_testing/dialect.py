# SPDX-License-Identifier: Apache-2.0
"""경량 Markdown 방언 v1 검사기 — 설계 §6.8 와 types.toml `dialect.md_v1_syntax` 에서 직접 읽어 짰다.

제품의 postcheck(`dialect.md_v1_syntax`)와 **다른 손**으로 짠 독립 오라클이다. 제품 코드를 import 하지 않는다.

허용(§6.8): ATX 헤딩 `#`~`###`, 순서·비순서 목록, GFM 표(셀 안 줄바꿈 금지), 코드 블록(울타리).
분류(2026-10-15 계약 판 — types.toml dialect.md_v1_syntax, docs/tools/ingest.md §2.6·§4.1):
  STRICT_KINDS     types.toml (a)~(d) 구조 위반 — postcheck 가 거부
  MEASURED_KINDS   dialect_foreign_syntax 닫힌 목록 10개 — 원천 표기라 거부하지 않고 줄 수를 셈
  WHITESPACE_KINDS ingest.whitespace_rule 영역(들여쓰기 코드·강제 줄바꿈)
  ESCAPE_KINDS     역슬래시 무력화 대상(setext·수평선) — 출력에 남으면 렌더 규약 위반

반환: `Violation(kind, line, excerpt)` 목록. 줄 번호는 1부터.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

STRICT_KINDS = frozenset(
    {
        "heading_level",  # (a) #### 이상
        "unclosed_fence",  # (b) 닫히지 않은 코드 블록
        "table_row_break",  # (c) GFM 표 행이 한 줄이 아님(셀 안 줄바꿈) 또는 열 수가 머리와 다름
        "html_comment",  # (d) <!-- … --> (쪽 표식 포함)
    }
)
MEASURED_KINDS = frozenset(
    {  # ingest.md §2.6 dialect_foreign_syntax 닫힌 목록 10개(거부하지 않고 줄 수를 셈)
        "emphasis",  # **굵게** · *기울임* · __굵게__ · _기울임_
        "link",  # [글](주소) · <http://…> · 참조 정의 [x]: 주소 · 맨 URL(GFM 자동 링크)
        "image",  # ![대체](주소)
        "footnote_ref",  # [^n]
        "inline_code",  # `코드`
        "blockquote",  # 줄머리 >
        "html_tag",  # 이 검사기는 허용 목록 HTML 태그의 **잔재**만 셈(계약의 html_tag 는 꼬리표 밖 `<…>` 전부 — 본문 꺾쇠 포함이라 더 넓음)
        "html_entity",  # &lt; 같은 엔티티 모양(정규화 3 뒤에도 남은 것)
        "cdata_marker",  # <![CDATA[ · ]]> (정규화 1 뒤에도 남은 것 — 0 이어야 정상)
        "pipe_line",  # 렌더러 표 밖의 줄머리 |
    }
)
WHITESPACE_KINDS = frozenset(
    {  # ingest.whitespace_rule 이 막는 것(도구 고유 postcheck)
        "indented_code",  # 줄머리 공백 4칸 이상 문단(들여쓰기 코드 블록)
        "hard_break",  # 줄 끝 공백 두 칸·역슬래시(강제 줄바꿈)
    }
)
ESCAPE_KINDS = frozenset(
    {  # ingest.md §4.1 무력화 대상 — 출력에 남으면 렌더 규약 위반(이름 붙은 postcheck 는 없음)
        "setext_heading",  # 문단 아래 === / ---
        "thematic_break",  # *** · --- · ___
    }
)
LAYOUT_KINDS = frozenset(
    {  # ingest.md §4.1 렌더 배치 — 방언 구조 위반은 아니지만 렌더러 규약 어긋남
        "table_unseparated",  # 표 바로 다음 줄이 빈 줄 없이 다른 블록·바깥 컨테이너(GFM 은 거기서 표를 끝냄 — (c) 아님).
        # 예전 검사기는 이것을 table_row_break(구조)로 셌다 — 탐지를 잃지 않으려고 따로 남김
    }
)
EXTRA_KINDS = WHITESPACE_KINDS | ESCAPE_KINDS | LAYOUT_KINDS | {"control_char"}


@dataclass(frozen=True)
class Violation:
    kind: str
    line: int
    excerpt: str

    def __str__(self) -> str:
        return f"L{self.line} {self.kind}: {self.excerpt}"


_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]|$)")
_SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_THEMATIC = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_BLOCKQUOTE = re.compile(r"^ {0,3}>")
_LIST_ITEM = re.compile(r"^[ \t]*(?:[-+*]|\d{1,9}[.)])(?:[ \t]+|$)")
_DELIM_ROW = re.compile(r"^ {0,3}\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")
_ESCAPED = re.compile(r"\\[\\`*_{}\[\]()#+\-.!|<>~]")
_CODE_SPAN = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_BOLD = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_ITALIC_STAR = re.compile(r"(?<![*\\])\*(?=[^\s*])([^*\n]*?)(?<=[^\s*])\*(?!\*)")
_ITALIC_UND = re.compile(r"(?<![\w\\])_(?=[^\s_])([^_\n]*?)(?<=[^\s_])_(?!\w)")
_IMAGE = re.compile(r"!\[[^\]\n]*\]\([^)\n]*\)")
_LINK = re.compile(r"(?<!!)\[[^\]\n]*\]\([^)\n]*\)")
_AUTOLINK = re.compile(r"<(?:https?|ftp|mailto):[^>\s]*>", re.I)
_BARE_URL = re.compile(r"(?:https?://|www\.)[A-Za-z0-9]", re.I)
_REF_DEF = re.compile(r"^ {0,3}\[[^\]\n^]+\]:[ \t]*\S")
_FOOTNOTE = re.compile(r"\[\^[^\]\n]+\]")
_HTML_COMMENT = re.compile(r"<!--")
_HTML_TAG = re.compile(
    r"</?(?:img|table|thead|tbody|tfoot|tr|td|th|caption|colgroup|col|br|p|span|div|font|o:p|sup|sub|"
    r"b|i|u|a|strong|em|center|pre|code|hr|ul|ol|li|h[1-6])(?:[\s/>]|$)",
    re.I,
)
_ENTITY = re.compile(r"&(?:[A-Za-z][A-Za-z0-9]{1,31}|#[0-9]{1,7}|#[xX][0-9A-Fa-f]{1,6});")
_CDATA = re.compile(r"<!\[CDATA\[|\]\]>")
_HARD_BREAK = re.compile(r"(?: {2,}|\\)$")
# CommonMark HTML 블록 시작 조건 1~6(7 = 아무 완결 태그 한 줄 은 문단을 끊지 못하고, GFM 표 행도 끊지 못함 — markdown-it 확인).
# 표 다음 줄이 이것으로 시작하면 표가 끝난다. `<별표 1> 문장`·`<b>굵게</b>` 같은 줄은 해당 없음 → 표 행으로 흡수.
_HTML_BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|"
    "fieldset|figcaption|figure|footer|form|frame|frameset|h1|h2|h3|h4|h5|h6|head|header|hr|html|iframe|legend|li|link|"
    "main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|"
    "title|tr|track|ul"
)
_HTML_BLOCK_START = re.compile(
    r"^ {0,3}(?:<(?:script|pre|style|textarea)(?:[\s>]|$)|<!--|<\?|<![A-Za-z]|<!\[CDATA\[|"
    rf"</?(?:{_HTML_BLOCK_TAGS})(?:[\s/>]|/>|$))",
    re.I,
)


def _cells(line: str) -> list[str]:
    s = line.strip()
    s = _ESCAPED.sub("xx", s)  # 이스케이프한 `\|` 는 셀 경계가 아니다
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return s.split("|")


def _inline_violations(line: str, ln: int, out: list[Violation]) -> None:
    raw = line
    s = _ESCAPED.sub("  ", line)  # 이스케이프 문자는 문법이 아님(길이 보존)
    if _CODE_SPAN.search(s):
        out.append(Violation("inline_code", ln, raw[:120]))
        s = _CODE_SPAN.sub(lambda m: " " * len(m.group(0)), s)
    if _HTML_COMMENT.search(s):
        out.append(Violation("html_comment", ln, raw[:120]))
    if _CDATA.search(s):
        out.append(Violation("cdata_marker", ln, raw[:120]))
    if _IMAGE.search(s):
        out.append(Violation("image", ln, raw[:120]))
    if _LINK.search(s) or _AUTOLINK.search(s) or _BARE_URL.search(s) or _REF_DEF.match(s):
        out.append(Violation("link", ln, raw[:120]))
    if _FOOTNOTE.search(s):
        out.append(Violation("footnote_ref", ln, raw[:120]))
    if _BOLD.search(s) or _ITALIC_STAR.search(s) or _ITALIC_UND.search(s):
        out.append(Violation("emphasis", ln, raw[:120]))
    if _HTML_TAG.search(s):
        out.append(Violation("html_tag", ln, raw[:120]))
    if _ENTITY.search(s):
        out.append(Violation("html_entity", ln, raw[:120]))


_LIST_MARK = re.compile(r"^([ \t]*)([-+*]|\d{1,9}[.)])([ \t]*)(?=\S|$)")


def _lead_cols(line: str) -> int:
    """줄머리 공백의 칸 수(탭은 4칸 정지)."""
    lead = len(line) - len(line.lstrip(" \t"))
    return len(line[:lead].expandtabs(4))


def _drop_cols(line: str, n: int) -> str:
    """줄머리에서 n 칸을 뗀다(탭은 펼쳐서). 컨테이너(목록 항목)의 이어 쓰기 들여쓰기를 걷어 낼 때 쓴다."""
    if n <= 0:
        return line
    lead = len(line) - len(line.lstrip(" \t"))
    head = line[:lead].expandtabs(4)
    return head[min(n, len(head)) :] + line[lead:]


def _item_content_col(line: str) -> int | None:
    """목록 항목 줄이면 그 항목의 내용 열(CommonMark: 표지 뒤 공백 1~4칸, 5칸 이상·빈 항목은 표지+1)."""
    m = _LIST_MARK.match(line)
    if not m:
        return None
    lead = len(m.group(1).expandtabs(4))
    end = lead + len(m.group(2))
    gap = len(m.group(3).expandtabs(4))
    if gap == 0 and line[m.end() :].strip():  # "-x" 는 항목이 아님
        return None
    return end + 1 if gap == 0 or gap > 4 else end + gap


def _ends_table(body: str) -> bool:
    """표 다음 줄이 다른 블록을 시작하는가(그러면 표가 끝나고 행이 아님). 나머지 줄은 GFM 에서 행으로 붙는다
    — `|` 없는 문단 줄이 붙으면 셀 안 줄바꿈의 흔적이라 table_row_break."""
    return bool(
        _FENCE.match(body)
        or _ATX.match(body)
        or _BLOCKQUOTE.match(body)
        or _THEMATIC.match(body)
        or _HTML_BLOCK_START.match(body)
        or _item_content_col(body) is not None
    )


def check_md_v1(text: str) -> list[Violation]:
    return _scan(text)[0]


def _scan(text: str) -> tuple[list[Violation], list[tuple[str, int]]]:
    """방언 v1 검사 본체 — (위반 목록, 줄마다 (역할, 컨테이너 열)). 역할은 blank·fence_open·fence_body·fence_close·
    table_head·table_delim·table_row·heading·other. 구조 보조 함수(code_blocks 등)가 같은 판정을 쓰게 한다.

    방언 v1 검사. 목록 항목 안의 블록(울타리·표·헤딩 등)은 그 항목의 이어 쓰기 들여쓰기(깊이 d 면 2d+2 칸,
    CommonMark 목록 안 블록)를 뗀 뒤 판정한다 — types.toml dialect.md_v1_syntax 의 requires 주석.

    컨테이너 추적: 열린 목록 항목의 내용 열 스택. 빈 줄 뒤에 그 열보다 덜 들여쓴 줄이 오면 항목이 닫힌다.
    빈 줄 없이 이어지는 덜 들여쓴 줄은 게으른 이어 쓰기(문단)로 보고 스택을 그대로 둔다.
    울타리는 연 컨테이너 열 + 0~3 칸에서 닫혀야 하고, 닫히기 전에 그 열보다 덜 들여쓴 줄이 오면(컨테이너가 닫혀
    울타리가 끊김) 짝이 맞지 않는 것(unclosed_fence)으로 센다. 표 바로 다음 줄이 컨테이너 열보다 덜 들여쓰였거나
    다른 블록(목록 항목·헤딩·울타리 등)을 시작하면 표가 끝난 것(GFM)이라 위반이 아니고, 그 줄을 다시 판정한다
    (예: 항목 밖으로 빠진 `| 1 | 2 |` 는 표 행이 아니라 pipe_line). 표 바로 다음의 그 밖의 줄은 GFM 에서 행으로
    붙으므로 `|` 로 감싼 같은 열 수의 행이 아니면 table_row_break.
    """
    out: list[Violation] = []
    if "\r" in text:
        out.append(Violation("control_char", text[: text.index("\r")].count("\n") + 1, "CR(\\r)"))
    lines = text.split("\n")
    roles: list[tuple[str, int]] = [("other", 0)] * len(lines)
    fence: str | None = None
    fence_line = 0
    fence_col = 0
    table_cols: int | None = None
    table_col = 0
    items: list[int] = []  # 열린 목록 항목의 내용 열(바깥 → 안)
    prev_kind = "blank"  # blank | para | heading | list | table | fence | indented
    last_nonblank_kind = "blank"
    i = 0
    while i < len(lines):
        line = lines[i]
        ln = i + 1
        lead_cols = _lead_cols(line)
        if fence is not None:
            if line.strip() and lead_cols < fence_col:
                # 울타리를 연 목록 항목이 닫혔다 → 울타리 짝이 맞지 않음. 이 줄은 바깥에서 다시 판정한다.
                out.append(
                    Violation(
                        "unclosed_fence",
                        fence_line,
                        f"{fence} 가 컨테이너 열 {fence_col} 안에서 닫히지 않음",
                    )
                )
                fence = None
                items = [c for c in items if c <= lead_cols]
                continue
            for ch in line:
                if unicodedata.category(ch) == "Cc" and ch != "\t":
                    out.append(Violation("control_char", ln, repr(ch)))
                    break
            m = _FENCE.match(_drop_cols(line, fence_col))
            roles[i] = ("fence_body", fence_col)
            if (
                m
                and m.group(1)[0] == fence[0]
                and len(m.group(1)) >= len(fence)
                and not m.group(2).strip()
            ):
                fence = None
                roles[i] = ("fence_close", fence_col)
                prev_kind = last_nonblank_kind = "fence"
            i += 1
            continue
        for ch in line:
            if unicodedata.category(ch) == "Cc" and ch != "\t":
                out.append(Violation("control_char", ln, repr(ch)))
                break
        stripped = line.strip()
        if not stripped:
            roles[i] = ("blank", 0)
            table_cols = None
            prev_kind = "blank"
            i += 1
            continue

        # 표 안이면 행 규칙만 본다. 표를 끝내는 줄(GFM: 다른 블록의 시작, 또는 컨테이너 열보다 덜 들여써서
        # 표를 담은 목록 항목이 닫힘)은 위반이 아니라 표의 끝 — 바깥에서 다시 판정한다(markdown-it 으로 확인).
        if table_cols is not None and (
            lead_cols < table_col or _ends_table(_drop_cols(line, table_col))
        ):
            out.append(Violation("table_unseparated", ln, line[:120]))
            table_cols = None
            prev_kind = "para"
        if table_cols is not None:
            if (
                stripped.startswith("|")
                and stripped.endswith("|")
                and len(_cells(line)) == table_cols
            ):
                _inline_violations(line, ln, out)
                roles[i] = ("table_row", table_col)
                prev_kind = last_nonblank_kind = "table"
                i += 1
                continue
            out.append(Violation("table_row_break", ln, line[:120]))
            table_cols = None
            prev_kind = last_nonblank_kind = "para"
            i += 1
            continue

        # 컨테이너 열: 빈 줄 뒤면 덜 들여쓴 항목을 닫고, 남은 항목 중 이 줄이 들어가는 가장 깊은 항목의 내용 열
        if prev_kind == "blank":
            items = [c for c in items if c <= lead_cols]
        container = max((c for c in items if c <= lead_cols), default=0)
        body = _drop_cols(line, container)
        rel_lead = lead_cols - container

        m = _FENCE.match(body)
        if m:
            items = [c for c in items if c <= container]
            fence = m.group(1)
            fence_line = ln
            fence_col = container
            roles[i] = ("fence_open", container)
            prev_kind = last_nonblank_kind = "fence"
            i += 1
            continue

        # 들여쓰기 코드: 컨테이너 열에서 4칸 이상, 앞이 빈 줄(또는 문서 처음)
        if rel_lead >= 4 and prev_kind == "blank" and last_nonblank_kind != "indented":
            out.append(Violation("indented_code", ln, line[:120]))
            prev_kind = last_nonblank_kind = "indented"
            i += 1
            continue

        h = _ATX.match(body)
        if h:
            if len(h.group(1)) > 3:
                out.append(Violation("heading_level", ln, line[:120]))
            _inline_violations(line, ln, out)
            roles[i] = ("heading", container)
            prev_kind = last_nonblank_kind = "heading"
            i += 1
            continue

        if _SETEXT.match(body) and prev_kind == "para":
            out.append(Violation("setext_heading", ln, f"{lines[i - 1][:60]!r} / {line[:20]!r}"))
            prev_kind = last_nonblank_kind = "heading"
            i += 1
            continue
        if _THEMATIC.match(body):
            out.append(Violation("thematic_break", ln, line[:120]))
            prev_kind = last_nonblank_kind = "para"
            i += 1
            continue
        if _BLOCKQUOTE.match(body):
            out.append(Violation("blockquote", ln, line[:120]))

        if stripped.startswith("|"):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            nxt_body = _drop_cols(nxt, container) if _lead_cols(nxt) >= container else ""
            # 문단 바로 뒤라도 표가 시작된다(GFM·markdown-it: 표는 문단을 끊고 들어온다 — 문단 마지막 줄이 머리 행).
            # 예전에는 문단 뒤를 표로 보지 않아, 빈 줄 없이 붙은 표와 그 뒤에 행으로 붙는 문장을 놓쳤다(ingest 회차 3 음성 대조).
            if _DELIM_ROW.match(nxt_body) and "-" in nxt_body:
                cols = len(_cells(line))
                if len(_cells(nxt)) != cols or not stripped.endswith("|"):
                    out.append(
                        Violation(
                            "table_row_break", ln, f"머리 {cols}열 / 구분선 {len(_cells(nxt))}열"
                        )
                    )
                _inline_violations(line, ln, out)
                items = [c for c in items if c <= container]
                table_cols = cols
                table_col = container
                roles[i] = ("table_head", container)
                roles[i + 1] = ("table_delim", container)
                prev_kind = last_nonblank_kind = "table"
                i += 2
                continue
            out.append(Violation("pipe_line", ln, line[:120]))

        if _HARD_BREAK.search(line) and i + 1 < len(lines) and lines[i + 1].strip():
            out.append(Violation("hard_break", ln, repr(line[-12:])))
        _inline_violations(line, ln, out)
        col = _item_content_col(body)
        if col is not None:
            items = [c for c in items if c <= container] + [container + col]
            prev_kind = last_nonblank_kind = "list"
        elif items and (prev_kind != "blank" or container > 0):
            prev_kind = last_nonblank_kind = (
                "list"  # 목록 항목의 이어지는 줄(게으른 이어 쓰기 포함)
            )
        else:
            items = []
            prev_kind = last_nonblank_kind = "para"
        i += 1
    if fence is not None:
        out.append(Violation("unclosed_fence", fence_line, f"{fence} 가 닫히지 않음"))
    return out, roles


def strict(vs: list[Violation]) -> list[Violation]:
    return [v for v in vs if v.kind in STRICT_KINDS]


def foreign(vs: list[Violation]) -> list[Violation]:
    return [v for v in vs if v.kind in MEASURED_KINDS]


def measured(vs: list[Violation]) -> list[Violation]:
    return [v for v in vs if v.kind in MEASURED_KINDS]


def extra(vs: list[Violation]) -> list[Violation]:
    return [v for v in vs if v.kind in EXTRA_KINDS]


# ── 표·목록 구조를 읽는 보조 함수(골든 기대값 대조용) ──────────────────────────────


def gfm_tables(text: str) -> list[list[list[str]]]:
    """코드 블록 밖 GFM 표 → [표][행][셀](셀은 strip, 구분선 행 제외). 목록 항목 안의 표도 포함(check_md_v1 과 같은
    컨테이너 판정). 머리 뒤 행은 너그럽게 — `|` 로 시작하는 줄이 이어지는 동안 모은다(열 수가 틀린 행도 넣어 보여 줌)."""
    lines = text.split("\n")
    roles = _scan(text)[1]
    tables: list[list[list[str]]] = []
    i = 0
    while i < len(lines):
        if roles[i][0] != "table_head":
            i += 1
            continue
        col = roles[i][1]
        rows = [[c.strip() for c in _cells(lines[i])]]
        j = i + 2
        while j < len(lines) and lines[j].strip().startswith("|") and _lead_cols(lines[j]) >= col:
            rows.append([c.strip() for c in _cells(lines[j])])
            j += 1
        tables.append(rows)
        i = j
    return tables


def code_blocks(text: str) -> list[str]:
    """닫힌 코드 블록의 내용. 목록 항목 안의 블록은 그 컨테이너 열(이어 쓰기 들여쓰기)을 뗀 내용(CommonMark)."""
    out: list[str] = []
    buf: list[str] = []
    for line, (role, col) in zip(text.split("\n"), _scan(text)[1], strict=True):
        if role == "fence_open":
            buf = []
        elif role == "fence_body":
            buf.append(_drop_cols(line, col))
        elif role == "fence_close":
            out.append("\n".join(buf))
    return out


def outside_code(text: str) -> str:
    """코드 블록 내용을 지운 본문(울타리 줄도 지움). 목록 항목 안의 블록도 지운다."""
    return "\n".join(
        line
        for line, (role, _) in zip(text.split("\n"), _scan(text)[1], strict=True)
        if role not in ("fence_open", "fence_body", "fence_close")
    )


def list_indent(text: str, fragment: str) -> int | None:
    """fragment 가 처음 들어 있는 줄이 목록 항목이면 그 들여쓰기 칸 수, 아니면 None."""
    for ln in text.split("\n"):
        if fragment in ln:
            m = _LIST_ITEM.match(ln)
            if not m:
                return None
            return len(ln) - len(ln.lstrip(" \t"))
    return None


def headings(text: str) -> list[str]:
    """코드 블록 밖 ATX 헤딩 줄(원문 그대로). 목록 항목 안의 헤딩도 포함."""
    return [
        line
        for line, (role, _) in zip(text.split("\n"), _scan(text)[1], strict=True)
        if role == "heading"
    ]
