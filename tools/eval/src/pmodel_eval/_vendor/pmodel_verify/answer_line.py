# vendored from: packages/pmodel-verify/src/pmodel_verify/answer_line.py
# sha256: 4a422ee5dfc5d2ccf7eb092d15f7754c2f379294e47f809117e8f2f2fea0261d
# SPDX-License-Identifier: Apache-2.0
"""`answer-line-1` — 모든 보상·채점 검증기(판 vf-2)가 먼저 거치는 답 줄 추출(trainset 계약 §6.1).

1. NFC.
2. 생각 구간을 버림: `<think>…</think>` 짝마다 지움 · 닫는 표지만 있으면 마지막 `</think>` 까지 지움 · 여는 표지만 있으면 그 뒤를 모두 지움.
3. 남은 글에서 **마지막** `답:`(전각 쌍점 포함) 줄의 뒤 글만 읽음 — 줄 머리의 꾸밈(`**`·`#`·`-`·`>`)은 허용. 없으면 None.
표준 라이브러리만.
"""

from __future__ import annotations

import re
import unicodedata

_PAIR = re.compile(r"<think>.*?</think>", re.S)
_LINE = re.compile(r"^[ \t>#*\-]*\**\s*답\s*\**\s*[:：]\s*(.*?)\s*$")


def strip_thinking(text: str) -> str:
    t = _PAIR.sub("", unicodedata.normalize("NFC", text))
    if "</think>" in t:
        t = t.rsplit("</think>", 1)[1]
    if "<think>" in t:
        t = t.split("<think>", 1)[0]
    return t


def extract(text: str) -> str | None:
    """답 줄의 뒤 글(앞뒤 공백·꾸밈 `**` 를 뗌). 답 줄이 없거나 뒤 글이 비면 None."""
    found = None
    for line in strip_thinking(text).splitlines():
        m = _LINE.match(line)
        if m:
            found = m.group(1)
    if found is None:
        return None
    found = found.strip().strip("*").strip()
    return found or None
