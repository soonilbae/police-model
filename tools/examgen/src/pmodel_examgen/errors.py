# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(대조 시험 test_copies_match_tool_toml, `toolspec --sync-copies`).

status.json 의 error_type 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜 / 어떻게(recovery)」.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않거나 이 명령이 받지 않는 키를 씁니다(docs/tools/examgen.md §9). 메시지의 키 이름대로 config.local.yaml 또는 recipe.yaml 을 고칩니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "그 값(용도)은 아직 구현되지 않았습니다 — 메시지의 구현된 값으로 바꿉니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 없거나 content_id·타입이 다릅니다. 앞 단계(pool = trainset exam_pool <원천>, registry·blocklist = pbench 봉인 묶음 — 한 실행의 셋)를 먼저 돌리거나, 레시피의 참조(art://…)를 고칩니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 계약 검사를 통과하지 못했거나 reuse 가 같은 도구·같은 모델의 장부가 아닙니다(메시지에 검사 이름). 거짓 문장의 재료 풀(`trainset exam_pool <원천>`)을 지을 때의 보존 목록이 이 실행과 다르면, 평가 보존 문장이 거짓 보기 재료로 새지 않게 같은 목록이어야 합니다 — 풀 단계를 지금 보존 목록으로 다시 돌린 뒤 이 단계를 다시 돌립니다",
    },
    "source_not_allowed": {
        "class": "input",
        "exit": 2,
        "recovery": "풀에 이 도구가 받지 않는 원천이 있습니다(받는 원천: 법령·판례·경찰대학 교재·경찰 업무 매뉴얼 — 수사 교재 사건기록은 뺌). 레시피 pool 입력을 네 원천 가운데 하나의 풀로 바꾼 뒤 같은 명령",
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
        "recovery": "생성기 묶음(tools/examgen/pack)의 선언이 잘못됐습니다 — 메시지가 가리키는 파일·키(pack.yaml 꼴·가리키는 파일·skill 머리·스키마·파라미터 참조)를 고친 뒤 같은 명령",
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
    "judge_self_judging": {
        "class": "config",
        "exit": 2,
        "recovery": "판정 모델 <이름> 이 생성 모델과 같습니다(교차 판정 — D2-0453 ②). config 의 교차 판정 짝 표를 「생성 Qwen → 판정 gpt-oss」로 맞춘 뒤 다시",
    },
}
