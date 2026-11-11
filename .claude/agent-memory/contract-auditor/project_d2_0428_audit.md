---
name: project-d2-0428-audit
description: 2026-11-11 D2-0427~0429 계약 회차(final_aux 이름·열기, easy render-2, 장비 값 config 한 곳) 감사 FA1~FA13; FA1 봉인 1회=run_key 하나라 최종 평가에서 모델 둘 이상 불가; 다음 FA14
metadata:
  type: project
---

2026-11-11 작업트리(c4169cd + 미커밋 계약 문안) 기준. 코드 미구현 회차 — 어긋남은 문서·선언 사이와 코드 구조 제약.

- FA1(높음) sealed.spent: 같은 tier·suite 에 다른 run_key 토큰 있으면 거부 + recipe.py:204 tier 당 여는 단계 하나 + each_model 펼치기 → 최종 평가에서 B0·B1 등 둘째 모델은 final_heldout/final_aux 를 못 엶. 옛 설계 토큰 범위 {A1,B0,B1×2,B2×2}(decision.yaml:75)와 충돌. pre-existing 이나 D2-0428 보고 규칙이 전제.
- FA2 final_aux 열기 = final_heldout 열기 결정의 「존재」만 봄(같은 모델 집합·실제 열림·supersede 미정).
- FA3(방향) cpt gpus·gpu_memory_gb·headroom_share 가 params_hash·run_key 에 듦(cache_ignore 는 log_level 뿐) → 인프라 바꾸면 산출 바이트 같아도 cpt 전부 새 키. config 머리 주석은 headroom 을 새 장비에서 바꾸라 함.
- FA4 cpt.md §14 머리·config 머리 「도구 기본값에서 정하지 않음」 vs §14.2 기본 0.10.
- FA5 D2-0429 장부 「eval 도 그 값을 받음」 vs 계약 eval 은 안 받음; 이번 회차 설계 범위 결정(D2-0430 등) 장부 행 없음.
- FA6 현행 미갱신: architecture:270(report 접근 장부·「final_heldout 은 여기서만」)·:785(gate_once 제외), plan:68·138·285·366, status:33, tools/eval/README:7, tools/cpt/README:7(90%), .claude/agents/spine-builder.md:17, spine §5.6 frozen 문단.
- FA7 D2-0427 잔재 「채점형 2과제 사람 결정 대기」: eval.md:272, architecture:774, ingest.yaml:79, ingest.md:1077, plan:178.
- FA8 pbench §18.13 ⑦ 누락: eval 시험(test_eval.py·test_eval_te.py), pbench 시험(PB-07), tests/vslice VL-08, recipe-tiny/config.yaml:27, core cli.py:41 EXIT_CODES, gates.py opening_*; 시험 이름 오기 test_dev_errors_match_declaration(ingest 전용 — pbench test_toolspec_parameters_and_copies, cpt test_toolspec_and_copies_match_declaration). cpt §14.6 누락: README·[compat] 주석.
- FA9 open.md Q2-149 「types.toml tier 이름은 구현 회차」 vs 이번에 고침; spine §5.1·cpt §2 표 구현 전 표시 없음.
- FA10 verdict.md:60·69 「gate_once→final_aux」 vs pbench ⑦ 「verdict gate_once 는 판정 몫, 이름 변경 대상 아님」.
- FA11 easy 재실행 장부 3 vs eval §15 다섯.
- FA12 config compute.this_server_scope: all_stages(본 학습도 이 서버) vs main_training_site undecided — 머리 「고칠 키 목록이 전부」에 빠짐.
- FA13 easy 의 채팅틀(from_tokenizer) 렌더 미정.

**How to apply:** 재감사는 FA1·FA3·FA5 먼저. 통과: 420/1,000 수치, final_aux 뜻 6곳 일치, render-2 옛 뜻 잔재 없음, 1−0.1==0.9 부동소수 동일, ledger gate_once 0건.
