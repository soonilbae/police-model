# SPDX-License-Identifier: Apache-2.0
"""outdated 단위 시험(S2-A) — 수용 시험 A07 은 test-engineer 몫. 규칙 표는 레시피의 outdated.toml(D2-0143)."""

from pathlib import Path

import pytest
from pmodel_core import outdated as O

TOML = """schema_version = 1
[[rules]]
scope = "config"
path = "old_key"
kind = "removed"
since = "D-1"
how = "그 줄을 지운다"
[[rules]]
scope = "config"
path = "use.*"
kind = "value_renamed"
old = "sample"
new = "cpt_subsample"
since = "D-2"
how = "값을 바꾼다"
[[rules]]
scope = "gates"
path = "a.old"
kind = "renamed"
new = "a.new"
since = "D-3"
how = "옮긴다"
"""


@pytest.fixture
def rules(tmp_path):
    (tmp_path / O.RULES_FILE).write_text(TOML)
    return O.load_rules(tmp_path)


def test_removed_key_found_with_migration(rules):
    probs = O.check({"old_key": "x", "cpt": {}}, scope="config", where="c.yaml", rules=rules)
    assert (
        [p.code for p in probs] == ["outdated_key"]
        and probs[0].next == "그 줄을 지운다"
        and probs[0].where == "c.yaml"
    )


def test_value_renamed_wildcard_and_renamed(rules):
    probs = O.check(
        {"use": {"a": True, "b": "sample", "c": "cpt_subsample"}},
        scope="config",
        where="w",
        rules=rules,
    )
    assert len(probs) == 1 and "use.b" in probs[0].message and "cpt_subsample" in probs[0].message
    assert "a.new" in O.check({"a": {"old": 1}}, scope="gates", where="w", rules=rules)[0].message


def test_scope_current_and_missing_file(rules, tmp_path):
    assert O.check({"old_key": 1}, scope="recipe", where="w", rules=rules) == []
    O.assert_current({"use": {"a": True}}, scope="config", where="w", rules=rules)
    assert O.load_rules(tmp_path / "nowhere") == O.RULES == ()
    with pytest.raises(O.OutdatedKeyError) as e:
        O.assert_current({"old_key": 1}, scope="config", where="w", rules=rules)
    assert e.value.problems[0].code == "outdated_key"


@pytest.mark.parametrize(
    "bad",
    [
        'schema_version = 1\n[[rules]]\nscope = "c"\npath = "p"\nkind = "removed"\nsince = "s"\nhow = "h"\nnew = "x"\n',
        'schema_version = 1\n[[rules]]\nscope = "c"\npath = "p"\nkind = "value_renamed"\nnew = "n"\nsince = "s"\nhow = "h"\n',
        'schema_version = 1\n[[rules]]\nscope = "c"\npath = "p"\nkind = "gone"\nsince = "s"\nhow = "h"\n',
        'schema_version = 1\n[[rules]]\nscope = "c"\npath = "p"\nkind = "removed"\nsince = "s"\nhow = "h"\nwhy = "x"\n',
        "schema_version = 2\n",
    ],
)
def test_rules_file_shape_rejected(tmp_path, bad):
    (tmp_path / O.RULES_FILE).write_text(bad)
    with pytest.raises(O.OutdatedKeyError) as e:
        O.load_rules(tmp_path)
    assert e.value.problems[0].code == "recipe_invalid"


def test_police_recipe_rules_load():
    pt = pytest.importorskip("pmodel_testing")
    rules = O.load_rules(Path(pt.__file__).resolve().parents[4] / "recipes" / "police")
    assert {r.kind for r in rules} == {"removed", "value_renamed"}
