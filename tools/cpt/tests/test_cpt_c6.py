# SPDX-License-Identifier: Apache-2.0
"""cpt 구현 회차 C6 + LN 자기 시험(docs/tools/cpt.md §15.27 ⑤ · ①) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

빠른 묶음(workspace 환경, torch 없음): 공용 엔진 tr-5 사본으로 옮겨 탐(cpt 의 engines/state.py·forget.py 없음 · 시험 손잡이 칸 넘김) ·
경보 문턱 경계(하락 2.0 정확히 = 넘지 않음) · 이번 run 걸음 시간 자르기 · preflight 의 경보 평균 벤치 없는 probe 거부 ·
LoRA 타입 사전 검사(checkpoint.lora_merged·checkpoint.lora_adapter_shape — 공통 칸만 읽음)와 cpt.lora_meta.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import cpt_fx as FX  # noqa: E402
import test_cpt_c1 as C1  # noqa: E402
import test_cpt_c3 as C3  # noqa: E402
import test_cpt_c4 as C4  # noqa: E402
import test_cpt_c5 as C5  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt._vendor.pmodel_train import forget as FG  # noqa: E402, N812
from pmodel_cpt.params import TrainParams  # noqa: E402

SRC = HERE.parent / "src" / "pmodel_cpt"


def test_shared_engine_copy_tr5(monkeypatch):
    """cpt.md §15.27 ⑤ ①: cpt 쪽 두 벌(engines/state.py·forget.py)을 지우고 공용 엔진 사본 tr-5 를 씀. 시험 손잡이 둘은 칸으로 넘김."""
    assert not (SRC / "engines" / "state.py").exists() and not (SRC / "forget.py").exists()
    v = json.loads((SRC / "_vendor" / "pmodel_train" / "VENDORED.json").read_text(encoding="utf-8"))
    assert (
        v["version"] == "tr-11"
    )  # tr-10(C-delta — lora.delta_weight, cpt.md §15.48 · forget 허용값 0.02 판 기록) · tr-9(SFT-impl-A — 융합 손실 구조 목록 gemma4_unified_text, cpt.md §15.42) · tr-8(PT5-impl — 점검 ⑤b 두 겹, cpt.md §15.38) · tr-7(감사 TT4) — tr-6(병합 검사 전 층 · 분할 상태 .metadata 고정) 위에 대상 밖 텐서 = init
    from pmodel_cpt.engines import hf  # noqa: PLC0415 — torch 는 엔진 함수 안에서만

    monkeypatch.setenv("PMODEL_CPT_BREAK", "skip_optim_resume")
    ck = hf.checkpointer({"sig": "s"}, lora=None, sharded=False)
    assert ck.on and ck.ck["skip_optim_resume"] is True and ck.prefix == "cpt"
    assert (
        hf.checkpointer(None, lora=None, sharded=False).on is False
    )  # None 은 그대로(이전 판 경로)
    monkeypatch.setenv("PMODEL_CPT_BREAK", "lora_break:no_scale")
    ck = hf.checkpointer({"sig": "s"}, lora={"spec": {}, "seed": 1}, sharded=False)
    assert ck.lora["break_no_scale"] is True and ck.ck["skip_optim_resume"] is False


def test_forgetting_alarm_boundary_over():
    """③ 경보 문턱 부동소수 여유 1e-9 %p(공용 forget.over): 0.50 − 0.48 = 하락 2.0000000000000018%p 는 문턱 2.0 을 넘지 않음 · 2.01 은 넘음."""
    alarm = {**C5.FA, "ci_excludes_zero": False}
    drop = (0.50 - 0.48) * 100
    assert drop > 2.0  # 여유 없는 > 면 경보로 읽히는 경계
    assert FG.forgetting_alarmed({"tokens": 640, "drop_pp": drop}, alarm) is False
    assert FG.forgetting_alarmed({"tokens": 640, "drop_pp": 2.01}, alarm) is True


def test_run_steps_tail():
    """이번 run 걸음 시간 = 엔진 목록의 끝 (last − first + 1) 개 — 옛 엔진(걸음 1 부터)·tr-5(이번 run 첫 걸음부터) 어느 쪽이든 같은 걸음."""
    old = [float(i) for i in range(1, 21)]  # 걸음 1…20(앞 run 몫 1…10 을 이어 받은 옛 꼴)
    new = old[10:]  # 걸음 11…20(tr-5)
    assert checks.run_steps(old, 11, 20) == checks.run_steps(new, 11, 20) == new
    assert checks.run_steps(new, 12, 20) == new[1:]  # 점검 2~4 회 — 재개 첫 걸음을 뺀 k+2…n
    assert checks.run_steps(old[:20], 1, 20) == old  # 끊지 않은 run 은 그대로
    assert checks.run_steps(None, 1, 5) == [] and checks.run_steps([1.0], 3, 2) == []


def test_preflight_probe_without_alarm_avg_bench_rejected(tmp_path):
    """④(sft §13 과 같은 짜임): preflight 가 경보 평균에 드는 일반 능력 벤치가 없는 probe 를 받으면 inputs.probe_shape input_invalid — ⑤b 가 일치율만으로
    통과하지 않게. 정상 probe 는 이 거부가 없음."""
    out, b, init = C5._world(tmp_path)
    bd = C4.preflight_bundle(out, b, init)
    good = FX.make_probe(out, init, name="pf-good")
    p_ok = {**bd["params"], "probe": FX.ref(out, good)}
    got = C3._fails(checks.precheck(p_ok, out, command="preflight"))
    assert not {f for f in got if f[0] == "inputs.probe_shape"}, got
    onlylaw = FX.make_probe(
        out,
        init,
        name="pf-onlylaw",
        lines=[ln for ln in FX.probe_lines() if ln["bench"] in ("syn_law", "syn_dev")],
    )
    plan = checks.precheck(
        {**bd["params"], "probe": FX.ref(out, onlylaw)}, out, command="preflight"
    )
    assert ("inputs.probe_shape", "input_invalid") in C3._fails(plan)
    assert any("점검 ⑤b" in f.message for f in plan.failures if f.item == "inputs.probe_shape")


def _ckdir(d: Path, training: dict | None, *, adapter: bool = False) -> Path:
    d.mkdir(parents=True)
    meta = {"format": "hf"} if training is None else {"format": "hf", "training": training}
    (d / "checkpoint.json").write_text(json.dumps(meta), encoding="utf-8")
    if adapter:
        (d / "adapter").mkdir()
    return d


def test_lora_type_checks_read_common_fields(tmp_path):
    """LN: checkpoint.lora_merged·checkpoint.lora_adapter_shape 는 training 의 공통 칸만 읽음(types.toml checkpoint_hf 주석) — cpt 꼴·sft 꼴 같은 판정."""
    t = checks.lora_type_problems
    assert t(_ckdir(tmp_path / "full", None), None) == []
    assert t(_ckdir(tmp_path / "full_ad", None, adapter=True), None) == [
        "checkpoint.lora_adapter_shape: 전체 학습 산출에 adapter/ 가 있음"
    ]
    sft_full = {"kind": "sft", "method": "full", "records": "x"}
    assert t(_ckdir(tmp_path / "sft_full", sft_full), None) == []
    assert "checkpoint.lora_merged" in t(_ckdir(tmp_path / "odd", {"method": "qlora"}), None)[0]
    lo = {"r": 4, "alpha": 8.0, "targets": "all_linear", "dropout": 0.0}
    merged = {
        "method": "lora",
        "lora": {**lo, "scale": 2.0},
        "adapter_sha256": None,
        "merged_from_adapters": True,
    }
    assert t(_ckdir(tmp_path / "mg", merged), None) == []
    assert (
        "checkpoint.lora_adapter_shape"
        in t(_ckdir(tmp_path / "mg_ad", merged, adapter=True), None)[0]
    )
    no_ad = {"kind": "sft", "method": "lora", "lora": lo, "scale": 2.0, "adapter_sha256": "0" * 64}
    assert t(_ckdir(tmp_path / "no_ad", no_ad), None)[0].startswith(
        "checkpoint.lora_adapter_shape: "
    )
    bad = {"method": "lora", "lora": {"r": 4}, "adapter_sha256": "0" * 64}
    assert "checkpoint.lora_merged" in t(_ckdir(tmp_path / "bad", bad), None)[0]


def test_lora_meta_is_parameter_function(tmp_path):
    """cpt.lora_meta(도구 범위): 받은 lora 파라미터 ↔ training 칸. 전체 학습 run 의 산출에 training 칸이 있으면 거부."""
    out, b, init = C5._world(tmp_path)
    p_full = TrainParams.model_validate(C1.wsd_bundle(out, b, init)["params"])
    assert checks.lora_meta_problems(_ckdir(tmp_path / "a", None), p_full) == []
    got = checks.lora_meta_problems(_ckdir(tmp_path / "b", {"method": "full"}), p_full)
    assert got and got[0].startswith("cpt.lora_meta: ")
    lora = {"r": 4, "alpha": 32.0, "targets": "all_linear", "dropout": 0.0}
    p_lora = TrainParams.model_validate(
        {**C1.wsd_bundle(out, b, init)["params"], "training_method": "lora", "lora": lora}
    )
    want = checks.training_meta(p_lora, None, merged=True)
    assert checks.lora_meta_problems(_ckdir(tmp_path / "c", want), p_lora, merged=True) == []
    assert checks.lora_meta_problems(
        _ckdir(tmp_path / "d", {**want, "lora": {**want["lora"], "r": 8}}), p_lora, merged=True
    )
