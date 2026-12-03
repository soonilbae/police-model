# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N806, T201 — 행렬 이름 A·B(수식 그대로) · 결과 한 줄 출력
"""graft 시험 탐침(train-hf 인터프리터 — torch 필요): `python -P graft_probe.py <산출 model/> <init model/> <adapter/> <배율>`.

대상 층마다 산출 = 공용 엔진 merge_weight(init W, A, B, 배율)(같은 함수 — 비트 같음) · 독립 셈 fp32(W) + 배율 · fp32(B) @ fp32(A) 를 bf16 으로 반올림한 값과의
최대 차(bf16 한 칸 안) · 대상 밖 텐서 = init(값·자료형 같음). 마지막 줄 JSON.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    import torch  # noqa: PLC0415
    from pmodel_cpt._vendor.pmodel_train import lora as LR  # noqa: PLC0415, N812
    from safetensors.torch import load_file  # noqa: PLC0415

    art, init, ad, scale = (
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        Path(sys.argv[3]),
        float(sys.argv[4]),
    )

    def load(d: Path) -> dict:
        out = {}
        for f in sorted(d.glob("*.safetensors")):
            out.update(load_file(str(f)))
        return out

    g, b, a = load(art), load(init), load_file(str(ad / LR.ADAPTER_WEIGHTS))
    mods = sorted(k[len(LR.PEFT_PREFIX) : -len(LR.A_SUFFIX)] for k in a if k.endswith(LR.A_SUFFIX))
    same_fn, indep_max_ulp, changed = [], 0.0, 0
    for m in mods:
        wk = m + ".weight"
        A, B = a[LR.PEFT_PREFIX + m + LR.A_SUFFIX], a[LR.PEFT_PREFIX + m + LR.B_SUFFIX]
        ref = LR.merge_weight(b[wk], A, B, scale)
        same_fn.append(bool(torch.equal(ref, g[wk])))
        indep = (b[wk].float() + scale * (B.float() @ A.float())).to(torch.bfloat16)
        ulp = indep.float().abs() * 2.0**-7 + 1e-30
        indep_max_ulp = max(
            indep_max_ulp, float(((g[wk].float() - indep.float()).abs() / ulp).max())
        )
        changed += int(not torch.equal(g[wk], b[wk]))
    tgt = {m + ".weight" for m in mods}
    outside_bad = [
        k
        for k in sorted(g)
        if k not in tgt and (k not in b or g[k].dtype != b[k].dtype or not torch.equal(g[k], b[k]))
    ]
    print(
        json.dumps(
            {
                "targets": len(mods),
                "same_fn": all(same_fn),
                "indep_max_ulp": indep_max_ulp,
                "changed": changed,
                "outside_bad": outside_bad,
                "outside": len([k for k in g if k not in tgt]),
                "keys_same": sorted(g) == sorted(b),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
