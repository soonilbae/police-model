# SPDX-License-Identifier: Apache-2.0
"""판정 통계 정본(docs/tools/verdict.md §2) — 판 이름 cb-1·ci-1·seed-1·mn-1·wl-1·jb-1·lr-1·iut-1·worse-1.

이 파일은 **분석 코드 고정 대상**이다(`ANALYSIS_MODULES` — stats.py·table.py·judge.py, 바이트의 sha256 이 사전 등록에 들어감).
도구끼리 import 하지 않으므로 pbench·eval 은 이 파일의 바이트 같은 사본을 둔다(계약 시험이 sha256 대조 — VD-12).
표준 라이브러리만 최상위에서 import 하고 numpy 는 난수·표본이 필요한 함수 안에서만 import 한다(사본을 받는 도구가 numpy 없이도 Wilson·층화를 부를 수 있게).

v1 에서 가져온 것(읽기만, 복사·정리 — D2-0390):
- `wilson` ← `dsm/pipeline/stages/s03_augment/_s03lib/shards.py:917-932` (고친 점: 함수 안 반올림 제거·n = 0 은 추정 null·z 정밀값)
- `largest_remainder` ← `dsm/pipeline/stages/s04_evalset/run.py:876-909` 그대로
- 묶음 짝 bootstrap ← `dsm/pipeline/stages/s12_reinforce/run.py:795-811` 의 비율 꼴(고친 점: 구간 색인 비대칭 → `ci-1`, 난수 → `seed-1`, 층 = 과제)
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from statistics import NormalDist
from typing import Any

#: 판 이름 — 사전 등록에 적힌다(판이 바뀌면 사전 등록도 새로).
VERSIONS = {
    "cb": "cb-1",
    "ci": "ci-1",
    "seed": "seed-1",
    "mn": "mn-1",
    "wl": "wl-1",
    "jb": "jb-1",
    "lr": "lr-1",
    "iut": "iut-1",
    "worse": "worse-1",
}
#: 양쪽 합 유의수준 α = 0.05 (정확 분수 — 색인 계산에 부동소수 오차가 끼지 않게)
ALPHA = Fraction(1, 20)
Z975 = NormalDist().inv_cdf(0.975)


# ══════════════════════════ ci-1 · seed-1 ══════════════════════════


def ci_k(n_rep: int, alpha: Fraction = ALPHA) -> int:
    """꼬리 수 k = ⌊(α/2)(B+1)⌋ — 정수 연산(B = 10,000 이면 250)."""
    return (n_rep + 1) * alpha.numerator // (2 * alpha.denominator)


def ci_bounds(values: Iterable[float], alpha: Fraction = ALPHA) -> tuple[float, float]:
    """`ci-1`: 정렬한 재표본 값에서 아래 k 번째·위 k 번째 — **양 꼬리 수가 언제나 같다**."""
    s = sorted(float(v) for v in values)
    b = len(s)
    k = ci_k(b, alpha)
    if k < 1:
        raise ValueError(
            f"재표본 수 {b} 가 너무 작아 꼬리 수 k = 0 입니다(최소 {2 * alpha.denominator // alpha.numerator - 1}회)"
        )
    return s[k - 1], s[b - k]


def derive_seed(prereg_id: str, test_id: str, comparison: str) -> int:
    """`seed-1`: 64비트 시드 = sha256(`<사전 등록 content_id>|<시험 id>|<비교 이름>`) 앞 8바이트(big-endian)."""
    h = hashlib.sha256(f"{prereg_id}|{test_id}|{comparison}".encode()).digest()
    return int.from_bytes(h[:8], "big")


def make_rng(seed: int) -> Any:
    """numpy `Generator(PCG64(시드))` — numpy 판은 이미지 lock 이 고정하고 기록에 적는다."""
    import numpy as np  # noqa: PLC0415 — 최상위에서 import 하지 않음(사본을 받는 도구용)

    return np.random.Generator(np.random.PCG64(seed))


# ══════════════════════════ mn-1 · wl-1 · jb-1 ══════════════════════════


def mcnemar_midp_exact(b: int, c: int) -> Fraction:
    """`mn-1`: 정확 mid-p(양측) = min(1, 2·[Σ_{x≤m} C(n,x)/2ⁿ − ½·C(n,m)/2ⁿ]) — 정수·분수로 정확히(Fagerland 2013). n = 0 이면 1."""
    n = b + c
    if n == 0:
        return Fraction(1)
    m = min(b, c)
    s = sum(math.comb(n, x) for x in range(m + 1))
    return min(Fraction(1), Fraction(2 * s - math.comb(n, m), 2**n))


def mcnemar_midp(b: int, c: int) -> float:
    return float(mcnemar_midp_exact(b, c))


def wilson(k: int, n: int) -> tuple[float | None, float, float]:
    """`wl-1`: 비율의 Wilson 95% 구간 (추정치, 하한, 상한). v1 `wilson()` 에서 고침 — 반올림 없음, n = 0 은 (None, 0, 1)."""
    if n <= 0:
        return (None, 0.0, 1.0)
    z = Z975
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def _betacf(x: float, a: float, b: float) -> float:
    """정칙화 불완전 베타 함수의 연분수(Lentz) — 표준 라이브러리만."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 1000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-15:
            break
    return h


