"""CPT §15.52 재개 점검 독립 계약 시험. 모든 걸음은 합성 수치다."""

import inspect
import json
import shutil

import pytest

import test_cpt_c4 as fixtures

PF = fixtures.PF
c4_world = fixtures.c4_world


#: 〔C-fp — cpt.md §15.54〕 손실 겹만 보는 합성 대조에 넘기는 「저장·되살린 지문 같음」(지문 겹 자체는 test_cpt_cfp.py)
_FP_DOC = {
    "fp": "state-fp-1",
    "rank": 0,
    "world": 1,
    "step": 0,
    "categories": dict.fromkeys(("weights", "optim", "optim_groups", "rng", "data", "data_next"), "h"),
    "n_tensors": {"weights": 1, "optim": 3},
}
FP_SAME = {"saved": {"0": _FP_DOC}, "restored": {"0": _FP_DOC}, "problems": []}


def trace():
    return [
        {"step": step, "loss": 2.0, "lr": 0.125, "tokens": 32, "grad_norm": 1.0}
        for step in range(4, 7)
    ]


def compare(run, resumed, *, exact=False):
    # 장비 자료형을 받던 옛 호출 규약에서도 같은 관찰값을 시험한다.
    kwargs = {"dtype": "bf16"} if "dtype" in inspect.signature(PF._resume_check).parameters else {}
    return PF._resume_check(run, resumed, 3, 6, exact=exact, state_fp=FP_SAME, **kwargs)


@pytest.mark.parametrize(
    "step,field,value,accept",
    [
        (4, "loss", 2.00018, True), (4, "loss", 2.00022, False),
        (5, "loss", 2.012, True), (6, "loss", 2.022, False),
        (4, "tokens", 31, False), (6, "tokens", 31, False),
        (4, "lr", 0.12500011, True), (6, "lr", 0.12500015, False),
    ],
)
def test_step_limits(step, field, value, accept):
    resumed = trace()
    resumed[step - 4][field] = value
    assert (not compare(trace(), resumed)["problems"]) == accept


@pytest.mark.parametrize("missing", ["row", "tokens"])
def test_missing_on_both_sides(missing):
    run, resumed = trace(), trace()
    for rows in (run, resumed):
        if missing == "row":
            rows.pop(1)
        else:
            del rows[1]["tokens"]
    assert compare(run, resumed)["problems"]


def check_exact_bytes():
    run, resumed = trace(), trace()
    assert not compare(run, resumed, exact=True)["problems"]
    resumed[1]["loss"] += 2**-40
    assert compare(run, resumed, exact=True)["problems"]


def test_exact_bytes():
    check_exact_bytes()


def test_disabled_byte_rule(monkeypatch):
    original = PF._resume_check

    def use_tolerance(a, b, k, n, **kwargs):
        kwargs["exact"] = False
        return original(a, b, k, n, **kwargs)

    # 옛 호출 규약의 자료형 인자를 보존한다.
    import functools
    monkeypatch.setattr(PF, "_resume_check", functools.wraps(original)(use_tolerance))
    with pytest.raises(AssertionError, match="assert"):
        check_exact_bytes()


def test_measurement_golden():
    resumed = trace()
    resumed[-1]["loss"] += 1 / 128
    detail = compare(trace(), resumed)
    assert detail["first_step_rel"] == 0
    assert detail["tolerance"] == {"first_step": 1e-4, "later_steps": 1e-2, "lr": 1e-6}
    assert set(detail["per_step"]) == {"4", "5", "6"}
    last = detail["per_step"]["6"]
    assert (last["loss_run"], last["loss_resumed"]) == (2, 2 + 1 / 128)
    assert last["lr_same"] and last["tokens_same"]
    assert last["lr_rel"] == last["grad_norm_rel"] == 0


def test_disabled_first_step_limit(monkeypatch):
    resumed = trace()
    resumed[0]["loss"] = 2.001
    assert compare(trace(), resumed)["problems"]
    monkeypatch.setattr(PF, "RESUME_FIRST_STEP_TOL", 1.0)
    assert not compare(trace(), resumed)["problems"]


