---
name: project-stage3-impl-audit
description: 2026-11-06 단계 3 구현 1·2회차+레시피 연결(D2-0394·0395) 설계 부합 감사 IM1~IM15, 다음 IM16; SW1·2·4·5 해소, SW6·8 열림
metadata:
  type: project
---

2026-11-06 master 8233d12 기준. 구현자의 「계약과 다른 점」(spine 5·verdict §11·ckpt §14)을 a 문서 고침 / b 코드 고침 / c 사람 결정으로 분류해 보고.

- IM1 spine.md 에 단계 3 spine 몫(each_model·_model/_empty·use 3값·`[commands.<명령>] network` AND 규칙·gate_change refs {gates}·gates.opening_ok) 절이 없음 — 정의가 ckpt.md §13.1·architecture ⑫ 에만. spine.md:280·architecture:814 「단계가 network_stages 에 있을 때만」은 코드(runner._env AND 규칙)와 낡음, spine.md:356 refs 「gate id」 낡음. [commands] 표는 architecture §6.2 tool.toml 틀(411~416)에도 없음.
- IM2 types.toml `verdict_record` + static.py `_NEUTRAL_IDENT` 예외 — spine.md:358 D2-0143 이 같은 낱말을 `outcome` 으로 개명한 선례와 반대. 산출물 아직 없어 개명이 가장 쌈(b).
- IM3 recipe.cfg_get 점 경로 + cli.cmd_show("config") 가 config_origin 잎마다 cfg_get → config.local.yaml 로 `qwen3.5-…` 이름 칸을 덮으면 KeyError(㉠ _leaves+cfg_get 로 재현). recipe.py:409 startswith(key+".") origin 라벨 충돌 가능(낮음).
- IM4 「each_model 단계에 flows override 금지」 코드·시험 없음(flows.apply_overrides 가 모든 run 에 같은 ref 를 덮음). 지금 each_model 도구는 MODEL_ROLES(init·model·model_native)를 안 받아 도달 불가.
- IM5 verdict holdout.py 잠정 규칙: polqa_v1 단위는 eval-v0 에서 reason=eval_source(분할 없음)라 전부 gate_once 로 셈 — holdout.polqa_split.gate 와 개수 대조 없음. issue_polarity·statute_article 는 source 이름이 없어 input_invalid 로 안전 실패.
- IM6 ⓪-a 타당도 약화(c): 긍정·부정형 차 report_only(문턱 값 없음), 시점 분리 부호 반전 = 반대편 0 배제, time_split 칸 없으면 검사 생략(`칸이 있을 때만`) — 검사가 조용히 꺼지는 길. 옛 규칙 문서의 회상형/적용형 반전은 계약에서 이미 빠짐.
- IM7 judge scores 입력이 eval_results 타입(자리표시) — 실제 eval_results 는 prompt 글 포함·gate.jsonl 없음.
- IM8 ckpt.md 계약 문안 낡음: §13.2 exit 4(코드 1; toolspec 은 {1,2}, spine.md:283), postcheck 이름 `receipt.files_recount`·`gate.recompute`(→ ckpt.*), §11.1 model_family 「HF config 에서 결정적」·chat 역할. §14.2 1·2 는 §13.3·13.4 가 이미 고쳐져 「계약과 다름」 문장만 낡음.
- IM9 doc_sep: 등록부 실제 후보 항목에 tokenizer 칸 없음 → 전부 eos 폴백(Qwen3.5-9B tokenizer_config eos=<|im_end|> ㉠ 캐시 읽기; D2-0189 ⑩ 은 <|endoftext|>). model_family 폴백 = 어댑터 이름(korean-strong-1·cross-family-1 은 family null).
- IM10 verdict prereg.md(사람이 서명) 템플릿 prereg.py 에 반말 꼬리 5곳·내부 식별자·결정 번호·「게이트」 낱말, 쉬운 요약 없음.
- IM11 types.toml 새 타입 5 의 「구현 전」 주석 ×5(721·735·749·836·850), oc.json 키 config_used·task_shape 가 주석에 없음.
- IM12 architecture §4 verdict 행 없음·「도구 13개」(architecture:69·133, status:84)·plan:181 「자리는 사람 결정 대기」·recipe.yaml:1005 승인 별칭 760412bba16d(실제 027266b774e9) — SW3·SW8 잔존.
- IM13 verdict VD-12(사본 sha 대조) 시험 없음 + §11 에 미구현 기록 없음(pbench·eval 에 stats.py 사본 없음).
- IM14 research 흐름만 반입 사슬 편입 — sft_only·eval_only 는 반입 사슬 없음; decide·show 가 흐름 단계만 훑는 한계.
- IM15 SW6 spine.md §5.5 자동 승격 「걸리는 것이 모두 PASS」가 게이트 없는 역할(공허 참)을 말하지 않음 — 코드(registry._gate_problems)는 「판정 기록 없음」 거부 → 토크나이저 짝 게이트.

해소 확인: SW1(시험 둘)·SW2(D2-0395 장부 행 생김)·SW4·SW5(§13.3·13.4 고쳐짐). 숫자 ㉠ 재계산: 감사 강등 표·1−0.975^K·mid-p 4값 모두 문서와 일치.
시험 ㉠: pmodel-testing 계약·타입·도메인어휘·구조·p1_close 중 ckpt/verdict/types 관련 149 통과, pmodel-core test_stage3_spine+gates_impl 85 통과(derive·hwp2md·mix·pbench·prep 의 tool_version 시험 5건은 내 PYTHONPATH 에 그 도구 src 가 없어 나온 환경 실패).

**How to apply:** 재감사는 IM1·IM3·IM5·IM6 먼저. (c) 로 올린 것은 IM6 하나(타당도 검사 세 갈래).
