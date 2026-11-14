# vendored from: packages/pmodel-gen/src/pmodel_gen/audit.py
# sha256: a045dd5704d1ad9f4457c06e6ecf412b391e92e7925038777f09c249bb21cf98
# SPDX-License-Identifier: Apache-2.0
"""개발 묶음 반입 `audit_import`(엔진 설계 §E9.10 (가)) — 지난 감사 폴더를 산출 `gen_audit` 하나로 고정한다. (구현 중 — 자리표)

공개 자리(다른 모듈이 부름):
- `audit_precheck(tool, p, out, f) -> list[Finding]` — `devaudit.dir_readable`·`devaudit.rounds_declared`·`devaudit.files_pinned` + 공통 입력 검사
- `run_audit_import(tool, *, raw, out, bundle, argv, t0) -> dict` — 산출 역할 `dev_audit`
- `post_dev_audit(tool, d, out, p) -> list[Finding]` — 타입 checks 넷 + `gen.no_secrets` + `artifact.*`
- `read_dev_audit(d) -> (head, rows, labels)` — rejudge·judge_compare 가 읽음
- `dev_audit_boundary_problems(d) -> list[str]` — 소비자 경계 재검사(`inputs.boundary_recheck` — GE86)
"""

from __future__ import annotations
