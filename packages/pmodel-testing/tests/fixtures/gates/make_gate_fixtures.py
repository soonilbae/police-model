# SPDX-License-Identifier: Apache-2.0
"""A13 합성 fixture 생성기 — 게이트 하나(구간 판정 + 표본 수)와 measures.json 셋 + 기대 판정(expected.json).

    python make_gate_fixtures.py <대상 디렉터리>     # 기본: 이 파일 옆
기대값은 손으로 도출(spine.md §5.6 판정 순서): 구간 전체 ≥ 0.5 → PASS, 전체 < 0.5 → FAIL, 걸침 → INDETERMINATE.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

GATES_TOML = """schema_version = 1

[gates."ev.score_min"]
stage = "ev"
role = "out"
measure = "fx.score"
ci_low = "fx.score_ci_low"
ci_high = "fx.score_ci_high"
n_measure = "fx.n"
n_min_ref = "fx_gate.n_min"
op = ">="
threshold_ref = "fx_gate.score_min"
blocking = true
frozen = false
status = "active"
basis = "spine.md §5.14 A13"
summary = "합성 fixture"
"""
CONFIG = {"fx_gate": {"score_min": 0.5, "n_min": 30}}
CASES = {
    "pass": (
        {"fx.score": 0.7, "fx.score_ci_low": 0.6, "fx.score_ci_high": 0.8, "fx.n": 100},
        "PASS",
    ),
    "fail": (
        {"fx.score": 0.3, "fx.score_ci_low": 0.2, "fx.score_ci_high": 0.4, "fx.n": 100},
        "FAIL",
    ),
    "indeterminate": (
        {"fx.score": 0.52, "fx.score_ci_low": 0.4, "fx.score_ci_high": 0.6, "fx.n": 100},
        "INDETERMINATE",
    ),
}


def main(dst: Path) -> None:
    (dst / "gates.toml").write_text(GATES_TOML, encoding="utf-8")
    (dst / "config.json").write_text(
        json.dumps(CONFIG, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    exp = {}
    for name, (m, verdict) in CASES.items():
        (dst / name).mkdir(exist_ok=True)
        (dst / name / "measures.json").write_text(
            json.dumps(m, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        exp[name] = verdict
    (dst / "expected.json").write_text(
        json.dumps(exp, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)
