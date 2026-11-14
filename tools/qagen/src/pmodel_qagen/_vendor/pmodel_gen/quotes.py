# vendored from: packages/pmodel-gen/src/pmodel_gen/quotes.py
# sha256: 513eafc5ee2269e7dcb359199dd0538961814584982cbfc41cc4228a56cdf683
# SPDX-License-Identifier: Apache-2.0
"""인용 찾기·맞춤·재대조 — 판정 칸과 LLM 도구 `verify_quote` 가 같은 함수(§E2.2 `quotes`)."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

from .canon import norm_cmp
from .cells.tool_loop import ToolSpec


def verify_quote(quote: str, source: str) -> dict[str, Any]:
    """인용이 원문(NFC·공백 정규화)에 있는지와 정규화한 원문에서의 위치. 판정 도구 verify_quote 와 최종 재대조가 같은 함수(생성 공통 §G6.2)."""
    q, s = norm_cmp(quote), norm_cmp(source)
    if len(q) < 4:
        return {"found": False, "start": None, "end": None}
    i = s.find(q)
    return {"found": i >= 0, "start": i if i >= 0 else None, "end": i + len(q) if i >= 0 else None}


def norm1(s: str) -> str:
    """비교용 — NFC·소문자·공백·문장부호 제거(pbench·mix 의 norm-1 과 같은 규칙)."""
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


def find_norm(text: str, needle: str, min_len: int = 2) -> list[tuple[int, int]]:
    """`norm1` 일치로 needle 이 text 안에 나오는 모든 자리를 원문 코드포인트 반열린 구간으로."""
    n = norm1(needle)
    if len(n) < min_len:
        return []
    kept: list[str] = []
    idx: list[int] = []
    for i, c in enumerate(unicodedata.normalize("NFC", text)):
        c2 = c.casefold()
        if c.isspace() or unicodedata.category(c).startswith("P"):
            continue
        for ch in c2:
            kept.append(ch)
            idx.append(i)
    flat = "".join(kept)
    out: list[tuple[int, int]] = []
    i = flat.find(n)
    while i >= 0:
        out.append((idx[i], idx[i + len(n) - 1] + 1))
        i = flat.find(n, i + 1)
    return out


#: 정규화한 글자 수가 이보다 짧은 인용은 우연 일치가 많아 그대로 둠(= 맞추지 않음)
QUOTE_SNAP_MIN = 6


def snap_quote(quote: str, source: str) -> str | None:
    """인용이 원문과 **공백·문장부호·따옴표 종류만** 달라 정확 일치(`verify_quote`)에 실패한 경우, 원문의 실제 구간 글을 돌려줌(없으면 None).
    판 2.3(qagen)에서 옮김 — 파일럿 quote_missing 탈락의 대부분이 이 꼴(원문이 PDF 줄바꿈으로 「생각하여문제를」처럼 붙거나 「과수  사센터」처럼 갈라지고 모델이
    「‘」「’」·「“」·「"」를 섞어 옮김)이었고, 다르게쓰기도 판정이 같은 꼴로 탈락했음(판 2.5). 글자(낱말·숫자)가 다른 인용(말바꿈·요약·숫자 바꿈)은 `norm1` 일치가
    안 되므로 그대로 탈락 — 지어낸 인용은 못 통과함. 기준 = `norm1` 뒤 부분 문자열 일치 · 최소 `QUOTE_SNAP_MIN` 자 · 일치가 여러 곳이면 첫째."""
    if verify_quote(quote, source)["found"]:
        return None
    hits = find_norm(source, quote, min_len=QUOTE_SNAP_MIN)
    if not hits:
        return None
    a, b = hits[0]
    real = source[a:b]
    return real if verify_quote(real, source)["found"] else None


def snap_judge_quotes(
    structured: Mapping[str, Any] | None, source: str
) -> tuple[Mapping[str, Any] | None, list[dict[str, str]]]:
    """판정 최종 답의 인용을 `snap_quote` 로 원문 실제 글에 맞춰 새 구조를 돌려줌 — (구조, [{from, to}]). 모양이 어긋난 구조는 그대로(`check_judge` 가 `c2.parse` 로 잡음)."""
    if not isinstance(structured, dict) or not isinstance(structured.get("quotes"), list):
        return structured, []
    out: list[Any] = []
    log: list[dict[str, str]] = []
    for q in structured["quotes"]:
        if isinstance(q, dict) and isinstance(q.get("quote"), str):
            real = snap_quote(q["quote"], source)
            if real is not None:
                log.append({"from": q["quote"], "to": real})
                q = {**q, "quote": real}
        out.append(q)
    return {**structured, "quotes": out}, log


#: 한 번의 verify_quote 호출에 담을 수 있는 인용 수(넘는 몫은 대조하지 않고 ignored 로 셈 — 판정이 인용 1~3개를 내므로 넉넉히)
VERIFY_QUOTES_MAX = 8


def verify_quotes(quotes: Sequence[Any], source: str) -> dict[str, Any]:
    """인용 여럿을 한 번에 대조 — {results: [{quote, found, start, end}], ignored} (판 2.4: 인용마다 호출하던 것을 한 호출로).
    각 항목은 `verify_quote` 와 같은 함수·같은 기준이다."""
    qs = [q if isinstance(q, str) else str(q or "") for q in quotes]
    res = []
    for q in qs[:VERIFY_QUOTES_MAX]:
        r = {"quote": q[:60] + ("…" if len(q) > 60 else ""), **verify_quote(q, source)}
        if not r["found"]:
            real = snap_quote(
                q, source
            )  # 판 2.5: 공백·따옴표·부호만 다른 인용은 원문 실제 글을 알려 줌
            if real is not None:
                r["close_match"] = {
                    "quote_to_use": real,
                    "note": "공백·따옴표·부호만 달라 정확히 일치하지는 않습니다 — quote_to_use 를 그대로 복사해 인용하십시오",
                }
        res.append(r)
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
