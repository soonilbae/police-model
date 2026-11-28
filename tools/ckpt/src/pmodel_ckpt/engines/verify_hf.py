# SPDX-License-Identifier: Apache-2.0
"""종료 검사용 독립 재셈 엔진 — 산출 쪽 `engines/hf.py` 의 함수를 import 하지 않고 따로 짠 순전파 대조(docs/tools/ckpt.md §13.3 · v1 L10 「자기 인증 금지」).

산출물(체크포인트 `model/`)과 원 스냅숏을 **다시 올려** ③-a·④·기준 손실을 처음부터 셈한다. 실행이 checkpoint.json 에 적은 값을 읽어 믿지 않고,
셈 방식도 다르게 둔다(교차 엔트로피로 음의 로그 확률을 직접). 상수(확인 문장·허용 오차)만 probes.py 를 같이 읽는다.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from .. import probes
from .classes import resolve_class as _cls  # 이름 표만 공유(산출 쪽 함수는 부르지 않음)


def _load(class_name: str, path: Path) -> tuple[Any, dict[str, list[str]]]:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    model, info = _cls(class_name).from_pretrained(
        str(path), dtype=torch.float32, output_loading_info=True
    )
    model.eval()
    return model, {
        k: sorted(str(x) for x in (info.get(f"{k}_keys") or []))
        for k in ("missing", "unexpected", "mismatched")
    }


def _token_nll(model: Any, prefix: list[int], bodies: list[list[int]]) -> Any:
    """문장마다 점수 대상(본문 둘째 토큰부터)의 음의 로그 확률 — 교차 엔트로피로 직접."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    from torch.nn import functional as F  # noqa: PLC0415, N812

    rows = int(model.get_input_embeddings().weight.shape[0])
    pieces = []
    with torch.no_grad():
        for body in bodies:
            seq = prefix + body
            if max(seq) >= rows or len(body) < 2:
                raise ValueError("확인 문장의 토큰 수·id 범위가 맞지 않음")
            x = torch.tensor(seq).unsqueeze(0)
            logits = model(input_ids=x).logits[0].float()
            nll = F.cross_entropy(logits[:-1], x[0, 1:], reduction="none")
            pieces.append(nll[len(prefix) :])
    return torch.cat(pieces)


def recompute(
    *,
    text_class: str,
    reference_class: str | None,
    model_dir: Path,
    snapshot: Path | None,
    tokenizer_json: Path,
    drop_patterns: list[str],
    prefix: list[int] | None = None,
) -> dict[str, Any]:
    """다시 올려 센 값: {max_ref_diff, reload_exact, nll_ratio, vocab_rows, load_problems}.

    `prefix` = 확인 문장 앞 접두 — 재셈이 입력에서 다시 푼 두 단계 규칙의 값(봉인 예외 D2-0716 ②, verify.py). None 이면 빈 문자열 인코딩."""
    import re  # noqa: PLC0415

    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    from tokenizers import Tokenizer  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(probes.FORWARD_THREADS)
    tok = Tokenizer.from_file(str(tokenizer_json))
    if prefix is None:
        prefix = list(tok.encode("", add_special_tokens=True).ids)
    prefix = list(prefix)
    bodies = [list(tok.encode(t, add_special_tokens=False).ids) for t in probes.FORWARD_PROBES_V1]
    problems: list[str] = []
    ref_nll = None
    if snapshot is not None and reference_class is not None:
        ref, info = _load(reference_class, snapshot)
        if info["missing"] or info["mismatched"]:
            problems.append(
                f"참조 적재 보고: 빠진 키 {info['missing'][:5]}·모양 불일치 {info['mismatched'][:5]}"
            )
        stray = [k for k in info["unexpected"] if not any(re.match(p, k) for p in drop_patterns)]
        if stray:
            problems.append(f"참조 적재 보고: drop 꼴 밖의 남는 키 {stray[:5]}")
        ref_nll = _token_nll(ref, prefix, bodies)
        del ref
    first, info1 = _load(text_class, model_dir)
    if any(info1.values()):
        problems.append(f"몸통 적재 보고: {info1}")
    rows = int(first.get_input_embeddings().weight.shape[0])
    nll1 = _token_nll(first, prefix, bodies)
    del first
    second, _ = _load(text_class, model_dir)
    nll2 = _token_nll(second, prefix, bodies)
    del second
    exact = bool(torch.equal(nll1.view(torch.int32), nll2.view(torch.int32)))
    return {
        "max_ref_diff": None if ref_nll is None else float((ref_nll - nll1).abs().max()),
        "reload_exact": exact,
        "nll_ratio": float(nll1.mean()) / math.log(rows),
        "vocab_rows": rows,
        "load_problems": problems,
    }


def expected_shapes(model_dir: Path, class_name: str) -> dict[str, list[int]]:
    """model/config.json 으로 텍스트 클래스를 meta 장치에 세워 저장될 텐서 이름·모양(checkpoint.files_present 의 기준) — 저장되는 버퍼 포함."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cfg = transformers.AutoConfig.from_pretrained(str(model_dir))
    with torch.device("meta"):
        model = _cls(class_name)._from_config(cfg)
    # 저장되는 이름 = 매개변수(묶인 것은 한 번) + 저장되는 버퍼(예: 층별 스칼라 — state_dict 에만 있고 매개변수가 아님). 묶인 출력층 별칭은 저장되지 않음
    shapes = {n: list(p.shape) for n, p in model.named_parameters()}
    all_param_names = {n for n, _ in model.named_parameters(remove_duplicate=False)}
    for n, t in model.state_dict().items():
        if n not in all_param_names:
            shapes[n] = list(t.shape)
    return shapes
