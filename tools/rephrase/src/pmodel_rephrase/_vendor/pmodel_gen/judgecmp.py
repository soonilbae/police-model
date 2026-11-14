# vendored from: packages/pmodel-gen/src/pmodel_gen/judgecmp.py
# sha256: e9a9ce6d89d5aa1ae29442d9895435891ee59cf35c408abd1a5deb7179bc8ec3
# SPDX-License-Identifier: Apache-2.0
"""판정 방식 비교 `judge_compare`(엔진 설계 §E9.10 (다)) — 갈래 장부(judge_rerun)들을 단위로 짝 비교해 채택 규칙으로 채택·기각·라벨 더 필요를 적는다. (구현 중 — 자리표)

공개 자리:
- `judge_compare_precheck(tool, p, out, f) -> list[Finding]`
- `run_judge_compare(tool, *, raw, out, bundle, argv, t0) -> dict` — 산출 역할 `judge_report`
- `post_judge_report(tool, d, out, p) -> list[Finding]`
"""

from __future__ import annotations
