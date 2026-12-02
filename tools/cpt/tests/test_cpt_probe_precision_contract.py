"""§15.38 두 갈래 판정. 합성 집계만 사용한다."""

import json
from types import SimpleNamespace

import pytest

from pmodel_cpt import preflight
from test_cpt_c4 import _detail_ok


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
        ("two_wide", "fail"),
        ("low_share", "fail"),
        ("eval_avg", "fail"),
        ("eval_domain", "fail"),
        ("eval_share", "fail"),
    ],
)
def test_two_verdicts(monkeypatch, change, expected):
    probe = _probe()
    part = probe["train_path"]["by_part"]["domain_watch"]
    # 〔2026-12-02 cpt.md §15.43 (가)〕 two_wide: 허용 max(1, 100 줄 × 2%) = 2 → 셋이 넘음(옛 0.1% 때는 둘)
    if change == "two_wide":
        monkeypatch.setitem(part, "flips_big_gap", 3)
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
    detail = {**_detail_ok(), "⑤b": probe}
    before = json.dumps(detail, sort_keys=True)
    verdicts, _ = preflight.judge(detail)
    assert json.dumps(detail, sort_keys=True) == before
    assert verdicts["⑤b"] == expected


def test_recompute_detects_forged_pass(tmp_path):
    equipment = dict(
        seq_len=8,
        micro_batch=1,
        grad_accum=1,
        num_gpus=1,
        doc_mask=False,
        seq_start_bos=None,
        fused_loss=True,
        activation_checkpointing=False,
        dtype="fp32",
        training_method="full",
        lora=None,
    )
    params = SimpleNamespace(
        model_dump=lambda **kwargs: {},
        **equipment,
        schedule=SimpleNamespace(model_dump=lambda **kwargs: {}, **equipment),
        train=SimpleNamespace(model_dump=lambda **kwargs: {}, content_id="t"),
        init=SimpleNamespace(model_dump=lambda **kwargs: {}, content_id="i"),
    )
    detail = {
        "①": {"rel_diff": 0},
        "②": {"max_rel_diff": 0},
        "③": {"early_window": {"ok": True}, "recount": {"ok": True}},
        "④": {"ok": True},
        "⑤a": {"problems": []},
        "⑤b": _probe(),
    }
    expected = {k: "pass" for k in detail}
    expected.update({"⑥": "report", "⑦": "pass", "⑧": "pass"})
    report = dict(
        checks=expected,
        measures=detail,
        inputs=dict(train="t", init="i"),
        equipment=equipment,
        params_digest="8511b40da3440d3d04ff52f3621d1eaca802bf3edbfa62eeb52a16f5e967161f",
    )
    measures = {"cpt.preflight": {"detail": detail, "checks": expected}, "cpt.plan": {}}

    def write_artifact():
        for name, value in [("report", report), ("measures", measures), ("plan", {})]:
            (tmp_path / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")

    write_artifact()
    assert preflight.recompute_problems(tmp_path, params) == []
    # 허용 2(§15.43 (가)) 넘음
    detail["⑤b"]["train_path"]["by_part"]["domain_watch"]["flips_big_gap"] = 3
    write_artifact()
    problems = preflight.recompute_problems(tmp_path, params)
    assert any("⑤b" in problem for problem in problems), problems


def test_disabled_rule_is_detected(monkeypatch):
    """평가 평균 차 규칙을 우회하면 같은 계약 단언이 실패한다."""
    judge = preflight.judge

    def ignore_average(detail):
        row = detail["⑤b"]
        return judge({**detail, "⑤b": {**row, "avg_diff_pp": 0.0}})

    monkeypatch.setattr(preflight, "judge", ignore_average)
    with pytest.raises(AssertionError, match="pass.*fail"):
        test_two_verdicts(monkeypatch, "eval_avg", "fail")
