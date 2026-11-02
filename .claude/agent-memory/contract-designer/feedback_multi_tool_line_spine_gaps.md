---
name: feedback-multi-tool-line-spine-gaps
description: 여러 도구를 한 줄로 잇는 계약(세로 한 줄 등)을 지을 때 지금 spine 이 못 하는 넷 — 표본 사슬, 한 역할 여러 참조, 이미지별 인터프리터, enabled_by 없음 = 건너뜀
metadata:
  type: feedback
---

2026-10-23 세로 한 줄(D2-0177) 계약에서 spine 코드를 읽고 확인한 것:
1. **표본 산출물은 승격되지 않으므로** `art://…@approved` 로는 표본 실행이 표본 상류를 못 가리킴 → 「같은 명령으로 표본을 끝까지」가 둘째 단계에서 끊김(spine 요구 S1 로 올림).
2. recipe `consumes` 는 **역할 하나 = 참조 하나**(recipe.py plan_stage) — 원천별 산출물(권리 단위)을 여럿 받는 도구(pbench·mix)는 `[[consumes]].many` 같은 spine 요구(S2)가 필요. `[[consumes]]` 의 모르는 키는 조용히 무시됨(spec._run_fields).
3. local 실행기는 도구를 **spine 과 같은 인터프리터(sys.executable)** 로 띄움 → torch 가 있는 GPU 이미지 env 로 도는 도구는 이미지→인터프리터 대응(S3, pmodel.toml)이 필요. `[run]` 은 protocol 하나만 받음.
4. run 에 `enabled_by` 가 없으면 **건너뜀**(config.run_enable) — 원천 아닌 run 도 켜는 config 키가 필요(이번엔 `project.vertical_slice`). ※ 2026-11-02 코드 확인: 지금은 enabled_by 가 없으면 **실행**([[feedback-config-leaf-move-and-group-switch]]).
5. 레시피 로드가 단계의 `tools/<t>/tool.toml` 을 요구 → 도구 없는 단계는 recipe.yaml 에 주석 블록으로만.
6. GPU 도구 의존은 도구 pyproject 에 넣지 말 것(extras 도 uv lock 이 3.14 torch 를 찾다 오프라인 실패) — 이미지 프로젝트가 정본, 엔진은 함수 안 지연 import(계약 시험이 workspace env 에서 entry·checks·params 를 import).

**Why:** 선언이 spine 이 못 하는 해석을 전제하면 구현자가 막히고 「선언 결함」으로 되돌아옴.
**How to apply:** 새 단계 사슬을 지을 때 recipe.py `plan_stage`·resolver·executor 를 먼저 grep 하고, 전제한 해석을 「spine 요구 S<n>」 표로 줄 수와 함께 적는다. 관련: [[feedback-new-tool-toml-before-impl]], [[feedback-spine-contract-constraints]]

2026-10-23 되돌림 1회차 추가: 계약 질문에서 「측정 설계」로 넘어온 것(소거 단서 — 오답 보기가 학습 정답이면 학습 뒤 소거로 맞힘)은 사람 값이 아니라 계약 몫 — 학습 쪽에서 오답 조도 빼는 식으로 한 도구 안에서 닫는다. 문서 끝 토큰은 대화 끝(eos)과 문서 구분(Qwen `<|endoftext|>`)을 audit 에 따로 둘 것. 레시피 시험(test_repo_recipe)은 check_run_outputs 에 command 를 넘기지 않아 명령별 산출 도구가 늘 실패 — 시험 몫으로 넘김.
