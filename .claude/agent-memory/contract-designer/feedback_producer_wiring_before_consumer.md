---
name: feedback-producer-wiring-before-consumer
description: 「생산 단계 배선 + 혼합 입력 연결」 지시가 「기존 run_key 불변」과 부딪칠 때 — 생산 단계만 실키, 소비 줄은 주석; HEAD 사본 열쇠 덤프 절차·소요; errors.py 사본은 시험이 안 봄; Q2 번호는 작업 문서까지 grep
metadata:
  type: feedback
---
2026-11-30 문서·선언 정정 묶음(G-w 일부 — trainset general 여섯 단계)에서.

1. 지시가 「mix 단계 입력에 연결」과 「기존 단계 run_key 불변 확인」을 함께 줬다. sft_main 은 첫 Gemma SFT 가 읽는 혼합(sft-mix-qwen3-4b)이라 human 에 승인 전 산출을 넣으면 열쇠가 바뀌고 단계 전체가 「막힘」 → 사람 결정(D2-0826 ④ 다음 실험부터)과도 어긋남. **생산 단계만 실키 + 소비 줄은 「되살리는 길」 주석**(precedent-exam 보류 꼴)으로 두고 보고에 밝힘.
2. 열쇠 비교: `git archive HEAD recipes tools packages` → 사본에 pmodel.toml(output/corpus 절대경로, work 는 scratchpad) + config.local.yaml 복사 → plan_stage 덤프 스크립트(도구 거름: trainset,mix 60 run)가 **5분 남짓**(20초 아님 — run 수·입력 해석 비례). status 는 미실행 단계면 ready→ready 라 열쇠를 못 보여 줌.
3. tool.toml [errors] recovery·주석 고침은 run_key 불변(㉠). errors.py 사본 차이는 `pmodel_mix.toolspec.copies_diff()` 만 잡고 계약·도구 시험은 안 잡음 → 보고에 「--sync-copies 필요」.
4. 새 Q2 번호는 open.md 만 보지 말고 `grep -rn "Q2-24x" docs work` — Q2-243 은 work/team 분석 문서·장부 D2-0717 이 이미 썼음.
5. scratchpad 에 다른 회차 파일(base·before_*)이 섞여 있음 — 내 파일은 이름에 회차 표지를 붙임.

**How to apply:** 배선 회차에서 소비 쪽 연결 지시를 받으면 그 소비 단계가 지금 도는/곧 돌 실험의 입력인지 먼저 grep. 관련 [[feedback_check_stage_refs_and_shared_config_subtree]] [[feedback_prep_branch_key_dump]] [[feedback_same_name_alias_is_wiring]]
