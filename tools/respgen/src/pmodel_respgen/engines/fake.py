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

판 3(selfrw·selfgen — generate_ids): 가짜 토큰 = 글자(렌더 글의 코드포인트 목록), BOS 접두 없음. 출력 상한 = 띄울 때 준 max_new(글자 — 넘으면
잘라서 truncated). 프롬프트 꼴로 갈림 — srw-prompt-1 답 줄 꼴([정답] 줄을 읽어 「풀이 두 줄 + 답: <정답>」) · 자유 글 꼴([참고 답] 을 그대로
옮긴 「다시 쓴 답이다.」 + 참고 답) · 그 밖(자기 생성 — 사용자 글 길이를 적은 한 문장). 고장 손잡이(같은 환경 변수, 기록 id 로):
    no_line · wrong · think(내용 있는 생각 칸) · think_empty(빈 생각 칸 — 지운 뒤 통과) · think_tag(글 안 <think>내용</think>) · truncated · empty
    · drop_number(자유 글의 숫자를 지움) · english · trailing(답 줄 뒤 글) · new_article(근거에 없는 제99조) · long(아주 긴 글 — seq_over)
    · 판 4: hidden_cite(「제공된 근거 자료를 살펴보면」) · passage_cite(「위 지문에 따르면」) · below_material(「아래 자료를 보면」) — srw-cite-1
판 4 보강(selfrw 모드 rejection — §26): 프롬프트가 사용자 턴 그대로라 가짜 엔진은 정답을 모른다(실모델과 같은 재료 — 정답을 프롬프트 밖에서 받지 않음).
    손잡이가 없으면 자기 생성 꼴 한 문장(답 줄 없음 → no_answer_line). 손잡이 `answer=<답 글>[|<꼴>]` 이면 「풀이 두 줄 + 답: <답 글>」(맞는지 틀리는지는
    시험이 준 답 글로 정함) — 꼴: trailing · english · hidden_cite · passage_cite · below_material(풀이 끝 한 줄) · think · think_empty · think_tag · empty · long · truncated
판 4 보강 2(§28 — 교사 모드): `generate_ids_n(items, n, temperature)`(srj-2) — 손잡이 값이 JSON 목록이면 표본 j 가 그 j 번째(목록보다 길면 마지막) 값,
    글자 하나면 모든 표본이 같은 값. 학생 토크나이저 가짜 `FakeStudent` = 토큰 = UTF-8 바이트(가짜 교사의 글자 셈과 일부러 다름 — seq_over·len_tokens 가
    학생 규칙으로 세는지 시험이 가름). 손잡이 PMODEL_RESPGEN_FAKE_STUDENT=1 이면 실엔진(vllm·openai_http) 교사 run 도 학생 토크나이저를 이 가짜로(시험 전용 —
    엔진 판 사전에 student 칸이 붙어 derivation_key 가 갈림).
판 4 보강 3(§32 — 모드 rejection_rewrite): 한 기록이 1차(사용자 턴 그대로)·2차(srw-prompt-2 — [정답]·[참고 답] 칸)를 모두 지나므로 손잡이 앞에
    `first:` 를 붙이면 그 손잡이는 1차 프롬프트에만 걸리고 2차(재작성 프롬프트)에서는 손잡이 없음과 같다(예: `first:answer=아니오` — 1차 오답 → 2차 정답).
    `first:` 가 없는 손잡이는 지금처럼 두 차 모두에 걸림(그래서 기존 손잡이의 출력은 그대로). 잘림 꼴(truncated)은 `first:` 와 함께 걸리지 않음(잘림 표지는 손잡이 글 전체로 셈).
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
#: 판 4 보강 2 — 학생 토크나이저 가짜(교사 모드 시험)
FAKE_STUDENT_VERSION = "fake-student-1"
FAKE_STUDENT_ENV = "PMODEL_RESPGEN_FAKE_STUDENT"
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


