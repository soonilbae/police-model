# SPDX-License-Identifier: Apache-2.0
"""엔진 hf — transformers 순전파로 이어쓰기 로그 확률(docs/tools/eval.md §3 ③④⑦).

torch·transformers·tokenizers 는 **함수 안에서만** import 한다(공통 §A2). 배치 크기는 도구 상수 BATCH_V1(줄 수), 줄 순서는
(줄 길이, 요청 순서) — 결정 조건(공통 §A6)과 함께 같은 기계에서 같은 값. 결과는 요청 순서 그대로 돌려줌.
"""

from __future__ import annotations

import inspect
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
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


@dataclass(frozen=True)
class Row:
    """순전파 한 줄. `targets` 가 있으면 **프롬프트 줄**(seq = 프롬프트, 요청 `index[k]` 의 한 토큰 이어쓰기 = `targets[k]`),
    없으면 **전체 줄**(seq = 프롬프트 + 이어쓰기, 요청 `index[0]` 하나)."""

    seq: list[int]
    prompt_len: int
    index: list[int]
    targets: list[int] | None


def plan_rows(requests: Sequence[tuple[list[int], list[int]]]) -> list[Row]:
    """요청 → 순전파 줄(torch 없이). 이어쓰기가 정확히 한 토큰인 요청은 프롬프트(토큰 열이 같은 것)마다 한 줄로 합치고, 나머지는
    요청마다 한 줄. 줄 순서 = (줄 길이, 첫 요청 번호) — 길이순이라 한 배치 안 채움이 적고, 입력만으로 정해져 결정적."""
    shared: dict[tuple[int, ...], Row] = {}
    rows: list[Row] = []
    for q, (p, c) in enumerate(requests):
        if len(c) == 1:
            key = tuple(p)
            row = shared.get(key)
            if row is None:
                row = Row(list(p), len(p), [], [])
                shared[key] = row
                rows.append(row)
            row.index.append(q)
            assert row.targets is not None
            row.targets.append(c[0])
        else:
            rows.append(Row([*p, *c], len(p), [q], None))
    # 첫 요청 번호는 rows 안 등장 순서와 같고, sort 는 안정이라 같은 길이는 요청 순
    rows.sort(key=lambda r: len(r.seq))
    return rows


class HFScorer:
    """체크포인트(model/)를 fp32 로 읽어 GPU 첫 장에서 순전파. 순전파 줄을 BATCH_V1 줄씩 오른쪽 채움(인과 주의라 채움이 앞 토큰에 영향 없음).
    같은 프롬프트의 한 토큰 이어쓰기는 한 줄로 합침(logprobs)."""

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
        # 필요한 위치(프롬프트 끝~)의 logits 만 만들 수 있으면 그렇게(어휘 26만 × 전 위치 fp32 를 안 만듦). 못 하는 모델은 전 위치.
        self.keep_logits = "logits_to_keep" in inspect.signature(self.model.forward).parameters
        torch.cuda.reset_peak_memory_stats(self.dev)

    def logprobs(
        self, requests: Sequence[tuple[list[int], list[int]]]
    ) -> list[tuple[float, int, bool]]:
        """요청마다 (이어쓰기 로그 확률 합, 토큰 수, 모든 토큰이 argmax 인가) — 요청 순서대로 돌려줌.

        같은 프롬프트를 공유하는 **한 토큰 이어쓰기**(보기 문자 우도: 한 프롬프트에 " A"~" D")는 프롬프트만 한 번 순전파하고 마지막
        위치 분포에서 각 토큰 값을 읽는다(인과 주의라 프롬프트+토큰을 돌린 마지막 위치 분포와 같은 식). 그 밖(여러 토큰·빈
        이어쓰기 — easy BPB)은 프롬프트+이어쓰기 전체를 한 줄로 돌림. 줄은 길이순(같으면 요청 순)으로 BATCH_V1 줄씩 묶어 채움을
        줄임 — 순서는 길이·요청 번호만으로 정해져 결정적(plan_rows).
        """
        import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

        out: list[tuple[float, int, bool] | None] = [None] * len(requests)
        rows = plan_rows(requests)
        for b in range(0, len(rows), BATCH_V1):
            chunk = rows[b : b + BATCH_V1]
            width = max(len(r.seq) for r in chunk)
            x = torch.zeros((len(chunk), width), dtype=torch.long)
            for i, r in enumerate(chunk):
                x[i, : len(r.seq)] = torch.tensor(r.seq, dtype=torch.long)
            # 이 묶음에서 읽을 첫 위치(모든 줄이 이 위치 이후만 읽음) — 길이순 묶음이라 프롬프트 줄만 있으면 몇 칸 안 됨
            start = min(r.prompt_len - 1 for r in chunk) if self.keep_logits else 0
            with torch.no_grad():
                kw = (
                    {"logits_to_keep": torch.arange(start, width, device=self.dev)}
                    if self.keep_logits
                    else {}
                )
                logits = self.model(
                    input_ids=x.to(self.dev), **kw
                ).logits.float()  # (줄, width − start, V)
                # 프롬프트 줄 — 마지막 위치 한 곳만 log_softmax(전 위치 log_softmax 는 만들지 않음)
                pr = [(i, r) for i, r in enumerate(chunk) if r.targets is not None]
                if pr:
                    ri = torch.tensor([i for i, _ in pr], device=self.dev)
                    last = torch.tensor([len(r.seq) - 1 - start for _, r in pr], device=self.dev)
                    lp = torch.log_softmax(logits[ri, last], dim=-1)  # (프롬프트 줄 수, V)
                    top = lp.argmax(-1).tolist()
                    pick = [(k, t) for k, (_, r) in enumerate(pr) for t in r.targets or ()]
                    vals = lp[
                        torch.tensor([k for k, _ in pick], device=self.dev),
                        torch.tensor([t for _, t in pick], device=self.dev),
                    ].tolist()
                    n = 0
                    for k, (_, r) in enumerate(pr):
                        for q in r.index:
                            out[q] = (vals[n], 1, top[k] == pick[n][1])
                            n += 1
                for i, r in enumerate(chunk):
                    if r.targets is not None:
                        continue
                    c = r.seq[r.prompt_len :]
                    pos = torch.arange(
                        r.prompt_len - 1 - start, r.prompt_len + len(c) - 1 - start, device=self.dev
                    )
                    tgt = torch.tensor(c, dtype=torch.long, device=self.dev)
                    rr = torch.log_softmax(logits[i, pos], dim=-1)
                    total = float(rr.gather(-1, tgt[:, None]).sum())
                    out[r.index[0]] = (total, len(c), bool((rr.argmax(-1) == tgt).all()))
        return out  # type: ignore[return-value]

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
