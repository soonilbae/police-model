---
name: feedback-eval-wiring-each-model-tricks
description: eval 단계(평가·관문·probe)를 모델 목록으로 배선할 때 — each_model list 에 이름 하나 키(primary)도 됨, 한 단계에 다른 목록 each_model run 둘, 짝 표는 색인 못 함, 모델 반입 주장은 output/ckpt 로 확인, FX 전체 47분·pkill 함정
metadata:
  type: feedback
---
2026-11-22 A0-w 배선(eval.md §32)에서 확인한 것.

1. **each_model `list` 에 문자열 키 하나도 됨**(`eachmodel._names` — 이름 간접 참조). `base_model.primary`(qwen3-4b-base)로 주 모델 run 하나만 펼칠 수 있다. 한 단계 안에 `list` 가 다른 each_model run 둘(primary + 후보 목록)을 같은 배선으로 두면 갈래 이름이 달라 run 넷으로 펼쳐짐 — 산출 기본 이름 하나(`forgetting-probe.<갈래>`)를 공유.
2. **짝 표(`instruct_pairs[primary]`)는 레시피가 색인 못 함**, `deploy_start` 는 사람 값(null) → 「4B 지시만」 run 을 만들 키가 없음. 모델 이름을 레시피·새 키에 두지 말고 후보 목록 전체로 펼친 뒤 실행 순서에 `--run` 으로 고름.
3. consumes 역할 `model` 이 each_model 이 넣은 파라미터 `model`(등록부 항목)을 덮어씀(recipe.py plan_stage 순서) — 기준점 단계 선례 그대로라 문제 없음.
4. **조율자가 「이미 있음」이라 한 모델 반입도 `ls output/ckpt` 로 확인** — 「8B 는 이미 있음」은 8B **기반**이었고 공식 지시 셋은 모두 영수증 대기였다.
5. 검증 시간: `pmodel status --json` 약 9분 · FX 전체(test_fx_stage_isolation_te) **약 47분** → `-k "fx1 or fx5 or fx3"` 부분만. 포그라운드 명령은 180초 넘으면 뒤로 밀림. **`pkill -f <패턴>` 은 그 패턴이 든 내 셸까지 죽임**(exit 144) — pgrep 으로 PID 를 골라 kill.
6. validity 의 `likelihood` 는 선택 — 안 이으면 (c) 「재지 않음」이 이유로 남고 판정은 (a)(b)(d) 로. 주 표가 생성 채점 하나면 지시 행에 우도 입력을 잇지 않는 것이 설계 범위.

**How to apply:** EV-w·S5·CP-w 처럼 모델별 eval·학습 단계를 배선할 때. 관련 [[feedback-recipe-literal-params-each-model-split]] [[feedback-wiring-new-run-pitfalls]] [[feedback-first-look-sheet-wiring]]
