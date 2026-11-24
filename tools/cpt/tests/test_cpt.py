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
from pmodel_cpt.params import TrainParams  # noqa: E402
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
    # D2-0429: headroom_share 는 cache_ignore — 선언(tool.toml)과 코드(checks.CACHE_IGNORE)가 같은 목록, 범위·기본값도 선언에 있음
    t = tomllib.loads((Path(toolspec.TOOL_TOML)).read_text(encoding="utf-8"))
    assert t["tool"]["cache_ignore"] == list(checks.CACHE_IGNORE) == ["log_level", "headroom_share", "resume_every_tokens", "forgetting_alarm", "domain_alarm", "gpus", "gpu_memory_gb"]  # C3: 재개 간격 · C4: 장비 최대 연산량(cpt.md §15.12) · C5: 학습 중 경보 둘(§15.8·§15.8a) · R-M1: 장비 선언 둘(§14.7)
    h = t["parameters"]["headroom_share"]
    assert h["type"] == "float" and h["default"] == 0.1 and h["minimum"] == 0
    assert h["exclusive_maximum"] == 1 and "required" not in h
    assert not hasattr(checks, "MEMORY_SHARE")  # 옛 상수는 없어짐 — 임계는 headroom_share 에서만
    assert "여유 몫" in t["errors"]["gpu_memory_insufficient"]["recovery"]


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


def _real_params(tmp_path: Path) -> dict:
    out = tmp_path / "o"
    b, init = _world(out)
    return FX.cpt_bundle(out, b, init)["params"]


def test_headroom_threshold_same_as_old_constant(tmp_path):
    """기본 0.10 에서 임계가 옛 `0.9 × gpu_memory_gb × 10⁹` 와 같은 부동소수 값(곱셈 순서까지 — cpt.md §14.2 ①)."""
    base = _real_params(tmp_path)
    for gb in (1, 8, 16, 24, 40, 48, 80, 96, 141, 180, 192, 288):
        p = TrainParams.model_validate({**base, "gpu_memory_gb": gb})
        assert p.headroom_share == 0.10
        assert checks.memory_threshold_bytes(p) == 0.9 * gb * 1e9, gb
        q = TrainParams.model_validate({**base, "gpu_memory_gb": gb, "headroom_share": 0.20})
        assert checks.memory_threshold_bytes(q) == (1 - 0.20) * gb * 1e9 < 0.9 * gb * 1e9


def test_headroom_share_decides_and_message(tmp_path):
    out = tmp_path / "o"
    b, _ = _world(out)
    big = FX.make_fake_checkpoint(out, line=LINE, name="big-init", params=3_000_000_000)

    def run(gb: int, **extra):
        raw = FX.cpt_bundle(out, b, big, gpu_memory_gb=gb)["params"]
        plan = checks.precheck({**raw, **extra}, out)
        msg = [f.message for f in plan.failures if f.error == "gpu_memory_insufficient"]
        return plan, msg

    plan, _ = run(80)
    est = plan.memory_estimate_gb  # 장당 필요 추정(GB)
    gb = int(est / 0.9) + 1  # 기본(0.10)에서는 통과하고 여유 몫 0.20 에서는 거부되는 한 장 메모리
    assert est <= 0.9 * gb < gb * 1.0 and est > 0.8 * gb, (est, gb)
    plan, msg = run(gb)
    assert not msg  # 옛 상수 0.9 와 같은 판정(통과)
    plan, msg = run(gb, headroom_share=0.20)
    assert len(msg) == 1 and f"gpu_memory_gb {gb} 의 80%" in msg[0]  # 같은 추정이 거부로 갈림
    assert run(gb, headroom_share=0.0)[1] == []  # 여유 없음 — 통과
    # 메시지의 「N%」: 기본값에서 옛 「90%」 와 같은 글자
    plan, msg = run(1)
    assert len(msg) == 1 and "gpu_memory_gb 1 의 90%" in msg[0]
    assert "의 50%" in run(1, headroom_share=0.5)[1][0]


def test_headroom_share_is_cache_ignore_identity_unchanged(tmp_path):
    base = _real_params(tmp_path)
    a = TrainParams.model_validate(base)
    b = TrainParams.model_validate({**base, "headroom_share": 0.25})
    assert "headroom_share" not in checks.params_for_identity(b)
    assert checks.params_for_identity(a) == checks.params_for_identity(b)
    for role in checks.ROLES:
        assert checks.resolved_body(a, role) == checks.resolved_body(b, role)
        assert "headroom_share" in checks.resolved_body(b, role)["params_hash_excludes"]
        ka = checks.derivation_key(a, role, line=LINE, engine_versions={})
        kb = checks.derivation_key(b, role, line=LINE, engine_versions={})
        assert ka == kb  # 값을 바꿔도 derivation_key(= 산출 정체) 불변
    # 음성 대조: 정체에 드는 파라미터(num_gpus — R-M1 부터 gpu_memory_gb 는 cache_ignore, §14.7)는 키를 가름 — 위 같음이 우연이 아님
    c = TrainParams.model_validate({**base, "gpus": 2, "num_gpus": 2})
    assert checks.derivation_key(
        a, "final", line=LINE, engine_versions={}
    ) != checks.derivation_key(c, "final", line=LINE, engine_versions={})


