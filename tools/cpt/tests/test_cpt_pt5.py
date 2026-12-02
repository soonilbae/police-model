# SPDX-License-Identifier: Apache-2.0
"""PT5-impl 자기 시험(docs/tools/cpt.md §15.38 — 점검 ⑤b 두 겹 · 공용 엔진 tr-8) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(torch 없음): (ⅱ) 판정 — 간격 작은 줄만 뒤집힘 = 통과 · 간격 큰 줄 뒤집힘 허용 넘음 = 거부 · 일치율 0.85 = 거부 · 두 겹 판정이 기록한 수에서
  다시 나옴(사후 검사 judge — train_path 없으면 통과 아님) · 두 문구가 다름 · eval 채점 꼴(probe.json.batch.dtype·device) 모르는 값 = input_invalid ·
  묶음 번호(batch_chunk)와 순위 몫(묶음 통째) · 학습 run 의 (ⅰ) 건너뜀 규칙(같은 probe = 건너뜀 / 점검에 칸 없음 · 다른 probe · (ⅰ) 실패 = 함).
B CPU 하위 프로세스(train-hf): 머리 fp32 채점 = 독립 fp32 계산 · eval 동형 채점 = 같은 꼴의 묶음 채점과 비트 같음 · 결정 조건 · TF32 · 난수 되돌림.
C CPU 묶음(slow): 받은 점검이 같은 probe 로 (ⅰ) 을 통과했으면 stable 이 건너뜀(measure status skipped · from_preflight) / 다른 probe 면 함.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parents[1] / "eval" / "src"))

import cpt_fx as FX  # noqa: E402
import test_cpt_c3 as C3  # noqa: E402
import test_cpt_c5 as C5  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt import preflight as PF  # noqa: E402, N812
from pmodel_cpt._vendor.pmodel_train import forget as FG  # noqa: E402, N812
from pmodel_cpt._vendor.pmodel_train import probescore as PS  # noqa: E402, N812
from pmodel_cpt.cli import preflight_eval_skip, score_dtype_of  # noqa: E402
from test_cpt_c5 import c5_world  # noqa: E402, F401 — 묶음 C 가 같은 세계를 씀

needs_hf = C3.needs_hf
DRIVER = HERE / "pt5_driver.py"


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def _ref(meta, seed: int = 1):
    """기준 점수 — 줄마다 보기 넷, 정답 0. 간격(1·2 위 차)이 큰 줄(2.0)과 작은 줄(0.05)이 섞임."""
    rng = random.Random(seed)
    out = []
    for i, _m in enumerate(meta):
        gap = 2.0 if i % 3 == 0 else 0.05
        top = rng.uniform(-2, -1)
        out.append([top, top - gap, top - gap - 0.5, top - gap - 1.0])
    return out


def _flip(lps, idx):
    out = [list(v) for v in lps]
    for i in idx:
        out[i][1] = out[i][0] + 0.01  # 2 위가 1 위를 넘음
    return out


def test_train_path_small_gap_flips_pass_big_gap_and_low_agree_reject():
    meta, bm = C5._meta(C5.BENCH4)
    ref = _ref(meta)
    small = [i for i in range(len(meta)) if i % 3 != 0]
    big = [i for i in range(len(meta)) if i % 3 == 0]
    fw = [i for i in small if meta[i][1] == "forgetting_watch"][
        :15
    ]  # 180 줄의 8.3% — 일치 0.917 ≥ 0.90
    ok = FG.check_5b_train(meta, _flip(ref, fw), ref, bm, dtype="bf16 · 머리 fp32")
    assert ok["pass"] and FG.check_5b_train_pass(ok), ok
    assert ok["by_part"]["forgetting_watch"]["flips"] == 15
    assert ok["by_part"]["forgetting_watch"]["flips_big_gap"] == 0
    assert ok["by_part"]["forgetting_watch"]["right_to_wrong"] == 15  # 기준은 정답(0)
    # (ⅰ) 은 같은 수로 거부(일치 0.917 < 0.99) — 두 겹이 다른 문턱
    assert not FG.check_5b_pass(FG.check_5b(meta, _flip(ref, fw), ref, bm))
    # 간격 큰 줄 셋은 허용 · 넷이면 거부 — 〔2026-12-02 cpt.md §15.43 (가)〕 허용 max(1, 2%) = 180 줄 × 2% = 3.6 줄(옛 0.1% 때는 하나 허용 · 둘 거부)
    fw_big = [i for i in big if meta[i][1] == "forgetting_watch"]
    one = FG.check_5b_train(meta, _flip(ref, fw_big[:3]), ref, bm, dtype="x")
    two = FG.check_5b_train(meta, _flip(ref, fw_big[:4]), ref, bm, dtype="x")
    assert one["pass"] and not two["pass"] and "기준 간격" in two["problems"][0], two
    assert not FG.check_5b_train_pass(two)
    # 일치율 0.85 → 거부(간격 작은 줄만이어도)
    low = [i for i in small if meta[i][1] == "domain_watch"][:9]  # 60 줄의 15%
    r = FG.check_5b_train(meta, _flip(ref, low), ref, bm, dtype="x")
    assert r["by_part"]["domain_watch"]["agree_share"] == pytest.approx(0.85)
    assert not r["pass"] and "학습 경로 일치율" in r["problems"][0], r


def test_two_layer_judge_from_recorded_numbers_and_messages():
    meta, bm = C5._meta(C5.BENCH4)
    ref = _ref(meta)
    ev = FG.check_5b(meta, ref, ref, bm)
    tp = FG.check_5b_train(meta, ref, ref, bm, dtype="bf16 · 머리 fp32")
    both = {**ev, "status": "run", "dtype": "float32", "train_path": tp}
    assert FG.check_5b_both_pass(both)
    # 없음 ≠ 통과: train_path 가 없으면 두 겹 판정은 통과가 아님
    assert not FG.check_5b_both_pass({k: v for k, v in both.items() if k != "train_path"})
    big = [i for i in range(len(meta)) if i % 3 == 0][:5]
    bad_tp = FG.check_5b_train(meta, _flip(ref, big), ref, bm, dtype="bf16 · 머리 fp32")
    m2 = FG.check_5b_messages({**both, "train_path": bad_tp})
    assert m2.startswith("(ⅱ)") and "기준 간격이 큰 줄" in m2 and "도구 결함" in m2, m2
    bad_ev = FG.check_5b(meta, _flip(ref, big), ref, bm)
    m1 = FG.check_5b_messages({**bad_ev, "dtype": "float32", "train_path": tp})
    assert (
        m1.startswith("(ⅰ)") and "eval 과 같은 자료형(float32)" in m1 and "배치 구성 · 자료형" in m1
    ), m1
    # 출발 점검 사후 검사(judge)가 두 겹을 기록한 수에서 다시 냄
    detail = {"⑤b": {**both, "status": "run"}}
    assert PF.judge(detail)[0]["⑤b"] == "pass"
    v, why = PF.judge({"⑤b": {**both, "status": "run", "train_path": bad_tp}})
    assert v["⑤b"] == "fail" and "(ⅱ)" in why["⑤b"]
    tp_rec = json.loads(json.dumps(bad_tp))
    tp_rec["problems"] = []  # 기록한 문구를 지워도 수에서 다시 냄
    tp_rec["pass"] = True
    assert PF.judge({"⑤b": {**both, "status": "run", "train_path": tp_rec}})[0]["⑤b"] == "fail"
    assert PF.judge({"⑤b": {**both, "status": "run", "train_path": None}})[0]["⑤b"] == "fail"


def test_eval_form_of_and_score_dtype_names():
    good = {"batch": dict(FX.PROBE_BATCH)}
    assert FG.eval_form_of(good) == ({"dtype": "float32", "device": "single"}, [])
    f, p = FG.eval_form_of({"batch": {**FX.PROBE_BATCH, "dtype": "bfloat16"}})
    assert f is None and "batch.dtype" in p[0]
    f, p = FG.eval_form_of({"batch": {**FX.PROBE_BATCH, "device": "multi"}})
    assert f is None and "batch.device" in p[0]
    assert score_dtype_of("bf16") == "bf16 · 머리 fp32" and score_dtype_of("fp32") == "fp32"


def test_precheck_rejects_unknown_eval_form(tmp_path):
    out, b, init = C5._world(tmp_path)
    ok = C5._series_ok(out, b, init)
    pr = FX.make_probe(out, init, name="bf16-probe", batch={**FX.PROBE_BATCH, "dtype": "bfloat16"})
    got = C5._pf(checks.precheck({**ok, "probe": FX.ref(out, pr)}, out, command="stable"))
    assert ("inputs.probe_shape", "input_invalid") in got


def test_batch_chunk_and_rank_share_keep_chunks_whole():
    lines = FX.probe_lines()
    bp = FG.build_batches(lines, rows_per_batch=4, chunk_lines=20)
    assert len(bp["batch_chunk"]) == len(bp["batches"])
    n_chunks = -(-len(lines) // 20)
    assert sorted(set(bp["batch_chunk"])) == list(range(n_chunks))
    for world in (1, 2, 3):
        shares = [PS.chunk_batches(bp, r, world) for r in range(world)]
        flat = sorted(tuple(b) for s in shares for b in s)
        assert flat == sorted(tuple(b) for b in bp["batches"])  # 모든 배치를 정확히 한 번
        owner = {}
        for r, s in enumerate(shares):
            for b in s:
                owner.setdefault(bp["batch_chunk"][bp["batches"].index(b)], set()).add(r)
        assert all(len(v) == 1 for v in owner.values())  # 묶음 하나는 한 순위가 통째로
    with pytest.raises(RuntimeError, match="batch_chunk"):
        PS.chunk_batches({k: v for k, v in bp.items() if k != "batch_chunk"}, 0, 2)


def _skip_plan(tmp_path: Path, pv: dict | None, *, probe: str = "P", preflight: bool = True):
    d = tmp_path / "pf"
    d.mkdir(exist_ok=True)
    rep = {"measures": {"cpt.preflight": {"probe_vs_eval": pv}}} if pv is not None else {}
    (d / "report.json").write_text(json.dumps(rep), encoding="utf-8")
    params = SimpleNamespace(
        probe=SimpleNamespace(content_id=probe),
        preflight=SimpleNamespace(content_id="PF") if preflight else None,
    )
    return SimpleNamespace(params=params, control_dirs={"preflight": d} if preflight else {})


def test_training_run_eval_skip_rule(tmp_path):
    meta, bm = C5._meta(C5.BENCH4)
    ref = _ref(meta)
    ev = FG.check_5b(meta, ref, ref, bm)
    pv = {**ev, "status": "run", "probe": "P", "dtype": "float32"}
    got = preflight_eval_skip(_skip_plan(tmp_path, pv))
    assert got is not None and got["from_preflight"] == "PF" and got["check"]["probe"] == "P"
    assert preflight_eval_skip(_skip_plan(tmp_path, pv, probe="Q")) is None  # 다른 probe
    assert preflight_eval_skip(_skip_plan(tmp_path, None)) is None  # 점검이 probe 없이 돎(칸 없음)
    assert preflight_eval_skip(_skip_plan(tmp_path, {**pv, "status": "skipped"})) is None
    bad = FG.check_5b(meta, _flip(ref, list(range(0, len(meta), 3))), ref, bm)
    assert preflight_eval_skip(_skip_plan(tmp_path, {**bad, "status": "run", "probe": "P"})) is None
    assert preflight_eval_skip(_skip_plan(tmp_path, pv, preflight=False)) is None


# ───────────────────────────── B. CPU 하위 프로세스 ─────────────────────────────


def _drive(args: dict) -> dict:
    r = subprocess.run(
        [str(C3.KF.TRAIN_PY), str(DRIVER), json.dumps(args)],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join([str(HERE), str(HERE.parent / "src")]),
            "CUDA_VISIBLE_DEVICES": "",
            "OMP_NUM_THREADS": "2",
        },
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-4000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@needs_hf
def test_head_fp32_equals_independent_fp32_head(tmp_path):
    res = _drive({"mode": "head", "dir": str(tmp_path / "h")})
    assert res["fp32_head_vs_indep"] < 1e-5, (
        res
    )  # fp32 가중치 — 머리 fp32 = 모델 정의(소프트캡 포함)
    # bf16 몸통 + fp32 머리 = 같은 배치 모양의 몸통 위에서 따로 셈한 fp32 머리(자리 계산 · 자르기 · 소프트캡 독립)
    assert res["bf16_head32_vs_indep_batched"] < 1e-5, res
    # 음성 대조 — 머리를 그대로(bf16 로짓) 두면 fp32 머리 독립 계산과 멀어짐(소프트캡 3 의 bf16 간격)
    assert res["bf16_head16_vs_indep_batched"] > 1e-3, res
    assert res["weight_dtype_after"] == "torch.bfloat16", res  # 채점이 모델 가중치를 바꾸지 않음


@needs_hf
def test_eval_form_bitwise_and_restores_state(tmp_path):
    res = _drive({"mode": "evalform", "dir": str(tmp_path / "e")})
    assert res["bit_equal"] and res["maxdiff"] == 0.0, res
    assert res["det_restored"] and res["tf32_restored"] and res["rng_restored"], res
    assert res["partition_complete"] and res["chunk_whole_per_rank"] and res["chunks"] >= 3, res
    assert "모름" in res["unknown_dtype"], res


# ───────────────────────────── C. CPU 묶음 ─────────────────────────────


def _preflight_with_pv(out: Path, b: Path, init: Path, probe_ref: dict, name: str) -> Path:
    """C3._ctrl 의 점검 대역 + measures.cpt.preflight.probe_vs_eval((ⅰ) 통과 · 이 probe)."""
    from pmodel_cpt.params import TrainParams  # noqa: PLC0415

    eq = checks.equipment_of(
        TrainParams.model_validate(
            {**C3.C1.wsd_bundle(out, b, init, floor=None)["params"], "num_gpus": 1, "gpus": 1}
        )
    )
    pv = {
        "agree_share": 1.0,
        "avg_diff_pp": 0.0,
        "domain_diff_pp": 0.0,
        "ties": 0,
        "lines": 1,
        "by_part": {
            "forgetting_watch": {"lines": 1, "agree_share": 1.0},
            "domain_watch": {"lines": 1, "agree_share": 1.0},
        },
        "pass": True,
        "problems": [],
        "dtype": "float32",
        "probe": probe_ref["content_id"],
        "status": "run",
    }
    rep = {
        "inputs": {
            "train": FX.ref(out, b)["content_id"],
            "init": FX.ref(out, init)["content_id"],
        },
        "equipment": eq,
        "measures": {"cpt.preflight": {"probe_vs_eval": pv}},
    }
    return FX.commit(
        out,
        tool="cpt",
        name=name,
        type_="cpt_preflight",
        params={"k": name},
        write=lambda d: (d / "report.json").write_text(json.dumps(rep)),
        parents=[],
    )


@needs_hf
@pytest.mark.slow
def test_stable_skips_eval_form_when_preflight_passed_same_probe(c5_world):  # noqa: F811 — 가져온 고정물
    w, out, init, b, ctrl, bad, *_ = c5_world
    root = C5._root(w, "pt5-skip")
    bb, ii = C3._in(root, b), C3._in(root, init)
    c = C5._ctrl_in(root, ctrl)
    pf = _preflight_with_pv(root, bb, ii, c["probe"], "pt5-pf")
    c["preflight"] = FX.ref(root, pf)
    far = 10**9
    bd = C3.series_bundle(
        root, bb, ii, "stable", "pt5s", c, forgetting_alarm={**C5.FA, "after_tokens": far}
    )
    rd = w / "runs-pt5-skip"
    C3._ok(C3.run_cmd("stable", bd, root, rd))
    st = C5._status(rd)
    m = C5._measures(root, st)
    pv = m["cpt.forgetting_watch"]["baseline"]["probe_vs_eval"]
    assert pv["status"] == "skipped" and pv["from_preflight"] == c["preflight"]["content_id"], pv
    assert pv["train_path"]["pass"] and pv["train_path"]["dtype"] == "bf16 · 머리 fp32", pv
    assert m["cpt.forgetting_watch"]["score_dtype"] == "bf16 · 머리 fp32"
    assert m["cpt.domain_watch"]["score_dtype"] == "bf16 · 머리 fp32"
    log = json.loads((root / st["trace"] / "logs" / "watch.json").read_text())
    assert log["baseline"]["eval"]["status"] == "skipped", log
    # 다른 probe(같은 init 의 나쁜 기준 점수)면 건너뛰지 않음 — (ⅰ) 을 0 지점에서 해 거부
    c2 = dict(c)
    c2["probe"] = FX.ref(root, root / bad["path"].replace("<output>/", ""))
    bd2 = C3.series_bundle(root, bb, ii, "stable", "pt5b", c2)
    rd2 = w / "runs-pt5-skip-bad"
    r2 = C3.run_cmd("stable", bd2, root, rd2)
    assert r2.returncode == 2, r2.stderr[-3000:]
    st2 = C5._status(rd2)
    assert st2["error_type"] == "preflight_check_failed" and "(ⅰ)" in st2["message"], st2
