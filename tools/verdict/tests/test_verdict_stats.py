# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 음성 대조 출력 증거
"""통계 정본(stats.py) 단위 시험 — 수용 시험 VD-01·02·03·04·05·06·14 와 v1 golden·음성 대조(docs/tools/verdict.md §8·§9).

음성 대조 = 일부러 틀린 대역(v1 색인 규칙·반 확률 항 없는 검정·함수 안 반올림·round 배분·정규 근사)을 같은 시험에 넣어 **잡히는지** 본다.
"""

from __future__ import annotations

import math
import random
from fractions import Fraction

import pytest
import verdict_fx as FX
from pmodel_verdict import stats as S

# ───────────────────────── VD-01 ci-1 대칭 ─────────────────────────


def _v1_interval(vals):
    """v1 `s12_reinforce/run.py:808-809` 의 색인(복사): 하한 int(0.025B) − 1, 상한 int(0.975B)."""
    s = sorted(vals)
    n = len(s)
    return s[max(0, int(0.025 * n) - 1)], s[min(n - 1, int(0.975 * n))]


def _eval_v2_interval(vals):
    """v2 eval `scoring.py` `bootstrap_ci` 색인(복사): int(0.025(n−1))·int(round(0.975(n−1)))."""
    s = sorted(vals)
    n = len(s)
    return s[int(0.025 * (n - 1))], s[int(round(0.975 * (n - 1)))]


@pytest.mark.parametrize("b", [999, 10_000])
def test_vd01_ci1_symmetric_under_sign_flip(b):
    rnd = random.Random(b)
    vals = [rnd.gauss(0.02, 0.05) for _ in range(b)]
    lo, hi = S.ci_bounds(vals)
    nlo, nhi = S.ci_bounds([-v for v in vals])
    assert (nlo, nhi) == (-hi, -lo)
    k = S.ci_k(b)
    assert k == (250 if b == 10_000 else 25)
    s = sorted(vals)
    assert lo == s[k - 1] and hi == s[b - k]  # 양 꼬리 수가 같다


@pytest.mark.parametrize(("b", "rule"), [(999, _v1_interval), (10_000, _eval_v2_interval)])
def test_vd01_negative_old_index_rules_are_asymmetric(b, rule):
    """음성 대조: v1 색인(B = 999)·v2 eval 색인(B = 10,000)은 부호를 뒤집으면 구간이 (−상한, −하한) 이 아니다 → 이 시험이 잡는다."""
    rnd = random.Random(1)
    vals = [rnd.gauss(0.0, 1.0) for _ in range(b)]
    lo, hi = rule(vals)
    nlo, nhi = rule([-v for v in vals])
    assert (nlo, nhi) != (-hi, -lo)
    print(f"B={b}: 옛 색인은 대칭이 깨짐 — ({nlo:.5f}, {nhi:.5f}) ≠ ({-hi:.5f}, {-lo:.5f})")


def test_ci_bounds_rejects_too_few_replicates():
    with pytest.raises(ValueError, match="너무 작"):
        S.ci_bounds([0.0] * 38)


# ───────────────────────── VD-02 묶음이 구간을 넓힘 ─────────────────────────


def _strata(struct, scores, *, singleton=False):
    items = {}
    for r in scores["gate"]:
        it = items.setdefault(
            r["item_id"], {"task": r["task"], "group": r["group_id"], "y0": None, "y1": []}
        )
        if r["model_role"] == "B0":
            it["y0"] = r["correct"]
        else:
            it["y1"].append(r["correct"])
    rows = [
        (it["task"], iid if singleton else it["group"], [sum(it["y1"]) - 2 * it["y0"]])
        for iid, it in sorted(items.items())
    ]
    return S.build_strata(rows, FX.TASKS, 2)


