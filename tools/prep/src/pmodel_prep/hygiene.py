# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""위생 규칙 2~12 와 차단 게이트(docs/tools/prep.md §17.3) — 문서 하나의 본문(`Buf`)에 순서대로 돌리는 순수 함수.

순서(고정): 2 태그 판정 → 3 엔터티 → 4 태그 다시 → 5 NFC → 6 명시 대응표 → 6a 가림 표지 → 7 자모 → 8 PUA → 9 제어 →
10 특수기호 → 11 공백 → 12 「다.」 뒤 공백. 코드 울타리·수식 구간 같은 보호 구간은 단계마다 `Buf` 가 본문에서 다시 찾는다.
셈은 `Counter` 하나에 `<칸>.<이름>` 키로 쌓는다(문서마다 만들어 합침 — 샤드 영수증에 그대로 실림).
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from . import textrules as T
from .buf import Buf, Zone, merge_zones, overlaps
from .params import Hygiene, SourceRule
from .surrogate import Surrogator
from .tables import TableSet


# 닫힌 문법 목록은 params.NormalizeBlockGuard와 prep.md §17.3.5를 따른다.
def _block_markers(line: str) -> dict[str, tuple[int, int]]:
    """문법 토큰의 범위. 선두 공백을 한 번 걷고 각 문자를 상수 번만 본다."""
    body = line.lstrip(" ")
    lead = len(line) - len(body)
    if not body:
        return {}
    found: dict[str, tuple[int, int]] = {}

    def mark(kind: str, end: int) -> None:
        # Leading changed/deleted characters can also expose an existing marker.
        found[kind] = (0, lead + end)

    def separated(end: int) -> bool:
        return end == len(body) or body[end] in " \t"

    def separator_end(end: int) -> int:
        while end < len(body) and body[end] in " \t":
            end += 1
        return end

    head = body[0]
    if head in "`~":
        end = 1
        while end < len(body) and body[end] == head:
            end += 1
        if end >= 3:
            mark("fence", end)
    if head == "#":
        end = 1
        while end < len(body) and body[end] == "#":
            end += 1
        if end <= 6 and separated(end):
            mark("heading", separator_end(end))
    if head == ">":
        mark("blockquote", 1)
    if head in "-+*" and separated(1):
        mark("unordered_list", separator_end(1))
    end = 0
    while end < len(body) and "0" <= body[end] <= "9":
        end += 1
    if 1 <= end <= 9 and end < len(body) and body[end] in ".)" and separated(end + 1):
        mark("ordered_list", separator_end(end + 1))
    if (
        head in "*-_"
        and sum(ch == head for ch in body) >= 3
        and all(ch == head or ch == " " for ch in body)
    ):
        mark("thematic_break", len(body))
    # Split once; every stripped cell must be :?-{3,}:?. No overlapping regex stars.
    cells = body.split("|")
    if cells[0].strip(" ") == "":
        cells = cells[1:]
    if cells and cells[-1].strip(" ") == "":
        cells = cells[:-1]
    table = bool(cells)
    for cell in cells:
        token = cell.strip(" ")
        if token.startswith(":"):
            token = token[1:]
        if token.endswith(":"):
            token = token[:-1]
        if len(token) < 3 or any(ch != "-" for ch in token):
            table = False
            break
    if table:
        mark("table_separator", len(body))
    return found


def normalize_block_kinds(line: str) -> frozenset[str]:
    """들여쓰기 깊이와 기존 구조를 해석하지 않는 선형 시간 블록 머리 분류."""
    return frozenset(_block_markers(line))


