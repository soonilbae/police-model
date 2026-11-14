# vendored from: packages/pmodel-gen/src/pmodel_gen/registry.py
# sha256: cd4787aba1f54c88180029bd3a9082ba174ffd408986c9354a5f8520080da5c3
# SPDX-License-Identifier: Apache-2.0
"""용도(purpose) 등록표(§E2.2 `registry` — 단계 2 에 플러그인 등록표로 넓어짐)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .errors import GenError

PURPOSES_OPEN = ("cpt",)
PURPOSES_RESERVED = ("sft", "rl", "bench")


@dataclass(frozen=True)
class PurposeSpec:
    """용도마다 바뀌는 것(조율자 지시 2026-11-12). 공용 코드는 이 값을 통해서만 용도를 안다.

    gen_skills(stratum, style)·judge_skills(stratum) = skill 이름 묶음 · c1_checks = 1차 검사 id 목록 · judge_rubric = 판정 기준 skill 이름(머리) ·
    record_builder = 채택 결과 → 산출 레코드 · output_type = 산출 타입 이름 · exact_answer = 정답을 코드가 원문에서 고정하는 엄밀 용도인가 ·
    dialogue = 대화 틀(messages)이 있는 레코드인가 · human_audit = 사람 감사(감사 시트·판정 반입)를 요구하나."""

    name: str
    gen_skills: Callable[..., list[str]]
    judge_skills: Callable[..., list[str]]
    c1_checks: tuple[str, ...]
    judge_rubric: str
    record_builder: Callable[..., dict[str, Any]]
    output_type: str
    exact_answer: bool = False
    dialogue: bool = False
    human_audit: bool = True


_PURPOSES: dict[str, PurposeSpec] = {}


def check_purpose(name: str | None) -> str | None:
    """용도 이름을 닫힌 목록으로 검사. None = 해당 없음(통과). 예약된 이름은 purpose_not_open, 모르는 이름은 param_invalid."""
    if name is None or name in PURPOSES_OPEN:
        return name
    if name in PURPOSES_RESERVED:
        raise GenError(
            "purpose_not_open",
            f"용도 {name!r} 는 아직 열지 않았습니다(지금 열린 용도: {', '.join(PURPOSES_OPEN)})",
            "params.implemented",
        )
    raise GenError(
        "param_invalid",
        f"모르는 용도 {name!r} — 닫힌 목록: {', '.join(PURPOSES_OPEN + PURPOSES_RESERVED)}",
        "params.schema",
    )


def register_purpose(spec: PurposeSpec) -> None:
    """도구가 자기 용도를 꽂는 자리 — 열린 목록 밖의 이름은 등록도 못 함."""
    check_purpose(spec.name)
    _PURPOSES[spec.name] = spec


def purpose_spec(name: str) -> PurposeSpec:
    check_purpose(name)
    try:
        return _PURPOSES[name]
    except KeyError:
        raise GenError(
            "internal_error", f"용도 {name!r} 가 이 도구에 등록되지 않았습니다", "purpose"
        ) from None
