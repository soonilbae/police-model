# SPDX-License-Identifier: Apache-2.0
"""C-lora 시험 보조(train-hf 인터프리터로 — torch 가 필요한 대조). `python clora_probe.py <명령> <인자…>` → 결과 JSON 을 표준 출력에.

  state-keys <model.pt>                  재개 상태의 모델 몫 열쇠(어댑터 A·B 만이어야 함)
  dcp-keys <상태 폴더>                    분할 재개 상태(DCP)의 모델 몫 열쇠
  opt-wd <상태 폴더>                      재개 상태 옵티마이저 param_groups 의 weight_decay(한 장 optim.pt · 분할 DCP)
  nontarget <산출 model/> <init model/> <targets>   대상 층 밖 텐서가 init 과 같은 bf16 값인지 · 대상 층 텐서는 달라졌는지
  module <작업 폴더>                     공용 엔진 lora 모듈 단위 대조(B = 0 → 기반과 같음 · 기울기는 A·B 만 · 전역 난수 소비 없음 · 같은 씨앗 같은 A ·
                                         병합 손실 = 어댑터 손실 · 배율 빠진 병합 → merged_problems 가 잡음 · 어댑터 모양 검사)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _st(d: Path) -> dict:
    from safetensors.torch import load_file  # noqa: PLC0415

    out = {}
    for f in sorted(Path(d).glob("*.safetensors")):
        out.update(load_file(str(f)))
    return out


def state_keys(pt: str) -> dict:
    import torch  # noqa: PLC0415

    sd = torch.load(pt, map_location="cpu", weights_only=True)
    return {"keys": sorted(sd), "dtypes": sorted({str(v.dtype) for v in sd.values()})}


def dcp_keys(d: str) -> dict:
    """분할 재개 상태(DCP)의 모델 몫 열쇠 — 어댑터 A·B 만이어야 함(동결 기반·묶인 lm_head 없음)."""
    from torch.distributed.checkpoint import FileSystemReader  # noqa: PLC0415

    md = FileSystemReader(d).read_metadata()
    keys = sorted(k for k in md.state_dict_metadata if k.startswith("model."))
    return {"model_keys": keys}


def opt_wd(d: str) -> dict:
    """재개 상태의 옵티마이저 param_groups weight_decay 목록(D2-0611 — LoRA 어댑터 0 · 전체 학습 0.1)."""
    import tempfile  # noqa: PLC0415

    import torch  # noqa: PLC0415

    dd = Path(d)
    if (dd / "optim.pt").exists():
        groups = torch.load(dd / "optim.pt", map_location="cpu", weights_only=True)["param_groups"]
    else:
        from torch.distributed.checkpoint.format_utils import dcp_to_torch_save  # noqa: PLC0415

        with tempfile.TemporaryDirectory() as td:
            dcp_to_torch_save(str(dd), str(Path(td) / "s.pt"))
            groups = torch.load(Path(td) / "s.pt", map_location="cpu", weights_only=False)["optim"]["param_groups"]
    return {"weight_decay": [float(g["weight_decay"]) for g in groups]}


def nontarget(model_dir: str, init_dir: str, targets: str) -> dict:
    import torch  # noqa: PLC0415
    from pmodel_cpt._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    a, b = _st(Path(model_dir)), _st(Path(init_dir))
    same, changed, bad = [], [], []
    for k in sorted(b):
        mod = k[: -len(".weight")] if k.endswith(".weight") else None
        eq = torch.equal(a[k], b[k].to(a[k].dtype))
        if mod is not None and LR.is_target(mod, targets):
            (changed if not eq else bad).append(k)
        else:
            (same if eq else bad).append(k)
    return {"same": len(same), "changed": len(changed), "bad": bad}


def module(work: str) -> dict:
    import torch  # noqa: PLC0415
    import transformers  # noqa: PLC0415
    from pmodel_cpt._vendor.pmodel_train import lora as LR  # noqa: PLC0415

    td = Path(work)
    torch.manual_seed(0)
    cfg = transformers.Qwen3Config(
        vocab_size=300,
        hidden_size=32,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        intermediate_size=64,
        max_position_embeddings=128,
        tie_word_embeddings=True,
        head_dim=8,
    )
    transformers.AutoModelForCausalLM.from_config(cfg).save_pretrained(td / "base")
    load = lambda d: transformers.AutoModelForCausalLM.from_pretrained(d, dtype=torch.float32)  # noqa: E731
    m = load(td / "base")
    x = torch.randint(0, 300, (2, 16))
    with torch.no_grad():
        y0 = m(input_ids=x).logits
    spec = LR.LoraSpec(r=4, alpha=32.0, targets="all_linear", dropout=0.0)
    rng0 = torch.get_rng_state()
    names = LR.attach(m, spec, 7)
    res: dict = {"targets": len(names), "rng_untouched": torch.equal(rng0, torch.get_rng_state())}
    with torch.no_grad():
        res["b0_equal"] = torch.equal(y0, m(input_ids=x).logits)
    m2 = load(td / "base")
    LR.attach(m2, spec, 7)
    res["a_deterministic"] = all(
        torch.equal(a, b) for a, b in zip(LR.lora_state(m).values(), LR.lora_state(m2).values(), strict=True)
    )
    m3 = load(td / "base")
    LR.attach(m3, spec, 8)
    res["a_seed_differs"] = not all(
        torch.equal(a, b) for a, b in zip(LR.lora_state(m).values(), LR.lora_state(m3).values(), strict=True)
    )
    m(input_ids=x, labels=x).loss.backward()
    got = [n for n, p in m.named_parameters() if p.grad is not None]
    res["grads_only_ab"] = bool(got) and all(LR.is_lora_key(n) for n in got)
    res["grad_count"] = len(got)
    opt = torch.optim.AdamW([p for p in m.parameters() if p.requires_grad], lr=3e-2)
    for _ in range(10):
        opt.zero_grad()
        m(input_ids=x, labels=x).loss.backward()
        opt.step()
    with torch.no_grad():
        la = float(m(input_ids=x, labels=x).loss)
    ref = transformers.AutoModelForCausalLM.from_pretrained(td / "base", dtype=torch.bfloat16)
    ref.load_state_dict(LR.merged_state_dict(m.state_dict(), spec), strict=True)
    ref.save_pretrained(td / "merged")
    LR.save_adapter(td / "adapter", LR.lora_state(m), spec, "merkle:sha256:" + "0" * 64)
    with torch.no_grad():
        lb = float(load(td / "merged")(input_ids=x, labels=x).loss)
    res["merge_rel"] = abs(la - lb) / abs(la)
    shapes = LR.safetensors_shapes(td / "base")
    res["shape_ok"] = LR.adapter_shape_problems(td / "adapter", spec, shapes, check="s") == []
    res["merged_ok"] = LR.merged_problems(td / "merged", td / "base", td / "adapter", spec, check="m") == []
    # tr-7(감사 TT4) 음성 대조: 병합본의 대상 밖 텐서(임베딩)만 오염 → merged_problems 가 그 텐서 이름 한 줄로 잡음
    import shutil  # noqa: PLC0415

    from safetensors.torch import load_file, save_file  # noqa: PLC0415

    shutil.copytree(td / "merged", td / "outside")
    emb = "model.embed_tokens.weight"
    for f in sorted((td / "outside").glob("*.safetensors")):
        t = load_file(str(f))
        if emb in t:
            t[emb] = t[emb] + 0.25
            save_file(t, str(f), metadata={"format": "pt"})
    got_o = LR.merged_problems(td / "outside", td / "base", td / "adapter", spec, check="m")
    res["outside_caught"] = any("대상 밖 텐서" in x and emb in x for x in got_o) and not any(
        "다름(최대 차" in x for x in got_o
    )
    noscale = LR.LoraSpec(r=4, alpha=4.0, targets="all_linear", dropout=0.0)
    ref.load_state_dict(LR.merged_state_dict(m.state_dict(), noscale), strict=True)
    ref.save_pretrained(td / "bad")
    res["noscale_caught"] = bool(LR.merged_problems(td / "bad", td / "base", td / "adapter", spec, check="m"))
    wrong = LR.LoraSpec(r=8, alpha=32.0, targets="all_linear", dropout=0.0)
    res["wrong_r_caught"] = bool(LR.adapter_shape_problems(td / "adapter", wrong, shapes, check="s"))
    res["p_a"] = [LR.trainable_params(LR.target_shapes(shapes, "all_linear"), 4), sum(p.numel() for p in m.parameters() if p.requires_grad)]
    return res


def main() -> int:
    cmd, *args = sys.argv[1:]
    fn = {"state-keys": state_keys, "dcp-keys": dcp_keys, "opt-wd": opt_wd, "nontarget": nontarget, "module": module}[cmd]
    print(json.dumps(fn(*args)))  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
