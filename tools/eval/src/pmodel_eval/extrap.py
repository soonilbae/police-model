# SPDX-License-Identifier: Apache-2.0
"""표본 외삽 꼴 하나(공통 §A3, D2-0194 ③) — 메모리는 streaming(표본 peak 그대로), 하류는 상류 비율 이어받기.

<도구>.extrapolated_full = {basis: {by, ratio, inherited}, wall_seconds, peak_rss_mb, memory_rule, base_rss_mb}
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

MEMORY_RULE = "streaming"  # 입력을 흘려 읽음(계약 measures 절 — 판 1 은 pbench 둘만 holds_units)


def rss_now_mb() -> float:
    """지금 프로세스 메모리(MB) — /proc/self/status VmRSS(입력을 읽기 전에 재면 base_rss_mb)."""
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024, 1)
    except OSError:
        pass
    import resource  # noqa: PLC0415

    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def upstream_ratio(inputs: Iterable[tuple[Mapping[str, Any], Path]]) -> float | None:
    """입력(manifest, 디렉터리) 가운데 표본 산출물의 `<상류 도구>.extrapolated_full.basis.ratio` 최댓값(없으면 None)."""
    best = None
    for m, d in inputs:
        tool = (m.get("producer") or {}).get("tool")
        p = Path(d) / "measures.json"
        if not tool or not p.is_file():
            continue
        ef = json.loads(p.read_text(encoding="utf-8")).get(f"{tool}.extrapolated_full")
        basis = (ef or {}).get("basis")
        r = basis.get("ratio") if isinstance(basis, Mapping) else None
        if isinstance(r, (int, float)) and not isinstance(r, bool):
            best = r if best is None else max(best, r)
    return best


def extrapolate(
    sample: dict[str, Any],
    *,
    by: str,
    wall: float,
    peak: float,
    base: float,
    inputs_sample: bool,
    upstream: float | None,
    own_wall: float | None = None,
) -> dict[str, Any] | None:
    """표본 measure(units_in·units_taken)로 외삽. 스스로 고른 비율이 1.0 이고 입력이 표본이면 상류 비율을 이어받음.
    own_wall: 도구가 스스로 고른 비율일 때 쓸 더 나은 시간 외삽(cpt — 고정 몫 + 첫 스텝 + 나머지 ÷ 초당 스텝).
    외삽할 수 없으면 None 을 돌려주고 sample.no_extrapolation 에 사유를 적음."""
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
    secs = own_wall if (own_wall is not None and not inherited) else wall * ratio
    return {
        "basis": {"by": by, "ratio": ratio, "inherited": inherited},
        "wall_seconds": round(secs, 3),
        "peak_rss_mb": peak,
        "memory_rule": MEMORY_RULE,
        "base_rss_mb": base,
    }
