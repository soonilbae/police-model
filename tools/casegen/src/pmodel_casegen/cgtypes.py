# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(J·SK·FM·OT·CC)
"""casegen 자리 타입·문장 번호·자리 계획(docs/tools/casegen.md §4·§6).

- 자리 = 판결 문서 하나(`CaseUnit` — 엔진 단위 꼴: id·sha256·text·stratum·skip_reason·assignment).
  `text` = 모델에게 주는 원천 글(판결 절 + 현행 조문 문장)을 번호 없이 이은 것 — 엔진의 `{source}` 자리이자 판정 인용 재대조의 원문.
- 문장 번호(계약 §6 인용 좌표): 판결 절 `[J<n>]`·현행 조문 `[L<i>-<j>]`·서류 `[R<k>-<j>]`. 모델은 번호만 내고 도구가 번호 → 원천 좌표·글로 바꾼다.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import forms as FM
from . import judgment as J
from . import offense_table as OT
from . import skeleton as SK
from .statute import StatuteIndex

TOOL = "casegen"
STRATUM = "precedent"
#: 문장 끝(이 뒤 공백에서 나눔) — 「2014. 3. 5.」 같은 날짜의 점에서는 나누지 않음
_SENT_END = re.compile(r"(?<=[다요음함됨임것])\.(?=\s)|(?<=[다요])\.(?=$)")
_LIST_HEAD = re.compile(r"^[\s\-*]*")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Sent:
    """번호 붙은 문장 하나 — 원천 좌표 [start, end)(그 문서 글 기준 코드포인트)."""

    label: str
    source: str  #: judgment | law | record
    doc_id: str
    start: int
    end: int
    text: str
    key: str | None = None  #: 법령 문장이면 조 열쇠

    def as_record(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "doc_id": self.doc_id,
            "start": self.start,
            "end": self.end,
            "quote": self.text,
        }


def split_spans(text: str, a: int, b: int) -> list[tuple[int, int]]:
    """글 [a, b) → 문장 구간 — 줄로 나눈 뒤(목록 머리표 「- 」는 뗌) 「…다.」 뒤 공백에서 나눔. 빈 구간은 뺌."""
    out: list[tuple[int, int]] = []
    pos = a
    for line in text[a:b].split("\n"):
        ls, le = pos, pos + len(line)
        pos = le + 1
        lead = len(_LIST_HEAD.match(line).group(0)) if _LIST_HEAD.match(line) else 0  # type: ignore[union-attr]
        s = ls + lead
        cur = s
        for m in _SENT_END.finditer(text, s, le):
            e = m.end()
            if text[cur:e].strip():
                out.append(_trim(text, cur, e))
            cur = e
        if text[cur:le].strip():
            out.append(_trim(text, cur, le))
    return out


def _trim(text: str, s: int, e: int) -> tuple[int, int]:
    while s < e and text[s].isspace():
        s += 1
    while e > s and text[e - 1].isspace():
        e -= 1
    return s, e


def facts_span(view: J.JudgmentView) -> tuple[int, int] | None:
    """판결 범죄사실 절의 원천 구간 [start, end) — 번호를 주지 않고 근거로도 받지 않는 구간(사람 결정 D2-0602 · 계약 §6 인용 좌표)."""
    return (view.facts.start, view.facts.end) if view.facts is not None else None


def in_facts(span: tuple[int, int] | None, start: int, end: int) -> bool:
    """구간 [start, end) 이 범죄사실 절과 한 글자라도 겹치는가."""
    return span is not None and start < span[1] and end > span[0]


def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def quote_in_facts(facts: str, quote: str) -> bool:
    """판정 인용 글이 범죄사실 절 글 안에 있는가(공백 정규화) — 레코드 meta 에 싣지 않을 인용(D2-0602)."""
    q = _ws(quote)
    return bool(q) and bool(facts) and q in _ws(facts)


def judgment_sents(view: J.JudgmentView) -> list[Sent]:
    """판결 절 가운데 **법령의 적용·판단**(문서 순서)의 문장에 `[J<n>]`.

    〔CG4 · 사람 결정 D2-0602〕 범죄사실 절 문장에는 번호를 주지 않는다 — 원천 날짜·지명·회사명이 가상화한 기록 옆에 실리지 않게.
    사실 근거는 가상화한 기록 `[R…]` 로만. 판단 절이 범죄사실 절 안에 겹쳐 잡혀도 겹친 문장은 뺀다.
    """
    fs = facts_span(view)
    secs = [s for s in (view.application, *view.judge) if s is not None]
    secs = sorted(secs, key=lambda s: s.start)
    out: list[Sent] = []
    seen: set[tuple[int, int]] = set()
    for s in secs:
        for a, b in split_spans(view.text, s.start, s.end):
            if J.is_signature(view.text[a:b]):
                continue  # 판사 서명 줄은 싣지 않음(관여자 실명)
            if in_facts(fs, a, b) or (a, b) in seen:
                continue
            seen.add((a, b))
            out.append(Sent(f"J{len(out) + 1}", "judgment", view.doc_id, a, b, view.text[a:b]))
    return out


def law_sents(
    statute: StatuteIndex,
    keys: Sequence[str],
    held: frozenset[tuple[str, str]] | set[tuple[str, str]],
) -> list[Sent]:
    """현행 조문(조 열쇠 순서)의 문장에 `[L<i>-<j>]` — 보존 목록 조 단위는 싣지 않음(cg.k5_held_article 의 앞막이)."""
    out: list[Sent] = []
    i = 0
    for k in keys:
        a = statute.article(k)
        if a is None or (a.doc_id, a.art) in held:
            continue
        i += 1
        d = statute.laws[a.law]
        for j, (s, e) in enumerate(split_spans(d.text, a.start, a.end), 1):
            out.append(Sent(f"L{i}-{j}", "law", a.doc_id, s, e, d.text[s:e], k))
    return out


def record_sents(documents: Sequence[tuple[str, str]]) -> list[Sent]:
    out: list[Sent] = []
    for k, (_name, text) in enumerate(documents, 1):
        for j, (s, e) in enumerate(split_spans(text, 0, len(text)), 1):
            out.append(Sent(f"R{k}-{j}", "record", f"record:{k}", s, e, text[s:e]))
    return out


def numbered(sents: Iterable[Sent], heads: Mapping[str, str] | None = None) -> str:
    """번호 붙인 원천 글 — 법령 문장은 조가 바뀔 때 머리 한 줄(「(형법 제347조)」)."""
    lines: list[str] = []
    cur = None
    for s in sents:
        grp = s.label.split("-")[0] if s.source != "judgment" else "J"
        if heads is not None and grp != cur and grp in heads:
            lines.append(heads[grp])
        cur = grp
        lines.append(f"[{s.label}] {s.text}")
    return "\n".join(lines)


def law_heads(sents: Iterable[Sent]) -> dict[str, str]:
    out: dict[str, str] = {}
    for s in sents:
        if s.source == "law" and s.key:
            grp = s.label.split("-")[0]
            law, art = s.key.split("|", 1)
            out.setdefault(grp, f"({law} {art})")
    return out


# ───────────────────────────── 자리 ─────────────────────────────


@dataclass(frozen=True)
class CaseUnit:
    """자리 하나 — 엔진 단위 꼴(id·sha256·text·stratum·skip_reason·assignment) + 뼈대·원천 문장·범죄사실 글."""

    id: str
    sha256: str
    text: str
    stratum: str = STRATUM
    skip_reason: str | None = None
    assignment: str | None = None
    sk: SK.Skeleton | None = None
    sents: tuple[Sent, ...] = ()
    facts: str = ""
    #: 범죄사실 절의 판결 원천 구간 [start, end)(cg.k5_basis 가 이 구간의 judgment 근거를 탈락으로 — D2-0602)
    facts_span: tuple[int, int] | None = None
    judgment_sha256: str = ""
    group_id: str = ""
    gold: Mapping[str, Any] = field(default_factory=dict)
    #: run 끝 훅이 읽는 검사 값(파라미터에서 — longest_option_max·record_evidence_min{min, of}). 단위 열쇠에 들지 않음
    limits: Mapping[str, Any] = field(default_factory=dict)

    @property
    def axes(self) -> dict[str, str]:
        return {"stratum": STRATUM}

    @property
    def forms(self) -> tuple[str, ...]:
        return self.sk.forms if self.sk is not None else ()


def law_keys_for(sk: SK.Skeleton) -> list[str]:
    """원천에 실을 현행 조 — 죄명 조·소추조건 조 + 꼴이 쓰는 조(긴급체포 형사소송법 제200조의3 · 누범 형법 제35조 · 몰수 조 · 공동정범 제30조 · 미수 제25조)."""
    keys: list[str] = list(sk.offense_keys)
    for p in sk.prosecution:
        keys.append(p["key"])
    extra = {
        "arrest": ["형사소송법|제200조의3"],
        "repeat_date": ["형법|제35조"],
        "confiscation": list(sk.confiscation_keys),
        "co_principal": ["형법|제30조"],
        "attempt": ["형법|제25조"],
    }
    for f in sk.forms:
        keys += extra.get(f, [])
    out: list[str] = []
    for k in keys:
        if k not in out and k not in sk.old_law:
            out.append(k)
    return out


def gold_of(sk: SK.Skeleton, statute: StatuteIndex) -> dict[str, Any]:
    """skeleton 꼴의 정답(코드가 뼈대에서 계산 — 〔GA23〕). tokens = 정답 보기가 담을 글(하나라도)·다른 보기는 담지 않음."""
    g: dict[str, Any] = {}
    for f in sk.forms:
        if FM.fixed_by(f) != "skeleton":
            continue
        if f == "apply_offense":
            cores = []
            for o in sk.offenses:
                core = re.sub(r"\(.*?\)", "", o)
                m = re.search(r"\((.*?)\)", o)
                cores.append(m.group(1) if m and core.endswith("위반") else core)
            g[f] = {"kind": "tokens", "any": sorted(set(cores))}
        elif f == "apply_article":
            g[f] = {"kind": "articles", "keys": list(sk.offense_keys)}
        elif f == "prosecution":
            kinds = {p["kind"] for p in sk.prosecution}
            any_ = (
                ["의사에 반하여", "처벌을 원하지", "처벌불원", "반의사불벌"]
                if "no_will" in kinds
                else ["고소가 있어야", "친고죄"]
            )
            g[f] = {"kind": "tokens", "any": any_, "basis": [p["key"] for p in sk.prosecution]}
        elif f == "arrest":
            ok = sk.max_years is not None and sk.max_years >= 3
            g[f] = {
                "kind": "tokens",
                "any": (["할 수 있", "가능"] if ok else ["할 수 없", "불가"]),
                "max_years": sk.max_years,
                "phrase": dict(sk.max_phrase or {}),
            }
        elif f == "repeat_date" and sk.repeat is not None:
            g[f] = {"kind": "date", "value": sk.repeat["gold"]}
        elif f == "concurrence":
            g[f] = {
                "kind": "tokens",
                "any": (
                    ["상상적 경합"]
                    if sk.concurrence == "imaginative"
                    else ["실체적 경합", "경합범"]
                ),
            }
        elif f == "amount_calc" and sk.amount_total is not None:
            g[f] = {"kind": "amount", "value": sk.amount_total}
        elif f == "amount_lookup" and sk.fact_amounts:
            g[f] = {"kind": "amount", "value": max(sk.fact_amounts)}
        elif f == "confiscation":
            g[f] = {
                "kind": "articles",
                "keys": [k for k in sk.confiscation_keys if statute.article(k) is not None],
            }
    return g


def make_unit(
    view: J.JudgmentView,
    sk: SK.Skeleton,
    statute: StatuteIndex,
    held_items: frozenset[tuple[str, str]] | set[tuple[str, str]],
    limits: Mapping[str, Any] | None = None,
) -> CaseUnit:
    js = judgment_sents(view)
    ls = law_sents(statute, law_keys_for(sk), held_items)
    sents = tuple(js + ls)
    facts = view.body(view.facts)
    # 원천 글 = 범죄사실(번호 없음 — 판정 칸 대조·인용 재대조용) + 번호 붙는 문장. 문항 칸에는 번호 붙은 문장만 감(cgreq.source_block)
    text = "\n".join([*([facts] if facts else []), *(s.text for s in sents)])
    gold = gold_of(sk, statute)
    assignment = json.dumps(
        {
            "forms": list(sk.forms),
            "cast": [list(c) for c in sk.cast],
            "region": list(sk.region),
            "year_shift": sk.year_shift,
            "gold": gold,
            "rule": SK.SKELETON_RULE,
            "table": OT.OFFENSE_TABLE_VERSION,
            "forms_version": FM.FORMS_VERSION,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return CaseUnit(
        id=view.doc_id,
        sha256=sha(text + "\n" + assignment),
        text=text,
        assignment=assignment,
        sk=sk,
        sents=sents,
        facts=facts,
        facts_span=facts_span(view),
        judgment_sha256=sha(view.text),
        group_id=view.doc_id,
        gold=gold,
        limits=dict(limits or {}),
    )


def skipped_unit(doc_id: str, reason: str) -> CaseUnit:
    return CaseUnit(id=doc_id, sha256="", text="", skip_reason=reason)


__all__ = [
    "CaseUnit",
    "STRATUM",
    "Sent",
    "TOOL",
    "facts_span",
    "gold_of",
    "in_facts",
    "judgment_sents",
    "quote_in_facts",
    "law_heads",
    "law_keys_for",
    "law_sents",
    "make_unit",
    "numbered",
    "record_sents",
    "skipped_unit",
    "split_spans",
]
