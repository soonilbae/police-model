# SPDX-License-Identifier: Apache-2.0
"""index.py 단위 시험 — 지우고 다시 만들면 같은 결과, 다른 출력 루트에서도 같음(수용 A17 은 test-engineer)."""

from __future__ import annotations

import json
import shutil
import sqlite3

import pytest
from pmodel_core import decisions as D
from pmodel_core import index as X
from pmodel_core import registry as R
from test_registry_impl import V1, art, cid


@pytest.fixture
def world(tmp_path):
    out, rd = tmp_path / "out", tmp_path / "recipe"
    a = art(out, "ta", "items", "a", measures={"ta.items": 3, "ta.ci": [0.1, 0.2]})
    b = art(out, "tb", "mid", "b", parents=[{"role": "src", "content_id": cid(a)}])
    ev = R.append(
        out,
        "gate_evals",
        {
            "event": "gate_eval",
            "content_id": cid(a),
            "gate_id": "make.x",
            "gate_version": V1,
            "outcome": "PASS",
            "sample": False,
        },
    )
    R.promote(
        out,
        artifact_dir=a,
        alias="gate_passed",
        scope=None,
        outcome="PASS",
        gate_eval_ids=[ev],
        decision_id=None,
        actor="run",
        gate_versions={"make.x": V1},
    )
    R.revoke(out, content_id=cid(b), decision_id="R-00000001", reason="시험", actor="decide")
    D.record(
        rd,
        kind="revoke",
        decision="철회",
        evidence="e",
        approved_by="p",
        refs={"content_id": cid(b)},
    )
    run = out / "_runs" / "make" / "easy"
    run.mkdir(parents=True)
    (run / "status.json").write_text(
        json.dumps(
            {
                "state": "completed",
                "error_type": None,
                "items": str(a),
                "seconds": 1.5,
                "cached": {"items": False},
            }
        )
    )
    (run / "status.sample.json").write_text("{깨짐")
    return out, rd, a


def test_rebuild_same_digest(world):
    out, rd, _ = world
    db = X.build(out, rd)
    d1 = X.digest(db)
    db.unlink()
    assert X.digest(X.build(out, rd)) == d1
    assert X.digest(X.build(out, rd)) == d1  # 덮어 만들어도


def test_other_root_same_digest_and_no_abs_paths(world, tmp_path):
    out, rd, _ = world
    d1 = X.digest(X.build(out, rd))
    other = tmp_path / "elsewhere" / "deep" / "out"
    shutil.copytree(out, other)
    (other / X.DB).unlink()
    db2 = X.build(other, rd)
    assert X.digest(db2) == d1
    text = X.dump(db2)
    assert str(tmp_path) not in text


def test_tables_contents(world):
    out, rd, a = world
    con = sqlite3.connect(X.build(out, rd))
    assert con.execute("SELECT * FROM meta").fetchall() == [("index_rules_version", "1")]
    arts = dict(con.execute("SELECT path, retired FROM artifacts").fetchall())
    assert arts == {"/".join(a.parts[-3:]): 0, next(k for k in arts if k.startswith("tb/")): 0}
    assert con.execute("SELECT count(*) FROM rights").fetchone()[0] == 20
    assert (
        con.execute("SELECT value_json FROM measures WHERE name='ta.ci'").fetchone()[0]
        == "[0.1,0.2]"
    )
    assert sorted(r[0] for r in con.execute("SELECT event FROM events")) == [
        "gate_eval",
        "promote",
        "revoke",
    ]
    assert con.execute("SELECT alias, content_id FROM aliases").fetchall() == [
        ("gate_passed", cid(a))
    ]
    assert con.execute("SELECT kind FROM decisions").fetchall() == [("revoke",)]
    runs = con.execute("SELECT file, state, outputs FROM runs ORDER BY file").fetchall()
    assert runs == [
        (
            "status.json",
            "completed",
            json.dumps({"items": "/".join(a.parts[-3:])}, separators=(",", ":")),
        ),
        ("status.sample.json", "unreadable", "{}"),
    ]


def test_retired_marked(world):
    out, rd, a = world
    home = out / "_retired" / "ta" / "items"
    home.mkdir(parents=True)
    shutil.move(str(a), str(home / a.name))
    con = sqlite3.connect(X.build(out, rd))
    assert con.execute("SELECT retired, path FROM artifacts WHERE tool='ta'").fetchall() == [
        (1, f"_retired/ta/items/{a.name}")
    ]


def test_broken_ledger_not_skipped(world):
    out, rd, _ = world
    p = out / "_registry" / "promotions.jsonl"
    p.write_text(p.read_text() + "{깨짐\n")
    with pytest.raises(R.RegistryError):
        X.build(out, rd)


def test_dump_missing_db(tmp_path):
    with pytest.raises(X.IndexBuildError) as e:
        X.dump(tmp_path / "none.db")
    assert e.value.code == "index_failed"
