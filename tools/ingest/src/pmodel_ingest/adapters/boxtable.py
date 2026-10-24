"""괘선(박스 문자) 표 → GFM 표 (docs/tools/ingest.md §4.1 「박스문자 표」, 계약 v2). v1 `s02_clean/run.py:box_to_markdown` 계열.

박스문자가 든 줄이 연속된 구간 하나가 표 후보 하나, 그 밖의 줄은 문단. GFM 으로 바꾸는 조건(전부, 번호 순):
  1. merged_columns — 내용 줄마다 세로선의 표시 열 위치(동아시아 W·F = 2칸) 집합이 모두 같음
  2. ambiguous_rows — 두 가로선 사이(또는 가로선 없는 표 전체)의 내용 줄이 여럿이면 모든 줄의 모든 칸이 차 있을 때만
     줄 = 행. 빈 칸이 있으면(넘어간 글자인지 세로 병합인지 원천만으로 못 가름) fallback. **셀 안 줄 잇기는 하지 않음**
  3. text_on_rule — 가로선 줄에 박스문자·공백 말고 다른 글자가 없음
  4. merged_rows — 가로선 줄에 세로선(│·┃)이 섞이지 않음(섞이면 위아래 행에 걸친 칸)
  5. too_small — 열 ≥ 2, 행 ≥ 2(첫 행 = 머리)
  6. text_loss — 변환 전후 표 구간 글자 수(박스문자·공백 제외, `\\|` 의 역슬래시 제외, 꼬리표 빼기 전)가 같음
어기면 코드 블록 fallback: 원문 줄을 ```text 안에 정규화 1~5 만 거친 채, **빈 줄만** 지우고 그대로(열 위치 보존).
어긴 조건 하나(번호가 가장 앞선 것)를 render_table_fallback_by_reason 으로 센다. 단위 = 표 구간.
v1 과 다른 점: 열 일치 ≥ 0.9(v1) → 「모두 같음」, 셀 줄 잇기(v1 접힌 행 잇기) → 하지 않음(data-engineer 결함 1·3).
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable

from .common import (
    _SENTINEL_RE,
    DocCtx,
    count_foreign,
    emit_table,
    fence,
    gfm_table,
    paragraphs,
    source_line,
)

BARS = "│┃┆┇┊┋|"
BOX = set("┏┓┗┛┣┫┳┻╋━┃┠┨┯┷┼─│┌┐└┘├┤┬┴╂┿╀╁╃╄╅╆╇╈╉╊┝┥┰┸┞┟┡┢┦┧┩┪┭┮┱┲┵┶┹┺┽┾═║╔╗╚╝╠╣╦╩╬╒╓╕╖╘╙╛╜╞╟╡╢╤╥╧╨╪╫")
HRULE = set("━─┏┓┗┛┣┫┳┻╋┠┨┯┷┼┌┐└┘├┤┬┴═╔╗╚╝╠╣╦╩╬╂┿")
_HANGUL = re.compile(r"[가-힣]")
_MD_SEP = re.compile(r"\|[\s|:\-]+\|")


def is_box_char(c: str) -> bool:
    """박스 그리기 문자(U+2500–U+257F) — 괘선 줄 정의의 자(§4.1 「박스문자 표」, 계약 판 4)."""
    return "\u2500" <= c <= "\u257f"


def has_box(s: str) -> bool:
    """별표 본문의 괘선 줄: 박스 그리기 문자가 하나라도 든 줄(글자로 시작하는 서식 표 줄이 흔함)."""
    return any(is_box_char(c) for c in s)


def body_box_line(s: str) -> bool:
    """별표 밖 본문(부칙·조문·항·호·목)의 괘선 줄: 앞 공백을 뺀 첫 글자가 박스 그리기 문자(계약 판 4).
    줄 중간에만 괘선이 있는 줄(<img> 대체 글자 한 줄 표·줄바꿈 잃은 행정규칙·산식 줄)은 산문 줄."""
    t = s.lstrip()
    return bool(t) and is_box_char(t[0])


def display_cols(line: str) -> list[int]:
    col = 0
    out = []
    for ch in line:
        if ch in BARS:
            out.append(col)
        col += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return out


def line_kind(ln: str) -> str:
    s = ln.strip()
    if not s:
        return "blank"
    if any(c in HRULE for c in s):
        return "rule"
    if any(c in BARS for c in s):
        return "row"
    return "other"


VERTICALS = set("│┃┆┇┊┋║")


def content_lines(seg: list[str]) -> list[str]:
    return [ln for ln in seg if line_kind(ln) == "row"]


def uniform_columns(seg: list[str]) -> tuple[bool, tuple[int, ...]]:
    """조건 1 — 내용 줄의 세로선 표시 열 위치 집합이 모두 같은가."""
    sets = {tuple(display_cols(ln)) for ln in content_lines(seg)}
    if not sets:  # 내용 줄이 없음(가로선만 있는 한 줄 구간 등) — 조건 1 은 성립(공허), 조건 5 too_small 이 막음
        return True, ()
    if len(sets) != 1:
        return False, ()
    return True, next(iter(sets))


def partial_rule(ln: str) -> bool:
    """가로선 줄 안에 순수 세로선이 섞임 = 일부 칸만 가르는 선(위아래로 걸친 칸, 조건 4)."""
    return line_kind(ln) == "rule" and any(c in VERTICALS for c in ln)


def text_on_rule(ln: str) -> bool:
    """가로선 줄에 박스문자·공백 말고 다른 글자가 있음(조건 3, `┌─ 비고 ─┐`)."""
    return line_kind(ln) == "rule" and any(not (c in BOX or c in BARS or c.isspace()) for c in ln)


def glyphs(lines: list[str]) -> int:
    """박스문자·세로선·공백을 뺀 글자 수(조건 6의 자)."""
    drop = BOX | set(BARS) | {" ", "\t", "\u3000"}
    return sum(1 for ln in lines for ch in ln if ch not in drop and not ch.isspace())


def _cells(ln: str) -> list[str]:
    parts = re.split(f"[{re.escape(BARS)}]", ln)
    if len(parts) >= 3:
        parts = parts[1:-1]
    return [" ".join("".join(ch for ch in p if ch not in BOX).split()) for p in parts]


FALLBACK_REASONS = ("merged_columns", "ambiguous_rows", "text_on_rule", "merged_rows", "too_small", "text_loss")


def box_rows(seg: list[str]) -> tuple[list[list[str]] | None, str | None]:
    """표 구간 → (행·칸 | None, 어긴 조건 중 번호가 가장 앞선 것 | None)."""
    ok, _cols = uniform_columns(seg)
    if not ok:
        return None, "merged_columns"
    groups: list[list[list[str]]] = [[]]
    for ln in seg:
        k = line_kind(ln)
        if k == "rule":
            if groups[-1]:
                groups.append([])
        elif k == "row":
            groups[-1].append(_cells(ln))
    groups = [g for g in groups if g]
    rows: list[list[str]] = []
    for g in groups:
        if len(g) > 1 and any(not c for line in g for c in line):
            return None, "ambiguous_rows"
        rows.extend(g)  # 한 줄이면 그 줄이 행, 여러 줄이 모두 차 있으면 줄 = 행
    if any(text_on_rule(ln) for ln in seg):
        return None, "text_on_rule"
    if any(partial_rule(ln) for ln in seg):
        return None, "merged_rows"
    width = max((len(r) for r in rows), default=0)
    if width < 2 or len(rows) < 2:
        return None, "too_small"
    rows = [r + [""] * (width - len(r)) for r in rows]
    if glyphs(seg) != sum(len(c.replace(" ", "")) for r in rows for c in r):
        return None, "text_loss"
    return rows, None


def box_to_markdown(seg: list[str]) -> list[str] | None:
    """표 구간 하나 → GFM 줄들(꼬리표를 떼지 않은 모양, 시험·점검용). 조건을 어기면 None."""
    rows, _ = box_rows(seg)
    return gfm_table(rows) if rows else None


def _segments(lines: list[str], is_box: Callable[[str], bool] = has_box,
              first_text: bool = False) -> list[tuple[str, list[str]]]:
    """줄들을 ('table', 괘선 줄이 연속된 구간) / ('text', 그 밖) 으로 가른다. 한 줄 구간도 표 후보(too_small → 코드 블록).
    first_text = 첫 줄은 표 후보가 아님(항목 표지 줄, 머리와 같은 원천 줄의 나머지)."""
    out: list[tuple[str, list[str]]] = []
    for i, ln in enumerate(lines):
        kind = "table" if is_box(ln) and not (first_text and i == 0) else "text"
        if out and out[-1][0] == kind:
            out[-1][1].append(ln)
        else:
            out.append((kind, [ln]))
    return out


def box_block(seg: list[str], ctx: DocCtx) -> list[str]:
    """표 구간 하나 → GFM 표 줄들(칸 꼬리표는 emit_table 이 `표<n>:<행>:<열>` 로) 또는 ```text 코드 블록 줄들.
    코드 블록은 원문 줄(정규화 1~5) 그대로 — 빈 줄(공백만 있는 줄 포함)만 지우고 줄머리·줄 안 공백·꼬리표는 둔다."""
    st = ctx.stats
    st["box_segments"] += 1
    rows, why = box_rows(seg)
    if rows is not None:
        st["box_to_gfm"] += 1
        return emit_table(rows, ctx)
    st[f"table_fallback:{why}"] += 1
    ctx.annex_table_fallback = True
    return fence("\n".join(ln for ln in seg if ln.strip()), "text").split("\n")


def _split_lines(raw: str) -> list[str]:
    return raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def render_body(raw: str, ctx: DocCtx, amend: Callable[[str], str] | None = None, *, annex: bool = False,
                first_text: bool = False) -> str:
    """목록 밖 본문 필드(조 본문 문단·부칙·번호 없는 본문·별표) → 문단 + 괘선 블록(0열). 정규화 1~5 를 거친 문자열을 받는다.

    괘선 줄의 정의는 annex(별표: 박스문자가 든 줄) / 그 밖(첫 글자가 박스문자). 글 구간은 꼬리표를 빼고(amend) 문단 규칙,
    표 구간은 box_block. 원천 줄머리 공백이 표 판정 전에 지워지지 않게 줄 단위 공백(정규화 6)은 글 구간에서만 한다."""
    amend = amend or (lambda t: t)
    parts: list[str] = []
    for kind, seg in _segments(_split_lines(raw), has_box if annex else body_box_line, first_text):
        if kind == "text":
            t = paragraphs(amend("\n".join(seg)), ctx)
            if t:
                parts.append(t)
        else:
            parts.append("\n".join(box_block(seg, ctx)))
    return "\n\n".join(parts)


def render_item(raw: str, depth: int, ctx: DocCtx, amend: Callable[[str], str] | None = None) -> str:
    """render_item_ex 의 글자열만(블록으로 끝났는지는 버림) — 항목을 하나만 낼 때."""
    return render_item_ex(raw, depth, ctx, amend)[0]


def join_items(items: list[tuple[str, bool]]) -> str:
    """목록 항목들을 잇는다. 블록(GFM 표·코드 블록)으로 끝난 항목 다음에는 빈 줄 하나(§4.1 「블록 바로 앞과 뒤에 빈 줄」) —
    빈 줄 없이 다음 `- ` 줄이 붙으면 GFM 이 표를 거기서 끝내지 못하거나 다음 항목이 표의 행처럼 읽힌다(계약 판 5 수정)."""
    out: list[str] = []
    prev_block = False
    for text, ends_block in items:
        if not text:
            continue
        if out and prev_block:
            out.append("")
        out.append(text)
        prev_block = ends_block
    return "\n".join(out)


def render_item_ex(raw: str, depth: int, ctx: DocCtx, amend: Callable[[str], str] | None = None) -> tuple[str, bool]:
    """목록 항목 하나: `- ` + 원문(표지 포함). 첫 줄(표지 줄)은 표 후보가 아니다. 항목 안 괘선 블록(GFM·코드 블록)은
    모든 줄(울타리 포함) 앞에 이어 쓰기 들여쓰기 2d+2 칸을 붙이고 앞뒤에 빈 줄 하나(§4.1 「목록 항목 안의 표」).
    블록 뒤 그 항목 글은 같은 들여쓰기의 이어 쓰기 줄."""
    amend = amend or (lambda t: t)
    pad = "  " * depth
    lines: list[str] = []          # 들여쓰기 전 줄들. "" = 빈 줄
    first = True

    last_block = False

    def add_block(block: list[str]) -> None:
        nonlocal last_block
        if lines and lines[-1] != "":
            lines.append("")
        lines.extend(block)
        lines.append("")
        last_block = True

    for kind, seg in _segments(_split_lines(raw), body_box_line, first_text=True):
        if kind == "table":
            add_block(box_block(seg, ctx))
            continue
        for ln in amend("\n".join(seg)).split("\n"):
            ln = ln.strip()
            if not ln:
                continue
            m = _SENTINEL_RE.fullmatch(ln)
            if m:
                add_block(emit_table(ctx.tables[int(m.group(1))], ctx))
                first = False
                continue
            last_block = False
            if first:  # 첫 줄은 `- ` 뒤라 헤딩·울타리·표 구분이 될 수 없다 — 세고 `<!--` 만 무력화
                count_foreign(ln, ctx)
                if "<!--" in ln:
                    ctx.stats["escaped_lines"] += 1
                    ln = ln.replace("<!--", "<\\!--")
                lines.append(ln)
            else:
                lines.append(source_line(ln, ctx))
            first = False
        if kind == "text" and lines:
            first = False
    while lines and lines[-1] == "":
        lines.pop()
    while lines and lines[0] == "":
        lines.pop(0)
    if not lines:
        return "", False
    out = [f"{pad}- {lines[0]}"]
    out += [(f"{pad}  {x}" if x else "") for x in lines[1:]]
    return "\n".join(out), last_block


def render_annex_body(raw: str, ctx: DocCtx, threshold: float | None = None,
                      amend: Callable[[str], str] | None = None) -> str:
    """별표 본문 한 덩이(정규화 1~5 를 거친 문자열) → 방언 v1 (문단 + GFM 표 + ```text 코드 블록).

    `amend` 는 문단 쪽 글의 꼬리표 빼기(anchor 는 호출자가 정함). GFM 표 칸은 emit_table 이 `표<n>:<행>:<열>` 로 뗀다.
    fallback 코드 블록은 원문 그대로(빈 줄만 지움).
    """
    if not raw.strip():
        return ""
    if not has_box(raw):
        ctx.stats["annex_plain"] += 1
    return render_body(raw, ctx, amend, annex=True)
