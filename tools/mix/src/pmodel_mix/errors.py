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
    "config_key_unread": {
        "class": "config",
        "exit": 2,
        "recovery": "그 설정은 혼합 단계가 맡은 자리인데 이 판의 mix 가 읽지 않습니다. 그대로 두면 값이 학습 자료에 반영되지 않으므로 시작하지 않습니다. 오타면 config.local.yaml 에서 고치고, 새로 정한 값이면 mix 계약(docs/tools/mix.md §19.1)에 읽는 자리를 먼저 더해야 합니다",
    },
    "config_value_mismatch": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피가 파라미터에 설정과 다른 값을 넘겼습니다(메시지에 설정 값·받은 값). recipe.yaml 의 그 단계가 설정 키를 그대로 가리키게(params_from_config) 고칩니다",
    },
    "param_value_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "그 설정이 아직 정해지지 않았습니다(메시지의 키·값). 이 값은 사람이 정하는 기준이라 기본값으로 대신하지 않습니다. 정해진 값을 메시지의 설정 키에 적고(파일 정본 = recipes/police/config/ 아래 그 키가 있는 yaml 의 그 줄 — 커밋, 기관 값만 따로 두려면 config.local.yaml) 다시 실행합니다. 총 건수 설정 키 mix.sft_total_records 가 null 이면 따로 정할 물음이 없습니다 — 이 실행이 보고한 「반복 없이」 최대를 recipes/police/config/mix.yaml 의 그 줄에 적고 pmodel run 으로 다시 돌립니다(사람 결정 D2-0826 ① — 반복으로 부풀리지 않은 수를 총 건수로 씀)",
    },
    "share_unmet": {
        "class": "input",
        "exit": 2,
        "recovery": "몫이 설정과 맞지 않습니다(메시지에 규칙·설정·지금 재료로 낼 수 있는 값·허용 오차). 재료가 모자라면 앞 단계 산출을 더하거나, 사람이 config.local.yaml 에서 그 값을 바꿉니다. 혼합은 비율을 스스로 바꾸지 않습니다",
    },
    "source_not_in_list": {
        "class": "config",
        "exit": 2,
        "recovery": "그 원천의 지시학습 레코드가 일반·안전·도메인 원천 목록(sft.general_sources · sft.general_safety_sources · sft.mix.domain_sources) 어디에도 없거나 둘 이상에 있습니다. 목록은 닫힌 목록이라 넣지 않습니다 — 레시피 입력에서 빼거나, 넣기로 했다면 사람 결정으로 한 목록에만 더합니다",
    },
    "source_unassigned": {
        "class": "config",
        "exit": 2,
        "recovery": "그 원천이 도메인 반복 그룹(cpt.epochs_group)에도 되새김 채널(replay.channel_sources)에도 없거나 둘 다에 있습니다. 한 곳에만 적고(사람 결정) 다시 실행합니다 — 조용히 넣거나 빼지 않습니다",
    },
    "input_not_refiltered": {
        "class": "input",
        "exit": 2,
        "recovery": "문답 입력이 사후 정답 검사(재거름)를 거치지 않은 산출입니다. 재거름 산출(qagen-bulk-refilter-<원천>) 또는 판 3.7 이상 qagen 산출을 승인해 입력으로 씁니다",
    },
    "rephrase_not_allowed": {
        "class": "config",
        "exit": 2,
        "recovery": "재서술 몫이 0 인데(D2-0511) 재서술 입력이 들어왔습니다. 레시피의 blend 단계에서 그 입력을 뺍니다",
    },
    "producer_config_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "입력을 만들 때의 설정이 지금 설정과 다릅니다(메시지에 입력·키·두 값). 앞 단계를 지금 설정으로 다시 만들거나, 설정을 되돌립니다",
    },
    "response_form_unmet": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<이름>` 에 응답을 다시 쓰지 않은 객관식·단답 기록이 <n> 건 있습니다(꼴 <꼴 목록>). 지시학습 응답 꼴(설정 sft.response_form.form — 짧은 근거 + 마지막 줄 답)을 지키려면 그 원천의 응답 재작성 단계(respgen) 산출을 입력으로 씁니다 — recipe.yaml 의 이 단계 입력을 원 산출에서 재작성 산출로 바꿉니다. 응답 꼴을 바꾸려면 먼저 사람 결정을 받습니다",
    },
    "replay_not_allowed": {
        "class": "config",
        "exit": 2,
        "recovery": "되새김 비율(cpt.replay_ratio)이 0 인데 되새김 원천 입력 `<이름>`(원천 <원천>)이 들어왔습니다. 쓰지 않는 입력은 결과를 까닭 없이 낡게 하므로 시작하지 않습니다 — recipe.yaml 의 이 단계에서 그 입력을 뺍니다. 되새김을 쓰기로 했다면 먼저 비율 결정을 바꿉니다",
    },
    "swap_not_comparable": {
        "class": "human",
        "exit": 2,
        "recovery": "교체 계획의 학습 전 판정(plan.json pre_status)이 ok 가 아니라 처리군 혼합을 내지 않았습니다 — 처리군 학습을 시작할 수 없고 대조군도 다시 학습하지 않습니다(GPU 0). 메시지의 판정을 봅니다: boundary_mismatch = 들어갈 qgen 기록의 계보(qanswer → qverify)가 기준 혼합과 다른 판의 보존 목록·차단목록을 썼거나 계보를 찾을 수 없음(plan.json boundary 셈 — 같은 판으로 검증·응답한 qgen 산출로 새 계획) · leak_list_mismatch = 기준 혼합이 다른 판의 지문 목록으로 검사됨(그 판으로 검사한 새 기준 혼합과 대조군 학습이 필요 — 사람·조율자 결정) · swap_none = 바꿀 문답이 없음(교체 몫·후보 산출을 확인) · tokens_mismatch = 층 토큰 차가 허용 밖(후보를 더하거나 규칙 값을 장부에 적고 바꿈). 같은 입력·같은 설정으로 다시 돌리면 같은 판정이 나옵니다 — 입력·규칙 값을 고친 새 swap-plan run 을 만듭니다(mix.md §55.2 ⑤)",
    },
    "replay_insufficient": {
        "class": "input",
        "exit": 2,
        "recovery": "되새김 원천 <이름> 의 쓸 수 있는 기록이 <가용> 건으로 필요한 <q_s> 건보다 적습니다 — config sft.selfrw.replay_take.<원천> 을 늘려 그 원천의 자기 생성 단계를 다시 돌립니다(혼합은 사람이 정한 원천 비중을 줄여 채우지 않음 — mix.md §42.3 ④)",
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
