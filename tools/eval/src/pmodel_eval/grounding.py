# SPDX-License-Identifier: Apache-2.0
"""근거 충실성 채점 `gr-1`(docs/tools/eval.md §21.3.2 ④) — eval 규칙(학습 보상이 아니라 `pmodel-verify` 에 넣지 않음). 순수 함수.

답 꼴: 마지막 `판단:` 줄(긍정·부정) 뒤에 `근거: <지문의 문장>` 줄들.
① 판단 = 마지막 `판단:` 줄(긍정·부정이 정확히 하나가 아니면 판단 없음).
② 인용 = 그 뒤 `근거:` 줄들 — 앞뒤 공백과 감싼 따옴표 한 쌍(「」『』""''“”‘’)만 벗김. 벗긴 뒤 빈 인용은 세지 않음.
③ 인용마다 「찾음」 = NFC 뒤 지문(NFC)의 부분 문자열. 여러 자리면 사람 근거 구간과 가장 많이 겹치는 자리, 같으면 앞 자리.
④ 문항 칸: polarity_ok · faithful(인용 ≥ 1 ∧ 모두 찾음) · hit(찾은 인용 구간 합집합 ∩ 사람 근거 구간 합집합 > 0 글자) ·
   evidence_f1(두 합집합의 글자 F1 — 찾은 인용만) · citations[{chars, found}] · no_citation.
글자 셈은 코드포인트, 공백 글자(str.isspace)는 합집합에서 뺀다(설계 범위 안의 결정 — 사람 근거가 줄바꿈을 품어도 줄마다 나눠 인용하면 만점이 되게).
문턱은 두지 않는다(「겹침 문턱」 같은 처음 정하는 값 없음 — §21.3.2 ④).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

NAME = "gr-1"
VERSION = "gr-1"
POLARITIES = ("긍정", "부정")
QUOTE_PAIRS = (("「", "」"), ("『", "』"), ('"', '"'), ("'", "'"), ("“", "”"), ("‘", "’"))
_JUDGE = re.compile(r"^\s*판단\s*[:：]\s*(.*)$")
_CITE = re.compile(r"^\s*근거\s*[:：]\s*(.*)$")
ANSWER_FORMAT = "판단: 긍정|부정\n근거: <지문의 문장>"


def source_sha256() -> str:
    """이 채점 규칙의 지문 — 묶음 줄·머리의 verifier.sha256(소비자 heldeval 이 같은 사본인지 대조)."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def strip_quote(s: str) -> str:
    t = s.strip()
    for a, b in QUOTE_PAIRS:
        if len(t) >= 2 and t.startswith(a) and t.endswith(b):
            return t[len(a) : len(t) - len(b)].strip()
    return t


def parse(answer: str) -> tuple[str | None, list[str]]:
    """답 → (판단 | None, 인용 목록). 판단 줄이 없으면 (None, [])."""
    lines = nfc(str(answer)).replace("\r\n", "\n").split("\n")
    last = None
    for i, ln in enumerate(lines):
        if _JUDGE.match(ln):
            last = i
    if last is None:
        return None, []
    head = _JUDGE.match(lines[last]).group(1)  # type: ignore[union-attr]
    found = [p for p in POLARITIES if p in head]
    pol = found[0] if len(found) == 1 else None
    quotes = []
    for ln in lines[last + 1 :]:
        m = _CITE.match(ln)
        if m:
            q = strip_quote(m.group(1))
            if q:
                quotes.append(q)
    return pol, quotes


def positions(spans: Sequence[Sequence[int]], text: str) -> set[int]:
    """구간 합집합의 코드포인트 위치(공백 글자 뺌)."""
    out: set[int] = set()
    for s, e in spans:
        out.update(i for i in range(int(s), int(e)) if not text[i].isspace())
    return out


def locate(quote: str, context: str, gold: set[int]) -> tuple[int, int] | None:
    """인용의 자리 — 여러 자리면 사람 근거와 가장 많이 겹치는 자리, 같으면 앞 자리. 없으면 None."""
    best: tuple[int, int] | None = None
    best_ov = -1
    start = context.find(quote)
    while start >= 0:
        span = (start, start + len(quote))
        ov = len(positions([span], context) & gold)
        if ov > best_ov:
            best, best_ov = span, ov
        start = context.find(quote, start + 1)
    return best


def score(answer: str, context: str, gold: Mapping[str, Any]) -> dict[str, Any]:
    """문항 하나 채점 — gold = {polarity, evidence[], evidence_spans[[s, e]]}(묶음 줄의 gold)."""
    ctx = nfc(str(context))
    want = positions(gold.get("evidence_spans") or [], ctx)
    pol, quotes = parse(answer)
    cites = []
    got: set[int] = set()
    for q in quotes:
        span = locate(q, ctx, want)
        cites.append({"chars": len(q), "found": span is not None})
        if span is not None:
            got |= positions([span], ctx)
    inter = len(got & want)
    p = inter / len(got) if got else 0.0
    r = inter / len(want) if want else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {
        "polarity": pol,
        "polarity_ok": pol is not None and pol == gold.get("polarity"),
        "faithful": bool(cites) and all(c["found"] for c in cites),
        "hit": inter > 0,
        "evidence_f1": round(f1, 6),
        "citations": cites,
        "no_citation": not cites,
    }


def ideal_answer(gold: Mapping[str, Any]) -> str:
    """사람 근거를 정답 꼴로 — 판단 줄 + 사람 근거 글의 줄마다 `근거:` 한 줄(postcheck eval.held_gold_passes 가 만점인지 봄)."""
    lines = [f"판단: {gold.get('polarity')}"]
    for ev in gold.get("evidence") or []:
        lines += [f"근거: {x.strip()}" for x in str(ev).split("\n") if x.strip()]
    return "\n".join(lines)


def full_marks(r: Mapping[str, Any]) -> bool:
    return bool(r["polarity_ok"] and r["faithful"] and r["hit"] and r["evidence_f1"] == 1.0)
