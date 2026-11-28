# SPDX-License-Identifier: Apache-2.0
"""cpt 구현 회차 C-lora 자기 시험(docs/tools/cpt.md §15.24 — LoRA 사전학습 경로) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경, torch 없음): 대상 층 이름 규칙(디코더 층만 · 시각 탑 뺌) · 어댑터 매개변수 수(Qwen3-8B r 256 = 0.698B) · 메모리 식(계약 ⑧ 의
  25.2·10.3 GB) · 걸음 환산 식(G 의 배수로 올림) · 시작 전 검사 params.lora_fit(짝 어긋남·dropout·r 너무 큼·대상 없음) · 정체(lora 없음 = 판 3 그대로) ·
  edges.preflight_same 대조 칸 둘(전체 학습 점검으로 LoRA run → preflight_mismatch · 칸 없는 옛 점검 = full) · 점검 ⑨ 판정.
B CPU 묶음(train-hf 하위 프로세스, GPU 없음): 공용 엔진 lora 모듈 단위(B = 0 → 기반 · 기울기는 A·B 만 · 병합 동일성 · 배율 빠짐 잡음) ·
  train 전 경로(한 장·분할) — final = 병합 가중치 + adapter/ · 대상 밖 텐서 = init · fp32 첫 걸음 손실 = 전체 학습 첫 걸음 손실 · 음성 손잡이 둘 ·
  끊고 재개 = 끊지 않음(바이트) · 재개 상태 = 어댑터만 · preflight ⑨ 통과·배율 빠짐 거부 · stable → pretrain 이음 = 끊지 않은 pretrain(병합 평균 포함).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402
import test_cpt_c1 as C1  # noqa: E402
import test_cpt_c3 as C3  # noqa: E402
import test_cpt_c4 as C4  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt import preflight as PF  # noqa: E402, N812
from pmodel_cpt import schedule as SC  # noqa: E402, N812
from pmodel_cpt._vendor.pmodel_train import lora as LR  # noqa: E402, N812
from pmodel_cpt.params import TrainParams  # noqa: E402

needs_hf = C3.needs_hf
LORA = {"r": 4, "alpha": 32.0, "targets": "all_linear", "dropout": 0.0}  # 배율 8(배율 빠짐 결함이 크게 보이게)


def _lora(p: dict[str, Any], **over: Any) -> dict[str, Any]:
    p["training_method"] = "lora"
    p["lora"] = {**LORA, **over}
    return p


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────

QWEN3_8B = {"layers": 36, "hidden": 4096, "kv": 1024, "inter": 12288, "vocab": 151936}


def _qwen_shapes(layers: int, hidden: int, kv: int, inter: int) -> dict[str, list[int]]:
    out = {"model.embed_tokens.weight": [151936, hidden], "lm_head.weight": [151936, hidden]}
    for i in range(layers):
        pre = f"model.layers.{i}."
        out.update(
            {
                pre + "self_attn.q_proj.weight": [hidden, hidden],
                pre + "self_attn.k_proj.weight": [kv, hidden],
                pre + "self_attn.v_proj.weight": [kv, hidden],
                pre + "self_attn.o_proj.weight": [hidden, hidden],
                pre + "mlp.gate_proj.weight": [inter, hidden],
                pre + "mlp.up_proj.weight": [inter, hidden],
                pre + "mlp.down_proj.weight": [hidden, inter],
                pre + "input_layernorm.weight": [hidden],
            }
        )
    return out


def test_target_rule_decoder_layers_only():
    names = [
        "model.layers.0.self_attn.q_proj",
        "model.language_model.layers.3.mlp.down_proj",  # 다중모달 래퍼의 언어 모델
        "model.vision_tower.encoder.layers.0.self_attn.q_proj",  # 시각 탑 — 뺌
        "model.visual.blocks.layers.1.mlp.up_proj",
        "lm_head",
        "model.embed_tokens",
        "model.layers.0.self_attn.q_norm",
        "model.layers.2.linear_attn.in_proj_qkvz",  # 선형 주의 층(Qwen3.5) — 이름 규칙 밖
    ]
    assert [n for n in names if LR.is_target(n, "all_linear")] == names[:2]
    assert [n for n in names if LR.is_target(n, "qv")] == names[:1]
    assert not LR.is_target("model.layers.0.self_attn.k_proj", "qv")


def test_trainable_params_and_memory_match_contract():
    """계약 ⑧ 의 수(㉠): Qwen3-8B r 256 all_linear P_a = 0.698B · A100 ×8 장당 약 25.2GB(로짓 뺀 값 10.3) · H200 ×2 약 35.5GB(20.6)."""
    q = QWEN3_8B
    shapes = LR.target_shapes(_qwen_shapes(q["layers"], q["hidden"], q["kv"], q["inter"]), "all_linear")
    assert len(shapes) == 36 * 7
    pa = LR.trainable_params(shapes, 256)
    assert pa == 698_351_616
    params = 151936 * 4096 * 2 + 36 * 193_000_000  # 뿌리 1.245B + 층 0.193B × 36(계약 표의 어림)
    kw = dict(
        params=params,
        vocab=151936,
        hidden=4096,
        layers=36,
        seq_len=8192,
        micro_batch=1,
        activation_checkpointing=True,
        tie_embeddings=False,
        bf16=True,
        lora={"params": pa, "targets": len(shapes), "r": 256},
    )
    a100 = checks.memory_estimate_bytes(num_gpus=8, **kw) / 1e9
    h200 = checks.memory_estimate_bytes(num_gpus=2, **kw) / 1e9
    logits = 8192 * 151936 * 12 / 1e9
    near = lambda a, b: abs(a - b) < 0.15  # noqa: E731 — 계약 수는 「약」(매개변수 수가 어림 — 뿌리·층 값)
    assert near(a100, 25.2) and near(a100 - logits, 10.3), a100
    assert near(h200, 35.5) and near(h200 - logits, 20.6), h200
    # 전체 학습 식은 그대로(lora 없음)
    full = checks.memory_estimate_bytes(num_gpus=8, **{**kw, "lora": None}) / 1e9
    assert near(full, 44.7), full


def test_step_conversion_rounds_to_gpus():
    """계약 ③ 의 예(㉠): L_p 2,048 → B* 4 시퀀스 → H200 ×2 = 4, A100 ×8 = 8(환산 비 2) · L_p 4,096 → 8(두 장비 같음)."""
    assert SC.lora_step_conversion(2048, 8192, 2)["grad_accum"] == 4
    a = SC.lora_step_conversion(2048, 8192, 8)
    assert a["grad_accum"] == 8 and a["ratio"] == 2.0 and a["step_tokens"] == 65536
    assert SC.lora_step_conversion(4096, 8192, 2)["grad_accum"] == 8
    assert SC.lora_step_conversion(4096, 8192, 8)["grad_accum"] == 8


def _tiny_shapes() -> dict[str, list[int]]:
    return _qwen_shapes(1, 32, 16, 64)


def _pf(plan) -> set[tuple[str, str]]:
    return {(f.item, f.error) for f in plan.failures if f.item.startswith(("params.", "edges.preflight"))}


def test_precheck_lora_fit(tmp_path, monkeypatch):
    out = tmp_path / "o"
    b, init = C1._phased_world(out)
    monkeypatch.setattr(LR, "safetensors_shapes", lambda d: _tiny_shapes())
    base = C1.wsd_bundle(out, b, init)["params"]
    ok = checks.precheck(_lora(dict(base)), out)
    assert not _pf(ok), ok.failures
    assert ok.lora_params == 4 * 7 * 0 + LR.trainable_params(LR.target_shapes(_tiny_shapes(), "all_linear"), 4)
    cases = [
        ({**base, "training_method": "lora"}, ("params.lora_fit", "param_invalid")),  # lora 없음
        ({**base, "lora": dict(LORA)}, ("params.lora_fit", "param_invalid")),  # full 인데 lora
        (_lora(dict(base), dropout=0.1), ("params.lora_fit", "param_value_not_implemented")),
        (_lora(dict(base), r=17), ("params.lora_fit", "param_invalid")),  # min 차원 16
    ]
    for prm, want in cases:
        got = _pf(checks.precheck(prm, out))
        assert want in got, (prm.get("lora"), got)
    monkeypatch.setattr(LR, "safetensors_shapes", lambda d: {"model.embed_tokens.weight": [258, 32]})
    got = _pf(checks.precheck(_lora(dict(base)), out))
    assert ("params.lora_fit", "param_value_not_implemented") in got


def test_identity_without_lora_unchanged(tmp_path):
    out = tmp_path / "o"
    b, init = C1._phased_world(out)
    p = C1.wsd_bundle(out, b, init)["params"]
    a = checks.params_for_identity(TrainParams.model_validate(p))
    assert "lora" not in a and a["training_method"] == "full"
    lp = checks.params_for_identity(TrainParams.model_validate(_lora(dict(p))))
    assert lp["lora"] == LORA and lp["training_method"] == "lora"


def test_preflight_same_lora_fields(tmp_path, monkeypatch):
    out = tmp_path / "o"
    b, init = C4._blend_world(out)
    monkeypatch.setattr(LR, "safetensors_shapes", lambda d: _tiny_shapes())
    tr = C1.wsd_bundle(out, b, init)["params"]
    full_ref = C4._fake_report(out, b, init, tr, mfu=0.3)
    lora_tr = _lora(dict(tr))
    got = _pf(checks.precheck({**lora_tr, "preflight": full_ref}, out, command="train"))
    assert ("edges.preflight_same", "preflight_mismatch") in got  # 전체 학습 점검으로 LoRA run
    lora_ref = C4._fake_report(out, b, init, lora_tr, mfu=0.3)
    assert not _pf(checks.precheck({**lora_tr, "preflight": lora_ref}, out, command="train"))
    other = C4._fake_report(out, b, init, _lora(dict(tr), r=8), mfu=0.3)
    got = _pf(checks.precheck({**lora_tr, "preflight": other}, out, command="train"))
    assert ("edges.preflight_same", "preflight_mismatch") in got  # 다른 어댑터 모양
    # 칸 없는 옛 점검(C-lora 전) = 전체 학습으로 읽음
    eq = checks.equipment_of(TrainParams.model_validate(tr))
    old = {k: v for k, v in eq.items() if k not in ("training_method", "lora")}
    rep = {"inputs": {"train": FX.ref(out, b)["content_id"], "init": FX.ref(out, init)["content_id"]}, "equipment": old}
    art = FX.commit(
        out,
        tool="cpt",
        name="clora-old-pf",
        type_="cpt_preflight",
        params={"old": True},
        write=lambda d: (d / "report.json").write_text(json.dumps(rep)),
        parents=[],
    )
    assert not _pf(checks.precheck({**tr, "preflight": FX.ref(out, art)}, out, command="train"))
    assert ("edges.preflight_same", "preflight_mismatch") in _pf(
        checks.precheck({**lora_tr, "preflight": FX.ref(out, art)}, out, command="train")
    )


def test_judge_check9():
    d = C4._detail_ok()
    v, _ = PF.judge(d)
    assert "⑨" not in v  # 전체 학습 점검의 checks 열쇠는 그대로
    ok9 = {"loss_adapter": 5.0, "loss_merged": 5.001, "rel_diff": 2e-4, "tolerance": 2e-3}
    v, _ = PF.judge({**d, "⑨": ok9})
    assert v["⑨"] == "pass" and list(v)[-1] == "⑨"
    v, why = PF.judge({**d, "⑨": {**ok9, "rel_diff": 2.1e-3}})
    assert v["⑨"] == "fail" and "alpha ÷ r" in why["⑨"]
    v, _ = PF.judge({**d, "⑨": {**ok9, "rel_diff": None}})
    assert v["⑨"] == "fail"  # 재지 못함 = 통과 아님


# ───────────────────────────── B. CPU 묶음 ─────────────────────────────


def _hf(*args: str, cwd: Path) -> dict[str, Any]:
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", str(HERE / "clora_probe.py"), *args],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src"), "CUDA_VISIBLE_DEVICES": "", "OMP_NUM_THREADS": "2"},
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-4000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@needs_hf
def test_lora_module_unit(tmp_path):
    res = _hf("module", str(tmp_path), cwd=tmp_path)
    assert res["targets"] == 14 and res["rng_untouched"] and res["b0_equal"], res
    assert res["a_deterministic"] and res["a_seed_differs"] and res["grads_only_ab"] and res["grad_count"] == 28
    assert res["merge_rel"] < 1e-4 and res["shape_ok"] and res["merged_ok"], res
    assert res["noscale_caught"] and res["wrong_r_caught"] and res["p_a"][0] == res["p_a"][1]
    assert res["outside_caught"], res  # tr-7(감사 TT4) — 대상 밖 텐서(임베딩) 오염을 잡고 대상 층 줄은 내지 않음


@pytest.fixture(scope="module")
def lw(tmp_path_factory):
    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("clora_cpu")
    out = w / "output"
    out.mkdir()
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = C1.make_phased_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    return w, out, init, b


def _root(w: Path, out: Path, tag: str) -> Path:
    root = w / f"out-{tag}"
    if not root.exists():
        shutil.copytree(out, root, symlinks=True)
    return root


def _train_bundle(root: Path, b: Path, init: Path, tag: str, *, lora: bool = True, **over: Any) -> dict[str, Any]:
    bd = C1.wsd_bundle(root, b, init, floor="hundredth", names={"final": f"cl-{tag}", "trace": f"cl-{tag}-trace"})
    if lora:
        _lora(bd["params"])
    bd["params"].update(over)
    return bd


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _trace(root: Path, st: dict[str, Any]) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (root / st["trace"] / "trace.jsonl").read_text().splitlines()]


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("path", ["single", "fsdp"])
def test_cpu_lora_train(lw, path):
    w, out, init, b = lw
    root = _root(w, out, f"tr-{path}")
    bb, ii = C3._in(root, b), C3._in(root, init)
    rd = w / f"runs-tr-{path}"
    C3._ok(C3.run_cmd("train", _train_bundle(root, bb, ii, f"tr{path[0]}"), root, rd, path=path))
    st = C3._status(rd)
    fin = root / st["final"]
    meta = json.loads((fin / "checkpoint.json").read_text())
    tr = meta["training"]
    assert tr["method"] == "lora" and tr["lora"]["scale"] == 8.0
    assert tr["adapter_sha256"] == _sha(fin / "adapter" / "adapter_model.safetensors")
    cfg = json.loads((fin / "adapter" / "adapter_config.json").read_text())
    assert cfg["peft_type"] == "LORA" and cfg["r"] == 4 and cfg["lora_alpha"] == 32.0
    meas = json.loads((fin / "measures.json").read_text())
    ml = meas["cpt.lora"]
    # r 4 × (in + out): q 32+32 · k 32+16 · v 32+16 · o 32+32 · gate 32+64 · up 32+64 · down 64+32 = 4 × 512
    assert ml["trainable_params"] == 2048
    assert ml["target_layers"] == 7 and 0 < ml["trainable_share"] < 1
    nt = _hf("nontarget", str(fin / "model"), str(ii / "model"), "all_linear", cwd=w)
    assert nt["bad"] == [] and nt["changed"] == 7, nt  # 대상 밖 = init 그대로 · 대상 층은 병합으로 바뀜
    # 단독 재검사(cli postcheck — torch 필요라 train-hf)
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", "-m", "pmodel_cpt", "postcheck", str(fin)],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout[-3000:]


@needs_hf
@pytest.mark.slow
def test_cpu_lora_first_loss_equals_full_fp32(lw):
    """B = 0 → 첫 걸음 손실 = 기반 손실: fp32(동결 기반도 fp32)면 전체 학습 첫 걸음 손실과 바이트 같음. 둘째 걸음부터는 갈림(학습 대상이 다름)."""
    w, out, init, b = lw
    root = _root(w, out, "fp32")
    bb, ii = C3._in(root, b), C3._in(root, init)
    sts = []
    for tag, lora in (("lf", True), ("ff", False)):
        bd = _train_bundle(root, bb, ii, tag, lora=lora, limit=3)
        bd["params"]["schedule"]["dtype"] = "fp32"
        rd = w / f"runs-fp32-{tag}"
        C3._ok(C3.run_cmd("train", bd, root, rd, path="single"))
        sts.append(_trace(root, json.loads((rd / "status.sample.json").read_text())))
    lo, fu = sts
    assert lo[0]["loss"] == fu[0]["loss"], (lo[0], fu[0])
    assert lo[1]["loss"] != fu[1]["loss"]


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize(("knob", "word"), [("lora_break:no_scale", "checkpoint.lora_merged"), ("lora_break:adapter_sha", "checkpoint.lora_adapter_shape")])  # 회차 LN — 타입 사전 이름
def test_cpu_lora_negative_knobs(lw, knob, word):
    w, out, init, b = lw
    root = _root(w, out, "neg")
    bb, ii = C3._in(root, b), C3._in(root, init)
    tag = knob.split(":")[1].replace("_", "")
    rd = w / f"runs-neg-{tag}"
    r = C3.run_cmd("train", _train_bundle(root, bb, ii, f"n{tag}", limit=4), root, rd, path="single", env={"PMODEL_CPT_BREAK": knob})
    assert r.returncode == 1, r.stderr[-3000:]
    st = json.loads((rd / "status.sample.json").read_text())
    assert st["error_type"] == "postcheck_failed" and word in st["message"], st["message"][:2000]


@needs_hf
@pytest.mark.slow
def test_cpu_lora_kill_resume_equals_uninterrupted(lw):
    """재개 상태 = 어댑터 A·B 만(fp32) · 끊고 이음 = 끊지 않음(한 장 바이트 같음 — final 병합 가중치·어댑터·trace)."""
    w, out, init, b = lw
    ra = _root(w, out, "kr-a")
    rb = _root(w, out, "kr-b")
    res = []
    for root, kill in ((ra, None), (rb, 4)):
        bb, ii = C3._in(root, b), C3._in(root, init)
        bd = _train_bundle(root, bb, ii, "kr", resume_every_tokens=64)
        rd = w / f"runs-kr-{'b' if kill else 'a'}"
        if kill:
            r = C3.run_cmd("train", bd, root, rd, path="single", env={"PMODEL_CPT_BREAK": f"kill_after_state:{kill}"})
            assert r.returncode != 0
            states = sorted((root / "_partial").glob("*/state/step-*/model.pt"))
            assert states, "재개 상태 없음"
            sk = _hf("state-keys", str(states[-1]), cwd=w)
            assert sk["keys"] and all(LR.is_lora_key(k) for k in sk["keys"]) and sk["dtypes"] == ["torch.float32"], sk
        C3._ok(C3.run_cmd("train", bd, root, rd, path="single"))
        st = C3._status(rd)
        res.append((root, st))
    (r1, s1), (r2, s2) = res
    f1, f2 = r1 / s1["final"], r2 / s2["final"]
    assert C3._weights(f1 / "model") == C3._weights(f2 / "model")
    assert _sha(f1 / "adapter" / "adapter_model.safetensors") == _sha(f2 / "adapter" / "adapter_model.safetensors")
    assert _sha(r1 / s1["trace"] / "trace.jsonl") == _sha(r2 / s2["trace"] / "trace.jsonl")
    assert json.loads((r2 / s2["trace"] / "logs" / "resume.json").read_text())["restarted_at_step"] == 4


@needs_hf
@pytest.mark.slow
def test_cpu_lora_preflight_check9(lw):
    w, out, init, b = lw
    root = w / "out-pf"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(out, root, symlinks=True)
    ii = C3._in(root, init)
    line, sep = C1._init_line_sep(ii)
    bb = C4.make_blend_binidx(
        root, eos=sep, line=line, main=C1._docs(11, 120, eos=sep, mean_len=12), anneal=C1._docs(12, 30, eos=sep, mean_len=12), name="clpf"
    )
    bd = C4.preflight_bundle(root, bb, ii, tag="clpf")
    _lora(bd["params"])
    rd = w / "runs-pf"
    C3._ok(C3.run_cmd("preflight", bd, root, rd, path="single"))
    art = root / C3._status(rd)["report"]
    rep = json.loads((art / "report.json").read_text())
    meas = json.loads((art / "measures.json").read_text())
    assert rep["checks"]["⑨"] == "pass" and rep["checks"]["①"] == "pass" and rep["checks"]["④"] == "pass", meas["cpt.preflight"]["why"]
    d9 = meas["cpt.preflight"]["detail"]["⑨"]
    assert d9["rel_diff"] < 2e-3 and d9["sequences"] >= 1
    assert rep["equipment"]["training_method"] == "lora" and rep["equipment"]["lora"] == LORA
    assert "LoRA 근사" in meas["cpt.throughput"]["mfu_rule"] and meas["cpt.lora"]["trainable_params"] > 0
    assert meas["cpt.preflight"]["detail"]["①"]["rel_diff"] < 2e-3
    # 배율을 뺀 병합 → ⑨ 실패(산출 없음)
    bd2 = C4.preflight_bundle(root, bb, ii, tag="clpf-bad")
    _lora(bd2["params"])
    r = C3.run_cmd("preflight", bd2, root, w / "runs-pf-bad", path="single", env={"PMODEL_CPT_BREAK": "lora_break:no_scale"})
    assert r.returncode == 2, (r.stderr[-3000:], r.stdout[-2000:])
    items = {f["item"] for f in json.loads((w / "runs-pf-bad" / "status.json").read_text())["failures"]}
    assert {"preflight.⑨", "preflight.⑤a"} <= items, items  # ⑨ 병합 동일성 · ⑤a 내보낸 지점의 checkpoint.lora_merged 둘 다


def _lora_ctrl(root: Path, b: Path, init: Path, refs: list[list[float]], gpus: int = 1) -> dict[str, Any]:
    """LoRA run 의 제어 입력 대역 — 점검 report.json(같은 자료·init·장비 쪽 칸 — training_method·lora 포함) · 망각 문항(init 으로 잰 기준 점수)."""
    prm = C1.wsd_bundle(root, b, init, floor=None)["params"]
    eq = checks.equipment_of(TrainParams.model_validate({**_lora(prm), "num_gpus": gpus, "gpus": gpus}))
    rep = {"inputs": {"train": FX.ref(root, b)["content_id"], "init": FX.ref(root, init)["content_id"]}, "equipment": eq}
    pf = FX.commit(
        root,
        tool="cpt",
        name=f"cl-preflight-g{gpus}",
        type_="cpt_preflight",
        params={"k": "clpf", "gpus": gpus},
        write=lambda d: (d / "report.json").write_text(json.dumps(rep)),
        parents=[],
    )
    pr = FX.make_probe(root, init, name=f"cl-probe-g{gpus}", refs=refs)
    return {"preflight": FX.ref(root, pf), "probe": FX.ref(root, pr)}


@pytest.fixture(scope="module")
def lora_chain(lw):
    w, out, init, b = lw
    refs = FX.model_refs(init, FX.probe_lines(), dtype="fp32", tmp=w / "probe-ref")  # eval 기준 점수와 같은 fp32(점검 ⑤b (ⅰ))
    res = {}
    for path in ("single", "fsdp"):
        root = w / f"out-chain-{path}"
        shutil.rmtree(root, ignore_errors=True)
        shutil.copytree(out, root, symlinks=True)
        bb, ii = C3._in(root, b), C3._in(root, init)
        ctrl = _lora_ctrl(root, bb, ii, refs)
        runs = w / f"runs-chain-{path}"
        out_s = {}
        for cmd, tag, extra in (("pretrain", "a", {}), ("stable", "b", {})):
            bd = C3.series_bundle(root, bb, ii, cmd, f"l{tag}", ctrl)
            _lora(bd["params"])
            bd["params"].update(extra)
            C3._ok(C3.run_cmd(cmd, bd, root, runs / tag, path=path))
            out_s[tag] = C3._status(runs / tag)
        bd = C3.series_bundle(root, bb, ii, "pretrain", "lc", ctrl, resume_from=FX.ref(root, root / out_s["b"]["train_state"]))
        _lora(bd["params"])
        C3._ok(C3.run_cmd("pretrain", bd, root, runs / "c", path=path))
        out_s["c"] = C3._status(runs / "c")
        res[path] = (root, out_s)
    return res


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("path", ["single", "fsdp"])
def test_cpu_lora_stable_then_pretrain_equals_uninterrupted(lora_chain, path):
    """LoRA stable 의 상태(어댑터만)에서 이은 pretrain = 끊지 않은 pretrain — final·merged·지점(병합 가중치·어댑터) 바이트 같음.
    merged = 병합 가중치의 평균(checkpoint.json training.merged_from_adapters) · state.json training_method = lora · 단독 재검사 통과."""
    root, s = lora_chain[path]
    sa, sb, sc = s["a"], s["b"], s["c"]
    assert C3._weights(root / sa["final"] / "model") == C3._weights(root / sc["final"] / "model")
    assert C3._weights(root / sa["merged"] / "model") == C3._weights(root / sc["merged"] / "model")
    ad = lambda st, rel: _sha(root / st[rel] / "adapter" / "adapter_model.safetensors")  # noqa: E731
    assert ad(sa, "final") == ad(sc, "final")
    ser = lambda st: json.loads((root / st["points"] / "series.json").read_text())["points"]  # noqa: E731
    assert ser(sb) + ser(sc) == ser(sa)
    for pt in ser(sa):
        src = sb if pt["step"] < ser(sc)[0]["step"] else sc
        da = root / sa["points"] / "points" / str(pt["tokens_seen"])
        dc = root / src["points"] / "points" / str(pt["tokens_seen"])
        assert C3._weights(da / "model") == C3._weights(dc / "model"), pt
        assert _sha(da / "adapter" / "adapter_model.safetensors") == _sha(dc / "adapter" / "adapter_model.safetensors")
        assert json.loads((da / "checkpoint.json").read_text())["training"]["method"] == "lora"
    mm = json.loads((root / sa["merged"] / "checkpoint.json").read_text())["training"]
    assert mm["merged_from_adapters"] is True and mm["adapter_sha256"] is None
    assert not (root / sa["merged"] / "adapter").exists()
    stj = json.loads((root / sb["train_state"] / "state.json").read_text())
    assert stj["training_method"] == "lora" and stj["lora"] == LORA
    if path == "fsdp":  # 분할 상태(DCP)의 모델 몫 = 어댑터 A·B 만(묶인 lm_head 같은 동결 기반 없음 — 데이터 검증 지적)
        dk = _hf("dcp-keys", str(root / sb["train_state"] / "state"), cwd=root)["model_keys"]
        assert dk and all(LR.is_lora_key(k[len("model."):]) for k in dk), dk
    dj = json.loads((root / sa["trace"] / "measures.json").read_text())
    assert dj["cpt.lora"]["trainable_params"] == 2048
    assert dj["cpt.forgetting_watch"]["baseline"]["probe_vs_eval"]["pass"]  # B = 0 → ⑤b 가 init 기준 점수와 맞음
    for st in (sa, sb, sc):
        for role, rel in st.items():
            if role not in checks.ROLES:
                continue
            r = subprocess.run(
                [str(KF.TRAIN_PY), "-P", "-m", "pmodel_cpt", "postcheck", str(root / rel)],
                env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
                capture_output=True,
                text=True,
                check=False,
            )
            assert r.returncode == 0, (role, r.stdout[-3000:])


def test_weight_decay_lora_zero_full_unchanged():
    """D2-0611 · cpt.md §15.24 ④ — LoRA 어댑터 감쇠 0, 전체 학습은 OPT_V1 0.1 그대로."""
    from pmodel_cpt.engines import hf as H  # noqa: PLC0415

    assert H.OPT_V1["weight_decay"] == 0.1
    assert H.weight_decay_for(None) == 0.1
    assert H.weight_decay_for(object()) == 0.0


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize("path", ["single", "fsdp"])
def test_cpu_lora_state_optimizer_weight_decay_zero(lora_chain, path):
    """LoRA stable 재개 상태의 옵티마이저 param_groups weight_decay = 0(한 장 optim.pt · 분할 DCP 모두 — D2-0611)."""
    root, s = lora_chain[path]
    wd = _hf("opt-wd", str(root / s["b"]["train_state"] / "state"), cwd=root)["weight_decay"]
    assert wd and all(v == 0.0 for v in wd), wd


@needs_hf
@pytest.mark.slow
def test_cpu_lora_two_ranks_kill_resume(lw):
    """분할 순위 둘(gloo) — LoRA 학습·재개(DCP 어댑터만, ignore_frozen_params)·내보내기가 돌고 끊고 이은 손실 곡선 = 끊지 않음(허용오차)."""
    w, out, init, b = lw
    over = {"num_gpus": 2, "gpus": 2, "resume_every_tokens": 64}
    res = []
    for tag, kill in (("a", None), ("b", 4)):
        root = _root(w, out, f"g2-{tag}")
        bb, ii = C3._in(root, b), C3._in(root, init)
        bd = _train_bundle(root, bb, ii, "g2", **over)
        rd = w / f"runs-g2-{tag}"
        if kill:
            r = C3.run_cmd("train", bd, root, rd, path="fsdp_n", env={"PMODEL_CPT_BREAK": f"kill_after_state:{kill}"})
            assert r.returncode != 0
        C3._ok(C3.run_cmd("train", bd, root, rd, path="fsdp_n"))
        res.append((root, C3._status(rd)))
    (ra, sa), (rb, sb) = res
    la = [x["loss"] for x in _trace(ra, sa)]
    lb = [x["loss"] for x in _trace(rb, sb)]
    assert len(la) == len(lb) and all(abs(x - y) <= 1e-5 * max(1.0, abs(x)) for x, y in zip(la, lb, strict=True))
    assert json.loads((rb / sb["trace"] / "logs" / "resume.json").read_text())["restarted_at_step"] == 4
    fin = rb / sb["final"]
    assert json.loads((fin / "checkpoint.json").read_text())["training"]["method"] == "lora"
