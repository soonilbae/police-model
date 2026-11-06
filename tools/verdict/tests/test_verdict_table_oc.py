# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력 증거
"""판정 순서 table-1(VD-08)·작동특성(VD-07) 단위 시험 — 음성 대조 포함(docs/tools/verdict.md §3·§6·§8).

작동특성 시험은 효과 0 오경보를 묶음 상관 0·과제 독립 칸에서 1 − 0.975^K 의 몬테카를로 3 표준오차 안으로 재현한다(K = 2·3·4).
"""

from __future__ import annotations

import itertools

import numpy as np
import pytest
from pmodel_verdict import oc as O
from pmodel_verdict import recheck as R
from pmodel_verdict import stats as S
from pmodel_verdict import table as T

# ───────────────────────── VD-08 판정은 정확히 하나 ─────────────────────────


def _measures(vfail, sdis, hi_below, trend_pos, task_neg, low_pos, bpb):
    thr = 0.03
    return {
        "validity_failed": vfail,
        "seed_disagree": sdis,
        "last_ci_high": 0.01 if hi_below else 0.08,
        "last_ci_low": 0.02 if low_pos else -0.02,
        "stop_threshold": thr,
        "trend_positive": trend_pos,
        "task_ci_high_min": -0.01 if task_neg else 0.05,
        "bpb_improves": bpb,
    }


def test_vd08_exactly_one_cell_over_the_full_atom_grid():
    seen = set()
    for combo in itertools.product([False, True], repeat=7):
        m = _measures(*combo)
        cells = T.decide_cells(m)
        assert sum(bool(cells[n]) for n in T.CELL_NAMES) == 1, combo
        d = T.decide(m)
        seen.add(d["cell"])
    assert seen == set(T.CELL_NAMES)  # 모든 칸이 어떤 격자에서는 선택됨(죽은 칸 없음)


def test_vd08_order_matches_the_sentence_chain_second_implementation():
    """판정 함수 둘(불 대수 칸 / 문장 순서 if 사슬 — recheck.py)이 격자 전수에서 같은 답."""
    for combo in itertools.product([False, True], repeat=7):
        m = _measures(*combo)
        for worse_mode in ("worsened", "indeterminate"):
            a = T.decide(m, worse_mode=worse_mode)
            b = R.decide_by_sentences(
                validity_failed=m["validity_failed"], seed_disagree=m["seed_disagree"], last_hi=m["last_ci_high"], last_lo=m["last_ci_low"],
                threshold=m["stop_threshold"], trend_pos=m["trend_positive"], task_hi_min=m["task_ci_high_min"], bpb_improves=m["bpb_improves"], worse_as=worse_mode,
            )  # fmt: skip
            assert (a["outcome"], a["cell"]) == b, (combo, worse_mode)


def test_vd08_random_100k_measures_have_exactly_one_decision():
    rng = np.random.default_rng(8)
    n = 100_000
    hi = rng.normal(0.02, 0.04, n)
    m = {
        "validity_failed": rng.random(n) < 0.2,
        "seed_disagree": rng.random(n) < 0.2,
        "last_ci_high": hi,
        "last_ci_low": hi - rng.uniform(0, 0.08, n),
        "stop_threshold": 0.03,
        "trend_positive": rng.random(n) < 0.5,
        "task_ci_high_min": rng.normal(0.0, 0.03, n),
        "bpb_improves": rng.random(n) < 0.5,
    }
    cell, out = T.decide_index(m)  # 칸이 정확히 하나가 아니면 ValueError
    assert cell.shape == (n,) and set(np.unique(out)) <= {0, 1, 2, 3}
    counts = np.bincount(cell, minlength=len(T.CELL_NAMES))
    assert (counts > 0).all()  # 무작위 측정값에서 모든 칸이 나옴


def _cells_without_exclusion(a, drop: str):
    """음성 대조 대역: 표의 한 칸에서 앞 칸의 배제를 하나 지운 판."""
    lg, ln = np.logical_and, np.logical_not
    v, s, low, w, g = a["V"], a["S"], a["L"], a["W"], a["G"]
    nv, ns, nl, nw = ln(v), ln(s), ln(low), ln(w)
    cells = T.cells_from_atoms(a)
    if drop == "worse_not_stop":  # 악화 칸에서 「중단이 아님」 배제를 지움
        cells["worse"] = lg(lg(nv, ns), w)
    elif drop == "go_not_worse":
        cells["go"] = lg(lg(lg(nv, ns), nl), g)
    elif drop == "indet_not_go":
        cells["indeterminate"] = lg(lg(lg(nv, ns), nl), nw)
    return cells


