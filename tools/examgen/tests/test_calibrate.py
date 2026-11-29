# SPDX-License-Identifier: Apache-2.0
"""examgen calibrate(판 3 EJ1 — docs/tools/examgen.md §20.3) 구현자 최소 시험 — 정답지 유도 결정성 · 반 나누기 · 혼동표 · 3값 경계 · 가짜 엔진 끝까지 · 재생 바이트 같음 ·
실측 정답지(지금 다섯 시트 — 파일이 있을 때만, 본문은 고정값에 넣지 않음). 음성 대조·대역 시험은 test-engineer 몫(TS-EJ1-1~8)."""

from __future__ import annotations

import glob
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

import calib_testlib as CT
import eg_testlib as T
import pytest
import zstandard
from pmodel_examgen import calib as CB
from pmodel_examgen.checks import postcheck

# ───────────────────────────── 순수 함수 ─────────────────────────────


def test_half_of_deterministic_and_balanced():
    ids = [f"row:{i:05d}" for i in range(2000)]
    a = [CB.half_of(x) for x in ids]
    assert a == [CB.half_of(x) for x in ids]
    c = Counter(a)
    assert set(c) == {"tune", "judge"} and abs(c["tune"] - c["judge"]) < 200
    # 정의 고정: sha256(row_id) 첫 바이트 짝 = tune
    for x in ids[:50]:
        assert (CB.half_of(x) == "tune") == (hashlib.sha256(x.encode()).digest()[0] % 2 == 0)


def test_label_rule_boundaries():
    def row(v, d):
        return {"verdict": v, "defects": d}

    assert CB.label_of(row("결함", "바"), row("결함", "마")) == "positive"
    assert CB.label_of(row("결함", "가,다"), row("결함", "바")) == "positive"
    assert CB.label_of(row("결함", "다"), row("결함", "바")) == "excluded_non_false_codes"
    assert CB.label_of(row("결함", "사"), row("결함", "나")) == "excluded_non_false_codes"
    assert CB.label_of(row("결함", "바"), row("통과", "")) == "excluded_disagree"
    assert CB.label_of(row("통과", ""), row("통과", "")) == "negative"


def test_parse_answer_codes_and_defect_class():
    keys = CT.sheet_keys("exam_gen_item", 4)
    va, _vb = CT.verdict_plan(keys, "PNDX")
    rows, probs = CB.parse_answer(CT.answer_text(va, judge="A", model="m", defect_class=True))
    assert not probs and len(rows) == 4
    bad = (
        CT.answer_text(va, judge="A", model="m", defect_class=True)
        .replace('"defect_class":"쉬움결함"', '"defect_class":"정답결함"')
        .replace('"defect_class": "쉬움결함"', '"defect_class": "정답결함"')
    )
    _r, probs = CB.parse_answer(bad)
    assert any("defect_class" in p for p in probs)
    _r, probs = CB.parse_answer(CT.answer_text({"r1": ("결함", "자")}, judge="A", model="m"))
    assert probs


def test_confusion_rates_decide_boundaries():
    t = {"recall_min": 0.85, "specificity_min": 0.70, "positives_min": 20}
    # 재현율 17/20 = 0.85 · 특이도 14/20 = 0.70 → 경계 포함 pass
    pairs = (
        [("positive", True)] * 17
        + [("positive", False)] * 3
        + [("negative", False)] * 14
        + [("negative", True)] * 6
    )
    r = CB.rates(CB.confusion(pairs))
    assert r["confusion"] == {"tp": 17, "fn": 3, "tn": 14, "fp": 6}
    assert (r["recall"], r["specificity"]) == (0.85, 0.7)
    assert CB.decide(r, t) == "pass"
    r2 = CB.rates(
        CB.confusion(
            [("positive", True)] * 16
            + [("positive", False)] * 4
            + [("negative", False)] * 14
            + [("negative", True)] * 6
        )
    )
    assert CB.decide(r2, t) == "fail"  # 재현율 0.80
    r3 = CB.rates(CB.confusion([("positive", True)] * 20 + [("negative", True)] * 20))
    assert (
        r3["recall"] == 1.0 and r3["specificity"] == 0.0 and CB.decide(r3, t) == "fail"
    )  # 다 떨어뜨리는 판정
    r4 = CB.rates(CB.confusion([("positive", True)] * 19 + [("negative", False)] * 30))
    assert CB.decide(r4, t) == "insufficient"  # 양성 19 < 20
    assert CB.rates(CB.confusion([]))["recall"] is None