def test_postcheck_recomputes_forged_pass(tmp_path):
    blend, init = fixtures._blend_world(tmp_path)
    params = fixtures.preflight_bundle(tmp_path, blend, init)["params"]
    detail = fixtures._detail_ok()
    measured = {
        str(row["step"]): {"loss_run": 2.0, "loss_resumed": 2.0, "rel": 0.0,
                           "grad_norm_rel": 0.0, "lr_same": True, "lr_rel": 0.0, "tokens_same": True}
        for row in trace()
    }
    detail["④"].update(mode="tolerance", first_step_rel=0.0, judged_by=None, per_step=measured,
                       tolerance={"first_step": 1e-4, "later_steps": 1e-2, "lr": 1e-6})
    checks, why = PF.judge(detail)
    measures = {"cpt.preflight": {"checks": checks, "detail": detail, "why": why}, "cpt.plan": {}}
    for name in (
        "tokens_seen steps loss_first loss_final data_exhausted tail_tokens_dropped memory_estimate_gb "
        "peak_gpu_mb determinism ledger sample extrapolated_full test_knobs wall_seconds peak_rss_mb "
        "phases schedule throughput doc_mask loss_path points merge disk forgetting_watch domain_watch "
        "lora closed_book_order"
    ).split():
        measures["cpt." + name] = None
    plan = dict.fromkeys(
        "anneal_start_step blend_adequacy doc_mask eval_points merge_points phases preflight seq_start_bos "
        "step_tokens steps_total tokens_total warmup_steps".split()
    )
    measures["cpt.plan"] = plan
    report = {"checks": checks, "measures": measures, "inputs": {"train": fixtures.FX.ref(tmp_path, blend)["content_id"], "init": fixtures.FX.ref(tmp_path, init)["content_id"]},
              "equipment": fixtures.checks.equipment_of(fixtures.TrainParams.model_validate(params)),
              "params_digest": fixtures.SR.resume_digest(fixtures.checks.params_for_identity(fixtures.TrainParams.model_validate(params)))}

    def write(path):
        (path / "report.json").write_text(json.dumps(report))
        (path / "plan.json").write_text(json.dumps(plan))

    def artifact(name):
        return fixtures.FX.commit(tmp_path, tool="cpt", name=name, type_="cpt_preflight",
                                  command="preflight", params=params, parents=[], measures=measures, write=write)

    assert fixtures.checks.postcheck(artifact("valid-report")) == []
    # 새 manifest까지 맞춰서 파일 해시 검사와 판정 재계산을 독립시킨다.
    measured["4"]["loss_resumed"] = 3.0
    errors = fixtures.checks.postcheck(artifact("forged-report"))
    assert any("cpt.preflight_recompute" in error for error in errors), errors


@pytest.mark.slow
@pytest.mark.parametrize("defect", [
    False,
    pytest.param(True, marks=pytest.mark.xfail(strict=False, reason="조율자 2026-12-03 D2-0980: c4 픽스처 점검 lr 3e-3 에서 옵티마이저 누락이 손실 차 1.4e-3 만 내 (ㄷ) 1e-2 검출 범위 밖 — 상태 지문 대조는 설계자 안건")),
])
def test_cpu_trace_evidence(c4_world, tmp_path, defect):
    _, source, init, blend = c4_world
    out = tmp_path / "out"
    shutil.copytree(source, out, symlinks=True)
    bundle = fixtures.preflight_bundle(
        out, fixtures.C3._in(out, blend), fixtures.C3._in(out, init), num_gpus=2, gpus=2
    )
    run_dir = tmp_path / "run"
    result = fixtures.C3.run_cmd(
        "preflight", bundle, out, run_dir, path="fsdp_n",  # 조율자: 두 순위 CPU 경로
        env={"PMODEL_CPT_BREAK": "skip_optim_resume"} if defect else {},
    )
    status = fixtures._status(run_dir)
    if defect:
        assert result.returncode == 2 and status["error_type"] == "preflight_check_failed"
        assert not list(out.glob("cpt/*-report/*/manifest.json"))
        evidence, = out.glob("_partial/*/logs/preflight_failed.json")
        record = json.loads(evidence.read_text())
        assert record["checks"]["④"] == "fail" and record["why"]["④"]
        assert record["detail"]["④"]["problems"]
        assert len(_traces(record)) >= 4
    else:
        assert result.returncode == 0, result.stderr[-2000:]
        report = json.loads((out / status["report"] / "measures.json").read_text())
        detail = report["cpt.preflight"]["detail"]["④"]
        noise = detail["same_state_noise"]
        assert noise["judged"] is False
        assert 0 <= noise["first_step_rel"] <= noise["max_rel"]
        assert "run_restarted_at_step" in detail
        assert not list(out.glob("_partial/*"))


def _traces(value):
    if isinstance(value, dict):
        return [trace for child in value.values() for trace in _traces(child)]
    if isinstance(value, list):
        if value and all(isinstance(row, dict) and {"step", "loss"} <= row.keys() for row in value):
            return [value]
        return [trace for child in value for trace in _traces(child)]
    return []
