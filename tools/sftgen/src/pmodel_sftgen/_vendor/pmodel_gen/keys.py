# vendored from: packages/pmodel-gen/src/pmodel_gen/keys.py
# sha256: 1f8b3b793b4b9d263326eefe257be898160b57d34477f89b86105bd0dbd6637e
# SPDX-License-Identifier: Apache-2.0
"""단위 열쇠 `unit_key` 판 2 식과 검사기 판 `checker_version` 식(엔진 설계 §E7.3 〔GE4·GE5·GE8〕).

단위 시도의 정체 = (`unit_key`, `checker_version`) — 두 값이 같으면 같은 입력에서 같은 요청 본문이 나온다(재현 ② 단계 ⓐ).

**열쇠 쪽 분류 기준(한 줄, GE38)**: 파라미터가 **요청 본문의 바이트를 직접 짓거나 바꾸면 요청 쪽**, 같은 요청을 **다시 보낼지·몇 번 보낼지·어느 결과를 고를지만** 바꾸면 **검사 쪽**,
요청도 결과도 바꾸지 않으면 **실행(run)** — 실행 쪽도 `params_hash`·`resolved_config` 로 run 정체에는 든다. 요청 쪽 플러그인이 읽는 파라미터(`reads_params`)는 표지가 검사여도 요청 쪽에 든다.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .canon import canonical, sha_hex
from .errors import GenError

SIDES = ("request", "check", "run")

#: 도구가 파라미터 모델 칸마다 표지를 적는다(`KEY_SIDE = {칸: "request"|"check"|"run"}`) — 표지 없는 칸은 시작 전 오류·시험 실패(`test_params_key_side_declared`).
#: 아래는 두 생성 도구가 **같은 뜻**으로 가진 공통 칸의 표지(도구 표에 한 번 더 적지 않아도 되게 모음).
COMMON_KEY_SIDE: Mapping[str, str] = {
    # 입력 산출(내용 정체는 unit_key.input 이 잡음)·실행 환경
    "chunks": "run",
    "registry": "run",
    "blocklist": "run",
    "eval_index": "run",
    "reuse": "run",
    "arms": "run",
    "audits": "run",
    "scope": "run",
    "http_retries": "run",
    "abort_after_consecutive_failures": "run",
    "judge_probes": "run",
    "limit": "run",
    "engine": "run",
    "log_level": "run",
    "num_workers": "run",
    "training_licenses": "run",
    # 생성 범위 고르기(gc-11 — selection.py): 어느 자리가 있나만 바꿈
    "part": "run",
    "subsets": "run",
    "police_ministries": "run",
    "src_filters": "run",
    "concurrency": "run",
    # 판정 방식 비교 명령 셋(엔진 설계 §E9.10) — 입력 참조·감사 폴더·채택 기준은 run 정체에만
    "base": "run",
    "judge_reuse": "run",
    "judge_arms": "run",
    "origin_units": "run",
    "origin_texts": "run",
    "rounds": "run",
    "audit_dir": "run",
    "audit_pins": "run",
    "acceptance_drop_max_pp": "run",
    "defect_rise_max_pp": "run",
    "require_cost_reduction": "run",
    "quality_cost_cap": "run",
    "defect_decide_on": "run",
    "new_pass_topup_max": "run",
    "quality_target": "run",
    "judge_arm": "request",  # 판정 요청을 짓는 법(도구 반복·한 번 호출·문장 맞대기)이 갈래로 바뀜(rephrase.md §14.3)
    # 요청 본문을 짓는 것
    "model": "request",
    "paired_models": "request",
    "paired_model_specs": "request",
    "harness": "request",
    "loop_runner": "request",  # 도구 반복 구현(이름·판이 unit_key.harness 에 듦 — 본문 짓는 법이 구현마다 다를 수 있음)
    "agent_max_model_calls": "request",  # 마지막 차례 강제가 몇 번째 호출인지 바꿔 요청이 달라짐
    "judge_max_model_calls": "request",
    "judge_max_tokens": "request",
    "self_check_tool": "request",
    "sampling": "request",
    "seed": "request",
    # 재요청 여부·후보 수·고르기만 바꾸는 것
    "c2_retry": "check",
    "n_candidates": "check",
}
#: 열쇠의 `roles` 칸이 따로 담는 파라미터 — `params` 칸에 다시 넣지 않음. `seed` 는 `base_seed` 칸
ROLE_FIELDS = frozenset({"model", "paired_models", "paired_model_specs"})
SEED_FIELD = "seed"


def key_side_of(field: str, table: Mapping[str, str]) -> str:
    """칸의 열쇠 쪽 — 도구 표 → 공통 표 순. 표지가 없으면 GenError(시작 전 오류)."""
    side = table.get(field, COMMON_KEY_SIDE.get(field))
    if side not in SIDES:
        raise GenError(
            "param_invalid",
            f"파라미터 {field!r} 에 열쇠 쪽 표지(request|check|run)가 없음",
            "params.schema",
        )
    return side


def undeclared_fields(fields: Iterable[str], table: Mapping[str, str]) -> list[str]:
    return sorted(f for f in fields if table.get(f, COMMON_KEY_SIDE.get(f)) not in SIDES)


def params_of_side(
    dump: Mapping[str, Any],
    table: Mapping[str, str],
    side: str,
    *,
    extra: Iterable[str] = (),
) -> dict[str, Any]:
    """그 쪽 파라미터 값 — 표지가 `side` 인 칸 ∪ 플러그인이 읽는 칸(`extra`). 역할 칸·seed 는 다른 자리라 뺌."""
    names = {
        f
        for f in dump
        if key_side_of(f, table) == side and f not in ROLE_FIELDS and f != SEED_FIELD
    }
    names |= {n for n in extra if n in dump and n not in ROLE_FIELDS and n != SEED_FIELD}
    return {n: dump[n] for n in sorted(names)}


def unit_key_base(
    *,
    tool: str,
    pack: Mapping[str, Any],
    plugins: list[dict[str, Any]],
    gencore: Mapping[str, Any],
    harness: Mapping[str, Any],
    roles: Mapping[str, Any],
    params: Mapping[str, Any],
    base_seed: Any,
) -> dict[str, Any]:
    """`unit_key` 판 2 식의 단위 밖 부분 — 한 run 에서 하나."""
    return {
        "tool": tool,
        "pack": dict(pack),
        "plugins": plugins,
        "gencore": dict(gencore),
        "harness": dict(harness),
        "roles": dict(roles),
        "params": dict(params),
        "base_seed": base_seed,
    }


def unit_key_fn(
    base: Mapping[str, Any], *, unit_id: str, chunk_sha256: str, assignment: str
) -> Callable[[int, str | None], str]:
    """단위 하나의 열쇠 함수 `(attempt, feedback_sha256 | None) → "sha256:…"`."""
    head = {
        **base,
        "input": {"unit_id": unit_id, "chunk_sha256": chunk_sha256},
        "assignment": assignment,
    }

    def key(attempt: int, fb_sha: str | None) -> str:
        d = {**head, "attempt": attempt}
        if fb_sha:
            d["feedback_sha256"] = fb_sha
        return "sha256:" + sha_hex(canonical(d))

    return key


def checker_version(
    *,
    gencore: Mapping[str, Any],
    check_digest: str,
    plugins: list[dict[str, Any]],
    params: Mapping[str, Any],
    verifiers: list[dict[str, str]],
) -> str:
    """검사기 판 — 엔진 판 문자열만이 아니라 **사본 tree_digest** 를 넣는다(GE8). 생성 열쇠에는 안 듦."""
    return (
        "ck-"
        + sha_hex(
            canonical(
                {
                    "gencore": dict(gencore),
                    "pack_check": check_digest,
                    "plugins": plugins,
                    "params": dict(params),
                    "verifiers": verifiers,
                }
            )
        )[:16]
    )
