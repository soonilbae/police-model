# SPDX-License-Identifier: Apache-2.0
"""recipe·resolver·toolgen 단위 시험(S2-A)."""

import json
from pathlib import Path

import pytest
from pmodel_core import recipe as R
from pmodel_core import resolver as V
from pmodel_core import spec
from pmodel_core import toolgen as G

# 저장소 루트는 pmodel_testing 자리에서(이 파일을 다른 곳에 복사해 돌리는 음성 대조 하네스에서도 같은 곳)
REPO = Path(pytest.importorskip("pmodel_testing").__file__).resolve().parents[4]


def test_merge_config_values_only():
    m, o = R.merge_config({"a": {"b": 1, "c": [1]}, "d": 2}, {"a": {"c": [2]}})
    assert m == {"a": {"b": 1, "c": [2]}, "d": 2} and o == {
        "a.b": "config",
        "a.c": "config_local",
        "d": "config",
    }
    with pytest.raises(R.RecipeError) as e:
        R.merge_config({"alpha": 1}, {"alpah": 2, "~alpha": None})
    assert [p.code for p in e.value.problems] == [
        "config_unknown_key"
    ] * 2 and "'alpha' 인가" in e.value.problems[0].message


def test_recipe_shape_rules():
    st = {"tool": "t", "command": "c", "runs": [{"id": "r"}]}
    doc = {
        "stages": {
            "a": {**st, "opens_sealed": "final_heldout"},
            "b": {**st, "kind": "report", "opens_sealed": "final_aux"},
            "c": {**st, "opens_sealed": "final_aux", "bogus": 1},
            "d": {
                **st,
                "kind": "report",
                "opens_sealed": "gate_once",
            },  # 옛 이름 — 모르는 tier(별칭 없음, D2-0428 ③)
        }
    }
    msgs = [p.message for p in R._recipe_problems(doc, "w", {})]
    assert any(
        "final_heldout 는 kind: report" in m for m in msgs
    )  # 봉인 tier 둘 모두 report 단계만(D2-0428)
    assert any("final_aux 는 kind: report" in m for m in msgs) or any("하나뿐" in m for m in msgs)
    assert any("하나뿐" in m for m in msgs) and any("bogus" in m for m in msgs)
    assert any("'gate_once'" in m and "∉" in m for m in msgs)
    only_aux = {
        "stages": {"c": {**st, "opens_sealed": "final_aux"}}
    }  # 중복 없이 report 아닌 final_aux
    assert any(
        "final_aux 는 kind: report" in p.message for p in R._recipe_problems(only_aux, "w", {})
    )


def test_nonstring_keys():
    assert R._nonstr_keys({"a": {True: 1}, "b": [{1: 2}]}, "") == [("a", True), ("b[0]", 1)]


def test_run_key_is_canonical():
    assert (
        R.run_key({"a": 1, "b": [1, 2]})
        == R.run_key({"b": [1, 2], "a": 1})
        != R.run_key({"a": 2, "b": [1, 2]})
    )


def test_parse_ref():
    r = V.parse_ref("art://stub-a/items-easy@approved:paper")
    assert (r.tool, r.name, r.alias, r.scope, r.version) == (
        "stub-a",
        "items-easy",
        "approved",
        "paper",
        None,
    )
    assert V.parse_ref("art://t/n.v@v3").version == 3
    for bad in ("art://t/n@latest", "art://t/n@v1:x", "art://T/n@v1", "art://t/n@newest", "t/n@v1"):
        with pytest.raises(V.RefError) as e:
            V.parse_ref(bad)
        assert e.value.problems[0].code == "ref_invalid"
    with pytest.raises(V.RefError, match="latest"):
        V.parse_ref("art://t/n@latest")


def test_art_param_placeholder_and_field_split(tmp_path):
    res = V.Resolved(
        "art://t/n@v1", "merkle:sha256:" + "a" * 64, tmp_path / "t" / "n" / ("a" * 12), {}
    )
    assert V.art_param(res)["path"] == "<output>/t/n/" + "a" * 12
    assert V.split_field("${art:art://t/n@v1,measures.t.x}") == ("art://t/n@v1", "measures.t.x")
    with pytest.raises(V.RefError):
        V.split_field("${art:art://t/n@v1,nope}")
    (res.path).mkdir(parents=True)
    (res.path / "measures.json").write_text(json.dumps({"t.x": 3, "t.n": None}))
    assert V.field_of(res, "measures.t.x") == 3
    with pytest.raises(V.RefError, match="안 잰 값"):
        V.field_of(res, "measures.t.n")


def test_toolgen_matches_ingest_declaration():
    assert G.diff(REPO / "tools" / "ingest", REPO) == []


def test_toolgen_table_and_write(tmp_path):
    schema = {
        "properties": {
            "x": {"type": "integer", "default": 1, "minimum": 0},
            "y": {"anyOf": [{"type": "string", "enum": ["a"]}, {"type": "null"}], "default": None},
        },
        "required": [],
    }
    assert G.parameters_table(schema) == {
        "x": {"type": "int", "minimum": 0, "default": 1},
        "y": {"type": "string", "required": False, "nullable": True, "enum": ["a"]},
    }


def test_spec_reserved_roles_and_command_parents(tmp_path):
    p = tmp_path / "tool.toml"
    p.write_text(
        '[tool]\nname = "t"\ncommands = ["a", "b"]\n[run]\nprotocol = 1\n'
        '[[produces]]\ntype = "x"\nrole = "state"\ncommands = ["a"]\n'
        '[[produces]]\ntype = "x"\nrole = "out"\ncommands = ["b"]\nparents = [{ role = "s", from = "state" }]\n'
        '[[consumes]]\ntype = "x"\nrole = "in"\naction = "train"\n'
    )
    d = spec.load_tool(p)
    assert any("예약 키" in x for x in d.problems) and any("다른 명령" in x for x in d.problems)
    assert d.roles_for({}, command="a") == ["state"] and d.roles_for({}) == ["state", "out"]
    assert d.run_protocol == 1 and d.consume_decls[0].action == "train"
