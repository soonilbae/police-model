# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(K·G·FC·HM·P)
"""재료 뽑기 `qg-plan-1`(respgen.md §35.6) — 코드 후보(qakit 사본) + 31B 계획(JSON) + 계획 코드 확인.

1. 코드 후보(결정적): qakit `extract_candidates`(수치·기간·「수치 + 경계어」·주체·정의·호 목록·판례 결론) — 깨진 문장(`garbled_reason`)은 문장째 뺀다.
   법령·행정규칙 부칙 조각(doc_kind law_addenda·admrul_addenda)은 조각째 뺀다(qagen `exclude_addenda` 와 같은 뜻 — D2-0496).
2. 31B 계획: 청크 + 후보 목록(번호·좌표)을 주고 판단점(사실)을 고르게 함 — 출력 JSON {"facts": [{cand, kind, scope, modality, k_point, a_point}]}.
   빈 목록 허용(SOURCE_LIMITED — 셈 `chunks_empty_plan`).
3. 코드 확인(사실마다 — 어기면 그 사실만 뺌, 사유 기록): kind ∈ QG_FACT_KINDS_V1 · cand 번호가 후보 표 안 · scope·modality 가 청크 글에
   **그대로**(NFC · 공백 접기 뒤 부분 문자열) · 같은 정답 구간 두 번 없음 · 사실 수 ≤ 용도별 상한(넘으면 계획 순서대로 자름 — `plan_truncated`).

법령 이름 읽기 `law_title`·원천 갈래 `stratum_of` 는 qagen qgtypes 의 **같은 함수 사본**(함수 단위 — 시험이 소스 글을 대조).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import qgforms as G
from ._qagen import qakit as K

#: 부칙 조각 표지(qagen qgtypes.ADDENDA_DOC_KINDS 와 같은 값 — 도구끼리 import 하지 않음)
ADDENDA_DOC_KINDS = ("law_addenda", "admrul_addenda")
LEGAL_STRATA = ("law", "admrule")
#: 판 2 코드 후보 종류 — 계획이 지정한 원문 정답 구절(§35.27 ① plan-span-1 · qakit CAND_KINDS 밖 — 판 2 run 만 생김)
PLAN_SPAN_KIND = "plan_span"
#: 계획 사실 탈락 사유(닫힌 목록의 plan_* 몫 — 판정 순서 = 이 순서)
PLAN_REASONS = (
    "plan_malformed",
    "plan_kind_unknown",
    "plan_cand_invalid",
    "plan_scope_not_in_chunk",
    "plan_modality_not_in_chunk",
    "plan_duplicate_span",
    "plan_truncated",
)
#: 판 2 더함(§35.27 ① · 35.29 ⑤ 〔CR1〕 — 판 1 PLAN_REASONS 는 불변): 계획 지정 원문 구절(answer_quote) 코드 확인 다섯 사유(판정 순서 = 이 순서).
#: 판 2 run 의 qgen 보고 facts_dropped 는 PLAN_REASONS + PLAN_REASONS_V2_ADD 로 0 채움(판 1 run 은 PLAN_REASONS 만 — 판 1 보고 바이트 그대로)
PLAN_REASONS_V2_ADD = (
    "plan_span_not_in_chunk",
    "plan_span_not_unique",
    "plan_span_too_long",
    "plan_span_cross_sentence",
    "plan_span_in_scope",
)


def plan_reasons(v2: bool) -> tuple[str, ...]:
    return PLAN_REASONS + PLAN_REASONS_V2_ADD if v2 else PLAN_REASONS


# ───────────────────────────── qagen 함수 사본(qgtypes — 바이트 같은 소스) ─────────────────────────────


def law_title(row: Mapping[str, Any]) -> tuple[str | None, tuple[str, ...]]:
    """법령 이름과 약칭 — 원천이 적어 둔 필드(metadata.src)를 먼저, 없으면 조각 글의 첫 `# ` 제목(제목 휴리스틱은 마지막 수단)."""
    src = row["metadata"].get("src")
    full = abbr = None
    if isinstance(src, Mapping):
        # 판 3.3 — 실제 원천의 키는 밑줄이 있는 「법령명_한글」·「법령명약칭」(옛 키 「법령명한글」·「법령약칭명」 도 받음). 옛 판은 밑줄 키를 못 읽어 법령 조각의 60% 가 이름 없이(key_named skip) 돌았음
        full = src.get("법령명_한글") or src.get("법령명한글") or src.get("행정규칙명")
        abbr = src.get("법령명약칭") or src.get("법령약칭명")
    if not (isinstance(full, str) and full.strip()):
        m = re.search(r"^#\s+(.+?)\s*$", row["text"], re.M)
        full = m.group(1) if m else None
    abbrs = (
        (unicodedata.normalize("NFC", abbr.strip()),)
        if isinstance(abbr, str) and abbr.strip()
        else ()
    )
    return (
        unicodedata.normalize("NFC", full.strip()) if isinstance(full, str) and full else None
    ), abbrs


def stratum_of(row: Mapping[str, Any], strata: Mapping[str, Sequence[str]] | None) -> str | None:
    pilot = row["metadata"]["chunk"].get("pilot")
    if pilot:
        return str(pilot["stratum"])
    for name, sources in (strata or {}).items():
        if row["source"] in sources:
            return name
    return None


# ───────────────────────────── 접기·찾기 ─────────────────────────────

_WS = re.compile(r"\s+")


def fold(s: str) -> str:
    """NFC · 공백 접기(연속 공백 → 한 칸) · 앞뒤 공백 지움 — 「그대로」 대조의 비교 꼴(§35.6 ③)."""
    return _WS.sub(" ", unicodedata.normalize("NFC", s)).strip()


def locate_all(text: str, needle: str) -> list[tuple[int, int]]:
    """접은 needle 이 접은 text 안에 나오는 모든 자리(원문 코드포인트 반열린 구간 — 겹치는 자리 포함). 판 2 plan-span-1 ⓐ 「정확히 한 번」 셈."""
    return _hits(text, needle)


def locate(
    text: str, needle: str, *, within: tuple[int, int] | None = None
) -> tuple[int, int] | None:
    """접은 needle 이 접은 text 안에 나오는 첫 자리를 원문 코드포인트 반열린 구간으로 — within 을 주면 그 구간 안 자리를 먼저."""
    hits = _hits(text, needle)
    if not hits:
        return None
    if within is not None:
        inside = [h for h in hits if within[0] <= h[0] and h[1] <= within[1]]
        if inside:
            return inside[0]
    return hits[0]


def _hits(text: str, needle: str) -> list[tuple[int, int]]:
    n = fold(needle)
    if not n:
        return []
    t = unicodedata.normalize("NFC", text)
    kept: list[str] = []
    idx: list[int] = []
    prev_space = True
    for i, c in enumerate(t):
        if c.isspace():
            if not prev_space:
                kept.append(" ")
                idx.append(i)
            prev_space = True
            continue
        kept.append(c)
        idx.append(i)
        prev_space = False
    flat = "".join(kept)
    hits: list[tuple[int, int]] = []
    i = flat.find(n)
    while i >= 0:
        hits.append((idx[i], idx[i + len(n) - 1] + 1))
        i = flat.find(n, i + 1)
    return hits


def contains(hay: str, needle: str) -> bool:
    n = fold(needle)
    return bool(n) and n in fold(hay)


# ───────────────────────────── 청크 ─────────────────────────────


@dataclass
class Chunk:
    """조각 하나(source_chunks 기록) — heldmap 이 읽는 `text`·`row`·`doc_id` 칸을 가짐."""

    row: dict[str, Any]
    stratum: str | None
    title: str | None
    abbrs: tuple[str, ...]

    @property
    def id(self) -> str:
        return str(self.row["id"])

    @property
    def text(self) -> str:
        return str(self.row["text"])

    @property
    def doc_id(self) -> str:
        return str(self.row["metadata"]["chunk"]["doc_id"])

    @property
    def source(self) -> str:
        return str(self.row.get("source"))

    @property
    def source_doc_id(self) -> str:
        return str(self.row["metadata"].get("source_doc_id") or self.doc_id)

    @property
    def sha256(self) -> str:
        return str(
            self.row["metadata"]["chunk"].get("sha256")
            or G.sha(unicodedata.normalize("NFC", self.text))
        )

    @property
    def legal(self) -> bool:
        return self.stratum in LEGAL_STRATA

    @property
    def addenda(self) -> bool:
        return (self.row.get("metadata") or {}).get("doc_kind") in ADDENDA_DOC_KINDS

    def titles(self) -> tuple[str, ...]:
        return tuple(x for x in (self.title, *self.abbrs) if x)


def make_chunk(row: dict[str, Any], strata: Mapping[str, Sequence[str]] | None) -> Chunk:
    title, abbrs = law_title(row)
    return Chunk(row, stratum_of(row, strata), title, abbrs)


# ───────────────────────────── 코드 후보 ─────────────────────────────


@dataclass(frozen=True)
class CodeCand:
    n: int  # 계획 프롬프트의 후보 번호(1 부터 — qakit 위치 순)
    kind: str  # qakit CAND_KINDS
    start: int
    end: int
    sent_start: int
    sent_end: int

    def span(self, text: str) -> str:
        return text[self.start : self.end]

    def sentence(self, text: str) -> str:
        return text[self.sent_start : self.sent_end]

    def as_k(self) -> K.Cand:
        return K.Cand(self.kind, self.start, self.end, self.sent_start, self.sent_end)


def code_cands(ch: Chunk) -> list[CodeCand]:
    """qakit 후보(문서 안 위치 순) — 깨진 문장(garbled_reason)의 후보는 문장째 뺌."""
    out: list[CodeCand] = []
    for c in K.extract_candidates(ch.text, stratum=ch.stratum or ""):
        if K.garbled_reason(c.sentence(ch.text)):
            continue
        out.append(CodeCand(len(out) + 1, c.kind, c.start, c.end, c.sent_start, c.sent_end))
    return out


def cands_block(ch: Chunk, cands: Sequence[CodeCand]) -> str:
    """계획 프롬프트의 [코드 후보] 줄 — `<번호>. 종류=<kind> 구간=<시작>-<끝> 값=「…」 문장=「…」`(가짜 엔진이 같은 줄을 읽음)."""
    t = ch.text
    return "\n".join(
        f"{c.n}. 종류={c.kind} 구간={c.start}-{c.end} 값=「{c.span(t)}」 문장=「{c.sentence(t)}」"
        for c in cands
    )


# ───────────────────────────── 계획 읽기·확인 ─────────────────────────────

_FENCE = re.compile(r"^```[a-zA-Z]*\n(.*)\n```$", re.S)


def parse_json(text: str) -> Any:
    """보이는 답 글 → JSON 값(코드 울타리 하나는 벗김). 실패면 None."""
    t = text.strip()
    m = _FENCE.match(t)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except (ValueError, TypeError):
        return None


@dataclass
class Fact:
    """계획 사실 하나(사실 장부 줄 + 꼴 배정 재료)."""

    id: str
    chunk_id: str
    index: int
    kind: str | None
    cand: CodeCand | None
    scope: str
    scope_span: tuple[int, int] | None
    modality: str
    k_point: str
    a_point: str
    sentence: tuple[int, int] | None
    status: str = "kept"
    reason: str | None = None
    tags: list[str] = field(default_factory=list)
    #: 판 2 계획 칸 answer_quote(§35.27 ① — cand 가 null 일 때만 읽음 · 판 1 run 은 늘 빈 글 → 줄에 칸 없음)
    answer_quote: str = ""

    def answer_span(self) -> tuple[int, int] | None:
        return (self.cand.start, self.cand.end) if self.cand else self.scope_span

    @property
    def plan_span(self) -> bool:
        """판 2 — 코드 후보 종류 plan_span(계획이 지정한 원문 구절)이 붙은 사실."""
        return self.cand is not None and self.cand.kind == PLAN_SPAN_KIND

    def row(self) -> dict[str, Any]:
        r: dict[str, Any] = {"id": self.id, "chunk_id": self.chunk_id, "kind": self.kind}
        if self.plan_span:
            assert self.cand is not None
            r["cand"] = {
                "n": None,
                "kind": PLAN_SPAN_KIND,
                "start": self.cand.start,
                "end": self.cand.end,
            }
        elif self.cand is not None:
            r["cand"] = {
                "n": self.cand.n,
                "kind": self.cand.kind,
                "start": self.cand.start,
                "end": self.cand.end,
            }
        sc = self.scope_span
        r["scope"] = {
            "text": self.scope,
            "start": sc[0] if sc else None,
            "end": sc[1] if sc else None,
        }
        r["modality"] = self.modality
        r["k_point"] = self.k_point
        if self.a_point:
            r["a_point"] = self.a_point
        if self.answer_quote:
            r["answer_quote"] = self.answer_quote
        r["status"] = self.status
        if self.reason:
            r["reason"] = self.reason
        return r


def _str(v: Any) -> str:
    return v.strip() if isinstance(v, str) else ""


def empty_reason_of(parsed: Any) -> str | None:
    """판 2 빈 계획 사유(§35.27 ④ — QG_EMPTY_REASONS_V1). 사실 목록이 비었을 때만 읽음 · 없거나 목록 밖이면 None(셈은 unspecified — 「없음」 을 0 으로 두지 않음)."""
    if not isinstance(parsed, Mapping) or parsed.get("facts"):
        return None
    v = parsed.get("empty_reason")
    return v if isinstance(v, str) and v in G.QG_EMPTY_REASONS_V1 else None


def _span_reason(
    text: str, quote: str, spans: Sequence[tuple[int, int]]
) -> tuple[str | None, tuple[int, int] | None, tuple[int, int] | None]:
    """plan-span-1 ⓐ~ⓒ(§35.27 ①) → (사유 | None, 구절 좌표, 담은 문장 좌표). ⓓ(scope 겹침)·ⓔ(같은 구간)는 부르는 쪽."""
    hits = locate_all(text, quote)
    if not hits:
        return "plan_span_not_in_chunk", None, None
    if len(hits) > 1:
        return "plan_span_not_unique", None, None
    lo, hi = G.QG_PLAN_SPAN_V1
    n = len(fold(quote))
    if not lo <= n <= hi:
        return "plan_span_too_long", None, None
    sp = hits[0]
    sent = K.sentence_of(spans, sp[0], sp[1])
    if sent is None:
        return "plan_span_cross_sentence", None, None
    return None, sp, sent


def check_plan(
    ch: Chunk, cands: Sequence[CodeCand], parsed: Any, max_facts: int, *, v2: bool = False
) -> list[Fact]:
    """31B 계획 → 사실 목록(탈락 사실 포함 — status dropped·reason). parsed 가 꼴에 안 맞으면 빈 목록(부르는 쪽이 계획 실패로 셈).
    v2(판 2 §35.27 ①): 사실 종류 QG_FACT_KINDS_V2(+ claim) · cand 가 null 이고 answer_quote 가 있으면 plan-span-1 코드 확인을 지나 코드 후보 종류
    plan_span 을 붙임(정답 = 그 구절 좌표 · 근거 문장 = 그 구절을 담은 원문 문장). 사유 순서: 종류 → 후보 번호 → 구절 ⓐⓑⓒ → scope → 양태 → 구절 ⓓ → 같은 구간 → 상한."""
    text = ch.text
    raw = parsed.get("facts") if isinstance(parsed, Mapping) else None
    if not isinstance(raw, list):
        return []
    spans = K.sentence_spans(text)
    by_n = {c.n: c for c in cands}
    facts: list[Fact] = []
    seen: set[tuple[int, int]] = set()
    kept = 0
    for i, x in enumerate(raw):
        fid = f"{ch.id}#f{i:02d}"
        if not isinstance(x, Mapping):
            facts.append(
                Fact(
                    fid,
                    ch.id,
                    i,
                    None,
                    None,
                    "",
                    None,
                    "",
                    "",
                    "",
                    None,
                    "dropped",
                    "plan_malformed",
                )
            )
            continue
        kind = _str(x.get("kind")) or None
        cn = x.get("cand")
        cand = by_n.get(cn) if isinstance(cn, int) and not isinstance(cn, bool) else None
        scope, modality = _str(x.get("scope")), _str(x.get("modality"))
        within = (cand.sent_start, cand.sent_end) if cand else None
        sc = locate(text, scope, within=within) if scope else None
        if cand is not None:
            sent: tuple[int, int] | None = (cand.sent_start, cand.sent_end)
        elif sc is not None:
            sent = K.sentence_of(spans, sc[0], sc[1]) or next(
                ((s, e) for s, e in spans if s <= sc[0] < e), sc
            )
        else:
            sent = None
        f = Fact(
            fid,
            ch.id,
            i,
            kind,
            cand,
            scope,
            sc,
            modality,
            _str(x.get("k_point")),
            _str(x.get("a_point")),
            sent,
        )
        if cand is None and cn is None and kind is not None:
            f.tags.append("cand_null")
        aq = _str(x.get("answer_quote")) if v2 and cn is None else ""
        span_reason: str | None = None
        if aq:
            f.answer_quote = aq
            span_reason, qsp, qsent = _span_reason(text, aq, spans)
            if span_reason is None:
                assert qsp is not None and qsent is not None
                f.cand = CodeCand(0, PLAN_SPAN_KIND, qsp[0], qsp[1], qsent[0], qsent[1])
                f.sentence = qsent
                sc = locate(text, scope, within=qsent) if scope else None
                f.scope_span = sc
        reason = None
        if kind not in (G.QG_FACT_KINDS_V2 if v2 else G.QG_FACT_KINDS_V1):
            reason = "plan_kind_unknown"
        elif cn is not None and cand is None:
            reason = "plan_cand_invalid"
        elif span_reason is not None:
            reason = span_reason
        elif sc is None:
            reason = "plan_scope_not_in_chunk"
        elif modality and not contains(text, modality):
            reason = "plan_modality_not_in_chunk"
        elif f.plan_span and f.cand is not None and sc[0] < f.cand.end and f.cand.start < sc[1]:
            reason = "plan_span_in_scope"
        else:
            span = f.answer_span()
            if span in seen:
                reason = "plan_duplicate_span"
            elif kept >= max_facts:
                reason = "plan_truncated"
            else:
                assert span is not None
                seen.add(span)
                kept += 1
        if reason:
            f.status, f.reason = "dropped", reason
        facts.append(f)
    return facts
