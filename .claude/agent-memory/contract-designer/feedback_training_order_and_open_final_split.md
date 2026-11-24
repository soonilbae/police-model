---
name: feedback-training-order-and-open-final-split
description: 학습 순서 조건(문답은 원문 뒤)은 blend 가 아니라 cpt 가 지킴(cpt 가 문서를 해시로 다시 섞음) · 열린 개발 묶음을 최종으로 옮길 땐 봉인 대신 읽는 자리 목록 시험 · 탐침 점 추가는 목록 끝에
metadata:
  type: feedback
---
2026-11-24 D2-0671·D2-0672(닫힌 책 문답)·D2-0664(505 최종) 반영에서 배운 것.

1. **blend 의 bin 순서는 학습 순서가 아니다** — cpt §15.3 ① 이 구간 안 문서를 `sha256("order:<seed>:<구간>:<dataset>:<index>")` 로 다시 섞고(둘째 시드 갈래 = 이 순서 시드), blend 의 등장 번호·구간 배정도 해시라 「바퀴 2」가 시간상 둘째가 아님. 「문답은 자기 원문을 본 뒤에만」 같은 **학습 순서 조건은 cpt 계약(순서 규칙 판 올림)** 으로, blend 는 「같은·앞 구간에 원문」(풀리는 조건)만 보장. 결정 문구가 blend 만 가리켜도 영향 도구에 cpt 를 넣을 것.
2. **열린(tier main) 개발 묶음을 최종 평가로 옮길 때**: 봉인으로 바꿀 길 없음(봉인은 pbench 가 처음 낼 때만, 이미 조회됨). eval §21.4 떼어 둔 몫 규칙처럼 「읽는 자리 = 기준점 + 최종 후보」 + 출력 접두(`final-pool-`) 조회 기록 + **레시피 시험의 읽는 단계 허용 목록**으로 지킴. 끝난 산출을 낸 단계(a0·소수 예시·시트)는 run 을 바꾸지 말고 주석과 허용 목록에만. 측정 전용 학습 전 모델 단계는 「기준점」이라 지우지 말 것.
3. **탐침 점 추가는 목록 끝에**(크기 순 재정렬 금지) — 정본 목록·사본 지도(p1…pN)·run id(lr1…) 가 위치로 묶여 재정렬하면 기존 run 열쇠·이름 뜻이 바뀜. 레시피 블록 복제는 줄 단위 스크립트(lr3 블록 → lr4·lr5, `lr3`·`.p3`·「셋째」·CUDA 장 치환)로 HEAD 사본에서 만들고 그림자 트리(packages·recipes 복사 + tools 심볼릭)에서 레시피 시험 먼저.
4. 설정 실키를 지금 mix 판이 「읽지 않는 혼합 키」로 거부하지 않게 하려면 이름을 mix 소유 접두(tool.toml `[config_reads] owned`) **밖**에 — 구현 회차가 접두에 더함.

**How to apply:** 순서·위치 조건이 붙은 결정, 개발/최종 묶음 재배정, 탐침 격자 넓히기 때. 관련 [[feedback-sealed-inputs-and-self-ref-loops]] [[feedback-intermediate-final-eval-vs-sealed-once]] [[feedback-cpt-wiring-version-pin-and-arm-copies]]
