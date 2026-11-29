# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(대조 시험 test_copies_match_tool_toml, `toolspec --sync-copies` — 손으로 고치지 않음).

status.json 의 error_type 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜 / 어떻게(recovery)」.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않거나 이 명령이 받지 않는 키를 씁니다(docs/tools/trainset.md §8.1). 메시지의 키 이름대로 config.local.yaml 또는 recipe.yaml 을 고칩니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "사람이 정할 값이 비어 있습니다(메시지의 키 — cpt 의 꼴 목록 forms = config trainset.cpt.forms.<원천>). 이 값은 어떤 꼴을 학습에 낼지 정하는 기준이라 기본값으로 대신하지 않습니다(계약 §19.9). docs/tools/trainset.md §19.4 의 원천별 꼴 칸에서 고른 목록을 config 에 적은 뒤 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "그 값이나 명령은 이 판에서 구현되지 않았습니다(메시지에 구현된 값). 그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꾸거나, 그 명령의 run 을 레시피에서 빼고 구현 회차를 기다립니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 없거나 content_id·타입이 다릅니다. 앞 단계(clean = prep clean, marks = prep cross, registry·registry_final·blocklist·near_index = pbench, qa = ingest, verifiers = trainset verifiers)를 먼저 돌리거나, 레시피의 참조(art://…)를 고칩니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 계약 경계 검사를 통과하지 못했거나 입력끼리 판이 맞지 않습니다(메시지에 검사 이름 — 보존 목록 판·근접 색인 규칙 판·규칙표 근거 조 글 등). 보존 목록 판이 다르면 정제(`pmodel run clean`)를 지금 판으로 다시 돌린 뒤, 규칙표 근거 조 글이 바뀌었으면 규칙표 새 판과 재검수 뒤 이 단계를 다시 돌립니다. 상류 도구 결함이면 그 단계를 고친 판으로 다시 돌립니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회되었거나 계보를 확인하지 못했습니다. `pmodel status` 로 철회 사건을 보고, 철회된 상류를 고친 판으로 다시 만든 뒤 이 단계를 다시 돌립니다(위험을 알고 쓰려면 `pmodel decide` 의 accept-risk)",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력의 권리에서 train 이 deny 입니다. 원천 권리(레시피 sources.toml 의 그 원천 항목)는 사람이 정하는 값입니다 — 그 원천을 이 단계에서 빼거나, 권리 결정을 사람에게 올립니다(`pmodel decide`)",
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
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다(도구 결함). status.json 의 traceback 을 붙여 도구 관리자(저장소 이슈)에게 알립니다",
    },
    "source_not_allowed": {
        "class": "config",
        "exit": 2,
        "recovery": "원천은 설정의 용도 규칙에서 이 산출(지시학습·강화학습·선호 쌍)이 허용되지 않습니다(메시지에 원천 이름·근거 키). 이 원천의 run 을 레시피에서 끄거나(`sources.use`), 용도 결정을 사람에게 올립니다(`pmodel decide`). 값을 바꾸지 말고 결정 문서(docs/decisions/open.md)를 먼저 봅니다",
    },
    "share_tag_unknown": {
        "class": "config",
        "exit": 2,
        "recovery": "이 도구가 쓰는 경찰 몫 이름(메시지에 이름)이 config `sft.mix.police_share_targets` 에 없습니다. 몫 이름이 없으면 혼합 단계가 경찰 몫을 잘못 셉니다(D2-0487 ⑦). 그 목록에 메시지의 이름을 더하거나(사람 값), 이름을 바꾸려면 이 도구 계약과 함께 바꿉니다",
    },
    "verifier_mismatch": {
        "class": "contract",
        "exit": 2,
        "recovery": "입력 검증기 묶음(메시지에 content_id 앞 12)의 검증기 sha 가 이 도구 안 사본과 다릅니다 — 검증기 패키지 판이 갈렸습니다. `pmodel run trainset_verifiers` 로 묶음을 지금 판으로 다시 만들고 승인한 뒤 이 단계를 다시 돌립니다",
    },
    "review_mismatch": {
        "class": "config",
        "exit": 2,
        "recovery": "config 의 검수 양식(메시지에 경로)이 sha·행 집합·검수자 수 가운데 한 항목에서 입력 시트(메시지에 content_id 앞 12)와 맞지 않습니다. 시트를 다시 만들었으면 새 시트로 검수를 다시 받고 양식 경로·sha 를 config 에 적습니다 — 검수 기준을 못 넘은 것은 이 오류가 아니라 그 과제만 보류로 셉니다(`trainset.review`)",
    },
    "cue_imbalance": {
        "class": "output",
        "exit": 2,
        "recovery": "산출에서 겉 단서 잼(메시지에 이름·값·문턱)이 문턱 밖입니다(지름길 — 보기 겉모양만으로 정답이 드러남). 모델이 법이 아니라 겉모양을 배우게 됩니다. 변형 꼴 몫을 measures `trainset.exam.counts` 에서 보고, 몰린 꼴의 표를 고쳐 규칙 판을 올리거나 그 꼴을 검수 판정에서 빼고 다시 돌립니다. 문턱은 계약 상수라 설정으로 풀지 않습니다(docs/tools/trainset.md §22.7)",
    },
    "general_empty": {
        "class": "input",
        "exit": 2,
        "recovery": "원천 <키> 에서 남은 기록이 0 입니다(메시지에 읽은 수와 가장 큰 사유 셋). 변환 규칙이 원천 칸만 보므로 입력 판·경계 재료 판이 바뀌었거나 관문이 닫혀 있을 때 납니다(Nemotron 은 판정 파일이 없으면 전부 review_pending). 가장 큰 사유가 review_pending 이면 `sheet --frame safety_label` 시트를 판정해 config trainset.safety_label_gate 의 경로·sha 를 적고, 그 밖이면 입력 산출(`pmodel show <단계>`)과 docs/tools/trainset.md §21.4 의 규칙을 대조합니다. 결정적 도구라 그대로 다시 돌려도 같습니다",
    },
}
