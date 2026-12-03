# SPDX-License-Identifier: Apache-2.0
"""일반 몫 꼴·길이 보고 — 셈 규칙 `gp-1`(docs/tools/mix.md §36.5, 계약 상수 · 문턱·판정 없음).

measure `mix.general_profile` 의 셈 함수. §36.5 는 판 10(회차 MX-sg)의 몫이지만 판 12 회차 MX-ov(§42.3 ⑦)가 먼저 함수를 만든다 —
MX-sg 가 sft·sft-instruct-start 에 붙일 때 이 함수를 그대로 쓴다. respgen `selfgen` 의 꼴 셈(`respgen.selfgen.forms`)은 이 함수의
사본이어야 한다(도구끼리 import 하지 않음 — 사본 대조는 계약 시험).

- 대상 기록 = meta.mix.bucket 이 general · safety 인 기록(산출 기록 — 반복 사본·되새김 포함).
- assistant 글 = 기록의 assistant 턴 글 전부(턴 사이 줄바꿈 하나로 이음 — 꼴 셈). 토큰 = 턴마다 따로 센 합(턴 끝 토큰 제외).
- 문장 수 = 마지막 assistant 글에서 마지막 `답:` 줄을 뺀 글을 (?<=[.?!。])\\s+ 와 줄바꿈으로 가른 빈 아닌 조각 수.
- 라틴 과반 = assistant 글의 글자(유니코드 범주 L*) 가운데 이름이 LATIN 으로 시작하는 글자의 몫 ≥ 0.5(글자가 없으면 거짓).
- 백분위 = 최근접 순위(sftbalance.percentile 과 같은 규칙).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .sftbalance import percentile

RULE = "gp-1"
MEASURE = "mix.general_profile"
BUCKETS = ("general", "safety")
#: 긴 응답 경계(토큰 — 분석 N3 의 「바닥 후보」 재료, 문턱 아님)
LONG_TOKENS = 200
MULTI_SENTENCES = 4
LATIN_MAJOR = 0.5
_SENT = re.compile(r"(?<=[.?!" + chr(0x3002) + r"])\s+|\n")
_FENCE = re.compile(r"^```", re.MULTILINE)


def assistant_turns(rec: Mapping[str, Any]) -> list[str]:
    return [
        str(m.get("content", ""))
        for m in rec.get("messages") or []
        if isinstance(m, Mapping) and m.get("role") == "assistant"
    ]


def sentences(last: str) -> int:
    lines = last.rstrip("\n").split("\n")
    if lines and lines[-1].startswith("답:"):
        lines = lines[:-1]
    return sum(1 for x in _SENT.split("\n".join(lines)) if x.strip())


def latin_major(text: str) -> bool:
    letters = [ch for ch in text if unicodedata.category(ch).startswith("L")]
    if not letters:
        return False
    latin = sum(1 for ch in letters if unicodedata.name(ch, "").startswith("LATIN"))
    return latin / len(letters) >= LATIN_MAJOR


def forms(rec: Mapping[str, Any]) -> dict[str, bool]:
    """기록 하나의 꼴 표지 셋 — code_fence · multi_sentence · latin_major."""
    turns = assistant_turns(rec)
    text = "\n".join(turns)
    return {
        "code_fence": _FENCE.search(text) is not None,
        "multi_sentence": sentences(turns[-1] if turns else "") >= MULTI_SENTENCES,
        "latin_major": latin_major(text),
    }


def _share(a: int, b: int) -> float | None:
    return a / b if b else None


def _pct(vals: list[int], qs: Iterable[float]) -> dict[str, int | None]:
    v = sorted(vals)
    return {f"p{round(q * 100)}": percentile(v, q) for q in qs}


def profile(
    rows: Iterable[Mapping[str, Any]], count_tokens: Callable[[list[str]], list[int]]
) -> dict[str, Any]:
    """산출 기록 흐름 → measure 값. count_tokens = 글 목록 → 토큰 수 목록(이 혼합의 토크나이저, 특수 토큰 없이)."""
    acc: dict[str, dict[str, Any]] = {
        b: {"tok": [], "src": {}, "fence": 0, "multi": 0, "latin": 0, "selfgen": 0, "rw": 0}
        for b in BUCKETS
    }
    for rec in rows:
        meta = rec.get("meta") or {}
        b = (meta.get("mix") or {}).get("bucket")
        if b not in acc:
            continue
        a = acc[b]
        n = sum(count_tokens(assistant_turns(rec)))
        a["tok"].append(n)
        a["src"].setdefault(str(meta.get("source")), []).append(n)
        fm = forms(rec)
        a["fence"] += fm["code_fence"]
        a["multi"] += fm["multi_sentence"]
        a["latin"] += fm["latin_major"]
        a["selfgen"] += "selfgen" in meta
        rw = meta.get("rewrite")
        a["rw"] += isinstance(rw, Mapping) and rw.get("applied") is True
    out: dict[str, Any] = {}
    for b, a in acc.items():
        tok: list[int] = a["tok"]
        n = len(tok)
        loss = sum(tok)
        long_ = [t for t in tok if t >= LONG_TOKENS]
        out[b] = {
            "records": n,
            "loss_tokens": loss,
            "resp_tokens": {**_pct(tok, (0.5, 0.9, 0.99)), "max": max(tok) if tok else None},
            "by_source": {
                s: {"records": len(v), "resp_tokens": _pct(v, (0.5, 0.9))}
                for s, v in sorted(a["src"].items())
            },
            "code_fence_share": _share(a["fence"], n),
            "multi_sentence_share": _share(a["multi"], n),
            "latin_major_share": _share(a["latin"], n),
            "long_record_share": _share(len(long_), n),
            "long_loss_token_share": _share(sum(long_), loss),
            "self_gen_share": _share(a["selfgen"], n),
            "rewritten_share": _share(a["rw"], n),
        }
    return {"rule": RULE, "by_bucket": out}
