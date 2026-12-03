# SPDX-License-Identifier: Apache-2.0
"""시험용 가짜 gemma4(시각·음성 **타워**가 붙은 합성 구조) 「원격 저장소」와 음성 대조 대역 — 봉인 예외 D2-0947(train-hf 인터프리터에서만 import).

    python fx_gemma4_tower.py <출력 디렉터리>      → `<출력>/remote/<저장소--이름>/<revision>/…`, `<출력>/info.json`

- `pmodel-test/tiny-gemma4-tower` — Gemma4ForConditionalGeneration 의 아주 작은 모델. 텍스트 몸통은 확인 문장을(BOS 접두 포함) 외우게 학습, 타워·프로젝터는 난수.
  저장 이름은 실제 google/gemma-4-31B-it 와 같은 꼴(`model.language_model.*`·`model.vision_tower.*`·`model.embed_vision.*` — 음성 갈래 `model.audio_tower.*`·
  `model.embed_audio.*` 도 지나도록 audio_config 를 붙임, 묶인 출력층이라 `lm_head` 없음, bf16). 층 여섯 중 다섯이 sliding·하나가 full attention 이고
  `attention_k_eq_v` 라 full 층에 v_proj 가 없음(실제 31B 와 같은 꼴), 층마다 layer_scalar 저장 버퍼.
- `pmodel-test/tiny-gemma4-tower-holed` — 위 스냅숏에서 텍스트 텐서 하나(`HOLE`)만 뺀 사본(음성 대조: 텍스트 키 하나가 빠지면 거부).
- 토크나이저 = fx_gemma 의 BOS 후처리기 토크나이저(같은 것).
- `register()` — 어댑터 표에 음성 대조 대역을 꽂는다: `gemma4-tower-randinit`(텍스트 클래스가 오류 없이 난수로 올라오는 대역 — v1 D-0561) ·
  `gemma4-tower-norename`(rename 을 뺀 대역 — 키 겹침 0) · `gemma4-tower-nodrop`(타워를 떼지 않는 대역 — 남는 키).
원천 발췌 없음. 아래 숫자는 시험용 작은 크기(실제 모델 값 아님).
"""

# ruff: noqa: T201, PLC0415 — 스크립트의 결과 출력 · register() 안의 늦은 import
from __future__ import annotations

import dataclasses
import json
import shutil
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fx_gemma as FG  # noqa: E402
import fx_models as FM  # noqa: E402
import torch  # noqa: E402
from pmodel_ckpt import probes  # noqa: E402
from transformers import (  # noqa: E402
    Gemma4Config,
    Gemma4ForCausalLM,
    Gemma4ForConditionalGeneration,
    Gemma4TextConfig,
)

REPO, REPO_HOLED = "pmodel-test/tiny-gemma4-tower", "pmodel-test/tiny-gemma4-tower-holed"
REV, REV_HOLED = "f" * 40, "9" * 40
ARCH_RANDINIT, ARCH_NO_RENAME, ARCH_NO_DROP = (
    "gemma4-tower-randinit",
    "gemma4-tower-norename",
    "gemma4-tower-nodrop",
)
HOLE = "model.language_model.layers.2.mlp.down_proj.weight"
TEXT_CFG: dict[str, Any] = {
    "vocab_size": FM.VOCAB_ROWS,
    "hidden_size": 64,
    "intermediate_size": 128,
    "num_hidden_layers": 6,
    "num_attention_heads": 4,
    "num_key_value_heads": 2,
    "num_global_key_value_heads": 1,
    "head_dim": 16,
    "global_head_dim": 32,
    "attention_k_eq_v": True,
    "hidden_size_per_layer_input": 0,
    "max_position_embeddings": 512,
    "sliding_window": 16,  # 확인 문장보다 짧게 — sliding 이 실제로 갈림
    "final_logit_softcapping": 30.0,
    "bos_token_id": FG.BOS_ID,
    "eos_token_id": 257,
    "pad_token_id": 256,
}
VISION_CFG = {
    "hidden_size": 16,
    "intermediate_size": 32,
    "num_hidden_layers": 2,
    "num_attention_heads": 2,
    "num_key_value_heads": 2,
    "head_dim": 8,
    "global_head_dim": 8,
    "patch_size": 2,
    "pooling_kernel_size": 2,
    "position_embedding_size": 8,
}
AUDIO_CFG = {
    "hidden_size": 16,
    "num_hidden_layers": 1,
    "num_attention_heads": 2,
    "subsampling_conv_channels": [4, 4],
    "output_proj_dims": 16,
}


def wrapper() -> Gemma4ForConditionalGeneration:
    return Gemma4ForConditionalGeneration(
        Gemma4Config(
            text_config=dict(TEXT_CFG), vision_config=dict(VISION_CFG), audio_config=dict(AUDIO_CFG)
        )
    )


