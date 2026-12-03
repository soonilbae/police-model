# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — 결과 한 줄 출력
"""graft 차이 꼴 시험 탐침(train-hf 인터프리터 — numpy·torch 필요). 마지막 줄 JSON.

`python -P delta_probe.py check <산출 model/> <init model/> <trained model/> <base model/>`
  독립 셈(torch 를 쓰지 않음 — numpy fp32 → bf16 가까운 짝수 반올림을 비트 연산으로)으로 대상 텐서(세 쪽 BF16 · 같은 모양) 산출 = bf16(init + (trained − base))
  비트 같음 · 대상 밖 = init 바이트 · 양성 대조 bf16(base + (trained − base)) = trained · zero_share · lost_share(대상 원소 전부가 분모).
`python -P delta_probe.py unit`
  손으로 만든 텐서: Δ 가 W_init 의 반 ulp 보다 작은 원소(lost) · Δ = 0 원소(zero) · 공용 엔진 delta_weight 와 독립 셈의 비트 대조(경계값 포함) ·
  조각 크기를 바꿔도 같은 산출(graft._delta_chunk 를 조각 둘로).
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path


def _index(d: Path) -> dict[str, tuple[Path, int, int, str, list[int]]]:
    out = {}
    for f in sorted(d.glob("*.safetensors")):
        with open(f, "rb") as h:
            (n,) = struct.unpack("<Q", h.read(8))
            hdr = json.loads(h.read(n))
        for k, v in hdr.items():
            if k != "__metadata__":
                b, e = v["data_offsets"]
                out[k] = (f, 8 + n + b, e - b, v["dtype"], v["shape"])
    return out


def _raw(x: tuple[Path, int, int, str, list[int]]) -> bytes:
    with open(x[0], "rb") as h:
        h.seek(x[1])
        return h.read(x[2])


def bf16_to_f32(u):  # noqa: ANN001, ANN201
    import numpy as np  # noqa: PLC0415

    return (u.astype(np.uint32) << 16).view(np.float32)


def f32_to_bf16(f):  # noqa: ANN001, ANN201
    """가까운 짝수 반올림(유한값 — 시험 재료에 NaN·무한 없음)."""
    import numpy as np  # noqa: PLC0415

    b = f.astype(np.float32).view(np.uint32)
    return ((b + np.uint32(0x7FFF) + ((b >> 16) & np.uint32(1))) >> 16).astype(np.uint16)


def indep(wi, wt, wb):  # noqa: ANN001, ANN201
    return f32_to_bf16(bf16_to_f32(wi) + (bf16_to_f32(wt) - bf16_to_f32(wb)))


def check(art: Path, init: Path, trained: Path, base: Path) -> dict:
    import numpy as np  # noqa: PLC0415

    ia, ii, it, ib = _index(art), _index(init), _index(trained), _index(base)
    bad, outside_bad, ident_bad = [], [], []
    n_t = n_el = zero = lost = 0
    for k in sorted(ii):
        x = ii[k]
        tgt = (
            x[3] == "BF16"
            and k in it
            and k in ib
            and all(y[3] == "BF16" and y[4] == x[4] for y in (it[k], ib[k]))
        )
        if not tgt:
            if _raw(ia[k]) != _raw(x):
                outside_bad.append(k)
            continue
        wi, wt, wb, got = (
            np.frombuffer(_raw(z), dtype=np.uint16) for z in (x, it[k], ib[k], ia[k])
        )
        want = indep(wi, wt, wb)
        n_t += 1
        n_el += wi.size
        if not np.array_equal(want, got):
            bad.append(k)
        if not np.array_equal(indep(wb, wt, wb), wt):
            ident_bad.append(k)
        d = bf16_to_f32(wt) - bf16_to_f32(wb)
        zero += int((d == 0).sum())
        lost += int(((d != 0) & (bf16_to_f32(got) == bf16_to_f32(wi))).sum())
    return {
        "targets": n_t,
        "outside": len(ii) - n_t,
        "bad": bad,
        "outside_bad": outside_bad,
        "ident_bad": ident_bad,
        "keys_same": sorted(ia) == sorted(ii),
        "zero_share": zero / n_el if n_el else None,
        "lost_share": lost / n_el if n_el else None,
        "changed": sum(
            int(_raw(ia[k]) != _raw(ii[k])) for k in ii if k in it and ii[k][3] == "BF16"
        ),
    }


def unit() -> dict:
    import numpy as np  # noqa: PLC0415
    import torch  # noqa: PLC0415
    from pmodel_cpt import graft  # noqa: PLC0415
    from pmodel_cpt._vendor.pmodel_train import lora as LR  # noqa: PLC0415, N812

    def bf(vals) -> np.ndarray:  # noqa: ANN001
        return f32_to_bf16(np.asarray(vals, dtype=np.float32))

    # 원소 다섯: ① Δ = 0(trained = base) ② Δ = W_init 의 반 ulp 보다 작음 → 산출 = W_init(lost) ③ 큰 Δ ④ W_init = 0 에 작은 Δ(남음) ⑤ 음수 Δ
    wi = bf([1.0, 256.0, 1.0, 0.0, -3.0])
    wb = bf([0.5, 1.0, 1.0, 0.0078125, 2.0])
    wt = bf(
        [0.5, 1.0078125, 2.0, 0.015625, 1.0]
    )  # Δ = 0 · 2⁻⁷(256 의 ulp 2 의 반보다 작음) · 1 · 2⁻⁷ · −1
    out, st = graft._delta_chunk(
        bytearray(wi.tobytes()), bytearray(wt.tobytes()), bytearray(wb.tobytes()), False
    )
    got = np.frombuffer(out, dtype=np.uint16)
    # 공용 엔진과 독립 셈 — 무작위 bf16 세 벌(크기 섞음) 비트 대조 · 조각 둘로 나눠도 같음
    rng = np.random.default_rng(0)
    n = 4096
    base = rng.standard_normal(n).astype(np.float32) * np.float32(0.02)
    a = f32_to_bf16(base)
    b = f32_to_bf16(base + rng.standard_normal(n).astype(np.float32) * np.float32(1e-4))
    c = f32_to_bf16(rng.standard_normal(n).astype(np.float32) * np.float32(0.05))
    ta, tb, tc = (torch.from_numpy(x.copy()).view(torch.bfloat16) for x in (c, b, a))
    eng = LR.delta_weight(ta, tb, tc).view(torch.int16).numpy().view(np.uint16)
    whole, _ = graft._delta_chunk(
        bytearray(c.tobytes()), bytearray(b.tobytes()), bytearray(a.tobytes()), False
    )
    h = n // 2 * 2
    p1, _ = graft._delta_chunk(
        bytearray(c[: n // 2].tobytes()),
        bytearray(b[: n // 2].tobytes()),
        bytearray(a[: n // 2].tobytes()),
        False,
    )
    p2, _ = graft._delta_chunk(
        bytearray(c[n // 2 :].tobytes()),
        bytearray(b[n // 2 :].tobytes()),
        bytearray(a[n // 2 :].tobytes()),
        False,
    )
    return {
        "got": got.tolist(),
        "want": indep(wi, wt, wb).tolist(),
        "wi": wi.tolist(),
        "zero": st["zero"],
        "lost": st["lost"],
        "ident": st["ident"],
        "engine_eq_indep": bool(np.array_equal(eng, indep(c, b, a))),
        "chunk_eq": whole == p1 + p2 and len(whole) == h * 2,
        "engine_changed": int((eng != c).sum()),
    }


def main() -> int:
    res = check(*(Path(x) for x in sys.argv[2:6])) if sys.argv[1] == "check" else unit()
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
