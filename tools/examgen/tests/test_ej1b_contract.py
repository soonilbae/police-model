# SPDX-License-Identifier: Apache-2.0
"""§20.9 ③④. 합성 시트의 거짓 보기와 판정 행을 기준으로 보정 계약을 검사한다."""

import json
from collections import Counter

import calib_testlib as fixtures
import eg_testlib as runner
import pytest
from pmodel_examgen import calib, checks


def answer(verdict, *, missing=False):
    defects = "가" if verdict == "결함" else ""
    row = json.loads(fixtures.answer_text({"r": (verdict, defects)}, judge="A", model="m"))
    row["basis"] = ""
    if missing:
        del row["basis"]
    return json.dumps(row, ensure_ascii=False)


def assert_pass_row(parse):
    rows, problems = parse(answer("통과"))
    assert not problems, problems
    assert len(rows) == 1


def test_pass_basis():
    assert_pass_row(calib.parse_answer)


@pytest.mark.parametrize("verdict,missing", [("결함", False), ("통과", True)])
def test_required_basis(verdict, missing):
    _, problems = calib.parse_answer(answer(verdict, missing=missing))
    assert problems


def test_pass_basis_negative_control(monkeypatch):
    original = calib.parse_answer

    def require_basis(text):
        if not json.loads(text)["basis"]:
            return {}, ["근거 칸이 비었습니다"]
        return original(text)

    monkeypatch.setattr(calib, "parse_answer", require_basis)
    with pytest.raises(AssertionError, match="근거 칸이 비었습니다"):
        assert_pass_row(calib.parse_answer)


@pytest.fixture
def world(tmp_path):
    out = tmp_path / "out"
    inputs = fixtures.calib_inputs(out, tmp_path, n_rows=5)
    return out, inputs


def run(world, **options):
    out, inputs = world
    before = set(out.glob("examgen/*/*/report.json"))
    params = fixtures.calib_params(inputs, **options)
    rc, status, log = runner.run("calibrate", params, out, out.parent / f"run-{len(before)}")
    assert rc == 0, log
    assert status is not None
    report, = set(out.glob("examgen/*/*/report.json")) - before
    return report.parent


def test_limit_preserves_all_judgments(world):
    _, inputs = world
    expected = Counter({
        key["row_id"]: key["truths"].count(False) for key in inputs["keys"]
    })
    full = run(world)
    assert json.loads((full / "measures.json").read_bytes())["examgen.sample"] is None
    for limit in (1, 8):
        sample = run(world, limit=limit)
        measures = json.loads((sample / "measures.json").read_bytes())
        assert measures["examgen.sample"] == {
            "limit": limit, "units_in": expected.total(), "units_taken": expected.total()
        }
        predictions = (sample / "predictions.jsonl").read_bytes().splitlines()
        assert Counter(json.loads(p)["row_id"] for p in predictions) == expected
        for name in ("report.json", "predictions.jsonl", "labels.jsonl"):
            assert (sample / name).read_bytes() == (full / name).read_bytes()


def test_postcheck_missing_prediction(world):
    out, _ = world
    directory = run(world)
    assert checks.postcheck(directory, out=out) == []
    path = directory / "predictions.jsonl"
    lines = path.read_bytes().splitlines(keepends=True)
    assert len(lines) == 5
    path.chmod(0o644)
    path.write_bytes(b"".join(lines[1:]))
    assert "calib.counts" in {failure.item for failure in checks.postcheck(directory, out=out)}


def test_generate_only_param_still_rejected(world):
    out, inputs = world
    params = fixtures.calib_params(inputs, pool=inputs["pools"][0])
    rc, _, log = runner.run("calibrate", params, out, out.parent / "invalid")
    assert rc != 0
    assert "param_invalid [params.not_accepted]" in log
    assert "pool" in log
    assert not list(out.glob("examgen/*/*/manifest.json"))