def beta_cdf(x: float, a: float, b: float) -> float:
    """정칙화 불완전 베타 I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_bt = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    )
    bt = math.exp(ln_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(x, a, b) / a
    return 1.0 - bt * _betacf(1.0 - x, b, a) / b


def beta_ppf(q: float, a: float, b: float) -> float:
    """분위 함수 — 이분법(연분수 CDF 의 역). 단조 증가 CDF 라 200회면 두 배 정밀도 끝까지 수렴."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def jeffreys(k: int, n: int) -> tuple[float, float]:
    """`jb-1`: Jeffreys 사전 Beta(k + ½, n − k + ½) 의 2.5%·97.5% 분위. n = 0 이면 [0, 1]. 판정에 쓰지 않는 보조 열."""
    if n <= 0:
        return (0.0, 1.0)
    a, b = k + 0.5, n - k + 0.5
    return (beta_ppf(0.025, a, b), beta_ppf(0.975, a, b))


# ══════════════════════════ lr-1 ══════════════════════════


def largest_remainder(groups: Mapping[str, Sequence[Any]], n: int, total: int) -> dict[str, int]:
    """`lr-1` 배분 — v1 `_largest_remainder` 그대로(내림 → 소수부 큰 층부터, 동률은 층 이름, 층 용량 넘지 않음 — 합이 정확히 n)."""
    if total <= 0:
        return {g: 0 for g in groups}
    exact = {g: n * len(ids) / total for g, ids in groups.items()}
    quota = {g: min(int(exact[g]), len(groups[g])) for g in groups}
    order = sorted(groups, key=lambda g: (-(exact[g] - int(exact[g])), g))
    left = min(n, total) - sum(quota.values())
    while left > 0:
        moved = False
        for g in order:
            if left == 0:
                break
            if quota[g] < len(groups[g]):
                quota[g] += 1
                left -= 1
                moved = True
        if not moved:
            break
    return quota


def stratified_pick(
    groups: Mapping[str, Sequence[str]], n: int, seed: str | int
) -> dict[str, list[str]]:
    """`lr-1` 층 안 고르기(v1 `random.Random(seed).sample` 에서 고침): 층 안 id 를 sha256(`<시드>|<id>`) 순으로 세워 앞 k 개.

    파이썬 판에 기대지 않고, 묶음에 문항이 더해져도 이미 뽑힌 것이 덜 흔들린다.
    """
    total = sum(len(v) for v in groups.values())
    quota = largest_remainder(groups, n, total)
    out: dict[str, list[str]] = {}
    for g in sorted(groups):
        ranked = sorted(
            groups[g], key=lambda i: (hashlib.sha256(f"{seed}|{i}".encode()).hexdigest(), i)
        )
        out[g] = ranked[: quota[g]]
    return out


