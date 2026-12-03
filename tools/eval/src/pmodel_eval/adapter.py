# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 두 글자 별칭(TL)
"""LoRA 어댑터 비병합 채점의 공용 칸(docs/tools/eval.md §42 — T3 · 장부 D2-0923).

어댑터 = PEFT 꼴 `adapter/adapter_config.json` + `adapter/adapter_model.safetensors`(열쇠 `base_model.model.<모듈>.lora_A|lora_B.weight`).
채점 때 대상 선형마다 y = W x + α · (alpha ÷ r) · B (A x) — 기반 가중치에 더하지 않는다(병합본의 bf16 반올림에 증분이 잘리지 않게).

이 모듈은 파일만 읽는 순수 칸(경계 검사 · 짝 대조 · 엔진 랭크 · 보기 폴더)과 hf 엔진 훅(attach_hooks — torch 는 함수 안에서만)을 둔다.
대상 층 규칙(target_regex)은 공용 엔진 `pmodel_train.lora` 의 같은 이름 함수 사본이다(시험이 두 글을 대조 — tests/test_eval_adapter.py).
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import tokline as TL
from .runtime import safetensors_header

ADAPTER_DIR = "adapter"
ADAPTER_CONFIG = "adapter_config.json"
ADAPTER_WEIGHTS = "adapter_model.safetensors"
PEFT_PREFIX = "base_model.model."
A_SUFFIX = ".lora_A.weight"
B_SUFFIX = ".lora_B.weight"
CONTENT_ID = re.compile(r"^merkle:sha256:[0-9a-f]{64}$")
#: lora_adapter 타입의 files(types.toml) — tokenizer/<file> 는 TL.REQUIRED_FILES 로 따로 봄
ADAPTER_FILES = (
    f"{ADAPTER_DIR}/{ADAPTER_CONFIG}",
    f"{ADAPTER_DIR}/{ADAPTER_WEIGHTS}",
    "model/config.json",
    "tokenizer-audit.json",
    "checkpoint.json",
)
ADAPTER_META_KEYS = (
    "format",
    "arch",
    "model_family",
    "init",
    "tokenizer_line",
    "step",
    "tokens_seen",
    "training",
)
#: 공용 엔진 pmodel_train.lora.TARGET_LEAVES 사본(대상 규칙 이름 → 잎 이름)
TARGET_LEAVES: dict[str, tuple[str, ...]] = {
    "all_linear": ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"),
    "attention": ("q_proj", "k_proj", "v_proj", "o_proj"),
    "qv": ("q_proj", "v_proj"),
}
_TOWER = re.compile(r"(^|\.)(vision|visual|audio)[^.]*\.")
#: vLLM 허용 랭크 목록을 읽는 자리(엔진 소스 — 상수 사본이 아님, eval.md §42.3 ㉠)
VLLM_RANKS_FILE = ("config", "lora.py")
VLLM_RANKS_NAME = "MaxLoRARanks"
#: vLLM LoRA 셈의 배치 불변 정도(eval.md §42.3 ㉠ — 배치 불변 모드에서 split_k = 1 이나 block_k 가 묶음 < 128 에서 갈림)
VLLM_LORA_BATCH_INVARIANT = "partial"
#: vLLM 엔진의 LoRA 자료형(적재 인자 lora_dtype 기본 auto = 기반 모델 자료형 bf16 — eval.md §42.3)
VLLM_LORA_DTYPE = "bfloat16"
#: hf 엔진 훅의 셈 자료형(HFScorer 가 기반을 fp32 로 올림 — A·B 는 파일의 bf16 값을 fp32 로)
HF_LORA_DTYPE = "float32"


def target_regex(targets: str) -> str:
    """대상 선형 모듈 이름의 정규식(fullmatch) — pmodel_train.lora.target_regex 사본."""
    leaves = "|".join(TARGET_LEAVES[targets])
    return rf"(?!.*(?:^|\.)(?:vision|visual|audio)[^.]*\.).*(?:^|\.)layers\.\d+\.(?:self_attn|mlp)\.(?:{leaves})"


def is_target(name: str, targets: str) -> bool:
    return re.fullmatch(target_regex(targets), name) is not None and not _TOWER.search(name + ".")


def _json(p: Path) -> Any:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def adapter_keys(adapter_dir: Path) -> dict[str, list[int]]:
    """adapter/adapter_model.safetensors 열쇠 → 모양(머리만 읽음)."""
    head = safetensors_header(Path(adapter_dir) / ADAPTER_WEIGHTS)
    return {k: list(v["shape"]) for k, v in head.items() if k != "__metadata__"}


def modules_of(keys: Mapping[str, Any]) -> list[str]:
    """열쇠 집합 → 대상 모듈 이름(PEFT 머리·A/B 꼬리를 뗀 것, 이름순). A·B 짝이 아닌 것은 빼지 않음(짝 검사는 files_problems)."""
    out = set()
    for k in keys:
        if k.startswith(PEFT_PREFIX) and k.endswith((A_SUFFIX, B_SUFFIX)):
            out.add(k[len(PEFT_PREFIX) : -len(A_SUFFIX)])
    return sorted(out)


def info(adapter_dir: Path) -> dict[str, Any]:
    """어댑터 폴더(adapter/) 한 벌의 채점 재료 — {r, alpha, targets(대상 규칙 글), modules(이름 목록), n_modules}."""
    cfg = _json(Path(adapter_dir) / ADAPTER_CONFIG)
    mods = modules_of(adapter_keys(adapter_dir))
    return {
        "r": int(cfg["r"]),
        "alpha": float(cfg["lora_alpha"]),
        "targets": str(cfg.get("target_modules")),
        "modules": mods,
        "n_modules": len(mods),
    }


def effective_scale(scale: float, alpha: float, r: int) -> float:
    return float(scale) * float(alpha) / int(r)


# ═══════════════════════════ 경계 검사(lora_adapter checks ∪ requires) ═══════════════════════════


def files_problems(root: Path) -> list[str]:
    """adapter.files_present — files 자리 · model/ 에 가중치 없음 · 열쇠가 모두 PEFT 머리 + lora_A|lora_B · 층마다 A·B 짝."""
    root = Path(root)
    probs = [
        f"adapter.files_present: {rel} 없음" for rel in ADAPTER_FILES if not (root / rel).is_file()
    ]
    tok = root / "tokenizer"
    if not all((tok / n).is_file() for n in TL.REQUIRED_FILES):
        probs.append(
            "adapter.files_present: tokenizer/ 의 필수 파일(tokenizer.json·tokenizer_config.json) 없음"
        )
    w = sorted(p.name for p in (root / "model").glob("*.safetensors"))
    if w:
        probs.append(
            f"adapter.files_present: model/ 에 가중치가 있음 {w[:3]}(어댑터 산출은 몸통을 싣지 않음)"
        )
    if (root / ADAPTER_DIR / ADAPTER_WEIGHTS).is_file():
        probs += key_problems(adapter_keys(root / ADAPTER_DIR), check="adapter.files_present")
    return probs


def key_problems(keys: Mapping[str, Any], *, check: str) -> list[str]:
    bad = sorted(
        k for k in keys if not (k.startswith(PEFT_PREFIX) and k.endswith((A_SUFFIX, B_SUFFIX)))
    )
    if bad:
        return [f"{check}: PEFT 꼴이 아닌 열쇠 {len(bad)}개 {bad[:3]}"]
    if not keys:
        return [f"{check}: 어댑터 열쇠가 없음"]
    mods = modules_of(keys)
    lone = [
        m
        for m in mods
        if (PEFT_PREFIX + m + A_SUFFIX in keys) != (PEFT_PREFIX + m + B_SUFFIX in keys)
    ]
    return [f"{check}: A·B 짝이 없는 모듈 {len(lone)}개 {lone[:3]}"] if lone else []


def meta_problems(root: Path) -> list[str]:
    """adapter.meta_shape — checkpoint.json 키 · format = peft_lora · init · training · adapter_config 칸 대조."""
    root = Path(root)
    try:
        meta = _json(root / "checkpoint.json")
        cfg = _json(root / ADAPTER_DIR / ADAPTER_CONFIG)
    except (OSError, ValueError) as e:
        return [f"adapter.meta_shape: checkpoint.json·adapter_config.json 을 읽지 못함 — {e}"]
    probs = []
    miss = [k for k in ADAPTER_META_KEYS if k not in meta]
    if miss:
        probs.append(f"adapter.meta_shape: checkpoint.json 키 없음 {miss}")
    if meta.get("format") != "peft_lora":
        probs.append(f"adapter.meta_shape: format = {meta.get('format')!r}(peft_lora 이어야 함)")
    init = meta.get("init") if isinstance(meta.get("init"), dict) else {}
    if init.get("mode") != "continued" or not CONTENT_ID.match(str(init.get("from_content_id"))):
        probs.append(f"adapter.meta_shape: init 이 continued + content_id 꼴이 아님: {init!r}")
    tr = meta.get("training") if isinstance(meta.get("training"), dict) else {}
    lora = tr.get("lora") if isinstance(tr.get("lora"), dict) else {}
    if tr.get("method") != "lora":
        probs.append(f"adapter.meta_shape: training.method = {tr.get('method')!r}(lora 이어야 함)")
    w = root / ADAPTER_DIR / ADAPTER_WEIGHTS
    if w.is_file() and tr.get("adapter_sha256") != file_sha256(w):
        probs.append(
            "adapter.meta_shape: training.adapter_sha256 ≠ adapter_model.safetensors 의 sha256"
        )
    if cfg.get("base_model_name_or_path") != init.get("from_content_id"):
        probs.append(
            "adapter.meta_shape: adapter_config.json base_model_name_or_path ≠ checkpoint.json init.from_content_id"
        )
    try:
        same_r = int(cfg.get("r")) == int(lora.get("r"))
        same_a = float(cfg.get("lora_alpha")) == float(lora.get("alpha"))
    except (TypeError, ValueError):
        same_r = same_a = False
    if not (same_r and same_a):
        probs.append(
            f"adapter.meta_shape: adapter_config r·lora_alpha({cfg.get('r')}·{cfg.get('lora_alpha')}) ≠ training.lora({lora.get('r')}·{lora.get('alpha')})"
        )
    if cfg.get("peft_type") != "LORA" or cfg.get("use_dora") or cfg.get("use_rslora"):
        probs.append(
            "adapter.meta_shape: adapter_config 가 평범한 LoRA 가 아님(peft_type = LORA · use_dora·use_rslora = false)"
        )
    return probs


def base_weight_shapes(model_dir: Path) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for f in sorted(Path(model_dir).glob("*.safetensors")):
        out.update(
            {k: list(v["shape"]) for k, v in safetensors_header(f).items() if k != "__metadata__"}
        )
    return out


def shape_problems(adapter_dir: Path, base_model_dir: Path, targets: str, r: int) -> list[str]:
    """checkpoint.lora_adapter_shape — 열쇠 집합 = 기반 가중치에서 대상 규칙으로 고른 층 × {A, B} · 모양 (r, d_in)·(d_out, r)."""
    check = "checkpoint.lora_adapter_shape"
    if targets not in TARGET_LEAVES:
        return [f"{check}: 대상 규칙 {targets!r} 를 모름(알려진 것: {sorted(TARGET_LEAVES)})"]
    got = adapter_keys(adapter_dir)
    want: dict[str, list[int]] = {}
    for k, shp in base_weight_shapes(base_model_dir).items():
        if k.endswith(".weight") and len(shp) == 2 and is_target(k[: -len(".weight")], targets):
            m = k[: -len(".weight")]
            want[PEFT_PREFIX + m + A_SUFFIX] = [int(r), int(shp[1])]
            want[PEFT_PREFIX + m + B_SUFFIX] = [int(shp[0]), int(r)]
    if not want:
        return [f"{check}: 기반 가중치에서 대상 규칙 {targets} 에 맞는 층이 없음"]
    probs = []
    if set(got) != set(want):
        miss, extra = sorted(set(want) - set(got)), sorted(set(got) - set(want))
        probs.append(
            f"{check}: 열쇠 집합이 기반 대상 층과 다름 — 빠짐 {len(miss)} {miss[:2]} · 남음 {len(extra)} {extra[:2]}"
        )
    bad = [k for k in sorted(set(got) & set(want)) if got[k] != want[k]]
    if bad:
        probs.append(f"{check}: 모양이 다른 열쇠 {len(bad)}개 {bad[:2]}")
    return probs


def consumer_problems(root: Path, base_root: Path, *, manifest_line: str | None) -> list[str]:
    """lora_adapter requires — checkpoint.tokenizer_line_matches · checkpoint.eos_preserved · checkpoint.lora_adapter_shape."""
    root, base_root = Path(root), Path(base_root)
    probs = []
    try:
        meta = _json(root / "checkpoint.json")
    except (OSError, ValueError) as e:
        return [f"checkpoint.tokenizer_line_matches: checkpoint.json 을 읽지 못함 — {e}"]
    try:
        audit_line = _json(root / "tokenizer-audit.json").get("line")
    except (OSError, ValueError):
        audit_line = None
    lines = {
        "checkpoint.json": meta.get("tokenizer_line"),
        "tokenizer-audit.json": audit_line,
        "manifest": manifest_line,
    }
    if len(set(lines.values())) != 1 or None in lines.values():
        probs.append(f"checkpoint.tokenizer_line_matches: 세 값이 같지 않음 {lines}")
    probs += eos_problems(root / "model", base_root / "model")
    tr = meta.get("training") if isinstance(meta.get("training"), dict) else {}
    lora = tr.get("lora") if isinstance(tr.get("lora"), dict) else {}
    try:
        probs += shape_problems(
            root / ADAPTER_DIR, base_root / "model", str(lora.get("targets")), int(lora.get("r"))
        )
    except (OSError, ValueError, TypeError) as e:
        probs.append(f"checkpoint.lora_adapter_shape: 대조하지 못함 — {type(e).__name__}: {e}")
    return probs


def _eos_list(model_dir: Path) -> list[int] | None:
    p = Path(model_dir) / "generation_config.json"
    if not p.is_file():
        return None
    v = _json(p).get("eos_token_id")
    if v is None:
        return []
    return [int(x) for x in (v if isinstance(v, list) else [v])]


def eos_problems(model_dir: Path, base_model_dir: Path) -> list[str]:
    """checkpoint.eos_preserved — 어댑터 model/generation_config.json 의 eos ⊇ 기반의 것(기반에 생성 설정이 없으면 통과)."""
    try:
        base = _eos_list(base_model_dir)
        mine = _eos_list(model_dir)
    except (OSError, ValueError, TypeError) as e:
        return [f"checkpoint.eos_preserved: generation_config.json 을 읽지 못함 — {e}"]
    if base is None:
        return []
    lost = sorted(set(base) - set(mine or []))
    return [f"checkpoint.eos_preserved: 기반의 eos {lost} 가 빠짐"] if lost else []


# ═══════════════════════════ 짝 대조(시작 전 검사 edges.*) ═══════════════════════════


#: 의미 대조에서 빼는 칸(읽은 폴더 경로 — 같은 모델이어도 늘 다름, 조율자 결정 D2-0924)
CONFIG_IGNORE = ("_name_or_path",)
#: transformers 가 없어 의미 대조를 못 했을 때 문제 글의 머리(부르는 쪽이 오류 이름을 engine_missing 으로 고름)
ENGINE_MISSING_TAG = "엔진 없음:"


def config_problems(model_dir: Path, base_model_dir: Path) -> list[str]:
    """어댑터 model/config.json 과 기반 model/config.json 이 같은 모델 구조인지 — JSON 값이 같으면 통과, 다르면 transformers 로 읽은
    설정 dict(to_dict)에서 _name_or_path 를 빼고 견줌(조율자 결정 D2-0924 — 계약 §42.2 의 「JSON 값 같음」을 의미 대조로: 같은 모델을 다른
    transformers 판이 다시 쓴 config(예: 5.19 의 per_layer_config 재기록)는 JSON 이 달라도 통과, hidden_size 같은 실제 값이 다르면 실패)."""
    try:
        a, b = _json(Path(model_dir) / "config.json"), _json(Path(base_model_dir) / "config.json")
    except (OSError, ValueError) as e:
        return [f"model/config.json 을 읽지 못함 — {e}"]
    if a == b:
        return []
    raw = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    try:
        import transformers  # noqa: PLC0415 — 엔진 이미지에서만 있는 의존(JSON 이 다를 때만 읽음)
    except ImportError:
        return [
            f"{ENGINE_MISSING_TAG} 의미 대조 불가 — 환경 없음: 지금 인터프리터({sys.executable})에 transformers 가 없어 "
            f"config 를 읽어 견주지 못함(JSON 이 다른 칸 {raw})"
        ]
    try:
        da = transformers.AutoConfig.from_pretrained(
            str(model_dir), local_files_only=True
        ).to_dict()
        db = transformers.AutoConfig.from_pretrained(
            str(base_model_dir), local_files_only=True
        ).to_dict()
    except (OSError, ValueError, KeyError) as e:
        return [f"model/config.json 을 transformers 로 읽지 못함(JSON 이 다른 칸 {raw}) — {e}"]
    for k in CONFIG_IGNORE:
        da.pop(k, None)
        db.pop(k, None)
    if da == db:
        return []
    diff = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))
    return [
        f"어댑터 model/config.json 이 기반의 것과 다른 모델 구조 — transformers 로 읽어 다른 칸 {diff}(JSON 이 다른 칸 {raw})"
    ]


def edge_failure(probs: Sequence[str], *, scope: str) -> tuple[str, str]:
    """edges.adapter_base 문제 목록 → (오류 이름, 문구). 입력이 어긋난 문제가 하나라도 있으면 input_invalid(환경을 갖춰도 안 풀림),
    의미 대조를 못 한 것뿐이면 engine_missing(환경 오류 — 입력 잘못이 아님). transformers 는 지금 인터프리터에서만 찾는다 —
    소스 트리 상대 경로로 다른 환경을 찾지 않음(spine 이 이 명령을 어느 이미지 인터프리터로 띄울지 정함 — pmodel.toml [images])."""
    bad = [x for x in probs if not x.startswith(ENGINE_MISSING_TAG)]
    if bad:
        tail = f" — {scope}(다른 기반에 얹기는 이 판 밖 — sft.md §42.28 ⑤)"
        return "input_invalid", "; ".join(bad) + tail
    tail = " — transformers 가 있는 엔진 이미지 인터프리터(infer-vllm·train-hf)로 같은 명령을 다시 돌립니다"
    return "engine_missing", "; ".join(x[len(ENGINE_MISSING_TAG) :].strip() for x in probs) + tail


def edge_problems(root: Path, base_cid: str, base_root: Path) -> list[str]:
    """edges.adapter_base — 어댑터 init.from_content_id = 기반 content_id = adapter_config base_model_name_or_path(문자 그대로) ·
    어댑터 model/config.json 과 기반 model/config.json 이 같은 구조(config_problems — 의미 대조, D2-0924)."""
    root, base_root = Path(root), Path(base_root)
    probs = []
    try:
        meta = _json(root / "checkpoint.json")
        cfg = _json(root / ADAPTER_DIR / ADAPTER_CONFIG)
    except (OSError, ValueError) as e:
        return [f"어댑터 checkpoint.json·adapter_config.json 을 읽지 못함 — {e}"]
    init = meta.get("init") if isinstance(meta.get("init"), dict) else {}
    ids = {
        "checkpoint.json init.from_content_id": init.get("from_content_id"),
        "adapter_config.json base_model_name_or_path": cfg.get("base_model_name_or_path"),
        "model_base content_id": base_cid,
    }
    if len(set(ids.values())) != 1:
        probs.append(f"어댑터의 기반 지목이 model_base 와 다름 {ids}")
    return probs + config_problems(root / "model", base_root / "model")


def check_same_problems(
    doc: Mapping[str, Any],
    *,
    pins: Mapping[str, str] | None,
    arch: Any,
    model_type: Any,
    r: int,
    targets: str,
) -> list[str]:
    """edges.adapter_check_same — 받은 점검의 pass = true · engine_versions = 지금 이미지 고정 판 · arch·model_type = 기반 · r·targets = 어댑터."""
    probs = []
    if doc.get("pass") is not True:
        probs.append(
            f"점검 결과 pass = {doc.get('pass')!r}(승인된 점검만 받음 — reasons {list(doc.get('reasons') or [])[:3]})"
        )
    have = {str(k): str(v).split("+", 1)[0] for k, v in (doc.get("engine_versions") or {}).items()}
    want = None if pins is None else {str(k): str(v).split("+", 1)[0] for k, v in pins.items()}
    if want is None:
        probs.append("이미지 고정 판(잠금 파일)을 읽지 못해 엔진 판을 대조하지 못함")
    elif have != want:
        probs.append(f"엔진 판 {have} ≠ 지금 이미지 고정 판 {want}")
    for k, v in (("arch", arch), ("model_type", model_type), ("r", r), ("targets", targets)):
        if doc.get(k) != v:
            probs.append(f"{k} = {doc.get(k)!r} ≠ 지금 입력의 {v!r}")
    return probs


# ═══════════════════════════ 엔진 ═══════════════════════════


def engine_ranks() -> tuple[list[int] | None, str]:
    """vLLM 이 받는 max_lora_rank 목록 — 설치된 vllm 소스(config/lora.py 의 MaxLoRARanks = Literal[…])를 ast 로 읽음(엔진 import 없음).
    → (목록 | None, 출처 글)."""
    spec = importlib.util.find_spec("vllm")
    if spec is None or not spec.submodule_search_locations:
        return None, "vllm 이 설치되지 않음"
    src = Path(next(iter(spec.submodule_search_locations))).joinpath(*VLLM_RANKS_FILE)
    try:
        tree = ast.parse(src.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as e:
        return None, f"vllm/{'/'.join(VLLM_RANKS_FILE)} 를 읽지 못함 — {e}"
    for node in tree.body:
        tgt = node.targets[0] if isinstance(node, ast.Assign) and node.targets else None
        if (
            isinstance(tgt, ast.Name)
            and tgt.id == VLLM_RANKS_NAME
            and isinstance(node.value, ast.Subscript)
        ):
            sl = node.value.slice
            elts = sl.elts if isinstance(sl, ast.Tuple) else [sl]
            vals = [
                e.value for e in elts if isinstance(e, ast.Constant) and isinstance(e.value, int)
            ]
            if vals:
                return sorted(vals), f"vllm/{'/'.join(VLLM_RANKS_FILE)} {VLLM_RANKS_NAME}"
    return None, f"vllm/{'/'.join(VLLM_RANKS_FILE)} 에 {VLLM_RANKS_NAME} 가 없음"


def fit_rank(r: int, ranks: Sequence[int]) -> int | None:
    """max_lora_rank = r 이상 가장 작은 허용값(없으면 None)."""
    ok = [x for x in sorted(ranks) if x >= r]
    return ok[0] if ok else None


def write_lora_view(adapter_dir: Path, dest: Path, scale: float) -> Path:
    """임시 보기 폴더 dest — adapter_config.json 사본의 lora_alpha = alpha × α, safetensors 는 링크(산출 바이트 불변)."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=False)
    cfg = _json(Path(adapter_dir) / ADAPTER_CONFIG)
    cfg["lora_alpha"] = float(cfg["lora_alpha"]) * float(scale)
    (dest / ADAPTER_CONFIG).write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    os.symlink(os.path.abspath(Path(adapter_dir) / ADAPTER_WEIGHTS), dest / ADAPTER_WEIGHTS)
    return dest


