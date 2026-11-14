# vendored from: packages/pmodel-gen/src/pmodel_gen/endpoint.py
# sha256: 173876db2047222986c7198e5cecd8b46a0da8112601dc89d167fbbd1577f694
# SPDX-License-Identifier: Apache-2.0
"""끝점·모델 역할 읽기 — 끝점 표(env) → 끝점 정보, `extra_body` 짓기, 교차 판정 짝 고르기(§E2.2 `endpoint`)."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .errors import GenError


@dataclass(frozen=True)
class EndpointInfo:
    url: str
    key_env: str
    model: str
    max_len: int
    max_concurrency: int = 8
    timeout_s: float = 300.0

    @property
    def key(self) -> str | None:
        return os.environ.get(self.key_env) or None


ENDPOINT_ENV = "PMODEL_ENDPOINT"
#: 교차 판정(paired_models) — 이 run 의 모델이 paired_models 의 열쇠일 때 spine 이 판정 모델의 끝점 표를 같은 꼴로 넘기는 env(키 값 없음, 그 끝점의 key_env 변수만 따로)
PAIRED_ENDPOINT_ENV = "PMODEL_PAIRED_ENDPOINT"


def endpoint_from_env(
    env: Mapping[str, str] | None = None, var: str = ENDPOINT_ENV
) -> EndpointInfo:
    """spine 이 넘기는 끝점 표 `PMODEL_ENDPOINT`(JSON — url·key_env·model·max_len·max_concurrency·timeout_s, 키 값 없음). 없으면 endpoint_not_declared.
    `var = PMODEL_PAIRED_ENDPOINT` 면 교차 판정 모델의 끝점 표(같은 꼴·같은 오류 이름, 항목 이름만 `endpoint.paired_declared`)."""
    env = os.environ if env is None else env
    raw = env.get(var)
    paired = var == PAIRED_ENDPOINT_ENV
    item = "endpoint.paired_declared" if paired else "endpoint.declared"
    if not raw:
        raise GenError(
            "endpoint_not_declared",
            (
                f'교차 판정 모델의 끝점 표가 이 기계 설정에 없습니다 — env {var}(spine 이 paired_models 가 가리키는 판정 모델의 pmodel.toml [endpoints."<등록부 이름>"] 에서 넘김)가 비었습니다. '
                "pmodel.toml 에 그 판정 모델의 끝점 표를 적거나 paired_models 에서 이 모델을 빼십시오"
                if paired
                else f'이 모델의 끝점 표가 이 기계 설정에 없습니다 — env {var}(spine 이 pmodel.toml [endpoints."<등록부 이름>"] 에서 넘김)가 비었습니다'
            ),
            item,
        )
    try:
        d = json.loads(raw)
        info = EndpointInfo(
            url=str(d["url"]),
            key_env=str(d["key_env"]),
            model=str(d["model"]),
            max_len=int(d["max_len"]),
            max_concurrency=int(d.get("max_concurrency", 8)),
            timeout_s=float(d.get("timeout_s", 300)),
        )
    except (ValueError, KeyError, TypeError) as e:
        raise GenError(
            "endpoint_not_declared",
            f"{var} 를 읽지 못합니다({type(e).__name__}) — url·key_env·model·max_len 필요",
            item,
        ) from e
    if info.max_concurrency < 1:
        raise GenError("endpoint_not_declared", "max_concurrency 는 1 이상", item)
    return info


# ───────────────────────────── 모델 항목 → 요청 몸통 · 교차 판정 고르기 ─────────────────────────────

#: 등록부 항목의 `request_fields` 가 덮으면 안 되는 최상위 칸(호출 장부·샘플링·구조 출력이 정함)
RESERVED_REQUEST_FIELDS = frozenset(
    {
        "model",
        "messages",
        "seed",
        "tools",
        "tool_choice",
        "response_format",
        "temperature",
        "top_p",
        "top_k",
        "presence_penalty",
        "max_tokens",
        "max_completion_tokens",
        "stream",
        "n",
        "stop",
        "chat_template_kwargs",
    }
)


def extra_body_of(
    chat_template_kwargs: Mapping[str, Any] | None, request_fields: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """모델 항목 → 요청의 `extra_body`(호출 장부가 최상위 칸으로 풀어 보냄). 기본 = `{chat_template_kwargs: {...}}`(옛 동작 그대로).
    `request_fields`(예 gpt-oss 의 `{reasoning_effort: low}` — 틀 변수 길이 안 통하고 최상위 칸만 통함)는 같은 몸통의 최상위 칸으로 더한다.
    `request_fields` 가 있고 틀 변수가 비면 빈 `chat_template_kwargs` 칸은 보내지 않는다."""
    ctk = dict(chat_template_kwargs or {})
    rf = dict(request_fields or {})
    bad = sorted(set(rf) & RESERVED_REQUEST_FIELDS)
    if bad:
        raise GenError(
            "param_invalid",
            f"request_fields 가 예약된 칸을 덮을 수 없습니다: {bad}",
            "params.model",
        )
    body: dict[str, Any] = {}
    if ctk or not rf:
        body["chat_template_kwargs"] = ctk
    body.update(rf)
    return body


def paired_choice(
    model_name: str | None,
    paired_models: Mapping[str, str] | None,
    paired_model_specs: Mapping[str, Any] | None,
) -> tuple[str, Any] | None:
    """교차 판정 — 이 run 의 생성 모델 이름이 paired_models 의 열쇠면 (판정 모델 이름, 그 등록부 항목), 아니면 None(같은 모델이 판정 — 옛 동작)."""
    if not paired_models or model_name is None or model_name not in paired_models:
        return None
    jn = paired_models[model_name]
    spec = (paired_model_specs or {}).get(jn)
    if spec is None:
        raise GenError(
            "param_invalid",
            f"paired_models[{model_name!r}] = {jn!r} 의 등록부 항목이 paired_model_specs 에 없습니다",
            "params.paired_models",
        )
    return jn, spec


# ───────────────────────────── 모델 역할(엔진 설계 §E3.6) ─────────────────────────────

#: 역할 닫힌 목록 — 칸 → 역할 표는 엔진 고정(`CELL_ROLE`), 묶음은 solve 칸의 역할(`judge` 또는 `solver`)만 고른다.
ROLES = ("generator", "judge", "solver")
#: 역할별 모델 수 상한 — generator·judge 1 은 지금 규칙(산출 생성 모델 하나·교차 판정 짝 하나, D2-0442·D2-0453). solver 는 사람 결정 Q-E11(예외 채택)이 정함 — None = config 모델 목록 길이.
ROLE_LIMITS: dict[str, int | None] = {"generator": 1, "judge": 1, "solver": None}
#: 칸 → 역할(solve 칸만 묶음이 `judge`|`solver` 를 고름)
CELL_ROLE = {
    "generate": "generator",
    "rewrite": "generator",
    "judge": "judge",
    "probe": "judge",
    "solve": "solver",
}


def check_role_limits(
    roles: Mapping[str, Sequence[Any]], limits: Mapping[str, int | None] | None = None
) -> None:
    """역할마다 모델 수가 상한 안인지 — 넘거나 역할 이름이 닫힌 목록 밖이면 시작 전 `role_model_not_allowed`.
    `roles` = 역할 → 그 역할 모델 목록(어떤 꼴이어도 길이만 센다). 모델이 하나도 없는 generator 역시 거부."""
    lim = dict(ROLE_LIMITS if limits is None else limits)
    for role, models in roles.items():
        if role not in ROLES:
            raise GenError(
                "role_model_not_allowed",
                f"모델 역할 {role!r} 은 닫힌 목록 {ROLES} 밖입니다",
                "endpoint.roles",
            )
        cap = lim.get(role)
        if cap is not None and len(models) > cap:
            raise GenError(
                "role_model_not_allowed",
                f"역할 {role!r} 에 모델 {len(models)} 개 — 이 역할은 {cap} 개까지만 허용합니다(D2-0442: 산출의 생성 모델 하나, 판정은 짝 하나)",
                "endpoint.roles",
            )
    if not roles.get("generator"):
        raise GenError("role_model_not_allowed", "generator 역할 모델이 없습니다", "endpoint.roles")
