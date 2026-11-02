# SPDX-License-Identifier: Apache-2.0
"""원천별 꼴 규칙 가운데 본문 안에서 도는 것(docs/tools/prep.md §17.4·§17.8~§17.10). 코드는 규칙 이름만 알고 원천 이름은 모름 —
어느 규칙을 켜는지는 설정 `clean.source_rules.<원천>`. 판정자는 원천 필드가 먼저이고 본문 휴리스틱은 측정만 한다.

규칙 판: `hdr-1`(머리 줄 길이 상한 120 — 본문 문장을 머리로 오인하지 않게 하는 상수, D2-0049).
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .buf import Buf
from .hygiene import PAGE_NUMBER_LINE, Ctx

HEADER_MAX_CHARS = 120
PRINT_STAMP = re.compile(r"^\s*\d{4}[.\-/]\s*\d{1,2}[.\-/]\s*\d{1,2}\.?\s*인쇄\s*\|\s*\S.*$")
_TERMINAL = ("다.", "요.", ".", "?", "!", "…", "。", "”", "’", "」", "』", '"', "'", ")", "]", ":")
_ITEM = re.compile(r"^\s*(?:[①-⑳㉠-㉻⑴-⒇]|\d{1,3}[.)]|[가-힣][.)]|[-*•]\s)")
_PHONE = re.compile(r"0\d{1,2}[-\s]?\d{3,4}[-\s]?\d{4}")
_MESSENGER = re.compile(
    r"(?i)(?:카톡|카카오톡|텔레그램|텔레|라인|위챗|kakao(?:talk)?|telegram|line|wechat)\s*(?:id|아이디)?\s*[:：]?\s*[@A-Za-z0-9_.\-]{3,}"
)


def get_path(meta: dict[str, Any], dotted: str) -> Any:
    """`metadata` 안의 점 경로 값(없으면 None)."""
    cur: Any = meta
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _lines(text: str) -> list[tuple[int, int, str]]:
    out, pos = [], 0
    for ln in text.split("\n"):
        out.append((pos, pos + len(ln), ln))
        pos += len(ln) + 1
    return out


def drop_lines(buf: Buf, pred: Any, st: Counter[str], key: str) -> None:
    """줄 전체(+ 줄바꿈)를 지움 — pred(줄, 순번) 가 참인 줄."""
    edits = []
    n = len(buf.text)
    for i, (s, e, ln) in enumerate(_lines(buf.text)):
        if pred(ln, i):
            edits.append((s, min(e + 1, n), ""))
            st[f"removed_lines.{key}"] += 1
            st[f"removed_chars.{key}"] += len(ln)
    buf.apply(edits)


def header_lines(buf: Buf, meta: dict[str, Any], field: str, st: Counter[str]) -> None:
    """쪽마다 되풀이된 사건 머리: 원천 필드 값(공백 제거 비교)을 담은 120자 이하 줄이 같은 글로 두 번 이상이면 첫 줄만 남김."""
    v = get_path(meta, field)
    if not isinstance(v, str) or not v.strip():
        return
    needle = "".join(v.split())
    seen: Counter[str] = Counter()

    def pred(ln: str, _i: int) -> bool:
        if len(ln) > HEADER_MAX_CHARS or needle not in "".join(ln.split()):
            return False
        k = " ".join(ln.split())
        seen[k] += 1
        return seen[k] > 1

    drop_lines(buf, pred, st, "header_lines")


def page_number_lines(buf: Buf, st: Counter[str]) -> None:
    drop_lines(
        buf, lambda ln, _i: bool(PAGE_NUMBER_LINE.match(ln.strip())), st, "page_number_lines"
    )


def print_stamp_lines(buf: Buf, st: Counter[str]) -> None:
    drop_lines(buf, lambda ln, _i: bool(PRINT_STAMP.match(ln)), st, "print_stamp_lines")


def math_delimiters(buf: Buf) -> None:
    """`\\(…\\)` → `$…$`, `\\[…\\]` → `$$…$$`(이미 `$`·`$$` 이면 그대로, 구간 안 글자는 바꾸지 않음)."""
    buf.sub(re.compile(r"\\\[(.+?)\\\]", re.S), lambda m: "$$" + m.group(1) + "$$")
    buf.sub(re.compile(r"\\\((.+?)\\\)", re.S), lambda m: "$" + m.group(1) + "$")


def think_spans(buf: Buf, markers: list[str], st: Counter[str]) -> None:
    """여는·닫는 표지 사이 = 생각 구간 — 표지는 지우고 구간을 속성 `think` 로. 닫는 표지가 없으면 문서 끝까지(`unclosed`)."""
    op, cl = markers
    if op not in buf.text:
        return
    text = buf.text
    edits: list[tuple[int, int, str]] = []
    spans: list[tuple[int, int]] = []  # 지운 뒤 좌표를 위해 누적 이동 계산
    i = 0
    cum = 0
    while True:
        a = text.find(op, i)
        if a < 0:
            break
        b = text.find(cl, a + len(op))
        if b < 0:
            edits.append((a, a + len(op), ""))
            spans.append((a - cum, len(text) - len(op) - cum))
            st["think_spans.unclosed"] += 1
            st["think_spans.marked"] += 1
            break
        edits.append((a, a + len(op), ""))
        edits.append((b, b + len(cl), ""))
        spans.append((a - cum, b - len(op) - cum))
        cum += len(op) + len(cl)
        st["think_spans.marked"] += 1
        i = b + len(cl)
    buf.apply(edits)
    for s, e in spans:
        buf.add_span("think", s, e)


def ad_counts(text: str, keywords: tuple[str, ...]) -> tuple[int, int]:
    """(키워드 적중 수 — NFC 뒤 부분 문자열, 연락처 꼴 줄 수)."""
    hits = sum(text.count(k) for k in keywords)
    contact = sum(1 for ln in text.split("\n") if _PHONE.search(ln) or _MESSENGER.search(ln))
    return hits, contact


def join_commentary(text: str) -> str:
    """해설 줄바꿈 이음(꼴 §2.1 (1)): 줄 끝이 종결 부호이거나 번호 항목 줄이면 줄바꿈을 두고, 그 밖은 다음 줄과 공백 1칸으로 이음."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    for i, ln in enumerate(lines):
        cur = ln.rstrip()
        if not out:
            out.append(cur)
            continue
        prev = out[-1]
        if (
            not prev.strip()
            or not cur.strip()
            or prev.endswith(_TERMINAL)
            or _ITEM.match(prev)
            or _ITEM.match(cur)
        ):
            out.append(cur)
        else:
            out[-1] = prev + " " + cur.lstrip()
        del i
    return "\n".join(out)


def has_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    return any(p in text for p in phrases)


def apply_text_rules(buf: Buf, meta: dict[str, Any], cx: Ctx, st: Counter[str]) -> None:
    """원천 규칙 중 본문을 바꾸는 줄 규칙(위생 0 자리 — 쪽 정보가 없는 text 입력의 쪽 번호·머리 줄)."""
    r = cx.rule
    if r.header_lines is not None:
        header_lines(buf, meta, r.header_lines.field, st)
    if r.page_number_lines:
        page_number_lines(buf, st)
    if r.print_stamp_lines:
        print_stamp_lines(buf, st)
