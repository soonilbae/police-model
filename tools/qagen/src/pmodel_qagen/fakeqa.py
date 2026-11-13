# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(G)
"""시험용 fake 엔진의 qagen 전용 확장 — 공용 `gencore.FakeEngine`(rephrase 와 같은 사본)은 손대지 않고, 새 꼴(응용)의 대역 동작만 여기서 더한다.

응용 문항은 「짧은 상황 + 질문」 꼴이어야 1차 검사(`qg.application_ok`)를 통과하므로, 기본 대역이 낸 질문 앞에 상황 한 문장을 붙인다.
정답 되짚기(왕복)는 기본 대역이 질문 안의 「'…'에서 '무엇'에 해당하는 말은」 꼴을 찾는 방식이라 앞에 문장이 붙어도 그대로 동작한다.
"""

from __future__ import annotations

import re
from typing import Any

from . import gencore as G


class QagenFakeEngine(G.FakeEngine):
    @staticmethod
    def _qa_prefix(user: str) -> str:
        """출처 줄의 법령 이름 + (프롬프트의 지식 열쇠 안내에 든) 조문 번호 — 1차 검사 `qg.key_named` 가 법령 이름과 조문 번호를 함께 요구하므로 대역도 그렇게 말한다."""
        title = G._between(user, "출처:", "\n").strip()
        m = re.search(r"조문 번호 「(제[^」]+)」", user)
        key = f"{title} {m.group(1)}" if title and m else title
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
        if "꼴: application" in user and mode == "faithful":
            span = G._between(user, "<정답 구절>", "</정답 구절>").strip()
            sent = G._between(user, "<정답 문장>", "</정답 문장>").strip()
            blank = sent.replace(span, "무엇", 1)
            text = (
                f"{self._qa_prefix(user)}경찰관 A 가 현장에서 다음 상황에 놓였다. "
                f"'{blank}'에서 '무엇'에 해당하는 말은 무엇입니까?"
            )
            return self._finish(final, {"question": text}, body), "stop", ""
        return super()._qa_gen(mode, user, final, n_tool_msgs, tools, body)
