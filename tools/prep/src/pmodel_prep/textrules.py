# SPDX-License-Identifier: Apache-2.0
"""prep 판 1 의 본문 규칙 — 괘선 표 정규화(규칙 판 `box-1`)·PII 결정적 마스킹(규칙 판 `pii-1`)·방언 v1 구조 검사.

정본 문안: docs/tools/prep.md §3.2·§3.3, types.toml `table.box_normalized`·`pii.masking_applied`·`dialect.md_v1_syntax`.
이 파일은 **stdlib 만** 쓰고 같은 패키지의 다른 모듈을 import 하지 않는다. 소비 도구 mix 는 울타리·괘선 블록·표지·방언
부분만 발췌해 둔다(`pmodel_mix/textcheck.py` — PII 탐지 재실행은 이 도구 postcheck 몫, D2-0189 ⑦). 규칙을 바꾸면 규칙 판 이름을 올린다.

v1 에서 가져온 것(dsm/pipeline/stages/s02_clean/run.py `box_to_markdown`·`_display_cols`·`_line_kind`·`_cells`):
표시 폭으로 세로선 열 위치를 재는 판정, 표 밖 글자를 잃지 않는 글자 수 대조, 1열 블록은 표가 아님.
버린 것: 열 일치 비율 임계(≥0.9 — 판 1 은 「모두 같음」), 병합 칸 추정 채우기(추정 금지 — 사유로 셈),
여러 줄 칸 잇기(공백이든 붙임이든 — 판 1 은 여러 줄 칸 표를 바꾸지 않고 multiline_cell 로 셈, D2-0189 ⑫).
"""

from __future__ import annotations

import bisect
import re
import unicodedata
from collections.abc import Iterable

BOX_RULES = "box-1"
PII_RULES = "pii-1"

# ───────────────────────────── 표시 폭(display_col_v1) ─────────────────────────────

_ZERO_WIDTH = frozenset("​‌‍⁠﻿")


def char_width_v1(ch: str) -> int:
    """글자 하나의 표시 폭 — east_asian_width W·F·A = 2(괘선 글자는 A — 한국어 표시에서 2칸), 결합 글자(Mn·Me)·
    폭 없는 글자(U+200B 등, 범주 Cf) = 0, 그 밖 1(prep.md §3.2 ②)."""
    if ch in _ZERO_WIDTH:
        return 0
    cat = unicodedata.category(ch)
    if cat in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F", "A") else 1


def display_col_v1(s: str) -> int:
    """문자열의 표시 폭(열 수) — 세로 칸막이 열 위치의 자(도구 상수, 규칙 판 box-1)."""
    return sum(char_width_v1(c) for c in s)


# ───────────────────────────── 코드 울타리 ─────────────────────────────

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


# ───────────────────────────── 괘선 표(box-1) ─────────────────────────────

#: 세로 칸막이(prep.md §3.2 ② 「│┃║ 등」) — 가는·굵은·겹 세로선과 그 점선 꼴
VERTICALS = frozenset("│┃║┆┇┊┋╎╏")
#: 왼쪽 위 모서리 — 블록 안 블록(nested_box) 판정의 자
TOP_LEFT = frozenset("┌┍┎┏╒╓╔╭")
#: 바꾸지 않는 사유(닫힌 목록, prep.md §3.2) — config_keep 은 config clean.box_tables = keep 일 때
KEEP_REASONS = (
    "irregular_columns",
    "single_column",
    "no_row_border",
    "nested_box",
    "multiline_cell",
    "config_keep",
)
_INFO_TEXT = "text"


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


def _dedent(lines: list[str], n: int) -> list[str]:
    return [ln[n:] if ln[:n] == " " * n else ln.lstrip(" ") for ln in lines]


def bar_columns(line: str) -> tuple[int, ...]:
    """세로 칸막이 글자의 표시 열 위치(display_col_v1 로 셈)."""
    col = 0
    out = []
    for ch in line:
        if ch in VERTICALS:
            out.append(col)
        col += char_width_v1(ch)
    return tuple(out)


