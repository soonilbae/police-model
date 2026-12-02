---
name: feedback-preflight-per-init
description: 학습 run 에 새 출발(init — CPT 병합본·지점)을 배선할 때 출발 전 점검 run 도 그 출발마다 하나 더해야 함 — 레시피 시험은 계보만 봐서 못 잡음
metadata:
  type: feedback
---
2026-12-02 D2-0891: 5% 파일럿 loracpt(init = 사전학습 병합본)가 기반으로 잰 점검을 받아 시작 전 preflight_mismatch(model_config_sha256). sft.md §35 ② (바)·§36 ③ 이 「Gemma 재저장본은 정규화 모양으로도 어긋남 → CPT 산출마다 점검」을 이미 적었는데 첫 실험 배선이 옮기지 않았다.

**Why:** 레시피 시험 p_preflight_eval_names 는 점검↔run 의 「계보(base|it)」만 대조해 병합본·반입본을 같다고 봄 → 누락이 GPU 직전까지 숨음.
**How to apply:** init 이 반입본이 아닌 학습 run(병합본·init_points)을 배선하면 그 init 으로 점검 run 을 더하고 preflight 를 그 산출로(배선만·plan_stage 전후 덤프로 기존 열쇠 불변 확인). 정규화 확장(코드)은 임계 경로에서 고르지 않음. 관련 [[feedback_prep_branch_key_dump]]
