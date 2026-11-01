# SPDX-License-Identifier: Apache-2.0
"""cpt 단위 시험(구현자 몫의 최소 시험 — 수용 시험 CP 전수·음성 대조는 test-engineer 의 *_te 시험).

빠른 묶음(workspace 환경, torch 없음): binidx 경계 검사·데이터 순서·일정·메모리 식·시작 전 검사 갈래.
gpu 묶음: train-hf 하위 프로세스로 실제 학습 두 번(content_id 같음)·음성 대조 — train-hf 에 zstandard 가 없으면 건너뜀.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402
from pmodel_cpt import binidx as BX  # noqa: E402
from pmodel_cpt import checks, toolspec  # noqa: E402
from pmodel_cpt.engines.hf import lr_at  # noqa: E402
from pmodel_cpt.runtime import ENGINE_PINS  # noqa: E402

LINE = "sha256:" + "ab" * 32
EOS = 257


def _world(out: Path, *, exclude: list[str] = (), **kw) -> tuple[Path, Path]:
    reg = FX.make_registry(out, exclude_doc=list(exclude))
    blk = FX.make_blocklist(out)
    docs = {
        "law-clean": FX.synth_docs(1, 40, vocab=258, eos=EOS, mean_len=120),
        "prec-clean": FX.synth_docs(2, 30, vocab=258, eos=EOS, mean_len=150),
    }
    b = FX.make_binidx(
        out,
        registry=reg,
        blocklist=blk,
        tokenizer_line=LINE,
        eos=EOS,
        vocab=258,
        datasets=docs,
        **kw,
    )
    init = FX.make_fake_checkpoint(out, line=kw.get("blend_line") and LINE or LINE)
    return b, init


def test_toolspec_and_copies_match_declaration():
    assert toolspec.compare() == []
    assert toolspec.copies_diff() == []


def test_engine_pins_match_image_lock():
    lock = tomllib.loads((KF.ROOT / "containers/train-hf/uv.lock").read_text(encoding="utf-8"))
    got = {p["name"]: p["version"] for p in lock["package"]}
    assert {k: got.get(k) for k in ENGINE_PINS} == ENGINE_PINS


def test_binidx_boundary_good_and_negatives(tmp_path):
    out = tmp_path / "o"
    b, _ = _world(out)
    m = json.loads((b / "manifest.json").read_text())
    assert BX.boundary_problems(b, m, out) == []
    # exclude_doc 문서가 들어 있음
    out2 = tmp_path / "o2"
    b2, _ = _world(out2, exclude=["law-clean:0003"])
    p2 = BX.boundary_problems(b2, json.loads((b2 / "manifest.json").read_text()), out2)
    assert any("exclude_doc" in x for x in p2)
    # 남은 적중 measure 없음 / blocklist parent 없음 / EOS 깨짐
    out3 = tmp_path / "o3"
    reg = FX.make_registry(out3)
    docs = {"law-clean": FX.synth_docs(1, 5, vocab=258, eos=EOS)}
    b3 = FX.make_binidx(
        out3,
        registry=reg,
        blocklist=None,
        tokenizer_line=LINE,
        eos=EOS,
        vocab=258,
        datasets=docs,
        residual=None,
        break_eos=True,
    )
    p3 = " ".join(BX.boundary_problems(b3, json.loads((b3 / "manifest.json").read_text()), out3))
    assert "type blocklist" in p3 and "blocklist_residual" in p3 and "binidx.eos_terminated" in p3


def test_order_is_deterministic_and_seeded(tmp_path):
    out = tmp_path / "o"
    b, _ = _world(out)
    a1, a2, a3 = BX.assemble(b, 0, 64), BX.assemble(b, 0, 64), BX.assemble(b, 1, 64)
    assert a1["order_sha256"] == a2["order_sha256"] and a1["first_sha256"] == a2["first_sha256"]
    assert a1["order_sha256"] != a3["order_sha256"]
    assert a1["tokens_in"] == a1["sequences_available"] * 64 + a1["tail"]


def test_schedule_and_steps():
    assert [round(lr_at(s, 10, 2, 1.0), 4) for s in range(1, 11)] == [
        0.5,
        1.0,
        0.875,
        0.75,
        0.625,
        0.5,
        0.375,
        0.25,
        0.125,
        0.0,
    ]
    assert checks.plan_steps(2_000_000, 512, 8, 1, 10_000, None) == (488, 488, False)
    assert checks.plan_steps(2_000_000, 512, 8, 1, 100, None) == (12, 12, True)
    assert checks.plan_steps(2_000_000, 512, 8, 1, 10_000, 3) == (488, 3, False)


def test_memory_formula_within_30pct_of_probe():
    """CP-06 — 조율자 실측(hidden 512·층 4·어휘 248,128·seq 512 × 배치 8, 매개변수 138,843,136 → 할당 14,098.3 MiB)."""
    probe = KF.ROOT / "work/research/2026-10-23_vslice_env/probe_sdpa/run_A/result.json"
    if not probe.is_file():
        pytest.skip(
            f"실측 결과 없음 — {probe.relative_to(KF.ROOT)} (git 밖 작업물: 실측한 기계에서만 돎)"
        )
    r = json.loads(probe.read_text())
    est = checks.memory_estimate_bytes(
        params=r["model"]["params"],
        vocab=r["model"]["vocab"],
        hidden=512,
        layers=4,
        seq_len=512,
        micro_batch=8,
    )
    measured = r["train"]["max_mem_allocated_MiB"] * 2**20
    assert abs(est - measured) / measured < 0.30


def _fails(plan) -> set[tuple[str, str]]:
    return {(f.item, f.error) for f in plan.failures}


def test_precheck_edges_rights_memory_without_gpu(tmp_path):
    out = tmp_path / "o"
    b, init = _world(out)
    # 토크나이저 선이 다른 init → edges_tokenizer_mismatch(CP-03)
    other = FX.make_fake_checkpoint(out, line="sha256:" + "cd" * 32, name="other-init")
    plan = checks.precheck(FX.cpt_bundle(out, b, other)["params"], out)
    assert ("edges.tokenizer_line", "edges_tokenizer_mismatch") in _fails(plan)
    # rights.train = deny(CP-05)
    deny = {**FX.ALLOW, "train": "deny"}
    reg, blk = FX.make_registry(out, name="ids2"), FX.make_blocklist(out, name="block2")
    bd = FX.make_binidx(
        out,
        registry=reg,
        blocklist=blk,
        tokenizer_line=LINE,
        eos=EOS,
        vocab=258,
        datasets={"x": FX.synth_docs(3, 20, vocab=258, eos=EOS)},
        rights=deny,
        name="binidx-deny",
    )
    plan = checks.precheck(FX.cpt_bundle(out, bd, init)["params"], out)
    assert ("rights.train_allowed", "rights_action_denied") in _fails(plan)
    # 메모리(CP-06 둘째): 큰 init 매개변수 + 작은 gpu_memory_gb
    big = FX.make_fake_checkpoint(out, line=LINE, name="big-init", params=3_000_000_000)
    plan = checks.precheck(FX.cpt_bundle(out, b, big, gpu_memory_gb=8)["params"], out)
    assert ("env.memory_estimate", "gpu_memory_insufficient") in _fails(plan)


def test_precheck_input_type_and_sample(tmp_path):
    out = tmp_path / "o"
    b, init = _world(out)
    bundle = FX.cpt_bundle(out, init, init)  # train 자리에 체크포인트
    plan = checks.precheck(bundle["params"], out)
    assert plan.failures[0].error == "input_missing"


def test_trace_checks_negative(tmp_path):
    out = tmp_path / "o"
    b, _ = _world(out)
    asm = BX.assemble(b, 0, 64)
    t = tmp_path / "trace"
    t.mkdir()
    (t / "trace.jsonl").write_text(
        "".join(
            json.dumps({"step": s, "tokens": s * 256, "loss": 5.0, "lr": 0.1, "grad_norm": 1.0})
            + "\n"
            for s in (1, 2)
        )
    )
    do = {
        "seed": 0,
        "order_rule": BX.ORDER_RULE,
        "sequences": 8,
        "first_sha256": asm["first_sha256"],
        "order_sha256": asm["order_sha256"],
    }
    (t / "data_order.json").write_text(json.dumps(do))
    assert checks.trace_problems(t, per_step=4) == []
    assert checks.order_recompute_problems(t, b, 0, 64) == []
    (t / "data_order.json").write_text(json.dumps({**do, "order_sha256": "0" * 64}))
    assert any("order_sha256" in p for p in checks.order_recompute_problems(t, b, 0, 64))
    (t / "data_order.json").write_text(json.dumps({**do, "sequences": 9}))
    assert any("trace.data_order" in p for p in checks.trace_problems(t, per_step=4))


def test_precheck_without_engine_is_engine_missing(tmp_path):
    import importlib.util  # noqa: PLC0415

    if importlib.util.find_spec("torch") is not None:
        pytest.skip("torch 가 있는 환경")
    out = tmp_path / "o"
    b, init = _world(out)
    plan = checks.precheck(FX.cpt_bundle(out, b, init)["params"], out)
    assert "engine_missing" in {f.error for f in plan.failures}
    assert all(f.error == "engine_missing" for f in plan.failures), plan.failures


# ── gpu: train-hf 하위 프로세스(전 경로) ─────────────────────────────────────


def _train_hf_has_zstd() -> bool:
    if not KF.TRAIN_PY.exists():
        return False
    r = subprocess.run(
        [str(KF.TRAIN_PY), "-c", "import zstandard"], capture_output=True, check=False
    )
    return r.returncode == 0


needs_gpu_env = pytest.mark.skipif(
    not _train_hf_has_zstd(),
    reason="train-hf 인터프리터에 zstandard 가 없음(cp312 휠 내려받기 승인 대기) — 전 경로 시험 불가",
)


def _real_init(tmp: Path, out: Path) -> Path:
    cache = KF.make_fake_hf_cache(tmp / "hf")
    r = KF.run_tool(
        "ckpt",
        "import",
        KF.ckpt_bundle(),
        out,
        tmp / "runs" / "ckpt",
        env={"HF_HUB_CACHE": str(cache)},
    )
    assert r.returncode == 0, r.stderr
    return next(out.glob("ckpt/tiny-init/*/"))


@pytest.mark.gpu
@needs_gpu_env
def test_train_twice_same_content_ids(tmp_path):
    cids = []
    for tag in ("a", "b"):
        out = tmp_path / tag / "output"
        out.mkdir(parents=True)
        init = _real_init(tmp_path / tag, out)
        line = json.loads((init / "manifest.json").read_text())["tokenizer_line"]
        sep = json.loads((init / "tokenizer-audit.json").read_text())["doc_sep_id"]
        reg, blk = FX.make_registry(out), FX.make_blocklist(out)
        b = FX.make_binidx(
            out,
            registry=reg,
            blocklist=blk,
            tokenizer_line=line,
            eos=sep,
            vocab=258,
            datasets={"d": FX.synth_docs(5, 200, vocab=258, eos=sep)},
        )
        r = KF.run_tool(
            "cpt",
            "train",
            FX.cpt_bundle(out, b, init),
            out,
            tmp_path / tag / "runs" / "cpt",
            env={"CUDA_VISIBLE_DEVICES": "0"},
        )
        assert r.returncode == 0, r.stderr + r.stdout
        st = KF.status(tmp_path / tag / "runs" / "cpt")
        cids.append(
            {
                k: json.loads((out / st[k] / "manifest.json").read_text())["content_id"]
                for k in ("final", "trace")
            }
        )
        meas = json.loads((out / st["final"] / "measures.json").read_text())
        assert meas["cpt.loss_final"] < meas["cpt.loss_first"] and meas["cpt.determinism"]["ok"]
    assert cids[0] == cids[1]
    shutil.rmtree(tmp_path / "a" / "runs")


def test_sample_extrapolation_uses_steady_rate():
    from pmodel_cpt.cli import _extrapolate  # noqa: PLC0415

    # 표본 3 스텝: 벽시계 8.4 초 = 고정 1.1 + 학습 7.3(첫 스텝 7.13 + 둘째부터 11.8 스텝/초)
    res = {"train_seconds": 7.3, "first_step_seconds": 7.13, "steps_per_second": 11.8}
    est = _extrapolate(8.4, res, 488, 3)
    assert 45 < est < 50  # 실측 전체 48.8 초(옛 식은 1,191.9 초 — data-engineer 지적)


def test_precheck_doc_sep_mismatch(tmp_path):
    """edges.doc_sep — blend 의 문서 구분 토큰이 init audit 의 doc_sep_id 와 다르면 실행 전 거부(D2-0189 ⑩)."""
    out = tmp_path / "o"
    b, _ = _world(out)
    other = FX.make_fake_checkpoint(out, line=LINE, eos=256, name="sep256-init")
    plan = checks.precheck(FX.cpt_bundle(out, b, other)["params"], out)
    assert ("edges.doc_sep", "edges_tokenizer_mismatch") in _fails(plan)


def test_ledger_closure_negative(tmp_path):
    d = tmp_path / "a"
    d.mkdir()
    led = {"unit": "tokens", "in": 100, "out": 60, "dropped": {"beyond_budget": 30, "tail": 10}}
    (d / "measures.json").write_text(json.dumps({"cpt.ledger": led}))
    assert checks.ledger_closure_problems(d) == []
    (d / "measures.json").write_text(json.dumps({"cpt.ledger": {**led, "out": 61}}))
    assert checks.ledger_closure_problems(d)
