# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 점검 번호(①…⑨) 글자
"""sft 구현 회차 S3 자기 시험(docs/tools/sft.md §6.2 LoRA · §10 ⑥ · §11 ⑧ · §13 params.lora_fit) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경 — torch 없음): 짝 검사 · LoRA 메모리·디스크 식 · 공용 엔진 사본(lora 모듈 = cpt 사본과 같은 본문 — 다시 짓지 않음, 판 tr-4).
B 모듈 단위(train-hf 하위 프로세스): B = 0 로짓 바이트 같음 · 전역 난수 안 씀 · 기울기는 어댑터만 · 병합 손실 = 어댑터 손실 · 배율 빠진 병합 다름.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): LoRA train 산출(병합 가중치 + adapter/ · 대상 밖 텐서 = init 바이트 · 단독 재검사) ·
  손실 가림·패킹·순서가 전체 학습 경로와 같음 · 끊고 재개 = 끊지 않음(바이트 — 재개 상태는 어댑터만) · 음성 대조(배율 빠진 병합 · 어댑터 sha) ·
  preflight ⑧ 통과·배율 빠짐 → ⑧ 실패 · 승인 점검 대조(LoRA 점검 통과 · 전체 학습 점검 거부) · 시작 전 거부 · 분할 2 순위(한 장과 허용오차 · 끊고 재개).
"""

from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import checks  # noqa: E402
from pmodel_sft._vendor.pmodel_train import lora as LR  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)
LORA = {"r": 8, "alpha": 32.0, "targets": "all_linear", "dropout": 0.0}
LORA_OVER = {"training_method": "lora", "lora": LORA, "lr": 1e-2}
NAMES = {"final": "lo-final", "trace": "lo-trace"}


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def _params(**over) -> SftParams:
    ref = {
        "ref": "art://x/y@t",
        "content_id": "merkle:sha256:" + "0" * 64,
        "path": "<output>/x/y/z",
    }
    d = {
        "records": ref,
        "init": ref,
        "lr": 1e-4,
        "epochs": 1,
        "records_per_step": 16,
        "schedule": {"warmup_share": 0.03, "decay": "linear", "floor_share": 0.0},
        "seq_len": 8192,
        "seed": 0,
        "gpu_memory_gb": 80,
    }
    d.update(over)
    return SftParams.model_validate(d)


def test_lora_pair_problem():
    assert checks.lora_pair_problem(_params()) is None
    assert checks.lora_pair_problem(_params(training_method="lora", lora=LORA)) is None
    assert "있어야" in (checks.lora_pair_problem(_params(training_method="lora")) or "")
    assert checks.lora_pair_problem(_params(lora=LORA)) is not None


def test_full_identity_unchanged_by_lora_fields():
    """전체 학습 파라미터의 정체 칸은 S1 그대로(training_method full · lora null — 새 칸 없음)."""
    d = checks.params_for_identity(_params())
    assert d["training_method"] == "full" and d["lora"] is None
    assert checks.training_lora_meta(_params(), "x") == {}
    lm = checks.training_lora_meta(_params(training_method="lora", lora=LORA), "abc")
    assert lm == {"lora": LORA, "scale": 4.0, "adapter_sha256": "abc"}


