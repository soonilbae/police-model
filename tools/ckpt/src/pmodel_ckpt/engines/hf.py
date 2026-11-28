# SPDX-License-Identifier: Apache-2.0
"""엔진 hf — transformers 로 무작위 초기화·저장·텍스트 몸통 적재·순전파 대조(docs/tools/ckpt.md §3 ③·§13.3).

torch·transformers·safetensors 는 **함수 안에서만** import 한다(공통 §A2 — 이 모듈을 import 해도 엔진이 불리지 않음).
무작위 초기화는 CPU 에서 `torch.manual_seed(init_seed)` 뒤 만든다(공통 §A6 — GPU 를 쓰지 않아 같은 시드 → 같은 바이트).
순전파 대조는 CPU·fp32·결정 조건(probes.py)으로 한다. 클래스는 어댑터의 이름 문자열로 찾는다(계열 이름 분기 없음).
"""

from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
from typing import Any

from .. import adapters, probes
from .classes import CLASS_REGISTRY, resolve_class

__all__ = ["CLASS_REGISTRY", "resolve_class"]

#: 주의(attention) 구현 — 결정 조건 실측(work/research/2026-10-23_vslice_env/probe_sdpa)과 같은 값. 무작위 초기화 모델에만 씀. 도구 상수.
ATTN_IMPLEMENTATION = "sdpa"


def _classes(arch: str) -> tuple[Any, Any]:
    ad = adapters.get(arch)
    assert ad is not None
    model_cls = resolve_class(ad.text_class)
    return model_cls.config_class, model_cls


def make_config(arch: str, dims: Any, *, vocab_size: int, eos_id: int | None) -> Any:
    """등록부 dims → transformers config. head_dim = hidden / heads(나눠떨어져야 함 — precheck 가 봄)."""
    cfg_cls, _ = _classes(arch)
    return cfg_cls(
        vocab_size=vocab_size,
        hidden_size=dims.hidden,
        intermediate_size=dims.intermediate,
        num_hidden_layers=dims.layers,
        num_attention_heads=dims.heads,
        num_key_value_heads=dims.kv_heads,
        head_dim=dims.hidden // dims.heads,
        max_position_embeddings=dims.max_seq,
        tie_word_embeddings=True,
        bos_token_id=None,
        pad_token_id=None,
        eos_token_id=eos_id,
    )


def build_random(arch: str, dims: Any, *, vocab_size: int, eos_id: int | None, seed: int) -> Any:
    """CPU·fp32 로 시드 무작위 초기화한 모델(bf16 변환은 save 에서)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    _, model_cls = _classes(arch)
    cfg = make_config(arch, dims, vocab_size=vocab_size, eos_id=eos_id)
    torch.manual_seed(seed)
    with torch.device("cpu"):
        model = model_cls._from_config(
            cfg, attn_implementation=ATTN_IMPLEMENTATION, dtype=torch.float32
        )
    model.eval()
    return model


def save_bf16(model: Any, model_dir: Path) -> None:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    model.to(torch.bfloat16)
    model.config.dtype = "bfloat16"
    model.save_pretrained(str(model_dir), safe_serialization=True)
    mask = os.umask(
        0
    )  # save_pretrained 가 가중치를 600 으로 남김 — 다른 파일과 같은 권한으로(내용·정체성 영향 없음)
    os.umask(mask)
    for f in Path(model_dir).iterdir():
        if f.is_file():
            f.chmod(0o666 & ~mask)


def counts(model: Any) -> dict[str, int]:
    """매개변수 수(묶인 임베딩은 한 번만)와 임베딩 매개변수 수."""
    total = sum(p.numel() for p in model.parameters())
    emb = model.get_input_embeddings().weight.numel()
    return {"params": int(total), "embedding": int(emb)}


def tensor_digest(state: dict[str, Any]) -> str:
    """이름 정렬 순서로 (이름 · dtype · 모양 · 바이트) 를 이은 sha256 — 가중치 동일성 대조용."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    h = hashlib.sha256()
    for name in sorted(state):
        t = state[name].detach().to("cpu").contiguous()
        h.update(f"{name}|{t.dtype}|{list(t.shape)}\n".encode())
        h.update(t.view(torch.uint8).numpy().tobytes() if t.numel() else b"")
    return h.hexdigest()


def saved_state(model_dir: Path) -> dict[str, Any]:
    from safetensors.torch import load_file  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    out: dict[str, Any] = {}
    for p in sorted(model_dir.glob("*.safetensors")):
        out.update(load_file(str(p)))
    return out


def model_state(model: Any) -> dict[str, Any]:
    """저장되는 이름 → 텐서(묶인 lm_head 는 빠짐 — save_pretrained 와 같은 규칙)."""
    return dict(model.named_parameters())


