---
name: feedback-think-on-teacher-and-leaf-homes
description: 교사 생각 켬 계약·새 잎 자리 고를 때 — Gemma 틀은 content 안 생각 칸을 지움(reasoning_content 칸만 그림), 생각 끔 평가 상한 2048 이 학습 응답 길이를 묶음, mix 소유 접두엔 잎 금지, 덤프 7초, 생각 켬 run 을 고정한 시험 둘
metadata:
  type: feedback
---
2026-12-04 D2-0992 회차(respgen §34 · mix §52·§53 · cpt §15.53 · eval §47 · sft §42.30)에서 굳힌 것.

1. **Gemma-4 채팅 틀 ㉠**(`output/ckpt/model-ckpt.gemma-4-12b-it/*/tokenizer/chat_template.jinja`): assistant `content` 안의 `<|channel>…<channel|>` 는 `strip_thinking` 매크로가 **지운다** → 「생각 칸 그대로 학습」은 글에 넣으면 조용히 사라짐. 틀이 생각 칸을 그리는 길은 `reasoning_content`(또는 `reasoning`) 칸뿐, 마지막 사용자 턴 뒤 assistant 에만. `enable_thinking: true` 면 시스템 턴에 `<|think|>`, 생성 머리에 빈 생각 칸 없음.
2. 생각 글을 **보이는 응답**으로 옮기면 길이 상한이 필요 — 평가 정본(생각 끔) 출력 상한 `GEN_MAX_V1 = 2048` 에 닿으면 생각 끔 채점에서 답 줄이 잘림 → 새 응답 ≤ 1,536 학생 토큰으로 계약.
3. 31B 한 장 문맥 10,240 이 위 한계(16,384 적재 실패 D2-0964) → 생각 켬 갈래의 문맥 하한 규칙은 `seq_len + max_new` 대신 `think_max_new + 1`(프롬프트 상한 = 문맥 − 출력, 넘는 문항은 prompt_too_long 셈).
4. **새 잎 자리**: `cpt.relevance_pilot`·`sft.mix` 는 mix 소유 접두 → 처분 없는 새 잎은 blend/sft 시작 전 `config_key_unread` + mix 골든 잎 수 상수 실패 → 주석 제안만. 접히고 소유 밖이라 안전한 마디: `sft.selfrw` · `sft.gemma_lora`(변주는 `.pilot_variants.<이름>`) · `eval.generation` · `cpt.training`(단 `cpt.training.schedule` 은 학습 run 들이 덩이째 읽음 — 안에 잎 넣지 말 것). 지시받은 새 최상위 마디(`sft.overlay`·`sft.pilot_variants`)는 cf1 선언 줄이 필요해 위 마디로 옮기고 보고.
5. 전수 열쇠 덤프(scratchpad `d992/dump.py` 꼴 — `recipe.plan_stage` run 마다)는 지금 1,258 run 에 **약 7초**(옛 기억의 6.5분보다 훨씬 빠름). 스위치 켠 가정 확인은 `b.config[...]=True` 로 메모리에서만 바꿔 plan_stage.
6. 새 run 을 더하면 깨지는 고정 시험 둘(test-engineer 몫): `tools/respgen/tests/test_engine_context_contract.py::test_local_teacher_wiring`(engine_max_model_len 소비 run 목록) · `tools/eval/tests/test_eval_a0_wiring.py::test_generation_runs_read_string_thinking`(생각 켬 참고 run = `it_think_tune` 하나로 고정). HEAD 기준선은 `git archive` 사본 + 작업 중 시험 파일 복사로 확인(시험이 `__file__` 기준 뿌리).

**How to apply:** 생성 도구에 생각 켬·생각 칸을 들일 때, 그리고 새 config 잎 자리를 고를 때. 관련 [[feedback-two-pass-disposition-as-mode]] [[feedback-teacher-endpoint-wiring-traps]] [[feedback-relevance-fix-source-fields-and-leaf-count]] [[feedback-prep-param-before-answer]]

7. **plan-reviewer 재검토가 같은 회차에 잡은 것**(20261204T075656Z·080351Z): ⓐ 생각 켬 채점은 생각 글 원문을 logs 에도 남기지 말 것(보호 다섯 묶음 — 수·닫힘·잘림·추출 사유만) ⓑ 대조 run 은 `@approved` 말고 `@v<N>` 으로 자료 판 고정 + 출발·망각 문항 content_id 를 대조군 resolved_config 에서 확인, 결론은 「체제 전체 차이」 ⓒ 평가 조각은 학습 표집 **먼저** 공통 후보에서 고정하고 양쪽 학습에서 뺄 것 ⓓ 사실 보존은 최종 답 글만 · 정답 없이 맞힘/정답 제시 경로를 따로 보고 ⓔ 다섯 평가 몫 지문: 봉인 셋은 ㉠ `pbench/near-index-v01@v2`(418·996·1,000) 이 이미 있음, 열린 299·505 는 없어 eval 새 명령이 생산(전수 집계 = 상수) ⓕ 상한·추출 규칙을 함께 바꾸면 같은 생성의 접두로 기여를 가르는 진단 칸을 둘 것.
8. **지문(해시·밴드)만으로는 Jaccard 를 못 셈** — 근접 차단 판정은 ㉠ pbench `gen.near_human`(완전 일치 열쇠 또는 밴드 일치 ≥ 3 · 길이 비 ≥ 0.5 · 짧은 글은 완전 일치만 — `near.py` GEN_MIN_BAND_HITS·GEN_LEN_RATIO) 공용 사본으로 정의하고, 학습 쪽은 지시문을 떼고 「줄기 + 정렬한 보기」로 맞출 것. 검사 주체는 「학습 자료를 최종으로 짓는 mix 명령」 하나(selfrw 는 전달 기록만), 비교 두 갈래는 GPU 전에 공통 허용 id 집합(near-allow)을 함께 읽고 최종 id 집합 sha 로 대조. 대조 불가 기록은 뺌.