def test_lora_memory_and_disk_formula():
    """LoRA 메모리 식(cpt §15.24 ⑧ — 공용 엔진 lora.memory_bytes): 8B 모양 · r 256 all_linear · seq_len 8192 — 한 장이 전체 학습보다 훨씬 작고 2장이면 더 작음."""
    shapes = {}
    for i in range(36):
        for leaf, (o, n) in {
            "q_proj": (4096, 4096),
            "k_proj": (1024, 4096),
            "v_proj": (1024, 4096),
            "o_proj": (4096, 4096),
        }.items():
            shapes[f"model.layers.{i}.self_attn.{leaf}"] = (o, n)
        for leaf, (o, n) in {
            "gate_proj": (12288, 4096),
            "up_proj": (12288, 4096),
            "down_proj": (4096, 12288),
        }.items():
            shapes[f"model.layers.{i}.mlp.{leaf}"] = (o, n)
    pa = LR.trainable_params(shapes, 256)
    kw = {
        "params": 8_190_735_360,
        "vocab": 151936,
        "hidden": 4096,
        "layers": 36,
        "seq_len": 8192,
        "activation_checkpointing": True,
        "tie_embeddings": False,
        "fused_loss": True,
    }
    full1 = checks.memory_estimate_bytes(num_gpus=1, **kw)
    lo = {"params": pa, "targets": len(shapes), "r": 256}
    l1 = checks.memory_estimate_bytes(num_gpus=1, lora=lo, **kw)
    l2 = checks.memory_estimate_bytes(num_gpus=2, lora=lo, **kw)
    assert pa == 698_351_616  # P_a = Σ r × (in + out) — cpt C-lora 시험의 0.698B 와 같은 모양
    assert l1 < full1 / 4 and l2 < l1
    # 디스크: LoRA 는 (P + P_a) × 2 + P_a × 16 × 2(재개 둘) — 전체 학습은 P × 2 + P × 32
    assert checks.disk_need_bytes(10, 2, "train", 5) == 24 + 64
    assert checks.disk_need_bytes(10, None, "train", 5) == 20 + 320
    assert checks.disk_need_bytes(10, 2, "preflight", None) == 24 + 32


def test_lora_module_is_the_shared_copy():
    """LoRA 모듈은 다시 짓지 않음(D2-0611) — sft 사본(tr-4)의 lora.py 본문 = cpt 사본(tr-3)의 lora.py 본문 = 정본."""
    body = lambda p: p.read_text(encoding="utf-8").split("\n", 2)[2]  # noqa: E731 — 머리 두 줄(사본 표지) 뺌
    sft = HERE.parent / "src" / "pmodel_sft" / "_vendor" / "pmodel_train" / "lora.py"
    cpt = HERE.parents[1] / "cpt" / "src" / "pmodel_cpt" / "_vendor" / "pmodel_train" / "lora.py"
    canon = HERE.parents[2] / "packages" / "pmodel-train" / "src" / "pmodel_train" / "lora.py"
    assert body(sft) == body(cpt) == canon.read_text(encoding="utf-8")
    v = json.loads(
        (
            HERE.parent / "src" / "pmodel_sft" / "_vendor" / "pmodel_train" / "VENDORED.json"
        ).read_text(encoding="utf-8")
    )
    assert (
        v["version"] == "tr-11"  # tr-10(C-delta) · tr-9(SFT-impl-A — cpt.md §15.42) · tr-8(PT5-impl — 점검 ⑨ 두 겹)
    )  # 〔tr-7 — 감사 TT4〕 공용 엔진 tr-7(tr-6 의 병합 검사 대상 층 전부 · 분할 상태 .metadata 고정 + 대상 밖 텐서 = init) — lora.py 는 정본과 같은 바이트(위)


# ───────────────────────────── 보조 ─────────────────────────────


def _st_tensors(model_dir: Path) -> dict[str, bytes]:
    """safetensors 파일들의 텐서 이름 → 원시 바이트(torch 없이 — 머리 JSON 의 data_offsets)."""
    out: dict[str, bytes] = {}
    for f in sorted(model_dir.glob("*.safetensors")):
        raw = f.read_bytes()
        (n,) = struct.unpack("<Q", raw[:8])
        head = json.loads(raw[8 : 8 + n])
        for k, v in head.items():
            if k == "__metadata__":
                continue
            a, b = v["data_offsets"]
            out[k] = raw[8 + n + a : 8 + n + b]
    return out


