# SPDX-License-Identifier: Apache-2.0
"""§20.11 ③·⑧의 서로 다른 신호가 같은 보기에 겹칠 때를 검증한다."""

import json

import pytest
from pmodel_examgen import checks
from test_eg2b import _rewrite_records
from test_ej3_accept_contract import exercise, match_inventory


@pytest.mark.parametrize("first,second", [("ba", "ga"), ("ma", "ba")])
def test_20_11_judge_casts_deciding_vote(tmp_path, monkeypatch, first, second):
    _, records, unit, calls = exercise(tmp_path, monkeypatch, first, second, "ba")
    assert any(call["cell"] == "judge" for call in calls)
    assert records == []
    assert "c2.eg.easy_vote" in unit["reasons"]


def test_20_11_judge_hard_overrides_single_vote(tmp_path, monkeypatch):
    _, records, unit, calls = exercise(tmp_path, monkeypatch, "ba", "ma", "sa")
    assert any(call["cell"] == "judge" for call in calls)
    assert records == []
    assert unit["status"] == "check_failed"
    assert "c2.eg.easy_vote" not in unit["reasons"]


def test_20_11_mixed_flags_rederived(tmp_path, monkeypatch):
    directory, records, _, _ = exercise(tmp_path, monkeypatch, "ga", "ba", "ma")
    (record,) = records
    flags = record["gen"]["flags"]
    assert json.dumps(flags, separators=(",", ":")).encode() == (
        b'["assess_ga","easy_vote_1","judge_ma"]'
    )
    out = tmp_path / "out"
    assert checks.postcheck(directory, out=out) == []

    def erase_vote(row):
        row["gen"]["flags"].remove("easy_vote_1")
        return row

    _rewrite_records(directory, erase_vote)
    (shard,) = (directory / "records").glob("*.zst")
    match_inventory(directory, shard)

    def require_rederivation():
        assert "eg.rederive" in {issue.item for issue in checks.postcheck(directory, out=out)}

    require_rederivation()
    postcheck = checks.postcheck

    def skip_rederivation(*args, **kwargs):
        return [issue for issue in postcheck(*args, **kwargs) if issue.item != "eg.rederive"]

    monkeypatch.setattr(checks, "postcheck", skip_rederivation)
    with pytest.raises(AssertionError, match="eg.rederive"):
        require_rederivation()
