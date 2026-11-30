"""§15.42 등록 구조별 공용 손실·기울기를 독립 순전파와 대조한다."""

import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]


def compare_all():
    sys.path[:0] = [str(ROOT / "packages/pmodel-train/src"), str(ROOT / "tools/cpt/tests")]
    import torch
    from c2_driver import make_model
    from pmodel_train import lossfn

    torch.set_num_threads(1)
    constructors = {
        "qwen3": "qwen3",
        "gemma4": "gemma4_wrap",
        "gemma4_text": "gemma4",
        "gemma4_unified_text": "gemma4_unified_text",
    }
    for name in sorted(set(lossfn.FUSED_LOSS_MODEL_TYPES) | {"gemma4_unified_text"}):
        model = make_model(constructors[name]).eval()
        assert model.config.model_type == name
        tokens = torch.tensor([[2, 7, 3, 5, 8, 11]])
        labels = tokens.clone()
        labels[0, 2] = -100
        expected = model(input_ids=tokens, labels=labels, use_cache=False).loss * 4
        expected.backward()
        gradients = {n: p.grad.clone() for n, p in model.named_parameters() if p.grad is not None}

        def error(cap):
            model.zero_grad(set_to_none=True)
            actual = lossfn.loss_sum(model, tokens, labels, None, fused=True, softcap=cap, chunk=2)
            actual.backward()
            current = {n: p.grad for n, p in model.named_parameters() if p.grad is not None}
            assert current.keys() == gradients.keys()
            pairs = [
                (actual.detach(), expected.detach()),
                *((current[n], gradients[n]) for n in current),
            ]
            return max(
                float((a - b).abs().max() / b.abs().max().clamp_min(1e-30)) for a, b in pairs
            )

        cap = lossfn.softcap_of(model)
        assert error(cap) <= 1e-5, name
        if name.startswith("gemma"):
            assert error(None) > 1e-5, f"{name} 소프트캡을 꺼도 차이를 검출하지 못함"


def test_registered_loss_and_gradients():
    interpreter = os.environ.get("PMODEL_TRAIN_HF_PYTHON") or next(
        parent / "envs/train-hf/bin/python"
        for parent in (ROOT, *ROOT.parents)
        if (parent / "envs/train-hf/bin/python").exists()
    )
    result = subprocess.run(
        [str(interpreter), "-I", __file__], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr.splitlines()[-1]


if __name__ == "__main__":
    compare_all()
