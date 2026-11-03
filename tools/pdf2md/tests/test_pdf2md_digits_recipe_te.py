# SPDX-License-Identifier: Apache-2.0
"""pdf2md 판 3 digits — 레시피 배선 계약 시험(test-engineer): 역할 이름 `md_in`, 파라미터 min_digits 를 설정 `convert.pdf_digits.min_digits` 에서 받음.

진짜 레시피·설정·도구 소스의 임시 사본 위에서 spine 계획만 세운다(출력 루트는 저장소 output 을 읽기만 — 아무것도 쓰지 않음).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from pmodel_core import config
from pmodel_core import recipe as R

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def tools_copy(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("dg_tools") / "tools"
    shutil.copytree(
        REPO / "tools", d, ignore=shutil.ignore_patterns("__pycache__", "tests", "*.pyc")
    )
    return d


def make_root(base: Path, name: str, tools: Path, local: str | None = None, edit=None) -> Path:
    root = base / name
    shutil.copytree(
        REPO / "recipes/police",
        root / "recipes/police",
        ignore=shutil.ignore_patterns("config.local.yaml"),
    )
    shutil.copytree(tools, root / "tools")
    (root / "pmodel.toml").write_text(
        f'recipe = "police"\ncorpus_dir = "corpus"\noutput_dir = "{REPO / "output"}"\nwork_dir = "work"\n',
        encoding="utf-8",
    )
    if local:
        (root / "recipes/police/config.local.yaml").write_text(local, encoding="utf-8")
    if edit:
        rp = root / "recipes/police/recipe.yaml"
        doc = yaml.safe_load(rp.read_text(encoding="utf-8"))
        edit(doc)
        rp.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return root


def plans(root: Path):
    b = R.load_bundle(config.load_settings(root))
    return {
        r["id"]: R.plan_stage(
            b, "convert_digits", sample=None, limit=None, run_ids=[r["id"]], accept_risk=None
        )[0]
        for r in b.recipe["stages"]["convert_digits"]["runs"]
    }


def test_convert_digits_stage_uses_role_md_in_and_gets_min_digits_from_config(
    tmp_path: Path, tools_copy: Path
) -> None:
    root = make_root(tmp_path, "a", tools_copy)
    rec = yaml.safe_load((root / "recipes/police/recipe.yaml").read_text(encoding="utf-8"))
    st = rec["stages"]["convert_digits"]
    assert st["tool"] == "pdf2md" and st["command"] == "digits"
    assert len(st["runs"]) == 6 and "police_whitepaper" not in {
        r["id"] for r in st["runs"]
    }  # 백서는 받는 곳이 없어 뺌(pdf2md.md §14.4)
    for r in st["runs"]:
        assert set(r["consumes"]) == {"md_in", "raw"}, r["id"]  # 역할 이름은 md 가 아니라 md_in
        assert r["params_from_config"] == {
            "min_digits": "convert.pdf_digits.min_digits",
            "full_run_approval": f"convert.digits_full_run_approval_by_source.{r['id']}",
        }, r["id"]
    conf = R.read_base_config(root / "recipes/police")["convert"]["pdf_digits"]["min_digits"]
    assert isinstance(conf, int) and conf >= 1
    got = plans(root)
    assert {p.params["min_digits"] for p in got.values()} == {conf}


def test_changing_the_config_value_changes_the_param_and_the_run_key(
    tmp_path: Path, tools_copy: Path
) -> None:
    """설정 값이 파라미터에 실제로 흐른다 — 값을 바꾼 사본의 params.min_digits 와 run_key 가 달라진다(음성 대조: 도구 기본값 15 에 박힌 배선이면 안 바뀜)."""
    a = plans(make_root(tmp_path, "a", tools_copy))
    b = plans(
        make_root(tmp_path, "b", tools_copy, local="convert:\n  pdf_digits:\n    min_digits: 23\n")
    )
    assert {p.params["min_digits"] for p in b.values()} == {23}
    assert all(a[k].run_key != b[k].run_key for k in a), "min_digits 가 실행 키에 들지 않음"


def test_approval_value_does_not_change_run_key(tmp_path, tools_copy):
    a = plans(make_root(tmp_path, 'approval_a', tools_copy))
    b = plans(make_root(tmp_path, 'approval_b', tools_copy, local='convert:\n  digits_full_run_approval_by_source:\n    kci: D2-0000@0123456789ab\n'))
    assert a['kci'].params['full_run_approval'] is None
    assert b['kci'].params['full_run_approval'] == 'D2-0000@0123456789ab'
    assert {k: p.run_key for k, p in a.items()} == {k: p.run_key for k, p in b.items()}


def test_negative_control_recipe_without_the_wiring_would_keep_the_tool_default(
    tmp_path: Path, tools_copy: Path
) -> None:
    """음성 대조: params_from_config 를 지운 사본은 설정을 바꿔도 min_digits 가 안 바뀐다 — 위 시험이 그 배선을 보고 있음."""

    def edit(doc: dict) -> None:
        for r in doc["stages"]["convert_digits"]["runs"]:
            r.pop("params_from_config", None)

    b = plans(
        make_root(
            tmp_path,
            "c",
            tools_copy,
            local="convert:\n  pdf_digits:\n    min_digits: 23\n",
            edit=edit,
        )
    )
    assert 23 not in {p.params.get("min_digits") for p in b.values()}
