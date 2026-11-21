# SPDX-License-Identifier: Apache-2.0
"""학습률 일정(docs/tools/cpt.md §3 ② 판 1 · §15.4 판 3) — 순수 파이썬, torch 없이 import 된다.

- `linear_to_zero`(판 1 그대로): s ≤ W 이면 peak·s/W, 그 뒤 peak·(T−s)/(T−W) — 마지막 걸음에서 0.
- `wsd`(판 3, D2-0563 ④): s ≤ W 예열 · W < s < A 일정 유지(peak) · A ≤ s ≤ T 선형 감쇠 floor + (peak − floor)·(T − s)/(T − A).
  A = main 구간 걸음 수 + 1(학습 자료가 정함 — 이 도구는 anneal_share 를 따로 받지 않음, §15.4 〔PT6〕).
- `warmup_stable`(판 3 탐침 꼴 〔PT2〕): s ≤ W 예열 · 그 뒤 peak — 감쇠·바닥 없음. W 는 **이 run 의 T** 로 셈.

엔진(engines/hf.py·fsdp.py)은 걸음별 값 목록 `lrs` 를 받아 쓰고, 사후 검사 `cpt.schedule_recompute` 는 같은 식을
파라미터와 학습 자료에서 다시 세워 trace 의 lr 와 대조한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: 감쇠 바닥 = lr_peak × 이 값(파라미터 decay_floor — config cpt.decay_floor, §15.4)
FLOOR_FACTOR = {"zero": 0.0, "hundredth": 0.01, "tenth": 0.1}
DECAYS = ("linear_to_zero", "wsd", "warmup_stable")
PHASES_AT_END = ("warmup", "stable", "anneal")


def lr_at(step: int, total: int, warmup: int, peak: float) -> float:
    """판 1 식(linear_to_zero) — 스텝 step(1부터)의 학습률. 같은 설정의 앞 N 스텝(limit)도 같은 값. 판 2 산출 바이트 보존을 위해 식·연산 순서를 바꾸지 않는다."""
    if warmup > 0 and step <= warmup:
        return peak * step / warmup
    return peak * max(0, total - step) / max(1, total - warmup)


def warmup_steps_of(share: float, min_steps: int, total: int) -> int:
    """W = max(warmup_min_steps, round(warmup_share × T)) — §15.4. round 는 파이썬 내장(반올림 짝수 규칙)."""
    return max(int(min_steps), round(share * total))


def wsd_lr(
    step: int, total: int, warmup: int, anneal_start: int, peak: float, floor: float
) -> float:
    """§15.4 wsd 식 — s = A 에서 정점, s = T 에서 바닥."""
    if warmup > 0 and step <= warmup:
        return peak * step / warmup
    if step < anneal_start:
        return peak
    return floor + (peak - floor) * (total - step) / (total - anneal_start)


def warmup_stable_lr(step: int, warmup: int, peak: float) -> float:
    """§15.4 warmup_stable 식 — 예열 뒤 정점 그대로(감쇠 없음)."""
    if warmup > 0 and step <= warmup:
        return peak * step / warmup
    return peak


@dataclass(frozen=True)
class SchedulePlan:
    """한 run 의 학습률 일정. total = 일정의 전체 걸음 T(limit 표본도 전체 T 의 앞부분), anneal_start = A(wsd 만)."""

    decay: str
    total: int
    warmup: int
    lr_peak: float
    anneal_start: int | None = None
    floor_name: str | None = None

    @property
    def lr_floor(self) -> float | None:
        if self.decay != "wsd" or self.floor_name is None:
            return None
        return self.lr_peak * FLOOR_FACTOR[self.floor_name]

    def lr(self, step: int) -> float:
        if self.decay == "linear_to_zero":
            return lr_at(step, self.total, self.warmup, self.lr_peak)
        if self.decay == "warmup_stable":
            return warmup_stable_lr(step, self.warmup, self.lr_peak)
        assert self.anneal_start is not None
        if (
            self.lr_floor is None
        ):  # stable(바닥을 받지 않음 — §15.4 〔PT1〕): 감쇠 구간 앞 걸음만 셈
            if step >= self.anneal_start:
                raise ValueError(
                    f"바닥 없는 wsd 일정(stable)은 감쇠 구간 걸음 {step} 의 학습률을 모름"
                )
            return wsd_lr(step, self.total, self.warmup, self.anneal_start, self.lr_peak, 0.0)
        return wsd_lr(step, self.total, self.warmup, self.anneal_start, self.lr_peak, self.lr_floor)

    def lrs(self, steps_run: int) -> list[float]:
        return [self.lr(s) for s in range(1, steps_run + 1)]

    def phase_at(self, step: int) -> str:
        """걸음 step 이 일정의 어느 마디인가 — warmup | stable | anneal(학습률이 정점에서 내려가는 구간)."""
        if step <= self.warmup:
            return "warmup"
        if self.decay == "warmup_stable":
            return "stable"
        if self.decay == "linear_to_zero":
            return "anneal"
        assert self.anneal_start is not None
        return "anneal" if step >= self.anneal_start else "stable"

    def problems(self) -> list[str]:
        """params.schema 의 일정 조건(§15.4) — wsd: W < A − 1 · T − A ≥ 2, warmup_stable: W < T."""
        probs: list[str] = []
        if self.total < 1:
            probs.append(f"일정의 전체 걸음 T = {self.total} — 1 걸음 이상이어야 함")
        if self.decay == "wsd":
            a = self.anneal_start
            if a is None:
                probs.append(
                    "wsd 는 구간(main·anneal)이 있는 학습 자료에서만 — 감쇠 시작 걸음을 자료에서 읽지 못함"
                )
            else:
                if not self.warmup < a - 1:
                    probs.append(
                        f"wsd 조건 W < A − 1 불만족(예열 W = {self.warmup}, 감쇠 시작 A = {a})"
                    )
                if not self.total - a >= 2:
                    probs.append(
                        f"wsd 조건 T − A ≥ 2 불만족(전체 T = {self.total}, 감쇠 시작 A = {a})"
                    )
        elif self.decay == "warmup_stable" and not self.warmup < self.total:
            probs.append(
                f"warmup_stable 조건 W < T 불만족(예열 W = {self.warmup}, 전체 T = {self.total})"
            )
        return probs

    def record(self, steps_run: int, tokens_seen: int) -> dict[str, Any]:
        """산출 checkpoint.json 의 schedule 칸(§15.4 재가열 금지 장치) — 다음 학습의 precheck params.no_rewarm 이 읽음."""
        return {
            "decay": self.decay,
            "phase_at_end": self.phase_at(steps_run),
            "lr_end": self.lr(steps_run),
            "steps": steps_run,
            "tokens_seen": tokens_seen,
        }

    def measure(self, steps_run: int) -> dict[str, Any]:
        """measure cpt.schedule{decay, warmup_steps, anneal_start_step, floor, lr_end}(§15.13). 감쇠 바닥이 없는 꼴은 floor = null(바닥 없음 — 0 이 아님)."""
        return {
            "decay": self.decay,
            "warmup_steps": self.warmup,
            "anneal_start_step": self.anneal_start,
            "floor": (
                (
                    {"name": self.floor_name, "lr": self.lr_floor}
                    if self.floor_name is not None
                    else None
                )
                if self.decay == "wsd"
                else ({"name": "zero", "lr": 0.0} if self.decay == "linear_to_zero" else None)
            ),
            "lr_end": self.lr(steps_run) if steps_run >= 1 else None,
        }


#: 사전 파일럿(사람 — Qwen3-4B LoRA R16-4)의 CPT 배치(시퀀스 수 — cpt.md §15.24 ③)
PILOT_BATCH_SEQS = 16


def lora_step_conversion(pilot_seq_len: int, seq_len: int, gpus: int) -> dict[str, Any]:
    """LoRA 걸음 크기 환산(cpt.md §15.24 ③): 목표 걸음 토큰 B* = 16 × L_p, micro_batch 1 에서 grad_accum = ⌈B* ÷ S ÷ G⌉ × G(장 수의 배수로 올림),
    환산 비 = 실제 걸음 토큰 ÷ B*. 학습률은 바꾸지 않음(「출발 설정 그대로」). 사람 결정 D2-0597(Q2-218 ① (나))은 L_p 를 몰라 이 환산을 쓰지 않고
    다른 갈래와 같은 걸음(config cpt.lora_arm.grad_accum)을 적었으므로 도구는 이 함수를 부르지 않는다 — L_p 가 정해지면 배선이 이 식으로 값을 셈."""
    if pilot_seq_len < 1 or seq_len < 1 or gpus < 1:
        raise ValueError("pilot_seq_len·seq_len·gpus 는 1 이상")
    target = PILOT_BATCH_SEQS * pilot_seq_len
    seqs = -(-target // seq_len)
    ga = -(-seqs // gpus) * gpus
    return {
        "target_step_tokens": target,
        "grad_accum": ga,
        "step_tokens": ga * seq_len,
        "ratio": ga * seq_len / target,
    }
