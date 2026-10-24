# SPDX-License-Identifier: Apache-2.0
"""인쇄 쪽 번호(label) — docs/tools/pdf2md.md §3.5.3, D2-0029(단정하지 않음 — 표시만).

쪽 부속 `page_number` 의 글(앞뒤 `-–—`·공백을 뗀 것)이 아라비아 숫자 1~4자리 또는 로마 숫자일 때만 후보.
같은 갈래(아라비아·로마 따로) 안에서 (물리 쪽 − 숫자) 의 최빈값이 그 갈래 후보 쪽의 절반 이상이고 3쪽 이상일 때,
그 값과 맞는 쪽에만 label(쪽 번호 글 그대로)을 둔다. 최빈값이 여럿이면 차이가 작은 값(결정적).
postcheck `pdf2md.label_rule` 이 같은 함수로 다시 계산해 대조한다.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping

MIN_AGREE_PAGES = 3  # 도구 상수(§3.5.3): 같은 차이를 가진 후보 쪽 수 하한
_ARABIC = re.compile(r"^[0-9]{1,4}$")
_ROMAN = re.compile(
    r"^(?=[ivxlcdm]+$)m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$", re.IGNORECASE
)
_STRIP = " \t-–—"
_ROMAN_VAL = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}


def _roman(s: str) -> int:
    v = [_ROMAN_VAL[c] for c in s.lower()]
    return sum(-x if i + 1 < len(v) and x < v[i + 1] else x for i, x in enumerate(v))


def candidate(text: str) -> tuple[str, int, str] | None:
    """(갈래, 값, 글) 또는 None."""
    t = text.strip(_STRIP)
    if _ARABIC.match(t):
        return ("arabic", int(t), t)
    if t and _ROMAN.match(t):
        return ("roman", _roman(t), t)
    return None


def compute(
    kept_pages: Iterable[int], parts: Iterable[Mapping]
) -> tuple[dict[int, str | None], int]:
    """남은 쪽마다 label(없으면 None)과 labels.pages_label_conflict(최빈 차이가 성립한 갈래에서 그 차이와 다른 후보 쪽 수)."""
    kept = sorted(set(kept_pages))
    cands: dict[int, tuple[str, int, str]] = {}
    for p in parts:
        if p.get("role") != "page_number" or p.get("page") not in kept or p["page"] in cands:
            continue
        c = candidate(str(p.get("text", "")))
        if c is not None:
            cands[p["page"]] = c
    labels: dict[int, str | None] = dict.fromkeys(kept)
    conflict = 0
    for kind in ("arabic", "roman"):
        pages = {pg: c for pg, c in cands.items() if c[0] == kind}
        if not pages:
            continue
        diffs = Counter(pg - c[1] for pg, c in pages.items())
        best = max(diffs.values())
        mode = min((d for d, n in diffs.items() if n == best), key=lambda d: (abs(d), d))
        if best >= MIN_AGREE_PAGES and 2 * best >= len(pages):
            for pg, c in pages.items():
                if pg - c[1] == mode:
                    labels[pg] = c[2]
                else:
                    conflict += (
                        1  # 후보인데 그 갈래 최빈 차이와 다른 쪽(최빈값이 성립한 갈래만, D2-0183 ⑲)
                    )
    return labels, conflict
