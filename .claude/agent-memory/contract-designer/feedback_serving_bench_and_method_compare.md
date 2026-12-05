---
name: feedback-serving-bench-and-method-compare
description: 생성 엔진 서빙 벤치·방식 비교 계약(QG-eff 2026-12-05)에서 굳힌 함정 — 정적 조각·엔진 수 많은 소표본·쌍둥이 run·each_model 팔·시각은 내용 밖·계획 의존 분모
metadata:
  type: feedback
---
1. respgen `qgrun.work` 는 요청을 batch 개씩 잘라 조각마다 generate(max_num_seqs = batch) → 조각 안 꼬리 대기, 재채움 없음. 처리량 손잡이 1순위는 「연속 채움」이고, KV 가 묶인 31B TP1 에선 동시 상한만 올리면 선점만 늘어 TP2·KV 자료형과 같이 봐야 함.
2. 소표본(24 청크)을 엔진 8 에 나누면 덩이가 배치를 못 채워 단가가 과대 — 벤치는 run 마다 엔진 1, `CUDA_VISIBLE_DEVICES=<장> pmodel run … --run <id> --limit N` 을 run 별로 동시에(선례 chain_v5 · `--jobs` 는 장을 안 나눔).
3. 같은 설정 재현 실측 = 설정 잎이 같고 run id 만 다른 두 run(run_id 가 run_key 에 들어 spine 재사용을 피함, 도구 본문엔 없음) → 내용 파일 sha + qg-compare. qverify 는 each_model 이라 run id = 모델 이름 → 팔은 단계로 나눔.
4. 실행 시각·선점 같은 기계 기록은 measures·비용 줄에만 — `qgen.json` 머리(cost 칸 포함)는 내용 바이트라 넣으면 재현이 깨짐.
5. 덩이를 「요청 R 개씩 고정 + 대기열」로 하면 바이트가 엔진 수와 무관(num_engines 를 본문에서 뺄 수 있음) — 길이 예측 균형(LPT)은 엔진 수에 매여 오히려 나쁨.
6. 계획을 바꾸는 팔(계획 생각 끔)은 계획이 분모를 정하는 포괄률(touched_share)을 기울임 → 판정은 계획과 무관한 분자(채택이 닿은 서로 다른 근거 문장 수)로, touched_share 는 보고만.
7. 「결과 전 고정」 값(생각 예산)은 호출 장부 `calls` 의 think_tokens 분포로 직접 재서 규칙(p75 → 256 올림)과 값을 함께 적음 — zstdcat | python3 -I 로 몇 초.
8. 채택에 영향 없는 절감(CPT 재풀이 표집)은 마지막 단계라 앞 단계 바이트가 같음 → 품질 비교 대신 바이트 대조로 채택, 비교 팔 모두에 같게 걸어 GPU 귀속을 단계 시간으로.

**Why:** 이 회차 코드 읽기에서 드러남 — 그대로 벤치했으면 대량 단가를 못 재거나 재현 시험이 spine 재사용으로 무의미했음.
**How to apply:** 엔진 처리량·서빙 설정·생성 방식 비교 계약을 짓을 때. 관련 [[feedback_qgen_multi_command_traps]] [[feedback_cost_unit_denominator]] [[feedback_prep_param_before_answer]]