def _guarded_sub(buf, cx, st, rx, repl, zones=(), *, counter=None, forced=False):
    """새 문법 토큰에 기여한 치환만 거부한다. 줄 전체 복구/잠금은 하지 않는다.

    `forced` = 게이트 char 칸의 필수 제거(제어·폭 없는 글자·소프트 하이픈·PUA, D2-0371):
    거부하지 않고 적용하되 새 블록 머리가 생긴 범위를 `normalize_forced` 로 표시만 한다."""
    guard = cx.hy.normalize_block_guard
    if guard is None or not guard.enabled:
        return buf.sub(rx, repl, zones, counter=counter)
    text = buf.text
    zs = merge_zones(list(zones) + [(a, b) for a, b, _ in buf.spans("normalize_preserved")])
    starts = [a for a, _ in zs]
    groups = []
    line_lo = 0
    line_hi = text.find("\n")
    if line_hi < 0:
        line_hi = len(text)
    for match in rx.finditer(text):
        a, b = match.span()
        if overlaps(zs, starts, a, b):
            continue
        # Matches are ordered. Walk each line boundary once instead of repeatedly
        # searching the same long line for every mapped character.
        while line_hi < a:
            line_lo = line_hi + 1
            line_hi = text.find("\n", line_lo)
            if line_hi < 0:
                line_hi = len(text)
        lo = line_lo
        while line_hi < max(a, b - 1):
            line_lo = line_hi + 1
            line_hi = text.find("\n", line_lo)
            if line_hi < 0:
                line_hi = len(text)
        hi = line_hi
        if groups and lo <= groups[-1][1]:
            groups[-1][1] = max(hi, groups[-1][1])
            groups[-1][2].append(match)
        else:
            groups.append([lo, hi, [match]])
    accepted = []
    rejected = []
    forced_spans = []
    configured = set(guard.blocks)
    for lo, hi, matches in groups:
        saved = st.copy()
        edits = []
        for match in matches:
            replacement = repl(match) if callable(repl) else match.expand(repl)
            if replacement is not None and replacement != match.group():
                edits.append((match, replacement))
                if counter is not None:
                    counter(match, replacement)
        if not edits:
            continue
        old_kinds = set().union(*(normalize_block_kinds(x) for x in text[lo:hi].split("\n")))
        remaining = set(range(len(edits)))
        # Rejection can expose another grammar token; remove only causal current edits
        # until the remaining candidate introduces no configured block kind.
        while remaining:
            parts = []
            locations = {}
            pos = lo
            length = 0
            for index, (match, replacement) in enumerate(edits):
                if index not in remaining:
                    continue
                prefix = text[pos : match.start()]
                parts.extend((prefix, replacement))
                start = length + len(prefix)
                locations[index] = (start, start + len(replacement))
                length = start + len(replacement)
                pos = match.end()
            parts.append(text[pos:hi])
            candidate = "".join(parts)
            witnesses = []
            line_start = 0
            for line in candidate.split("\n"):
                for kind, (a, b) in _block_markers(line).items():
                    if kind in configured and kind not in old_kinds:
                        witnesses.append((line_start + a, line_start + b))
                line_start += len(line) + 1
            if not witnesses:
                break
            if forced:
                # Anchor at the pre-edit start of each witnessed line; Buf moves anchors.
                starts_old = [lo]
                for line in text[lo:hi].split("\n")[:-1]:
                    starts_old.append(starts_old[-1] + len(line) + 1)
                for a, _b in witnesses:
                    k = min(candidate.count("\n", 0, a), len(starts_old) - 1)
                    forced_spans.append(starts_old[k])
                break
            causal = set()
            for index, (a, b) in locations.items():
                for start, end in witnesses:
                    if (
                        (a < end and start < b)
                        or (a == b and start <= a <= end)
                        or ("\n" in edits[index][1] and b == start)
                    ):
                        causal.add(index)
            if not causal:
                raise RuntimeError("새 Markdown 문법의 원인 치환을 찾지 못함")
            remaining -= causal
        refused = set(range(len(edits))) - remaining
        if refused:
            # All replacers used here are pure except Counter updates. Re-evaluate only
            # accepted/unchanged matches to retain their original accounting exactly.
            st.clear()
            st.update(saved)
            refused_spans = {edits[i][0].span() for i in refused}
            for match in matches:
                if match.span() in refused_spans:
                    continue
                replacement = repl(match) if callable(repl) else match.expand(repl)
                if replacement is not None and replacement != match.group() and counter is not None:
                    counter(match, replacement)
            rejected.extend(edits[i][0].span() for i in sorted(refused))
        accepted.extend(
            (edits[i][0].start(), edits[i][0].end(), edits[i][1]) for i in sorted(remaining)
        )
    # Atomic source spans follow accepted edits through Buf's existing coordinates.
    for a, b in rejected:
        buf.add_span("normalize_reverted", a, b)
        buf.add_span("normalize_preserved", a, b)
    for a in forced_spans:
        buf.add_span("normalize_forced", a, a)
    return buf.apply(accepted)


def normalize_reverted_lines(buf: Buf, kind: str = "normalize_reverted") -> int:
    lines = set()
    cursor = 0
    line = 0
    for start, _end, _ in buf.spans(kind):
        line += buf.text.count("\n", cursor, start)
        cursor = start
        lines.add(line)
    return len(lines)


# ───────────────────────────── 글자 모양 ─────────────────────────────

