# SPDX-License-Identifier: Apache-2.0
"""저장소 레시피(`recipes/*/recipe.yaml`)를 실제로 읽는 계약 시험 — run 의 `outputs` 키 집합 = 그 run 에서 생기는 역할 집합.

합성 tool.toml 로 본 `check_run_outputs` 단위 시험(test_lineage_bykey.py)과 달리, 이 시험은 저장소에 있는
레시피·원천 레지스트리(sources.toml)·도구 선언(tools/<도구>/tool.toml)을 그대로 맞대어 본다. 레시피를 고치거나
도구의 `[adapters]` 목록을 고치고 다른 쪽을 따라 고치지 않으면 여기서 걸린다(조용히 어긋나지 않게).
레시피 판독은 pyyaml(spine 런타임 의존, D2-0064 ⑦).
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pmodel_core import config as C
from pmodel_core import recipe as R
from pmodel_core import spec as S


def _repo_root() -> Path:
    """uv workspace 루트(`[tool.uv.workspace]` 가 있는 pyproject.toml) — 몇 단계 위인지 숫자로 박지 않는다."""
    for d in Path(__file__).resolve().parents:
        pp = d / "pyproject.toml"
        if pp.is_file() and "[tool.uv.workspace]" in pp.read_text(encoding="utf-8"):
            return d
    raise AssertionError("uv workspace 루트를 찾지 못했다")


ROOT = _repo_root()
RECIPES = sorted(ROOT.glob("recipes/*/recipe.yaml"))


def _runs(recipe_path: Path):
    """(run 표시 이름, 도구 선언, 도구 파라미터, outputs) — source_entry 가 있으면 원천 항목을 파라미터로 옮긴다."""
    doc = yaml.safe_load(recipe_path.read_text(encoding="utf-8"))
    reg = C.load_sources(recipe_path.parent / "sources.toml", strict=True)
    out = []
    for stage_name, stage in (doc.get("stages") or {}).items():
        decl = S.load_tool(ROOT / "tools" / stage["tool"] / "tool.toml", strict=True)
        for run in stage.get("runs") or []:
            params = (
                C.source_entry_params(reg, run["source_entry"])[0]
                if run.get("source_entry")
                else {}
            )
            out.append(
                (
                    f"{recipe_path.parent.name}/{stage_name}/{run['id']}",
                    decl,
                    params,
                    run.get("outputs") or {},
                    dict(
                        recipe=recipe_path.relative_to(ROOT).as_posix(),
                        stage=stage_name,
                        run_id=run["id"],
                        command=stage["command"],  # 명령별 산출 역할(§A11 S4·spine.md §5.1)
                    ),
                )
            )
    return out


ALL_RUNS = [r for p in RECIPES for r in _runs(p)]


def test_repo_has_recipe_runs():
    """빈 집합 통과 막기 — 레시피 경로·키 이름이 바뀌어 run 이 하나도 안 골라지면 아래 시험이 0개로 「통과」한다."""
    assert RECIPES, f"{ROOT}/recipes/*/recipe.yaml 이 없다"
    assert ALL_RUNS, "레시피에 run 이 하나도 없다"


@pytest.mark.parametrize(
    "run_id, decl, params, outputs, where", ALL_RUNS, ids=[r[0] for r in ALL_RUNS]
)
def test_repo_recipe_outputs_match_roles(run_id, decl, params, outputs, where):
    assert outputs, f"{run_id}: outputs 가 비었다"
    assert C.check_run_outputs(decl, params, outputs, **where) == []


@pytest.mark.parametrize(
    "run_id, decl, params, outputs, where", ALL_RUNS, ids=[r[0] for r in ALL_RUNS]
)
def test_repo_recipe_outputs_drift_is_caught(run_id, decl, params, outputs, where):
    """같은 실제 run 에서 역할 하나를 빼거나 선언에 없는 역할을 더하면 잡힌다(검사기가 실제 입력에서도 깨어 있음)."""
    first = next(iter(outputs))
    dropped = {k: v for k, v in outputs.items() if k != first}
    miss = C.check_run_outputs(decl, params, dropped, **where)
    assert len(miss) == 1 and f"역할 {first!r} 가 없다" in miss[0], miss
    # 어느 파일의 어느 run 인지와, 지운 그 이름을 다시 적는 꼴이 문구에 있다(ux m10)
    assert miss[0].startswith(
        f"{where['recipe']} stages.{where['stage']} 의 run {where['run_id']}: "
    ), miss
    if params:  # 이름 꼴 안내(원천 키로 이름을 짓는 꼴)는 원천 run(source_entry)에만 — 다른 run 은 `<산출물 이름>` 자리표시
        assert f"`{first}: {C.output_name_hint(params, first)}`" in miss[0], (
            miss,
            "레시피의 실제 이름이 이름 꼴 안내와 다름",
        )
    alien = C.check_run_outputs(decl, params, {**outputs, "zz-unknown": "zz-unknown"}, **where)
    assert len(alien) == 1 and "[[produces]] 역할이 아니다" in alien[0], alien


def _source_runs():
    """(표시 이름, 도구 선언, 레지스트리, 원천 키, 파라미터, run, config, where) — source_entry 가 있는 run 만."""
    out = []
    for recipe_path in RECIPES:
        doc = yaml.safe_load(recipe_path.read_text(encoding="utf-8"))
        cfg = R.read_base_config(recipe_path.parent)
        reg = C.load_sources(recipe_path.parent / "sources.toml", strict=True)
        for stage_name, stage in (doc.get("stages") or {}).items():
            decl = S.load_tool(ROOT / "tools" / stage["tool"] / "tool.toml", strict=True)
            for run in stage.get("runs") or []:
                if run.get("source_entry"):
                    params = C.source_entry_params(reg, run["source_entry"])[0]
                    where = dict(
                        recipe=recipe_path.relative_to(ROOT).as_posix(),
                        stage=stage_name,
                        run_id=run["id"],
                    )
                    out.append(
                        (
                            f"{recipe_path.parent.name}/{stage_name}/{run['id']}",
                            decl,
                            reg,
                            run["source_entry"],
                            params,
                            run,
                            cfg,
                            where,
                        )
                    )
    return out


SOURCE_RUNS = _source_runs()


def _config_value(cfg, dotted: str):
    node = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


@pytest.mark.parametrize(
    "run_id, decl, reg, key, params, run, cfg, where", SOURCE_RUNS, ids=[r[0] for r in SOURCE_RUNS]
)
def test_repo_run_source_entry_v7_keys(run_id, decl, reg, key, params, run, cfg, where):
    """run 이 쓰는 원천 항목의 판 7 키(R5) — 저장소 레시피의 run 마다."""
    assert C.check_run_source(decl, reg, key, params, **where) == []


@pytest.mark.parametrize(
    "run_id, decl, reg, key, params, run, cfg, where", SOURCE_RUNS, ids=[r[0] for r in SOURCE_RUNS]
)
def test_repo_run_enabled_by_has_no_recipe_error(run_id, decl, reg, key, params, run, cfg, where):
    """enabled_by(R6): 레시피가 register_only 를 직접 주지 않고, 등록만 값이면 도구가 그 파라미터를 받는다."""
    value = _config_value(cfg, run["enabled_by"])
    r = C.run_enable(
        decl,
        value,
        [*params, *(run.get("params_from_config") or {})],
        enabled_by=run["enabled_by"],
        **where,
    )
    assert r.problems == (), r.problems