_SRW_ANSWER = re.compile(r"\[정답\]\n([^\n]*)")
_SRW_REF = re.compile(r"\[참고 답\]\n(.*)\Z", re.S)
_USER_BODY = re.compile(r"<\|user\|>\n(.*?)\n<\|assistant\|>", re.S)
#: 판 4 숨은 근거 인용 고장(srw-cite-1 시험) — 답 줄 기록은 풀이 끝에, 자유 글은 글 끝에 한 줄 더함
_CITE_FAULTS = {
    "hidden_cite": "제공된 근거 자료를 살펴보면 조건이 맞다.",  # 꼴 label — 언제나 숨은 글
    "passage_cite": "위 지문에 따르면 그렇다.",  # 꼴 passage — 근거 종류 turn 이면 통과
    "below_material": "아래 자료를 보면 그렇다.",  # 꼴 label — 사용자 턴에 「아래 자료」가 있으면 통과
}


def _self_text(prompt: str, mode: Any) -> tuple[str, tuple[str, ...] | None]:
    """판 3 가짜 출력(결정적) → (글, 생각 칸 목록 | None)."""
    think: tuple[str, ...] | None = None
    solve: str | None = None
    users = _USER_BODY.findall(prompt)
    body_in = (
        users[-1] if users else prompt
    )  # 렌더한 프롬프트에서 마지막 사용자 글만(틀 머리·꼬리를 읽지 않음)
    a = _SRW_ANSWER.search(body_in)
    r = _SRW_REF.search(body_in)
    if isinstance(mode, str) and mode.startswith(
        "first:"
    ):  # 판 4 보강 3 — 1차 프롬프트에만(위 머리말)
        mode = mode[len("first:") :] if a is None and r is None else None
    if isinstance(mode, str) and mode.startswith(
        "answer="
    ):  # 판 4 보강 — rejection 시험 손잡이(위 머리말)
        solve, _bar, rest = mode[len("answer=") :].partition("|")
        mode = rest or None
    if mode == "think":
        think = ("thought\n먼저 문제를 살핀다.",)
    elif mode == "think_empty":
        think = ("thought\n",)
    if solve is not None:  # 거부 표집 — 정답 없이 푼 꼴(답 글은 손잡이가 줌)
        body = "1단계: 문제의 조건을 차례로 살핀다.\n2단계: 문제에 주어진 사실을 그대로 따른다."
        if mode == "english":
            body = "Step one checks the conditions.\nStep two follows the given facts."
        if mode in _CITE_FAULTS:
            body += "\n" + _CITE_FAULTS[mode]
        text = f"{body}\n답: {solve}"
        if mode == "trailing":
            text += "\n덧붙여 설명한다."
    elif a is not None:  # 자기 재작성 — 답 줄 기록
        ans = a.group(1).strip()
        # 판 4: 「참고 풀이」를 글에 쓰면 srw-cite-1 에 걸리므로 정상 출력은 숨은 글을 가리키지 않음(실모델에 바라는 꼴)
        body = "1단계: 문제의 조건을 차례로 살핀다.\n2단계: 문제에 주어진 사실을 그대로 따른다."
        if mode == "wrong":
            ans = _wrong(f"답: {ans}").split(":", 1)[1].strip()
        if mode == "english":
            body = "Step one checks the conditions.\nStep two follows the given facts."
        if mode == "new_article":
            body += "\n가상법 제99조도 함께 본다."
        if mode in _CITE_FAULTS:
            body += "\n" + _CITE_FAULTS[mode]
        text = body if mode == "no_line" else f"{body}\n답: {ans}"
        if mode == "trailing":
            text += "\n덧붙여 설명한다."
    elif r is not None:  # 자기 재작성 — 자유 글 기록(참고 답을 옮김)
        ref = r.group(1).rstrip()
        if mode == "drop_number":
            ref = re.sub(r"\d", "", ref)
        text = f"다시 쓴 답이다.\n{ref}"
        if mode == "english":
            text = "This is a rewritten answer without the original facts."
        if mode == "new_article":
            text += "\n가상법 제99조도 함께 본다."
        if mode in _CITE_FAULTS:
            text += "\n" + _CITE_FAULTS[mode]
    else:  # 자기 생성
        text = f"자기 생성 응답이다. 질문 글은 {len(body_in)} 글자이다."
    if mode == "think_tag":
        text = f"<think>먼저 살핀다.</think>\n{text}"
    if mode == "empty":
        text = "  \n"
    if mode == "long":
        text = text + "\n" + "긴 풀이를 이어 쓴다. " * 200
    return text, think


