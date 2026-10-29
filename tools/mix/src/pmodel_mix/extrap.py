# SPDX-License-Identifier: Apache-2.0
"""표본 외삽 꼴 하나(공통 §A3 판 2, D2-0194 ③·D2-0231) — 고정 몫은 비율을 곱하지 않고 그 뒤만 곱함, 메모리는 memory_rule, 하류는 상류 비율·단위 이어받기.

<도구>.extrapolated_full = {basis: {by, ratio, inherited}, wall_seconds, peak_rss_mb, memory_rule, base_rss_mb,
                            fixed_seconds?, fixed_rss_mb?}   # 새 키 둘은 고정 몫을 잰 실행에만

셈(고정 몫을 넘겼을 때): wall = max(표본, fixed + (표본 − fixed) × ratio). 메모리 streaming = 표본 peak 그대로,
holds_units = max(표본 peak, fixed_rss + (표본 peak − fixed_rss) × ratio). 고정 몫을 안 넘기면 판 1 셈(표본 시간 × ratio).
`fixed_*` 는 measures 안에만 둠(params·resolved_config·manifest·키에 넣지 않음 — D2-0229).
prep·mix·eval 의 이 파일은 같은 셈의 별개 사본(함수 몸이 같아야 함 — 한쪽을 고치면 셋을 함께).
"""

from __future__ import annotations

import json
import resource
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

MEMORY_RULE = (
    "streaming"  # 이 도구는 입력을 흘려 읽음(계약 measures 절 — 판 1 은 pbench 둘만 holds_units)
)


def rss_now_mb() -> float:
    """지금 프로세스 메모리(MB) — /proc/self/status VmRSS, 없으면 지금까지의 최대값."""
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024, 1)
    except OSError:
        pass
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def upstream_basis(
    inputs: Iterable[tuple[Mapping[str, Any], Path]],
) -> tuple[float, str | None] | None:
    """입력(manifest, 디렉터리) 가운데 `<상류 도구>.extrapolated_full.basis` 의 최대 ratio 와 그 입력의 `by`(없으면 None).

    ratio 가 같으면 앞 입력. `by` 가 글이 아니면 None(호출자가 자기 단위로 대신함)."""
    best: tuple[float, str | None] | None = None
    for m, d in inputs:
        tool = (m.get("producer") or {}).get("tool")
        p = Path(d) / "measures.json"
        if not tool or not p.is_file():
            continue
        ef = json.loads(p.read_text(encoding="utf-8")).get(f"{tool}.extrapolated_full")
        basis = (ef or {}).get("basis")
        r = basis.get("ratio") if isinstance(basis, Mapping) else None
        if isinstance(r, (int, float)) and not isinstance(r, bool):
            by = basis.get("by")
            if best is None or r > best[0]:
                best = (r, by if isinstance(by, str) and by else None)
    return best


def upstream_ratio(inputs: Iterable[tuple[Mapping[str, Any], Path]]) -> float | None:
    """입력 가운데 표본 산출물의 `<상류 도구>.extrapolated_full.basis.ratio` 최댓값(없으면 None)."""
    got = upstream_basis(inputs)
    return None if got is None else got[0]


def extrapolate(
    sample: dict[str, Any],
    *,
    by: str,
    wall: float,
    peak: float,
    base: float,
    inputs_sample: bool,
    upstream: float | None,
    upstream_by: str | None = None,
    fixed_seconds: float | None = None,
    fixed_rss_mb: float | None = None,
    memory_rule: str = MEMORY_RULE,
) -> dict[str, Any] | None:
    """표본 measure(units_in·units_taken)로 외삽. 스스로 고른 비율이 1.0 이고 입력이 표본이면 상류 비율을 이어받음.
    이어받으면 `basis.by` 도 상류 것(`upstream_by`, 없으면 이 도구의 `by`). 고정 몫(`fixed_seconds`·`fixed_rss_mb`)은
    비율을 곱하지 않음 — 안 넘기면 판 1 셈. 외삽할 수 없으면 None 을 돌려주고 sample.no_extrapolation 에 사유를 적음."""
    taken, total = sample.get("units_taken") or 0, sample.get("units_in") or 0
    if not taken:
        sample["no_extrapolation"] = "표본에 든 단위가 0 — 비율을 셀 수 없음"
        return None
    ratio, inherited = total / taken, False
    if ratio == 1.0 and inputs_sample:
        if upstream is None:
            sample["no_extrapolation"] = (
                "입력이 표본인데 상류 표본 산출물에 외삽 비율(basis.ratio)이 없음"
            )
            return None
        ratio, inherited = float(upstream), True
        by = upstream_by or by
    if fixed_seconds is None:
        wall_full = wall * ratio
        peak_full = peak if memory_rule == "streaming" else base + (peak - base) * ratio
        fixed: dict[str, float] = {}
    else:
        fs = min(max(float(fixed_seconds), 0.0), wall)
        fr = float(base if fixed_rss_mb is None else fixed_rss_mb)
        wall_full = max(wall, fs + (wall - fs) * ratio)
        peak_full = peak if memory_rule == "streaming" else max(peak, fr + (peak - fr) * ratio)
        fixed = {"fixed_seconds": round(fs, 3), "fixed_rss_mb": round(fr, 1)}
    return {
        "basis": {"by": by, "ratio": ratio, "inherited": inherited},
        "wall_seconds": round(wall_full, 3),
        "peak_rss_mb": round(peak_full, 1) if fixed else peak_full,
        "memory_rule": memory_rule,
        **fixed,
        "base_rss_mb": base,
    }
