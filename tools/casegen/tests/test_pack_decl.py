# SPDX-License-Identifier: Apache-2.0
"""묶음 선언 대조 — 점검표 항목·이유 = 판정 스키마 enum · 검사 목록 = 등록된 검사 · 꼴 enum = 꼴 목록 · 피드백 문구가 모든 검사 id 를 덮음 ·
파라미터 칸마다 열쇠 쪽 표지 · toolspec 사본(errors·meaning·[parameters]) = tool.toml."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import casegen_testlib as L
import pytest
import yaml
from pmodel_casegen import cgchk, cgreq, cli, forms, packdata, toolspec
from pmodel_casegen._vendor.pmodel_gen import packflow as PF
from pmodel_casegen._vendor.pmodel_gen import registry as ER
from pmodel_casegen._vendor.pmodel_gen.keys import COMMON_KEY_SIDE
from pmodel_casegen.params import KEY_SIDE, UNACCEPTED, CasegenParams
from pmodel_casegen.plugins import REGISTRY

PACK = packdata.PACK_DIR


def test_checklist_matches_judge_schema() -> None:
    cl = yaml.safe_load((PACK / "checklists/judge.yaml").read_text(encoding="utf-8"))
    sc = json.loads((PACK / "schemas/judge.schema.json").read_text(encoding="utf-8"))
    assert [it["id"] for it in cl["items"]] == sc["properties"]["checklist"]["items"]["properties"][
        "item"
    ]["enum"]
    assert cl["reasons"] == sc["properties"]["reasons"]["items"]["enum"]
    assert set(cl["reasons"]) >= cgreq.RECORD_SIDE_REASONS


def test_checks_yaml_equals_registered_checks_and_feedback() -> None:
    names = [
        c["name"]
        for c in yaml.safe_load((PACK / "checks.yaml").read_text(encoding="utf-8"))["checks"]
    ]
    assert names == [*cgchk.RENDER_CHECKS, *cgchk.QUESTION_CHECKS]
    reg = {p.name for p in REGISTRY.resolve(packdata.pack()).of("check")}
    assert set(names) == reg
    assert set(names) <= set(cgreq.FIX), "모든 검사 id 에 고칠 점 문구"


def test_question_schema_form_enum_is_the_form_list() -> None:
    sc = json.loads((PACK / "schemas/questions.schema.json").read_text(encoding="utf-8"))
    assert sc["properties"]["questions"]["items"]["properties"]["form"]["enum"] == list(
        forms.FORM_IDS
    )


def test_every_param_has_a_key_side() -> None:
    miss = [k for k in CasegenParams.model_fields if k not in KEY_SIDE and k not in COMMON_KEY_SIDE]
    assert miss == []


def test_toolspec_copies_match_tool_toml() -> None:
    assert toolspec.compare() == [] and toolspec.copies_diff() == []


SPY_PATH = (
    Path(__file__).resolve().parents[3] / "packages/pmodel-gen/src/pmodel_gen/testing/params_spy.py"
)


def test_unaccepted_common_fields_default_null() -> None:
    p = CasegenParams()
    assert all(getattr(p, k) is None for k in UNACCEPTED)
    assert (p.purpose, p.harness, p.min_facts_chars) == ("sft", "single_call", 250)


def test_plugins_read_only_declared_params(tmp_path, monkeypatch) -> None:
    """플러그인이 선언한 파라미터만 읽음(reads_params 기록 — 가짜 엔진 한 번, sftgen 과 같은 시험)."""
    if not SPY_PATH.is_file():
        pytest.skip("엔진 정본이 없는 기계")
    spec = importlib.util.spec_from_file_location("params_spy", SPY_PATH)
    spy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(spy)
    log: list = []
    seen: list = []
    orig = REGISTRY.resolve

    def resolve(pack):
        r = orig(pack)
        seen.append(r)
        return spy.spy_resolved(r, log, PF.PluginCtx)

    monkeypatch.setattr(REGISTRY, "resolve", resolve)
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "output"
    out.mkdir()
    files = L.make_files(tmp_path)
    p = L.params(*L.standard_inputs(out), files, min_facts_chars=120, c2_retry=True)
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps({"params": p, "outputs": {"items": "cg", "units": "cg-units"}}), encoding="utf-8"
    )
    assert (
        cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
        == 0
    )
    assert log, "플러그인이 파라미터를 하나도 읽지 않음 — 기록 도구가 안 걸렸을 가능성"
    bad = spy.violations(log, seen[-1], KEY_SIDE, COMMON_KEY_SIDE, ER.KEY_SIDE)
    assert bad == [], "\n".join(bad)
