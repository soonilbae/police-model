# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 기계적 사본(`toolspec --check` 와 단위 시험이 대조).

status.json 의 error_type 은 이 이름 가운데 하나다. 메시지 = 무엇이 / 왜, recovery = 어떻게.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않습니다(메시지의 키). config 의 sft.training·sft.lora_arm·sft.instruct_start·compute 를 고친 뒤 같은 명령을 --precheck-only 로 다시 확인합니다",
    },
    "param_value_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "사람이 정할 값(학습률 sft.training.lr · 걸음당 기록 sft.training.records_per_step — LoRA 는 sft.lora_arm.grad_accum)이 비었습니다. 도구는 기본값으로 대신하지 않습니다 — 정한 값을 config.local.yaml 에 적은 뒤 --precheck-only 로 다시 돌립니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(메시지의 구현된 값 — training_method = full·lora · lora.dropout = 0 · lora 대상 층이 init 가중치에 있음 · generation_template_required = true · 생각 끄는 법 template_kwarg·none · fused_loss 는 동일성 시험을 통과한 구조만 · 기록 경계 주의 차단이 걸리는 모델 구조만). config.local.yaml 에 구현된 값을 적거나 그 값을 구현하는 도구 판을 기다립니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물(지시학습 혼합·출발 체크포인트·틀 출처)이 없거나 content_id 가 다릅니다 — 앞 단계(mix sft·ckpt import·cpt)를 먼저 돌리고 레시피 참조를 확인합니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 단계를 다시 돌립니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이 경계 검사(타입·mix 의 요구 검사·체크포인트 꼴·기록 꼴·생각 표지·자리표 표지·응답 비어 있음)를 통과하지 못했습니다. 메시지의 검사 이름과 기록 id 로 그 입력을 만든 단계(mix·respgen·ckpt)를 고쳐 다시 돌립니다",
    },
    "model_declaration_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "틀 출처(chat_source)의 checkpoint.json 에 등록부 선언(declaration)이 없습니다. 등록부(config base_model.models)의 선언을 실어 ckpt import 를 다시 돌린 산출을 묶습니다",
    },
    "chat_source_required": {
        "class": "input",
        "exit": 2,
        "recovery": "출발 체크포인트에 채팅 틀 선언이 없습니다(기반 모델). 단계에 chat_source 입력으로 짝 공식 지시 모델의 반입 산출을 묶습니다(config base_model.instruct_pairs)",
    },
    "chat_source_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "틀 출처의 어휘(토큰 → id·vocab_size)·계열·구조가 출발 체크포인트와 다릅니다(메시지의 다른 칸). 같은 계열의 짝 지시 모델을 묶습니다",
    },
    "template_unmarked": {
        "class": "config",
        "exit": 2,
        "recovery": "채팅 틀(sha256 앞 12자는 메시지)의 응답 표시 사본이 도구 틀 표(tpl-marks-2)에 없습니다. 새 모델 틀이면 표에 표시 사본을 더하는 도구 판 올림이 필요합니다(sft.md §4.3)",
    },
    "template_not_prefix": {
        "class": "input",
        "exit": 2,
        "recovery": "기록에서 학습 렌더의 손실 밖 머리가 평가 render-7 의 생성 직전 프롬프트와 다릅니다(id 목록은 메시지). 마지막 사용자 턴이 도구 응답 꼴인 기록이거나 틀 표의 사본이 공식 틀과 다른 것입니다 — 그 기록을 만든 단계에서 빼거나 표를 고칩니다",
    },
    "mask_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "기록에서 응답 구간 두 판정(표시 틀 · 자리표 차분)이 어긋났습니다(id 목록은 메시지). 틀 표의 사본이 공식 틀과 같은지 확인합니다 — 표를 고치는 일은 도구 판 올림입니다",
    },
    "records_too_long": {
        "class": "input",
        "exit": 2,
        "recovery": "seq_len 을 넘는 기록의 몫이 상한 0.5% 를 넘습니다(메시지의 몫). config sft.training.seq_len 을 늘리거나 mix 의 sft.mix.long_response_max_tokens 로 혼합에서 거릅니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회됐습니다. `pmodel show` 로 철회 이유를 보고, 상류를 다시 만들거나 `pmodel decide` 로 위험 감수를 결정합니다",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "학습 자료의 rights.train 이 deny 입니다. 원천 권리(sources.toml)를 사람이 정하거나 그 원천을 혼합에서 뺍니다",
    },
    "engine_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": "GPU 단계 환경(train-hf)이 없거나 지금 인터프리터가 그 환경이 아닙니다. docs/design/vertical-slice.md §A2.1 순서대로 scripts/setup/train_hf_env.sh 를 돌린 뒤 다시 돌립니다",
    },
    "gpu_unavailable": {
        "class": "environment",
        "exit": 2,
        "recovery": "torch 가 GPU 를 보지 못하거나 num_gpus 보다 적게 봅니다. CUDA_VISIBLE_DEVICES·드라이버(nvidia-smi)를 확인하고, 다른 프로세스가 GPU 를 쓰고 있지 않은지 봅니다",
    },
    "memory_insufficient": {
        "class": "resource",
        "exit": 2,
        "recovery": "장당 필요 메모리 추정이 GPU 한 장 메모리에서 여유 몫을 뺀 값을 넘습니다(메시지의 추정). num_gpus 를 늘리거나 config.local.yaml 에 sft.training.memory.activation_checkpointing: true 를 적습니다 — 여유 몫(compute.train_memory_headroom_share)은 사람이 정한 값이라 이 오류를 피하려고 낮추지 않습니다",
    },
    "disk_insufficient": {
        "class": "resource",
        "exit": 2,
        "recovery": "출력 자리의 여유 디스크가 내보내기·재개 상태 어림의 1.2배보다 적습니다(메시지의 필요·여유). 자리를 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮깁니다",
    },
    "output_not_writable": {
        "class": "environment",
        "exit": 2,
        "recovery": "출력 루트에 쓸 수 없습니다. pmodel.toml 의 output_dir 경로와 권한을 확인합니다",
    },
    "oom": {
        "class": "resource",
        "exit": 1,
        "recovery": "학습 중 GPU 메모리가 모자랐습니다. num_gpus 를 늘리거나 config.local.yaml 에 sft.training.memory.activation_checkpointing: true(또는 fused_loss: true)를 적고 같은 명령을 다시 돌립니다 — 재개 상태가 있으면 거기서 이어 갑니다",
    },
    "nan_loss": {
        "class": "data",
        "exit": 1,
        "recovery": "손실이 NaN 입니다 — 학습률(sft.training.lr)이 너무 큰지 보고, 같은 명령을 --limit 1 로 돌려 첫 걸음을 봅니다(trace·logs/selfcheck.json)",
    },
    "artifact_check_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "같은 derivation_key 의 완성본이 manifest 와 다르거나(재해시 불일치) 단독 재검사에서 걸렸습니다. 산출물은 고치지 않습니다(불변) — 그 산출을 지우고 다시 만들지 사람이 정합니다",
    },
    "preflight_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "승인된 출발 전 점검이 이 run 과 다른 자료·모델 모양·장비 설정으로 만든 것입니다(메시지의 다른 칸). 같은 설정으로 preflight 를 다시 돌려 승인합니다",
    },
    "preflight_check_failed": {
        "class": "human",
        "exit": 2,
        "recovery": "출발 전 점검이 통과하지 못했습니다(메시지의 점검 번호와 내용 — sft.md §11). ① 틀 표·혼합 · ② 손실 계산 경로 · ④ 기록 경계 주의 차단 구현 · ⑤ 재개 · ⑥ 내보내기 · ⑦ 장 수·묶음·메모리 식 · ⑧ 병합 배율·대상 층 · ⑨ 망각 문항이 이 init 으로 만들어졌는지·배치 구성. 원인을 고친 뒤 점검을 다시 돌립니다 — 기준값을 바꾸려면 먼저 결정을 받습니다",
    },
    "probe_required": {
        "class": "input",
        "exit": 2,
        "recovery": "공식 지시 모델에서 출발하는 지시학습은 망각 경보 문항(eval probe — 같은 출발 모델)이 필요합니다(D2-0579 [5]). 단계에 probe 입력으로 같은 출발 모델의 eval probe 산출을 묶습니다",
    },
    "resume_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "이어 받은 학습 상태가 이 단계와 다른 자료·출발·설정·장 수로 만든 것입니다(메시지의 칸). 같은 사슬의 앞 조각(train-part) 상태를 묶습니다",
    },
    "alarm_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "지점 평가 결과가 앞 조각의 지점 모델을 잰 것이 아니거나, 출발 모델의 같은 묶음·같은 채점(생성 채점·생각 끔)이 아닙니다(메시지의 어긋난 칸). 앞 조각의 point 를 eval 로 같은 묶음·같은 설정으로 다시 채점해 묶습니다",
    },
    "sft_forgetting_alarm": {
        "class": "human",
        "exit": 2,
        "recovery": "지점 모델의 일반 능력(생성 채점 평균)이 출발보다 기준 넘게 떨어져 다음 조각을 시작하지 않았습니다(메시지의 지점·하락·구간). 계속하려면 config.local.yaml 에 sft.alarm.instruct_start.acknowledged_until_share: <그 지점 몫> 을 적고 같은 단계를 다시, 멈추려면 학습률 등을 바꿔 새로 돌립니다",
    },
    "pilot_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "파일럿 입력이 이 run 과 같은 자료·출발·설정으로 만든 것이 아니거나, 비교 결과가 짝 공식 지시 모델의 같은 채점이 아닙니다(메시지의 어긋난 칸). 같은 레시피의 파일럿과 그 채점을 묶습니다",
    },
    "sft_pilot_gap": {
        "class": "human",
        "exit": 2,
        "recovery": "5% 파일럿의 개발 기출이 공식 지시 모델보다 기준 넘게 낮습니다(메시지의 격차). 레시피를 바꿀지 그대로 갈지 정한 뒤, 그대로 가려면 config.local.yaml 에 sft.alarm.base_start_pilot.acknowledged_pilot: <메시지의 파일럿 id 앞 12자> 를 적고 같은 단계를 다시 돌립니다",
    },
    "reconstruct_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "다시 센 기록 고르기(표집·분할·학습 렌더 토큰 수·길이 초과·바퀴 순서·걸음별 토큰)가 그 학습 run 의 trace 와 다릅니다(메시지의 다른 칸). trained-ids 에 그 run 이 받은 혼합·출발·틀 출처·분할을 그대로 주었는지 확인합니다 — 다르면 산출을 내지 않습니다(sft.md §42.31)",
    },
    "postcheck_failed": {
        "class": "contract",
        "exit": 1,
        "recovery": "새 산출물이 계약 검사를 통과하지 못해 manifest 를 쓰지 않았습니다. status.json 의 failures 를 도구 관리자(저장소 이슈)에게 넘깁니다",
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
