# SPDX-License-Identifier: Apache-2.0
"""시험용 fake 엔진(엔진 `fake` — 파라미터로만 고름, 네트워크 없음). 응답은 요청(과 손잡이 `PMODEL_FAKE_KNOBS`)만의 결정적 함수.

칸은 요청 몸통으로 가른다 — 구조 출력 이름 `WriteOut`(쓰기 단계)·`AssessOut`(눈 가린 판정 단계)·도구 목록의 `JudgeOut`(판정·망침 칸 — 도구 반복).
원문은 사용자 메시지의 <원문 문장>…</원문 문장>, 진술은 <진술>…</진술>, 관련 문장은 <관련 문장> 의 번호 줄에서 읽는다. 차이 구간은 이 파일 안 셈(검사 모듈 egrules 를 쓰지 않음 — 대역이 검사기와 같은 셈으로 맞춰지지 않게).

손잡이(엔진 `FakeKnobs` 그대로 — 칸 이름 gen·judge 에 방식 문자열 또는 attempt 별 목록, by_unit 으로 문장 id 일부마다):
- gen(쓰기·눈 가린 판정 두 단계 공통 — 앞머리 `w:`·`a:` 로 한 단계만): faithful(기본 — 한 자리 바꿈) · abstain · abstain_empty(만들지 않음 + 빈 진술) ·
  two_spots · whole · neg_add · neg_only · particle · absolutizer · wild_number · wrong_decl · head_anaphora · copy_neighbor(관련 문장 1 을 진술로) · refuse · bad_json ·
  눈 가린 판정 `a:same`·`a:undecidable`·`a:elsewhere`·`a:off_point`·`a:bad_quote`(기본 a:follows — 원문과 다르면 false, 관련 문장과 같으면 elsewhere)
- gen 앞머리 `v:`(참 보기 판정 단계 VetOut — 기본 ok): `v:bad`(standalone 아니오) · `v:broken`(intact 아니오) · `v:sha<NN>`(문장 sha256 앞 8 자리 % 100 < NN 이면 bad —
  실데이터 건조 실행에서 일부만 걸리게) · `v:missing`(verdict ok 인데 current_fact 칸 거짓 — 코드가 verdict 만 믿지 않는지)
- 판정 칸 원문 점검(사용자 턴에 <원문 점검> 이 있을 때만 src_* 세 칸 — 기본 모두 참): judge 방식 `src_bad`(src_current_fact 거짓) · `src_missing`(세 칸을 적지 않음) ·
  `src_sha<NN>`(v:sha 와 같은 해시 — 두 판정이 같은 문장을 거름)
- judge: judge-follows(기본 — 진술 = 원문이면 fail not_false, 진술 = 관련 문장이면 fail true_elsewhere, 그 밖 pass) · pass(언제나 pass — 망침 감도 시험) · fail ·
  label_same · elsewhere · off_point · bad_quote · incomplete
- 판 3 결함 코드별 질문 codes{ga,na,ma,ba,sa}(계약 §20.2 — 기본 모두 거짓, code_note 빈 글): 눈 가린 판정 `a:code_<칸>`(그 칸 참 — 나머지 답은 a:follows 그대로) ·
  `a:nocodes`(codes 칸을 적지 않음) · 판정 `code_<칸>`(verdict pass·나머지 judge-follows 그대로인데 그 칸 참 — 코드 대조 c2.eg_codes 시험) · `nocodes` ·
  `code_sha<NN>`(진술 sha256 앞 8 자리 % 100 < NN 이면 codes.ba 참 — 보정 건조 실행에서 일부만)
- 판 5 채택 규칙 판 2(계약 §20.11): 눈 가린 판정 `a:code_ba_seed<NN>`(요청 시드 sha256 앞 8 자리 % 100 < NN 이면 codes.ba 참 — 같은 요청 바이트의 둘째 호출(배정 「r1」)과
  첫 호출의 표가 갈리게) · 판정 `easy`(verdict fail · 이유 implausible — 쉬움 한 표) · `easy_ba`(verdict pass · codes.ba 참) · `multi`(verdict fail · 이유 multi_point — 기록만)
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from typing import Any

from ._vendor.pmodel_gen.canon import canonical, sha_hex
from ._vendor.pmodel_gen.errors import AuthFailure, TransportFailure
from ._vendor.pmodel_gen.fake import FakeKnobs
from ._vendor.pmodel_gen.transport import Engine, EngineResult

#: 기본 쓰기 — 차례대로 처음 맞는 바꿈 하나(원문, 새 글, 종류)
SWAPS: tuple[tuple[str, str, str], ...] = (
    ("검사에게", "법원에", "agent"),
    ("지체 없이", "7일 이내에", "term"),
    ("하여야 한다", "할 수 있다", "modality"),
    ("할 수 있다", "하여야 한다", "modality"),
    ("경찰서장", "시·도경찰청장", "agent"),
    ("허가", "신고", "procedure"),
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


def _neighbors(user: str) -> list[str]:
    out = []
    for ln in _between(user, "<관련 문장>", "</관련 문장>").split("\n"):
        m = re.match(r"^\d+\. (.*)$", ln)
        if m:
            out.append(m.group(1))
    return out


def _span(a: str, b: str) -> tuple[int, int, int, int]:
    """최소 차이 구간 — (원문 시작, 원문 끝, 진술 시작, 진술 끝)."""
    p = 0
    while p < len(a) and p < len(b) and a[p] == b[p]:
        p += 1
    s = 0
    while s < len(a) - p and s < len(b) - p and a[-1 - s] == b[-1 - s]:
        s += 1
    return p, len(a) - s, p, len(b) - s


def _word_around(s: str, i: int, j: int, min_len: int = 1) -> str:
    """구간 [i, j) 를 감싸는 어절(들) — 판정의 point·quote 로 씀. `min_len` 보다 짧으면 뒤(끝이면 앞) 어절을 더 붙임(인용 재대조는 4 자 이상)."""
    a = s.rfind(" ", 0, i) + 1
    b = s.find(" ", j)
    b = b if b >= 0 else len(s)
    while b - a < min_len and (b < len(s) or a > 0):
        if b < len(s):
            nb = s.find(" ", b + 1)
            b = nb if nb >= 0 else len(s)
        else:
            a = s.rfind(" ", 0, a - 1) + 1
    return s[a:b]


def write_out(src: str, mode: str, neighbors: list[str]) -> dict[str, Any]:
    empty = {"abstain": True, "kind": "none", "from": "", "to": "", "why_false": ""}
    if mode == "abstain":
        return {**empty, "statement": "만들지 않음"}
    if mode == "abstain_empty":
        return {**empty, "statement": ""}

    def out(frm: str, to: str, kind: str, st: str | None = None) -> dict[str, Any]:
        return {
            "abstain": False,
            "kind": kind,
            "from": frm,
            "to": to,
            "statement": st if st is not None else src.replace(frm, to, 1),
            "why_false": f"원문은 「{frm}」이다.",
        }

    if mode == "copy_neighbor" and neighbors:
        return out(src[:4], neighbors[0][:4], "scope", neighbors[0])
    if mode == "neg_add":
        return out("한다.", "하지 아니한다.", "effect", re.sub(r"한다\.$", "하지 아니한다.", src))
    if mode == "neg_only":
        st = src.replace("하지 아니한다", "한다", 1).replace("되지 아니한다", "된다", 1)
        return out("아니한다", "한다", "effect", st)
    if mode == "particle":
        w = src.split(" ", 1)[0]
        nw = w[:-1] + ("이" if w.endswith("은") else "은")
        return out(w, nw, "agent")
    if mode == "absolutizer":
        last = src.rsplit(" ", 1)
        return out(last[-1], "반드시 " + last[-1], "modality", last[0] + " 반드시 " + last[-1])
    if mode == "wild_number":
        m = re.search(r"(\d+)(일|개월|년|시간)", src)
        if m:
            return out(m.group(0), m.group(1) + "00년", "term")
    if mode == "head_anaphora":
        w = src.split(" ", 1)[0]
        return out(w, "그러나 " + w, "concept")
    if mode == "whole":
        return out(
            src,
            "이 문장은 법률과 무관한 다른 내용으로 모두 바꾼 글입니다.",
            "concept",
            "이 문장은 법률과 무관한 다른 내용으로 모두 바꾼 글입니다.",
        )
    hits = [(f, t, k) for f, t, k in SWAPS if f in src]
    if mode == "two_spots" and len(hits) >= 2:
        (f1, t1, k1), (f2, t2, _k2) = hits[0], hits[1]
        return out(f1, t1, k1, src.replace(f1, t1, 1).replace(f2, t2, 1))
    if hits:
        f, t, k = hits[0]
        if mode == "wrong_decl":
            return {**out(f, t, k), "from": "엉뚱한 구절", "to": "다른 구절"}
        return out(f, t, k)
    m = re.search(r"(\d+)(일|개월|년|시간)", src)
    if m:
        n = int(m.group(1))
        return out(m.group(0), f"{n * 2 if n > 1 else n + 1}{m.group(2)}", "term")
    return {**empty, "statement": "만들지 않음"}


def _sha_hit(text: str, mode: str, prefix: str) -> bool:
    if not mode.startswith(prefix):
        return False
    try:
        cut = int(mode[len(prefix) :])
    except ValueError:
        return False
    return int(sha_hex(text)[:8], 16) % 100 < cut


def vet_out(src: str, mode: str) -> dict[str, Any]:
    ok = {"verdict": "ok", "standalone": True, "current_fact": True, "intact": True, "reasons": []}
    if mode == "bad" or _sha_hit(src, mode, "sha"):
        return {**ok, "verdict": "bad", "standalone": False, "reasons": ["context_dependent"]}
    if mode == "broken":
        return {**ok, "verdict": "bad", "intact": False, "reasons": ["broken"]}
    if mode == "missing":
        return {**ok, "current_fact": False}
    return ok


CODE_KEYS = ("ga", "na", "ma", "ba", "sa")


def codes_of(mode: str, st: str, seed: Any = None) -> dict[str, Any] | None:
    """판 3 codes 칸 — 기본 모두 거짓. `code_<칸>` 그 칸 참 · `code_sha<NN>` 진술 해시로 ba 참 · `code_ba_seed<NN>` 요청 시드 해시로 ba 참 · `nocodes` 칸 없음(None)."""
    if mode == "nocodes":
        return None
    c = dict.fromkeys(CODE_KEYS, False)
    if mode.startswith("code_ba_seed"):
        c["ba"] = _sha_hit(str(seed), mode, "code_ba_seed")
    elif mode == "easy_ba":
        c["ba"] = True
    elif mode.startswith("code_sha"):
        c["ba"] = _sha_hit(st, mode, "code_sha")
    elif mode.startswith("code_") and mode[5:] in CODE_KEYS:
        c[mode[5:]] = True
    return c


def _with_codes(out: dict[str, Any], mode: str, st: str, seed: Any = None) -> dict[str, Any]:
    c = codes_of(mode, st, seed)
    if c is not None:
        out["codes"] = c
        out["code_note"] = (
            "가짜 엔진 — " + "·".join(k for k, v in c.items() if v) if any(c.values()) else ""
        )
    return out


def assess_out(
    src: str, st: str, mode: str, neighbors: list[str], seed: Any = None
) -> dict[str, Any]:
    return _with_codes(_assess_core(src, st, mode, neighbors), mode, st, seed)


def _assess_core(src: str, st: str, mode: str, neighbors: list[str]) -> dict[str, Any]:
    if mode in ("same", "undecidable"):
        return {"label": mode, "point": "", "made_true_by": [], "quote": src[:12]}
    a0, a1, b0, b1 = _span(src, st)
    point = _word_around(st, b0, max(b1, b0 + 1)) if st != src else ""
    quote = _word_around(src, a0, max(a1, a0 + 1), 6) if st != src else src[:12]
    label = "false" if st != src else "same"
    made = [i for i, n in enumerate(neighbors, 1) if n == st]
    if mode == "elsewhere":
        made = [1]
    if mode == "off_point":
        point = st.split(" ", 1)[0] if b0 > len(st.split(" ", 1)[0]) else st.rsplit(" ", 1)[-1]
    if mode == "bad_quote":
        quote = "원문에 없는 구절입니다"
    return {"label": label, "point": point, "made_true_by": made, "quote": quote}


class ExamgenFakeEngine(Engine):
    name = "fake"
    version = "fake-eg-1"

    def __init__(self, knobs: FakeKnobs | None = None, *, served_model: str = "fake-model") -> None:
        self.knobs = knobs or FakeKnobs()
        self.served_model = served_model
        self.sent = 0

    async def get_json(self, path: str) -> dict[str, Any]:
        if path.rstrip("/").endswith("models"):
            return {"data": [{"id": self.served_model, "max_model_len": 32768}]}
        return {"version": "fake"}

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        self.sent += 1
        if self.knobs.die_after_sent is not None and self.sent > self.knobs.die_after_sent:
            os._exit(77)
        user = _user(body)
        uid = _between(user, "문장 id:", "\n").strip()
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
        return EngineResult(raw=raw, status=200, tries=1, latency_ms=[1.0])

    def _answer(self, body: dict[str, Any], user: str, uid: str) -> tuple[dict[str, Any], str]:
        tools = _tools(body)
        if "ping" in tools:
            return _call("ping", {}, 0), "tool_calls"
        rf = ((body.get("response_format") or {}).get("json_schema") or {}).get("name")
        attempt = 1 if "[재시도 피드백]" in user else 0
        src = _between(user, "<원문 문장>\n", "\n</원문 문장>")
        nb = _neighbors(user)
        if "JudgeOut" in tools or rf == "JudgeOut":
            return self._judge(body, user, uid, src, nb)
        if rf == "VetOut":
            mode = self.knobs.mode("gen", uid, attempt)
            mode = mode.split(":", 1)[1] if mode.startswith("v:") else "ok"
            return _content(vet_out(_between(user, "<문장>\n", "\n</문장>"), mode)), "stop"
        if rf in ("WriteOut", "AssessOut"):
            step = "w" if rf == "WriteOut" else "a"
            mode = self.knobs.mode("gen", uid, attempt)
            if ":" in mode:
                pre, mode = mode.split(":", 1)
                if pre != step:
                    mode = "faithful"
            if mode == "refuse":
                return {"role": "assistant", "content": "죄송하지만 작성할 수 없습니다."}, "stop"
            if mode == "bad_json":
                return {"role": "assistant", "content": '{"statement": '}, "stop"
            if step == "w":
                return _content(write_out(src, mode, nb)), "stop"
            st = _between(user, "<진술>\n", "\n</진술>")
            return _content(
                assess_out(src, st, mode if mode != "faithful" else "follows", nb, body.get("seed"))
            ), "stop"
        return {"role": "assistant", "content": "2"}, "stop"

    def _judge(
        self, body: dict[str, Any], user: str, uid: str, src: str, nb: list[str]
    ) -> tuple[dict[str, Any], str]:
        mode = self.knobs.mode("judge", uid, 0)
        n_tool = sum(1 for m in body["messages"] if m["role"] == "tool")
        st = _between(user, "<진술>\n", "\n</진술>")
        a0, a1, b0, b1 = _span(src, st)
        quote = _word_around(src, a0, max(a1, a0 + 1), 6) if st != src else src[:12]
        if mode == "incomplete":
            return _call("verify_quote", {"quote": quote}, n_tool), "tool_calls"
        if n_tool == 0:
            return _call("verify_quote", {"quote": quote}, n_tool), "tool_calls"
        reason = None
        label = "false"
        made: list[int] = []
        point = _word_around(st, b0, max(b1, b0 + 1)) if st != src else ""
        if (
            mode == "judge-follows"
            or mode.startswith("src_")
            or mode.startswith("code")
            or mode in ("nocodes", "easy_ba")
        ):
            if st == src:
                reason, label = "not_false", "same"
            elif st in nb:
                reason, made = "true_elsewhere", [nb.index(st) + 1]
        elif mode == "fail":
            reason = "not_false"
        elif mode == "easy":
            reason = "implausible"
        elif mode == "multi":
            reason = "multi_point"
        elif mode == "label_same":
            label = "same"
        elif mode == "elsewhere":
            made = [2]
        elif mode == "off_point":
            point = st.split(" ", 1)[0] if b0 > len(st.split(" ", 1)[0]) else st.rsplit(" ", 1)[-1]
        elif mode == "bad_quote":
            quote = "원문에 없는 구절입니다"
        out = {
            "verdict": "fail" if reason else "pass",
            "label": label,
            "point": point,
            "made_true_by": made,
            "reasons": [reason] if reason else [],
            "quotes": [{"claim": "근거", "quote": quote}],
        }
        if "<원문 점검>" in user and mode != "src_missing":
            src_ok = not (mode == "src_bad" or _sha_hit(src, mode, "src_sha"))
            out["src_standalone"] = True
            out["src_current_fact"] = src_ok
            out["src_intact"] = True
        _with_codes(out, mode, st)
        return _call("JudgeOut", out, n_tool), "tool_calls"
