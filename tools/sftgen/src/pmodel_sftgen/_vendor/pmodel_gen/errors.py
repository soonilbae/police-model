# vendored from: packages/pmodel-gen/src/pmodel_gen/errors.py
# sha256: c9eb0d1f26df25a4df37c69f2d57df92f59f6990e136679253af06072e531ce8
# SPDX-License-Identifier: Apache-2.0
"""생성 공통 오류 — 예외(도구 오류 GenError·전송 결함 TransportFailure·인증 거절 AuthFailure — §E2.2 `errors`)와 공통 오류 회복 문구 정본 `ERRORS`(§E9.9 ⑨)."""

from __future__ import annotations


class GenError(Exception):
    """도구 오류(run 전체) — error 는 tool.toml [errors] 의 이름."""

    def __init__(self, error: str, message: str, item: str | None = None) -> None:
        super().__init__(message)
        self.error, self.message, self.item = error, message, item or error


class TransportFailure(Exception):  # noqa: N818 — 이름은 계약 문안(생성 공통 §G3)의 「전송 결함」
    """단위 하나의 전송 결함 — kind ∈ transport | http_4xx. 단위 상태 gen_failed 로 내림(run 은 계속)."""

    def __init__(self, kind: str, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.kind, self.status = kind, status


class AuthFailure(Exception):  # noqa: N818 — 401/403 거절
    """401/403 — run 전체를 멈춤(endpoint_auth_failed)."""


#: 생성 공통 오류 이름 → {class, exit, recovery} 의 **정본**(엔진 설계 §E9.9 ⑨) — 두 생성 도구 `tool.toml [errors]` 가 이 이름들을 바이트 같은 값으로 갖는다(시험 `test_errors_canon` 이 대조).
#: 도구마다 문구가 다른 이름(param_invalid·input_invalid·pack_invalid·pack_version_not_bumped·plugin_unknown — 도구 계약 문서 경로를 가리킴)과 도구 고유 이름은 여기 없다.
ERRORS: dict[str, dict[str, object]] = {
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 메시지의 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 없거나 content_id·타입이 다릅니다. 앞 단계(chunks = chunk split/sample, registry = pbench ids, blocklist = pbench holdout)를 먼저 돌리거나, 레시피의 참조(art://…)를 고칩니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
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
    "endpoint_not_declared": {
        "class": "config",
        "exit": 2,
        "recovery": '이 모델의 끝점 표가 이 기계 설정에 없습니다 — `pmodel.toml` 에 `[endpoints."<등록부 이름>"]`(url·key_env·model·max_len)를 적은 뒤 같은 명령',
    },
    "endpoint_key_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "인증 키 변수가 비어 있습니다 — 저장소 밖 인증 파일(`pmodel.toml` 의 env_file)에 그 변수를 적은 뒤 같은 명령. 키 값은 화면·로그에 쓰지 않습니다",
    },
    "endpoint_unavailable": {
        "class": "environment",
        "exit": 1,
        "recovery": "끝점에 닿지 못했거나 연속 실패가 상한을 넘었습니다(또는 프록시 환경 변수가 있습니다) — 서버가 떠 있는지 확인한 뒤 같은 명령(끝난 호출은 다시 보내지 않고 이어 합니다)",
    },
    "endpoint_auth_failed": {
        "class": "environment",
        "exit": 2,
        "recovery": "끝점이 인증을 거부했습니다(401/403) — 인증 파일의 키를 확인한 뒤 같은 명령",
    },
    "endpoint_model_mismatch": {
        "class": "config",
        "exit": 2,
        "recovery": "끝점이 서빙하는 모델(/v1/models)이 끝점 표의 model·max_len 과 다릅니다 — 끝점 표를 서버에 맞추거나 서버를 확인",
    },
    "endpoint_no_tool_calls": {
        "class": "environment",
        "exit": 2,
        "recovery": "끝점이 도구 호출을 돌려주지 않습니다(서버가 도구 호출 파서 없이 뜸) — 서버 기동 인자를 확인하거나, 대조 꼴로 돌리려면 config.local.yaml `synth.generation.harness: single_call`",
    },
    "thinking_not_off": {
        "class": "config",
        "exit": 2,
        "recovery": "생각 끄기 요청에도 끝점이 추론 글을 돌려줍니다 — 등록부 항목의 chat_template_kwargs 를 모델 카드·서버 틀에 맞게 고친 뒤 같은 명령",
    },
    "params_undecided": {
        "class": "human",
        "exit": 2,
        "recovery": "사람이 정할 값이 비어 있습니다(메시지의 키 — 열린 결정 Q2-162 등) — config.local.yaml 에 값을 적은 뒤 같은 명령",
    },
    "skill_version_not_bumped": {
        "class": "config",
        "exit": 2,
        "recovery": "skill 의 본문이 바뀌었는데 metadata.version 이 그대로입니다 — 판 번호를 올린 뒤 같은 명령",
    },
    "generator_license_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "이 생성 모델의 라이선스가 학습 허용 목록 밖입니다 — 파일럿(측정)만 되고 대량 생성은 안 됩니다. 다른 모델을 고르거나 사람 결정(Q2-161)",
    },
    "replay_needs_reuse": {
        "class": "input",
        "exit": 2,
        "recovery": "장부 재생(engine = replay)에는 재생할 기준 단위 장부(reuse)가 필요하고, 그 units.json 에 끝점 사실(endpoint·model.served_model·judge_model)이 있어야 합니다 — reuse 에 이 판 이후로 만든 장부를 넣은 뒤 같은 명령",
    },
    "replay_miss": {
        "class": "contract",
        "exit": 1,
        "recovery": "재생 중 기준 장부에 없는 호출이 나왔습니다(요청 본문이 기준과 달라짐 — 보낸 호출은 0). 메시지의 call_key·칸·단위·차례가 첫 차이입니다 — 코드·묶음·검사기가 기준 장부를 만든 판과 같은지 확인하고, 다르면 기준 장부를 다시 고르십시오",
    },
    "role_model_not_allowed": {
        "class": "config",
        "exit": 2,
        "recovery": "한 run 안 모델 역할이 허용 범위를 넘었습니다 — 생성 모델은 하나, 판정 모델은 짝 하나까지만 되고(D2-0442·D2-0453) 풀이 칸만 여러 모델을 쓸 수 있습니다(D2-0473). 모델 목록(model·paired_models)을 줄인 뒤 같은 명령",
    },
    "audit_source_unreadable": {
        "class": "input",
        "exit": 2,
        "recovery": "감사 폴더 <경로> 의 <파일> 을 읽지 못했습니다: <이유>. 폴더가 지워졌으면 이미 저장한 개발 묶음 산출을 쓰고, 꼴이 다르면 도구 계약 문서의 「감사 시트 꼴」 절을 보고 파일 이름을 맞춘 뒤 같은 명령을 다시",
    },
    "audit_join_failed": {
        "class": "input",
        "exit": 2,
        "recovery": "<판> 의 라벨 <n> 줄이 시트 행과 이어지지 않습니다(id 가 시트에 없음). 감사 폴더의 key·labels 짝을 확인하고, 라벨만 있는 판이면 붙을 앞 판을 config 판 목록에 함께 적은 뒤 다시",
    },
    "audit_source_changed": {
        "class": "config",
        "exit": 2,
        "recovery": "감사 폴더 <판> 의 파일이 고정 목록과 다릅니다(<파일>: 고정 <sha 앞 12> → 지금 <sha 앞 12>, 또는 목록 밖 파일 <이름>). 감사를 고친 것이면 새 판 이름으로 적고 고정 목록을 새로 옮겨 적은 뒤 다시. 고정 목록이 비어 있으면 아래 목록을 그대로 옮겨 적으세요: <목록>",
    },
    "rejudge_base_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "기준 장부 <id> 를 지금 코드로 재생했더니 단위 <n> 개의 상태·탈락 이유가 장부와 다릅니다(첫 차이 <단위>: <장부> → <지금>). 검사 규칙이 기준 장부 뒤에 바뀐 것입니다. 바뀌기 전 코드로 돌리거나, 지금 코드로 파일럿을 다시 만든 뒤 그 장부를 base 로",
    },
    "rejudge_params_mismatch": {
        "class": "config",
        "exit": 2,
        "recovery": "기준 장부 <id> 는 생성 모델 <이름> 의 판정을 <판정 모델>(<요청 칸>)로 했는데 지금 설정은 <판정 모델>(<요청 칸>)입니다. 판정 조건이 달라 기준 갈래가 캐시에 맞지 않습니다. config 의 교차 판정 짝·판정 모델 요청 칸을 기준 장부 때 값으로 맞춘 뒤 다시",
    },
    "judge_self_judging": {
        "class": "config",
        "exit": 2,
        "recovery": "판정 모델 <이름> 이 기준 장부의 생성 모델과 같습니다(교차 판정 — D2-0453·D2-0478). config 의 교차 판정 짝 표를 「생성 Qwen → 판정 gpt-oss」로 맞춘 뒤 다시",
    },
    "judge_compare_setup_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "갈래 <a>·<b> 의 판정 대상 글(items_digest)이나 기준 장부가 다르거나, 갈래 <a> 가 limit 이 걸린 파일럿 산출입니다. 같은 base·같은 개발 묶음으로 limit 없이 rejudge 를 다시 돌린 뒤",
    },
}
