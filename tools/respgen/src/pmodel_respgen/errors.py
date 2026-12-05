# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 사본(대조: `toolspec --check`, 갱신: `toolspec --sync-copies`).

status.json 의 error_type 은 반드시 이 이름 중 하나다. 메시지 = 「무엇이 / 왜 / 어떻게(recovery)」.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않거나(메시지의 키 이름) 사람 결정 값 밖이거나(form = rationale_then_answer_line · keep = answer_match_only — config sft.response_form) 다른 명령 전용 파라미터를 받았습니다(params.command_fit — selfrw 는 records·form·keep·take 를, selfgen 은 mixed·verifier·evidence·rewriter·max_new 등을 받지 않음). config.local.yaml 또는 recipe.yaml 을 고칩니다. 다음: 같은 명령에 --precheck-only",
    },
    "param_value_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "사람이 정할 값이 비어 있습니다(메시지의 config 키). 재작성·생성 모델 이름(config base_model.instruct_pairs 의 주 모델 기반 칸 · base_model.deploy_start)이면 짝 표에 짝 공식 지시 모델을 적는 일이, selfrw 의 sft.selfrw.max_new·facts_keep_min·on_fail·sft.training.seq_len 이나 selfgen 의 sft.selfrw.replay_take.<원천> 이면 그 값을 적는 일(사람 결정 Q2-247)이 먼저입니다. 다음: 같은 명령에 --precheck-only",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 없거나 content_id 가 다릅니다. 앞 단계(records = trainset build, model = ckpt import, verifier = trainset verifiers, evidence = prep clean)를 먼저 돌리거나 레시피의 참조(art://…)를 고칩니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이 계약에 맞지 않습니다(메시지의 검사 이름 — inputs.types: 역할 타입 · inputs.single_source: 원천 하나 · inputs.scope_known: 대상 표 RW_SCOPE_V1 밖 과제 · inputs.mixed_not_selfrw: 이미 자기 재작성된 혼합 · inputs.selfgen_source: 일반 지시 원천의 general_sft_jsonl 만·안전 기록은 사람 결정 Q2-239 전 · model.revision_pinned: 40 자리 판 · evidence.covers: 조 글 근거). 원천별 run 으로 나누거나, 단계의 입력을 계약의 타입으로 바꾸거나(selfrw = mix 의 혼합, selfgen = trainset general), 새 과제는 대상 표 판을 올리는 계약 회차가 먼저입니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회되었거나 계보를 확인하지 못했습니다. `pmodel status` 로 철회 사건을 보고, 철회된 상류를 고친 판으로 다시 만든 뒤 이 명령을 다시 돌립니다",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "입력 기록의 권리에서 train 이 deny 입니다. 원천 권리(레시피 sources.toml 의 그 원천 항목)는 사람이 정하는 값입니다",
    },
    "rewriter_not_pair": {
        "class": "config",
        "exit": 2,
        "recovery": "받은 재작성·생성 모델 체크포인트의 repo·revision 이 단계가 넘긴 모델의 등록부 항목(config base_model.models.<이름>)과 다르거나, selfgen 의 생성 모델이 C 갈래 출발 모델(base_model.deploy_start — null 이면 짝)이 아닙니다(메시지에 둘 다). 단계의 model 입력을 그 모델의 반입 산출로 바꾸거나, 단계의 rewriter·rewriter_entry(selfgen 은 generator·generator_entry)가 같은 모델을 가리키게 고칩니다. 짝 표·배포 출발을 고치려면 먼저 사람 결정을 받습니다. 다음: 같은 명령에 --precheck-only",
    },
    "model_declaration_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "재작성 모델의 체크포인트 선언에 chat_template = from_tokenizer 가 없습니다. 등록부 base_model.models.<이름> 의 chat_template·thinking 선언을 채우고 ckpt import 를 다시 돌린 뒤 같은 명령",
    },
    "thinking_cannot_be_disabled": {
        "class": "config",
        "exit": 2,
        "recovery": "재작성 모델의 체크포인트 선언에 생각 끄는 법(thinking.off_method ≠ none 또는 default = off)이 없습니다. 등록부 base_model.models.<이름> 의 thinking 선언을 채우고 ckpt import 를 다시 돌린 뒤 같은 명령",
    },
    "model_output_not_allowed": {
        "class": "rights",
        "exit": 2,
        "recovery": "재작성 모델의 계열·라이선스가 출력 학습 금지 목록(config qa.llm_generated_policy.prohibited_models — D2-0068 ②)에 걸립니다. 짝·배포 출발 모델을 허용 계열로 고르는 일은 사람 결정입니다",
    },
    "verifier_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "대상 과제가 쓰는 검증기가 검증기 묶음에 없거나 판·sha 가 대상 표(RW_SCOPE_V1 — vf-3)와 다릅니다(메시지에 이름·판). trainset verifiers 를 새 판으로 다시 내고 승인한 뒤 같은 명령 — 묶음 판이 올라갔으면 대상 표 판을 올리는 구현 회차가 먼저입니다",
    },
    "gpu_unavailable": {
        "class": "environment",
        "exit": 2,
        "recovery": "보이는 GPU 가 없거나 장당 메모리가 모델 bf16 크기 × 1.3 보다 작습니다. CUDA_VISIBLE_DEVICES·드라이버(nvidia-smi)와 다른 프로세스의 GPU 사용을 확인합니다. 배선 점검은 engine = fake 로 GPU 없이 돕니다",
    },
    "engine_version_mismatch": {
        "class": "environment",
        "exit": 2,
        "recovery": "설치된 vllm·torch·transformers 판이 이미지 잠금 파일(containers/infer-vllm/uv.lock)과 다르거나 잠금 파일이 없습니다(메시지에 패키지·판). containers/infer-vllm 의 잠금대로 환경을 다시 맞춘 뒤 같은 명령",
    },
    "engine_network_open": {
        "class": "environment",
        "exit": 2,
        "recovery": "엔진을 루프백만 있는 네트워크 이름공간에서 띄울 수 없습니다(지금 이름공간에 망 장치가 있고 `unshare -rn` 이 안 됨). 망 없는 컨테이너·이름공간에서 다시 실행합니다(엔진 작업 프로세스는 HF_HUB_OFFLINE=1 로 뜸)",
    },
    "disk_full": {
        "class": "resource",
        "exit": 1,
        "recovery": "출력 루트의 여유 공간이 부족합니다. 공간을 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮긴 뒤 같은 명령을 다시 돌립니다(다 쓴 샤드의 생성 결과는 부분 산출에 남아 이어 받음)",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "출력 루트에 쓸 수 없습니다. pmodel.toml 의 output_dir 경로와 권한을 확인합니다",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "재사용하려던 같은 계보 키의 완성본이 manifest 와 다릅니다(손으로 고쳤거나 깨짐). 산출물은 고치지 않습니다 — 메시지의 그 디렉터리를 관리자에게 알리고, 철회한 뒤 다시 돌립니다",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다(출력 루트에 _tmp-… 디렉터리로 남김 — 생성 결과는 부분 산출에 남음). 도구 결함이므로 메시지(검사 이름)를 붙여 도구 관리자에게 알립니다",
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
    "endpoint_not_local": {
        "class": "config",
        "exit": 2,
        "recovery": "끝점 표의 url 이 이 기계가 아닙니다 — 평가 문항은 이 기계 밖으로 보내지 않습니다. 이 서버에 그 모델을 띄우고 pmodel.toml 끝점 표의 url 을 127.0.0.1 로 고친 뒤 같은 명령(밖으로 보내야 하면 사람 결정)",
    },
    "endpoint_credentials_invalid": {
        "class": "environment",
        "exit": 2,
        "recovery": "끝점 자격 증명 파일을 쓸 수 없습니다(메시지의 닫힌 사유 — 파일 없음 · 읽기 권한 없음 · 권한이 너무 넓음 · JSON 아님 · 꼴이 다름 · 토큰 주소 허용 밖 · 프로젝트 id 꼴 아님 · 개인 키 해석 실패) — 인증 파일의 그 변수에 서비스 계정 키 파일의 절대 경로를 적고 파일 권한을 600 으로 둔 뒤 같은 명령. 파일 내용·경로는 화면·로그에 쓰지 않습니다",
    },
    "endpoint_token_failed": {
        "class": "environment",
        "exit": 2,
        "recovery": "구글 인증 서버가 접근 토큰 발급을 거부했습니다(메시지의 닫힌 사유) — invalid_grant 면 이 기계 시계가 맞는지(UTC 동기)와 서비스 계정 키가 폐기되지 않았는지 확인한 뒤 같은 명령",
    },
    "verify_probe_failed": {
        "class": "input",
        "exit": 2,
        "recovery": "끝점 형식 점검 실패: 메시지의 항목(① 모델 ID·문맥 상한 · ③ 추론 분리 · ④ 구조 출력) — 끝점 모델 ID·문맥 상한·추론 분리·구조 출력을 확인하고 pmodel.toml 끝점 표를 맞춘 뒤 같은 명령",
    },
    "verify_missing_excess": {
        "class": "human",
        "exit": 2,
        "recovery": "끝점 응답 결측 몫이 상한(qa.gen.verify.missing_max_share)을 넘었습니다(메시지에 두 값) — 끝점 상태·출력 상한(qa.gen.verify.max_tokens)을 확인하고 같은 명령(재사용 장부로 성공한 호출은 다시 보내지 않음). 산출은 출력 루트의 _tmp-… 디렉터리에 남습니다",
    },
    "internal_error": {
        "class": "bug",
        "exit": 1,
        "recovery": "예상하지 못한 예외입니다(도구 결함). status.json 의 traceback 을 붙여 도구 관리자(저장소 이슈)에게 알립니다. 다 쓴 샤드의 생성 결과는 부분 산출에 남아 같은 명령이 이어 받습니다",
    },
}
