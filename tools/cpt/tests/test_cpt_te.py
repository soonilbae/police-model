# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import, print 는 음성 대조 출력 증거
"""cpt 수용 시험 CP-01~09(docs/tools/cpt.md §9) — test-engineer. 합성 상류 → 한 줄 사슬(mix·ckpt) → tiny CPT(GPU 1장, 시험은 GPU 1).

GPU 가 필요한 것은 @pytest.mark.gpu(nightly), 나머지(precheck 거부·import)는 slow.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("vslice_lib", REPO / "tests" / "vslice" / "vslice_lib.py")
mu = V.mu
OUTS = {"final": V.NAMES["final"], "trace": V.NAMES["trace"]}


@pytest.fixture(scope="module")
def ch(tmp_path_factory) -> V.Chain:
    return V.Chain(mu.build(tmp_path_factory.mktemp("cp_up")))


def _gpu() -> None:
    if not V.gpu_ok():
        pytest.skip("GPU 없음(nightly 시험)")


def _ref_estimate(params: int, seq: int, mb: int, vocab: int, hidden: int, layers: int) -> float:
    """cpt.md §3 ⑤ 식(바이트)."""
    return params * 16 + seq * mb * vocab * 4 * 3 + seq * mb * hidden * layers * 34


@pytest.mark.gpu
def test_cp_01_trains(ch) -> None:
    """CP-01: 수십 스텝 → final·trace, loss_final < loss_first, 계보·권리·체크포인트 꼴."""
    _gpu()
    r = ch.cpt_run()
    final, trace = r.need("final"), r.need("trace")
    m = V.measures(final)
    assert m["cpt.steps"] >= 20 and m["cpt.loss_final"] < m["cpt.loss_first"], {
        k: m.get(k) for k in ("cpt.steps", "cpt.loss_first", "cpt.loss_final")
    }
    assert m["cpt.determinism"]["ok"] is True, m["cpt.determinism"]
    assert m["cpt.ledger"]["unit"] == "토큰", m["cpt.ledger"]  # 장부 단위 줄(D2-0194)
    cj = V.read_json(final / "checkpoint.json")
    init = ch.checkpoint()
    assert cj["format"] == "hf" and cj["init"] == {
        "mode": "continued",
        "from_content_id": V.manifest(init)["content_id"],
    }
    lines = V.read_jsonl(trace / "trace.jsonl")
    assert (
        [x["step"] for x in lines] == list(range(1, len(lines) + 1))
        and cj["step"] == lines[-1]["step"]
        and cj["tokens_seen"] == lines[-1]["tokens"]
    )
    s = V.TINY_SCHEDULE
    assert (
        m["cpt.tokens_seen"] == m["cpt.steps"] * s["seq_len"] * s["micro_batch"] * s["grad_accum"]
    )
    for f in ("tokenizer-audit.json",):
        assert V.file_sha(final / f) == V.file_sha(init / f)
    assert V.manifest(final)["tokenizer_line"] == V.manifest(init)["tokenizer_line"]
    from pmodel_core import rights

    want = rights.meet([V.manifest(ch.mix())["rights"], V.manifest(init)["rights"]])
    assert V.manifest(final)["rights"] == want and want["release_weights"] == "deny"
    assert (
        V.parents_by_role(final)
        == V.parents_by_role(trace)
        == {"train": [V.manifest(ch.mix())["content_id"]], "init": [V.manifest(init)["content_id"]]}
    )
    assert (
        V.ledger_problems(m, "cpt") == []
        and V.no_abs_paths(final) == []
        and V.no_abs_paths(trace) == []
    )
    do = V.read_json(trace / "data_order.json")
    assert (
        do["order_rule"] == "sha256-doc-1"
        and do["seed"] == 0
        and do["sequences"] == lines[-1]["step"] * s["micro_batch"] * s["grad_accum"]
    )


@pytest.mark.gpu
def test_cp_02_reproducible(ch, tmp_path) -> None:
    """CP-02(VL-07): 같은 기계에서 두 번(다른 출력 루트) → final·trace content_id 같음. 음성 대조: PMODEL_CPT_BREAK=nondeterministic."""
    _gpu()
    c2 = V.Chain(mu.build(tmp_path / "twin"))
    a, b = ch.cpt_run(), c2.cpt_run()
    for role in ("final", "trace"):
        assert V.manifest(a.need(role))["content_id"] == V.manifest(b.need(role))["content_id"], (
            role
        )
    c3 = V.Chain(mu.build(tmp_path / "broken"))
    p = c3.cpt_params()
    r = V.run_tool(
        "cpt", "train", p, out=c3.out, outputs=OUTS, env={"PMODEL_CPT_BREAK": "nondeterministic"}
    )
    diff = V.weights_sha(r.need("final")) != V.weights_sha(a.need("final"))
    print("음성 대조(결정 조건 끔): 가중치 sha256 다름 =", diff)
    assert diff


@pytest.mark.slow
def test_cp_03_tokenizer_line_mismatch(ch) -> None:
    """CP-03: tokenizer_line 이 다른 init → edges_tokenizer_mismatch(precheck 만으로, GPU 없이)."""
    V.require("ckpt", "cpt")
    V.make_hf_cache_b(ch.out.parent)
    m = json.loads(json.dumps(V.TINY_MODEL))
    m["tokenizer"]["repo"] = V.TOKENIZER_REPO_B
    ck = V.run_tool(
        "ckpt",
        "import",
        {"model": m},
        out=ch.out,
        outputs={"checkpoint": "tiny-init-b", "tokenizer": "tiny-tokenizer-b"},
    )
    assert (
        V.manifest(ck.need("tokenizer"))["tokenizer_line"]
        != V.manifest(ch.tokenizer())["tokenizer_line"]
    )
    r = V.run_tool(
        "cpt",
        "train",
        ch.cpt_params(init=V.art(ck.need("checkpoint"))),
        out=ch.out,
        outputs=OUTS,
        precheck_only=True,
        env={"CUDA_VISIBLE_DEVICES": ""},
        run_id="cp03",
    )
    assert r.rc == 2 and r.says("edges_tokenizer_mismatch"), r.brief()


@pytest.mark.slow
def test_cp_04_binidx_without_blocklist_parent(ch, tmp_path) -> None:
    """CP-04(VL-04): blocklist parent 가 없는 binidx → 입력 경계 검사(binidx.exclusions_applied) 거부."""
    V.require("cpt")
    b = ch.mix()
    parents = [p for p in V.manifest(b)["parents"] if p["role"] != "blocklist"]
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(
        b, lambda p: None, name="cpt-tiny-binidx-noblock", fields={"parents": parents}, out=ch.out
    )
    r = V.run_tool(
        "cpt",
        "train",
        ch.cpt_params(train=V.art(bad)),
        out=ch.out,
        outputs=OUTS,
        precheck_only=True,
        env={"CUDA_VISIBLE_DEVICES": ""},
        run_id="cp04",
    )
    assert r.rc == 2 and r.says("input_invalid") and r.says("binidx.exclusions_applied"), r.brief()


@pytest.mark.slow
def test_cp_05_train_denied(ch, tmp_path) -> None:
    """CP-05: rights.train = deny 인 binidx → rights_action_denied."""
    V.require("cpt")
    b = ch.mix()
    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(
        b,
        lambda p: None,
        name="cpt-tiny-binidx-deny",
        fields={"rights": {**V.manifest(b)["rights"], "train": "deny"}},
        out=ch.out,
    )
    r = V.run_tool(
        "cpt",
        "train",
        ch.cpt_params(train=V.art(bad)),
        out=ch.out,
        outputs=OUTS,
        precheck_only=True,
        env={"CUDA_VISIBLE_DEVICES": ""},
        run_id="cp05",
    )
    assert r.rc == 2 and r.says("rights_action_denied"), r.brief()


@pytest.mark.slow
def test_cp_06_memory_estimate(ch) -> None:
    """CP-06: 메모리 식이 조율자 실측(14,098 MiB — hidden 512·층 4·어휘 248,128·seq 512×8)에 ±30% 안,
    gpu_memory_gb 를 작게 준 실행 → gpu_memory_insufficient(GPU 없이)."""
    V.require("cpt")
    params = 138_999_808  # ㉢ config 주석 「약 1.39억」 — 아래 대조는 식의 크기 수준만 봄
    est = _ref_estimate(params, 512, 8, 248_128, 512, 4) / 2**20
    assert abs(est - 14_098) / 14_098 <= 0.30, est
    sched = {**V.TINY_SCHEDULE, "seq_len": 64, "micro_batch": 8192}
    r = V.run_tool(
        "cpt",
        "train",
        ch.cpt_params(schedule=sched, gpu_memory_gb=1),
        out=ch.out,
        outputs=OUTS,
        precheck_only=True,
        env={"CUDA_VISIBLE_DEVICES": ""},
        run_id="cp06",
    )
    assert r.rc == 2 and r.says("gpu_memory_insufficient"), r.brief()


@pytest.mark.slow
def test_cp_07_workspace_import_engine_missing(ch) -> None:
    """CP-07: workspace 환경(torch 없음)에서 entry·checks·params import 됨, 실행 → engine_missing."""
    V.require("cpt")
    env = {**os.environ, "PYTHONPATH": str(REPO / "tools" / "cpt" / "src")}
    p = subprocess.run(
        [str(V.PY_WS), "-c", "import pmodel_cpt.cli, pmodel_cpt.checks, pmodel_cpt.params"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    r = V.run_tool(
        "cpt", "train", ch.cpt_params(), out=ch.out, outputs=OUTS, python=V.PY_WS, run_id="cp07"
    )
    assert r.rc == 2 and r.says("engine_missing"), r.brief()


@pytest.mark.gpu
def test_cp_08_order_recompute(ch, tmp_path) -> None:
    """CP-08: data_order 의 순서 기록을 바꾼 trace → cpt.order_recompute 실패."""
    _gpu()
    trace = ch.cpt_run().need("trace")

    def swap(p: Path) -> None:
        d = V.read_json(p / "data_order.json")
        d["order_sha256"] = "0" * 64
        (p / "data_order.json").write_text(json.dumps(d, sort_keys=True), encoding="utf-8")

    ch = ch.fork(tmp_path / "neg")  # 음성 대조는 별도 출력 루트에서만
    bad = V.recommit(trace, swap, name="cpt-tiny-trace-swapped", out=ch.out)
    r = V.run_postcheck("cpt", bad, out=ch.out)
    print("음성 대조(순서 기록 바꿈):", r.rc, r.says("cpt.order_recompute"))
    assert r.rc != 0 and r.says("cpt.order_recompute"), r.brief()


@pytest.mark.gpu
def test_cp_09_sample(ch) -> None:
    """CP-09: 표본(--limit 3) → 3 스텝, status.sample.json, 승격 거부."""
    from pmodel_core import registry

    _gpu()
    r = V.run_tool(
        "cpt",
        "train",
        ch.cpt_params(limit=3),
        out=ch.out,
        outputs={"final": "cpt-tiny-s", "trace": "cpt-tiny-trace-s"},
        run_id="cp09",
    )
    final = r.need("final")
    assert V.measures(final)["cpt.steps"] == 3 and (r.run_dir / "status.sample.json").is_file()
    probs = registry.promotion_problems(ch.out, artifact_dir=final, alias="approved")
    assert probs, "표본 산출물인데 승격 거부 사유가 없음"
