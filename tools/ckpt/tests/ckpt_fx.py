# SPDX-License-Identifier: Apache-2.0
"""ckpt·cpt·eval 단위 시험 공용 fixture — 시험용 작은 토크나이저(바이트 BPE, 병합 없음)와 HF 캐시 꼴 디렉터리, 도구 하위 프로세스.

원천 발췌 없음. 토크나이저는 바이트 256개 + 특수 토큰 둘(`<|endoftext|>` 256, `<|im_end|>` 257 = eos) — 어휘 258.
train-hf 환경 인터프리터는 env `PMODEL_TRAIN_HF_PYTHON` 또는 저장소의 `envs/train-hf/bin/python`.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
TRAIN_PY = Path(
    os.environ.get("PMODEL_TRAIN_HF_PYTHON") or ROOT / "envs" / "train-hf" / "bin" / "python"
)
TEST_REPO = "pmodel-test/tiny-bytes"
TEST_REVISION = "0123456789abcdef0123456789abcdef01234567"
TINY_DIMS = {
    "hidden": 32,
    "layers": 1,
    "heads": 4,
    "kv_heads": 2,
    "intermediate": 64,
    "max_seq": 128,
}


def _bytes_to_unicode() -> dict[int, str]:
    bs = (
        list(range(ord("!"), ord("~") + 1))
        + list(range(ord("¡"), ord("¬") + 1))
        + list(range(ord("®"), ord("ÿ") + 1))
    )
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {b: chr(c) for b, c in zip(bs, cs, strict=True)}


def tokenizer_json() -> dict[str, Any]:
    vocab = {ch: b for b, ch in sorted(_bytes_to_unicode().items())}
    added = [
        {
            "id": 256,
            "content": "<|endoftext|>",
            "single_word": False,
            "lstrip": False,
            "rstrip": False,
            "normalized": False,
            "special": True,
        },
        {
            "id": 257,
            "content": "<|im_end|>",
            "single_word": False,
            "lstrip": False,
            "rstrip": False,
            "normalized": False,
            "special": True,
        },
    ]
    return {
        "version": "1.0",
        "truncation": None,
        "padding": None,
        "added_tokens": added,
        "normalizer": None,
        "pre_tokenizer": {
            "type": "ByteLevel",
            "add_prefix_space": False,
            "trim_offsets": True,
            "use_regex": False,
        },
        "post_processor": None,
        "decoder": {
            "type": "ByteLevel",
            "add_prefix_space": False,
            "trim_offsets": True,
            "use_regex": False,
        },
        "model": {
            "type": "BPE",
            "dropout": None,
            "unk_token": None,
            "continuing_subword_prefix": None,
            "end_of_word_suffix": None,
            "fuse_unk": False,
            "byte_fallback": False,
            "ignore_merges": False,
            "vocab": vocab,
            "merges": [],
        },
    }


def make_fake_hf_cache(
    cache: Path, *, revision: str = TEST_REVISION, with_license: bool = True
) -> Path:
    """`<cache>/models--pmodel-test--tiny-bytes/snapshots/<rev>/` 에 토크나이저 파일 — HF_HUB_CACHE 로 가리킴."""
    base = cache / ("models--" + TEST_REPO.replace("/", "--"))
    snap = base / "snapshots" / revision
    snap.mkdir(parents=True, exist_ok=True)
    (base / "refs").mkdir(exist_ok=True)
    (base / "refs" / "main").write_text(revision, encoding="utf-8")
    (snap / "tokenizer.json").write_text(
        json.dumps(tokenizer_json(), ensure_ascii=False), encoding="utf-8"
    )
    (snap / "tokenizer_config.json").write_text(
        json.dumps(
            {"eos_token": "<|im_end|>", "pad_token": "<|endoftext|>", "add_bos_token": False}
        ),
        encoding="utf-8",
    )
    if with_license:
        (snap / "LICENSE").write_text(
            "Apache License, Version 2.0 — 시험용 고지 파일(원문 아님)\n", encoding="utf-8"
        )
    return cache


def ckpt_bundle(
    *,
    revision: str | None = TEST_REVISION,
    kind: str = "random_init",
    seed: int = 0,
    dims: dict[str, int] | None = None,
    names: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "bundle_version": 1,
        "params": {
            "model": {
                "repo": None,
                "revision": None,
                "kind": kind,
                "params_b": None,
                "family": "tiny-test",
                "instruct_pair": None,
                "arch": "qwen3",
                "dims": dims or TINY_DIMS,
                "init_seed": seed,
                "tokenizer": {
                    "repo": TEST_REPO,
                    "revision": revision,
                    "doc_sep_token": "<|endoftext|>",
                },
            }
        },
        "origin": {},
        "recipe": None,
        "outputs": names or {"tokenizer": "tiny-tok", "checkpoint": "tiny-init"},
    }


def run_tool(
    tool: str,
    command: str,
    bundle: dict[str, Any],
    out: Path,
    run_dir: Path,
    *,
    env: dict[str, str] | None = None,
    python: Path | None = None,
    extra: list[str] | None = None,
    timeout: int = 900,
) -> subprocess.CompletedProcess:
    """도구 하나를 하위 프로세스로(spine 실행 규약 protocol 1 꼴). params 파일은 run_dir 옆에 씀."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pfile = run_dir.parent / f"{run_dir.name}.params.json"
    pfile.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    e.update(
        {
            "PYTHONPATH": str(ROOT / "tools" / tool / "src"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_PROGRESS_BARS": "1",
        }
    )
    e.update(env or {})
    argv = [
        str(python or TRAIN_PY),
        "-m",
        f"pmodel_{tool}",
        command,
        "--params",
        str(pfile),
        "--out",
        str(out),
        "--run-dir",
        str(run_dir),
        *(extra or []),
    ]
    return subprocess.run(
        argv,
        cwd=str(out.parent),
        env=e,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def status(run_dir: Path, *, sample: bool = False) -> dict[str, Any]:
    return json.loads(
        (run_dir / ("status.sample.json" if sample else "status.json")).read_text(encoding="utf-8")
    )