def overlay_model_dir(weights_dir: Path, config_dir: Path, dest: Path) -> Path:
    """기반 가중치 + 어댑터 산출의 config.json·generation_config.json 을 모은 model 폴더(심볼릭 링크) — vLLM 보기 폴더의 model 쪽."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=False)
    own = {"config.json", "generation_config.json"}
    for p in sorted(Path(weights_dir).iterdir()):
        if p.name.startswith(".") or p.name in own:
            continue
        os.symlink(os.path.abspath(p), dest / p.name)
    for n in sorted(own):
        if (Path(config_dir) / n).is_file():
            os.symlink(os.path.abspath(Path(config_dir) / n), dest / n)
    return dest


def attach_hooks(
    model: Any, adapter_dir: Path, scale: float, handles: list[Any] | None = None
) -> list[str]:
    """hf 모델의 대상 선형마다 순전파 훅 out + (B (A x)) · α · alpha ÷ r(A·B = 파일 값을 모델 자료형으로) — 훅 단 모듈 이름(이름순).
    pmodel_train.lora._hook 과 같은 셈(입력을 A 자료형으로 맞춰 셈하고 결과는 out 자료형으로). 어댑터 모듈을 모델에서 못 찾으면 그 이름은 빠짐 —
    부르는 쪽이 수를 어댑터 모듈 수와 견줌(engine_adapter_partial). handles 를 주면 훅 손잡이를 모음(다른 배율로 다시 달 때 떼려고)."""
    import torch  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)
    from safetensors.torch import load_file  # noqa: PLC0415

    cfg = _json(Path(adapter_dir) / ADAPTER_CONFIG)
    s = effective_scale(scale, float(cfg["lora_alpha"]), int(cfg["r"]))
    sd = load_file(str(Path(adapter_dir) / ADAPTER_WEIGHTS))
    names = dict(model.named_modules())
    done = []
    for m in modules_of(sd):
        lin = names.get(m)
        if lin is None or not isinstance(lin, torch.nn.Linear):
            continue
        dev, dt = lin.weight.device, lin.weight.dtype
        a = sd[PEFT_PREFIX + m + A_SUFFIX].to(dev, dt)
        b = sd[PEFT_PREFIX + m + B_SUFFIX].to(dev, dt)
        h = lin.register_forward_hook(_hook(a, b, s))
        if handles is not None:
            handles.append(h)
        done.append(m)
    return done


def _hook(a: Any, b: Any, s: float) -> Any:
    def hook(mod: Any, args: tuple[Any, ...], out: Any) -> Any:
        x = args[0]
        d = (x.to(a.dtype) @ a.t()) @ b.t() * s
        return out + d.to(out.dtype)

    return hook


def bundle_record(
    *,
    content_id: str,
    base_content_id: str,
    scale: float,
    alpha: float,
    r: int,
    check_content_id: str,
    engine: Mapping[str, Any],
) -> dict[str, Any]:
    """bundle.json `adapter` · measure `eval.adapter`(같은 값 — eval.md §42.4)."""
    return {
        "content_id": content_id,
        "base_content_id": base_content_id,
        "scale": float(scale),
        "alpha": float(alpha),
        "r": int(r),
        "effective_scale": effective_scale(scale, alpha, r),
        "merged": False,
        "check_content_id": check_content_id,
        "engine": dict(engine),
    }
