# SPDX-License-Identifier: Apache-2.0
"""오류 이름 → {class, exit, recovery} — tool.toml [errors] 의 기계적 사본(`toolspec --check` 와 단위 시험이 대조).

status.json 의 error_type 은 이 이름 가운데 하나다. 메시지 = 무엇이 / 왜, recovery = 어떻게.
"""

from __future__ import annotations

ERRORS: dict[str, dict[str, object]] = {
    "param_invalid": {
        "class": "config",
        "exit": 2,
        "recovery": "레시피 값이 도구 스키마에 맞지 않습니다(메시지의 키). config 의 cpt.tiny_wiring(본 크기 run 은 cpt.training·cpt.decay_floor)·compute·base_model.training_method 를 고칩니다. 다음: 같은 명령에 --precheck-only 를 붙여 다시 확인합니다",
    },
    "param_value_not_implemented": {
        "class": "config",
        "exit": 2,
        "recovery": "<키> = <값> 은 이 판에서 구현되지 않았습니다(구현된 값: engine = hf, training_method = full · fused_loss = true 는 동일성 시험을 통과한 모델 구조만 · doc_mask = true 는 학습 전 마스킹 자기 점검을 통과한 모델 구조만). 그 값이 온 곳(logs/run_context.json 의 origin — config.yaml·config.local.yaml·recipe.yaml 가운데 하나)에서 구현된 값으로 바꿉니다. config.yaml 의 추천값을 바꾸지 말고 config.local.yaml 에 적습니다",
    },
    "param_value_missing": {
        "class": "config",
        "exit": 2,
        "recovery": "사람·탐침이 정할 값(정점 학습률 cpt.training.lr_peak · 감쇠 바닥 cpt.decay_floor · 문서 접두가 있는 모델의 시퀀스 첫 BOS cpt.training.seq_start_bos)이 비었거나 probe 입니다. 도구는 기본값으로 대신하지 않습니다 — 탐침 결과를 보고 사람이 고른 값을 config.local.yaml 에 적은 뒤 같은 명령을 --precheck-only 로 다시 돌립니다",
    },
    "rewarm_forbidden": {
        "class": "config",
        "exit": 2,
        "recovery": "init 체크포인트는 학습률을 바닥까지 내린 뒤의 것입니다(phase_at_end = anneal). 다시 예열해 올리면 이득을 잃습니다(D2-0563 ④). 일정 유지 구간의 상태(state)에서 갈라 이어 가거나 처음부터 학습합니다",
    },
    "input_missing": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물(학습 데이터 binidx·시작 체크포인트)이 없거나 content_id 가 다릅니다 — 앞 단계(mix·ckpt import)를 먼저 돌리고 레시피 참조를 확인합니다",
    },
    "input_is_sample": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 `<산출물 이름>` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다. 앞 단계를 `--limit` 없이 다시 돌려 전체 산출물을 만든 뒤 이 명령을 다시 돌립니다. 표본으로 끝까지 시험하려면 이 명령에도 `--limit <N>` 을 붙입니다",
    },
    "input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "입력 산출물이 타입 경계 검사(차단 적용 계보·EOS 종결·색인 일치 등)를 통과하지 못했습니다. 메시지의 검사 이름을 보고 그 입력을 만든 단계(mix·ckpt)를 고친 판으로 다시 돌립니다",
    },
    "graft_input_invalid": {
        "class": "input",
        "exit": 2,
        "recovery": "graft 의 두 입력이 맞지 않습니다. adapter 는 어댑터(adapter/)를 가진 LoRA final 산출이어야 하고(병합 평균 merged·전체 학습 산출은 안 됨), init 은 그 어댑터를 학습한 init 과 다른 체크포인트이면서 구조(arch·params·config 값)·대상 층 모양·토큰 id 표가 같아야 합니다. 메시지의 검사 이름(어댑터 없음·모양·토큰 표·config·같은 init)을 보고 레시피 cpt_graft_* 의 consumes 를 고칩니다. 차이 꼴(trained·base)은 전체 학습 final 과 그 학습의 init 을 함께 주고, init 은 그와 같은 구조·텐서 이름·토큰 id 표의 다른 체크포인트여야 합니다",
    },
    "edges_tokenizer_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "학습 데이터와 시작 체크포인트의 토크나이저(tokenizer_line·문서 구분 토큰·문서 머리 BOS 접두)가 다르거나, 이 인터프리터의 tokenizers 가 probe 를 다르게 인코딩합니다. mix 를 그 체크포인트의 토크나이저 산출물로 다시 돌리거나(문서 머리 BOS 접두는 mix 판 5 부터 넣음 — 그 전 판의 학습 데이터는 접두가 빈 것으로 읽음), train-hf 이미지의 tokenizers 판(0.23.2)을 확인합니다",
    },
    "upstream_revoked": {
        "class": "input",
        "exit": 2,
        "recovery": "입력이나 그 조상이 철회됐습니다. `pmodel show` 로 철회 이유를 보고, 상류를 다시 만들거나 `pmodel decide` 로 위험 감수를 결정합니다",
    },
    "rights_action_denied": {
        "class": "rights",
        "exit": 2,
        "recovery": "학습 데이터의 rights.train 이 deny 입니다. 원천 권리(sources.toml)를 사람이 정하거나 그 원천을 학습 데이터에서 뺍니다",
    },
    "engine_missing": {
        "class": "environment",
        "exit": 2,
        "recovery": 'GPU 단계 환경(train-hf)이 없거나 지금 인터프리터가 그 환경이 아닙니다. docs/design/vertical-slice.md §A2.1 순서대로 — scripts/setup/train_hf_env.sh 를 돌리고, pmodel.toml 에 [images."pmodel/train-hf"] 줄을 켠 뒤, 같은 명령을 --precheck-only 로 다시 돌립니다(이 도구가 확인하는 의존: torch·transformers·tokenizers·safetensors·accelerate·huggingface_hub·zstandard — 판은 containers/train-hf/uv.lock)',
    },
    "gpu_unavailable": {
        "class": "environment",
        "exit": 2,
        "recovery": "torch 가 GPU 를 보지 못합니다. CUDA_VISIBLE_DEVICES·드라이버(nvidia-smi)를 확인하고, 다른 프로세스가 GPU 를 쓰고 있지 않은지 봅니다",
    },
    "gpu_memory_insufficient": {
        "class": "resource",
        "exit": 2,
        "recovery": "장당 필요 메모리 추정이 GPU 한 장 메모리에서 여유 몫을 뺀 값(지금 gpu_memory_gb 의 {N}%)을 넘습니다. config.local.yaml 에 `cpt.tiny_wiring.micro_batch: <더 작은 값>`(또는 `cpt.tiny_wiring.seq_len: <더 작은 값>` — 본 크기 run 이면 `cpt.training.schedule.micro_batch`)을 적고 같은 명령을 --precheck-only 로 다시 돌립니다 — 여러 장이 있으면 num_gpus 를 늘리거나 activation_checkpointing 을 켜도 장당 메모리가 줄어듭니다. 여유 몫(`compute.train_memory_headroom_share`)은 사람이 정한 값이라 이 오류를 피하려고 낮추지 말고, 바꾸려면 먼저 결정을 받습니다. config.yaml 의 추천값은 바꾸지 않습니다",
    },
    "oom": {
        "class": "resource",
        "exit": 1,
        "recovery": "학습 중 GPU 메모리가 모자랐습니다. config.local.yaml 에 `cpt.tiny_wiring.micro_batch: <지금 값의 절반>`(본 크기 run 이면 `cpt.training.schedule.micro_batch`)을 적고 같은 명령을 다시 돌립니다(자동 재시도 없음) — config.yaml 의 추천값은 바꾸지 않습니다",
    },
    "nan_loss": {
        "class": "data",
        "exit": 1,
        "recovery": "손실이 NaN — 같은 명령을 `--limit 1` 로 돌려 첫 조각을 봅니다(trace 의 first_sha256)",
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
    "disk_insufficient": {
        "class": "resource",
        "exit": 2,
        "recovery": "출력 자리의 여유 디스크가 재개 상태·내보내기 어림의 1.2배보다 적습니다(메시지의 필요·여유). 자리를 비우거나 pmodel.toml 의 output_dir 를 큰 디스크로 옮깁니다. config cpt.training.checkpoints 의 내보내기 지점을 줄이는 것은 설계 범위 — 줄이면 장부에 적습니다",
    },
    "preflight_mismatch": {
        "class": "input",
        "exit": 2,
        "recovery": "승인된 출발 점검이 이 학습과 다른 자료·모델·설정으로 만들어졌습니다(메시지의 다른 칸). 같은 설정으로 preflight 를 다시 돌려 승인한 뒤 실행합니다",
    },
    "preflight_check_failed": {
        "class": "human",
        "exit": 2,
        "recovery": "출발 전 점검이 통과하지 못했습니다(메시지의 점검 번호와 내용). docs/tools/cpt.md §15.9 표의 그 번호 행동을 따르고(예: ⑦ 마스킹 처리량 손실이 문턱을 넘으면 config.local.yaml 에 cpt.training.doc_boundary_mask: false) 점검을 다시 돌립니다. 학습 run 의 첫 걸음 전 ⑤b(망각 채점 = eval 채점 대조) 실패면 망각 문항(forgetting_probe)이 이 init 으로 만들어졌는지·두 도구의 배치 구성이 같은지 확인합니다. 기준값을 바꾸려면 먼저 결정을 받습니다",
    },
    "forgetting_alarm": {
        "class": "human",
        "exit": 2,
        "recovery": "학습 중 일반 능력 망각 경보로 멈췄습니다(메시지의 지점·기준점·지금·하락·95% 구간·벤치별 값). 그 지점까지의 재개 상태는 부분 산출 폴더에 있습니다. 사람이 보고 ① 계속: config.local.yaml 에 cpt.training.forgetting_alarm.acknowledged_until_tokens: <그 지점 토큰> 을 적고 같은 명령을 다시 돌림 — 그 지점까지는 경보를 다시 내지 않고 이어 감(다음 지점부터 다시 판정) ② 멈춤: 설정(학습률·되새김 등)을 바꿔 새 학습. 기계는 학습을 끝내거나 설정을 바꾸지 않습니다",
    },
    "domain_alarm": {
        "class": "human",
        "exit": 2,
        "recovery": "학습 중 개발 기출 정확도가 학습 전보다 뚜렷이 낮은 지점이 연속으로 나와 멈췄습니다(메시지의 지점별 차·95% 구간). 그 지점까지의 재개 상태는 부분 산출 폴더에 있습니다. 사람이 보고 ① 계속: config.local.yaml 에 cpt.training.domain_alarm.acknowledged_until_tokens: <그 지점 토큰> 을 적고 같은 명령 — 연속 셈은 그 지점 뒤부터 새로 ② 멈춤: 학습률·되새김 비율 등을 바꿔 새 학습. 기계는 학습을 끝내거나 설정을 바꾸지 않습니다",
    },
    "mfu_below_required": {
        "class": "config",
        "exit": 2,
        "recovery": "이 학습은 출발 점검의 MFU 가 요구값(mfu_min_required — config cpt.training.gemma_compare_mfu_min) 이상일 때만 돕니다(메시지의 실측 값). 사람 결정의 조건이므로 기준을 낮추려면 먼저 결정을 받습니다",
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
