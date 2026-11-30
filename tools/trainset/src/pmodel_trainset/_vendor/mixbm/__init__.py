# SPDX-License-Identifier: Apache-2.0
"""mix 규칙 `bm-1`(차단 대조 재료 — docs/tools/mix.md §26.2)의 **기계 사본** — blockmat.py·norm.py 는 tools/mix/src/pmodel_mix 의 같은 파일과 바이트 같음.

trainset `general`(계약 §21.7)이 사용자 발화마다 차단 열쇠를 혼합과 같은 읽기로 짓는다. 원본이 바뀌면 사본 대조 시험이 실패해 알림
(tests/test_trainset_general.py — MX-B7 과 같은 꼴). 손으로 고치지 않는다 — 원본을 고친 뒤 다시 복사한다.
"""
