# SPDX-License-Identifier: Apache-2.0
"""§20.11 채택 판정과 호출 장부를 합성 끝점에서 독립 대조한다."""

import hashlib
import itertools
import json
import tomllib

import calib_testlib as calibration
import eg_testlib as fixture
import pytest
import yaml
from pmodel_examgen import checks
from test_eg2b import _rewrite_records
from test_ej1_generate_contract import CODES, fake_run
from test_generate import _arts


def exercise(tmp_path, monkeypatch, a1="", a2="", judge=""):
    out = tmp_path / "out"
    row = fixture.pool_rows()[0]
    params = fixture.params(*fixture.standard_inputs(out, [row]))
    seen = []

    def change(reply):
        if "made_true_by" not in reply or "point" not in reply:
            return reply
        stage = "judge" if "verdict" in reply else "assess"
        signal = judge if stage == "judge" else (a1 if "assess" not in seen else a2)
        seen.append(stage)
        if signal == "malformed":
            return {"합성": "누락"}
        if signal == "space":
            return dict(reply, quote=" ".join(reply["quote"]))
        return dict(
            reply, codes={c: c == signal for c in CODES}, code_note="합성" if signal else ""
        )

    fake_run(monkeypatch, out, params, "generate", change, tmp_path / "run")
    directory, units_dir, records, units, _ = _arts(out)
    key = row["id"]
    calls = [c for c in fixture.rows(units_dir, "calls") if c["unit_id"] == key]
    return directory, records, units[key], calls


@pytest.mark.parametrize("votes", list(itertools.product((False, True), repeat=3)))
def test_20_11_votes(tmp_path, monkeypatch, votes):
    _, records, unit, calls = exercise(tmp_path, monkeypatch, *("ba" if v else "" for v in votes))
    assess = [c for c in calls if c["cell"] == "gen.assess"]
    assert len(assess) == 2
    first, second = (dict(c["request"]) for c in assess)
    assert first.pop("seed") != second.pop("seed")
    assert first == second
    assert assess[0]["call_key"] != assess[1]["call_key"]
    assert any(c["cell"] == "judge" for c in calls) == (not all(votes[:2]))
    if sum(votes) >= 2:
        assert not records and any(r.endswith("eg.easy_vote") for r in unit["reasons"])
    else:
        (record,) = records
        assert record["gen"]["flags"] == (["easy_vote_1"] if any(votes) else [])
        assert record["judges"]["judge"]["outcome"] == "pass"


@pytest.mark.parametrize("signal", ["na", "sa"])
def test_20_11_first_hard_stops(tmp_path, monkeypatch, signal):
    _, records, unit, calls = exercise(tmp_path, monkeypatch, signal, "ba", "ba")
    assert sorted(c["cell"] for c in calls) == ["gen.assess", "gen.write"]
    assert not records and unit["status"] == "check_failed"


@pytest.mark.parametrize("second", ["na", "malformed"])
def test_20_11_second_response(tmp_path, monkeypatch, second):
    _, records, _, calls = exercise(tmp_path, monkeypatch, a2=second)
    assert sum(c["cell"] == "gen.assess" for c in calls) == 2
    assert bool(records) == (second == "na")


def test_20_11_space_quote(tmp_path, monkeypatch):
    _, records, _, _ = exercise(tmp_path, monkeypatch, "space")
    assert len(records) == 1
    (record,) = records
    assert "assess_quote_miss" not in record["gen"]["flags"]


@pytest.mark.parametrize(
    ("first", "last", "flags"),
    [
        ("ga", "ma", ["assess_ga", "judge_ma"]),
        ("ma", "ga", ["assess_ma", "judge_ga"]),
    ],
)
def test_20_11_record_only(tmp_path, monkeypatch, first, last, flags):
    _, records, _, _ = exercise(tmp_path, monkeypatch, first, "", last)
    (record,) = records
    assert record["gen"]["flags"] == flags


