# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, PLR2004, E501 — assert, 시험 수치, 긴 줄
"""RG-ctx(장부 D2-0960 — docs/tools/respgen.md §31) 최소 자기 시험: 선택 파라미터 engine_max_model_len(지역 vLLM 문맥 상한).

- 주지 않으면 vllm.LLM 인자·엔진 init 요청·resolved params 본문에 칸이 없음(기존 run 의 열쇠·바이트 불변 — 골든은 test_srw_compat·test_srj·test_tch 가 그대로 봄).
- 주면 init 요청 → vllm.LLM(max_model_len=값) 으로 전달 · 가짜 엔진의 문맥 상한도 그 값(프롬프트 상한이 줄어듦 — 의도).
- seq_len + max_new(selfgen 은 출력 상한 + 1)보다 작거나 끝점 교사에 주면 시작 전 param_invalid.
계약 시험·넓은 음성 대조는 test-engineer 몫.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest
import self_fx as S
from pmodel_respgen import consts as K
from pmodel_respgen import selfchecks as SC
from pmodel_respgen import selfrun as RUN
from pmodel_respgen.engines import vllm as V
from pmodel_respgen.engines.fake import FAKE_MAX_MODEL_LEN, FakeEngine
from pmodel_respgen.params import RespgenAllParams, SelfgenParams, SelfrwParams

# ── vllm.LLM 인자 ──


def test_ctx_kwargs_empty_without_param() -> None:
    assert V.ctx_kwargs({"seed": 7, "batch": 16}) == {}
    assert V.ctx_kwargs({"max_model_len": None}) == {}


def test_ctx_kwargs_with_param() -> None:
    assert V.ctx_kwargs({"max_model_len": 32768}) == {"max_model_len": 32768}


def test_worker_llm_call_adds_only_ctx_kwargs() -> None:
    """작업 프로세스의 vllm.LLM 부름 — RG-ctx 직전(HEAD 51b9418) 인자 일곱 그대로 + **ctx_kwargs(req) 하나(소스 글 대조)."""
    src = (Path(V.__file__)).read_text(encoding="utf-8")
    call = src[src.index("self.llm = vllm.LLM(") :]
    call = call[: call.index("\n        )")]
    args = [x.strip().rstrip(",") for x in call.splitlines()[1:]]
    assert args == ["model=str(view)", "tokenizer=str(view)", 'dtype="bfloat16"', "seed=self.seed", "tensor_parallel_size=1",
                    'max_num_seqs=int(req["batch"])', "enable_prefix_caching=False", "**ctx_kwargs(req)"]  # fmt: skip


# ── 엔진 init 요청(작업 프로세스로 가는 줄) ──


class _Proc:
    def __init__(self) -> None:
        self.stdin = io.StringIO()
        info = {"versions": {"vllm": "x"}, "batch_invariant": True, "max_model_len": 32768}
        self.stdout = io.StringIO(json.dumps({"ok": True, "result": info}) + "\n")

    def poll(self) -> int | None:
        return None


def _init_request(monkeypatch: pytest.MonkeyPatch, **kw: Any) -> dict[str, Any]:
    procs: list[_Proc] = []

    def popen(*_a: Any, **_k: Any) -> _Proc:
        procs.append(_Proc())
        return procs[-1]

    monkeypatch.setattr(V.subprocess, "Popen", popen)
    V.VllmEngine(
        model_dir=Path("/m"),
        tokenizer_dir=Path("/t"),
        declaration={},
        batch=4,
        seed=0,
        mode="current",
        **kw,
    )
    return json.loads(procs[0].stdin.getvalue().splitlines()[0])


def test_init_request_has_no_ctx_cell_without_param(monkeypatch: pytest.MonkeyPatch) -> None:
    # rewrite(ids_mode 없음) — 판 2 의 init 글 그대로 · selfrw·selfgen(ids_mode) — 칸 없음
    assert set(_init_request(monkeypatch)) == {
        "op",
        "model_dir",
        "tokenizer_dir",
        "seed",
        "batch",
        "max_new",
        "template_kwargs",
        "system",
    }
    got = _init_request(monkeypatch, ids_mode={"max_new": 1024, "bos_prefix": [2]})
    assert "max_model_len" not in got
    assert "max_model_len" not in _init_request(
        monkeypatch, ids_mode={"max_new": 1024, "bos_prefix": [2]}, max_model_len=None
    )


def test_init_request_carries_param(monkeypatch: pytest.MonkeyPatch) -> None:
    got = _init_request(
        monkeypatch, ids_mode={"max_new": 1024, "bos_prefix": [2]}, max_model_len=32768
    )
    assert got["max_model_len"] == 32768


# ── 파라미터 · 본문 ──


REF = {
    "ref": "art://x/y@approved",
    "content_id": "merkle:sha256:" + "0" * 64,
    "path": "<output>/x/y/000000000000",
}


def _srw(**over: Any) -> SelfrwParams:
    base = {"mixed": REF, "verifier": REF,
            "prohibited_models": [], "max_new": 1024, "seq_len": 8192, "batch": 4}  # fmt: skip
    return SelfrwParams.model_validate({**base, **over})


def test_body_drops_null_and_keeps_value() -> None:
    assert "engine_max_model_len" not in RUN.body_for("selfrw", "selfrw", _srw())["params"]
    assert (
        RUN.body_for("selfrw", "selfrw", _srw(engine_max_model_len=32768))["params"][
            "engine_max_model_len"
        ]
        == 32768
    )


def test_field_is_last_in_every_model() -> None:
    # 맨 끝 칸 — 앞 칸 순서·기본값 불변(dump 바이트)
    for m in (SelfrwParams, SelfgenParams, RespgenAllParams):
        assert list(m.model_fields)[-1] == "engine_max_model_len"


def test_ctx_findings_selfrw_bound() -> None:
    assert SC.ctx_findings("selfrw", _srw()) == []
    assert SC.ctx_findings("selfrw", _srw(engine_max_model_len=8192 + 1024)) == []
    bad = SC.ctx_findings("selfrw", _srw(engine_max_model_len=8192 + 1023))
    assert [(x.item, x.error) for x in bad] == [("params.schema", "param_invalid")]
    assert "9216" in bad[0].message
    # 사람 값이 비어 있으면 여기서 셈하지 않음(params.values_present 가 먼저 거부)
    assert SC.ctx_findings("selfrw", _srw(seq_len=None, engine_max_model_len=10)) == []


def test_ctx_findings_served_and_selfgen() -> None:
    p = _srw(engine_max_model_len=32768).model_copy(update={"engine": "openai_http"})
    assert [x.error for x in SC.ctx_findings("selfrw", p)] == ["param_invalid"]
    sg = SelfgenParams.model_validate({"records": REF, "model": REF,
                                       "generator": "g", "generator_entry": S.ENTRY, "deploy_start": "g", "pair": None,
                                       "prohibited_models": [], "batch": 4})  # fmt: skip
    assert SC.ctx_findings("selfgen", sg) == []
    assert (
        SC.ctx_findings(
            "selfgen", sg.model_copy(update={"engine_max_model_len": K.SG_MAX_NEW_V1 + 1})
        )
        == []
    )
    assert [
        x.error
        for x in SC.ctx_findings(
            "selfgen", sg.model_copy(update={"engine_max_model_len": K.SG_MAX_NEW_V1})
        )
    ] == ["param_invalid"]


# ── 가짜 엔진 ──


def test_fake_engine_follows_param() -> None:
    assert FakeEngine(batch=1, seed=0).max_model_len() == FAKE_MAX_MODEL_LEN
    assert FakeEngine(batch=1, seed=0, max_model_len=5120).max_model_len() == 5120


# ── 종단(가짜 엔진 — 지역 CPU) ──


def test_precheck_rejects_small_ctx(tmp_path: Path) -> None:
    out = tmp_path / "out"
    p = S.srw_world(out)
    code, _st, log = S.run(
        "selfrw",
        {**p, "engine_max_model_len": p["seq_len"] + p["max_new"] - 1},
        out,
        tmp_path / "r1",
        extra=("--precheck-only",),
    )
    assert code != 0 and "param_invalid" in log and "engine_max_model_len" in log
    code, _st, log = S.run(
        "selfrw",
        {**p, "engine_max_model_len": p["seq_len"] + p["max_new"]},
        out,
        tmp_path / "r2",
        extra=("--precheck-only",),
    )
    assert code == 0, log


def test_rewrite_rejects_param(tmp_path: Path) -> None:
    # rewrite(판 2 고정)는 이 칸을 받지 않음 — 다른 명령 전용 파라미터(params.command_fit)
    import respgen_fx as X  # noqa: PLC0415

    out = tmp_path / "out"
    p = X.world(out)
    code, _st, log = S.run(
        "rewrite",
        {**p, "engine_max_model_len": 32768},
        out,
        tmp_path / "r",
        extra=("--precheck-only",),
    )
    assert code != 0 and "params.command_fit" in log


def _too_long(out: Path, st: dict[str, Any]) -> int:
    """보고 산출 report.json 의 모든 prompt_too_long 셈의 합(꼴별·사유별 칸 전부)."""
    rep = json.loads((out / st["srw_report"] / "report.json").read_text(encoding="utf-8"))

    def walk(x: Any) -> int:
        if isinstance(x, dict):
            return sum(
                int(v) if k == "prompt_too_long" and isinstance(v, int) else walk(v)
                for k, v in x.items()
            )
        if isinstance(x, list):
            return sum(walk(v) for v in x)
        return 0

    return walk(rep)


def test_small_ctx_shrinks_prompt_limit(tmp_path: Path) -> None:
    """상한을 주면 프롬프트 상한(값 − max_new)이 줄어 긴 프롬프트가 prompt_too_long 으로 빠짐 — 주지 않은 run 과 산출이 갈림(음성 대조: 칸이 본문·엔진에 실제로 닿음)."""
    out = tmp_path / "out"
    p = {**S.srw_world(out), "seq_len": 64, "max_new": 64}
    code, st0, log = S.run("selfrw", p, out, tmp_path / "r0")
    assert code == 0, log
    code, st1, log = S.run("selfrw", {**p, "engine_max_model_len": 128}, out, tmp_path / "r1")
    assert code == 0, log
    assert st0["selfrw"] != st1["selfrw"] and st0["srw_report"] != st1["srw_report"]
    assert _too_long(out, st0) == 0
    assert _too_long(out, st1) > 0