@pytest.mark.parametrize("drop", ["worse_not_stop", "go_not_worse", "indet_not_go"])
def test_vd08_negative_removing_one_exclusion_creates_double_decisions(drop):
    """음성 대조: 순서 배제 하나를 지우면 두 판정이 함께 나오는 칸이 생기고, 같은 「정확히 하나」 검사가 잡는다."""
    bad = 0
    for combo in itertools.product([False, True], repeat=5):
        a = {k: np.asarray(v) for k, v in zip("VSLWG", combo, strict=True)}
        cells = _cells_without_exclusion(a, drop)
        if sum(bool(cells[n]) for n in T.CELL_NAMES) != 1:
            bad += 1
    assert bad > 0
    print(f"{drop}: 정확히 하나가 아닌 격자 {bad}/32")


def test_trend_rules():
    assert (
        bool(T.trend_positive("ci_slope_positive", slope=0.5, slope_ci_low=-0.1, last_step=1))
        is False
    )
    assert (
        bool(T.trend_positive("ci_slope_positive", slope=0.5, slope_ci_low=0.1, last_step=-1))
        is True
    )
    assert (
        bool(T.trend_positive("point_slope_positive", slope=0.5, slope_ci_low=-0.1, last_step=-1))
        is True
    )
    assert (
        bool(T.trend_positive("last_step_positive", slope=0.5, slope_ci_low=0.1, last_step=-0.01))
        is False
    )
    with pytest.raises(ValueError, match="trend_rule"):
        T.trend_positive("x", slope=0, slope_ci_low=0, last_step=0)


# ───────────────────────── VD-07 작동특성 ─────────────────────────


def _setup(k: int, n: int = 1000, *, worse="worsened") -> O.Setup:
    shapes = tuple(O.TaskShape.from_sizes(f"t{i}", [1] * n) for i in range(k))
    return O.Setup(shapes, "equal", worse, 0.03, (0.25, 0.5, 0.75, 1.0), ("ci_slope_positive",))


def _false_worse(k: int, reps: int, seed: int = 1) -> tuple[float, float]:
    sim = O.simulate_cell(S.make_rng(seed), _setup(k), O.Cell(0.0, 0.0, 0.0), [0.0] * k, reps)
    p = sim["worse_rule"] / reps
    return p, (p * (1 - p) / reps) ** 0.5


def test_vd07_analytic_values():
    assert [round(O.false_worse_analytic(k) * 100, 2) for k in (2, 3, 4)] == [4.94, 7.31, 9.63]


@pytest.mark.parametrize("k", [2, 3, 4])
def test_vd07_simulated_false_worse_within_3_mcse_of_analytic(k):
    p, mcse = _false_worse(k, 100_000, seed=k)
    assert abs(p - O.false_worse_analytic(k)) <= 3 * mcse, (k, p, mcse)
    print(f"K={k}: 시뮬레이션 {p:.4%} · 해석 {O.false_worse_analytic(k):.4%} · MCSE {mcse:.4%}")


def test_vd07_negative_one_sided_5pct_rule_leaves_the_band(monkeypatch):
    """음성 대조: 「악화」를 단측 5%(z = 1.645)로 둔 대역은 오경보가 해석 값에서 3 표준오차 넘게 벗어나 시험이 잡는다."""
    monkeypatch.setattr(O, "Z", 1.6448536269514722)
    p, mcse = _false_worse(3, 100_000, seed=3)
    assert abs(p - O.false_worse_analytic(3)) > 3 * mcse
    print(f"단측 5% 대역: K=3 오경보 {p:.4%} (해석 {O.false_worse_analytic(3):.4%})")


def test_vd07_audit_demotion_is_exact_binomial_tail():
    rows = O.audit_table(100, 0.10)
    got = [(r["true_rate"], round(r["prob"], 3)) for r in rows]
    assert got == [
        (0.03, 0.0),
        (0.05, 0.011),
        (0.07, 0.091),
        (0.10, 0.417),
        (0.12, 0.666),
        (0.15, 0.901),
        (0.20, 0.994),
    ]
    assert all(r["demote_from_errors"] == 11 for r in rows)  # 관측 오류율 > 0.10 = 11건 이상
    # 닫힌 식 — 합이 확률 분포라는 대조(독립 구현: recheck)
    for r in rows:
        assert abs(r["prob"] - R._tail(100, 0.10, r["true_rate"])) < 1e-12


def test_vd07_false_go_below_2_5_percent_and_negative():
    sim = O.simulate_cell(S.make_rng(9), _setup(3), O.Cell(0, 0, 0), [0.0] * 3, 100_000)
    p_go = sim["counts"]["ci_slope_positive"][T.OUTCOMES.index("go")] / 100_000
    mcse = (p_go * (1 - p_go) / 100_000) ** 0.5
    assert p_go <= 0.025 + 3 * mcse, p_go


