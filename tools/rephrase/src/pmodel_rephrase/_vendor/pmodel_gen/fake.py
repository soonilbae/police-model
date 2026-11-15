# vendored from: packages/pmodel-gen/src/pmodel_gen/fake.py
# sha256: 23e57ad6c2ed4b7a69715f44c5556305284c8cb8c512cb3885e4cb89cc68be1c
# SPDX-License-Identifier: Apache-2.0
"""가짜 응답 엔진(`fake`) — 시험용 결정적 대역(§E2.2 `transport`의 fake 갈래)."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from . import factcheck as FC  # noqa: N812 — 모듈 한 글자 별칭
from .canon import canonical, norm_cmp, sha_hex
from .errors import AuthFailure, TransportFailure
from .transport import Engine, EngineResult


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

    gen 방식: faithful(기본)·diverse·diverse_seed(판 2.11 — 문장마다 새 이음말을 앞에 붙여 다양성을 만듦. diverse_seed 는 요청 시드에 따라 이음말 길이가 달라 n-best 시험용)·drop_number·swap_boundary·flip_polarity·annotate·head_tail·refuse·empty·length·think·no_final·bad_json·new_entity·tool_use·long_reasoning
    judge 방식: judge-follows(기본)·pass·fail·bad_quote·no_quote·incomplete·bad_reason·snap_quote(부호만 다른 인용)·checklist_conflict(pass 인데 점검 목록에 어긋난 항목)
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
        self._c2_retried: set[str] = (
            set()
        )  # 판정 탈락 되돌림으로 다시 생성한 단위 — 그 뒤의 판정 호출은 attempt 1 (판 2.9 시험용)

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
        if (
            cell == "gen" and "검수자가 다음 이유로 탈락" in user
        ):  # 판 2.9 — 2차 판정 탈락 피드백으로 다시 생성
            self._c2_retried.add(uid)
        if cell == "judge" and uid in self._c2_retried:
            attempt = 1  # 재시도 글의 판정 — 손잡이 judge 목록의 둘째 값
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
        text = self.gen_text(mode, src, seed=body.get("seed"))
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

    #: 판 2.11 시험용 이음말 — 숫자·경계어·부정·양태 표지가 없어 사실 검사를 건드리지 않음(길이가 다른 셋: 시드로 고름)
    _CONNECTIVES = ("한편, ", "그런데 앞서 살핀 사항과 이어서 보면, ", "이와 함께 위 내용에 이어, ")

    def gen_text(self, mode: str, src: str, seed: int | None = None) -> str:
        t = self.faithful(src)
        if mode == "empty":
            return "   "
        if mode in ("diverse", "diverse_seed"):
            lead = (
                "요컨대 앞서 살핀 사항에 이어, "
                if mode == "diverse"
                else self._CONNECTIVES[int(seed or 0) % len(self._CONNECTIVES)]
            )
            out = []
            for ln in t.split("\n"):
                if ln.lstrip().startswith(("#", "|")) or len(ln) < 20:
                    out.append(ln)
                else:
                    out.append(lead + re.sub(r"(?<=다\.)\s+", " " + lead, ln))
            return "\n".join(out)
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
        if (
            mode == "checklist_conflict"
        ):  # 시험용 — 판정은 pass 인데 점검 목록에 어긋난 항목(코드가 fail 로 내려야 함)
            return {
                "verdict": "pass",
                "reasons": [],
                "quotes": [{"claim": "원문 그대로", "quote": q}],
                "_checklist": "conflict",
            }
        if (
            mode == "snap_quote"
        ):  # 시험용 — 인용이 원문과 부호만 다름(「.」→「·」): 코드가 원문 실제 글로 맞춰야 통과
            return {
                "verdict": "pass",
                "reasons": [],
                "quotes": [{"claim": "원문 그대로", "quote": q.replace(".", "·")}],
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
        out = dict(out)
        conflict = out.pop("_checklist", None) == "conflict"
        rf = ((body.get("response_format") or {}).get("json_schema")) or {}
        single_judge = final is None and rf.get("name") == "JudgeOut"
        if (final == "JudgeOut" or single_judge) and "checklist" not in out:
            # 판정 도구의 스키마가 점검 목록(checklist.items.item.enum)을 요구하면 그 모양대로 채움(시험 대역).
            # 한 번 호출 판정(도구 없음 — response_format 구조 출력, 다르게쓰기 판 2.14 문장 맞대기)도 같은 스키마 자리에서 읽음(gc-8)
            tool = next(
                (t for t in body.get("tools") or [] if t["function"]["name"] == final), None
            )
            params = (
                rf.get("schema")
                if single_judge
                else (tool or {}).get("function", {}).get("parameters")
            )
            props = (params or {}).get("properties") or {}
            enum = (
                ((props.get("checklist") or {}).get("items") or {})
                .get("properties", {})
                .get("item", {})
            ).get("enum")
            if enum:
                good = out.get("verdict") == "pass" and not conflict
                out = {
                    "checklist": [{"item": it, "ok": good or i > 0} for i, it in enumerate(enum)],
                    **out,
                }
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
