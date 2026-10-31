---
name: v2-tool-contract-bump-mechanics
description: v2 도구 계약을 판 올림할 때 선언만으로 못 바꾸는 것 — [parameters] 생성물, contract_version 은 코드 상수와 대조·spine run_key 에 듦(실행 중엔 올리지 말 것), recipe 새 run 은 fixture 를 깸
metadata:
  type: feedback
---

v2 도구(tools/<도구>/tool.toml) 계약을 올릴 때(2026-10-16 ingest 판 5, QA 기록에서 겪음):

1. `[parameters]` 는 pydantic 모델에서 **생성한 표**라 손으로 고치면 packages 의 round-trip·생성물 대조 시험이 막는다. 새 파라미터·enum 확장은 계약 문서(docs/tools/<도구>.md §2.3)에 「계약 판 N 파라미터」 표로 문안을 두고 tool.toml [parameters] 머리에 주석으로 가리킨다 — 구현자가 모델을 고치고 `toolspec` 으로 재생성.
2. `contract_version` 을 올리면 `test_contract_version_matches_code_constant` 가 코드 상수와 달라 **packages 시험 하나가 반드시 실패**한다. 올리는 것이 정직한 계약 상태이고, 보고에 「예상된 실패 1건(구현 몫)」으로 적는다.
3. recipes/police/recipe.yaml 에 **어댑터가 아직 없는 run 을 켜면** tools/ingest/tests 의 `synth_base`(레시피 전체 등록) fixture 가 깨지고, 사용자의 `--source` 없는 전체 실행도 precheck 에서 멈춘다. 새 run 은 주석 블록(배선 계약)으로 두고 구현 회차가 푼다.

4. tool.toml 의 **주석·문서만** 고치는 것은 안전하지만(소스 digest = `tools/<도구>/src` 만), `[errors].<name>.recovery` 문구는 `src/.../errors.py` 사본과 `test_dev_errors_match_declaration` 으로 대조된다 — 고치면 시험 1건이 깨지고, 사본을 고치면 src 바이트가 바뀌어 **전량 재실행**. 산출물 동결 중이면 recovery 변경은 다음 계약 판 회차로 묶어 사본 동기화를 함께 한다(2026-10-16 ③ 추가 때 겪음). `[measures]` 주석도 `meaning.py` 사본이 있으나 시험 대조는 없음.

5. ingest `[adapters].reserved` 에 이름만 앞서 넣지 마라(2026-10-17 조율자 지시로 넣었다가 감사 지적으로 되돌림): `[parameters].adapter` enum·`params.ADAPTERS` 사본과 갈라져 tools/ingest 대조 시험 4건이 깨지고, 무관한 기존 실패를 가린다. spine 은 레시피 run 이 있을 때만 어댑터 이름을 대조하므로 sources.toml 행은 이름 등록 없이도 strict 로드를 통과한다 — 이름은 판 올림 때 [parameters]·사본과 한 번에. 또 QA 없는 원천 행에 `origin_method`·`qa_id_fields` 를 두면 SOURCE_PASSTHROUGH 로 파라미터에 실려 QA 전용 파라미터 거부를 부른다 — basis_note 에만. tools 시험은 바꾸기 전 기준선을 먼저 떠서 기존 실패를 갈라 둔다.

6. **`contract_version` 은 spine 실행 키에 든다**(`pmodel_core/recipe.py` run_key 구성요소 — tool.toml 에서 읽음). 다른 run 이 돌고 있거나 막 끝나 승인을 기다릴 때 tool.toml 판만 먼저 올리면 그 도구의 기존 run 이 전부 「낡음(도구 판 변경)」으로 보이고, 코드는 옛 판이라 다시 돌려도 맞춰지지 않음. 2026-10-30 (가) 계약 회차(13원천 전체 실행 중)에서는 tool.toml 두 개를 고치지 않고 「파일별 고칠 줄」을 계약 절에 적어 구현 커밋에 넘김. config 새 키·sources.toml 다른 행·types.toml enum 추가는 run 키에 들지 않아 안전(그 run 의 params 만 듦). 구현 커밋 자체(src digest)도 같은 「낡음」을 만든다 — 그래서 구현은 실행·승인 뒤.

**Why:** 선언 정본(tool.toml)과 구현 생성물·상수가 시험으로 묶여 있어, 선언만 바꾸면 어디가 깨지는지 미리 알아야 「선언 결함」과 「구현 대기」를 갈라 보고할 수 있다.
**How to apply:** 도구 계약 판을 올리는 작업이면 시작 전에 `uv run pytest packages -q` 와 `tools/<도구>/tests` 기준선을 돌려 두고, 끝에 실패 목록을 「선언 결함 0 + 구현 몫 N」으로 가른다. 함께: [[feedback-adding-a-stage]], [[feedback-concurrent-implementer-reads-draft]].
