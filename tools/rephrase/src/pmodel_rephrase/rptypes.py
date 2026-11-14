# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·FC·G·RC·SCK)
"""다르게쓰기 공용 타입·작은 도우미 — 요청 쪽(`rpreq`)과 검사 쪽(`rpchk`)이 함께 쓰되 서로 import 하지 않도록 따로 둔 자리(엔진 설계 §E5.1 GE47).

여기에는 단위(`Unit`)·갈래 판정·고르기 도우미처럼 **요청 본문도 검사 결과도 짓지 않는** 것만 둔다.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .params import RephraseParams

TOOL = "rephrase"

LEGAL_STRATA = ("law", "admrule")
STRATA_ALL = ("law", "admrule", "precedent", "manual", "textbook", "kci")
#: 마크다운 표 줄이 글자의 이 몫을 넘는 조각은 생성 전에 `skipped(table_heavy)` — 표는 글자 그대로여야 해서 다르게 쓸 거리가 없음(학습은 원문을 되풀이)
TABLE_HEAVY_SHARE = 0.5


# ───────────────────────────── 단위 ─────────────────────────────


@dataclass
class Unit:
    id: str
    text: str
    source: str
    stratum: str
    doc_id: str
    n: int
    sha256: str
    split: str | None
    style: str
    audience: str
    row: Mapping[str, Any]

    @property
    def legal(self) -> bool:
        return self.stratum in LEGAL_STRATA

    @property
    def assignment(self) -> str:
        return f"{self.style}/{self.audience}"


def stratum_of(row: Mapping[str, Any], strata: Mapping[str, Sequence[str]] | None) -> str | None:
    pilot = row["metadata"]["chunk"].get("pilot")
    if pilot:
        return str(pilot["stratum"])
    for name, sources in (strata or {}).items():
        if row["source"] in sources:
            return name
    return None


def take_spread[T_](
    items: Sequence[T_], limit: int, stratum: Callable[[T_], str | None]
) -> list[T_]:
    """표본 실행 --limit: 층(이름순)마다 돌아가며 하나씩 뽑아 앞 N개가 한 층에 몰리지 않게 — 입력 순서(id 순)를 그대로 유지해 돌려줌."""
    by: dict[str, list[int]] = {}
    for i, it in enumerate(items):
        by.setdefault(stratum(it) or "", []).append(i)
    picked: list[int] = []
    rank = 0
    while len(picked) < limit and any(rank < len(v) for v in by.values()):
        for k in sorted(by):
            if rank < len(by[k]) and len(picked) < limit:
                picked.append(by[k][rank])
        rank += 1
    return [items[i] for i in sorted(picked)]


def neighbor_index(rows: Iterable[Mapping[str, Any]]) -> dict[tuple[str, int], str]:
    return {
        (r["metadata"]["chunk"]["doc_id"], r["metadata"]["chunk"]["n"]): r["text"] for r in rows
    }


def law_name_table(rows: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """약칭 → 정식 이름 — 입력 조각 metadata.src 의 법령명 칸(없으면 빈 표). 사전에 없으면 도구가 null 을 돌려줌.
    판 2.13 — 실제 원천의 키는 밑줄이 있는 「법령명_한글」·「법령명약칭」 이다(옛 키 「법령명한글」·「법령약칭명」 도 받음 — qagen 판 3.3 의 같은 고침). 옛 판은 밑줄 키를 못 읽어 약칭 표가 거의 비었다."""
    out: dict[str, str] = {}
    for r in rows:
        src = r["metadata"].get("src")
        if isinstance(src, Mapping):
            full = src.get("법령명_한글") or src.get("법령명한글") or src.get("행정규칙명")
            abbr = src.get("법령명약칭") or src.get("법령약칭명")
            if isinstance(full, str) and isinstance(abbr, str) and abbr.strip():
                out[unicodedata.normalize("NFC", abbr.strip())] = unicodedata.normalize("NFC", full)
    return out


def norm1(s: str) -> str:
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


# ───────────────────────────── C1 ─────────────────────────────


def speech_level_of(p: RephraseParams, audience: str) -> str | None:
    """독자의 기대 어체(handa|hamnida) — config rephrase.speech_levels 에 없으면 None(어체 혼용만 봄)."""
    return (p.speech_levels or {}).get(audience)