def _is_rule(line: str) -> bool:
    """가로 테두리 줄 — 박스 글자·공백만, 세로선이 아닌 박스 글자가 하나 이상."""
    return all(c.isspace() or is_box(c) for c in line) and any(
        is_box(c) and c not in VERTICALS for c in line
    )


def _glyphs(lines: Iterable[str]) -> int:
    return sum(1 for ln in lines for c in ln if not c.isspace() and not is_box(c))


def judge_block(
    inner: list[str], multiline_sep: str | None = None
) -> tuple[list[list[str]] | None, str | None]:
    """블록 안 줄들(들여쓰기를 뗀 것) → (행·칸 | None, 바꾸지 않는 사유 | None). 사유는 아래 순서로 처음 걸린 것 하나.

    ① nested_box — 왼쪽 위 모서리로 시작하는 줄이 둘 이상이거나, 모서리가 줄 가운데에 있음(블록 안 블록)
    ② irregular_columns — 가로 테두리 줄에 세로선이 섞임(위아래 병합 칸), 내용 줄에 세로선 아닌 박스 글자가 섞임,
       또는 내용 줄마다 세로 칸막이의 표시 열 위치가 같지 않음(병합 칸 포함)
    ③ single_column — 칸 수 < 2
    ④ no_row_border — 가로 테두리 줄로 나뉜 행이 둘 미만(머리 + 본문 행 하나가 필요)
    ⑤ multiline_cell — 어느 칸이든 글자가 있는 줄이 두 줄 이상(`multiline_sep` 을 주면 판 2: 구분 기호로 이어 GFM — prep.md §17.5.2; 판 1 은 바꾸지 않음 — §3.2 ⑤,
       D2-0189 ⑫: 공백으로 이으면 낱말 가운데를 끊고, 붙여 이으면 띄어 쓴 자리를 붙임)
    """
    lines = [ln.rstrip() for ln in inner if ln.strip()]
    starts = 0
    for ln in lines:
        s = ln.lstrip()
        if s and s[0] in TOP_LEFT:
            starts += 1
        if any(c in TOP_LEFT for c in s[1:]):
            return None, "nested_box"
    if starts > 1:
        return None, "nested_box"
    kinds = ["rule" if _is_rule(ln) else "row" for ln in lines]
    rows_ln = [ln for ln, k in zip(lines, kinds, strict=True) if k == "row"]
    for ln, k in zip(lines, kinds, strict=True):
        if k == "rule" and any(c in VERTICALS for c in ln):
            return None, "irregular_columns"
        if k == "row" and any(is_box(c) and c not in VERTICALS for c in ln):
            return None, "irregular_columns"
    if len({bar_columns(ln) for ln in rows_ln}) > 1:
        return None, "irregular_columns"
    split = [re.split("[" + "".join(sorted(VERTICALS)) + "]", ln) for ln in rows_ln]
    if split:
        left_open = any(p[0].strip() for p in split)
        right_open = any(p[-1].strip() for p in split)
        split = [p[(0 if left_open else 1) : (len(p) if right_open else len(p) - 1)] for p in split]
    ncols = len(split[0]) if split else 0
    if ncols < 2:
        return None, "single_column"
    groups: list[list[list[str]]] = [[]]
    it = iter(split)
    for k in kinds:
        if k == "rule":
            if groups[-1]:
                groups.append([])
        else:
            groups[-1].append(next(it))
    groups = [g for g in groups if g]
    if len(groups) < 2:
        return None, "no_row_border"
    if multiline_sep is None and any(
        sum(1 for part in g if part[j].strip()) > 1 for g in groups for j in range(ncols)
    ):
        return None, "multiline_cell"
    joiner = (
        " " if multiline_sep is None else multiline_sep
    )  # 판 2: 여러 줄 칸은 구분 기호로 이음(prep.md §17.5.2)
    rows = [
        [
            joiner.join(" ".join(part[j].split()) for part in g if part[j].strip())
            for j in range(ncols)
        ]
        for g in groups
    ]
    if _glyphs(lines) != sum(
        len("".join(part[j].split())) for g in groups for part in g for j in range(ncols)
    ):
        return (
            None,
            "irregular_columns",
        )  # 글자 수 대조(손실 없음) — 위 판정이 막아 일어나지 않아야 함
    return rows, None


