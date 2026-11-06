# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 기계적 사본(`toolspec --check` 와 단위 시험이 대조).

status.json 의 error_type 은 이 이름 가운데 하나다. 메시지 = 무엇이 / 왜, recovery = 어떻게.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않습니다(메시지의 키). config 의 stop_rule.*·holdout.*·eval.bootstrap_n·experiments.learning_curve_checkpoints 와 레시피 단계를 고칩니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: g1_task_weight = equal|by_items, g1_any_task_negative = worsened|indeterminate, trend_rule = ci_slope_positive|point_slope_positive|last_step_positive). 그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "human_value_missing": {
        "class": "human",
        "exit": 2,
        "recovery": "config `stop_rule.<키>` 가 비어 판정식을 등록할 수 없습니다. config.local.yaml 에 `stop_rule.<키>: <값>` 을 적습니다 — 값 목록과 추천은 config 그 키의 주석에 있습니다",
    },
    "prereg_incomplete": {
        "class": "human",
        "exit": 2,
        "recovery": "사전 등록의 빈 칸 또는 작동특성 반복 수 미달입니다(메시지의 항목). 빈 칸의 값은 config·보존 ID 목록·작동특성 표에서 옵니다 — 앞 단계(`verdict oc` 를 하한 반복 수 이상으로)를 다시 돌린 뒤 같은 명령을 --precheck-only 로 확인합니다",
    },
    "prereg_mismatch": {
        "class": "human",
        "exit": 2,
        "recovery": "사전 등록 뒤 바뀐 것이 있어 판정하지 않습니다(메시지의 목록). 판정 시험을 이미 열었는지는 `pmodel status --stage <판정 시험 단계>`(봉인 사용 기록)로 봅니다. 열기 전이면 `pmodel run prereg`(새 사전 등록 — 변경 기록 칸에 이유) → `pmodel decide`(서명) → 다시. 연 뒤라면 등록된 판으로 되돌려 판정합니다 — 코드는 사전 등록 문서에 적힌 저장소 커밋(prereg.json 의 repo_commit)과 analysis_code_sha256 로, 값은 그 산출물의 config 사본으로 찾습니다. 결과를 본 뒤 기준을 바꾸지 않습니다",
    },
    "item_scores_incomplete": {
        "class": "input",
        "exit": 2,
        "recovery": "판정 몫 문항 점수가 사전 등록 id 보다 모자랍니다(빠진 문항·시드·지점은 메시지). 빠진 점수를 오답으로 채우지 않습니다 — 실행 실패는 같은 설정으로 다시 재는 것이 먼저입니다(eval 의 문항 단위 점수 기록을 다시 냅니다)",
    },
    "time_split_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "점수 기록에 「시점 분리」 표시가 없는 문항이 있어 판정하지 않습니다(없는 문항은 메시지). 이 표시는 문항마다 모델 공개일 뒤에 나온 문항인지(true) 아닌지(false)를 적은 것으로, 점수가 오른 것이 시험 문항을 미리 본 효과가 아닌지 가려내는 검사에 씁니다. 평가 단계에서 문항마다 이 표시를 넣어 점수 기록을 다시 냅니다 — 표시 없는 문항을 빼거나 「아님」으로 치고 판정하지 않습니다",
    },
    "sealed_text_in_input": {
        "class": "human",
        "exit": 2,
        "recovery": "점수 입력에 문항 글 칸(prompt·question·보기 등)이 있습니다. 판정 도구는 봉인 문항 글이 흘러오지 않도록 {item_id, task, group_id, subject, stem_polarity, correct, seed, model_role} 점수 기록만 받습니다 — 글 칸을 뺀 점수 기록을 eval 에서 다시 냅니다",
    },
    "verdict_recheck_mismatch": {
        "class": "bug",
        "exit": 1,
        "recovery": "독립 재셈(recheck.py — 통계·판정 모듈을 import 하지 않는 순수 파이썬)이 산출 값과 달랐습니다(메시지의 항목). 산출물을 쓰지 않았습니다. 같은 입력으로 다시 돌려도 같은 결과이므로 status.json 의 failures 를 도구 관리자(저장소 이슈)에게 넘깁니다 — 통계 모듈에 결함이 있을 수 있습니다",
    },
    "engine_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "numpy(또는 보존 ID 샤드를 읽는 zstandard)가 없습니다. workspace 환경(data-cpu)을 `uv sync` 로 맞춥니다(판은 저장소 uv.lock). 다음: 같은 명령을 --precheck-only 로 다시 돌립니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물(보존 ID 목록·작동특성 표·사전 등록·점수)이 없거나 content_id 가 다릅니다 — 앞 단계(pbench ids·verdict oc·verdict prereg 와 승인)를 먼저 돌리고 레시피 참조를 확인합니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이 이 도구가 받는 꼴이 아닙니다(메시지의 사유: 보존 ID 목록이 연구용 v0.1 이상이 아님·과제에 보존 단위가 없음·작동특성 표가 지금 config 나 보존 ID 목록과 다름 등). 메시지를 보고 그 입력을 만든 단계를 고칩니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회됐습니다. `pmodel show` 로 철회 이유를 보고, 상류를 다시 만들거나 `pmodel decide` 로 위험 감수를 결정합니다",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "출력 루트에 쓸 수 없습니다. pmodel.toml 의 output_dir 경로와 권한을 확인합니다",
    },
    "disk_full": {
        "class": "resource",
        "exit": 2,
        "recovery": "출력 루트의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮깁니다",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "같은 derivation_key 의 완성본이 manifest 와 다르거나(재해시 불일치) 단독 재검사에서 걸렸습니다. 산출물은 고치지 않습니다(불변) — 그 산출물을 은퇴하고(`uv run --offline python -m pmodel_core.retire <디렉터리>` 로 점검 뒤 output/_retired/ 로 옮김) 같은 명령을 다시 돌립니다",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. 결정적 도구라 그대로 다시 돌리면 같은 실패가 납니다 — status.json 의 failures 를 도구 관리자(저장소 이슈)에게 넘깁니다",
    },
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다. status.json 의 traceback 을 붙여 도구 결함으로 도구 관리자(저장소 이슈)에게 알립니다",
    },
}


def exit_code(name: str) -> int:
    return int(ERRORS.get(name, ERRORS["internal_error"])["exit"])  # type: ignore[arg-type]


def recovery(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["recovery"])