# ══════════════════════════ iut-1 · worse-1 ══════════════════════════


def iut_go(conditions: Sequence[bool]) -> bool:
    """`iut-1`: GO = 모든 조건 충족(교집합-합집합 검정, Berger 1982) — 조건마다 단측 2.5% 이면 거짓 GO ≤ 2.5%, 다중 비교 보정 없음."""
    return all(bool(c) for c in conditions)


def worse_any(task_ci_high: Mapping[str, float]) -> bool:
    """`worse-1`: 어느 과제든 Δ_t 의 `ci-1` 상한 < 0."""
    return any(h < 0 for h in task_ci_high.values())


# ══════════════════════════ cb-1 묶음 bootstrap ══════════════════════════


@dataclass
class Strata:
    """층 = 과제. 묶음별 (분자 정수 합, 문항 수) — 분자는 d·den 의 정수(den = B1 시드 수)라 합이 정확하다.

    nums[t] 모양 (P, G_t): P = 지점 수(판정 몫은 1), G_t = 그 과제 안에서만 있는 묶음(묶음 id 정렬).
    cross: 한 묶음에 과제 둘 이상이 든 묶음 — 따로 한 층으로 함께 뽑고(수 = measure `cross_task_groups`), 뽑힌 묶음은 걸친 모든 과제에 더해진다.
    """

    tasks: list[str]
    den: int
    points: int
    group_ids: dict[str, list[str]]
    nums: dict[str, Any]
    ns: dict[str, Any]
    cross_ids: list[str] = field(default_factory=list)
    cross_nums: dict[str, Any] = field(default_factory=dict)
    cross_ns: dict[str, Any] = field(default_factory=dict)

    @property
    def items_by_task(self) -> dict[str, int]:
        out = {}
        for t in self.tasks:
            n = int(self.ns[t].sum()) if len(self.ns[t]) else 0
            if self.cross_ids:
                n += int(self.cross_ns[t].sum())
            out[t] = n
        return out

    @property
    def groups_by_task(self) -> dict[str, int]:
        return {
            t: len(self.group_ids[t])
            + sum(1 for i in range(len(self.cross_ids)) if self.cross_ns[t][i] > 0)
            for t in self.tasks
        }


def build_strata(
    rows: Iterable[tuple[str, str, Sequence[int]]],
    tasks: Sequence[str],
    den: int,
    *,
    points: int = 1,
) -> Strata:
    """rows = (과제, 묶음 id, 지점별 분자 정수 d·den). 같은 묶음이 과제 둘 이상이면 cross 로."""
    import numpy as np  # noqa: PLC0415

    tasks = sorted(tasks)
    acc: dict[str, dict[str, list[Any]]] = {}  # 묶음 → 과제 → [합(P), 문항 수]
    for task, gid, vec in rows:
        if task not in tasks:
            raise ValueError(f"모르는 과제 {task!r}")
        if len(vec) != points:
            raise ValueError(f"지점 수 {len(vec)} ≠ {points}")
        cell = acc.setdefault(gid, {}).setdefault(task, [[0] * points, 0])
        for j, v in enumerate(vec):
            cell[0][j] += int(v)
        cell[1] += 1
    group_ids: dict[str, list[str]] = {t: [] for t in tasks}
    cross: list[str] = []
    for gid in sorted(acc):
        if len(acc[gid]) > 1:
            cross.append(gid)
        else:
            (t,) = acc[gid]
            group_ids[t].append(gid)
    nums, ns = {}, {}
    for t in tasks:
        nums[t] = (
            np.array([acc[g][t][0] for g in group_ids[t]], dtype=np.int64)
            .reshape(len(group_ids[t]), points)
            .T.copy()
        )
        ns[t] = np.array([acc[g][t][1] for g in group_ids[t]], dtype=np.int64)
    cross_nums, cross_ns = {}, {}
    for t in tasks:
        cross_nums[t] = (
            np.array([acc[g].get(t, [[0] * points, 0])[0] for g in cross], dtype=np.int64)
            .reshape(len(cross), points)
            .T.copy()
        )
        cross_ns[t] = np.array([acc[g].get(t, [[0] * points, 0])[1] for g in cross], dtype=np.int64)
    return Strata(tasks, den, points, group_ids, nums, ns, cross, cross_nums, cross_ns)


