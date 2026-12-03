---
name: feedback-relevance-fix-source-fields-and-leaf-count
description: 재배합 시범 보정(2026-12-03 D2-0970 후속)에서 확인 — 법령 소관부처·019 category 칸이 판정자, 이름 낱말 규칙은 잡음, 고정 몫 큰 표집 보정식, cpt.relevance_pilot 잎 하나 더하면 mix 골든 일곱이 깨짐
metadata:
  type: feedback
---
1. **원천 칸부터**: 법령 정제 문서엔 `metadata.src.소관부처`(law_main 전부), 019 판결엔 `metadata.src.category`(꾸러미 폴더 — 형사 셋·민사 다섯·행정 셋), KCI 엔 주제 칸 없음. 「이름에 경찰·수사… 낱말」 규칙은 재 보니 「군수사령부령」(수사)·「교통시설특별회계법」 같은 잡음이 절반 넘음 → 버림. 법무부 소관 전체는 민법·상법이 커서 부처 목록에 못 넣고, 형사 특별법은 명시 명단(「조율자 확정」)으로.
2. **표집 1.0 등급이 총의 대부분이면 「값 × 목표 ÷ 실현」 보정은 크게 넘침** → 새 값 = 값 × (목표 − F) ÷ (실현 − F), F = 표집 1.0 등급 토큰 + 문답 + 경계. 모집단 어림은 첫 산출 고유 토큰 ÷ 그때 몫.
3. **`cpt.relevance_pilot` 아래 잎(등급·목록)을 더하면 mix 골든 일곱이 실패** — `mix.config_reads` read 차이를 저장소 설정 잎 수 상수(+48)로 단언(Q-rel2-1 (a)). 값만 바꾸면 무사, 등급 하나 = 잎 셋, 목록 하나 = 잎 둘. 설정과 같은 커밋에 test-engineer 고침 필요 — 보고에 시험 이름 일곱을 적음.
4. 열쇠 영향은 `plan_stage` 덤프(5 단계 약 3.5분)로 — 이번엔 시범 run 하나만 바뀜.

**How to apply:** 등급 규칙·표집 보정 회차에서. 관련 [[feedback-relevance-pilot-sampling-and-owned-prefix]] [[feedback_rule_criteria_from_source_fields]] [[feedback-prep-branch-key-dump]]
