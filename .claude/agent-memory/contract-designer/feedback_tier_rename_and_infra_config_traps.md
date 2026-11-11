---
name: feedback-tier-rename-and-infra-config-traps
description: 봉인 tier 이름 바꿈·easy 렌더 판·장비 config 화 계약 회차(2026-11-11)에서 확인한 함정 — cli_ko 이름 표 잠금, preregistration 칸 재사용, params_from_config 간접 참조 없음, 작업트리 시험 환경
metadata:
  type: feedback
---

2026-11-11 D2-0428·D2-0429 계약 회차(선언·문서·config 만, 구현 금지)에서 걸린 것:

1. **tier 이름은 선언만 먼저 못 바꾼다**: `cli_ko.toml [name.tier]` 의 키 집합은 코드 `access.TIERS` 와 같아야 하고(`test_d_name_table_keys_equal_code_closed_list`), 화면 시험(`test_p0_cli_screen`)이 라벨 글자를 박아 둔다. types.toml·문서·config 주석은 먼저 바꿔도 시험이 안 깨지지만 cli_ko·tool.toml(recovery 사본)·stub·시험은 코드와 한 커밋 — 구현 목록으로 넘긴다. 옛 이름 산출물이 0건인지 `output/`·`recipes/*/ledger` 를 grep 해 호환 규칙(별칭) 필요 여부를 먼저 잰다(`work/vslice` 일회용 산출물은 제외).
2. **`open_sealed` refs 는 닫힌 목록**(`decisions.REFS`) — 「함께 열기」 같은 새 조건을 새 키로 늘리면 장부 판이 갈리므로 기존 `preregistration` 칸의 뜻을 「근거 삼는 앞선 결정 번호」로 넓히는 쪽이 코드 변경이 작다(final_aux = final_heldout 열기 결정 번호 필수).
3. **`params_from_config` 는 점 경로 하나를 `cfg_get` 으로 읽을 뿐 간접 참조 불가**(`recipe.py`) — 「프로필 목록 + 선택 키」는 spine 변경이 필요. spine 은 레시피 단계에서 params_from_config 이름을 도구 `[parameters]` 와 대조하지 않으므로(대조는 도구 pydantic extra=forbid, 실행 때) 도구에 없는 파라미터를 레시피에 먼저 실으면 status 로는 안 보이고 실행에서 걸린다 — 주석 블록으로 두고 구현 뒤 푼다. 기본값과 같은 값을 명시해도 run_key 가 바뀜(`key_params`).
4. **eval 은 장비를 선언으로 읽지 않고 장치에서 직접 읽는다**(eval.md §5, D2-0189 ⑱) — 「이 서버 평가 장비」 config 키는 읽는 쪽이 없어 만들지 않았다. `compute.gpus` 등은 사실상 학습 장비 값(cpt·ckpt gate 가 읽음).
5. **render 번호 충돌**: eval.md §14.1 이 이미 `render-2` 를 채팅 틀 렌더로 예약해 두어, easy 용 `render-2` 를 쓰려고 옛 문안을 `render-3` 으로 옮겼다 — 새 이름 붙일 때 기존 문서의 예약 이름부터 grep. contract_version 은 D2-0418(BOS 접두) 선례대로 판 1 안의 고침이라 1 그대로, harness_version·bundle.render 로 구분.
6. **작업트리 에이전트의 시험 환경**: 셸 샌드박스가 PYTHONPATH 접두·`.` source·변수 든 sed 를 막는다. main `.venv` 는 편집 가능 설치라 main 코드를 시험한다 → `.venv` 를 scratchpad 로 `cp -a` 한 뒤 `site-packages/_editable_impl_pmodel_*.pth` 안 경로만 작업트리로 sed 하면 작업트리 코드로 시험된다. 전체 `packages/pmodel-testing/tests` 는 약 12분.

**Why:** 선언 정본과 코드 닫힌 목록이 시험으로 묶여 있어 어디까지가 「선언」이고 어디부터 「구현 목록」인지 먼저 갈라야 계약 회차가 시험을 깨지 않는다.
**How to apply:** 이름·enum 변경 지시를 받으면 (a) 코드 닫힌 목록과 대조하는 시험 (b) 옛 이름 산출물 실측 (c) refs·파라미터 닫힌 목록 순으로 확인. 관련: [[feedback-v2-tool-contract-bump-mechanics]] [[feedback-adding-a-stage]] [[feedback-wiring-new-run-pitfalls]]
