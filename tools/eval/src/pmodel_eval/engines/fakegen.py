# SPDX-License-Identifier: Apache-2.0
"""가짜 생성 엔진 — 시험 손잡이 `PMODEL_EVAL_ENGINE=fake` + 생성 채점(scoring = generate_parse)일 때만 고른다. 결정적, 표준 라이브러리 + 토크나이저 인코더.

채팅 틀 대신 고정 꼴(`<|role|>\\n글\\n` … `<|assistant|>\\n`)로 렌더하고(틀 인자는 머리 줄 `<|kwargs|>` 로 글에 남김 — 생각 끄기 선언이 렌더를
가르는지 시험이 봄), 프롬프트의 시험용 힌트 `⟦X⟧`(합성 문항의 질문에 정답 글자를 넣은 것 — 실제 문항에는 없음)를 읽어 답한다.
행동 손잡이 `PMODEL_EVAL_FAKE_GEN`(시험 손잡이 — 산출에 eval.test_knobs 로 남음) = 쉼표로 이은 `키=값`:
  mode = follow(힌트 글자, 기본) | pos_a(늘 A — 위치 쏠림 음성 대조) | wrong(힌트 다음 글자 — 우연 미만) | hash(프롬프트 해시로 고름 — 우연 근처)
  no_line · fallback · multi · think · truncated · abstain = 몫(0~1 — 프롬프트 해시로 줄을 고름): 답 줄 없음 / 「정답은 X」 문장만 /
  「답: A 또는 B」 / 생각 구간 앞에 붙임 / 출력 상한 잘림(답 줄 없음) / 「답: 모름」
  kill_after = n(n 번째 generate 호출이 끝난 뒤 SIGKILL — 묶음 단위 재개 시험) · chunk = n(부분 산출 묶음 크기 — genflow 가 가짜 엔진일 때만 읽음)
  bi_unsupported = 1(엔진이 「이 구조는 배치 불변 모드를 지원하지 않음」이라고 하는 흉내 — 배치 불변 켬으로 띄우면 BatchInvariantUnsupportedError, eval.md §39)
  — 출력을 바꾸는 키(mode·몫)만 판 문자열에 붙음(재개 run 이 같은 derivation_key·같은 부분 산출 자리를 씀)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from ..genscore import Gen
from . import bipolicy as BI  # noqa: N812

FAKE_GEN_VERSION = "fakegen-1"
KNOB = "PMODEL_EVAL_FAKE_GEN"
_HINT = re.compile(r"⟦([A-J])⟧")
_OPT = re.compile(r"^([A-J])\. ", re.M)
SHARE_KEYS = ("no_line", "fallback", "multi", "think", "truncated", "abstain")
#: 출력을 바꾸지 않는 손잡이(판 문자열에 붙지 않음)
NON_SHAPING = ("kill_after", "chunk", "bi_unsupported")
FAKE_UNSUPPORTED = "VLLM batch_invariant mode is not supported for FAKE_ATTN."
RATIONALE = "문제의 조건을 차례로 따져 보면 다음 보기가 맞다."


def parse_knob(raw: str | None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "mode": "follow",
        **dict.fromkeys(SHARE_KEYS, 0.0),
        "kill_after": None,
        "chunk": None,
        "bi_unsupported": 0,
    }
    for part in (raw or "").split(","):
        if not part.strip():
            continue
        k, _, v = part.partition("=")
        k = k.strip()
        if k == "mode":
            if v not in ("follow", "pos_a", "wrong", "hash"):
                raise ValueError(f"{KNOB}: 모르는 mode {v!r}")
            out["mode"] = v
        elif k in SHARE_KEYS:
            out[k] = float(v)
        elif k in ("kill_after", "chunk"):
            out[k] = int(v)
        elif k == "bi_unsupported":
            if v not in ("0", "1"):
                raise ValueError(f"{KNOB}: bi_unsupported 는 0 또는 1 ({v!r})")
            out[k] = int(v)
        else:
            raise ValueError(f"{KNOB}: 모르는 키 {k!r}")
    return out


def version_of(cfg: dict[str, Any]) -> str:
    """판 문자열 — 출력을 바꾸는 키(mode·몫)가 기본값과 다르면 그 해시를 붙임(derivation_key 재료: 다른 행동의 부분 산출을 섞지 않음)."""

    def shaping(c: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in c.items() if k not in NON_SHAPING}

    if shaping(cfg) == shaping(parse_knob(None)):
        return FAKE_GEN_VERSION
    blob = json.dumps(shaping(cfg), sort_keys=True)
    return FAKE_GEN_VERSION + "+" + hashlib.sha256(blob.encode()).hexdigest()[:12]


def _u(prompt: str, salt: str) -> float:
    h = hashlib.sha256(f"{salt}\0{prompt}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


class FakeGenerator:
    name = "fake"

    def __init__(self, encode: Callable[[str], list[int]], *, max_tokens: int) -> None:
        self._enc = encode
        self.max_tokens = max_tokens
        self.cfg = parse_knob(os.environ.get(KNOB))
        self.determinism: dict[str, Any] = {"engine": "fake", "rule": FAKE_GEN_VERSION, "ok": True}
        self.kwargs: dict[str, Any] = {}
        self._calls = 0

    def launch(self, on: bool) -> FakeGenerator:
        """bipolicy.start 의 launch — 배치 불변 켬으로 띄우는데 손잡이 bi_unsupported = 1 이면 엔진 미지원 흉내."""
        if on and self.cfg["bi_unsupported"]:
            raise BI.BatchInvariantUnsupportedError(FAKE_UNSUPPORTED)
        return self

    def apply_bi(self, rec: dict[str, Any]) -> None:
        """정책 기록을 결정 조건에 적음 — 기본 정책(required)이면 이 판 전과 같은 칸(바이트 불변)."""
        if rec["policy"] == "required":
            return
        self.determinism.update(
            {
                "ok": bool(rec["batch_invariant"]),
                "batch_invariant": rec["batch_invariant"],
                "batch_invariant_policy": rec["policy"],
                "batch_invariant_reason": rec["reason"],
            }
        )

    def set_template_kwargs(self, kw: Mapping[str, Any]) -> None:
        self.kwargs = dict(kw)

    def versions(self) -> dict[str, str]:
        return {"fake": version_of(self.cfg)}

    def render(self, msgs: Sequence[Mapping[str, str]]) -> str:
        head = (
            f"<|kwargs|>{json.dumps(self.kwargs, sort_keys=True, ensure_ascii=False)}\n"
            if self.kwargs
            else ""
        )
        body = "".join(f"<|{m['role']}|>\n{m['content']}\n" for m in msgs)
        return head + body + "<|assistant|>\n"

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [len(self._enc(t)) for t in texts]

    def _pick(self, prompt: str) -> str:
        letters = _OPT.findall(prompt) or ["A"]
        k = len(letters)
        hint = _HINT.search(prompt)
        mode = self.cfg["mode"]
        if mode == "pos_a":
            return "A"
        if mode == "hash" or hint is None:
            return letters[int(_u(prompt, "pick") * k)]
        h = hint.group(1)
        if mode == "wrong":
            return letters[(letters.index(h) + 1) % k] if h in letters else letters[0]
        return h

    def _one(self, prompt: str) -> Gen:
        ans = self._pick(prompt)
        cfg = self.cfg
        trunc = False
        if _u(prompt, "truncated") < cfg["truncated"]:
            text, trunc = RATIONALE + " 그러므로", True
        elif _u(prompt, "no_line") < cfg["no_line"]:
            text = RATIONALE
        elif _u(prompt, "fallback") < cfg["fallback"]:
            text = f"{RATIONALE} 정답은 {ans}입니다."
        elif _u(prompt, "multi") < cfg["multi"]:
            other = "B" if ans == "A" else "A"
            text = f"{RATIONALE}\n답: {ans} 또는 {other}"
        elif _u(prompt, "abstain") < cfg["abstain"]:
            text = f"{RATIONALE}\n답: 모름"
        else:
            text = f"{RATIONALE}\n답: {ans}"
        if _u(prompt, "think") < cfg["think"]:
            text = f"<think>먼저 보기를 하나씩 본다. 답: A</think>\n{text}"
        n = min(len(self._enc(text)), self.max_tokens)
        return Gen(text, n, trunc)

    def generate(self, prompts: Sequence[str]) -> list[Gen]:
        out = [self._one(p) for p in prompts]
        self._calls += 1
        if self.cfg["kill_after"] is not None and self._calls >= self.cfg["kill_after"]:
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def peak_gpu_mb(self) -> None:
        return None

    def close(self) -> None:
        return None
