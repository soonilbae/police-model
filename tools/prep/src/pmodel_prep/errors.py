# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(단위 시험·`toolspec --check` 가 같은지 본다).

status.json 의 `error_type` 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜」, 회복 = recovery(「어떻게」).
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 prep 파라미터 스키마에 맞지 않거나 없어진 키를 씁니다(꼴 문자열의 자리 표시가 목록 밖이거나 쓰는 자리 밖인 경우 포함). 메시지의 키 이름대로 recipes/police/config.local.yaml(저장소 값은 recipes/police/config/clean.yaml) 또는 recipes/police/recipe.yaml 의 clean·clean_cross 단계를 고치고, 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: tool.toml [parameters] 의 implemented). 그 값이 온 곳(`logs/run_context.json` 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. 저장소의 추천값을 바꾸지 말고 recipes/police/config.local.yaml 에 적습니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물(text·md·registry·digits·qa)이 없거나 content_id·타입이 다릅니다. 앞 단계(ingest register, pdf2md·hwp2md convert, pbench holdout_ids)를 먼저 돌리거나 승인한 뒤 같은 명령을 다시 실행합니다. 보존 기록 단위가 있는 원천은 recipes/police/recipe.yaml 단계 clean 의 그 run consumes 에 qa 한 줄을 더해야 합니다(docs/tools/prep.md §17.1.4)",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 타입 경계 검사를 통과하지 못했거나 이 원천과 짝이 맞지 않습니다(보존 목록이 연구용 판이 아님·이 입력으로 만들어지지 않음, 평가 목록 대조 어긋남, 쪽 숫자가 다른 판 md 의 것 등). status.json 의 failures 에 적힌 검사 이름을 보고, 상류 단계를 같은 입력으로 다시 만든 뒤 이 명령을 다시 돌립니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회되었거나 계보를 확인하지 못했습니다. `pmodel show <입력>` 으로 철회 사유를 보고, 철회되지 않은 판을 승인해 다시 돌립니다(위험을 알고 쓰려면 spine 의 accept-risk 결정을 거칩니다)",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력의 rights.store 가 deny 이거나 rights.train 이 deny(학습 금지 원천 — 정제는 학습 경로라 받지 않음)이거나, 평가 qa 의 rights.evaluate 가 deny 입니다. 원천 권리는 사람이 정하는 값입니다 — 레시피 `recipes/police/sources.toml` 의 그 원천 항목을 확인하고, 평가 전용 원천이면 이 run 을 레시피에서 뺍니다",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "출력 루트에 쓸 수 없습니다. pmodel.toml 의 output_dir 경로와 권한을 확인합니다",
    },
    "disk_full": {
        "class": "resource",
        "exit": 2,
        "recovery": "출력 루트의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮긴 뒤 같은 명령을 다시 실행합니다(끝난 샤드부터 이어 갑니다)",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 2,
        "recovery": "같은 derivation_key 의 이미 있는 산출물(또는 단독 재검사한 산출물)이 manifest·계약 검사와 맞지 않습니다. 산출물은 고치지 않습니다 — 저장소 루트에서 `uv run --offline python -m pmodel_core.retire <그 디렉터리>` 로 점검한 뒤 output/_retired/prep/<이름>/ 로 옮기고 같은 명령을 다시 실행합니다",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. 게이트 실패(정제 뒤 학습 글에 남으면 안 되는 것)이면 run 디렉터리의 gate_left.jsonl(문서 id·칸·글자 코드·좌표)에 남은 자리가 있고 status.json failures 가 칸별 고칠 자리를 말합니다: char·symbol → clean_tables/char_map.tsv(PUA 면 그 원천의 pua_<계통>.tsv)나 symbol_keep.tsv 에 한 줄을 더하고 해시를 고친 뒤 다시 실행, jamo → 설정 clean.source_rules.<원천> 에 restore_jamo, markup → form_field_tags 또는 html_elements.txt(풀지 못한 엔터티 꼴 &이름; 이 원천의 글이면 entity_keep.tsv 에 그 이름과 근거를 더하고 해시를 고친 뒤 다시 실행), mask → mask_tag_map.tsv 에 그 표지를 8종 가운데 하나(또는 delete)로 대응시키는 줄(가림 표지가 아니라 원천의 글이면 keep 줄), space·page → 도구 결함이라 gate_left.jsonl 을 붙여 구현 담당에게 알립니다. 그 밖의 검사 실패는 status.json failures 를 도구 관리자(저장소 이슈)에게 넘깁니다",
    },
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다. status.json 의 traceback 을 붙여 도구 관리자(저장소 이슈)에게 알립니다. 같은 명령 재실행은 끝난 샤드부터 이어 가지만 같은 자리에서 다시 실패할 수 있습니다",
    },
    "table_file_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "대응표 `<이름>` 을(를) 쓸 수 없습니다 — <까닭: 파일이 없음 / sha256 이 설정과 다름 / 설정의 sha256 이 비어 있음 / 형식이 틀림(줄 N: …)>. 표를 고쳤다면 `sha256sum <파일>` 값을 `sha256:` 을 붙여 설정 `clean.tables.<이름>.sha256`(PUA 표는 `clean.tables.pua.<계통>.sha256`, 겹침 목록은 `clean.source_rules.<원천>.page_overlap_list.sha256`)에 옮겨 적고(prep.md §17.3.1 순서), 고친 적이 없다면 저장소의 그 파일을 되돌린 뒤 같은 명령을 다시 실행합니다. 표를 바꾸면 그 표를 쓰는 정제 실행이 모두 다시 돕니다",
    },
    "source_rule_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "원천의 정제 규칙 `clean.source_rules.<원천>` 이 <까닭: 없음 / edition 이 없음 / 모르는 규칙 이름 <이름> / exclude_docs 의 id <id> 가 입력에 없음>. edition 은 `canonical`(정본 — 법령·판례·행정규칙 본문)·`processed`(가공본)·`web`(웹) 가운데 이 원천에 맞는 하나를 적습니다(판끼리의 순서는 사람 결정 D2-0323 ⑧ 의 `dedup_priority`). 규칙 이름은 prep.md §17.4 표에 있는 것만 씁니다. 저장소 규칙이면 `recipes/police/config/clean.yaml`, 내 기계에서만이면 `recipes/police/config.local.yaml` 에 적고 같은 명령을 다시 실행합니다",
    },
    "input_combo_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "본문 입력이 `text` 와 `md` 에 둘 다 있거나 둘 다 없습니다. 레시피 `recipes/police/recipe.yaml` 단계 `clean` 의 run `<run id>` `consumes` 에 둘 중 하나만 둡니다(ingest 원천은 text, 변환 결과는 md)",
    },
    "full_run_not_approved": {
        "class": "config",
        "exit": 2,
        "recovery": "표본 실행 없이 전체 실행을 하려면 사람 승인이 필요합니다. `pmodel run <단계> --run <run id> --limit <N>` 으로 표본을 먼저 돌려 데이터 점검을 받고, 사람이 승인하면 설정 `clean.full_run_approval.<run id>` 에 `D2-NNNN@<표본 id 12자>` 를 적습니다(prep.md §17.2). 메시지에 적힌 대로 승인 값이 비었는지, 표본 산출물이 없는지, 표본과 지금 실행의 파라미터·입력·도구 판 중 무엇이 다른지 확인합니다",
    },
}


def exit_code(name: str) -> int:
    return int(ERRORS.get(name, ERRORS["internal_error"])["exit"])  # type: ignore[arg-type]


def recovery(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["recovery"])


def error_class(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["class"])
