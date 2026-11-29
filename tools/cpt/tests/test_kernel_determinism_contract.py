# SPDX-License-Identifier: Apache-2.0
"""cpt.md §15.40·D2-0812의 결정 조건과 점검 산출 계약."""

import hashlib
import json
from types import SimpleNamespace

import pytest
import test_cpt_c4 as fixture
from pmodel_cpt import checks, preflight
from pmodel_cpt.params import TrainParams


@pytest.fixture
def world(tmp_path):
    out = tmp_path / "o"
    blend, init = fixture._blend_world(out)
    raw = fixture.C1.wsd_bundle(out, blend, init)["params"]
    return out, blend, init, raw


def digest(value):
    body = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


@pytest.mark.parametrize("mode", [None, "bitwise", "tolerance"])
def test_identity_and_equipment(world, mode):
    raw = dict(world[-1], num_gpus=2, gpus=2)
    if mode:
        raw["kernel_determinism"] = mode
    params = TrainParams.model_validate(raw)
    values = [checks.params_for_identity(params), checks.resolved_body(params, "final"),
              checks.equipment_of(params)]
    if mode == "tolerance":
        for record in [values[0], values[1]["params"], values[2]]:
            assert record.pop("kernel_determinism") == mode
    assert digest(values) == "965f6fb656bf772a303824453b64d931484248530dda87785faf38f9d9cc01fd"


@pytest.mark.parametrize("mode", ["tolerance", "unknown"])
def test_param_invalid(world, mode):
    out, _, _, raw = world
    result = checks.precheck(dict(raw, kernel_determinism=mode), out, command="train")
    assert ("params.schema", "param_invalid") in fixture._pf_fails(result)
    if mode == "tolerance":
        with pytest.raises(ValueError, match="여러 장"):
            TrainParams.model_validate(dict(raw, kernel_determinism=mode))


@pytest.mark.parametrize("mode,broken,main,comparison", [
    ("bitwise", False, True, False), ("tolerance", False, False, True),
    ("bitwise", True, False, False), ("tolerance", True, False, False),
])
def test_kernel_switch(monkeypatch, mode, broken, main, comparison):
    if broken:
        monkeypatch.setenv("PMODEL_CPT_BREAK", "nondeterministic")
    else:
        monkeypatch.delenv("PMODEL_CPT_BREAK", raising=False)
    params = SimpleNamespace(kernel_determinism=mode)
    assert checks.kernel_deterministic(params) is main
    assert checks.determinism_compare(params) == (comparison, mode == "bitwise")


@pytest.mark.parametrize("training,reported,mismatch", [
    ("bitwise", None, False), ("tolerance", "tolerance", False),
    ("bitwise", "tolerance", True), ("tolerance", None, True),
])
def test_preflight_equipment_edge(world, training, reported, mismatch):
    out, blend, init, raw = world
    legacy = dict(raw, num_gpus=2, gpus=2)
    equipment = {"kernel_determinism": reported} if reported else {}
    ref = fixture._fake_report(out, blend, init, legacy, mfu=0.3, **equipment)
    params = dict(legacy, preflight=ref)
    if training != "bitwise":
        params["kernel_determinism"] = training
    errors = fixture._pf_fails(checks.precheck(params, out, command="train"))
    assert errors == ({("edges.preflight_same", "preflight_mismatch")} if mismatch else set()), "장비 대조 결과 불일치"


def test_disabled_equipment_rule(world, monkeypatch):
    monkeypatch.setattr(checks, "preflight_same_problems", lambda *args, **kwargs: [])
    with pytest.raises(AssertionError, match="장비 대조 결과 불일치"):
        test_preflight_equipment_edge(world, "bitwise", "tolerance", True)


@pytest.mark.parametrize("command", ["train", "preflight", "stable", "pretrain"])
def test_command_accepts_tolerance(world, command):
    out, _, _, raw = world
    params = dict(raw, kernel_determinism="tolerance", num_gpus=2, gpus=2)
    result = checks.precheck(params, out, command=command)
    # 명령마다 필요한 입력은 다르므로 이 시험은 파라미터 선언만 본다.
    baseline = checks.precheck(dict(raw, num_gpus=2, gpus=2), out, command=command)
    assert ("params.schema", "param_invalid") not in fixture._pf_fails(baseline)
    assert fixture._pf_fails(result) == fixture._pf_fails(baseline)


def test_recompute_cost_from_timings(tmp_path, world):
    params = TrainParams.model_validate(world[-1])
    detail = fixture._detail_ok()
    cost = dict(det_step_seconds=6, nondet_step_seconds=2, ratio=3, timed_steps=3,
                note="합성 측정")
    detail["⑥"]["determinism_cost"] = cost
    verdicts, _ = preflight.judge(detail)
    report = dict(inputs=dict(train=params.train.content_id, init=params.init.content_id),
                  equipment=checks.equipment_of(params), measures=detail, checks=verdicts,
                  params_digest="9fd2f93fad01f7d64b6a4c49b8d5e81bd1bb8934ac4616150e2eb61d64237111")
    # 같은 조작을 두 사본 모두에 써서 사본끼리 대조하는 검사만으로는 통과하지 못하게 한다.
    measures = {"cpt.preflight": {"detail": detail, "checks": verdicts}, "cpt.plan": {}}
    def problems():
        for name, data in [("report", report), ("measures", measures), ("plan", {})]:
            (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
        return preflight.recompute_problems(tmp_path, params)

    assert problems() == []
    # 조율자 정정: 계약은 ⑥ determinism_cost 를 「보고만」으로 두고(cpt.md §15.9 ⑥·§15.40 ②), 사후 검사는 판정(checks)만 측정값에서 다시 냄(569·713행) —
    # ratio 는 판정에 쓰이지 않으므로 바꿔도 문제가 나지 않아야 함(파생값 재계산은 계약에 없음 — 넓히려면 설계자 몫)
    cost["ratio"] = 1 / 3
    assert problems() == [], "보고용 ratio 변경이 판정을 바꾸면 안 됨"