def test_disposition_and_fix_round():
    # 판 4(계약 §20.11 ⑦): 고침 횟수 = 프롬프트 판 차의 큰 쪽 + (채택 규칙 판 − 1)
    assert CB.fix_round({"gen.assess": "ega-2", "judge": "egj-3"}, "eg-accept-1") == 0
    assert CB.fix_round({"gen.assess": "ega-3", "judge": "egj-3"}, "eg-accept-1") == 1
    assert CB.fix_round({"gen.assess": "ega-2", "judge": "egj-5"}, "eg-accept-1") == 2
    assert CB.fix_round({"gen.assess": "ega-2", "judge": "egj-3"}) == 1
    assert (
        CB.fix_round({"gen.assess": "ega-3", "judge": "egj-4"}) == 2
    )  # 이번 회차 = 마지막(max_fixes 2)
    assert CB.disposition("pass", 2, 2) == "pass"
    assert CB.disposition("fail", 1, 2) == "fix"
    assert CB.disposition("fail", 2, 2) == "hold"
    assert CB.disposition("insufficient", 2, 2) == "hold"


def test_labels_derive_deterministic_and_no_text(tmp_path):
    keys = CT.sheet_keys("exam_gen_item", 12)
    va, vb = CT.verdict_plan(keys, "PNDX")
    fa = CT.write_answer(tmp_path / "a.jsonl", CT.answer_text(va, judge="A", model="ma"))
    fb = CT.write_answer(tmp_path / "b.jsonl", CT.answer_text(vb, judge="B", model="mb"))
    ids = [k["row_id"] for k in keys]
    ans, probs = CB.read_answer_set("s1", ids, [fa, fb])
    assert not probs
    l1 = CB.labels_bytes(CB.derive_labels("s1", ids, ans))
    ans2, _ = CB.read_answer_set("s1", list(reversed(ids)), [fa, fb])
    assert CB.labels_bytes(CB.derive_labels("s1", list(reversed(ids)), ans2)) == l1
    labels = [json.loads(x) for x in l1.decode().splitlines()]
    assert Counter(x["label"] for x in labels) == {
        "positive": 3,
        "negative": 3,
        "excluded_disagree": 3,
        "excluded_non_false_codes": 3,
    }
    assert not CB.no_text_problems(labels, [])
    # 행 빠짐·sha 다름·같은 판정자 → 문제
    _a, p1 = CB.read_answer_set("s1", ids + ["row:extra"], [fa, fb])
    assert p1 and "행 집합" in p1[0]
    _a, p2 = CB.read_answer_set("s1", ids, [fa, {**fb, "sha256": "0" * 64}])
    assert p2 and "sha256" in p2[0]
    _a, p3 = CB.read_answer_set("s1", ids, [fa, fa])
    assert p3


def test_options_of_both_frames():
    for frame in ("exam_item", "exam_gen_item"):
        for k in CT.sheet_keys(frame, 4):
            opts = CB.options_of(frame, k)
            assert len(opts) == 1 and opts[0]["statement"] != opts[0]["anchor"]
    k = CT.sheet_keys("exam_item", 1)[0]
    k["edits"] = [e if e is None else {**e, "from": "엉뚱한 글"} for e in k["edits"]]
    with pytest.raises(ValueError):
        CB.options_of("exam_item", k)


