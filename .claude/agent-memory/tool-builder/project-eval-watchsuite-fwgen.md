---
name: project-eval-watchsuite-fwgen
description: eval FW-gen(watchsuite — 망각 감시 생성 채점 eval_suite): HAE-RAE 질문 안 보기 목록·같은 보기 108·MMLU-Pro llm_assisted 출처·YAML off 함정·final_qc.seed 주석뿐
metadata:
  type: project
---

eval FW-gen 회차(2026-11-22, eval.md §31): watchsuite.py·watchflow.py·rules/watchsuite.json(ws-1), 시험 test_eval_watchsuite.py·test_eval_a0_prep.py.

**Why / How to apply:**
- **eval_suite 타입 검사(item.answer_not_in_prompt·answer_in_options)가 반입 벤치를 그대로 못 받음**: HAE-RAE 반입 질문 글은 원천 질의 틀 그대로(「### 선택지:」 보기 목록 + 「### 정답:」 + 파이썬 목록) → 1,530 전부 정답이 질문 안. 표지 줄부터 잘라 해결(보기 목록 대조 조건). 같은 보기 둘 108(7%)은 자료 결함 → 뺌. 반입 qa_jsonl 을 eval_suite 로 옮길 땐 이 두 검사부터 실데이터로 세라.
- **MMLU-Pro 반입 origin_method = llm_assisted 전부** — item_origin 을 human 으로 적을 수 없음(derived 로 매핑, 계약 질문). 다른 벤치는 human. 출처 칸을 옮기는 도구는 원천별 origin_method 분포를 먼저 세라(합성 fixture 는 모두 human 이라 못 잡음 — 실데이터 건조 실행이 처음 잡음).
- **spine 은 PyYAML safe_load(YAML 1.1)** — config 에 `thinking: off` 를 따옴표 없이 쓰면 False. 문자열 Literal 파라미터를 config 잎으로 받을 땐 off/on/yes/no 함정을 시험으로 박아라.
- config `eval.final_qc.seed` 는 주석(제안)뿐 — probe·watchsuite 의 qc_seed 배선에 실키 필요(배선 회차 몫으로 보고).
- 레시피 run 에 리터럴 자리가 없으니 「어느 벤치」 같은 선택은 입력(원천 하나 → 묶음 하나)으로 정하면 config 잎이 필요 없음.
- 워크트리 시험: envs 링크 없으면 train-hf 시험 23 이 조용히 skip — 링크(`ln -s /DATA/police-model/envs envs`, git 무시됨) 뒤 다시.
[[project-eval-probe-efp]] [[project-eval-gen-v1v2]]
