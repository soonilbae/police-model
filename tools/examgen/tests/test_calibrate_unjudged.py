# SPDX-License-Identifier: Apache-2.0
"""calibrate 미판정(셋째 값)·반복 일치 — EJ0 실측(장부 D2-0748 ③④) 반영 구현자 최소 시험. 지어낸 시트만."""

from __future__ import annotations

import json

from test_calibrate import _arts, _run_cal


def _preds(out):
    return [json.loads(x) for x in (_arts(out) / "predictions.jsonl").read_text().splitlines()]


def test_unjudged_is_third_value_not_defect(tmp_path):
    """판정 칸이 답을 못 냄(도구 반복 상한 — c2.judge_incomplete) → 결함도 통과도 아님: 혼동표 밖·unjudged 로 셈(재현율 100% 로 부풀지 않음)."""
    out, _p, rc, _st, log, _inp = _run_cal(tmp_path, knobs={"judge": "incomplete"})
    assert rc == 0, log[-3000:]
    cal = json.loads((_arts(out) / "report.json").read_text(encoding="utf-8"))["calibration"]
    preds = _preds(out)
    assert all(
        x["judge"]["unjudged"] == "c2.judge_incomplete" and x["judge"]["rejected"] is None
        for x in preds
    )
    assert cal["unjudged"]["options"]["judge"] == len(preds)
    assert cal["unjudged"]["options_rate"] == 1.0
    assert cal["per_step"]["judge"]["recall"] is None  # 판정 칸 혼동표 = 빔(0 이 아님)
    assert cal["unjudged"]["by_reason"]["judge"] == {"c2.judge_incomplete": len(preds)}
    # 끝점별 사유(판정 끝점 = 가짜 판정 모델) · 끝점 timeout_s 같이 적음
    assert cal["unjudged"]["by_endpoint"] == {
        "fake-judge-fake-judge": {"c2.judge_incomplete": len(preds)},
        "fake-model": {},  # 잰 끝점에 미판정 0 = 빈 표(없음이 아님)
    }
    assert set(cal["unjudged"]["timeout_s"]) == {"fake-model", "fake-judge-fake-judge"}
    tm = json.loads((_arts(out) / "report.json").read_text(encoding="utf-8"))["tune_misses"]
    assert set(tm["by_code"]) == {"ga", "ma", "ba"}


def test_assess_form_failure_is_unjudged(tmp_path):
    out, _p, rc, _st, log, _inp = _run_cal(tmp_path, knobs={"gen": "a:bad_json"})
    assert rc == 0, log[-3000:]
    assert all(
        x["assess"]["unjudged"] == "c1.form_parse" and x["assess"]["rejected"] is None
        for x in _preds(out)
    )


def test_repeats_agreement_reported(tmp_path):
    out, _p, rc, _st, log, _inp = _run_cal(tmp_path, knobs={"judge": "code_sha50"}, repeats=2)
    assert rc == 0, log[-3000:]
    rep = json.loads((_arts(out) / "report.json").read_text(encoding="utf-8"))
    r = rep["calibration"]["repeat"]
    assert r["n"] == 2 and r["agreement"] == 1.0 and r["flipped_items"] == []  # 가짜 엔진은 결정적
    out1, _p1, rc1, _s1, log1, _i1 = _run_cal(tmp_path / "one", knobs={"judge": "code_sha50"})
    assert rc1 == 0, log1[-3000:]
    r1 = json.loads((_arts(out1) / "report.json").read_text(encoding="utf-8"))
    assert r1["calibration"]["repeat"]["agreement"] is None  # 재지 않음 = null
    ms = json.loads((_arts(out) / "measures.json").read_text(encoding="utf-8"))["examgen.calls"]
    ms1 = json.loads((_arts(out1) / "measures.json").read_text(encoding="utf-8"))["examgen.calls"]
    # 반복은 새 호출(캐시 아님) — 끝점 0번 검사(probe)는 한 번
    assert (ms["gen"], ms["judge"]) == (2 * ms1["gen"], 2 * ms1["judge"]) and ms["probe"] == ms1[
        "probe"
    ]