_C0_KEEP = "\n"
_RX_C0 = re.compile(r"[\x00-\x09\x0b-\x1f]")
_RX_C1 = re.compile(r"[\x7f-\x9f]")
_ZERO_WIDTH = re.compile("[\u200b-\u200f\u2060-\u2064\ufeff]")
_NONCHAR = re.compile("[\ufffe\uffff\ufdd0-\ufdef]")
_SPACE_LIKE = re.compile("[\u00a0\u3000\u2007\u202f]")
_RX_PUA = re.compile("[\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd]")
_RX_CONJ = re.compile("[ᄀ-ᇿꥠ-\ua97fힰ-\ud7ff]+")
_L = re.compile("[ᄀ-ᅟꥠ-ꥼ]")
_V = re.compile("[ᅠ-ᆧힰ-ퟆ]")
_ENTITY = re.compile(r"&(?:#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);")
_MASK_UPPER = re.compile(r"<([A-Z][A-Z0-9_]*)>")
_ATTR = r"""(?:\s+[A-Za-z_:][-A-Za-z0-9_:.]*(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'<>]+))?)*"""
_TRAILING = re.compile(r"[ ]+(?=\n|\Z)")
_INLINE = re.compile(r"(?<=[^\s])[ ]{2,}")
_DA_GAP = re.compile(r"(?<=[가-힣]다)\.(?=[가-힣])")
_LATEX_BROKEN = re.compile(r"([\x07\x08\x09\x0b\x0c\x0d])([A-Za-z]+)")
_LATEX_ESC = {"\x07": "a", "\x08": "b", "\x09": "t", "\x0b": "v", "\x0c": "f", "\x0d": "r"}

#: 새 쪽 번호 꼴 셋(prep.md §17.5.1 ③ · text 입력 `page_number_lines` 와 같은 목록)
PAGE_NUMBER_LINE = re.compile(r"^(?:\d{1,4}|-\s*\d{1,4}\s*-|\d{1,4}\s*/\s*\d{1,4})$")

#: 코드포인트 블록 이름(지운 기호의 `by_block` — 파이썬 표준에 블록 표가 없어 자주 나오는 것만 둠, 나머지는 256 칸 묶음 이름)
_BLOCKS = (
    (0x80, 0xFF, "Latin-1 Supplement"), (0x2000, 0x206F, "General Punctuation"), (0x2070, 0x209F, "Superscripts and Subscripts"),
    (0x20A0, 0x20CF, "Currency Symbols"), (0x2100, 0x214F, "Letterlike Symbols"), (0x2150, 0x218F, "Number Forms"),
    (0x2190, 0x21FF, "Arrows"), (0x2200, 0x22FF, "Mathematical Operators"), (0x2300, 0x23FF, "Miscellaneous Technical"),
    (0x2400, 0x243F, "Control Pictures"), (0x2460, 0x24FF, "Enclosed Alphanumerics"), (0x2500, 0x257F, "Box Drawing"),
    (0x2580, 0x259F, "Block Elements"), (0x25A0, 0x25FF, "Geometric Shapes"), (0x2600, 0x26FF, "Miscellaneous Symbols"),
    (0x2700, 0x27BF, "Dingbats"), (0x27C0, 0x27EF, "Misc Mathematical Symbols-A"), (0x2900, 0x297F, "Supplemental Arrows-B"),
    (0x2B00, 0x2BFF, "Misc Symbols and Arrows"), (0x3000, 0x303F, "CJK Symbols and Punctuation"),
    (0x3200, 0x32FF, "Enclosed CJK Letters and Months"), (0x3300, 0x33FF, "CJK Compatibility"),
    (0xFE30, 0xFE4F, "CJK Compatibility Forms"), (0xFF00, 0xFFEF, "Halfwidth and Fullwidth Forms"),
    (0x1F000, 0x1F02F, "Mahjong Tiles"), (0x1F300, 0x1F5FF, "Misc Symbols and Pictographs"), (0x1F600, 0x1F64F, "Emoticons"),
    (0x1F680, 0x1F6FF, "Transport and Map Symbols"), (0x1F900, 0x1F9FF, "Supplemental Symbols and Pictographs"),
)  # fmt: skip


def block_name(cp: int) -> str:
    for lo, hi, name in _BLOCKS:
        if lo <= cp <= hi:
            return name
    return f"U+{cp // 256:02X}00..U+{cp // 256:02X}FF"


_TARGET_RANGES: str | None = None


def _target_class() -> str:
    """So·Sk·No 이고 U+0080 이상인 글자의 정규식 문자 클래스 본문(처음 한 번만 만듦)."""
    global _TARGET_RANGES
    if _TARGET_RANGES is None:
        runs: list[list[int]] = []
        for cp in range(0x80, 0x110000):
            if 0xD800 <= cp <= 0xDFFF:
                continue
            if unicodedata.category(chr(cp)) in ("So", "Sk", "No"):
                if runs and runs[-1][1] == cp - 1:
                    runs[-1][1] = cp
                else:
                    runs.append([cp, cp])
        _TARGET_RANGES = "".join(
            f"\\U{a:08x}" if a == b else f"\\U{a:08x}-\\U{b:08x}" for a, b in runs
        )
    return _TARGET_RANGES


# ───────────────────────────── 맥락 ─────────────────────────────


