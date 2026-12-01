# SPDX-License-Identifier: Apache-2.0
"""G-11 CPU 두 순위. 서로 다른 묶음 수를 주고 실제 학습 순전파의 라벨 수를 기록한다."""

import json
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import torch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
from pmodel_sft import data, engine  # noqa: E402
from pmodel_sft._vendor.pmodel_train import fsdp, lossfn  # noqa: E402


def worker(spec):
    seen = []
    make = lossfn.make_lm

    def observe(module, args, kwargs):
        if torch.is_grad_enabled() and kwargs.get("labels") is not None:
            seen.append(int((kwargs["labels"] != -100).sum()))
            (spec.parent / f"labels-{os.environ['RANK']}.json").write_text(json.dumps(seen))

    def attach(*args, **kwargs):
        lm = make(*args, **kwargs)
        lm.register_forward_pre_hook(observe, with_kwargs=True)
        return lm

    original_fill = torch.Tensor.fill_

    def bad_fill(tensor, value):
        original_fill(tensor, value)
        if value == lossfn.IGNORE and tensor.dtype == torch.long and tensor.shape == (1, 9):
            tensor[0, 1] = 5
        return tensor

    with ExitStack() as hooks:
        hooks.enter_context(patch.object(lossfn, "make_lm", attach))
        if spec.parent.name == "broken" and os.environ["RANK"] == "1":
            hooks.enter_context(patch.object(torch.Tensor, "fill_", bad_fill))
        code = engine.main([str(spec)])
    return code


def run(model, work):
    work.mkdir()
    ids = list("abcd")
    order = data.StepPlan(ids, 1, 4, 11).step_records(1)
    writer = data._TokWriter(work / "cache")
    for rid, length in zip(order, (9, 9, 6, 6), strict=True):
        tokens = [2, *range(5, length + 4)]
        writer.add(rid, tokens, [0] + [1] * (length - 1), length - 1)
    writer.finish(None)
    spec = dict(
        device="cpu",
        init_model_dir=str(model),
        tok_dir=str(work / "cache"),
        seed=11,
        epochs=1,
        per_step=4,
        seq_len=16,
        restart_positions=True,
        steps_total=1,
        steps_run=1,
        activation_checkpointing=False,
        fused_loss=True,
        deterministic=True,
        lrs=[1e-4],
        scratch=str(work),
    )
    codes = fsdp.launch_ranks(module="gemma_g_pad", spec=spec, scratch=work, num_ranks=2)
    if any(codes):
        fsdp.raise_worker_failure(work, codes, kinds=engine.FAILURE_KINDS)
    broken = work / "broken"
    codes = fsdp.launch_ranks(
        module="gemma_g_pad", spec={**spec, "scratch": str(broken)}, scratch=broken, num_ranks=2
    )
    assert any(codes), "채움에 붙인 라벨 한 개를 학습기가 받음"
    try:
        fsdp.raise_worker_failure(broken, codes, kinds=engine.FAILURE_KINDS)
    except fsdp.WorkerFailure as error:
        assert error.kind == "internal_error" and "27 가 계획 26" in error.message, error.message


if __name__ == "__main__":
    paths = list(map(Path, sys.argv[1:]))
    if len(paths) == 1:
        raise SystemExit(worker(paths[0]))
    run(*paths)
