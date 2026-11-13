# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(G)
"""시험용 fake 엔진의 qagen 전용 확장 — 공용 `gencore.FakeEngine`(rephrase 와 같은 사본)은 손대지 않고, 새 꼴(응용)의 대역 동작만 여기서 더한다.

판 3.2 — 응용은 「상황의 값이 규칙의 기준을 충족하나」 판단이라 정답이 「예」·「아니오」(코드가 규칙 값과 상황 값을 비교해 정함)다. 대역은
① 생성: 프롬프트 안내의 상황 값 「x」 를 넣은 짧은 상황 + 충족 여부 질문을 짓고 ② 왕복: 질문 속 값과 원문의 규칙 문장(`qakit.compare_spec`)을 맞대 라벨을 되짚고
③ 판정(judge-follows): 「예/아니오」 정답은 값 검사(상황 값은 원문에 없는 값)를 건너뛴다.
"""

from __future__ import annotations

import re
from typing import Any

from . import gencore as G
from . import qakit as K

_VAL = re.compile(
    r"(?<![\d.])(\d[\d,]*)\s*(개월|시간|퍼센트|킬로미터|미터|주|일|분|초|년|세|명|회|건|개|배|%|원|km|kg|cm|m)"
)


class QagenFakeEngine(G.FakeEngine):
    @staticmethod
    def _qa_prefix(user: str) -> str:
        """출처 줄의 법령 이름 + (프롬프트의 지식 열쇠 안내에 든) 조문 번호 — 1차 검사 `qg.key_named` 가 법령 이름과 조문 번호를 함께 요구하므로 대역도 그렇게 말한다."""
        title = G._between(user, "출처:", "\n").strip()
        m = re.search(r"조문 번호 「(제[^」]+)」", user)
        key = f"{title} {m.group(1)}" if title and m else title
        if not key:
            # 판 3.3 — 교재·논문·매뉴얼은 프롬프트의 「주제 이름 「…」」 가운데 첫 이름을 밝힘(1차 검사 `qg.key_named` 의 주제 이름 점검)
            t = re.search(r"주제 이름 「([^」]+)」", user)
            key = t.group(1) if t else ""
        return f"{key}에 따를 때, " if key else ""

    def _qa_gen(
        self,
        mode: str,
        user: str,
        final: str | None,
        n_tool_msgs: int,
        tools: list[str],
        body: dict[str, Any],
    ) -> tuple[dict[str, Any], str, str]:
        if "응용 문항(식별형" in user and mode == "faithful":
            # 판 3.3 — 식별형 응용: 규칙의 조건절을 그대로 푼 짧은 상황 + 「이 상황에서 …」 식별 질문(정답 주체·조치는 쓰지 않음)
            ms = re.search(r"규칙은 「([^」]+)」 일 때 「([^」]+)」 라고 합니다", user)
            md = re.search(
                r"규칙은 「([^」]+)」 일 때 이 조치를 하라고 합니다\(주체: ([^)]*)\)", user
            )
            if ms:
                text = (
                    f"{self._qa_prefix(user)}담당자 A 는 {ms.group(1)} 처리하고 있다. "
                    f"이 상황에서 {ms.group(2)} 사람은 누구입니까?"
                )
            else:
                subj = md.group(2) if md and not md.group(2).startswith("(") else "담당자"
                cond = md.group(1) if md else ""
                text = (
                    f"{self._qa_prefix(user)}{subj} A 는 {cond} 처리하고 있다. "
                    "이 상황에 적용되는 조치는 무엇입니까?"
                )
            return self._finish(final, {"question": text}, body), "stop", ""
        if "꼴: application" in user and mode == "faithful":
            m = re.search(r"상황의 값 「([^」]+)」", user)
            x = m.group(1) if m else "10일"
            text = (
                f"{self._qa_prefix(user)}경찰관 A 는 기준일로부터 {x} 만에 업무를 처리했다. "
                "이는 규칙이 정한 기준을 충족합니까?"
            )
            return self._finish(final, {"question": text}, body), "stop", ""
        return super()._qa_gen(mode, user, final, n_tool_msgs, tools, body)

    @staticmethod
    def _qa_judge(src: str, qa: dict[str, str]) -> tuple[str, str]:
        if qa["kind"] == "질문" and re.match(r"(?:예|아니오)\b", qa["answer"]):
            # 응용(적용 판단) — 정답은 라벨이라 원문에 없고, 상황 값은 코드가 정한 값이라 원문에 없는 것이 정상
            if re.search(r"이 글에 따르면|위 글|본문에 따르면|제시문", qa["text"]):
                return "fail", "context_dependent"
            return "pass", "other"
        return G.FakeEngine._qa_judge(src, qa)

    @staticmethod
    def _qa_roundtrip(mode: str, src: str, user: str) -> str:
        q = G._between(user, "<질문>", "</질문>").strip()
        if (
            mode not in ("wrong", "blank")
            and "이 상황" in q
            and q.endswith(("누구입니까?", "무엇입니까?"))
        ):
            # 판 3.3 — 식별형 응용: 질문 속 조건절을 가진 원문 규칙 문장에서 주체 또는 조치를 되짚음
            for s0, e0 in K.sentence_spans(src):
                sent = src[s0:e0]
                spec = K.ident_spec(sent)
                if spec and sent[spec["cond"][0] : spec["cond"][1]] in q:
                    if q.endswith("누구입니까?") and spec["subject"]:
                        return sent[spec["subject"][0] : spec["subject"][1]]
                    return sent[spec["duty"][0] : spec["duty"][1]]
            return ""
        if mode not in ("wrong", "blank") and "충족합니까" in q:
            vals = [(m.group(1), m.group(2)) for m in _VAL.finditer(q)]
            if not vals:
                return ""
            x, unit = int(vals[0][0].replace(",", "")), vals[0][1]
            for s0, e0 in K.sentence_spans(src):
                sent = src[s0:e0]
                for m in _VAL.finditer(sent):
                    if m.group(2) != unit:
                        continue
                    spec = K.compare_spec(sent, m.start(), m.end())
                    if spec is not None and spec["unit"] == unit:
                        return "예" if K.compare_holds(spec["op"], x, spec["n"]) else "아니오"
            return ""
        return G.FakeEngine._qa_roundtrip(mode, src, user)
