# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(N)
"""규칙 `bm-1` — 학습 기록의 차단 대조 재료(mix.md §26.2, 판 8). sft·blend·rl 공통이고, eval `gennear` 가 이 파일의 **기계 사본**을 떠 간다
(원본이 바뀌면 사본 시험 MX-B7·EV-42 가 실패해 알림). 그래서 이 모듈은 정규화(`norm`) 밖의 무엇에도 기대지 않는다.

1. `meta.qa.question` 이 비지 않은 문자열이면 판 2 그대로 — 열쇠 셋 `question`·`question_answer`·`title_answer`(재료 `meta.qa.{question, answer, title}`).
2. 아니면 대화에서 — 대화 = 기록의 `messages`(sft 기록·rl 과제), 선호 쌍은 `prompt` + `chosen`. **질문 글 = 사용자(user) 발화마다**(비지 않은 문자열),
   **정답 글 = 그 사용자 발화 바로 뒤 assistant 발화**(선호 쌍의 프롬프트 마지막 사용자 발화는 chosen 의 첫 assistant 글 — 없으면 정답 열쇠 없음).
   사용자 발화마다 `question` 열쇠, 뒤 assistant 가 있으면 `question_answer` 열쇠. `title_answer` 는 짓지 않음. system 발화는 재료가 아님.
3. 둘 다로도 질문 글을 하나도 못 지으면 재료 없음(None) — 호출자가 시작 전 검사 `inputs.block_material` 로 거부(조용히 건너뛰지 않음).
4. 한계(고정 문구): 정확 일치라 벤치 문항이 사용자 발화의 **일부**로만 든 경우(앞뒤에 지시를 덧붙임·한 턴에 여러 문항)는 못 잡는다.

동결 명령 `cpt` 는 이 함수가 아니라 판 1 의 `rules.block_hit` 를 그대로 쓴다(호환 증거 — §26.6).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import norm as N

RULE = "bm-1"
META_QA = "meta_qa"
FROM_MESSAGES = "from_messages"


def _text(x: Any) -> str | None:
    return x if isinstance(x, str) and x != "" else None


def _role(m: Any) -> str | None:
    return m.get("role") if isinstance(m, Mapping) else None


def _content(m: Any) -> Any:
    return m.get("content") if isinstance(m, Mapping) else None


def dialog_pairs(rec: Mapping[str, Any]) -> list[tuple[str, str | None]]:
    """대화에서 (질문 글, 정답 글 | None) — 사용자 발화마다 하나(빈 발화는 건너뜀). 규칙 2."""
    if "prompt" in rec and "messages" not in rec:  # 선호 쌍
        prompt = list(rec.get("prompt") or [])
        chosen = list(rec.get("chosen") or [])
        first_chosen = next((_content(m) for m in chosen if _role(m) == "assistant"), None)
        out: list[tuple[str, str | None]] = []
        for i, m in enumerate(prompt):
            if _role(m) != "user" or (q := _text(_content(m))) is None:
                continue
            if i + 1 < len(prompt):
                nxt = prompt[i + 1]
                a = _content(nxt) if _role(nxt) == "assistant" else None
            else:
                a = first_chosen
            out.append((q, a if isinstance(a, str) else None))
        return out
    msgs = list(rec.get("messages") or [])
    out = []
    for i, m in enumerate(msgs):
        if _role(m) != "user" or (q := _text(_content(m))) is None:
            continue
        nxt = msgs[i + 1] if i + 1 < len(msgs) else None
        a = _content(nxt) if _role(nxt) == "assistant" else None
        out.append((q, a if isinstance(a, str) else None))
    return out


def material(rec: Mapping[str, Any]) -> tuple[str | None, list[str], int]:
    """(재료 출처 meta_qa | from_messages | None, 파생 층 열쇠 목록(중복 없음·지은 순서), 재료로 쓴 사용자 발화 수)."""
    meta = rec.get("meta") or {}
    qa = meta.get("qa") if isinstance(meta, Mapping) else None
    if isinstance(qa, Mapping) and _text(qa.get("question")) is not None:
        k = N.keys(str(qa["question"]), str(qa.get("answer") or ""), qa.get("title"))
        return META_QA, list(dict.fromkeys(k.values())), 0
    pairs = dialog_pairs(rec)
    if not pairs:
        return None, [], 0
    keys: list[str] = []
    for q, a in pairs:
        k = N.keys(q, a if a is not None else "")
        keys.append(k["question"])
        if a is not None:
            keys.append(k["question_answer"])
    return FROM_MESSAGES, list(dict.fromkeys(keys)), len(pairs)


def block_keys(rec: Mapping[str, Any]) -> set[str] | None:
    """차단 대조 열쇠 집합 — 재료가 없으면 None(빈 집합이 아님: 「대조 못 함」과 「적중 0」을 가름)."""
    kind, keys, _n = material(rec)
    return None if kind is None else set(keys)
