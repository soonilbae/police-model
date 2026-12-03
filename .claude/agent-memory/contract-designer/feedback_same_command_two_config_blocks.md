---
name: feedback-same-command-two-config-blocks
description: 같은 명령의 run 들이 서로 다른 설정 덩이를 읽으면 [config_reads] 조건 처분이 아니라 새 명령(§31.4 선례) · 정제 legal_identity 는 병합 사건번호를 안 펼침 · 115 사건 종류엔 세부 꼴(형사_교통 등)
metadata:
  type: feedback
---
1. mix `[config_reads]` 는 spine 이 아니라 **mix 코드**(`pmodel_mix/configreads.py`)+pmodel-testing `mix_reads` 사본. 「명령 하나 = 설정 값 하나」 전제라, 한 명령의 run 둘이 다른 덩이를 읽으면 어느 처분이든 다른 run 이 깨짐(MX-rel Q-rel-1, 2026-12-03).
   답 = **새 명령**(mix.md §31.4 `sft-instruct-start` 선례 — 레시피 `command:` 는 리터럴이라 갈래 가름의 정당한 자리). run 조건 처분(when/unless)은 배선 빠뜨림을 조용히 통과시키고 사본 둘이 새 문법을 배워야 해 기각. 판 산출이 아직 0 이면 판 안 정정.
   **Why:** 처분을 더할 때 그 명령의 모든 레시피 run 을 안 봐서 구현 회차가 막힘. **How to apply:** 새 설정 덩이를 read 처분으로 둘 때 `grep "command: <명령>"` 로 모든 run 이 그 파라미터를 받는지 먼저 본다.
2. 원천 간 같은 판결 확인: 정제 `dedup.legal_identity` 정규식은 「2009다10638,10645」를 한 덩이로 묶음 → 집합 포함이 거의 안 걸림(80 쌍). 펼친 집합(`case-set-1`)으로 1,849 쌍 더 확인, 모두 선고일 같음 ㉠.
3. 115 `사건종류명` 엔 세부 꼴(형사_교통·가사_이혼·제조물_책임_민사 등) — 규칙 값 목록을 짤 때 원천 칸 값 분포를 Counter 로 먼저 센다(남이 준 수 2,594 vs 실측 142).
관련 [[feedback-mix-line-split-and-rewrite-inputs]] [[feedback-relevance-pilot-sampling-and-owned-prefix]] [[feedback-rule-criteria-from-source-fields]]
