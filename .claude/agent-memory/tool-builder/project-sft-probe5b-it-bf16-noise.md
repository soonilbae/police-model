---
name: project-sft-probe5b-it-bf16-noise
description: 2026-12-02 sft ⑤b (ⅱ) 실패 진단(D2-0910) — 결함 아님, Gemma-4-12B-it bf16 잡음; 경로 가르기 하네스·잡음 바닥 재는 법·전체 재현이 run 수와 정확히 같았음
metadata:
  type: project
---
- 결론 (B): 학습 경로 채점 코드는 fp32 몸통이면 기준과 비트 같음(ah) · LoRA(B=0)·FSDP 2/3순위는 평문 bf16 과 비트 같음 · 뒤집힘은 단일 장 autocast(잔차 fp32)부터 문턱 초과. 전체 재현 155·5 = run 과 정확히 같음.
- **잡음 바닥 재는 법**: 같은 코드·같은 자료형에서 배치 모양만 바꾼 쌍(b→b1)이 기준→학습 경로와 같은 비율로 큰 간격 뒤집음 → 「구조 차이 0 대조」가 결함/잡음 판정의 핵심. fp32 끼리(a→a1)는 최대 0.039 nat.
  **Why:** 기초 모델(§15.37)은 뒤집힘 최대 간격 0.54 였으나 지시 모델은 8.39 nat — 모델마다 bf16 민감도가 크게 다름. **How to apply:** 자료형 문턱 문제를 볼 때 모델이 바뀌면 이 쌍부터 잰다.
- 하네스: work/tool-builder/2026-12-02_probe5b/probe5b.py(경로 a·ah·a1·b·bn·b1·b16·b16s·c·d·e, 자기 자신을 순위 프로세스로 띄움) — 묶음 번호로 부분 집합(묶음 = 2,048 줄, 줄 번호//2048).
- 매개변수 bf16 이면 HF Gemma embed_scale 이 62.0 으로 반올림(정의된 동작, 비율 영향 없음).
- 설계자 몫: TRAIN_BIG_FLIP_SHARE 재정 또는 (ⅱ) 를 「학습 경로 대 평문 bf16」 비트 대조로 바꾸는 선택지.
[[feedback-bf16-batch-shape-noise]] [[feedback-suspect-your-own-metric]]