def task_weights(strata: Strata, mode: str) -> dict[str, float]:
    k = len(strata.tasks)
    if mode == "equal":
        return {t: 1.0 / k for t in strata.tasks}
    if mode == "by_items":
        it = strata.items_by_task
        tot = sum(it.values())
        return {t: it[t] / tot for t in strata.tasks}
    raise ValueError(f"모르는 g1_task_weight {mode!r}")


def point_deltas(strata: Strata) -> dict[str, list[float]]:
    """과제별·지점별 점 추정 Δ_t = Σd ÷ (den · 문항 수)."""
    out = {}
    for t in strata.tasks:
        n = int(strata.ns[t].sum()) + (int(strata.cross_ns[t].sum()) if strata.cross_ids else 0)
        if n == 0:
            raise ValueError(f"과제 {t!r} 에 문항이 없음")
        out[t] = [
            (
                int(strata.nums[t][j].sum())
                + (int(strata.cross_nums[t][j].sum()) if strata.cross_ids else 0)
            )
            / (strata.den * n)
            for j in range(strata.points)
        ]
    return out


def combine(parts: Mapping[str, Any], tasks: Sequence[str], weights: Mapping[str, float]) -> Any:
    """Σ_t w_t · x_t — 과제 이름 정렬 순서로 차례로 더함(순수 파이썬 재셈과 같은 부동소수 순서)."""
    acc = None
    for t in tasks:
        term = weights[t] * parts[t]
        acc = term if acc is None else acc + term
    return acc


def combine_point(
    deltas: Mapping[str, Sequence[float]], tasks: Sequence[str], weights: Mapping[str, float]
) -> list[float]:
    p = len(deltas[tasks[0]])
    out = []
    for j in range(p):
        acc = None
        for t in tasks:
            term = weights[t] * deltas[t][j]
            acc = term if acc is None else acc + term
        out.append(acc)
    return out


def cb1_replicates(strata: Strata, n_boot: int, rng: Any) -> dict[str, Any]:
    """`cb-1` 재표본: 층(과제 이름 정렬)마다 `integers(0, |G_t|, size=|G_t|)` 를 재표본마다, 이어서 cross 층.

    돌려주는 것: {"num": {과제: int64 (B, P)}, "n": {과제: int64 (B,)}} — 분자·문항 수 합의 정수(비율은 호출자가 den 으로 나눔).
    """
    import numpy as np  # noqa: PLC0415

    tasks, p = strata.tasks, strata.points
    num = {t: np.zeros((n_boot, p), dtype=np.int64) for t in tasks}
    cnt = {t: np.zeros(n_boot, dtype=np.int64) for t in tasks}
    gcount = {t: len(strata.group_ids[t]) for t in tasks}
    gcross = len(strata.cross_ids)
    for b in range(n_boot):
        for t in tasks:
            g = gcount[t]
            if g == 0:
                continue
            idx = rng.integers(0, g, size=g)
            num[t][b] = strata.nums[t][:, idx].sum(axis=1)
            cnt[t][b] = strata.ns[t][idx].sum()
        if gcross:
            idx = rng.integers(0, gcross, size=gcross)
            for t in tasks:
                num[t][b] += strata.cross_nums[t][:, idx].sum(axis=1)
                cnt[t][b] += strata.cross_ns[t][idx].sum()
    return {"num": num, "n": cnt}


def replicate_deltas(strata: Strata, reps: Mapping[str, Any]) -> dict[str, Any]:
    """재표본 비율 Δ_t* = 분자 ÷ (den · 문항 수) — 모양 (B, P)."""
    return {t: reps["num"][t] / (strata.den * reps["n"][t])[:, None] for t in strata.tasks}