def test_vd02_cluster_interval_wider_than_item_interval_under_group_correlation():
    st = FX.structure(300, group_sizes=(6, 8, 10))
    sc = FX.make_scores(st, effect=0.0, group_sd=0.4, seed=5)
    wide = S.cb1(_strata(st, sc), 1000, S.make_rng(1))
    narrow = S.cb1(_strata(st, sc, singleton=True), 1000, S.make_rng(1))
    w_cl = wide.ci_combined[1] - wide.ci_combined[0]
    w_it = narrow.ci_combined[1] - narrow.ci_combined[0]
    assert w_cl > 1.2 * w_it, (w_cl, w_it)


def test_vd02_negative_ignoring_groups_gives_narrow_interval():
    """음성 대조: 묶음을 무시(문항마다 한 묶음)하면 구간이 좁아진다 — 위 시험이 같은 부등식으로 이 대역을 잡는다."""
    st = FX.structure(300, group_sizes=(6, 8, 10))
    sc = FX.make_scores(st, effect=0.0, group_sd=0.4, seed=5)
    ignore = S.cb1(_strata(st, sc, singleton=True), 1000, S.make_rng(1))
    real = S.cb1(_strata(st, sc), 1000, S.make_rng(1))
    assert (ignore.ci_combined[1] - ignore.ci_combined[0]) < 0.9 * (
        real.ci_combined[1] - real.ci_combined[0]
    )


def test_cb1_cross_task_group_is_counted_and_drawn_once():
    rows = []
    for t in FX.TASKS:
        for i in range(20):
            rows.append((t, f"{t}-{i // 2}", [(i % 3) - 1]))
    rows.append(("polqa", "shared", [1]))
    rows.append(("statute_article", "shared", [-1]))
    st = S.build_strata(rows, FX.TASKS, 1)
    res = S.cb1(st, 200, S.make_rng(3))
    assert res.cross_task_groups == 1
    assert res.items_by_task["polqa"] == 21 and res.items_by_task["statute_article"] == 21
    assert res.groups_by_task["polqa"] == 11  # 자기 묶음 10 + 걸친 묶음 1


def test_cb1_point_estimates_are_exact_ratios():
    rows = [
        ("a", "g1", [3]),
        ("a", "g1", [-1]),
        ("a", "g2", [2]),
        ("b", "h1", [-2]),
        ("b", "h2", [1]),
    ]
    st = S.build_strata(rows, ["a", "b"], 2)
    pt = S.point_deltas(st)
    assert pt["a"] == [(3 - 1 + 2) / (2 * 3)]
    assert pt["b"] == [(-2 + 1) / (2 * 2)]


# ───────────────────────── VD-03 시드 ─────────────────────────


def test_vd03_seed_depends_on_prereg_id_test_id_and_comparison():
    a = S.derive_seed("merkle:sha256:aa", "gate_once", "cb-1/gate")
    assert a == S.derive_seed("merkle:sha256:aa", "gate_once", "cb-1/gate")
    assert a != S.derive_seed("merkle:sha256:ab", "gate_once", "cb-1/gate")
    assert a != S.derive_seed("merkle:sha256:aa", "tune", "cb-1/gate")
    assert a != S.derive_seed("merkle:sha256:aa", "gate_once", "cb-1/trend")
    assert 0 <= a < 2**64


def test_vd03_same_seed_same_replicates():
    st = FX.structure(80)
    sc = FX.make_scores(st, effect=0.05)
    a = S.cb1(_strata(st, sc), 300, S.make_rng(S.derive_seed("p", "t", "c")))
    b = S.cb1(_strata(st, sc), 300, S.make_rng(S.derive_seed("p", "t", "c")))
    assert a.ci_combined == b.ci_combined and list(a.reps_combined) == list(b.reps_combined)
    c = S.cb1(_strata(st, sc), 300, S.make_rng(S.derive_seed("p2", "t", "c")))
    assert list(c.reps_combined) != list(a.reps_combined)


# ───────────────────────── VD-04 mn-1 ─────────────────────────