def gfm_lines(rows: list[list[str]]) -> list[str]:
    """첫 행을 머리로 쓴 GFM 표(칸마다 한 줄 — 여러 줄 칸 표는 judge_block 이 거름). 칸 글자의 `|` 는 `\\|`."""

    def row(cells: list[str]) -> str:
        return "| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |"

    return [row(rows[0]), "| " + " | ".join(["---"] * len(rows[0])) + " |"] + [
        row(r) for r in rows[1:]
    ]


def normalize_boxes(text: str, *, convert: bool) -> tuple[str, int, dict[str, int]]:
    """본문의 대상 블록을 판정해(convert 이면) GFM 으로 바꾼다. → (새 본문, 바꾼 수, 사유별 남긴 수).

    convert = False(config clean.box_tables = keep)이면 판정만 하고 모두 config_keep 으로 센다. 바꾼 표 앞뒤가
    빈 줄이 아니면 빈 줄을 하나 넣는다(GFM 이 앞 문단 줄을 머리로, 뒤 줄을 표 행으로 흡수하지 않게)."""
    kept = dict.fromkeys(KEEP_REASONS, 0)
    blocks = box_blocks(text)
    if not blocks:
        return text, 0, kept
    lines = text.split("\n")
    out: list[str] = []
    cursor = 0
    done = 0
    for o, c, ind in blocks:
        out.extend(lines[cursor:o])
        cursor = c + 1
        if not convert:
            kept["config_keep"] += 1
            out.extend(lines[o : c + 1])
            continue
        rows, why = judge_block(_dedent(lines[o + 1 : c], ind))
        if rows is None:
            kept[str(why)] += 1
            out.extend(lines[o : c + 1])
            continue
        done += 1
        if out and out[-1].strip():
            out.append("")
        out.extend(" " * ind + ln for ln in gfm_lines(rows))
        if c + 1 < len(lines) and lines[c + 1].strip():
            out.append("")
    out.extend(lines[cursor:])
    return "\n".join(out), done, kept


# ───────────────────────────── PII(pii-1) ─────────────────────────────

PII_CATEGORIES = (
    "resident_id",
    "foreigner_id",
    "phone",
    "email",
    "account",
    "passport",
    "driver_license",
    "vehicle_plate",
    "street_address",
)
KEEP_CATEGORIES = ("case_number", "statute_citation")
_MARKER = re.compile(r"\[PII:([a-z_]+)\]")


def marker(category: str) -> str:
    return f"[PII:{category}]"


def _valid_birth(m: re.Match[str]) -> bool:
    yy, mm, dd, g = int(m.group("yy")), int(m.group("mm")), int(m.group("dd")), m.group("g")
    century = 1900 if g in "1256" else 2000
    y = century + yy
    if not 1 <= mm <= 12:
        return False
    days = [
        31,
        29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ]
    return 1 <= dd <= days[mm - 1]


def _not_iso_date(m: re.Match[str]) -> bool:
    """account 거름 — `YYYY-MM-DD` 꼴의 유효한 날짜는 계좌가 아님(설계 범위 안의 판 1 보정)."""
    a, b, c = m.group(0).split("-")
    return not (
        len(a) == 4
        and a[:2] in ("19", "20")
        and len(b) == 2
        and len(c) == 2
        and 1 <= int(b) <= 12
        and 1 <= int(c) <= 31
    )


