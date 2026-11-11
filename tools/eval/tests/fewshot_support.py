# SPDX-License-Identifier: Apache-2.0
"""eval few-shot(eval.md §16) 시험 재료 — 가짜 엔진 전 경로 실행기와 닫힌 책 산출 지문(golden).

닫힌 책 불변 시험의 기준값은 **이 판 전 코드(HEAD 51740c1)** 로 같은 입력을 돌려 잰 것이다(`closed_digest`) — 이 파일은 few-shot 모듈을 import 하지 않아 옛 코드에서도 돈다.
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "cpt" / "tests"))
sys.path.insert(0, str(HERE.parents[1] / "ckpt" / "tests"))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as KF  # noqa: E402
import cpt_fx as FX  # noqa: E402
from pmodel_eval._vendor import manifest as M  # noqa: E402, N812

LINE = "sha256:" + "ab" * 32


def make_ckpt(out: Path, *, max_pos: int = 128, name: str = "fake-init", meta_extra=None) -> Path:
    """바이트 토크나이저 가짜 체크포인트 — 모델 최대 길이(max_position_embeddings)를 고를 수 있음(few-shot 프롬프트가 길어서)."""
    if max_pos == 128 and meta_extra is None:
        return FX.make_fake_checkpoint(out, line=LINE, name=name)

    def write(p: Path) -> None:
        (p / "model").mkdir()
        (p / "model" / "config.json").write_text(
            json.dumps(
                {
                    "architectures": ["Qwen3ForCausalLM"],
                    "model_type": "qwen3",
                    "vocab_size": 258,
                    "hidden_size": 32,
                    "num_hidden_layers": 1,
                    "max_position_embeddings": max_pos,
                }
            )
        )
        hdr = json.dumps({"__metadata__": {"format": "pt"}}).encode()
        (p / "model" / "model.safetensors").write_bytes(struct.pack("<Q", len(hdr)) + hdr)
        (p / "tokenizer").mkdir()
        (p / "tokenizer" / "tokenizer.json").write_text(
            json.dumps(FX.tokenizer_json(), ensure_ascii=False)
        )
        (p / "tokenizer" / "tokenizer_config.json").write_text(
            json.dumps({"eos_token": "<|im_end|>"})
        )
        ids = list("경찰 x".encode())
        h = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
        audit = {"line": LINE, "doc_sep_id": 257, "probes": [{"text": "경찰 x", "ids_sha256": h}]}
        (p / "tokenizer-audit.json").write_text(json.dumps(audit, ensure_ascii=False))
        (p / "checkpoint.json").write_text(
            json.dumps(
                {
                    "format": "hf",
                    "arch": "qwen3",
                    "model_family": "tiny-test",
                    "params": 140_000,
                    "dtype": "bf16",
                    "init": {"mode": "random", "seed": 0},
                    "tokenizer_line": LINE,
                    "step": 0,
                    "tokens_seen": 0,
                    **(meta_extra or {}),
                }
            )
        )

    return FX.commit(
        out,
        tool="ckpt",
        name=name,
        type_="checkpoint_hf",
        params={"fx": True, "max_pos": max_pos, "meta": meta_extra or {}},
        write=write,
        parents=[],
        tokenizer_line=LINE,
        command="import",
    )


def eval_params(out: Path, suite: Path, model: Path, **extra: Any) -> dict[str, Any]:
    p: dict[str, Any] = {
        "suite": FX.ref(out, suite),
        "model": FX.ref(out, model),
        "position": "balanced_cyclic",
        "bootstrap_n": 200,
    }
    for k, v in extra.items():
        p[k] = FX.ref(out, v) if k == "shots" else v
    return p


def run_eval(tmp: Path, out: Path, params: dict, tag: str, env: dict | None = None):
    """workspace 인터프리터 + PMODEL_EVAL_ENGINE=fake 로 cli 전 경로 → (CompletedProcess, 산출물 폴더 | None)."""
    b = {
        "bundle_version": 1,
        "origin": {},
        "recipe": None,
        "outputs": {"results": f"res-{tag}"},
        "params": params,
    }
    r = KF.run_tool(
        "eval",
        "evaluate",
        b,
        out,
        tmp / "runs" / tag,
        python=Path(sys.executable),
        env={"PMODEL_EVAL_ENGINE": "fake", **(env or {})},
    )
    art = None
    if r.returncode == 0:
        art = out / KF.status(tmp / "runs" / tag, sample=params.get("limit") is not None)["results"]
    return r, art


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def closed_digest(tmp: Path, tier: str, *, items=None, tag: str = "") -> dict[str, Any]:
    """닫힌 책 한 번(가짜 엔진) → 산출 지문: results.jsonl 해시 · bundle.json(derivation_key 만 빼고) 해시 ·
    resolved params 본문 키 목록·해시 · params_hash · parents 역할."""
    out = tmp / f"o-{tier}-{tag}"
    suite = FX.make_suite(out, tier=tier, items=items)
    init = make_ckpt(out)
    r, art = run_eval(tmp, out, eval_params(out, suite, init), f"c-{tier}-{tag}")
    assert r.returncode == 0, r.stderr + r.stdout
    bundle = json.loads((art / "bundle.json").read_text())
    bundle.pop("derivation_key")
    body = M.read_resolved_config(art / M.RESOLVED_CONFIG_NAME)["body"]["params"]
    man = json.loads((art / "manifest.json").read_text())
    return {
        "results_sha": sha((art / "results.jsonl").read_bytes()),
        "bundle_sha": sha(json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode()),
        "params_hash": man["params_hash"],
        "params_keys": sorted(body),
        "parents_roles": [x["role"] for x in man["parents"]],
    }
