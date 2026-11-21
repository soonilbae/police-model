# SPDX-License-Identifier: Apache-2.0
"""(cpt tests/probe_ref.py 의 사본 — sft 점검 ⑨ 시험) 시험 전용 — 망각 문항의 init 기준 로그 확률을 **독립 구현**으로 잼(train-hf 인터프리터: python probe_ref.py <model_dir> <lines.json> <out.json> <fp32|bf16>).

도구의 묶음 채점(공용 엔진 probescore — 오른쪽 채움·한 토큰 이어쓰기 합침·logits_to_keep)과 달리 보기마다 프롬프트 + 이어쓰기 한 줄을 채움 없이 따로 돌려
이어쓰기 토큰 로그 확률을 더한다(eval 의 정의 그대로 · 다른 합산 순서). bf16 이면 CPU autocast(학습 순전파와 같은 자료형).
"""

from __future__ import annotations

import json
import sys

import torch
import transformers


def main() -> None:
    model_dir, lines_path, out_path, dtype = sys.argv[1:5]
    with open(lines_path, encoding="utf-8") as f:
        lines = json.load(f)
    model = transformers.AutoModelForCausalLM.from_pretrained(
        model_dir, dtype=torch.float32, attn_implementation="sdpa"
    )
    model.eval()
    res = []
    with torch.no_grad():
        for ln in lines:
            vals = []
            for o in ln["option_ids"]:
                x = torch.tensor([ln["prompt_ids"] + o], dtype=torch.long)
                with torch.autocast("cpu", dtype=torch.bfloat16, enabled=dtype == "bf16"):
                    lg = model(input_ids=x, use_cache=False).logits
                lp = torch.log_softmax(lg.float()[0], dim=-1)
                p = len(ln["prompt_ids"])
                vals.append(float(sum(float(lp[p - 1 + t, o[t]]) for t in range(len(o)))))
            res.append(vals)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f)


if __name__ == "__main__":
    main()
