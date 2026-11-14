# SPDX-License-Identifier: Apache-2.0
"""엔진 공통 명령 틀(gc-6) 부품 시험 — 선언 검사(§E9.9 ③④)·호출 상한 기본값 없음(⑦)·공통 파라미터·실행 환경 믹스인·공통 postcheck 함수. 네트워크 없음.

도구 종단(rephrase·qagen 의 가짜 끝점 실행)은 각 도구 시험이 하고, 여기는 엔진 쪽 순수 부분만 본다."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import packkit
import pytest
from pmodel_gen import GENCORE_VERSION, bound, gencheck, keys, scope
from pmodel_gen import pack as P
from pmodel_gen import packflow as PF
from pmodel_gen.errors import GenError
from pmodel_gen.params import GenParamsBase
from pmodel_gen.runenv import RunEnvMixin, harness_version
from pydantic import ValidationError

PARAMS = ("n_candidates", "min_len", "fact_checks", "harness", "agent_max_model_calls", "c2_retry")


def _load(root, names=PARAMS):
    return P.load_pack(root, engine_version=GENCORE_VERSION, param_names=names)


def _bad(root, needle):
    with pytest.raises(GenError) as ei:
        _load(root)
    assert ei.value.error == "pack_invalid" and ei.value.item == "pack.valid", ei.value.message
    assert needle in ei.value.message, ei.value.message


# ───────────── ③ 풀이 칸 loop 선언 거부 ─────────────


@pytest.mark.parametrize("cell", ["roundtrip", "solve"])
def test_loop_declared_on_single_call_cells_is_rejected(tmp_path, cell):
    root = packkit.write_pack(tmp_path / "p")
    y = packkit.PACK_YAML + f"loop:\n  {cell}: {{call_limit: {{param: agent_max_model_calls}}}}\n"
    (root / "pack.yaml").write_text(y, encoding="utf-8")
    _bad(root, f"loop.{cell} 선언은 쓰이지 않습니다")
    # 음성 대조 — 반복을 쓰는 칸(gen)의 같은 선언은 통과
    y_ok = packkit.PACK_YAML + "loop:\n  gen: {call_limit: {param: agent_max_model_calls}}\n"
    (root / "pack.yaml").write_text(y_ok, encoding="utf-8")
    assert _load(root).decl["loop"]["gen"]["call_limit"] == {"param": "agent_max_model_calls"}


# ───────────── ④ checks.yaml 파라미터 참조 이름 확인 ─────────────


def test_checks_yaml_param_reference_typos_are_pack_invalid(tmp_path):
    root = packkit.write_pack(tmp_path / "p")
    assert _load(root) is not None  # 음성 대조 — 오타 없는 합성 묶음은 통과
    root = packkit.write_pack(
        tmp_path / "q", checks=packkit.CHECKS_YAML.replace("{param: min_len}", "{param: min_lenn}")
    )
    _bad(root, "min_lenn")
    root = packkit.write_pack(
        tmp_path / "r", checks=packkit.CHECKS_YAML.replace("fail: fact_checks", "fail: fact_chek")
    )
    _bad(root, "fact_chek")


# ───────────── ⑦ 호출 상한은 사람 값에서만 ─────────────


def test_engine_has_no_hidden_call_limit_default():
    assert not hasattr(PF, "DEFAULT_CALL_LIMIT")
    for spec in ({}, {"call_limit": None}, {"call_limit": 0}):
        with pytest.raises(GenError) as ei:
            PF._call_limit(spec, "gen")
        assert ei.value.error == "pack_invalid"
    assert PF._call_limit({"call_limit": 5}, "judge") == 5


# ───────────── GenParamsBase ─────────────


class _Mini(GenParamsBase):
    extra_knob: int = 1


def test_params_base_is_strict_and_extendable():
    p = _Mini.model_validate({"extra_knob": 3, "engine": "fake"})
    assert p.extra_knob == 3 and p.engine == "fake" and p.scope == "pilot"
    with pytest.raises(ValidationError):  # 모르는 칸은 거부(중첩까지)
        _Mini.model_validate({"nope": 1})
    with pytest.raises(ValidationError):
        _Mini.model_validate(
            {"chunks": {"ref": "x", "content_id": "bad", "path": "<output>/x", "z": 1}}
        )
    with pytest.raises(ValidationError):  # specs 만 있고 paired_models 가 없으면 거부
        _Mini.model_validate(
            {"paired_model_specs": {"j": {"family": "f", "license": "l"}}},
        )


def test_every_common_param_has_a_key_side():
    """공통 칸마다 열쇠 쪽 표지가 엔진 표(`COMMON_KEY_SIDE`)에 있다 — 도구 `KEY_SIDE` 에는 고유 칸만."""
    declared = set(keys.COMMON_KEY_SIDE)
    mine = set(GenParamsBase.model_fields)
    # 아직 표지가 없는 공통 칸은 도구 KEY_SIDE 가 적는다(purpose·strata·boundary_terms·min_chars 등 — 도구 표에 있음)
    tool_side = {"purpose", "strata", "boundary_terms", "min_chars", "self_check_tool"}
    assert mine - declared - tool_side == set(), mine - declared - tool_side


# ───────────── RunEnvMixin ─────────────


@dataclass
class _Env(RunEnvMixin):
    p: Any
    ledger: Any
    max_len: int = 1000
    judge_ledger: Any = None
    judge_spec: Any = None
    judge_name: str | None = None
    plugins: Any = None
    _key_base: Any = None


def test_run_env_mixin_judge_fallbacks_and_identity():
    model = SimpleNamespace(
        name="m", extra_body=lambda: {"chat_template_kwargs": {}}, separate_channel=False
    )
    p = SimpleNamespace(model=model, harness="single_call", judge_max_tokens=None)
    env = _Env(p, SimpleNamespace(served_model="s"))
    assert not env.paired and env.jledger is env.ledger and env.judge_identity() is None
    assert env.judge_extra_body == env.extra_body and env.judge_sampling["max_tokens"] == 2048
    assert env.harness_identity() == {
        "kind": "single_call",
        "runner": "single_call",
        "version": harness_version("single_call"),
    }
    p2 = SimpleNamespace(model=model, harness="single_call", judge_max_tokens=4096)
    assert _Env(p2, env.ledger).judge_sampling["max_tokens"] == 4096
    spec = SimpleNamespace(
        repo="r",
        revision="v",
        request_fields={"reasoning_effort": "low"},
        extra_body=lambda: {"x": 1},
        separate_channel=True,
    )
    pe = _Env(
        p,
        env.ledger,
        judge_ledger=SimpleNamespace(served_model="sj"),
        judge_spec=spec,
        judge_name="j",
    )
    assert pe.paired and pe.judge_identity() == {
        "name": "j",
        "repo": "r",
        "revision": "v",
        "served_model": "sj",
        "request_fields": {"reasoning_effort": "low"},
    }
    assert pe.judge_separate_channel is True and pe.judge_extra_body == {"x": 1}


# ───────────── 공통 postcheck 함수(음성 대조 포함) ─────────────


class _Finding:
    def __init__(self, item, error, message):
        self.item, self.error, self.message = item, error, message


@pytest.fixture(autouse=True)
def _bind_stub_frame():
    old = (bound._STATE["frame"], bound._STATE["manifest"])
    bound.bind(frame=SimpleNamespace(Finding=_Finding), manifest=SimpleNamespace())
    yield
    bound._STATE["frame"], bound._STATE["manifest"] = old


def _ck(*a):
    from pmodel_gen.request import call_key  # noqa: PLC0415

    return call_key(*a)


def _call(key, model="s", unit="u", attempt=0, cell="gen", turn=0):
    req = {"model": model, "messages": [{"role": "user", "content": key}]}
    return {
        "call_key": _ck(model, "m", req),
        "unit_id": unit,
        "attempt": attempt,
        "cell": cell,
        "turn": turn,
        "request": req,
        "unit_key": "k",
        "response": {},
        "http": {},
        "t_start": 0,
        "cached": False,
    }


def test_calls_problems_accepts_a_sound_ledger_and_catches_each_break():
    uj = {"model": {"served_model": "s", "name": "m"}}
    ok = [_call("a", turn=0), _call("b", turn=1)]
    assert gencheck.calls_problems(ok, uj) == []
    forged = [dict(ok[0], call_key="x" * 64)]
    assert [f.item for f in gencheck.calls_problems(forged, uj)] == ["calls.fields"]
    stray = _call("c", model="zzz")  # 요청 모델이 서빙 모델 둘 다 아님 — 열쇠는 서빙 모델로 셈한 값
    stray["call_key"] = _ck("s", "m", stray["request"])
    other_model = [stray]
    assert [f.item for f in gencheck.calls_problems(other_model, uj)] == ["calls.single_model"]
    nocell = [dict(ok[0], cell="nope")]
    assert [f.item for f in gencheck.calls_problems(nocell, uj)] == ["calls.fields"]
    paired = {
        "model": {"served_model": "s", "name": "m"},
        "judge_model": {"served_model": "j", "name": "jm"},
    }
    wrong_route = [_call("d", model="s", cell="judge")]  # 판정 칸 호출이 생성 모델로 감
    assert [f.item for f in gencheck.calls_problems(wrong_route, paired)] == [
        "calls.paired_routing"
    ]


def test_units_header_problems_fatal_on_missing_head_and_counts_mismatch():
    lines = [{"id": "a", "status": "generated"}, {"id": "b", "status": "skipped"}]
    uj = {
        "tool": "t",
        "scope": "pilot",
        "use": "pilot_only",
        "counts": {"generated": 1, "skipped": 1},
    }
    p = SimpleNamespace(scope="pilot")
    f, fatal = gencheck.units_header_problems(
        "t", {"tool", "scope", "zzz"}, None, uj, lines, p, count_lines=lines, count_what="줄"
    )
    assert fatal and [x.item for x in f] == ["units.header"] and "zzz" in f[0].message
    f, fatal = gencheck.units_header_problems(
        "t", {"tool", "scope"}, None, uj, lines, p, count_lines=lines, count_what="줄"
    )
    assert not fatal and f == []
    bad = dict(uj, counts={"generated": 2})
    f, _ = gencheck.units_header_problems(
        "t", {"tool"}, None, bad, lines, p, count_lines=lines, count_what="줄"
    )
    assert [x.item for x in f] == ["units.header"]
    unordered = [{"id": "b", "status": "generated"}, {"id": "a", "status": "skipped"}]
    f, _ = gencheck.units_header_problems(
        "t", {"tool"}, None, uj, unordered, p, count_lines=lines, count_what="줄"
    )
    assert "units.order_by_id" in [x.item for x in f]


def test_roles_findings_passes_a_single_generator():
    class _P:
        model = SimpleNamespace(name="m")
        paired_models = None
        paired_model_specs = None

    assert gencheck.roles_findings(_P) == []  # 교차 판정 없음 — 생성 모델 하나


def test_common_check_tables_use_only_declared_names():
    """`COMMON_POSTCHECK`(함수표)의 이름은 `scope.py` 정본 목록 안이거나 단위 장부 검사(`units.*`)다 · `COMMON_PRECHECK` 의 항목은 두 도구 계약(tool.toml)의 precheck 항목에 있다."""
    ok = set(scope.COMMON_POSTCHECK) | {"units.header", "units.order_by_id"}
    assert set(gencheck.COMMON_POSTCHECK) <= ok
    repo = Path(__file__).resolve().parents[3]
    for tool in ("rephrase", "qagen"):
        toml = repo / "tools" / tool / "tool.toml"
        if not toml.is_file():
            continue
        items = set(tomllib.loads(toml.read_text(encoding="utf-8"))["precheck"]["items"])
        assert set(gencheck.COMMON_PRECHECK) <= items, set(gencheck.COMMON_PRECHECK) - items
