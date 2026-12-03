# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 결과를 표준 출력 JSON 한 줄로 냄
"""edges.adapter_base 의 config 의미 대조(adapter.config_problems — 조율자 결정 D2-0925) — transformers 가 있는 이미지 인터프리터로 CPU 에서.

python adapter_config_script.py <임시 폴더> → 표준 출력 JSON {same_json, rewritten, real_diff, missing_file}.
양성: 같은 설정을 transformers 가 다시 쓴 config.json(JSON 값이 다름)은 통과. 음성: hidden_size 가 다르면 실패(칸 이름이 문제 글에 남음).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import transformers
from pmodel_eval import adapter as AD  # noqa: N812

CONFIG = {
    "architectures": ["Qwen3ForCausalLM"],
    "model_type": "qwen3",
    "vocab_size": 258,
    "hidden_size": 32,
    "intermediate_size": 64,
    "num_hidden_layers": 2,
    "num_attention_heads": 4,
    "num_key_value_heads": 2,
    "head_dim": 8,
    "max_position_embeddings": 128,
}


def put(d: Path, cfg: dict) -> Path:
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps(cfg))
    return d


def main() -> int:
    tmp = Path(sys.argv[1])
    base = put(tmp / "base", CONFIG)
    same = put(tmp / "same", dict(reversed(list(CONFIG.items()))))  # 키 순서만 다름
    rew = tmp / "rewritten"
    transformers.AutoConfig.from_pretrained(str(base), local_files_only=True).save_pretrained(
        str(rew)
    )
    json_differs = json.loads((rew / "config.json").read_text()) != CONFIG
    other = put(tmp / "other", {**CONFIG, "hidden_size": 64})
    gone = tmp / "gone"
    gone.mkdir()
    r_other = AD.config_problems(other, base)
    print(
        json.dumps(
            {
                "same_json": AD.config_problems(same, base),
                "rewritten": AD.config_problems(rew, base)
                if json_differs
                else ["rewrite did not change JSON"],
                "real_diff": bool(r_other) and "hidden_size" in r_other[0],
                "missing_file": bool(AD.config_problems(gone, base)),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
