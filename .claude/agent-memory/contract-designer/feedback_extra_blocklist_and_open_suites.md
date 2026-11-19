---
name: feedback-extra-blocklist-and-open-suites
description: 봉인 도구를 못 고칠 때 학습 차단을 넓히거나 떼어 둔 몫 평가 묶음을 지을 때 — mix blocklist_add 가 이미 자리, pbench 재실행은 막힘, Edit 에 잘린 줄 붙여넣기 함정
metadata:
  type: feedback
---

2026-11-19 최종 평가 넓히기 계약(eval.md §21, D2-0544)에서 확인한 것.

1. **학습 차단 확장은 새 생산자 + mix `blocklist_add`**: mix 는 이미 `blocklist_add`(여럿·파생 층만·blend/sft/rl 필수)를 가짐 → 생산자만 새로(eval `trainblock`, id 층 0). pbench `final` 재실행은 봉인 단계 낡음 + 외부 원천 subset 의 연도를 읽어 gate 를 다시 구해 `gate_ids_fixed` 거부 위험, `holdout_dev` 는 id 층·「정본 아님」 거부 기록·평가 목록 미등록으로 막힘.
2. **문서 쪽 겹침은 따로**: prep cross `eval_qa` = 평가 목록(id-registry-eval-v0) 입력 그대로라, 새 벤치를 넣으려면 봉인 도구 새 판 + clean-marks 재실행(하류 전부 낡음) → Q2 로.
3. **벤치 목록 완결성은 config 목록 말고 폐포 시험**: sources.toml 평가 전용 행(train=deny) ∧ 켜짐 ⊆ 레시피 run 입력 — 값의 집 하나.
4. 다른 도구 config 를 읽을 때는 **잎 단위**(trainset.rule_calc 덩이째 읽으면 per_rule_max 변경에 고정 묶음이 낡음).
5. **Edit 함정**: `cut -c` 로 잘린 화면 줄을 old_string 으로 쓰면 부분 일치로 줄이 갈려 꼬리가 새 블록 끝에 붙는다 → 긴 주석 줄 뒤에 넣을 땐 다음 줄 머리를 앵커로 쓰거나 python 으로 줄 단위 삽입, 끝나면 `diff HEAD` 의 `<` 줄 0 확인.

**How to apply:** 봉인 산출을 건드리지 않고 학습·평가 경계를 넓히는 계약에서 먼저 소비자에 덧붙는 역할이 있는지 본다. 관련 [[feedback-sealed-inputs-and-self-ref-loops]] [[feedback-sealed-lineage-tool-extension]] [[feedback-no-delegation-and-comment-only-config]]