def main(out: Path) -> None:
    torch.set_num_threads(8)
    shutil.rmtree(out, ignore_errors=True)
    remote = out / "remote"
    snaps = {
        REPO: remote / REPO.replace("/", "--") / REV,
        REPO_HOLED: remote / REPO_HOLED.replace("/", "--") / REV_HOLED,
    }
    for s in snaps.values():
        FG.write_snapshot_files(s)
    tok = FM.Tokenizer.from_file(str(snaps[REPO] / "tokenizer.json"))
    prefix = list(tok.encode("", add_special_tokens=True).ids)
    seqs = [
        prefix + list(tok.encode(t, add_special_tokens=False).ids) for t in probes.FORWARD_PROBES_V1
    ]
    info: dict[str, Any] = {"prefix": prefix, "max_seq_len": max(map(len, seqs))}
    torch.manual_seed(15)
    text = Gemma4ForCausalLM(Gemma4TextConfig(**TEXT_CFG))
    info["nll_ratio_memorized"] = FG.memorize(text, seqs)  # type: ignore[arg-type]
    torch.manual_seed(16)
    w = wrapper()
    w.model.language_model.load_state_dict(text.model.state_dict())
    w.tie_weights()
    info["tie_ok"] = bool(
        w.lm_head.weight.data_ptr() == w.model.language_model.embed_tokens.weight.data_ptr()
    )
    info["layer_types"] = list(w.config.text_config.layer_types)
    w.to(torch.bfloat16).save_pretrained(str(snaps[REPO]), safe_serialization=True)
    from safetensors.torch import load_file, save_file

    files = sorted(snaps[REPO].glob("*.safetensors"))
    assert len(files) == 1, files  # 작은 모델 — 색인 없는 한 파일
    tensors = load_file(str(files[0]))
    saved = {k: v.numel() for k, v in tensors.items()}
    info["total_params"] = sum(saved.values())
    info["text_params"] = sum(n for k, n in saved.items() if k.startswith("model.language_model."))
    info["saved_tensors"] = len(saved)
    info["dropped_tensors"] = sum(1 for k in saved if not k.startswith("model.language_model."))
    info["prefix_counts"] = {
        p: sum(1 for k in saved if k.startswith(p))
        for p in (
            "model.language_model.",
            "model.vision_tower.",
            "model.embed_vision.",
            "model.audio_tower.",
            "model.embed_audio.",
        )
    }
    info["v_proj_full_layer"] = any(
        k.startswith("model.language_model.layers.5.") and "v_proj" in k for k in saved
    )
    # 구멍 사본: 텍스트 텐서 하나만 뺌(나머지 바이트·설정은 같음)
    assert HOLE in tensors
    for f in snaps[REPO].iterdir():
        if f.suffix != ".safetensors" and f.name not in (
            "tokenizer.json",
            "tokenizer_config.json",
        ):
            shutil.copy2(f, snaps[REPO_HOLED] / f.name)
    save_file(
        {k: v for k, v in tensors.items() if k != HOLE},
        str(snaps[REPO_HOLED] / files[0].name),
        metadata={"format": "pt"},
    )
    # v1 D-0561 의 함정을 이 구조에서도 재현해 기록: 래퍼 체크포인트를 텍스트 클래스로 곧바로 열면 예외 없이 키가 빠진 채 난수 초기화
    m, ld = Gemma4ForCausalLM.from_pretrained(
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

    class Gemma4TowerRandomInitText(Gemma4ForCausalLM):
        """오류도 적재 보고도 없이 난수로 올라오는 텍스트 클래스(v1 D-0561 흉내) — ③ 순전파 대조만 잡을 수 있다."""

        @classmethod
        def from_pretrained(
            cls, path: Any, *a: Any, output_loading_info: bool = False, **kw: Any
        ) -> Any:
            cfg = Gemma4TextConfig.from_pretrained(path)
            torch.manual_seed(4321)
            m = cls(cfg)
            m.to(kw.get("dtype") or torch.float32)
            clean = {
                "missing_keys": [],
                "unexpected_keys": [],
                "mismatched_keys": [],
                "error_msgs": [],
            }
            return (m, clean) if output_loading_info else m

    classes.CLASS_REGISTRY["Gemma4TowerRandomInitText"] = Gemma4TowerRandomInitText
    base = adapters.ADAPTERS["gemma4"]
    adapters.ADAPTERS[ARCH_RANDINIT] = dataclasses.replace(
        base, name=ARCH_RANDINIT, text_class="Gemma4TowerRandomInitText"
    )
    adapters.ADAPTERS[ARCH_NO_RENAME] = dataclasses.replace(base, name=ARCH_NO_RENAME, rename=())
    adapters.ADAPTERS[ARCH_NO_DROP] = dataclasses.replace(
        base, name=ARCH_NO_DROP, drop=tuple(p for p in base.drop if "tower" not in p)
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
