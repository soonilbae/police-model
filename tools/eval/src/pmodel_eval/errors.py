# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 기계적 사본(`toolspec --check` 와 단위 시험이 대조).

status.json 의 error_type 은 이 이름 가운데 하나다. 메시지 = 무엇이 / 왜, recovery = 어떻게.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않습니다(메시지의 키). config 의 bench.mcq_position·eval.bootstrap_n·bench.fewshot·eval.item_forms 와 레시피 단계를 고칩니다(few-shot 은 예시 묶음 입력 shots 와 fewshot_k 를 둘 다 주거나 둘 다 주지 않습니다 — 닫힌 책에는 fewshot_seed 도 주지 않습니다. forms·formcheck 명령에는 평가 칸(suite·model 등)을, evaluate 에는 표지 명령 칸(qa·pool·sheet·item_forms)을 주지 않습니다. heldsuite 는 task 와 그 과제의 입력·seed·size·strata(config eval.held_suites)만 받습니다). 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: engine = hf(우도)·vllm(생성), scoring = letter_likelihood 또는 generate_parse(실행 하나에 하나 — 생성은 engine = vllm·0샷만), position = balanced_cyclic, condition = closed 또는 fewshot — few-shot 은 채팅 틀이 없는 체크포인트에만). 그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물(평가 묶음·체크포인트)이 없거나 content_id 가 다릅니다 — 앞 단계(pbench holdout·ckpt import·cpt train)를 먼저 돌리고 레시피 참조를 확인합니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이 타입 경계 검사를 통과하지 못했거나, 평가할 모델을 세 꼴(model · model_native · 비병합 model_base + adapter + adapter_check) 가운데 정확히 하나로 주지 않았거나, 비병합 입력의 짝(기반·어댑터·점검)이 맞지 않습니다. 메시지의 검사 이름을 보고 레시피의 consumes 와 그 입력을 만든 단계를 고칩니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회됐습니다. `pmodel show` 로 철회 이유를 보고, 상류를 다시 만들거나 `pmodel decide` 로 위험 감수를 결정합니다",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "평가 묶음의 rights.evaluate 가 deny 입니다. 원천 권리(sources.toml)를 사람이 정하거나 그 문항을 평가 묶음에서 뺍니다",
    },
    "sealed_access_denied": {
        "class": "human",
        "exit": 2,
        "recovery": "봉인 평가 문항(판정 시험)은 spine 이 판정 단계에서만 엽니다 — 그 단계를 `pmodel run <단계> --open-sealed <결정 번호>` 로 돌리고, 결정 번호는 `pmodel decide` 의 봉인 열기 항목이 만듭니다. 세로 한 줄(판 1)에는 봉인 단계가 없으므로 이 오류가 나면 입력 묶음이 잘못 이어진 것입니다 — `pmodel show <입력>` 으로 tier 를 확인합니다",
    },
    "engine_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "GPU 단계 환경(train-hf)이 없거나 지금 인터프리터가 그 환경이 아닙니다. docs/design/vertical-slice.md §A2.1 순서대로 — scripts/setup/train_hf_env.sh 를 돌리고, pmodel.toml 에 [images.\"pmodel/train-hf\"] 줄을 켠 뒤, 같은 명령을 --precheck-only 로 다시 돌립니다(이 도구가 확인하는 의존: torch·transformers·tokenizers·safetensors·accelerate·huggingface_hub·zstandard — 판은 containers/train-hf/uv.lock)",
    },
    "gpu_unavailable": {
        "class": "environment",
        "exit": 2,
        "recovery": "torch 가 GPU 를 보지 못합니다. CUDA_VISIBLE_DEVICES·드라이버(nvidia-smi)를 확인하고, 다른 프로세스가 GPU 를 쓰고 있지 않은지 봅니다",
    },
    "gpu_memory_insufficient": {
        "class": "resource",
        "exit": 2,
        "recovery": "추론 메모리 추정이 GPU 한 장의 90% 를 넘습니다. 문항이 너무 긴 과제는 limit 로 먼저 확인하거나 더 작은 모델로 확인합니다",
    },
    "fewshot_pool_sealed": {
        "class": "input",
        "exit": 2,
        "recovery": "예시 묶음(shots)의 tier 가 easy·main 이 아닙니다 — 봉인 tier(final_aux·final_heldout)의 문항은 예시로도 쓰지 않습니다. 개발용(easy·main) 예시 묶음을 레시피의 shots 에 잇습니다(예시 묶음 만드는 단계는 pbench 개발 묶음 run)",
    },
    "fewshot_overlap": {
        "class": "input",
        "exit": 2,
        "recovery": "시험 묶음과 예시 묶음에서 문항 id 또는 묶음(group_id)이 겹치거나 같은 산출물을 둘 다에 줬습니다(메시지의 수 — 글은 싣지 않음). 시험 묶음과 서로소인 예시 묶음을 레시피의 shots 에 잇습니다 — 겹침은 그 묶음을 만든 pbench 단계가 서로소로 만들었어야 하는 것입니다",
    },
    "fewshot_pool_too_small": {
        "class": "input",
        "exit": 2,
        "recovery": "예시 묶음에서 어떤 과제의 (시험과 질문이 같은 문항을 뺀) 서로 다른 묶음이 fewshot_k 보다 적습니다(메시지의 과제·수). 예시 수 config bench.fewshot.mcq 를 줄이거나 예시 풀이 더 큰 묶음을 잇습니다 — 도구는 예시를 조용히 줄이거나 다른 과제에서 채우지 않습니다",
    },
    "forms_source_unmapped": {
        "class": "input",
        "exit": 2,
        "recovery": "이 원천(또는 그 하위 과제)은 문항 꼴 규칙표(tm-1)에 없습니다 — 표지 단계의 입력에서 빼거나, 원천을 더하는 규칙 판(tm-2)을 계약 회차에서 정합니다",
    },
    "sheet_pool_sealed": {
        "class": "human",
        "exit": 2,
        "recovery": "표지 확인 시트는 열린 묶음(easy·main)에서만 뽑습니다 — 봉인 묶음(최종 보존·최종 보조)을 pool 로 주지 않습니다",
    },
    "forms_rule_unknown": {
        "class": "input",
        "exit": 2,
        "recovery": "표지 산출의 규칙 판을 이 평가 도구가 모릅니다 — 같은 판의 eval 로 표지 단계를 다시 돌립니다",
    },
    "forms_incomplete": {
        "class": "input",
        "exit": 2,
        "recovery": "표지 산출이 이 평가 묶음의 문항을 다 덮지 않습니다(빠진 문항 수·예시 id) — 같은 반입 산출로 표지 단계를 다시 돌리고 승인합니다",
    },
    "judgments_unfilled": {
        "class": "human",
        "exit": 2,
        "recovery": "확인 양식에 빈 판정 칸이 있습니다(행 수) — 채우거나 `모름` 으로 적은 뒤 다시 들입니다",
    },
    "judgments_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "양식의 행이 시트와 다릅니다 — 이 시트(content_id 앞 12자)에서 나온 양식인지, 판정 칸 값이 허용 값(사례·아님·모름 / 맞음·아님·모름)인지 확인합니다",
    },
    "judgments_pin_mismatch": {
        "class": "human",
        "exit": 2,
        "recovery": "양식 파일의 sha256 이 설정에 적은 값과 다릅니다 — 양식을 고쳤다면 설정의 judgments_sha256 을 새 값(메시지에 적음)으로 바꿉니다",
    },
    "held_input_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "떼어 둔 몫 묶음의 입력 판이 맞지 않습니다 — 019·115 반입 기록이 보존 목록을 지은 판이 아니거나, 법령 문답 반입마다 그 반입으로 학습 자료를 지은 trainset 산출(law_train)이 정확히 하나가 아니거나 그 산출이 쓴 보존 목록 판(resolved_config 의 registry_final)이 이 묶음의 보존 목록과 다르거나, 근거 충실성의 제외 묶음(exclude_suite)이 같은 보존 목록·115 반입으로 지은 쟁점 판단 묶음이 아니거나, 기한 계산의 학습 산출(calc_sft·calc_rl)이 쓴 판정 시트(resolved_config 의 calc_sheet)가 입력 판정 시트와 다르거나 규칙표 판정 파일(config trainset.rule_calc)이 시트와 맞지 않습니다(메시지의 항목·content_id 앞 12자). 레시피 입력 참조를 같은 판(@v<N>)으로, 판정 파일 자리는 trainset 과 같은 값으로 맞춥니다",
    },
    "held_empty": {
        "class": "input",
        "exit": 2,
        "recovery": "고른 문항이 0 입니다 — 보존 목록 판과 원천 이름을 확인합니다(`pmodel show <보존 목록 단계>`)",
    },
    "held_short": {
        "class": "input",
        "exit": 2,
        "recovery": "적격 문항이 규모보다 적습니다(메시지의 수/규모) — 조용히 적게 내지 않습니다. 층 순서·제외 사유 measure 를 보고 사람이 규모(config eval.held_suites.size)를 정합니다",
    },
    "review_mismatch": {
        "class": "config",
        "exit": 2,
        "recovery": "설정의 판정 파일이 시트와 맞지 않습니다(메시지의 경로·시트 12자·항목). 시트를 다시 만들었으면 새 시트로 두 판정을 다시 받고 경로·sha 를 설정(eval.final_qc.review)에 적습니다(봉인 범위는 다시 열 수 없으니 시트 판을 바꾸지 않습니다)",
    },
    "review_text_found": {
        "class": "config",
        "exit": 2,
        "recovery": "판정 파일·지시문 사본·열람 장부의 메시지의 파일·줄에 문항 글과 같은 20자 이상이 있습니다(또는 봉인 범위의 근거 칸이 비지 않았거나 근거가 200자를 넘습니다) — 그 줄의 근거를 코드로 바꾸고 sha 를 다시 적습니다",
    },
    "review_pending": {
        "class": "config",
        "exit": 2,
        "recovery": "판정 파일 경로가 비었습니다 — 판정 전에는 이 단계를 돌리지 않습니다(두 판정과 열람 장부가 끝나면 조율자가 설정 eval.final_qc.review.<범위> 에 경로·sha256 을 적습니다)",
    },
    "model_declaration_missing": {
        "class": "human",
        "exit": 2,
        "recovery": "체크포인트의 등록부 선언(chat_template·thinking)에 빈 항목이 있습니다(메시지의 항목). config base_model.models.<이름> 에 적고 ckpt import 부터 다시 — 학습한 체크포인트라면 선언을 실은 init 으로 다시 학습해야 하므로 조율자에게 먼저 알립니다",
    },
    "thinking_cannot_be_disabled": {
        "class": "human",
        "exit": 2,
        "recovery": "이 모델은 생각 모드가 기본으로 켜져 있고 끄는 법이 선언되지 않았습니다. 모델 카드에서 끄는 법을 찾아 config base_model.models.<이름>.thinking 의 off_method·off_value 를 적거나, 이 행을 baseline.matrix 에서 뺍니다",
    },
    "engine_version_mismatch": {
        "class": "environment",
        "exit": 2,
        "recovery": "설치된 생성 엔진(vllm·torch·transformers) 판이 이미지 잠금 파일 containers/infer-vllm/uv.lock 과 다릅니다(메시지의 판). 그 잠금 파일로 이미지를 다시 만들고 pmodel.toml 의 [images.\"pmodel/infer-vllm\"] 가 그 환경을 가리키는지 확인합니다",
    },
    "engine_network_open": {
        "class": "environment",
        "exit": 2,
        "recovery": "생성 엔진을 루프백만 있는 네트워크 이름공간에서 띄울 수 없습니다(망 장치가 있고 unshare -rn 이 안 됨). 네트워크 없는 이름공간·컨테이너에서 돌리거나 사용자 이름공간을 허용한 뒤 같은 명령을 --precheck-only 로 다시 확인합니다",
    },
    "engine_batch_invariant_unsupported": {
        "class": "human",
        "exit": 2,
        "recovery": "생성 엔진이 이 모델 구조에서는 배치 불변 계산 모드(묶음 구성과 무관하게 같은 답을 내는 계산)를 켤 수 없습니다(메시지의 엔진 글). 측정만 하는 모델이면 레시피 그 단계의 파라미터 batch_invariant 를 best_effort 로 두어 끄고 잽니다(결과에 「배치 불변 아님」이 남음). 학습·연구 갈래에 쓰는 측정이면 끄지 말고 조율자에게 알려 모델·엔진 판을 다시 고릅니다",
    },
    "validity_inputs_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "관문 입력의 결과 묶음이 서로 다른 모델에서 왔습니다(메시지의 id 목록). 한 모델의 우도·생성 결과만 넣습니다 — 레시피 validity 단계의 likelihood·generation 이 model 과 같은 체크포인트의 평가 run 을 가리키는지 확인합니다",
    },
    "oom": {
        "class": "resource",
        "exit": 1,
        "recovery": "같은 명령을 다시 — 배치는 도구가 절반으로 줄여 다시 하지 않음(자동 재시도 없음, D2-0043); 문항이 너무 긴 과제는 limit 로 먼저 확인",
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
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. status.json 의 failures 를 도구 관리자(저장소 이슈)에게 넘깁니다",
    },
    "trainblock_empty": {
        "class": "input",
        "exit": 2,
        "recovery": "열쇠가 0 입니다 — 입력 반입 산출의 질문 칸을 확인합니다(`pmodel show <반입 단계>`)",
    },
    "trainblock_source_empty": {
        "class": "input",
        "exit": 2,
        "recovery": "<원천>에서 지은 열쇠가 0 이거나 질문 글이 빈 기록이 <n> 입니다(메시지의 원천·수) — 반입 기록의 질문 칸과 지시문 칸을 확인합니다(`pmodel show <반입 단계>`); 이 원천을 빼지 말고 반입 어댑터를 고칩니다",
    },
    "engine_adapter_partial": {
        "class": "environment",
        "exit": 2,
        "recovery": "엔진이 어댑터의 대상 층을 다 싣지 못했습니다(메시지의 모듈 수). 엔진 판·모델 구조를 eval adaptercheck 로 확인하고, 안 되면 eval.md §42.3 의 대안(native 클래스 강제 · hf 엔진 생성)을 조율자에게 알립니다",
    },
    "adapter_check_failed": {
        "class": "human",
        "exit": 2,
        "recovery": "동일성 점검이 통과하지 못했습니다. 산출 adapter_check.json 의 reasons 를 보고 엔진 경로(적재·배율·이름 대응)를 고친 뒤 같은 명령을 다시 돌립니다 — 문턱을 넓히지 않습니다(바꿀 까닭이 실측이면 장부에 올림)",
    },
    "endpoint_not_declared": {
        "class": "config",
        "exit": 2,
        "recovery": "이 모델의 끝점 표가 이 기계 설정에 없습니다 — `pmodel.toml` 에 `[endpoints.\"<등록부 이름>\"]`(url·key_env·model·max_len)를 적은 뒤 같은 명령",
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
    "endpoint_not_local": {
        "class": "config",
        "exit": 2,
        "recovery": "끝점 표의 url 이 이 기계가 아닙니다 — 평가 문항은 이 기계 밖으로 보내지 않습니다. 이 서버에 그 모델을 띄우고 pmodel.toml 끝점 표의 url 을 127.0.0.1 로 고친 뒤 같은 명령(밖으로 보내야 하면 사람 결정)",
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
