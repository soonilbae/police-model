# SPDX-License-Identifier: Apache-2.0
"""시험 손잡이 — 음성 대조·시험 전용 env 를 읽는 **한 자리**(docs/design/vertical-slice.md §A6 「시험 손잡이」).

켜진 실행은 measure `sft.test_knobs = {env 이름: 값}`(꺼져 있으면 null)를 남기고, spine 이 그 산출물의 승격·하류 해석을 거부(S6).
캐시 포인터에도 올리지 않는다(정상 실행이 시험 산출물을 재사용하지 않게). 값은 쉼표로 여럿.
"""

from __future__ import annotations

import os

BREAK_ENV = "PMODEL_SFT_BREAK"
NAMES = (BREAK_ENV,)


def read() -> dict[str, str]:
    """켜진 시험 손잡이 {env 이름: 값} — 빈 값은 꺼진 것."""
    return {k: os.environ[k] for k in NAMES if os.environ.get(k)}


def _items() -> list[str]:
    return [x.strip() for x in read().get(BREAK_ENV, "").split(",") if x.strip()]


def nondeterministic() -> bool:
    """`nondeterministic` — 결정 조건을 켜지 않음(음성 대조)."""
    return "nondeterministic" in _items()


def kill_after_state() -> int | None:
    """`kill_after_state:<걸음>` — 그 걸음의 재개 상태를 쓴 뒤 도구 프로세스를 SIGKILL(끊고 재개 시험)."""
    for v in _items():
        if v.startswith("kill_after_state:"):
            return int(v.split(":", 1)[1])
    return None


def drop_eos() -> bool:
    """`drop_eos` — 내보낸 generation_config.json 의 끝 토큰을 비움(checkpoint.eos_preserved·sft.turn_end_eos 음성 대조)."""
    return "drop_eos" in _items()


def skip_optim_resume() -> bool:
    """`skip_optim_resume` — 재개 상태에서 옵티마이저 상태를 불러오지 않음(재개 결함 음성 대조)."""
    return "skip_optim_resume" in _items()


def no_record_mask() -> bool:
    """`no_record_mask` — 패킹한 시퀀스에서 기록마다 위치 번호를 다시 세지 않음(경계 주의가 샘 — 엔진 패킹 점검이 잡아야 함, 음성 대조)."""
    return "no_record_mask" in _items()


def config_token() -> bool:
    """`config_token` — 내보낸 model/config.json 의 eos_token_id 를 바꿈(sft.config_tokens_unchanged 음성 대조)."""
    return "config_token" in _items()


def loss_scale() -> float | None:
    """`loss_scale:<배율>` — 학습 경로의 걸음 손실에 배율을 곱함(출발 전 점검 ② 첫 손실 = 모델 자신의 손실 음성 대조 — 모델과 무관한 크기의 결함)."""
    for v in _items():
        if v.startswith("loss_scale:"):
            return float(v.split(":", 1)[1])
    return None


def probe_rotate() -> bool:
    """`probe_rotate` — 도구가 잰 망각 문항 보기 로그 확률을 한 칸씩 돌림(점검 ⑨ 일치율 음성 대조)."""
    return "probe_rotate" in _items()


def lora_break() -> str | None:
    """`lora_break:<무엇>` — LoRA 경로 음성 대조(구현 회차 S3 — cpt C-lora 와 같은 이름): no_scale = 병합 배율(alpha ÷ r)을 빼고 W + B · A 로 내보냄
    (출발 전 점검 ⑧·checkpoint.lora_merged 가 잡아야 함 — 어댑터 파일·설정은 그대로) · adapter_sha = checkpoint.json training.adapter_sha256 을 틀리게 적음(sft.lora_meta·checkpoint.lora_adapter_shape)."""
    for v in _items():
        if v.startswith("lora_break:"):
            return v.split(":", 1)[1]
    return None


def bos_twice() -> bool:
    """`bos_twice` — 학습 id 에 BOS 접두를 늘 붙이는 대역(접두가 이미 있어도 — template.bos_once 음성 대조, sft.md §42.3)."""
    return "bos_twice" in _items()


#: label_break 의 값(sft.md §42.15 — 학습기 입구 라벨 회귀 음성 대조 넷): user = 첫 응답 앞(사용자 턴) 라벨 켬 · all = 가림 누락(기록 첫 자리 밖 모두 라벨) ·
#: shift = 라벨 한 칸 밀림 · cross = 기록 경계 넘는 라벨(뒤 기록 첫 자리 라벨 켬)
LABEL_BREAKS = ("user", "all", "shift", "cross")


def label_break() -> str | None:
    """`label_break:<무엇>` — 학습 고리가 모델을 부르기 직전의 라벨을 망가뜨림(매 걸음 불변식·점검 ⑩ 음성 대조)."""
    for v in _items():
        if v.startswith("label_break:"):
            return v.split(":", 1)[1]
    return None


def label_tap_compensate() -> bool:
    """`label_tap_compensate` — 매 걸음 불변식(라벨 수 = 계획)을 건너뜀(점검 ⑩ 독립 오라클만 따로 음성 대조할 때 — label_break 와 함께)."""
    return "label_tap_compensate" in _items()


def merge_break() -> str | None:
    """`merge_break:<무엇>` — 내보낸 폴더를 왕복 대조 전에 망가뜨림(merge-rt-1 음성 대조, sft.md §42.16): no_template = 채팅 틀을 지움(chat_template.jinja · tokenizer_config.json 칸) ·
    bos_twice = 내보낸 tokenizer_config.json 에 add_bos_token true(BOS 두 번 붙는 토크나이저 설정). 끝 목록 비움은 drop_eos · 배율 빠뜨린 병합은 lora_break:no_scale."""
    for v in _items():
        if v.startswith("merge_break:"):
            return v.split(":", 1)[1]
    return None


def ids_break() -> str | None:
    """`ids_break:<무엇>` — 〔S-full — §42.31·§42.32〕 학습 없는 명령 산출을 쓰기 전에 망가뜨림(사후 검사 음성 대조): step_off = trained-ids 의 저장점 걸음 +1
    (ids.checkpoint_step_counted) · list_drop = lists/trained.json 한 줄 삭제(ids.hash_matches_lists) · hash_off = split 의 val_ids_sha256 을 틀리게(split.ids_hash)."""
    for v in _items():
        if v.startswith("ids_break:"):
            return v.split(":", 1)[1]
    return None


#: 〔C-fp — sft.md §42.36 · cpt.md §15.54 ⑤〕 fp_break 의 값(공용 엔진 Checkpointer._fp_break 와 같은 집합)
FP_BREAKS = ("weights", "optim", "rng", "data", "groups")


def fp_break() -> str | None:
    """`fp_break:<무엇>` — 점검 ⑤ 의 재개 run 이 상태를 되살린 직후 마지막 순위의 상태 하나를 일부러 바꿈(상태 지문 음성 대조 —
    weights · optim(Adam exp_avg 한 원소) · rng · data(다음 묶음을 한 기록 밈) · groups(매개변수 묶음 소속))."""
    for v in _items():
        if v.startswith("fp_break:"):
            w = v.split(":", 1)[1]
            if w not in FP_BREAKS:
                raise ValueError(f"fp_break 값 {w!r} 는 {FP_BREAKS} 가운데 하나")
            return w
    return None


def measure() -> dict[str, str] | None:
    return read() or None
