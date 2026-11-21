# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(대조 시험 test_copies_match_tool_toml, `toolspec --sync-copies`).

status.json 의 error_type 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜 / 어떻게(recovery)」.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않거나 이 명령이 받지 않는 키를 씁니다(docs/tools/casegen.md §9). 메시지의 키 이름대로 config.local.yaml 또는 recipe.yaml 을 고칩니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "그 값(용도·sheet 틀)은 아직 구현되지 않았습니다 — 메시지의 구현된 값으로 바꾸거나, 그 값을 구현하는 회차(sheet 의 new·calibration 틀은 파일럿 감사 회차)를 기다립니다",
    },
    "param_value_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "실존 인물 차단 목록이 비었습니다 — 이 도구는 목록 없이 돌지 않습니다(사람 결정 D2-0554 ③). config synth.case_application.name_blocklist 에 목록 파일의 경로와 sha256 을 적은 뒤 같은 명령(목록 짓기는 조율자 회차 BL). 가상 표가 비었다는 메시지면 정제 config 의 같은 표 경로·sha256 을 적습니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 없거나 content_id·타입이 다릅니다. 앞 단계(prec = prep precedent-clean, statute = prep law-clean, registry·blocklist·near_index = pbench 봉인 묶음 0.1판 — 한 실행의 셋)를 먼저 돌리거나, 레시피의 참조(art://…)를 고칩니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물·파일이 계약 검사를 통과하지 못했거나 reuse 가 같은 도구·같은 모델의 장부가 아닙니다(메시지에 검사 이름). 앞 단계를 고친 판으로 다시 돌리거나, 가상 표·차단 목록 파일의 sha256 을 설정과 맞춥니다",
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
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다(출력 루트에 _tmp-… 디렉터리로 남김). status.json 의 failures 를 도구 관리자(저장소 이슈)에게 넘기고 고친 판으로 다시 돌립니다",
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
        "recovery": "끝점이 도구 호출을 돌려주지 않습니다(서버가 도구 호출 파서 없이 뜸) — 서버 기동 인자를 확인합니다(판정 칸은 도구 반복)",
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
    "pack_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "생성기 묶음(tools/casegen/pack)의 선언이 잘못됐습니다 — 메시지가 가리키는 파일·키(pack.yaml 꼴·가리키는 파일·skill 머리·스키마·파라미터 참조)를 고친 뒤 같은 명령",
    },
    "pack_version_not_bumped": {
        "class": "config",
        "exit": 2,
        "recovery": "묶음의 요청 쪽 파일(skill·프롬프트·스키마·점검표·pack.yaml 선언)이 직전 승인 산출과 다른데 pack.yaml 의 version 이 그대로입니다 — version 을 올린 뒤 같은 명령",
    },
    "plugin_unknown": {
        "class": "config",
        "exit": 2,
        "recovery": "묶음이나 설정이 고른 플러그인·검증기 이름이 등록표에 없습니다 — 이름을 바로잡거나 도구 plugins 에 등록한 뒤 같은 명령",
    },
    "replay_miss": {
        "class": "contract",
        "exit": 1,
        "recovery": "재생 중 기준 장부에 없는 호출이 나왔습니다(요청 본문이 기준과 달라짐 — 보낸 호출은 0). 메시지의 call_key·칸·단위·차례가 첫 차이입니다 — 코드·묶음·검사기가 기준 장부를 만든 판과 같은지 확인하고, 다르면 기준 장부를 다시 고르십시오",
    },
    "role_model_not_allowed": {
        "class": "config",
        "exit": 2,
        "recovery": "한 run 안 모델 역할이 허용 범위를 넘었습니다 — 생성 모델은 하나, 판정 모델은 짝 하나까지만 됩니다(D2-0442·D2-0453). 모델 목록(model·paired_models)을 줄인 뒤 같은 명령",
    },
    "share_tag_unknown": {
        "class": "config",
        "exit": 2,
        "recovery": "이 도구의 경찰 몫 이름 `casegen` 이 config `sft.mix.police_share_extra_targets`(경찰 몫 덧붙임 목록)에 없습니다 — 이름이 없으면 혼합 단계가 이 레코드를 경찰 몫으로 세지 않습니다(사람 결정 D2-0557 ②). 그 목록에 `casegen` 을 적습니다. 기존 목록 `sft.mix.police_share_targets` 에 넣지 않습니다(그 목록을 받는 끝난 생성·변환 단계가 낡음)",
    },
    "review_mismatch": {
        "class": "config",
        "exit": 2,
        "recovery": "죄명 표 판정 파일(<경로>)이 시트와 맞지 않습니다 — 시트를 다시 지었으면 새 시트로 두 판정을 받고 경로·sha 를 설정(casegen.offense_table_review)에 적습니다. 경로와 sha256 은 함께 적습니다",
    },
    "offense_phrase_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "죄명 표 <죄명> 의 법정형 구절이 현행 <법령> <조> 본문에 없습니다 — 법이 바뀌었을 수 있습니다. 표 행(src/pmodel_casegen/offense_table.py)을 고쳐 다시 판정받습니다",
    },
}