def test_vd07_negative_union_instead_of_intersection_exceeds_bound(monkeypatch):
    """음성 대조: GO 를 「조건 하나만 충족」(합집합 — iut-1 위반)으로 둔 대역은 거짓 GO 가 2.5% 를 크게 넘어 시험이 잡는다."""
    orig = T.atoms

    def broken(m):
        a = orig(m)
        a["G"] = np.logical_or(
            np.asarray(m["last_ci_low"]) > 0, np.asarray(m["bpb_improves"], dtype=bool)
        )
        return a

    monkeypatch.setattr(T, "atoms", broken)
    sim = O.simulate_cell(S.make_rng(9), _setup(3), O.Cell(0, 0, 0), [0.0] * 3, 20_000)
    p_go = sim["counts"]["ci_slope_positive"][T.OUTCOMES.index("go")] / 20_000
    mcse = (p_go * (1 - p_go) / 20_000) ** 0.5
    assert p_go > 0.025 + 3 * mcse
    print(f"합집합 대역의 거짓 GO {p_go:.4%} > 2.5% + 3 MCSE")


def test_oc_clustered_groups_do_not_break_the_null_rate_and_real_cb1_agrees():
    """묶음이 큰 실제 구조(크기 1~5 섞임)에서도 효과 0 오경보가 해석 값 가까이, 실제 cb-1 과 빠른 길이 같은 판정."""
    rnd = np.random.default_rng(2)
    sizes = {f"t{i}": [int(x) for x in rnd.choice([1, 1, 1, 2, 3, 5], size=400)] for i in range(3)}
    res = O.run_oc(
        sizes, weight_mode="equal", worse_mode="worsened", stop_threshold_pp=3, min_cpt_gain_pp=5, checkpoints=(0.25, 0.5, 0.75, 1.0), audit_n=100,
        audit_max_rate=0.10, n_boot=2000, seed_context="x", trend_rule="ci_slope_positive", reps_null=10_000, reps_other=2_000, real_reps=6, cells=[O.Cell(0, 0, 0)],
    )  # fmt: skip
    sim3 = res["false_worse"]["sim"]["3"]
    assert abs(sim3 - O.false_worse_analytic(3)) < 0.015
    assert res["fastpath_agreement"]["reps"] == 6 and res["fastpath_agreement"]["rate"] >= 0.8
    assert res["reps"] == {"null": 10_000, "other": 2_000}
    names = {r["name"] for r in res["scenarios"]}
    assert names == {
        "null",
        "small_uniform",
        "near_threshold",
        "expected",
        "one_task_negative",
        "two_tasks_negative",
    }
    for row in res["scenarios"]:
        assert (
            row["probs"] == row["probs_by_trend_rule"]["ci_slope_positive"]
        )  # 설정한 규칙의 칸 = 셋 중 그 규칙
        assert set(row["probs_by_trend_rule"]) == {
            "ci_slope_positive",
            "point_slope_positive",
            "last_step_positive",
        }
        for rule, pr in row["probs_by_trend_rule"].items():
            assert sum(pr.values()) == pytest.approx(1.0, abs=1e-12), (row["name"], rule)
    assert R.oc_problems({**res, "versions": {}, "inputs": []}) == []


def test_oc_scenario_probabilities_move_in_the_expected_direction():
    shapes = _setup(3).shapes
    base = _setup(3)
    out = {}
    for name, eff in (
        ("null", [0, 0, 0]),
        ("expected", [0.05] * 3),
        ("one_neg", [-0.05, 0.05, 0.05]),
    ):
        sim = O.simulate_cell(S.make_rng(4), base, O.Cell(0, 0, 0), eff, 8000)
        out[name] = dict(zip(T.OUTCOMES, sim["counts"]["ci_slope_positive"], strict=True))
    assert out["expected"]["go"] > 0.9 * 8000  # 기대 효과면 거의 GO
    assert out["one_neg"]["worse"] > out["null"]["worse"] * 5  # 한 과제만 음수면 악화가 훨씬 잦음
    assert shapes[0].n_items == 1000


def test_oc_oc_json_postcheck_negative_tampered_closed_form():
    """음성 대조: oc.json 의 감사 강등 값이나 해석 오경보 값을 고치면 닫힌 식 재셈이 잡는다."""
    res = O.run_oc(
        {"a": [1] * 100, "b": [1] * 100, "c": [1] * 100}, weight_mode="equal", worse_mode="worsened", stop_threshold_pp=3, min_cpt_gain_pp=5,
        checkpoints=(0.25, 0.5, 0.75, 1.0), audit_n=100, audit_max_rate=0.10, n_boot=100, seed_context="y", trend_rule="ci_slope_positive", reps_null=2000, reps_other=500, real_reps=0,
        cells=[O.Cell(0, 0, 0)],
    )  # fmt: skip
    doc = {**res, "versions": {}, "inputs": []}
    assert R.oc_problems(doc) == []
    bad = {
        **doc,
        "audit_demotion": [{**doc["audit_demotion"][0], "prob": 0.5}, *doc["audit_demotion"][1:]],
    }
    assert any("감사 강등" in p for p in R.oc_problems(bad))
    bad2 = {**doc, "false_worse": {**doc["false_worse"], "analytic": {"3": 0.05}}}
    assert any("false_worse.analytic" in p for p in R.oc_problems(bad2))
