# SPDX-License-Identifier: Apache-2.0
"""점검 ④ fp32 재셈 자기 시험의 train-hf 하위 프로세스(D2-0871 — 2026-12-01). 작은 무작위 gemma4_unified_text(창 층 · 창 32 · 소프트캡)를
디스크에 저장하고, 같은 묶음을 bf16 가중치로 잰 패킹 동일성과 engine._pack_check_fp32(init 다시 올림 fp32) · 누설 사본(위치 번호 안 다시 셈)을 JSON 한 줄로.

    python v7_pack_probe.py <작업 디렉터리>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    # torch·transformers 는 함수 안에서만(학습 env 하위 프로세스 전용 — .venv pytest 가 파일을 받아도 가져오기 오류가 나지 않게)
    import torch  # noqa: PLC0415
    from pmodel_sft import engine as E  # noqa: PLC0415
    from pmodel_sft._vendor.pmodel_train import lossfn as LF  # noqa: PLC0415
    from transformers import Gemma4UnifiedForCausalLM, Gemma4UnifiedTextConfig  # noqa: PLC0415

    work = Path(sys.argv[1])
    torch.manual_seed(5)
    cfg = Gemma4UnifiedTextConfig(
        vocab_size=512,
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=4,
        num_attention_heads=4,
        num_key_value_heads=2,
        head_dim=16,
        max_position_embeddings=2048,
        layer_types=["sliding_attention"] * 3 + ["full_attention"],
        sliding_window=32,
        final_logit_softcapping=30.0,
    )
    m = Gemma4UnifiedForCausalLM(cfg).eval()
    with torch.no_grad():
        m.lm_head.weight.mul_(8)
    m.save_pretrained(work / "model")

    def rec(n: int, seed: int) -> tuple[list[int], list[int]]:
        g = torch.Generator().manual_seed(seed)
        ids = torch.randint(3, 512, (n,), generator=g).tolist()
        return ids, [0] * (n // 3) + [1] * (n - n // 3)

    recs = [rec(120, 1), rec(400, 2)]  # 뒤 기록은 창(32)보다 긴 기록
    dev = torch.device("cpu")
    spec = {"init_model_dir": str(work / "model"), "fused_loss": True}
    b = m.to(torch.bfloat16)
    bf16 = LF.pack_selfcheck(
        LF.make_lm(b, fused=True, softcap=LF.softcap_of(b), chunk=128), recs, dev, autocast=False
    )
    f32 = E._pack_check_fp32(spec, recs, dev, 0, False, True)
    leak = E._pack_check_fp32(spec, recs, dev, 0, False, False)
    print(json.dumps({"bf16": bf16["rel"], "fp32": f32["rel"], "fp32_leak": leak["rel"]}))  # noqa: T201
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
