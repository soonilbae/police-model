# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 기계적 사본(`toolspec --check` 와 단위 시험이 대조).

status.json 의 error_type 은 이 이름 가운데 하나다. 메시지 = 무엇이 / 왜, recovery = 어떻게.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않습니다(메시지의 키). config 의 base_model.models.<이름> 항목을 고칩니다 — 토크나이저 revision 은 이 기계 HF 캐시의 refs/main 값으로 고정합니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: model.kind = random_init, model.arch = qwen3). 그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "engine_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": 'GPU 단계 환경(train-hf)이 없거나 지금 인터프리터가 그 환경이 아닙니다. docs/design/vertical-slice.md §A2.1 순서대로 — scripts/setup/train_hf_env.sh 를 돌리고, pmodel.toml 에 [images."pmodel/train-hf"] 줄을 켠 뒤, 같은 명령을 --precheck-only 로 다시 돌립니다(이 도구가 확인하는 의존: torch·transformers·tokenizers·safetensors·accelerate·huggingface_hub·zstandard — 판은 containers/train-hf/uv.lock)',
    },
    "model_files_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "토크나이저 파일이 이 기계 HF 캐시에 그 revision 으로 없습니다. 모델 조달은 네트워크 단계에서 따로 합니다(설계 §11) — 판 1 은 이 기계 HF 캐시에 이미 있는 스냅숏만 씁니다(HF_HOME 으로 캐시 위치를 확인)",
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
