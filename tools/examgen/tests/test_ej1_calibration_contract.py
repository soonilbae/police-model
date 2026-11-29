# SPDX-License-Identifier: Apache-2.0
"""§20.3 양쪽 판정 파일과 시트에서 기대값을 독립적으로 구한다."""

import hashlib
import json
from pathlib import Path

import eg_testlib as L
import pytest
from pmodel_examgen import checks


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def calibration(tmp_path, monkeypatch):
    trainset = L.REPO / "tools/trainset"
    monkeypatch.syspath_prepend(str(trainset / "src"))
    monkeypatch.syspath_prepend(str(trainset / "tests"))
    import test_trainset_examgen_eg1 as synth

    out, common = synth._world(tmp_path, monkeypatch)
    pool_dir = (
        out
        / synth._go(
            "exam_pool", synth.EPC.run_exam_pool, common, out, {"exam_pool": "tb-exam-pool"}
        )["exam_pool"]
    )
    pool = L.ref_of(out, pool_dir)
    clean = out / common["clean"]["path"].removeprefix("<output>/")
    docs = {r["id"]: r["text"] for r in L.rows(clean, "documents")}
    sheet_params = {k: v for k, v in common.items() if k != "clean"}
    sheet_params.update(
        pool=pool,
        gen_false=synth._fake_false(out, pool_dir, docs),
        review_sample_n=5,
        frame="exam_gen_item",
        sheet_clean=[common["clean"]],
    )
    name = "tb-exam-gen-sheet"
    sheet = (
        out
        / synth._go("sheet", synth.EGC.run_exam_gen_sheet, sheet_params, out, {"sheet": name})[
            "sheet"
        ]
    )
    keys = sorted(L.rows(sheet, "key"), key=lambda k: k["row_id"])
    assert len(keys) == 5
    pairs = [("바", "가"), ("", ""), ("마", ""), ("다", "다"), ("마", "마")]
    labels = ["positive", "negative", "excluded_disagree", "excluded_non_false_codes", "positive"]
    expected = {k["row_id"]: label for k, label in zip(keys, labels, strict=True)}
    answers = []
    for idx, reviewer in enumerate(("A", "B")):
        path = tmp_path / f"{reviewer}.jsonl"
        with path.open("w", encoding="utf-8") as stream:
            for key, pair in zip(keys, pairs, strict=True):
                code = pair[idx]
                row = dict(
                    row_id=key["row_id"],
                    solved=key["key"],
                    basis="합성 근거",
                    verdict="결함" if code else "통과",
                    defects=code,
                    judge=reviewer,
                    model=f"model-{reviewer}",
                    judged_at="2026-01-01T00:00:00Z",
                    prompt_sha256="0" * 64,
                )
                print(json.dumps(row, ensure_ascii=False), file=stream)
        answers.append(dict(path=str(path), sha256=digest(path.read_bytes())))
    params = L.params(pool, common["registry"], common["blocklist"])
    for unused in ("registry", "pool", "blocklist", "judge_probes"):
        del params[unused]
    params.update(
        pools=[pool],
        sheets=[L.ref_of(out, sheet)],
        split="half",
        answer_sets={name: answers},
        targets=dict(recall_min=0.85, specificity_min=0.70, positives_min=80),
        repeats=2,  # 판 4(§20.11 ⑥) — 채택 규칙 판 2 는 반복 1 의 눈 가린 판정을 판단 재료로 씀
    )
    return out, params, expected


def run_calibration(calibration, run):
    out, params, expected = calibration
    rc, _, log = L.run("calibrate", params, out, out.parent / run)
    assert rc == 0, log
    (report,) = (out / "examgen").glob("*/*/report.json")
    return report.parent


def test_20_3_labels_repeat_and_replay(calibration):
    out, params, expected = calibration
    directory = run_calibration(calibration, "first")
    labels = (directory / "labels.jsonl").read_bytes()
    rows = [json.loads(line) for line in labels.splitlines()]
    assert len(rows) == len(expected)
    assert {r["row_id"]: r["label"] for r in rows} == expected
    for r in rows:
        odd = bytes.fromhex(digest(r["row_id"].encode()))[0] % 2
        assert r["half"] == ("judge" if odd else "tune")
    measures = json.loads((directory / "measures.json").read_bytes())["examgen.calibration"]
    assert measures["labels_sha256"] == digest(labels)
    assert measures["verdict"] == "insufficient"
    assert measures["repeat"]["agreement"] == 1.0  # 가짜 엔진은 결정적(반복 2 — 판 4)
    assert checks.postcheck(directory, out=out) == []
    predictions = [
        json.loads(line) for line in (directory / "predictions.jsonl").read_bytes().splitlines()
    ]
    assert predictions
    missed = {}
    for row in rows:
        options = [p["rejected"] for p in predictions if p["row_id"] == row["row_id"]]
        if row["label"] == "positive":
            assert options
            if row["half"] == "tune" and all(v is False for v in options):
                missed[row["row_id"]] = set(row["codes_a"]) | set(row["codes_b"])
    for code, letter in (("ga", "가"), ("ma", "마"), ("ba", "바")):
        observed = measures["tune_misses"]["by_code"][code]
        assert set(observed) == {rid for rid, codes in missed.items() if codes & {code, letter}}
    original = (directory / "report.json").read_bytes()
    params["calib_reuse"] = L.ref_of(out, directory)
    rc, _, log = L.run("calibrate", params, out, out.parent / "replay")
    assert rc == 0, log
    reports = list((out / "examgen").glob("*/*/report.json"))
    assert any(report.parent != directory for report in reports), "재생 산출이 없음"
    for report in reports:
        assert report.read_bytes() == original
        assert (report.parent / "labels.jsonl").read_bytes() == labels


