# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 기계적 사본(`toolspec --check` 와 단위 시험이 대조).

status.json 의 error_type 은 이 이름 가운데 하나다. 메시지 = 무엇이 / 왜, recovery = 어떻게.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않습니다(메시지의 키). config 의 base_model.models.<이름> 항목을 고칩니다 — 가중치의 revision 은 HF 저장소의 커밋 해시(40자리 16진 — 이름 main 이 아님), 토크나이저 revision 은 이 기계 HF 캐시의 refs/main 값으로 고정합니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: model.kind = random_init·base·instruct, optimizer_memory_saving = none, gate 의 model.use = candidate). 그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "model_declaration_missing": {
        "class": "human",
        "exit": 2,
        "recovery": "<이름> 의 등록부 선언에서 빈 항목이 있습니다(메시지의 항목 목록). config base_model.models.<이름> 에 적습니다 — 항목마다 확인할 곳은 그 절 머리 주석에 있습니다. 학습을 마친 뒤 평가에서 처음 걸리는 일이 없게 가장 이른 도구에서 모두 한 번에 알립니다",
    },
    "arch_not_supported": {
        "class": "human",
        "exit": 2,
        "recovery": "등록부 base_model.models.<이름>.arch 의 값(메시지)은 이 도구가 받는 구조가 아닙니다. 받는 구조는 메시지의 목록. 다른 후보를 고르거나, 이 구조의 어댑터를 더하는 개발 안건으로 올립니다. arch 가 비어 있으면 arch 를 적습니다 — 모델 카드·config.json 의 구조 이름을 확인",
    },
    "arch_declaration_mismatch": {
        "class": "human",
        "exit": 2,
        "recovery": "등록부 arch 와 고정한 revision 의 config.json(pmodel show fetch_models --run <이름> 의 card/config.json)의 model_type 이 맞지 않습니다. 그 구조의 어댑터가 있으면(메시지의 받는 구조 목록) arch 를 그 이름으로 고치고, 없으면 이 도구 판에서는 쓸 수 없습니다 — 다른 후보를 고릅니다",
    },
    "chat_template_missing": {
        "class": "human",
        "exit": 2,
        "recovery": "<이름> 은 chat_template = from_tokenizer 로 선언됐지만 고정한 revision 의 토크나이저 파일에 채팅 틀이 없습니다. 틀 없이 재려면 none 으로 고칩니다(base 모델), 지시 모델이면 revision 을 확인합니다",
    },
    "weights_format_unsupported": {
        "class": "human",
        "exit": 2,
        "recovery": "이 저장소의 가중치는 열 때 코드가 실행될 수 있는 형식(pickle)뿐이거나 safetensors 가 없어 받지 않습니다. safetensors 판이 있는 다른 저장소·revision 을 고릅니다",
    },
    "download_corrupt": {
        "class": "environment",
        "exit": 1,
        "recovery": "받은 파일의 sha256·크기가 허브가 알려 준 값과 다릅니다(받는 중 손상). 그 파일을 HF 캐시에서 지우고(HF_HOME 확인) config.local.yaml 의 base_model.fetch_enabled 를 true 로 켠 채 fetch_models 를 다시 돌립니다",
    },
    "insufficient_disk": {
        "class": "environment",
        "exit": 2,
        "recovery": "HF 캐시 디스크의 여유가 받을 파일 크기 합 × 1.1 보다 적습니다 — 받은 것 없이 멈췄습니다. 공간을 비우거나 HF_HOME 을 큰 디스크로 옮깁니다",
    },
    "network_unavailable": {
        "class": "environment",
        "exit": 1,
        "recovery": "허브에 닿지 못했습니다. 네트워크 단계는 fetch_models 뿐입니다 — 이 기계에서 허브에 닿는지 확인하고, config.local.yaml 에 base_model.fetch_enabled: true 를 적은 뒤 pmodel run fetch_models 로 돌립니다(단계 밖에서 직접 돌리면 오프라인 env 라 막힙니다)",
    },
    "model_files_changed": {
        "class": "human",
        "exit": 2,
        "recovery": "승인한 영수증 뒤에 캐시 파일이 바뀌었거나 빠졌습니다. config.local.yaml 의 base_model.fetch_enabled 를 true 로 켜고 fetch_models 를 다시 돌려 새 영수증을 승인합니다",
    },
    "model_roundtrip_failed": {
        "class": "human",
        "exit": 2,
        "recovery": "이 도구 판에서는 이 후보를 쓸 수 없습니다(체크포인트를 올렸을 때 원래 모델과 같은 답을 내지 못함). 다른 후보를 고르거나, 저장소 이슈로 이 구조를 올립니다 — 원인은 <run 디렉터리>/logs 와 status.json 의 message 에",
    },
    "insufficient_memory": {
        "class": "environment",
        "exit": 2,
        "recovery": "순전파 대조에 필요한 메모리(모델 fp32 크기 × 2)가 지금 쓸 수 있는 메모리보다 큽니다. 다른 프로세스를 끝내거나 메모리가 큰 기계에서 돌립니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물(승인한 영수증·반입한 체크포인트)이 없거나 content_id 가 다르거나 계약 꼴이 아닙니다 — 앞 단계(fetch_models·model_import)를 먼저 돌려 승인하고 레시피 참조를 확인합니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회됐습니다. `pmodel show` 로 철회 이유를 보고, 상류를 다시 만들거나 `pmodel decide` 로 위험 감수를 결정합니다",
    },
    "engine_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "GPU 단계 환경(train-hf)이 없거나 지금 인터프리터가 그 환경이 아닙니다. docs/design/vertical-slice.md §A2.1 순서대로 — scripts/setup/train_hf_env.sh 를 돌리고, pmodel.toml 에 [images.\"pmodel/train-hf\"] 줄을 켠 뒤, 같은 명령을 --precheck-only 로 다시 돌립니다(이 도구가 확인하는 의존: torch·transformers·tokenizers·safetensors·accelerate·huggingface_hub·zstandard — 판은 containers/train-hf/uv.lock)",
    },
    "model_files_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "그 revision 의 스냅숏·가중치·토크나이저 파일이 이 기계 HF 캐시에 없습니다(다른 revision 의 스냅숏으로 대체하지 않습니다). 모델 내려받기는 네트워크 단계 fetch_models 에서 따로 합니다(설계 §11) — HF_HOME 으로 캐시 위치를 확인하고, 필요하면 base_model.fetch_enabled 를 켜 fetch_models 를 돌립니다",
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
