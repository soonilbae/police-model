# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 계약 상수 모듈 별칭 K
"""가짜 엔진 — 시험·배선 점검용, 결정적, 표준 라이브러리만(docs/tools/respgen.md §13 R1 — pdf2md 가짜 엔진 선례).

프롬프트(rw-1)의 [정답] 줄을 읽어 「근거 한 문장 + 정답 줄」을 낸다(정답을 프롬프트 밖에서 받지 않음 — 실모델과 같은 재료).
산출의 engine.name = "fake" 라 실엔진 산출과 언제나 갈린다.

고장 손잡이(파라미터 밖 — 그래서 판 문자열에 붙여 derivation_key 가 갈림):
  PMODEL_RESPGEN_FAKE_FAULT = JSON {"<기록 id>": "<꼴>", …, "*kill_after": <n>}
    꼴: no_line(답 줄 없음) · wrong(틀린 답) · long(근거 넷 문장) · english(영어 근거) · think(닫힌 생각 구간 남김 — 지운 뒤 통과)
        · think_open(닫히지 않은 생각 구간 — 지우면 답 줄도 사라짐) · truncated(출력 상한에서 잘림) · trailing(답 줄 뒤에 글)
        · blank_left(근거에 빈칸 표지 「＿＿」를 남김) · no_answer_in_evidence(근거에 답 글이 없음) · empty_evidence(근거 없이 답 줄만)
    *max_model_len = n 이면 가짜 문맥 상한(기본 FAKE_MAX_MODEL_LEN — 가짜 토큰 = 글자). 렌더한 프롬프트 글자 수 + 출력 상한이 n 을 넘는
        기록은 엔진에 가기 전에 prompt_too_long(규칙 rw-ctx-1). 이 손잡이는 출력 글을 바꾸지 않지만 빠지는 기록이 달라지므로 판 문자열에 붙인다.
    *kill_after = n 번째 generate 호출이 끝난 뒤 프로세스를 SIGKILL 로 죽임(샤드 단위 재개 시험 — v1 16.6 GPU-h 사고)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
from collections.abc import Mapping, Sequence
from typing import Any

from .. import consts as K
from . import Gen

FAKE_VERSION = "fake-1"
FAULT_ENV = "PMODEL_RESPGEN_FAKE_FAULT"
_GOLD = re.compile(r"\[정답\]\n(답:[^\n]*)")
OK_RATIONALE = "주어진 근거와 문제의 사실을 바탕으로 정답을 골랐다."
#: 가짜 문맥 상한(글자) — 실모델(Qwen3-4B 40,960 토큰)과 같은 수를 기본으로(시험 fixture 는 넘지 않음)
FAKE_MAX_MODEL_LEN = 40960


def _faults() -> dict[str, Any]:
    raw = os.environ.get(FAULT_ENV, "").strip()
    if not raw:
        return {}
    v = json.loads(raw)
    if not isinstance(v, dict):
        raise ValueError(f"{FAULT_ENV} 는 JSON 객체여야 합니다")
    return v


def _wrong(line: str) -> str:
    """정답 줄을 틀린 답으로 — 한 글자 보기 문자면 다음 글자, 그 밖은 앞에 「아님」을 붙임."""
    ans = line.split(":", 1)[1].strip()
    if len(ans) == 1 and "A" <= ans <= "Y":
        return f"답: {chr(ord(ans) + 1)}"
    return f"답: 아님 {ans}"


class FakeEngine:
    name = "fake"

    def __init__(self, *, batch: int, seed: int) -> None:
        self.batch, self.seed = batch, seed
        self._faults = _faults()
        self._calls = 0

    def versions(self) -> dict[str, str]:
        v = FAKE_VERSION
        shaping = {
            k: x for k, x in self._faults.items() if not k.startswith("*") or k == "*max_model_len"
        }  # *kill_after 는 출력을 바꾸지 않음(재개 시험이 같은 키로 이어 받게)
        if shaping:
            blob = json.dumps(shaping, sort_keys=True, ensure_ascii=False)
            v += "+fault:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]
        return {"fake": v}

    def info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.versions()["fake"],
            "batch": self.batch,
            "max_new_tokens": K.RW_MAX_NEW_V1,
            "batch_invariant": True,  # 결정적 — 배치 구성과 무관
        }

    def render(self, messages: Sequence[Mapping[str, str]]) -> str:
        body = "".join(f"<|{m['role']}|>\n{m['content']}\n" for m in messages)
        return body + "<|assistant|>\n<think>\n\n</think>\n\n"

    def count_tokens(self, text: str) -> int:
        return len(text)  # 가짜 토큰 = 글자

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [self.count_tokens(t) for t in texts]

    def count_prompts(self, prompts: Sequence[str]) -> list[int]:
        return [self.count_tokens(t) for t in prompts]

    def max_model_len(self) -> int:
        return int(self._faults.get("*max_model_len", FAKE_MAX_MODEL_LEN))

    def generate(self, items: Sequence[tuple[str, str]]) -> list[Gen]:
        out = []
        lim = self.max_model_len()
        for rid, prompt in items:
            # 실엔진(vLLM)과 같이 문맥 상한을 넘는 프롬프트는 배치 전체를 거부(019 사고 재현 — 도구가 미리 걸러야 함)
            if self.count_tokens(prompt) > lim:
                raise ValueError(
                    f"VLLMValidationError(가짜): maximum context length is {lim} tokens — prompt {rid} has {self.count_tokens(prompt)}"
                )
            m = _GOLD.search(prompt)
            line = m.group(1).strip() if m else "답: ?"
            mode = self._faults.get(rid)
            trunc = False
            if mode == "no_line":
                text = OK_RATIONALE
            elif mode == "wrong":
                text = f"{OK_RATIONALE}\n{_wrong(line)}"
            elif mode == "long":
                text = "첫째 문장이다. 둘째 문장이다. 셋째 문장이다. 넷째 문장이다.\n" + line
            elif mode == "english":
                text = f"The answer follows directly from the given evidence and facts.\n{line}"
            elif mode == "think":
                text = f"<think>먼저 근거를 살핀다.</think>\n{OK_RATIONALE}\n{line}"
            elif mode == "think_open":
                text = f"<think>먼저 근거를 살핀다. {OK_RATIONALE}\n{line}"
            elif mode == "truncated":
                text, trunc = f"{OK_RATIONALE}\n{line}", True
            elif mode == "trailing":
                text = f"{OK_RATIONALE}\n{line}\n덧붙여 설명한다."
            elif mode == "blank_left":
                text = f"조문은 ＿＿ 이내에 하도록 정한다.\n{line}"
            elif mode == "no_answer_in_evidence":
                text = f"조문은 일정한 기간 안에 하도록 정한다.\n{line}"
            elif mode == "empty_evidence":
                text = line
            else:
                # 근거에 답 글을 담음(빈칸 과제 근거 규칙 rw-evidence-1 을 통과하는 정상 꼴 — D2-0654 ①)
                ans = line.split(":", 1)[1].strip()
                text = f"{OK_RATIONALE} 근거의 값은 「{ans}」이다.\n{line}"
            out.append(Gen(text, self.count_tokens(text), trunc))
        self._calls += 1
        kill = self._faults.get("*kill_after")
        if isinstance(kill, int) and self._calls >= kill:
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def nll(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        """가짜 음의 로그 우도 — completion 글의 sha 에서 나온 0.5~2.5 의 결정적 값(뜻 없음 — engine.name = fake 로 표시)."""
        return [
            round(0.5 + int(hashlib.sha256(c.encode("utf-8")).hexdigest()[:8], 16) % 2000 / 1000, 6)
            for _p, c in pairs
        ]

    def close(self) -> None:
        return None
