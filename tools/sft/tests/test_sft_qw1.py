# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Korean National Police University
"""감사 QW1 자기 시험(docs/tools/sft.md §36) — 출발 전 점검 대조의 「모델 모양」이 config.json 바이트가 아니라 뜻 있는 모양 칸의 정규화 sha256.

재료: 실제 8B 기반 반입본 config.json(transformers 4.51.0 저장) 과 그것을 학습 이미지 transformers 5.19.0 으로 cpt 저장 경로처럼 다시 저장한 사본
(가중치 없이 meta 장치 — 실측 2026-11-22). 차이 칸: transformers_version · torch_dtype 빠짐 · rope_theta/rope_scaling → rope_parameters ·
layer_types(모두 full_attention) · pad_token_id null.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from pmodel_sft import checks  # noqa: E402

DATA = HERE / "data_qw1"
IMPORTED = json.loads((DATA / "qwen3-8b-base.imported.config.json").read_text(encoding="utf-8"))
RESAVED = json.loads(
    (DATA / "qwen3-8b-base.resaved-tf5.19.config.json").read_text(encoding="utf-8")
)


def _init(tmp: Path, name: str, cfg: dict) -> Path:
    d = tmp / name
    (d / "model").mkdir(parents=True)
    (d / "model" / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return d


def test_real_resave_bytes_differ_but_shape_same(tmp_path):
    a = _init(tmp_path, "a", IMPORTED)
    b = _init(tmp_path, "b", RESAVED)
    ba, bb = ((d / "model" / "config.json").read_bytes() for d in (a, b))
    assert hashlib.sha256(ba).digest() != hashlib.sha256(bb).digest()  # 옛 자(바이트)는 어긋남
    assert checks.model_config_sha256(a) == checks.model_config_sha256(b)
    assert checks.model_config_sha256(a).startswith("sha256:")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("transformers_version", "9.9.9"),
        ("_name_or_path", "/어딘가/모델"),
        ("use_cache", False),
        ("pad_token_id", None),
    ],
)
def test_save_trace_keys_ignored(tmp_path, key, value):
    cfg = {**IMPORTED, key: value}
    assert checks.model_config_sha256(_init(tmp_path, "x", cfg)) == checks.model_config_sha256(
        _init(tmp_path, "y", IMPORTED)
    )


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("num_hidden_layers", 35),
        ("vocab_size", 151669),
        ("hidden_size", 4096 + 128),
        ("num_attention_heads", 16),
        ("num_key_value_heads", 4),
        ("intermediate_size", 12000),
        ("max_position_embeddings", 40960),
        ("tie_word_embeddings", True),
        ("head_dim", 64),
        ("architectures", ["Qwen3MoeForCausalLM"]),
        ("rope_theta", 500000),
        ("torch_dtype", "float32"),
        (
            "rope_scaling",
            {"type": "yarn", "factor": 4.0, "original_max_position_embeddings": 32768},
        ),
        ("use_sliding_window", True),
    ],
)
def test_shape_change_rejected(tmp_path, key, value):
    base = copy.deepcopy(IMPORTED)
    if key == "torch_dtype":
        base.pop("dtype")
    cfg = {**base, key: value}
    assert checks.model_config_sha256(_init(tmp_path, "x", cfg)) != checks.model_config_sha256(
        _init(tmp_path, "y", base)
    )


def test_resaved_shape_change_still_rejected(tmp_path):
    """다시 저장한 꼴(5 판)에서 층 수·어휘·rope 를 바꾸면 반입본과 어긋남 — 정규화가 다른 모양을 덮지 않음."""
    for key, value in (
        ("num_hidden_layers", 37),
        ("vocab_size", 151936 * 2),
        ("rope_parameters", {"rope_theta": 10000, "rope_type": "default"}),
        ("layer_types", ["sliding_attention", *["full_attention"] * 35]),
    ):
        cfg = {**RESAVED, key: value}
        assert checks.model_config_sha256(_init(tmp_path, key, cfg)) != checks.model_config_sha256(
            _init(tmp_path, "imp-" + key, IMPORTED)
        ), key


def test_rope_forms_unify():
    old = {"rope_theta": 1e6, "rope_scaling": {"type": "linear", "factor": 2.0}}
    new = {"rope_parameters": {"rope_theta": 1000000, "rope_type": "linear", "factor": 2.0}}
    assert checks.model_shape(old) == checks.model_shape(new)
    # 5 저장기가 덩이 값을 맨 위에 베껴 둔 partial_rotary_factor(Qwen3.5 실측) — 같은 값이면 같음, 다르면 덩이 값을 씀
    p = {
        "rope_parameters": {
            "rope_theta": 1e7,
            "rope_type": "default",
            "partial_rotary_factor": 0.25,
        }
    }
    assert checks.model_shape(p) == checks.model_shape({**p, "partial_rotary_factor": 0.25})


def test_text_config_nested_normalized():
    inner_a = {k: v for k, v in IMPORTED.items() if k != "architectures"}
    inner_b = {k: v for k, v in RESAVED.items() if k != "architectures"}
    a = {"architectures": ["X"], "text_config": inner_a, "transformers_version": "4.51.0"}
    b = {"architectures": ["X"], "text_config": inner_b, "transformers_version": "5.19.0"}
    assert checks.model_shape(a) == checks.model_shape(b)
    b2 = {**b, "text_config": {**inner_b, "num_hidden_layers": 2}}
    assert checks.model_shape(a) != checks.model_shape(b2)


def _drop(cfg: dict, key: str) -> dict:
    return {k: v for k, v in cfg.items() if k != key}


def test_null_vs_absent_not_folded_where_defaults_differ():
    """독립 검증 반례 A·B·C(data-engineer, 2026-11-22) — transformers 5.19 가 다른 모델을 세우는데 같은 해시로 접히던 쌍."""
    a = {
        **IMPORTED,
        "num_attention_heads": 16,
        "num_key_value_heads": None,
    }  # null → kv 16, 칸 없음 → 클래스 기본 32
    assert checks.model_shape(a) != checks.model_shape(_drop(a, "num_key_value_heads"))
    win = {**IMPORTED, "use_sliding_window": True, "max_window_layers": 18}
    b = {**win, "sliding_window": None}  # null → 미닫이 0층, 칸 없음 → 기본 창 4096 으로 18층
    assert checks.model_shape(b) != checks.model_shape(_drop(b, "sliding_window"))
    c = {
        **_drop(win, "sliding_window"),
        "layer_types": ["full_attention"] * 36,
    }  # 명시 전부 full ↔ 파생(18층 미닫이)
    assert checks.model_shape(c) != checks.model_shape(_drop(c, "layer_types"))
    # 미닫이 창을 끈 구조(실제 Qwen3)는 그대로 접힘 — 5 저장기 흔적
    off = {**IMPORTED, "layer_types": ["full_attention"] * 36}
    assert checks.model_shape(off) == checks.model_shape(IMPORTED)
    assert checks.model_shape({**IMPORTED, "sliding_window": None}) == checks.model_shape(
        _drop(IMPORTED, "sliding_window")
    )


def test_missing_config_is_none(tmp_path):
    (tmp_path / "m" / "model").mkdir(parents=True)
    assert checks.model_config_sha256(tmp_path / "m") is None


def _p() -> SimpleNamespace:
    return SimpleNamespace(
        records=SimpleNamespace(content_id="sha256:" + "a" * 64),
        seq_len=8192,
        records_per_step=64,
        num_gpus=2,
        training_method="full",
        lora=None,
        memory=SimpleNamespace(fused_loss=True, activation_checkpointing=True),
    )


def _plan(init_dir: Path) -> SimpleNamespace:
    return SimpleNamespace(init_dir=init_dir, src_m={"tokenizer_line": "sha256:" + "b" * 64})


def _report(tmp: Path, p, plan) -> Path:
    d = tmp / "pf"
    d.mkdir()
    rep = {"inputs": {"records": p.records.content_id}, "equipment": checks.equipment_of(p, plan)}
    (d / "report.json").write_text(json.dumps(rep), encoding="utf-8")
    return d


def test_preflight_same_accepts_resaved_cpt_init(tmp_path):
    """점검 = 반입 기반(4.51 저장) · 받는 run = cpt 가 5.19 로 다시 저장한 init → edges.preflight_same 통과."""
    p = _p()
    pdir = _report(tmp_path, p, _plan(_init(tmp_path, "base", IMPORTED)))
    assert checks.preflight_same_problems(pdir, p, _plan(_init(tmp_path, "cpt", RESAVED))) == []


def test_preflight_same_rejects_other_shape(tmp_path):
    p = _p()
    pdir = _report(tmp_path, p, _plan(_init(tmp_path, "base", IMPORTED)))
    other = _init(tmp_path, "other", {**RESAVED, "num_hidden_layers": 28, "vocab_size": 151669})
    probs = checks.preflight_same_problems(pdir, p, _plan(other))
    assert len(probs) == 1 and "model_config_sha256(" in probs[0]
