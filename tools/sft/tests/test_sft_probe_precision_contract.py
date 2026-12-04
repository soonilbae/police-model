"""§15.38 두 갈래 판정. 합성 집계만 사용한다."""

import json

import pytest

from pmodel_sft import preflight
from test_sft_s2 import _detail


def _probe():
    part = dict(
        lines=100, agree_share=0.90, flips=10, flips_big_gap=1, right_to_wrong=10, wrong_to_right=0
    )
    return {
        "status": "run",
        "dtype": "float32",
        "probe": "merkle:sha256:" + "a" * 64,
        "pass": True,
        "problems": [],
        "ties": 0,
        "agree_share": 1.0,
        "avg_diff_pp": 0.0,
        "domain_diff_pp": 0.0,
        "by_part": {
            p: {"lines": 100, "agree_share": 1.0} for p in ("forgetting_watch", "domain_watch")
        },
        "train_path": {
            "pass": True,
            "dtype": "bf16 · 머리 fp32",
            "avg_diff_pp": -10.0,
            "domain_diff_pp": -10.0,
            "by_part": {p: part.copy() for p in ("forgetting_watch", "domain_watch")},
        },
    }


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("boundary", "pass"),
        ("missing_gap", "fail"),
        ("large_part", "pass"),
        ("two_wide", "pass"),
        ("three_wide", "fail"),
        ("low_share", "fail"),
        ("eval_avg", "fail"),
        ("eval_domain", "fail"),
        ("eval_share", "fail"),
    ],
)
def test_two_verdicts(monkeypatch, change, expected):
    probe = _probe()
    part = probe["train_path"]["by_part"]["domain_watch"]
    if change == "two_wide":
        monkeypatch.setitem(part, "flips_big_gap", 2)
    elif change == "three_wide":
        part["flips_big_gap"] = 3
    elif change == "missing_gap":
        del part["flips_big_gap"]
    elif change == "large_part":
        part.update(lines=2000, flips=200, flips_big_gap=2, right_to_wrong=200)
    elif change == "low_share":
        part.update(agree_share=0.89, flips=11, right_to_wrong=11)
    elif change == "eval_share":
        probe["by_part"]["domain_watch"]["agree_share"] = 0.98
    elif change in ("eval_avg", "eval_domain"):
        probe[{"eval_avg": "avg_diff_pp", "eval_domain": "domain_diff_pp"}[change]] = -0.21
    detail = {**_detail(), "⑨": probe}
    before = json.dumps(detail, sort_keys=True)
    verdicts, _ = preflight.judge(detail)
    assert json.dumps(detail, sort_keys=True) == before
    assert verdicts["⑨"] == expected


def test_disabled_rule_is_detected(monkeypatch):
    """평가 평균 차 규칙을 우회하면 같은 계약 단언이 실패한다."""
    judge = preflight.judge

    def ignore_average(detail):
        row = detail["⑨"]
        return judge({**detail, "⑨": {**row, "avg_diff_pp": 0.0}})

    monkeypatch.setattr(preflight, "judge", ignore_average)
    with pytest.raises(AssertionError, match="pass.*fail"):
        test_two_verdicts(monkeypatch, "eval_avg", "fail")