def slope_coefficients(xs: Sequence[float]) -> list[float]:
    """최소제곱 기울기의 계수 c_j = (x_j − x̄) ÷ Σ(x − x̄)² — 기울기 = Σ c_j Δ_j (Σ c_j = 0 이라 B0 항이 사라짐)."""
    n = len(xs)
    xbar = sum(xs) / n
    sxx = sum((x - xbar) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("지점 값이 모두 같아 기울기를 셀 수 없음")
    return [(x - xbar) / sxx for x in xs]


def slope_of(deltas: Sequence[float], coef: Sequence[float]) -> float:
    acc = None
    for d, c in zip(deltas, coef, strict=True):
        term = c * d
        acc = term if acc is None else acc + term
    return acc


@dataclass
class CB1Result:
    point: dict[str, float]  # 과제별 Δ_t
    point_combined: float
    ci: dict[str, tuple[float, float]]  # 과제별 구간
    ci_combined: tuple[float, float]
    reps_combined: Any  # (B,) 합산 재표본
    reps: dict[str, Any]  # 과제별 (B,)
    n_boot: int
    cross_task_groups: int
    groups_by_task: dict[str, int]
    items_by_task: dict[str, int]
    weights: dict[str, float]


def cb1(strata: Strata, n_boot: int, rng: Any, weight_mode: str = "equal") -> CB1Result:
    """`cb-1` + `ci-1`: 과제별 구간·합산 구간·「악화」 판정이 **같은 재표본**에서 나온다. 판정 몫은 지점 하나(P = 1)."""
    if strata.points != 1:
        raise ValueError("cb1 은 지점 하나 자료용 — 학습 곡선은 cb1_trend")
    w = task_weights(strata, weight_mode)
    reps = cb1_replicates(strata, n_boot, rng)
    d = replicate_deltas(strata, reps)
    per = {t: d[t][:, 0] for t in strata.tasks}
    comb = combine(per, strata.tasks, w)
    point = {t: v[0] for t, v in point_deltas(strata).items()}
    pc = combine_point({t: [point[t]] for t in strata.tasks}, strata.tasks, w)[0]
    return CB1Result(
        point=point,
        point_combined=pc,
        ci={t: ci_bounds(per[t]) for t in strata.tasks},
        ci_combined=ci_bounds(comb),
        reps_combined=comb,
        reps=per,
        n_boot=n_boot,
        cross_task_groups=len(strata.cross_ids),
        groups_by_task=strata.groups_by_task,
        items_by_task=strata.items_by_task,
        weights=w,
    )


@dataclass
class TrendResult:
    deltas: list[float]  # 지점별 합산 Δ_j(점 추정)
    slope: float
    slope_ci: tuple[float, float]
    last_step: float  # 마지막 두 지점 차(점 추정)
    n_boot: int


def cb1_trend(
    strata: Strata, xs: Sequence[float], n_boot: int, rng: Any, weight_mode: str = "equal"
) -> TrendResult:
    """학습 곡선 기울기 — 지점 공통 재표본(같은 묶음 색인을 모든 지점에 적용)에서 기울기 구간."""
    if strata.points != len(xs):
        raise ValueError("지점 수와 xs 길이가 다름")
    w = task_weights(strata, weight_mode)
    coef = slope_coefficients(xs)
    reps = cb1_replicates(strata, n_boot, rng)
    d = replicate_deltas(strata, reps)
    comb_cols = [
        combine({t: d[t][:, j] for t in strata.tasks}, strata.tasks, w)
        for j in range(strata.points)
    ]
    slopes = slope_of(comb_cols, coef)
    pts = combine_point(point_deltas(strata), strata.tasks, w)
    return TrendResult(
        deltas=pts,
        slope=slope_of(pts, coef),
        slope_ci=ci_bounds(slopes),
        last_step=pts[-1] - pts[-2],
        n_boot=n_boot,
    )