def reinit_digest(arch: str, dims: Any, *, vocab_size: int, eos_id: int | None, seed: int) -> str:
    """같은 시드로 다시 만들어 bf16 으로 바꾼 가중치의 digest(ckpt.reinit_matches)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    m = build_random(arch, dims, vocab_size=vocab_size, eos_id=eos_id, seed=seed)
    m.to(torch.bfloat16)
    d = tensor_digest(model_state(m))
    del m
    return d


def versions() -> dict[str, str]:
    import importlib.metadata  # noqa: PLC0415

    return {
        d: importlib.metadata.version(d)
        for d in (
            "torch",
            "transformers",
            "tokenizers",
            "safetensors",
            "accelerate",
            "huggingface-hub",
        )
    }


# ══════════ 텍스트 몸통 꺼내기(§13.3) — 기대 키 집합·설정 ══════════


def text_config_dict(full_cfg: dict[str, Any], adapter: adapters.Adapter) -> dict[str, Any]:
    """원 config.json 에서 텍스트 설정(어댑터 text_config_key 자리, 없으면 설정 전체)."""
    sub = full_cfg.get(adapter.text_config_key) if adapter.text_config_key else full_cfg
    if not isinstance(sub, dict):
        raise ValueError(f"config.json 에 텍스트 설정 자리 {adapter.text_config_key!r} 가 없음")
    return dict(sub)


def expected_keys(adapter: adapters.Adapter, text_cfg: dict[str, Any]) -> tuple[set[str], set[str]]:
    """텍스트 클래스를 meta 장치로 지어 얻은 (필수 키, 허용 키). 필수 = 매개변수(묶인 것은 한 번)+저장되는 버퍼, 허용 = state_dict 이름 전부(묶인 별칭 포함)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cls = resolve_class(adapter.text_class)
    cfg = cls.config_class.from_dict(dict(text_cfg))
    with torch.device("meta"):
        m = cls._from_config(cfg)
    allowed = set(m.state_dict().keys())
    all_param_names = {n for n, _ in m.named_parameters(remove_duplicate=False)}
    required = {n for n, _ in m.named_parameters()} | (allowed - all_param_names)
    return required, allowed


# ══════════ ③ 순전파 · ④ 왕복(§13.3) ══════════


def _determinism() -> None:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(probes.FORWARD_THREADS)


def load_info_model(class_name: str, path: Path) -> tuple[Any, dict[str, Any]]:
    """클래스로 fp32 CPU 적재 + 적재 보고(빠진 키·남는 키·모양 불일치·오류 글)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    cls = resolve_class(class_name)
    model, info = cls.from_pretrained(str(path), dtype=torch.float32, output_loading_info=True)
    model.eval()
    return model, {
        "missing": sorted(info.get("missing_keys") or []),
        "unexpected": sorted(info.get("unexpected_keys") or []),
        "mismatched": sorted(str(x) for x in (info.get("mismatched_keys") or [])),
        "errors": [str(x) for x in (info.get("error_msgs") or [])],
    }


def encode(
    tokenizer_json: Path, texts: tuple[str, ...], prefix: list[int] | None = None
) -> tuple[list[int], list[list[int]]]:
    """(접두 id 들, 문장별 본문 id 목록). 접두는 문장 앞에 한 번만.

    `prefix` = 부르는 쪽이 정한 접두(봉인 예외 D2-0716 ② — import 가 `probes.bos_prefix_rule` 값을 넘김). None 이면 빈 문자열을 특수 토큰 포함으로 인코딩(무작위 초기화 경로)."""
    from tokenizers import Tokenizer  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    tok = Tokenizer.from_file(str(tokenizer_json))
    if prefix is None:
        prefix = list(tok.encode("", add_special_tokens=True).ids)
    return list(prefix), [list(tok.encode(t, add_special_tokens=False).ids) for t in texts]


def logprobs(model: Any, prefix: list[int], bodies: list[list[int]]) -> Any:
    """문장마다 배치 1·채움 없이 — 점수 대상 = 본문 둘째 토큰부터(접두와 첫 토큰은 뺌, v1 harness/model.py:203-211). 토큰별 로그 확률을 이은 1-D fp32."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    rows = model.get_input_embeddings().weight.shape[0]
    out = []
    k = len(prefix)
    with torch.no_grad():
        for body in bodies:
            ids_list = prefix + body
            if len(body) < 2 or max(ids_list) >= rows:
                raise ValueError(
                    f"확인 문장의 토큰이 모자라거나(본문 {len(body)}개) 어휘 행 수({rows}) 밖의 id 가 있음"
                )
            ids = torch.tensor([ids_list])
            logits = model(input_ids=ids).logits.float()
            lp = torch.log_softmax(logits[0, :-1], dim=-1)
            got = lp.gather(-1, ids[0, 1:].unsqueeze(-1)).squeeze(-1)
            out.append(got[k:] if k else got)
    return torch.cat(out)


def vocab_rows(model: Any) -> int:
    return int(model.get_input_embeddings().weight.shape[0])


