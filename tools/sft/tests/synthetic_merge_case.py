"""sft §42.12 G-6의 작은 통합 글자 모형과 디스크 병합 대조."""

from pathlib import Path

# torch·transformers 는 함수 안에서만 가져온다 — 이 모듈은 학습 env(train-hf) 하위 프로세스가 runpy 로 부르며,
# 학습 의존이 없는 .venv 의 pytest 가 파일을 직접 받아 수집해도 가져오기 오류가 나지 않게(sft 시험 관례).


def merge_case(directory: Path):
    import torch  # noqa: PLC0415
    from pmodel_sft._vendor.pmodel_train import lora  # noqa: PLC0415
    from safetensors.torch import save_file  # noqa: PLC0415
    from transformers import Gemma4UnifiedForCausalLM, Gemma4UnifiedTextConfig  # noqa: PLC0415

    torch.set_num_threads(1)
    torch.manual_seed(47)
    config = Gemma4UnifiedTextConfig(
        vocab_size=32,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=1,
        head_dim=8,
        sliding_window=4,
        max_position_embeddings=32,
        attention_k_eq_v=True,
        layer_types=["sliding_attention", "full_attention"],
    )
    model = Gemma4UnifiedForCausalLM(config).eval()
    base = directory / "base"
    base.mkdir()
    base_state = {n: w.clone() for n, w in model.state_dict().items()}
    save_file(base_state, base / "model.safetensors")
    spec = lora.LoraSpec(r=2, alpha=8, targets="all_linear", dropout=0)
    names = lora.attach(model, spec, seed=47)
    assert any(n.endswith("layers.0.self_attn.v_proj") for n in names)
    assert any(n.endswith("layers.1.self_attn.k_proj") for n in names)
    assert not any(n.endswith("layers.1.self_attn.v_proj") for n in names)
    with torch.no_grad():
        for name, weight in model.named_parameters():
            if lora.is_lora_key(name):
                weight.normal_(std=0.1)
    adapter = directory / "adapter"
    lora.save_adapter(adapter, lora.lora_state(model), spec, "synthetic")
    final = directory / "model"
    final.mkdir()
    inputs = torch.tensor([[2, 5, 6, 4]])
    scores = model(inputs, use_cache=False).logits.detach()

    def export(scale):
        merged = lora.merged_state_dict(model.state_dict(), scale)
        save_file({n: w.clone() for n, w in merged.items()}, final / "model.safetensors")
        config.save_pretrained(final)
        return lora.merged_problems(final, base, adapter, spec, check="checkpoint.lora_merged")

    problems = export(spec)
    assert not problems, problems
    loaded = Gemma4UnifiedForCausalLM.from_pretrained(final, local_files_only=True).eval()

    def response_loss(logits):
        return torch.nn.functional.cross_entropy(logits[0, 1:-1].float(), inputs[0, 2:])

    readback = loaded(inputs, use_cache=False).logits
    relative = abs((response_loss(readback) / response_loss(scores)).item() - 1)
    assert relative <= 2e-3, relative
    problems = export(lora.LoraSpec(r=2, alpha=2, targets="all_linear", dropout=0))
    assert any("checkpoint.lora_merged" in problem for problem in problems), problems
