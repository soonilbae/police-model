# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, S101, PLR2004, E501 — 모듈 한 글자 별칭, assert, 시험 수치, 긴 줄
"""EV-ctx(docs/tools/eval.md §46 — respgen 선례 RG-ctx) 구현자 최소 시험: 선택 파라미터 engine_max_model_len·engine_max_num_seqs.

- 주지 않으면 vllm.LLM 인자·엔진 init 요청·resolved params 본문에 칸이 없음(기존 run 의 열쇠·바이트 불변 — 생성 골든은
  test_eval_adapter::test_generation_bytes_unchanged_without_adapter 가 그대로 봄).
- 주면 init 요청 → vllm.LLM(max_model_len=값) · 엔진 배치(max_num_seqs·호출 크기) = engine_max_num_seqs.
- 우도 채점(hf)·끝점(openai_http)에 주거나 문맥 상한 < 출력 상한 + 1 이면 시작 전 param_invalid, 남긴 문항이 상한을 넘으면 생성 전 param_invalid.
합성 문항·가짜 엔진만(GPU 없음). 계약 시험·넓은 음성 대조는 test-engineer 몫.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adapter_support as AS  # noqa: E402
import gen_support as GS  # noqa: E402
import test_eval_served as TS  # noqa: E402

sys.path.insert(0, str(HERE.parent / "src"))
from pmodel_eval import adapterflow as AF  # noqa: E402
from pmodel_eval import checks  # noqa: E402
from pmodel_eval import genflow as GF  # noqa: E402
from pmodel_eval import genscore as G  # noqa: E402
from pmodel_eval.engines import vllmgen as V  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402

FX = GS.FX

# ── vllm.LLM 인자 ──


def test_ctx_kwargs() -> None:
    assert V.ctx_kwargs({"seed": 7, "batch": 64}) == {}
    assert V.ctx_kwargs({"max_model_len": None}) == {}
    assert V.ctx_kwargs({"max_model_len": 16384}) == {"max_model_len": 16384}


def test_worker_llm_call_adds_only_ctx_kwargs() -> None:
    """작업 프로세스의 vllm.LLM 부름 — EV-ctx 직전 인자 여덟 그대로 + **ctx_kwargs(req) 하나(소스 글 대조)."""
    src = Path(V.__file__).read_text(encoding="utf-8")
    call = src[src.index("self.llm = vllm.LLM(") :]
    call = call[: call.index("\n        )")]
    args = [x.strip().rstrip(",") for x in call.splitlines()[1:]]
    assert args == ["model=str(view)", "tokenizer=str(view)", 'dtype="bfloat16"', "seed=self.seed", "tensor_parallel_size=1",
                    'max_num_seqs=int(req["batch"])', "enable_prefix_caching=False", "**lora_kw", "**ctx_kwargs(req)"]  # fmt: skip


# ── 엔진 init 요청(작업 프로세스로 가는 줄) ──


class _Proc:
    def __init__(self) -> None:
        self.stdin = io.StringIO()
        info = {"versions": {"vllm": "x"}, "batch_invariant": True}
        self.stdout = io.StringIO(json.dumps({"ok": True, "result": info}) + "\n")
        self.stderr = io.StringIO("")

    def poll(self) -> int | None:
        return None


def _init_request(monkeypatch: pytest.MonkeyPatch, **kw: Any) -> tuple[dict[str, Any], Any]:
    procs: list[_Proc] = []

    def popen(*_a: Any, **_k: Any) -> _Proc:
        procs.append(_Proc())
        return procs[-1]

    monkeypatch.setattr(V.subprocess, "Popen", popen)
    eng = V.VllmGenerator(model_dir=Path("/m"), tokenizer_dir=Path("/t"), template_kwargs={}, bos_prefix=[2],
                          seed=0, max_tokens=G.GEN_MAX_V1, mode="current", **kw)  # fmt: skip
    return json.loads(procs[0].stdin.getvalue().splitlines()[0]), eng


def test_init_request_unchanged_without_param(monkeypatch: pytest.MonkeyPatch) -> None:
    req, eng = _init_request(monkeypatch, batch=G.GEN_BATCH_V1)
    assert set(req) == {
        "op",
        "model_dir",
        "tokenizer_dir",
        "seed",
        "batch",
        "max_new",
        "template_kwargs",
        "bos_prefix",
    }
    assert req["batch"] == 64 and eng.determinism["batch"] == 64


def test_init_request_carries_param(monkeypatch: pytest.MonkeyPatch) -> None:
    req, eng = _init_request(monkeypatch, batch=32, max_model_len=16384)
    assert req["max_model_len"] == 16384 and req["batch"] == 32
    assert V.ctx_kwargs(req) == {"max_model_len": 16384}
    assert eng.determinism["batch"] == 32  # 결정 조건 기록은 실제 엔진 배치


def test_engine_batch() -> None:
    assert GF.engine_batch(EvalParams()) == G.GEN_BATCH_V1
    assert GF.engine_batch(EvalParams(engine_max_num_seqs=32)) == 32


# ── 정체성(resolved params 본문) ──


def test_identity_drops_null_and_keeps_given() -> None:
    assert not set(checks.ENGINE_CTX_KEYS) & set(checks.params_for_identity(EvalParams()))
    d = checks.params_for_identity(EvalParams(engine_max_model_len=16384, engine_max_num_seqs=32))
    assert d["engine_max_model_len"] == 16384 and d["engine_max_num_seqs"] == 32
    a = AF.identity_params(EvalParams().model_dump(mode="json"))
    assert set(a) == set(AF.KEYS) - {"log_level"}  # adaptercheck — 이 판 전과 같은 칸
    b = AF.identity_params(EvalParams(engine_max_model_len=16384).model_dump(mode="json"))
    assert b == {**a, "engine_max_model_len": 16384}


def test_ctx_overflow() -> None:
    assert GF.ctx_overflow([10, 20], ["a", "b"], 2048, None) == []
    assert GF.ctx_overflow([10, 20], ["a", "b"], 2048, 2068) == []
    assert GF.ctx_overflow([10, 21], ["a", "b"], 2048, 2068) == [("b", 2069)]


# ── 시작 전 거부 ──


def _precheck(tmp: Path, out: Path, params: dict, tag: str, env: dict | None = None):
    return TS.run(
        tmp, out, params, tag, {"PMODEL_EVAL_ENGINE": "fake", **(env or {})}, precheck_only=True
    )


def test_precheck_refusals(tmp_path: Path) -> None:
    out = tmp_path / "o"
    suite = FX.make_suite(out, items=GS.gen_items(8), name="suite")
    model = GS.make_model(out)
    gen = GS.gen_params(out, suite, model)
    lik = GS.FSUP.eval_params(out, suite, model)
    ok = [({**gen, "engine_max_model_len": G.GEN_MAX_V1 + 1, "engine_max_num_seqs": 32}, "ok-gen")]
    bad = [
        ({**gen, "engine_max_model_len": G.GEN_MAX_V1}, "low", f"출력 상한 {G.GEN_MAX_V1} + 1"),
        (
            {**gen, "thinking": "on", "engine_max_model_len": G.GEN_MAX_V1 + 1},
            "low-think",
            f"출력 상한 {G.GEN_MAX_THINK_V1} + 1",
        ),
        ({**lik, "engine_max_model_len": 16384}, "lik-len", "우도 채점 엔진(hf)은 받지 않음"),
        ({**lik, "engine_max_num_seqs": 32}, "lik-seqs", "우도 채점 엔진(hf)은 받지 않음"),
        ({**gen, "engine_max_num_seqs": 0}, "zero", "params.schema"),
    ]
    for p, tag in ok:
        r, _ = _precheck(tmp_path, out, p, tag)
        assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    for p, tag, word in bad:
        r, _ = _precheck(tmp_path, out, p, tag)
        assert (
            r.returncode == 2
            and "param_invalid" in r.stdout + r.stderr
            and word in r.stdout + r.stderr
        ), (tag, (r.stdout + r.stderr)[-1500:])


def test_precheck_refuses_served(tmp_path: Path) -> None:
    out, suite, _items = TS.world(tmp_path)
    with TS.FakeServer() as srv:
        env = TS.env_for(srv.port)
        r, _ = TS.run(
            tmp_path, out, TS.served_params(out, suite), "srv-ok", env, precheck_only=True
        )
        assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
        for k, v in (("engine_max_model_len", 16384), ("engine_max_num_seqs", 32)):
            r, _ = TS.run(
                tmp_path,
                out,
                TS.served_params(out, suite, **{k: v}),
                f"srv-{k}",
                env,
                precheck_only=True,
            )
            out_ = r.stdout + r.stderr
            assert r.returncode == 2 and "params.served" in out_ and k in out_, out_[-1500:]


# ── 종단(가짜 엔진) ──


def test_end_to_end_same_results_and_overflow_refused(tmp_path: Path) -> None:
    """상한이 넉넉하면 결과·bundle(derivation_key 뺌)·measures 가 골든과 같고 params_hash 만 다름 · 문항을 못 담으면 생성 전 param_invalid(산출 없음)."""
    gold = AS.gen_digest(tmp_path / "g")
    out = tmp_path / "o-gen"
    suite = FX.make_suite(out, items=GS.gen_items(16), name="suite")
    model = GS.make_model(out)
    r, art = GS.run_eval(
        tmp_path, out, GS.gen_params(out, suite, model, engine_max_model_len=100000), "big"
    )
    assert r.returncode == 0, r.stderr[-1500:]
    bundle = json.loads((art / "bundle.json").read_text())
    bundle.pop("derivation_key")
    meas = json.loads((art / "measures.json").read_text())
    for k in AS.VOLATILE:
        meas.pop(k)
    body = GS.M.read_resolved_config(art / GS.M.RESOLVED_CONFIG_NAME)["body"]["params"]
    man = json.loads((art / "manifest.json").read_text())
    assert GS.FSUP.sha((art / "results.jsonl").read_bytes()) == gold["results_sha"]
    assert (
        GS.FSUP.sha(json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode())
        == gold["bundle_sha"]
    )
    assert (
        GS.FSUP.sha(json.dumps(meas, sort_keys=True, ensure_ascii=False).encode())
        == gold["measures_sha"]
    )
    assert sorted(body) == sorted([*gold["params_keys"], "engine_max_model_len"])
    assert man["params_hash"] != gold["params_hash"]
    # 엔진 배치를 주면 measures eval.generation.batch 가 그 값
    r, art = GS.run_eval(
        tmp_path, out, GS.gen_params(out, suite, model, engine_max_num_seqs=32), "seqs"
    )
    assert r.returncode == 0, r.stderr[-1500:]
    assert json.loads((art / "measures.json").read_text())["eval.generation"]["batch"] == 32
    assert GS.FSUP.sha((art / "results.jsonl").read_bytes()) == gold["results_sha"]
    # 시작 전 검사는 통과(≥ 출력 상한 + 1)하지만 렌더 프롬프트를 담지 못함 → 생성 전 param_invalid(부분 산출 묶음도 새로 쓰지 않음)
    chunks_before = sorted(str(x) for x in out.rglob("_partial/**/*.jsonl"))
    r, art = GS.run_eval(
        tmp_path,
        out,
        GS.gen_params(out, suite, model, engine_max_model_len=G.GEN_MAX_V1 + 1),
        "over",
    )
    assert r.returncode == 2 and art is None, (r.stdout + r.stderr)[-1500:]
    st = json.loads((tmp_path / "runs" / "over" / "status.json").read_text())
    assert "param_invalid" in json.dumps(
        st, ensure_ascii=False
    ) and "생성은 하지 않았습니다" in json.dumps(st, ensure_ascii=False)
    assert sorted(str(x) for x in out.rglob("_partial/**/*.jsonl")) == chunks_before