@pytest.mark.parametrize("last", ["na", "sa"])
def test_20_11_judge_hard(tmp_path, monkeypatch, last):
    _, records, unit, calls = exercise(tmp_path, monkeypatch, "", "", last)
    assert any(c["cell"] == "judge" for c in calls)
    assert not records and unit["status"] == "check_failed"


def match_inventory(directory, changed):
    """합성 산출의 파일 목록까지 맞춰 단순 해시 불일치로 끝나지 않게 한다."""
    path = directory / "manifest.json"
    manifest = json.loads(path.read_bytes())
    (entry,) = (
        entry for entry in manifest["files"] if entry["path"] == str(changed.relative_to(directory))
    )
    data = changed.read_bytes()
    entry.update(sha256=hashlib.sha256(data).hexdigest(), size=len(data))
    path.chmod(0o644)
    path.write_text(json.dumps(manifest))


def test_20_11_rederive(tmp_path, monkeypatch):
    directory, records, _, _ = exercise(tmp_path, monkeypatch)
    out = tmp_path / "out"
    assert records and checks.postcheck(directory, out=out) == []

    def invent_vote(record):
        record["gen"]["flags"] = ["easy_vote_1"]
        return record

    _rewrite_records(directory, invent_vote)
    (shard,) = (directory / "records").glob("*.zst")
    match_inventory(directory, shard)

    def require_detection():
        assert "eg.rederive" in {f.item for f in checks.postcheck(directory, out=out)}

    require_detection()
    monkeypatch.setattr(checks, "postcheck", lambda *args, **kwargs: [])
    with pytest.raises(AssertionError):
        require_detection()


def test_20_11_repeat_precheck(tmp_path):
    out = tmp_path / "out"
    params = calibration.calib_params(calibration.calib_inputs(out, tmp_path, n_rows=4), repeats=1)
    rc, status, log = fixture.run(
        "calibrate", params, out, tmp_path / "run", extra=["--precheck-only"]
    )
    # 조율자 정정: --precheck-only 는 status.json 대신 run/precheck.json 에 {error_type, exit_code, failures} 를 씀(공통 §A1, D2-0194 ⑦)
    assert json.loads((tmp_path / "run" / "precheck.json").read_text(encoding="utf-8"))["error_type"] == "param_invalid"
    assert "params.repeats_for_rule" in log


def test_20_11_calibration_judge_only(tmp_path, monkeypatch):
    out = tmp_path / "out"
    params = calibration.calib_params(calibration.calib_inputs(out, tmp_path, n_rows=4), repeats=2)

    def one_vote(reply):
        if "point" in reply and "made_true_by" in reply:
            return dict(
                reply,
                label="false",
                made_true_by=[],
                codes={c: c == "ba" and "verdict" in reply for c in CODES},
                code_note="합성",
            )
        return reply

    fake_run(monkeypatch, out, params, "calibrate", one_vote, tmp_path / "run")
    (path,) = (out / "examgen").glob("*/*/report.json")
    report = json.loads(path.read_bytes())
    assert report["calibration"]["fix_round"] == 2
    measures = json.loads(path.with_name("measures.json").read_bytes())
    assert measures["examgen.calibration"]["accept_rule"] == "eg-accept-2"
    assert "eg-accept-2" in (report.get("accept_rule"), report["calibration"].get("accept_rule"))
    predictions = path.with_name("predictions.jsonl")
    rows = [json.loads(line) for line in predictions.read_bytes().splitlines()]
    assert rows and all(r["judge"]["rejected"] is True and r["rejected"] is False for r in rows)
    assert checks.postcheck(path.parent, out=out) == []
    for row in rows:
        row["rejected"] = True
    predictions.chmod(0o644)
    predictions.write_text("".join(json.dumps(row) + "\n" for row in rows))
    match_inventory(path.parent, predictions)
    assert "calib.report_matches" in {f.item for f in checks.postcheck(path.parent, out=out)}