@dataclass
class Ctx:
    hy: Hygiene
    ts: TableSet
    rule: SourceRule
    source: str
    surrogator: Surrogator
    pii_mask: list[str]
    pii_keep: list[str]
    pua_family: list[str] = field(default_factory=list)
    restore_jamo: bool = False
    math: bool = False
    form_field: frozenset[str] = frozenset()
    mask_tags: bool = False
    _tag_rx: re.Pattern[str] | None = None
    _target_rx: re.Pattern[str] | None = None
    _charmap_rx: re.Pattern[str] | None = None
    _mask_exact: frozenset[str] | None = None

    @property
    def tag_rx(self) -> re.Pattern[str]:
        if self._tag_rx is None:
            els = "|".join(sorted(self.ts.html_elements, key=lambda s: (-len(s), s)))
            self._tag_rx = re.compile(rf"</?(?:{els}){_ATTR}\s*/?>", re.I)
        return self._tag_rx

    @property
    def target_rx(self) -> re.Pattern[str]:
        if self._target_rx is None:
            extra = "".join(re.escape(c) for c in sorted(self.ts.symbol_extra))
            self._target_rx = re.compile(f"[{_target_class()}{extra}]")
        return self._target_rx

    @property
    def charmap_rx(self) -> re.Pattern[str] | None:
        if self._charmap_rx is None and self.ts.char_map:
            self._charmap_rx = re.compile(
                "[" + "".join(re.escape(c) for c in sorted(self.ts.char_map)) + "]"
            )
        return self._charmap_rx

    @property
    def mask_exact(self) -> frozenset[str]:
        if self._mask_exact is None:
            self._mask_exact = frozenset(f"<{t}>" for t in self.ts.mask_tag_map)
        return self._mask_exact


# ───────────────────────────── 보호 구간 ─────────────────────────────


def fence_zones(text: str) -> list[Zone]:
    """코드 울타리(여는 줄~닫는 줄, 닫히지 않으면 끝까지)의 글자 구간."""
    if "```" not in text and "~~~" not in text:
        return []
    lines = text.split("\n")
    states, _bases, unclosed = T.fence_states(lines)
    if unclosed:  # v1 교훈(s02_clean `_fence_flags`): 짝이 안 맞는 울타리 표시는 울타리가 아님 — 안 그러면 그 뒤 문서 끝까지 위생을 못 탐
        return []
    out: list[Zone] = []
    pos = 0
    start: int | None = None
    for ln, st in zip(lines, states, strict=True):
        end = pos + len(ln)
        if st in ("open", "in", "close"):
            if start is None:
                start = pos
            if st == "close":
                out.append((start, end))
                start = None
        elif start is not None:  # pragma: no cover — 상태가 끊기면 닫음
            out.append((start, pos))
            start = None
        pos = end + 1
    if start is not None:
        out.append((start, len(text)))
    return out


def math_zones(text: str, enabled: bool) -> list[Zone]:
    """`math` 원천의 수식 구간: `$$…$$`(여러 줄 가능)·같은 줄의 `$…$`. 블록 구간은 같은 길이의 다른 글자로 가려 놓고 인라인 짝을 찾는다
    (안 그러면 `$$y$$ … $a$` 에서 `$` 짝이 어긋남)."""
    if not enabled or "$" not in text:
        return []
    blocks = [m.span() for m in re.finditer(r"\$\$.+?\$\$", text, re.S)]
    masked = text
    for a, b in blocks:
        masked = masked[:a] + "\x00" * (b - a) + masked[b:]
    inline = [m.span() for m in re.finditer(r"\$[^\n$\x00]+?\$", masked)]
    return merge_zones([*blocks, *inline])


def table_line_zones(text: str) -> list[Zone]:
    out: list[Zone] = []
    pos = 0
    for ln in text.split("\n"):
        if ln.lstrip(" ").startswith("|"):
            out.append((pos, pos + len(ln)))
        pos += len(ln) + 1
    return out


def zones(
    buf_text: str, cx: Ctx, *, fence: bool = True, math: bool = True, tbl: bool = False
) -> list[Zone]:
    zs: list[Zone] = []
    if fence:
        zs += fence_zones(buf_text)
    if math:
        zs += math_zones(buf_text, cx.math)
    if tbl:
        zs += table_line_zones(buf_text)
    return merge_zones(zs)


# ───────────────────────────── 태그 판정 ─────────────────────────────

_NEWLINE_TAGS = frozenset(
    [
        "br",
        "p",
        "div",
        "hr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "section",
        "article",
        "aside",
        "header",
        "footer",
        "nav",
        "main",
        "blockquote",
        "ul",
        "ol",
        "dl",
        "dt",
        "dd",
        "figure",
        "figcaption",
        "form",
        "center",
        "address",
        "pre",
    ]
)
_TABLE_TAGS = frozenset(
    ["table", "thead", "tbody", "tfoot", "tr", "td", "th", "caption", "colgroup", "col"]
)
_NAME = re.compile(r"</?([A-Za-z0-9]+)")


