# SPDX-License-Identifier: Apache-2.0
"""문서·쪽 품질 지표 — v1 조사 `scripts/research/2026-10-23_v1_pdf_conversion/pdf2md_postcheck_rules.py` 의 순수 함수 이식
(docs/tools/pdf2md.md §3.4.4·§3.4.6·§2.6, §13 「가져온 것」).

문턱 중 사람 값(띄어쓰기 탐지·실패 기준)은 파라미터로 받고, 구현 기준값은 아래 도구 상수(contract_version 에 묶임).
v1 원형과의 차이: 문턱을 인자로 받음(원형 기본값 4.5 는 config convert.spacing_word_len 이 가짐), 단 위치는 쪽 크기 대비 0~1
좌표(원형은 pt) — 같은 비율 문턱.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Iterable, Sequence

# ── 도구 상수(pdf2md.md §3 표) ─────────────────────────────────────────────
MIN_HANGUL_WORDS = 30  # 띄어쓰기 판정 최소 한글 어절 수(docs/research/2026-10-15_spacing.md §3)
LOW_OUTPUT_FRAC = 0.5  # 쪽당 출력 글자가 문서 중앙값의 이 비율 미만인 쪽 = low_output(v1 REPORT §5)
# column_switches(v1 원형 그대로): 본문 블록 = 글자 ≥ COL_MIN_CHARS, 왼단 = 오른끝 ≤ COL_LEFT_MAX × 쪽 폭,
# 오른단 = 왼끝 ≥ COL_RIGHT_MIN × 쪽 폭, 2단 쪽 = 두 단 글자가 각각 ≥ COL_SIDE_SHARE
COL_MIN_CHARS = 20
COL_LEFT_MAX = 0.56
COL_RIGHT_MIN = 0.44
COL_SIDE_SHARE = 0.2

HG = re.compile(r"[가-힣]")


def eojeol_len(text: str) -> tuple[float | None, int]:
    """한글이 든 공백 어절의 평균 길이와 개수(D2-0024 탐지기와 같은 정의). 어절이 없으면 (None, 0) — 0 이 아님."""
    toks = [w for w in text.split() if HG.search(w)]
    return (sum(map(len, toks)) / len(toks), len(toks)) if toks else (None, 0)


def spacing_fail(mean: float | None, n: int, fail_len: float) -> bool:
    """처리 뒤 쪽 어절 평균이 여전히 fail_len 초과(어절이 MIN_HANGUL_WORDS 이상인 쪽만 판정)."""
    return mean is not None and n >= MIN_HANGUL_WORDS and mean > fail_len


def column_switches(
    blocks: Sequence[tuple[float, float, float, float, int]], page_width: float = 1.0
) -> int | None:
    """블록 (x0, y0, x1, y1, 글자 수) 를 **주어진 순서대로** 읽을 때 왼단↔오른단 전환 수. 2단 쪽이 아니면 None.
    단 순서(왼 전부 → 오른 전부)면 1(v1 원형 그대로)."""
    body = [b for b in blocks if b[4] >= COL_MIN_CHARS]
    tot = sum(b[4] for b in body) or 1
    side = [
        "L"
        if b[2] <= COL_LEFT_MAX * page_width
        else ("R" if b[0] >= COL_RIGHT_MIN * page_width else "S")
        for b in body
    ]
    lc = sum(b[4] for b, s in zip(body, side, strict=True) if s == "L")
    rc = sum(b[4] for b, s in zip(body, side, strict=True) if s == "R")
    if lc < COL_SIDE_SHARE * tot or rc < COL_SIDE_SHARE * tot:
        return None
    seq = [s for s in side if s != "S"]
    return sum(1 for a, b in zip(seq, seq[1:], strict=False) if a != b)


def low_output_pages(chars_per_page: dict[int, int]) -> list[int]:
    """쪽당 출력 글자가 문서 중앙값의 LOW_OUTPUT_FRAC 미만인 쪽(오름차순). 쪽이 둘 미만이거나 중앙값 0 이면 없음."""
    if len(chars_per_page) < 2:
        return []
    med = statistics.median(chars_per_page.values())
    if med <= 0:
        return []
    return sorted(p for p, n in chars_per_page.items() if n < LOW_OUTPUT_FRAC * med)


_CID = re.compile(r"\(cid:")


def control_problems(text: str) -> list[str]:
    """pdf2md.no_control_chars — C0(줄바꿈 제외)·C1·U+FFFE·U+FFFF·글자열 `(cid:`."""
    bad: dict[str, int] = {}
    for c in text:
        o = ord(c)
        if (o < 0x20 and c != "\n") or 0x80 <= o <= 0x9F or o in (0xFFFE, 0xFFFF):
            k = f"U+{o:04X}"
            bad[k] = bad.get(k, 0) + 1
    out = [f"{k} × {n}" for k, n in sorted(bad.items())]
    if n := len(_CID.findall(text)):
        out.append(f"「(cid:」 × {n}")
    return out


def nonspace_count(texts: Iterable[str]) -> int:
    return sum(1 for t in texts for c in t if not c.isspace())