_RRN = r"(?<![\d-])(?P<yy>\d{2})(?P<mm>\d{2})(?P<dd>\d{2})[ \t]?-[ \t]?(?P<g>GENDER)\d{6}(?![\d-])"
_PLATE_LETTERS = "가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주아바사자배하허호"
_PROVINCES = (
    "서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청북|충청남|충북|충남|전라북|전라남|전북|전남|"
    "경상북|경상남|경북|경남|제주"
)

#: 탐지 규칙 표(규칙 판 pii-1). **순서 = 겹칠 때의 우선순위**(앞 범주가 먼저 자리를 잡음 — 뒤 범주는 그 자리를 건너뜀).
#: foreigner_id 를 resident_id 앞에 두는 까닭: 계약 꼴(resident [1-8]·foreigner [5-8])을 그대로 두면서 둘 다 살아 있게.
#: account 는 phone·사건번호 보호 뒤(prep.md §3.3). 값 = (범주, 정규식, 추가 판정 | None).
PII_RULES_V1: tuple[tuple[str, re.Pattern[str], object], ...] = (
    ("foreigner_id", re.compile(_RRN.replace("GENDER", "[5-8]")), _valid_birth),
    ("resident_id", re.compile(_RRN.replace("GENDER", "[1-8]")), _valid_birth),
    (
        "phone",
        re.compile(
            r"(?<![\d-])(?:\(0(?:1[016789]|2|[3-6][1-5]|70|50[2-8]|80)\)[ \t]?|0(?:1[016789]|2|[3-6][1-5]|70|50[2-8]|80)[ \t]?[-)][ \t]?|0(?:1[016789]|2|[3-6][1-5]|70|50[2-8]|80)[ \t])\d{3,4}[ \t]?-?[ \t]?\d{4}(?![\d-])"
        ),
        None,
    ),
    (
        "email",
        re.compile(
            r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9])"
        ),
        None,
    ),
    ("driver_license", re.compile(r"(?<![\d-])\d{2}-\d{2}-\d{6}-\d{2}(?![\d-])"), None),
    (
        "passport",
        re.compile(r"(?<![A-Za-z0-9])[MSRDG](?:\d{8}|\d{3}[A-Z]\d{4})(?![A-Za-z0-9])"),
        None,
    ),
    (
        "vehicle_plate",
        re.compile(r"(?<!\d)\d{2,3}[ \t]?[" + _PLATE_LETTERS + r"][ \t]?\d{4}(?!\d)"),
        None,
    ),
    ("account", re.compile(r"(?<![\d-])\d{2,6}-\d{2,6}-\d{2,8}(?![\d-])"), _not_iso_date),
    (
        "street_address",
        re.compile(
            r"(?:" + _PROVINCES + r")(?:특별자치시|특별자치도|특별시|광역시|도)?[ \t]+"
            r"(?:[가-힣]{1,10}(?:시|군|구)[ \t]+){0,2}[가-힣0-9·]{1,20}(?:로|길)[ \t]?\d{1,5}(?:-\d{1,5})?(?![\d-])"
        ),
        None,
    ),
)

#: 보호 규칙(pii_keep) — 먼저 보호 구간으로 잡아 가리지 않음
PROTECT_RULES_V1: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "case_number",
        re.compile(
            r"(?<![\d제])\d{2,4}(?!년|월|일|조|항|호|개월|시|분|세|명|원)[가-힣]{1,3}\d{1,7}(?!\d)"
        ),
    ),
    (
        "statute_citation",
        re.compile(
            r"(?:「?[가-힣A-Za-z0-9·ㆍ]{1,40}(?:법률|법|령|규칙|규정|조례)」?[ \t]?)?"
            r"제[ \t]?\d+[ \t]?조(?:[ \t]?의[ \t]?\d+)?(?:[ \t]?제[ \t]?\d+[ \t]?항)?(?:[ \t]?제[ \t]?\d+[ \t]?호)?"
        ),
    ),
)


