# SPDX-License-Identifier: Apache-2.0
"""sft 구현 회차 S1 자기 시험(docs/tools/sft.md §4·§5·§9·§10·§13·§14) — 구현자의 최소 시험. 계약·골든·음성 대조 확장은 test-engineer 몫.

A 빠른 묶음(workspace 환경, torch·캐시 없음): 일정 · 표집 부분집합 · 바퀴 순서·걸음·패킹 · 기록 꼴 · 가림 함수 · 대조 열쇠 · 표 지문 · toolspec 사본.
B 틀 묶음(train-hf + HF 캐시의 Qwen3 지시 판 토크나이저 — 틀 sha a55ee1b1…): 렌더·이중 대조·접두·가림 · 망가뜨린 표시 틀 셋 · 판 1 규칙 사본.
C CPU 종단(train-hf 하위 프로세스, GPU 없음 — slow): 기반 출발 전 경로 · 두 번 돌려 바이트 같음 · 일부러 죽였다가 재개 = 끊지 않은 run(바이트) ·
  옵티마이저 상태를 안 불러온 재개는 달라짐 · 경계 주의가 새는 사본 거부 · 끝 토큰·설정 토큰 음성 대조 · 시작 전 거부 · 지시 출발 · 분할 2 순위.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import sft_fx as FX  # noqa: E402
from pmodel_sft import chat as C  # noqa: E402
from pmodel_sft import checks  # noqa: E402
from pmodel_sft import data as D  # noqa: E402
from pmodel_sft import schedule as SC  # noqa: E402
from pmodel_sft import toolspec as TS  # noqa: E402
from pmodel_sft.params import SftParams  # noqa: E402

needs_assets = pytest.mark.skipif(
    not FX.have_assets(), reason="train-hf 인터프리터 또는 HF 캐시의 Qwen3 토크나이저 없음"
)


# ───────────────────────────── A. 빠른 묶음 ─────────────────────────────


def test_toolspec_and_copies_in_sync():
    assert TS.compare() == []
    assert TS.copies_diff() == []


def test_schedule_warmup_min_and_floor():
    assert SC.warmup_steps(100, 0.03) == 10  # 최소 걸음 10
    assert SC.warmup_steps(1000, 0.03) == 30
    assert SC.warmup_steps(5, 0.03) == 5  # T 를 넘지 않음
    assert SC.warmup_steps(100, 0.0) == 0
    s = {"warmup_share": 0.1, "decay": "linear", "floor_share": 0.0}
    lrs = SC.lrs(20, 1.0, s)
    assert lrs[9] == 1.0 and lrs[-1] == 0.0 and lrs[0] == pytest.approx(0.1)
    c = SC.lrs(20, 1.0, {"warmup_share": 0.1, "decay": "cosine", "floor_share": 0.1})
    assert c[-1] == pytest.approx(0.1) and max(c) == 1.0


def test_pick_subset_and_epoch_order():
    ids = [f"r{i:04d}" for i in range(1000)]
    p5, p10 = D.pick_ids(ids, 0.05, 7), D.pick_ids(ids, 0.10, 7)
    assert len(p5) == 50 and len(p10) == 100 and p5 <= p10  # 작은 몫 ⊂ 큰 몫(sft.md §5)
    assert D.pick_ids(ids, 0.05, 8) != p5  # 시드가 다르면 다른 부분집합
    assert D.epoch_order(ids, 0, 0) != D.epoch_order(ids, 0, 1)
    assert D.epoch_order(ids, 0, 1) == D.epoch_order(list(reversed(ids)), 0, 1)  # 입력 순서와 무관


def test_step_plan_tail_and_pack():
    used = [f"r{i}" for i in range(10)]
    sp = D.StepPlan(used, 2, 4, 0)
    assert (sp.spe, sp.total, sp.dropped_tail) == (2, 4, [2, 2])
    assert sp.step_records(3) == sp.orders[1][:4] and sp.epoch_of(3) == 1
    lengths = {r: 30 + i for i, r in enumerate(used)}
    seqs = D.pack(used[:4], lengths, 64)
    assert seqs == [[used[0]], [used[1]], [used[2]], [used[3]]] or all(
        sum(lengths[r] for r in s) <= 64 for s in seqs
    )
    assert D.pack(["a", "b", "c"], {"a": 10, "b": 20, "c": 40}, 64) == [["a", "b"], ["c"]]
    assert D.rank_slice(list("abcdefgh"), 1, 2) == list("efgh")


def test_structure_problems():
    ok = {"messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"}]}
    assert C.structure_problem(ok) is None
    bad = [
        ({"messages": [{"role": "assistant", "content": "a"}]}, "records.roles"),
        (
            {"messages": [{"role": "user", "content": "q"}, {"role": "user", "content": "q"}]},
            "records.roles",
        ),
        (
            {
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": "a", "x": 1},
                ]
            },
            "records.roles",
        ),
        (
            {
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "system", "content": "s"},
                    {"role": "assistant", "content": "a"},
                ]
            },
            "records.roles",
        ),
        (
            {
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": "</think>a"},
                ]
            },
            "records.no_think",
        ),
        (
            {
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": "a"},
                ]
            },
            "template.mask_agrees",
        ),
        (
            {
                "messages": [
                    {"role": "user", "content": "q"},
                    {"role": "assistant", "content": " \n"},
                ]
            },
            "records.response_nonempty",
        ),
    ]
    for rec, item in bad:
        assert C.structure_problem(rec)[0] == item, rec


def test_loss_mask_overlap_turn_end_and_straddle():
    # 글 "HEAD|resp|<E>" — 토큰: H(0,4) re(4,6) sp(6,9) E(9,12) · 응답 구간 (5, 9) → 겹치는 토큰 re·sp + 그 뒤 E, re 는 경계를 걸침
    offs = [(0, 4), (4, 6), (6, 9), (9, 12)]
    ids = [1, 2, 3, 99]
    m = C.loss_mask(offs, ids, [(5, 9)], 99)
    assert m == ([0, 1, 1, 1], 1)
    assert (
        C.loss_mask(offs, ids, [(4, 6)], 99) is None
    )  # 구간 끝 바로 뒤가 턴 끝이 아님 → mask_mismatch
    assert C.loss_mask(offs, [1, 2, 3, 98], [(5, 9)], 99) is None


def _params(**over):
    base = {
        "records": {
            "ref": "x",
            "content_id": "merkle:sha256:" + "a" * 64,
            "path": "<output>/mix/x/a",
        },
        "init": {
            "ref": "x",
            "content_id": "merkle:sha256:" + "b" * 64,
            "path": "<output>/ckpt/x/b",
        },
        "lr": 2e-5,
        "epochs": 2,
        "records_per_step": 16,
        "schedule": {"warmup_share": 0.03, "decay": "linear", "floor_share": 0.0},
        "seq_len": 8192,
        "seed": 0,
        "gpu_memory_gb": 80,
    }
    base.update(over)
    return SftParams.model_validate(base)


def test_digests_identity_rules():
    a = _params()
    assert checks.params_digest(a) == checks.params_digest(
        _params(headroom_share=0.3, resume_every_steps=50)
    )  # cache_ignore 밖
    assert checks.params_digest(a) != checks.params_digest(_params(lr=3e-5))
    # 파일럿 대조 열쇠에서 records_share·seed 를 뺌(sft.md §8.2 판 2 — 감사 TC4)
    assert checks.pilot_digest(a) == checks.pilot_digest(_params(seed=1, records_share=0.05))
    assert checks.params_digest(a) != checks.params_digest(_params(seed=1))
    assert "headroom_share" not in checks.params_for_identity(a)


def test_marks_table_file_sha_and_key():
    t = C.marks_table()
    assert C.MARKS_TABLE.name == "tpl_marks_v2.json"
    assert set(t["entries"]) == {
        FX.QWEN3_TEMPLATE_SHA,
        "ae53464bf3be25802b3a5b37def7fd89667067d7577049b3b2d74c4d8de4c6d4",
    }
    assert t["entries"][FX.QWEN3_TEMPLATE_SHA]["turn_end"] == "<|im_end|>"
    parts = {"table": hashlib.sha256(C.MARKS_TABLE.read_bytes()).hexdigest()}
    for row in t["entries"].values():
        path = C.RULES_DIR / row["marked_file"]
        parts[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        assert parts[path.name] == row["marked_sha256"]
    digest = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    assert C.marks_ref() == f"tpl-marks-2:{digest}"


def test_thinking_kwargs():
    assert C.thinking_kwargs(FX.INSTRUCT_DECL["thinking"]) == {"enable_thinking": False}
    assert C.thinking_kwargs({"off_method": "none"}) == {}
    assert C.thinking_kwargs({"off_method": "system_prompt", "off_value": "/no_think"}) is None


# ───────────────────────────── B. 틀 묶음(실제 Qwen3 틀) ─────────────────────────────


@pytest.fixture(scope="module")
def render_result():
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    e = {
        **os.environ,
        "PYTHONPATH": str(HERE.parent / "src"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    }
    r = subprocess.run(
        [str(FX.TRAIN_PY), "-I", str(HERE / "render_cases.py"), str(FX.INSTRUCT_SNAP)],
        capture_output=True,
        text=True,
        env=e,
        timeout=300,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


@needs_assets
def test_real_template_masks(render_result):
    c = render_result["cases"]
    assert render_result["official_sha"] == FX.QWEN3_TEMPLATE_SHA
    assert c["single"]["loss_text"] == "근거 한 줄.\n답: A<|im_end|>"
    assert c["system"]["loss_text"] == "답: B<|im_end|>"
    # 다턴: 앞 assistant 턴도 손실(빈 생각 구간 없이 렌더) · 마지막 응답 앞 줄바꿈은 틀이 지움(trimmed)
    assert (
        c["multi3"]["loss_text"]
        == "a1 첫 응답<|im_end|>a2 둘째<|im_end|>줄바꿈으로 시작하는 마지막 응답\n답: C<|im_end|>"
    )
    assert c["multi3"]["trimmed"] is True
    for k in ("single", "system", "multi3", "multi2_lead_nl_mid"):
        assert c[k]["turn_end_in_loss"] == c[k]["assistant_turns"] < c[k]["turn_end_total"]
    # 앞 턴 응답이 줄바꿈으로 시작하면 머리 줄바꿈과 한 토큰으로 묶임 → 걸친 토큰 1(보고)
    assert c["multi2_lead_nl_mid"]["straddle"] == 1


@needs_assets
def test_real_template_rejections(render_result):
    c = render_result["cases"]
    want = {
        "tool_response_user": ["template.prefix_consistent", "template_not_prefix"],
        "think": ["records.no_think", "input_invalid"],
        "pua": ["template.mask_agrees", "input_invalid"],
        "special_in_resp": ["records.no_special_tokens", "input_invalid"],
        "special_in_user": ["records.no_special_tokens", "input_invalid"],
        "empty_resp": ["records.response_nonempty", "input_invalid"],
        "roles_bad": ["records.roles", "input_invalid"],
        "extra_key": ["records.roles", "input_invalid"],
    }
    for k, v in want.items():
        assert c[k]["problem"] == v, k


@needs_assets
def test_broken_marked_templates_caught(render_result):
    b = render_result["broken"]
    for case in ("single", "multi3"):
        assert b["start_moved"][case] == ["template.prefix_consistent", "template_not_prefix"]
        assert b["think_in_mark"][case] == ["template.prefix_consistent", "template_not_prefix"]
        assert b["end_moved"][case] == ["template.mask_agrees", "mask_mismatch"]


@needs_assets
def test_legacy_prefix_rule_fails_on_earlier_turns(render_result):
    """판 1 의 ② 규칙(턴마다 생성 프롬프트 렌더 길이로 자름)은 마지막 질문 앞 assistant 턴에서 어긋남(sft.md §4.3 판 2 — 감사 TC2)."""
    assert render_result["legacy_rule_agrees"] == {"single": True, "multi3": False}


# ───────────────────────────── C. CPU 종단 ─────────────────────────────


def _sha_tree(d: Path) -> dict[str, str]:
    return {
        p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(d.rglob("*"))
        if p.is_file()
    }


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    if not FX.have_assets():
        pytest.skip("train-hf 또는 Qwen3 캐시 없음")
    base = tmp_path_factory.mktemp("sft_s1")
    FX.make_tiny_model(base / "m0", seed=0, gen_config=None)
    inst_tok = (FX.INSTRUCT_SNAP / "tokenizer.json").read_bytes()
    return {"base": base, "inst_tok": inst_tok}


def _inputs(world, out: Path, rows=None, **kw):
    """출력 루트 하나에 혼합·기반 출발 init(실제 기반 판 토크나이저 — 지시 판이 토큰 넷을 더한 어휘, D2-0604 ① 포함 검사로 통과)·틀 출처."""
    out.mkdir(parents=True, exist_ok=True)
    recs = FX.make_records(out, rows if rows is not None else FX.default_records(40), **kw)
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


def _arts(out: Path) -> tuple[Path, Path]:
    fin = next((out / "sft" / "fx-sft").glob("[0-9a-f]*"))
    tr = next((out / "sft" / "fx-sft-trace").glob("[0-9a-f]*"))
    return fin, tr


@pytest.fixture(scope="module")
def baseline(world):
    out = world["base"] / "ref" / "out"
    recs, init, cs = _inputs(world, out)
    r = FX.run_cli(out, world["base"] / "ref" / "run", FX.bundle(out, recs, init, cs))
    assert r.returncode == 0, r.stderr[-4000:]
    fin, tr = _arts(out)
    return {"out": out, "fin": fin, "tr": tr, "inputs": (recs, init, cs)}


@pytest.mark.slow
@needs_assets
def test_e2e_base_start_outputs(baseline):
    fin, tr = baseline["fin"], baseline["tr"]
    meta = json.loads((fin / "checkpoint.json").read_text(encoding="utf-8"))
    assert (
        meta["declaration"]["chat_template"] == "from_tokenizer"
        and meta["training"]["kind"] == "sft"
    )
    assert meta["training"]["template"]["official_sha256"] == FX.QWEN3_TEMPLATE_SHA
    cs = baseline["inputs"][2]
    assert _sha_tree(fin / "tokenizer") == _sha_tree(cs / "tokenizer")  # 틀 출처 바이트 그대로
    assert (fin / "model" / "generation_config.json").read_bytes() == (
        cs / "model" / "generation_config.json"
    ).read_bytes()
    ms = json.loads((fin / "measures.json").read_text(encoding="utf-8"))
    assert ms["sft.records"]["used"] == 40 and ms["sft.steps"]["T"] == 20 and ms["sft.lora"] is None
    assert 0 < ms["sft.tokens"]["response_share"] < 1
    sc = json.loads((tr / "logs" / "selfcheck.json").read_text(encoding="utf-8"))
    assert sc["pack_check"]["ok"] is True and sc["pack_check"]["records"] >= 2
    rows = [json.loads(x) for x in (tr / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows[0]["loss"] == pytest.approx(
        math.log(151936), rel=1e-3
    )  # 무작위 작은 모델 — 첫 손실 ≈ ln(어휘)
    assert not (baseline["out"] / "_partial" / "sft-tok").exists() or not any(
        (baseline["out"] / "_partial" / "sft-tok").iterdir()
    )
    # 단독 재검사(dev 명령 postcheck)도 통과
    e = {
        **os.environ,
        "PYTHONPATH": str(HERE.parent / "src"),
        "HF_HUB_OFFLINE": "1",
        "CUDA_VISIBLE_DEVICES": "",
    }
    for art in (fin, tr):
        r = subprocess.run(
            [str(FX.TRAIN_PY), "-m", "pmodel_sft", "postcheck", str(art)],
            capture_output=True,
            text=True,
            env=e,
            timeout=600,
            check=False,
        )
        assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]


@pytest.mark.slow
@needs_assets
def test_deterministic_twice(world, baseline):
    out = world["base"] / "again" / "out"
    recs, init, cs = _inputs(world, out)
    r = FX.run_cli(out, world["base"] / "again" / "run", FX.bundle(out, recs, init, cs))
    assert r.returncode == 0, r.stderr[-3000:]
    fin, tr = _arts(out)
    assert _sha_tree(fin / "model") == _sha_tree(baseline["fin"] / "model")
    assert (tr / "trace.jsonl").read_bytes() == (baseline["tr"] / "trace.jsonl").read_bytes()
    assert fin.name == baseline["fin"].name  # content_id 같음


@pytest.mark.slow
@needs_assets
def test_kill_and_resume_equals_uninterrupted(world, baseline):
    out = world["base"] / "kill" / "out"
    recs, init, cs = _inputs(world, out)
    b = FX.bundle(out, recs, init, cs, resume_every_steps=3)
    r = FX.run_cli(
        out, world["base"] / "kill" / "run", b, env={"PMODEL_SFT_BREAK": "kill_after_state:9"}
    )
    assert r.returncode != 0 and not (out / "sft" / "fx-sft").exists()
    states = sorted((out / "_partial").glob("*/state/step-*"))
    assert [p.name for p in states] == ["step-000000006", "step-000000009"]  # 최근 둘만
    r2 = FX.run_cli(out, world["base"] / "kill" / "run2", b)
    assert r2.returncode == 0, r2.stderr[-3000:]
    fin, tr = _arts(out)
    assert _sha_tree(fin / "model") == _sha_tree(baseline["fin"] / "model")
    assert (tr / "trace.jsonl").read_bytes() == (baseline["tr"] / "trace.jsonl").read_bytes()
    assert (
        json.loads((tr / "logs" / "resume.json").read_text(encoding="utf-8"))["restarted_at_step"]
        == 9
    )
    assert not (out / "_partial").exists() or not list((out / "_partial").glob("*/state"))


@pytest.mark.slow
@needs_assets
def test_resume_without_optimizer_state_differs(world, baseline):
    """음성 대조 — 옵티마이저 상태를 불러오지 않은 재개는 끊지 않은 run 과 다른 가중치(재개 시험의 자가 진짜 갈림을 보는지)."""
    out = world["base"] / "skipopt" / "out"
    recs, init, cs = _inputs(world, out)
    b = FX.bundle(out, recs, init, cs, resume_every_steps=3)
    r = FX.run_cli(
        out, world["base"] / "skipopt" / "run", b, env={"PMODEL_SFT_BREAK": "kill_after_state:9"}
    )
    assert r.returncode != 0
    r2 = FX.run_cli(
        out, world["base"] / "skipopt" / "run2", b, env={"PMODEL_SFT_BREAK": "skip_optim_resume"}
    )
    assert r2.returncode == 0, r2.stderr[-3000:]
    fin, _tr = _arts(out)
    assert _sha_tree(fin / "model") != _sha_tree(baseline["fin"] / "model")


@pytest.mark.slow
@needs_assets
def test_record_boundary_leak_rejected(world):
    """음성 대조 — 기록마다 위치 번호를 다시 세지 않는 사본(경계 주의가 샘)은 학습 전 패킹 동일성 점검이 거부."""
    out = world["base"] / "leak" / "out"
    recs, init, cs = _inputs(world, out)
    r = FX.run_cli(
        out,
        world["base"] / "leak" / "run",
        FX.bundle(out, recs, init, cs),
        env={"PMODEL_SFT_BREAK": "no_record_mask"},
    )
    st = FX.status(world["base"] / "leak" / "run")
    assert r.returncode == 2 and st["error_type"] == "param_value_not_implemented", st
    assert "기록 경계 주의 차단" in st["message"]


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    ("knob", "checks_hit"),
    [
        ("drop_eos", ("checkpoint.eos_preserved", "sft.turn_end_eos")),
        ("config_token", ("sft.config_tokens_unchanged",)),
    ],
)
def test_export_negative_controls(world, knob, checks_hit):
    out = world["base"] / f"neg-{knob}" / "out"
    recs, init, cs = _inputs(world, out)
    run = world["base"] / f"neg-{knob}" / "run"
    r = FX.run_cli(
        out, run, FX.bundle(out, recs, init, cs, epochs=1), env={"PMODEL_SFT_BREAK": knob}
    )
    st = FX.status(run)
    assert r.returncode == 1 and st["error_type"] == "postcheck_failed", st
    for c in checks_hit:
        assert c in st["message"], (c, st["message"][:500])
    assert not (out / "sft" / "fx-sft").exists() or not list(
        (out / "sft" / "fx-sft").glob("[0-9a-f]*")
    )


def _precheck(
    world, tag: str, b_over=None, rows=None, init_kind="base", cs_kind="inst", rec_kw=None
):
    out = world["base"] / f"pc-{tag}" / "out"
    out.mkdir(parents=True, exist_ok=True)
    recs = FX.make_records(
        out, rows if rows is not None else FX.default_records(12), **(rec_kw or {})
    )
    m0 = world["base"] / "m0"
    if (
        init_kind == "base"
    ):  # 실제 기반 판 토크나이저 그대로(지시 판이 토큰 넷을 더한 어휘 — 포함 검사 통과)
        init = FX.make_ckpt(
            out,
            name="base-init",
            model_src=m0,
            tok_src=FX.BASE_SNAP,
            declaration=FX.BASE_DECL,
            params_n=2_500_000,
        )
    elif (
        init_kind == "base_same_vocab"
    ):  # 기반 판 tokenizer.json 을 지시 판 바이트로 맞춘 합성(어휘 같음 — 포함의 특수한 경우)
        init = FX.make_ckpt(
            out,
            name="base-same",
            model_src=m0,
            tok_src=FX.BASE_SNAP,
            declaration=FX.BASE_DECL,
            params_n=2_500_000,
            tok_overrides={"tokenizer.json": world["inst_tok"]},
        )
    else:
        init = FX.make_ckpt(
            out,
            name="inst-init",
            model_src=m0,
            tok_src=FX.INSTRUCT_SNAP,
            declaration=FX.INSTRUCT_DECL,
            gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
            params_n=2_500_000,
        )
    cs = None
    if cs_kind == "inst":
        cs = FX.make_ckpt(
            out,
            name="inst-src",
            model_src=m0,
            tok_src=FX.INSTRUCT_SNAP,
            declaration=FX.INSTRUCT_DECL,
            gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
            params_n=2_500_000,
        )
    elif cs_kind == "unmarked":
        cfg = json.loads((FX.INSTRUCT_SNAP / "tokenizer_config.json").read_text(encoding="utf-8"))
        cfg["chat_template"] = cfg["chat_template"].replace(
            "<|im_start|>system", "<|im_start|>system "
        )
        cs = FX.make_ckpt(
            out,
            name="inst-unmarked",
            model_src=m0,
            tok_src=FX.INSTRUCT_SNAP,
            declaration=FX.INSTRUCT_DECL,
            gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
            params_n=2_500_000,
            tok_overrides={"tokenizer_config.json": json.dumps(cfg).encode()},
        )
    b = FX.bundle(out, recs, init, cs, **(b_over or {}))
    run = world["base"] / f"pc-{tag}" / "run"
    r = FX.run_cli(out, run, b, extra=["--precheck-only"])
    doc = (
        json.loads((run / "precheck.json").read_text(encoding="utf-8"))
        if (run / "precheck.json").is_file()
        else None
    )
    return r, doc


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize("init_kind", ["base", "base_same_vocab"])
def test_real_pair_vocab_inclusion_passes(world, init_kind):
    """S1 의 「실제 쌍 거부 고정」을 뒤집음(D2-0604 ① (a) 포함 검사): Qwen3-8B 기반 판 토크나이저에는 지시 판의 추가 토큰 넷(id 151665~151668)이
    없지만 틀 출처 어휘 ⊇ 출발 어휘 · 공통 토큰 같은 id · 더한 id < vocab_size 라 시작 전 검사를 통과. 어휘가 같은 합성 짝도 통과(포함의 특수한 경우)."""
    r, doc = _precheck(world, f"realpair-{init_kind}", init_kind=init_kind)
    assert r.returncode == 0 and doc is None, (r.stdout[-2000:], r.stderr[-2000:], doc)
    if init_kind == "base":
        assert "토큰 4개를 더함(id 151665~151668" in r.stdout, r.stdout[-2000:]


@pytest.mark.slow
@needs_assets
@pytest.mark.parametrize(
    ("tag", "kw", "error"),
    [
        ("inst_with_cs", {"init_kind": "inst", "cs_kind": "inst"}, "input_invalid"),
        ("base_no_cs", {"cs_kind": None}, "chat_source_required"),
        (
            "think",
            {
                "rows": [
                    *FX.default_records(11),
                    {
                        **FX.record(99),
                        "messages": [
                            {"role": "user", "content": "q"},
                            {"role": "assistant", "content": "<think>x</think>답: A"},
                        ],
                    },
                ]
            },
            "input_invalid",
        ),
        (
            "too_long",
            {"rows": [*FX.default_records(11), FX.record(98, long=80)]},
            "records_too_long",
        ),
        ("type", {"rec_kw": {"type_": "sft_jsonl", "tool": "trainset"}}, "input_invalid"),
        ("shares", {"rec_kw": {"shares_ok": False}}, "input_invalid"),
        ("unmarked", {"cs_kind": "unmarked"}, "template_unmarked"),
        ("lr_null", {"b_over": {"lr": None}}, "param_value_missing"),
        (  # S3 에서 LoRA 경로가 구현됨 — 남은 미구현 값은 dropout ≠ 0(params.lora_fit, D2-0597)
            "lora",
            {
                "b_over": {
                    "training_method": "lora",
                    "lora": {"r": 8, "alpha": 16, "targets": "all_linear", "dropout": 0.1},
                }
            },
            "param_value_not_implemented",
        ),
        ("r_not_multiple", {"b_over": {"num_gpus": 3}}, "param_invalid"),
    ],
)
def test_precheck_rejections(world, tag, kw, error):
    r, doc = _precheck(world, tag, **kw)
    assert r.returncode == 2 and doc is not None, r.stderr[-2000:]
    assert error in [f["error"] for f in doc["failures"]], doc


@pytest.mark.slow
@needs_assets
def test_instruct_start_no_chat_source(world):
    out = world["base"] / "inst" / "out"
    out.mkdir(parents=True)
    recs = FX.make_records(out, FX.default_records(16))
    init = FX.make_ckpt(
        out,
        name="inst-init",
        model_src=world["base"] / "m0",
        tok_src=FX.INSTRUCT_SNAP,
        declaration=FX.INSTRUCT_DECL,
        gen_config_src=FX.INSTRUCT_SNAP / "generation_config.json",
        params_n=2_500_000,
    )
    # S4: 공식 지시 출발(init.mode = pretrained)은 망각 문항 probe 가 필수(inputs.probe_for_instruct_start — 조기 신호)
    lines = FX.probe_lines()
    refs = FX.model_refs(world["base"] / "m0", lines, world["base"] / "inst" / "refs")
    pr = FX.make_probe(out, init, refs, lines)
    r = FX.run_cli(
        out,
        world["base"] / "inst" / "run",
        FX.bundle(out, recs, init, None, epochs=1, probe=FX.ref(out, pr)),
    )
    assert r.returncode == 0, r.stderr[-3000:]
    fin, _ = _arts(out)
    meta = json.loads((fin / "checkpoint.json").read_text(encoding="utf-8"))
    assert (
        meta["training"]["chat_source"] is None
        and json.loads((fin / "manifest.json").read_text())["parents"][-1]["role"] == "init"
    )


@pytest.mark.slow
@needs_assets
def test_two_rank_sharded_matches_single(world, baseline):
    """분할 2 순위(CPU gloo · FSDP2 bf16 정책)도 같은 걸음·같은 손실 정의 — 한 장(bf16 autocast)과 손실 곡선이 허용오차 안(sft.md §9 여러 장 허용오차)."""
    out = world["base"] / "fsdp2" / "out"
    recs, init, cs = _inputs(world, out)
    r = FX.run_cli(
        out,
        world["base"] / "fsdp2" / "run",
        FX.bundle(out, recs, init, cs, num_gpus=2),
        env={"PMODEL_SFT_TEST_GPUS": "2"},
    )
    assert r.returncode == 0, r.stderr[-4000:]
    _fin, tr = _arts(out)
    a = [json.loads(x) for x in (tr / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    b = [
        json.loads(x)
        for x in (baseline["tr"] / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [x["loss_tokens"] for x in a] == [x["loss_tokens"] for x in b]
    for x, y in zip(a, b, strict=True):
        assert x["loss"] == pytest.approx(y["loss"], rel=2e-3)
    shutil.rmtree(out, ignore_errors=True)
