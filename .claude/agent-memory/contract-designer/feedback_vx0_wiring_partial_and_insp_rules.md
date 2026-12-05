---
name: feedback-vx0-wiring-partial-and-insp-rules
description: 끝점 비교 단계(같은 잎 다른 단계) 배선 함정 — 도구 열쇠·부분 산출 폴더엔 단계·산출 이름이 없음, focus 시트는 compare_report 불가, 판 2 반입은 judge_instructions 거부
metadata:
  type: feedback
---
2026-12-05 VX-wire(D2-1303)에서 확인 ㉠:

1. **spine run_key 는 stage 이름을 넣지만(recipe.py comp "stage"), 도구 derivation_key 와 `_partial/<열쇠>/<명령>` 은 입력+파라미터+소스만** — 같은 잎을 읽는 새 단계(끝점만 다른 비교 run · 동시 상한만 다른 run)는 부분 산출 폴더를 공유. 끝난 run 의 폴더는 지워지므로 위험은 겹쳐 띄울 때뿐 → 레시피·계약에 「차례로」를 적음. 캐시 적중(F.cached)은 산출 이름으로 걸러 안전.
2. **기준선과 글자 같은 배선 확인** = load_bundle + cfg_get 로 (풀린 params, consumes, each_model) 튜플을 기준 단계와 == 비교(몇 초).
3. inspect-sheet `focus_ids` 는 compare_report·mass·quality_from 과 함께 거부 · 뽑기 몫 칸은 여전히 필수(값은 쓰이지 않음 → 같은 표본의 기존 잎 재사용). 판 2(qg-insp-2) 반입은 `judge_instructions` 를 거부(판 3 만).
4. `test_local_teacher_wiring` 은 `max_model_len` 잎을 읽는 respgen run 의 **레시피 순서** 닫힌 목록 — 조율자가 단계(qgen_bench_serve2)를 더하면 깨짐.
5. 회차 중 조율자가 같은 config 파일을 고치고 `git add` 하면 내 편집도 함께 스테이징됨 → 보고에 적음.

**How to apply:** 「같은 입력·같은 규칙, 끝점(기계 값)만 다른」 비교 단계를 배선할 때. 관련 [[feedback-endpoint-auth-scope-traps]] [[feedback-qty-wiring-filter-values]] [[feedback-qg-tally-sample-wiring]]
