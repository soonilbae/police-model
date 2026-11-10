# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(단위 시험·`toolspec --check` 가 같은지 본다).

status.json 의 `error_type` 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜」, 회복 = recovery(「어떻게」).
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 mix 파라미터 스키마에 맞지 않거나 없어진 키를 씁니다. 메시지의 키 이름대로 config.local.yaml(qa.context_to_cpt) 또는 recipe.yaml 의 mix 단계를 고치고, 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: tool.toml [parameters] 의 implemented). 그 값이 온 곳(`logs/run_context.json` 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물(corpus·derived·registry·blocklist·tokenizer)이 없거나 content_id·타입이 다릅니다. 앞 단계(prep clean, derive train, pbench ids·holdout, ckpt import)를 먼저 돌리거나 승인한 뒤 같은 명령을 다시 실행합니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이 타입 경계 검사를 통과하지 못했거나 서로 짝이 맞지 않습니다(정제·파생·차단목록의 보존 판이 다름, 모르는 정규화 판 등). status.json 의 failures 에 적힌 검사 이름을 보고, 같은 보존 판(registry)으로 상류 단계를 다시 만든 뒤 이 명령을 다시 돌립니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회되었거나 계보를 확인하지 못했습니다. `pmodel show <입력>` 으로 철회 사유를 보고, 철회되지 않은 판을 승인해 다시 돌립니다(위험을 알고 쓰려면 spine 의 accept-risk 결정을 거칩니다)",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력의 rights.train 이 deny 라 학습 데이터에 넣을 수 없습니다. 원천 권리는 사람이 정하는 값입니다 — 레시피에서 그 입력을 mix 단계의 corpus·derived 에서 빼거나, 권리가 바뀌었다면 ingest 부터 다시 돌립니다",
    },
    "edges_tokenizer_mismatch": {
        "class": "environment",
        "exit": 2,
        "recovery": "mix 와 cpt·eval 의 tokenizers 판을 이미지 lock 과 맞춥니다(docs/design/vertical-slice.md §A8)",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "출력 루트에 쓸 수 없습니다. pmodel.toml 의 output_dir 경로와 권한을 확인합니다",
    },
    "disk_full": {
        "class": "resource",
        "exit": 2,
        "recovery": "출력 루트의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮긴 뒤 같은 명령을 다시 실행합니다(끝난 조각부터 이어 갑니다)",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 2,
        "recovery": "같은 derivation_key 의 이미 있는 산출물(또는 단독 재검사한 산출물)이 manifest·계약 검사와 맞지 않습니다. 산출물은 고치지 않습니다 — 저장소 루트에서 `uv run --offline python -m pmodel_core.retire <그 디렉터리>` 로 점검한 뒤 output/_retired/mix/<이름>/ 로 옮기고 같은 명령을 다시 실행합니다",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. 결정적 도구라 그대로 다시 돌리면 같은 실패가 납니다 — run 디렉터리의 status.json failures 를 도구 관리자(저장소 이슈)에게 넘깁니다",
    },
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다. status.json 의 traceback 을 붙여 도구 관리자(저장소 이슈)에게 알립니다. 같은 명령 재실행은 끝난 조각부터 이어 가지만 같은 자리에서 다시 실패할 수 있습니다",
    },
}


def exit_code(name: str) -> int:
    return int(ERRORS.get(name, ERRORS["internal_error"])["exit"])  # type: ignore[arg-type]


def recovery(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["recovery"])


def error_class(name: str) -> str:
    return str(ERRORS.get(name, ERRORS["internal_error"])["class"])


class Fail(Exception):  # noqa: N818 — 계약 예외 이름(cli·census 가 같이 씀)
    """실행 중 분류된 실패 — status.json 의 error_type(위 ERRORS 이름)·메시지·failures 목록."""

    def __init__(
        self, error_type: str, message: str, failures: list[dict[str, str]] | None = None
    ) -> None:
        super().__init__(message)
        self.error_type, self.message = error_type, message
        self.failures = failures or [{"item": error_type, "error": error_type, "message": message}]
