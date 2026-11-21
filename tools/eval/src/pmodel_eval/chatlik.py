# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(S·G)
"""채팅 틀 보기 우도 `render-3`(docs/tools/eval.md §14.1 · §14.7 ① · §29 ② — 지시 모델·지시학습 뒤 모델의 우도 채점).

- 프롬프트 = 체크포인트 토크나이저의 채팅 틀로 `사용자 턴(지시 LIK_INST_V1 + 「질문: …」 + 보기 「A. …」) + 도움말 머리(add_generation_prompt)`,
  생각 끔은 등록부 선언대로(genscore.thinking_plan — template_kwarg 면 틀 인자 거짓 · system_prompt 면 시스템 턴 표지 · none 이면 그대로).
- 이어쓰기 = 보기 문자 **앞 공백 없음**(`"A"`, render-1 은 `" A"`). 보기 순환·고르기(가장 큰 우도, 같으면 앞 자리)·집계는 render-1 과 같음.
- 토큰 = 틀이 낸 글을 `add_special_tokens=False` 로 인코딩(글 속 특수 토큰은 tokenizers 가 그대로 읽음). BOS 접두(checkpoint.json bos.prefix_ids)는
  틀 글이 이미 그 접두로 시작하면 다시 붙이지 않음(vLLM 생성 감싸개 engines/vllmgen 과 같은 규칙 — 틀이 BOS 를 글로 넣는 계열의 중복 방지).
- 틀 렌더: 실제 = transformers `AutoTokenizer.apply_chat_template`(train-hf 이미지 — 함수 안 import), 가짜 엔진 시험(`PMODEL_EVAL_ENGINE=fake`) =
  `fake_render`(가짜 생성 엔진과 같은 꼴 — 계열 이름 분기 없음).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import genscore as G
from . import scoring as S

RENDER_CHAT = "render-3"
#: 채팅 틀을 읽는 하네스(render-3 우도 · render-7 생성) — 채팅 틀 없는 render-1·render-2 묶음은 eval-2 그대로
HARNESS_VERSION_CHAT = "eval-3"
#: 사용자 턴 머리 지시(render-3 의 일부 — 글을 바꾸면 렌더 번호를 올림)
LIK_INST_V1 = "다음 문제를 읽고 보기 가운데 정답 하나를 고르십시오. 보기 문자 하나로만 답하십시오."


def inst_sha256() -> str:
    return hashlib.sha256(LIK_INST_V1.encode("utf-8")).hexdigest()


def user_turn(question: str, options: Sequence[str]) -> str:
    """render-3 의 사용자 턴 — 지시 + `질문: …` + 보기 줄(render-1 의 몸, 끝 「답:」 없음)."""
    body = "\n".join(
        [f"질문: {question}"] + [f"{S.LETTERS[i]}. {o}" for i, o in enumerate(options)]
    )
    return f"{LIK_INST_V1}\n\n{body}"


def messages(question: str, options: Sequence[str], th: G.Thinking) -> list[dict[str, str]]:
    out = [{"role": "system", "content": th.system}] if th.system else []
    return [*out, {"role": "user", "content": user_turn(question, options)}]


def fake_render(msgs: Sequence[Mapping[str, str]], kwargs: Mapping[str, Any]) -> str:
    """가짜 엔진의 틀 렌더(engines/fakegen.FakeGenerator.render 와 같은 꼴) — 시험 전용."""
    import json  # noqa: PLC0415

    head = (
        f"<|kwargs|>{json.dumps(dict(kwargs), sort_keys=True, ensure_ascii=False)}\n"
        if kwargs
        else ""
    )
    body = "".join(f"<|{m['role']}|>\n{m['content']}\n" for m in msgs)
    return head + body + "<|assistant|>\n"


def hf_renderer(tokenizer_dir: Path, kwargs: Mapping[str, Any]) -> Callable[[list], str]:
    """실제 틀 렌더 — transformers apply_chat_template(add_generation_prompt, 생각 끄기 틀 인자). train-hf 이미지에서만."""
    import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    tok = transformers.AutoTokenizer.from_pretrained(str(tokenizer_dir), local_files_only=True)
    kw = dict(kwargs)

    def render(msgs: list) -> str:
        return str(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **kw))

    return render


@dataclass
class ChatLik:
    """render-3 조건 하나 — 틀 글(sha·chat_line 재료) · 생각 조건 · 틀 렌더 함수 · BOS 접두."""

    template: str
    thinking: G.Thinking
    render_fn: Callable[[list], str]
    prefix: tuple[int, ...] = ()

    def prompt(self, question: str, options: Sequence[str]) -> str:
        return self.render_fn(messages(question, options, self.thinking))

    def ids(self, encode: Callable[[str], list[int]], text: str) -> list[int]:
        ids = list(encode(text))
        if self.prefix and tuple(ids[: len(self.prefix)]) != self.prefix:
            ids = [*self.prefix, *ids]
        return ids

    def line(self) -> str:
        return G.chat_line(self.template, self.thinking)

    def bundle_render(self) -> dict[str, Any]:
        return {
            "id": RENDER_CHAT,
            "chat_template_sha256": hashlib.sha256(self.template.encode("utf-8")).hexdigest(),
            "thinking": self.thinking.doc(),
            "inst_sha256": inst_sha256(),
        }


def make(
    model_dir: Path,
    template: str,
    thinking: G.Thinking,
    prefix: Sequence[int],
    *,
    fake: bool,
) -> ChatLik:
    if fake:
        kw = dict(thinking.template_kwargs)
        return ChatLik(template, thinking, lambda msgs: fake_render(msgs, kw), tuple(prefix))
    return ChatLik(
        template,
        thinking,
        hf_renderer(model_dir / "tokenizer", thinking.template_kwargs),
        tuple(prefix),
    )


def letters(k: int) -> list[str]:
    """render-3 이어쓰기 — 보기 문자(앞 공백 없음)."""
    return [S.LETTERS[j] for j in range(k)]