@pytest.mark.parametrize(
    ("b", "c", "want"),
    [(2, 8, 0.06543), (5, 5, 1.0), (0, 6, 0.015625), (10, 25, 0.01133)],
)
def test_vd04_mcnemar_midp_values(b, c, want):
    assert S.mcnemar_midp(b, c) == pytest.approx(want, abs=5e-6)
    assert S.mcnemar_midp(c, b) == S.mcnemar_midp(b, c)  # b·c 를 바꿔도 같음


def test_vd04_n_zero_is_one_and_exact_fraction():
    assert S.mcnemar_midp(0, 0) == 1.0
    assert S.mcnemar_midp_exact(0, 6) == Fraction(1, 64)
    assert S.mcnemar_midp_exact(2, 8) == Fraction(2 * (1 + 10 + 45) - 45, 1024)


def test_vd04_negative_exact_test_without_half_term_differs():
    """음성 대조: 반 확률 항을 뺀 정확 검정(보수적)은 값이 다르다 — 이 시험의 기댓값이 잡는다."""

    def exact_two_sided(b, c):
        n, m = b + c, min(b, c)
        return min(1.0, 2 * sum(math.comb(n, x) for x in range(m + 1)) / 2**n)

    assert exact_two_sided(2, 8) == pytest.approx(0.109375)
    assert exact_two_sided(2, 8) != pytest.approx(0.06543, abs=5e-6)


# ───────────────────────── VD-05 wl-1 ─────────────────────────


@pytest.mark.parametrize(
    ("k", "lo", "hi"),
    [(0, 0.0, 3.7), (3, 1.0, 8.5), (5, 2.2, 11.2), (10, 5.5, 17.4), (15, 9.3, 23.3)],
)
def test_vd05_wilson_n100(k, lo, hi):
    est, a, b = S.wilson(k, 100)
    assert est == k / 100
    assert round(a * 100, 1) == lo and round(b * 100, 1) == hi


def test_vd05_wilson_n_zero():
    assert S.wilson(0, 0) == (None, 0.0, 1.0)


