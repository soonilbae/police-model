# SPDX-License-Identifier: Apache-2.0
"""③ 순전파·④ 왕복의 확인 문장과 도구 상수(docs/tools/ckpt.md §13.3). torch 를 부르지 않는다.

확인 문장 = 한국어 일반 문장 셋 · 영어 둘 · 숫자 섞인 서술 하나. **원천 발췌·시험 문항 없음**(문장을 바꾸면 PROBES_VERSION 을 올림).
생산자(engines/hf.py)와 독립 재셈(engines/verify_hf.py)이 같은 상수를 읽는다 — 계산은 각자 따로 한다.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

PROBES_VERSION = "fwd-1"
FORWARD_PROBES_V1: tuple[str, ...] = (
    "봄이 오면 강가의 나무들이 새싹을 틔우고 사람들은 천천히 산책을 나선다.",
    "도서관에서는 조용히 책을 읽고 필요한 자료는 사서에게 문의하면 안내를 받을 수 있다.",
    "하루 일과를 마치고 집에 돌아온 가족이 함께 저녁을 먹으며 이야기를 나누었다.",
    "The committee reviewed the proposal carefully and decided to postpone the final vote until next week.",
    "Water boils at a lower temperature on high mountains because the air pressure there is lower.",
    "2024년 3월 15일 오후 2시에 열린 회의에는 참석자 48명 가운데 36명이 찬성표를 던졌다.",
)
#: ③-a 참조 대조의 허용 오차(nats, 토큰별 로그 확률의 최대 절대 차). 가중치가 틀리면 차이는 nats 단위라 갈림 — 실측으로 고정(docs/tools/ckpt.md §13.3)
TOL_REF = 1e-3
#: 기준 손실 범위 — 토큰당 평균 음의 로그 확률 ÷ ln(어휘 행 수) 가 이보다 작아야 함(난수 적재는 균일 분포 근처이거나 그보다 나쁨)
NLL_RATIO_MAX = 0.8
#: 봉인 예외(D2-0675) — 지시 모델(등록부 kind = instruct)이 ③-a 원본 대조를 실제로 했고 통과했으면 기준 손실 범위를 판정에 쓰지 않고 기록만.
#: 지시 모델은 채팅 형식 밖 평범한 글에 손실이 높아 거짓 경보(Gemma-4-12B-it 1.510)이고, 난수 적재는 원본 대조가 잡음.
#: 판정을 실제로 바꾼 때(손실 비율 ≥ NLL_RATIO_MAX)만 checkpoint.json roundtrip 에 이 사유를 적음 — 범위 안 모델의 산출 바이트는 그대로
NLL_EXEMPT_KEY = "nll_ratio_not_gated"
NLL_EXEMPT_REASON = (
    "지시 모델·③-a 원본 대조 통과 — 기준 손실 범위는 판정에 쓰지 않고 기록만(D2-0675)"
)


def nll_exempt(kind: object, max_ref_diff: object, tol_ref: object) -> bool:
    """지시 모델이고 ③-a 원본 대조를 실제로 해(최대 차이·허용 오차가 수) 통과했나 — 생산자·재셈·관문이 같은 규칙을 읽음."""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)  # noqa: E731
    return kind == "instruct" and num(max_ref_diff) and num(tol_ref) and max_ref_diff <= tol_ref  # type: ignore[operator]


#: 봉인 예외(D2-0716 ②, docs/tools/ckpt.md §14.8) — BOS 접두 두 단계 규칙. ⓑ 의 렌더 입력(사용자 한 턴·빈 내용 — 도구 상수)과 출처 표지.
#: 출처가 틀 머리일 때만 checkpoint.json bos 에 `source` 칸, 두 산출의 tokenizer-audit.json 에 `bos_prefix` 칸을 적음 — 그 밖 산출 바이트는 판 2 그대로
CONV_BOS_V1 = [{"role": "user", "content": ""}]
BOS_SOURCE_TEMPLATE = "chat_template_head"
BOS_PREFIX_KEY = "bos_prefix"


class BosRenderError(Exception):
    """ⓑ 채팅 틀 머리 렌더 실패 — 생산자는 model_roundtrip_failed, 재셈은 ckpt.forward_recomputes 문제로 바꿈(빈 접두로 조용히 넘어가지 않음)."""


def _bos_token_string(tok_dir: Path) -> str | None:
    try:
        v = json.loads((tok_dir / "tokenizer_config.json").read_text(encoding="utf-8")).get(
            "bos_token"
        )
    except (OSError, ValueError, AttributeError):
        return None
    if isinstance(v, dict):
        v = v.get("content")
    return v if isinstance(v, str) and v else None


def bos_prefix_rule(
    tok_dir: Path, kind: object, chat_template: object
) -> tuple[list[int], str | None]:
    """문서 머리 BOS 접두와 출처(docs/tools/ckpt.md §14.8 ⓐⓑⓒ) — 생산자(import)와 재셈(postcheck)이 같이 부름. 계열 이름 분기 없음.

    `tok_dir` = 반입 산출 `tokenizer/` 와 같은 파일 집합만 든 디렉터리. 반환 (접두 id 목록, 출처) — 출처는 ⓑ 로 정해졌을 때만
    `BOS_SOURCE_TEMPLATE`, 그 밖은 None(= 빈 문자열 인코딩). 렌더 예외는 `BosRenderError`.
    """
    from tokenizers import Tokenizer  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    tok_dir = Path(tok_dir)
    tok = Tokenizer.from_file(str(tok_dir / "tokenizer.json"))
    empty = [int(i) for i in tok.encode("", add_special_tokens=True).ids]
    # ⓐ 빈 문자열 인코딩이 비지 않으면 그것 — 틀을 보지 않음
    if empty:
        return empty, None
    # ⓒ 지시 모델·토크나이저의 채팅 틀·BOS 토큰이 아니면 ⓐ 그대로
    if kind != "instruct" or chat_template != "from_tokenizer":
        return empty, None
    bos = _bos_token_string(tok_dir)
    b = tok.token_to_id(bos) if bos is not None else None
    if b is None:
        return empty, None
    # ⓑ 채팅 틀을 틀 인자 없이 렌더해 머리의 BOS 연속 수 k
    try:
        import transformers  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

        ht = transformers.AutoTokenizer.from_pretrained(str(tok_dir), local_files_only=True)
        rendered = ht.apply_chat_template(
            [dict(m) for m in CONV_BOS_V1], tokenize=False, add_generation_prompt=False
        )
        ids = tok.encode(str(rendered), add_special_tokens=False).ids
    except Exception as e:  # noqa: BLE001 — 틀·라이브러리 예외 무엇이든 렌더 실패(빈 접두로 넘어가지 않음)
        raise BosRenderError(f"채팅 틀 머리 렌더 실패: {type(e).__name__}: {e}") from e
    k = 0
    while k < len(ids) and ids[k] == b:
        k += 1
    if k == 0:
        return empty, None
    return [int(b)] * k, BOS_SOURCE_TEMPLATE


#: 결정 조건 — CPU·fp32·use_deterministic_algorithms(True)·스레드 수 고정·문장마다 배치 1·채움 없음
FORWARD_THREADS = 8
#: 재셈이 기록 값과 같아야 하는 허용(같은 기계·같은 판에서는 비트까지 같음 — 다른 기계의 부동소수 차이만 받음)
RECOMPUTE_ABS = 1e-4


def ln_vocab(rows: int) -> float:
    return math.log(rows)
