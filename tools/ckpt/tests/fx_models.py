# SPDX-License-Identifier: Apache-2.0
"""시험용 「원격 저장소」 둘을 만든다(train-hf 인터프리터에서 스크립트로 실행 — 시험 준비 한 번).

    python fx_models.py <출력 디렉터리>

- `pmodel-test/tiny-qwen`(텍스트 전용 qwen3, 묶인 임베딩) · `pmodel-test/tiny-vl`(가짜 이미지-텍스트 — fx_vl.py, 묶이지 않은 출력층)
- 가중치는 **난수가 아니라** FORWARD_PROBES_V1 을 CPU·고정 시드·고정 걸음으로 외우게 학습한 것 — 정상 적재면 기준 손실 비율이 낮다(난수 fixture 는 정상 경우도 실패하므로).
- 결과 `<출력>/remote/<repo>/<revision>/…`(HF 스냅숏 꼴 파일들), `<출력>/info.json`(외운 정도). 원천 발췌·시험 문항 없음.
"""

# ruff: noqa: T201 — 스크립트의 결과 출력
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ckpt_fx as FX  # noqa: E402
import fx_vl  # noqa: E402
import torch  # noqa: E402
from pmodel_ckpt import probes  # noqa: E402
from tokenizers import Tokenizer  # noqa: E402
from transformers import Qwen3Config, Qwen3ForCausalLM  # noqa: E402

REPOS = {
    "pmodel-test/tiny-qwen": "a" * 40,
    "pmodel-test/tiny-vl": "b" * 40,
    "pmodel-test/tiny-vl-random": "c"
    * 40,  # 같은 구조·키인데 가중치가 난수(음성 대조 — 오류 없이 난수 적재를 흉내)
}
VOCAB_ROWS = 264  # 토크나이저 어휘(258)보다 큰 임베딩 행 수 — 실제 모델의 패딩된 어휘처럼
CHAT_TEMPLATE = (
    "{% for m in messages %}<|im_start|>{{ m['role'] }}\n{{ m['content'] }}<|im_end|>\n{% endfor %}"
)


def cfg(tie: bool) -> Qwen3Config:
    return Qwen3Config(
        vocab_size=VOCAB_ROWS,
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        head_dim=16,
        max_position_embeddings=512,
        tie_word_embeddings=tie,
    )


def sequences(tok_path: Path) -> list[list[int]]:
    tok = Tokenizer.from_file(str(tok_path))
    prefix = list(tok.encode("", add_special_tokens=True).ids)
    return [
        prefix + list(tok.encode(t, add_special_tokens=False).ids) for t in probes.FORWARD_PROBES_V1
    ]


def memorize(model: Qwen3ForCausalLM, seqs: list[list[int]], steps: int = 300) -> float:
    torch.manual_seed(0)
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=5e-3)
    for _ in range(steps):
        opt.zero_grad()
        loss = 0.0
        for s in seqs:
            x = torch.tensor([s])
            logits = model(input_ids=x).logits[0, :-1]
            loss = loss + torch.nn.functional.cross_entropy(logits, x[0, 1:])
        (loss / len(seqs)).backward()
        opt.step()
    model.eval()
    with torch.no_grad():
        nll = [
            torch.nn.functional.cross_entropy(
                model(input_ids=torch.tensor([s])).logits[0, :-1], torch.tensor(s[1:])
            ).item()
            for s in seqs
        ]
    return sum(nll) / len(nll) / math.log(VOCAB_ROWS)


def write_common(snap: Path) -> None:
    snap.mkdir(parents=True, exist_ok=True)
    (snap / "tokenizer.json").write_text(
        json.dumps(FX.tokenizer_json(), ensure_ascii=False), encoding="utf-8"
    )
    (snap / "tokenizer_config.json").write_text(
        json.dumps(
            {
                "eos_token": "<|im_end|>",
                "pad_token": "<|endoftext|>",
                "add_bos_token": False,
                "chat_template": CHAT_TEMPLATE,
            }
        ),
        encoding="utf-8",
    )
    (snap / "LICENSE").write_text(
        "Apache License, Version 2.0 — 시험용 고지 파일(원문 아님)\n", encoding="utf-8"
    )
    (snap / "README.md").write_text(
        "---\nlicense: apache-2.0\nbase_model: pmodel-test/some-base\n---\n# 시험용 작은 모델\n",
        encoding="utf-8",
    )


def main(out: Path) -> None:
    torch.set_num_threads(8)
    shutil.rmtree(out, ignore_errors=True)
    remote = out / "remote"
    info: dict[str, object] = {}
    for repo, rev in REPOS.items():
        write_common(remote / repo.replace("/", "--") / rev)
    seqs = sequences(
        remote / "pmodel-test--tiny-qwen" / REPOS["pmodel-test/tiny-qwen"] / "tokenizer.json"
    )
    # 텍스트 전용(묶인 임베딩)
    torch.manual_seed(1)
    q = Qwen3ForCausalLM(cfg(True))
    info["qwen_nll_ratio"] = memorize(q, seqs)
    snap = remote / "pmodel-test--tiny-qwen" / REPOS["pmodel-test/tiny-qwen"]
    q.to(torch.bfloat16).save_pretrained(str(snap), safe_serialization=True)
    # 가짜 이미지-텍스트(묶이지 않은 출력층)
    torch.manual_seed(2)
    t = Qwen3ForCausalLM(cfg(False))
    info["vl_nll_ratio"] = memorize(t, seqs)
    vl = fx_vl.TinyVLForConditionalGeneration(
        fx_vl.TinyVLConfig(text_config=cfg(False).to_dict(), vision_dim=8)
    )
    vl.model.language_model.load_state_dict(t.model.state_dict())
    vl.lm_head.load_state_dict(t.lm_head.state_dict())
    snap = remote / "pmodel-test--tiny-vl" / REPOS["pmodel-test/tiny-vl"]
    info["vl_total_params"] = sum(p.numel() for p in vl.parameters())
    info["vl_text_params"] = sum(
        p.numel() for n, p in vl.named_parameters() if not n.startswith("model.visual.")
    )
    info["qwen_params"] = sum(p.numel() for p in q.parameters())
    vl.to(torch.bfloat16).save_pretrained(str(snap), safe_serialization=True)
    torch.manual_seed(3)
    rnd = fx_vl.TinyVLForConditionalGeneration(
        fx_vl.TinyVLConfig(text_config=cfg(False).to_dict(), vision_dim=8)
    )
    rnd.to(torch.bfloat16).save_pretrained(
        str(remote / "pmodel-test--tiny-vl-random" / REPOS["pmodel-test/tiny-vl-random"]),
        safe_serialization=True,
    )
    (out / "info.json").write_text(json.dumps(info), encoding="utf-8")
    print(json.dumps(info))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