def _sha_tree(d: Path) -> dict[str, str]:
    return {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


def _rows(tr: Path) -> list[dict]:
    return [json.loads(x) for x in (tr / "trace.jsonl").read_text(encoding="utf-8").splitlines()]


def _arts(out: Path, names=NAMES) -> tuple[Path, Path]:
    fin = next((out / "sft" / names["final"]).glob("[0-9a-f]*"))
    tr = next((out / "sft" / names["trace"]).glob("[0-9a-f]*"))
    return fin, tr


def _env_py() -> dict[str, str]:
    return {
        **os.environ,
        "PYTHONPATH": str(HERE.parent / "src"),
        "HF_HUB_OFFLINE": "1",
        "CUDA_VISIBLE_DEVICES": "",
        "OMP_NUM_THREADS": "2",
    }


# ───────────────────────────── B. 모듈 단위 ─────────────────────────────


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_s3")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    return {"base": base}


@needs_assets
def test_lora_unit_properties(world):
    r = subprocess.run(
        [str(FX.TRAIN_PY), str(HERE / "lora_unit.py"), str(world["base"] / "m0")],
        capture_output=True,
        text=True,
        env=_env_py(),
        timeout=600,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    d = json.loads(r.stdout.strip().splitlines()[-1])
    assert d["same_logits"] is True  # B = 0 — 첫 걸음 전 모델 = 출발 모델(같은 bf16 동결 기반)
    assert d["rng_untouched"] is True  # A 초기값은 따로 흐름(데이터·드롭아웃 난수 불변)
    assert d["only_lora_grads"] is True and d["n_grads"] == 2 * 14  # 층 2 × 대상 7 × {A, B}
    assert d["frozen_dtypes"] == ["torch.bfloat16"] and d["lora_dtypes"] == ["torch.float32"]
    assert d["merge_rel"] < 1e-3 and d["no_scale_rel"] > 10 * max(d["merge_rel"], 1e-6), d


# ───────────────────────────── C. CPU 종단 ─────────────────────────────


def _inputs(world, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    recs = FX.make_records(out, FX.default_records(40))
    init = FX.make_ckpt(
        out,
        name="base-init",
        model_src=world["base"] / "m0",
        tok_src=FX.BASE_SNAP,
        declaration=FX.BASE_DECL,
        params_n=2_500_000,
    )
    cs = FX.make_ckpt(
        out,
        name="inst-src",
        model_src=world["base"] / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    return recs, init, cs


@pytest.fixture(scope="module")
def lora_base(world):
    out = world["base"] / "lref" / "out"
    recs, init, cs = _inputs(world, out)
    r = FX.run_cli(
        out,
        world["base"] / "lref" / "run",
        FX.bundle(out, recs, init, cs, names=NAMES, **LORA_OVER),
    )
    assert r.returncode == 0, r.stderr[-4000:]
    fin, tr = _arts(out)
    return {"out": out, "fin": fin, "tr": tr, "inputs": (recs, init, cs)}


@pytest.mark.slow
@needs_assets
def test_lora_train_outputs(lora_base):
    fin, tr = lora_base["fin"], lora_base["tr"]
    init = lora_base["inputs"][1]
    meta = json.loads((fin / "checkpoint.json").read_text(encoding="utf-8"))
    t = meta["training"]
    sha = hashlib.sha256((fin / "adapter" / LR.ADAPTER_WEIGHTS).read_bytes()).hexdigest()
    assert t["method"] == "lora" and t["lora"] == LORA and t["scale"] == 4.0
    assert t["adapter_sha256"] == sha
    cfg = json.loads((fin / "adapter" / LR.ADAPTER_CONFIG).read_text(encoding="utf-8"))
    assert cfg["r"] == 8 and cfg["lora_alpha"] == 32.0 and cfg["peft_type"] == "LORA"
    assert (
        cfg["base_model_name_or_path"]
        == json.loads((init / "manifest.json").read_text(encoding="utf-8"))["content_id"]
    )
    # 병합 가중치: 대상 밖 텐서 = init 바이트 그대로 · 대상 14 텐서는 바뀜
    a, b = _st_tensors(fin / "model"), _st_tensors(init / "model")
    assert set(a) == set(b)
    tgt = {k for k in a if LR.is_target(k[: -len(".weight")], "all_linear")}
    assert len(tgt) == 14
    assert all(a[k] == b[k] for k in a if k not in tgt)
    assert all(a[k] != b[k] for k in tgt)
    ad = _st_tensors(fin / "adapter")
    assert len(ad) == 28 and all(k.startswith(LR.PEFT_PREFIX) for k in ad)
    ms = json.loads((fin / "measures.json").read_text(encoding="utf-8"))
    assert (
        ms["sft.lora"]
        == {  # 〔판 4 — S4b〕 cpt.lora 와 같은 여덟 칸(scale = alpha ÷ r · target_layers = 대상 선형 층 수)
            **LORA,
            "scale": 32.0 / 8,
            "target_layers": 14,
            "trainable_params": 4096,
            "trainable_share": 4096 / 2_500_000,
        }
    )
    for art in (fin, tr):  # 단독 재검사
        r = subprocess.run(
            [str(FX.TRAIN_PY), "-m", "pmodel_sft", "postcheck", str(art)],
            capture_output=True,
            text=True,
            env=_env_py(),
            timeout=600,
            check=False,
        )
        assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


@pytest.mark.slow
@needs_assets
def test_lora_masking_packing_order_same_as_full(world, lora_base):
    """손실 가림·패킹·데이터 순서는 학습 방식과 무관(sft.md §6.2 ② — 같은 토큰 캐시·같은 걸음 계획): 전체 학습 run 과 trace 의 걸음별 기록·토큰·손실 토큰·lr 이 같고
    data_order.json 바이트 같음. 첫 걸음 손실 = 출발(B = 0) — 전체 학습(fp32 주 가중치)과 bf16 동결 기반 차이만큼 근사(상대 2e-3)."""
    out = lora_base["out"]
    recs, init, cs = lora_base["inputs"]
    names = {"final": "full-final", "trace": "full-trace"}
    over = {k: v for k, v in LORA_OVER.items() if k not in ("training_method", "lora")}
    r = FX.run_cli(
        out,
        world["base"] / "lref" / "run_full",
        FX.bundle(out, recs, init, cs, names=names, **over),
    )
    assert r.returncode == 0, r.stderr[-3000:]
    _ff, ftr = _arts(out, names)
    a, b = _rows(lora_base["tr"]), _rows(ftr)
    keys = ("step", "epoch", "records", "tokens", "loss_tokens", "lr")
    assert [{k: x[k] for k in keys} for x in a] == [{k: x[k] for k in keys} for x in b]
    assert (lora_base["tr"] / "data_order.json").read_bytes() == (
        ftr / "data_order.json"
    ).read_bytes()
    assert a[0]["loss"] == pytest.approx(b[0]["loss"], rel=2e-3)
    ma = json.loads((lora_base["fin"] / "measures.json").read_text(encoding="utf-8"))
    mb = json.loads((_ff / "measures.json").read_text(encoding="utf-8"))
    for k in ("sft.records", "sft.tokens", "sft.tokens.boundary_straddle", "sft.steps"):
        assert ma[k] == mb[k], k
    assert mb["sft.lora"] is None


@pytest.mark.slow
@needs_assets
def test_lora_kill_and_resume_equals_uninterrupted(world, lora_base):
    out = world["base"] / "lkill" / "out"
    recs, init, cs = _inputs(world, out)
    b = FX.bundle(out, recs, init, cs, names=NAMES, resume_every_steps=3, **LORA_OVER)
    r = FX.run_cli(
        out, world["base"] / "lkill" / "run", b, env={"PMODEL_SFT_BREAK": "kill_after_state:9"}
    )
    assert r.returncode != 0 and not (out / "sft" / "lo-final").exists()
    states = sorted((out / "_partial").glob("*/state/step-*"))
    assert [p.name for p in states] == ["step-000000006", "step-000000009"]
    # 재개 상태 = 어댑터 A·B(fp32)만 — 기반 가중치는 저장하지 않음
    probe = (
        "import json,sys,torch;sd=torch.load(sys.argv[1],map_location='cpu',weights_only=True);"
        "print(json.dumps({'keys':sorted(sd),'dtypes':sorted({str(v.dtype) for v in sd.values()})}))"
    )
    pr = subprocess.run(
        [str(FX.TRAIN_PY), "-I", "-c", probe, str(states[-1] / "model.pt")],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert pr.returncode == 0, pr.stderr[-2000:]
    st = json.loads(pr.stdout)
    assert len(st["keys"]) == 28 and all(LR.is_lora_key(k) for k in st["keys"])
    assert st["dtypes"] == ["torch.float32"]
    r2 = FX.run_cli(out, world["base"] / "lkill" / "run2", b)
    assert r2.returncode == 0, r2.stderr[-3000:]
    fin, tr = _arts(out)
    assert _sha_tree(fin / "model") == _sha_tree(lora_base["fin"] / "model")
    assert _sha_tree(fin / "adapter") == _sha_tree(lora_base["fin"] / "adapter")
    assert (tr / "trace.jsonl").read_bytes() == (lora_base["tr"] / "trace.jsonl").read_bytes()
    assert fin.name == lora_base["fin"].name  # resume_every_steps 는 cache_ignore — 같은 content_id


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize("knob", ["lora_break:no_scale", "lora_break:adapter_sha"])
def test_lora_export_negative_controls(world, knob):
    out = world["base"] / f"lneg-{knob.split(':')[1]}" / "out"
    recs, init, cs = _inputs(world, out)
    run = out.parent / "run"
    r = FX.run_cli(
        out,
        run,
        FX.bundle(out, recs, init, cs, names=NAMES, **LORA_OVER),
        env={"PMODEL_SFT_BREAK": knob},
    )
    assert r.returncode == 1, r.stderr[-2000:]
    st = FX.status(run)
    # 회차 LN — 타입 사전 이름(no_scale = 병합 가중치 다시 셈 · adapter_sha = 어댑터 sha 맞대기 · 파라미터 맞대기 sft.lora_meta)
    word = "checkpoint.lora_merged" if knob.endswith("no_scale") else "checkpoint.lora_adapter_shape"
    assert st["error_type"] == "postcheck_failed" and word in st["message"], st
    if knob.endswith("adapter_sha"):
        assert "sft.lora_meta" in st["message"], st
    assert not (out / "sft" / "lo-final").exists()


def _pf(out: Path) -> Path:
    return next((out / "sft" / "lo-pf").glob("[0-9a-f]*"))


@pytest.mark.slow
@needs_assets
def test_lora_preflight_merge_identity_and_edges(world, lora_base):
    out = lora_base["out"]
    recs, init, cs = lora_base["inputs"]
    b = FX.bundle(
        out, recs, init, cs, names={"report": "lo-pf"}, gpu_peak_tflops=100.0, **LORA_OVER
    )
    r = FX.run_cli(out, world["base"] / "lref" / "run_pf", b, cmd="preflight")
    assert r.returncode == 0, r.stderr[-3000:]
    pf = _pf(out)
    rep = json.loads((pf / "report.json").read_text(encoding="utf-8"))
    ms = json.loads((pf / "measures.json").read_text(encoding="utf-8"))
    assert (
        rep["checks"]["⑧"] == "pass"
        and rep["checks"]["②"] == "pass"
        and rep["checks"]["⑤"] == "pass"
    )
    c8 = ms["sft.preflight"]["detail"]["⑧"]
    assert c8["applicable"] is True and c8["rel_diff"] < 1e-4 and c8["records"] == 4
    assert "LoRA 근사" in ms["sft.preflight"]["detail"]["⑦"]["mfu_rule"]
    assert rep["equipment"]["training_method"] == "lora" and rep["equipment"]["lora"] == LORA
    assert ms["sft.lora"]["trainable_params"] == 4096
    # 승인 점검 대조 — 같은 설정 LoRA train 은 통과, 전체 학습 train 에 이 점검 → preflight_mismatch
    pref = FX.ref(out, pf)
    ok = FX.run_cli(
        out,
        world["base"] / "lref" / "pc_ok",
        FX.bundle(out, recs, init, cs, names=NAMES, preflight=pref, **LORA_OVER),
        extra=["--precheck-only"],
    )
    assert ok.returncode == 0, ok.stderr[-2000:]
    over = {k: v for k, v in LORA_OVER.items() if k not in ("training_method", "lora")}
    run_bad = world["base"] / "lref" / "pc_bad"
    bad = FX.run_cli(
        out,
        run_bad,
        FX.bundle(out, recs, init, cs, names=NAMES, preflight=pref, **over),
        extra=["--precheck-only"],
    )
    doc = json.loads((run_bad / "precheck.json").read_text(encoding="utf-8"))
    assert bad.returncode == 2 and "preflight_mismatch" in [f["error"] for f in doc["failures"]]
    # 단독 재검사
    pc = subprocess.run(
        [str(FX.TRAIN_PY), "-m", "pmodel_sft", "postcheck", str(pf)],
        capture_output=True,
        text=True,
        env=_env_py(),
        timeout=600,
        check=False,
    )
    assert pc.returncode == 0, pc.stdout[-2000:] + pc.stderr[-2000:]


@pytest.mark.slow
@needs_assets
def test_lora_preflight_no_scale_fails_c8(world):
    out = world["base"] / "lpfneg" / "out"
    recs, init, cs = _inputs(world, out)
    run = out.parent / "run"
    b = FX.bundle(
        out, recs, init, cs, names={"report": "lo-pf"}, gpu_peak_tflops=100.0, **LORA_OVER
    )
    r = FX.run_cli(out, run, b, cmd="preflight", env={"PMODEL_SFT_BREAK": "lora_break:no_scale"})
    assert r.returncode == 2, r.stderr[-2000:]
    items = [f["item"] for f in FX.status(run)["failures"]]
    assert "preflight.⑧" in items and "preflight.⑥" in items, items
    assert not (out / "sft" / "lo-pf").exists()


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    ("tag", "over", "error"),
    [
        ("no_lora", {"training_method": "lora"}, "param_invalid"),
        ("lora_on_full", {"lora": LORA}, "param_invalid"),
        ("r_too_big", {"training_method": "lora", "lora": {**LORA, "r": 9}}, "param_invalid"),
    ],
)
def test_lora_precheck_rejections(world, tag, over, error):
    out = world["base"] / f"lpc-{tag}" / "out"
    recs, init, cs = _inputs(world, out)
    run = out.parent / "run"
    r = FX.run_cli(out, run, FX.bundle(out, recs, init, cs, **over), extra=["--precheck-only"])
    doc = json.loads((run / "precheck.json").read_text(encoding="utf-8"))
    assert r.returncode == 2
    hits = [(f["item"], f["error"]) for f in doc["failures"]]
    assert ("params.lora_fit", error) in hits, hits


@pytest.mark.slow
@needs_assets
def test_lora_two_rank_sharded(world, lora_base):
    """분할 2 순위(CPU gloo · FSDP2 — 동결 bf16 기반 + 어댑터 fp32 한 묶음): 한 장과 손실 곡선 허용오차 · 끊고 재개(DCP 어댑터만) = 끊지 않은 분할 run 허용오차."""
    env2 = {"PMODEL_SFT_TEST_GPUS": "2"}
    out = world["base"] / "lfsdp" / "out"
    recs, init, cs = _inputs(world, out)
    r = FX.run_cli(
        out,
        out.parent / "run",
        FX.bundle(out, recs, init, cs, names=NAMES, num_gpus=2, **LORA_OVER),
        env=env2,
    )
    assert r.returncode == 0, r.stderr[-4000:]
    fin, tr = _arts(out)
    a, b = _rows(tr), _rows(lora_base["tr"])
    assert [x["loss_tokens"] for x in a] == [x["loss_tokens"] for x in b]
    for x, y in zip(a, b, strict=True):
        assert x["loss"] == pytest.approx(y["loss"], rel=2e-3)
    out2 = world["base"] / "lfsdp2" / "out"
    recs, init, cs = _inputs(world, out2)
    b2 = FX.bundle(out2, recs, init, cs, names=NAMES, num_gpus=2, resume_every_steps=3, **LORA_OVER)
    k = FX.run_cli(
        out2, out2.parent / "run", b2, env={**env2, "PMODEL_SFT_BREAK": "kill_after_state:9"}
    )
    assert k.returncode != 0
    st = sorted((out2 / "_partial").glob("*/state/step-*"))
    assert st and st[-1].name == "step-000000009"
    r2 = FX.run_cli(out2, out2.parent / "run2", b2, env=env2)
    assert r2.returncode == 0, r2.stderr[-4000:]
    _fin2, tr2 = _arts(out2)
    c = _rows(tr2)
    assert (
        json.loads((tr2 / "logs" / "resume.json").read_text(encoding="utf-8"))["restarted_at_step"]
        == 9
    )
    for x, y in zip(c, a, strict=True):
        assert x["loss"] == pytest.approx(y["loss"], rel=2e-3)
