# SPDX-License-Identifier: Apache-2.0
"""시험용 가짜 gemma4_unified 「원격 저장소」와 음성 대조 대역(torch·transformers 가 있는 환경에서만 import — train-hf 인터프리터).

    python fx_gemma.py <출력 디렉터리>      → `<출력>/remote/<저장소--이름>/<revision>/…`, `<출력>/info.json`

- `pmodel-test/tiny-gemma4` — 이미지·음성 임베더가 붙은 합성 구조(Gemma4UnifiedForConditionalGeneration)의 아주 작은 모델. 텍스트 몸통은 확인 문장을
  (BOS 접두 포함) 외우게 학습(정상 적재면 기준 손실 비율이 낮음), 임베더는 난수. 저장 이름은 실제 체크포인트와 같은 꼴(`model.language_model.*`·`model.vision_embedder.*`·
  `model.embed_vision.*`·`model.embed_audio.*`, 묶인 출력층이라 `lm_head` 없음, bf16). 층 여섯 중 다섯이 sliding·하나가 full attention(층별 head_dim 다름) — 혼합 구조를 지남.
- `pmodel-test/tiny-gemma4-random` — 같은 구조·키인데 가중치 전부 난수(음성 대조: 오류 없이 난수 적재를 흉내).
- 토크나이저는 문서 머리에 BOS(<|bos|> 258)를 붙이는 후처리기를 가짐(Gemma base 토크나이저의 거동) + `add_bos_token: true`.
- `register()` — 어댑터 표에 음성 대조 대역을 꽂는다: `gemma4-randinit`(텍스트 클래스가 오류 없이 난수로 올라오는 대역 — v1 D-0561 의 흉내) ·
  `gemma4-norename`(rename 을 뺀 대역 — 래퍼 접두 그대로라 텍스트 클래스의 키와 겹침 0).
원천 발췌 없음. 아래 숫자는 시험용 작은 크기(실제 모델 값 아님).
"""

# ruff: noqa: T201, PLC0415 — 스크립트의 결과 출력 · register() 안의 늦은 import
from __future__ import annotations

import copy
import dataclasses
import json
import shutil
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ckpt_fx as FX  # noqa: E402
import fx_models as FM  # noqa: E402
import torch  # noqa: E402
from pmodel_ckpt import probes  # noqa: E402
from transformers import (  # noqa: E402
    Gemma4UnifiedConfig,
    Gemma4UnifiedForCausalLM,
    Gemma4UnifiedForConditionalGeneration,
    Gemma4UnifiedTextConfig,
)

REPO, REPO_RND = "pmodel-test/tiny-gemma4", "pmodel-test/tiny-gemma4-random"
REV, REV_RND = "d" * 40, "e" * 40
BOS_ID, ARCH_RANDINIT, ARCH_NO_RENAME = 258, "gemma4-randinit", "gemma4-norename"
TEXT_CFG: dict[str, Any] = {
    "vocab_size": FM.VOCAB_ROWS,
    "hidden_size": 64,
    "intermediate_size": 128,
    "num_hidden_layers": 6,
    "num_attention_heads": 4,
    "num_key_value_heads": 2,
    "head_dim": 16,
    "global_head_dim": 32,
    "max_position_embeddings": 512,
    "sliding_window": 16,  # 확인 문장보다 짧게 — sliding 이 실제로 갈림
    "final_logit_softcapping": 30.0,
    "bos_token_id": BOS_ID,
    "eos_token_id": 257,
    "pad_token_id": 256,
}
VISION_CFG = {
    "patch_size": 2,
    "pooling_kernel_size": 2,
    "mm_embed_dim": 16,
    "mm_posemb_size": 8,
    "output_proj_dims": 16,
}
AUDIO_CFG = {"audio_embed_dim": 12}


def tokenizer_with_bos() -> dict[str, Any]:
    doc = copy.deepcopy(FX.tokenizer_json())
    doc["added_tokens"].append(
        {
            "id": BOS_ID,
            "content": "<|bos|>",
            "single_word": False,
            "lstrip": False,
            "rstrip": False,
            "normalized": False,
            "special": True,
        }
    )
    doc["post_processor"] = {
        "type": "TemplateProcessing",
        "single": [
            {"SpecialToken": {"id": "<|bos|>", "type_id": 0}},
            {"Sequence": {"id": "A", "type_id": 0}},
        ],
        "pair": [{"Sequence": {"id": "A", "type_id": 0}}],
        "special_tokens": {"<|bos|>": {"id": "<|bos|>", "ids": [BOS_ID], "tokens": ["<|bos|>"]}},
    }
    return doc


def write_snapshot_files(snap: Path) -> None:
    FM.write_common(snap)
    (snap / "tokenizer.json").write_text(
        json.dumps(tokenizer_with_bos(), ensure_ascii=False), encoding="utf-8"
    )
    tc = json.loads((snap / "tokenizer_config.json").read_text(encoding="utf-8"))
    tc["add_bos_token"] = True
    tc["bos_token"] = "<|bos|>"
    (snap / "tokenizer_config.json").write_text(json.dumps(tc), encoding="utf-8")


def wrapper() -> Gemma4UnifiedForConditionalGeneration:
    return Gemma4UnifiedForConditionalGeneration(
        Gemma4UnifiedConfig(
            text_config=dict(TEXT_CFG), vision_config=dict(VISION_CFG), audio_config=dict(AUDIO_CFG)
        )
    )


