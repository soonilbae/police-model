# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, PLC0415 — 하위 프로세스 출력(JSON 한 줄)·torch 는 함수 안에서 import
"""PT5-impl(cpt.md §15.38 — 점검 ⑤b 두 겹) 자기 시험의 하위 프로세스(train-hf 인터프리터, CPU·작은 무작위 모델).

    python pt5_driver.py '<JSON 인자>'   →  표준출력 마지막 줄에 결과 JSON

모드
  head      — 학습 경로 채점의 머리 fp32(probescore.score head_fp32): bf16 가중치 모델에서 (가) 묶음 채점 머리 fp32 · (나) 묶음 채점 머리 그대로(bf16 로짓) ·
              (다) 독립 계산(줄마다 채움 없이 몸통 마지막 정규화 출력 → fp32 lm_head · 소프트캡 · log_softmax)의 최대 차. fp32 가중치에서는 (가) = 독립 fp32.
  evalform  — eval 동형 채점(probescore.score_eval_form): 저장한 모델을 따로 올려 잰 값 = 같은 모델을 fp32 · autocast 없이 같은 묶음 계획으로 잰 값(비트) ·
              결정 조건 · TF32 · 난수 상태를 되돌리는지 · 묶음을 통째로 순위에 나누는지(world 3 몫의 합 = 전체).
모델 = c2_driver.make_model(gemma4_unified_text — 소프트캡 3.0 · 머리 키움).
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path


def _lines(n: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        p = [2] + [rng.randrange(3, 120) for _ in range(rng.randrange(4, 18))]
        out.append(
            {
                "id": f"{i:05d}",
                "part": "forgetting_watch" if i % 4 else "domain_watch",
                "prompt_ids": p,
                "option_ids": [[60], [61], [62], [63]],
            }
        )
    return out


def _plan(lines: list[dict], d: Path, chunk: int) -> tuple[dict, str]:
    from array import array

    from pmodel_cpt._vendor.pmodel_train import forget as FG

    bp = FG.build_batches(lines, rows_per_batch=8, chunk_lines=chunk)
    toks = bp.pop("tokens")
    bp["n_tokens"] = len(toks)
    tp = d / "tok.i32"
    with open(tp, "wb") as f:
        array("i", toks).tofile(f)
    return bp, str(tp)


def _indep(m, lines: list[dict], *, head_fp32: bool) -> list[list[float]]:
    """줄마다 채움 없이 따로 — 몸통 마지막 정규화 출력(머리 입력)을 앞 훅으로 받아 fp32 머리 · 소프트캡 · log_softmax(head_fp32) 또는 모델 로짓 그대로."""
    import torch
    from pmodel_cpt.engines import lossfn

    cap = lossfn.softcap_of(m)
    head = m.get_output_embeddings()
    w32 = head.weight.detach().float()
    grab = {}
    h = head.register_forward_pre_hook(lambda _m, a: grab.__setitem__("h", a[0]))
    out = []
    try:
        with torch.no_grad():
            for ln in lines:
                x = torch.tensor([ln["prompt_ids"]], dtype=torch.long)
                lg = m(input_ids=x, use_cache=False).logits[0, -1]
                if head_fp32:
                    z = torch.nn.functional.linear(grab["h"][0, -1].float(), w32)
                    if cap is not None:
                        z = torch.tanh(z / cap) * cap
                else:
                    z = lg.float()
                lp = torch.log_softmax(z, dim=-1)
                out.append([float(lp[o[0]]) for o in ln["option_ids"]])
    finally:
        h.remove()
    return out


def _indep_batched(m, plan: dict, tp: str, n_lines: int) -> list[list[float]]:
    """묶음 계획의 배치를 **같은 채움 · 같은 모양**으로 돌리되(bf16 몸통은 배치 모양에 따라 비트가 달라 몸통을 같게 둠) logits_to_keep 없이 전 위치 —
    머리 입력을 앞 훅으로 받아 줄마다 마지막 프롬프트 위치에서 fp32 머리 · 소프트캡 · log_softmax 를 따로 셈(채점 코드의 자리 계산 · 자르기와 독립)."""
    import torch
    from pmodel_cpt.engines import lossfn

    cap = lossfn.softcap_of(m)
    head = m.get_output_embeddings()
    w32 = head.weight.detach().float()
    toks = torch.from_file(tp, shared=False, size=int(plan["n_tokens"]), dtype=torch.int32)
    grab = {}
    h = head.register_forward_pre_hook(lambda _m, a: grab.__setitem__("h", a[0]))
    vals: dict[int, float] = {}
    try:
        with torch.no_grad():
            for bt in plan["batches"]:
                rows = [plan["rows"][r] for r in bt]
                width = max(int(r[1]) for r in rows)
                x = torch.zeros((len(rows), width), dtype=torch.long)
                for j, r in enumerate(rows):
                    x[j, : int(r[1])] = toks[int(r[0]) : int(r[0]) + int(r[1])].to(torch.long)
                m(input_ids=x, use_cache=False)
                hid = grab["h"]
                for j, r in enumerate(rows):
                    z = torch.nn.functional.linear(hid[j, int(r[1]) - 1].float(), w32)
                    if cap is not None:
                        z = torch.tanh(z / cap) * cap
                    lp = torch.log_softmax(z, dim=-1)
                    for q, t in zip(r[4], r[3], strict=True):
                        vals[int(q)] = float(lp[int(t)])
    finally:
        h.remove()
    out = [[0.0] * 4 for _ in range(n_lines)]
    for q, v in vals.items():
        out[plan["req_line"][q]][plan["req_opt"][q]] = v
    return out


def _maxdiff(a, b) -> float:
    return max(abs(x - y) for u, v in zip(a, b, strict=True) for x, y in zip(u, v, strict=True))


def head(a: dict) -> dict:
    import torch
    from c2_driver import make_model
    from pmodel_cpt._vendor.pmodel_train import probescore as PS

    d = Path(a["dir"])
    d.mkdir(parents=True, exist_ok=True)
    lines = _lines(int(a.get("n", 40)), 5)
    plan, tp = _plan(lines, d, 16)
    n_opts = [4] * len(lines)
    cpu = torch.device("cpu")
    m = make_model("gemma4_unified_text", seed=3).eval()
    r32 = PS.score(m, m, plan, tp, n_opts, dev=cpu, autocast=False, head_fp32=True)
    i32 = _indep(m, lines, head_fp32=True)
    mb = m.to(torch.bfloat16)
    got32 = PS.score(mb, mb, plan, tp, n_opts, dev=cpu, autocast=False, head_fp32=True)
    got16 = PS.score(mb, mb, plan, tp, n_opts, dev=cpu, autocast=False, head_fp32=False)
    indb = _indep_batched(mb, plan, tp, len(lines))
    ind32 = _indep(mb, lines, head_fp32=True)
    return {
        "fp32_head_vs_indep": _maxdiff(r32, i32),
        "bf16_head32_vs_indep_batched": _maxdiff(got32, indb),
        "bf16_head16_vs_indep_batched": _maxdiff(got16, indb),
        "bf16_head32_vs_indep_unbatched": _maxdiff(
            got32, ind32
        ),  # 보고만 — bf16 몸통의 배치 모양 잡음
        "weight_dtype_after": str(mb.get_output_embeddings().weight.dtype),
    }


def evalform(a: dict) -> dict:
    import torch
    from c2_driver import make_model
    from pmodel_cpt._vendor.pmodel_train import probescore as PS

    d = Path(a["dir"])
    d.mkdir(parents=True, exist_ok=True)
    lines = _lines(int(a.get("n", 50)), 7)
    plan, tp = _plan(lines, d, 16)
    n_opts = [4] * len(lines)
    cpu = torch.device("cpu")
    m = make_model("gemma4_unified_text", seed=4).eval()
    m.save_pretrained(str(d / "model"))
    import transformers

    m2 = transformers.AutoModelForCausalLM.from_pretrained(
        str(d / "model"), dtype=torch.float32, attn_implementation="sdpa"
    ).eval()
    same = PS.score(m2, m2, plan, tp, n_opts, dev=cpu, autocast=False, head_fp32=False)
    torch.use_deterministic_algorithms(False)
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.manual_seed(11)
    random.seed(11)
    want_t, want_p = torch.rand(3).tolist(), random.random()
    torch.manual_seed(11)
    random.seed(11)
    got, info = PS.score_eval_form(str(d / "model"), plan, tp, n_opts, dtype="float32", dev=cpu)
    after_t, after_p = torch.rand(3).tolist(), random.random()
    parts = [PS.chunk_batches(plan, r, 3) for r in range(3)]
    flat = sorted(tuple(b) for p in parts for b in p)
    bc = plan["batch_chunk"]
    chunk_of = {tuple(b): c for b, c in zip(plan["batches"], bc, strict=True)}
    try:
        PS.score_eval_form(str(d / "model"), plan, tp, n_opts, dtype="bfloat16", dev=cpu)
        unknown = "accepted"
    except RuntimeError as e:
        unknown = str(e)
    return {
        "bit_equal": got == same,
        "maxdiff": _maxdiff(got, same),
        "det_restored": torch.are_deterministic_algorithms_enabled() is False,
        "tf32_restored": torch.backends.cuda.matmul.allow_tf32 is True,
        "rng_restored": after_t == want_t and after_p == want_p,
        "partition_complete": flat == sorted(tuple(b) for b in plan["batches"]),
        "chunk_whole_per_rank": all(len({chunk_of[tuple(b)] % 3 for b in p}) <= 1 for p in parts),
        "chunks": len(set(bc)),
        "info_keys": sorted(info),
        "unknown_dtype": unknown,
    }


def main() -> None:
    a = json.loads(sys.argv[1])
    res = {"head": head, "evalform": evalform}[a["mode"]](a)
    print(json.dumps(res))


if __name__ == "__main__":
    main()
