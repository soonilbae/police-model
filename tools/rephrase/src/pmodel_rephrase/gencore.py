# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M)
"""생성 도구 공용 코어 — 엔진(`openai_http`·`fake`) · 호출 장부(열쇠·시드·캐시·기록) · 하네스(deepagents 생성·판정 에이전트) ·
단위 상태 기계 · 정리 `clean-gen-1` · 인용 재대조 · 산출물 쓰기. 계약: docs/design/generation-common.md §G3~§G9.

rephrase 가 정본이고 qagen 이 **바이트 같은 사본**을 둔다(도구끼리 import 하지 않음 — factcheck.py 와 같은 규칙, 시험 RP-10).
langchain·deepagents·httpx 는 쓰는 함수 안에서만 import 한다 — 순수 함수(정리·인용·열쇠·compare)는 메인 환경에서도 돈다.

설계 선택(문서와 다른 곳은 README 「계약과 다르게 한 곳」): 에이전트용 LangChain 모델은 `ChatOpenAI` 대신 호출 장부를 지나는 얇은
`GenChatModel` — ChatOpenAI 는 `reasoning_content` 를 버려서 원응답 기록·생각 샘 탐지가 안 되고(하네스 조사 §1 ④), 캐시·시드·기록을
한 자리(`CallLedger.call`)에 두려면 전송을 우리가 쥐어야 한다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time
import uuid
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _frame as F
from . import factcheck as FC
from ._vendor import manifest as M

GENCORE_VERSION = "gc-1"
CLEAN_RULE = "clean-gen-1"
CELLS = ("gen", "judge", "roundtrip", "probe")

# ── 용도(purpose) 등록표 — 상태 기계·엔진·호출 장부·캐시·기록·판정 에이전트 틀은 용도 무관 공용이고, 용도마다 바뀌는 것은 PurposeSpec 한 자리에 꽂는다.
#    지금 열린 용도는 cpt 하나. sft·rl·bench 는 이름만 예약(「아직 열지 않음」 오류) — 기능은 구현하지 않음.
PURPOSES_OPEN = ("cpt",)
PURPOSES_RESERVED = ("sft", "rl", "bench")


@dataclass(frozen=True)
class PurposeSpec:
    """용도마다 바뀌는 것(조율자 지시 2026-11-12). 공용 코드는 이 값을 통해서만 용도를 안다.

    gen_skills(stratum, style)·judge_skills(stratum) = skill 이름 묶음 · c1_checks = 1차 검사 id 목록 · judge_rubric = 판정 기준 skill 이름(머리) ·
    record_builder = 채택 결과 → 산출 레코드 · output_type = 산출 타입 이름 · exact_answer = 정답을 코드가 원문에서 고정하는 엄밀 용도인가 ·
    dialogue = 대화 틀(messages)이 있는 레코드인가 · human_audit = 사람 감사(감사 시트·판정 반입)를 요구하나."""

    name: str
    gen_skills: Callable[..., list[str]]
    judge_skills: Callable[..., list[str]]
    c1_checks: tuple[str, ...]
    judge_rubric: str
    record_builder: Callable[..., dict[str, Any]]
    output_type: str
    exact_answer: bool = False
    dialogue: bool = False
    human_audit: bool = True


_PURPOSES: dict[str, PurposeSpec] = {}


def check_purpose(name: str | None) -> str | None:
    """용도 이름을 닫힌 목록으로 검사. None = 해당 없음(통과). 예약된 이름은 purpose_not_open, 모르는 이름은 param_invalid."""
    if name is None or name in PURPOSES_OPEN:
        return name
    if name in PURPOSES_RESERVED:
        raise GenError(
            "purpose_not_open",
            f"용도 {name!r} 는 아직 열지 않았습니다(지금 열린 용도: {', '.join(PURPOSES_OPEN)})",
            "params.implemented",
        )
    raise GenError(
        "param_invalid",
        f"모르는 용도 {name!r} — 닫힌 목록: {', '.join(PURPOSES_OPEN + PURPOSES_RESERVED)}",
        "params.schema",
    )


def register_purpose(spec: PurposeSpec) -> None:
    """도구가 자기 용도를 꽂는 자리 — 열린 목록 밖의 이름은 등록도 못 함."""
    check_purpose(spec.name)
    _PURPOSES[spec.name] = spec


def purpose_spec(name: str) -> PurposeSpec:
    check_purpose(name)
    try:
        return _PURPOSES[name]
    except KeyError:
        raise GenError(
            "internal_error", f"용도 {name!r} 가 이 도구에 등록되지 않았습니다", "purpose"
        ) from None


#: deepagents 가 기본으로 주는 도구 — 하네스 판(HarnessProfile)으로 모두 뺀다(생성 공통 §G6.1). delete 는 0.7.32 에서 확인.
DEFAULT_AGENT_TOOLS = (
    "ls",
    "read_file",
    "write_file",
    "edit_file",
    "delete",
    "glob",
    "grep",
    "execute",
    "write_todos",
    "task",
)
PROFILE_KEY = "pmodel-gen"
#: 판정 칸·왕복·망침 표본 칸 샘플링(계약 상수 — 생성 공통 §G5.3)
JUDGE_SAMPLING = {
    "temperature": 0,
    "top_p": 1,
    "max_tokens": 2048,
}  # 2026-11-12 1024 → 2048: 판정 답이 인용 여럿으로 잘림(파일럿)
RJ_REASONS_V1 = (
    "meaning_changed",
    "fact_added",
    "fact_dropped",
    "condition_changed",
    "scope_changed",
    "law_text_altered",
    "unsupported_claim",
    "unnatural_korean",
    "other",
)
QJ_REASONS_V1 = (
    "not_answerable",
    "multiple_answers",
    "condition_changed",
    "context_dependent",
    "answer_leak",
    "wrong_answer",
    "unnatural_korean",
    "other",
)
BOILERPLATE_HEADS_V1 = (
    r"^\s*(?:다음은|아래는|아래와 같이)[^\n]{0,60}(?:다시\s?(?:쓴|작성한|서술한)|다르게\s?(?:쓴|작성한)|재서술한|바꾼|변환한)[^\n]{0,30}(?:글|문장|내용|결과)?(?:입니다|이다|이에요|[.:])?\s*:?\s*$",
    r"^\s*(?:네[,.]?\s*)?(?:알겠습니다|물론입니다|좋습니다)[^\n]{0,40}$",
    r"^\s*(?:Here is|Here's|Sure)[^\n]{0,80}:?\s*$",
)
BOILERPLATE_TAILS_V1 = (
    r"^\s*(?:이상입니다|이상이다|이상입니다\.)\s*$",
    r"^\s*(?:위와 같이|위처럼)[^\n]{0,60}(?:작성하였습니다|작성했습니다|다시 썼습니다|바꾸었습니다|바꿨습니다)[.]?\s*$",
    r"^\s*(?:도움이 되(?:었|셨)기를|필요하(?:시면|면))[^\n]{0,60}$",
)
ANNOTATION_MARKS_V1 = (
    r"※",
    r"참고\s*:",
    r"\[참고\]",
    r"\(참고",
    r"주\s*:",
    r"주\)",
    r"\*\s*참고",
    r"Note\s*:",
    r"\(설명\s*:",
    r"\(편집자",
    r"\(생성",
    r"\(원문에",
)
_REFUSAL = re.compile(
    r"(?:죄송|미안)[^\n]{0,30}(?:수 없|못|어렵|불가)|(?:도와\s?드릴 수 없|제공해\s?드릴 수 없|답변\s?(?:드리기|할 수) 어렵|작성할 수 없|다시 쓸 수 없)|"
    r"I(?:'m| am) sorry|I can(?:'|no)t|I cannot|As an AI"
)
_THINK_TAG = re.compile(r"<\|?/?think\|?>|<\|?/?thinking\|?>", re.I)
_EMPTY_FORM = re.compile(
    r"^\s*(?:\[[^\]\n]{1,30}\]|(?:원문|텍스트|내용)(?:\s*(?:없음|생략|여기))?|\(?생략\)?|\.{3}|…|N/A|없음)\s*$"
)


# ───────────────────────────── 기본 ─────────────────────────────


def canonical(obj: Any) -> str:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def sha_hex(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


class GenError(Exception):
    """도구 오류(run 전체) — error 는 tool.toml [errors] 의 이름."""

    def __init__(self, error: str, message: str, item: str | None = None) -> None:
        super().__init__(message)
        self.error, self.message, self.item = error, message, item or error


class TransportFailure(Exception):  # noqa: N818 — 이름은 계약 문안(생성 공통 §G3)의 「전송 결함」
    """단위 하나의 전송 결함 — kind ∈ transport | http_4xx. 단위 상태 gen_failed 로 내림(run 은 계속)."""

    def __init__(self, kind: str, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.kind, self.status = kind, status


def seed_for(
    tool: str,
    base_seed: int,
    unit_id: str | None,
    assignment: str,
    attempt: int,
    cell: str,
    turn: int,
) -> int:
    """생성 공통 §G4.2 — 호출마다 시드(vLLM 요청별 seed)."""
    raw = f"gen:{tool}:{base_seed}:{unit_id}:{assignment}:{attempt}:{cell}:{turn}"
    return int(sha_hex(raw)[:8], 16)


def norm_cmp(s: str) -> str:
    """원문 대조용 — NFC + 공백 한 칸."""
    return FC.norm_ws(s)


# ───────────────────────────── 끝점 ─────────────────────────────


@dataclass(frozen=True)
class EndpointInfo:
    url: str
    key_env: str
    model: str
    max_len: int
    max_concurrency: int = 8
    timeout_s: float = 300.0

    @property
    def key(self) -> str | None:
        return os.environ.get(self.key_env) or None


def endpoint_from_env(env: Mapping[str, str] | None = None) -> EndpointInfo:
    """spine 이 넘기는 끝점 표 `PMODEL_ENDPOINT`(JSON — url·key_env·model·max_len·max_concurrency·timeout_s, 키 값 없음). 없으면 endpoint_not_declared."""
    env = os.environ if env is None else env
    raw = env.get("PMODEL_ENDPOINT")
    if not raw:
        raise GenError(
            "endpoint_not_declared",
            '이 모델의 끝점 표가 이 기계 설정에 없습니다 — env PMODEL_ENDPOINT(spine 이 pmodel.toml [endpoints."<등록부 이름>"] 에서 넘김)가 비었습니다',
            "endpoint.declared",
        )
    try:
        d = json.loads(raw)
        info = EndpointInfo(
            url=str(d["url"]),
            key_env=str(d["key_env"]),
            model=str(d["model"]),
            max_len=int(d["max_len"]),
            max_concurrency=int(d.get("max_concurrency", 8)),
            timeout_s=float(d.get("timeout_s", 300)),
        )
    except (ValueError, KeyError, TypeError) as e:
        raise GenError(
            "endpoint_not_declared",
            f"PMODEL_ENDPOINT 를 읽지 못합니다({type(e).__name__}) — url·key_env·model·max_len 필요",
            "endpoint.declared",
        ) from e
    if info.max_concurrency < 1:
        raise GenError("endpoint_not_declared", "max_concurrency 는 1 이상", "endpoint.declared")
    return info


# ───────────────────────────── 엔진 ─────────────────────────────


@dataclass
class EngineResult:
    raw: dict[str, Any]
    status: int
    tries: int
    latency_ms: list[float]


class Engine:
    name = "engine"
    version = "0"

    async def chat(self, body: dict[str, Any]) -> EngineResult:  # pragma: no cover - 인터페이스
        raise NotImplementedError

    async def get_json(self, path: str) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError

    async def close(self) -> None:
        return None


def _tool_names(body: Mapping[str, Any]) -> list[str]:
    return [t["function"]["name"] for t in body.get("tools") or []]


def _vq_args(body: Mapping[str, Any], q: str) -> dict[str, Any]:
    """verify_quote 도구 인자 — 스키마가 `quotes`(목록, 판 2.4)면 목록으로, 아니면 옛 `quote`."""
    for t in body.get("tools") or []:
        f = t["function"]
        if f["name"] == "verify_quote" and "quotes" in (f.get("parameters") or {}).get(
            "properties", {}
        ):
            return {"quotes": [q]}
    return {"quote": q}


def _user_text(body: Mapping[str, Any]) -> str:
    for m in reversed(body["messages"]):
        if m["role"] == "user":
            return str(m.get("content") or "")
    return ""


def _between(s: str, a: str, b: str) -> str:
    i = s.find(a)
    if i < 0:
        return ""
    j = s.find(b, i + len(a))
    return s[i + len(a) : j if j >= 0 else len(s)].strip("\n")


@dataclass
class FakeKnobs:
    """fake 엔진 손잡이 — cell → 방식(문자열 또는 attempt 별 목록) · 단위 이름 일부가 들면 그 단위만 · 전송 오류·끝점 중단 흉내.

    gen 방식: faithful(기본)·drop_number·swap_boundary·flip_polarity·annotate·head_tail·refuse·empty·length·think·no_final·bad_json·new_entity·tool_use·long_reasoning
    judge 방식: judge-follows(기본)·pass·fail·bad_quote·no_quote·incomplete·bad_reason
    문답 생성(qagen) gen 방식: faithful·leak·context·metadata·no_span·answer_in_question·chinese·new_entity·refuse·empty·length·think·bad_json·no_final·tool_use · roundtrip 방식: echo(기본)·wrong·blank
    transport[unit 일부] = transport | http_4xx | auth (그 단위의 모든 호출) | transport_after_gen (생성 칸 뒤 왕복·판정 칸만) · die_after_sent = 보낸 호출 수가 이만큼이면 프로세스를 죽임(재개 시험)."""

    gen: Any = "faithful"
    judge: Any = "judge-follows"  # 후보가 원문과 숫자·경계어·극성이 다르면 fail, 같으면 pass(망침 표본 시험이 의미를 갖게)
    roundtrip: Any = "echo"
    by_unit: dict[str, dict[str, Any]] = field(default_factory=dict)
    transport: dict[str, str] = field(default_factory=dict)
    die_after_sent: int | None = None
    reasoning_always: bool = False

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> FakeKnobs:
        raw = (os.environ if env is None else env).get("PMODEL_FAKE_KNOBS")
        return cls(**json.loads(raw)) if raw else cls()

    def mode(self, cell: str, unit_id: str, attempt: int) -> str:
        v: Any = getattr(self, cell, "faithful")
        for part, over in self.by_unit.items():
            if part in unit_id and cell in over:
                v = over[cell]
        if isinstance(v, list):
            v = v[min(attempt, len(v) - 1)]
        return str(v)


class FakeEngine(Engine):
    """시험용 — 응답은 요청(과 손잡이)만의 결정적 함수. 네트워크 없음. 원문은 사용자 메시지의 <원문>…</원문> 에서, 후보는 <후보>…</후보> 에서 읽음.

    문답 생성(qagen)용 대역: 생성 요청에 <정답 구절>·<정답 문장> 이 있으면 질문·진술을 지어 내고, 왕복 요청(<질문>)에는 질문에서 정답을 되짚어 답하며,
    판정 요청의 후보가 「질문:/진술:」 꼴이면 질문 판정으로 답함(손잡이 이름은 FakeKnobs 설명)."""

    name = "fake"
    version = "fake-1"

    def __init__(self, knobs: FakeKnobs | None = None, *, served_model: str = "fake-model") -> None:
        self.knobs = knobs or FakeKnobs()
        self.served_model = served_model
        self.sent = 0
        self.seen_bodies: list[dict[str, Any]] = []

    async def get_json(self, path: str) -> dict[str, Any]:
        if path.rstrip("/").endswith("models"):
            return {"data": [{"id": self.served_model, "max_model_len": 32768}]}
        return {"version": "fake"}

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        self.sent += 1
        self.seen_bodies.append(body)
        if self.knobs.die_after_sent is not None and self.sent > self.knobs.die_after_sent:
            os._exit(77)  # 일부러 죽임 — 재개 시험(어떤 정리도 하지 않음)
        user = _user_text(body)
        uid = _between(user, "조각 id:", "\n").strip()
        attempt = 1 if "[재시도 피드백]" in user else 0
        cell = "judge" if "<후보>" in user else ("roundtrip" if "<질문>" in user else "gen")
        for part, kind in self.knobs.transport.items():
            if part in uid:
                if kind == "transport_after_gen" and cell == "gen":
                    continue  # 생성 칸은 멀쩡하고 왕복·판정 칸에서만 전송 오류(2차 칸의 전송 결함 시험)
                if kind == "auth":
                    raise AuthFailure("fake auth failure")
                raise TransportFailure(
                    "http_4xx" if kind == "http_4xx" else "transport", f"fake {kind}"
                )
        msg, finish, reasoning = self._answer(body, user, uid, attempt, cell)
        raw = {
            "id": "chatcmpl-fake-" + sha_hex(canonical(body))[:12],
            "object": "chat.completion",
            "model": body["model"],
            "system_fingerprint": "fake",
            "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
            "usage": {
                "prompt_tokens": max(1, len(canonical(body["messages"])) // 2),
                "completion_tokens": max(
                    1,
                    len(str(msg.get("content") or "")) // 2 + 8 * len(msg.get("tool_calls") or []),
                ),
            },
        }
        if reasoning or self.knobs.reasoning_always:
            msg["reasoning_content"] = reasoning or "생각 중…"
        return EngineResult(raw=raw, status=200, tries=1, latency_ms=[1.0])

    # ── 응답 지음
    def _answer(
        self, body: dict[str, Any], user: str, uid: str, attempt: int, cell: str
    ) -> tuple[dict[str, Any], str, str]:
        tools = _tool_names(body)
        if "ping" in tools:  # 끝점 0번 검사(도구 호출) 고정 요청
            return self._call("ping", {}, 0, tools), "tool_calls", ""
        final = next(
            (t for t in tools if t in ("RephraseOut", "JudgeOut", "QuestionOut", "StatementOut")),
            None,
        )
        n_tool_msgs = sum(1 for m in body["messages"] if m["role"] == "tool")
        if cell == "judge":
            mode = self.knobs.mode("judge", uid, attempt)
            src = _between(user, "<원문>", "</원문>")
            cand = _between(user, "<후보>", "</후보>")
            qa = self._qa_candidate(cand)
            if qa is not None:  # 문답 후보 — 원문 대신 정답 구절 둘레를 인용 재료로
                if mode == "judge-follows":
                    mode, why = self._qa_judge(src, qa)
                else:
                    why = "other"
                if mode == "incomplete":
                    return self._call("read_source", {}, n_tool_msgs, tools), "tool_calls", ""
                q = self._qa_quote(src, qa)
                if (
                    n_tool_msgs == 0
                    and "verify_quote" in tools
                    and mode in ("pass", "bad_quote", "no_quote", "fail")
                ):
                    return (
                        self._call("verify_quote", _vq_args(body, q), n_tool_msgs, tools),
                        "tool_calls",
                        "",
                    )
                return (
                    self._finish(final, self._judge_out(mode, src, q=q, why=why), body),
                    "stop",
                    "",
                )
            if mode == "judge-follows":
                mode = (
                    "pass"
                    if norm_cmp(cand) == norm_cmp(self.faithful(src)) or self._close(src, cand)
                    else "fail"
                )
            if mode == "incomplete":
                return self._call("read_source", {}, n_tool_msgs, tools), "tool_calls", ""
            if (
                n_tool_msgs == 0
                and "verify_quote" in tools
                and mode in ("pass", "bad_quote", "no_quote", "fail")
            ):
                q = norm_cmp(src)[:20]
                return (
                    self._call("verify_quote", _vq_args(body, q), n_tool_msgs, tools),
                    "tool_calls",
                    "",
                )
            out = self._judge_out(mode, src)
            return self._finish(final, out, body), "stop", ""
        if cell == "roundtrip":
            mode = self.knobs.mode("roundtrip", uid, attempt)
            ans = self._qa_roundtrip(mode, _between(user, "<원문>", "</원문>"), user)
            return {"role": "assistant", "content": canonical({"answer": ans})}, "stop", ""
        if "<원문>" not in user:  # 끝점 0번 검사의 고정 요청 — 손잡이와 무관하게 평범하게 답함
            return {"role": "assistant", "content": canonical({"answer": "ok"})}, "stop", ""
        mode = self.knobs.mode("gen", uid, attempt)
        src = _between(user, "<원문>", "</원문>")
        if "<정답 구절>" in user:  # 문답 생성 칸(qagen) — 질문·진술을 지음
            return self._qa_gen(mode, user, final, n_tool_msgs, tools, body)
        if mode == "tool_use" and final and n_tool_msgs == 0 and "read_neighbor" in tools:
            return (
                self._call("read_neighbor", {"which": "prev"}, n_tool_msgs, tools),
                "tool_calls",
                "",
            )
        if mode == "tool_use" and final and n_tool_msgs == 1 and "check_draft" in tools:
            return self._call("check_draft", {"text": src}, n_tool_msgs, tools), "tool_calls", ""
        if mode == "no_final" and final:
            return (
                self._call("read_neighbor", {"which": "next"}, n_tool_msgs, tools),
                "tool_calls",
                "",
            )
        text = self.gen_text(mode, src)
        finish = "length" if mode == "length" else "stop"
        reasoning = "차근차근 생각하면…" if mode in ("think", "long_reasoning") else ""
        if mode == "refuse":
            text = "죄송하지만 이 글은 다시 쓸 수 없습니다."
        if mode == "bad_json":
            return {"role": "assistant", "content": '{"text": '}, finish, reasoning
        if final:
            return self._finish(final, {"text": text}, body), finish, reasoning
        return {"role": "assistant", "content": canonical({"text": text})}, finish, reasoning

    # ── 문답(qagen) 대역 — 응답은 요청 글만의 결정적 함수
    @staticmethod
    def _qa_prefix(user: str) -> str:
        title = _between(user, "출처:", "\n").strip()
        return f"{title}에 따를 때, " if title else ""

    def _qa_gen(
        self,
        mode: str,
        user: str,
        final: str | None,
        n_tool_msgs: int,
        tools: list[str],
        body: dict[str, Any],
    ) -> tuple[dict[str, Any], str, str]:
        span = _between(user, "<정답 구절>", "</정답 구절>").strip()
        sent = _between(user, "<정답 문장>", "</정답 문장>").strip()
        form = _between(user, "꼴:", "\n").strip()
        if (
            form == "list_question"
        ):  # 정답 문장 = 도입 줄 + 항목들 — 질문에는 도입 줄만(항목은 정답)
            sent = sent.split("\n")[0]
        sent = re.sub(r"^[-*]?\s*(?:[①-⑳]|\d{1,3}[.)]|[가-하][.)])?\s*", "", sent)
        prefix = self._qa_prefix(user)
        blank = sent.replace(span, "무엇", 1)
        key = "statement" if form == "truefalse" else "question"
        if form == "truefalse":
            text = prefix + sent
            if mode == "no_span":
                text = "일반적으로 그러하다."
        elif form == "list_question":
            text = f"{prefix}'{sent}' 에 해당하는 항목을 모두 쓰시오."
        else:
            text = f"{prefix}'{blank}'에서 '무엇'에 해당하는 말은 무엇입니까?"
            if mode == "leak":
                text = f"{prefix}'{sent}' 에서 '{span}' 은 무엇을 뜻합니까?"
        if mode == "context":
            text = "이 글에 따르면 " + text
        elif mode == "metadata":
            text = "이 법령의 시행일은 언제입니까?"
        elif mode == "new_entity":
            text += " 제999조에 따라 답하십시오."
        elif mode == "refuse":
            text = "죄송하지만 이 질문은 만들 수 없습니다."
        elif mode == "empty":
            text = "   "
        elif mode == "chinese":
            text = text.replace("무엇", "几条", 1)
        elif mode == "answer_in_question":
            text = f"{text} (답: {span})"
        if mode == "tool_use" and final and n_tool_msgs == 0 and "read_neighbor" in tools:
            return (
                self._call("read_neighbor", {"which": "prev"}, n_tool_msgs, tools),
                "tool_calls",
                "",
            )
        if mode == "tool_use" and final and n_tool_msgs == 1 and "check_question" in tools:
            return (
                self._call("check_question", {"question": text}, n_tool_msgs, tools),
                "tool_calls",
                "",
            )
        if mode == "no_final" and final:
            return (
                self._call("read_neighbor", {"which": "next"}, n_tool_msgs, tools),
                "tool_calls",
                "",
            )
        finish = "length" if mode == "length" else "stop"
        reasoning = "차근차근 생각하면…" if mode in ("think", "long_reasoning") else ""
        if mode == "bad_json":
            return {"role": "assistant", "content": f'{{"{key}": '}, finish, reasoning
        if final:
            return self._finish(final, {key: text}, body), finish, reasoning
        return {"role": "assistant", "content": canonical({key: text})}, finish, reasoning

    @staticmethod
    def _qa_candidate(cand: str) -> dict[str, str] | None:
        """판정 후보 글(질문/진술 + 정답)을 칸으로 — 문답 후보가 아니면 None."""
        m = re.search(r"^(질문|진술):\s*(.*)$", cand, re.M)
        a = re.search(r"^정답(?: 구절)?:\s*(.*)$", cand, re.M)
        if not m or not a:
            return None
        sw = re.search(r"^바꾼 값:.*→\s*(.*)$", cand, re.M)
        return {
            "kind": m.group(1),
            "text": m.group(2).strip(),
            "answer": a.group(1).strip(),
            "swap_to": sw.group(1).strip() if sw else "",
        }

    @staticmethod
    def _qa_quote(src: str, qa: dict[str, str]) -> str:
        s = norm_cmp(src)
        a = norm_cmp(qa["answer"])
        i = s.find(a)
        if i < 0 or not a:
            return s[:20]
        return s[max(0, i - 15) : i + len(a) + 15]

    @staticmethod
    def _qa_judge(src: str, qa: dict[str, str]) -> tuple[str, str]:
        """judge-follows — 정답이 원문에 있고, 질문에 새 값이 없고, 정답이 질문에 새지 않았으면 pass."""
        s, a, q = norm_cmp(src), norm_cmp(qa["answer"]), norm_cmp(qa["text"])
        ok_ans = True if (qa["kind"] == "진술" and a in ("참", "거짓")) else (bool(a) and a in s)
        if not ok_ans:
            return "fail", "wrong_answer"
        if qa["kind"] == "질문" and a in q:
            return "fail", "answer_leak"
        sv = {v.token for v in FC.values(src)}
        sv |= {
            v.token for v in FC.values(qa["swap_to"])
        }  # 거짓 진술은 코드가 바꾼 값이 있는 것이 정상
        if [v.token for v in FC.values(qa["text"]) if v.token not in sv]:
            return "fail", "condition_changed"
        if re.search(r"이 글에 따르면|위 글|본문에 따르면|제시문", qa["text"]):
            return "fail", "context_dependent"
        return "pass", "other"

    @staticmethod
    def _qa_roundtrip(mode: str, src: str, user: str) -> str:
        """왕복 답 대역 — echo = 질문을 만든 규칙(빈칸 꼴·항목 꼴·진술 꼴)을 거꾸로 되짚어 원문에서 정답을 찾음."""
        if mode == "wrong":
            return "정답이 아닌 글"
        if mode == "blank":
            return ""
        q = _between(user, "<질문>", "</질문>").strip()
        m = re.search(r"'(.+?)'에서 '무엇'에 해당하는 말은", q)
        if m:
            pat = re.escape(m.group(1)).replace("무엇", "(?P<a>.+?)", 1)
            hit = re.search(pat, src)
            return hit.group("a") if hit else ""
        m = re.search(r"'(.+?)' 에서 '(.+?)' 은 무엇을 뜻합니까", q)
        if m:
            return m.group(2)
        m = re.search(r"'(.+?)' 에 해당하는 항목을 모두 쓰시오", q)
        if m:
            lead = m.group(1)
            i = src.find(lead)
            if i < 0:
                return ""
            items = []
            for ln in src[i + len(lead) :].split("\n")[1:]:
                if ln.strip() and re.match(r"^\s*(?:[①-⑳]|\d{1,3}[.)]|[가-하][.)]|[-*])\s*", ln):
                    items.append(ln.strip())
                else:
                    break
            return "\n".join(items)
        t = re.sub(
            r"^.{0,40}?에 따를 때,\s*", "", q
        )  # 진술 꼴 — 접두를 걷은 진술이 원문에 그대로 있으면 참
        t = re.sub(r"^[-*]?\s*(?:[①-⑳]|\d{1,3}[.)]|[가-하][.)])?\s*", "", t)
        return "참" if norm_cmp(t) in norm_cmp(src) else "거짓"

    @staticmethod
    def faithful(src: str) -> str:
        return src.strip()

    @staticmethod
    def _close(a: str, b: str) -> bool:
        res = FC.run_checks(
            a,
            b,
            legal_quoted=False,
            only=("rp.numbers", "rp.boundary_pairs", "rp.polarity", "rp.modality", "rp.proviso"),
        )
        return not any(r.failed for r in res)

    def gen_text(self, mode: str, src: str) -> str:
        t = self.faithful(src)
        if mode == "empty":
            return "   "
        if mode == "drop_number":
            return re.sub(r"\d+", "", t, count=1)
        if mode == "swap_boundary":
            for a, b in (("이상", "초과"), ("이하", "미만"), ("이내", "초과")):
                if a in t:
                    return t.replace(a, b, 1)
            return t
        if mode == "flip_polarity":
            return (
                t.replace("한다", "하지 아니한다", 1) if "한다" in t else t + " 그러나 그렇지 않다."
            )
        if mode == "annotate":
            return t + "\n※ 참고: 이 글은 원문을 다시 쓴 것입니다."
        if mode == "head_tail":
            return "다음은 원문을 다시 쓴 글입니다:\n" + t + "\n이상입니다"
        if mode == "new_entity":
            return t + " 제999조에 따른다."
        if (
            mode == "quoted"
        ):  # 법령 quoted_explain 흉내 — 숫자 없는 줄의 앞부분을 「 」 로 인용하고 원문을 그대로 잇는다
            line = next(
                (ln for ln in t.split("\n") if len(ln) >= 24 and not re.search(r"\d", ln)), ""
            )
            quote = re.sub(r"^[-①-⑳\s]+", "", line)[:30]
            return f"핵심 조문은 「{quote}」 이다.\n{t}"
        return t

    def _judge_out(
        self, mode: str, src: str, *, q: str | None = None, why: str = "meaning_changed"
    ) -> dict[str, Any]:
        q = norm_cmp(src)[:20] if q is None else q
        if mode == "pass":
            return {
                "verdict": "pass",
                "reasons": [],
                "quotes": [{"claim": "원문 그대로", "quote": q}],
            }
        if mode == "bad_quote":
            return {
                "verdict": "pass",
                "reasons": [],
                "quotes": [{"claim": "없는 말", "quote": "원문에 없는 문장 ZZZ 가나다라마바사"}],
            }
        if mode == "no_quote":
            return {"verdict": "pass", "reasons": [], "quotes": []}
        if mode == "bad_reason":
            return {
                "verdict": "fail",
                "reasons": ["not_a_reason"],
                "quotes": [{"claim": "x", "quote": q}],
            }
        return {
            "verdict": "fail",
            "reasons": [why],
            "quotes": [{"claim": "뜻이 바뀜", "quote": q}],
        }

    @staticmethod
    def _call(name: str, args: dict[str, Any], turn: int, tools: list[str]) -> dict[str, Any]:
        if name not in tools:
            name = tools[0] if tools else name
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": f"call_fake_{turn}",
                    "type": "function",
                    "function": {"name": name, "arguments": canonical(args)},
                }
            ],
        }

    @staticmethod
    def _finish(final: str | None, out: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
        if final:
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_fake_final",
                        "type": "function",
                        "function": {"name": final, "arguments": canonical(out)},
                    }
                ],
            }
        return {"role": "assistant", "content": canonical(out)}


class AuthFailure(Exception):  # noqa: N818 — 401/403 거절
    """401/403 — run 전체를 멈춤(endpoint_auth_failed)."""


class HttpEngine(Engine):
    """원격 OpenAI 호환 끝점(`/v1/chat/completions`) — 끝점마다 세마포어·시간 초과·같은 호출 그대로 재요청(대기 2·4·8초)."""

    name = "openai_http"

    def __init__(
        self,
        endpoint: EndpointInfo,
        *,
        http_retries: int = 3,
        transport: Any = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        import httpx  # noqa: PLC0415 — 쓰는 곳에서만

        self.endpoint = endpoint
        self.http_retries = http_retries
        self._sem = asyncio.Semaphore(endpoint.max_concurrency)
        self._sleep = sleep or asyncio.sleep
        self.version = f"httpx-{httpx.__version__}"
        headers = {"Content-Type": "application/json"}
        if endpoint.key:
            headers["Authorization"] = f"Bearer {endpoint.key}"
        self._client = httpx.AsyncClient(
            base_url=endpoint.url.rstrip("/") + "/",
            headers=headers,
            timeout=endpoint.timeout_s,
            transport=transport,
            trust_env=False,  # 끝점 하나만 — 환경의 HTTP(S)_PROXY 를 따르지 않음(network.endpoint_only)
        )

    async def get_json(self, path: str) -> dict[str, Any]:
        r = await self._client.get(path.lstrip("/"))
        r.raise_for_status()
        return r.json()

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        import httpx  # noqa: PLC0415

        lat: list[float] = []
        last = ""
        for k in range(self.http_retries + 1):
            t0 = time.monotonic()
            try:
                async with self._sem:
                    r = await self._client.post("chat/completions", json=body)
                lat.append(round((time.monotonic() - t0) * 1000, 1))
            except (httpx.TimeoutException, httpx.TransportError) as e:
                lat.append(round((time.monotonic() - t0) * 1000, 1))
                last = f"{type(e).__name__}"
            else:
                if r.status_code == 200:
                    return EngineResult(raw=r.json(), status=200, tries=k + 1, latency_ms=lat)
                if r.status_code in (401, 403):
                    raise AuthFailure(f"HTTP {r.status_code}")
                if r.status_code in (400, 404, 422):
                    raise TransportFailure("http_4xx", f"HTTP {r.status_code}", r.status_code)
                last = f"HTTP {r.status_code}"
                if not (r.status_code == 429 or 500 <= r.status_code <= 504):
                    raise TransportFailure("http_4xx", last, r.status_code)
            if k < self.http_retries:
                await self._sleep(2 ** (k + 1))
        raise TransportFailure("transport", f"전송 재요청 소진({last})")

    async def close(self) -> None:
        await self._client.aclose()


# ───────────────────────────── 호출 장부 ─────────────────────────────


def normalize_request(req: Mapping[str, Any]) -> dict[str, Any]:
    """열쇠용 요청 — 도구 호출 id 의 난수 부분을 등장 순서 번호로 바꾸고 나머지는 그대로(키 순서는 canonical 이 정렬)."""
    ids: dict[str, str] = {}

    def mapped(i: Any) -> str:
        return ids.setdefault(str(i), f"call_{len(ids)}")

    msgs = []
    for m in req["messages"]:
        m2 = dict(m)
        if m2.get("tool_calls"):
            m2["tool_calls"] = [{**tc, "id": mapped(tc.get("id"))} for tc in m2["tool_calls"]]
        if m2.get("tool_call_id") is not None:
            m2["tool_call_id"] = mapped(m2["tool_call_id"])
        msgs.append(m2)
    return {**req, "messages": msgs}


def call_key(served_model: str, model_name: str, req: Mapping[str, Any]) -> str:
    return "sha256:" + sha_hex(
        canonical(
            {
                "served_model": served_model,
                "model_name": model_name,
                "request": normalize_request(req),
            }
        )
    )


@dataclass
class CallCtx:
    unit_id: str | None
    unit_key: str | None
    attempt: int
    cell: str
    assignment: str = ""


@dataclass
class CallResult:
    raw: dict[str, Any]
    record: dict[str, Any]
    source: str  # sent | partial | reuse


def http_body(req: Mapping[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {"model": req["model"], "messages": req["messages"], "seed": req["seed"]}
    for k in ("tools", "tool_choice", "response_format"):
        if req.get(k) is not None:
            body[k] = req[k]
    body.update(req["sampling"])
    body.update(req.get("extra_body") or {})
    return body


class CallLedger:
    """모델 호출 한 번이 단위 — 열쇠·시드·캐시 조회·원응답 기록(생성 공통 §G4.3). 에이전트 칸과 단일 호출 칸이 같은 `call()` 을 지남."""

    def __init__(
        self,
        engine: Engine,
        *,
        tool: str,
        base_seed: int,
        served_model: str,
        model_name: str,
        partial_dir: Path | None = None,
        reuse_calls: Mapping[str, Mapping[str, Any]] | None = None,
        abort_after: int = 20,
    ) -> None:
        self.engine, self.tool, self.base_seed = engine, tool, base_seed
        self.served_model, self.model_name = served_model, model_name
        self.partial_dir = partial_dir
        self.reuse = dict(reuse_calls or {})
        self.abort_after = abort_after
        self.records: list[dict[str, Any]] = []
        self.counts = Counter()  # sent · cached_partial · cached_reuse
        self.by_unit: dict[str | None, list[str]] = {}
        self._consec_fail = 0
        self._inflight: dict[str, asyncio.Future[CallResult]] = {}
        if partial_dir is not None:
            partial_dir.mkdir(parents=True, exist_ok=True)

    def _partial_path(self, key: str) -> Path | None:
        return (
            None
            if self.partial_dir is None
            else self.partial_dir / (key.split(":", 1)[-1] + ".json")
        )

    async def call(self, request: dict[str, Any], ctx: CallCtx, turn: int) -> CallResult:
        req = dict(request)
        req["seed"] = seed_for(
            self.tool, self.base_seed, ctx.unit_id, ctx.assignment, ctx.attempt, ctx.cell, turn
        )
        key = call_key(self.served_model, self.model_name, req)
        fut = self._inflight.get(key)
        if fut is not None:  # 같은 열쇠 호출이 동시에 날아가는 경우 — 한 번만 보냄
            return await fut
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        self._inflight[key] = fut
        try:
            res = await self._call_uncached(key, req, ctx, turn)
            fut.set_result(res)
            return res
        except BaseException as e:
            fut.set_exception(e)
            fut.exception()  # 아무도 안 기다려도 경고 없이
            raise
        finally:
            self._inflight.pop(key, None)

    async def _call_uncached(
        self, key: str, req: dict[str, Any], ctx: CallCtx, turn: int
    ) -> CallResult:
        pp = self._partial_path(key)
        for src, rec in (("partial", self._read_partial(pp)), ("reuse", self.reuse.get(key))):
            if rec is not None:
                self.counts["cached_" + src] += 1
                return self._finish(
                    CallResult(rec["response"]["raw"], dict(rec), src),
                    ctx,
                    turn,
                    key,
                    remember=False,
                )
        t_start = round(time.time(), 3)
        try:
            res = await self.engine.chat(http_body(req))
        except (TransportFailure, AuthFailure):
            self._consec_fail += 1
            if self._consec_fail >= self.abort_after:
                raise GenError(
                    "endpoint_unavailable",
                    f"연속 전송 실패가 {self._consec_fail} 회 — 끝점에 닿지 못합니다",
                    "endpoint.reachable",
                ) from None
            raise
        self._consec_fail = 0
        self.counts["sent"] += 1
        rec = {
            "call_key": key,
            "unit_key": ctx.unit_key,
            "unit_id": ctx.unit_id,
            "attempt": ctx.attempt,
            "cell": ctx.cell,
            "turn": turn,
            "request": req,
            "response": {"raw": res.raw},
            "http": {"status": res.status, "tries": res.tries, "latency_ms": res.latency_ms},
            "t_start": t_start,
            "cached": False,
        }
        if pp is not None:
            tmp = pp.with_name(pp.name + f".{uuid.uuid4().hex}.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(canonical(rec))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, pp)
        return self._finish(CallResult(res.raw, rec, "sent"), ctx, turn, key, remember=True)

    @staticmethod
    def _read_partial(pp: Path | None) -> dict[str, Any] | None:
        if pp is None or not pp.is_file():
            return None
        try:
            return json.loads(pp.read_text(encoding="utf-8"))
        except ValueError:
            return None  # 깨진 기록은 없는 것으로(다시 보냄)

    def _finish(
        self, r: CallResult, ctx: CallCtx, turn: int, key: str, *, remember: bool
    ) -> CallResult:
        rec = dict(r.record)
        # 장부에 남는 줄 = 원래 호출의 기록(캐시로 재생해도 같은 바이트 — GN-04). 이번 실행의 맥락만 덮음.
        rec["unit_key"], rec["unit_id"], rec["attempt"], rec["cell"], rec["turn"] = (
            ctx.unit_key,
            ctx.unit_id,
            ctx.attempt,
            ctx.cell,
            turn,
        )
        rec["cached"] = False
        self.records.append(rec)
        self.by_unit.setdefault(ctx.unit_id, []).append(key)
        return CallResult(r.raw, rec, r.source)


# ───────────────────────────── 하네스 ─────────────────────────────


@dataclass
class ToolSpec:
    """에이전트 도구 — 순수 파이썬 함수 + JSON 스키마(langchain 없이 지문을 셈). fn(args: dict) -> JSON 가능한 값."""

    name: str
    description: str
    parameters: dict[str, Any]
    fn: Callable[[dict[str, Any]], Any]

    def schema_sha256(self) -> str:
        return sha_hex(
            canonical(
                {"name": self.name, "description": self.description, "parameters": self.parameters}
            )
        )

    def descriptor(self) -> dict[str, str]:
        return {"name": self.name, "schema_sha256": self.schema_sha256()}


@dataclass
class AgentRun:
    structured: dict[str, Any] | None
    status: str  # ok | call_limit | no_structured | tool_leak
    n_calls: int
    call_keys: list[str]
    finish_reasons: list[str]
    reasoning_seen: bool
    completion_tokens: int
    prompt_tokens: int
    tool_names: list[str]
    tool_uses: Counter = field(default_factory=Counter)
    system_prompt_sha256: str = ""
    raws: list[dict[str, Any]] = field(default_factory=list)


def _msg_text(m: Any) -> str:
    t = getattr(m, "text", None)
    if isinstance(t, str):
        return t
    c = m.content
    if isinstance(c, str):
        return c
    return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in c)


def lc_to_openai(messages: Sequence[Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        kind = type(m).__name__
        if kind == "SystemMessage":
            out.append({"role": "system", "content": _msg_text(m)})
        elif kind == "HumanMessage":
            out.append({"role": "user", "content": _msg_text(m)})
        elif kind == "AIMessage":
            d: dict[str, Any] = {"role": "assistant", "content": _msg_text(m) or None}
            if m.tool_calls:
                d["tool_calls"] = [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {"name": tc["name"], "arguments": canonical(tc["args"])},
                    }
                    for tc in m.tool_calls
                ]
            out.append(d)
        elif kind == "ToolMessage":
            out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": _msg_text(m)})
        else:
            raise GenError("internal_error", f"모르는 메시지 종류 {kind}")
    return out


def raw_to_ai(raw: Mapping[str, Any]) -> Any:
    from langchain_core.messages import AIMessage  # noqa: PLC0415

    choice = raw["choices"][0]
    msg = choice["message"]
    calls, bad = [], []
    for tc in msg.get("tool_calls") or []:
        fn = tc["function"]
        try:
            args = json.loads(fn.get("arguments") or "{}")
            if not isinstance(args, dict):
                raise ValueError("arguments 가 객체가 아님")
            calls.append({"name": fn["name"], "args": args, "id": tc["id"], "type": "tool_call"})
        except ValueError as e:
            bad.append(
                {
                    "name": fn.get("name"),
                    "args": fn.get("arguments"),
                    "id": tc.get("id"),
                    "error": str(e),
                    "type": "invalid_tool_call",
                }
            )
    usage = raw.get("usage") or {}
    return AIMessage(
        content=msg.get("content") or "",
        tool_calls=calls,
        invalid_tool_calls=bad,
        response_metadata={"finish_reason": choice.get("finish_reason"), "token_usage": usage},
        additional_kwargs={},
    )


@dataclass
class ModelTrace:
    """한 에이전트 실행 동안 모델 호출 흔적(GenChatModel 이 채움)."""

    call_keys: list[str] = field(default_factory=list)
    finish_reasons: list[str] = field(default_factory=list)
    reasoning: bool = False
    completion_tokens: int = 0
    prompt_tokens: int = 0
    raws: list[dict[str, Any]] = field(default_factory=list)
    bound: list[list[str]] = field(default_factory=list)
    system_sha: str = ""
    turn: int = 0
    forced_final: int = 0  # 마지막 호출·글 답 뒤에 최종 답 도구를 강제한 횟수
    hit_last: bool = False  # 상한의 마지막 호출에 이름(그 뒤에도 최종 답이 없으면 call_limit)


def make_chat_model(
    ledger: CallLedger,
    ctx: CallCtx,
    *,
    sampling: Mapping[str, Any],
    extra_body: Mapping[str, Any],
    allowed_tools: Sequence[str],
    trace: ModelTrace,
    final_name: str | None = None,
    call_limit: int | None = None,
) -> Any:
    """호출 장부를 지나는 LangChain 채팅 모델. bind_tools 가 받은 도구 이름이 허용 목록 밖이면 즉시 중단(기본 도구 누수 방지).
    `final_name`·`call_limit` 을 주면 ① 상한의 마지막 호출은 최종 답 도구만 붙이고 그 도구를 지정 ② 도구 없이 글로 답하면 남은 호출 하나를 써서
    최종 답 도구를 지정해 다시 부름(2026-11-12 파일럿 — 자기 검사만 되풀이하다 상한, 판정을 글로 답해 해석 실패)."""
    from langchain_core.language_models.chat_models import BaseChatModel  # noqa: PLC0415
    from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: PLC0415
    from langchain_core.utils.function_calling import convert_to_openai_tool  # noqa: PLC0415
    from pydantic import ConfigDict  # noqa: PLC0415

    allowed = set(allowed_tools)

    class GenChatModel(BaseChatModel):
        model_config = ConfigDict(arbitrary_types_allowed=True)
        model_name: str = ledger.model_name
        bound_tools: list[dict[str, Any]] = []
        tool_choice: Any = None

        @property
        def _llm_type(self) -> str:
            return PROFILE_KEY

        def _get_ls_params(self, stop: Any = None, **kwargs: Any) -> dict[str, Any]:
            return {
                "ls_provider": PROFILE_KEY,
                "ls_model_name": self.model_name,
                "ls_model_type": "chat",
            }

        def bind_tools(
            self, tools: Sequence[Any], *, tool_choice: Any = None, **kwargs: Any
        ) -> Any:
            conv = [convert_to_openai_tool(t) for t in tools]
            names = [t["function"]["name"] for t in conv]
            trace.bound.append(names)
            leak = sorted(set(names) - allowed)
            if leak:
                raise GenError(
                    "internal_error",
                    f"에이전트에 허용 목록 밖 도구가 붙음: {leak}",
                    "harness.tools",
                )
            choice = (
                {"any": "required", "required": "required", "auto": "auto"}.get(
                    tool_choice, tool_choice
                )
                if isinstance(tool_choice, str)
                else tool_choice
            )
            return self.model_copy(update={"bound_tools": conv, "tool_choice": choice})

        def _generate(
            self, messages: Any, stop: Any = None, run_manager: Any = None, **kwargs: Any
        ) -> Any:
            raise NotImplementedError("비동기 전용")

        async def _agenerate(
            self, messages: Any, stop: Any = None, run_manager: Any = None, **kwargs: Any
        ) -> Any:
            msgs = lc_to_openai(messages)
            if msgs and msgs[0]["role"] == "system" and not trace.system_sha:
                trace.system_sha = sha_hex(msgs[0]["content"])
            final = [t for t in self.bound_tools if t["function"]["name"] == final_name]

            async def send(force: bool) -> Any:
                tools = final if force else self.bound_tools
                req = {
                    "model": ledger.served_model,
                    "messages": msgs,
                    "tools": tools or None,
                    "tool_choice": (
                        {"type": "function", "function": {"name": final_name}}
                        if force
                        else (self.tool_choice if tools else None)
                    ),
                    "response_format": None,
                    "sampling": dict(sampling),
                    "extra_body": dict(extra_body),
                }
                turn = trace.turn
                trace.turn += 1
                trace.forced_final += int(force)
                res = await ledger.call(req, ctx, turn)
                _note(trace, res)
                return res

            last = call_limit is not None and trace.turn >= call_limit - 1
            trace.hit_last = trace.hit_last or last
            res = await send(bool(final) and last)
            msg = res.raw["choices"][0]["message"]
            if (
                final
                and not msg.get("tool_calls")
                and call_limit is not None
                and trace.turn < call_limit
            ):
                res = await send(True)  # 글로만 답함 — 최종 답 도구로 다시
            return ChatResult(generations=[ChatGeneration(message=raw_to_ai(res.raw))])

    return GenChatModel()


def _note(trace: ModelTrace, res: CallResult) -> None:
    raw = res.raw
    trace.call_keys.append(res.record["call_key"])
    ch = raw["choices"][0]
    trace.finish_reasons.append(str(ch.get("finish_reason")))
    m = ch["message"]
    if m.get("reasoning_content") or m.get("reasoning"):
        trace.reasoning = True
    u = raw.get("usage") or {}
    trace.completion_tokens += int(u.get("completion_tokens") or 0)
    trace.prompt_tokens += int(u.get("prompt_tokens") or 0)
    trace.raws.append(raw)


_PROFILE_DONE = False


def ensure_profile() -> None:
    """deepagents 하네스 판 등록 — 기본 도구·요약·general-purpose 하위 에이전트를 모두 뺌(생성 공통 §G6.1). 여러 번 불러도 같음."""
    global _PROFILE_DONE  # noqa: PLW0603
    if _PROFILE_DONE:
        return
    from deepagents import HarnessProfile, register_harness_profile  # noqa: PLC0415
    from deepagents.profiles import GeneralPurposeSubagentProfile  # noqa: PLC0415

    register_harness_profile(
        PROFILE_KEY,
        HarnessProfile(
            excluded_tools=frozenset(DEFAULT_AGENT_TOOLS),
            excluded_middleware=frozenset({"SummarizationMiddleware"}),
            general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False),
        ),
    )
    _PROFILE_DONE = True


def _lc_tool(spec: ToolSpec, uses: Counter) -> Any:
    from langchain_core.tools import StructuredTool  # noqa: PLC0415

    def run(**kwargs: Any) -> str:
        uses[spec.name] += 1
        return canonical(spec.fn(kwargs))

    return StructuredTool(
        name=spec.name, description=spec.description, args_schema=spec.parameters, func=run
    )


async def run_agent(
    ledger: CallLedger,
    ctx: CallCtx,
    *,
    system_prompt: str,
    user_prompt: str,
    tools: Sequence[ToolSpec],
    final_schema: dict[str, Any],
    final_name: str,
    call_limit: int,
    sampling: Mapping[str, Any],
    extra_body: Mapping[str, Any],
) -> AgentRun:
    """deepagents 최소 꼴 에이전트 한 번(생성 공통 §G6.1·§G6.2). 최종 답 = 구조 출력 도구 `final_name`(ToolStrategy). 호출 상한은 ModelCallLimitMiddleware."""
    from deepagents import create_deep_agent  # noqa: PLC0415
    from langchain.agents.middleware import ModelCallLimitMiddleware  # noqa: PLC0415
    from langchain.agents.structured_output import ToolStrategy  # noqa: PLC0415

    ensure_profile()
    trace = ModelTrace()
    uses: Counter = Counter()
    model = make_chat_model(
        ledger,
        ctx,
        sampling=sampling,
        extra_body=extra_body,
        allowed_tools=[t.name for t in tools] + [final_name],
        trace=trace,
        final_name=final_name,
        call_limit=call_limit,
    )
    schema = {
        "title": final_name,
        "description": "최종 답 — 이 도구를 불러 답을 냅니다",
        **final_schema,
    }
    agent = create_deep_agent(
        model=model,
        tools=[_lc_tool(t, uses) for t in tools],
        system_prompt=system_prompt,
        response_format=ToolStrategy(schema=schema, handle_errors=True),
        middleware=[ModelCallLimitMiddleware(run_limit=call_limit, exit_behavior="end")],
    )
    res = await agent.ainvoke({"messages": [{"role": "user", "content": user_prompt}]})
    sr = res.get("structured_response")
    if hasattr(sr, "model_dump"):
        sr = sr.model_dump()
    status = (
        "ok"
        if isinstance(sr, dict)
        else ("call_limit" if trace.turn >= call_limit or trace.hit_last else "no_structured")
    )
    return AgentRun(
        structured=sr if isinstance(sr, dict) else None,
        status=status,
        n_calls=trace.turn,
        call_keys=trace.call_keys,
        finish_reasons=trace.finish_reasons,
        reasoning_seen=trace.reasoning,
        completion_tokens=trace.completion_tokens,
        prompt_tokens=trace.prompt_tokens,
        tool_names=[n for bound in trace.bound[:1] for n in bound],
        tool_uses=uses,
        system_prompt_sha256=trace.system_sha,
        raws=trace.raws,
    )


async def run_single(
    ledger: CallLedger,
    ctx: CallCtx,
    *,
    system_prompt: str,
    user_prompt: str,
    schema: dict[str, Any],
    schema_name: str,
    sampling: Mapping[str, Any],
    extra_body: Mapping[str, Any],
    turn: int = 0,
) -> tuple[dict[str, Any] | None, CallResult]:
    """도구 없는 단일 호출(single_call 생성·왕복·망침 표본) — 구조 출력 response_format. 해석 실패는 None."""
    req = {
        "model": ledger.served_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "tools": None,
        "tool_choice": None,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": schema_name, "schema": schema, "strict": True},
        },
        "sampling": dict(sampling),
        "extra_body": dict(extra_body),
    }
    res = await ledger.call(req, ctx, turn)
    content = res.raw["choices"][0]["message"].get("content") or ""
    try:
        d = json.loads(content)
    except ValueError:
        return None, res
    return (d if isinstance(d, dict) else None), res


# ───────────────────────────── skill ─────────────────────────────


@dataclass(frozen=True)
class Skill:
    name: str
    version: int
    sha256: str
    description: str
    body: str

    def descriptor(self) -> dict[str, Any]:
        return {"name": self.name, "version": self.version, "sha256": self.sha256}


_FRONT = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)


def load_skill(skills_dir: Path, name: str) -> Skill:
    """`<skills_dir>/<name>/SKILL.md` — YAML 머리(name·description·metadata.version) + 본문. 꼴이 틀리면 GenError(skills.present)."""
    import yaml  # noqa: PLC0415

    p = Path(skills_dir) / name / "SKILL.md"
    if not p.is_file():
        raise GenError("param_invalid", f"skill 파일이 없습니다: {name}", "skills.present")
    data = p.read_bytes()
    m = _FRONT.match(data.decode("utf-8"))
    if not m:
        raise GenError(
            "param_invalid", f"skill {name}: YAML 머리(--- … ---)가 없습니다", "skills.present"
        )
    head = yaml.safe_load(m.group(1)) or {}
    ver = (head.get("metadata") or {}).get("version")
    if (
        head.get("name") != name
        or not isinstance(ver, int)
        or isinstance(ver, bool)
        or not str(head.get("description") or "").strip()
    ):
        raise GenError(
            "param_invalid",
            f"skill {name}: name·description·metadata.version(정수) 머리 꼴이 틀립니다",
            "skills.present",
        )
    return Skill(name, ver, sha_hex(data), str(head["description"]), m.group(2).strip())


def compose_system_prompt(skills: Sequence[Skill]) -> str:
    """정해진 순서(base → source → style/form)로 이어 시스템 프롬프트로 — 모델이 skill 을 고르지 않음(생성 공통 §G6.1)."""
    return "\n\n".join(s.body for s in skills)


# ───────────────────────────── 정리 · 탐지 ─────────────────────────────


def _strip_wrapper(text: str) -> tuple[str, bool]:
    t = text.strip()
    changed = False
    m = re.match(r"^```[A-Za-z0-9_-]*\n(.*)\n```$", t, re.S)
    if m:
        t, changed = m.group(1).strip(), True
    for a, b in (('"', '"'), ("“", "”"), ("「", "」")):
        if len(t) > 2 and t[0] == a and t[-1] == b and t.count(a) == (1 if a != b else 2):
            t, changed = t[1:-1].strip(), True
    m = re.match(r"^\*\*(.+)\*\*$", t, re.S)
    if m and "\n" not in m.group(1):
        t, changed = m.group(1).strip(), True
    return t, changed


def clean_generated(text: str, source: str) -> tuple[str, list[dict[str, Any]]]:
    """정리 규칙 `clean-gen-1`(생성 공통 §G7.1) — 머리·꼬리 상투어, 원문에 없는 덧붙인 설명(주석), 감싼 따옴표·울타리. 반환 = (정리한 글, cleanup[{kind, sha256, chars}])."""
    removed: list[dict[str, Any]] = []

    def note(kind: str, s: str) -> None:
        removed.append({"kind": kind, "sha256": sha_hex(s), "chars": len(s)})

    t, ch = _strip_wrapper(text)
    if ch:
        note("wrapper", text)
    lines = t.split("\n")
    src_n = norm_cmp(source)
    while lines and any(re.match(p, lines[0], re.I) for p in BOILERPLATE_HEADS_V1):
        note("head", lines.pop(0))
    while lines and (
        not lines[-1].strip() or any(re.match(p, lines[-1], re.I) for p in BOILERPLATE_TAILS_V1)
    ):
        if lines[-1].strip():
            note("tail", lines[-1])
        lines.pop()
    mark = re.compile(r"^\s*(?:[-*]\s*)?(?:" + "|".join(ANNOTATION_MARKS_V1) + ")")
    kept: list[str] = []
    for ln in lines:
        if ln.strip() and mark.match(ln) and norm_cmp(ln) not in src_n:
            note("annotation", ln)
            continue
        kept.append(ln)
    t = "\n".join(kept)

    def drop_group(m: re.Match[str]) -> str:
        if norm_cmp(m.group(0)) in src_n:
            return m.group(0)
        note("annotation", m.group(0))
        return ""

    t2 = re.sub(r"[(\[]\s*※[^)\]\n]*[)\]]", drop_group, t)
    return t2.strip(), removed


def is_refusal(text: str) -> bool:
    return bool(_REFUSAL.search(text[:300]))


def is_empty_form(text: str) -> bool:
    t = text.strip()
    return not t or bool(_EMPTY_FORM.match(t))


def think_leak(raw_responses: Iterable[Mapping[str, Any]], final_text: str) -> str | None:
    """생각 샘 탐지(생성 공통 §G5.3) — 이유 글을 돌려주고 없으면 None."""
    for raw in raw_responses:
        m = raw["choices"][0]["message"]
        if m.get("reasoning_content") or m.get("reasoning"):
            return "reasoning_content 가 비어 있지 않음"
        if _THINK_TAG.search(str(m.get("content") or "")):
            return "응답에 <think> 꼴 표지"
    if _THINK_TAG.search(final_text):
        return "글에 <think> 꼴 표지"
    # 답 없음(호출 상한·해석 실패)은 그 검사가 잡음 — 빈 글로 토큰 비를 재면 샘으로 잘못 셈
    if raw_responses and final_text:
        last = list(raw_responses)[-1]
        ct = int((last.get("usage") or {}).get("completion_tokens") or 0)
        if ct > 1.5 * len(final_text) + 64:
            return f"완성 토큰 {ct} > 1.5 × 글 {len(final_text)} + 64"
    return None


def verify_quote(quote: str, source: str) -> dict[str, Any]:
    """인용이 원문(NFC·공백 정규화)에 있는지와 정규화한 원문에서의 위치. 판정 도구 verify_quote 와 최종 재대조가 같은 함수(생성 공통 §G6.2)."""
    q, s = norm_cmp(quote), norm_cmp(source)
    if len(q) < 4:
        return {"found": False, "start": None, "end": None}
    i = s.find(q)
    return {"found": i >= 0, "start": i if i >= 0 else None, "end": i + len(q) if i >= 0 else None}


#: 한 번의 verify_quote 호출에 담을 수 있는 인용 수(넘는 몫은 대조하지 않고 ignored 로 셈 — 판정이 인용 1~3개를 내므로 넉넉히)
VERIFY_QUOTES_MAX = 8


def verify_quotes(quotes: Sequence[Any], source: str) -> dict[str, Any]:
    """인용 여럿을 한 번에 대조 — {results: [{quote, found, start, end}], ignored} (판 2.4: 인용마다 호출하던 것을 한 호출로).
    각 항목은 `verify_quote` 와 같은 함수·같은 기준이다."""
    qs = [q if isinstance(q, str) else str(q or "") for q in quotes]
    res = [
        {"quote": q[:60] + ("…" if len(q) > 60 else ""), **verify_quote(q, source)}
        for q in qs[:VERIFY_QUOTES_MAX]
    ]
    return {"results": res, "ignored": max(0, len(qs) - VERIFY_QUOTES_MAX)}


def verify_quotes_tool(source: str) -> ToolSpec:
    """판정 도구 verify_quote — `quotes: [..]` 를 받아 인용마다 found·위치를 한 번에 돌려줌(생성 공통 §G6.2, 판 2.4).
    `quote`(문자열 하나)로 불러도 풀어 준다. 최종 판정의 인용 재대조(check_judge)는 그대로 같은 verify_quote 함수."""

    def fn(a: Mapping[str, Any]) -> Any:
        qs = a.get("quotes")
        if isinstance(qs, str):
            qs = [qs]
        if not isinstance(qs, list):
            qs = [a["quote"]] if isinstance(a.get("quote"), str) else []
        return verify_quotes(qs, source)

    return ToolSpec(
        "verify_quote",
        "인용 글 여럿(quotes, 한 번에 8개까지)이 원문(NFC·공백 정규화)에 있는지와 위치를 인용마다 돌려줍니다. 최종 판정의 인용 재대조와 같은 함수이니, 낼 인용을 모아 한 번만 부르십시오.",
        {
            "type": "object",
            "properties": {"quotes": {"type": "array", "items": {"type": "string"}, "maxItems": 8}},
            "required": ["quotes"],
        },
        fn,
    )


#: 기계 검사 요약 한 덩어리의 글자 상한(판정 사용자 메시지에 넣음 — 판 2.4)
C1_SUMMARY_MAX = 700


def c1_summary_text(
    c1: C1Result | None, labels: Mapping[str, str], *, limit: int = C1_SUMMARY_MAX
) -> str:
    """기계(결정적) 1차 검사 결과를 판정 사용자 메시지에 넣을 쉬운 한국어 몇 줄로(판 2.4 — get_c1_results 도구 호출을 없앰).
    labels = 검사 id → 쉬운 이름(없는 id 는 건너뜀: 형식 검사 c1.* 는 통과한 글만 판정에 오므로 나열하지 않음). c1 이 None 이면 「결과 없음」."""
    if c1 is None:
        return "기계 1차 검사 결과가 없습니다 — 뜻 보존과 한국어 자연스러움을 모두 직접 보십시오."
    ok = [labels[k] for k, v in c1.checks.items() if v == "pass" and k in labels]
    skip = [labels[k] for k, v in c1.checks.items() if v == "skip" and k in labels]
    bad = [labels.get(f["check"], f["check"]) for f in c1.failed]
    lines = []
    if ok:
        lines.append("통과: " + "·".join(ok))
    if skip:
        lines.append("해당 없음(원문에 대상이 없거나 꺼 둠): " + "·".join(skip))
    if bad:
        lines.append("탈락: " + "·".join(bad))
    lines.extend(f"참고(기록만): {n}" for n in c1.notes)
    head = "기계 1차 검사(결정적, 이미 본 것 — 다시 세지 말고 뜻 보존에 집중)"
    text = head + "\n" + "\n".join(f"- {ln}" for ln in lines) if lines else head
    return text if len(text) <= limit else text[: limit - 1] + "…"


@dataclass
class JudgeResult:
    verdict: str | None
    reasons: list[str]
    quotes: list[dict[str, Any]]
    quotes_ok: bool
    outcome: str  # pass | fail | c2.parse | c2.quote_missing | c2.no_quote | c2.judge_incomplete


def check_judge(
    structured: Mapping[str, Any] | None,
    source: str,
    reasons_enum: Iterable[str],
    *,
    status: str = "ok",
) -> JudgeResult:
    """최종 판정을 코드가 다시 대조(생성 공통 §G6.2 ⑤) — pass 여도 인용이 원문에 없거나 비면 탈락."""
    if status in ("call_limit", "no_structured") or structured is None:
        return JudgeResult(
            None, [], [], False, "c2.judge_incomplete" if status == "call_limit" else "c2.parse"
        )
    allowed = set(reasons_enum)
    verdict, reasons, quotes = (
        structured.get("verdict"),
        structured.get("reasons"),
        structured.get("quotes"),
    )
    ok_shape = (
        verdict in ("pass", "fail")
        and isinstance(reasons, list)
        and all(isinstance(r, str) and r in allowed for r in reasons)
        and isinstance(quotes, list)
        and all(
            isinstance(q, dict)
            and isinstance(q.get("claim"), str)
            and isinstance(q.get("quote"), str)
            for q in quotes
        )
        and (verdict == "pass") == (not reasons)
    )
    if not ok_shape:
        return JudgeResult(None, [], [], False, "c2.parse")
    qs = [
        {
            "claim": q["claim"],
            "quote": q["quote"],
            "found": verify_quote(q["quote"], source)["found"],
        }
        for q in quotes
    ]
    ok = all(q["found"] for q in qs)
    if verdict == "fail":
        return JudgeResult("fail", list(reasons), qs, ok, "fail")
    if not qs:
        return JudgeResult("pass", [], qs, False, "c2.no_quote")
    if not ok:
        return JudgeResult("pass", [], qs, False, "c2.quote_missing")
    return JudgeResult("pass", [], qs, True, "pass")


# ───────────────────────────── 상태 기계 ─────────────────────────────


@dataclass
class GenAttempt:
    """생성 칸 한 번의 결과(도구가 채움). text 는 구조 출력에서 꺼낸 글(없으면 None)."""

    text: str | None
    form_error: str | None = None  # c1.form_parse | c1.call_limit | None
    truncated: bool = False
    think: str | None = None
    call_keys: list[str] = field(default_factory=list)
    n_calls: int = 0
    self_check_calls: int = 0
    raws: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class C1Result:
    checks: dict[str, str]  # 검사 id → pass | fail | skip
    failed: list[dict[str, Any]]  # [{check, detail}]
    notes: list[str] = field(
        default_factory=list
    )  # 꺼 둔 검사가 남긴 「기록만」 지적(재시도 안 일으킴) — 판정 요약에만 쓰임


@dataclass
class JudgeOutcome:
    result: JudgeResult
    call_keys: list[str]
    n_calls: int
    judge_skills: list[dict[str, Any]]
    run_status: str = "ok"


@dataclass
class UnitOutcome:
    unit_id: str
    status: str  # generated | check_failed | gen_failed | skipped
    stage: str | None = None
    reasons: list[str] = field(default_factory=list)
    attempts: list[dict[str, Any]] = field(default_factory=list)
    c2: dict[str, Any] | None = None
    text: str | None = None
    piece_ids: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)
    gen_calls: int = 0
    judge_calls: int = 0
    self_check_calls: int = 0
    cleanup_total: Counter = field(default_factory=Counter)


GenFn = Callable[[int, str | None], Awaitable[GenAttempt]]
C1Fn = Callable[[GenAttempt, str], C1Result]
JudgeFn = Callable[[str, C1Result], Awaitable[JudgeOutcome]]
KeyFn = Callable[[int, str | None], str]


async def run_state_machine(
    unit_id: str,
    *,
    source: str,
    gen: GenFn,
    c1: C1Fn,
    judge: JudgeFn,
    unit_key: KeyFn,
    feedback: Callable[[C1Result, GenAttempt], str],
) -> UnitOutcome:
    """생성 공통 §G3 — 생성 → 1차 → (탈락이면) 재시도 1회 → 2차 판정. 전송 결함은 gen_failed(단위 상태)로 내림.

    C1 탈락은 정확히 한 번 재시도, 2차 탈락은 재시도 없음, 재시도분도 2차를 거침."""
    out = UnitOutcome(unit_id, "check_failed")
    fb_text: str | None = None
    for attempt in (0, 1):
        fb_sha = sha_hex(fb_text) if fb_text else None
        try:
            g = await gen(attempt, fb_text)
        except TransportFailure as e:
            out.status, out.stage, out.reasons = "gen_failed", None, [e.kind]
            out.attempts.append(
                {
                    "attempt": attempt,
                    "unit_key": unit_key(attempt, fb_sha),
                    "call_keys": [],
                    "c1": {},
                    "cleanup": [],
                    "transport": e.kind,
                }
            )
            return out
        out.gen_calls += g.n_calls
        out.self_check_calls += g.self_check_calls
        text, cleaned = clean_generated(g.text, source) if g.text is not None else ("", [])
        for c in cleaned:
            out.cleanup_total[c["kind"]] += 1
        res = c1(g, text)
        out.attempts.append(
            {
                "attempt": attempt,
                "unit_key": unit_key(attempt, fb_sha),
                "call_keys": list(g.call_keys),
                "c1": dict(res.checks),
                "c1_failed": list(res.failed),
                "cleanup": cleaned,
                "text_sha256": sha_hex(text) if text else None,
            }
        )
        if not res.failed:
            break
        if attempt == 1:
            out.status, out.stage = "check_failed", "c1"
            out.reasons = [f["check"] for f in res.failed]
            return out
        fb_text = feedback(res, g)
    jo = await judge(text, res)
    out.judge_calls += jo.n_calls
    r = jo.result
    out.c2 = {
        "verdict": r.verdict,
        "reasons": r.reasons,
        "quotes": r.quotes,
        "quotes_ok": r.quotes_ok,
        "call_keys": jo.call_keys,
        "judge_skills": jo.judge_skills,
        "outcome": r.outcome,
    }
    if r.outcome == "pass":
        out.status, out.text = "generated", text
        return out
    out.status, out.stage = "check_failed", "c2"
    out.reasons = [r.outcome if r.outcome.startswith("c2.") else "c2.verdict_fail"]
    return out


async def run_units(
    items: Sequence[Any], worker: Callable[[Any], Awaitable[Any]], *, concurrency: int
) -> list[Any]:
    """단위들을 동시성 상한 안에서 돌림 — 결과 순서 = 입력 순서. 끝점 중단(GenError)·인증 거절은 나머지를 취소하고 올림."""
    sem = asyncio.Semaphore(max(1, concurrency))

    async def one(it: Any) -> Any:
        async with sem:
            return await worker(it)

    tasks = [asyncio.ensure_future(one(it)) for it in items]
    try:
        return list(await asyncio.gather(*tasks))
    except BaseException:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


# ───────────────────────────── 측정 ─────────────────────────────


def pct(n: int, d: int) -> float | None:
    return None if d == 0 else round(n / d, 6)


def quantiles(values: Sequence[float], qs: Sequence[float] = (0.5, 0.9)) -> dict[str, float | None]:
    s = sorted(values)
    out: dict[str, float | None] = {}
    for q in qs:
        key = "p" + str(int(round(q * 100)))
        out[key] = (
            None if not s else s[min(len(s) - 1, max(0, -(-int(q * 1000) * len(s) // 1000) - 1))]
        )
    return out


def usage_of(rec: Mapping[str, Any]) -> tuple[int, int]:
    u = rec["response"]["raw"].get("usage") or {}
    return int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)


def gen_measures(
    prefix: str,
    outcomes: Sequence[UnitOutcome],
    records: Sequence[Mapping[str, Any]],
    *,
    wall: float,
    ledger_counts: Mapping[str, int],
    concurrency: int,
) -> dict[str, Any]:
    """생성 공통 §G15.5 의 파일럿 measure(접두 `<도구>.`). 단위 장부·호출 기록에서 셈 — 0 과 「재지 않음」을 가름."""
    m: dict[str, Any] = {}
    units = [o for o in outcomes if o.status != "skipped"]
    n = len(units)
    first_pass = [
        o
        for o in units
        if o.attempts and o.attempts[0].get("c1_failed", None) == [] and o.status != "gen_failed"
    ]
    c1_failed0 = [o for o in units if o.attempts and o.attempts[0].get("c1_failed")]
    recovered = [
        o for o in c1_failed0 if len(o.attempts) > 1 and not o.attempts[1].get("c1_failed")
    ]
    at_c2 = [o for o in units if o.c2 is not None]
    gen_ok = [o for o in outcomes if o.status == "generated"]
    m[f"{prefix}.status"] = {
        "generated": len(gen_ok),
        "check_failed": {
            "c1": sum(1 for o in outcomes if o.status == "check_failed" and o.stage == "c1"),
            "c2": sum(1 for o in outcomes if o.status == "check_failed" and o.stage == "c2"),
        },
        "gen_failed": {
            k: sum(1 for o in outcomes if o.status == "gen_failed" and o.reasons == [k])
            for k in ("transport", "http_4xx")
        },
        "skipped": dict(
            sorted(Counter(o.reasons[0] for o in outcomes if o.status == "skipped").items())
        ),
    }
    m[f"{prefix}.c1_pass_first"] = {
        "n": n,
        "pass": len(first_pass),
        "rate": pct(len(first_pass), n),
    }
    m[f"{prefix}.retry_recovery"] = {
        "n": len(c1_failed0),
        "recovered": len(recovered),
        "rate": pct(len(recovered), len(c1_failed0)),
    }
    m[f"{prefix}.c2_pass"] = {
        "n": len(at_c2),
        "pass": sum(1 for o in at_c2 if o.status == "generated"),
        "rate": pct(sum(1 for o in at_c2 if o.status == "generated"), len(at_c2)),
    }
    m[f"{prefix}.accept_rate"] = {"n": n, "generated": len(gen_ok), "rate": pct(len(gen_ok), n)}
    c1r: Counter[str] = Counter()
    for o in units:
        for a in o.attempts:
            for f in a.get("c1_failed", []):
                c1r[f["check"]] += 1
    c2r = Counter(o.c2["outcome"] for o in at_c2 if o.c2 and o.c2["outcome"] != "pass")
    m[f"{prefix}.reasons"] = {
        "c1": dict(sorted(c1r.items())),
        "c2": {
            "verdict_no": c2r.get("fail", 0),
            "quote_missing": c2r.get("c2.quote_missing", 0) + c2r.get("c2.no_quote", 0),
            "parse": c2r.get("c2.parse", 0),
            "judge_incomplete": c2r.get("c2.judge_incomplete", 0),
        },
        "gen_failed": {
            k: sum(1 for o in outcomes if o.status == "gen_failed" and o.reasons == [k])
            for k in ("transport", "http_4xx")
        },
    }
    attempts = [a for o in units for a in o.attempts if "transport" not in a]
    m[f"{prefix}.refusal_empty_rate"] = pct(
        sum(
            1
            for a in attempts
            for f in a.get("c1_failed", [])
            if f["check"] in ("c1.refusal", "c1.empty_form")
        ),
        len(attempts),
    )
    m[f"{prefix}.think_leak_rate"] = pct(
        sum(1 for a in attempts for f in a.get("c1_failed", []) if f["check"] == "c1.think_leak"),
        len(attempts),
    )
    m[f"{prefix}.call_limit_rate"] = {
        "gen": pct(
            sum(
                1 for a in attempts for f in a.get("c1_failed", []) if f["check"] == "c1.call_limit"
            ),
            len(attempts),
        ),
        "judge": pct(
            sum(1 for o in at_c2 if o.c2 and o.c2["outcome"] == "c2.judge_incomplete"), len(at_c2)
        ),
    }
    by_cell: dict[str, dict[str, int]] = {c: {"in": 0, "out": 0, "calls": 0} for c in CELLS}
    lat: list[float] = []
    for r in records:
        pi, po = usage_of(r)
        c = by_cell[r["cell"]]
        c["in"] += pi
        c["out"] += po
        c["calls"] += 1
        lat.append(float(sum(r["http"]["latency_ms"])))
    tin = sum(c["in"] for c in by_cell.values())
    tout = sum(c["out"] for c in by_cell.values())
    m[f"{prefix}.tokens"] = {
        "in": tin,
        "out": tout,
        "per_accepted": None if not gen_ok else round((tin + tout) / len(gen_ok), 1),
    }
    m[f"{prefix}.tokens_by_cell"] = {
        c: {"in": v["in"], "out": v["out"]} for c, v in by_cell.items()
    }
    m[f"{prefix}.calls"] = {
        **{c: v["calls"] for c, v in by_cell.items()},
        "sent": ledger_counts.get("sent", 0),
        "cached_partial": ledger_counts.get("cached_partial", 0),
        "cached_reuse": ledger_counts.get("cached_reuse", 0),
    }
    m[f"{prefix}.latency_ms"] = {**quantiles(lat, (0.5, 0.9, 0.99))}
    m[f"{prefix}.throughput"] = {
        "out_tokens_per_s": None if wall <= 0 else round(tout / wall, 3),
        "in_tokens_per_s": None if wall <= 0 else round(tin / wall, 3),
        "max_concurrency": concurrency,
    }
    gcalls = [o.gen_calls for o in units]
    m[f"{prefix}.calls_per_unit"] = {**quantiles(gcalls), "max": max(gcalls) if gcalls else None}
    m[f"{prefix}.judge_calls_per_unit"] = {
        **quantiles([o.judge_calls for o in at_c2]),
        "max": max((o.judge_calls for o in at_c2), default=None),
    }
    sc = [o.self_check_calls for o in units]
    m[f"{prefix}.self_check_calls"] = {
        "p50": quantiles(sc).get("p50"),
        "max": max(sc) if sc else None,
    }
    clean: Counter[str] = Counter()
    for o in outcomes:
        clean.update(o.cleanup_total)
    m[f"{prefix}.cleanup"] = {k: clean.get(k, 0) for k in ("head", "tail", "annotation", "wrapper")}
    return m


# ───────────────────────────── 산출 쓰기 ─────────────────────────────


def secrets_problems(
    texts: Iterable[tuple[str, str]], *, key_values: Sequence[str] = (), urls: Sequence[str] = ()
) -> list[str]:
    """`gen.no_secrets` — 산출 전체에 인증 머리 꼴·키 값·끝점 주소가 없음. texts = (이름, 글)."""
    probs: list[str] = []
    needles = [k for k in key_values if k and len(k) >= 6] + [u for u in urls if u]
    for name, t in texts:
        if re.search(
            r"Authorization\s*[\":=]|Bearer\s+[A-Za-z0-9._\-]{8,}|api[_-]?key\s*[\":=]", t, re.I
        ):
            probs.append(f"{name}: 인증 머리 꼴이 있습니다")
        for n in needles:
            if n in t:
                probs.append(
                    f"{name}: 키 값 또는 끝점 주소가 있습니다(앞 6자 sha {sha_hex(n[:6])[:8]})"
                )
    return probs


def commit_outcomes(
    out: Path,
    specs: Sequence[Mapping[str, Any]],
    *,
    ledger_tool: str,
    tool_version: str,
    contract_version: int,
    engine: Mapping[str, Any],
    argv: list[str],
    bundle: Mapping[str, Any],
    command: str,
    ignored: Mapping[str, Any],
    meaning: Mapping[str, Any],
) -> dict[str, Path]:
    """같은 실행의 산출물 여럿을 한꺼번에 — 모두 쓰고 → 형제 경로를 아는 postcheck 전부 → 통과해야 manifest. spec = {role, type, name, body, parents, rights, write, postcheck(d, siblings), key, measures, provenance}.

    F._frame.commit 과 같은 순서(쓰기 → resolved_config → measures → postcheck → run_context → manifest)이되 provenance·engine·seed 를 갖고 여럿을 함께 확정."""
    writers: dict[str, Any] = {}
    for s in specs:
        w = M.ArtifactWriter(out, tool=ledger_tool, name=s["name"])
        s["write"](w.path)
        M.write_resolved_config(w.path, body=s["body"])
        F.write_json(w.path / M.MEASURES_NAME, dict(s["measures"]))
        writers[s["role"]] = w
    siblings = {r: w.path for r, w in writers.items()}
    found = []
    for s in specs:
        found += s["postcheck"](writers[s["role"]].path, siblings)
    if found:
        raise F.Fail(
            "postcheck_failed",
            "; ".join(f"{x.item}: {x.message}" for x in found[:8]),
            findings=found,
        )
    done: dict[str, Path] = {}
    for s in specs:
        w = writers[s["role"]]
        recipe = bundle.get("recipe")
        recipe = (
            recipe if isinstance(recipe, Mapping) and set(recipe) == {"path", "sha256"} else None
        )
        origin = {k: v for k, v in (bundle.get("origin") or {}).items() if v in M.ORIGIN_LAYERS}
        M.write_run_context(
            w.path,
            argv=argv,
            recipe=recipe,
            origin=origin,
            paths={"output_dir": {"path": str(Path(out).resolve()), "origin": "인자"}},
            re_run=f"pmodel tool {ledger_tool} {command} -c {M.RESOLVED_CONFIG_NAME}",
            params_ignored=dict(ignored) or None,
        )
        F.write_json(w.path / M.LOGS_DIR / "measures_meaning.json", dict(meaning))
        final = w.commit(
            {
                "contract_version": contract_version,
                "resumed_from": None,
                "derivation_key": s["key"],
                "name": s["name"],
                "type": s["type"],
                "provenance_class": s.get("provenance", "synthetic"),
                "parents": s["parents"],
                "producer": {
                    "tool": ledger_tool,
                    "tool_version": tool_version,
                    "engine": engine["name"],
                    "engine_versions": dict(engine["versions"]),
                    "image_digest": None,
                    "git_sha": None,
                },
                "params_hash": M.params_hash(s["body"]["params"]),
                "resolved_config": M.RESOLVED_CONFIG_NAME,
                "tokenizer_line": None,
                "chat_line": None,
                "rights": s["rights"],
                "measures": M.MEASURES_NAME,
            }
        )
        done[s["role"]] = final
    return done