def memorize(model: Gemma4UnifiedForCausalLM, seqs: list[list[int]], steps: int = 300) -> float:
    torch.manual_seed(0)
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=5e-3)
    for _ in range(steps):
        opt.zero_grad()
        loss = 0.0
        for s in seqs:
            x = torch.tensor([s])
            loss = loss + torch.nn.functional.cross_entropy(
                model(input_ids=x).logits[0, :-1], x[0, 1:]
            )
        (loss / len(seqs)).backward()
        opt.step()
    model.eval()
    import math

    with torch.no_grad():
        nll = [
            torch.nn.functional.cross_entropy(
                model(input_ids=torch.tensor([s])).logits[0, :-1], torch.tensor(s[1:])
            ).item()
            for s in seqs
        ]
    return sum(nll) / len(nll) / math.log(FM.VOCAB_ROWS)


def main(out: Path) -> None:
    torch.set_num_threads(8)
    shutil.rmtree(out, ignore_errors=True)
    remote = out / "remote"
    snaps = {
        REPO: remote / REPO.replace("/", "--") / REV,
        REPO_RND: remote / REPO_RND.replace("/", "--") / REV_RND,
    }
    for s in snaps.values():
        write_snapshot_files(s)
    tok = FM.Tokenizer.from_file(str(snaps[REPO] / "tokenizer.json"))
    prefix = list(tok.encode("", add_special_tokens=True).ids)
    seqs = [
        prefix + list(tok.encode(t, add_special_tokens=False).ids) for t in probes.FORWARD_PROBES_V1
    ]
    info: dict[str, Any] = {"prefix": prefix, "max_seq_len": max(map(len, seqs))}
    # 텍스트 몸통을 외우게 학습 → 래퍼의 language_model 에 복사(출력층은 묶임 — 같은 텐서)
    torch.manual_seed(5)
    text = Gemma4UnifiedForCausalLM(Gemma4UnifiedTextConfig(**TEXT_CFG))
    info["nll_ratio_memorized"] = memorize(text, seqs)
    torch.manual_seed(6)
    w = wrapper()
    w.model.language_model.load_state_dict(text.model.state_dict())
    w.tie_weights()
    info["tie_ok"] = bool(
        w.lm_head.weight.data_ptr() == w.model.language_model.embed_tokens.weight.data_ptr()
    )
    info["layer_types"] = list(w.config.text_config.layer_types)
    w.to(torch.bfloat16).save_pretrained(str(snaps[REPO]), safe_serialization=True)
    # 저장 텐서 기준 셈(도구와 같은 정의 — 층별 스칼라 같은 저장 버퍼 포함, 묶인 출력층은 파일에 없음) — 저장된 파일에서 도구 코드와 따로 셈
    from safetensors.torch import load_file

    saved = {
        k: v.numel()
        for f in sorted(snaps[REPO].glob("*.safetensors"))
        for k, v in load_file(str(f)).items()
    }
    info["total_params"] = sum(saved.values())
    info["text_params"] = sum(n for k, n in saved.items() if k.startswith("model.language_model."))
    info["saved_tensors"] = len(saved)
    info["dropped_tensors"] = sum(1 for k in saved if not k.startswith("model.language_model."))
    torch.manual_seed(7)
    r = wrapper()
    r.to(torch.bfloat16).save_pretrained(str(snaps[REPO_RND]), safe_serialization=True)
    # v1 D-0561 의 함정을 이 transformers 판에서 그대로 재현해 기록: 래퍼 체크포인트를 텍스트 클래스로 곧바로 열면 예외 없이 키가 전부 빠진 채 난수 초기화
    m, ld = Gemma4UnifiedForCausalLM.from_pretrained(
        str(snaps[REPO]), dtype=torch.float32, output_loading_info=True
    )
    info["trap_text_class_on_wrapper"] = {
        "raised": False,
        "missing": len(ld["missing_keys"]),
        "unexpected": len(ld["unexpected_keys"]),
        "params": sum(p.numel() for p in m.parameters()),
    }
    (out / "info.json").write_text(json.dumps(info), encoding="utf-8")
    print(json.dumps(info))


# ══════════ 음성 대조 대역(시험 하위 프로세스가 도구를 부르기 전에 register()) ══════════
def register() -> None:
    from pmodel_ckpt import adapters
    from pmodel_ckpt.engines import classes

    class Gemma4RandomInitText(Gemma4UnifiedForCausalLM):
        """오류도 적재 보고(빠진 키)도 없이 난수로 올라오는 텍스트 클래스 — v1 D-0561(`AutoModelForCausalLM` 으로 래퍼를 열면 난수) 의 흉내.
        몸통은 파일을 읽지 않고 시드 고정 난수, 보고는 깨끗(빠진·남는·불일치 0)이라 적재 보고만으로는 못 잡고 ③ 순전파 대조만 잡을 수 있다."""

        @classmethod
        def from_pretrained(
            cls, path: Any, *a: Any, output_loading_info: bool = False, **kw: Any
        ) -> Any:
            cfg = Gemma4UnifiedTextConfig.from_pretrained(path)
            torch.manual_seed(1234)
            m = cls(cfg)
            m.to(kw.get("dtype") or torch.float32)
            return (
                (
                    m,
                    {
                        "missing_keys": [],
                        "unexpected_keys": [],
                        "mismatched_keys": [],
                        "error_msgs": [],
                    },
                )
                if output_loading_info
                else m
            )

    classes.CLASS_REGISTRY["Gemma4RandomInitText"] = Gemma4RandomInitText
    base = adapters.ADAPTERS["gemma4_unified"]
    adapters.ADAPTERS[ARCH_RANDINIT] = dataclasses.replace(
        base, name=ARCH_RANDINIT, text_class="Gemma4RandomInitText"
    )
    adapters.ADAPTERS[ARCH_NO_RENAME] = dataclasses.replace(base, name=ARCH_NO_RENAME, rename=())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
