# SPDX-License-Identifier: Apache-2.0
"""qagen 공용 재료의 바이트 사본 묶음(respgen.md §35.23 「qakit·garbled_reason·numnorm-1·factcheck·법령 이름 사본 — qagen 에서, sha 대조」).

이 폴더 아래 파일은 `tools/qagen/src/pmodel_qagen/` 의 같은 상대 경로 파일과 **바이트가 같다**(이 `__init__.py` 하나만 respgen 것) —
qakit 의 상대 import(`._vendor.pmodel_gen.factcheck` · `._vendor.pmodel_verify.qa_roundtrip`)가 그대로 풀리도록 qagen 의 짜임을 옮겼다.
qagen 은 동결(respgen.md §35.2 ②)이라 원본이 바뀌지 않는다 — 바뀌면 대조 시험(tests/test_qgen.py `test_qagen_copies_identical`)이 잡고,
사본 지문은 산출 머리 rule_versions·logs/contract_constants.json 의 `qagen_copy` 에 실린다(qgforms.QAGEN_COPY_FILES).
"""
