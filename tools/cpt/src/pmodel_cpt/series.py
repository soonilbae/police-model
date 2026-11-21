# SPDX-License-Identifier: Apache-2.0
"""평가 지점 · 병합 지점 · 재개 간격 · 이어 학습 대조 · 디스크 어림 — 계획만(토큰·가중치를 읽지 않음, docs/tools/cpt.md §15.7 — 구현 회차 C3).

precheck(계획)·엔진(언제 쓰나)·postcheck(다시 셈)가 **같은 함수**를 쓴다. 걸음 번호는 1 부터, 걸음 s 끝의 tokens_seen = s × 걸음 토큰.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

#: 이어 학습 대조에서 빼는 파라미터(cpt.md §15.7 — 감쇠 구간에서만 쓰는 것 + 이음 자리 자체). cache_ignore 는 정체 덤프에서 이미 빠짐
RESUME_DIGEST_EXCLUDE = ("decay_floor", "merge", "merge_k", "resume_from")
#: 재개 상태로 남기는 최근 개수(cpt.md §15.7 「최근 둘만」)
RESUME_KEEP = 2
#: 디스크 어림 — 전체 학습 상태 바이트 ÷ 매개변수(fp32 가중치 4 + Adam 두 상태 8 + 기울기·난수·여유 4 — 계획 초안 §2.5 의 8B 약 131GB ≈ 16.4 바이트/매개변수와 같은 크기)
STATE_BYTES_PER_PARAM = 16
#: 내보내기 지점 하나 = bf16 가중치 2 바이트/매개변수
EXPORT_BYTES_PER_PARAM = 2
#: 여유 배수(cpt.md §15.7 env.disk_free — 「1.2배 미만이면 disk_insufficient」)
DISK_MARGIN = 1.2


def step_of_tokens(tokens: int, step_tokens: int) -> int:
    """토큰 위치를 처음 넘는(같거나 큰) 걸음 — ceil(tokens ÷ 걸음 토큰)."""
    return -(-tokens // step_tokens)


def every_steps(every_tokens: int | None, step_tokens: int) -> int | None:
    """재개 간격(토큰) → 걸음 간격(최소 1). None 이면 저장 없음."""
    if every_tokens is None:
        return None
    return max(1, every_tokens // step_tokens)


def merge_steps(anneal_start: int, total: int, k: int) -> list[int]:
    """감쇠 구간(A…T) 안 같은 간격 k 지점 — L = T − A + 1, 걸음 A − 1 + round(L × i ÷ k)(i = 1…k, 마지막 = T)(§15.7).
    round 는 파이썬 짝수 반올림(예열 W 와 같은 규칙 — C1 결정 ②). 겹치면 한 번만."""
    span = total - anneal_start + 1
    out: list[int] = []
    for i in range(1, k + 1):
        s = anneal_start - 1 + round(span * i / k)
        if s not in out:
            out.append(s)
    return out


@dataclass(frozen=True)
class RunSpan:
    """한 run 이 도는 걸음 범위와 그 일정의 자리. first = 이번 run 첫 걸음(이어 학습이면 A), last = 마지막 걸음(stable 은 A − 1, 표본은 limit 만큼)."""

    command: str
    first: int
    last: int
    total: int
    anneal_start: int | None
    step_tokens: int
    sample: bool = False
    planned_last: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def steps(self) -> int:
        return self.last - self.first + 1


def plan_span(
    command: str,
    *,
    total: int,
    anneal_start: int | None,
    step_tokens: int,
    resumed: bool,
    limit: int | None,
) -> RunSpan:
    """명령별 걸음 범위(§15.2·§15.7). train·pretrain 처음부터 = 1…T, stable = 1…A − 1, pretrain + resume_from = A…T.
    limit(표본)은 이번 run 이 도는 걸음 수의 상한."""
    if command == "stable":
        assert anneal_start is not None
        first, planned = 1, anneal_start - 1
    elif command == "pretrain" and resumed:
        assert anneal_start is not None
        first, planned = anneal_start, total
    else:
        first, planned = 1, total
    last = min(planned, first - 1 + limit) if limit is not None else planned
    return RunSpan(
        command,
        first,
        last,
        total,
        anneal_start,
        step_tokens,
        sample=limit is not None and last < planned,
        planned_last=planned,
    )


def merge_members(span: RunSpan, k: int) -> dict[str, Any]:
    """병합 지점 계획과 이 run 이 실제로 닿은 지점. 표본(limit)이 감쇠 지점에 닿지 못하면 닿은 것만, 하나도 없으면 마지막 걸음 하나
    (표본 산출은 하류가 받지 않음 — 배선 확인용, 설계 범위)."""
    assert span.anneal_start is not None
    planned = merge_steps(span.anneal_start, span.total, k)
    reached = [s for s in planned if span.first <= s <= span.last]
    return {
        "planned_steps": planned,
        "member_steps": reached or [span.last],
        "sample_cut": reached != planned,
    }


def point_steps(
    span: RunSpan, eval_points_tokens: list[int], every_after: int, merge_k: int | None
) -> list[int]:
    """평가 지점 걸음(오름차순, 중복 없음 — §15.7): 목록의 각 토큰 위치 · 목록 마지막보다 큰 every_after 의 배수 · 감쇠 시작 직전(A − 1) ·
    마지막 계획 걸음(pretrain = T) · 병합 지점(pretrain) — 그 가운데 이 run 범위 [first, last] 안의 것. stable 은 A − 1 이 범위 끝이라 늘 들고,
    이어 받은 pretrain 은 A 뒤만(두 산출을 이어 읽으면 끊지 않은 pretrain 의 목록과 같음). 표본 run 은 마지막 걸음도 지점(배선 확인 — 계획 지점은 그대로)."""
    st = span.step_tokens
    want: set[int] = {step_of_tokens(t, st) for t in eval_points_tokens}
    top = span.total * st
    m = max(eval_points_tokens) // every_after + 1
    while m * every_after <= top:
        want.add(step_of_tokens(m * every_after, st))
        m += 1
    if span.anneal_start is not None:
        want.add(span.anneal_start - 1)
    if span.command == "pretrain":
        want.add(span.total)
        if merge_k is not None and span.anneal_start is not None:
            want.update(merge_steps(span.anneal_start, span.total, merge_k))
    if span.sample:
        want.add(span.last)
    return sorted(s for s in want if span.first <= s <= span.last)


#: 지점이 생긴 까닭(types.toml [types.checkpoint_series.enums].series_point_why 와 같은 값·같은 순서 — 단위 시험이 대조)
POINT_WHY = ("listed", "every", "anneal_start", "last", "merge", "sample_last")


def point_whys(
    span: RunSpan,
    eval_points_tokens: list[int],
    every_after: int,
    merge_k: int | None,
    member_steps: list[int],
) -> dict[int, list[str]]:
    """series.json 의 지점마다 까닭 why[](cpt.md §15.22 ① — 닫힌 목록 POINT_WHY 의 순서, 겹치면 모두). point_steps 와 같은 규칙을 까닭별로 다시 셈:
    listed = 목록의 한 점 · every = 목록 뒤 간격의 배수 · anneal_start = 감쇠 시작 직전(A − 1) · last = 마지막 계획 걸음(pretrain = T) ·
    merge = 이 run 이 실제로 평균한 병합 재료(member_steps — merged_member 와 같은 뜻) · sample_last = 표본 run 의 마지막 걸음."""
    st = span.step_tokens
    by: dict[str, set[int]] = {w: set() for w in POINT_WHY}
    by["listed"] = {step_of_tokens(t, st) for t in eval_points_tokens}
    top = span.total * st
    m = max(eval_points_tokens) // every_after + 1
    while m * every_after <= top:
        by["every"].add(step_of_tokens(m * every_after, st))
        m += 1
    if span.anneal_start is not None:
        by["anneal_start"].add(span.anneal_start - 1)
    if span.command == "pretrain":
        by["last"].add(span.total)
    by["merge"] = set(member_steps)
    if span.sample:
        by["sample_last"].add(span.last)
    steps = point_steps(span, eval_points_tokens, every_after, merge_k)
    return {s: [w for w in POINT_WHY if s in by[w]] for s in steps}


def resume_digest(identity_params: dict[str, Any]) -> str:
    """이어 학습 대조 열쇠(§15.7 edges.resume_same) — 정체 파라미터(cache_ignore 뺀 덤프)에서 감쇠 구간 전용·이음 자리 칸을 뺀 정렬 JSON 의 sha256
    16진 64자(types.toml cpt_train_state 「params_digest 64자 16진」 — C3 의 `sha256:` 머리는 C4 에서 뺌)."""
    d = {k: v for k, v in identity_params.items() if k not in RESUME_DIGEST_EXCLUDE}
    return hashlib.sha256(
        json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def disk_estimate(
    *,
    params: int,
    n_points: int,
    resume: bool,
    state_out: bool,
    final: bool,
    merged: bool,
    lora_params: int | None = None,
) -> int:
    """출력 루트에 필요한 바이트 어림(§15.7 「디스크」): 재개 상태(저장하면 최근 둘 + 쓰는 중 하나) + state 산출 하나 + 내보내기(지점·final·merged).
    lora_params(P_a — LoRA, cpt.md §15.24 ⑤)면 상태는 어댑터만(P_a × 16), 지점·final 내보내기는 병합 가중치 + 어댑터(bf16), merged 는 전체 가중치만."""
    states = (RESUME_KEEP + 1 if resume else 0) + (1 if state_out else 0)
    exports = n_points + (1 if final else 0) + (1 if merged else 0)
    if lora_params is not None:
        with_adapter = n_points + (1 if final else 0)
        return (
            lora_params * STATE_BYTES_PER_PARAM * states
            + params * EXPORT_BYTES_PER_PARAM * exports
            + lora_params * EXPORT_BYTES_PER_PARAM * with_adapter
        )
    return params * (STATE_BYTES_PER_PARAM * states + EXPORT_BYTES_PER_PARAM * exports)
