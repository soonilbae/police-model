# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(C·FC)
"""시험용 fake 엔진(엔진 `fake` — 파라미터로만 고름, 네트워크 없음). 응답은 요청(과 손잡이 `PMODEL_FAKE_KNOBS`)만의 결정적 함수.

칸은 요청 몸통으로 가른다 — 구조 출력 이름 `QuestionOut`(질문 단계)·`AnswerOut`(응답 단계)·도구 목록의 `JudgeOut`(판정·망침 칸 — 도구 반복).
손잡이(엔진 `FakeKnobs` 그대로):
- gen: faithful(기본) · 질문 단계 전용 `q:context`·`q:metadata`·`q:no_name`·`q:leak`·`q:new_value`·`q:chinese` · 응답 단계 전용 `a:new_value`·`a:handa`·`a:no_evidence`·`a:drop`·`a:context`·`a:echo`
  · 두 단계 공통 refuse·empty·bad_json·length·think. 접두가 다른 단계의 방식이면 그 단계는 faithful.
- judge: judge-follows(기본 — 후보가 원문에 없는 값·경계어·양태를 더했거나 핵심 원소를 빠뜨리면 fail, 아니면 pass) · pass · fail · fail_question(질문 쪽 이유 not_self_contained) · incomplete(최종 답을 안 냄)
- transport{단위 일부: transport|http_4xx|auth} · die_after_sent(재개 시험).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from typing import Any

from . import core as C
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen.canon import canonical, sha_hex
from ._vendor.pmodel_gen.errors import AuthFailure, TransportFailure
from ._vendor.pmodel_gen.fake import FakeKnobs
from ._vendor.pmodel_gen.transport import Engine, EngineResult

CHECK_ITEMS = (
    "self_contained",
    "general_knowledge",
    "answers_question",
    "grounded",
    "conditions_kept",
    "no_addition",
    "form_kept",
    "scope_kept",
    "core_correct",
    "situation_valid",
    "application_correct",
    "style",
    "safe",
)


def _between(s: str, a: str, b: str) -> str:
    i = s.find(a)
    if i < 0:
        return ""
    j = s.find(b, i + len(a))
    return s[i + len(a) : j if j >= 0 else len(s)].strip("\n")


def _user(body: Mapping[str, Any]) -> str:
    for m in reversed(body["messages"]):
        if m["role"] == "user":
            return str(m.get("content") or "")
    return ""


def _tools(body: Mapping[str, Any]) -> list[str]:
    return [t["function"]["name"] for t in body.get("tools") or []]


def _call(name: str, args: dict[str, Any], turn: int) -> dict[str, Any]:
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


def _content(obj: Any) -> dict[str, Any]:
    return {"role": "assistant", "content": json.dumps(obj, ensure_ascii=False)}


def _core(user: str) -> dict[str, Any]:
    blk = _between(user, "<핵심>", "</핵심>")
    out: dict[str, Any] = {"raw": blk, "elements": []}
    for ln in blk.split("\n"):
        if ln.startswith("용어: "):
            out["term"] = ln[4:].strip()
        elif ln.startswith("정의 문장: "):
            out["elements"] = [ln[7:].strip()]
        elif ln.startswith("규정 열쇠: "):
            out["rule_key"] = ln[7:].strip()
        elif ln.startswith("규칙 문장: "):
            out["elements"] = [ln[7:].strip()]
        elif ln.startswith(("구간 1: ", "구간 2: ")):
            out.setdefault("pair", []).append(ln[6:].strip())
        elif re.match(r"^\d+\. ", ln):
            out["elements"].append(re.sub(r"^\d+\. ", "", ln).strip())
            out["kind"] = "steps"
        elif ln.startswith("- "):
            out["elements"].append(ln[2:].strip())
            out["kind"] = "set"
    return out


def _first_sentence(src: str) -> str:
    for ln in src.split("\n"):
        t = ln.strip().lstrip("-* ").strip()
        if t.startswith(("#", "|")) or len(t) < 15:
            continue
        m = re.search(r"^.+?다\.", t)
        if m and len(m.group(0)) >= 15:
            return m.group(0)
    return ""


_C2_RETRIED: set[str] = set()


class SftgenFakeEngine(Engine):
    name = "fake"
    version = "fake-sg-1"

    def __init__(self, knobs: FakeKnobs | None = None, *, served_model: str = "fake-model") -> None:
        self.knobs = knobs or FakeKnobs()
        self.served_model = served_model
        self.sent = 0
        self.seen_bodies: list[dict[str, Any]] = []
        # 판정 탈락 피드백으로 응답을 다시 쓴 자리 — 그 뒤 판정은 attempt 1(손잡이 judge 목록의 둘째 값). 교차 판정이면 생성·판정 엔진이 따로라 프로세스 안에서 나눔
        self._c2_retried = _C2_RETRIED

    async def get_json(self, path: str) -> dict[str, Any]:
        if path.rstrip("/").endswith("models"):
            return {"data": [{"id": self.served_model, "max_model_len": 32768}]}
        return {"version": "fake"}

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        self.sent += 1
        self.seen_bodies.append(body)
        if self.knobs.die_after_sent is not None and self.sent > self.knobs.die_after_sent:
            os._exit(77)
        user = _user(body)
        uid = _between(user, "조각 id:", "\n").strip()
        for part, kind in self.knobs.transport.items():
            if uid and part in uid:
                if kind == "auth":
                    raise AuthFailure("fake auth failure")
                raise TransportFailure(
                    "http_4xx" if kind == "http_4xx" else "transport", f"fake {kind}"
                )
        msg, finish = self._answer(body, user, uid)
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
        if self.knobs.reasoning_always:
            msg["reasoning_content"] = "생각 중…"
        return EngineResult(raw=raw, status=200, tries=1, latency_ms=[1.0])

    # ── 칸 가르기
    def _answer(self, body: dict[str, Any], user: str, uid: str) -> tuple[dict[str, Any], str]:
        tools = _tools(body)
        if "ping" in tools:
            return _call("ping", {}, 0), "tool_calls"
        rf = ((body.get("response_format") or {}).get("json_schema") or {}).get("name")
        attempt = 1 if "[재시도 피드백]" in user else 0
        if rf == "AnswerOut" and "검수자가 다음 이유로 탈락" in user:
            self._c2_retried.add(uid)
        if "JudgeOut" in tools and uid in self._c2_retried:
            attempt = 1
        if "JudgeOut" in tools:
            return self._judge(body, user, uid, attempt, tools)
        if rf == "QuestionOut":
            return self._gen("q", user, uid, attempt)
        if rf == "AnswerOut":
            return self._gen("a", user, uid, attempt)
        if rf == "JudgeOut":  # 한 번 호출 판정(쓰지 않지만 막지 않음)
            return self._judge(body, user, uid, attempt, tools)
        if rf == "Answer":
            return _content({"answer": "ok"}), "stop"
        return {"role": "assistant", "content": "2"}, "stop"

    # ── 생성
    def _gen(self, step: str, user: str, uid: str, attempt: int) -> tuple[dict[str, Any], str]:
        mode = self.knobs.mode("gen", uid, attempt)
        if ":" in mode:
            pre, mode = mode.split(":", 1)
            if pre != step:
                mode = "faithful"
        if mode == "refuse":
            return _content(
                {
                    "question": "죄송하지만 답할 수 없습니다.",
                    "answer": "죄송하지만 답할 수 없습니다.",
                    "evidence": [],
                }
            ), "stop"
        if mode == "empty":
            return _content({"question": "", "answer": "", "evidence": []}), "stop"
        if mode == "bad_json":
            return {"role": "assistant", "content": '{"question": '}, "stop"
        finish = "length" if mode == "length" else "stop"
        obj = self._question(user, mode) if step == "q" else self._answer_obj(user, mode)
        msg = _content(obj)
        if mode == "think":
            msg["content"] = json.dumps(
                {k: (f"<think>음</think>{v}" if isinstance(v, str) else v) for k, v in obj.items()},
                ensure_ascii=False,
            )
        return msg, finish

    @staticmethod
    def _name(user: str, src: str, core: Mapping[str, Any]) -> str:
        name = _between(user, "<이름>", "</이름>").strip()
        if name and name != "(제목 없음)":
            return name.split(" > ")[-1] if " > " in name else name
        for k in ("term", "rule_key"):
            if core.get(k):
                return str(core[k])
        if core.get("pair"):
            return str(core["pair"][0])
        if core.get("elements"):
            return C.key_phrase(core["elements"][0], 3) or "이 업무"
        return C.key_phrase(src[:120], 3) or "이 업무"

    def _question(self, user: str, mode: str) -> dict[str, Any]:
        src = _between(user, "<원문>", "</원문>")
        core = _core(user)
        form = _between(user, "꼴:", "\n").strip().split(" ")[0]
        name = self._name(user, src, core)
        src_label = _between(user, "원천:", "\n")
        if "법령" in src_label or "행정규칙" in src_label:
            name = _between(user, "<이름>", "</이름>").strip()
        n = f"「{name}」" if name and not name.startswith("「") else name
        if form == "정의":
            q = f"{n}에서 말하는 {core.get('term', '그 용어')}의 뜻은 무엇입니까?"
        elif form == "절차":
            q = f"{n}에 따른 처리 절차는 어떤 순서로 진행됩니까?"
        elif form == "요건":
            q = f"{n}에서 정한 요건을 모두 설명하십시오."
        elif form == "사례":
            if "법령" not in src_label and "행정규칙" not in src_label and core.get("elements"):
                n = C.key_phrase(
                    core["elements"][0], 3
                )  # 그 밖 층은 규정 열쇠(머리)를 질문에 쓰지 않음 — 규칙 문장의 앞 낱말로 대상을 밝힘
            q = f"경찰관 갑은 {n}에 관한 업무를 처리하던 중 민원인의 요청을 받았습니다. 이 경우 갑은 어떤 규정을 따라야 합니까?"  # 묶음 1.2: 구체 상황(sg.q_situation)
        elif form == "두":
            p = core.get("pair") or ["앞 구간", "뒤 구간"]
            k1, k2 = (
                C.key_phrase(re.sub(r"^.*?\(|\)$", "", p[0]), 2) or p[0],
                C.key_phrase(re.sub(r"^.*?\(|\)$", "", p[1]), 2) or p[1],
            )
            q = f"{n}에서 {k1}에 관한 부분과 {k2}에 관한 부분은 어떻게 다릅니까?"
        else:
            q = f"{n}에서 정한 내용의 목적은 무엇입니까?"
        if mode == "context":
            q = "위 글에 따르면 " + q
        elif mode == "metadata":
            q = f"{n}은 언제 개정되었습니까?"
        elif mode == "no_name":
            q = "이 절차는 어떤 순서로 진행됩니까?"
        elif mode == "leak":
            q = q.rstrip("?") + " " + " ".join(core.get("elements") or []) + "?"
        elif mode == "new_value":
            q = q.rstrip("?") + " 9999일 안에 처리해야 합니까?"
        elif mode == "chinese":
            q = q + " 漢字"
        return {"question": q}

    def _answer_obj(self, user: str, mode: str) -> dict[str, Any]:
        src = _between(user, "<원문>", "</원문>")
        core = _core(user)
        question = _between(user, "<질문>", "</질문>").strip()
        m = re.search(r"「「(.+?)」 (제\S+?)에 따르면」", user)
        if m:
            lead = f"「{m.group(1)}」 {m.group(2)}에 따르면"
        else:
            nm = _between(user, "<이름>", "</이름>").strip()
            lead = f"{nm if nm and nm != '(제목 없음)' else self._name(user, src, core)}에 따르면"
        els = list(core.get("elements") or [])
        if mode == "drop" and len(els) > 1:
            els = els[:-1]
        if core.get("term"):
            body = f"{core['term']}의 뜻은 「{els[0]}」라고 정하고 있습니다."
            ev = els[0]
        elif core.get("rule_key"):
            body = f"「{els[0]}」라고 정하고 있습니다. 따라서 이 상황에는 그 규정이 적용됩니다."
            ev = els[0]
        elif core.get("pair"):
            p = core["pair"]
            body = f"「{p[0]}」과 「{p[1]}」는 서로 다른 사항을 정하고 있습니다."
            ev = p[0]
        elif els:
            word = "순서대로 " if core.get("kind") == "steps" else ""
            body = f"{word}" + ", ".join(f"「{e}」" for e in els) + "이(가) 해당합니다."
            ev = els[0]
        else:
            ev = _first_sentence(src) or src.strip().split("\n")[0][:60]
            body = f"「{ev}」라고 설명하고 있습니다."
        ans = f"{lead} {body}"
        if mode == "new_value":
            ans += " 이 처리는 9999일 안에 마쳐야 합니다."
        elif mode == "handa":
            ans = ans.replace("있습니다.", "있다.").replace("해당합니다.", "해당한다.")
        elif mode == "context":
            ans = "위 자료에 따르면 " + ans
        elif mode == "echo":
            ans = question
        evidence = (
            [{"quote": ev}]
            if mode != "no_evidence"
            else [{"quote": "원문에 전혀 없는 지어낸 근거 문장입니다"}]
        )
        return {"answer": ans, "evidence": evidence}

    # ── 판정(도구 반복)
    def _judge(
        self, body: dict[str, Any], user: str, uid: str, attempt: int, tools: list[str]
    ) -> tuple[dict[str, Any], str]:
        mode = self.knobs.mode("judge", uid, attempt)
        n_tool = sum(1 for m in body["messages"] if m["role"] == "tool")
        src = _between(user, "<원문>", "</원문>")
        cand = _between(user, "<후보>", "</후보>")
        quote = _first_sentence(src) or src.strip()[:30]
        segs = [s for s in FC.quoted_segments(cand) if s in src]
        if segs:
            quote = segs[0]
        if mode == "incomplete":
            return _call("read_source", {}, n_tool), "tool_calls"
        if n_tool == 0 and "verify_quote" in tools:
            return _call("verify_quote", {"quote": quote}, n_tool), "tool_calls"
        reason = None
        if mode == "judge-follows":
            reason = self._follows(src, cand, _core(user))
        elif mode == "fail":
            reason = "distorted"
        elif mode == "fail_question":
            reason = "not_self_contained"
        item_of = {
            "distorted": "conditions_kept",
            "core_wrong": "core_correct",
            "unsupported": "grounded",
            "not_self_contained": "self_contained",
        }
        bad = item_of.get(reason or "", "")
        out = {
            "checklist": [{"item": it, "ok": it != bad} for it in CHECK_ITEMS],
            "verdict": "fail" if reason else "pass",
            "reasons": [reason] if reason else [],
            "quotes": [{"claim": "근거", "quote": quote}],
        }
        return _call("JudgeOut", out, n_tool), "tool_calls"

    @staticmethod
    def _follows(src: str, cand: str, core: Mapping[str, Any]) -> str | None:
        _missing, added = FC.value_diff(
            FC.value_counter(src), FC.value_counter(cand), allow_repeat=True
        )
        if added or (FC.article_tokens(cand) - FC.article_tokens(src)):
            return "distorted"
        if set(FC.boundary_pairs(cand, FC.DEFAULT_BOUNDARY_TERMS)) - set(
            FC.boundary_pairs(src, FC.DEFAULT_BOUNDARY_TERMS)
        ):
            return "distorted"
        if FC.modality_classes(cand) - FC.modality_classes(src):
            return "distorted"
        keys = [C.key_phrase(e) for e in core.get("elements") or [] if C.key_phrase(e)]
        if core.get("kind") in ("steps", "set") and keys:
            if C.all_present(cand, keys):
                return "core_wrong"
            if core.get("kind") == "steps" and not C.order_ok(cand, keys)[0]:
                return "core_wrong"
            extra = cand.count("「") - len(core.get("elements") or [])
            if extra > 0 and "또한" in cand:
                return "core_wrong"
        return None