def bit_equal(a: Any, b: Any) -> bool:
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    return a.shape == b.shape and bool(
        torch.equal(a.contiguous().view(torch.int32), b.contiguous().view(torch.int32))
    )


def forward_report(
    *,
    adapter: adapters.Adapter,
    model_dir: Path,
    tokenizer_json: Path,
    snapshot: Path | None,
    gate_nll: bool,
    kind: str | None = None,
    prefix_ids: list[int] | None = None,
) -> dict[str, Any]:
    """③-a 참조 대조(snapshot 이 있으면)·③ 텍스트 몸통 순전파·④ 왕복. 원인은 `reasons`(개발자용), 판정은 `ok`.

    메모리: 모델을 차례로 하나씩만 올림(동시에 올리지 않음). 결과 dict 는 checkpoint.json `roundtrip` 의 재료.
    `gate_nll` = 기준 손실 범위(< NLL_RATIO_MAX)를 판정에 쓰나(무작위 초기화는 쓰지 않음 — 난수는 그 범위 밖이 정상).
    `kind` = 등록부 kind — instruct 이고 ③-a 를 통과하면 기준 손실 범위는 기록만(봉인 예외 D2-0675, `res["nll_exempt"]` 에 사유).
    `prefix_ids` = 확인 문장 앞 접두(봉인 예외 D2-0716 ② — import 가 `probes.bos_prefix_rule` 로 정해 넘김, ③-a·몸통·④ 모두 같은 접두). None 이면 빈 문자열 인코딩.
    """
    _determinism()
    prefix, bodies = encode(tokenizer_json, probes.FORWARD_PROBES_V1, prefix_ids)
    reasons: list[str] = []
    res: dict[str, Any] = {
        "prefix_ids": prefix,
        "load": {},
        "max_ref_diff": None,
        "reload_exact": False,
        "nll_ratio": None,
        "vocab_rows": None,
    }
    ref_lp = None
    if snapshot is not None:
        ref, info = load_info_model(adapter.reference_class, snapshot)
        res["load"]["reference"] = info
        if info["missing"]:
            reasons.append(
                f"참조 적재: 빠진 키 {len(info['missing'])}개(앞 20: {info['missing'][:20]})"
            )
        extra = [k for k in info["unexpected"] if not adapter.is_dropped(k)]
        if extra:
            reasons.append(f"참조 적재: drop 꼴에 없는 남는 키 {len(extra)}개(앞 20: {extra[:20]})")
        if info["mismatched"] or info["errors"]:
            reasons.append(
                f"참조 적재: 모양 불일치·오류 {info['mismatched'][:5]} {info['errors'][:3]}"
            )
        ref_lp = logprobs(ref, prefix, bodies)
        del ref
    text, info = load_info_model(adapter.text_class, model_dir)
    res["load"]["text"] = info
    for what in ("missing", "unexpected", "mismatched", "errors"):
        if info[what]:
            reasons.append(f"몸통 적재: {what} {len(info[what])}개(앞 20: {info[what][:20]})")
    res["vocab_rows"] = vocab_rows(text)
    text_lp = logprobs(text, prefix, bodies)
    del text
    again, _ = load_info_model(adapter.text_class, model_dir)
    reload_lp = logprobs(again, prefix, bodies)
    del again
    res["reload_exact"] = bit_equal(text_lp, reload_lp)
    if not res["reload_exact"]:
        reasons.append(
            f"④ 왕복: 다시 올린 로그 확률이 비트까지 같지 않음(최대 차이 {float((text_lp - reload_lp).abs().max()):.3e})"
        )
    if ref_lp is not None:
        diff = float((ref_lp - text_lp).abs().max())
        res["max_ref_diff"] = diff
        if not diff <= probes.TOL_REF:
            reasons.append(f"③-a 참조 대조: 최대 차이 {diff:.3e} nats > {probes.TOL_REF}")
    nll = float(-text_lp.mean())
    res["nll_ratio"] = nll / math.log(res["vocab_rows"])
    # 봉인 예외(D2-0675): 지시 모델이 ③-a 원본 대조를 실제로 해 통과했으면 기준 손실 범위는 기록만(판정을 바꾼 때만 사유를 남김)
    res["nll_exempt"] = (
        probes.NLL_EXEMPT_REASON
        if gate_nll
        and ref_lp is not None
        and probes.nll_exempt(kind, res["max_ref_diff"], probes.TOL_REF)
        and not res["nll_ratio"] < probes.NLL_RATIO_MAX
        else None
    )
    if gate_nll and res["nll_exempt"] is None and not res["nll_ratio"] < probes.NLL_RATIO_MAX:
        reasons.append(
            f"기준 손실 범위: 토큰당 평균 손실 ÷ ln(어휘 행 수) = {res['nll_ratio']:.3f} ≥ {probes.NLL_RATIO_MAX}(난수 적재 의심)"
        )
    res["reasons"] = reasons
    res["ok"] = not reasons
    return res
