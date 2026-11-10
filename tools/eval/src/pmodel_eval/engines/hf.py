# SPDX-License-Identifier: Apache-2.0
"""엔진 hf — transformers 순전파로 이어쓰기 로그 확률(docs/tools/eval.md §3 ③④⑦).

torch·transformers·tokenizers 는 **함수 안에서만** import 한다(공통 §A2). 배치 크기는 도구 상수 BATCH_V1, 순서는 요청 순서
(= 문항 id 순 × 순환 × 보기) 그대로 — 결정 조건(공통 §A6)과 함께 같은 기계에서 같은 값.
"""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

BATCH_V1 = 8
ATTN_IMPLEMENTATION = "sdpa"
CUBLAS_WORKSPACE = ":4096:8"


def gpu_status() -> tuple[bool, int, str | None]:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    ok = torch.cuda.is_available()
    n = torch.cuda.device_count() if ok else 0
    return ok, n, (torch.cuda.get_device_name(0) if n else None)


def device_memory_bytes() -> int:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    return int(torch.cuda.get_device_properties(0).total_memory)


def determinism_setup(deterministic: bool) -> dict[str, Any]:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    if deterministic:
        torch.use_deterministic_algorithms(True)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    flags = {
        "cublas_workspace": os.environ.get("CUBLAS_WORKSPACE_CONFIG") == CUBLAS_WORKSPACE,
        "deterministic_algorithms": bool(torch.are_deterministic_algorithms_enabled()),
        "cudnn_deterministic": bool(torch.backends.cudnn.deterministic),
        "cudnn_benchmark_off": not torch.backends.cudnn.benchmark,
        "single_device": True,
        "batch": BATCH_V1,
    }
    flags["ok"] = all(v for k, v in flags.items() if k != "batch")
    return flags


def bos_prefix(art: Path) -> list[int]:
    """checkpoint.json `bos.prefix_ids` — ckpt 가 반입 때 잰 BOS 접두(빈 문자열을 특수 토큰 포함으로 인코딩한 id, ckpt.md §12 「BOS 규칙」).
    프롬프트 머리에 한 번 붙임(Gemma = [BOS], Qwen = []). 기록이 없으면 빈 접두(D2-0418)."""
    try:
        b = json.loads((Path(art) / "checkpoint.json").read_text(encoding="utf-8")).get("bos")
    except (OSError, ValueError):
        return []
    ids = b.get("prefix_ids") if isinstance(b, dict) else None
    return [int(i) for i in ids] if isinstance(ids, list) else []


def encoder(tokenizer_json: Path):
    """공통 §A8 — tokenizers.Tokenizer.from_file(…).encode(text, add_special_tokens=False).ids"""
    from tokenizers import Tokenizer  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    tok = Tokenizer.from_file(str(tokenizer_json))
    return lambda text: tok.encode(text, add_special_tokens=False).ids


class HFScorer:
    """체크포인트(model/)를 fp32 로 읽어 GPU 첫 장에서 순전파. 요청을 BATCH_V1 개씩 오른쪽 채움(인과 주의라 채움이 앞 토큰에 영향 없음)."""

    def __init__(self, model_dir: Path, *, seed: int, deterministic: bool) -> None:
        import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
        import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        self.determinism = determinism_setup(deterministic)
        self.dev = torch.device("cuda:0")
        self.model = transformers.AutoModelForCausalLM.from_pretrained(
            str(model_dir), dtype=torch.float32, attn_implementation=ATTN_IMPLEMENTATION
        ).to(self.dev)
        self.model.eval()
        torch.cuda.reset_peak_memory_stats(self.dev)

    def logprobs(
        self, requests: Sequence[tuple[list[int], list[int]]]
    ) -> list[tuple[float, int, bool]]:
        import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

        out: list[tuple[float, int, bool]] = []
        for b in range(0, len(requests), BATCH_V1):
            chunk = requests[b : b + BATCH_V1]
            seqs = [p + c for p, c in chunk]
            width = max(len(s) for s in seqs)
            x = torch.zeros((len(seqs), width), dtype=torch.long)
            for i, s in enumerate(seqs):
                x[i, : len(s)] = torch.tensor(s, dtype=torch.long)
            with torch.no_grad():
                logits = self.model(input_ids=x.to(self.dev)).logits.float()
                lp = torch.log_softmax(logits, dim=-1)
            for i, (p, c) in enumerate(chunk):
                pos = torch.arange(len(p) - 1, len(p) + len(c) - 1, device=self.dev)
                tgt = torch.tensor(c, dtype=torch.long, device=self.dev)
                rows = lp[i, pos]
                total = float(rows.gather(-1, tgt[:, None]).sum())
                greedy = bool((rows.argmax(-1) == tgt).all())
                out.append((total, len(c), greedy))
        return out

    def peak_gpu_mb(self) -> float:
        import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

        return round(torch.cuda.max_memory_allocated(self.dev) / 2**20, 1)


def expected_shapes(model_dir: Path) -> dict[str, list[int]]:
    """config.json 으로 meta 장치에 모델을 세워 저장될 텐서 이름·모양(checkpoint.files_present 의 기준)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cfg = transformers.AutoConfig.from_pretrained(str(model_dir))
    with torch.device("meta"):
        model = transformers.AutoModelForCausalLM.from_config(cfg)
    # 저장되는 이름 = 매개변수(묶인 것은 한 번) + 저장되는 버퍼(예: 층별 스칼라 — state_dict 에만 있음). ckpt verify_hf 와 같은 기준(D2-0417)
    shapes = {n: list(p.shape) for n, p in model.named_parameters()}
    all_param_names = {n for n, _ in model.named_parameters(remove_duplicate=False)}
    for n, t in model.state_dict().items():
        if n not in all_param_names:
            shapes[n] = list(t.shape)
    return shapes
