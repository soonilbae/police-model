---
name: trainset-general-ts
description: TS-general(2026-11-30) trainset general·mix G3 끝 — 실데이터 건조 실행은 그림자 루트(모든 도구 링크+_registry·_index 사본), mix 기존 실패 5건, run_key 달라도 compat 로 끝남 유지
metadata:
  type: project
---
회차 TS-general(D2-0825 ①) 끝: 커밋 b18e802(worktree agent-a7ba58d6374e5317e). 원천별 수치는 docs/tools/trainset.md §21.15.

- **건조 실행 방법**: 진짜 출력 루트에 쓰지 않으려면 scratch 루트에 `output/*` 도구 디렉터리를 전부 심볼릭 링크 + `_registry`·`_index` 는 복사. 입력 도구 셋만 링크하면 조상 manifest 를 못 찾아 precheck 가 `upstream.revoked`(모름 ≠ 철회 없음)로 막힘. records·measures 만 써서 post_general 을 돌리면 `artifact.resolved_config` 는 늘 실패(커밋을 안 거쳐서) — 걸러 읽기.
- **mix 기존 실패 5건**(c14c7ce 에서도 같음): test_scale_golden sft 바이트·test_sft_mix 셋(addenda 거름·017 상한 config)·test_mix_rw contract_version 9. 내 변경 탓 아님 — 고치기 전후 sft fixture 산출 해시가 같음으로 MX-G4 를 보였다.
- **낡음**: 도구 코드가 바뀌면 recipe.plan_stage run_key 는 48개 달라지지만 status 는 「끝남(호환)」 — run_key 차이를 낡음으로 읽지 말 것. sft_main 은 위쪽 판례 기출 미승인으로 전후 모두 막힘.
- SQuARe 거절 100% 는 계약 §21.4 ④ 가 예고한 값(수용 응답은 모두 민감 질문) — 자 의심 뒤 계약 원문으로 확인.
