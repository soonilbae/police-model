# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(대조 시험 test_copies_match_tool_toml, `toolspec --sync-copies`).

status.json 의 error_type 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜 / 어떻게(recovery)」.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않거나 이 명령이 받지 않는 키를 씁니다(ids 와 holdout 은 받는 키가 다름 — docs/tools/pbench.md §5). 메시지의 키 이름대로 config.local.yaml 또는 recipe.yaml 을 고칩니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 메시지의 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다. 봉인 tier(final_aux·final_heldout)는 봉인 묶음 구성(기출 원천 행·census)이 정해진 뒤의 판에서 엽니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 없거나 content_id·타입이 다릅니다. 앞 단계(ids 는 ingest register, holdout 은 derive bench 와 pbench ids)를 먼저 돌리거나, 레시피의 참조(art://…)를 고칩니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 계약 경계 검사를 통과하지 못했습니다(메시지에 검사 이름). 상류 도구 결함이면 그 산출물을 만든 단계를 고친 판으로 다시 돌립니다. 평가 후보가 다른 보존 ID 판으로 만들어졌으면 평가 후보를 지금 보존 ID 판(id-registry-v0)으로 다시 만듭니다 — `pmodel run derive_bench`",
    },
    "param_value_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "사람이 정할 값이 비어 있습니다 — 거대 성분 경보 몫(config holdout.giant_component_max_share)은 근접 중복 경계값(holdout.near_dup)과 함께 `pmodel run holdout_overlap` 의 실측 표(`pmodel show holdout_overlap`)를 보고 사람이 값을 적은 뒤 다시 실행합니다. 거대 성분 경보 값이 비어도 표본 실행은 돕니다(셈만) — 근접 중복 경계값은 표본·전체 모두 필요합니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회되었거나 계보를 확인하지 못했습니다. `pmodel status` 로 철회 사건을 보고, 철회된 상류를 고친 판으로 다시 만든 뒤 이 단계를 다시 돌립니다(위험을 알고 쓰려면 `pmodel decide` 의 accept-risk)",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력의 권리에서 이 단계의 행위(holdout = evaluate)가 deny 입니다. 원천 권리(레시피 sources.toml 의 그 원천 항목)는 사람이 정하는 값입니다 — 그 원천을 이 단계에서 빼거나, 권리 결정을 사람에게 올립니다(`pmodel decide`)",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "출력 루트에 쓸 수 없습니다. pmodel.toml 의 output_dir 경로와 권한을 확인합니다",
    },
    "disk_full": {
        "class": "resource",
        "exit": 1,
        "recovery": "출력 루트의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮긴 뒤 같은 명령을 다시 돌립니다",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "재사용하려던 같은 계보 키의 완성본이 manifest 와 다릅니다(손으로 고쳤거나 깨짐). 산출물은 고치지 않습니다 — 메시지의 그 디렉터리를 은퇴하고(`uv run --offline python -m pmodel_core.retire <디렉터리>` 로 점검 뒤 output/_retired/ 로) 같은 명령을 다시 돌립니다",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다(출력 루트에 _tmp-… 디렉터리로 남김). 결정적 도구라 그대로 다시 돌려도 같은 실패가 납니다 — status.json 의 failures 를 도구 관리자(저장소 이슈)에게 넘기고 고친 판으로 다시 돌립니다",
    },
    "full_run_not_approved": {
        "class": "human",
        "exit": 2,
        "recovery": "도메인 문답(qa_domain)이 있는 연구용 보존 목록의 전체 실행은 표본 결과를 사람이 보고 승인한 뒤에만 돕니다. 메시지에 승인 값이 비었는지, 적힌 표본 산출물이 없는지, 그 표본과 지금 실행의 파라미터·입력·도구 판 중 무엇이 다른지가 적힙니다. ① `pmodel run holdout_ids --run study --limit <config holdout.study_sample_limit>` 으로 표본 ② 결과를 사람에게 보고 ③ 사람이 정한 결정 번호와 그 표본 산출물 id(앞 12자)를 config.local.yaml 의 holdout.study_full_run_approval 에 `D2-NNNN@<id 12자>` 로 적고 ④ 같은 명령(--limit 없이)을 다시 돌립니다. 입력·파라미터·도구 코드가 바뀌면 표본부터 다시 돌려 다시 승인받습니다(docs/tools/pbench.md §17.11 ⑥-5)",
    },
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다(도구 결함). status.json 의 traceback 을 붙여 도구 관리자(저장소 이슈)에게 알립니다",
    },
}
