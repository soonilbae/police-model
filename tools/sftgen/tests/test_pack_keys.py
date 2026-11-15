# SPDX-License-Identifier: Apache-2.0
"""묶음 선언·열쇠 쪽 시험(엔진 설계 §E4.6 #13) — 묶음이 읽힘 · 점검표 ↔ 판정 스키마 enum · 파라미터 칸마다 열쇠 쪽 표지 · 플러그인이 선언한 파라미터만 읽음(reads_params 기록 — 가짜 엔진 한 번)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import sftgen_testlib as L
from pmodel_sftgen import cli
from pmodel_sftgen import packdata as PK
from pmodel_sftgen import params as P
from pmodel_sftgen._vendor.pmodel_gen import keys as KEYS
from pmodel_sftgen._vendor.pmodel_gen import packflow as PF
from pmodel_sftgen._vendor.pmodel_gen import registry as ER
from pmodel_sftgen.pluginreg import REGISTRY

SPY_PATH = (
    Path(__file__).resolve().parents[3] / "packages/pmodel-gen/src/pmodel_gen/testing/params_spy.py"
)


def test_pack_loads_and_matches_contract_names():
    pk = PK.pack()
    assert (pk.id, pk.purpose, pk.decl["output"]["type"]) == (
        "sft-qa",
        "sft",
        "synthetic_sft_jsonl",
    )
    steps = [s["name"] for s in pk.decl["flow"]["generate"]["steps"]]
    assert steps == ["question", "answer"], (
        "호출 칸 이름 gen.question·gen.answer(시드에 듦 — 판 1 뒤 바꾸지 않음)"
    )
    assert "gen" not in pk.decl.get("loop", {}) and set(pk.decl["loop"]) == {"judge"}, (
        "생성 칸 단일 호출 · 판정 칸 도구 반복(D2-0486 ②)"
    )


def test_checklist_items_and_reasons_equal_judge_schema_enums():
    pk = PK.pack()
    ck = pk.checklist("checklists/judge.yaml")
    sch = pk.schema("schemas/judge.schema.json").obj
    assert [it["id"] for it in ck["items"]] == sch["properties"]["checklist"]["items"][
        "properties"
    ]["item"]["enum"]
    assert list(ck["reasons"]) == sch["properties"]["reasons"]["items"]["enum"]


def test_params_key_side_declared():
    for name in P.SftgenParams.model_fields:
        assert KEYS.key_side_of(name, P.KEY_SIDE) in KEYS.SIDES, name


def test_unaccepted_common_fields_default_null():
    p = P.SftgenParams()
    assert all(getattr(p, k) is None for k in P.UNACCEPTED)
    assert (p.purpose, p.harness, p.min_chars) == ("sft", "single_call", 500)


def test_plugins_read_only_declared_params(tmp_path, monkeypatch):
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
    out = tmp_path / "output"
    out.mkdir()
    ch, reg, blk, near = L.standard_inputs(out)
    p = L.params(ch, reg, blk, near, max_items_per_chunk=6, c2_retry=True)
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps({"params": p, "outputs": {"items": "sg", "units": "sg-units"}}), encoding="utf-8"
    )
    assert (
        cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
        == 0
    )
    assert log, "플러그인이 파라미터를 하나도 읽지 않음 — 기록 도구가 안 걸렸을 가능성"
    bad = spy.violations(log, seen[-1], P.KEY_SIDE, KEYS.COMMON_KEY_SIDE, ER.KEY_SIDE)
    assert bad == [], "\n".join(bad)
