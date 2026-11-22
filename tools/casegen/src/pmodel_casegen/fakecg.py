# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(OT)
"""시험용 fake 엔진(엔진 `fake` — 파라미터로만 고름, 네트워크 없음). 응답은 요청(과 손잡이 `PMODEL_FAKE_KNOBS`)만의 결정적 함수.

칸은 요청 몸통으로 가른다 — 구조 출력 이름 `RenderOut`(서류 단계)·`QuestionsOut`(문항 단계)·도구 목록의 `JudgeOut`(판정·망침 칸 — 도구 반복).
손잡이(엔진 `FakeKnobs` 그대로): gen = faithful(기본 — 모든 결정 검사를 지나는 기록·문항) · 서류 단계 망침 `r:field_leak`·`r:real_name`·`r:no_changes`·
`r:copy`·`r:damage`·`r:emergency`·`r:meta`·`r:place`·`r:undeclared` · 문항 단계 망침 `q:longest`(정답 보기가 늘 가장 긺)·`q:no_record`·`q:bad_basis`·`q:leak` ·
두 단계 공통 refuse·bad_json. judge = judge-follows(기본 — 정답 보기 번호가 질문 계획의 정답과 맞으면 pass) · pass · pass_quote_facts(통과 + 범죄사실 첫 줄 인용 — CG4) · fail · fail_record(서류 쪽 이유) · fail_no_record(문항 쪽 — 기록 없이 풀림) · incomplete.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Mapping
from typing import Any

from . import offense_table as OT
from ._vendor.pmodel_gen.canon import canonical, sha_hex
from ._vendor.pmodel_gen.errors import AuthFailure, TransportFailure
from ._vendor.pmodel_gen.fake import FakeKnobs
from ._vendor.pmodel_gen.transport import Engine, EngineResult

CHECK_ITEMS = (
    "legal_valid",
    "single_answer",
    "distractors_founded",
    "changes_harmless",
    "statements_complete",
    "labels_ok",
    "rationale_ok",
    "no_meta",
    "record_used",
)
#: 망침 시험용 실존 인물 대역(시험 차단 목록에 넣는 지어낸 이름 — 실존 인물 이름을 시험에 넣지 않음)
FAKE_BLOCKED = "홍길순"
#: 시험 판결 fixture(casegen_testlib)의 원천 지명 — 서류 칸에는 가려져 보이지 않아 `r:place` 손잡이가 이 값을 심음(cg-check-3)
FAKE_SOURCE_PLACE = "서울특별시 서초구"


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


def _h(s: str) -> int:
    return int(hashlib.sha256(s.encode("utf-8")).hexdigest()[:8], 16)


def _won(v: int) -> str:
    return f"{v:,}원"


def _date(iso: str) -> str:
    p = iso.split("-")
    return f"{int(p[0])}. {int(p[1])}." + (f" {int(p[2])}." if len(p) > 2 else "")


_C2_RETRIED: set[str] = set()


class CasegenFakeEngine(Engine):
    name = "fake"
    version = "fake-cg-1"

    def __init__(self, knobs: FakeKnobs | None = None, *, served_model: str = "fake-model") -> None:
        self.knobs = knobs or FakeKnobs()
        self.served_model = served_model
        self.sent = 0
        self._c2_retried = _C2_RETRIED

    async def get_json(self, path: str) -> dict[str, Any]:
        if path.rstrip("/").endswith("models"):
            return {"data": [{"id": self.served_model, "max_model_len": 32768}]}
        return {"version": "fake"}

    async def chat(self, body: dict[str, Any]) -> EngineResult:
        self.sent += 1
        if self.knobs.die_after_sent is not None and self.sent > self.knobs.die_after_sent:
            os._exit(77)
        user = _user(body)
        uid = _between(user, "사건 id:", "\n").strip()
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
        if rf == "QuestionsOut" and "검수자가 다음 이유로 탈락" in user:
            self._c2_retried.add(uid)
        if "JudgeOut" in tools and uid in self._c2_retried:
            attempt = 1
        if "JudgeOut" in tools or rf == "JudgeOut":
            return self._judge(body, user, uid, attempt, tools)
        if rf in ("RenderOut", "QuestionsOut"):
            step = "r" if rf == "RenderOut" else "q"
            mode = self.knobs.mode("gen", uid, attempt)
            if ":" in mode:
                pre, mode = mode.split(":", 1)
                if pre != step:
                    mode = "faithful"
            if mode == "refuse":
                return {"role": "assistant", "content": "죄송하지만 작성할 수 없습니다."}, "stop"
            if mode == "bad_json":
                return {"role": "assistant", "content": '{"record": '}, "stop"
            obj = self._render(user, mode) if step == "r" else self._questions(user, mode)
            return _content(obj), "stop"
        return {"role": "assistant", "content": "2"}, "stop"

    # ── 서류 단계
    @staticmethod
    def _brief(user: str) -> dict[str, Any]:
        brief = _between(user, "<사건 요약>", "</사건 요약>")
        cast = [
            ln[2:].split(": ", 1)
            for ln in _between(user, "<등장인물>", "</등장인물>").split("\n")
            if ln.startswith("- ") and ": " in ln
        ]
        # 옮긴 날짜 — 판 5 묶음(cg-check-3)부터 「범죄사실의 날짜: 2025-03-02, …」(옮긴 날짜만), 그 전 「2015-03-02 → 2025-03-02」
        dates = re.findall(
            r"\d{4}-\d{2}(?:-\d{2})? → (\d{4}-\d{2}(?:-\d{2})?)", brief
        ) or re.findall(r"\d{4}-\d{2}(?:-\d{2})?", _between(brief, "범죄사실의 날짜:", ")"))
        amounts = [
            int(x.replace(",", ""))
            for x in re.findall(r"([\d,]+)원", _between(brief, "범죄사실의 금액(그대로 씀):", "\n"))
        ]
        total = re.search(r"합계 금액\(기록에 적지 않음[^)]*\): ([\d,]+)원", brief)
        if total:
            amounts = [a for a in amounts if a != int(total.group(1).replace(",", ""))]
        prior = re.search(r"집행 종료일 (\d{4}-\d{2}-\d{2})", brief)
        place = _between(brief, "장소:", " —").strip()
        return {
            "cast": cast,
            "dates": dates,
            "amounts": amounts,
            "prior": prior.group(1) if prior else None,
            "place": place,
            "property": "재산범죄: 예" in brief,
            "complaint": "고소장: 쓸 수 있음" in brief,
            "victim": "피해자 종류: 없음" not in brief,
            "emergency": "긴급체포를 쓸 수 있음" in brief,
            "facts": _between(user, "<범죄사실>", "</범죄사실>"),
        }

    def _render(self, user: str, mode: str) -> dict[str, Any]:
        b = self._brief(user)
        names = {r: n for r, n in b["cast"]}
        sus = next((n for r, n in b["cast"] if r.startswith("피고인")), "피의자")
        cop = names.get("담당 경찰관", "담당 경찰관")
        wit = names.get("참고인", "참고인")
        d0 = _date(b["dates"][0]) if b["dates"] else "사건 당일"
        place = b["place"] or "관할 구역"
        docs = [
            {
                "name": "112 신고 접수",
                "text": f"{d0} {place} 소재 업소에서 신고가 접수되었습니다. 출동한 경찰관 {cop}이(가) 현장을 확인하였습니다.",
            }
        ]
        lines = [f"문: 진술인은 {sus}입니까.", f"답: 예, 제가 {sus}입니다."]
        for d in b["dates"]:
            lines.append(f"문: {_date(d)}에 무엇을 하였습니까.")
            lines.append("답: 그날 있었던 일을 그대로 말씀드리겠습니다.")
        for a in b["amounts"]:
            lines.append(f"문: {_won(a)}은 어떤 돈입니까.")
            lines.append(f"답: 그 일과 관련하여 오간 돈이 {_won(a)}입니다.")
        lines.append("문: 더 할 말이 있습니까.")
        lines.append("답: 제가 한 일을 다시 설명드릴 수 있습니다.")
        docs.append({"name": "피의자신문조서", "text": "\n".join(lines)})
        if b["victim"] and b["complaint"]:
            vic = next(
                (
                    n
                    for r, n in b["cast"]
                    if not r.startswith("피고인") and r not in ("담당 경찰관", "참고인")
                ),
                wit,
            )
            docs.append(
                {
                    "name": "진술조서",
                    "text": f"진술인 {vic}은(는) {d0} 무렵의 일을 기억하는 대로 진술하였습니다. 진술인은 그 일로 마음이 상했다고 하였습니다.",
                }
            )
        rep = [f"경찰관 {cop}은(는) 관계인 {wit}을(를) 만나 사실관계를 확인하였습니다."]
        if b["prior"]:
            rep.append(
                f"전과 조회 결과 {sus}은(는) {_date(b['prior'])} 앞선 형의 집행을 마쳤습니다."
            )
        docs.append({"name": "수사보고", "text": " ".join(rep)})
        changes: list[dict[str, Any]] | None = []
        additions = ["신고 접수와 출동 경위를 더함"]
        if mode == "field_leak":
            docs[-1]["text"] += "\n적용법조: 형법 제1조"
        elif mode == "real_name":
            docs[-1]["text"] += f" 참고로 {FAKE_BLOCKED}도 현장에 있었습니다."
        elif mode == "no_changes":
            changes = None
        elif mode == "copy":
            docs[-1]["text"] += " " + re.sub(r"\s+", " ", b["facts"])[:60]
        elif mode == "damage":
            docs[-1]["text"] += " 피해금액은 확인되지 않았습니다."
        elif mode == "emergency":
            docs[-1]["text"] += " 경찰관은 피의자를 긴급체포하였습니다."
        elif mode == "meta":
            docs[-1]["text"] += " (가명)"
        elif mode == "place":
            m = re.search(r"([가-힣]+(?:특별시|광역시|도) [가-힣]+(?:시|군|구))", b["facts"])
            # 판 5 묶음부터 서류 칸 범죄사실은 원천 지명을 「○○」 로 가려 보임 — 보이지 않으면 시험 판결 fixture 의 원천 지명(casegen_testlib)을 씀
            docs[-1]["text"] += f" 사건 장소는 {m.group(1) if m else FAKE_SOURCE_PLACE}입니다."
        elif mode == "undeclared":
            docs[-1]["text"] += " 별도로 9,999,999원이 오갔습니다."
        rec: dict[str, Any] = {"documents": docs, "additions": additions}
        if changes is not None:
            rec["facts_changed"] = changes
        return {"record": rec}

    # ── 문항 단계
    def _questions(self, user: str, mode: str) -> dict[str, Any]:
        plan = [
            ln
            for ln in _between(user, "<꼴 계획>", "</꼴 계획>").split("\n")
            if re.match(r"^Q\d+\. 꼴 ", ln)
        ]
        src = _between(user, "<원천>", "</원천>")
        rec = _between(user, "<기록>", "</기록>")
        jl = re.findall(r"^\[(J\d+)\]", src, re.M)
        ll = re.findall(r"^\[(L\d+-\d+)\]", src, re.M)
        rl = re.findall(r"^\[(R\d+-\d+)\] (.*)$", rec, re.M)
        sus = next((m.group(1) for m in re.finditer(r"제가 ([가-힣]{3})입니다", rec)), "피의자")
        uid = _between(user, "사건 id:", "\n").strip()
        out = []
        offense_names = sorted({OT.name_key(str(r["offense"])) for r in OT.ROWS})
        for i, ln in enumerate(plan, 1):
            form = re.match(r"^Q\d+\. 꼴 ([a-z_]+)\(", ln).group(1)  # type: ignore[union-attr]
            kind = re.search(r"답 꼴 ([a-z]+)", ln).group(1)  # type: ignore[union-attr]
            need_rec = "기록 문장(R…) 필수" in ln
            basis = [jl[0]] if jl else []
            if form in ("arrest", "prosecution", "apply_article", "confiscation") and ll:
                basis.append(ll[0])
            amount_line = next((lab for lab, t in rl if "원" in t), None)
            date_line = next((lab for lab, t in rl if re.search(r"\d{4}\. \d+\.", t)), None)
            pick = (
                amount_line
                if form.startswith("amount")
                else (date_line if form == "repeat_date" else None)
            )
            if rl:
                basis.append(pick or rl[(i - 1) % len(rl)][0])
            if mode == "no_record" and need_rec:
                basis = [b for b in basis if not b.startswith("R")]
            if mode == "bad_basis":
                basis = ["J999"]
            hv = _h(f"tag:{uid}:{i}")
            tag = chr(0xAC00 + hv % 11172) + chr(
                0xAC00 + (hv // 11172) % 11172
            )  # 사건마다 다른 한글 두 자(숫자·이름을 가린 틀이 사건 사이에 겹치지 않게)
            q = f"사건({tag})에서 {sus}의 행위에 관한 「{form}」 물음으로, 다음 가운데 기록과 원천에 비추어 맞는 것은 무엇입니까?"
            options: list[str] = []
            answer = ""
            if kind == "choice":
                toks = re.search(r"정답 보기는 「(.*?)」 가운데", ln)
                gold = toks.group(1).split(" / ") if toks else []
                # 〔묶음 판 6〕 죄명 정답 보기 글을 도구가 정함
                fixed = re.search(r"정답 보기 글: 「(.*?)」", ln)
                if form == "apply_offense" and fixed:
                    avoid = re.findall(
                        r"「(.*?)」", ln.split("다른 보기 셋은", 1)[-1].split("글자를", 1)[0]
                    )
                    right = f"{fixed.group(1)}가 성립한다고 보는 것이 타당하다"
                    others = [
                        f"{o}죄가 성립한다"
                        for o in offense_names
                        if all(g not in o for g in avoid) and len(o) <= 8
                    ][:3]
                elif form == "apply_offense" and gold:
                    right = f"{gold[0]}죄가 성립한다고 보는 것이 타당하다"
                    others = [
                        f"{o}죄가 성립한다"
                        for o in offense_names
                        if all(g not in o for g in gold) and len(o) <= 8
                    ][:3]
                elif gold:
                    right = f"이 사건은 「{gold[0]}」 쪽으로 보는 것이 타당하다"
                    pool = {
                        "prosecution": [
                            "검사의 승인이 따로 필요하다",
                            "아무 조건 없이 언제나 기소한다",
                            "법원의 허가가 먼저 필요하다",
                        ],
                        "arrest": [
                            "현행범일 때에만 체포한다",
                            "영장 발부 뒤에만 체포한다",
                            "보호자 동의가 있어야 체포한다",
                        ],
                        "concurrence": [
                            "포괄일죄로 한 죄만 성립한다",
                            "흡수관계로 한 죄만 성립한다",
                            "누범 관계로 한 죄만 남는다",
                        ],
                    }
                    others = list(
                        pool.get(form, ["첫째 설명이 맞다", "둘째 설명이 맞다", "셋째 설명이 맞다"])
                    )
                else:
                    right = f"기록의 사실({tag})은 판결 범죄사실과 같은 흐름이라 보는 것이 타당하다"
                    others = [
                        f"기록의 사실({tag})은 범죄사실과 무관하다",
                        f"기록({tag})만으로는 알 수 없다",
                        f"기록의 사실({tag})은 다른 사람의 일이다",
                    ]
                pad = " — 기록과 원천의 여러 문장을 함께 보아도 달리 볼 사정이 없다"
                if mode == "longest":
                    right = right + pad
                else:
                    others[0] = (
                        others[0] + pad
                    )  # 정답이 늘 가장 긴 보기가 되지 않게(cg.length_balance)
                k = _h(f"{uid}:{i}") % 4
                options = others[:k] + [right] + others[k:3]
                answer = str(k + 1)
            elif kind in ("set",):
                keys = re.search(r"정답 조문\(이것만\): (.*)$", ln)
                answer = keys.group(1) if keys else ""
            elif kind in ("date", "amount"):
                val = re.search(r"정답 값: (\S+)", ln)
                v = val.group(1) if val else ""
                answer = _date(v) if kind == "date" and v else (_won(int(v)) if v.isdigit() else v)
            if mode == "leak":
                q = q + " " + (answer if kind != "choice" else options[int(answer) - 1])
            rationale = (
                " ".join(f"[{b}]" for b in basis) + " 의 문장에 비추어 보면 위 답이 맞습니다."
            )
            out.append(
                {
                    "form": form,
                    "question": q,
                    "options": options,
                    "answer": answer,
                    "basis": basis,
                    "rationale": rationale,
                }
            )
        return {"questions": out}

    # ── 판정(도구 반복)
    def _judge(
        self, body: dict[str, Any], user: str, uid: str, attempt: int, tools: list[str]
    ) -> tuple[dict[str, Any], str]:
        mode = self.knobs.mode("judge", uid, attempt)
        n_tool = sum(1 for m in body["messages"] if m["role"] == "tool")
        src = _between(user, "<원천>", "</원천>")
        first = next(
            (
                re.sub(r"^\[[JL][\d-]+\] ", "", ln)
                for ln in src.split("\n")
                if re.match(r"^\[[JL][\d-]+\] ", ln)
            ),
            "",
        )
        if mode == "incomplete":
            return _call("read_source", {}, n_tool), "tool_calls"
        if n_tool == 0 and "verify_quote" in tools:
            return _call("verify_quote", {"quote": first}, n_tool), "tool_calls"
        reason = None
        if mode == "fail":
            reason = "answer_not_unique"
        elif mode == "fail_record":
            reason = "record_invalid"
        elif mode == "fail_no_record":
            reason = "record_not_needed"  # 문항 쪽(기록 없이 풀림 — 판 2 점검 항목 record_used) — 고쳐 쓰기 대상
        elif mode == "judge-follows":
            reason = self._follows(user)
        item_of = {
            r: i
            for i, r in zip(
                CHECK_ITEMS,
                (
                    "record_invalid",
                    "answer_not_unique",
                    "distractor_unfounded",
                    "fact_change_affects",
                    "statement_missing",
                    "label_misread",
                    "rationale_wrong",
                    "meta_phrase",
                    "record_not_needed",
                ),
                strict=True,
            )
        }
        bad = item_of.get(reason or "", "")
        out = {
            "checklist": [{"item": it, "ok": it != bad} for it in CHECK_ITEMS],
            "verdict": "fail" if reason else "pass",
            "reasons": [reason] if reason else [],
            "quotes": [{"claim": "근거", "quote": first}],
        }
        if (
            mode == "pass_quote_facts"
        ):  # 통과하되 판결 범죄사실 첫 줄도 인용(레코드 meta 에서 걸러지는지 — D2-0602)
            fl = next(
                (
                    x
                    for x in _between(user, "<판결 범죄사실>", "</판결 범죄사실>").split("\n")
                    if x.strip()
                ),
                "",
            )
            out["quotes"] = [{"claim": "사실", "quote": fl.strip()}, *out["quotes"]]
        return _call("JudgeOut", out, n_tool), "tool_calls"

    @staticmethod
    def _follows(user: str) -> str | None:
        """판정 따름 — 객관식 문항의 정답 보기가 「타당하다」 꼴(대역 생성기가 정답 보기에만 쓰는 말)이 아니면 정답이 하나가 아님(망침 표본 감도 시험용)."""
        view = _between(user, "<문항>", "</문항>")
        for blk in re.split(r"\n(?=Q\d+ )", view):
            opts = re.findall(r"^\s+[①②③④] (.*)$", blk, re.M)
            ans = re.search(r"^\s+정답: (\S+)", blk, re.M)
            if opts and ans and ans.group(1).isdigit():
                k = int(ans.group(1)) - 1
                right = opts[k] if 0 <= k < len(opts) else ""
                if "타당하다" not in right:
                    return "answer_not_unique"
        return None
