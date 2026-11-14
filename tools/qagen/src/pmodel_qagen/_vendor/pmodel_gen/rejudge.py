# vendored from: packages/pmodel-gen/src/pmodel_gen/rejudge.py
# sha256: 738e53f7eeebc602b5201f64621630ea6801414b063b45b41f50564869713aa1
# SPDX-License-Identifier: Apache-2.0
"""판정만 다시 하는 명령 `rejudge`(엔진 설계 §E9.10 (나)). (구현 중 — 자리표)

공개 자리:
- `rejudge_precheck(tool, p, out, f) -> list[Finding]`
- `run_rejudge(tool, *, raw, out, bundle, argv, t0) -> dict` — 산출 역할 `rerun`
- `post_rerun(tool, d, out, p) -> list[Finding]`
- `read_rerun(d) -> (head, items, calls)` — judge_compare 가 읽음
- `rerun_boundary_problems(d) -> list[str]` — 소비자 경계 재검사(`inputs.boundary_recheck` — GE86): 타입 checks + requires
"""

from __future__ import annotations
