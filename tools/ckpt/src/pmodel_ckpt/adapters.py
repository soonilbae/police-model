# SPDX-License-Identifier: Apache-2.0
"""구조 어댑터 표 — 등록부 `arch` 이름 → 어댑터(docs/tools/ckpt.md §12.1·§13.3, 설계 §6.6 「코드 참조 금지」).

어댑터 하나 = {name, model_types, text_config_key, text_class, reference_class, rename, drop}.
도구 코드는 **계열 이름(모델 회사·시리즈)으로 분기하지 않는다** — 구조는 이 표의 등록 이름으로만 고른다. 다른 구조(이미지-텍스트
체크포인트·선형 주의 층이 섞인 구조)는 어댑터를 더하는 개발 안건이고, 어댑터가 없으면 `arch_not_supported` 로 실행 전에 거부한다.
이 모듈은 torch·transformers 를 부르지 않는다(클래스는 이름 문자열 — 엔진 모듈이 늦게 찾음).
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Adapter:
    #: 등록 이름(등록부 `arch` 가 이 이름을 적음)
    name: str
    #: 받는 `config.json` 의 `model_type` 값(구조 표지)
    model_types: tuple[str, ...]
    #: 합성 설정(이미지-텍스트 등)에서 텍스트 설정이 있는 자리(None = 설정 전체가 텍스트)
    text_config_key: str | None
    #: 텍스트 몸통을 올릴 클래스 이름(엔진 모듈이 늦게 찾음)
    text_class: str
    #: 원 스냅숏을 통째로 올릴 클래스 이름(③-a 참조 대조용)
    reference_class: str
    #: 텐서 이름 접두 바꾸기 [(원 접두, 새 접두)] — 첫 번째로 맞는 항목만. 접두 불일치로 키 겹침 0 → 오류 없이 난수 적재를 막는 자리(v1 L1)
    rename: tuple[tuple[str, str], ...] = ()
    #: 떼어 낼 텐서 이름 꼴(정규식, 이름 앞에서부터 맞춤) — 텍스트 학습에 쓰지 않는 부분(시각·음성 인코더, 다중 토큰 예측 층 등)
    drop: tuple[str, ...] = ()

    def is_dropped(self, tensor_name: str) -> bool:
        return any(re.match(p, tensor_name) for p in self.drop)

    def renamed(self, tensor_name: str) -> str:
        for old, new in self.rename:
            if tensor_name.startswith(old):
                return new + tensor_name[len(old) :]
        return tensor_name

    def to_record(self) -> dict[str, object]:
        return {
            "adapter": self.name,
            "dropped_patterns": list(self.drop),
            "renamed": [list(r) for r in self.rename],
        }


#: 첫 항목 qwen3(판 1 의 구조 표를 옮김) — 텍스트 전용 구조라 rename·drop 없음. 다른 구조는 아래 표에 더한다.
#: 둘째 항목 qwen3_5 — 이미지-텍스트 합성 설정(config `text_config`, 텍스트 설정 model_type = qwen3_5_text)이고 텍스트 텐서가 `model.language_model.*`,
#:   시각 인코더가 `model.visual.*`, 다중 토큰 예측 층이 `mtp.*`, 출력층 `lm_head.weight` 가 따로(묶이지 않음). 일부 층이 fp32 라 dtype 이 섞임.
#:   ㉠ 2026-11-06 이 기계 HF 캐시의 Qwen/Qwen3.5-9B 스냅숏(c20223623576)에서 머리·config 를 읽고 import 를 끝까지 돌려 확인 — 텍스트 몸통 8,953,803,264(전체 9,653,104,368 −
#:   떼어 낸 699,301,104), ③-a 최대 차이 0.0·④ 비트 같음·기준 손실 비율 0.17. 같은 구조의 다른 저장소(예 -Base)도 첫 내려받기 때 같은 관문(③④)을 받는다.
#: 셋째 항목 gemma4_unified — 시각·음성 **인코더 없이** 입력 임베더만 붙은 합성 설정(config `text_config`, 텍스트 설정 model_type = gemma4_unified_text, final_logit_softcapping 등은
#:   텍스트 설정이 가짐). 텍스트 텐서 `model.language_model.*`, 떼어 낼 것 = `model.vision_embedder.*`·`model.embed_vision.*`·`model.embed_audio.*`(transformers 의 gemma4_unified 는
#:   시각·음성 타워가 없음 — 타워 접두는 어댑터에 적지 않음: 있으면 「남는 키」로 ③-a·적재 보고가 잡음). 출력층 `lm_head` 는 묶임(텍스트 설정 `tie_word_embeddings` 기본 true)이라 체크포인트에 없음.
#:   저장 이름은 transformers 의 변환표(vision_embedder → embed_vision)로 적재 때 모델 이름과 달라지므로 reference_class 로 올릴 때만 그 표가 쓰이고, 몸통 쪽은 rename 만 씀.
#:   ㉡ 조율자 전달(2026-11-07, D2-0408 ③ — 실제 스냅숏은 이 회차에서 읽지 않음): 텍스트 층 텐서 664개·모두 bf16·lm_head 없음. 실제 12B 첫 반입 때 같은 관문(③④)이 다시 확인함.
#:   v1 함정 D-0561: `AutoModelForCausalLM` 으로 이 래퍼 체크포인트를 열면 오류 없이 난수 초기화됨 — 도구는 클래스를 어댑터의 이름(text_class·reference_class)으로 찾고,
#:   ③-a 가 래퍼 참조와 텍스트 몸통의 순전파가 같음을 비트 수준(≤ TOL_REF)으로 대조하므로 난수 적재는 실패함(tests/test_ckpt_gemma4.py 음성 대조).
#: 넷째 항목 gemma4 — 봉인 예외 D2-0947(Q2-250 (가)): 시각 **타워**까지 붙은 합성 설정(config `text_config`, 텍스트 설정 model_type = gemma4_text — gemma4_unified 와 다른 구조).
#:   텍스트 텐서 `model.language_model.*`(rename 은 gemma4_unified 와 같음), 떼어 낼 것 = `model.vision_tower.*`(타워)·`model.embed_vision.*`(프로젝터)·
#:   `model.audio_tower.*`·`model.embed_audio.*`(같은 구조의 음성 갈래 — audio_config 가 있는 판에만 있음). 출력층은 묶임(lm_head 없음). 저장 이름 = 모델 안 이름(변환표 없음).
#:   ㉠ 2026-12-03 이 기계 HF 캐시 google/gemma-4-31B-it(842da379…) 머리·config 를 읽어 확인: 저장 텐서 1,188 = 남김 832(60층 — full 층 10개는 v_proj 없음·층별 layer_scalar 저장 버퍼)
#:   ⊎ 떼어 냄 356(vision_tower 355·embed_vision 1), rename 뒤 텍스트 클래스 기대 키(필수 832)와 겹침 832·빠짐 0·남음 0·모양 다름 0, rename 없이는 겹침 0(조용한 난수 적재 조건 —
#:   기대 키 대조가 거부). 음성 갈래 접두는 같은 구조의 google/gemma-4-E4B 머리에서 확인(audio_tower 751·embed_audio 1) — 그 모델의 반입 왕복은 첫 반입 때 ③④ 가 다시 봄.
ADAPTERS: dict[str, Adapter] = {
    "qwen3": Adapter(
        name="qwen3",
        model_types=("qwen3",),
        text_config_key=None,
        text_class="Qwen3ForCausalLM",
        reference_class="Qwen3ForCausalLM",
    ),
    "qwen3_5": Adapter(
        name="qwen3_5",
        model_types=("qwen3_5",),
        text_config_key="text_config",
        text_class="Qwen3_5ForCausalLM",
        reference_class="Qwen3_5ForConditionalGeneration",
        rename=(("model.language_model.", "model."),),
        drop=(r"model\.visual\.", r"mtp\."),
    ),
    "gemma4_unified": Adapter(
        name="gemma4_unified",
        model_types=("gemma4_unified",),
        text_config_key="text_config",
        text_class="Gemma4UnifiedForCausalLM",
        reference_class="Gemma4UnifiedForConditionalGeneration",
        rename=(("model.language_model.", "model."),),
        drop=(r"model\.vision_embedder\.", r"model\.embed_vision\.", r"model\.embed_audio\."),
    ),
    "gemma4": Adapter(
        name="gemma4",
        model_types=("gemma4",),
        text_config_key="text_config",
        text_class="Gemma4ForCausalLM",
        reference_class="Gemma4ForConditionalGeneration",
        rename=(("model.language_model.", "model."),),
        drop=(
            r"model\.vision_tower\.",
            r"model\.embed_vision\.",
            r"model\.audio_tower\.",
            r"model\.embed_audio\.",
        ),
    ),
}


def names() -> list[str]:
    return sorted(ADAPTERS)


def get(arch: str | None) -> Adapter | None:
    return ADAPTERS.get(arch) if isinstance(arch, str) else None
