# SPDX-License-Identifier: Apache-2.0
"""조각 규칙 `chunk-1`(docs/design/generation-common.md §G2.2) — 정제 문서의 학습 쪽 보기 글을 조각으로 빈틈·겹침 없이 덮는다.

결정적 순수 함수만: 같은 글·같은 값 → 같은 조각. 표·코드 블록은 쪼개지 않는다(`oversize_block` 으로 셈).
조각 = 글[start:end] 코드포인트 반열린 구간. 모든 조각의 합이 글 전체(조각 사이 빈틈·겹침 0).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from .mdsyntax import fence_states

RULE = "chunk-1"
BOUNDARIES = ("doc", "article", "item", "paragraph", "line", "sentence")
#: 법령·행정규칙 갈래 — 조(`## 제N조`) → 항(원문자 ①…) → 문단 → 줄 → 문장 순으로 자름. 그 밖은 문단 → 줄 → 문장.
LEGAL_LEVELS = ("article", "item", "paragraph", "line", "sentence")
OTHER_LEVELS = ("paragraph", "line", "sentence")

_ARTICLE = re.compile(r"^## ")
_ITEM = re.compile(r"^(?:- )?[①-⑳㉑-㉟㊱-㊿]")
_SENT = re.compile(r"(?<=[가-힣][.!?])[ ]+(?=\S)")


def rule_digest(min_chars: int, max_chars: int) -> str:
    """규칙 지문 8자 — 규칙 이름·하한·상한·수준 표를 묶음(값이 바뀌면 조각 id 가 달라진다)."""
    body = {
        "rule": RULE,
        "min_chars": min_chars,
        "max_chars": max_chars,
        "legal_levels": LEGAL_LEVELS,
        "other_levels": OTHER_LEVELS,
    }
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


def is_legal(doc_kind: str | None, source: str | None) -> bool:
    return any(
        (doc_kind or "").startswith(p) or (source or "").startswith(p) for p in ("law", "admrul")
    )


@dataclass(frozen=True)
class Piece:
    start: int
    end: int
    boundary: str  # 이 조각의 끝을 자른 수준(마지막 조각 = doc)
    short: bool
    oversize: bool  # 한 덩어리(표·코드·구분점 없는 긴 줄)가 상한을 넘어 그대로 둔 조각


class _Doc:
    """줄 구조 — 각 수준의 자를 수 있는 자리를 미리 구한다."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.lines = text.split("\n")
        self.off: list[int] = []
        pos = 0
        for ln in self.lines:
            self.off.append(pos)
            pos += len(ln) + 1
        self.state, _, _ = fence_states(self.lines)
        self.table = [
            self.state[i] is None and ln.strip().startswith("|") for i, ln in enumerate(self.lines)
        ]

    def line_at(self, offset: int) -> int:
        lo, hi = 0, len(self.off) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.off[mid] <= offset:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def atomic_joint(self, i: int) -> bool:
        """줄 i-1 과 i 사이에 자를 수 없음 — 같은 코드 울타리 안이거나 같은 표."""
        if i <= 0:
            return False
        if self.state[i] in ("in", "close"):
            return True
        return self.table[i] and self.table[i - 1]

    def cuts(self, level: str, s: int, e: int) -> list[int]:
        out: list[int] = []
        n = len(self.lines)
        for i in range(self.line_at(s), n):
            o = self.off[i]
            if o >= e:
                break
            if o <= s or self.atomic_joint(i):
                continue
            ln = self.lines[i]
            if level == "article":
                ok = self.state[i] is None and bool(_ARTICLE.match(ln))
            elif level == "item":
                ok = self.state[i] is None and bool(_ITEM.match(ln))
            elif level == "paragraph":
                ok = (
                    bool(ln.strip())
                    and i > 0
                    and not self.lines[i - 1].strip()
                    and self.state[i - 1] is None
                )
            else:  # line
                ok = True
            if level != "sentence" and ok:
                out.append(o)
        if level == "sentence":
            for m in _SENT.finditer(self.text, s, e):
                cut = m.end()
                if cut <= s or cut >= e:
                    continue
                i = self.line_at(cut)
                if self.state[i] is None and not self.table[i]:
                    out.append(cut)
        return out


def _atoms(
    doc: _Doc, s: int, e: int, levels: tuple[str, ...], end_level: str, max_chars: int
) -> list[tuple[int, int, str, bool]]:
    """[s, e) 를 상한 이하 덩어리로. (start, end, 끝 수준, 상한 초과 덩어리 여부)."""
    if e - s <= max_chars:
        return [(s, e, end_level, False)]
    for k, level in enumerate(levels):
        cuts = doc.cuts(level, s, e)
        if not cuts:
            continue
        bounds = [s, *cuts, e]
        out: list[tuple[int, int, str, bool]] = []
        for a, b, last in zip(
            bounds[:-1], bounds[1:], [*([False] * (len(bounds) - 2)), True], strict=True
        ):
            out += _atoms(doc, a, b, levels[k + 1 :], end_level if last else level, max_chars)
        return out
    return [(s, e, end_level, True)]


def chunk_text(text: str, *, legal: bool, min_chars: int, max_chars: int) -> list[Piece]:
    """글 전체를 덮는 조각 목록. 빈 글이면 빈 목록."""
    if not text:
        return []
    doc = _Doc(text)
    levels = LEGAL_LEVELS if legal else OTHER_LEVELS
    atoms = _atoms(doc, 0, len(text), levels, "doc", max_chars)
    pieces: list[Piece] = []
    cur_s = atoms[0][0]
    cur_e = cur_s
    cur_level = "doc"
    cur_over = False
    for s, e, lv, over in atoms:
        if cur_e > cur_s and e - cur_s > max_chars:
            pieces.append(_piece(text, cur_s, cur_e, cur_level, cur_over, min_chars))
            cur_s, cur_over = s, False
        cur_e, cur_level = e, lv
        cur_over = cur_over or over
    pieces.append(_piece(text, cur_s, cur_e, "doc", cur_over, min_chars))
    return _absorb_blank(text, pieces, min_chars)


def _absorb_blank(text: str, pieces: list[Piece], min_chars: int) -> list[Piece]:
    """공백만인 조각(상한을 넘는 덩어리 둘 사이의 빈 줄 등)은 앞 조각에 붙인다 — 맨 앞이면 뒤 조각에. 덮음·순서는 그대로."""
    out: list[Piece] = []
    carry: int | None = None  # 맨 앞 공백 조각의 시작
    for p in pieces:
        if not text[p.start : p.end].strip() and len(pieces) > 1:
            if out:
                q = out[-1]
                out[-1] = _piece(text, q.start, p.end, p.boundary, q.oversize, min_chars)
            elif carry is None:
                carry = p.start
            continue
        if carry is not None:
            p = _piece(text, carry, p.end, p.boundary, p.oversize, min_chars)
            carry = None
        out.append(p)
    return out


def _piece(text: str, s: int, e: int, level: str, over: bool, min_chars: int) -> Piece:
    return Piece(s, e, level, len(text[s:e].strip()) < min_chars, over)
