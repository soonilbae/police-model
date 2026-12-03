# vendored from: packages/pmodel-train/src/pmodel_train/lora.py
# sha256: 9d23a0c6ff75a7e8ec9abc99544f13c6c11dff4176c3f5895b957a2b85db8785
# SPDX-License-Identifier: Apache-2.0
"""LoRA 모듈 — 감싼 선형 · 병합 · 어댑터 저장(docs/tools/cpt.md §15.24 ④⑤ · 설계 two-lines-post-training §7.1b, 사람 결정 D2-0597 TC5 — 공용 엔진에 한 벌).

cpt(C-lora)가 처음 짓고 sft(S3)가 같은 사본을 쓴다 — 병합 배율·대상 층·초기값·저장 꼴 규칙이 두 도구에서 갈라지지 않게.

규칙(계약 §15.24 ④):
  · 대상 층의 동결 선형 W(out × in)마다 ΔW = (alpha ÷ r) · B · A — A: r × in, B: out × r.
  · 초기값 A = kaiming 균등(a = √5 — PEFT 기본과 같은 분포, 경계 1/√in), **B = 0** → 첫 걸음 전 모델 = 기반 그대로.
    A 의 난수는 전역 난수를 쓰지 않고 `init_seed(seed)`(schedule.seed 에서 sha256 으로 파생한 따로 흐름)로 CPU 생성기에서 대상 층 이름순으로 뽑음 —
    장치·장 수와 무관하게 같은 값, 데이터 순서·드롭아웃 난수를 건드리지 않음.
  · 학습 대상 = A·B 뿐(주 가중치 fp32). 임베딩·출력 머리·정규화·편향·대상 층 W 는 동결(기울기 없음).
  · 순전파 = W x + (B (A x)) · 배율 — 대상 선형 모듈에 자식 `lora_A`·`lora_B`(가중치 하나씩)와 순전파 훅을 닮.
    자식 이름이 PEFT 와 같아(`<모듈>.lora_A.weight`) 어댑터 파일 열쇠 = "base_model.model." + 이 이름(PEFT 저장 꼴), 그리고 FSDP2 층 묶음 안에 들어
    동결·학습 매개변수가 한 묶음에 섞여 분할됨(매개변수마다 분할이라 허용 — 동결 쪽은 기울기·옵티마이저 상태가 없음).
  · dropout 은 0 만 구현(D2-0597 — 결정적 학습 경로). 0 밖이면 도구가 시작 전에 param_value_not_implemented.
  · 병합 = W + 배율 · B · A 를 **fp32** 로 셈해 bf16 으로(하류가 읽는 checkpoint_native 꼴). 지점 평균은 병합 가중치끼리(A·B 를 따로 평균하지 않음 — 도구 몫).

대상 층 고르기 = 이름 규칙 하나(`target_regex`) — 디코더 층(`…layers.<번호>.self_attn|mlp.<잎>`)의 선형만, 시각·음성 탑(이름에 vision·visual·audio)은 뺌.
어댑터 저장 꼴 = PEFT 와 같은 `adapter_config.json`(target_modules 는 같은 규칙의 정규식 문자열 — PEFT 는 문자열이면 fullmatch 로 고름) ·
`adapter_model.safetensors`(bf16 — cpt.md §15.24 ⑤ 「어댑터 약 1.4GB(bf16)」).

이 모듈은 다른 pmodel 모듈을 import 하지 않는다. torch·safetensors 는 함수 안에서만 import 한다(순수 칸 — 이름 고르기·모양·셈 — 은 torch 없이 돎).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LORA_VERSION = "lora-1"
#: targets 이름 → 대상 선형의 잎 이름(cpt.md §15.24 ② — all_linear = 주의 q·k·v·o + MLP gate·up·down)
TARGET_LEAVES: dict[str, tuple[str, ...]] = {
    "all_linear": ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"),
    "attention": ("q_proj", "k_proj", "v_proj", "o_proj"),
    "qv": ("q_proj", "v_proj"),
}
#: 구현된 dropout 값(D2-0597 — 0)
IMPLEMENTED_DROPOUT = (0.0,)
ADAPTER_CONFIG = "adapter_config.json"
ADAPTER_WEIGHTS = "adapter_model.safetensors"
#: PEFT 저장 열쇠 머리(PeftModel 이 base_model.model.<기반 모듈 이름> 으로 감쌈 — 저장 때 어댑터 이름 default 는 빠짐)
PEFT_PREFIX = "base_model.model."
A_SUFFIX = ".lora_A.weight"
B_SUFFIX = ".lora_B.weight"
#: A 초기값 난수 흐름의 이름(schedule.seed 에서 파생 — 데이터 순서 흐름과 다름)
INIT_STREAM = "pmodel-train-lora-1|A-init|"
#: 시각·음성 탑 표지(다중모달 래퍼의 언어 모델 밖 선형은 대상이 아님)
_TOWER = re.compile(r"(^|\.)(vision|visual|audio)[^.]*\.")


@dataclass(frozen=True)
class LoraSpec:
    r: int
    alpha: float
    targets: str
    dropout: float

    @property
    def scale(self) -> float:
        return self.alpha / self.r

    def record(self) -> dict[str, Any]:
        """checkpoint.json training.lora · measures 의 칸(cpt.md §15.24 ⑤)."""
        return {
            "r": self.r,
            "alpha": self.alpha,
            "targets": self.targets,
            "dropout": self.dropout,
            "scale": self.scale,
        }


def spec_of(d: dict[str, Any]) -> LoraSpec:
    return LoraSpec(
        r=int(d["r"]),
        alpha=float(d["alpha"]),
        targets=str(d["targets"]),
        dropout=float(d["dropout"]),
    )


def target_regex(targets: str) -> str:
    """대상 선형 모듈 이름의 정규식(fullmatch) — adapter_config.json target_modules 에도 그대로 적음(PEFT 가 같은 규칙으로 고름)."""
    leaves = "|".join(TARGET_LEAVES[targets])
    return rf"(?!.*(?:^|\.)(?:vision|visual|audio)[^.]*\.).*(?:^|\.)layers\.\d+\.(?:self_attn|mlp)\.(?:{leaves})"


def is_target(name: str, targets: str) -> bool:
    return re.fullmatch(target_regex(targets), name) is not None and not _TOWER.search(name + ".")


def is_lora_key(key: str) -> bool:
    return key.endswith((A_SUFFIX, B_SUFFIX))


def init_seed(seed: int) -> int:
    """A 초기값 생성기 씨앗 = sha256(INIT_STREAM + seed) 앞 8바이트(63비트)."""
    return int.from_bytes(hashlib.sha256(f"{INIT_STREAM}{seed}".encode()).digest()[:8], "big") >> 1


# ─────────────────────────── 순수 — 모양 · 매개변수 수 · 메모리 ───────────────────────────


def safetensors_shapes(model_dir: Path) -> dict[str, list[int]]:
    """model/*.safetensors 머리(JSON)만 읽어 텐서 이름 → 모양(torch 없이 — 시작 전 검사용)."""
    out: dict[str, list[int]] = {}
    for f in sorted(Path(model_dir).glob("*.safetensors")):
        with open(f, "rb") as h:
            (n,) = struct.unpack("<Q", h.read(8))
            head = json.loads(h.read(n))
        for k, v in head.items():
            if k != "__metadata__":
                out[k] = list(v["shape"])
    return out


def target_shapes(weight_shapes: dict[str, list[int]], targets: str) -> dict[str, tuple[int, int]]:
    """가중치 이름 → 모양 목록에서 대상 모듈 이름 → (out, in). 이름순."""
    out = {}
    for k in sorted(weight_shapes):
        if k.endswith(".weight") and len(weight_shapes[k]) == 2:
            mod = k[: -len(".weight")]
            if is_target(mod, targets):
                o, i = weight_shapes[k]
                out[mod] = (int(o), int(i))
    return out


def trainable_params(shapes: dict[str, tuple[int, int]], r: int) -> int:
    """P_a = Σ 대상 r × (in + out)(cpt.md §15.24 ⑧)."""
    return sum(r * (i + o) for o, i in shapes.values())


def fit_problems(shapes: dict[str, tuple[int, int]], spec: LoraSpec) -> list[str]:
    """r ≤ 대상 층의 min(in, out) · 대상 층이 하나 이상(cpt.md §15.24 ⑨ params.lora_fit)."""
    if not shapes:
        return [
            f"targets = {spec.targets} 에 맞는 선형 층을 init 가중치에서 찾지 못함(규칙 {target_regex(spec.targets)})"
        ]
    small = sorted({min(s) for s in shapes.values()})[0]
    if spec.r > small:
        return [f"r = {spec.r} 가 대상 층의 가장 작은 차원 {small} 보다 큼(r ≤ min(in, out))"]
    return []


def memory_bytes(
    *,
    params: int,
    lora_params: int,
    n_targets: int,
    layers: int,
    root: int,
    layer: int,
    tokens: int,
    r: int,
    num_gpus: int,
    activation_checkpointing: bool,
    frozen_bytes: int,
) -> dict[str, int]:
    """LoRA 장당 메모리 몫(cpt.md §15.24 ⑧ — 로짓·활성값 몫은 전체 학습 식과 같아 호출하는 쪽이 더함).
    ①′ (P × 동결 바이트 + P_a × 16) ÷ N · ②′ (뿌리 + 층 2개) × 동결 바이트(모은 동결 몫 — N = 1 이면 0) · ⑤ 어댑터 활성값 tokens × r × 대상 수 × 2
    (재계산 켬이면 층 하나의 대상 수)."""
    state = (params * frozen_bytes + lora_params * 16) // max(1, num_gpus)
    gather = (root + 2 * layer) * frozen_bytes if num_gpus > 1 else 0
    per_layer = n_targets // max(1, layers)
    adapter_act = tokens * r * (per_layer if activation_checkpointing else n_targets) * 2
    return {"state": state, "gather": gather, "adapter_act": adapter_act}


# ─────────────────────────── torch — 달기 · 동결 · 병합 ───────────────────────────


def _mat_module(rows: int, cols: int) -> Any:
    """가중치 하나(rows × cols, fp32)만 든 모듈 — nn.Linear 생성자처럼 전역 난수로 초기화하지 않음(값은 호출하는 쪽이 채움)."""
    import torch  # noqa: PLC0415

    class LoraMat(torch.nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.weight = torch.nn.Parameter(torch.empty(rows, cols, dtype=torch.float32))

        def forward(self, x: Any) -> Any:
            return torch.nn.functional.linear(x, self.weight)

    return LoraMat()


def attach(model: Any, spec: LoraSpec, seed: int) -> list[str]:
    """model 의 대상 선형마다 lora_A(r × in)·lora_B(out × r) 를 달고 순전파 훅을 걸고, A·B 밖 매개변수를 모두 동결. 반환 = 대상 모듈 이름(이름순).
    A 는 init_seed(seed) 의 CPU 생성기로 이름순으로 채우고 B 는 0 — 그 뒤 모듈의 장치로 옮김. 이미 달린 모델이면 거부."""
    import torch  # noqa: PLC0415

    if spec.dropout not in IMPLEMENTED_DROPOUT:
        raise ValueError(
            f"LoRA dropout {spec.dropout} 는 구현되지 않음(구현: {IMPLEMENTED_DROPOUT})"
        )
    names = sorted(
        n
        for n, m in model.named_modules()
        if isinstance(m, torch.nn.Linear) and is_target(n, spec.targets)
    )
    if not names:
        raise ValueError(f"targets = {spec.targets} 에 맞는 선형 층이 없음")
    gen = torch.Generator().manual_seed(init_seed(seed))
    scale = spec.scale
    for n in names:
        lin = model.get_submodule(n)
        if hasattr(lin, "lora_A"):
            raise ValueError(f"{n} 에 이미 LoRA 가 달려 있음")
        a = _mat_module(spec.r, lin.in_features)
        b = _mat_module(lin.out_features, spec.r)
        with torch.no_grad():
            torch.nn.init.kaiming_uniform_(a.weight, a=math.sqrt(5), generator=gen)
            b.weight.zero_()
        dev = lin.weight.device
        lin.add_module("lora_A", a.to(dev))
        lin.add_module("lora_B", b.to(dev))
        lin.register_forward_hook(_hook(scale))
    for pn, p in model.named_parameters():
        p.requires_grad_(is_lora_key(pn))
    return names


def _hook(scale: float) -> Any:
    """out + (B (A x)) · 배율. 입력은 A 의 자료형으로 맞춰 셈하고 결과는 out 의 자료형으로(PEFT 와 같은 꼴) — autocast 안에서는 행렬곱이 어차피
    bf16 이라 값이 같고(bf16 → fp32 → bf16 왕복은 손실 없음), autocast 밖(동결 기반 bf16 + 어댑터 fp32 인 한 장 경로의 자기 점검 순전파 등)에서도 돎.
    분할 혼합 정밀(FSDP param_dtype bf16)이면 A 가 이미 bf16 이라 맞출 것이 없음."""

    def hook(mod: Any, args: tuple[Any, ...], out: Any) -> Any:
        x = args[0]
        a = mod.lora_A
        d = mod.lora_B(a(x.to(a.weight.dtype))) * scale
        return out + d.to(out.dtype)

    return hook


def cast_frozen(model: Any, dtype: Any) -> None:
    """동결 매개변수(기울기 없음)의 저장 자료형을 바꿈(버퍼는 그대로 — 회전 위치 inv_freq 등). bf16 학습이면 동결 기반 = bf16(cpt.md §15.24 ① — 반입 체크포인트 값 그대로)."""
    import torch  # noqa: PLC0415

    seen: set[int] = set()
    with torch.no_grad():
        for p in model.parameters():
            if p.requires_grad or id(p) in seen or not p.is_floating_point():
                continue
            seen.add(id(p))
            p.data = p.data.to(dtype)


def lora_names(model: Any) -> list[str]:
    """A·B 매개변수 이름(모델 등록 순서)."""
    return [n for n, _ in model.named_parameters() if is_lora_key(n)]


def lora_state(model: Any) -> dict[str, Any]:
    """한 장 모델의 A·B 상태(state_dict 의 A·B 열쇠만 — 기반 가중치는 담지 않음)."""
    return {k: v for k, v in model.state_dict().items() if is_lora_key(k)}


def merge_weight(w: Any, a: Any, b: Any, scale: float) -> Any:
    """W + 배율 · B · A 를 fp32 로 셈해 bf16(W 의 장치에서)."""
    import torch  # noqa: PLC0415

    dev = w.device
    return (w.to(torch.float32) + scale * (b.to(dev, torch.float32) @ a.to(dev, torch.float32))).to(
        torch.bfloat16
    )


def delta_weight(w_init: Any, w_trained: Any, w_base: Any) -> Any:
    """전체 가중치 차이 이식(docs/tools/cpt.md §15.48 ③ — tr-10): bf16(fp32(W_init) + (fp32(W_trained) − fp32(W_base))).
    차이는 fp32 로 셈하고(bf16 두 값의 차는 fp32 에서 정확 — 같은 자릿수 근처 두 값) 더한 뒤 **한 번만** bf16 으로 반올림(가까운 짝수).
    원소마다 셈이라 큰 텐서를 조각으로 나눠 불러도 결과 바이트가 같음(W_init 의 장치에서)."""
    import torch  # noqa: PLC0415

    dev = w_init.device
    return (
        w_init.to(torch.float32)
        + (w_trained.to(dev, torch.float32) - w_base.to(dev, torch.float32))
    ).to(torch.bfloat16)


def merged_state_dict(sd: dict[str, Any], spec: LoraSpec) -> dict[str, Any]:
    """A·B 가 든 state_dict → 병합한 bf16 state_dict(A·B 열쇠 없음 — 기반 모델 이름 그대로, CPU)."""
    import torch  # noqa: PLC0415

    out = {}
    for k, v in sd.items():
        if is_lora_key(k):
            continue
        base = k[: -len(".weight")] if k.endswith(".weight") else None
        if base is not None and base + A_SUFFIX in sd:
            t = merge_weight(
                v.detach(), sd[base + A_SUFFIX].detach(), sd[base + B_SUFFIX].detach(), spec.scale
            )
        else:
            t = v.detach()
            if t.is_floating_point():
                t = t.to(torch.bfloat16)
        out[k] = t.cpu()
    return out


def _full(t: Any) -> Any:
    from torch.distributed.tensor import DTensor  # noqa: PLC0415

    return t.full_tensor() if isinstance(t, DTensor) else t


def gather_merged_state(model: Any, spec: LoraSpec, rank: int) -> dict[str, Any]:
    """분할(FSDP2) 모델의 병합 bf16 state_dict — 모든 순위가 같은 순서로 집합 연산에 참여, 병합 셈과 CPU 사본은 순위 0 만(그 밖 순위는 빈 dict).
    묶인 가중치(임베딩 = lm_head)는 한 번만 모음."""
    import torch  # noqa: PLC0415

    sd = model.state_dict(keep_vars=True)
    out: dict[str, Any] = {}
    seen: dict[int, Any] = {}
    for k, v in sd.items():
        if is_lora_key(k):
            continue
        key = id(v)
        if key not in seen:
            base = k[: -len(".weight")] if k.endswith(".weight") else None
            if base is not None and base + A_SUFFIX in sd:
                w = _full(v.detach())
                a = _full(sd[base + A_SUFFIX].detach())
                b = _full(sd[base + B_SUFFIX].detach())
                seen[key] = merge_weight(w, a, b, spec.scale).cpu() if rank == 0 else None
                del w, a, b
            else:
                t = v.detach()
                if t.is_floating_point():
                    t = t.to(torch.bfloat16)
                t = _full(t)
                seen[key] = t.cpu() if rank == 0 else None
        if rank == 0:
            out[k] = seen[key]
    return out


def gather_lora_state(model: Any, rank: int) -> dict[str, Any]:
    """분할 모델의 A·B 상태(fp32) — 모든 순위 참여, 순위 0 만 CPU 사본."""
    sd = model.state_dict(keep_vars=True)
    out = {}
    for k, v in sd.items():
        if is_lora_key(k):
            t = _full(v.detach())
            if rank == 0:
                out[k] = t.cpu()
    return out


# ─────────────────────────── 어댑터 파일(PEFT 꼴) ───────────────────────────


def adapter_config(spec: LoraSpec, base_ref: str) -> dict[str, Any]:
    """PEFT LoraConfig 와 같은 칸(외부 도구로도 읽히게). base_model_name_or_path = 기반의 content_id(절대 경로를 적지 않음)."""
    return {
        "alpha_pattern": {},
        "base_model_name_or_path": base_ref,
        "bias": "none",
        "fan_in_fan_out": False,
        "inference_mode": True,
        "init_lora_weights": True,
        "layers_pattern": None,
        "layers_to_transform": None,
        "lora_alpha": spec.alpha,
        "lora_dropout": spec.dropout,
        "modules_to_save": None,
        "peft_type": "LORA",
        "r": spec.r,
        "rank_pattern": {},
        "revision": None,
        "target_modules": target_regex(spec.targets),
        "task_type": "CAUSAL_LM",
        "use_dora": False,
        "use_rslora": False,
    }


def save_adapter(out_dir: Path, state: dict[str, Any], spec: LoraSpec, base_ref: str) -> str:
    """out_dir 에 adapter_config.json · adapter_model.safetensors(bf16, 열쇠 = PEFT_PREFIX + 이름)를 씀. 반환 = safetensors 파일 sha256(16진)."""
    import torch  # noqa: PLC0415
    from safetensors.torch import save_file  # noqa: PLC0415

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tensors = {
        PEFT_PREFIX + k: v.detach().to(torch.bfloat16).contiguous().cpu()
        for k, v in sorted(state.items())
    }
    save_file(tensors, str(out_dir / ADAPTER_WEIGHTS), metadata={"format": "pt"})
    (out_dir / ADAPTER_CONFIG).write_text(
        json.dumps(adapter_config(spec, base_ref), sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return file_sha256(out_dir / ADAPTER_WEIGHTS)


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def adapter_shape_problems(
    adapter_dir: Path, spec: LoraSpec, base_shapes: dict[str, list[int]], *, check: str
) -> list[str]:
    """어댑터 파일의 층·모양 = lora 파라미터(cpt.md §15.24 ⑨ cpt.lora_adapter_shape) — 열쇠 집합 = 기반 가중치에서 고른 대상 × {A, B},
    A = r × in · B = out × r, 설정 파일의 r·lora_alpha·lora_dropout·target_modules 가 파라미터와 같음."""
    probs = []
    try:
        cfg = json.loads((Path(adapter_dir) / ADAPTER_CONFIG).read_text(encoding="utf-8"))
        got = safetensors_shapes_file(Path(adapter_dir) / ADAPTER_WEIGHTS)
    except (OSError, ValueError, struct.error) as e:
        return [f"{check}: 어댑터 파일을 읽지 못함 — {e}"]
    want_cfg = {
        "r": spec.r,
        "lora_alpha": spec.alpha,
        "lora_dropout": spec.dropout,
        "target_modules": target_regex(spec.targets),
        "peft_type": "LORA",
    }
    diff = {k: cfg.get(k) for k, v in want_cfg.items() if cfg.get(k) != v}
    if diff:
        probs.append(f"{check}: adapter_config.json 칸이 lora 파라미터와 다름 {diff}")
    tshapes = target_shapes(base_shapes, spec.targets)
    want = {}
    for mod, (o, i) in tshapes.items():
        want[PEFT_PREFIX + mod + A_SUFFIX] = [spec.r, i]
        want[PEFT_PREFIX + mod + B_SUFFIX] = [o, spec.r]
    if set(got) != set(want):
        miss = sorted(set(want) - set(got))[:3]
        extra = sorted(set(got) - set(want))[:3]
        probs.append(f"{check}: 어댑터 텐서 열쇠가 대상 층과 다름(빠짐 {miss} · 남음 {extra})")
    else:
        bad = [k for k in sorted(want) if got[k] != want[k]]
        if bad:
            probs.append(
                f"{check}: 어댑터 모양이 r·대상 층과 다름 {[(k, got[k], want[k]) for k in bad[:3]]}"
            )
    return probs


def safetensors_shapes_file(f: Path) -> dict[str, list[int]]:
    with open(f, "rb") as h:
        (n,) = struct.unpack("<Q", h.read(8))
        head = json.loads(h.read(n))
    return {k: list(v["shape"]) for k, v in head.items() if k != "__metadata__"}


#: 병합 가중치 다시 셈에서 층마다 문제 줄로 적는 최대 수(넘으면 「그 밖 N 층」 한 줄 — status.json 이 수백 줄로 넘치지 않게)
MERGED_REPORT_MAX = 5


def merged_problems(
    model_dir: Path, base_model_dir: Path, adapter_dir: Path, spec: LoraSpec, *, check: str
) -> list[str]:
    """저장된 병합 가중치 = 기반 + 배율 · B · A(types.toml checkpoint.lora_merged · cpt.md §15.24 ⑨) — **대상 층 전부**(tr-6, D2-0621 ①)를
    어댑터 파일(bf16)로 다시 셈한 값과 bf16 반올림 안. 대상 층 = 어댑터 파일의 lora_A 열쇠 전부(열쇠 집합 = init 에서 고른 대상 × {A, B} 는
    adapter_shape_problems 가 먼저 봄). tr-5 까지는 표본 층 셋(이름순 첫·가운데·끝)이라 그 밖 층의 오염을 놓쳤다(데이터 검증 재현 — 대상 7 가운데 4).
    허용 = 2⁻⁸ · |다시 셈| + 2⁻⁷ · 1.01 · 배율 · (|B| @ |A|) + 1e-6 · max|다시 셈| (병합본 bf16 반올림 + 어댑터 bf16 반올림 + fp32 누적).
    tr-7(감사 TT4): 병합본의 대상 밖 텐서(임베딩·출력 머리·정규화 등 — 동결)는 init 을 병합본 자료형으로 바꾼 값과 바이트 같음(init 에 없으면 문제).
    문제 줄 = 어긋난 층 이름순 앞 MERGED_REPORT_MAX 개 + 나머지 수 한 줄. 파일은 한 번씩만 열고 층마다 텐서 넷(기반·병합·A·B)만 메모리에 둠."""
    import contextlib  # noqa: PLC0415

    import torch  # noqa: PLC0415
    from safetensors import safe_open  # noqa: PLC0415

    with contextlib.ExitStack() as stack:

        def handles(d: Path) -> dict[str, Any]:
            out: dict[str, Any] = {}
            for f in sorted(Path(d).glob("*.safetensors")):
                h = stack.enter_context(safe_open(str(f), framework="pt"))
                for kk in h.keys():  # noqa: SIM118
                    out[kk] = h
            return out

        try:
            mf, bf, af = handles(model_dir), handles(base_model_dir), handles(adapter_dir)
        except (OSError, ValueError) as e:
            return [f"{check}: 가중치를 읽지 못함 — {e}"]
        mods = sorted(k[len(PEFT_PREFIX) : -len(A_SUFFIX)] for k in af if k.endswith(A_SUFFIX))
        if not mods:
            return [f"{check}: 어댑터 파일에 lora_A 텐서가 없음"]
        missing: list[str] = []
        bad: list[tuple[str, float]] = []
        for mod in mods:
            wk = mod + ".weight"
            bk = PEFT_PREFIX + mod + B_SUFFIX
            if wk not in mf or wk not in bf or bk not in af:
                missing.append(wk)
                continue
            w = bf[wk].get_tensor(wk).to(torch.float32)
            a = (
                af[PEFT_PREFIX + mod + A_SUFFIX]
                .get_tensor(PEFT_PREFIX + mod + A_SUFFIX)
                .to(torch.float32)
            )
            b = af[bk].get_tensor(bk).to(torch.float32)
            rec = w + spec.scale * (b @ a)
            del w
            got = mf[wk].get_tensor(wk).to(torch.float32)
            tol = (
                rec.abs() * 2.0**-8
                + spec.scale * 1.01 * 2.0**-7 * (b.abs() @ a.abs())
                + 1e-6 * float(rec.abs().max())
            )
            diff = (got - rec).abs()
            if float((diff - tol).max()) > 0:
                bad.append((wk, float(diff.max())))
        # 대상 밖 텐서(임베딩·출력 머리·정규화·편향·대상 밖 선형) = init 을 병합본 자료형으로 바꾼 값과 바이트 같음(tr-7 — 감사 TT4):
        # 동결이라 학습이 바꿀 수 없으므로 다르면 내보내기·병합의 오염
        tgt = {m + ".weight" for m in mods}
        outside_missing: list[str] = []
        outside_bad: list[str] = []
        n_outside = 0
        for kk in sorted(mf):
            if kk in tgt:
                continue
            n_outside += 1
            if kk not in bf:
                outside_missing.append(kk)
                continue
            got = mf[kk].get_tensor(kk)
            ref = bf[kk].get_tensor(kk).to(got.dtype)
            if got.shape != ref.shape or not torch.equal(got, ref):
                outside_bad.append(kk)
            del got, ref
    probs = []
    if missing:
        probs.append(
            f"{check}: 병합본·기반·어댑터에 대상 층 {len(missing)} 개가 없음 — {missing[:MERGED_REPORT_MAX]}"
        )
    for wk, d in bad[:MERGED_REPORT_MAX]:
        probs.append(
            f"{check}: {wk} 가 기반 + 배율 {spec.scale} · B · A 와 다름(최대 차 {d:.3g} — bf16 반올림 허용을 넘음)"
        )
    if len(bad) > MERGED_REPORT_MAX:
        probs.append(
            f"{check}: 그 밖 {len(bad) - MERGED_REPORT_MAX} 층도 다름(대상 층 {len(mods)} 가운데 {len(bad)} 층)"
        )
    if outside_missing:
        probs.append(
            f"{check}: 병합본의 대상 밖 텐서 {len(outside_missing)} 개가 init 에 없음 — {outside_missing[:MERGED_REPORT_MAX]}"
        )
    for kk in outside_bad[:MERGED_REPORT_MAX]:
        probs.append(f"{check}: 대상 밖 텐서 {kk} 가 init 과 다름(동결 텐서라 바이트 같아야 함)")
    if len(outside_bad) > MERGED_REPORT_MAX:
        probs.append(
            f"{check}: 그 밖 대상 밖 텐서 {len(outside_bad) - MERGED_REPORT_MAX} 개도 다름(대상 밖 {n_outside} 가운데 {len(outside_bad)} 개)"
        )
    return probs
