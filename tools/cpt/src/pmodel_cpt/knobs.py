# SPDX-License-Identifier: Apache-2.0
"""시험 손잡이 — 음성 대조·시험 전용 env 를 읽는 **한 자리**(docs/design/vertical-slice.md §A6 「시험 손잡이」, D2-0189 ⑬).

켜진 실행은 measure `cpt.test_knobs = {env 이름: 값}`(꺼져 있으면 null)를 남기고, spine 이 그 산출물의 승격·하류 해석을 거부(S6).
캐시 포인터에도 올리지 않는다(정상 실행이 시험 산출물을 재사용하지 않게).
"""

from __future__ import annotations

import os
from typing import Any

BREAK_ENV = "PMODEL_CPT_BREAK"
NAMES = (BREAK_ENV,)


def read() -> dict[str, str]:
    """켜진 시험 손잡이 {env 이름: 값} — 빈 값은 꺼진 것."""
    return {k: os.environ[k] for k in NAMES if os.environ.get(k)}


def nondeterministic() -> bool:
    """`PMODEL_CPT_BREAK=nondeterministic` — 결정 조건을 켜지 않음(음성 대조)."""
    return read().get(BREAK_ENV) == "nondeterministic"


def kill_after_state() -> int | None:
    """`PMODEL_CPT_BREAK=kill_after_state:<걸음>` — 그 걸음의 재개 상태를 쓴 뒤 도구 프로세스를 SIGKILL(끊고 재개 시험 — 구현 회차 C3)."""
    v = read().get(BREAK_ENV, "")
    if v.startswith("kill_after_state:"):
        return int(v.split(":", 1)[1])
    return None


def drop_eos() -> bool:
    """`PMODEL_CPT_BREAK=drop_eos` — 내보낸 generation_config.json 의 끝 토큰을 비움(사후 검사 cpt.eos_preserved 음성 대조 — 구현 회차 C3)."""
    return read().get(BREAK_ENV) == "drop_eos"


def skip_optim_resume() -> bool:
    """`PMODEL_CPT_BREAK=skip_optim_resume` — 재개 상태에서 옵티마이저 상태를 불러오지 않음(재개 결함 음성 대조 — 출발 점검 ④·재개 시험, 구현 회차 C4)."""
    return read().get(BREAK_ENV) == "skip_optim_resume"


#: 〔C-fp — cpt.md §15.54 ⑤〕 fp_break 의 값(공용 엔진 Checkpointer._fp_break 와 같은 집합)
FP_BREAKS = ("weights", "optim", "rng", "data", "groups")


def fp_break() -> str | None:
    """`PMODEL_CPT_BREAK=fp_break:<무엇>` — 점검 ④ 의 재개 run 이 상태를 되살린 직후 마지막 순위의 상태 하나를 일부러 바꿈(상태 지문 음성 대조 —
    weights = 학습 매개변수 한 원소 · optim = Adam exp_avg 한 원소 · rng = 난수 한 번 뽑음 · data = 다음 묶음을 한 시퀀스 밈 · groups = 매개변수 묶음 소속)."""
    v = read().get(BREAK_ENV, "")
    if v.startswith("fp_break:"):
        w = v.split(":", 1)[1]
        if w not in FP_BREAKS:
            raise ValueError(f"fp_break 값 {w!r} 는 {FP_BREAKS} 가운데 하나")
        return w
    return None


def watch_flip() -> list[Any] | None:
    """`PMODEL_CPT_BREAK=watch_flip:<part>:<lo>:<hi>` — 평가 지점의 고른 보기를 기준점 그대로 적되 토큰 lo…hi 지점에서는 그 부분(forgetting_watch |
    domain_watch) 줄을 오답 자리로 바꿈(망각·개발 기출 하락 주입 — 경보 음성 대조 전용, 구현 회차 C5 · engines/watch.flip)."""
    v = read().get(BREAK_ENV, "")
    if v.startswith("watch_flip:"):
        part, lo, hi = v.split(":")[1:4]
        return [part, int(lo), int(hi)]
    return None


def lora_break() -> str | None:
    """`PMODEL_CPT_BREAK=lora_break:<무엇>` — LoRA 경로 음성 대조(구현 회차 C-lora): no_scale = 병합 배율(alpha ÷ r)을 빼고 W + B · A 로 내보냄
    (출발 점검 ⑨·checkpoint.lora_merged 가 잡아야 함) · adapter_sha = checkpoint.json training.adapter_sha256 을 틀리게 적음(cpt.lora_meta·checkpoint.lora_adapter_shape)."""
    v = read().get(BREAK_ENV, "")
    if v.startswith("lora_break:"):
        return v.split(":", 1)[1]
    return None


def cb_no_move() -> bool:
    """`PMODEL_CPT_BREAK=cb_no_move` — 닫힌 책 순서 규칙에서 문답 문서를 옮기지 않음(바탕 순서 그대로 — 학습 전 검사
    data.closed_book_after_source 음성 대조 전용, 구현 회차 C-cb · binidx._after_order)."""
    return read().get(BREAK_ENV) == "cb_no_move"


def graft_break() -> str | None:
    """`PMODEL_CPT_BREAK=graft_break:<무엇>` — graft 음성 대조(cpt.md §15.44): no_scale = 배율(alpha ÷ r) 없이 W + B · A(checkpoint.lora_merged 가 잡아야 함) ·
    carry = 복사한 model/config.json 끝에 한 바이트(cpt.graft_carry) · kill_after_shard:<N> = 가중치 샤드 N 개를 쓴 뒤 SIGKILL(끊고 다시 돌림 = 끊지 않음 시험) ·
    delta_half = 차이 꼴에서 Δ 를 0.5 배로 씀(cpt.delta_merged 가 잡아야 함 — §15.48 ⑨) ·
    shadow_lora_trained = 차이 꼴의 trained 에 LoRA final 을 받음(실물 그림자 전용 — §15.48 ⑨ ⓔ, 실 run 에 쓰지 않음)."""
    v = read().get(BREAK_ENV, "")
    if v.startswith("graft_break:"):
        return v.split(":", 1)[1]
    return None


def measure() -> dict[str, str] | None:
    return read() or None
