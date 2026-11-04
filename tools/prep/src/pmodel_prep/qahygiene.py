# SPDX-License-Identifier: Apache-2.0
"""QA 글은 바꾸지 않고 가벼운 위생과 사용 불가를 구분한다(H21)."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from . import hygiene

MINOR = ("char", "symbol", "jamo", "markup", "space")
UNUSABLE = ("missing_answer", "link_list", "unpaired_title", "code_damage")


def counts(
    rec: dict[str, Any], fields: list[tuple[str, str]], cx: hygiene.Ctx, policy: Any
) -> Counter[str]:
    out: Counter[str] = Counter()
    for _path, text in fields:
        gate = hygiene.gate(text, cx, jamo_unrestored=False)
        for key in MINOR:
            out[key] += gate.items.get(key, 0)
    if policy is None:
        return out
    answer = rec.get("answer") or {}
    answered = any(
        v not in (None, "", [], {}) for k, v in answer.items() if k not in ("kind", "type")
    )
    dialogue = rec.get("dialogue") or {}
    answered = answered or any(
        m.get("role") == "assistant" and (m.get("text") or "").strip()
        for m in dialogue.get("messages", [])
        if isinstance(m, dict)
    )
    preference = rec.get("preference") or {}
    answered = answered or bool(preference.get("chosen") or preference.get("preferred"))
    if not answered:
        out["missing_answer"] = 1
    question = str((rec.get("prompt") or {}).get("question") or "")
    if len(re.findall(r"\[[^\]\n]+\]\(https?://[^)]+\)", question)) >= policy.link_list_min:
        out["link_list"] = 1
    if (
        len(question.strip()) <= policy.title_max_chars
        and re.fullmatch(policy.title_pattern, question.strip())
        and question.strip() in str(answer.get("text") or "")
    ):
        out["unpaired_title"] = 1
    # 들여쓰기가 통째로 소실된 Python 조각만 제외한다. 일부 오류를 설명하는
    # 정상 질의/답변 속 코드, 서로 다른 조각의 문맥은 일괄 제외하지 않는다.
    for _path, text in fields:
        lines = [s for s in text.splitlines() if s.strip() and not s.lstrip().startswith("#")]
        headers = []
        has_definition = False
        for i, line in enumerate(lines[:-1]):
            if re.match(
                r"\s*(?:async\s+def|def|class|for|while|if|elif|else|try|except|with)\b.*:\s*$",
                line,
            ):
                has_definition |= bool(re.match(r"\s*(?:async\s+def|def|class)\b", line))
                nxt = lines[i + 1]
                headers.append((len(line) - len(line.lstrip()), len(nxt) - len(nxt.lstrip())))
        if has_definition and headers and all(a == b == 0 for a, b in headers):
            out["code_damage"] = 1
    return out


def flags(out: Counter[str], policy: Any) -> list[str]:
    if policy is None:
        return ["hygiene_fail"] if any(out.values()) else []
    result = ["hygiene_mark"] if any(out[k] for k in MINOR) else []
    if any(out[k] for k in UNUSABLE):
        result.append("hygiene_fail")
    return result