def _v1_wilson(k, n, z=1.96):
    """v1 `_s03lib/shards.py:917-932` 의 복사(반올림 4자리 포함) — golden."""
    if n <= 0:
        return (0.0, 0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (round(p, 4), round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


@pytest.mark.parametrize(
    ("k", "n"), [(0, 100), (3, 100), (71, 100), (5, 17), (17, 17), (240, 300), (1, 1000)]
)
def test_vd05_wilson_matches_v1_golden_after_rounding(k, n):
    est, lo, hi = S.wilson(k, n)
    g = _v1_wilson(k, n)
    # z 정밀값(1.959964) 대 v1 의 1.96 — 4자리 반올림 값이 1e-3 안에서 같고, 고친 점(반올림 없음)은 아래 시험이 확인
    assert round(est, 4) == g[0]
    assert abs(lo - g[1]) < 1e-3 and abs(hi - g[2]) < 1e-3


def test_vd05_negative_rounded_wilson_is_caught_by_unrounded_check():
    """음성 대조: 함수 안에서 4자리 반올림하는 대역은 반올림 전 값 비교에서 잡힌다."""
    _, lo, _ = S.wilson(71, 100)
    assert lo != round(lo, 4)  # 정본은 반올림하지 않음
    assert _v1_wilson(71, 100)[1] == round(lo, 4) or abs(_v1_wilson(71, 100)[1] - lo) < 1e-3
    assert _v1_wilson(71, 100)[1] != lo


# ───────────────────────── VD-06 lr-1 ─────────────────────────


def test_vd06_largest_remainder_sums_to_n_and_respects_capacity():
    groups = {f"s{i:02d}": list(range(100)) for i in range(11)}
    q = S.largest_remainder(groups, 34, 1100)
    assert sum(q.values()) == 34
    assert all(v <= 100 for v in q.values())
    tiny = {"a": [1], "b": [1, 2], "c": list(range(50))}
    q2 = S.largest_remainder(tiny, 40, 53)
    assert sum(q2.values()) == 40 and q2["a"] <= 1 and q2["b"] <= 2


def test_vd06_ties_break_by_stratum_name_and_match_v1_docstring_case():
    groups = {"b": list(range(10)), "a": list(range(10)), "c": list(range(10))}
    q = S.largest_remainder(groups, 4, 30)  # 4/3 씩 → 내림 1·1·1, 남은 1 은 이름이 앞선 a
    assert q == {"a": 2, "b": 1, "c": 1}
    kmmlu = {"x": list(range(200)), "y": list(range(800))}
    assert S.largest_remainder(kmmlu, 500, 1000) == {
        "x": 100,
        "y": 400,
    }  # 비례 배분(v1 docstring 의 2층 사례와 같은 모양)


def test_vd06_negative_per_stratum_round_misses_n():
    """음성 대조: 층마다 round() 하면 11층 사례에서 합이 n 이 아니다(v1 실측: 1 모자람)."""
    groups = {f"s{i:02d}": list(range(100)) for i in range(11)}
    n, total = 34, 1100
    rounded = {g: round(n * len(ids) / total) for g, ids in groups.items()}
    assert sum(rounded.values()) != n
    assert sum(S.largest_remainder(groups, n, total).values()) == n


def test_vd06_stratified_pick_is_hash_ordered_and_stable_when_items_added():
    groups = {"x": [f"x{i}" for i in range(50)], "y": [f"y{i}" for i in range(50)]}
    a = S.stratified_pick(groups, 20, 7)
    assert sum(len(v) for v in a.values()) == 20 and a == S.stratified_pick(groups, 20, 7)
    assert a != S.stratified_pick(groups, 20, 8)
    bigger = {"x": [*groups["x"], "x-new"], "y": groups["y"]}
    b = S.stratified_pick(bigger, 20, 7)
    assert (
        len(set(a["x"]) & set(b["x"])) >= len(a["x"]) - 1
    )  # 문항이 더해져도 이미 뽑힌 것이 덜 흔들림


# ───────────────────────── VD-14 jb-1 ─────────────────────────


@pytest.mark.parametrize(("k", "lo", "hi"), [(5, 1.93, 10.61), (10, 5.26, 17.01)])
def test_vd14_jeffreys_n100(k, lo, hi):
    a, b = S.jeffreys(k, 100)
    assert round(a * 100, 2) == pytest.approx(lo, abs=0.01) and round(b * 100, 2) == pytest.approx(
        hi, abs=0.01
    )


def test_vd14_quantile_is_monotone_and_n_zero():
    xs = [i / 20 for i in range(1, 20)]
    qs = [S.beta_ppf(q, 5.5, 95.5) for q in xs]
    assert qs == sorted(qs)
    assert S.jeffreys(0, 0) == (0.0, 1.0)
    for q in (0.025, 0.5, 0.975):
        assert S.beta_cdf(S.beta_ppf(q, 3.5, 20.5), 3.5, 20.5) == pytest.approx(q, abs=1e-12)


def test_vd14_negative_normal_approximation_differs():
    """음성 대조: 정규 근사(Wald)는 소표본에서 Jeffreys 와 값이 다르다 — 기댓값이 잡는다."""
    k, n = 5, 100
    p = k / n
    wald = (p - 1.96 * math.sqrt(p * (1 - p) / n), p + 1.96 * math.sqrt(p * (1 - p) / n))
    a, b = S.jeffreys(k, n)
    assert abs(wald[0] - a) > 0.005


def test_iut_and_worse_helpers():
    assert S.iut_go([True, True]) is True and S.iut_go([True, False]) is False
    assert (
        S.worse_any({"a": 0.01, "b": -0.001}) is True
        and S.worse_any({"a": 0.0, "b": 0.02}) is False
    )
