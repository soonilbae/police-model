# SPDX-License-Identifier: Apache-2.0
"""CK-14 재료(train-hf 인터프리터에서 스크립트로 실행): BOS 접두 규칙을 두 토크나이저(빈 문자열이 접두를 내는 것·내지 않는 것)로 확인.

    python fx_bos_check.py <임시 디렉터리>      → 표준 출력에 JSON 한 줄

접두 = 빈 문자열을 특수 토큰 포함으로 인코딩한 id 목록. 문장 앞에 한 번만 붙이고 점수에서는 접두와 첫 토큰을 뺀다(본문 둘째 토큰부터).
"""

# ruff: noqa: T201 — 스크립트의 결과 출력
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ckpt_fx as FX  # noqa: E402
import torch  # noqa: E402
from pmodel_ckpt import probes  # noqa: E402
from pmodel_ckpt.engines import hf  # noqa: E402
from transformers import Qwen3Config, Qwen3ForCausalLM  # noqa: E402


def main(tmp: Path) -> None:
    tmp.mkdir(parents=True, exist_ok=True)
    plain = FX.tokenizer_json()
    bos = copy.deepcopy(plain)
    bos["added_tokens"].append(
        {
            "id": 258,
            "content": "<|bos|>",
            "single_word": False,
            "lstrip": False,
            "rstrip": False,
            "normalized": False,
            "special": True,
        }
    )
    bos["post_processor"] = {
        "type": "TemplateProcessing",
        "single": [
            {"SpecialToken": {"id": "<|bos|>", "type_id": 0}},
            {"Sequence": {"id": "A", "type_id": 0}},
        ],
        "pair": [{"Sequence": {"id": "A", "type_id": 0}}],
        "special_tokens": {"<|bos|>": {"id": "<|bos|>", "ids": [258], "tokens": ["<|bos|>"]}},
    }
    paths = {}
    for k, doc in (("plain", plain), ("bos", bos)):
        paths[k] = tmp / f"{k}.json"
        paths[k].write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    torch.manual_seed(0)
    torch.set_num_threads(4)
    model = Qwen3ForCausalLM(
        Qwen3Config(
            vocab_size=264,
            hidden_size=32,
            intermediate_size=64,
            num_hidden_layers=1,
            num_attention_heads=4,
            num_key_value_heads=2,
            head_dim=8,
            max_position_embeddings=512,
        )
    )
    model.eval()
    out: dict[str, object] = {}
    for k in ("plain", "bos"):
        prefix, bodies = hf.encode(paths[k], probes.FORWARD_PROBES_V1)
        lp = hf.logprobs(model, prefix, bodies)
        out[f"{k}_prefix"] = prefix
        out[f"{k}_scored"] = int(lp.shape[0])
        out[f"{k}_expected"] = sum(len(b) - 1 for b in bodies)  # 본문 둘째 토큰부터
        # 음성 대조: 접두를 두 번 붙인 대역 — 점수 토큰 수는 같아도 값이 달라지므로(맥락이 바뀜) 기록한 접두 id 와 대조해야 잡힌다
        twice = hf.logprobs(model, prefix * 2, bodies) if prefix else None
        out[f"{k}_doubled_differs"] = None if twice is None else bool(not torch.equal(twice, lp))
    print(json.dumps(out))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
