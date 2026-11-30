---
name: feedback-restart-round-draft-and-fixture-leak
description: 「중단돼 재시작(커밋 없음)」 회차 — 작업 트리에 앞 회차 초안이 남아 있음, 검증 후 이어 쓰기 · 도구 시험이 저장소 사람 값을 새어 받아 값 변경 때 통과/실패가 뒤집힘 · bulk→extra 교체 id 대조
metadata:
  type: feedback
---
재시작 지시가 「처음부터」여도 `git status`·파일 시각부터 본다 — 2026-11-30 SFT-contract 재시작에서 앞 회차(API 403 중단) 초안이 sft.md·mix.md·레시피·시험 13 파일에 미커밋으로 남아 있었고, 레시피 시험 102 통과 상태였다. 초안 수치를 내가 다시 센 뒤(㉠) 이어 쓰고, 그 사이 들어온 새 지시(재점검 권고)만 더했다. 남의 미커밋(장부 jsonl 승인 줄)은 add 하지 않음.

도구 단위 시험이 저장소 config 를 읽어 일부 키만 고정하면(mix `sft_fixture.SFT_VALUES` 가 general_ratio 는 덮고 general_source_caps 는 안 덮음) 사람 값 변경이 시험 통과/실패를 뒤집는다 — 「혼합 시험 실패 3」 가운데 하나는 잠정 값에서 통과·복귀 때 다시 실패. 확인법: 스크래치 폴더에 `from test_x import world` 로 fixture 를 빌린 탐침 시험을 써서 원 값/새 값 둘 다 돌림.

교체 규칙(bulk→extra 「extra 가 bulk 자리를 포함」)은 id 로 대조할 것 — 매뉴얼 6,263 가운데 20 건이 extra 에 없었다.

**How to apply:** 재시작 회차 첫 동작 = git status + mtime + 초안 시험 실행. 값 변경 계약을 쓸 때 그 값을 읽는 도구 시험을 grep 해 새는 fixture 를 찾는다. 관련 [[feedback-gemma-sft-contract-hidden-defects]] [[feedback-config-value-frozen-by-split-test]]
