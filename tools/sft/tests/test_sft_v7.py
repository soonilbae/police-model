# SPDX-License-Identifier: Apache-2.0
"""sft 판 7 문안 · 계약 판 2 자기 시험(docs/tools/sft.md §42 — 구현 회차 SFT-impl-A) — 구현자의 최소 시험. Gemma 고정물 시험 G-1~G-15 는 test-engineer 몫(§42.12).

A 빠른 묶음(workspace 환경, torch 없음): 틀 표 tpl-marks-2 · BOS 규칙 · ㉳-나 (ⅰ) 합성 사본 · kernel_determinism · evcond-1 칸 하나씩 · 출처별 보고 · 판정 ④⑥⑩①.
B Gemma 묶음(train-hf + 반입 산출 gemma-4-12b-it·gemma-4-12b 의 토크나이저 — 없으면 건너뜀): R′ 꼴 셋 · gen_head_extra 빈 글 · BOS 두 번 ·
  표시 옮긴 사본 · ㉳ 넓힘(진짜 두 tokenizer.json · 순서 바꾼 사본 · id 열이 갈리는 기록) · 점검 ⑩ 대조 본체와 라벨 손잡이 넷.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import chat as C  # noqa: E402
from pmodel_sft import checks  # noqa: E402
from pmodel_sft import data as D  # noqa: E402
from pmodel_sft import preflight as PF  # noqa: E402
from pmodel_sft.params import KERNEL_TOLERANCE_ONE_GPU, SftParams  # noqa: E402

GEMMA_IT_SHA = "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4"


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_marks_table_v2_rows():
    t = C.marks_table()
    assert t["rule"] == C.RULE == "tpl-marks-2" and C.marks_ref().startswith("tpl-marks-2:")
    q = t["entries"][FX.QWEN3_TEMPLATE_SHA]
    g = t["entries"][GEMMA_IT_SHA]
    assert (q["turn_end"], q["gen_head_extra"]) == ("<|im_end|>", "")
    assert (g["turn_end"], g["gen_head_extra"]) == ("<turn|>", "<|channel>thought\n<channel|>")
    # Qwen 표시 사본 바이트는 판 1 그대로(G-10 — 렌더·가림·id 불변의 재료)
    assert q["marked_sha256"] == "822f3d46ed9ae8e37e2f1ae588702aeccf8210f79a5732b0c5e9b3fa907e9267"


def test_bos_rule_and_once():
    assert C.with_bos([105, 7], [2]) == ([2, 105, 7], 1)
    assert C.with_bos([2, 105], [2]) == ([2, 105], 0)
    assert C.with_bos([105], []) == ([105], 0) and C.with_bos([105], None) == ([105], 0)
    assert not C.bos_once_problem([2, 105], [2])
    assert C.bos_once_problem([2, 2, 105], [2])  # 두 번
    assert C.bos_once_problem([105], [2])  # 접두로 시작하지 않음
    assert not C.bos_once_problem([2, 2], []) and not C.bos_once_problem([2, 2], None)


def _tok_json(d: Path, merges: list[list[str]], **model_extra) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    j = {
        "model": {"type": "BPE", "merges": merges, "vocab": {"a": 0}, **model_extra},
        "pre_tokenizer": None,
        "normalizer": None,
    }
    (d / "tokenizer.json").write_text(json.dumps(j), encoding="utf-8")
    return d


def test_tokenizer_rule_widening_subset(tmp_path):
    full = [["a", "b"], ["c", "d"], ["e", "f"], ["g", "h"]]
    base = _tok_json(tmp_path / "base", full)
    inst = _tok_json(tmp_path / "inst", [full[0], full[1], full[3]])  # 한 줄 뺌(순서 같음)
    probs, info = checks.tokenizer_rule_check(base, inst)
    assert probs == [] and info == {"merges_equal": False, "only_init": 1, "only_source": 0}
    probs, info = checks.tokenizer_rule_check(inst, base)  # 반대 방향도 (ⅰ)
    assert probs == [] and info["only_source"] == 1
    # 음성 대조: 공통 줄 순서 바꿈 · 다른 줄로 바꿈 · model 의 병합·어휘 밖 칸 다름
    swapped = _tok_json(tmp_path / "sw", [full[1], full[0], full[3]])
    assert "model.merges" in checks.tokenizer_rule_check(base, swapped)[0][0]
    other = _tok_json(tmp_path / "ot", [full[0], ["x", "y"], full[2], full[3]])
    assert checks.tokenizer_rule_check(base, other)[0]
    rest = _tok_json(tmp_path / "rest", full, byte_fallback=True)
    pr = checks.tokenizer_rule_check(base, rest)[0]
    assert len(pr) == 1 and "model.rest" in pr[0]
    assert checks.tokenizer_rule_check(base, base) == (
        [],
        {"merges_equal": True, "only_init": None, "only_source": None},
    )


def _params(**kw) -> dict:
    ref = {"ref": "x", "content_id": "merkle:sha256:" + "a" * 64, "path": "<output>/x"}
    return {
        "records": ref,
        "init": ref,
        "lr": 1e-5,
        "epochs": 1,
        "records_per_step": 4,
        "schedule": {"warmup_share": 0.0, "decay": "linear", "floor_share": 0.0},
        "seq_len": 64,
        "seed": 0,
        "gpu_memory_gb": 80.0,
        **kw,
    }


def test_kernel_determinism_param():
    with pytest.raises(Exception) as e:  # noqa: PT011 — pydantic ValidationError
        SftParams.model_validate(_params(kernel_determinism="tolerance"))
    assert KERNEL_TOLERANCE_ONE_GPU in str(e.value) and "sft.training.kernel_determinism" in str(
        e.value
    )
    a = SftParams.model_validate(_params(num_gpus=2, records_per_step=4))
    b = SftParams.model_validate(
        _params(num_gpus=2, records_per_step=4, kernel_determinism="bitwise")
    )
    t = SftParams.model_validate(
        _params(num_gpus=2, records_per_step=4, kernel_determinism="tolerance")
    )
    assert "kernel_determinism" not in checks.params_for_identity(a)  # 기본값이면 정체에서 빠짐
    assert checks.params_digest(a) == checks.params_digest(b)
    assert checks.params_digest(t) != checks.params_digest(a)
    assert checks.pilot_digest(t) != checks.pilot_digest(a)
    assert checks.kernel_deterministic(a) and not checks.kernel_deterministic(t)


def test_equipment_kernel_field(tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "config.json").write_text('{"model_type": "qwen3"}', encoding="utf-8")
    plan = SimpleNamespace(init_dir=tmp_path, src_m={"tokenizer_line": "sha256:" + "b" * 64})
    a = SftParams.model_validate(_params(num_gpus=2))
    t = SftParams.model_validate(_params(num_gpus=2, kernel_determinism="tolerance"))
    assert "kernel_determinism" not in checks.equipment_of(a, plan)  # 칸 없음 = bitwise
    assert checks.equipment_of(t, plan)["kernel_determinism"] == "tolerance"
    rep = tmp_path / "rep"
    rep.mkdir()
    for eq_p, run_p, bad in ((a, t, True), (t, t, False), (a, a, False)):
        (rep / "report.json").write_text(
            json.dumps(
                {
                    "inputs": {"records": run_p.records.content_id},
                    "equipment": checks.equipment_of(eq_p, plan),
                }
            ),
            encoding="utf-8",
        )
        probs = checks.preflight_same_problems(rep, run_p, plan)
        assert bool(probs) == bad and (not bad or "kernel_determinism" in probs[0])


def _eval_art(d: Path, name: str, *, suite: str = "s1", model: str = "m", drop: tuple = (), **over):
    """합성 eval_results 산출(bundle·measures·manifest) — evcond-1 칸만. 기본 꼴 = 실제 기준 A0m(정책 best_effort · 사유 null 이 적힘).
    drop = eval.determinism 에서 뺄 칸(후보 평가 기본 required 꼴은 정책·사유 칸이 없음)."""
    d.mkdir(parents=True)
    bundle = {
        "eval_suite_content_id": f"merkle:sha256:{hashlib.sha256(suite.encode()).hexdigest()}",
        "model_content_id": model,
        "dropped_items": [],
        "render": {
            "id": "render-7",
            "ans_inst_sha256": "a" * 64,
            "chat_template_sha256": GEMMA_IT_SHA,
            "thinking": {"mode": "off", "method": "template_kwarg", "value": "enable_thinking"},
        },
        "extract_ref": "extract-2",
        "harness_version": "eval-3",
        "chance": 0.25,
        "gen_config": {"max_tokens": 2048, "temperature": 0, "seed": 0},
        "seeds": [0],
    }
    meas = {
        "eval.ledger": {"in": 299, "out": 299},
        "eval.fewshot": None,
        "eval.determinism": {
            "engine": "vllm",
            "batch": 64,
            "tensor_parallel": 1,
            "prefix_caching": False,
            "batch_invariant": True,
            "batch_invariant_policy": "best_effort",
            "batch_invariant_reason": None,
            "turn_end_stop": {"id": 106},
        },
        "eval.generation": {
            "by_task": {
                "t1": {"n": 100, "extract_fail_rate": 0.1, "truncated_rate": 0.0},
                "t2": {"n": 300, "extract_fail_rate": 0.2, "truncated_rate": 0.05},
            }
        },
        "eval.n": 400,
    }
    man = {
        "name": name,
        "producer": {"engine_versions": {"vllm": "0.28.0"}},
        "tokenizer_line": "sha256:" + "c" * 64,
    }
    for k in drop:
        meas["eval.determinism"].pop(k)
    for k, v in over.items():  # 경로 "파일:점.경로" = 값
        f, path = k.split("__", 1)
        doc = {"bundle": bundle, "measures": meas, "manifest": man}[f]
        keys = path.split("__")
        cur = doc
        for kk in keys[:-1]:
            cur = cur[kk]
        cur[keys[-1]] = v
    (d / "bundle.json").write_text(json.dumps(bundle), encoding="utf-8")
    (d / "measures.json").write_text(json.dumps(meas), encoding="utf-8")
    return d, man


def _ckpt_bos(d: Path, bos) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    (d / "checkpoint.json").write_text(json.dumps({"bos": {"prefix_ids": bos}}), encoding="utf-8")
    return d


EVCOND_OVERRIDES = {
    "bundle.dropped_items": (
        "bundle__dropped_items",
        [{"item_id": "q1", "reason": "prompt_too_long"}],
    ),
    "measures eval.ledger.in": ("measures__eval.ledger__in", 298),
    "measures eval.ledger.out": ("measures__eval.ledger__out", 298),
    "bundle.render.id": ("bundle__render__id", "render-3"),
    "bundle.render.ans_inst_sha256": ("bundle__render__ans_inst_sha256", "b" * 64),
    "bundle.render.chat_template_sha256": ("bundle__render__chat_template_sha256", "d" * 64),
    "bundle.render.thinking.mode": ("bundle__render__thinking__mode", "on"),
    "bundle.render.thinking.method": ("bundle__render__thinking__method", "system_prompt"),
    "bundle.render.thinking.value": ("bundle__render__thinking__value", "x"),
    "measures eval.fewshot": ("measures__eval.fewshot", {"k": 5}),
    "bundle.extract_ref": ("bundle__extract_ref", "extract-1"),
    "bundle.harness_version": ("bundle__harness_version", "eval-2"),
    "bundle.chance": ("bundle__chance", 0.2),
    "bundle.gen_config.max_tokens": ("bundle__gen_config__max_tokens", 512),
    "bundle.gen_config.temperature": ("bundle__gen_config__temperature", 0.7),
    "bundle.gen_config.seed": ("bundle__gen_config__seed", 1),
    "bundle.seeds": ("bundle__seeds", [0, 1]),
    "measures eval.determinism.engine": ("measures__eval.determinism__engine", "hf"),
    "measures eval.determinism.batch": ("measures__eval.determinism__batch", 32),
    "measures eval.determinism.tensor_parallel": ("measures__eval.determinism__tensor_parallel", 2),
    "measures eval.determinism.prefix_caching": (
        "measures__eval.determinism__prefix_caching",
        True,
    ),
    "measures eval.determinism.batch_invariant": (
        "measures__eval.determinism__batch_invariant",
        False,
    ),
    "measures eval.determinism.turn_end_stop.id": (
        "measures__eval.determinism__turn_end_stop__id",
        1,
    ),
    "manifest producer.engine_versions": ("manifest__producer__engine_versions", {"vllm": "0.29"}),
    "manifest tokenizer_line": ("manifest__tokenizer_line", "sha256:" + "e" * 64),
}


def test_evcond_every_required_field(tmp_path):
    ref = _eval_art(tmp_path / "ref", "ref")
    pb, rb = _ckpt_bos(tmp_path / "pm", [2]), _ckpt_bos(tmp_path / "cs", [2])
    same = _eval_art(tmp_path / "same", "pilot")
    assert checks.evcond_problems([same], [ref], a_bos_dir=pb, b_bos_dir=rb) == []
    # 「필수 같음」 칸 전부를 하나씩 바꾼 짝 → 그 칸 이름(표 = 계약 §42.17 — 상수와 시험 목록이 같은지도)
    names = [n for _g, n, _f, _p in checks.EVCOND_REQUIRED if n != "bundle.eval_suite_content_id"]
    assert sorted(names) == sorted(EVCOND_OVERRIDES)
    for i, (name, (path, val)) in enumerate(EVCOND_OVERRIDES.items()):
        bad = _eval_art(tmp_path / f"b{i}", "pilot", **{path: val})
        probs = checks.evcond_problems([bad], [ref], a_bos_dir=pb, b_bos_dir=rb)
        assert len(probs) == 1 and name in probs[0], (name, probs)
    # 「보고」 칸만 다름 → 통과(멈추지 않음)
    rep = _eval_art(
        tmp_path / "rep",
        "pilot",
        **{"measures__eval.generation__by_task__t1__extract_fail_rate": 0.9},
    )
    assert checks.evcond_problems([rep], [ref], a_bos_dir=pb, b_bos_dir=rb) == []
    # BOS 접두 다름 · 읽지 못함
    assert (
        "BOS"
        in checks.evcond_problems(
            [same], [ref], a_bos_dir=_ckpt_bos(tmp_path / "old", []), b_bos_dir=rb
        )[0]
    )
    assert checks.evcond_problems([same], [ref], a_bos_dir=pb, b_bos_dir=None)
    # 〔정정 2026-11-30 · D2-0837〕 칸 없음 정규화: 정책 칸은 대조 밖(후보 칸 없음 ↔ 기준 best_effort · 적용값 둘 다 true → 통과)
    cand = _eval_art(
        tmp_path / "cand", "pilot", drop=("batch_invariant_policy", "batch_invariant_reason")
    )
    assert checks.evcond_problems([cand], [ref], a_bos_dir=pb, b_bos_dir=rb) == []
    pol = _eval_art(
        tmp_path / "pol", "pilot", **{"measures__eval.determinism__batch_invariant_reason": "x"}
    )
    assert checks.evcond_problems([pol], [ref], a_bos_dir=pb, b_bos_dir=rb) == []
    # turn_end_stop: 한쪽만 칸 있음 → 어긋남 · 둘 다 없음 → 통과
    nts = _eval_art(tmp_path / "nts", "pilot", drop=("turn_end_stop",))
    pr = checks.evcond_problems([nts], [ref], a_bos_dir=pb, b_bos_dir=rb)
    assert len(pr) == 1 and "turn_end_stop.id" in pr[0], pr
    nts2 = _eval_art(tmp_path / "nts2", "ref", drop=("turn_end_stop",))
    assert checks.evcond_problems([nts], [nts2], a_bos_dir=pb, b_bos_dir=rb) == []
    # batch_invariant 는 정규화하지 않음 — 칸이 없으면(둘 다 없어도) 어긋남
    nbi = _eval_art(tmp_path / "nbi", "pilot", drop=("batch_invariant",))
    nbi2 = _eval_art(tmp_path / "nbi2", "ref", drop=("batch_invariant",))
    pr = checks.evcond_problems([nbi], [nbi2], a_bos_dir=pb, b_bos_dir=rb)
    assert len(pr) == 1 and "batch_invariant" in pr[0], pr
    eng = checks.gen_rates([cand])["engine_setting"]
    assert eng == [
        {"name": "pilot", "batch_invariant_policy": "required", "batch_invariant_reason": None}
    ]
    r = checks.gen_rates([ref])
    assert r["extract_fail_rate"] == pytest.approx(0.175) and r["truncated_rate"] == pytest.approx(
        0.0375
    )
    assert r["n"] == 400 and r["abstain_rate"] is None  # 없음은 0 이 아님


def test_by_source_sums_and_none_row():
    sv = D.Survey()
    sv.used = ["a", "b", "c"]
    sv.too_long = ["d"]
    sv.lengths = {"a": 10, "b": 20, "c": 30}
    sv.n_loss = {"a": 3, "b": 5, "c": 7}
    sv.source = {"a": "law", "b": "law", "c": None, "d": "qa"}
    bs = D.by_source(sv)
    assert sorted(bs) == ["law", "none", "qa"]
    assert sum(v["records"] for v in bs.values()) == 3
    assert sum(v["response_tokens"]["sum"] for v in bs.values()) == 15
    assert bs["law"]["prompt_tokens"] == {"p50": 7, "p90": 15, "max": 15}
    assert bs["qa"] == {
        "records": 0,
        "tokens": {"p50": None, "p90": None, "max": None},
        "prompt_tokens": {"p50": None, "p90": None, "max": None},
        "response_tokens": {"sum": 0, "p50": None, "p90": None, "max": None},
        "response_share": None,
        "dropped_long": 1,
    }


def _detail_ok() -> dict:
    return {
        "①": {
            "problem_records": 0,
            "too_long_share": 0.0,
            "too_long_max": D.TOO_LONG_MAX_V1,
            "by_source_balance": {
                "records_sum": 3,
                "records_used": 3,
                "response_sum": 9,
                "cache_loss_tokens": 9,
            },
        },
        "②": {"rel_diff": 0.0, "tolerance": 2e-3},
        "③": {},
        "④": {
            "pack": {"ok": True},
            "mask": {"ok": True},
            "window": {"window_layers": 40, "sliding_window": 1024, "boundaries": 1},
        },
        "⑤": {"problems": []},
        "⑥": {"problems": [], "render": {"ok": True}, "merge_roundtrip": {"rows": 32}},
        "⑦": {"memory": {"measured": False}, "mfu": 0.4},
        "⑧": {"applicable": False},
        "⑨": {"status": "not_run"},
        "⑩": {"problems": [], "sequences": 2},
    }


def test_judge_v7_conditions():
    v, _ = PF.judge(_detail_ok())
    assert v["①"] == v["④"] == v["⑥"] == v["⑩"] == "pass" and list(v) == list(PF.CHECK_IDS)
    for key, mut, check in (
        (
            "④",
            lambda d: d["④"]["window"].update(boundaries=0),
            "④",
        ),  # 창 층 · 경계 없음 = 증명 재료 없음
        ("⑥", lambda d: d["⑥"].pop("merge_roundtrip"), "⑥"),  # 왕복을 재지 않음
        ("⑥", lambda d: d["⑥"]["problems"].append("merge-rt-1 (다)"), "⑥"),
        ("⑩", lambda d: d["⑩"].update(sequences=0), "⑩"),
        ("⑩", lambda d: d["⑩"]["problems"].append("ⓐ"), "⑩"),
        ("①", lambda d: d["①"]["by_source_balance"].update(cache_loss_tokens=8), "①"),
        ("①", lambda d: d["①"].pop("by_source_balance"), "①"),
    ):
        d = _detail_ok()
        mut(d)
        v, why = PF.judge(d)
        assert v[check] == "fail", (key, why)
    d = _detail_ok()
    d["④"]["window"] = {"window_layers": 0, "sliding_window": None, "boundaries": 0}
    assert PF.judge(d)[0]["④"] == "pass"  # 창 층 없는 구조(Qwen3)는 경계 조건 없음


def test_merge_loss_tolerance_formula():
    """〔§42.23 ② — D2-0875〕 τ = max(2e-3, min(0.1 × 어댑터 효과, 1e-2)) — 왕복 (가)·점검 ⑧ 이 같이 부르는 함수 하나."""
    t = PF.merge_loss_tolerance
    # 효과 0(어댑터 효과 없음) → 바닥 2e-3 · 끈 손실을 못 잼 → 바닥(없음 ≠ 넓힘)
    assert t(1.0, 1.001, 1.0) | {} == {
        "rel": pytest.approx(1e-3),
        "adapter_effect": 0.0,
        "tol": 2e-3,
        "judged_by": "floor",
        "ok": True,
    }
    z = t(1.0, 1.003, None)
    assert z["tol"] == 2e-3 and z["judged_by"] == "floor" and z["adapter_effect"] is None
    assert not z["ok"]
    # 비율 항: 학습한 어댑터(효과 5%) — bf16 반올림 수준(3e-3)은 통과, 배율 빠뜨림(효과 절반 → 2.5e-2)은 실패
    r = t(0.58, 0.58 * (1 + 3.06e-3), 0.58 * 1.05)
    assert r["judged_by"] == "ratio" and r["tol"] == pytest.approx(5e-3) and r["ok"]
    assert not t(0.58, 0.58 * 1.025, 0.58 * 1.05)["ok"]
    # 상한: 효과가 커도(80%) 1e-2 를 넘으면 실패
    c = t(0.58, 0.58 * 1.011, 0.58 * 1.8)
    assert c["judged_by"] == "cap" and c["tol"] == 1e-2 and not c["ok"]
    assert t(0.58, 0.58 * 1.009, 0.58 * 1.8)["ok"]
    # 잰 값이 없으면 통과 아님
    assert not t(None, 1.0, 1.0)["ok"] and not t(1.0, None, 1.0)["ok"]


def test_judge_c8_uses_formula():
    """점검 ⑧ 판정이 detail 의 loss_init 으로 허용식을 다시 셈(옛 고정 2e-3 이 아님)."""
    d = _detail_ok()
    d["⑧"] = {
        "applicable": True,
        "loss_adapter": 0.58,
        "loss_merged": 0.58 * 1.003,
        "loss_init": 0.58 * 1.05,
    }
    assert PF.judge(d)[0]["⑧"] == "pass"
    d["⑧"]["loss_init"] = None  # 효과를 못 재면 바닥 2e-3 → 3e-3 은 실패
    assert PF.judge(d)[0]["⑧"] == "fail"
    d["⑧"].update(loss_init=0.58 * 1.05, loss_merged=0.58 * 1.025)  # 배율 빠뜨림 꼴
    v, why = PF.judge(d)
    assert v["⑧"] == "fail" and "ratio" in why["⑧"]


def test_resume_check_per_step_report():
    """〔§42.24 — D2-0884〕 ⑤ tolerance 판 두 겹: (ㄱ) 재개 첫 걸음 ≤ 1e-4 · (ㄴ) 토큰 수 같음·학습률 ≤ 1e-6 · (ㄷ) 이후 걸음 ≤ 1e-2.
    음성 대조 셋(첫 걸음 2e-4 · 토큰 수 다름 · 이후 걸음 2e-2) 실패 · 첫 걸음 0·이후 3e-3(점검 3차 꼴) 통과 · tokens 칸 없음 = 통과 아님."""
    run = [{"step": s, "loss": 1.0, "grad_norm": 2.0, "lr": 1e-5, "tokens": 100} for s in (4, 5, 6)]
    # 〔C-fp — sft.md §42.36〕 손실 겹만 보는 합성 대조 — 「저장·되살린 지문 같음」을 넘김(지문 겹 자체는 cpt test_cpt_cfp.py · 공용 몸)
    doc = {
        "fp": "state-fp-1",
        "rank": 0,
        "world": 1,
        "step": 3,
        "categories": dict.fromkeys(("weights", "optim", "optim_groups", "rng", "data", "data_next"), "h"),
        "n_tensors": {"weights": 1, "optim": 3},
    }
    fp = {"saved": {"0": doc}, "restored": {"0": doc}, "problems": []}

    def resumed(**over):
        out = [dict(r) for r in run]
        for st, kv in over.items():
            out[int(st) - 4].update(kv)
        return out

    ok = PF._resume_check(run, resumed(**{"6": {"loss": 1.003}}), 3, 6, exact=False, state_fp=fp)
    assert ok["problems"] == [] and ok["judged_by"] is None and ok["first_step_rel"] == 0.0
    assert ok["per_step"]["6"]["rel"] == pytest.approx(3e-3) and ok["per_step"]["4"]["tokens_same"]
    assert ok["tolerance"] == {"first_step": 1e-4, "later_steps": 1e-2, "lr": 1e-6}
    for over, layer in (
        ({"4": {"loss": 1.0002}}, "first_step"),
        ({"5": {"tokens": 101}}, "tokens"),
        ({"6": {"loss": 1.02}}, "later_steps"),
        ({"5": {"lr": 1.00001e-5}}, "lr"),
    ):
        res = PF._resume_check(run, resumed(**over), 3, 6, exact=False, state_fp=fp)
        assert res["problems"] and res["judged_by"] == [layer], (layer, res)
        assert PF.judge({**_detail_ok(), "⑤": res})[0]["⑤"] == "fail"
    no_tok = [{k: v for k, v in r.items() if k != "tokens"} for r in run]
    assert PF._resume_check(no_tok, no_tok, 3, 6, exact=False, state_fp=fp)["judged_by"] == [
        "tokens"
    ]
    # 한 장 바이트 대조는 그대로(0.0 요구)
    assert PF._resume_check(
        run, resumed(**{"6": {"loss": 1.0 + 1e-12}}), 3, 6, exact=True, state_fp=fp
    )["problems"]
    # 〔C-fp〕 바이트 대조에도 두 run 원값(16진)이 실림(재판정 재료)
    by = PF._resume_check(run, resumed(), 3, 6, exact=True, state_fp=fp)
    assert by["judged_by"] is None and all(v["bytes_same"] for v in by["per_step"].values())
    # sft 는 여러 장 전체 학습이어도 이후 걸음 판정 유지(D2-1162 ①) — 지문 겹은 더해짐
    reg = PF.RC.regime_of(
        exact=False, training_method="full", num_gpus=8, later_report_allowed=False
    )
    res = PF._resume_check(
        run, resumed(**{"6": {"loss": 1.02}}), 3, 6, exact=False, regime=reg, state_fp=fp
    )
    assert res["judged_by"] == ["later_steps"]


def test_pack_probe_selection():
    sv = D.Survey()
    sv.used = [f"r{i}" for i in range(6)]
    sv.lengths = {"r0": 10, "r1": 10, "r2": 90, "r3": 20, "r4": 95, "r5": 15}
    got = PF.pack_probe_ids(sv, 0, 128, 64)
    assert got["long_in_mix"] == 2 and got["long_in_pack"] == 1 and len(got["ids"]) == 2
    assert sv.lengths[got["ids"][1]] > 64 and sum(sv.lengths[r] for r in got["ids"]) <= 128
    assert PF.pack_probe_ids(sv, 0, 128, 64) == got  # 결정적
    none = PF.pack_probe_ids(sv, 0, 128, None)
    assert none["long_in_pack"] == 0 and len(none["ids"]) == 2


# ───────────────────────────── B. Gemma 묶음 ─────────────────────────────


def _gemma_dirs() -> tuple[Path, Path] | None:
    """반입 산출(출력 루트 — env PMODEL_SFT_GEMMA_OUTPUT 또는 저장소 output/)에서 새 반입 판(bos 접두 [2])의 지시·기반 짝. 없으면 None.
    PMODEL_OUTPUT 를 쓰지 않는 까닭: 그 env 는 다른 시험의 하위 프로세스(단독 사후 검사의 입력 찾기)에 새어 출력 루트를 바꿈."""
    root = Path(os.environ.get("PMODEL_SFT_GEMMA_OUTPUT") or (HERE.parents[2] / "output")) / "ckpt"

    def pick(name: str, want_tpl: bool) -> Path | None:
        for d in sorted((root / name).glob("[0-9a-f]*")):
            try:
                bos = json.loads((d / "checkpoint.json").read_text(encoding="utf-8"))["bos"]
            except (OSError, ValueError, KeyError):
                continue
            tpl = d / "tokenizer" / "chat_template.jinja"
            ok_tpl = (not want_tpl) or (
                tpl.is_file() and hashlib.sha256(tpl.read_bytes()).hexdigest() == GEMMA_IT_SHA
            )
            if bos.get("prefix_ids") == [2] and ok_tpl:
                return d
        return None

    it, base = pick("model-ckpt.gemma-4-12b-it", True), pick("model-ckpt.gemma-4-12b", False)
    return (it, base) if it and base and FX.TRAIN_PY.exists() else None


needs_gemma = pytest.mark.skipif(
    _gemma_dirs() is None,
    reason="train-hf 또는 반입 산출 gemma-4-12b-it·gemma-4-12b(새 반입 판)가 출력 루트에 없음 — PMODEL_SFT_GEMMA_OUTPUT 로 가리킴",
)


@pytest.fixture(scope="module")
def gemma(tmp_path_factory):
    dirs = _gemma_dirs()
    assert dirs is not None
    w = tmp_path_factory.mktemp("v7")
    r = subprocess.run(
        [str(FX.TRAIN_PY), "-I", str(HERE / "v7_probe.py"), str(dirs[0]), str(dirs[1]), str(w)],
        env={
            **os.environ,
            "PYTHONPATH": str(HERE.parent / "src"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "CUDA_VISIBLE_DEVICES": "",
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=900,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@needs_gemma
def test_gemma_render_prime_three_forms(gemma):
    for k, f in gemma["forms"].items():
        assert f["problem"] is None, (k, f)
        assert f["head"][0] == 2 and f["head"][1] != 2  # BOS 한 번
        assert f["oracle_same"] and not f["extra_labeled"]  # 덧붙임은 손실 밖
        assert f["channel_count"] == 1  # 빈 생각 칸은 마지막 턴 앞에만(앞 턴엔 없음)
        assert f["label_tokens"][-1] == "<turn|>"
    assert gemma["forms"]["multi3"]["label_tokens"].count("<turn|>") == 3


@needs_gemma
def test_gemma_negative_controls(gemma):
    assert gemma["empty_extra"] == ["template.prefix_consistent", "template_not_prefix"]
    assert gemma["always_bos"] == ["template.bos_once", "template_not_prefix"]
    assert gemma["moved_changed"] and gemma["moved_mark"] == [
        "template.mask_agrees",
        "mask_mismatch",
    ]


@needs_gemma
def test_gemma_tokenizer_rule_widening(gemma):
    assert gemma["rule"] == {
        "problems": [],
        "info": {"merges_equal": False, "only_init": 1, "only_source": 0},
    }
    assert gemma["rule_swapped"] and "model.merges" in gemma["rule_swapped"][0]
    assert gemma["alt_ok"] is None and isinstance(
        gemma["alt_bad"], int
    )  # 「partialowner」 기록만 갈림


@needs_gemma
def test_gemma_label_tap_compare(gemma):
    assert gemma["tap_clean"] == []
    for k, probs in gemma["tap_breaks"].items():
        assert probs, k  # 넷 모두 점검 ⑩ 이 잡음
    assert any("ⓑ" in p for p in gemma["tap_breaks"]["shift"])
    assert any("ⓒ" in p for p in gemma["tap_breaks"]["cross"])
    assert any("ⓓ" in p for p in gemma["tap_nopos"])
    # 매 걸음 불변식(라벨 수 = 계획)은 수를 바꾸는 셋을 잡음(밀림은 수가 같아 ⑩ 몫)
    assert gemma["count_breaks"]["shift"] == 0
    assert all(gemma["count_breaks"][k] > 0 for k in ("user", "all", "cross"))


# ───────────────────────────── C. CPU 종단(작은 무작위 Qwen3 — slow) ─────────────────────────────

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)
LORA_OVER = {
    "training_method": "lora",
    "lora": {"r": 8, "alpha": 32.0, "targets": "all_linear", "dropout": 0.0},
    "lr": 1e-2,
}
NAMES7 = {"final": "v7-final", "trace": "v7-trace", "report": "v7-pf"}


@pytest.fixture(scope="module")
def world7(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_v7")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    return {"base": base}


def _inputs7(world7, out: Path, *, gen_config: bool = True):
    out.mkdir(parents=True, exist_ok=True)
    recs = FX.make_records(out, FX.default_records(40))
    init = FX.make_ckpt(
        out,
        name="base-init",
        model_src=world7["base"] / "m0",
        tok_src=FX.BASE_SNAP,
        declaration=FX.BASE_DECL,
        params_n=2_500_000,
    )
    cs = FX.make_ckpt(
        out,
        name="inst-src",
        model_src=world7["base"] / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json" if gen_config else None,
        params_n=2_500_000,
    )
    return recs, init, cs


def _run7(world7, tag: str, env: dict | None = None, cmd: str = "train", **over):
    out = world7["base"] / tag / "out"
    recs, init, cs = _inputs7(world7, out, gen_config=over.pop("gen_config", True))
    run = out.parent / "run"
    extra = {"gpu_peak_tflops": 100.0} if cmd == "preflight" else {}
    r = FX.run_cli(
        out,
        run,
        FX.bundle(out, recs, init, cs, names=NAMES7, **{**extra, **over}),
        env=env,
        cmd=cmd,
    )
    return r, FX.status(run), out


@pytest.mark.slow
@needs_assets
def test_merge_roundtrip_lora_pass_and_measure(world7):
    """merge-rt-1 양성(train 끝): LoRA 산출이 왕복을 통과하고 measure·logs 를 남김. 파생 생성 설정(틀 출처에 파일 없음 — §42.8)도 같은 run 에서."""
    r, st, out = _run7(world7, "mrt-ok", gen_config=False, **LORA_OVER)
    assert r.returncode == 0, (st, r.stderr[-3000:])
    fin = next((out / "sft" / "v7-final").glob("[0-9a-f]*"))
    m = json.loads((fin / "measures.json").read_text(encoding="utf-8"))["sft.merge_roundtrip"]
    assert m["rows"] == 32 and m["template_sha_ok"] and m["prompt_ids_ok"] and m["bos_ok"]
    assert m["eos_ok"] and m["loss_rel"] is not None
    assert m["first_token_agree"] >= 0.9 and m["turn_end_stops"]["pre"] is not None
    rows = (fin / "logs" / "merge_roundtrip.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 32 and all("gen" in json.loads(x)["post"] for x in rows)
    ts = json.loads((fin / "logs" / "template_source.json").read_text(encoding="utf-8"))
    assert ts["generation_config"] == "derived"
    g = json.loads((fin / "model" / "generation_config.json").read_text(encoding="utf-8"))
    assert g["eos_token_id"][-1] == 151645  # 턴 끝 <|im_end|>
    # 〔§42.23 ②〕 허용식 칸 넷
    assert m["loss_init"] is not None and m["adapter_effect"] is not None
    assert m["loss_judged_by"] in ("floor", "ratio", "cap") and m["loss_rel"] <= m["loss_tol"]
    tr = json.loads((fin / "measures.json").read_text(encoding="utf-8"))["sft.tokenizer_rule"]
    assert tr["merges_equal"] is True and tr["records_checked"] is None


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    ("knob", "word"),
    [
        ("lora_break:no_scale", "(가)"),  # 배율 빠뜨린 병합 → 손실 어긋남
        ("merge_break:no_template", "(다)"),  # 내보낸 틀 지움 → 틀 sha·프롬프트 id
        ("drop_eos", "(다)"),  # 끝 목록에서 턴 끝 빠짐
    ],
)
def test_merge_roundtrip_negative(world7, knob, word):
    tag = "mrt-" + knob.replace(":", "-")
    r, st, out = _run7(world7, tag, env={"PMODEL_SFT_BREAK": knob}, **LORA_OVER)
    assert r.returncode == 1 and st["error_type"] == "postcheck_failed", st
    assert "merge-rt-2" in st["message"] and word in st["message"], st["message"][:800]
    assert "후보 보류" in st["message"]
    assert not list((out / "sft").glob("v7-final/[0-9a-f]*"))


@pytest.mark.slow
@needs_assets
def test_label_invariant_stops_training(world7):
    """label-tap-1 (가): 모델 호출 직전 라벨을 망가뜨리면(가림 누락) 첫 걸음에서 internal_error."""
    r, st, _out = _run7(world7, "lab-all", env={"PMODEL_SFT_BREAK": "label_break:all"})
    assert r.returncode == 1 and st["error_type"] == "internal_error", st
    assert "학습기 입구의 손실 대상 토큰 수" in st["message"] and "걸음 1" in st["message"]


@pytest.mark.slow
@needs_assets
def test_preflight_label_tap_and_window(world7):
    """점검 ⑩ 양성 · 음성(밀림 — 수가 같아 불변식은 못 잡음, ⑩ 만 잡음) · ④ 창 칸(Qwen3 = 창 층 0) · ⑥ 왕복 · plan.json by_source."""
    r, st, out = _run7(world7, "pf-ok", cmd="preflight")
    assert r.returncode == 0, (st, r.stderr[-3000:])
    pf = next((out / "sft" / "v7-pf").glob("[0-9a-f]*"))
    rep = json.loads((pf / "report.json").read_text(encoding="utf-8"))
    assert rep["checks"]["⑩"] == "pass" and rep["checks"]["⑥"] == "pass"
    meas = json.loads((pf / "measures.json").read_text(encoding="utf-8"))
    det = meas["sft.preflight"]["detail"]
    assert det["⑩"]["sequences"] >= 1 and det["⑩"]["label_share"] == det["⑩"]["plan_share"]
    assert det["④"]["window"]["window_layers"] == 0 and det["⑥"]["merge_roundtrip"]["rows"] >= 1
    plan = json.loads((pf / "plan.json").read_text(encoding="utf-8"))
    assert sum(v["records"] for v in plan["by_source"].values()) == plan["records"]["used"]
    assert plan["step_denominator"]["steps"] == plan["steps_total"]
    r2, st2, _ = _run7(
        world7,
        "pf-shift",
        cmd="preflight",
        env={"PMODEL_SFT_BREAK": "label_break:shift,label_tap_compensate"},
    )
    assert r2.returncode == 2, st2
    items = [f["item"] for f in st2["failures"]]
    assert "preflight.⑩" in items, st2


@needs_assets
def test_pack_check_fp32_recount(tmp_path):
    """〔D2-0871〕 점검 ④ 패킹 동일성의 fp32 재셈: 작은 Gemma 통합(창 32 · 창보다 긴 기록)에서 fp32 상대 차는 1e-6 아래(bf16 잡음이 아닌 계산 동일성) ·
    음성 대조 — 위치 번호를 다시 세지 않는 누설 사본은 fp32 에서도 문턱(2e-3)을 넘음."""
    r = subprocess.run(
        [str(FX.TRAIN_PY), str(HERE / "v7_pack_probe.py"), str(tmp_path)],
        env={**os.environ, "PYTHONPATH": str(HERE.parent / "src"), "CUDA_VISIBLE_DEVICES": ""},
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    d = json.loads(r.stdout.strip().splitlines()[-1])
    assert d["fp32"] < 1e-6, d
    assert d["fp32_leak"] > 2e-3 and d["fp32_leak"] > 100 * d["fp32"], d
