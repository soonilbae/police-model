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
        "fake-judge": {"c2.judge_incomplete": len(preds)},
        "fake-a": {},  # 잰 끝점에 미판정 0 = 빈 표(없음이 아님) · 열쇠 = 등록부 이름
    }
    assert set(cal["unjudged"]["timeout_s"]) == {"fake-a", "fake-judge"}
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
    out3, _p3, rc3, _s3, log3, _i3 = _run_cal(
        tmp_path / "three", knobs={"judge": "code_sha50"}, repeats=3
    )
    assert rc3 == 0, log3[-3000:]
    r3 = json.loads((_arts(out3) / "report.json").read_text(encoding="utf-8"))
    assert r3["calibration"]["repeat"]["n"] == 3
    ms = json.loads((_arts(out) / "measures.json").read_text(encoding="utf-8"))["examgen.calls"]
    ms3 = json.loads((_arts(out3) / "measures.json").read_text(encoding="utf-8"))["examgen.calls"]
    # 반복은 새 호출(캐시 아님) — 끝점 0번 검사(probe)는 한 번
    assert (2 * ms3["gen"], 2 * ms3["judge"]) == (3 * ms["gen"], 3 * ms["judge"]) and ms[
        "probe"
    ] == ms3["probe"]


def test_repeats_below_two_rejected(tmp_path):
    """판 4(계약 §20.11 ⑥) — 채택 규칙 판 2 는 반복 1 의 눈 가린 판정을 판단 재료로 써 반복 1 이면 시작 전 param_invalid(params.repeats_for_rule)."""
    out, _p, rc, st, log, _inp = _run_cal(tmp_path, repeats=1)
    assert rc == 2, log[-2000:]
    got = log + json.dumps(st, ensure_ascii=False)
    assert "params.repeats_for_rule" in got and "param_invalid" in got
