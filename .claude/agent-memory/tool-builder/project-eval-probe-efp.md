---
name: project-eval-probe-efp
description: eval E-fp/E-fp+(probe·render-3): S.score 호출 바꾸면 EV-10 기준 글·fewshot 닫힌 책 기대가 깨짐·MMLU-Pro QC 층화는 파일 분할 층·실데이터 수·하네스 heredoc 거부 → ed.py
metadata:
  type: project
---

eval E-fp 회차(2026-11-21, 커밋 7707f69, eval.md §30): probe.py·probeflow.py·chatlik.py·rules/probe.json(fp-1).

**Why / How to apply:**
- cli.py 의 `S.score(` 호출 모양을 바꾸면 test_eval_v2 EV-10 의 사본 편집 기준 글을 같이 고쳐야 함(이번엔 `chat=plan.chat,` 한 줄 — 시험 글에도 더함, 보고에 적음).
- test_eval_fewshot `test_precheck_chat_template_checkpoint_not_implemented` 는 「from_tokenizer 체크포인트 닫힌 책 = render-1 그대로」를 기대했음 → render-3 도입으로 선언(thinking) 빠진 재료는 model_declaration_missing. 렌더 동작을 바꾸면 이 시험부터 볼 것.
- heldflow FOREIGN 에 validity 칸이 빠져 있었음(새 명령 칸을 더할 때 forms·held·qc·validity 넷의 남의 칸 거부를 모두 고칠 것; qc·validity 는 일반형이라 자동).
- MMLU-Pro QC 층화(finalqc.stratified)는 metadata.subset(test/validation 파일)로 층 — 결정 「분야 비례」 아님, validation 9 섞임. probe 는 같은 함수를 써서 QC 통과분과 집합을 맞춤(고치면 둘이 같이).
- 실측 ㉠: redux 2,587 · pro 비법률 1,648 · 법 586(+4종 밖 588 unassigned) · haerae 1,530(서술형 672 뺌) · mmlu 1,806+194 · 개발 804 = 9,155 문항·51,313 줄·프롬프트 1,057만 토큰. HAE-RAE 원천 질문 안에 「### 선택지」 가 있어 보기가 두 번 나옴(data-engineer 발견).
- 하네스: heredoc·`cd …/tools/eval && git` 거부 → 편집 정의를 Write 로 쓰고 tmp/efp/ed.py(EDITS 개수 확인 적용). 상태 비교 = tmp/efp/status_cmp.sh(~8분).
[[project-eval-gen-v1v2]] [[project-cpt-c4-preflight]]
