---
name: feedback-it-variants-graft-tolerance
description: 지시 출발 변주·어댑터 이식(R2)·⑤b 허용값 정정 회차(D2-0915 뒤) — 넓히는 허용값은 판 안 정정, 이식 명령은 어디에도 없음(cpt graft 문안), 채점 단계 run 다섯 고정 시험
metadata:
  type: feedback
---
2026-12-02 회차(cpt.md §15.43·§15.44 · sft.md §42.27)에서 확인한 것.

1. **허용값을 넓히는 상수 변경은 판 안 정정**: contract_version 은 run_key 에 들어 올리면 끝난 cpt·sft run 이 전부 낡음. 옛 통과 산출은 넓힌 규칙에서도 통과 → 판 올림 까닭 없음. 판정 규칙을 바꿀 땐 report 에 `rule` 칸을 두고 사후 검사가 기록된 rule 로 다시 내게(옛 산출을 새 규칙으로 떨어뜨리지 않음). 넓히면 무엇을 못 잡게 되는지(음성 대조 중 부분 결함)를 문서에 정직하게 적을 것.
2. **「어댑터를 학습 init 과 다른 init 에 얹기」 명령은 없음**: cpt·sft 는 학습하며 병합, ckpt 봉인, eval 은 병합 가중치만. 최소 길 = cpt 새 명령 graft — 산출 init.from_content_id = 새 init 이면 types 의 checkpoint.lora_merged 가 그대로 뜻이 맞아 types.toml 무변경. sft 가 내면 training 꼴(kind)이 갈림. 미구현 명령이라 레시피·흐름은 주석 초안.
3. ㉠ Gemma 기반(=CPT 산출) 대 지시 토크나이저: 어휘 262,144·added 24 같음, 병합 규칙 기반에만 1줄, post_processor 다름(BOS), model/config.json 은 두 반입본 같고 CPT 내보내기만 다름.
4. 배선 시험 check_it_wiring 이 `ev_sft_pilot5_it_gemma` run 을 정확히 다섯으로 고정 → 변주 채점은 새 단계. 이제 점검 단계 probe @v1 고정은 풀려(D2-0913) 점검 run 에 @v2 를 넣어도 시험 통과.
5. `pmodel status --stage X` 단계 하나가 이번엔 18초(전 회차 수 분) — 전후 확인은 dump.py(833 run 2분)가 정본.

**How to apply:** 허용·문턱 조정 지시가 오면 1, 사전학습 산출을 다른 모델에 옮기는 지시엔 2·3, 지시 출발 단계에 run 을 더할 땐 4 를 먼저 grep. 관련 [[feedback-pilot-variant-separate-stage]] [[feedback-it-start-pilot-probe-version]] [[feedback-v2-tool-contract-bump-mechanics]]
