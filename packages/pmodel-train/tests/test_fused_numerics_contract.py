"""cpt §15.42의 공용 함수와 SFT 사본을 작은 CPU 모형으로 검증한다."""

import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from shutil import which

ROOT = Path(__file__).resolve().parents[3]


def compare_losses(registry, arch):
    import torch  # noqa: PLC0415 - 학습용 CPU 환경에서만 가져온다.
    from transformers import (  # noqa: PLC0415
        Gemma4ForCausalLM,
        Gemma4TextConfig,
        Gemma4UnifiedForCausalLM,
        Gemma4UnifiedTextConfig,
        Qwen3Config,
        Qwen3ForCausalLM,
    )

    torch.manual_seed(83)
    config_args = dict(
        vocab_size=32,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=1,
        head_dim=8,
        max_position_embeddings=32,
    )
    if arch == "qwen3":
        model = Qwen3ForCausalLM(Qwen3Config(**config_args))
    else:
        config_args.update(
            num_hidden_layers=6,
            layer_types=["sliding_attention", "sliding_attention", "full_attention"] * 2,
            sliding_window=4,
            final_logit_softcapping=30.0,
        )
        if arch == "gemma4_unified_text":
            model = Gemma4UnifiedForCausalLM(Gemma4UnifiedTextConfig(**config_args))
        else:
            assert arch in {"gemma4", "gemma4_text"}, f"작은 모형 정의가 없습니다 {arch}"
            config_args.update(vocab_size_per_layer_input=32, hidden_size_per_layer_input=4)
            model = Gemma4ForCausalLM(Gemma4TextConfig(**config_args))
    model.eval()
    with torch.no_grad():
        model.lm_head.weight.mul_(4)
    x = torch.tensor([[2, 5, 6, 9, 7, 4, 11]])
    labels = torch.tensor([[-100, 5, -100, 9, 7, -100, 11]])
    logits = model(x, use_cache=False).logits
    reference = torch.nn.functional.cross_entropy(
        logits[:, :-1].reshape(-1, 32), labels[:, 1:].reshape(-1), reduction="sum"
    )

    def gradients(loss):
        model.zero_grad(set_to_none=True)
        loss.backward()
        return torch.cat([p.grad.flatten() for p in model.parameters() if p.grad is not None])

    ref_grad = gradients(reference)
    cap = None if arch == "qwen3" else 30.0

    def differences(softcap, chunk):
        actual = registry.loss_sum(model, x, labels, None, fused=True, softcap=softcap, chunk=chunk)
        loss_rel = (actual.detach() / reference.detach() - 1).abs().item()
        grad_rel = ((gradients(actual) - ref_grad).norm() / ref_grad.norm()).item()
        return loss_rel, grad_rel

    if arch == "gemma4_unified_text":
        records = [
            (torch.tensor([2, 9, 7, 8, 3, 4]), torch.tensor([0, 0, 0, 1, 1, 1])),
            (torch.tensor([2, 6, 3, 4]), torch.tensor([0, 0, 1, 1])),
        ]
        packed, targets, positions, count = registry.packed_inputs(records)
        assert targets.tolist() == [[-100, -100, -100, 8, 3, 4, -100, -100, 3, 4]]
        assert positions.tolist() == [[0, 1, 2, 3, 4, 5, 0, 1, 2, 3]]
        assert count == 5
        with torch.no_grad():
            separate = 0
            for ids, mask in records:
                prediction = model(ids[None], use_cache=False).logits[0, :-1]
                separate += torch.nn.functional.cross_entropy(
                    prediction, ids[1:].masked_fill(mask[1:] == 0, -100), reduction="sum"
                )

            def boundary_error(pos):
                loss = registry.loss_sum(model, packed, targets, pos, fused=True, softcap=cap)
                return abs((loss / separate).item() - 1)

            assert boundary_error(positions) <= 1e-6
            _, _, leaking_positions, _ = registry.packed_inputs(records, restart_positions=False)
            assert boundary_error(leaking_positions) > 1e-6

    # 같은 기준 손실·기울기를 한 조각과 두 조각에서 각각 재현한다.
    for chunk in (1024, 3):
        errors = differences(cap, chunk)
        assert max(errors) <= 1e-5, (arch, chunk, errors)
    if cap is not None:
        assert max(differences(None, 1024)) > 1e-5, f"{arch} 소프트캡 누락을 검출하지 못했습니다"


def test_cpu_fused_loss_and_gradients():
    import pytest  # noqa: PLC0415 - 자식 환경은 pytest 없이 실행한다.

    python = os.environ.get("PMODEL_TRAIN_PYTHON")
    if not python:
        for parent in ROOT.parents:
            candidate = parent / "envs/train-hf/bin/python"
            if candidate.is_file():
                python = str(candidate)
                break
        else:
            python = which("python")
    result = subprocess.run(
        [python, "-I", str(Path(__file__).resolve())],
        capture_output=True,
        text=True,
        env={**os.environ, "CUDA_VISIBLE_DEVICES": "", "HF_HUB_OFFLINE": "1"},
        timeout=90,
    )
    if result.returncode == 77:
        pytest.skip(f"작은 CPU 모형용 torch·transformers 환경 없음 {python}")
    assert result.returncode == 0, result.stderr


if __name__ == "__main__":
    if not all(find_spec(name) for name in ("torch", "transformers")):
        sys.exit(77)
    import torch

    torch.set_num_threads(1)
    sys.path[:0] = [str(ROOT / "packages/pmodel-train/src"), str(ROOT / "tools/sft/src")]
    from pmodel_sft._vendor.pmodel_train import lossfn as sft_lossfn
    from pmodel_train import lossfn

    failures = []
    for module in (lossfn, sft_lossfn):
        for name in sorted(set(module.FUSED_LOSS_MODEL_TYPES) | {"gemma4_unified_text"}):
            try:
                compare_losses(module, name)
            except AssertionError as error:
                failures.append((module.__name__, name, str(error)))
    assert not failures, failures
