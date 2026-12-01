# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, PLC0415 — 하위 프로세스 출력(JSON 한 줄)·torch 는 함수 안에서 import
"""C2 엔진 동일성 시험의 하위 프로세스(train-hf 인터프리터, CPU·fp32·작은 가짜 모델) — docs/tools/cpt.md §15.5·§15.6.

    python c2_driver.py '<JSON 인자>'   →  표준출력 마지막 줄에 결과 JSON

모드
  identity   — 일반 손실(transformers 평균) · 판 3 일반 손실 합 · 융합 손실 합의 손실·기울기 상대 차(소프트캡 있는 구조 포함).
               break_softcap = true 면 융합 손실에서 소프트캡을 빼먹은 사본(음성 대조 — v1 사고)
  ckpt       — 활성값 재계산 켬/끔의 손실·기울기 상대 차(판 3 손실 경로)
  docmask    — 마스킹 켬: 앞 문서 토큰을 바꿔도 뒤 문서 손실이 같음 / 끔: 달라짐 · 문서 따로 계산한 손실과 같음 · 자기 점검 결과.
               break_cache = true 면 몸통 호출에 캐시를 켠 사본(마스킹이 조용히 꺼짐 — 자기 점검이 잡아야 함)
"""

from __future__ import annotations

import json
import sys

BASE = {
    "vocab_size": 128,
    "hidden_size": 32,
    "intermediate_size": 64,
    "num_hidden_layers": 2,
    "num_attention_heads": 4,
    "num_key_value_heads": 2,
    "head_dim": 8,
    "max_position_embeddings": 128,
}


def make_model(arch: str, seed: int = 0, tie: bool = True):  # noqa: ANN201
    import torch
    import transformers

    base = {**BASE, "tie_word_embeddings": tie}
    if arch == "gemma4":
        cfg = transformers.Gemma4TextConfig(
            **base,
            final_logit_softcapping=3.0,  # 작은 값 — 소프트캡이 로짓을 실제로 누르게(빠뜨리면 손실이 크게 달라짐)
            vocab_size_per_layer_input=128,
            hidden_size_per_layer_input=8,
        )
    elif arch == "gemma4_wrap":
        text = {
            **base,
            "final_logit_softcapping": 3.0,
            "vocab_size_per_layer_input": 128,
            "hidden_size_per_layer_input": 8,
        }
        vision = {
            "hidden_size": 16,
            "intermediate_size": 32,
            "num_hidden_layers": 1,
            "num_attention_heads": 2,
            "num_key_value_heads": 2,
            "head_dim": 8,
        }
        cfg = transformers.Gemma4Config(text_config=text, vision_config=vision, audio_config=None)
    elif arch == "gemma4_unified_text":
        # ckpt 가 google/gemma-4-12b(gemma4_unified)에서 떼어 낸 글자 모델 꼴(Gemma4UnifiedForCausalLM) — 실제 text_config 의 갈래를 작게 따라 함:
        # 전역 층의 키=값 공유(attention_k_eq_v)·전역 머리 폭(global_head_dim)·전역 KV 머리 1 · 미끄럼 창이 시퀀스보다 짧음 · 마지막 층 전역
        cfg = transformers.Gemma4UnifiedTextConfig(
            **base,
            final_logit_softcapping=3.0,
            attention_k_eq_v=True,
            global_head_dim=16,
            num_global_key_value_heads=1,
            layer_types=["sliding_attention", "full_attention"],
            sliding_window=16,
        )
    else:
        cfg = transformers.Qwen3Config(**base)
    torch.manual_seed(seed)
    m = transformers.AutoModelForCausalLM.from_config(cfg, attn_implementation="sdpa")
    # 무작위 초기화의 로짓이 너무 작으면 소프트캡이 거의 항등이라 음성 대조가 무뎌짐 → 머리 가중치를 키움
    with torch.no_grad():
        m.get_output_embeddings().weight.mul_(20.0)
    return m.float().train()


def _grads(m) -> dict:  # noqa: ANN001
    return {n: p.grad.detach().clone() for n, p in m.named_parameters() if p.grad is not None}


def _rel(a, b) -> float:  # noqa: ANN001
    import torch

    num = float((a - b).abs().max())
    den = float(torch.maximum(a.abs().max(), b.abs().max()))
    return num / den if den else num


def _grad_rel(ga: dict, gb: dict) -> float:
    assert set(ga) == set(gb), set(ga) ^ set(gb)
    return max(_rel(ga[k], gb[k]) for k in ga)


