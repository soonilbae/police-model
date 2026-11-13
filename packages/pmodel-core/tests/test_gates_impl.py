# SPDX-License-Identifier: Apache-2.0
"""gates.py 단위 시험 — 닫힌 키·폐포·3값 판정 순서·frozen·기록(수용 시험 A13·A14 는 test-engineer)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pmodel_core import decisions as D
from pmodel_core import gates as G
from pmodel_core import registry as R
from test_registry_impl import art, cid

CFG = {"q": {"min": 0.8, "n_min": 10, "unset": None, "on": True, "off": False}}
RECIPE = {"stages": {"make": {"tool": "stub-a"}}}
TOOLS = {
    "stub-a": SimpleNamespace(
        name="stub-a",
        roles=lambda: ["items"],
        measures=("stub-a.score", "stub-a.lo", "stub-a.hi", "stub-a.n"),
    )
}
BASE = {
    "stage": "make",
    "role": "items",
    "measure": "stub-a.score",
    "op": ">=",
    "threshold_ref": "q.min",
    "blocking": True,
    "status": "active",
}


def toml_of(gates: dict) -> str:
    out = ["schema_version = 1"]
    for gid, s in gates.items():
        out.append(f'[gates."{gid}"]')
        out += [f"{k} = {json.dumps(v)}" for k, v in s.items()]
    return "\n".join(out) + "\n"


def load(tmp_path: Path, gates: dict, cfg=CFG) -> G.GateSet:
    p = tmp_path / "gates.toml"
    p.write_text(toml_of(gates), encoding="utf-8")
    return G.load_gates(p, config=cfg, recipe=RECIPE, tools=TOOLS)


def one(tmp_path, **over) -> G.Gate:
    return load(tmp_path, {"make.score": {**BASE, **over}}).gates["make.score"]


@pytest.mark.parametrize(
    ("over", "needle"),
    [
        ({"on_fail": "NOTIFY"}, "모르는 키"),
        ({"op": "=>"}, "op"),
        ({"threshold": 1}, "하나만"),
        ({"threshold_ref": None, "threshold": 0}, "structural"),
        ({"ci_low": "stub-a.lo"}, "짝"),
        ({"frozen": True}, "frozen"),
        ({"threshold_ref": "q.nope"}, "config.yaml 에 키로 없다"),
        ({"role": "results"}, "produces"),
        ({"measure": "stub-a.missing"}, "measures"),
        ({"stage": "pilot"}, "id 는"),
        ({"status": "draft"}, "status"),
    ],
)
def test_load_rejects(tmp_path, over, needle):
    s = {k: v for k, v in {**BASE, **over}.items() if v is not None}
    with pytest.raises(G.GateSpecError, match=needle) as e:
        load(tmp_path, {"make.score": s})
    assert e.value.code == "gate_spec_invalid"


def test_pending_tool_skips_producer_closure_and_active_for(tmp_path):
    gs = load(
        tmp_path,
        {
            "make.score": {**BASE, "measure": "later.x", "status": "pending_tool"},
            "make.ok": {**BASE, "blocking": False},
        },
    )
    assert [g.id for g in G.active_for(gs, "make")] == ["make.ok"]
    with pytest.raises(G.GateSpecError, match="config"):  # ① 은 pending 에도
        load(tmp_path, {"make.score": {**BASE, "threshold_ref": "q.zz", "status": "pending_tool"}})


def test_police_gates_load():
    root = Path(__file__).resolve().parents[3] / "recipes" / "police"
    if not (root / "gates.toml").is_file():
        pytest.skip("저장소 밖으로 복사된 시험(음성 대조 하네스) — 저장소 레시피 없음")
    yaml = pytest.importorskip("yaml")
    from pmodel_core import spec as S

    doc = yaml.safe_load((root / "recipe.yaml").read_text())
    # active 게이트의 측정값은 도구 계약(tool.toml [measures])에 있어야 하므로, 레시피가 쓰는 도구 선언을 함께 준다(실제 로더와 같은 방식).
    tools = {
        t: S.load_tool(
            root.parents[1] / "tools" / t / "tool.toml", S.default_registry(), strict=True
        )
        for t in {st["tool"] for st in doc["stages"].values()}
    }
    gs = G.load_gates(
        root / "gates.toml",
        config=__import__("pmodel_core.recipe", fromlist=["x"]).read_base_config(root),
        recipe=doc,
        tools=tools,
    )
    assert gs.gates
    # 지금 active 는 모델 반입 사슬 셋(D2-0395)과 봉인 시험 묶음 0.1판의 수 하나짜리 advisory 둘(pbench 판 6 S2 — pbench.final.giant_max_share·unhandled_train_hit_items)뿐 —
    # 나머지는 계약이 없어 pending_tool 로 남아야 한다.
    active = {g.id for g in gs if g.status == "active"}
    assert active == {
        "model_import.roundtrip",
        "model_import.tokenizer_roundtrip",
        "model_gate.pass",
        "holdout_v01.giant_component",
        "holdout_v01.unhandled_train_hits",
    }
    assert all(g.status == "pending_tool" for g in gs if g.id not in active)


@pytest.mark.parametrize(
    ("over", "measures", "outcome", "needle"),
    [
        ({"enabled_by": "q.off"}, {"stub-a.score": 1}, None, "꺼짐"),
        ({"threshold_ref": "q.unset"}, {"stub-a.score": 1}, "INDETERMINATE", "기준 미정"),
        (
            {"n_measure": "stub-a.n", "n_min_ref": "q.n_min"},
            {"stub-a.score": 1, "stub-a.n": 3},
            "INDETERMINATE",
            "표본 부족",
        ),
        (
            {"n_measure": "stub-a.n", "n_min_ref": "q.unset"},
            {"stub-a.score": 1, "stub-a.n": 30},
            "INDETERMINATE",
            "기준 미정",
        ),
        ({}, {}, "INDETERMINATE", "미측정"),
        ({}, {"stub-a.score": None}, "INDETERMINATE", "미측정"),
        ({}, {"stub-a.score": "0.9"}, "INDETERMINATE", "모양 오류"),
        ({}, {"stub-a.score": True}, "INDETERMINATE", "모양 오류"),
        ({}, {"stub-a.score": 0.9}, "PASS", "충족"),
        ({}, {"stub-a.score": 0.5}, "FAIL", "미달"),
        ({"enabled_by": "q.on"}, {"stub-a.score": 0.8}, "PASS", "충족"),
        (
            {"ci_low": "stub-a.lo", "ci_high": "stub-a.hi"},
            {"stub-a.score": 0.9, "stub-a.lo": 0.85, "stub-a.hi": 0.95},
            "PASS",
            "전체가",
        ),
        (
            {"ci_low": "stub-a.lo", "ci_high": "stub-a.hi"},
            {"stub-a.score": 0.7, "stub-a.lo": 0.6, "stub-a.hi": 0.75},
            "FAIL",
            "어긴다",
        ),
        (
            {"ci_low": "stub-a.lo", "ci_high": "stub-a.hi"},
            {"stub-a.score": 0.9, "stub-a.lo": 0.7, "stub-a.hi": 0.95},
            "INDETERMINATE",
            "걸친다",
        ),
        (
            {"ci_low": "stub-a.lo", "ci_high": "stub-a.hi"},
            {"stub-a.score": 0.9, "stub-a.lo": 0.85},
            "INDETERMINATE",
            "미측정",
        ),
        (
            {"op": "<=", "ci_low": "stub-a.lo", "ci_high": "stub-a.hi"},
            {"stub-a.score": 0.5, "stub-a.lo": 0.4, "stub-a.hi": 0.6},
            "PASS",
            "전체가",
        ),
    ],
)
def test_evaluate_order(tmp_path, over, measures, outcome, needle):
    r = G.evaluate(one(tmp_path, **over), measures, config=CFG)
    assert (r.outcome, needle in r.reason) == (outcome, True), r.reason


def test_structural_threshold_and_bool_eq(tmp_path):
    s = {k: v for k, v in BASE.items() if k != "threshold_ref"}
    gs = load(tmp_path, {"make.zero": {**s, "op": "==", "threshold": 0, "structural": True}})
    g = gs.gates["make.zero"]
    assert G.evaluate(g, {"stub-a.score": 0}, config=CFG).outcome == "PASS"
    assert G.evaluate(g, {"stub-a.score": 2}, config=CFG).outcome == "FAIL"


def test_gate_version_follows_config_threshold(tmp_path):
    g = one(tmp_path)
    v1 = G.current_version(g, CFG)
    assert v1 == G.current_version(g, json.loads(json.dumps(CFG)))
    assert v1 != G.current_version(g, {"q": {**CFG["q"], "min": 0.9}})
    assert G.gate_version(g, 0.8) == v1
    cfg2 = {"q": {**CFG["q"], "min2": 0.8}}  # 판정에 닿지 않는 칸은 판을 바꾸지 않음
    for over in (
        {"summary": "설명"},
        {"basis": "D2-0000"},
        {"status": "pending_tool"},
        {"threshold_ref": "q.min2"},
    ):
        p = tmp_path / "v.toml"
        p.write_text(toml_of({"make.score": {**BASE, **over}}), encoding="utf-8")
        assert (
            G.current_version(
                G.load_gates(p, config=cfg2, recipe=RECIPE, tools=TOOLS).gates["make.score"], cfg2
            )
            == v1
        )
    assert G.current_version(one(tmp_path, blocking=False), CFG) != v1
    assert G.current_version(one(tmp_path, op=">"), CFG) != v1


def test_frozen(tmp_path):
    rd = tmp_path / "recipe"
    pre = G.current_version(one(tmp_path), CFG)  # frozen 으로 바꿔도 판은 같음
    d = D.record(
        rd,
        kind="gate_change",
        decision="고정",
        evidence="사전 등록",
        approved_by="p",
        refs={"gate_id": "make.score", "gate_version": pre},
    )
    fz = {"frozen": True, "frozen_version": pre, "frozen_decision": d.id}
    gs = load(tmp_path, {"make.score": {**BASE, **fz}})
    g = gs.gates["make.score"]
    assert G.current_version(g, CFG) == pre
    assert G.frozen_problems(gs, config=CFG, decisions=D.load(rd)) == []
    assert G.evaluate(g, {"stub-a.score": 0.9}, config=CFG).outcome == "PASS"
    moved = {"q": {**CFG["q"], "min": 0.5}}  # 결과를 보고 기준을 낮춤
    with pytest.raises(G.GateFrozenChanged) as e:
        G.evaluate(g, {"stub-a.score": 0.6}, config=moved)
    assert e.value.code == "gate_frozen_changed"
    assert [p.code for p in G.frozen_problems(gs, config=moved, decisions=D.load(rd))] == [
        "gate_frozen_changed"
    ]
    assert (
        G.frozen_problems(gs, config=CFG, decisions=None)[0].code == "gate_frozen_changed"
    )  # 장부를 못 읽음
    bad = load(tmp_path, {"make.score": {**BASE, **fz, "frozen_decision": "R-00000000"}})
    assert G.frozen_problems(bad, config=CFG, decisions=D.load(rd))[0].code == "gate_frozen_changed"


def test_record_writes_gate_eval(tmp_path):
    out = tmp_path / "out"
    d = art(out, "stub-a", "items", "x", measures={"stub-a.score": 0.9})
    r = G.evaluate(one(tmp_path), {"stub-a.score": 0.9}, config=CFG)
    eid = G.record(out, d, r)
    row = R.read(out, "gate_evals")[0]
    assert (
        row["event_id"] == eid
        and row["content_id"] == cid(d)
        and row["outcome"] == "PASS"
        and row["sample"] is False
    )
    assert (
        row["measures_ref"]["path"] == "/".join((*d.parts[-3:], "measures.json"))
        and row["measures_ref"]["sha256"]
    )
    off = G.evaluate(one(tmp_path, enabled_by="q.off"), {}, config=CFG)
    with pytest.raises(ValueError):
        G.record(out, d, off)