# ───────────────────────────── 가짜 엔진 끝까지 ─────────────────────────────


def _run_cal(tmp_path, *, knobs=None, frame="exam_gen_item", pattern="PNDX", **over):
    out = tmp_path / "out"
    inp = CT.calib_inputs(out, tmp_path, frame=frame, pattern=pattern)
    p = CT.calib_params(inp, **over)
    rc, st, log = T.run("calibrate", p, out, tmp_path / "run", knobs=knobs)
    return out, p, rc, st, log, inp


def _arts(out: Path) -> Path:
    return T.art_dir(out, "examgen", CB.OUT_NAME)


def test_calibrate_fake_end_to_end_and_postcheck(tmp_path):
    out, p, rc, _st, log, _inp = _run_cal(tmp_path, knobs={"judge": "code_sha50"})
    assert rc == 0, log[-3000:]
    d = _arts(out)
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    assert m["type"] == "exam_judge_calibration"
    rep = json.loads((d / "report.json").read_text(encoding="utf-8"))
    cal = rep["calibration"]
    assert (cal["positives"], cal["negatives"], cal["excluded"]) == (
        3,
        3,
        {"disagree": 3, "non_false_codes": 3},
    )
    assert cal["false_options"] == 12 and cal["unjudged_rows"] == 0
    dec = rep["decision"]
    assert (
        dec["recall_min"] == 0.85
        and dec["specificity_min"] == 0.70
        and dec["verdict"] in ("pass", "fail", "insufficient")
    )
    assert set(dec["confusion"]) == {"tp", "fn", "tn", "fp"} and dec["disposition"] in (
        "pass",
        "fix",
        "hold",
    )
    ms = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert ms["examgen.calibration"]["labels_sha256"] == rep["labels_sha256"]
    assert postcheck(d, out=out) == []


def test_calibrate_codes_reject_all_is_fail(tmp_path):
    """판정이 모두 떨어뜨리면 재현율 1·특이도 0 → fail(특이도 하한이 있는 까닭). 판 4: 홀로 떨어뜨리는 것은 경성 코드((나) na)."""
    out, _p, rc, _st, log, _inp = _run_cal(tmp_path, knobs={"judge": "code_na"})
    assert rc == 0, log[-3000:]
    rep = json.loads((_arts(out) / "report.json").read_text(encoding="utf-8"))
    cal = rep["calibration"]
    assert cal["recall"] == 1.0 and cal["specificity"] == 0.0
    jh = cal["by_half"]["judge"]
    assert rep["decision"]["verdict"] == (
        "fail" if jh["positives"] >= 1 and jh["negatives"] >= 1 else "insufficient"
    )
    assert all(
        x["judge"]["outcome"] == "c2.eg_codes"
        for x in map(json.loads, (_arts(out) / "predictions.jsonl").read_text().splitlines())
    )


def test_calibrate_replay_same_bytes(tmp_path):
    out, p, rc, _st, log, _inp = _run_cal(tmp_path, knobs={"judge": "code_sha50"})
    assert rc == 0, log[-3000:]
    d1 = _arts(out)
    ref = T.ref_of(out, d1)
    p2 = {**p, "engine": "replay", "calib_reuse": ref}
    rc2, _st2, log2 = T.run("calibrate", p2, out, tmp_path / "run2")
    assert rc2 == 0, log2[-3000:]
    new = [
        x.parent for x in (out / "examgen" / CB.OUT_NAME).glob("*/manifest.json") if x.parent != d1
    ]
    assert len(new) == 1
    d2 = new[0]
    for f in (
        "report.json",
        "labels.jsonl",
        "predictions.jsonl",
    ):  # TS-EJ1-6: report.json 도 바이트 같음
        assert (d1 / f).read_bytes() == (d2 / f).read_bytes(), f
    m2 = json.loads((d2 / "measures.json").read_text())["examgen.calls"]
    assert m2["sent"] == 0 and m2["replayed_from"] == ref["content_id"]


