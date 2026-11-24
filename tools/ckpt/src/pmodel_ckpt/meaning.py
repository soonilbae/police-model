# SPDX-License-Identifier: Apache-2.0
"""`logs/measures_meaning.json` — tool.toml `[measures]` 줄 주석의 기계적 사본(정본은 tool.toml, 공통 §A1).

도구는 실행 때 tool.toml 을 읽지 않으므로(설치본에 없을 수 있음) 사본을 박아 두고, 같은지는 `toolspec --check` 와
단위 시험이 본다. 손으로 쓴 설명을 더하지 않는다.
"""

from __future__ import annotations

import re
from typing import Any

_NAME_LINE = re.compile(r'^\s*"([^"]+)"\s*,?\s*(?:#\s?(.*))?$')
_COMMENT = re.compile(r"^\s*#\s?(.*)$")


def from_tool_toml(text: str) -> dict[str, Any]:
    """tool.toml 본문 → {names: {이름: 줄 주석}} (이어지는 주석 줄은 줄바꿈으로 붙임)."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "[measures]")
    j = next(k for k in range(start, len(lines)) if lines[k].strip().startswith("names"))
    names: dict[str, str] = {}
    last: str | None = None
    j += 1
    while j < len(lines) and lines[j].strip() != "]":
        m = _NAME_LINE.match(lines[j])
        if m:
            last = m.group(1)
            names[last] = (m.group(2) or "").rstrip()
        else:
            c = _COMMENT.match(lines[j])
            if c and last is not None:
                names[last] = (names[last] + "\n" + c.group(1).strip()).strip("\n")
        j += 1
    return {"names": names}


# 아래는 생성물(tool.toml [measures] → 사본). 고칠 때는 tool.toml 을 고치고 다시 옮긴다.
MEASURES_MEANING: dict[str, Any] = {
    "names": {
        "ckpt.params": "매개변수 수(묶인 임베딩은 한 번) — 정수. 가중치를 들인 체크포인트는 꺼낸 텍스트 몸통의 저장 텐서 원소 수",
        "ckpt.vocab_size": "어휘 크기 = tokenizer.json 의 가장 큰 id + 1(패딩 없음)",
        "ckpt.embedding_share": "임베딩 매개변수 ÷ 전체 매개변수(0~1, 소수 넷째 자리) — 잴 수 없으면 null",
        "ckpt.tokenizer_line": "tokenizer_line 값(sha256:…) — manifest.tokenizer_line 과 같음",
        "ckpt.wall_seconds": "이 실행의 벽시계 초(캐시 재사용이면 재사용까지 걸린 초)",
        "ckpt.peak_rss_mb": "이 프로세스의 최대 상주 메모리(MB, getrusage)",
        "ckpt.params_total": "원 스냅숏 전체 저장 매개변수 수(import) — 정수. 무작위 초기화는 ckpt.params 와 같음",
        "ckpt.params_text": "어댑터가 꺼낸 텍스트 몸통의 저장 매개변수 수(import) — gate 칸 ⑤ 의 입력",
        "ckpt.params_dropped": "떼어 낸 텐서(시각·음성 인코더 등)의 원소 수(import) — params_total − params_text. 무작위 초기화는 0",
        "ckpt.max_ref_diff": "③-a 원 스냅숏 대비 토큰별 로그 확률의 최대 절대 차(nats) — 무작위 초기화는 참조가 없어 null(0 아님)",
        "ckpt.reload_exact": "④ 저장 → 다시 적재한 로그 확률이 비트까지 같은가(true|false)",
        "ckpt.nll_ratio": "토큰당 평균 음의 로그 확률 ÷ ln(어휘 행 수) — 가중치를 들인 체크포인트는 < 0.8 이어야 통과(무작위 초기화는 기록만 · 지시 모델이 ③-a 원본 대조를 통과하면 기록만 — D2-0675)",
        "ckpt.load_missing_keys": "텍스트 몸통 적재 보고의 빠진 키 수(0 이어야 통과)",
        "ckpt.load_unexpected_keys": "텍스트 몸통 적재 보고의 남는 키 수(0 이어야 통과)",
        "ckpt.fetch_files": "(fetch) 영수증에 적힌 파일 수",
        "ckpt.fetch_bytes": "(fetch) 영수증에 적힌 파일 크기 합(바이트)",
        "ckpt.fetch_downloaded_bytes": "(fetch) 이번 실행이 새로 받은 바이트(캐시에 이미 온전히 있던 파일은 0 — 받지 않았다는 뜻이며 크기가 0 이라는 뜻이 아님)",
        "ckpt.fetch_weight_bytes": "(fetch) safetensors 파일 크기 합 = 영수증 dtype_bytes_total",
        "ckpt.fetch_custom_code": "(fetch) config.json 에 저장소 안 코드로 모델을 짓는 표지(auto_map)가 있는가 — true 면 import 가 거부",
        "ckpt.gate_pass": "(gate) 모든 칸 ok 이면 true, 하나라도 false 면 false, false 없이 null 이 있으면 null(판단 불가)",
        "ckpt.train_state_gb": "(gate ⑤) 전체 파라미터 학습 상태 크기(GB = 10^9 바이트) = 저장 매개변수 × 16 바이트",
        "ckpt.train_capacity_gb": "(gate ⑤) 장비 용량(GB) = gpus × gpu_memory_gb × (1 − headroom_share) — 여유 몫이 비어 있으면 null",
        "ckpt.license_allowed": "(gate ⑥) 선언한 라이선스가 단일 이름이고 허용 목록(base_model.training_licenses)에 있는가",
        "ckpt.license_card_matches": "(gate ⑥) 선언과 모델 카드 라이선스가 같은가 — 카드에 칸이 없으면 null"
    }
}  # GENERATED
