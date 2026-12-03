# SPDX-License-Identifier: Apache-2.0
"""cpt 명령 graft 자기 시험(docs/tools/cpt.md §15.44 — R2 지식 이식 탐침) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경, torch 없음): 학습 명령 정체 골든(params_hash · resolved_config sha256 — HEAD 코드로 잰 값 그대로) · 명령별 필수 파라미터
  (graft 는 adapter·init 만 · 학습 명령은 전과 같이 필수 · 학습 명령에 adapter → params.command_fit) · tool.toml 배선 · 토큰 id 표 대조 · 대상 층 · 모양 대조
  (가짜 safetensors 머리) · checkpoint.json 칸.
B CPU 묶음(train-hf 하위 프로세스, GPU 없음): tiny init 둘(같은 구조 · 다른 시드) + 한쪽에서 학습한 LoRA final → 다른 init 에 graft —
  병합본 = merge_weight(같은 함수 — 비트 같음) · 독립 셈과 bf16 한 칸 안 · 대상 밖 = init · 복사 파일 바이트 · measure · 단독 재검사 ·
  두 번 = 같은 content_id · 샤드 쓴 뒤 죽였다 다시 = 같은 content_id · 음성(같은 init · 전체 학습 final · 어휘 다름 · 모양 다름 · 학습 파라미터 · 손잡이 둘).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tomllib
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
from pmodel_cpt import checks, graft  # noqa: E402
from pmodel_cpt._vendor import manifest as M  # noqa: E402, N812
from pmodel_cpt._vendor.pmodel_train import lora as LR  # noqa: E402, N812
from pmodel_cpt.params import TrainParams  # noqa: E402

TOOL_TOML = HERE.parent / "tool.toml"
REF = {
    "ref": "art://x/y@approved",
    "content_id": "merkle:sha256:" + "a" * 64,
    "path": "<output>/x/y/aaaaaaaaaaaa",
}
REF2 = {**REF, "content_id": "merkle:sha256:" + "b" * 64, "path": "<output>/x/z/bbbbbbbbbbbb"}
FULL = {
    "train": REF,
    "init": REF2,
    "engine": "hf",
    "schedule": {
        "budget_tokens": 40000,
        "seq_len": 64,
        "micro_batch": 4,
        "grad_accum": 1,
        "lr_peak": 3e-3,
        "warmup_steps": 5,
        "decay": "linear_to_zero",
        "seed": 0,
        "dtype": "bf16",
    },
    "training_method": "full",
    "gpus": 1,
    "gpu_memory_gb": 80,
    "limit": None,
}
LORA_P = {
    **FULL,
    "schedule": {
        "budget_tokens": None,
        "seq_len": 16,
        "micro_batch": 2,
        "grad_accum": 1,
        "warmup_share": 0.01,
        "warmup_min_steps": 2,
        "decay": "wsd",
        "seed": 0,
        "dtype": "bf16",
    },
    "lr_peak": 3e-3,
    "decay_floor": "hundredth",
    "training_method": "lora",
    "lora": {"r": 4, "alpha": 32.0, "targets": "all_linear", "dropout": 0.0},
    "gpus": 8,
    "num_gpus": 2,
}
#: 학습 명령 정체 골든 — HEAD(0604311) 코드로 잰 값(work 스크립트 ident.py · 이 회차 전과 후 같음). 바뀌면 끝난 학습 산출의 실행 열쇠·content_id 가 갈림
IDENTITY_GOLDEN = {
    "full-train": [
        "sha256:5386acc3d365b56f92cb97ff1e9487414cac9c8f1317677c458d894f29fcd6a9",
        "sha256:5d86e1f7bbc4b3098531b8e1ca593687d1678187ea3a7347e62d46aa7353b900",
    ],
    "full-pretrain": [
        "sha256:5386acc3d365b56f92cb97ff1e9487414cac9c8f1317677c458d894f29fcd6a9",
        "sha256:1c124362c4bca78eb20613ef749d2a54deed012ccff9fada44e9f3faba5ef6b6",
    ],
    "lora-train": [
        "sha256:bed3269c73e5116c214425794447b8313c022946231af6d51a619ce211373b2b",
        "sha256:e143b8d0f11af81c2d40c0a35e8cacb568404d96208f39106ad5dccbde67fdbc",
    ],
    "lora-pretrain": [
        "sha256:bed3269c73e5116c214425794447b8313c022946231af6d51a619ce211373b2b",
        "sha256:011afe4d1eb6023c1245c2b111b7962c974fb8c1ede9784026f28623b5969767",
    ],
}


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_training_identity_golden():
    got = {}
    for name, raw in (("full", FULL), ("lora", LORA_P)):
        p = TrainParams.model_validate(raw)
        for cmd in ("train", "pretrain"):
            body = checks.resolved_body(p, "final", cmd)
            got[f"{name}-{cmd}"] = [
                M.params_hash(body["params"]),
                M.resolved_config_sha256(body=body),
            ]
    assert got == IDENTITY_GOLDEN


def test_command_required_params():
    TrainParams.model_validate({"adapter": REF, "init": REF2}, context={"command": "graft"})
    with pytest.raises(ValueError, match="graft 는 학습 파라미터"):
        TrainParams.model_validate(
            {"adapter": REF, "init": REF2, "gpus": 1}, context={"command": "graft"}
        )
    for k in ("train", "schedule", "training_method", "gpus", "gpu_memory_gb"):
        raw = {kk: v for kk, v in FULL.items() if kk != k}
        with pytest.raises(ValueError, match="학습 파라미터가 필요"):
            TrainParams.model_validate(raw)  # 문맥 없음 = 학습 명령(전과 같은 거부)
        with pytest.raises(ValueError):
            TrainParams.model_validate({**FULL, k: None}, context={"command": "train"})
    p = TrainParams.model_validate({**FULL, "adapter": REF})
    assert any("adapter" in m for m in checks.command_fit_problems(p, "train"))


def test_precheck_graft_rejects_training_params(tmp_path):
    plan = checks.precheck(
        {"adapter": REF, "init": REF2, "schedule": FULL["schedule"]}, tmp_path, command="graft"
    )
    assert [f.item for f in plan.failures] == ["params.schema"]
    plan = checks.precheck({"init": REF2}, tmp_path, command="graft")
    # 〔§15.48 ② — 이 절이 §15.44 를 이김〕 꼴을 못 가르는 입력 집합(아무것도 없음)은 graft_input_invalid(전에는 param_invalid)
    assert {(f.item, f.error) for f in plan.failures} == {
        ("params.command_fit", "graft_input_invalid")
    }
    plan = checks.precheck(
        {"adapter": REF, "init": REF2, "lora": LORA_P["lora"]}, tmp_path, command="graft"
    )
    assert {(f.item, f.error) for f in plan.failures} == {("params.command_fit", "param_invalid")}


def test_tool_toml_wiring():
    doc = tomllib.loads(TOOL_TOML.read_text(encoding="utf-8"))
    assert "graft" in doc["tool"]["commands"]
    cons = {c["role"]: c for c in doc["consumes"]}
    assert cons["adapter"]["type"] == "checkpoint_native" and cons["adapter"]["commands"] == [
        "graft"
    ]
    assert "graft" not in cons["train"]["commands"] and "commands" not in cons["init"]
    fin = next(p for p in doc["produces"] if p["role"] == "final")
    assert "graft" in fin["commands"] and "cpt.graft_carry" in fin["postcheck"]
    par = {x["role"]: x for x in fin["parents"]}
    assert (
        par["train"].get("optional")
        and par["adapter"].get("optional")
        and not par["init"].get("optional")
    )
    for item in ("inputs.adapter_present", "edges.graft_fit", "edges.graft_other_init"):
        assert item in doc["precheck"]["items"]
    assert "cpt.graft" in doc["measures"]["names"] and "cpt.graft" not in checks.MEASURES
    assert checks.GRAFT_MEASURES[-1] == "cpt.graft"


def _tok(
    vocab: dict[str, int], added: list[tuple[int, str]], merges: list[list[str]], pp: Any = None
) -> dict[str, Any]:
    return {
        "model": {"type": "BPE", "vocab": vocab, "merges": merges},
        "added_tokens": [{"id": i, "content": c} for i, c in added],
        "post_processor": pp,
    }


def test_tokenizer_compare(tmp_path):
    a = _tok(
        {"a": 0, "b": 1, "ab": 2},
        [(3, "<eos>")],
        [["a", "b"], ["b", "a"]],
        {"type": "TemplateProcessing"},
    )
    b = _tok({"a": 0, "b": 1, "ab": 2}, [(3, "<eos>")], [["a", "b"]], None)
    pa, pb = tmp_path / "a.json", tmp_path / "b.json"
    pa.write_text(json.dumps(a))
    pb.write_text(json.dumps(b))
    t = graft.tokenizer_compare(pa, pb)
    assert t["vocab_same"] and t["added_same"] and not t["post_processor_same"]
    assert (t["merges_only_adapter_init"], t["merges_only_init"]) == (1, 0)
    pb.write_text(json.dumps(_tok({"a": 0, "b": 2, "ab": 1}, [(3, "<eos>")], [])))
    assert not graft.tokenizer_compare(pa, pb)["vocab_same"]
    pb.write_text(json.dumps(_tok({"a": 0, "b": 1, "ab": 2}, [(3, "<end>")], [])))
    assert not graft.tokenizer_compare(pa, pb)["added_same"]


def _fake_st(path: Path, tensors: dict[str, list[int]]) -> None:
    """BF16 가짜 safetensors(값 0) — 머리만 읽는 대조용(torch 없이)."""
    hdr: dict[str, Any] = {"__metadata__": {"format": "pt"}}
    off = 0
    for k in sorted(tensors):
        n = 2
        for d in tensors[k]:
            n *= d
        hdr[k] = {"dtype": "BF16", "shape": tensors[k], "data_offsets": [off, off + n]}
        off += n
    h = json.dumps(hdr).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(h)) + h + b"\0" * off)


def _layer(i: int, hidden: int = 8, inter: int = 16, kv: int = 4) -> dict[str, list[int]]:
    pre = f"model.layers.{i}."
    return {
        pre + "self_attn.q_proj.weight": [hidden, hidden],
        pre + "self_attn.k_proj.weight": [kv, hidden],
        pre + "self_attn.v_proj.weight": [kv, hidden],
        pre + "self_attn.o_proj.weight": [hidden, hidden],
        pre + "mlp.gate_proj.weight": [inter, hidden],
        pre + "mlp.up_proj.weight": [inter, hidden],
        pre + "mlp.down_proj.weight": [hidden, inter],
        pre + "input_layernorm.weight": [hidden],
    }


def _adapter_dir(d: Path, layers: dict[str, list[int]], r: int = 2) -> None:
    ts = {}
    for k, (o, i) in LR.target_shapes(layers, "all_linear").items():
        ts[LR.PEFT_PREFIX + k + LR.A_SUFFIX] = [r, i]
        ts[LR.PEFT_PREFIX + k + LR.B_SUFFIX] = [o, r]
    _fake_st(d / "adapter" / LR.ADAPTER_WEIGHTS, ts)
    spec = LR.spec_of({"r": r, "alpha": 4.0, "targets": "all_linear", "dropout": 0.0})
    (d / "adapter" / LR.ADAPTER_CONFIG).write_text(json.dumps(LR.adapter_config(spec, "x")))


def test_graft_fit_shapes(tmp_path):
    meta = {
        "arch": "qwen3",
        "model_family": "t",
        "params": 1,
        "dtype": "bf16",
        "training": {
            "method": "lora",
            "lora": {"r": 2, "alpha": 4.0, "targets": "all_linear", "dropout": 0.0},
        },
    }
    two = {**_layer(0), **_layer(1), "model.embed_tokens.weight": [32, 8]}
    ad = tmp_path / "ad"
    _adapter_dir(ad, two)
    ok = tmp_path / "ok"
    _fake_st(ok / "model" / "model.safetensors", two)
    assert graft.graft_fit_problems(ad, meta, ok, meta) == []
    one = tmp_path / "one"  # 대상 층(층 1)이 init 에 없음
    _fake_st(
        one / "model" / "model.safetensors", {**_layer(0), "model.embed_tokens.weight": [32, 8]}
    )
    assert any("빠짐" in m for m in graft.graft_fit_problems(ad, meta, one, meta))
    wide = tmp_path / "wide"  # 같은 층 · 다른 모양
    _fake_st(wide / "model" / "model.safetensors", {**_layer(0, hidden=12), **_layer(1, hidden=12)})
    assert any("모양" in m for m in graft.graft_fit_problems(ad, meta, wide, meta))
    assert any(
        "arch" in m for m in graft.graft_fit_problems(ad, meta, ok, {**meta, "arch": "llama"})
    )
    assert any(
        "자료형" in m for m in graft.graft_fit_problems(ad, meta, ok, {**meta, "dtype": "fp32"})
    )


def test_graft_meta_fields():
    init_meta = {
        "format": "hf",
        "arch": "a",
        "model_family": "f",
        "params": 7,
        "dtype": "bf16",
        "tokenizer_line": "sha256:t",
        "declaration": {"x": 1},
        "bos": {"prefix_ids": [2]},
        "init": {"mode": "pretrained"},
        "step": 0,
        "tokens_seen": 0,
        "roundtrip": {"r": 1},
        "source": {"s": 1},
    }
    ad_meta = {
        "step": 9,
        "tokens_seen": 99,
        "init": {"mode": "continued", "from_content_id": "C0"},
        "training": {"method": "lora", "lora": {"r": 2}, "adapter_sha256": "h"},
        "schedule": {"phase_at_end": "anneal"},
    }
    g = graft.graft_meta(init_meta, ad_meta, adapter_cid="CA", init_cid="CI")
    assert g["init"] == {"mode": "continued", "from_content_id": "CI"}
    assert (g["step"], g["tokens_seen"], g["declaration"], g["bos"]) == (
        9,
        99,
        {"x": 1},
        {"prefix_ids": [2]},
    )
    assert (
        g["training"]["graft"] == {"adapter_from": "CA", "adapter_init": "C0"}
        and g["training"]["adapter_sha256"] == "h"
    )
    assert "roundtrip" not in g and "source" not in g and "schedule" not in g  # §15.44 ⑤ 의 칸만


def test_layer_group_names():
    """§15.50 ④ 묶음 이름 = 첫 `.layers.<n>` 까지(n 뒤는 점 또는 끝) · 없으면 None."""
    cases = {
        "model.layers.12.mlp.down_proj.weight": "model.layers.12",
        "model.language_model.layers.0.self_attn.q_proj.weight": "model.language_model.layers.0",
        "model.vision_tower.layers.3.layers.7.w": "model.vision_tower.layers.3",  # 첫 자리
        "model.layers.4": "model.layers.4",
        "model.embed_tokens.weight": None,
        "model.mylayers.4.w": None,
        "layers.0.w": None,  # 앞에 점이 없음(계약 글 `.layers.<n>`)
        "model.layers.4a.w": None,
    }
    assert {k: graft.layer_group(k) for k in cases} == cases


def _pt(name: str, el: int, zero: int, lost: int, si: float = 4.0, sb: float = 1.0) -> dict:
    return {"name": name, "elements": el, "zero": zero, "lost": lost, "ss_init": si, "ss_base": sb}


def test_delta_breakdown_order_sums_worst():
    """by_layer 순서(앞부분 글자 → 층 번호 정수 → null 마지막) · 묶음 가중 합 = 전체 · init_scale · worst 정렬(같으면 이름순)·다섯 자르기."""
    per = [
        _pt("model.norm.weight", 10, 10, 0, 1.0, 0.0),
        _pt("model.layers.10.w", 100, 5, 40),
        _pt("model.layers.2.b", 100, 0, 40),
        _pt("model.layers.2.a", 100, 50, 40),
        _pt("model.vision.layers.0.w", 50, 0, 5, 9.0, 1.0),
        _pt("model.layers.0.w", 200, 20, 10, 1.0, 4.0),
        _pt("model.embed_tokens.weight", 300, 30, 90),
        _pt("model.layers.1.w", 100, 0, 1),
    ]
    br = graft.delta_breakdown(per)
    groups = [g["group"] for g in br["by_layer"]]
    assert groups == [
        "model.layers.0",
        "model.layers.1",
        "model.layers.2",
        "model.layers.10",
        "model.vision.layers.0",
        None,
    ]
    n = sum(t["elements"] for t in per)
    for k, a in (("zero_share", "zero"), ("lost_share", "lost")):
        whole = sum(t[a] for t in per) / n
        assert sum(g[k] * g["elements"] for g in br["by_layer"]) / n == pytest.approx(whole)
    assert sum(g["tensors"] for g in br["by_layer"]) == len(per)
    by = {g["group"]: g for g in br["by_layer"]}
    assert by["model.layers.2"] == {
        "group": "model.layers.2",
        "tensors": 2,
        "elements": 200,
        "zero_share": 0.25,
        "lost_share": 0.4,
        "init_scale": pytest.approx(2.0),
    }
    assert by["model.layers.0"]["init_scale"] == pytest.approx(0.5)
    # 층 밖 묶음: norm(기반 제곱합 0) + embed — init_scale = √(1+4) ÷ √(0+1)
    assert by[None]["init_scale"] == pytest.approx(5**0.5) and by[None]["tensors"] == 2
    # 같은 0.4 셋은 이름 글자 순("1" < "2" — 층 번호 순이 아님) · embed 0.3 · vision 0.1 · layers.0(0.05)부터 잘림
    assert [w["name"] for w in br["worst"]] == [
        "model.layers.10.w",
        "model.layers.2.a",
        "model.layers.2.b",
        "model.embed_tokens.weight",
        "model.vision.layers.0.w",
    ]
    assert br["worst"][1] == {"name": "model.layers.2.a", "lost_share": 0.4, "zero_share": 0.5}
    # 대상이 다섯보다 적으면 있는 만큼 · 기반 제곱합 0 이면 init_scale null
    few = graft.delta_breakdown([_pt("model.norm.weight", 4, 0, 1, 1.0, 0.0)])
    assert (
        few["by_layer"]
        == [
            {
                "group": None,
                "tensors": 1,
                "elements": 4,
                "zero_share": 0.0,
                "lost_share": 0.25,
                "init_scale": None,
            }
        ]
        and len(few["worst"]) == 1
    )
    assert graft.delta_breakdown([]) == {"by_layer": [], "worst": []}


# ───────────────────────────── B. CPU 묶음 ─────────────────────────────

needs_hf = C3.needs_hf
LORA = {"r": 4, "alpha": 32.0, "targets": "all_linear", "dropout": 0.0}


def _ckpt(w: Path, out: Path, *, seed: int, tag: str, dims: dict[str, int] | None = None) -> Path:
    cache = KF.make_fake_hf_cache(w / "hf")
    r = KF.run_tool(
        "ckpt",
        "import",
        KF.ckpt_bundle(
            seed=seed, dims=dims, names={"tokenizer": f"tok-{tag}", "checkpoint": f"init-{tag}"}
        ),
        out,
        w / "runs" / f"ckpt-{tag}",
        env={"HF_HUB_CACHE": str(cache)},
    )
    assert r.returncode == 0, r.stderr
    return FX.art_dir(out / "ckpt" / f"init-{tag}")


def _vocab_swapped(out: Path, src: Path) -> Path:
    """src(ckpt 산출)와 같되 tokenizer.json 의 두 id 를 맞바꾼 산출(토큰 id 표 다름 — 음성)."""

    def write(p: Path) -> None:
        for f in sorted(src.rglob("*")):
            rel = f.relative_to(src)
            if (
                f.is_dir()
                or rel.parts[0] in ("logs",)
                or f.name in ("manifest.json", "resolved_config.yaml", "measures.json")
            ):
                continue
            (p / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, p / rel)
        tj = json.loads((p / "tokenizer" / "tokenizer.json").read_text())
        v = tj["model"]["vocab"]
        a, b = sorted(v)[:2]
        v[a], v[b] = v[b], v[a]
        (p / "tokenizer" / "tokenizer.json").write_text(json.dumps(tj, ensure_ascii=False))

    m = M.read_manifest(src)
    return FX.commit(
        out,
        tool="ckpt",
        name="init-swapped",
        type_="checkpoint_hf",
        params={"fx": "swap"},
        write=write,
        parents=[],
        tokenizer_line=m["tokenizer_line"],
        command="import",
    )


@pytest.fixture(scope="module")
def gw(tmp_path_factory):
    if not C3.HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("graft_cpu")
    out = w / "output"
    out.mkdir()
    ia = _ckpt(w, out, seed=0, tag="a")
    ib = _ckpt(w, out, seed=1, tag="b")
    iw = _ckpt(w, out, seed=0, tag="w", dims={**KF.TINY_DIMS, "hidden": 48})
    isw = _vocab_swapped(out, ib)
    line, sep = C1._init_line_sep(ia)
    b = C1.make_phased_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(11, 120, eos=sep, mean_len=12),
        anneal=C1._docs(12, 30, eos=sep, mean_len=12),
    )
    finals = {}
    for tag, lora in (("lora", True), ("full", False)):
        bd = C1.wsd_bundle(
            out, b, ia, floor="hundredth", names={"final": f"g-{tag}", "trace": f"g-{tag}-trace"}
        )
        if lora:
            bd["params"]["training_method"] = "lora"
            bd["params"]["lora"] = dict(LORA)
        C3._ok(C3.run_cmd("train", bd, out, w / f"runs-train-{tag}", path="single"))
        finals[tag] = out / C3._status(w / f"runs-train-{tag}")["final"]
    return {
        "w": w,
        "out": out,
        "ia": ia,
        "ib": ib,
        "iw": iw,
        "isw": isw,
        "lora": finals["lora"],
        "full": finals["full"],
    }


def _graft(
    out: Path,
    run_dir: Path,
    adapter: Path,
    init: Path,
    *,
    name: str = "g-on-b",
    env: dict[str, str] | None = None,
    extra: dict[str, Any] | None = None,
    precheck_only: bool = False,
) -> subprocess.CompletedProcess:
    bundle = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"final": name},
        "params": {"adapter": FX.ref(out, adapter), "init": FX.ref(out, init), **(extra or {})},
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "params.json").write_text(json.dumps(bundle), encoding="utf-8")
    e = {
        **os.environ,
        "PYTHONPATH": str(HERE.parent / "src"),
        "OMP_NUM_THREADS": "2",
        "CUDA_VISIBLE_DEVICES": "",
        **(env or {}),
    }
    if not (env and "PMODEL_CPT_BREAK" in env):
        e.pop("PMODEL_CPT_BREAK", None)
    cmd = [
        str(KF.TRAIN_PY),
        "-P",
        "-m",
        "pmodel_cpt",
        "graft",
        "--params",
        str(run_dir / "params.json"),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    return subprocess.run(
        [*cmd, *(["--precheck-only"] if precheck_only else [])],
        env=e,
        capture_output=True,
        text=True,
        check=False,
    )


def _root(gw: dict[str, Any], tag: str) -> Path:
    root = gw["w"] / f"out-{tag}"
    if not root.exists():
        shutil.copytree(gw["out"], root, symlinks=True)
    return root


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@needs_hf
@pytest.mark.slow
def test_cpu_graft_ok(gw):
    root = _root(gw, "ok")
    ad, ib = C3._in(root, gw["lora"]), C3._in(root, gw["ib"])
    rd = gw["w"] / "runs-graft-ok"
    C3._ok(_graft(root, rd, ad, ib))
    art = root / C3._status(rd)["final"]
    meta = json.loads((art / "checkpoint.json").read_text())
    adm = json.loads((ad / "checkpoint.json").read_text())
    ibm = json.loads((ib / "checkpoint.json").read_text())
    assert meta["init"] == {
        "mode": "continued",
        "from_content_id": M.read_manifest(ib)["content_id"],
    }
    assert meta["training"]["graft"] == {
        "adapter_from": M.read_manifest(ad)["content_id"],
        "adapter_init": adm["init"]["from_content_id"],
    }
    assert {k: meta["training"][k] for k in adm["training"]} == adm["training"]
    assert (meta["step"], meta["tokens_seen"]) == (adm["step"], adm["tokens_seen"])
    for k in ("format", "arch", "model_family", "params", "dtype", "tokenizer_line"):
        assert meta[k] == ibm[k]
    for rel in (
        "model/config.json",
        "tokenizer-audit.json",
        "tokenizer/tokenizer.json",
        "tokenizer/tokenizer_config.json",
    ):
        assert _sha(art / rel) == _sha(ib / rel), rel
    assert _sha(art / "adapter" / "adapter_model.safetensors") == adm["training"]["adapter_sha256"]
    man = M.read_manifest(art)
    assert man["tokenizer_line"] == M.read_manifest(ib)["tokenizer_line"]
    assert [p["role"] for p in man["parents"]] == ["init", "adapter"] and man[
        "type"
    ] == "checkpoint_native"
    ms = json.loads((art / "measures.json").read_text())
    g = ms["cpt.graft"]
    assert g["tensors_merged"] == 7 and g["tensors_copied"] > 0 and g["targets"] == "all_linear"
    assert (
        g["tokenizer"]["vocab_same"]
        and g["tokenizer"]["added_same"]
        and g["config"]["same"] is True
    )
    assert 0 < g["delta_kept"]["min"] <= g["delta_kept"]["median"] < 2
    assert (
        ms["cpt.steps"] is None and ms["cpt.lora"] is None and set(ms) == set(checks.GRAFT_MEASURES)
    )
    pr = subprocess.run(
        [
            str(KF.TRAIN_PY),
            "-P",
            str(HERE / "graft_probe.py"),
            str(art / "model"),
            str(ib / "model"),
            str(ad / "adapter"),
            str(LORA["alpha"] / LORA["r"]),
        ],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert pr.returncode == 0, pr.stderr[-3000:]
    res = json.loads(pr.stdout.strip().splitlines()[-1])
    assert res["same_fn"] and res["targets"] == 7 and res["changed"] == 7, (
        res
    )  # 같은 함수 = 비트 같음 · 대상 층 모두 바뀜
    assert res["indep_max_ulp"] <= 1.0 and res["outside_bad"] == [] and res["keys_same"], res
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", "-m", "pmodel_cpt", "postcheck", str(art)],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout[-3000:]


@needs_hf
@pytest.mark.slow
def test_cpu_graft_deterministic_and_kill(gw):
    cids = []
    for tag, env in (("d1", None), ("d2", None)):
        root = _root(gw, tag)
        rd = gw["w"] / f"runs-graft-{tag}"
        C3._ok(_graft(root, rd, C3._in(root, gw["lora"]), C3._in(root, gw["ib"]), env=env))
        cids.append(M.read_manifest(root / C3._status(rd)["final"])["content_id"])
    root = _root(gw, "kill")
    rd = gw["w"] / "runs-graft-kill"
    r = _graft(
        root,
        rd,
        C3._in(root, gw["lora"]),
        C3._in(root, gw["ib"]),
        env={"PMODEL_CPT_BREAK": "graft_break:kill_after_shard:1"},
    )
    assert r.returncode != 0 and not (root / "cpt" / "g-on-b").exists()
    rd2 = gw["w"] / "runs-graft-kill2"
    C3._ok(_graft(root, rd2, C3._in(root, gw["lora"]), C3._in(root, gw["ib"])))
    cids.append(M.read_manifest(root / C3._status(rd2)["final"])["content_id"])
    assert len(set(cids)) == 1, cids


def _fails(r: subprocess.CompletedProcess, rd: Path) -> set[tuple[str, str]]:
    assert r.returncode != 0
    doc = json.loads((rd / "precheck.json").read_text())
    return {(f["item"], f["error"]) for f in doc["failures"]}


@needs_hf
@pytest.mark.slow
def test_cpu_graft_negatives(gw):
    root = _root(gw, "neg")
    ad = C3._in(root, gw["lora"])
    w = gw["w"]
    cases = {
        "same": (ad, C3._in(root, gw["ia"]), ("edges.graft_other_init", "graft_input_invalid")),
        "full": (
            C3._in(root, gw["full"]),
            C3._in(root, gw["ib"]),
            ("inputs.adapter_present", "graft_input_invalid"),
        ),
        "vocab": (ad, C3._in(root, gw["isw"]), ("edges.graft_fit", "graft_input_invalid")),
        "wide": (ad, C3._in(root, gw["iw"]), ("edges.graft_fit", "graft_input_invalid")),
    }
    for tag, (a, i, want) in cases.items():
        rd = w / f"runs-neg-{tag}"
        got = _fails(_graft(root, rd, a, i, precheck_only=True), rd)
        assert want in got, (tag, got)
    rd = w / "runs-neg-params"
    got = _fails(
        _graft(root, rd, ad, C3._in(root, gw["ib"]), extra={"gpus": 1}, precheck_only=True), rd
    )
    assert ("params.schema", "param_invalid") in got
    rd = w / "runs-neg-ok"
    r = _graft(root, rd, ad, C3._in(root, gw["ib"]), precheck_only=True)
    assert r.returncode == 0, r.stderr


def _target_f16(out: Path, src: Path, targets: set[str]) -> Path:
    """src(ckpt 산출)와 같되 model/ safetensors 머리에서 targets 텐서의 자료형만 F16 으로 적은 산출(바이트 길이 같음 — 시작 전 검사만 보는 음성)."""

    def write(p: Path) -> None:
        for f in sorted(src.rglob("*")):
            rel = f.relative_to(src)
            if (
                f.is_dir()
                or rel.parts[0] in ("logs",)
                or f.name in ("manifest.json", "resolved_config.yaml", "measures.json")
            ):
                continue
            (p / rel).parent.mkdir(parents=True, exist_ok=True)
            if f.suffix == ".safetensors":
                raw = f.read_bytes()
                (n,) = struct.unpack("<Q", raw[:8])
                hdr = json.loads(raw[8 : 8 + n])
                for k in targets & set(hdr):
                    hdr[k]["dtype"] = "F16"
                h = json.dumps(hdr).encode()
                h += b" " * (-len(h) % 8)
                (p / rel).write_bytes(struct.pack("<Q", len(h)) + h + raw[8 + n :])
            else:
                shutil.copyfile(f, p / rel)

    m = M.read_manifest(src)
    return FX.commit(
        out,
        tool="ckpt",
        name="init-f16",
        type_="checkpoint_hf",
        params={"fx": "f16"},
        write=write,
        parents=[],
        tokenizer_line=m["tokenizer_line"],
        command="import",
    )


@needs_hf
@pytest.mark.slow
def test_cpu_graft_target_dtype_precheck(gw):
    """§15.50 ⑤: init 대상 층이 BF16 이 아니면 **시작 전 검사** edges.graft_fit 에서 멈춤(산출 자리 없음) — 고치기 전에는 닿지 않는 갈래였음."""
    root = _root(gw, "f16")
    ad = C3._in(root, gw["lora"])
    ad_hdr = graft._st_header(ad / "adapter" / LR.ADAPTER_WEIGHTS)[1]
    tgt = {
        k[len(LR.PEFT_PREFIX) : -len(LR.A_SUFFIX)] + ".weight"
        for k in ad_hdr
        if k.endswith(LR.A_SUFFIX)
    }
    assert tgt
    i16 = _target_f16(root, C3._in(root, gw["ib"]), tgt)
    rd = gw["w"] / "runs-f16-pre"
    r = _graft(root, rd, ad, i16, name="g-f16", precheck_only=True)
    got = _fails(r, rd)
    assert ("edges.graft_fit", "graft_input_invalid") in got, got
    doc = json.loads((rd / "precheck.json").read_text())
    assert any(
        f["item"] == "edges.graft_fit" and "BF16 이 아님" in f["message"] for f in doc["failures"]
    ), doc["failures"]
    rd = gw["w"] / "runs-f16-run"
    r = _graft(root, rd, ad, i16, name="g-f16")
    assert r.returncode != 0 and not (root / "cpt" / "g-f16").exists()
    assert C3._status(rd)["error_type"] == "graft_input_invalid"


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize(
    ("knob", "word"),
    [("graft_break:no_scale", "checkpoint.lora_merged"), ("graft_break:carry", "cpt.graft_carry")],
)
def test_cpu_graft_negative_knobs(gw, knob, word):
    root = _root(gw, f"knob-{knob.split(':')[1]}")
    rd = gw["w"] / f"runs-knob-{knob.split(':')[1]}"
    r = _graft(
        root, rd, C3._in(root, gw["lora"]), C3._in(root, gw["ib"]), env={"PMODEL_CPT_BREAK": knob}
    )
    assert r.returncode != 0
    st = C3._status(rd)
    assert st["error_type"] == "postcheck_failed" and word in st["message"], st["message"][:2000]


# ═════════════════════ C. 차이 꼴(§15.48 — 구현 회차 C-delta 자기 시험) ═════════════════════
#
# tiny 셋: base = ia(기반 반입본 꼴) · trained = ia 에서 전체 학습한 final(gw["full"]) · init = ib(다른 시드 — 지시 반입본 꼴).
# 계약·골든·음성 대조 확장(토큰 표·config 값 다름 등)은 test-engineer 몫.

#: 어댑터 꼴 정체 골든 — HEAD(4aa3d37) 코드로 잰 값(scratch ident_graft.py · 이 회차 전과 후 같음). 바뀌면 끝난 어댑터 이식 run 의 실행 열쇠가 갈림
GRAFT_ADAPTER_IDENTITY = [
    "sha256:7b840654f5faa8230f0e0ccdc2876993e68a18b36febe582fd1b2c8e18b74d9a",
    "sha256:326bb4f4742fe9584a36728d522d8e8679b20d737140cdb00a16ece895af9f38",
]
REF3 = {**REF, "content_id": "merkle:sha256:" + "c" * 64, "path": "<output>/x/w/cccccccccccc"}


def test_graft_adapter_identity_golden():
    p = TrainParams.model_validate({"adapter": REF, "init": REF2}, context={"command": "graft"})
    body = checks.resolved_body(p, "final", "graft")
    assert [
        M.params_hash(body["params"]),
        M.resolved_config_sha256(body=body),
    ] == GRAFT_ADAPTER_IDENTITY
    assert "trained" not in body["params"] and "base" not in body["params"]
    assert [c["role"] for c in checks.parents_of(p)] == ["init", "adapter"]


def test_graft_mode_split(tmp_path):
    """꼴 가름(§15.48 ②): adapter 만 · trained·base 둘 · 그 밖(셋 다 · trained 만 · base 만 · 없음) = params.command_fit graft_input_invalid."""
    ctx = {"context": {"command": "graft"}}
    mk = lambda **kw: TrainParams.model_validate({"init": REF2, **kw}, **ctx)  # noqa: E731
    assert mk(adapter=REF).graft_mode() == "adapter"
    assert mk(trained=REF, base=REF3).graft_mode() == "delta"
    for kw in (
        {"adapter": REF, "trained": REF, "base": REF3},
        {"trained": REF},
        {"base": REF3},
        {},
    ):
        assert mk(**kw).graft_mode() is None
        plan = checks.precheck({"init": REF2, **kw}, tmp_path, command="graft")
        assert ("params.command_fit", "graft_input_invalid") in {
            (f.item, f.error) for f in plan.failures
        }, kw
    p = mk(trained=REF, base=REF3)
    assert [c["role"] for c in checks.parents_of(p)] == ["init", "trained", "base"]
    assert {"trained", "base"} <= set(checks.resolved_body(p, "final", "graft")["params"])
    # 학습 명령은 trained·base 를 받지 않음
    q = TrainParams.model_validate({**FULL, "trained": REF})
    assert any("trained" in m for m in checks.command_fit_problems(q, "train"))


def test_delta_wiring():
    doc = tomllib.loads(TOOL_TOML.read_text(encoding="utf-8"))
    cons = {c["role"]: c for c in doc["consumes"]}
    assert (cons["trained"]["type"], cons["base"]["type"]) == ("checkpoint_native", "checkpoint_hf")
    for r in ("adapter", "trained", "base"):
        assert (
            cons[r]["required"] is False
            and cons[r]["commands"] == ["graft"]
            and cons[r]["carries_rights"]
        )
    fin = next(p for p in doc["produces"] if p["role"] == "final")
    par = {x["role"]: x for x in fin["parents"]}
    assert par["trained"]["optional"] and par["base"]["optional"]
    assert {"cpt.delta_merged", "cpt.delta_identity"} <= set(fin["postcheck"])
    for item in ("inputs.trained_full", "edges.delta_base_is_trained_init", "edges.delta_fit"):
        assert item in doc["precheck"]["items"]
    assert "차이 꼴(trained·base)" in doc["errors"]["graft_input_invalid"]["recovery"]


def test_trained_full_and_meta(tmp_path):
    d = tmp_path / "t"
    d.mkdir()
    assert graft.trained_full_problems(d, {}) == []  # cpt 전체 학습 산출 = training 칸 없음
    assert graft.trained_full_problems(d, {"training": {"method": "full", "kind": "sft"}}) == []
    assert graft.trained_full_problems(d, {"training": {"method": "lora"}})
    (d / "adapter").mkdir()
    assert any("adapter/" in m for m in graft.trained_full_problems(d, {}))
    init_meta = {
        "format": "hf",
        "arch": "a",
        "model_family": "f",
        "params": 7,
        "dtype": "bf16",
        "tokenizer_line": "sha256:t",
        "declaration": {"x": 1},
        "init": {"mode": "pretrained"},
        "step": 0,
        "tokens_seen": 0,
    }
    tr_meta = {
        "step": 9,
        "tokens_seen": 99,
        "init": {"mode": "continued", "from_content_id": "CB"},
        "schedule": {"x": 1},
    }
    g = graft.graft_meta_delta(init_meta, tr_meta, trained_cid="CT", base_cid="CB", init_cid="CI")
    assert g["training"] == {
        "method": "full",
        "graft": {"mode": "delta", "trained_from": "CT", "base": "CB"},
    }
    assert (g["step"], g["tokens_seen"], g["init"]) == (
        9,
        99,
        {"mode": "continued", "from_content_id": "CI"},
    )
    assert "schedule" not in g and g["declaration"] == {"x": 1}


def test_delta_fit_heads(tmp_path):
    meta = {"arch": "qwen3", "model_family": "t", "params": 1}
    two = {**_layer(0), **_layer(1), "model.embed_tokens.weight": [32, 8]}
    dirs = {}
    for r in ("trained", "base", "init"):
        dirs[r] = tmp_path / r
        _fake_st(dirs[r] / "model" / "model.safetensors", two)
    metas = dict.fromkeys(dirs, meta)
    probs, fit = graft.delta_fit_problems(dirs, metas)
    assert probs == [] and fit == {"tensors": len(two), "targets": len(two)}
    _fake_st(
        dirs["init"] / "model" / "model.safetensors",
        {**_layer(0), "model.embed_tokens.weight": [32, 8]},
    )
    assert any("이름이 다릅니다" in m for m in graft.delta_fit_problems(dirs, metas)[0])
    _fake_st(
        dirs["init"] / "model" / "model.safetensors",
        {**_layer(0, hidden=12), **_layer(1, hidden=12), "model.embed_tokens.weight": [32, 12]},
    )
    assert any("모양" in m for m in graft.delta_fit_problems(dirs, metas)[0])
    _fake_st(dirs["init"] / "model" / "model.safetensors", two)
    assert any(
        "arch" in m
        for m in graft.delta_fit_problems(dirs, {**metas, "base": {**meta, "arch": "llama"}})[0]
    )


def _graft_delta(
    out: Path,
    run_dir: Path,
    trained: Path,
    base: Path,
    init: Path,
    *,
    name: str = "gd-on-b",
    env: dict[str, str] | None = None,
    precheck_only: bool = False,
) -> subprocess.CompletedProcess:
    bundle = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"final": name},
        "params": {
            "trained": FX.ref(out, trained),
            "base": FX.ref(out, base),
            "init": FX.ref(out, init),
        },
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "params.json").write_text(json.dumps(bundle), encoding="utf-8")
    e = {
        **os.environ,
        "PYTHONPATH": str(HERE.parent / "src"),
        "OMP_NUM_THREADS": "2",
        "CUDA_VISIBLE_DEVICES": "",
        **(env or {}),
    }
    if not (env and "PMODEL_CPT_BREAK" in env):
        e.pop("PMODEL_CPT_BREAK", None)
    cmd = [
        str(KF.TRAIN_PY),
        "-P",
        "-m",
        "pmodel_cpt",
        "graft",
        "--params",
        str(run_dir / "params.json"),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
    ]
    return subprocess.run(
        [*cmd, *(["--precheck-only"] if precheck_only else [])],
        env=e,
        capture_output=True,
        text=True,
        check=False,
    )


def _probe(*args: str) -> dict[str, Any]:
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", str(HERE / "delta_probe.py"), *args],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@needs_hf
@pytest.mark.slow
def test_delta_unit_tensors():
    """ⓒ 손으로 만든 텐서: Δ = 0 원소(zero) · Δ 가 W_init 의 반 ulp 보다 작은 원소(lost) · 공용 엔진 = 독립 셈 비트 같음 · 조각을 나눠도 같음."""
    r = _probe("unit")
    assert r["got"] == r["want"], r
    assert (r["zero"], r["lost"], r["ident"]) == (1, 1, 0), r
    assert (
        r["got"][1] == r["wi"][1] and r["got"][3] != r["wi"][3]
    )  # 256 + 2⁻⁷ = 256(소실) · 0 + 2⁻⁷ 남음
    assert r["engine_eq_indep"] and r["chunk_eq"] and r["engine_changed"] > 0, r


def _rows_close(a: list[dict], b: list[dict]) -> bool:
    """묶음·최악 목록 대조 — 글자·정수는 같음, 실수는 상대 1e-9."""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b, strict=True):
        if set(x) != set(y):
            return False
        for k in x:
            if isinstance(x[k], float) or isinstance(y[k], float):
                if x[k] != pytest.approx(y[k], rel=1e-9):
                    return False
            elif x[k] != y[k]:
                return False
    return True


@needs_hf
@pytest.mark.slow
def test_delta_layers_named(tmp_path):
    """§15.50 ⑦ (ㄷ): 이름에 `.layers.<n>` 여럿(0·1·2·3·5·10 · 다른 앞부분의 layers.0) + 층 밖 셋(embed · norm · mylayers) —
    by_layer 순서 · 묶음 가중 합 = 전체 · worst 정렬(같은 값 셋은 이름순)·다섯 자르기 · ratio_tensors = Δ ≠ 0 텐서 수 · 독립 셈과 같음."""
    r = _probe("layers", str(tmp_path))
    g, ind = r["graft"], r["indep"]
    assert ind["bad"] == [] and ind["outside_bad"] == [] and ind["targets"] == 12, ind
    assert [b["group"] for b in g["by_layer"]] == [
        "model.layers.0",
        "model.layers.1",
        "model.layers.2",
        "model.layers.3",
        "model.layers.5",
        "model.layers.10",
        "model.vision.layers.0",
        None,
    ]
    none = g["by_layer"][-1]
    assert none["tensors"] == 3 and none["elements"] == 3 * 64
    n = g["elements"]
    assert sum(b["elements"] for b in g["by_layer"]) == n
    for k in ("zero_share", "lost_share"):
        assert sum(b[k] * b["elements"] for b in g["by_layer"]) / n == pytest.approx(g[k])
        assert g[k] == pytest.approx(ind[k])
    assert (
        g["ratio_tensors"] == ind["ratio_tensors"] == 10
    )  # Δ = 0 텐서 둘(norm · layers.3.zero) 뺌
    assert g["by_layer"][3]["zero_share"] == 1.0 and g["by_layer"][3]["lost_share"] == 0.0
    assert len(g["worst"]) == 5
    ws = [w["lost_share"] for w in g["worst"]]
    assert ws == sorted(ws, reverse=True)
    assert [w["name"] for w in g["worst"][:3]] == [
        "model.layers.0.attn.w",
        "model.layers.5.a",
        "model.layers.5.b",
    ] and ws[0] == ws[1] == ws[2]
    assert _rows_close(g["by_layer"], ind["by_layer"]), (g["by_layer"], ind["by_layer"])
    assert _rows_close(g["worst"], ind["worst"]), (g["worst"], ind["worst"])


@needs_hf
@pytest.mark.slow
def test_cpu_delta_ok(gw):
    root = _root(gw, "delta-ok")
    tr, ia, ib = C3._in(root, gw["full"]), C3._in(root, gw["ia"]), C3._in(root, gw["ib"])
    trm = json.loads((tr / "checkpoint.json").read_text())
    assert (
        "training" not in trm
        and trm["init"]["from_content_id"] == M.read_manifest(ia)["content_id"]
    )
    rd = gw["w"] / "runs-delta-ok"
    C3._ok(_graft_delta(root, rd, tr, ia, ib))
    art = root / C3._status(rd)["final"]
    meta = json.loads((art / "checkpoint.json").read_text())
    cid = {k: M.read_manifest(d)["content_id"] for k, d in (("tr", tr), ("ia", ia), ("ib", ib))}
    assert meta["training"] == {
        "method": "full",
        "graft": {"mode": "delta", "trained_from": cid["tr"], "base": cid["ia"]},
    }
    assert meta["init"] == {"mode": "continued", "from_content_id": cid["ib"]}
    assert (meta["step"], meta["tokens_seen"]) == (trm["step"], trm["tokens_seen"])
    assert not (art / "adapter").exists()
    for rel in (
        "model/config.json",
        "tokenizer-audit.json",
        "tokenizer/tokenizer.json",
        "tokenizer/tokenizer_config.json",
    ):
        assert _sha(art / rel) == _sha(ib / rel), rel
    man = M.read_manifest(art)
    assert [p["role"] for p in man["parents"]] == ["init", "trained", "base"] and man[
        "type"
    ] == "checkpoint_native"
    ms = json.loads((art / "measures.json").read_text())
    g = ms["cpt.graft"]
    res = _probe(
        "check", str(art / "model"), str(ib / "model"), str(tr / "model"), str(ia / "model")
    )
    assert (
        res["bad"] == []
        and res["outside_bad"] == []
        and res["ident_bad"] == []
        and res["keys_same"]
    ), res
    assert res["targets"] == g["tensors_merged"] > 0 and res["changed"] > 0, (res, g)
    assert g["mode"] == "delta" and g["identity_mismatch"] == 0 and g["config"]["same"] is True
    assert g["tokenizer"]["vocab_same"] and g["tokenizer"]["added_same"]
    d = g["delta"]
    assert d["zero_share"] == pytest.approx(res["zero_share"]) and d["lost_share"] == pytest.approx(
        res["lost_share"]
    )
    assert (
        0 <= d["zero_share"] < 1
        and 0 < d["kept"]["min"] <= d["kept"]["median"] < 2
        and d["norm_ratio"]["max"] > 0
    )
    # §15.50 ④ 층별 분해 — 작은 모델은 층 하나(model.layers.0) + 층 밖(null) 묶음
    assert d["ratio_tensors"] == res["ratio_tensors"] > 0
    assert [b["group"] for b in d["by_layer"]] == ["model.layers.0", None], d["by_layer"]
    assert sum(b["tensors"] for b in d["by_layer"]) == g["tensors_merged"]
    nel = sum(b["elements"] for b in d["by_layer"])
    for k in ("zero_share", "lost_share"):
        assert sum(b[k] * b["elements"] for b in d["by_layer"]) / nel == pytest.approx(d[k])
    assert _rows_close(d["by_layer"], res["by_layer"]) and _rows_close(d["worst"], res["worst"])
    assert len(d["worst"]) == min(5, g["tensors_merged"])
    assert set(ms) == set(checks.GRAFT_MEASURES) and ms["cpt.steps"] is None
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", "-m", "pmodel_cpt", "postcheck", str(art)],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout[-3000:]


@needs_hf
@pytest.mark.slow
def test_cpu_delta_identity_path(gw, tmp_path):
    """cpt.delta_identity 의 뜻 — init = base 로 병합(시작 전 검사는 거부하므로 함수 직접 · 시험 전용 경로)하면 산출 = trained 비트 같음."""
    root = _root(gw, "delta-ok")
    tr, ia = C3._in(root, gw["full"]), C3._in(root, gw["ia"])
    code = (
        "import json,sys; from pathlib import Path; from pmodel_cpt import graft; "
        "st = graft.merge_delta_shards(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[1]), Path(sys.argv[3])); "
        "print(json.dumps({'m': st['tensors_merged'], 'id': st['identity_mismatch'], 'lost': st['lost']}))"
    )
    r = subprocess.run(
        [
            str(KF.TRAIN_PY),
            "-P",
            "-c",
            code,
            str(ia / "model"),
            str(tr / "model"),
            str(tmp_path / "m"),
        ],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    st = json.loads(r.stdout.strip().splitlines()[-1])
    assert st["m"] > 0 and st["id"] == [] and st["lost"] == 0, st
    res = _probe(
        "check", str(tmp_path / "m"), str(ia / "model"), str(tr / "model"), str(ia / "model")
    )
    assert res["bad"] == [] and res["ident_bad"] == [], res
    # 대상 텐서 = trained 바이트 그대로
    from pmodel_cpt import graft as G  # noqa: PLC0415

    it, im = G._st_index(tr / "model"), G._st_index(tmp_path / "m")
    for k, x in im.items():
        if x[3] == "BF16":
            with open(x[0], "rb") as a, open(it[k][0], "rb") as b:
                a.seek(x[1])
                b.seek(it[k][1])
                assert a.read(x[2]) == b.read(it[k][2]), k


@needs_hf
@pytest.mark.slow
def test_cpu_delta_deterministic_and_kill(gw):
    cids = []
    for tag in ("dd1", "dd2"):
        root = _root(gw, tag)
        rd = gw["w"] / f"runs-delta-{tag}"
        C3._ok(
            _graft_delta(
                root, rd, C3._in(root, gw["full"]), C3._in(root, gw["ia"]), C3._in(root, gw["ib"])
            )
        )
        cids.append(M.read_manifest(root / C3._status(rd)["final"])["content_id"])
    root = _root(gw, "dkill")
    rd = gw["w"] / "runs-delta-kill"
    args = (C3._in(root, gw["full"]), C3._in(root, gw["ia"]), C3._in(root, gw["ib"]))
    r = _graft_delta(root, rd, *args, env={"PMODEL_CPT_BREAK": "graft_break:kill_after_shard:1"})
    assert r.returncode != 0 and not (root / "cpt" / "gd-on-b").exists()
    rd2 = gw["w"] / "runs-delta-kill2"
    C3._ok(_graft_delta(root, rd2, *args))
    cids.append(M.read_manifest(root / C3._status(rd2)["final"])["content_id"])
    assert len(set(cids)) == 1, cids


@needs_hf
@pytest.mark.slow
def test_cpu_delta_negatives(gw):
    root = _root(gw, "dneg")
    full, lora = C3._in(root, gw["full"]), C3._in(root, gw["lora"])
    ia, ib, iw, isw = (C3._in(root, gw[k]) for k in ("ia", "ib", "iw", "isw"))
    cases = {
        "not_full": ((lora, ia, ib), ("inputs.trained_full", "graft_input_invalid")),
        "base_not_init": (
            (full, ib, ia),
            ("edges.delta_base_is_trained_init", "graft_input_invalid"),
        ),
        "same_init": ((full, ia, ia), ("edges.graft_other_init", "graft_input_invalid")),
        "shape": ((full, ia, iw), ("edges.delta_fit", "graft_input_invalid")),
        "vocab": ((full, ia, isw), ("edges.delta_fit", "graft_input_invalid")),
    }
    for tag, (args, want) in cases.items():
        rd = gw["w"] / f"runs-dneg-{tag}"
        got = _fails(_graft_delta(root, rd, *args, precheck_only=True), rd)
        assert want in got, (tag, got)
    rd = gw["w"] / "runs-dneg-ok"
    r = _graft_delta(root, rd, full, ia, ib, precheck_only=True)
    assert r.returncode == 0, r.stderr


@needs_hf
@pytest.mark.slow
@pytest.mark.parametrize(
    ("knob", "word"),
    [("graft_break:delta_half", "cpt.delta_merged"), ("graft_break:carry", "cpt.graft_carry")],
)
def test_cpu_delta_negative_knobs(gw, knob, word):
    root = _root(gw, f"dknob-{knob.split(':')[1]}")
    rd = gw["w"] / f"runs-dknob-{knob.split(':')[1]}"
    r = _graft_delta(
        root,
        rd,
        C3._in(root, gw["full"]),
        C3._in(root, gw["ia"]),
        C3._in(root, gw["ib"]),
        env={"PMODEL_CPT_BREAK": knob},
    )
    assert r.returncode != 0
    st = C3._status(rd)
    assert st["error_type"] == "postcheck_failed" and word in st["message"], st["message"][:2000]
