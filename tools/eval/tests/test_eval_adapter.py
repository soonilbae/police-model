# SPDX-License-Identifier: Apache-2.0
"""비병합 채점(eval.md §42 — T3-E) 구현자 최소 자기 시험 — 가짜 엔진 전 경로 + 순수 함수. 계약·골든·음성 대조 확장은 test-engineer 몫.

어댑터 입력이 없는 evaluate·probe 의 바이트 불변은 기존 골든 시험(test_eval_forms EV-20 · test_eval_probe_compat · test_eval_held_compat ·
test_eval_trainblock)이 본다 — 이 회차는 그것들이 그대로 통과함을 보임.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adapter_support as AS  # noqa: E402
from pmodel_eval import adapter as AD  # noqa: E402, N812
from pmodel_eval import adapterflow as AF  # noqa: E402, N812
from pmodel_eval import checks  # noqa: E402
from pmodel_eval.params import EvalParams  # noqa: E402

N_ITEMS = 120


def test_target_rule_is_engine_copy():
    lora = pytest.importorskip("pmodel_train.lora")
    assert AD.TARGET_LEAVES == lora.TARGET_LEAVES
    for t in AD.TARGET_LEAVES:
        assert AD.target_regex(t) == lora.target_regex(t)
    assert AD.PEFT_PREFIX == lora.PEFT_PREFIX and AD.A_SUFFIX == lora.A_SUFFIX


@pytest.mark.parametrize(
    "v,ok", [(0.0, False), (-0.5, False), (0.5, True), (1.0, True), (1.01, False)]
)
def test_adapter_scale_range(v, ok):
    if ok:
        assert EvalParams(adapter_scale=v).adapter_scale == v
    else:
        with pytest.raises(ValueError):
            EvalParams(adapter_scale=v)


def test_identity_has_no_adapter_keys_without_adapter():
    p = EvalParams(position="balanced_cyclic", bootstrap_n=200)
    d = checks.params_for_identity(p)
    assert not set(checks.ADAPTER_KEYS) & set(d)


def test_fit_rank_and_engine_ranks():
    assert AD.fit_rank(4, [1, 8, 16]) == 8 and AD.fit_rank(256, [128, 256, 512]) == 256
    assert AD.fit_rank(600, [1, 8, 512]) is None
    ranks, src = AD.engine_ranks()
    assert ranks is None or 256 in ranks, src


def _chain(tmp_path, n=N_ITEMS):
    out = tmp_path / "out"
    suite = AS.FX.make_suite(out, items=AS.GS.gen_items(n), name="suite")
    base = AS.make_base(out)
    native = AS.make_native(out, base)
    adapter = AS.make_adapter(out, base)
    return out, suite, base, native, adapter


def test_chain_adaptercheck_then_evaluate(tmp_path):
    out, suite, base, native, adapter = _chain(tmp_path)
    r, chk, st = AS.run_tool(
        tmp_path, out, "adaptercheck", AS.check_params(out, suite, native, base), "c", "adapter_eq"
    )
    assert r.returncode == 0, r.stderr
    doc = json.loads((chk / "adapter_check.json").read_text())
    assert (
        doc["pass"] is True
        and doc["reasons"] == []
        and doc["modules"] == {"expected": 7, "vllm": 7, "hf": 7}
    )
    assert doc["likelihood"]["n_wide"] >= 50 and doc["likelihood"]["neg"]["detected"] is True
    assert checks.postcheck(chk) == []
    # 우도 evaluate(다)
    r, art = AS.run_tool(
        tmp_path, out, "evaluate", AS.eval_params(out, suite, base, adapter, chk), "e1", "results"
    )[:2]
    assert r.returncode == 0, r.stderr
    b = json.loads((art / "bundle.json").read_text())
    m = json.loads((art / "measures.json").read_text())
    assert b["model_content_id"] == AS.cid(adapter) and b["adapter"]["merged"] is False
    assert b["adapter"]["scale"] == 1.0 and b["adapter"]["effective_scale"] == AS.ALPHA / AS.R
    assert (
        m["eval.adapter"] == b["adapter"]
        and m["eval.determinism"]["adapter"] == b["adapter"]["engine"]
    )
    roles = {x["role"] for x in json.loads((art / "manifest.json").read_text())["parents"]}
    assert roles == {"suite", "model_base", "adapter", "adapter_check"}
    assert checks.postcheck(art) == []
    # α = 0.5 — 배율 칸·유효 배율, 같은 model_content_id(소비자는 scale 까지 견줌)
    r, art5 = AS.run_tool(tmp_path, out, "evaluate", AS.eval_params(out, suite, base, adapter, chk, adapter_scale=0.5), "e5", "results")[:2]  # fmt: skip
    assert r.returncode == 0, r.stderr
    b5 = json.loads((art5 / "bundle.json").read_text())
    assert (
        b5["adapter"]["scale"] == 0.5 and b5["adapter"]["effective_scale"] == 0.5 * AS.ALPHA / AS.R
    )
    assert (
        b5["model_content_id"] == b["model_content_id"]
        and b5["derivation_key"] != b["derivation_key"]
    )
    assert b5["scores"] != b["scores"]  # 가짜 엔진의 증분 세기가 α 를 따름
    # 생성 evaluate(다) — vLLM 자리(가짜 생성 엔진): 허용 랭크 r 4 → 8
    gp = AS.eval_params(out, suite, base, adapter, chk, engine="vllm", scoring=["generate_parse"])
    r, artg = AS.run_tool(tmp_path, out, "evaluate", gp, "g1", "results")[:2]
    assert r.returncode == 0, r.stderr
    bg = json.loads((artg / "bundle.json").read_text())
    assert (
        bg["adapter"]["engine"]["max_lora_rank"] == 8
        and bg["adapter"]["engine"]["lora_batch_invariant"] == "partial"
    )
    assert checks.postcheck(artg) == []


@pytest.mark.parametrize(
    "knob,part",
    [("ignore_scale", "(가-음)"), ("drift", "(나)"), ("nondet", "(다)"), ("drop_module", "(라)")],
)
def test_adaptercheck_negative_controls(tmp_path, knob, part):
    """음성 대조: 배율 무시·생성 갈림·재실행 갈림·모듈 빠짐 — 점검이 걸리고(산출 pass = false + 사유) 명령은 adapter_check_failed."""
    out, suite, base, native, _adapter = _chain(tmp_path)
    r, chk, st = AS.run_tool(tmp_path, out, "adaptercheck", AS.check_params(out, suite, native, base), "n", "adapter_eq",
                             env={"PMODEL_EVAL_FAKE_ADAPTER": knob})  # fmt: skip
    assert r.returncode != 0 and st["error_type"] == "adapter_check_failed", r.stderr
    doc = json.loads((chk / "adapter_check.json").read_text())
    assert doc["pass"] is False and any(x.startswith(part) for x in doc["reasons"]), doc["reasons"]
    assert checks.postcheck(chk) == []  # 실패 기록도 칸은 규칙대로(pass_consistent)


def test_evaluate_refuses_failed_check_and_partial_engine(tmp_path):
    out, suite, base, native, adapter = _chain(tmp_path)
    r, bad, _ = AS.run_tool(tmp_path, out, "adaptercheck", AS.check_params(out, suite, native, base), "b", "adapter_eq",
                            env={"PMODEL_EVAL_FAKE_ADAPTER": "ignore_scale"})  # fmt: skip
    r, _a, st = AS.run_tool(tmp_path, out, "evaluate", AS.eval_params(out, suite, base, adapter, bad), "x", "results",
                            precheck_only=True)  # fmt: skip
    assert r.returncode != 0 and "edges.adapter_check_same" in r.stderr
    r, good, _ = AS.run_tool(
        tmp_path, out, "adaptercheck", AS.check_params(out, suite, native, base), "g", "adapter_eq"
    )
    assert r.returncode == 0, r.stderr
    r, _a, st = AS.run_tool(tmp_path, out, "evaluate", AS.eval_params(out, suite, base, adapter, good), "p", "results",
                            env={"PMODEL_EVAL_FAKE_ADAPTER": "drop_module"})  # fmt: skip
    assert r.returncode != 0 and st["error_type"] == "engine_adapter_partial", r.stderr


def test_precheck_pairs_and_edges(tmp_path):
    out, suite, base, native, adapter = _chain(tmp_path)
    r, chk, _ = AS.run_tool(
        tmp_path, out, "adaptercheck", AS.check_params(out, suite, native, base), "c", "adapter_eq"
    )
    assert r.returncode == 0, r.stderr
    full = AS.eval_params(out, suite, base, adapter, chk)
    # 짝이 모자람 · 배율만 · 꼴 둘
    for tag, p, want in (
        ("p1", {k: v for k, v in full.items() if k != "adapter_check"}, "inputs.adapter_pair"),
        ("p2", {**{k: v for k, v in full.items() if k not in checks.ADAPTER_ROLES}, "model": AS.FX.ref(out, base), "adapter_scale": 0.5}, "inputs.adapter_pair"),
        ("p3", {**full, "model": AS.FX.ref(out, base)}, "inputs.one_model"),
    ):  # fmt: skip
        r = AS.run_tool(tmp_path, out, "evaluate", p, tag, "results", precheck_only=True)[0]
        assert r.returncode != 0 and want in r.stderr, (tag, r.stderr)
    # 다른 기반 위 어댑터 · config 다른 어댑터 → edges.adapter_base
    other = AS.make_base(out, name="base2")
    a2 = AS.make_adapter(out, other, name="adapter2")
    r = AS.run_tool(
        tmp_path,
        out,
        "evaluate",
        AS.eval_params(out, suite, base, a2, chk),
        "e2",
        "results",
        precheck_only=True,
    )[0]
    assert r.returncode != 0 and "edges.adapter_base" in r.stderr
    a3 = AS.make_adapter(out, base, name="adapter3", config={**AS.CONFIG, "rope_theta": 1.0})
    r = AS.run_tool(
        tmp_path,
        out,
        "evaluate",
        AS.eval_params(out, suite, base, a3, chk),
        "e3",
        "results",
        precheck_only=True,
    )[0]
    assert r.returncode != 0 and "edges.adapter_base" in r.stderr and "rope_theta" in r.stderr
    # 층 하나 빠진 어댑터 → 경계(checkpoint.lora_adapter_shape)
    a4 = AS.make_adapter(out, base, name="adapter4", drop="mlp.up_proj")
    r = AS.run_tool(
        tmp_path,
        out,
        "evaluate",
        AS.eval_params(out, suite, base, a4, chk),
        "e4",
        "results",
        precheck_only=True,
    )[0]
    assert r.returncode != 0 and "checkpoint.lora_adapter_shape" in r.stderr


def test_pass_consistent_catches_tampered_doc(tmp_path):
    out, suite, base, native, _adapter = _chain(tmp_path)
    r, chk, _ = AS.run_tool(
        tmp_path, out, "adaptercheck", AS.check_params(out, suite, native, base), "c", "adapter_eq"
    )
    assert r.returncode == 0, r.stderr
    doc = json.loads((chk / "adapter_check.json").read_text())
    assert AF.shape_problems(doc) == [] and AF.pass_problems(doc) == []
    bad = json.loads(json.dumps(doc))
    bad["likelihood"]["agree_wide"] = 0.5  # 칸은 불통과인데 pass = true 로 남김(자기 인증)
    assert any("pass_consistent" in x for x in AF.pass_problems(bad))
    bad = json.loads(json.dumps(doc))
    bad["pass"], bad["reasons"] = False, []
    assert any("reasons" in x for x in AF.shape_problems(bad))


def test_likelihood_summary_negative_zero_diff_not_detected():
    """(가-음) ⓤ 차가 0 이고 ⓤ½ 도 0(배율을 빠뜨린 배선)이면 3 × 0 ≤ 0 이 참이어도 검출로 치지 않음."""
    rl = AF.rule()
    m = [[-0.1, -5.0, -6.0, -7.0]] * 60
    lk, _rows = AF.likelihood_summary(m, m, m, [0] * 60, rl)
    assert (
        lk["mean_abs_dlogp"] == 0
        and lk["neg"]["mean_abs_dlogp"] == 0
        and lk["neg"]["detected"] is False
    )


#: 생성 채점 한 묶음의 산출 지문 — 이 회차 전 코드(HEAD 674afb8)에서 adapter_support.gen_digest 와 같은 몸통으로 잼(eval.md §42.6 증거 시험)
GOLD_GEN = {
    "results_sha": "161a062951f40d70196fe6dfd305b16a0d83b9ddb341698765acf1478c595bd8",
    "bundle_sha": "f5c73fc6b0016dfd177ff42dd1b3a5b6b5e9fb3246cc077732d6526a637c4145",
    "measures_sha": "1c1a506614528e6c75774226dda5fe1d03e4557b2497c00b2fed9a12404c996f",
    "params_hash": "sha256:9129a909a1ed358fb56bd5aaa83395e67e0823ccaa0e35911e15351d270c6e5c",
    "params_keys": [
        "bootstrap_n",
        "ci_seed",
        "condition",
        "engine",
        "limit",
        "model",
        "model_native",
        "position",
        "scoring",
        "suite",
    ],
    "parents_roles": ["suite", "model"],
}


def test_generation_bytes_unchanged_without_adapter(tmp_path):
    """어댑터 입력이 없는 생성 채점은 이 판 전과 같은 바이트(우도는 EV-20 · probe 는 test_eval_probe_compat)."""
    assert AS.gen_digest(tmp_path) == GOLD_GEN


# ── edges.adapter_base 의미 대조의 환경(조율자 지시 2026-12-03): transformers 는 지금 인터프리터에서만 찾는다 ──


class _FakeConfig:
    def __init__(self, d: dict) -> None:
        self._d = d

    def to_dict(self) -> dict:
        return dict(self._d)


class _FakeAutoConfig:
    @staticmethod
    def from_pretrained(path: str, local_files_only: bool = True) -> _FakeConfig:
        d = json.loads((Path(path) / "config.json").read_text())
        return _FakeConfig(
            {k: v for k, v in d.items() if k != "_name_or_path"} | {"_name_or_path": path}
        )


def _two_dirs(tmp_path: Path, extra: dict) -> tuple[Path, Path]:
    a, b = tmp_path / "a", tmp_path / "b"
    for p, cfg in ((a, {**AS.CONFIG, **extra}), (b, AS.CONFIG)):
        p.mkdir(parents=True)
        (p / "config.json").write_text(json.dumps(cfg))
    return a, b


def test_config_compare_uses_current_interpreter_transformers(tmp_path, monkeypatch):
    """(ⅰ) 지금 인터프리터의 transformers 로 견줌 — 다른 환경의 인터프리터 경로를 찾지 않음(가짜 모듈로 대신)."""
    import types  # noqa: PLC0415

    monkeypatch.setitem(
        sys.modules, "transformers", types.SimpleNamespace(AutoConfig=_FakeAutoConfig)
    )
    a, b = _two_dirs(tmp_path / "same", {"_name_or_path": "synthetic-base"})
    assert AD.config_problems(a, b) == []
    a, b = _two_dirs(tmp_path / "diff", {"hidden_size": 64})
    probs = AD.config_problems(a, b)
    assert probs and not probs[0].startswith(AD.ENGINE_MISSING_TAG) and "hidden_size" in probs[0]
    assert AD.edge_failure(probs, scope="s")[0] == "input_invalid"


def test_config_compare_without_transformers_is_environment_error(tmp_path, monkeypatch):
    """(ⅱ) transformers 가 없으면 「의미 대조 불가 — 환경 없음」 engine_missing(입력 잘못 아님) · JSON 이 같으면 transformers 없이 통과 ·
    입력이 실제로 어긋난 문제가 함께 있으면 input_invalid 가 이김."""
    monkeypatch.setitem(sys.modules, "transformers", None)  # import 가 ImportError
    a, b = _two_dirs(tmp_path / "same_json", {})
    assert AD.config_problems(a, b) == []
    a, b = _two_dirs(tmp_path / "differ", {"_name_or_path": "synthetic-base"})
    probs = AD.config_problems(a, b)
    assert len(probs) == 1 and probs[0].startswith(AD.ENGINE_MISSING_TAG)
    err, msg = AD.edge_failure(probs, scope="s")
    assert err == "engine_missing" and "의미 대조 불가 — 환경 없음" in msg
    assert not msg.startswith(AD.ENGINE_MISSING_TAG)
    err, _ = AD.edge_failure(["어댑터의 기반 지목이 model_base 와 다름 {}", *probs], scope="s")
    assert err == "input_invalid"


def test_commands_without_transformers_fail_as_environment(tmp_path):
    """명령 수준: config 가 _name_or_path 만 다른 어댑터 — transformers 없는 인터프리터에서 evaluate 시작 전 검사가
    edges.adapter_base 의 engine_missing(환경 오류 — input_invalid 아님). adaptercheck 는 같은 edge_failure 를 씀."""
    import importlib.util  # noqa: PLC0415

    if importlib.util.find_spec("transformers") is not None:
        pytest.skip("이 인터프리터에 transformers 가 있음 — 환경 없음 경로는 순수 함수 시험이 봄")
    out, suite, base, native, _adapter = _chain(tmp_path)
    r, chk, _ = AS.run_tool(
        tmp_path, out, "adaptercheck", AS.check_params(out, suite, native, base), "c", "adapter_eq"
    )
    assert r.returncode == 0, r.stderr
    odd = AS.make_adapter(
        out, base, name="adapter-np", config={**AS.CONFIG, "_name_or_path": "synthetic-base"}
    )
    r, _a, st = AS.run_tool(tmp_path, out, "evaluate", AS.eval_params(out, suite, base, odd, chk), "np", "results",
                            precheck_only=True)  # fmt: skip
    pre = json.loads((tmp_path / "runs" / "np" / "precheck.json").read_text())
    assert r.returncode != 0 and st is None, r.stderr
    assert "edges.adapter_base" in r.stderr and "의미 대조 불가 — 환경 없음" in r.stderr
    assert pre["error_type"] == "engine_missing", pre
    assert [(f["item"], f["error"]) for f in pre["failures"]] == [
        ("edges.adapter_base", "engine_missing")
    ]


@pytest.mark.parametrize("engine", [None, "hf", "vllm"])
def test_adaptercheck_engine_param(tmp_path, engine):
    """감사 D2-0930 TA1: adaptercheck 는 engine 을 받고 vllm 만 — 빠짐·hf 는 adaptercheck.params_consistent/param_invalid
    (빠지면 spine 이 기본 hf 의 train-hf 로 띄워 vLLM 이 없음), vllm 은 시작 전 검사 통과."""
    out, suite, base, native, _adapter = _chain(tmp_path)
    p = AS.check_params(out, suite, native, base)
    if engine is None:
        p.pop("engine")
    else:
        p["engine"] = engine
    r, _a, _st = AS.run_tool(
        tmp_path, out, "adaptercheck", p, "e", "adapter_eq", precheck_only=True
    )
    if engine == "vllm":
        assert r.returncode == 0, r.stderr
        return
    pre = json.loads((tmp_path / "runs" / "e" / "precheck.json").read_text())
    assert r.returncode != 0
    got = [(f["item"], f["error"]) for f in pre["failures"]]
    assert got == [("adaptercheck.params_consistent", "param_invalid")], pre
    assert "engine 은 vllm 만" in r.stderr and ("빠짐" if engine is None else "'hf'") in r.stderr


def test_adaptercheck_image_is_infer_vllm():
    """spine 의 실행 이미지 선택(ToolDecl.image_for)이 adaptercheck 파라미터로 infer-vllm 을 고름 — 음성 대조: engine 이 빠지면 train-hf(감사 재현)."""
    from pmodel_core import spec  # noqa: PLC0415

    decl = spec.load_tool(HERE.parent / "tool.toml")
    params = {"suite": {}, "model_native": {}, "model_base": {}, "engine": AF.ENGINE}
    assert decl.image_for(params) == "pmodel/infer-vllm"
    params.pop("engine")
    assert decl.image_for(params) == "pmodel/train-hf"
