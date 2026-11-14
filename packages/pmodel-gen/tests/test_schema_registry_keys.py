# SPDX-License-Identifier: Apache-2.0
"""출력 스키마 검사기(§E2.3 `schema`) · 플러그인 등록표와 import 닫힘 지문(§E5.1 〔GE5〕) · 열쇠 식 판 2(§E7.3 〔GE4·GE8〕). 합성 입력만."""

from __future__ import annotations

import importlib
import json
import sys

import packkit
import pytest
from pmodel_gen import keys as K
from pmodel_gen import registry as R
from pmodel_gen import schema as S
from pmodel_gen.errors import GenError

# ───────────────────────────── schema ─────────────────────────────


def sref(obj, tmp_path, name="s.schema.json"):
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return S.load_schema(tmp_path, name)


def test_validate_object_required_enum_items_additional(tmp_path):
    s = sref(
        {
            "type": "object",
            "properties": {
                "v": {"type": "string", "enum": ["pass", "fail"]},
                "n": {"type": "integer"},
                "ok": {"type": "boolean"},
                "xs": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["v"],
            "additionalProperties": False,
        },
        tmp_path,
    )
    assert S.validate({"v": "pass", "n": 1, "ok": True, "xs": ["a"]}, s) == []
    errs = S.validate({"v": "x", "n": True, "extra": 1, "xs": [1]}, s)
    text = " ".join(errs)
    assert (
        "허용 값 밖" in text and "integer" in text and "선언에 없는 칸" in text and "string" in text
    )
    assert any("필수 칸" in e for e in S.validate({}, s))
    assert S.validate([], s) and S.validate(
        {"v": "pass", "n": 1.5}, s
    )  # 배열은 객체가 아님·실수는 정수가 아님


def test_response_format_and_final_tool_carry_the_file_object_unchanged(tmp_path):
    obj = {
        "type": "object",
        "properties": {"b": {"type": "string"}, "a": {"type": "string"}},
        "required": ["b"],
        "additionalProperties": False,
    }
    s = sref(obj, tmp_path)
    rf = S.response_format_of(s, "Out")
    assert rf["json_schema"]["schema"] == obj and list(
        rf["json_schema"]["schema"]["properties"]
    ) == ["b", "a"], "속성 순서(구조 출력의 뜻)를 지킨다"
    ft = S.final_tool_of(s, "Out", "최종")
    assert ft["function"]["parameters"] == obj and ft["function"]["name"] == "Out"
    assert len(s.sha256) == 64 and s.rel == "s.schema.json"


# ───────────────────────────── registry: 이름 등록 ─────────────────────────────


def test_register_get_duplicate_unknown_and_kind_table():
    reg = R.Registry()

    @reg.register("check", "x.one", version=2, reads_params=["p"])
    def one(): ...

    info = reg.get("check", "x.one")
    assert info.fn is one and info.version == 2 and info.reads_params == ("p",)
    with pytest.raises(GenError) as ei:
        reg.register("check", "x.one", version=1)(lambda: None)
    assert ei.value.error == "plugin_unknown"  # 같은 이름 두 번 등록 = 시작 전 오류
    with pytest.raises(GenError) as ei:
        reg.get("check", "x.zzz")
    assert ei.value.error == "plugin_unknown" and ei.value.item == "plugins.registered"
    with pytest.raises(GenError):
        reg.register("nope", "n", version=1)
    assert (
        set(R.KEY_SIDE) == set(R.KINDS)
        and R.KEY_SIDE["feedback"] == "request"
        and R.KEY_SIDE["check"] == "check"
    )
    assert R.KEY_SIDE["llm_tool"] == "request" and R.KEY_SIDE["record"] == "check"


# ───────────────────────────── registry: import 닫힘 지문 ─────────────────────────────


@pytest.fixture
def pkg(tmp_path, monkeypatch):
    """`mini` 패키지 — a(요청 쪽) → shared·lone, b(검사 쪽) → shared·deep → deeper(함수 안 늦은 import)."""
    root = tmp_path / "mini"
    root.mkdir()
    files = {
        "__init__.py": "",
        "shared.py": "X = 1\n",
        "lone.py": "Y = 1\n",
        "unrelated.py": "Z = 1\n",
        "deeper.py": "W = 1\n",
        "deep.py": "def f():\n    from . import deeper  # 함수 안 늦은 import 도 센다\n    return deeper.W\n",
        "a.py": "from . import shared, lone\n\ndef req():\n    return shared.X + lone.Y\n",
        "b.py": "from .shared import X\nfrom .deep import f\n\ndef chk():\n    return X + f()\n",
    }
    for n, t in files.items():
        (root / n).write_text(t, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    for m in [m for m in sys.modules if m == "mini" or m.startswith("mini.")]:
        del sys.modules[m]
    R._closure_cache.clear()
    importlib.invalidate_caches()
    return root


def test_closure_follows_relative_imports_including_late_ones(pkg):
    importlib.import_module("mini.a")
    importlib.import_module("mini.b")
    ca, cb = R.closure_files("mini.a"), R.closure_files("mini.b")
    assert ca == ["__init__.py", "a.py", "lone.py", "shared.py"]
    assert cb == ["__init__.py", "b.py", "deep.py", "deeper.py", "shared.py"], (
        "함수 안 늦은 import(deeper)와 `from .x import y` 도 닿는다"
    )
    assert "unrelated.py" not in ca + cb


def test_closure_hash_moves_only_for_files_it_reaches(pkg):
    importlib.import_module("mini.a")
    importlib.import_module("mini.b")
    base = (R.closure_sha256("mini.a"), R.closure_sha256("mini.b"))

    def redo(name, text):
        (pkg / name).write_text(text, encoding="utf-8")
        R._closure_cache.clear()
        return R.closure_sha256("mini.a"), R.closure_sha256("mini.b")

    a, b = redo("lone.py", "Y = 2\n")  # a 만 닿음
    assert a != base[0] and b == base[1]
    a, b = redo("deeper.py", "W = 2\n")  # b 만 닿음(두 단계 안쪽 늦은 import)
    assert a != base[0] and b != base[1]  # lone 은 위에서 이미 바뀐 상태 — a 는 base 와 다름
    c = (a, b)
    a, b = redo("unrelated.py", "Z = 2\n")  # 어느 쪽도 안 닿음
    assert (a, b) == c
    a, b = redo("shared.py", "X = 2\n")  # 둘 다 닿음
    assert a != c[0] and b != c[1]


def test_descriptor_and_resolved_sides(pkg, tmp_path):
    m = importlib.import_module("mini.a")
    reg = R.Registry()
    reg.register("assign", "t.a", version=3, reads_params=["styles"])(m.req)
    info = reg.get("assign", "t.a")
    d = info.descriptor()
    assert d == {
        "kind": "assign",
        "name": "t.a",
        "version": 3,
        "closure_sha256": R.closure_sha256("mini.a"),
    }
    from pmodel_gen import pack as P  # noqa: PLC0415

    root = packkit.write_pack(tmp_path / "pack")
    (root / "pack.yaml").write_text(
        packkit.PACK_YAML.replace("  assign: [t.assign]", "  assign: [t.a]")
        .replace("  context: [t.context]\n", "")
        .replace("  feedback: [t.feedback]\n", "")
        .replace("  select: [t.select]\n", "")
        .replace("  record: [t.record]\n", "")
        .replace("  units: [t.units]\n", "")
        .replace("  select: {plugin: t.select}\n", "")
        .replace("n: {param: n_candidates}", "n: {param: n_candidates}"),
        encoding="utf-8",
    )
    pk = P.load_pack(
        root, engine_version="gc-4", param_names=("n_candidates", "min_len", "fact_checks")
    )
    reg.register("check", "t.q_has_mark", version=1)(lambda *a: None)
    reg.register("check", "t.q_len", version=1, reads_params=["min_len"])(lambda *a: None)
    reg.register("check", "t.a_short", version=1)(lambda *a: None)
    res = reg.resolve(pk)
    assert [p.name for p in res.request_side()] == ["t.a"] and {
        p.name for p in res.check_side()
    } == {"t.q_has_mark", "t.q_len", "t.a_short"}, "켠 검사 이름은 checks.yaml 이 정본"
    assert res.reads_params("request") == ["styles"] and res.reads_params("check") == ["min_len"]
    assert [x["name"] for x in res.check_descriptors()] == sorted(
        x["name"] for x in res.check_descriptors()
    )
    # 모르는 이름은 시작 전 오류
    with pytest.raises(GenError):
        reg.resolve(pk, {"feedback": ["t.nope"]})


# ───────────────────────────── 열쇠 식 판 2 ─────────────────────────────

TABLE = {"a_req": "request", "a_chk": "check", "a_run": "run", "n_cand": "check"}
DUMP = {
    "a_req": 1,
    "a_chk": 2,
    "a_run": 3,
    "n_cand": 4,
    "model": {"name": "m"},
    "seed": 9,
    "temp": 0.1,
}


def test_key_side_declaration_required_and_common_table():
    assert K.key_side_of("a_req", TABLE) == "request" and K.key_side_of("c2_retry", {}) == "check"
    assert K.key_side_of("model", {}) == "request" and K.key_side_of("limit", {}) == "run"
    with pytest.raises(GenError):
        K.key_side_of("zzz", TABLE)
    assert K.undeclared_fields(["a_req", "zzz", "limit"], TABLE) == ["zzz"]
    # 분류 기준 한 줄(GE38): 재요청 여부·후보 수만 바꾸는 파라미터는 검사 쪽
    assert K.COMMON_KEY_SIDE["c2_retry"] == "check" and K.COMMON_KEY_SIDE["n_candidates"] == "check"
    assert (
        K.COMMON_KEY_SIDE["agent_max_model_calls"] == "request"
        and K.COMMON_KEY_SIDE["judge_max_model_calls"] == "request"
    )


def test_params_of_side_unions_reads_params_and_skips_role_and_seed():
    table = {**TABLE, "temp": "request"}
    req = K.params_of_side({**DUMP}, table, "request")
    assert req == {"a_req": 1, "temp": 0.1}, (
        "역할 칸(model)·seed 는 다른 자리 — params 에 다시 넣지 않음"
    )
    # 요청 쪽 플러그인이 읽는 검사 쪽 칸은 요청 쪽에도 든다(reads_params)
    assert K.params_of_side({**DUMP}, table, "request", extra=["a_chk"])["a_chk"] == 2
    assert K.params_of_side({**DUMP}, table, "check") == {"a_chk": 2, "n_cand": 4}
    assert K.params_of_side({**DUMP}, table, "run") == {"a_run": 3}


def base(**kw):
    d = dict(
        tool="t",
        pack={"id": "p", "version": "1", "request_digest": "r"},
        plugins=[{"kind": "assign", "name": "x", "version": 1, "closure_sha256": "c"}],
        gencore={"version": "gc-4", "tree_digest": "tt"},
        harness={"kind": "agent", "runner": "own", "version": "own-1"},
        roles={"generator": [{"name": "m", "repo": None, "revision": None, "served_model": "s"}]},
        params={"a_req": 1},
        base_seed=7,
    )
    d.update(kw)
    return K.unit_key_base(**d)


def key(b, attempt=0, fb=None, unit="u", chunk="c", assignment="x/y"):
    return K.unit_key_fn(b, unit_id=unit, chunk_sha256=chunk, assignment=assignment)(attempt, fb)


def test_unit_key_moves_with_every_request_side_field_and_nothing_else():
    k0 = key(base())
    changed = {
        "pack": {"id": "p", "version": "1", "request_digest": "r2"},
        "plugins": [{"kind": "assign", "name": "x", "version": 1, "closure_sha256": "c2"}],
        "gencore": {"version": "gc-4", "tree_digest": "t2"},
        "harness": {"kind": "agent", "runner": "own", "version": "own-2"},
        "roles": {
            "generator": [{"name": "m", "repo": None, "revision": None, "served_model": "s2"}]
        },
        "params": {"a_req": 2},
        "base_seed": 8,
    }
    for name, val in changed.items():
        assert key(base(**{name: val})) != k0, f"{name} 이 unit_key 에 들지 않음"
    assert (
        key(base(), attempt=1) != k0 and key(base(), fb="f") != k0 and key(base(), unit="v") != k0
    )
    assert key(base(), chunk="d") != k0 and key(base(), assignment="z") != k0
    assert key(base()) == k0 and k0.startswith("sha256:")


def test_checker_version_form_and_sensitivity_includes_tree_digest():
    kw = dict(
        gencore={"version": "gc-4", "tree_digest": "tt"},
        check_digest="cd",
        plugins=[{"kind": "check", "name": "c", "version": 1, "closure_sha256": "z"}],
        params={"a_chk": 2},
        verifiers=[{"name": "qa-roundtrip-1", "sha256": "v"}],
    )
    v0 = K.checker_version(**kw)
    assert v0.startswith("ck-") and len(v0) == 3 + 16
    for name, val in {
        "gencore": {
            "version": "gc-4",
            "tree_digest": "t2",
        },  # 판 문자열이 같아도 사본 바이트가 다르면 갈림(GE8)
        "check_digest": "cd2",
        "plugins": [],
        "params": {"a_chk": 3},
        "verifiers": [{"name": "qa-roundtrip-1", "sha256": "v2"}],
    }.items():
        assert K.checker_version(**{**kw, name: val}) != v0, name
    assert K.checker_version(**kw) == v0
