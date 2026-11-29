# SPDX-License-Identifier: Apache-2.0
"""회차 TP-impl — 파라미터 kernel_determinism(bitwise 기본 · tolerance, docs/tools/cpt.md §15.40 · D2-0812) 자기 시험(구현자 최소 — 계약·음성 대조는 시험자 몫).

빠른 묶음(workspace 환경, torch 없음): 기본값 정체 불변 · 한 장 + tolerance 거부 · 결정 조건 선택식(파라미터 ∧ 시험 손잡이) ·
점검 ⑥ 비교 run = 본 run 의 반대 조건 · edges.preflight_same 장비 칸(기본값이면 report 에 안 적음, 없음 = bitwise).
CPU 묶음(train-hf, slow): 순위 둘(gloo) tolerance 점검이 끝까지 돌고 결정 조건 ②~④ 꺼짐 · ① 켜짐 · 장비 칸·note 가 tolerance 쪽.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import test_cpt_c1 as C1  # noqa: E402
import test_cpt_c3 as C3  # noqa: E402
import test_cpt_c4 as C4  # noqa: E402
from pmodel_cpt import checks, knobs  # noqa: E402
from pmodel_cpt import preflight as PF  # noqa: E402, N812
from pmodel_cpt._vendor import manifest as M  # noqa: E402
from pmodel_cpt.params import ADDED_PARAMS_OMIT_IF_DEFAULT, KERNEL_TOLERANCE_ONE_GPU, TrainParams  # noqa: E402

#: 회차 전 점검 ⑥ note(기본값 산출 바이트 불변의 기준 — HEAD 3e6b363 preflight.py 의 글자 그대로)
OLD_NOTE = "결정 조건 ①(cuBLAS 작업 공간)은 프로세스 시작 때 정해져 끔 쪽에서도 켜져 있음 — 비용은 ②~④ 몫(보고만, 크면 사람에게 — 계획 초안 §2.3)"
#: 회차 전 equipment_of 칸(기본값 점검 report 바이트 불변의 기준)
OLD_EQUIPMENT_KEYS = {
    "seq_len",
    "micro_batch",
    "grad_accum",
    "num_gpus",
    "doc_mask",
    "seq_start_bos",
    "fused_loss",
    "activation_checkpointing",
    "dtype",
    "training_method",
    "lora",
}
TWO = {"num_gpus": 2, "gpus": 2}


def _world(tmp_path: Path):
    out = tmp_path / "o"
    b, init = C4._blend_world(out)
    return out, b, init, C1.wsd_bundle(out, b, init)["params"]


def _fails(plan) -> set[tuple[str, str]]:
    return {(f.item, f.error) for f in plan.failures}


def test_default_keeps_identity(tmp_path):
    """기본 bitwise(주지 않음 · 명시)면 정체(params 해시·resolved_config) 그대로 — 더하기만 목록(§15.40 ① 정체)."""
    _, _, _, raw = _world(tmp_path)
    assert "kernel_determinism" in ADDED_PARAMS_OMIT_IF_DEFAULT
    p = TrainParams.model_validate(raw)
    assert p.kernel_determinism == "bitwise"
    ident = checks.params_for_identity(p)
    assert "kernel_determinism" not in ident
    q = TrainParams.model_validate({**raw, "kernel_determinism": "bitwise"})
    assert checks.params_for_identity(q) == ident
    assert checks.resolved_body(q, "final") == checks.resolved_body(p, "final")
    # 여러 장도 기본값이면 빠짐 · tolerance 면 정체에 들어 키가 갈림(옛 산출 재사용 방지)
    p2 = TrainParams.model_validate({**raw, **TWO})
    p2b = TrainParams.model_validate({**raw, **TWO, "kernel_determinism": "bitwise"})
    p2t = TrainParams.model_validate({**raw, **TWO, "kernel_determinism": "tolerance"})
    assert M.params_hash(checks.params_for_identity(p2b)) == M.params_hash(
        checks.params_for_identity(p2)
    )
    it = checks.params_for_identity(p2t)
    assert it["kernel_determinism"] == "tolerance"
    assert M.params_hash(it) != M.params_hash(checks.params_for_identity(p2))


def test_one_gpu_tolerance_refused(tmp_path):
    """한 장 + tolerance → params.schema param_invalid(계약 문구) · 여러 장이면 받음 · 모르는 값은 스키마 거부."""
    out, _, _, raw = _world(tmp_path)
    for cmd in ("train", "preflight"):
        plan = checks.precheck({**raw, "kernel_determinism": "tolerance"}, out, command=cmd)
        assert ("params.schema", "param_invalid") in _fails(plan), cmd
        assert any(KERNEL_TOLERANCE_ONE_GPU in f.message for f in plan.failures), cmd
    assert "한 장 학습은 같은 기계에서 비트까지 같음을 약속합니다" in KERNEL_TOLERANCE_ONE_GPU
    plan = checks.precheck({**raw, **TWO, "kernel_determinism": "tolerance"}, out, command="train")
    assert not any(f.item == "params.schema" for f in plan.failures), plan.failures
    plan = checks.precheck({**raw, **TWO, "kernel_determinism": "loose"}, out, command="train")
    assert ("params.schema", "param_invalid") in _fails(plan)


def test_deterministic_choice_and_compare(tmp_path, monkeypatch):
    """결정 조건 켬 = bitwise ∧ 손잡이 꺼짐 · 점검 ⑥ 비교 run = 반대 조건(bitwise → 끔+되돌림 그대로, tolerance → 켬·되돌림 없음)."""
    _, _, _, raw = _world(tmp_path)
    bw = TrainParams.model_validate({**raw, **TWO})
    tol = TrainParams.model_validate({**raw, **TWO, "kernel_determinism": "tolerance"})
    monkeypatch.delenv(knobs.BREAK_ENV, raising=False)
    assert checks.kernel_deterministic(bw) is True
    assert checks.kernel_deterministic(tol) is False
    assert checks.determinism_compare(bw) == (False, True)  # 회차 전 3 회 run 그대로
    assert checks.determinism_compare(tol) == (True, False)
    # CP-02 손잡이 — 파라미터와 별개로 결정 조건을 켜지 않음
    monkeypatch.setenv(knobs.BREAK_ENV, "nondeterministic")
    assert checks.kernel_deterministic(bw) is False
    assert checks.kernel_deterministic(tol) is False
    assert checks.determinism_compare(bw) == (False, True)  # 손잡이 켜도 회차 전과 같음
    assert checks.determinism_compare(tol) == (False, False)


def test_determinism_cost_sides(tmp_path):
    """⑥ determinism_cost: bitwise 면 본 run 이 켬 쪽(회차 전 note 글자 그대로), tolerance 면 비교 run 이 켬 쪽 · ratio = 켬 ÷ 끔."""
    _, _, _, raw = _world(tmp_path)
    k, n = 2, 6
    main = {"step_seconds": [9.0, 2.0, 2.0, 2.0, 2.0]}  # 걸음 k+1…n (첫 원소 = 적재 몫)
    cmp_ = {"step_seconds": [9.0, 1.0, 1.0, 1.0, 1.0]}
    bw = TrainParams.model_validate(raw)
    d = PF.determinism_cost(bw, main, cmp_, k, n)
    assert (d["det_step_seconds"], d["nondet_step_seconds"], d["ratio"]) == (2.0, 1.0, 2.0)
    assert d["note"] == OLD_NOTE and d["timed_steps"] == [4, 5, 6]
    assert set(d) == {"timed_steps", "det_step_seconds", "nondet_step_seconds", "ratio", "note"}
    tol = TrainParams.model_validate({**raw, **TWO, "kernel_determinism": "tolerance"})
    d = PF.determinism_cost(tol, main, cmp_, k, n)
    assert (d["det_step_seconds"], d["nondet_step_seconds"], d["ratio"]) == (1.0, 2.0, 0.5)
    assert d["note"].startswith("본 run = 끔(kernel_determinism: tolerance), 켬 쪽이 비교 run")
    assert set(d) == {"timed_steps", "det_step_seconds", "nondet_step_seconds", "ratio", "note"}


def test_equipment_and_preflight_same(tmp_path):
    """장비 칸: 기본값이면 report 에 안 적음(회차 전 칸 그대로) · 칸 없는 점검 = bitwise · 다르면 preflight_mismatch."""
    out, b, init, raw = _world(tmp_path)
    two = {**raw, **TWO}
    tol = {**two, "kernel_determinism": "tolerance"}
    assert set(checks.equipment_of(TrainParams.model_validate(raw))) == OLD_EQUIPMENT_KEYS
    assert (
        set(
            checks.equipment_of(
                TrainParams.model_validate({**two, "kernel_determinism": "bitwise"})
            )
        )
        == OLD_EQUIPMENT_KEYS
    )
    assert checks.equipment_of(TrainParams.model_validate(tol))["kernel_determinism"] == "tolerance"
    ref_bw = C4._fake_report(out, b, init, two, mfu=0.3)  # 칸 없음 = bitwise
    ref_tol = C4._fake_report(out, b, init, tol, mfu=0.3)
    ref_bw_explicit = C4._fake_report(out, b, init, two, mfu=0.3, kernel_determinism="bitwise")

    def pf(prm, ref):
        got = _fails(checks.precheck({**prm, "preflight": ref}, out, command="train"))
        return {x for x in got if x[0].startswith("edges.preflight")}

    assert not pf(two, ref_bw)
    assert not pf(two, ref_bw_explicit)
    assert not pf(tol, ref_tol)
    mismatch = ("edges.preflight_same", "preflight_mismatch")
    assert mismatch in pf(tol, ref_bw)  # bitwise 점검으로 tolerance 학습
    assert mismatch in pf(two, ref_tol)  # tolerance 점검으로 bitwise 학습
    probs = checks.preflight_same_problems(
        out / ref_bw["path"].removeprefix("<output>/"), TrainParams.model_validate(tol)
    )
    assert probs and "kernel_determinism: 점검 'bitwise' ≠ 이 run 'tolerance'" in probs[-1], probs


# ───────────────────────────── CPU 묶음(train-hf) ─────────────────────────────


@C3.needs_hf
@pytest.mark.slow
def test_cpu_tolerance_preflight_two_ranks(tp_world):
    """순위 둘(gloo) tolerance 점검 — 끝까지 돌고 cpt.determinism ②~④ 꺼짐·① 켜짐 · report equipment·⑥ note 가 tolerance 쪽 · postcheck 통과."""
    w, out, init, b = tp_world
    root = w / "out-tol"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(out, root, symlinks=True)
    b, init = C3._in(root, b), C3._in(root, init)
    bd = C4.preflight_bundle(
        root, b, init, tag="tol", num_gpus=2, gpus=2, kernel_determinism="tolerance"
    )
    rd = w / "runs-tol"
    C3._ok(C3.run_cmd("preflight", bd, root, rd, path="fsdp_n"))
    art = root / json.loads((rd / "status.json").read_text())["report"]
    rep = json.loads((art / "report.json").read_text())
    meas = json.loads((art / "measures.json").read_text())
    det = meas["cpt.determinism"]
    assert det["cublas_workspace"] is True  # ① 그대로
    assert det["deterministic_algorithms"] is False  # ② 끔
    assert rep["equipment"]["kernel_determinism"] == "tolerance"
    d6 = meas["cpt.preflight"]["detail"]["⑥"]["determinism_cost"]
    assert (
        d6["note"].startswith("본 run = 끔")
        and d6["det_step_seconds"]
        and d6["nondet_step_seconds"]
    )
    assert checks.postcheck(art) == []


@pytest.fixture(scope="module")
# test_cpt_c4.c4_world 와 같은 세계(모듈 범위 fixture 를 다른 모듈에서 같이 쓰지 않으려고 같은 몸)
def tp_world(tmp_path_factory):
    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("tp_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = C4.make_blend_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    return w, out, init, b