def identity(a: dict, lossfn=None) -> dict:
    import torch
    if lossfn is None:
        from pmodel_cpt.engines import lossfn

    m = make_model(a["arch"], tie=a.get("tie", True))
    cap = lossfn.softcap_of(m)
    torch.manual_seed(1)
    x = torch.randint(0, 128, (2, a.get("seq", 40)))
    labels = x.clone()
    n_valid = x.shape[0] * (x.shape[1] - 1)
    # ① transformers 일반 손실(평균) × 유효 표지 수 = 합
    m.zero_grad()
    hf = m(input_ids=x, labels=x, use_cache=False).loss * n_valid
    hf.backward()
    g_hf = _grads(m)
    # ② 판 3 일반 손실 합
    m.zero_grad()
    s2 = lossfn.loss_sum(m, x, labels, None, fused=False, softcap=cap)
    s2.backward()
    g2 = _grads(m)
    # ③ 융합 손실 합(조각을 작게 — 여러 조각이 실제로 생기게)
    m.zero_grad()
    cap3 = None if a.get("break_softcap") else cap
    s3 = lossfn.loss_sum(m, x, labels, None, fused=True, softcap=cap3, chunk=a.get("chunk", 16))
    s3.backward()
    g3 = _grads(m)
    return {
        "softcap": cap,
        "loss_hf": float(hf),
        "loss_sum": float(s2),
        "loss_fused": float(s3),
        "loss_rel_hf_vs_sum": abs(float(hf) - float(s2)) / abs(float(hf)),
        "loss_rel_fused": abs(float(s3) - float(s2)) / abs(float(s2)),
        "grad_rel_hf_vs_sum": _grad_rel(g_hf, g2),
        "grad_rel_fused": _grad_rel(g2, g3),
    }


def ckpt(a: dict) -> dict:
    import torch
    from pmodel_cpt.engines import lossfn

    out: dict = {"layer_calls": []}
    res = []
    for on in (False, True):
        m = make_model(a["arch"])
        if on:
            m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        calls = [0]
        layer = next(x for x in m.modules() if type(x).__name__.endswith("DecoderLayer"))
        fwd0 = layer.forward

        def fwd(*args, _f=fwd0, _c=calls, **kw):  # noqa: ANN002, ANN003, ANN202 — 다시 계산은 forward 훅을 안 거침 → forward 를 셈
            _c[0] += 1
            return _f(*args, **kw)

        layer.forward = fwd
        torch.manual_seed(1)
        x = torch.randint(0, 128, (2, 40))
        m.zero_grad()
        s = lossfn.loss_sum(
            m,
            x,
            x.clone(),
            None,
            fused=a.get("fused", False),
            softcap=lossfn.softcap_of(m),
            chunk=16,
        )
        s.backward()
        out["layer_calls"].append(calls[0])  # 켬이면 역전파에서 층을 다시 계산 → 2
        res.append((float(s), _grads(m)))
    out["loss_rel"] = abs(res[0][0] - res[1][0]) / abs(res[0][0])
    out["grad_rel"] = _grad_rel(res[0][1], res[1][1])
    return out


def docmask(a: dict) -> dict:
    import torch
    from pmodel_cpt.engines import lossfn

    if a.get(
        "break_cache"
    ):  # 음성 대조: 몸통 호출에 캐시를 켬(transformers 가 묶인 시퀀스 마스크를 조용히 건너뜀)
        orig = lossfn._forward_kw
        lossfn._forward_kw = lambda x, pos: {**orig(x, pos), "use_cache": True}
    m = make_model(a["arch"])
    cap = lossfn.softcap_of(m)
    fused = a.get("fused", False)
    seq_l, h = 40, 17  # 시퀀스 하나 = 문서 둘(머리 0·17)
    torch.manual_seed(2)
    x = torch.randint(0, 128, (1, seq_l))
    y = x.clone()
    y[0, :h] = (y[0, :h] + 5) % 128  # 앞 문서만 바꿈
    starts = torch.tensor([0, h], dtype=torch.long)
    idx = torch.tensor([0])
    m.eval()  # 드롭아웃 없음(작은 가짜 모델은 원래 0) — 순수 순전파 비교

    def doc2_loss(t, mask: bool) -> float:  # noqa: ANN001
        lab, pos, nv = lossfn.seq_inputs(t, starts if mask else None, idx, seq_l)
        lab2 = lab.clone()
        lab2[0, : h + 1] = lossfn.IGNORE  # 뒤 문서 안 표지만 남김(머리 다음 토큰부터)
        with torch.no_grad():
            return float(lossfn.loss_sum(m, t, lab2, pos, fused=fused, softcap=cap, chunk=8))

    on_a, on_b = doc2_loss(x, True), doc2_loss(y, True)
    off_a, off_b = doc2_loss(x, False), doc2_loss(y, False)
    # 뒤 문서를 따로(위치 0 부터) 계산한 손실 — 마스킹 켬과 같아야 함(위치 번호 다시 셈 포함)
    alone = x[:, h:].clone()
    lab_alone = alone.clone()
    lab_alone[0, 0] = lossfn.IGNORE
    with torch.no_grad():
        al = float(lossfn.loss_sum(m, alone, lab_alone, None, fused=fused, softcap=cap, chunk=8))
    lab, pos, nv = lossfn.seq_inputs(x, starts, idx, seq_l)
    lm = lossfn.make_lm(m, fused=fused, softcap=cap)
    chk = lossfn.doc_mask_selfcheck(lm, x[0], 128)
    return {
        "masked_change": abs(on_a - on_b),
        "unmasked_change": abs(off_a - off_b),
        "masked_vs_alone": abs(on_a - al) / abs(al),
        "pos": pos[0].tolist(),
        "labels_ignored": [i for i, v in enumerate(lab[0].tolist()) if v == lossfn.IGNORE],
        "n_valid": nv,
        "selfcheck": chk,
    }


def main() -> None:
    a = json.loads(sys.argv[1])
    import torch

    torch.use_deterministic_algorithms(True)
    res = {"identity": identity, "ckpt": ckpt, "docmask": docmask}[a["mode"]](a)
    print(json.dumps(res))


if __name__ == "__main__":
    main()