def test_calibrate_precheck_answer_sha_mismatch(tmp_path):
    out = tmp_path / "out"
    inp = CT.calib_inputs(out, tmp_path)
    sets = {k: [v[0], {**v[1], "sha256": "1" * 64}] for k, v in inp["answer_sets"].items()}
    p = CT.calib_params(inp, answer_sets=sets)
    rc, st, log = T.run("calibrate", p, out, tmp_path / "run", extra=["--precheck-only"])
    assert rc == 2, log[-2000:]
    got = log + json.dumps(st, ensure_ascii=False)
    assert "inputs.answer_sets" in got and "sha256" in got and "input_invalid" in got


# ───────────────────────────── 실측 정답지(지금 다섯 시트 — 계약 §20.3 ① ㉠ 204/375/143) ─────────────────────────────

_ROOT = Path("/home/police-model")
_REAL = {
    "0d545fbc969f": ("trainset-exam-sheet-law", "exam-rev3"),
    "d7d05272c229": ("trainset-exam-gen-sheet-law", "exam-rev2"),
    "c9ecf9397728": ("trainset-exam-gen-sheet-precedent", "exam-rev2"),
    "7991094c623f": ("trainset-exam-gen-sheet-police-textbook-md", "exam-rev2"),
    "7a99011e296c": ("trainset-exam-gen-sheet-police-manual-md", "exam-rev2"),
}


def _real_available() -> bool:
    return all(
        (_ROOT / "output/trainset" / n / sid).is_dir()
        and (_ROOT / "work" / rev / "A" / f"{sid}.jsonl").is_file()
        for sid, (n, rev) in _REAL.items()
    )


@pytest.mark.skipif(not _real_available(), reason="실데이터 시트·판정 파일이 이 기계에 없음")
def test_real_answer_key_counts():
    """지금 다섯 시트 정답지 = 양성 204 · 음성 375 · 제외 143(엇갈림 115 · 코드 밖 28) · 거짓 보기 1,446(계약 §20.3 ① ㉠). 두 번 유도해 바이트 같음."""

    def rd(p):
        data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(Path(p).read_bytes())).read()
        return [json.loads(x) for x in data.decode().splitlines() if x.strip()]

    allb, by, n_opts = b"", Counter(), 0
    for sid, (name, rev) in sorted(_REAL.items()):
        d = _ROOT / "output/trainset" / name / sid
        frame = json.loads((d / "sheet.json").read_text())["frame"]
        keys = [k for f in sorted(glob.glob(str(d / "key" / "*.zst"))) for k in rd(f)]
        # 판정 파일 줄을 꼴 검사 없이 그대로 — 판정자 B 생성판 파일의 통과 행 근거 칸이 비어 사본 parse 가 거부함(보고 — 정답지 규칙만 여기서 잼)
        by_j = []
        for j in ("A", "B"):
            fp = _ROOT / "work" / rev / j / f"{sid}.jsonl"
            by_j.append(
                {
                    r["row_id"]: r
                    for r in map(json.loads, fp.read_text(encoding="utf-8").splitlines())
                    if r
                }
            )
        ans = CB.AnswerSet(tuple(by_j), ())
        ids = [k["row_id"] for k in keys]
        assert all(set(x) == set(ids) for x in by_j)
        lab = CB.derive_labels(sid, ids, ans)
        again = CB.derive_labels(sid, list(reversed(ids)), ans)
        assert CB.labels_bytes(lab) == CB.labels_bytes(again)
        allb += CB.labels_bytes(lab)
        by.update(x["label"] for x in lab)
        n_opts += sum(len(CB.options_of(frame, k)) for k in keys)
    assert by == {
        "positive": 204,
        "negative": 375,
        "excluded_disagree": 115,
        "excluded_non_false_codes": 28,
    }
    assert n_opts == 1446
