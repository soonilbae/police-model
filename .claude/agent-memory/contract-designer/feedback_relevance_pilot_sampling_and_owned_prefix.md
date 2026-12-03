---
name: feedback-relevance-pilot-sampling-and-owned-prefix
description: 사전학습 재배합 시범·graft 차이 꼴 배선(2026-12-03 CPR-w)에서 확인 — 고른 문서 표집은 작은 고가치 등급(핵심 법령 38 문서)을 지움, mix 소유 접두 밖 새 덩이로 미구현 잎 실키, blend budget_tokens 는 실현 대조 아님, 전후 덤프 차이는 동시 커밋부터
metadata:
  type: feedback
---
1. **작은 목표로 줄이는 시범에 문서 표집 몫 하나를 고르게 쓰면 작은 고가치 등급이 사라진다**: 법령은 법령마다 본문 문서 하나(㉠ law-clean) → 몫 0.08 이면 핵심 법령 38 중 약 3개만 남아 「4바퀴」가 뜻을 잃음. 등급별 `sample_share`(작은 직접 등급 1.0)를 계약에 넣음. 표집 계약을 쓰기 전에 등급마다 **문서 수**를 본다(토큰 몫만 보지 말 것).
2. mix 는 `[config_reads] owned` 접두 안 잎이 읽히지 않으면 시작을 거부 → 구현 전 새 잎을 `mix.*` 에 실키로 두면 지금 도는 mix run 이 멈춤. **소유 접두 밖 새 덩이**(`cpt.relevance_pilot`)에 두고, 구현 회차가 owned 에 더하며 잎마다 read/other/elsewhere 처분을 하도록 명세. (`cfg_cpt` 보기는 cache_ignore 라 열쇠 불변 ㉠ 덤프.)
3. blend 파라미터 `budget_tokens` 는 「필요 토큰 ÷ 값」 참고 한 줄일 뿐 실현 총 토큰 대조가 아님 → 「총 N 토큰」 결정은 `doc_sample_share` 값 + 첫 실행 `mix.tokens_total` 로 조율자가 맞추는 절차로(blend 실측 약 11분 — 반복 싸다).
4. 원천 칸 실재는 정제 승인 산출을 직접 열어 확인: 판례 원천은 `판례정보일련번호`(판례일련번호 칸 비어 있음)·선고일 `19841226`, 115·행정법 판결은 `판례일련번호`, 115 선고일 `1984-12-26`, 행정법·019 판결엔 사건 종류 칸 없음.
5. 전체 학습 cpt 산출은 fp32 주 가중치를 **bf16 으로 낮춰 저장**(cpt.md §13) → 가중치 차이 이식은 학습 쪽 저장에서 이미 작은 갱신이 0 이 될 수 있음 → measure 에 zero_share·lost_share 를 따로.
6. 편집 전후 덤프 사이에 남의 커밋(D2-0953 take 값)이 들어와 열쇠 5개가 바뀜 → `git log` 로 HEAD 이동부터 보고, 바뀐 run 하나의 components 를 두 사본에서 비교해 원인 칸을 짚는다.

**How to apply:** 시범 크기 줄이기·혼합 규칙 갈래·미구현 도구용 설정 선배치·차이 이식 계약 때. 관련 [[feedback-prep-branch-key-dump]] [[feedback-unread-config-guard-design]] [[feedback-it-variants-graft-tolerance]] [[feedback-status-diff-concurrent-commit]]
