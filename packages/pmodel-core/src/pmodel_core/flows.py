# SPDX-License-Identifier: Apache-2.0
"""흐름 선택·사슬·모델 입력 덮기(§5.19). 흐름 이름은 산출물 정체성 밖이다."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import eachmodel, resolver
from .errors import ConfigError, Problem, ProblemsMixin

FLOW_TOP = {"schema_version", "name", "description", "ends", "uses", "planned", "overrides"}
MODEL_ROLES = {"init", "model", "model_native"}


class FlowError(ProblemsMixin, ConfigError):
    pass


def bad(message, where):
    raise FlowError(Problem("recipe_invalid", message, str(where), "흐름 파일과 project.flow 확인"))


@dataclass(frozen=True)
class Flow:
    name: str
    ends: tuple[str, ...]
    uses: tuple[str, ...] | None
    planned: tuple[str, ...]
    overrides: dict


def load_flow(path: Path) -> Flow:
    try:
        doc = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as exc:
        bad(f"흐름을 읽지 못함: {exc}", path)
    if (
        not isinstance(doc, dict)
        or set(doc) - FLOW_TOP
        or doc.get("schema_version") != 1
        or doc.get("name") != path.stem
    ):
        bad("흐름의 키·판·이름이 잘못됨", path)
    for key in ("ends", "uses", "planned"):
        value = doc.get(key, [] if key != "uses" else None)
        if (key in doc or value is not None) and (
            not isinstance(value, list)
            or any(not isinstance(x, str) or not x for x in value)
            or len(set(value)) != len(value)
        ):
            bad(f"{key}는 중복 없는 단계 이름 목록", path)
    if not doc.get("ends"):
        bad("ends는 비지 않은 목록", path)
    overrides = doc.get("overrides", {})
    if not isinstance(overrides, dict) or any(
        not isinstance(v, dict)
        or set(v) - MODEL_ROLES
        or any(not isinstance(r, str) for r in v.values())
        for v in overrides.values()
    ):
        bad("overrides는 모델 입력 역할만 덮을 수 있음", path)
    return Flow(doc["name"], tuple(doc["ends"]), tuple(doc["uses"]) if "uses" in doc else None, tuple(doc.get("planned", [])), overrides)


def chain(bundle, flow: Flow) -> tuple[str, ...]:
    from .runner import _upstream  # noqa: PLC0415 — 로더 순환 import 회피

    catalog = set(bundle.recipe["stages"])
    if catalog & set(flow.planned):
        bad("planned에는 아직 없는 단계만 적음", flow.name)
    uses = (
        set(flow.uses)
        if flow.uses is not None
        else {s for end in flow.ends if end in catalog for s in (_upstream(bundle, end) | {end})}
    )
    if uses - catalog or set(flow.ends) - uses - set(flow.planned):
        bad("uses 또는 ends가 카탈로그·planned와 맞지 않음", flow.name)
    return tuple(s for s in bundle.recipe["stages"] if s in uses)


def apply_overrides(bundle, flow: Flow) -> None:
    bundle.recipe = copy.deepcopy(bundle.recipe)
    producers = {}
    for stage, spec in bundle.recipe["stages"].items():
        for run in spec["runs"]:
            for role, name in run.get("outputs", {}).items():
                key = (spec["tool"], name)
                if key in producers and producers[key][0] != stage:
                    bad(f"산출물 이름 중복: {key} → {producers[key][0]}, {stage}", "recipe.yaml")
                producers[key] = (stage, bundle.tools[spec["tool"]].produce(role).type)
    for stage, values in flow.overrides.items():
        if stage not in bundle.recipe["stages"]:
            bad(f"덮을 단계가 없음: {stage}", flow.name)
        spec = bundle.recipe["stages"][stage]
        if values and any(eachmodel.MODEL in r or eachmodel.EMPTY in r for r in spec["runs"]):
            bad(
                f"{stage}: each_model 로 펼친 단계라 입력 참조를 덮을 수 없음 — 모델 이름마다 입력이 달라 같은 참조를 모든 run 에 덮으면 안 됨(레시피에서 직접 지정)",
                flow.name,
            )
        roles = {
            c.role: c for c in bundle.tools[spec["tool"]].consume_decls if c.takes(spec["command"])
        }
        for role, ref in values.items():
            if role not in roles:
                bad(f"{stage}가 받지 않는 역할: {role}", flow.name)
            try:
                parsed = resolver.parse_ref(ref)
            except resolver.RefError:
                bad(f"모델 입력 참조가 잘못됨: {stage}.{role}", flow.name)
            produced = producers.get((parsed.tool, parsed.name))
            if produced and not bundle.types.is_a(produced[1], roles[role].type):
                bad(
                    f"{stage}.{role}: {produced[1]}은 {roles[role].type}과 호환되지 않음", flow.name
                )
            for run in spec["runs"]:
                run.setdefault("consumes", {})[role] = ref


def activate(bundle) -> None:
    name = bundle.config.get("project", {}).get("flow")
    if name is None and not (bundle.recipe_dir / "flows").exists():
        return  # 흐름 도입 전 외부 레시피 호환
    if not isinstance(name, str) or not name or Path(name).name != name:
        bad("project.flow는 흐름 파일 이름이어야 함", "project.flow")
    bundle.flow = load_flow(bundle.recipe_dir / "flows" / f"{name}.yaml")
    apply_overrides(bundle, bundle.flow)
    bundle.flow_stages = chain(bundle, bundle.flow)


