# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K)
"""문답 **대조 표**(판 3.5 — 사람 결정 D2-0492 ② (나): 문답 판정에 문장 맞대기식 대조) — 코드가 아는 근거 원문 문장·정답 구간·출처 위치와 질문(진술)을 짝지은 표.

다르게쓰기 묶음 2.14 의 문장 짝 표(`rp.align` — 원문 문장 ↔ 후보 문장을 순서대로 맞댐)를 문답 꼴에 맞게 바꾼 것이다. 문답 후보는 한 문장(응용은 상황 두세 문장 + 질문)이고
근거 문장은 코드가 정답 구간을 고를 때 이미 정했으므로 맞대기 계산 없이 **세 짝**을 짓는다(결정적):

1. 근거 문장 ↔ 질문(진술) — 조건·주체·한정어·기산점·의무/허용/금지가 그대로인가
2. 정답 — 원문 정답 구절 ↔ 코드 정답. 참거짓 거짓 문항은 원문 값 ↔ 바꾼 값과 「근거 문장에 바꾼 값을 넣은 글」(그 글이 원문과 함께 읽을 때 정말 거짓인가), 응용은 규칙의 기준 ↔ 상황의 값
3. 출처 위치 — 근거 문장이 실제로 놓인 곳(법령 이름 · 부칙/본칙 · 조문 제목 줄 · 별표 · 바로 앞 머리글)과 그 뒤 첫 머리글(다른 절) ↔ 질문이 밝힌 출처 이름

`context` 플러그인 `qg.align` 이 판정·망침 칸 프롬프트 자리 `aligned_pairs`(표 글)·`pair_count`(짝 수)로 준다. 등록은 새 모듈(`plugins_judge`)에 둔다 — 요청 쪽 등록 모듈
(`plugins_request`)·생성 칸 구현 모듈(`qgreq`)의 import 닫힘 지문이 흔들리지 않게(다르게쓰기 `rp.align` 과 같은 이유 — GE68). 주제 이름 재료(`attach_topics`)에 기대지 않고
조각 글의 머리글 줄을 직접 읽는다(주제 이름 안내를 꺼도 위치 짝은 그대로).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from . import qakit as K
from .qgtypes import SlotUnit, final_text

QGALIGN_VERSION = "qa-1"
#: 표에 싣는 글 길이 상한(글자) — 원문·후보 전문은 따로 실림
CLIP = 300
#: 조문 제목 줄 — 머리글(`## 제11조(제안서의 보완)`)이든 부칙 본문 줄(`제2조(보상금의 지급에 관한 적용례) 제6조는 …`)이든 줄 첫머리의 「제N조(의M)」와 괄호 제목
_ART_LINE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]*)?(?:[-*][ \t]+)?(제[ \t]?\d+[ \t]?조(?:[ \t]?의[ \t]?\d+)?)(?![ \t]*제?\d)(?:[ \t]*(\([^)\n]{1,60}\)))?",
    re.M,
)
_ADDENDA = re.compile(r"부\s*칙")


def _clip(s: str) -> str:
    s = " ".join(unicodedata.normalize("NFC", s).split())
    return s if len(s) <= CLIP else s[: CLIP - 1] + "…"


def _q(s: str) -> str:
    return f"「{_clip(s)}」"


def _heads(text: str) -> list[tuple[int, str]]:
    return [(p, " ".join(h.split())) for p, h in K.heading_lines(text) if h.strip()]


def _article_before(text: str, pos: int) -> tuple[int, str] | None:
    last = None
    for m in _ART_LINE.finditer(text):
        if m.start() > pos:
            break
        last = (m.start(), re.sub(r"\s+", "", m.group(1)) + (m.group(2) or ""))
    return last


def location(su: SlotUnit) -> tuple[str, str | None]:
    """(근거 문장이 놓인 곳, 근거 문장 뒤 첫 머리글 또는 None) — 조각 글만 읽는 결정적 계산."""
    c = su.chunk
    text = c.text
    pos, end = su.slot.sent_start, su.slot.sent_end
    heads = _heads(text)
    before = [(p, h) for p, h in heads if p < pos]
    after = next((h for p, h in heads if p >= end), None)
    parts: list[str] = []
    if c.legal:
        if c.title:
            parts.append(f"법령 「{c.title}」")
        add = next((h for _p, h in reversed(before) if _ADDENDA.search(h)), None)
        add_pos = next((p for p, h in reversed(before) if _ADDENDA.search(h)), -1)
        if add:
            parts.append(f"부칙 「{add.lstrip('# ').strip()}」")
        elif ":addenda" in c.id:
            parts.append("부칙")
        else:
            parts.append("본칙")
        art = _article_before(text, pos)
        if art and art[0] > add_pos:
            parts.append(f"조문 「{art[1]}」")
        if c.annex:
            label, atitle = c.annex
            parts.append(f"별표 「{(label + ' ') if label else ''}{atitle}」")
    else:
        near = before[-1][1] if before else None
        parts.append(
            f"바로 앞 머리글 「{near.lstrip('# ').strip()}」"
            if near
            else "이 조각 안에서 근거 문장 앞에 머리글 없음"
        )
    return " › ".join(parts), (after.lstrip("# ").strip() if after else None)


def _from_block(block: str) -> tuple[str | None, str | None]:
    """망침 칸 후보 블록(`candidate_text` 꼴)에서 (질문·진술 글, 「정답 구절:」 값) — 망친 글을 그대로 짝에 싣게."""
    q = a = None
    for line in block.splitlines():
        if q is None and line.startswith(("질문: ", "진술: ")):
            q = line.split(": ", 1)[1]
        elif a is None and line.startswith("정답 구절: "):
            a = line.split(": ", 1)[1]
    return q, a


def pair_rows(su: SlotUnit, final: str, answer_override: str | None = None) -> list[str]:
    """대조 표의 짝 줄들(짝 번호 1부터). `final` = 판정이 보는 질문(진술) 글 — 참거짓 거짓 문항은 코드가 값을 바꾼 뒤 글."""
    s = su.slot
    tf = s.form == "truefalse"
    rows = [
        f"[근거 문장 ↔ {'진술' if tf else '질문'}] 원문 {_q(su.sentence)} ↔ {'진술' if tf else '질문'} {_q(final)}"
    ]
    if tf and s.truth is False and s.swap_to:
        rel_s, rel_e = s.start - s.sent_start, s.end - s.sent_start
        swapped = su.sentence[:rel_s] + s.swap_to + su.sentence[rel_e:]
        rows.append(
            f"[거짓 값] 원문 값 {_q(su.span)} ↔ 바꾼 값 {_q(s.swap_to)} · 코드 정답 「거짓」 — 근거 문장에 바꾼 값을 넣은 글 {_q(swapped)}"
        )
    elif tf:
        rows.append(
            f"[정답] 원문 정답 구절 {_q(su.span)} ↔ 코드 정답 「참」(진술에 원문 그대로 있어야 함)"
        )
    elif su.app:
        a = su.app
        rows.append(
            f"[적용 판단] 규칙의 기준 {_q(str(a['rule']))}(정답 구절 {_q(su.span)}) ↔ 상황의 값 {_q(str(a['x_text']))} · 코드 정답 「{a['label']}」"
        )
    else:
        ans = answer_override if answer_override is not None else su.span
        extra = (
            f" · 핵심어(묻는 대상) {_q(su.anchor)}"
            if s.form == "reverse_question" and su.anchor
            else ""
        )
        rows.append(f"[정답] 원문 정답 구절 {_q(su.span)} ↔ 코드 정답 {_q(ans)}{extra}")
    loc, nxt = location(su)
    tail = f" · 근거 문장 뒤 첫 머리글(다른 절) 「{nxt}」" if nxt else ""
    rows.append(
        f"[출처 위치] 근거 문장의 위치 {loc}{tail} ↔ {'진술' if tf else '질문'}이 밝힌 출처 이름(법령·조문·별표·부칙·절)"
    )
    return [f"짝 {i}: {r}" for i, r in enumerate(rows, start=1)]


def align_context(ctx: Any, cell: str, text: str | None) -> dict[str, Any]:
    """`context` 플러그인 `qg.align` — 판정·망침 칸의 자리 `aligned_pairs`(대조 표)·`pair_count`(짝 수). 그 밖 칸은 자리 없음.
    판정 칸의 `text` 는 모델이 쓴 글(코드가 거짓 값으로 바꾸기 전), 망침 칸의 `text` 는 망침 플러그인이 지은 후보 블록이다."""
    if cell not in ("judge", "probe") or text is None:
        return {}
    su = ctx.unit
    if cell == "probe":
        q, a = _from_block(text)
        rows = pair_rows(su, q if q is not None else text, a)
    else:
        rows = pair_rows(su, final_text(su, text))
    return {"aligned_pairs": "\n".join(rows), "pair_count": str(len(rows))}


__all__ = ["CLIP", "QGALIGN_VERSION", "align_context", "location", "pair_rows"]
