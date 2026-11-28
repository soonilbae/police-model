# SPDX-License-Identifier: Apache-2.0
"""cpt 판 3 구현 회차 C2 시험(docs/tools/cpt.md §15.5·§15.6·§15.11a) — 문서 경계 마스킹 · 시퀀스 첫 BOS · 융합 손실 · 활성값 재계산 · 메모리 식 · 걸음 시간 칸.

A 빠른 묶음(workspace 환경, torch 없음): 파라미터 정체 · 짜기(pack)·문서 머리 · 사전 검사 · 메모리 식(장비 후보 둘) · 장부·trace 꼴.
B CPU 묶음(train-hf 인터프리터 하위 프로세스, GPU 없음): 융합/일반 손실·기울기 동일성(소프트캡 포함 — 음성 대조: 소프트캡을 빼먹은 사본) ·
  활성값 재계산 동일성 · 마스킹(앞 문서를 바꿔도 뒤 문서 손실 같음 — 끔에서는 달라짐, 자기 점검 — 음성 대조: 캐시를 켠 사본) ·
  두 엔진 경로(한 장·분할 1·2 순위) 같은 손실 곡선 · cli 전 경로(마스킹 + 융합 + 재계산 · 시퀀스 첫 BOS 접두).
GPU 가 필요한 것(bf16 대상 모델 첫 걸음 손실 상대 2e-3 · 조각 크기 실측 · 처리량 손실)은 출발 전 점검(회차 C4)·GPU 시험 대기.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from array import array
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
from pmodel_cpt import binidx as BX  # noqa: E402
from pmodel_cpt import checks  # noqa: E402
from pmodel_cpt.engines import lossfn  # noqa: E402
from pmodel_cpt.params import TrainParams  # noqa: E402

LINE = C1.LINE
EOS = C1.EOS
HAS_HF = KF.TRAIN_PY.exists()
needs_hf = pytest.mark.skipif(not HAS_HF, reason="train-hf 인터프리터 없음")
DRIVER = HERE / "c2_driver.py"
FSDP_DRIVER = HERE / "fsdp_driver.py"
SRC = HERE.parent / "src"


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_new_params_default_keep_identity(tmp_path):
    """doc_mask·seq_start_bos·fused_loss 가 기본값이면 params 해시 입력에서 빠짐(판 2·C1 산출 정체 그대로), 값을 주면 듦."""
    out = tmp_path / "o"
    b = C1.make_phased_binidx(out, main=C1._docs(1, 40), anneal=C1._docs(2, 10))
    init = FX.make_fake_checkpoint(out, line=LINE)
    raw = C1.wsd_bundle(out, b, init)["params"]
    ident = checks.params_for_identity(TrainParams.model_validate(raw))
    assert not {"doc_mask", "seq_start_bos", "fused_loss"} & set(ident)
    on = checks.params_for_identity(
        TrainParams.model_validate({**raw, "doc_mask": True, "fused_loss": True})
    )
    assert on["doc_mask"] is True and on["fused_loss"] is True
    # null(사람이 아직 안 정함)은 기본값 none 과 다른 값 — 정체에 듦
    nul = checks.params_for_identity(TrainParams.model_validate({**raw, "seq_start_bos": None}))
    assert "seq_start_bos" in nul and nul["seq_start_bos"] is None


def _lens_stream(lens: list[int], k: int) -> tuple[array, list[int]]:
    """문서마다 접두 k 토큰(900+) + 본문 + 끝(999) — 토큰 값으로 문서·위치를 알아볼 수 있게(문서 d 의 j 번째 = d × 1000 + j)."""
    st = array("i")
    for d, n in enumerate(lens):
        body = [900 + i for i in range(k)] + [d * 1000 + j for j in range(n - k - 1)] + [999]
        st.extend(body)
    return st, [900 + i for i in range(k)]


def test_pack_without_prefix_is_v1_slicing():
    lens = [7, 3, 12, 5, 9]
    st, _ = _lens_stream(lens, 0)
    pk = BX.pack_stream(st, lens, 8, [])
    assert pk["stream"] is st and pk["n_seq"] == len(st) // 8 and pk["tail"] == len(st) % 8
    assert (
        list(pk["doc_starts"]) == [0, 7, 10, 22, 27][: sum(1 for h in [0, 7, 10, 22, 27] if h < 32)]
    )
    assert pk["cover_end"] is None and pk["prefix_inserted"] == 0


def test_pack_with_prefix_keeps_seq_len_and_covers_contiguously():
    """doc_prefix(§15.5): 문서 중간에서 시작하는 시퀀스 머리에 접두를 한 번 붙이고 뒤를 밂 — 시퀀스 길이는 그대로, 원 열은 빈틈·겹침 없이 덮음."""
    lens = [11, 4, 20, 6, 13, 9]
    k = 2
    st, pre = _lens_stream(lens, k)
    seq_l = 8
    seqs = BX.pack_layout(lens, seq_l, k)
    pk = BX.pack_stream(st, lens, seq_l, pre)
    out = pk["stream"]
    assert len(out) == pk["n_seq"] * seq_l
    heads = list(BX.doc_heads(lens))
    prev_end = 0
    for j, (pos, take, n, ins) in enumerate(seqs):
        seq = list(out[j * seq_l : (j + 1) * seq_l])
        assert pos == prev_end  # 이어짐
        prev_end = take + n
        if pos in heads:
            assert not ins and seq == list(st[pos : pos + seq_l])
        else:
            assert ins and seq[:k] == pre and seq[k:] == list(st[take : take + seq_l - k])
            # 접두 안에서 시작(머리 + 1)이면 원 열은 머리 + k 부터(접두가 그 자리를 대신)
            h = max(x for x in heads if x <= pos)
            assert take == max(pos, h + k)
    assert pk["tail"] == len(st) - prev_end
    # 문서 머리 → 학습 열: 그 자리 토큰은 접두 첫 토큰(900)이어야 함(시퀀스 머리에 붙인 접두 포함)
    assert all(out[h] == 900 for h in pk["doc_starts"])
    assert pk["prefix_inserted"] == k * sum(1 for s in seqs if s[3])


def test_pack_start_inside_prefix():
    """시퀀스가 문서 접두 한가운데서 시작하는 경우 — 접두를 다시 붙이고 원 열은 접두 다음부터(접두 토큰이 두 번 들지 않음)."""
    lens = [
        9,
        10,
    ]  # 첫 시퀀스(8) 가 문서 0 의 끝 1 토큰을 남김 → 둘째 시퀀스는 문서 0 끝(위치 8)에서 시작
    st, pre = _lens_stream(lens, 3)
    seqs = BX.pack_layout(lens, 8, 3)
    assert seqs[0] == (0, 0, 8, False)
    assert seqs[1][0] == 8 and seqs[1][3] is True  # 문서 중간(끝 토큰) — 접두 붙임
    lens2 = [8, 12]
    seqs2 = BX.pack_layout(lens2, 8, 3)
    assert seqs2[1] == (8, 8, 8, False)  # 문서 머리에서 시작 — 그대로
    lens3 = [
        7,
        12,
    ]  # 첫 시퀀스가 문서 1 의 접두 첫 토큰(위치 7)까지 → 둘째 시퀀스는 접두 안(위치 8)에서 시작
    seqs3 = BX.pack_layout(lens3, 8, 3)
    assert seqs3[1] == (8, 10, 5, True)
    st3, pre3 = _lens_stream(lens3, 3)
    pk = BX.pack_stream(st3, lens3, 8, pre3)
    assert list(pk["stream"][8:16]) == [900, 901, 902, *st3[10:15]]


@pytest.mark.parametrize("prefix", [[], [7]])
def test_index_doc_starts_equals_assemble(tmp_path, prefix):
    """사후 검사의 독립 재셈(색인만) = 학습 때 assemble 이 낸 문서 머리(구간 있는·없는 binidx, 접두 유무)."""
    out = tmp_path / "o"
    main = [[*prefix, *d] for d in C1._docs(3, 30, mean_len=20)]
    ann = [[*prefix, *d] for d in C1._docs(4, 12, mean_len=20)]
    b = C1.make_phased_binidx(out, main=main, anneal=ann, bos_prefix=prefix)
    asm = BX.assemble_phased(b, 0, 16, 2, prefix=prefix)
    assert list(BX.index_doc_starts(b, 0, 16, 2, prefix)) == list(asm["doc_starts"])
    n = BX.phase_seq_counts(b, 0, 16, prefix)
    assert [n[p["name"]] for p in asm["phases"]] == [p["sequences"] for p in asm["phases"]]
    reg, blk = FX.make_registry(out, name="u-ids"), FX.make_blocklist(out, name="u-blk")
    docs = [[*prefix, *d] for d in C1._docs(5, 25, mean_len=20)]
    u = FX.make_binidx(
        out,
        registry=reg,
        blocklist=blk,
        tokenizer_line=LINE,
        eos=EOS,
        vocab=258,
        datasets={"d": docs},
        name="u",
    )
    au = BX.assemble(u, 0, 16, prefix=prefix)
    assert list(BX.index_doc_starts(u, 0, 16, None, prefix)) == list(au["doc_starts"])
    assert BX.unphased_seq_count(u, 0, 16, prefix) == au["sequences_available"]


def test_boundary_labels_skip_sequence_heads():
    st = array("q", [0, 5, 16, 20, 31, 32, 40])
    assert (
        BX.boundary_labels(st, 48, 16) == 4
    )  # 5·20·31·40(0·16·32 는 시퀀스 머리 — 원래 표지 없음)
    assert BX.boundary_labels(st, 32, 16) == 3


def _world(out: Path, **kw: Any) -> tuple[Path, Path]:
    b = C1.make_phased_binidx(out, main=C1._docs(1, 60), anneal=C1._docs(2, 15), **kw)
    return b, FX.make_fake_checkpoint(out, line=LINE)


def _fails(raw: dict[str, Any], out: Path) -> set[tuple[str, str]]:
    return {(f.item, f.error) for f in checks.precheck(raw, out).failures}


def test_precheck_seq_start_bos_null(tmp_path):
    """접두가 비면(Qwen) null 이어도 none 으로 동작 — 거부 없음. 접두가 있으면(Gemma) null 은 param_value_missing."""
    out = tmp_path / "o"
    b, init = _world(out)
    raw = {**C1.wsd_bundle(out, b, init)["params"], "seq_start_bos": None}
    assert ("params.values_present", "param_value_missing") not in _fails(raw, out)
    out2 = tmp_path / "o2"
    main = [[5, *d] for d in C1._docs(1, 60)]
    ann = [[5, *d] for d in C1._docs(2, 15)]
    b2 = C1.make_phased_binidx(out2, main=main, anneal=ann, bos_prefix=[5])
    init2 = FX.make_fake_checkpoint(out2, line=LINE, meta_extra={"bos": {"prefix_ids": [5]}})
    raw2 = {**C1.wsd_bundle(out2, b2, init2)["params"], "seq_start_bos": None}
    assert ("params.values_present", "param_value_missing") in _fails(raw2, out2)
    raw3 = {**raw2, "seq_start_bos": "doc_prefix"}
    assert ("params.values_present", "param_value_missing") not in _fails(raw3, out2)


def test_precheck_doc_index_needs_unit(tmp_path):
    """마스킹 켬인데 학습 자료가 마스킹 단위(doc_unit = occurrence)를 선언하지 않으면 edges.doc_index 가 거부. 끔이면 보지 않음."""
    out = tmp_path / "o"
    b, init = _world(out, doc_unit=None)
    raw = C1.wsd_bundle(out, b, init)["params"]
    assert ("edges.doc_index", "input_invalid") in _fails({**raw, "doc_mask": True}, out)
    assert not any(i == "edges.doc_index" for i, _ in _fails(raw, out))
    out2 = tmp_path / "o2"
    b2, init2 = _world(out2)
    raw2 = C1.wsd_bundle(out2, b2, init2)["params"]
    assert not any(i == "edges.doc_index" for i, _ in _fails({**raw2, "doc_mask": True}, out2))


def test_precheck_fused_loss_model_types(tmp_path):
    """융합 손실은 동일성 시험을 통과한 구조만 — 가짜 체크포인트(qwen3)는 통과, 모르는 구조는 param_value_not_implemented."""
    out = tmp_path / "o"
    b, init = _world(out)
    raw = {**C1.wsd_bundle(out, b, init)["params"], "fused_loss": True}
    assert ("params.implemented", "param_value_not_implemented") not in _fails(raw, out)
    cfgp = init / "model" / "config.json"
    cfg = json.loads(cfgp.read_text())
    cfgp.chmod(0o644)
    cfgp.write_text(
        json.dumps({**cfg, "model_type": "llama"})
    )  # 모르는 구조(manifest 재해시는 일부러 깨짐 — 이 항목만 봄)
    assert ("params.implemented", "param_value_not_implemented") in _fails(raw, out)
    # ckpt 가 gemma-4-12b 에서 떼어 낸 글자 모델 구조(D2-0769 ① — 동일성 시험 test_fused_loss_identity 통과)
    cfgp.write_text(json.dumps({**cfg, "model_type": "gemma4_unified_text"}))
    assert ("params.implemented", "param_value_not_implemented") not in _fails(raw, out)


def test_memory_formula_fused_and_device_candidates():
    """§15.11a 표(A100 80GB ×8 · H200 ×2, 체크포인팅 켬, seq 8,192, 장당 시퀀스 1)를 식에서 다시 냄 — 융합 손실은 ③ 을 조각 × 어휘 × 12 로."""
    rows = {  # 이름: (P, hidden, 층, 어휘, 묶임) → 계약 표 값(GB, 소수 첫째): A100×8 · H200×2
        "qwen3-8b": ((8_190_000_000, 4096, 36, 151_936, False), (44.7, 93.8)),
        "qwen3.5-9b": ((8_950_000_000, 4096, 32, 248_320, False), (60.4, 114.1)),
        "gemma-4-12b": ((11_910_000_000, 3840, 48, 262_144, True), (62.4, 133.9)),
    }
    for (p, h, layer, v, tie), want in rows.values():
        for n, w in zip((8, 2), want, strict=True):
            kw = {
                "params": p,
                "vocab": v,
                "hidden": h,
                "layers": layer,
                "seq_len": 8192,
                "micro_batch": 1,
                "num_gpus": n,
                "activation_checkpointing": True,
                "tie_embeddings": tie,
                "bf16": True,
            }
            plain = checks.memory_estimate_bytes(**kw)
            fused = checks.memory_estimate_bytes(fused_loss=True, **kw)
            assert round(plain / 1e9, 1) == w
            assert plain - fused == (8192 - lossfn.FUSED_LOSS_CHUNK_TOKENS) * v * 12
    # 판정: H200 ×2 장당 126.9 GB(141 × 0.9) — Gemma-4-12B 는 융합 손실 켬이면 통과, 끔이면 거부
    g = {
        "params": 11_910_000_000,
        "vocab": 262_144,
        "hidden": 3840,
        "layers": 48,
        "seq_len": 8192,
        "micro_batch": 1,
        "num_gpus": 2,
        "activation_checkpointing": True,
        "tie_embeddings": True,
    }
    assert (
        checks.memory_estimate_bytes(**g)
        > 126.9e9
        > checks.memory_estimate_bytes(fused_loss=True, **g)
    )
    # 한 장·끔은 판 1 식 그대로(fused_loss 기본 끔)
    one = {"params": 1000, "vocab": 50, "hidden": 8, "layers": 2, "seq_len": 16, "micro_batch": 2}
    assert checks.memory_estimate_bytes(**one) == 1000 * 16 + 32 * 50 * 12 + 32 * 8 * 2 * 34


def test_ledger_reasons_and_trace_step_seconds(tmp_path):
    """장부 닫힌 목록에 doc_boundary_labels 가 들고, trace 줄에 걸음 시간 칸이 있으면 거부(D2-0576 ② — logs/ 로)."""
    art = tmp_path / "a"
    art.mkdir()
    (art / "measures.json").write_text(
        json.dumps(
            {
                "cpt.ledger": {
                    "in": 10,
                    "out": 6,
                    "dropped": {"beyond_budget": 1, "tail": 1, "doc_boundary_labels": 2},
                }
            }
        )
    )
    assert checks.ledger_closure_problems(art) == []
    (art / "measures.json").write_text(
        json.dumps(
            {
                "cpt.ledger": {
                    "in": 10,
                    "out": 6,
                    "dropped": {"beyond_budget": 1, "tail": 1, "masked": 2},
                }
            }
        )
    )
    assert checks.ledger_closure_problems(art)
    row = {"step": 1, "tokens": 32, "loss": 1.0, "lr": 1e-3, "grad_norm": 0.5, "clipped": False}
    (art / "data_order.json").write_text(json.dumps({k: 0 for k in checks.ORDER_KEYS}))
    (art / "trace.jsonl").write_text(json.dumps(row) + "\n")
    assert not [p for p in checks.trace_problems(art, v3=True) if "trace.shape" in p]
    (art / "trace.jsonl").write_text(json.dumps({**row, "step_seconds": 0.1}) + "\n")
    assert [p for p in checks.trace_problems(art, v3=True) if "걸음 시간" in p]


def test_throughput_median_skips_first_step():
    t = checks.throughput_of([9.0, 1.0, 3.0, 2.0], 1000)
    assert (
        t["step_seconds_median"] == 2.0 and t["tokens_per_s"] == 500.0 and t["steps_measured"] == 3
    )
    assert t["mfu"] is None and t["why_null"]
    assert checks.throughput_of([], 10)["step_seconds_median"] is None


# ───────────────────────────── B. CPU 묶음(train-hf) ─────────────────────────────


def _c2(**a: Any) -> dict[str, Any]:
    env = {**os.environ, "PYTHONPATH": str(SRC), "OMP_NUM_THREADS": "2", "CUDA_VISIBLE_DEVICES": ""}
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", str(DRIVER), json.dumps(a)],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
        cwd="/tmp",
    )
    assert r.returncode == 0, r.stderr[-6000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


#: 동일성 문턱(§15.6 ① — CPU·작은 모델·fp32): 손실·기울기 상대 차 ≤ 1e-5
IDENT = 1e-5


@needs_hf
@pytest.mark.parametrize(
    "arch,tie",
    [
        ("qwen3", True),
        ("qwen3", False),
        ("gemma4", True),
        ("gemma4_wrap", True),
        ("gemma4_unified_text", True),
        ("gemma4_unified_text", False),
    ],
)
def test_fused_loss_identity(arch, tie):
    """융합 손실 = 일반 손실(손실·기울기 상대 ≤ 1e-5), 판 3 일반 손실 합 = transformers 평균 × 표지 수. gemma4 계열은 소프트캡 있음."""
    r = _c2(mode="identity", arch=arch, tie=tie)
    assert (r["softcap"] is not None) == arch.startswith("gemma4")
    assert r["loss_rel_fused"] <= IDENT and r["grad_rel_fused"] <= IDENT, r
    assert r["loss_rel_hf_vs_sum"] <= IDENT and r["grad_rel_hf_vs_sum"] <= IDENT, r


@needs_hf
@pytest.mark.parametrize("arch", ["gemma4", "gemma4_unified_text"])
def test_fused_loss_without_softcap_is_caught(arch):
    """음성 대조(v1 사고): 소프트캡을 빼먹은 융합 손실 사본은 동일성 문턱을 크게 넘음 → 위 시험이 잡음."""
    r = _c2(mode="identity", arch=arch, break_softcap=True)
    assert r["loss_rel_fused"] > 100 * IDENT and r["grad_rel_fused"] > 100 * IDENT, r


@needs_hf
@pytest.mark.parametrize(
    "arch,fused", [("qwen3", False), ("gemma4", True), ("gemma4_unified_text", True)]
)
def test_activation_checkpointing_identity(arch, fused):
    r = _c2(mode="ckpt", arch=arch, fused=fused)
    assert r["loss_rel"] <= IDENT and r["grad_rel"] <= IDENT, r
    assert r["layer_calls"] == [1, 2], (
        r
    )  # 켬이면 역전파에서 층을 한 번 더 계산(실제로 재계산이 걸림)


@needs_hf
@pytest.mark.parametrize(
    "arch,fused",
    [("qwen3", False), ("gemma4", True), ("gemma4_wrap", False), ("gemma4_unified_text", True)],
)
def test_doc_mask_isolates_documents(arch, fused):
    """마스킹 켬: 앞 문서 토큰을 바꿔도 뒤 문서 손실이 같고, 뒤 문서를 따로(위치 0 부터) 계산한 것과 같음. 끔에서는 달라짐(음성 대조).
    경계 표지(앞 문서 끝 → 뒤 문서 첫 토큰) 하나가 빠지고 위치 번호가 뒤 문서 머리에서 0 부터."""
    r = _c2(mode="docmask", arch=arch, fused=fused)
    assert r["masked_change"] <= 1e-6 < r["unmasked_change"], r
    assert r["masked_vs_alone"] <= IDENT, r
    assert r["labels_ignored"] == [17] and r["n_valid"] == 38
    assert r["pos"][:17] == list(range(17)) and r["pos"][17:] == list(range(23))
    assert r["selfcheck"]["ok"] is True


@needs_hf
def test_doc_mask_selfcheck_catches_silent_off():
    """음성 대조: 몸통 호출에 캐시를 켜면 transformers 가 묶인 시퀀스 마스크를 조용히 건너뜀(2026-11-21 실측) — 자기 점검이 실패해야 함."""
    r = _c2(mode="docmask", arch="qwen3", break_cache=True)
    assert r["masked_change"] > 1e-4 and r["selfcheck"]["ok"] is False, r


def _engine(work: Path, **kw: Any) -> dict[str, Any]:
    a = {
        "work": str(work / kw.pop("tag")),
        "init": str(work / "init"),
        "seq_len": 16,
        "micro_batch": 2,
        "grad_accum": 2,
        "steps": 6,
        "dtype": "fp32",
        "device": "cpu",
        **kw,
    }
    env = {
        **os.environ,
        "PYTHONPATH": str(SRC),
        "OMP_NUM_THREADS": "2",
        "CUDA_VISIBLE_DEVICES": "",
        "HF_HUB_OFFLINE": "1",
    }
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-P", str(FSDP_DRIVER), json.dumps(a)],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
        cwd=str(work),
    )
    assert r.returncode == 0, r.stderr[-8000:]
    return json.loads(r.stdout.strip().splitlines()[-1])["res"]


def _curve(res: dict[str, Any]) -> list[float]:
    return [t["loss"] for t in res["trace"]]


def _close(a: list[float], b: list[float], rtol: float) -> bool:
    return len(a) == len(b) and all(
        abs(x - y) <= rtol * max(abs(x), abs(y)) for x, y in zip(a, b, strict=True)
    )


@needs_hf
@pytest.mark.slow
def test_two_engine_paths_same_loss(tmp_path):
    """두 엔진 경로(한 장 hf.train · FSDP 분할 1·2 순위)가 마스킹 + 융합 손실에서 같은 손실 곡선(fp32 — 상대 1e-5)·같은 뺀 표지 수.
    융합 끔과도 같고(정확 계산), 마스킹 끔과는 다름(음성 대조), 판 3 손실 경로의 마스킹 끔·융합 끔은 transformers 평균 경로와 같음."""
    tmp_path.mkdir(exist_ok=True)
    common = {"doc_lens": [5, 9, 13]}
    single = _engine(tmp_path, tag="single", mode="legacy", fused=True, **common)
    w1 = _engine(tmp_path, tag="w1", mode="fsdp", world=1, fused=True, **common)
    w2 = _engine(tmp_path, tag="w2", mode="fsdp", world=2, fused=True, **common)
    nf = _engine(tmp_path, tag="nf", mode="fsdp", world=1, **common)
    off = _engine(tmp_path, tag="off", mode="fsdp", world=1, fused=True)
    leg = _engine(tmp_path, tag="leg", mode="fsdp", world=1)
    for r in (w1, w2, nf):
        assert _close(_curve(single), _curve(r), 1e-5), (_curve(single), _curve(r))
    assert single["labels_dropped"] == w1["labels_dropped"] == w2["labels_dropped"] > 0
    assert single["doc_mask_check"]["ok"] and w2["doc_mask_check"]["ok"]
    assert not _close(_curve(w1), _curve(off), 1e-3)  # 마스킹 끔 → 다른 손실
    assert _close(_curve(off), _curve(leg), 1e-5) and leg["labels_dropped"] is None
    assert all("step_seconds" not in t for t in single["trace"] + w2["trace"])
    assert len(single["step_seconds"]) == len(w2["step_seconds"]) == 6


@needs_hf
@pytest.mark.slow
def test_bf16_two_ranks_doc_mask_within_tolerance(tmp_path):
    """bf16 혼합 정밀: 마스킹 + 융합 손실 2 순위 = 1 순위(§13.5 허용오차 — test_cpt_fsdp 의 RTOL)."""
    from test_cpt_fsdp import RTOL  # noqa: PLC0415

    w1 = _engine(
        tmp_path, tag="b1", mode="fsdp", world=1, fused=True, dtype="bf16", doc_lens=[7, 11]
    )
    w2 = _engine(
        tmp_path, tag="b2", mode="fsdp", world=2, fused=True, dtype="bf16", doc_lens=[7, 11]
    )
    assert _close(_curve(w1), _curve(w2), RTOL), (_curve(w1), _curve(w2))


# ── cli 전 경로(CPU 구동기) ──


def _run(
    bundle: dict[str, Any], out: Path, run_dir: Path, path: str = "fsdp"
) -> subprocess.CompletedProcess:
    os.environ["PMODEL_CPT_TEST_ENGINE_PATH"] = path
    try:
        return C1.run_cli(bundle, out, run_dir)
    finally:
        os.environ.pop("PMODEL_CPT_TEST_ENGINE_PATH", None)


@pytest.fixture(scope="module")
def c2_world(tmp_path_factory):
    if not HAS_HF:
        pytest.skip("train-hf 인터프리터 없음")
    w = tmp_path_factory.mktemp("c2_cpu")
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


def _c2_bundle(out: Path, b: Path, init: Path, tag: str, **over: Any) -> dict[str, Any]:
    bd = C1.wsd_bundle(
        out, b, init, floor="hundredth", names={"final": f"c2-{tag}", "trace": f"c2-{tag}-trace"}
    )
    bd["params"].update(
        {"doc_mask": True, "fused_loss": True, "activation_checkpointing": True, **over}
    )
    return bd


def _read(d: Path, name: str) -> Any:
    return json.loads((d / name).read_text())


def _cli_run(
    w: Path, out: Path, bundle: dict[str, Any], tag: str, path: str = "fsdp"
) -> tuple[Path, Path, dict[str, Any], list[dict[str, Any]]]:
    r = _run(bundle, out, w / "runs" / tag, path)
    assert r.returncode == 0, r.stderr[-6000:] + r.stdout[-2000:]
    st = _read(w / "runs" / tag, "status.json")
    fin, tr = out / st["final"], out / st["trace"]
    rows = [json.loads(x) for x in (tr / "trace.jsonl").read_text().splitlines()]
    return fin, tr, _read(fin, "measures.json"), rows


@pytest.fixture(scope="module")
def on_run(c2_world):
    w, out, init, b = c2_world
    return _cli_run(w, out, _c2_bundle(out, b, init, "fsdp"), "fsdp")


@needs_hf
@pytest.mark.slow
def test_cpu_cli_doc_mask_fused_both_paths(c2_world, on_run):
    """cli 전 경로: 마스킹 + 융합 손실 + 재계산으로 학습 → 사후 검사 통과(경계 수지 cpt.doc_mask_recount 포함).
    한 장 경로와 분할 경로(1·2 순위)가 같은 뺀 표지 수·가까운 손실. trace 에 걸음 시간 칸이 없고 logs/step_seconds.json 에 있음."""
    w, out, init, b = c2_world
    runs = {"fsdp": on_run}
    runs["single"] = _cli_run(w, out, _c2_bundle(out, b, init, "single"), "single", "single")
    runs["fsdp_n"] = _cli_run(
        w, out, _c2_bundle(out, b, init, "fsdpn", num_gpus=2, gpus=2), "fsdp_n", "fsdp_n"
    )
    res = {}
    for path, (_fin, tr, meas, rows) in runs.items():
        dm, led = meas["cpt.doc_mask"], meas["cpt.ledger"]
        assert dm["enabled"] and dm["selfcheck"]["ok"] and dm["seq_start_bos"] == "none"
        assert (
            dm["labels_dropped"] == dm["engine_labels_dropped"] == dm["boundaries_in_trained"] > 0
        )
        assert led["dropped"]["doc_boundary_labels"] == dm["labels_dropped"]
        assert led["in"] == led["out"] + sum(led["dropped"].values())
        assert (
            meas["cpt.loss_path"]["mode"] == "label_sum_over_step"
            and meas["cpt.loss_path"]["fused_loss"]
        )
        assert all("step_seconds" not in x and "clipped" in x for x in rows)
        assert len(_read(tr / "logs", "step_seconds.json")["step_seconds"]) == len(rows)
        assert meas["cpt.throughput"]["step_seconds_median"] > 0
        res[path] = ([x["loss"] for x in rows], dm["labels_dropped"])
    assert res["fsdp"][1] == res["single"][1] == res["fsdp_n"][1]
    for k in ("single", "fsdp_n"):
        assert _close(res["fsdp"][0], res[k][0], 5e-2), (res["fsdp"][0], res[k][0])


@needs_hf
@pytest.mark.slow
def test_cpu_cli_doc_mask_off_differs_and_recount_catches(c2_world, on_run):
    """음성 대조: 같은 자료를 마스킹 끔으로 학습하면 손실 곡선이 다르고 뺀 표지 0. 마스킹 켬 산출의 measure 를 고친 사본은 경계 수지 검사가 잡음."""
    w, out, init, b = c2_world
    _f, _t, meas, rows = _cli_run(w, out, _c2_bundle(out, b, init, "off", doc_mask=False), "off")
    assert meas["cpt.doc_mask"]["labels_dropped"] == 0
    assert "doc_boundary_labels" not in meas["cpt.ledger"]["dropped"]
    on_fin, _tr, _m, on_rows = on_run
    assert not _close([x["loss"] for x in rows], [x["loss"] for x in on_rows], 1e-3)
    p = TrainParams.model_validate(_params_of(on_fin))
    assert checks.doc_mask_recount_problems(on_fin, p, b) == []
    m = _read(on_fin, "measures.json")
    m["cpt.doc_mask"]["engine_labels_dropped"] += 1
    fake = w / "fake_final"
    fake.mkdir(exist_ok=True)
    (fake / "measures.json").write_text(json.dumps(m))
    assert checks.doc_mask_recount_problems(fake, p, b)


def _params_of(art: Path) -> dict[str, Any]:
    from pmodel_cpt._vendor import manifest as M  # noqa: PLC0415

    # R-M1: cache_ignore 인 필수 장비 선언(gpus·gpu_memory_gb)은 본문에 없어 run_context 의 params_ignored 로 채움(단독 postcheck 와 같은 함수)
    return checks.params_of_artifact(art, M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"])


def _init_with_bos(out: Path, src: Path, prefix: list[int]) -> Path:
    """진짜 tiny init 의 가중치·토크나이저를 그대로 두고 checkpoint.json 에 bos.prefix_ids 만 더한 시험 체크포인트(Gemma 꼴 접두 모의)."""
    meta = json.loads((src / "checkpoint.json").read_text())

    def write(p: Path) -> None:
        for rel in ("model", "tokenizer"):
            (p / rel).mkdir()
            for f in sorted((src / rel).iterdir()):
                (p / rel / f.name).write_bytes(f.read_bytes())
        (p / "tokenizer-audit.json").write_bytes((src / "tokenizer-audit.json").read_bytes())
        (p / "checkpoint.json").write_text(json.dumps({**meta, "bos": {"prefix_ids": prefix}}))

    return FX.commit(
        out,
        tool="ckpt",
        name="bos-init",
        type_="checkpoint_hf",
        params={"bos": prefix},
        write=write,
        parents=[],
        tokenizer_line=json.loads((src / "manifest.json").read_text())["tokenizer_line"],
        command="import",
    )


@needs_hf
@pytest.mark.slow
def test_cpu_cli_seq_start_bos_doc_prefix(c2_world):
    """시퀀스 첫 BOS doc_prefix(§15.5): 접두 있는 자료에서 문서 중간 시작 시퀀스마다 접두가 붙어 학습 — 사후 검사(순서 재계산·일정 재계산·경계 수지) 통과,
    measure 의 seq_start_bos = doc_prefix · 붙인 토큰 > 0 · 장부 닫힘. null 이면 시작 전 거부(param_value_missing)."""
    w, out, init, _b = c2_world
    line, sep = C1._init_line_sep(init)
    pfx = [3]
    binit = _init_with_bos(out, init, pfx)
    b = C1.make_phased_binidx(
        out,
        eos=sep,
        line=line,
        name="blend-bos",
        bos_prefix=pfx,
        main=[[*pfx, *d] for d in C1._docs(21, 120, eos=sep, mean_len=12)],
        anneal=[[*pfx, *d] for d in C1._docs(22, 30, eos=sep, mean_len=12)],
    )
    r0 = _run(_c2_bundle(out, b, binit, "bosnull", seq_start_bos=None), out, w / "runs" / "bosnull")
    assert (
        r0.returncode == 2
        and _read(w / "runs" / "bosnull", "status.json")["error_type"] == "param_value_missing"
    )
    r = _run(_c2_bundle(out, b, binit, "bos", seq_start_bos="doc_prefix"), out, w / "runs" / "bos")
    assert r.returncode == 0, r.stderr[-6000:] + r.stdout[-2000:]
    st = _read(w / "runs" / "bos", "status.json")
    meas = _read(out / st["final"], "measures.json")
    dm, led = meas["cpt.doc_mask"], meas["cpt.ledger"]
    assert dm["seq_start_bos"] == "doc_prefix" and dm["prefix_tokens_inserted"] > 0
    assert (
        led["out"] + dm["prefix_tokens_inserted"] + dm["labels_dropped"] == meas["cpt.tokens_seen"]
    )
    assert led["in"] == led["out"] + sum(led["dropped"].values())
    meta = _read(out / st["final"], "checkpoint.json")
    assert meta["bos"] == {"prefix_ids": pfx}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ── C1 판 3 경로 보존(C2 손잡이 기본값) — 옛 코드(C1 병합 뒤 HEAD b4f13e8) 골든 ──

GOLDEN_V3 = HERE / "fixtures" / "c2_v3path_golden.json"
V3_FILES = (
    ("final", "model/model.safetensors"),
    ("final", "model/config.json"),
    ("final", "checkpoint.json"),
    ("trace", "data_order.json"),
)


def v3path_hashes(w: Path, src: Path | None = None) -> dict[str, Any]:
    """구간 있는 binidx + wsd(C1 의 판 3 경로), C2 손잡이 기본값 — 산출 파일 sha256·params 해시. trace 는 걸음 시간 칸을 뺀 줄로 다시 써서 잼
    (C2 가 그 칸을 logs/ 로 옮김 — D2-0576 ②. 옛 코드 산출에서 빼고 다시 쓴 바이트 = 새 코드 산출 바이트여야 함)."""
    out = w / "output"
    out.mkdir(parents=True)
    init = C1.real_init(w, out)
    line, sep = C1._init_line_sep(init)
    b = C1.make_phased_binidx(
        out,
        eos=sep,
        line=line,
        main=C1._docs(31, 100, eos=sep, mean_len=30),
        anneal=C1._docs(32, 25, eos=sep, mean_len=30),
    )
    bd = C1.wsd_bundle(out, b, init, floor="tenth", names={"final": "v3", "trace": "v3-trace"})
    r = C1.run_cli(bd, out, w / "runs" / "v3", src=src)
    assert r.returncode == 0, r.stderr[-6000:] + r.stdout[-2000:]
    st = _read(w / "runs" / "v3", "status.json")
    got: dict[str, Any] = {}
    for role, rel in V3_FILES:
        got[f"{role}/{rel}"] = _sha(out / st[role] / rel)
    rows = [json.loads(x) for x in (out / st["trace"] / "trace.jsonl").read_text().splitlines()]
    norm = "".join(
        json.dumps({k: v for k, v in r.items() if k != "step_seconds"}, sort_keys=True) + "\n"
        for r in rows
    )
    got["trace/trace.jsonl(걸음 시간 칸 뺌)"] = hashlib.sha256(norm.encode()).hexdigest()
    for role in ("final", "trace"):
        got[f"{role}/params_hash"] = _read(out / st[role], "manifest.json")["params_hash"]
    return got


@needs_hf
@pytest.mark.slow
def test_cpu_v3_path_bytes_equal_c1_code_golden(tmp_path):
    """C1 의 판 3 경로(구간 + wsd)에서 C2 손잡이가 기본값이면 학습 산출(가중치·checkpoint.json·data_order·trace 줄)과 params 해시가 C1 코드와 같다.
    trace 는 걸음 시간 칸만 빠짐(골든은 옛 코드 산출에서 그 칸을 빼고 다시 쓴 바이트). 골든 만들기: 이 파일을 python 으로 <옛 src> <작업 폴더>."""
    want = json.loads(GOLDEN_V3.read_text())
    got = v3path_hashes(tmp_path)
    assert got == want["hashes"], {
        k: (got.get(k), v) for k, v in want["hashes"].items() if got.get(k) != v
    }


if __name__ == "__main__":  # 골든 만들기: python test_cpt_c2.py <옛 src 경로> <작업 폴더>
    import shutil

    src_old, work = Path(sys.argv[1]), Path(sys.argv[2])
    shutil.rmtree(work, ignore_errors=True)
    doc = json.dumps(v3path_hashes(work, src=src_old), indent=1, sort_keys=True, ensure_ascii=False)
    print(doc)  # noqa: T201 — 골든 만들기 출력
