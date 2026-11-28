# SPDX-License-Identifier: Apache-2.0
"""봉인 예외 D2-0716 ②(docs/tools/ckpt.md §14.8) 시험 재료 — 「후처리기는 BOS 를 붙이지 않고 채팅 틀만 머리에 BOS 를 쓰는」 가짜 지시 토크나이저 저장소.

외운 작은 모델 저장소(fx_models.py 의 `pmodel-test/tiny-qwen` 스냅숏)를 복사하고 토크나이저 두 파일만 바꾼다(가중치·설정은 그대로 — ③-a 는 비트 같게 통과).
어휘 행 수 264 > 토크나이저 어휘 259(BOS 258 더함)라 접두 id 가 행 안. 원천 발췌·시험 문항 없음.

갈래(시험자가 불변 조건 fixture 로 씀 — §14.8 「결과가 바뀌지 않아야 하는 경우」):
- 기본: BOS 특수 토큰 `<|bos|>`(258)·후처리기 없음·`bos_token = "<|bos|>"`·틀 머리 `{{ bos_token }}` → 규칙 ⓑ 로 접두 `[258]`(지시 모델일 때)
- `post_bos=True`: 후처리기가 BOS 를 붙임(빈 문자열 인코딩 `[258]` — ⓐ, 불변 ①)
- `bos_token=None`: tokenizer_config 에 bos_token 없음(Qwen 꼴 — ⓒ, 불변 ③)
- `head_bos=False`: bos_token 은 있으나 틀 머리에 BOS 없음(렌더하되 k = 0 — 불변 ④)
- `head_runs=2`: 틀 머리에 BOS 를 두 번(접두 `[258, 258]` — k 셈)
- `raise_in_template=True`: 렌더가 예외를 내는 틀(`raise_exception`) — model_roundtrip_failed
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

BOS_ID = 258
BOS_TOKEN = "<|bos|>"
BODY = (
    "{% for m in messages %}<|im_start|>{{ m['role'] }}\n{{ m['content'] }}<|im_end|>\n{% endfor %}"
)


def make_repo(
    src_snap: Path,
    dst_snap: Path,
    *,
    post_bos: bool = False,
    bos_token: str | None = BOS_TOKEN,
    head_bos: bool = True,
    head_runs: int = 1,
    raise_in_template: bool = False,
) -> Path:
    """src_snap(가짜 허브 저장소 한 revision) → dst_snap 에 바꾼 토크나이저를 가진 사본."""
    if dst_snap.exists():
        shutil.rmtree(dst_snap)
    shutil.copytree(src_snap, dst_snap)
    tj = json.loads((dst_snap / "tokenizer.json").read_text(encoding="utf-8"))
    tj["added_tokens"].append(
        {
            "id": BOS_ID,
            "content": BOS_TOKEN,
            "single_word": False,
            "lstrip": False,
            "rstrip": False,
            "normalized": False,
            "special": True,
        }
    )
    if post_bos:
        tj["post_processor"] = {
            "type": "TemplateProcessing",
            "single": [
                {"SpecialToken": {"id": BOS_TOKEN, "type_id": 0}},
                {"Sequence": {"id": "A", "type_id": 0}},
            ],
            "pair": [{"Sequence": {"id": "A", "type_id": 0}}],
            "special_tokens": {
                BOS_TOKEN: {"id": BOS_TOKEN, "ids": [BOS_ID], "tokens": [BOS_TOKEN]}
            },
        }
    (dst_snap / "tokenizer.json").write_text(json.dumps(tj, ensure_ascii=False), encoding="utf-8")
    cfg = json.loads((dst_snap / "tokenizer_config.json").read_text(encoding="utf-8"))
    if bos_token is not None:
        cfg["bos_token"] = bos_token
    else:
        cfg.pop("bos_token", None)
    head = "{{ bos_token }}" * head_runs if head_bos else ""
    if raise_in_template:
        head = "{{ raise_exception('시험용 — 렌더 실패 대역') }}"
    cfg["chat_template"] = head + BODY
    (dst_snap / "tokenizer_config.json").write_text(
        json.dumps(cfg, ensure_ascii=False), encoding="utf-8"
    )
    return dst_snap
