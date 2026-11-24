# SPDX-License-Identifier: Apache-2.0
"""생성 채점 엔진의 배치 불변 모드 정책(파라미터 batch_invariant — docs/tools/eval.md §39) — 구현자 최소 시험(GPU 없음).

사고(2026-11-24): `pmodel run a0m_gen_tune --run qwen3-5-9b` → vLLM 0.28 「batch_invariant mode is not supported for GDN_ATTN」
(Qwen3.5 Gated DeltaNet 층). 처분: 측정 전용 단계만 끄고 재며 결과에 「배치 불변 아님」을 남김, 그 밖은 지금처럼 반드시 켬.

- 가짜 생성 엔진 손잡이 bi_unsupported=1 로 그 오류를 흉내 → best_effort 는 끄고 재며 bundle·measures 에 기록, required(기본)는 멈춤
- 기본 정책은 칸이 없음(정체성·bundle·measures 꼴이 이 판 전과 같음)
- 가짜 vLLM 작업 프로세스(tests/fake_vllm_worker.py)로 실제 감싸개의 재기동·표준 오류 찾기: 미지원 글이 있을 때만 끄고 다시 띄움,
  다른 기동 실패는 다시 띄우지 않음
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_support as GS  # noqa: E402

sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_eval import checks  # noqa: E402
from pmodel_eval._vendor import manifest as M  # noqa: E402, N812
from pmodel_eval.engines import bipolicy as BI  # noqa: E402, N812
from pmodel_eval.engines import fakegen as FG  # noqa: E402, N812
from pmodel_eval.engines import vllmgen as V  # noqa: E402, N812

KNOB = {"PMODEL_EVAL_FAKE_GEN": "bi_unsupported=1"}


def _setup(tmp_path):
    out = tmp_path / "out"
    items = GS.gen_items(8)
    suite = GS.FX.make_suite(out, items=items, name="suite")
    model = GS.make_model(out, name="instruct")
    return out, suite, model


def _read(art: Path, name: str) -> dict:
    return json.loads((art / name).read_text(encoding="utf-8"))


def _params(art: Path) -> dict:
    return M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]["params"]


def _manifest(art: Path) -> dict:
    return _read(art, "manifest.json")


# ───────────────────── 정책 함수 ─────────────────────


def test_policy_start_rules():
    calls: list[bool] = []

    def unsupported(on: bool) -> str:
        calls.append(on)
        if on:
            raise BI.BatchInvariantUnsupportedError(
                "VLLM batch_invariant mode is not supported for GDN_ATTN."
            )
        return "eng"

    eng, rec = BI.start(unsupported, "best_effort")
    assert eng == "eng" and calls == [True, False]
    assert rec == {
        "batch_invariant": False,
        "policy": "best_effort",
        "reason": "VLLM batch_invariant mode is not supported for GDN_ATTN.",
    }
    calls.clear()
    with pytest.raises(BI.BatchInvariantUnsupportedError):
        BI.start(unsupported, "required")
    assert calls == [True]  # required 는 다시 띄우지 않음

    def other(on: bool) -> str:
        calls.append(on)
        raise RuntimeError("CUDA out of memory")

    calls.clear()
    with pytest.raises(RuntimeError, match="out of memory"):
        BI.start(other, "best_effort")
    assert calls == [True]  # 다른 기동 실패는 끈 재기동으로 덮지 않음
    assert BI.start(lambda on: on, "best_effort")[1] == {
        "batch_invariant": True,
        "policy": "best_effort",
        "reason": None,
    }
    with pytest.raises(ValueError):
        BI.start(lambda on: on, "maybe")


def test_find_unsupported_in_engine_log():
    line = "(EngineCore pid=9) ERROR 11-24 [core.py:1346] RuntimeError: VLLM batch_invariant mode is not supported for GDN_ATTN.\n"
    assert (
        BI.find_unsupported("앞 줄\n" + line)
        == "VLLM batch_invariant mode is not supported for GDN_ATTN."
    )
    assert BI.find_unsupported("RuntimeError: Engine core initialization failed.") is None


def test_fake_knob_does_not_change_version():
    """bi_unsupported 는 출력을 바꾸지 않는 손잡이 — 판 문자열(derivation_key 재료)에 붙지 않음."""
    assert FG.version_of(FG.parse_knob("bi_unsupported=1")) == FG.FAKE_GEN_VERSION
    with pytest.raises(ValueError):
        FG.parse_knob("bi_unsupported=2")


# ───────────────────── 종단(가짜 생성 엔진) ─────────────────────


def test_best_effort_falls_back_and_records(tmp_path):
    out, suite, model = _setup(tmp_path)
    r, art = GS.run_eval(
        tmp_path,
        out,
        GS.gen_params(out, suite, model, batch_invariant="best_effort"),
        "be",
        env=KNOB,
    )
    assert r.returncode == 0, r.stderr
    b = _read(art, "bundle.json")
    assert b["batch_invariant"] == {
        "batch_invariant": False,
        "policy": "best_effort",
        "reason": FG.FAKE_UNSUPPORTED,
    }
    det = _read(art, "measures.json")["eval.determinism"]
    assert det["ok"] is False and det["batch_invariant"] is False
    assert det["batch_invariant_policy"] == "best_effort"
    assert det["batch_invariant_reason"] == FG.FAKE_UNSUPPORTED
    params = _params(art)
    assert params["batch_invariant"] == "best_effort"  # 정체성에 듦 — required 결과와 섞이지 않음
    assert checks.postcheck(art) == []


def test_required_stops_with_error_code(tmp_path):
    out, suite, model = _setup(tmp_path)
    r, art = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "rq", env=KNOB)
    assert r.returncode == 2 and art is None
    st = GS.KF.status(tmp_path / "runs" / "rq")
    assert st["error_type"] == "engine_batch_invariant_unsupported", st
    assert "GDN" not in st["message"] and FG.FAKE_UNSUPPORTED in st["message"]


def test_best_effort_keeps_invariance_when_supported(tmp_path):
    out, suite, model = _setup(tmp_path)
    r, art = GS.run_eval(
        tmp_path, out, GS.gen_params(out, suite, model, batch_invariant="best_effort"), "on"
    )
    assert r.returncode == 0, r.stderr
    assert _read(art, "bundle.json")["batch_invariant"] == {
        "batch_invariant": True,
        "policy": "best_effort",
        "reason": None,
    }
    det = _read(art, "measures.json")["eval.determinism"]
    assert det["ok"] is True and det["batch_invariant_reason"] is None
    assert checks.postcheck(art) == []


def test_default_policy_leaves_no_trace(tmp_path):
    """기본(required)·명시 required 는 같은 정체성·같은 content_id, bundle·measures·resolved params 에 새 칸 없음."""
    out, suite, model = _setup(tmp_path)
    r1, a1 = GS.run_eval(tmp_path, out, GS.gen_params(out, suite, model), "d1")
    r2, a2 = GS.run_eval(
        tmp_path, out, GS.gen_params(out, suite, model, batch_invariant="required"), "d2"
    )
    assert r1.returncode == 0 and r2.returncode == 0, (r1.stderr, r2.stderr)
    m1, m2 = _manifest(a1), _manifest(a2)
    assert m1["content_id"] == m2["content_id"] and m1["derivation_key"] == m2["derivation_key"]
    assert "batch_invariant" not in _read(a1, "bundle.json")
    det = _read(a1, "measures.json")["eval.determinism"]
    assert det == {"engine": "fake", "rule": FG.FAKE_GEN_VERSION, "ok": True}
    assert "batch_invariant" not in _params(a1)


def test_likelihood_rejects_best_effort(tmp_path):
    out, suite, model = _setup(tmp_path)
    p = GS.FSUP.eval_params(out, suite, model, batch_invariant="best_effort")
    r, _a = GS.run_eval(tmp_path, out, p, "lk")
    assert r.returncode == 2
    assert GS.KF.status(tmp_path / "runs" / "lk")["error_type"] == "param_invalid"


def test_postcheck_catches_tampered_record(tmp_path):
    """음성 대조: bundle 의 배치 불변 기록을 「켬」으로 고치면(measures 와 어긋남) eval.batch_invariant_recorded 가 잡음, 칸을 지워도 잡음."""
    out, suite, model = _setup(tmp_path)
    r, art = GS.run_eval(
        tmp_path,
        out,
        GS.gen_params(out, suite, model, batch_invariant="best_effort"),
        "tp",
        env=KNOB,
    )
    assert r.returncode == 0, r.stderr
    p = art / "bundle.json"
    b = json.loads(p.read_text(encoding="utf-8"))
    p.chmod(0o644)
    b["batch_invariant"] = {"batch_invariant": True, "policy": "best_effort", "reason": None}
    p.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
    probs = checks.postcheck(art)
    assert any("eval.batch_invariant_recorded" in x for x in probs), probs
    del b["batch_invariant"]
    p.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
    probs = checks.postcheck(art)
    assert any("eval.batch_invariant_recorded" in x for x in probs), probs


# ───────────────────── 실제 감싸개 + 가짜 작업 프로세스 ─────────────────────


def _gen(monkeypatch, tmp_path, kind: str, policy: str) -> tuple[object, Path]:
    log = tmp_path / f"launch-{kind}-{policy}.txt"
    worker = str(HERE / "fake_vllm_worker.py")
    monkeypatch.setattr(V, "worker_command", lambda: [sys.executable, worker, kind, str(log)])
    eng = V.VllmGenerator(
        model_dir=tmp_path,
        tokenizer_dir=tmp_path,
        template_kwargs={},
        bos_prefix=[],
        batch=4,
        seed=0,
        max_tokens=8,
        mode="current",
        batch_invariant=policy,
    )
    return eng, log


def _launches(log: Path) -> list[str]:
    return log.read_text(encoding="utf-8").split()


def test_vllm_wrapper_gdn_best_effort(monkeypatch, tmp_path, capfd):
    eng, log = _gen(monkeypatch, tmp_path, "gdn", "best_effort")
    try:
        assert _launches(log) == ["1", "0"]  # 켬 → 미지원 → 끔으로 다시
        det = eng.determinism  # type: ignore[attr-defined]
        assert det["batch_invariant"] is False and det["ok"] is False
        assert det["batch_invariant_policy"] == "best_effort"
        assert (
            det["batch_invariant_reason"]
            == "VLLM batch_invariant mode is not supported for GDN_ATTN."
        )
        assert eng.bi_record["batch_invariant"] is False  # type: ignore[attr-defined]
    finally:
        eng.close()  # type: ignore[attr-defined]
    assert (
        "GDN_ATTN" in capfd.readouterr().err
    )  # 엔진 표준 오류는 그대로 흘려 보냄(실행 기록에 남음)


def test_vllm_wrapper_gdn_required(monkeypatch, tmp_path):
    with pytest.raises(BI.BatchInvariantUnsupportedError, match="GDN_ATTN"):
        _gen(monkeypatch, tmp_path, "gdn", "required")
    assert _launches(tmp_path / "launch-gdn-required.txt") == ["1"]


def test_vllm_wrapper_other_failure_not_retried(monkeypatch, tmp_path):
    with pytest.raises(RuntimeError, match="initialization failed") as ei:
        _gen(monkeypatch, tmp_path, "oom", "best_effort")
    assert not isinstance(ei.value, BI.BatchInvariantUnsupportedError)
    assert _launches(tmp_path / "launch-oom-best_effort.txt") == ["1"]


def test_vllm_wrapper_required_ok_keeps_old_fields(monkeypatch, tmp_path):
    eng, log = _gen(monkeypatch, tmp_path, "ok", "required")
    try:
        assert _launches(log) == ["1"]
        assert set(eng.determinism) == {  # type: ignore[attr-defined]
            "engine", "temperature", "seed", "batch", "tensor_parallel", "prefix_caching",
            "batch_invariant", "ok", "scope",
        }  # fmt: skip
        assert eng.determinism["batch_invariant"] is True  # type: ignore[attr-defined]
    finally:
        eng.close()  # type: ignore[attr-defined]


def test_vllm_wrapper_engine_without_mode(monkeypatch, tmp_path):
    """엔진이 배치 불변 모드를 모르면(init 은 되나 거짓) required 는 멈추고 best_effort 는 끔으로 다시 띄워 기록."""
    with pytest.raises(BI.BatchInvariantUnsupportedError):
        _gen(monkeypatch, tmp_path, "unknown", "required")
    eng, log = _gen(monkeypatch, tmp_path, "unknown", "best_effort")
    try:
        assert _launches(log) == ["1", "0"]
        assert eng.determinism["batch_invariant_reason"]  # type: ignore[attr-defined]
    finally:
        eng.close()  # type: ignore[attr-defined]