def test_20_11_pack_declarations():
    tool = fixture.REPO / "tools/examgen"
    pack = yaml.safe_load((tool / "pack/pack.yaml").read_bytes())
    assert pack["version"] == "6"  # EG-fix(§20.12 ④ 1): 판 6 = checks.yaml 에 eg.no_delete 만(엔진·훅·프롬프트 그대로)
    assert pack["engine"]["min"] == "gc-16"
    assert pack["plugins"]["judge_decide"] == ["eg.judge_decide"]
    assert tomllib.loads((tool / "tool.toml").read_text())["tool"]["contract_version"] == 4


def test_20_11_unchanged_bytes(monkeypatch):
    pack = fixture.REPO / "tools/examgen/pack"
    files = sorted(
        p
        for group in ("prompts", "schemas", "skills", "checklists")
        for p in (pack / group).rglob("*")
        if p.is_file()
    )
    blobs = {str(p.relative_to(pack)): p.read_bytes() for p in files}

    def fingerprint():
        return hashlib.sha256(
            b"".join(
                name.encode() + b"\0" + hashlib.sha256(data).digest()
                for name, data in sorted(blobs.items())
            )
        ).hexdigest()

    golden = "9bc2ccc5d272a1ff51c9403d3903192c1973d580cbfee5fd49d446570898296e"
    assert fingerprint() == golden
    name = "prompts/assess.user.txt"
    monkeypatch.setitem(blobs, name, blobs[name] + b"\n")
    with pytest.raises(AssertionError, match="골든 바이트"):
        assert fingerprint() == golden, "골든 바이트 변경"


def test_20_11_disabled_point_overlap(tmp_path, monkeypatch):
    from pmodel_examgen import egrules

    def observed_flags(root):
        _, records, _, _ = exercise(root, monkeypatch)
        (record,) = records
        return record["gen"]["flags"]

    assert observed_flags(tmp_path / "normal") == []
    monkeypatch.setattr(egrules, "point_overlaps", lambda *args, **kwargs: False)
    assert observed_flags(tmp_path / "disabled") == ["assess_point_miss", "judge_point_miss"]


@pytest.mark.parametrize("invalid_stage", ["assess", "judge"])
def test_20_11_unjudged_prediction(tmp_path, monkeypatch, invalid_stage):
    out = tmp_path / "out"
    params = calibration.calib_params(calibration.calib_inputs(out, tmp_path, n_rows=4), repeats=2)

    def invalidate(reply):
        if "made_true_by" in reply and "point" in reply:
            stage = "judge" if "verdict" in reply else "assess"
            if stage == invalid_stage:
                return {"합성": "판정 누락"}
        return reply

    fake_run(monkeypatch, out, params, "calibrate", invalidate, tmp_path / "run")
    (path,) = (out / "examgen").glob("*/*/predictions.jsonl")
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert rows and all(
        r[invalid_stage]["rejected"] is None and r["rejected"] is None for r in rows
    )


def test_20_11_two_edits_point(tmp_path, monkeypatch):
    """같은 보기에서 떨어진 두 글자를 바꿔 첫 조각을 가리키는 판정을 보낸다."""
    out = tmp_path / "out"

    def two_edits(text, k=0):
        original = text[:9]
        replacement = "봄" + original[1:-1] + "빛"
        return replacement + text[9:], 0, original, replacement

    monkeypatch.setattr(calibration, "swap", two_edits)
    inputs = calibration.calib_inputs(out, tmp_path, frame="exam_item", n_rows=4)
    params = calibration.calib_params(inputs, repeats=2)

    def point_at_first_edit(reply):
        if "made_true_by" in reply and "point" in reply:
            return dict(
                reply,
                point="봄",
                label="false",
                made_true_by=[],
                codes=dict.fromkeys(CODES, False),
                code_note="",
            )
        return reply

    fake_run(monkeypatch, out, params, "calibrate", point_at_first_edit, tmp_path / "run")
    (path,) = (out / "examgen").glob("*/*/predictions.jsonl")
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert rows
    for row in rows:
        assert row["rejected"] is False
        assert "eg.assess_point" not in row["assess"]["reasons"]
        assert row["judge"]["outcome"] == "pass"