@pytest.mark.parametrize("bad", [-0.1, 1.0, 1.5])
def test_headroom_share_range(tmp_path, bad):
    raw = _real_params(tmp_path)
    plan = checks.precheck({**raw, "headroom_share": bad}, tmp_path / "o")
    assert [(f.item, f.error) for f in plan.failures] == [("params.schema", "param_invalid")]
    assert "headroom_share" in plan.failures[0].message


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


def _bos(ids: list[int]) -> dict:
    return {"bos": {"prefix_ids": ids, "add_bos_token": bool(ids), "conflict": False}}


def test_precheck_bos_prefix_edges(tmp_path):
    """edges.bos_prefix(D2-0419) — blend 의 문서 머리 BOS 접두(칸 없음 = [])가 init 체크포인트 bos.prefix_ids(칸 없음 = [])와 다르면 실행 전 거부."""
    bad = ("edges.bos_prefix", "edges_tokenizer_mismatch")

    def fails(out: Path, b: Path, init: Path) -> set[tuple[str, str]]:
        return _fails(checks.precheck(FX.cpt_bundle(out, b, init)["params"], out))

    # 접두 [2] 인 학습 데이터 ↔ bos 칸 없는 init(옛 ckpt 산출): 거부
    out = tmp_path / "a"
    b, init_none = _world(out, bos_prefix=[2])
    assert bad in fails(out, b, init_none)
    # 같은 접두면 통과, 다른 접두면 거부
    init2 = FX.make_fake_checkpoint(out, line=LINE, name="bos2-init", meta_extra=_bos([2]))
    init3 = FX.make_fake_checkpoint(out, line=LINE, name="bos3-init", meta_extra=_bos([3]))
    assert bad not in fails(out, b, init2)
    assert bad in fails(out, b, init3)
    # 접두 칸이 없는 학습 데이터(판 4 이전)는 빈 접두 — bos 없는 init 과는 통과(기존 tiny 산출), 비지 않은 접두의 init 과는 거부
    out2 = tmp_path / "b"
    b2, init_none2 = _world(out2)
    assert bad not in fails(out2, b2, init_none2)
    init_empty = FX.make_fake_checkpoint(out2, line=LINE, name="bos0-init", meta_extra=_bos([]))
    assert bad not in fails(out2, b2, init_empty)
    init2b = FX.make_fake_checkpoint(out2, line=LINE, name="bos2-init", meta_extra=_bos([2]))
    assert bad in fails(out2, b2, init2b)


def test_binidx_bos_prefixed_boundary_negative(tmp_path):
    """binidx.bos_prefixed — 문서가 blend 의 접두로 시작하지 않으면 경계 검사가 잡고(음성 대조), 접두를 붙인 것은 통과."""
    out = tmp_path / "a"
    b, _ = _world(out, bos_prefix=[2, 5])
    assert BX.boundary_problems(b, json.loads((b / "manifest.json").read_text()), out) == []
    out2 = tmp_path / "b"
    b2, _ = _world(out2, bos_prefix=[2, 5], docs_without_prefix=True)
    probs = BX.boundary_problems(b2, json.loads((b2 / "manifest.json").read_text()), out2)
    assert any(p.startswith("binidx.bos_prefixed") and "시작하지 않음" in p for p in probs), probs
    # 칸의 꼴이 틀림
    out3 = tmp_path / "c"
    b3, _ = _world(out3, bos_prefix=[2])
    blend = json.loads((b3 / "blend.json").read_text())
    blend["bos_prefix_ids"] = "2"
    (b3 / "blend.json").write_text(json.dumps(blend))
    probs = BX.boundary_problems(b3, json.loads((b3 / "manifest.json").read_text()), out3)
    assert any(p.startswith("binidx.bos_prefixed") and "목록이 아님" in p for p in probs), probs


def test_checkpoint_inherits_declaration_and_bos(tmp_path):
    """산출 checkpoint.json 이 init 의 declaration·bos 를 값 그대로 이어 적고(없으면 칸도 없음), 이어받지 않은 산출은 종료 검사가 잡음."""
    decl = {"arch": "qwen3", "chat_template": "none", "released": "2025-01-01", "license": "x"}
    out = tmp_path / "o"
    init = FX.make_fake_checkpoint(
        out, line=LINE, name="decl-init", meta_extra={"declaration": decl, **_bos([2])}
    )
    init_meta = json.loads((init / "checkpoint.json").read_text())
    got = checks.inherited_of(init_meta)
    assert got == {"declaration": decl, **_bos([2])}  # source·text_body·roundtrip 은 잇지 않음
    assert checks.inherited_of({"arch": "x"}) == {}
    final = tmp_path / "final"
    final.mkdir()
    (final / "checkpoint.json").write_text(json.dumps({**init_meta, **got}))
    assert checks.inherited_problems(final, init) == []
    # 음성 대조: bos 탈락·declaration 변조·init 에 없는 칸이 생김
    for meta, key in (
        ({k: v for k, v in init_meta.items() if k != "bos"}, "bos"),
        ({**init_meta, "declaration": {**decl, "license": "y"}}, "declaration"),
    ):
        (final / "checkpoint.json").write_text(json.dumps(meta))
        probs = checks.inherited_problems(final, init)
        assert probs and all(p.startswith("cpt.declaration_inherited") for p in probs)
        assert any(key in p for p in probs)
    bare = FX.make_fake_checkpoint(out, line=LINE, name="bare-init")
    (final / "checkpoint.json").write_text(json.dumps({**init_meta}))
    assert checks.inherited_problems(final, bare)  # init 에 없는 bos·declaration 이 산출에 있음