def find_tags(text: str, cx: Ctx) -> list[tuple[int, int, str]]:
    """좁은 판정의 HTML 태그(시작, 끝, 글) — 알려진 요소 이름 + 속성 꼴. 가림 표지(대문자 정확 일치)와 양식 칸은 태그가 아님.
    규칙 판 `tag-2`(조사 스크립트 `find_html_tags` 의 이식 — 요소 목록·표지 목록은 대응표 파일에서)."""
    out = []
    mask = cx.mask_exact
    ff = cx.form_field
    for m in cx.tag_rx.finditer(text):
        g = m.group()
        if g in mask:
            continue
        if ff and g.startswith("<") and g.endswith(">") and g[1:-1] in ff:
            continue
        out.append((m.start(), m.end(), g))
    return out


def _tag_replacement(g: str) -> str:
    name = _NAME.match(g).group(1).lower()  # type: ignore[union-attr]
    closing = g.startswith("</")
    if name == "li":
        return "\n" if closing else "- "
    if name in _NEWLINE_TAGS:
        return "\n"
    if name in _TABLE_TAGS:
        return " "
    return ""


def step_tags(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    # HTML paragraph/list conversion is intentional structure, not character normalization.
    zs = merge_zones(fence_zones(buf.text))
    zst = [z[0] for z in zs]
    edits = []
    for a, b, g in find_tags(buf.text, cx):
        if zs and overlaps(zs, zst, a, b):
            continue
        edits.append((a, b, _tag_replacement(g)))
        st[f"tags_removed.{_NAME.match(g).group(1).lower()}"] += 1
    buf.apply(edits)


# ───────────────────────────── 엔터티 ─────────────────────────────


def step_entities(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    for _ in range(cx.hy.entity_max_passes):
        zs = fence_zones(buf.text)
        n = _guarded_sub(
            buf,
            cx,
            st,
            _ENTITY,
            _unescape_one,
            zs,
            counter=lambda _m, _r: st.update({"entities": 1}),
        )
        if not n:
            break
    _guarded_sub(buf, cx, st, re.compile(r"<!--"), r"<\\!--")


def _unescape_one(m: re.Match[str]) -> str | None:
    g = m.group()
    # html.unescape accepts a known *prefix* of an unknown name (e.g. &notX;).
    # Only complete declared HTML names are decode candidates; unknowns stay gated.
    if not g.startswith("&#") and g[1:] not in html.entities.html5:
        return None
    r = html.unescape(g)
    return None if r == g else r


# ───────────────────────────── NFC ─────────────────────────────


def step_nfc(buf: Buf, cx: Ctx | None = None, st: Counter[str] | None = None) -> None:
    if unicodedata.is_normalized("NFC", buf.text):
        return
    if cx is None or st is None:
        buf.sub(re.compile(r"\S+"), lambda m: unicodedata.normalize("NFC", m.group()))
    else:
        _guarded_sub(
            buf, cx, st, re.compile(r"\S+"), lambda m: unicodedata.normalize("NFC", m.group())
        )


# ───────────────────────────── 명시 대응표·자모·PUA ─────────────────────────────


def step_char_map(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    rx = cx.charmap_rx
    if rx is None:
        return
    cm = cx.ts.char_map
    zs = fence_zones(buf.text)
    _guarded_sub(
        buf,
        cx,
        st,
        rx,
        lambda m: cm[m.group()][0],
        zs,
        counter=lambda m, _r: st.update({f"char_map.{cm[m.group()][1]}": 1}),
    )


def restore_jamo(text: str, inv: dict[str, str]) -> tuple[str, int]:
    """NFC 뒤에도 조합되지 않고 남은 결합 자모 **연속열**을 호환 자모로(옛 한글 음절 블록은 그대로).
    (조사 스크립트 `restore_jamo` 의 이식 — 역표는 `clean_tables/jamo_restore.tsv`.)"""
    n = 0

    def rep(m: re.Match[str]) -> str:
        nonlocal n
        run = m.group()
        if any(_L.fullmatch(a) and _V.fullmatch(b) for a, b in zip(run, run[1:], strict=False)):
            return run
        out = []
        for ch in run:
            c = inv.get(ch)
            if c is None:
                out.append(ch)
            else:
                out.append(c)
                n += 1
        return "".join(out)

    return _RX_CONJ.sub(rep, text), n


def step_jamo(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    if not cx.restore_jamo:
        return
    inv = cx.ts.jamo_restore

    def rep(m: re.Match[str]) -> str | None:
        new, n = restore_jamo(m.group(), inv)
        st["jamo_restored"] += n
        return new

    _guarded_sub(buf, cx, st, _RX_CONJ, rep)


def step_pua(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    tabs = [(f, cx.ts.pua[f]) for f in cx.pua_family if f in cx.ts.pua]

    def rep(m: re.Match[str]) -> str:
        ch = m.group()
        for fam, tbl in tabs:
            hit = tbl.get(ch)
            if hit is not None:
                if hit[0]:
                    st[f"pua_mapped.{fam}"] += 1
                else:
                    st[f"pua_removed.{fam}"] += 1
                    st[f"pua_top.U+{ord(ch):04X}"] += 1
                return hit[0]
        st["pua_removed.unmapped"] += 1
        st[f"pua_top.U+{ord(ch):04X}"] += 1
        return ""

    _guarded_sub(buf, cx, st, _RX_PUA, rep, forced=True)


# ───────────────────────────── 제어·안 보이는 글자 ─────────────────────────────


def step_control(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    if cx.math:

        def fix(m: re.Match[str]) -> str | None:
            word = _LATEX_ESC[m.group(1)] + m.group(2)
            return "\\" + word if word in cx.ts.latex_commands else None

        _guarded_sub(buf, cx, st, _LATEX_BROKEN, fix)
    fz = fence_zones(buf.text)

    def ctl(m: re.Match[str]) -> str:
        c = m.group()
        o = ord(c)
        if c == "\x00":
            st["control.nul_to_space"] += 1
            return " "
        if c == "\t":
            st["control.c0"] += 1
            return " "
        if c == "\x0c":
            st["control.c0"] += 1
            return "\n\n"
        if o < 0x20 or o == 0x7F:
            st["control.c0"] += 1
            return ""
        st["control.c1"] += 1
        return ""

    # 탭은 코드 울타리 안에서 둠 — 나머지 C0·C1 은 어디서나.
    # 게이트 char 칸 글자는 반드시 지움(forced, D2-0371) — 블록 차단보다 우선
    def gone(key: str):
        return lambda _m: (st.update({key: 1}), "")[1]

    _guarded_sub(buf, cx, st, re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]"), ctl, forced=True)
    _guarded_sub(buf, cx, st, re.compile(r"\t"), ctl, fz, forced=True)
    _guarded_sub(buf, cx, st, re.compile("\ufffd"), gone("control.fffd"), forced=True)
    _guarded_sub(buf, cx, st, _NONCHAR, gone("control.nonchar"), forced=True)
    _guarded_sub(buf, cx, st, _ZERO_WIDTH, gone("control.zero_width"), forced=True)
    _guarded_sub(buf, cx, st, re.compile("\u00ad"), gone("control.soft_hyphen"), forced=True)
    _guarded_sub(buf, cx, st, re.compile("[\u2028\u2029]"), "\n", forced=True)


# ───────────────────────────── 특수기호 ─────────────────────────────


def step_symbols(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    zs = zones(buf.text, cx)

    def rep(m: re.Match[str]) -> str | None:
        ch = m.group()
        cat = cx.ts.keep_category(ch)
        if cat is not None:
            st[f"symbols_kept.{cat}"] += 1
            return None
        st["symbols_removed.total"] += 1
        st[f"symbols_block.{block_name(ord(ch))}"] += 1
        st[f"symbols_top.U+{ord(ch):04X}"] += 1
        return ""

    _guarded_sub(buf, cx, st, cx.target_rx, rep, zs)


# ───────────────────────────── 공백 ─────────────────────────────


def step_space(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    hy = cx.hy

    def count(_m, _replacement):
        st["whitespace"] += 1

    zs = zones(buf.text, cx)
    _guarded_sub(buf, cx, st, _SPACE_LIKE, " ", zs, counter=count)
    if hy.collapse_inline_spaces:
        zs = zones(buf.text, cx)
        _guarded_sub(buf, cx, st, _INLINE, " ", zs, counter=count)
    zs = zones(buf.text, cx)
    _guarded_sub(buf, cx, st, _TRAILING, "", zs, counter=count)
    zs = zones(buf.text, cx)
    keep = hy.max_blank_lines + 1
    _guarded_sub(buf, cx, st, re.compile(rf"\n{{{keep + 1},}}"), "\n" * keep, zs, counter=count)
    zs = zones(buf.text, cx)
    _guarded_sub(buf, cx, st, re.compile(r"\A\s+|\s+\Z"), "", zs, counter=count)


def step_gap(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    if not cx.hy.sentence_gap_after_da:
        return
    zs = zones(buf.text, cx, tbl=True)
    _guarded_sub(buf, cx, st, _DA_GAP, ". ", zs, counter=lambda _m, _r: st.update({"gaps": 1}))


# ───────────────────────────── 전체 ─────────────────────────────


def run_steps(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    """2~6 — 6a 는 호출자가 doc id 와 함께(`step_surrogate`) 한다.

    6(명시 대응표)이 글자를 바꾸면(예: 전각 `＜HEAD＞` → `<HEAD>`) 2~4 가 못 본 태그·엔터티가 새로 생기므로 바뀌지 않을 때까지(최대 3바퀴) 2~6 을 되풀이한다
    — 위생이 고정점에 이르러야 차단 게이트(마크업 칸)와 고정점 검사(`prep.hygiene_idempotent`)가 맞는다(계약 순서표 §17.3 의 빈틈을 메움 — 구현 절에 기록)."""
    for _ in range(3):
        step_tags(buf, cx, st)
        step_entities(buf, cx, st)
        step_tags(buf, cx, st)  # 4 — 3 이 만든 태그(개수는 2 와 같은 칸에 더함)
        step_nfc(buf, cx, st)
        before = buf.text
        step_char_map(buf, cx, st)
        if buf.text == before:
            break


def step_surrogate(buf: Buf, cx: Ctx, doc_id: str, st: Counter[str]) -> dict[str, int]:
    zs = zones(buf.text, cx)
    res, _skipped = cx.surrogator.run(doc_id, buf.text, zs)
    for tag, n in res.seen.items():
        st[f"mask_tag_items.{tag}"] += n
    for k, v in res.places.items():
        st[f"surrogate_places.{k}"] += v
    buf.apply(res.edits)
    used = set()
    for attr, s, e in res.spans:
        buf.add_span(attr, s, e)
        used.add(attr)
    for a in used:
        st[f"surrogate_docs.{a}"] += 1
    return res.places


def step_rest(buf: Buf, cx: Ctx, st: Counter[str]) -> None:
    step_jamo(buf, cx, st)
    step_pua(buf, cx, st)
    step_control(buf, cx, st)
    step_symbols(buf, cx, st)
    step_space(buf, cx, st)
    step_gap(buf, cx, st)


# ───────────────────────────── 게이트 ─────────────────────────────

GATE_CLASSES = ("char", "symbol", "jamo", "markup", "mask", "space", "page")


@dataclass
class Gate:
    chars: Counter[str] = field(default_factory=Counter)
    items: Counter[str] = field(default_factory=Counter)
    left: list[tuple[str, str, int]] = field(
        default_factory=list
    )  # (칸, 코드/이름, 위치) — 앞 1,000 줄용(문서마다 앞 일부)

    def hit(self, cls: str, what: str, pos: int, nchars: int = 1) -> None:
        self.chars[cls] += nchars
        self.items[cls] += 1
        if len(self.left) < 50:
            self.left.append((cls, what, pos))


def gate(
    text: str,
    cx: Ctx,
    *,
    jamo_unrestored: bool = False,
    page_lines: frozenset[str] | None = None,
    page_spans: list[tuple[int, int]] | None = None,
) -> Gate:
    """§17.3.3 — 남은 수(글자 수 `chars`·낱개 수 `items`)를 칸별로 센다. 쪽 정보 칸은 md 입력만(`page_lines`·`page_spans` 를 줄 때)."""
    g = Gate()
    guard_zones = []
    if cx.hy.normalize_block_guard is not None and cx.hy.normalize_block_guard.enabled:
        probe = Buf(text)
        counts = Counter()
        run_steps(probe, cx, counts)
        step_rest(probe, cx, counts)
        # Only unchanged source lines qualify. Unsafe controls/PUA and HTML remain gated below.
        guard_zones = (
            [(a, b) for a, b, _ in probe.spans("normalize_preserved")] if probe.text == text else []
        )
    guard_zones = merge_zones(guard_zones)
    guard_starts = [a for a, _ in guard_zones]
    fz = fence_zones(text)
    zs_all = merge_zones(fz + math_zones(text, cx.math))
    zst = [z[0] for z in zs_all]
    fst = [z[0] for z in fz]
    fzm = merge_zones(fz)
    # char — 울타리 안도 0(탭만 울타리 안 허용)
    for m in re.finditer(
        "[\x00-\x08\x0b-\x1f\x7f-\x9f\ufffd\ufffe\uffff\ufdd0-\ufdef\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd\u200b-\u200f\u2060-\u2064\ufeff\u00ad\u2028\u2029]",
        text,
    ):
        g.hit("char", f"U+{ord(m.group()):04X}", m.start())
    for m in re.finditer(r"\t", text):
        if not overlaps(fzm, fst, m.start(), m.end()):
            g.hit("char", "U+0009", m.start())
    # symbol — 대상 가운데 남김 목록 밖(울타리·수식 밖)
    for m in cx.target_rx.finditer(text):
        if m.group() == "\ufffd":
            continue  # 범주 So 이지만 char 칸이 이미 셈
        if (
            cx.ts.keep_category(m.group()) is None
            and not overlaps(zs_all, zst, m.start(), m.end())
            and not overlaps(guard_zones, guard_starts, *m.span())
        ):
            g.hit("symbol", f"U+{ord(m.group()):04X}", m.start())
    # jamo
    if cx.restore_jamo and not jamo_unrestored:
        for m in _RX_CONJ.finditer(text):
            g.hit("jamo", f"U+{ord(m.group()[0]):04X}", m.start(), len(m.group()))
    # markup — 태그·엔터티는 울타리 밖, `<!--` 는 어디서나
    for a, b, tg in find_tags(text, cx):
        if not overlaps(fzm, fst, a, b):
            g.hit("markup", tg[:40], a)
    ek = cx.ts.entity_keep
    for m in _ENTITY.finditer(text):
        if ek and m.group()[1:-1] in ek:
            continue  # 대응표 entity_keep — 그대로 둔 원천 글(셈은 prep.entities_kept_items)
        known = m.group().startswith("&#") or m.group()[1:] in html.entities.html5
        if not overlaps(fzm, fst, *m.span()) and not (
            known and overlaps(guard_zones, guard_starts, *m.span())
        ):
            g.hit("markup", m.group(), m.start())
    for m in re.finditer(r"<!--", text):
        g.hit("markup", "<!--", m.start())
    # mask
    for m in _MASK_UPPER.finditer(text):
        tag = m.group(1)
        if overlaps(zs_all, zst, *m.span()):
            continue
        if tag in cx.ts.mask_tag_map and cx.ts.mask_tag_map[tag][0] == "keep":
            continue  # kind = keep — 가림 표지가 아닌 원천 글(§17.3.4)
        if tag in cx.ts.mask_tag_map or cx.mask_tags:
            g.hit("mask", m.group(), m.start())
    # space — 줄끝 공백·빈 줄 여럿·줄 안 공백 2칸+(울타리·수식·줄머리 목록 들여쓰기 밖)
    keep = cx.hy.max_blank_lines + 1
    for rx, what in (
        (_TRAILING, "trailing"),
        (_INLINE, "inline"),
        (re.compile(rf"\n{{{keep + 1},}}"), "blank_lines"),
    ):
        if what == "inline" and not cx.hy.collapse_inline_spaces:
            continue
        for m in rx.finditer(text):
            if not overlaps(zs_all, zst, *m.span()):
                g.hit("space", what, m.start())
    # page(md 입력만)
    if page_lines is not None:
        pos = 0
        for ln in text.split("\n"):
            if " ".join(ln.split()) in page_lines:
                g.hit("page", "page_part_line", pos)
            pos += len(ln) + 1
        for a, b in page_spans or []:
            seg = text[a:b]
            nz = [x for x in seg.split("\n") if x.strip()]
            for ln in (nz[0], nz[-1]) if nz else ():
                if PAGE_NUMBER_LINE.match(ln.strip()):
                    g.hit("page", "edge_page_number", a)
    return g


def kept_entities(text: str, cx: Ctx) -> Counter[str]:
    """대응표 `entity_keep` 의 이름인 `&이름;` 의 수(코드 울타리 밖 — 게이트 마크업 칸이 보는 곳과 같음)."""
    out: Counter[str] = Counter()
    ek = cx.ts.entity_keep
    if not ek or "&" not in text:
        return out
    fzm = merge_zones(fence_zones(text))
    fst = [z[0] for z in fzm]
    for m in _ENTITY.finditer(text):
        name = m.group()[1:-1]
        if name in ek and not overlaps(fzm, fst, *m.span()):
            out[name] += 1
    return out


def uppercase_angle(text: str, cx: Ctx) -> Counter[str]:
    """`mask_tags` 를 선언하지 않은 원천의 대문자 꺾쇠 낱말(글로 둠 — 셈만, 보호 구간 밖)."""
    out: Counter[str] = Counter()
    if cx.mask_tags:
        return out
    zs = zones(text, cx)
    zst = [z[0] for z in zs]
    for m in _MASK_UPPER.finditer(text):
        if m.group(1) not in cx.ts.mask_tag_map and not overlaps(zs, zst, *m.span()):
            out[m.group()] += 1
    return out


def rerun_idempotent(text: str, cx: Ctx) -> str:
    """출력 본문에 2~12(6a 포함 — 표지가 없으니 바뀌지 않음)를 다시 돌린 결과(고정점 검사)."""
    b = Buf(text)
    st: Counter[str] = Counter()
    run_steps(b, cx, st)
    step_surrogate(b, cx, "idempotent-check", st)
    step_rest(b, cx, st)
    return b.text


def unused(*_a: Any) -> None:  # pragma: no cover — 린트 자리
    return None