def protected_spans(text: str, keep: Iterable[str]) -> list[tuple[int, int, str]]:
    keep = set(keep)
    spans: list[tuple[int, int, str]] = []
    for cat, rx in PROTECT_RULES_V1:
        if cat not in keep:
            continue
        for m in rx.finditer(text):
            if m.end() > m.start():
                spans.append((m.start(), m.end(), cat))
    return sorted(spans)


class _Taken:
    """겹치지 않는 구간의 정렬 목록(이분 탐색) — 긴 문서에서 보호·탐지 구간이 많아도 겹침 판정이 선형이 되지 않게."""

    def __init__(self, spans: Iterable[tuple[int, int]]) -> None:
        merged: list[list[int]] = []
        for s, e in sorted(spans):
            if merged and s < merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        self.starts = [m[0] for m in merged]
        self.ends = [m[1] for m in merged]

    def overlaps(self, a: int, b: int) -> bool:
        i = bisect.bisect_right(self.starts, a) - 1
        if i >= 0 and self.ends[i] > a:
            return True
        j = i + 1
        return j < len(self.starts) and self.starts[j] < b

    def add(self, a: int, b: int) -> None:
        i = bisect.bisect_right(self.starts, a)
        self.starts.insert(i, a)
        self.ends.insert(i, b)


def detect(text: str, keep: Iterable[str]) -> tuple[list[tuple[int, int, str]], dict[str, int]]:
    """탐지 — (범주가 붙은 겹치지 않는 구간 목록(시작 순), 보호 범주별 수). 모든 범주를 표 순서로 탐지한다(가리지 않을
    범주도 자리를 잡아 뒤 범주가 그 글자를 먹지 않게). 보호 구간과 겹치는 후보는 버린다."""
    prot = protected_spans(text, keep)
    taken = _Taken((s, e) for s, e, _ in prot)
    prot_n = dict.fromkeys(KEEP_CATEGORIES, 0)
    for _s, _e, c in prot:
        prot_n[c] += 1
    found: list[tuple[int, int, str]] = []
    for cat, rx, extra in PII_RULES_V1:
        for m in rx.finditer(text):
            if extra is not None and not extra(m):  # type: ignore[operator]
                continue
            if taken.overlaps(m.start(), m.end()):
                continue
            taken.add(m.start(), m.end())
            found.append((m.start(), m.end(), cat))
    return sorted(found), prot_n


def mask(
    text: str, categories: Iterable[str], keep: Iterable[str]
) -> tuple[str, dict[str, int], dict[str, int]]:
    """결정적 마스킹 → (새 본문, 범주별 가린 수(가릴 범주 전부 — 0 포함), 보호 범주별 수)."""
    cats = list(categories)
    spans, prot_n = detect(text, keep)
    masked = dict.fromkeys(cats, 0)
    out: list[str] = []
    cur = 0
    for s, e, c in spans:
        if c not in masked:
            continue
        out.append(text[cur:s])
        out.append(marker(c))
        masked[c] += 1
        cur = e
    out.append(text[cur:])
    return "".join(out), masked, prot_n


def residual(
    text: str,
    categories: Iterable[str],
    keep: Iterable[str],
    ignore: Iterable[tuple[int, int]] = (),
) -> dict[str, int]:
    """가린 본문에 탐지 함수를 다시 돌린 수(가릴 범주만) — pii.masking_applied 는 모두 0 이어야 함.
    ignore = 탐지에서 빼는 구간(판 2: 가상 값으로 바꾼 자리는 PII 보호 구간 — 대체 값을 다시 가리지 않음)."""
    cats = set(categories)
    spans, _ = detect(text, keep)
    ig = sorted(ignore)
    out: dict[str, int] = {}
    for s, e, c in spans:
        if c in cats and not any(s < b and a < e for a, b in ig):
            out[c] = out.get(c, 0) + 1
    return out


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