def test_20_3_postcheck_rederives_labels(calibration):
    out, _, _ = calibration
    directory = run_calibration(calibration, "before")
    assert checks.postcheck(directory, out=out) == []
    path = directory / "labels.jsonl"
    original = path.read_bytes()
    assert b'"positive"' in original
    changed = original.replace(b'"positive"', b'"negative"', 1)
    path.chmod(0o644)
    path.write_bytes(changed)
    for filename in ("report.json", "measures.json"):
        summary = directory / filename
        summary.chmod(0o644)
        summary.write_bytes(
            summary.read_bytes().replace(digest(original).encode(), digest(changed).encode())
        )
    assert "calib.labels_derive" in {f.item for f in checks.postcheck(directory, out=out)}


def test_20_3_missing_row_with_matching_digest(calibration):
    out, params, _ = calibration
    answer = next(iter(params["answer_sets"].values()))[0]
    path = Path(answer["path"])
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))
    answer["sha256"] = digest(path.read_bytes())
    rc, status, log = L.run("calibrate", params, out, out.parent / "missing")
    assert rc != 0
    assert "input_invalid" in json.dumps(status) + log
    assert not list((out / "examgen").glob("exam-judge-calibration/*/manifest.json"))


@pytest.mark.parametrize(
    ("mode", "verdict"), [("reject", "fail"), ("missing", "insufficient"), ("boundary", "pass")]
)
def test_20_3_unjudged_is_not_rejection(calibration, monkeypatch, mode, verdict):
    from test_ej1_generate_contract import CODES, fake_run

    out, params, expected = calibration
    # 판정용 반에 양성과 음성이 모두 있도록 합성 정답지를 배치한다.
    answers = next(iter(params["answer_sets"].values()))
    ids = sorted(expected)
    judge_ids = [rid for rid in ids if bytes.fromhex(digest(rid.encode()))[0] % 2]
    assert len(judge_ids) >= 2
    for answer in answers:
        path = Path(answer["path"])
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        for row in rows:
            positive = row["row_id"] != judge_ids[0]
            row.update(verdict="결함" if positive else "통과", defects="마" if positive else "")
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        answer["sha256"] = digest(path.read_bytes())
    params["targets"]["positives_min"] = 1
    params["repeats"] = 2
    if mode == "boundary":
        params["targets"].update(recall_min=1.0, specificity_min=0.0)

    def change(reply):
        if "verdict" in reply and "made_true_by" in reply:
            if mode == "missing":
                return {"unreadable": True}
            # 판 4(§20.11 ③): 판정 칸 홀로 떨어뜨리는 것은 경성 코드((나) na) — (바) 는 쉬움 한 표라 홀로는 채택
            return dict(reply, codes={c: c == "na" for c in CODES}, code_note="합성")
        if "made_true_by" in reply and "point" in reply:
            return dict(
                reply,
                label="false",
                made_true_by=[],
                codes=dict.fromkeys(CODES, False),
                code_note="",
            )
        return reply

    fake_run(monkeypatch, out, params, "calibrate", change, out.parent / "forced")
    (report,) = (out / "examgen").glob("*/*/report.json")
    measures = json.loads((report.parent / "measures.json").read_bytes())["examgen.calibration"]
    assert measures["verdict"] == verdict
    predictions = [
        json.loads(line) for line in (report.parent / "predictions.jsonl").read_bytes().splitlines()
    ]
    assert predictions
    if mode == "missing":
        assert all(p["judge"]["rejected"] is None for p in predictions)
        assert measures["unjudged"]["options"]["judge"] == len(predictions)
        assert measures["unjudged"]["by_endpoint"]["fake-judge"]
    else:
        assert all(p["judge"]["rejected"] is True for p in predictions)
        assert measures["recall"] == 1 and measures["specificity"] == 0
        assert measures["repeat"]["n"] == 2 and measures["repeat"]["agreement"] == 1


def test_20_3_postcheck_rejects_text(calibration):
    out, _, _ = calibration
    directory = run_calibration(calibration, "before-text")
    assert checks.postcheck(directory, out=out) == []
    path = directory / "predictions.jsonl"
    lines = path.read_bytes().splitlines(keepends=True)
    first = json.loads(lines[0])
    first["statement"] = "이 문장은 시험에서 지었습니다."
    lines[0] = (json.dumps(first, ensure_ascii=False) + "\n").encode()
    path.chmod(0o644)
    path.write_bytes(b"".join(lines))
    assert "calib.no_text" in {failure.item for failure in checks.postcheck(directory, out=out)}
