# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(S·T·J·O·P)·계약 오류 이름(TextInInput)·판정 표의 원자 이름
"""작동특성(docs/tools/verdict.md §3) — 판정식이 가짜 경보·거짓 GO·거짓 중단을 얼마나 내는지 숫자로.

- **닫힌 식이 정본인 것**: 「악화」 해석 오경보 1 − 0.975^K, 감사 강등 확률 = 정확 이항 꼬리(정수·분수) — 시뮬레이션이 아니다.
- **시뮬레이션**: 문항 정오를 묶음 임의효과·기준 정답률·B0 따라가기 확률 λ·시드 사이 일치·훈련 실행 잡음으로 만들고(가정 격자 전부 기록),
  **묶음 강건 표준오차**(같은 층·같은 비율 꼴)로 구간을 내는 빠른 길로 돌린다. 무작위 소수 반복은 실제 `cb-1` 로 돌려 두 길의 판정 일치율을 적는다.
- **판정 함수는 judge 와 같은 코드**(`table.py` — `table-1`).

모형(한 문항 = (B0 정오 y0, B1 시드 a·b 정오 ya·yb) 여덟 꼴 중 하나):
  y0 ~ Bernoulli(p0) · 시드마다 λ 확률로 y0 를 그대로 따르고, 아니면 Bernoulli(p1) 로 새로 뽑음(시드끼리는 독립).
  효과 e = 시나리오 효과 δ_t + 훈련 실행 잡음 o(과제 사이 양의 상관 r_task — B1 하나를 모든 과제가 공유) + 묶음 효과 a·(±1)(묶음마다 부호 하나 — 묶음 안 상관 ρ),
  p1 = p0 + e ÷ (1 − λ) 로 두어 문항 평균 차이가 정확히 e.
추세(학습 곡선 개발 평가 지점)는 같은 모형의 점근 정규 근사 — 지점별 차이의 다변량 정규에서 기울기·구간·마지막 두 지점 차를 냄(근사임을 표에 적음).
BPB 부호 일치는 정확도 이득의 표준화 값 z 와 상관 r_bpb 인 가우스 한 변수의 부호로 모형화(근사 — 표에 적음).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from . import stats as S
from . import table as T

AUDIT_TRUE_RATES = (0.03, 0.05, 0.07, 0.10, 0.12, 0.15, 0.20)
ANALYTIC_KS = (2, 3, 4)
#: 가정 격자(도구 상수 — config 에 두지 않음). 기록에 전부 적힘.
GRID = {
    "rho": (0.0, 0.05, 0.15),  # 묶음 안 문항 차이의 급내상관
    "lam": (0.0, 0.6),  # 시드가 B0 를 그대로 따르는 확률(B0·B1 정오의 짝 상관)
    "sigma_run": (0.0, 0.01),  # 훈련 실행 잡음 표준편차(정확도 비율) — 구간이 모르는 변동
}
P0 = 0.5
R_TASK = 0.5  # 과제 사이 실행 잡음 상관(B1 공유)
R_BPB = 0.7  # BPB 부호와 정확도 이득 z 의 상관 가정
DEV_ITEMS_PER_TASK = (
    1000  # 학습 곡선 개발 평가 문항 수(과제마다) 가정 — 묶음 구조는 판정 몫과 같다고 둠
)
REPS_NULL_MIN = 100_000
REPS_OTHER_MIN = 20_000
REAL_REPS = 200
CHUNK = 2000
Z = S.Z975

_Y0 = (0, 0, 0, 0, 1, 1, 1, 1)
_YA = (0, 0, 1, 1, 0, 0, 1, 1)
_YB = (0, 1, 0, 1, 0, 1, 0, 1)


def _np() -> Any:
    import numpy as np  # noqa: PLC0415

    return np


# ══════════════════════════ 닫힌 식 ══════════════════════════


def false_worse_analytic(k: int) -> float:
    """모든 과제 효과 0, 과제 독립, 단측 2.5% 씩 — 1 − 0.975^K."""
    return 1 - 0.975**k


def audit_demotion(n: int, max_rate: float, true_rate: float) -> tuple[int, float]:
    """(강등되는 최소 오류 수, 강등 확률) — 관측 오류율 > max_rate ⇔ 오류 수 > max_rate·n. 정확 이항 꼬리(분수)."""
    thr = Fraction(str(max_rate)) * n
    kmin = int(thr // 1) + 1  # 오류 수 > thr 인 최소 정수
    r = Fraction(str(true_rate))
    prob = sum(Fraction(math.comb(n, x)) * r**x * (1 - r) ** (n - x) for x in range(kmin, n + 1))
    return kmin, float(prob)


def audit_table(n: int, max_rate: float) -> list[dict[str, Any]]:
    out = []
    for r in AUDIT_TRUE_RATES:
        kmin, p = audit_demotion(n, max_rate, r)
        out.append(
            {"true_rate": r, "prob": p, "demote_from_errors": kmin, "n": n, "max_rate": max_rate}
        )
    return out


# ══════════════════════════ 모형 ══════════════════════════


def type_probs(p0: float, p1: Any, lam: float) -> Any:
    """p1 (...,) → (..., 8) 문항 꼴 확률."""
    np = _np()
    y0 = np.array(_Y0)
    ya = np.array(_YA)
    yb = np.array(_YB)
    p1 = np.asarray(p1, dtype=float)[..., None]
    py0 = np.where(y0 == 1, p0, 1 - p0)
    qa = lam * y0 + (1 - lam) * p1
    pa = np.where(ya == 1, qa, 1 - qa)
    pb = np.where(yb == 1, qa, 1 - qa)
    return py0 * pa * pb


def value_vectors() -> dict[str, Any]:
    np = _np()
    y0, ya, yb = np.array(_Y0), np.array(_YA), np.array(_YB)
    return {"avg": (ya + yb) / 2 - y0, "a": (ya - y0).astype(float), "b": (yb - y0).astype(float)}


def item_variance_null(p0: float, lam: float) -> float:
    """효과 0 일 때 문항 하나의 시드 평균 차이 d 의 분산(묶음 효과 크기를 ρ 에서 거꾸로 셈하는 재료)."""
    pr = type_probs(p0, p0, lam)
    v = value_vectors()["avg"]
    mean = float((pr * v).sum())
    return float((pr * v * v).sum() - mean * mean)


def group_effect_scale(rho: float, p0: float, lam: float) -> float:
    """묶음 효과 a: 문항 차이의 묶음 안 급내상관 ρ = a² ÷ (a² + V_d) → a = sqrt(ρ V_d ÷ (1 − ρ))."""
    if rho <= 0:
        return 0.0
    vd = item_variance_null(p0, lam)
    return math.sqrt(rho * vd / (1 - rho))


def curve_covariance(p0: float, lam: float, effects: Sequence[float], seeds: int = 2) -> Any:
    """개발 평가 문항 하나의 지점별 차이 d_j = ȳ_j − y0 의 공분산 행렬(전체 분산의 법칙 — y0 로 조건)."""
    np = _np()
    j = len(effects)
    p1 = [min(1 - 1e-9, max(1e-9, p0 + e / (1 - lam))) for e in effects]
    cov = np.zeros((j, j))
    ev = np.zeros(j)
    for y0, w in ((0, 1 - p0), (1, p0)):
        q = np.array([lam * y0 + (1 - lam) * p for p in p1])
        cond_mean = q - y0
        ev_cond_var = np.diag(q * (1 - q) / seeds)
        cov += w * ev_cond_var
        ev += w * cond_mean
        cov += w * np.outer(cond_mean, cond_mean)
    cov -= np.outer(ev, ev)
    return cov


# ══════════════════════════ 표본 → 묶음 합 ══════════════════════════


@dataclass
class TaskShape:
    """한 과제의 묶음 구조 — 크기 1 묶음은 한꺼번에 센다."""

    name: str
    n_singles: int
    multi_sizes: Any  # (G_multi,) int64, 크기 오름차순
    n_items: int
    n_groups: int
    sumsq_sizes: int  # Σ n_g² (묶음마다 문항 수 제곱)

    @classmethod
    def from_sizes(cls, name: str, sizes: Sequence[int]) -> TaskShape:
        np = _np()
        s = sorted(int(x) for x in sizes)
        singles = sum(1 for x in s if x == 1)
        multi = np.array([x for x in s if x > 1], dtype=np.int64)
        return cls(name, singles, multi, sum(s), len(s), sum(x * x for x in s))


def _sample_counts(
    rng: Any, shape: TaskShape, r: int, pv_plus: Any, pv_minus: Any, coin: bool
) -> tuple[Any, Any]:
    """(singles (R, 8), multi (R, G, 8)) 꼴별 문항 수. 묶음 효과 부호(coin)는 묶음마다 하나."""
    np = _np()
    if coin:
        nplus = rng.binomial(shape.n_singles, 0.5, size=r)
        single = rng.multinomial(nplus, pv_plus) + rng.multinomial(
            shape.n_singles - nplus, pv_minus
        )
    else:
        single = rng.multinomial(np.full(r, shape.n_singles), pv_plus)
    g = len(shape.multi_sizes)
    if g == 0:
        return single, np.zeros((r, 0, 8), dtype=np.int64)
    if coin:
        sign = rng.integers(0, 2, size=(r, g)) == 1
        pv = np.where(sign[..., None], pv_plus[:, None, :], pv_minus[:, None, :])
    else:
        pv = np.broadcast_to(pv_plus[:, None, :], (r, g, 8))
    multi = rng.multinomial(np.broadcast_to(shape.multi_sizes, (r, g)), pv)
    return single, multi


def _stats_from_counts(shape: TaskShape, single: Any, multi: Any, vec: Any) -> dict[str, Any]:
    """벡터 vec(문항 꼴별 값)에 대한 과제 통계: Δ, 묶음 강건 분산, 문항 단위 분산."""
    np = _np()
    n = shape.n_items
    s1_single = single @ vec  # (R,) — 크기 1 묶음의 합(= 문항 값 합)
    ss_single = single @ (vec * vec)
    g_sum = multi @ vec  # (R, G) 묶음마다 합
    s1 = s1_single + g_sum.sum(axis=1)
    delta = s1 / n
    ss = ss_single + (g_sum**2).sum(axis=1)
    sn = s1_single + (g_sum * shape.multi_sizes[None, :]).sum(axis=1)
    nn = shape.n_singles + float((shape.multi_sizes.astype(float) ** 2).sum())
    g = shape.n_groups
    resid = ss - 2 * delta * sn + delta**2 * nn
    var_cluster = (g / (g - 1)) * resid / (n * n) if g > 1 else np.full_like(delta, np.nan)
    item_ss = ss_single + (multi @ (vec * vec)).sum(axis=1)
    var_item = (item_ss - n * delta**2) / (n * (n - 1))
    return {
        "delta": delta,
        "var_cluster": np.maximum(var_cluster, 0.0),
        "var_item": np.maximum(var_item, 0.0),
    }


# ══════════════════════════ 한 칸(가정 × 시나리오) ══════════════════════════


@dataclass(frozen=True)
class Cell:
    rho: float
    lam: float
    sigma_run: float

    def label(self) -> str:
        return f"rho={self.rho:g},lam={self.lam:g},sigma_run={self.sigma_run:g}"

    def as_dict(self) -> dict[str, float]:
        return {
            "rho": self.rho,
            "lam": self.lam,
            "sigma_run": self.sigma_run,
            "p0": P0,
            "r_task": R_TASK,
            "r_bpb": R_BPB,
            "dev_items_per_task": DEV_ITEMS_PER_TASK,
        }


def grid_cells() -> list[Cell]:
    return [Cell(r, lam, s) for r in GRID["rho"] for lam in GRID["lam"] for s in GRID["sigma_run"]]


@dataclass(frozen=True)
class Setup:
    shapes: tuple[TaskShape, ...]  # 과제 이름 정렬
    weight_mode: str
    worse_mode: str
    stop_threshold: float
    checkpoints: tuple[float, ...]
    rules: tuple[str, ...]

    def weights(self) -> list[float]:
        k = len(self.shapes)
        if self.weight_mode == "equal":
            return [1.0 / k] * k
        tot = sum(s.n_items for s in self.shapes)
        return [s.n_items / tot for s in self.shapes]


def _interval(delta: Any, var: Any) -> tuple[Any, Any]:
    se = _np().sqrt(var)
    return delta - Z * se, delta + Z * se


def _cls(lo: Any, hi: Any) -> Any:
    np = _np()
    return np.where(lo > 0, 1, np.where(hi < 0, -1, 0))


def simulate_cell(
    rng: Any, setup: Setup, cell: Cell, effects: Sequence[float], reps: int
) -> dict[str, Any]:
    """한 가정 칸 × 한 시나리오(과제별 마지막 지점 효과 effects) — 판정 결과 개수·보조 비율. 반복은 CHUNK 단위."""
    np = _np()
    k = len(setup.shapes)
    w = setup.weights()
    vecs = value_vectors()
    a_scale = group_effect_scale(cell.rho, P0, cell.lam)
    coin = a_scale > 0
    counts = {rule: np.zeros(4, dtype=np.int64) for rule in setup.rules}
    extra = {
        "worse_rule": 0,
        "low_pos": 0,
        "high_below": 0,
        "validity": 0,
        "seed_disagree": {r: 0 for r in setup.rules},
    }
    xs = list(setup.checkpoints)
    cov_item = curve_covariance(
        P0, cell.lam, [e for e in [0.0] * len(xs)], 2
    )  # 효과 0 의 분산 구조 — 평균만 효과로 옮김(분산 효과 의존 무시)
    coef = np.array(S.slope_coefficients(xs))
    done = 0
    while done < reps:
        r = min(CHUNK, reps - done)
        done += r
        # 훈련 실행 잡음 o_{r,t}
        if cell.sigma_run > 0:
            m = rng.standard_normal(r)
            e_t = rng.standard_normal((r, k))
            off = cell.sigma_run * (math.sqrt(R_TASK) * m[:, None] + math.sqrt(1 - R_TASK) * e_t)
        else:
            off = np.zeros((r, k))
        st: dict[str, list[dict[str, Any]]] = {"avg": [], "a": [], "b": []}
        for ti, shape in enumerate(setup.shapes):
            e0 = effects[ti] + off[:, ti]
            pv_plus = type_probs(
                P0, np.clip(P0 + (e0 + a_scale) / (1 - cell.lam), 1e-9, 1 - 1e-9), cell.lam
            )
            pv_minus = type_probs(
                P0, np.clip(P0 + (e0 - a_scale) / (1 - cell.lam), 1e-9, 1 - 1e-9), cell.lam
            )
            single, multi = _sample_counts(rng, shape, r, pv_plus, pv_minus, coin)
            for name, vec in vecs.items():
                st[name].append(_stats_from_counts(shape, single, multi, vec))
        out = _decide_chunk(setup, st, w, rng, cell, effects, xs, coef, cov_item, r)
        for rule in setup.rules:
            counts[rule] += out["counts"][rule]
            extra["seed_disagree"][rule] += out["seed_disagree"][rule]
        for key in ("worse_rule", "low_pos", "high_below", "validity"):
            extra[key] += out[key]
    return {
        "reps": reps,
        "counts": {r: [int(x) for x in c] for r, c in counts.items()},
        **{k2: v for k2, v in extra.items()},
    }


def _combined(
    parts: Sequence[Mapping[str, Any]], w: Sequence[float], key: str, square: bool = False
) -> Any:
    acc = None
    for p, wt in zip(parts, w, strict=True):
        term = (wt * wt if square else wt) * p[key]
        acc = term if acc is None else acc + term
    return acc


def _decide_chunk(
    setup: Setup,
    st: Mapping[str, list[dict[str, Any]]],
    w: Sequence[float],
    rng: Any,
    cell: Cell,
    effects: Sequence[float],
    xs: Sequence[float],
    coef: Any,
    cov_item: Any,
    r: int,
) -> dict[str, Any]:
    np = _np()

    def flags(name: str) -> dict[str, Any]:
        parts = st[name]
        d = _combined(parts, w, "delta")
        var = _combined(parts, w, "var_cluster", square=True)
        lo, hi = _interval(d, var)
        task_hi = np.min(
            np.stack([_interval(p["delta"], p["var_cluster"])[1] for p in parts], axis=0), axis=0
        )
        return {"delta": d, "var": var, "lo": lo, "hi": hi, "task_hi": task_hi}

    f = {n: flags(n) for n in ("avg", "a", "b")}
    # 타당도 ⓪-a: 묶음 구간과 문항 구간의 판단 불일치(합산 또는 어느 과제든)
    valid_bad = np.zeros(r, dtype=bool)
    item_var = _combined(st["avg"], w, "var_item", square=True)
    lo_i, hi_i = _interval(f["avg"]["delta"], item_var)
    valid_bad |= _cls(f["avg"]["lo"], f["avg"]["hi"]) != _cls(lo_i, hi_i)
    for p in st["avg"]:
        lo_c, hi_c = _interval(p["delta"], p["var_cluster"])
        lo_n, hi_n = _interval(p["delta"], p["var_item"])
        valid_bad |= _cls(lo_c, hi_c) != _cls(lo_n, hi_n)

    # BPB 방향: 표준화 이득 z 와 상관 r_bpb 인 가우스의 부호
    def bpb(fl: Mapping[str, Any]) -> Any:
        z = fl["delta"] / np.sqrt(np.maximum(fl["var"], 1e-300))
        return (R_BPB * z + math.sqrt(1 - R_BPB**2) * rng.standard_normal(r)) > 0

    bpb_avg, bpb_a, bpb_b = bpb(f["avg"]), bpb(f["a"]), bpb(f["b"])
    # 추세: 지점별 차이의 다변량 정규(점근) — 평균은 효과 × 지점 비율, 분산은 모형(효과 0 기준) ÷ 문항 수 × 설계효과
    cov = np.zeros((len(xs), len(xs)))
    mean = np.zeros(len(xs))
    for ti, (shape, wt) in enumerate(zip(setup.shapes, w, strict=True)):
        mbar = shape.n_items / shape.n_groups
        de = 1 + (mbar - 1) * cell.rho
        cov += (
            wt * wt * curve_covariance(P0, cell.lam, [0.0] * len(xs), 2) * de / DEV_ITEMS_PER_TASK
        )
        mean += wt * np.array([effects[ti] * x / xs[-1] for x in xs])
    chol = np.linalg.cholesky(cov + 1e-18 * np.eye(len(xs)))
    dj = mean[None, :] + rng.standard_normal((r, len(xs))) @ chol.T
    slope = dj @ coef
    se_slope = math.sqrt(float(coef @ cov @ coef))
    slope_low = slope - Z * se_slope
    last_step = dj[:, -1] - dj[:, -2]
    out_counts, sd_counts = {}, {}
    for rule in setup.rules:
        tp = T.trend_positive(rule, slope=slope, slope_ci_low=slope_low, last_step=last_step)

        def meas(
            fl: Mapping[str, Any], bp: Any, tp: Any = tp, vb: Any = valid_bad
        ) -> dict[str, Any]:
            return {
                "validity_failed": vb,
                "seed_disagree": np.zeros(r, dtype=bool),
                "last_ci_high": fl["hi"],
                "last_ci_low": fl["lo"],
                "stop_threshold": setup.stop_threshold,
                "trend_positive": tp,
                "task_ci_high_min": fl["task_hi"],
                "bpb_improves": bp,
            }

        _, o_a = T.decide_index(meas(f["a"], bpb_a), worse_mode=setup.worse_mode)
        _, o_b = T.decide_index(meas(f["b"], bpb_b), worse_mode=setup.worse_mode)
        dis = o_a != o_b
        m = meas(f["avg"], bpb_avg)
        m["seed_disagree"] = dis
        _, o = T.decide_index(m, worse_mode=setup.worse_mode)
        out_counts[rule] = np.bincount(o, minlength=4).astype(np.int64)
        sd_counts[rule] = int(dis.sum())
    return {
        "counts": out_counts,
        "seed_disagree": sd_counts,
        "worse_rule": int((f["avg"]["task_hi"] < 0).sum()),
        "low_pos": int((f["avg"]["lo"] > 0).sum()),
        "high_below": int((f["avg"]["hi"] < setup.stop_threshold).sum()),
        "validity": int(valid_bad.sum()),
    }


# ══════════════════════════ 실제 cb-1 대조(빠른 길 일치율) ══════════════════════════


def _real_rep(
    rng: Any, setup: Setup, cell: Cell, effects: Sequence[float], n_boot: int, boot_rng: Any
) -> tuple[tuple[bool, bool, bool], tuple[bool, bool, bool]]:
    """문항 단위로 자료를 하나 만들어 같은 자료에서 (실제 cb-1 · 빠른 길) 이 낸 (악화·하한>0·상한<문턱) 를 비교용으로 돌려줌."""
    np = _np()
    a_scale = group_effect_scale(cell.rho, P0, cell.lam)
    rows, per_task_groups = [], []
    for ti, shape in enumerate(setup.shapes):
        sizes = [1] * shape.n_singles + [int(x) for x in shape.multi_sizes]
        counts_items = []
        for gi, m in enumerate(sizes):
            sign = 1.0 if (a_scale == 0 or rng.integers(0, 2) == 1) else -1.0
            e = effects[ti] + (a_scale * sign if a_scale else 0.0)
            pv = type_probs(P0, min(1 - 1e-9, max(1e-9, P0 + e / (1 - cell.lam))), cell.lam)
            types = rng.choice(8, size=m, p=pv)
            for it in types:
                num = _YA[it] + _YB[it] - 2 * _Y0[it]
                rows.append((shape.name, f"g-{shape.name}-{gi}", [int(num)]))
            counts_items.append(np.bincount(types, minlength=8))
        per_task_groups.append(np.array(counts_items))
    st = S.build_strata(rows, [s.name for s in setup.shapes], 2)
    res = S.cb1(st, n_boot, boot_rng, setup.weight_mode)
    real = (
        bool(min(hi for _, hi in res.ci.values()) < 0),
        bool(res.ci_combined[0] > 0),
        bool(res.ci_combined[1] < setup.stop_threshold),
    )
    vecs = value_vectors()["avg"]
    w = setup.weights()
    parts = []
    for shape, gc in zip(setup.shapes, per_task_groups, strict=True):
        n = shape.n_items
        gs = gc @ vecs
        delta = gs.sum() / n
        g = len(gs)
        sizes_arr = gc.sum(axis=1)
        var = (g / (g - 1)) * float(((gs - delta * sizes_arr) ** 2).sum()) / (n * n)
        parts.append({"delta": np.array([delta]), "var_cluster": np.array([var])})
    d = _combined(parts, w, "delta")
    lo, hi = _interval(d, _combined(parts, w, "var_cluster", square=True))
    task_hi = min(float(_interval(p["delta"], p["var_cluster"])[1][0]) for p in parts)
    fast = (bool(task_hi < 0), bool(lo[0] > 0), bool(hi[0] < setup.stop_threshold))
    return real, fast


# ══════════════════════════ 전체 ══════════════════════════


def _prob(count: int, reps: int) -> dict[str, float]:
    p = count / reps
    return {"p": p, "mcse": math.sqrt(max(p * (1 - p), 0.0) / reps)}


def scenarios_for(
    tasks: Sequence[str], thr_pp: float, min_gain_pp: float
) -> list[tuple[str, list[float], bool]]:
    """(이름, 과제별 마지막 지점 효과(비율), 효과 0 이 아닌가). 도구 상수 시나리오 — 옛 규칙의 ρ 환산·시스템 비교는 버림."""
    k = len(tasks)
    g = min_gain_pp / 100.0
    out = [
        ("null", [0.0] * k, False),
        ("small_uniform", [0.01] * k, True),
        ("near_threshold", [thr_pp / 100.0] * k, True),
        ("expected", [g] * k, True),
        ("one_task_negative", [-g] + [g] * (k - 1), True),
    ]
    if k >= 3:
        out.append(("two_tasks_negative", [-g, -g] + [g] * (k - 2), True))
    return out


def _shapes_k(base: Sequence[TaskShape], k: int) -> tuple[TaskShape, ...]:
    """K 과제 틀 — 실제 과제 구조를 돌려 씀(K 가 실제와 다를 때의 민감도 표용)."""
    out = []
    for i in range(k):
        src = base[i % len(base)]
        out.append(
            TaskShape(
                f"t{i}", src.n_singles, src.multi_sizes, src.n_items, src.n_groups, src.sumsq_sizes
            )
        )
    return tuple(out)


def run_oc(
    task_groups: Mapping[str, Sequence[int]],
    *,
    weight_mode: str,
    worse_mode: str,
    stop_threshold_pp: float,
    min_cpt_gain_pp: float,
    checkpoints: Sequence[float],
    audit_n: int,
    audit_max_rate: float,
    n_boot: int,
    seed_context: str,
    trend_rule: str,
    reps_null: int = REPS_NULL_MIN,
    reps_other: int = REPS_OTHER_MIN,
    real_reps: int = REAL_REPS,
    cells: Sequence[Cell] | None = None,
) -> dict[str, Any]:
    """`oc.json` 본문. 반복 수 기본값 = 도구 상수 하한(REPS_*); 시험만 작게 줌 — 하한 미달이면 `reps` 에 그 사실이 적히고 prereg 가 거부한다."""
    tasks = sorted(task_groups)
    k = len(tasks)
    shapes = tuple(TaskShape.from_sizes(t, task_groups[t]) for t in tasks)
    rules = ("ci_slope_positive", "point_slope_positive", "last_step_positive")
    cells = list(cells) if cells is not None else grid_cells()
    base = Setup(
        shapes, weight_mode, worse_mode, stop_threshold_pp / 100.0, tuple(checkpoints), rules
    )
    scen = scenarios_for(tasks, stop_threshold_pp, min_cpt_gain_pp)

    rows: list[dict[str, Any]] = []
    null_cells: dict[str, dict[str, Any]] = {}
    for name, eff, positive in scen:
        reps = reps_other if positive else reps_null
        for cell in cells:
            rng = S.make_rng(S.derive_seed("oc", seed_context, f"{name}|{cell.label()}"))
            sim = simulate_cell(rng, base, cell, eff, reps)
            probs = {
                rule: dict(zip(T.OUTCOMES, ([c / reps for c in sim["counts"][rule]]), strict=True))
                for rule in rules
            }
            mcse = {
                rule: {o: math.sqrt(p * (1 - p) / reps) for o, p in probs[rule].items()}
                for rule in rules
            }
            row = {
                "name": name,
                "assumptions": cell.as_dict(),
                "effects": dict(zip(tasks, eff, strict=True)),
                "reps": reps,
                "probs": probs[trend_rule],
                "mcse": mcse[trend_rule],
                "probs_by_trend_rule": probs,
                "mcse_by_trend_rule": mcse,
                "rule_level": {
                    "worse_atom": _prob(sim["worse_rule"], reps),
                    "ci_low_positive": _prob(sim["low_pos"], reps),
                    "ci_high_below_threshold": _prob(sim["high_below"], reps),
                    "validity_failed": _prob(sim["validity"], reps),
                    "seed_disagree": {r: _prob(sim["seed_disagree"][r], reps) for r in rules},
                },
            }
            rows.append(row)
            if name == "null":
                null_cells[cell.label()] = row

    # 「악화」 오경보 시뮬레이션(규칙 단독 비율 — 해석 값과 같은 정의) — K = 2·3·4 는 첫 가정 칸(묶음 상관 0·실행 잡음 0)에서
    primary = Cell(0.0, 0.0, 0.0)
    fw_sim: dict[str, Any] = {}
    fw_sim_mcse: dict[str, float] = {}
    for kk in sorted(set(ANALYTIC_KS) | {k}):
        shp = shapes if kk == k else _shapes_k(shapes, kk)
        stp = Setup(
            shp, weight_mode, worse_mode, stop_threshold_pp / 100.0, tuple(checkpoints), rules
        )
        rng = S.make_rng(S.derive_seed("oc", seed_context, f"false_worse|K={kk}"))
        sim = simulate_cell(rng, stp, primary, [0.0] * kk, reps_null)
        pr = sim["worse_rule"] / reps_null
        fw_sim[str(kk)] = pr
        fw_sim_mcse[str(kk)] = math.sqrt(pr * (1 - pr) / reps_null)

    # 실제 cb-1 대조
    agree, total = 0, 0
    if real_reps > 0:
        half = real_reps // 2
        plan = [("null", [0.0] * k)] * half + [("expected", [min_cpt_gain_pp / 100.0] * k)] * (
            real_reps - half
        )
        for i, (_nm, eff) in enumerate(plan):
            rng = S.make_rng(S.derive_seed("oc", seed_context, f"real|data|{i}"))
            brng = S.make_rng(S.derive_seed("oc", seed_context, f"real|boot|{i}"))
            real, fast = _real_rep(rng, base, primary, eff, n_boot, brng)
            agree += int(real == fast)
            total += 1

    all_mcse = [
        m for row in rows for rule in rules for m in row["mcse_by_trend_rule"][rule].values()
    ]
    all_mcse += list(fw_sim_mcse.values())
    false_go_by_cell = {lbl: row["probs"]["go"] for lbl, row in null_cells.items()}
    stop_by_scen: dict[str, float] = {}
    stop_at_or_above: dict[str, float] = {}
    for row in rows:
        if row["name"] in ("small_uniform", "near_threshold", "expected"):
            key = f"{row['name']}|{Cell(**{x: row['assumptions'][x] for x in ('rho', 'lam', 'sigma_run')}).label()}"
            stop_by_scen[key] = row["probs"]["stop"]
            if (
                row["name"] != "small_uniform"
            ):  # 효과가 중단 문턱 이상(문턱 근처·기대 효과)인데 중단 — 진짜 「거짓 중단」
                stop_at_or_above[key] = row["probs"]["stop"]
    return {
        "false_worse": {
            "analytic": {
                str(kk): false_worse_analytic(kk) for kk in sorted(set(ANALYTIC_KS) | {k})
            },
            "sim": fw_sim,
            "sim_mcse": fw_sim_mcse,
            "sim_cell": primary.as_dict(),
            "k_actual": k,
        },
        "audit_demotion": audit_table(audit_n, audit_max_rate),
        "scenarios": rows,
        "false_go": {
            "max": max(false_go_by_cell.values()),
            "by_cell": false_go_by_cell,
            "rule": "iut-1",
            "bound": 0.025,
        },
        "false_stop": {
            "max": max(stop_at_or_above.values()) if stop_at_or_above else None,
            "max_all_positive": max(stop_by_scen.values()) if stop_by_scen else None,
            "by_scenario_cell": stop_by_scen,
            "note": "max = 효과가 중단 문턱 이상인 시나리오(문턱 근처·기대 효과)의 중단 확률 최댓값(거짓 중단). 문턱보다 작은 양의 효과(small_uniform)의 중단은 정당한 중단이라 max_all_positive 에 따로",
        },
        "reps": {"null": reps_null, "other": reps_other},
        "mcse_max": max(all_mcse),
        "fastpath_agreement": {
            "reps": total,
            "agree": agree,
            "rate": (agree / total) if total else None,
            "n_boot": n_boot,
            "compared": ["악화(과제 상한 < 0)", "합산 하한 > 0", "합산 상한 < 중단 문턱"],
        },
        "assumptions_grid": {
            "rho": list(GRID["rho"]),
            "lam": list(GRID["lam"]),
            "sigma_run": list(GRID["sigma_run"]),
            "p0": P0,
            "r_task": R_TASK,
            "r_bpb": R_BPB,
            "dev_items_per_task": DEV_ITEMS_PER_TASK,
            "trend_rules": list(rules),
            "trend_rule_configured": trend_rule,
            "approximations": [
                "빠른 길 = 묶음 강건 표준오차 정규 구간",
                "추세 = 점근 다변량 정규",
                "BPB 부호 = z 와 상관 r_bpb 인 가우스 부호",
            ],
        },
        "task_shape": {
            s.name: {
                "items": s.n_items,
                "groups": s.n_groups,
                "singles": s.n_singles,
                "multi_groups": len(s.multi_sizes),
            }
            for s in shapes
        },
    }
