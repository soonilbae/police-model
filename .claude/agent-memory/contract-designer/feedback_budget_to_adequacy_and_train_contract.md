---
name: feedback-budget-to-adequacy-and-train-contract
description: 「고정 예산 대신 필요 토큰 계산·적정성 점검·사람 확인」 같은 결정을 계약으로 옮길 때 — 점검 항목을 단계별로 가르는 법(장비 값은 자료 단계에 넣지 않음), 사람 확인 = 산출 승인, 같은 원천 키 안을 가르는 판정 칸, 학습 중 경보를 cache_ignore 로 두는 이유
metadata:
  type: feedback
---
2026-11-20 사전학습 계획 반영(D2-0562·D2-0563 → mix.md §27·cpt.md §15)에서 정한 설계 방식.

1. **점검표를 한 도구에 몰지 않는다**: 「장비 소요 시간」은 모델·장비에 달림 → 장비 값을 혼합(mix blend) 파라미터로 받으면 장비를 바꿀 때마다 학습 자료가 낡음. 자료 쪽(필요 토큰·원천 몫·반복·망각 위험)은 blend measure, 장비 쪽은 학습 도구의 출발 전 점검(preflight)이 실측하고 자료 쪽 요약을 옮겨 적어 한 화면.
2. **「사람 확인」 = blocking 게이트 없는 산출의 `pmodel decide` 승인 + 하류가 `@approved` 만 읽음**. 학습 run 이 승인된 점검 산출을 입력으로 받게 하면 확인 없이 시작 못 함(정체 대조 precheck 로 같은 설정인지).
3. 쏠림 「경고 문턱」 같은 값은 결정에 없으면 만들지 않는다 — 표로 보이고 사람이 읽음(정하면 Q2).
4. **같은 원천 키 안을 가를 때**(행정규칙 본문·첨부 = 둘 다 source `admrul`): 원천 쪽 칸 `metadata.extractor.tool = hwp2md` 로 판정(표본으로 ㉠ 확인), 그룹 표 원소를 `{source, field, equals}` 로 넓힘. 칸 없음 = 「맞지 않음」(본문은 칸이 없는 게 정상 — 장르 표의 「키 없음 = 거부」와 구분).
5. **mix 저장소 config 를 쓰는 시험**(test_blend_mix 가 repo 의 epochs_group·epochs_max 를 읽음) 때문에 mix 소유 잎 값·꼴 변경은 주석 제안으로 두고 구현 회차에 실키(코드와 같은 커밋).
6. 학습 중 경보(망각)는 멈출 뿐 산출 바이트를 안 바꿈 → 파라미터 통째 cache_ignore, 사람이 「인정 지점」을 config.local 에 적어 같은 실행 열쇠로 부분 산출에서 이어 감. 경보 계기는 eval 이 미리 렌더한 문항(우도만 셈 — 렌더 규칙을 두 도구에 두지 않음).
7. 레시피는 덩이에 잎을 끼워 넣지 못함(cfg_get) → 탐침으로 바뀌는 값(정점 학습률)은 schedule 덩이 밖 독립 파라미터, 두 자리 동시에 오면 거부.
8. cf1 시험 선언(NEW_KEYS·CHANGED)은 contract-designer 가 맞추는 선례(2026-11-16·17·20) — 보고에 명시.

**How to apply:** 사람 결정이 「기계 판정 → 보고 + 사람 확인」으로 바뀔 때, 그리고 본 크기 학습 계약을 넓힐 때. 관련 [[feedback-addon-key-and-shared-checker-fit]] [[feedback-recipe-literal-params-each-model-split]] [[feedback-config-value-frozen-by-split-test]] [[feedback-unread-config-guard-design]]
