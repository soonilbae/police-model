# vendored from: packages/pmodel-gen/src/pmodel_gen/cleanup.py
# sha256: 895ffea620a013f19ea7ec1e7bf0852df84a53e8db6f0de5f4b7a67f85551284
# SPDX-License-Identifier: Apache-2.0
"""정리 `clean-gen-1` 과 엔진 내장 C1 판정(환각 머리말·맺음·주석·생각 샘)(§E2.2 `cleanup`)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from .canon import norm_cmp, sha_hex

BOILERPLATE_HEADS_V1 = (
    r"^\s*(?:다음은|아래는|아래와 같이)[^\n]{0,60}(?:다시\s?(?:쓴|작성한|서술한)|다르게\s?(?:쓴|작성한)|재서술한|바꾼|변환한)[^\n]{0,30}(?:글|문장|내용|결과)?(?:입니다|이다|이에요|[.:])?\s*:?\s*$",
    r"^\s*(?:네[,.]?\s*)?(?:알겠습니다|물론입니다|좋습니다)[^\n]{0,40}$",
    r"^\s*(?:Here is|Here's|Sure)[^\n]{0,80}:?\s*$",
)
BOILERPLATE_TAILS_V1 = (
    r"^\s*(?:이상입니다|이상이다|이상입니다\.)\s*$",
    r"^\s*(?:위와 같이|위처럼)[^\n]{0,60}(?:작성하였습니다|작성했습니다|다시 썼습니다|바꾸었습니다|바꿨습니다)[.]?\s*$",
    r"^\s*(?:도움이 되(?:었|셨)기를|필요하(?:시면|면))[^\n]{0,60}$",
)
ANNOTATION_MARKS_V1 = (
    r"※",
    r"참고\s*:",
    r"\[참고\]",
    r"\(참고",
    r"주\s*:",
    r"주\)",
    r"\*\s*참고",
    r"Note\s*:",
    r"\(설명\s*:",
    r"\(편집자",
    r"\(생성",
    r"\(원문에",
)
_REFUSAL = re.compile(
    r"(?:죄송|미안)[^\n]{0,30}(?:수 없|못|어렵|불가)|(?:도와\s?드릴 수 없|제공해\s?드릴 수 없|답변\s?(?:드리기|할 수) 어렵|작성할 수 없|다시 쓸 수 없)|"
    r"I(?:'m| am) sorry|I can(?:'|no)t|I cannot|As an AI"
)
_THINK_TAG = re.compile(r"<\|?/?think\|?>|<\|?/?thinking\|?>", re.I)
_EMPTY_FORM = re.compile(
    r"^\s*(?:\[[^\]\n]{1,30}\]|(?:원문|텍스트|내용)(?:\s*(?:없음|생략|여기))?|\(?생략\)?|\.{3}|…|N/A|없음)\s*$"
)


def _strip_wrapper(text: str) -> tuple[str, bool]:
    t = text.strip()
    changed = False
    m = re.match(r"^```[A-Za-z0-9_-]*\n(.*)\n```$", t, re.S)
    if m:
        t, changed = m.group(1).strip(), True
    for a, b in (('"', '"'), ("“", "”"), ("「", "」")):
        if len(t) > 2 and t[0] == a and t[-1] == b and t.count(a) == (1 if a != b else 2):
            t, changed = t[1:-1].strip(), True
    m = re.match(r"^\*\*(.+)\*\*$", t, re.S)
    if m and "\n" not in m.group(1):
        t, changed = m.group(1).strip(), True
    return t, changed


def clean_generated(text: str, source: str) -> tuple[str, list[dict[str, Any]]]:
    """정리 규칙 `clean-gen-1`(생성 공통 §G7.1) — 머리·꼬리 상투어, 원문에 없는 덧붙인 설명(주석), 감싼 따옴표·울타리. 반환 = (정리한 글, cleanup[{kind, sha256, chars}])."""
    removed: list[dict[str, Any]] = []

    def note(kind: str, s: str) -> None:
        removed.append({"kind": kind, "sha256": sha_hex(s), "chars": len(s)})

    t, ch = _strip_wrapper(text)
    if ch:
        note("wrapper", text)
    lines = t.split("\n")
    src_n = norm_cmp(source)
    while lines and any(re.match(p, lines[0], re.I) for p in BOILERPLATE_HEADS_V1):
        note("head", lines.pop(0))
    while lines and (
        not lines[-1].strip() or any(re.match(p, lines[-1], re.I) for p in BOILERPLATE_TAILS_V1)
    ):
        if lines[-1].strip():
            note("tail", lines[-1])
        lines.pop()
    mark = re.compile(r"^\s*(?:[-*]\s*)?(?:" + "|".join(ANNOTATION_MARKS_V1) + ")")
    kept: list[str] = []
    for ln in lines:
        if ln.strip() and mark.match(ln) and norm_cmp(ln) not in src_n:
            note("annotation", ln)
            continue
        kept.append(ln)
    t = "\n".join(kept)

    def drop_group(m: re.Match[str]) -> str:
        if norm_cmp(m.group(0)) in src_n:
            return m.group(0)
        note("annotation", m.group(0))
        return ""

    t2 = re.sub(r"[(\[]\s*※[^)\]\n]*[)\]]", drop_group, t)
    return t2.strip(), removed


def is_refusal(text: str) -> bool:
    return bool(_REFUSAL.search(text[:300]))


def is_empty_form(text: str) -> bool:
    t = text.strip()
    return not t or bool(_EMPTY_FORM.match(t))


def _emitted_chars(msg: Mapping[str, Any]) -> int:
    """한 응답에서 눈에 보이게 낸 글자 수 — 본문 + 도구 호출의 이름·인수(호출마다 12 = 구조 부호 어림)."""
    return len(str(msg.get("content") or "")) + sum(
        len(str((tc.get("function") or {}).get("name") or ""))
        + len(str((tc.get("function") or {}).get("arguments") or ""))
        + 12
        for tc in (msg.get("tool_calls") or [])
    )


def think_leak(
    raw_responses: Iterable[Mapping[str, Any]], final_text: str, *, separate_channel: bool = False
) -> str | None:
    """생각 샘 탐지(생성 공통 §G5.3) — 이유 글을 돌려주고 없으면 None.
    ① `reasoning_content`/`reasoning` 칸이 비지 않음 ② 응답 본문·최종 글에 `<think>` 꼴 ③ 마지막 응답의 완성 토큰이 눈에 보인 글에 비해 지나치게 큼
    (> 1.5 × max(보인 글자 수, 최종 글 길이) + 64 — 보인 글자 = 본문 + 도구 호출의 이름·인수, 판 2.5: 한 턴에 도구를 여럿 부르면 인수 토큰이 샘으로 잘못 셈되던 것을 공용으로).
    `separate_channel` = 등록부 항목이 「추론을 따로 칸에 내는 모델」(gpt-oss: `reasoning_channel: separate`)이라고 밝힌 경우 — 그 칸이 차 있는 것은 샘이 아니다(②는 그대로 샘 —
    본문·최종 글에 생각이 섞이면 탈락). ③ 은 완성 토큰에서 `usage.completion_tokens_details.reasoning_tokens` 를 빼고 재며, 그 값을 안 주면 ③ 을 재지 않는다."""
    raws = list(raw_responses)
    for raw in raws:
        m = raw["choices"][0]["message"]
        if not separate_channel and (m.get("reasoning_content") or m.get("reasoning")):
            return "reasoning_content 가 비어 있지 않음"
        if _THINK_TAG.search(str(m.get("content") or "")):
            return "응답에 <think> 꼴 표지"
    if _THINK_TAG.search(final_text):
        return "글에 <think> 꼴 표지"
    # 답 없음(호출 상한·해석 실패)은 그 검사가 잡음 — 빈 글로 토큰 비를 재면 샘으로 잘못 셈
    if raws and final_text:
        last = raws[-1]
        usage = last.get("usage") or {}
        ct = int(usage.get("completion_tokens") or 0)
        if separate_channel:
            rt = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
            if rt is None:
                return None  # 추론 토큰을 안 알려 주는 끝점 — 토큰 비로는 샘을 가를 수 없음
            msg = last["choices"][0]["message"]
            rtext = str(msg.get("reasoning") or msg.get("reasoning_content") or "")
            if not rt and rtext:
                # 추론 칸이 찼는데 0 이라고 알리는 끝점(vLLM gpt-oss — 2026-11-13 실험: 짧은 왕복 답이 전부 샘으로 오판)
                # → 추론 글 길이로 어림(글자 2 개 ≈ 토큰 1 — 넉넉히 빼는 쪽)
                rt = len(rtext) // 2
            ct = max(0, ct - int(rt))
        emitted = max(_emitted_chars(last["choices"][0]["message"]), len(final_text))
        if ct > 1.5 * emitted + 64:
            return f"완성 토큰 {ct} > 1.5 × 글 {emitted} + 64"
    return None
