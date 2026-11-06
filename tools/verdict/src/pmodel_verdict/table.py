# SPDX-License-Identifier: Apache-2.0
"""판정 순서 `table-1`(docs/tools/verdict.md §6) — 위에서 처음 걸리는 하나만.

**분석 코드 고정 대상**(stats.py·table.py·judge.py). 작동특성(`oc`)·가짜 자료 판정(`prereg`)·진짜 판정(`judge`)이 **같은 함수**를 쓴다
(작동특성을 낸 코드와 판정하는 코드가 다르면 등록이 뜻이 없음). 입력은 스칼라도 numpy 배열도 된다(작동특성이 반복마다 한꺼번에 부름).

순서: ⓪-a 타당도 검사 실패 → 판단 불가 · ⓪-b 안전장치(판정 시험 앞 단계가 봄 — 여기 오면 통과) · ⓪-c 시드 둘에 따로 낸 판정이 다름 → 판단 불가 ·
① 중단 = 마지막 지점 Δ 의 상한 < 문턱 **그리고** 추세가 양이 아님 · ② 악화 = 어느 과제든 상한 < 0 · ③ GO = Δ 하한 > 0 **그리고** BPB 부호 일치(`iut-1`) · ④ 판단 불가.
칸마다 앞 칸의 반대를 **글자로 다 적어** 정확히 하나만 참이 되게 한다(VD-08 — 한 칸의 배제를 지우면 두 칸이 함께 참인 격자가 생겨 시험이 잡음).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

TABLE_VERSION = "table-1"
OUTCOMES = ("stop", "worse", "go", "indeterminate")
#: 칸 이름 → (걸린 칸 경로 글, 기본 결과). 「악화」 칸의 결과는 config `stop_rule.g1_any_task_negative` 가 정함(worsened → worse, indeterminate → indeterminate).
CELLS = (
    ("validity_failed", "⓪-a 타당도 검사 실패", "indeterminate"),
    ("seed_disagree", "⓪-c 시드별 판정 불일치", "indeterminate"),
    ("stop", "① 중단(NO-GO)", "stop"),
    ("worse", "② 악화(WORSE)", "worse"),
    ("go", "③ GO", "go"),
    ("indeterminate", "④ 판단 불가", "indeterminate"),
)
CELL_NAMES = tuple(c[0] for c in CELLS)
#: 판정 칸이 읽는 측정값 이름
MEASURE_KEYS = (
    "validity_failed",  # bool — 타당도 검사 실패(묶음 구간과 문항 구간의 판단 불일치·시점 분리 부호 반전)
    "seed_disagree",  # bool — 시드마다 따로 낸 판정이 다름
    "last_ci_high",  # 마지막 지점(판정 몫) 합산 Δ 구간 상한
    "last_ci_low",  # 같은 하한
    "stop_threshold",  # 중단 문턱(비율 — pilot_gain_threshold_pp ÷ 100)
    "trend_positive",  # bool — 추세가 「양」(trend_rule 로 판정)
    "task_ci_high_min",  # 과제별 상한 가운데 최솟값
    "bpb_improves",  # bool — 같은 계열 정답 BPB 점추정이 개선 방향(= 정확도 이득 부호와 일치)
)


def _np() -> Any:
    import numpy as np  # noqa: PLC0415

    return np


def atoms(m: Mapping[str, Any]) -> dict[str, Any]:
    """측정값 → 다섯 원자 V(타당도 실패)·S(시드 불일치)·L(중단 조건)·W(악화 조건)·G(GO 조건 — `iut-1`: 모든 조건 충족)."""
    np = _np()
    v = np.asarray(m["validity_failed"], dtype=bool)
    s = np.asarray(m["seed_disagree"], dtype=bool)
    low_stop = np.logical_and(
        np.asarray(m["last_ci_high"]) < np.asarray(m["stop_threshold"]),
        np.logical_not(np.asarray(m["trend_positive"], dtype=bool)),
    )
    worse = np.asarray(m["task_ci_high_min"]) < 0
    go = np.logical_and(np.asarray(m["last_ci_low"]) > 0, np.asarray(m["bpb_improves"], dtype=bool))
    return {"V": v, "S": s, "L": low_stop, "W": worse, "G": go}


def cells_from_atoms(a: Mapping[str, Any]) -> dict[str, Any]:
    """칸마다 완전한 조건(앞 칸의 반대를 모두 적음) — 정확히 하나만 참."""
    np = _np()
    lg, ln = np.logical_and, np.logical_not
    v, s, low, w, g = a["V"], a["S"], a["L"], a["W"], a["G"]
    nv, ns, nl, nw, ng = ln(v), ln(s), ln(low), ln(w), ln(g)
    return {
        "validity_failed": v,
        "seed_disagree": lg(nv, s),
        "stop": lg(lg(nv, ns), low),
        "worse": lg(lg(lg(nv, ns), nl), w),
        "go": lg(lg(lg(lg(nv, ns), nl), nw), g),
        "indeterminate": lg(lg(lg(lg(nv, ns), nl), nw), ng),
    }


def decide_cells(m: Mapping[str, Any]) -> dict[str, Any]:
    return cells_from_atoms(atoms(m))


def decide_index(m: Mapping[str, Any], *, worse_mode: str = "worsened") -> tuple[Any, Any]:
    """(칸 번호, 결과 번호) — 스칼라면 0 차원 배열. 칸이 정확히 하나가 아니면 ValueError(표 결함)."""
    np = _np()
    cells = decide_cells(m)
    stack = np.stack([np.asarray(cells[n]) for n in CELL_NAMES], axis=0)
    count = stack.sum(axis=0)
    if not np.all(count == 1):
        raise ValueError(
            f"판정 칸이 정확히 하나가 아님: 칸 수 {sorted({int(x) for x in np.unique(count)})}"
        )
    cell_idx = stack.argmax(axis=0)
    outcome_of_cell = np.array([OUTCOMES.index(_cell_outcome(n, worse_mode)) for n in CELL_NAMES])
    return cell_idx, outcome_of_cell[cell_idx]


def _cell_outcome(cell: str, worse_mode: str) -> str:
    if cell == "worse":
        return "worse" if worse_mode == "worsened" else "indeterminate"
    return dict((c[0], c[2]) for c in CELLS)[cell]


def decide(m: Mapping[str, Any], *, worse_mode: str = "worsened") -> dict[str, Any]:
    """스칼라 하나 → {outcome, cell, path}."""
    cell_idx, out_idx = decide_index(m, worse_mode=worse_mode)
    cell = CELL_NAMES[int(cell_idx)]
    return {
        "outcome": OUTCOMES[int(out_idx)],
        "cell": cell,
        "path": next(c[1] for c in CELLS if c[0] == cell),
    }


def trend_positive(rule: str, *, slope: Any, slope_ci_low: Any, last_step: Any) -> Any:
    """`trend_rule` → 추세가 「양」인가. ci_slope_positive = 기울기 구간 하한 > 0 · point_slope_positive = 점 추정 > 0 · last_step_positive = 마지막 두 지점 차 > 0."""
    np = _np()
    if rule == "ci_slope_positive":
        return np.asarray(slope_ci_low) > 0
    if rule == "point_slope_positive":
        return np.asarray(slope) > 0
    if rule == "last_step_positive":
        return np.asarray(last_step) > 0
    raise ValueError(f"모르는 trend_rule {rule!r}")