class FakeEngine:
    name = "fake"

    def __init__(
        self,
        *,
        batch: int,
        seed: int,
        max_new: int | None = None,
        max_model_len: int | None = None,
    ) -> None:
        self.batch, self.seed = batch, seed
        self.max_new = K.RW_MAX_NEW_V1 if max_new is None else int(max_new)
        #: RG-ctx(D2-0960) — 파라미터 engine_max_model_len(실엔진의 vllm.LLM max_model_len 자리). 주면 손잡이 *max_model_len(가짜 「모델 config」 값)보다 앞섬
        self._ctx = None if max_model_len is None else int(max_model_len)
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
            "max_new_tokens": self.max_new,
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
        if self._ctx is not None:
            return self._ctx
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

    # ── 판 3(selfrw·selfgen) ──────────────────────────────────────────────

    def render_ids(self, conversations: Sequence[Sequence[Mapping[str, str]]]) -> list[list[int]]:
        return [[ord(c) for c in self.render(m)] for m in conversations]

    def chat_lens(self, conversations: Sequence[Sequence[Mapping[str, str]]]) -> list[int]:
        return [
            len("".join(f"<|{m['role']}|>\n{m['content']}\n" for m in c)) for c in conversations
        ]

    def generate_ids(self, items: Sequence[tuple[str, Sequence[int]]]) -> list[Gen]:
        out = []
        lim = self.max_model_len()
        for rid, ids in items:
            if (
                len(ids) > lim
            ):  # 실엔진과 같이 문맥 상한을 넘는 프롬프트는 거부(도구가 미리 걸러야 함)
                raise ValueError(
                    f"VLLMValidationError(가짜): maximum context length is {lim} tokens — prompt {rid}"
                )
            prompt = "".join(chr(i) for i in ids)
            fm = self._faults.get(rid)
            text, think = _self_text(prompt, fm)
            trunc = fm == "truncated" or (
                isinstance(fm, str) and fm.startswith("answer=") and fm.endswith("|truncated")
            )
            if len(text) > self.max_new:
                text, trunc = text[: self.max_new], True
            out.append(Gen(text, len(text), trunc, think))
        self._calls += 1
        kill = self._faults.get("*kill_after")
        if isinstance(kill, int) and self._calls >= kill:
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def generate_ids_n(
        self, items: Sequence[tuple[str, Sequence[int]]], n: int, temperature: float
    ) -> list[list[Gen]]:
        """판 4 보강 2 srj-2 — 문항마다 n 개. 손잡이 값이 목록이면 표본 j = 그 j 번째(넘으면 마지막) — 온도는 가짜 출력에 쓰지 않음(결정적)."""
        out: list[list[Gen]] = []
        lim = self.max_model_len()
        for rid, ids in items:
            if len(ids) > lim:
                raise ValueError(
                    f"VLLMValidationError(가짜): maximum context length is {lim} tokens — prompt {rid}"
                )
            prompt = "".join(chr(i) for i in ids)
            fv = self._faults.get(rid)
            got = []
            for j in range(int(n)):
                fm = (fv[min(j, len(fv) - 1)] if fv else None) if isinstance(fv, list) else fv
                text, think = _self_text(prompt, fm)
                trunc = fm == "truncated" or (
                    isinstance(fm, str) and fm.startswith("answer=") and fm.endswith("|truncated")
                )
                if len(text) > self.max_new:
                    text, trunc = text[: self.max_new], True
                got.append(Gen(text, len(text), trunc, think))
            out.append(got)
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


class FakeStudent:
    """판 4 보강 2(§28.2) — 학생 토크나이저 가짜: 토큰 = UTF-8 바이트(가짜 교사 FakeEngine 의 글자 셈과 다름). 렌더 꼴은 FakeEngine 과 같음(생성 머리 없음)."""

    name = "fake-student"

    def version(self) -> str:
        return FAKE_STUDENT_VERSION

    def count_many(self, texts: Sequence[str]) -> list[int]:
        return [len(t.encode("utf-8")) for t in texts]

    def chat_lens(self, conversations: Sequence[Sequence[Mapping[str, str]]]) -> list[int]:
        return [
            len("".join(f"<|{m['role']}|>\n{m['content']}\n" for m in c).encode("utf-8"))
            for c in conversations
        ]

    def close(self) -> None:
        return None
