# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201, PLC0415 — 명령 줄 출력, tokenizers 는 train-hf 환경에만 있음
"""시험용 작은 토크나이저 fixture 생성기(ckpt CK-01 — 「시험용 작은 tokenizer.json, 원천 발췌 없음」).

합성 상류(make_upstream.py — 지어낸 문장)의 본문으로 바이트 수준 BPE(어휘 1,024)를 학습해 tiny-tokenizer/ 에 씁니다.
출력(tokenizer.json·tokenizer_config.json·special_tokens_map.json·LICENSE)은 함께 커밋하는 기대 출력이고, 시험은 이 바이트를
HF 캐시 꼴 임시 디렉터리(models--vslice--tiny-tokenizer/snapshots/<revision>/)에 놓아 ckpt 가 오프라인으로 찾게 합니다.

    envs/train-hf/bin/python -I tests/vslice/fixtures/make_tokenizer.py [--check]   # --check = 다시 만들어 커밋본과 바이트 대조
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "tiny-tokenizer"
VOCAB = 1024
SPECIALS = ["<|endoftext|>", "<|pad|>"]
REVISION = "0123456789abcdef0123456789abcdef01234567"  # 가짜 HF 캐시의 refs/main 값(시험이 씀)
REPO = "vslice/tiny-tokenizer"
LICENSE = "Apache License 2.0 — 시험용 합성 토크나이저(tests/vslice/fixtures/make_tokenizer.py 가 만든 것)\n"


def corpus() -> list[str]:
    """합성 상류의 본문 — make_upstream 은 workspace 환경(zstandard·pmodel_core)에서만 import 되므로 그 인터프리터로 뽑음."""
    import subprocess

    py = HERE.parents[2] / ".venv" / "bin" / "python"
    code = (
        "import json,sys; sys.path.insert(0, sys.argv[1]); import make_upstream as mu; "
        "print(json.dumps([d.text for s in mu.SOURCES for d in mu.documents(s)], ensure_ascii=False))"
    )
    texts = json.loads(
        subprocess.run(
            [str(py), "-I", "-c", code, str(HERE.parent)],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    )
    texts += ["가나다 漢字，전각。😀 English 123", "질문: 다음 중 옳은 것은?\nA. 하나\nB. 둘\n답:"]
    return texts


def build() -> dict[str, bytes]:
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

    tok = Tokenizer(models.BPE())
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel()
    tr = trainers.BpeTrainer(
        vocab_size=VOCAB,
        special_tokens=SPECIALS,
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        show_progress=False,
    )
    tok.train_from_iterator(corpus(), trainer=tr)
    cfg = {
        "tokenizer_class": "PreTrainedTokenizerFast",
        "eos_token": "<|endoftext|>",
        "pad_token": "<|pad|>",
        "model_max_length": 512,
        "clean_up_tokenization_spaces": False,
    }
    st = {"eos_token": "<|endoftext|>", "pad_token": "<|pad|>"}
    return {
        "tokenizer.json": (tok.to_str(pretty=False) + "\n").encode("utf-8"),
        "tokenizer_config.json": (
            json.dumps(cfg, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8"),
        "special_tokens_map.json": (json.dumps(st, indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        ),
        "LICENSE": LICENSE.encode("utf-8"),
    }


def main() -> int:
    files = build()
    if "--check" in sys.argv:
        bad = [
            n for n, b in files.items() if not (OUT / n).is_file() or (OUT / n).read_bytes() != b
        ]
        print("다름: " + ", ".join(bad) if bad else "같음")
        return 1 if bad else 0
    OUT.mkdir(exist_ok=True)
    for n, b in files.items():
        (OUT / n).write_bytes(b)
        print(OUT / n, len(b))
    return 0


if __name__ == "__main__":
    sys.exit(main())
