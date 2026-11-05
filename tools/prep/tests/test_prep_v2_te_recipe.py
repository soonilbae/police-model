# SPDX-License-Identifier: Apache-2.0
"""PR-59 묶음 스위치(prep.md §17.20·§17.28 ⑩) — 진짜 레시피 사본 위에서 spine 계획으로 본다(test-engineer).

출력 루트는 저장소 output 을 **읽기만** 하도록 가리킨다(계획만 세우고 아무것도 쓰지 않음). 레시피·설정·도구 소스는 임시 사본.
"""

# ruff: noqa: T201
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from pmodel_core import config, resolver
from pmodel_core import recipe as R

REPO = Path(__file__).resolve().parents[3]
GROUPS = ("law", "police_docs", "aihub", "public_web", "cross")


@pytest.fixture(scope="module")
def tools_copy(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("p59_tools") / "tools"
    shutil.copytree(
        REPO / "tools", d, ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc")
    )
    return d


def make_root(base: Path, name: str, tools: Path, edit=None) -> Path:
    root = base / name
    shutil.copytree(
        REPO / "recipes/police",
        root / "recipes/police",
        ignore=shutil.ignore_patterns("config.local.yaml"),
    )
    shutil.copytree(tools, root / "tools")
    # PR-59의 닫힌 묶음은 시험 조건이다. H20 표본용 배포 개방과 분리한다.
    cp = root / "recipes/police/config/clean.yaml"
    cfg = yaml.safe_load(cp.read_text(encoding="utf-8"))
    cfg["clean"]["open_groups"] = {g: g == "law" for g in GROUPS}
    cp.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (root / "pmodel.toml").write_text(
        f'recipe = "police"\ncorpus_dir = "corpus"\noutput_dir = "{REPO / "output"}"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    if edit:
        rp = root / "recipes/police/recipe.yaml"
        doc = yaml.safe_load(rp.read_text(encoding="utf-8"))
        edit(doc)
        rp.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return root


def plan_all(root: Path, stage: str):
    b = R.load_bundle(config.load_settings(root))
    return R.plan_stage(b, stage, sample=None, limit=None, run_ids=None, accept_risk=None)


def recipe_of(root: Path) -> dict:
    return yaml.safe_load((root / "recipes/police/recipe.yaml").read_text(encoding="utf-8"))


def test_pr59_every_clean_and_cross_run_belongs_to_one_of_five_groups(
    tmp_path: Path, tools_copy: Path
) -> None:
    rec = recipe_of(make_root(tmp_path, "a", tools_copy))
    runs = rec["stages"]["clean"]["runs"]
    assert len(runs) == 33
    assert {r["enabled_by"] for r in runs} <= {
        *(f"clean.open_groups.{g}" for g in GROUPS[:4]),
        "clean.source_enabled.hf_fineweb2_kor",
    }
    for r in runs:
        if r["enabled_by"].startswith("clean.source_enabled."):
            assert r["params_from_config"]["group_enabled"] == "clean.open_groups.public_web"
    assert all(r.get("enabled_by") for r in runs)
    cross = rec["stages"]["clean_cross"]["runs"]
    assert len(cross) == 1 and cross[0]["enabled_by"] == "clean.open_groups.cross"
    used = {
        r.get("params_from_config", {}).get("group_enabled", r["enabled_by"]).rsplit(".", 1)[1]
        for r in runs
    } | {"cross"}
    assert used == set(GROUPS), f"다섯 묶음이 모두 쓰여야 함: {used}"


def test_pr59_closed_group_runs_are_skipped_without_resolving_inputs_and_the_stage_is_not_blocked(
    tmp_path: Path, tools_copy: Path
) -> None:
    root = make_root(tmp_path, "b", tools_copy)
    cfg = R.read_base_config(root / "recipes/police")["clean"]["open_groups"]
    plans = plan_all(root, "clean")  # 입력이 승인 안 된 묶음이 있어도 막히지 않음
    by = {
        r["id"]: r.get("params_from_config", {})
        .get("group_enabled", r["enabled_by"])
        .rsplit(".", 1)[1]
        for r in recipe_of(root)["stages"]["clean"]["runs"]
    }
    for p in plans:
        grp = by[p.run_id]
        if cfg[grp] is not True:
            assert p.skipped and (
                f"clean.open_groups.{grp}" in str(p.skipped)
                or p.run_id == "hf_fineweb2_kor"
                and "clean.source_enabled.hf_fineweb2_kor" in str(p.skipped)
            ), (p.run_id, p.skipped)
    assert any(cfg[g] is not True for g in by.values()), "시험 전제: 닫힌 묶음이 하나 이상"


def test_pr59_group_switch_does_not_enter_run_identity(tmp_path: Path, tools_copy: Path) -> None:
    """켜진 묶음 run 의 run_key·base_key·params 가 스위치 이름과 무관 — 같은 run 을 `sources.use.<원천>` 에 이은 사본과 같다."""
    root = make_root(tmp_path, "c", tools_copy)
    use = {
        "law": "sources.use.law",
        "precedent": "sources.use.precedent",
        "admrul": "sources.use.admrul",
        "admrul_hwp_md": "sources.use.admrul",
    }

    def edit(doc: dict) -> None:
        for r in doc["stages"]["clean"]["runs"]:
            if r["id"] in use:
                r["enabled_by"] = use[r["id"]]

    alt = make_root(tmp_path, "c_alt", tools_copy, edit)
    a = {p.run_id: p for p in plan_all(root, "clean") if p.run_id in use}
    b = {p.run_id: p for p in plan_all(alt, "clean") if p.run_id in use}
    assert set(a) == set(b) == set(use)
    for k in use:
        assert a[k].skipped is None and b[k].skipped is None, (k, a[k].skipped, b[k].skipped)
        assert (a[k].run_key, a[k].base_key, a[k].params) == (
            b[k].run_key,
            b[k].base_key,
            b[k].params,
        ), k


def test_pr59_negative_control_without_the_switches_the_stage_is_blocked(
    tmp_path: Path, tools_copy: Path
) -> None:
    """음성 대조: 스위치를 모두 지운 사본은 승인 안 된 입력 하나 때문에 단계 전체가 막힌다."""

    # 실제 승인 목록의 증가와 무관하게 동일한 합성 미해결 입력을 사용한다.
    # 출력 디렉터리와 실제 승인 별칭에는 쓰지 않는다.
    def missing_input(doc: dict) -> None:
        target = next(r for r in doc["stages"]["clean"]["runs"] if r["id"] == "aihub_019")
        target["consumes"]["text"] = "art://ingest/r1-synthetic-unapproved-text@approved"

    positive = make_root(tmp_path, "d_switch_on", tools_copy, missing_input)
    assert next(p for p in plan_all(positive, "clean") if p.run_id == "aihub_019").skipped

    def edit(doc: dict) -> None:
        missing_input(doc)
        for r in doc["stages"]["clean"]["runs"]:
            r.pop("enabled_by", None)

    bad = make_root(tmp_path, "d", tools_copy, edit)
    with pytest.raises((R.RecipeError, resolver.RefError)) as ei:
        plan_all(bad, "clean")
    print("음성 대조(스위치 지움):", [x.code for x in ei.value.problems][:2])
    assert any(x.code == "ref_unresolved" for x in ei.value.problems)
