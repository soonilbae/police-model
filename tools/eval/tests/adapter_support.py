# SPDX-License-Identifier: Apache-2.0
"""비병합 채점(eval.md §42 — T3) 시험 재료 — 합성 기반·어댑터·병합 산출(실제 가중치·기출 글 없음).

- 기반 checkpoint_hf: 층 하나의 대상 선형 일곱(q·k·v·o·gate·up·down)의 safetensors 머리 + 0 바이트 값(엔진 없이 모양만 읽음)
- lora_adapter: PEFT 꼴 adapter/(A: r × in, B: out × r) + 기반과 같은 model/config.json + 토크나이저·채팅 틀(지시 모델 꼴)
- checkpoint_native(병합 산출): 기반 가중치 꼴 + 같은 adapter/ (adaptercheck 의 입력)
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_support as GS  # noqa: E402

FX, KF, LINE = GS.FX, GS.KF, GS.LINE
R, ALPHA = 4, 8.0
HID, FF = 8, 16
#: 대상 선형 → (out, in)
LIN = {
    "self_attn.q_proj": (HID, HID),
    "self_attn.k_proj": (HID, HID),
    "self_attn.v_proj": (HID, HID),
    "self_attn.o_proj": (HID, HID),
    "mlp.gate_proj": (FF, HID),
    "mlp.up_proj": (FF, HID),
    "mlp.down_proj": (HID, FF),
}
CONFIG = {
    "architectures": ["Qwen3ForCausalLM"],
    "model_type": "qwen3",
    "vocab_size": 258,
    "hidden_size": HID,
    "num_hidden_layers": 1,
    "max_position_embeddings": 4096,
}
TARGETS_RE = (
    r"(?!.*(?:^|\.)(?:vision|visual|audio)[^.]*\.).*(?:^|\.)layers\.\d+\.(?:self_attn|mlp)\."
    r"(?:q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"
)


def safetensors_bytes(shapes: dict[str, list[int]], dtype: str = "BF16") -> bytes:
    head: dict[str, Any] = {"__metadata__": {"format": "pt"}}
    off = 0
    for k in sorted(shapes):
        n = 2
        for d in shapes[k]:
            n *= d
        head[k] = {"dtype": dtype, "shape": shapes[k], "data_offsets": [off, off + n]}
        off += n
    h = json.dumps(head).encode()
    return struct.pack("<Q", len(h)) + h + b"\0" * off


def base_shapes() -> dict[str, list[int]]:
    s = {f"model.layers.0.{k}.weight": [o, i] for k, (o, i) in LIN.items()}
    s["model.embed_tokens.weight"] = [258, HID]
    return s


def adapter_shapes(drop: str | None = None) -> dict[str, list[int]]:
    s = {}
    for k, (o, i) in LIN.items():
        if k == drop:
            continue
        m = f"base_model.model.model.layers.0.{k}"
        s[m + ".lora_A.weight"] = [R, i]
        s[m + ".lora_B.weight"] = [o, R]
    return s


def _tokenizer(p: Path) -> None:
    (p / "tokenizer").mkdir()
    (p / "tokenizer" / "tokenizer.json").write_text(
        json.dumps(FX.tokenizer_json(), ensure_ascii=False)
    )
    (p / "tokenizer" / "tokenizer_config.json").write_text(
        json.dumps({"eos_token": "<|im_end|>", "chat_template": GS.TEMPLATE}, ensure_ascii=False)
    )
    ids = list("경찰 x".encode())
    h = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
    audit = {"line": LINE, "doc_sep_id": 257, "probes": [{"text": "경찰 x", "ids_sha256": h}]}
    (p / "tokenizer-audit.json").write_text(json.dumps(audit, ensure_ascii=False))


def _meta(extra: dict[str, Any]) -> dict[str, Any]:
    return {
        "arch": "qwen3",
        "model_family": "tiny-test",
        "dtype": "bf16",
        "tokenizer_line": LINE,
        "step": 0,
        "tokens_seen": 0,
        "bos": {"add_bos_token": False, "conflict": False, "prefix_ids": []},
        "declaration": GS.DECL_OFF_KWARG,
        **extra,
    }


def make_base(out: Path, *, name: str = "base") -> Path:
    def write(p: Path) -> None:
        (p / "model").mkdir()
        (p / "model" / "config.json").write_text(json.dumps(CONFIG))
        (p / "model" / "model.safetensors").write_bytes(safetensors_bytes(base_shapes()))
        _tokenizer(p)
        meta = _meta({"format": "hf", "params": 140_000,
                      "init": {"mode": "pretrained", "repo": "fx/instruct", "revision": "0" * 40}})  # fmt: skip
        (p / "checkpoint.json").write_text(json.dumps(meta, ensure_ascii=False))

    return FX.commit(out, tool="ckpt", name=name, type_="checkpoint_hf", params={"fx": "base"},
                     write=write, parents=[], tokenizer_line=LINE, command="import")  # fmt: skip


def cid(art: Path) -> str:
    return json.loads((art / "manifest.json").read_text())["content_id"]


def _adapter_dir(p: Path, base_cid: str, *, drop: str | None = None, alpha: float = ALPHA) -> str:
    (p / "adapter").mkdir()
    cfg = {"base_model_name_or_path": base_cid, "bias": "none", "lora_alpha": alpha, "lora_dropout": 0.0,
           "peft_type": "LORA", "r": R, "target_modules": TARGETS_RE, "task_type": "CAUSAL_LM",
           "use_dora": False, "use_rslora": False}  # fmt: skip
    (p / "adapter" / "adapter_config.json").write_text(json.dumps(cfg, indent=2))
    w = safetensors_bytes(adapter_shapes(drop))
    (p / "adapter" / "adapter_model.safetensors").write_bytes(w)
    return hashlib.sha256(w).hexdigest()


def _training(sha: str, alpha: float = ALPHA) -> dict[str, Any]:
    return {"kind": "sft", "method": "lora", "adapter_sha256": sha, "scale": alpha / R,
            "lora": {"r": R, "alpha": alpha, "targets": "all_linear", "dropout": 0.0}}  # fmt: skip


def make_adapter(
    out: Path,
    base: Path,
    *,
    name: str = "adapter",
    drop: str | None = None,
    config: dict | None = None,
) -> Path:
    bcid = cid(base)

    def write(p: Path) -> None:
        sha = _adapter_dir(p, bcid, drop=drop)
        (p / "model").mkdir()
        (p / "model" / "config.json").write_text(json.dumps(config or CONFIG))
        _tokenizer(p)
        meta = _meta({"format": "peft_lora", "init": {"mode": "continued", "from_content_id": bcid},
                      "training": _training(sha)})  # fmt: skip
        (p / "checkpoint.json").write_text(json.dumps(meta, ensure_ascii=False))

    return FX.commit(out, tool="sft", name=name, type_="lora_adapter", params={"fx": name, "drop": drop},
                     write=write, parents=[], tokenizer_line=LINE,
                     command="export-adapter")  # fmt: skip


def make_native(out: Path, base: Path, *, name: str = "merged") -> Path:
    bcid = cid(base)

    def write(p: Path) -> None:
        sha = _adapter_dir(p, bcid)
        (p / "model").mkdir()
        (p / "model" / "config.json").write_text(json.dumps(CONFIG))
        (p / "model" / "model.safetensors").write_bytes(safetensors_bytes(base_shapes()))
        _tokenizer(p)
        meta = _meta({"format": "hf", "params": 140_000, "init": {"mode": "continued", "from_content_id": bcid},
                      "training": _training(sha)})  # fmt: skip
        (p / "checkpoint.json").write_text(json.dumps(meta, ensure_ascii=False))

    return FX.commit(out, tool="sft", name=name, type_="checkpoint_native", params={"fx": name},
                     write=write, parents=[], tokenizer_line=LINE,
                     command="train")  # fmt: skip


def run_tool(tmp: Path, out: Path, cmd: str, params: dict, tag: str, role: str, env: dict | None = None,
             precheck_only: bool = False):  # fmt: skip
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {role: f"{role.replace('_', '-')}-{tag}"},
        "params": params,
    }
    r = KF.run_tool("eval", cmd, b, out, tmp / "runs" / tag, python=Path(sys.executable),
                    env={"PMODEL_EVAL_ENGINE": "fake", **(env or {})},
                    extra=["--precheck-only"] if precheck_only else None)  # fmt: skip
    st = tmp / "runs" / tag / "status.json"
    status = json.loads(st.read_text()) if st.is_file() else None
    art = out / status[role] if status and status.get(role) else None
    return r, art, status


def check_params(out: Path, suite: Path, native: Path, base: Path) -> dict[str, Any]:
    return {
        "suite": FX.ref(out, suite),
        "model_native": FX.ref(out, native),
        "model_base": FX.ref(out, base),
        "engine": "vllm",  # adaptercheck 는 vllm 만 — spine 이 이 값으로 infer-vllm 이미지를 고름(감사 D2-0930 TA1)
    }


def eval_params(
    out: Path, suite: Path, base: Path, adapter: Path, check: Path, **extra: Any
) -> dict[str, Any]:
    return {"suite": FX.ref(out, suite), "model_base": FX.ref(out, base), "adapter": FX.ref(out, adapter),
            "adapter_check": FX.ref(out, check), "position": "balanced_cyclic", "bootstrap_n": 200, **extra}  # fmt: skip


VOLATILE = ("eval.wall_seconds", "eval.peak_rss_mb")


def gen_digest(tmp: Path) -> dict[str, Any]:
    """생성 채점(가짜 vLLM 자리) 한 묶음 산출 지문 — results·bundle(derivation_key 뺌)·measures(시간·메모리 뺌) 해시, params_hash·본문 키·parents 역할.
    골든 값은 이 회차 전 코드(HEAD 674afb8 의 보관 사본)에서 같은 몸통의 함수로 잼."""
    out = tmp / "o-gen"
    suite = FX.make_suite(out, items=GS.gen_items(16), name="suite")
    model = GS.make_model(out)
    r, art = GS.run_eval(tmp, out, GS.gen_params(out, suite, model), "gold-gen")
    assert r.returncode == 0, r.stderr
    bundle = json.loads((art / "bundle.json").read_text())
    bundle.pop("derivation_key")
    meas = json.loads((art / "measures.json").read_text())
    for k in VOLATILE:
        meas.pop(k)
    body = GS.M.read_resolved_config(art / GS.M.RESOLVED_CONFIG_NAME)["body"]["params"]
    man = json.loads((art / "manifest.json").read_text())

    def sha(b: bytes) -> str:
        return hashlib.sha256(b).hexdigest()

    return {
        "results_sha": sha((art / "results.jsonl").read_bytes()),
        "bundle_sha": sha(json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode()),
        "measures_sha": sha(json.dumps(meas, sort_keys=True, ensure_ascii=False).encode()),
        "params_hash": man["params_hash"],
        "params_keys": sorted(body),
        "parents_roles": [x["role"] for x in man["parents"]],
    }
