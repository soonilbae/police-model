---
name: feedback-diagnose-check-init-before-hypothesis
description: 학습 뒤 점수 하락 진단을 배선할 때 — 파일럿의 init 이 기반인지 지시인지 먼저 보고, 「지시 모델 망각」 가설과 기준(A0m) 해석을 맞춘다
metadata:
  type: feedback
---
하락 진단(감시 넷 채점 등)을 배선하기 전에 그 run 의 consumes.init 을 확인한다. Gemma b0·loracpt 파일럿은 init = 기반(model-ckpt.gemma-4-12b)인데 장부 D2-0902 는 「지시 모델의 객관식 능력을 무너뜨림」으로 읽었다 — 기반 출발이면 A0m(공식 지시) 대비 하락은 망각이 아니라 「기반+작은 SFT 가 공식 후처리에 못 미침」과 섞이고, 1바퀴<2바퀴는 과적합이 아니라 덜 배움과도 맞는다.

**Why:** 2026-12-02 파일럿 진단 회차에서 발견. 기준선 해석이 틀리면 진단 run 이 엉뚱한 가설을 「확인」한다.
**How to apply:** 보고에 해석 주의를 붙이고, 망각 가설을 직접 보려면 지시 출발 같은 몫 파일럿(점검도 출발마다)을 제안. 학습/평가 렌더 대조는 경계 토큰이 special 이면 바이트 일치 = 토큰 일치라 남는 차이는 사용자 턴 글(고정 머리 없음)·응답 길이(객관식 p50 43토큰 vs 지시 모델 출력 328). 관련 [[feedback_preflight_per_init]].
