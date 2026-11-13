# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·FC·G·K)
"""문답 생성 고유 로직 — 문항 자리 배정·skill 고르기·생성(질문 문장만)·왕복 답·판정 칸·도구·C1 검사·망침 표본(docs/tools/qagen.md §4~§5, 생성 공통 §G3·§G6).

정답은 코드가 원문에서 고른 구간(`qakit.assign_slots`)이고, 모델은 질문(또는 참 진술) 한 문장만 쓴다. 거짓 진술·오답 보기는 코드가 만든다.
"""

from __future__ import annotations

import asyncio
import importlib.metadata
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import factcheck as FC
from . import feedback as FB
from . import gencore as G
from . import qakit as K
from .params import QagenParams

TOOL = "qagen"
RULE_VERSION = "qagen-1"
FINAL_Q = "QuestionOut"
FINAL_S = "StatementOut"
FINAL_JUDGE = "JudgeOut"
FINAL_RT = "RoundtripOut"
PKG = Path(__file__).resolve().parent
SKILLS_DIR = PKG.parents[1] / "skills"
PROMPT_DIR = PKG / "prompts"
PROMPT_GEN_ID, PROMPT_RT_ID, PROMPT_JUDGE_ID = "qg-6", "qx-6", "qj-6"
LEGAL_STRATA = ("law", "admrule")
STRATA_ALL = ("law", "admrule", "precedent", "manual", "textbook", "kci")
Q_SCHEMA = {
    "type": "object",
    "properties": {
        "question": {
            "type": "string",
            "description": "한국어 질문 한 문장(정답·보기·해설·서두 없이, 비어 있으면 안 됨). 정답 구절은 쓰지 말고 그 자리를 의문사(누구·무엇·어떤·언제·몇)로 묻는다. 응용 꼴은 짧은 상황 + 기준 충족 여부 질문.",
        }
    },
    "required": ["question"],
    "additionalProperties": False,
}
S_SCHEMA = {
    "type": "object",
    "properties": {
        "statement": {
            "type": "string",
            "description": "참인 진술 평서문 한 문장(질문 꼴·빈 문자열 금지). 정답 구절을 원문 표기 그대로(날짜·숫자 표기 포함) 정확히 한 번 넣는다.",
        }
    },
    "required": ["statement"],
    "additionalProperties": False,
}
RT_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {
            "type": "string",
            "description": "원문에서 찾은 가장 짧은 답 구절(보통 30자 이내, 원문 그대로). 문장 전체를 옮기지 않는다. 참거짓이면 「참」 또는 「거짓」 한 단어, 응용(기준 충족 판단)이면 「예」 또는 「아니오」 한 단어, 보기가 있으면 정답 보기의 글.",
        }
    },
    "required": ["answer"],
    "additionalProperties": False,
}
#: 판정 점검 목록 V3(D2-0464 — CPT 문답 기준). V1 의 `self_contained`→`key_named`(지식의 열쇠를 이름으로 밝혔나·옆 글 의존 없나), `worth_learning`→`general_knowledge`
#: (다시 쓰이는 일반 지식인가), `single_answer`→뺌(모호함은 정답이 맞고 근거가 있으면 결함이 아니라 `ambiguous` 칸에 기록만), 새로 `grounded`(원문에서 도출됨).
#: 정확성 항목(`answer_correct`·`answer_whole`·`conditions_kept`)과 `natural_form` 은 그대로 엄격.
QJ_CHECKLIST_V3 = (
    "key_named",
    "general_knowledge",
    "answer_correct",
    "answer_whole",
    "grounded",
    "natural_form",
    "conditions_kept",
)
#: 판정 점검 목록 V4(판 3.2) = V3 + `application_judgment`(응용 문항에 **적용 판단**이 있는가 — 상황의 값이 규칙의 기준을 충족하는지 판단하게 하나, 상황 문장을 빼도 성립하는 규칙 회상이 아닌가).
#: 응용이 아닌 문항은 해당 없음(ok=true).
QJ_CHECKLIST_V4 = (*QJ_CHECKLIST_V3, "application_judgment")
#: 판정 이유 코드 V3 — 공용 목록에서 `multiple_answers`(정답이 둘 이상)를 뺌: 모호함은 더 이상 탈락 사유가 아니다(D2-0464 ①)
QJ_REASONS_V3 = tuple(r for r in G.QJ_REASONS_V1 if r != "multiple_answers")
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        # 판 2.5 — 고정 점검 목록을 verdict 앞에서 항목마다 채우게 함(생각을 끈 모델도 판정 전에 원문에 대 보는 칸이 생김). 한 항목이라도 ok=false 면 fail(check_judge)
        "checklist": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string", "enum": list(QJ_CHECKLIST_V4)},
                    "ok": {"type": "boolean"},
                },
                "required": ["item", "ok"],
                "additionalProperties": False,
            },
        },
        # D2-0464 — 질문이 가리키는 답이 원문에서 둘로 읽힐 수 있나(코드 정답은 맞고 근거가 있는데도). 기록만 — verdict 에 영향 없음(measure qagen.ambiguous_recorded)
        "ambiguous": {"type": "boolean"},
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "reasons": {"type": "array", "items": {"type": "string", "enum": list(QJ_REASONS_V3)}},
        "quotes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"claim": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["claim", "quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["checklist", "ambiguous", "verdict", "reasons", "quotes"],
    "additionalProperties": False,
}
QG_IDS = (
    "qg.span_in_source",
    "qg.answer_not_in_question",
    "qg.self_contained",
    "qg.key_named",
    "qg.application_ok",
    "qg.no_context_attribution",
    "qg.no_metadata_question",
    "qg.fact_preserve",
    "qg.no_new_entities",
    "qg.language_purity",
    "qg.bm25_retrieve",
    "qg.eval_match",
    "qg.dedup",
)
BASE_C1 = (
    "c1.form_parse",
    "c1.refusal",
    "c1.empty_form",
    "c1.think_leak",
    "c1.truncated",
    "c1.call_limit",
)
C1_IDS = (*BASE_C1, *QG_IDS)
#: 자기 점검 도구(check_question)가 돌려주는 검사 — 평가·BM25·중복은 뺌(생성 공통 §G6.1)
SELF_CHECK_IDS = (
    "c1.form_parse",
    "qg.answer_not_in_question",
    "qg.self_contained",
    "qg.key_named",
    "qg.application_ok",
    "qg.no_context_attribution",
    "qg.no_metadata_question",
    "qg.fact_preserve",
    "qg.no_new_entities",
    "qg.language_purity",
)
C2_OUTCOMES = ("c2.roundtrip_mismatch",)


def prompt_template(pid: str, name: str = "user.txt") -> str:
    return (PROMPT_DIR / pid / name).read_text(encoding="utf-8")


def prompts_sha256() -> str:
    return G.sha_hex(
        "\x1e".join(
            [
                prompt_template(PROMPT_GEN_ID),
                prompt_template(PROMPT_RT_ID),
                prompt_template(PROMPT_RT_ID, "system.txt"),
                prompt_template(PROMPT_JUDGE_ID),
            ]
        )
    )


def harness_version(kind: str) -> str:
    if kind != "agent":
        return "single_call-1"
    try:
        return "deepagents-" + importlib.metadata.version("deepagents")
    except importlib.metadata.PackageNotFoundError:
        return "deepagents-?"


def gen_skill_names(stratum: str, form: str) -> list[str]:
    return ["qg-base", f"qg-src-{stratum}", f"qg-form-{form.replace('_', '-')}"]


def judge_skill_names(stratum: str, form: str | None = None) -> list[str]:
    names = ["qj-base", f"qj-src-{stratum}"]
    if form is not None:
        names.append(f"qj-form-{form.replace('_', '-')}")
    return names


# ───────────────────────────── 조각·문항 자리 ─────────────────────────────


@dataclass
class Chunk:
    id: str
    text: str
    source: str
    stratum: str | None
    doc_id: str
    n: int
    sha256: str
    split: str | None
    short: bool
    row: Mapping[str, Any]
    title: str | None = None
    abbrs: tuple[str, ...] = ()
    #: 판 3.3 — 별표 조각이면 (별표 표지「별표 28」, 별표 제목) — 별표 질문이 법령 이름과 이 별표를 이름으로 불러야 함
    annex: tuple[str | None, str] | None = None
    #: 판 3.3 — 주제 이름 재료(`attach_topics` 가 문서 단위로 채움): 이 조각 안 머리글 (위치, 정리한 글) · 앞 조각의 마지막 머리글 · 문서 제목(첫 머리글) · 파일 이름의 한글 제목
    heads: tuple[tuple[int, str], ...] = ()
    lead_head: str | None = None
    doc_title: str | None = None
    doc_stem: str | None = None

    @property
    def legal(self) -> bool:
        return self.stratum in LEGAL_STRATA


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


_ANNEX_PAREN = re.compile(r"\s*[(（][^()（）]{0,40}관련[)）]\s*$")


def annex_of(row: Mapping[str, Any]) -> tuple[str | None, str] | None:
    """별표 조각의 (별표 표지, 별표 제목) — 원천 필드 `별표제목`(+ 법령은 `별표구분`·`별표번호`·`별표가지번호`). 별표가 아니면 None. 제목 끝의 「(제91조제1항관련)」은 걷음."""
    src = row["metadata"].get("src")
    if not isinstance(src, Mapping):
        return None
    title = src.get("별표제목")
    if not (isinstance(title, str) and title.strip()):
        return None
    title = _ANNEX_PAREN.sub("", unicodedata.normalize("NFC", title.strip())).strip()
    label = None
    num = str(src.get("별표번호") or "").strip().lstrip("0")
    if num:
        kind = str(src.get("별표구분") or "별표").strip() or "별표"
        br = str(src.get("별표가지번호") or "").strip().lstrip("0")
        label = f"{kind} {num}" + (f"의{br}" if br else "")
    return label, title


def make_chunk(row: Mapping[str, Any], strata: Mapping[str, Sequence[str]] | None) -> Chunk:
    c = row["metadata"]["chunk"]
    st = stratum_of(row, strata)
    title, abbrs = law_title(row) if st in LEGAL_STRATA else (None, ())
    return Chunk(
        row["id"],
        row["text"],
        row["source"],
        st,
        c["doc_id"],
        c["n"],
        c["sha256"],
        (c.get("pilot") or {}).get("split"),
        bool(c["short"]),
        row,
        title,
        abbrs,
        annex_of(row) if st in LEGAL_STRATA else None,
    )


_STEM_OK = re.compile(r"[가-힣 ]{2,}")


def attach_topics(chunks: Sequence[Chunk]) -> None:
    """주제 이름 재료를 조각에 채움(판 3.3) — 문서 단위로 조각을 번호 순으로 훑어 조각 안 머리글, 앞 조각의 마지막 머리글, 문서 제목(문서의 첫 머리글), 파일 이름의 한글
    제목(교재 「강력범죄수사론.pdf」 — 숫자·영문이 섞인 이름은 안 씀)을 정함. 입력 조각 전체로 부르므로 `--limit` 표본이어도 같은 값."""
    by_doc: dict[str, list[Chunk]] = {}
    for c in chunks:
        by_doc.setdefault(c.doc_id, []).append(c)
    for doc_id, cs in by_doc.items():
        cs.sort(key=lambda c: c.n)
        stem = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", doc_id.rsplit("/", 1)[-1])
        stem = unicodedata.normalize("NFC", re.sub(r"\d+$", "", stem).strip())
        stem_ok = stem if _STEM_OK.fullmatch(stem) else None
        title: str | None = None
        last: str | None = None
        for c in cs:
            heads = tuple(
                (pos, t) for pos, raw in K.heading_lines(c.text) if (t := K.clean_heading(raw))
            )
            c.heads = heads
            c.lead_head = last
            if title is None and heads:
                title = heads[0][1]
            c.doc_title = title
            c.doc_stem = stem_ok
            if heads:
                last = heads[-1][1]


#: 주제 이름을 질문에 밝히게 하는 갈래(법령·행정규칙은 법령 이름 + 조문, 판례는 법리를 사건 이름 없이 묻는 것이 정상이라 제외)
TOPIC_STRATA = ("manual", "textbook", "kci")


#: 이보다 긴 머리글은 이름이 아니라 설명 문장(「소송이나 집행 절차가 진행되는 도중 … 경우의 처리」)이라 주제 이름으로 쓰지 않음
TOPIC_NAME_MAX = 30


def topic_names(c: Chunk, pos: int) -> list[str]:
    """`pos`(조각 안 위치 — 정답 문장 시작) 앞에서 가장 가까운 머리글(없으면 앞 조각의 마지막 머리글) + 문서 제목 + 파일 이름 제목. 중복·빈 글·`TOPIC_NAME_MAX` 자 넘는 글은 뺌."""
    sec = None
    for p0, t in c.heads:
        if p0 < pos:
            sec = t
    names: list[str] = []
    for n in (sec or c.lead_head, c.doc_title, c.doc_stem):
        if n and len(n) <= TOPIC_NAME_MAX and n not in names:
            names.append(n)
    return names


@dataclass
class SlotUnit:
    slot: K.Slot
    chunk: Chunk

    @property
    def id(self) -> str:
        return self.slot.id

    @property
    def form(self) -> str:
        return self.slot.form

    @property
    def stratum(self) -> str:
        assert self.chunk.stratum is not None
        return self.chunk.stratum

    @property
    def legal(self) -> bool:
        return self.chunk.legal

    @property
    def span(self) -> str:
        return self.chunk.text[self.slot.start : self.slot.end]

    @property
    def sentence(self) -> str:
        return self.chunk.text[self.slot.sent_start : self.slot.sent_end]

    @property
    def assignment(self) -> str:
        return f"{self.slot.form}/{self.slot.kind}/t{self.slot.template}"

    @property
    def fact_id(self) -> str:
        return self.slot.fact_id

    @property
    def ident(self) -> Mapping[str, Any] | None:
        """식별형 응용(판 3.3)의 정보 {mode, ask, subject, cond, duty} — 없으면 None."""
        a = self.slot.extra.get("ident")
        return a if self.slot.form == "application" and a else None

    @property
    def anchor(self) -> str | None:
        """역방향·응용(할 일) 문항이 질문에 밝혀야 하는 핵심어 — 정방향 정답 구간(정의 용어·주체)의 원문 글. 없으면 None."""
        a = self.slot.extra.get("anchor")
        return self.chunk.text[a["start"] : a["end"]] if a else None

    @property
    def app(self) -> dict[str, Any] | None:
        """응용 문항의 적용 판단 재료(판 3.2) — 규칙의 기준(n·단위·경계어)과 코드가 정한 상황 값·정답 라벨. 응용이 아니거나 없으면 None."""
        a = self.slot.extra.get("app")
        return a if self.slot.form == "application" and a else None

    @property
    def expected_answer(self) -> str:
        """코드 정답(왕복 답 대조의 기준) — 참거짓은 라벨, 응용은 「예」·「아니오」(상황 값과 규칙 값의 비교), 나머지는 원문 구절."""
        if self.slot.form == "truefalse":
            return "참" if self.slot.truth else "거짓"
        if self.app:
            return str(self.app["label"])
        return self.span  # 식별형 응용도 정답 = 코드가 규칙 문장에서 자른 구간(주체 또는 조치)


@dataclass
class ChunkPlan:
    chunk: Chunk
    skip: str | None = None
    slots: list[SlotUnit] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)


def forms_of(p: QagenParams, stratum: str | None) -> list[str]:
    if stratum is None:
        return []
    return list(p.forms.get(stratum) or [])


def plan_slots(
    p: QagenParams,
    chunks: Sequence[Chunk],
    held_docs: set[str],
    covered: Mapping[str, Sequence[str]],
    pool: K.DocPool,
) -> dict[str, ChunkPlan]:
    """조각마다 생성 전 제외(held_out·short·generated_input·out_of_scope)와 문항 자리 배정을 한 번에 — 모델과 무관한 결정적 함수(postcheck 가 같은 함수로 다시 셈)."""
    plans: dict[str, ChunkPlan] = {}
    for c in chunks:
        pl = ChunkPlan(c)
        plans[c.id] = pl
        om = c.row["metadata"].get("origin_method")
        forms = forms_of(p, c.stratum)
        if om not in (None, "human"):
            pl.skip = "generated_input"
        elif c.short or len(c.text.strip()) < p.min_chars:
            pl.skip = "short"
        elif c.doc_id in held_docs:
            pl.skip = "held_out"
        elif c.stratum is None or not forms:
            pl.skip = "out_of_scope"
        if pl.skip:
            continue
        cov: list[tuple[int, int]] = []
        for ans in covered.get(c.doc_id, ()):
            cov += K.find_norm(c.text, ans)
        slots, st = K.assign_slots(
            c.id,
            c.doc_id,
            c.text,
            stratum=c.stratum or "",
            forms=forms,
            seed=p.seed,
            max_items=p.max_items_per_chunk,
            pool=pool,
            covered=sorted(set(cov)),
            boundary_terms=p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
            reject_in_evidence=p.qa_rules.reject_swap_value_in_evidence,
            normalize=p.qa_rules.normalize_number_format,
            forms_per_span=p.forms_per_span,
        )
        pl.stats = st
        pl.slots = [SlotUnit(s, c) for s in slots]
        if not slots:
            pl.skip = (
                "covered"
                if st["candidates"] and st["identical_covered"] >= st["candidates"]
                else "no_slot"
            )
    all_slots = [su.slot for pl in plans.values() for su in pl.slots]
    K.balance_truth(all_slots, p.seed)
    return plans


def chunk_status(slots: Sequence[tuple[str, str | None]]) -> tuple[str, str | None]:
    """조각 줄의 상태 = 그 조각 문항 자리들의 상태에서 정해짐(장부 두 층 — qagen.md §11 QG-07): 하나라도 generated 면 generated, 아니면 gen_failed 가 있으면 gen_failed,
    아니면 check_failed(stage = 자리 중 c2 탈락이 있으면 c2, 아니면 c1). 입력은 [(자리 status, stage)]."""
    sts = [s for s, _ in slots]
    if "generated" in sts:
        return "generated", None
    if "gen_failed" in sts:
        return "gen_failed", None
    return "check_failed", ("c2" if any(st == "c2" for _s, st in slots) else "c1")


def neighbor_index(rows: Iterable[Mapping[str, Any]]) -> dict[tuple[str, int], str]:
    return {
        (r["metadata"]["chunk"]["doc_id"], r["metadata"]["chunk"]["n"]): r["text"] for r in rows
    }


def law_name_table(rows: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """약칭 → 정식 이름 — 입력 조각 metadata.src 의 법령약칭명·법령명한글(없으면 빈 표). 사전에 없으면 도구가 null 을 돌려줌."""
    out: dict[str, str] = {}
    for r in rows:
        src = r["metadata"].get("src")
        if isinstance(src, Mapping):
            full = src.get("법령명_한글") or src.get("법령명한글") or src.get("행정규칙명")
            abbr = src.get("법령명약칭") or src.get("법령약칭명")
            if isinstance(full, str) and isinstance(abbr, str) and abbr.strip():
                out[unicodedata.normalize("NFC", abbr.strip())] = unicodedata.normalize("NFC", full)
    return out


# ───────────────────────────── 실행 환경 ─────────────────────────────


@dataclass
class CheckCtx:
    """순수 검사에 필요한 값 — 생성 중 C1 과 postcheck 의 처음부터 다시 셈이 같은 함수를 부르도록."""

    boundary_terms: tuple[str, ...]
    fact_checks: frozenset[str]
    rules: Any  # QaRules
    bm25_k: int | None
    bm25: K.Bm25 | None
    eval_keys: set[str]
    known_names: tuple[str, ...]

    def fact_enabled(self) -> set[str]:
        on = set(self.fact_checks) & {"numbers", "polarity", "modality", "proviso"}
        if self.boundary_terms:
            on.add("boundary_pairs")
        return on


def check_ctx(
    p: QagenParams, bm25: K.Bm25 | None, eval_keys: set[str], law_names: Mapping[str, str]
) -> CheckCtx:
    return CheckCtx(
        tuple(p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS),
        frozenset(p.fact_checks),
        p.qa_rules,
        p.bm25_k,
        bm25,
        eval_keys,
        tuple(sorted(set(law_names.values()) | set(law_names))),
    )


@dataclass
class RunEnv:
    p: QagenParams
    ledger: G.CallLedger
    neighbors: dict[tuple[str, int], str]
    law_names: dict[str, str]
    ctx: CheckCtx
    max_len: int
    skills_dir: Path = SKILLS_DIR
    _skills: dict[str, G.Skill] = field(default_factory=dict)
    #: 교차 판정(판 2.5) — paired_models 가 이 run 의 모델을 가리키면 2차 판정·왕복·망침 표본 칸의 호출 장부(판정 모델 끝점)·그 모델의 등록부 항목·이름. 없으면(None) 같은 모델이 판정(옛 동작)
    judge_ledger: G.CallLedger | None = None
    judge_spec: Any = None
    judge_name: str | None = None

    def skill(self, name: str) -> G.Skill:
        if name not in self._skills:
            self._skills[name] = G.load_skill(self.skills_dir, name)
        return self._skills[name]

    @property
    def model_name(self) -> str:
        assert self.p.model is not None
        return self.p.model.name

    @property
    def extra_body(self) -> dict[str, Any]:
        assert self.p.model is not None
        return self.p.model.extra_body()

    @property
    def separate_channel(self) -> bool:
        assert self.p.model is not None
        return self.p.model.separate_channel

    # ── 교차 판정 — 판정 칸(판정·왕복·망침 표본)은 이 셋을 씀. 교차가 아니면 생성 모델 것과 같음
    @property
    def paired(self) -> bool:
        return self.judge_ledger is not None

    @property
    def jledger(self) -> G.CallLedger:
        return self.judge_ledger or self.ledger

    @property
    def judge_extra_body(self) -> dict[str, Any]:
        return self.judge_spec.extra_body() if self.paired else self.extra_body

    @property
    def judge_separate_channel(self) -> bool:
        return self.judge_spec.separate_channel if self.paired else self.separate_channel

    @property
    def judge_sampling(self) -> dict[str, Any]:
        """판정 칸(2차 판정·왕복·망침 표본) 샘플링 — `judge_max_tokens` 가 null 이면 계약 상수 그대로(옛 요청과 같은 바이트)."""
        if self.p.judge_max_tokens is None:
            return dict(G.JUDGE_SAMPLING)
        return dict(G.JUDGE_SAMPLING, max_tokens=int(self.p.judge_max_tokens))

    def judge_identity(self) -> dict[str, Any] | None:
        """교차 판정일 때만 판정 모델의 이름·서빙 id(단위 줄 c2·단위 장부 머리·열쇠에 적음). 아니면 None — 옛 기록과 같은 바이트."""
        if not self.paired:
            return None
        sp = self.judge_spec
        return {
            "name": self.judge_name,
            "repo": sp.repo,
            "revision": sp.revision,
            "served_model": self.jledger.served_model,
            "request_fields": dict(sp.request_fields or {}) or None,
        }

    def gen_sampling(self, prompt_chars: int, chunk_chars: int) -> dict[str, Any]:
        assert self.p.sampling is not None
        s = self.p.sampling[self.model_name]
        est_prompt = math.ceil(prompt_chars)  # 한 글자 ≈ 한 토큰으로 어림(보수적)
        mt = int(
            min(
                s.max_tokens_ratio * min(chunk_chars, 600) + 256, max(64, self.max_len - est_prompt)
            )
        )
        return {
            "temperature": s.temperature,
            "top_p": s.top_p,
            "top_k": s.top_k,
            "presence_penalty": s.presence_penalty,
            "max_tokens": max(64, mt),
        }


# ───────────────────────────── 도구 ─────────────────────────────


def _obj(props: dict[str, Any], required: Sequence[str] = ()) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": list(required),
        "additionalProperties": False,
    }


def neighbor_tool(env: RunEnv, su: SlotUnit) -> G.ToolSpec:
    used: set[str] = set()

    def fn(a: Mapping[str, Any]) -> Any:
        which = a.get("which")
        if which not in ("prev", "next") or which in used:
            return {
                "found": False,
                "error": "which 는 prev|next 각 1회"
                if which in ("prev", "next")
                else "which 는 prev|next",
            }
        used.add(which)
        c = su.chunk
        t = env.neighbors.get((c.doc_id, c.n + (-1 if which == "prev" else 1)))
        return {"found": t is not None, "text": t}

    return G.ToolSpec(
        "read_neighbor",
        "같은 문서의 바로 앞(prev)·뒤(next) 조각 글을 돌려줍니다. 지시어·생략 주어를 풀 때 쓰며 방향마다 한 번만 부를 수 있습니다. 조각이 없으면 found=false.",
        _obj({"which": {"type": "string", "enum": ["prev", "next"]}}, ["which"]),
        fn,
    )


def check_question_tool(env: RunEnv, su: SlotUnit) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        text = unicodedata.normalize("NFC", FC.fix_fullwidth(str(a.get("question") or "")))
        checks, failed, _info = text_checks(env.ctx, su, text)
        bad = [f for f in failed if f["check"] in SELF_CHECK_IDS]
        return FB.tool_report(
            bad,
            text=text,
            span=su.span,
            out_key="statement" if su.form == "truefalse" else "question",
            titles=_titled(su, env.ctx),
            form=su.form,
        )

    return G.ToolSpec(
        "check_question",
        "쓴 질문(참거짓 꼴은 진술)에 결정적 검사(꼴·정답 노출·혼자 섬·문맥 귀속·서지 질문·사실 보존·새 개체·언어)를 돌려 통과 여부를 돌려줍니다. 통과하지 못하면 어느 부분이 왜 문제인지와 고치는 법을 쉬운 말로 알려 주며, 최종 검사와 같은 함수입니다. 같은 글을 반복해 확인하지 말고 고친 글로 확인하십시오.",
        _obj({"question": {"type": "string"}}, ["question"]),
        fn,
    )


def law_name_tool(env: RunEnv) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        return {
            "name": env.law_names.get(
                unicodedata.normalize("NFC", str(a.get("abbr") or "").strip())
            )
        }

    return G.ToolSpec(
        "law_full_name",
        "법령 약칭(abbr)의 정식 이름을 돌려줍니다. 사전에 없으면 name=null 이며 그때는 정식 이름을 지어내지 않습니다.",
        _obj({"abbr": {"type": "string"}}, ["abbr"]),
        fn,
    )


def gen_tools(env: RunEnv, su: SlotUnit) -> list[G.ToolSpec]:
    tools = [neighbor_tool(env, su)]
    if env.p.self_check_tool:
        tools.append(check_question_tool(env, su))
    if su.legal:
        tools.append(law_name_tool(env))
    return tools


def answer_info(su: SlotUnit) -> dict[str, Any]:
    s = su.slot
    d: dict[str, Any] = {
        "form": s.form,
        "span": su.span,
        "start": s.start,
        "end": s.end,
        "sentence": su.sentence,
        "sentence_start": s.sent_start,
        "sentence_end": s.sent_end,
    }
    if s.form == "truefalse":
        d["label"] = "참" if s.truth else "거짓"
    if su.app:
        d["label"] = su.expected_answer
        d["application"] = {k: su.app[k] for k in ("rule", "x_text", "fits", "op") if k in su.app}
    if su.ident:
        d["application"] = {k: su.ident[k] for k in ("ask", "cond", "duty") if k in su.ident}
    return d


QUOTE_SNAP_MIN = (
    G.QUOTE_SNAP_MIN
)  # 판 2.5: 인용 맞춤은 공용 gencore 로 옮김(다르게쓰기도 같은 규칙) — 옛 이름은 그대로 둠


def snap_quote(quote: str, source: str) -> str | None:
    """`G.snap_quote` 그대로(판 2.3 의 규칙 — 공백·문장부호·따옴표 종류만 다른 인용을 원문 실제 글로)."""
    return G.snap_quote(quote, source)


def snap_judge_quotes(
    structured: Mapping[str, Any] | None, source: str
) -> tuple[Mapping[str, Any] | None, list[dict[str, str]]]:
    """`G.snap_judge_quotes` 그대로."""
    return G.snap_judge_quotes(structured, source)


def judge_tools(env: RunEnv, su: SlotUnit, c1: G.C1Result | None) -> list[G.ToolSpec]:
    text = su.chunk.text

    def read_source(a: Mapping[str, Any]) -> Any:
        s, e = a.get("start"), a.get("end")
        s = s if isinstance(s, int) and s >= 0 else 0
        e = e if isinstance(e, int) and e > s else len(text)
        return {"text": text[s:e], "start": s, "end": min(e, len(text)), "length": len(text)}

    def get_c1(a: Mapping[str, Any]) -> Any:
        if c1 is None:
            return {"status": "not_available"}
        return {"checks": c1.checks, "failed": c1.failed}

    def vq(a: Mapping[str, Any]) -> Any:
        quote = str(a.get("quote") or "")
        r = G.verify_quote(quote, text)
        if r["found"]:
            return r
        real = snap_quote(quote, text)
        if real is not None:
            return {
                **r,
                "close_match": {
                    "quote_to_use": real,
                    "note": "공백·따옴표·부호만 달라 정확히 일치하지는 않습니다 — quote_to_use 를 그대로 복사해 인용하십시오",
                },
            }
        return {
            **r,
            "hint": "원문에 없는 글입니다 — read_source 로 원문을 보고 한 문장을 글자 그대로 복사해 다시 인용하십시오(요약·말바꿈·숫자 바꿈 금지)",
        }

    def answer_span(a: Mapping[str, Any]) -> Any:
        return answer_info(su)

    return [
        G.ToolSpec(
            "read_source",
            "원문 조각 글(또는 start~end 코드포인트 구간)을 돌려줍니다.",
            _obj({"start": {"type": "integer"}, "end": {"type": "integer"}}),
            read_source,
        ),
        neighbor_tool(env, su),
        G.ToolSpec(
            "verify_quote",
            "인용(quote)이 원문(NFC·공백 정규화)에 있는지와 위치를 돌려줍니다. 정확히 일치하지 않지만 공백·따옴표·부호만 다르면 원문의 실제 글(close_match.quote_to_use)을 알려 주니 그대로 복사해 인용하십시오. 최종 판정의 인용 재대조(정확 일치)와 같은 함수입니다.",
            _obj({"quote": {"type": "string"}}, ["quote"]),
            vq,
        ),
        G.ToolSpec(
            "get_c1_results",
            "이 후보의 결정적 1차 검사 결과(검사 id 별 pass/skip/fail)를 돌려줍니다 — 기계가 이미 본 것을 다시 보지 않고 뜻에 집중하게.",
            _obj({}),
            get_c1,
        ),
        G.ToolSpec(
            "answer_span",
            "코드가 원문에서 정한 정답 구절과 그 구절이 든 원문 문장(좌표 포함)을 돌려줍니다. 참거짓 꼴은 정답 라벨도.",
            _obj({}),
            answer_span,
        ),
    ]


# ───────────────────────────── 질문·정답 만들기 ─────────────────────────────


def final_text(su: SlotUnit, text: str) -> str:
    """모델이 쓴 글(질문 또는 참 진술) → 사용자에게 보일 글. 거짓 참거짓은 코드가 정답 구절의 값을 바꾼 진술."""
    s = su.slot
    if s.form == "truefalse" and s.truth is False and s.swap_to:
        return (
            K.swap_in_statement(text, su.span, s.swap_to, fix_josa=s.kind in K.TRUEFALSE_POOL_KINDS)
            or text
        )
    return text


def user_content(su: SlotUnit, final: str) -> str:
    if su.slot.form == "mcq4":
        return final + "\n" + "\n".join(f"{o['key']} {o['text']}" for o in su.slot.options)
    return final


def assistant_content(su: SlotUnit) -> str:
    """레코드의 정답 글 — 응용은 라벨 뒤에 코드가 쓴 한 줄 근거(규칙의 기준·상황 값)를 붙임, 나머지는 코드 정답 그대로."""
    if su.app:
        return K.application_explanation(su.app)
    if su.ident:
        return f"{su.span}. 규칙: 「{su.sentence.strip()}」"  # 식별형 응용(판 3.3) — 정답 구간 + 근거 규칙 문장(CPT 글에서 규칙을 꺼내 쓰는 연습)
    return su.expected_answer


def candidate_text(su: SlotUnit, final: str) -> str:
    """판정 에이전트에게 보일 후보 — 작성자 정보 없이 질문(또는 진술)과 코드 정답만."""
    s = su.slot
    if s.form == "truefalse":
        lines = [f"진술: {final}", f"정답: {'참' if s.truth else '거짓'}"]
        if s.truth is False and s.swap_to:
            lines.append(f"바꾼 값: {su.span} → {s.swap_to}")
            # 판 2.3 — 파일럿에서 Solar 판정이 거짓 라벨 진술 79 건 중 28 건을 「진술이 원문과 다름」으로 탈락시킴(Qwen 0/94). 의도된 차이임을 후보에 못박음
            lines.append(
                f"※ 이 진술은 정답이 「거짓」인 문항입니다. 코드가 원문의 값 「{su.span}」을 「{s.swap_to}」로 일부러 바꿨으므로 "
                "진술이 원문과 이 값에서 다른 것은 결함이 아닙니다. 값 외의 곳이 원문과 다르거나 바꾼 값이 원문에서도 사실이면 fail 입니다."
            )
        else:
            lines.append("※ 이 진술은 정답이 「참」인 문항입니다 — 원문에서 도출되어야 합니다.")
        return "\n".join(lines)
    lines = [f"질문: {final}"]
    if s.options:
        lines.append("보기: " + " ".join(f"{o['key']} {o['text']}" for o in s.options))
    if su.app:
        a = su.app
        lines.append(f"정답: {a['label']} (코드가 규칙의 값과 상황의 값을 비교해 정함)")
        lines.append(f"규칙의 기준(정답 구절): {su.span} → 「{a['rule']}」")
        lines.append(f"상황의 값(코드가 정해 질문에 쓰게 함): {a['x_text']}")
        if a.get("or_cond"):
            lines.append(
                "※ 규칙의 요건이 「A 또는 B」 로 이어진 갈래입니다 — 상황은 이 갈래(코드가 정한 값)를 채우는 사실만 말하면 되고 정답은 「예」입니다. "
                "상황이 다른 갈래의 사실을 부정하거나, 이유 글이 이 갈래만 유일한 기준인 것처럼 말하면 fail 입니다."
            )
    elif su.ident:
        i = su.ident
        what = "주체" if i["ask"] == "subject" else "조치"
        lines.append(f"정답 구절: {su.span}")
        lines.append(
            f"(식별형 응용 — 정답 구절은 규칙 문장의 {what}이고 코드가 규칙 문장에서 자른 구간)"
        )
        lines.append(f"규칙의 조건절(상황이 채워야 함): {i['cond']}")
        lines.append(f"규칙의 조치: {i['duty']}")
    else:
        lines.append(f"정답 구절: {su.span}")
    if s.form == "application" and su.ident:
        lines.append(f"근거 규칙 문장: {su.sentence}")
        lines.append(
            "※ 응용(식별형) 문항입니다 — ① 상황이 규칙의 **조건절을 채우는 사실**을 담았는가(조건과 무관하거나 조건을 더하거나 바꾸면 `application_judgment` false) "
            "② 상황이 **정답(주체 또는 조치)을 말하지 않았는가**(정답이 상황에 이미 있으면 false) ③ 질문이 「이 상황에서」 상황에 비추어 묻고, 상황을 지우면 정답을 알 수 없는가"
            "(규칙 회상이면 false) ④ 코드 정답이 규칙 문장에서 도출되는가 — 규칙에 없는 사실·예외를 상황이 더하지 않았는가를 확인하십시오."
        )
    elif s.form == "application":
        lines.append(f"근거 규칙 문장: {su.sentence}")
        lines.append(
            "※ 응용(적용 판단) 문항입니다 — ① 질문이 **상황의 값이 규칙의 기준을 충족하는지** 판단하게 하는가(값·주체·용어를 그대로 묻는 규칙 회상이면 "
            "`application_judgment` false) ② 상황의 값이 규칙의 기준과 **같은 기준점·같은 방향**으로 쓰였는가(예: 「N일 이내」면 지난 일수, 「N일 전까지」면 며칠 전인지) "
            "③ 코드 정답(예/아니오)이 규칙 문장에 비추어 맞는가 ④ 상황이 규칙에 없는 사실·수치·예외를 더하거나 규칙을 뒤집지 않았는가를 확인하십시오. "
            "정답은 상황을 지어낸 글이 아니라 규칙 문장의 값과 상황의 값의 비교에서 나와야 합니다."
        )
    elif s.form == "reverse_question":
        lines.append(f"핵심어(묻는 대상): {su.anchor}")
        lines.append(f"근거 문장: {su.sentence}")
    return "\n".join(lines)


# ───────────────────────────── C1 ─────────────────────────────


def _without_titles(su: SlotUnit, text: str) -> str:
    """법령 이름(질문에 꼭 넣어야 하는 것)을 걷은 글 — 이름에 든 낱말(「경찰관 직무집행법」 속 「경찰관」)이 정답 노출로 잡히지 않게."""
    out = text
    for n in sorted(_titled(su, None), key=len, reverse=True):  # type: ignore[arg-type]
        out = out.replace(n, " ")
    return out


def _titled(su: SlotUnit, ctx: CheckCtx) -> tuple[str, ...]:
    c = su.chunk
    return tuple(n for n in (c.title, *c.abbrs) if n)


#: 질문에 남은 빈칸·정답 자리표시(모델이 「[정답]」 같은 표지를 그대로 낸 사례 — 파일럿 Qwen 판례 정의 질문)
_PLACEHOLDER = re.compile(
    r"〔\s*\?\s*〕|\[\s*정답\s*\]|\(\s*정답\s*\)|_{3,}|\(\s{2,}\)|\[\s*\?\s*\]|\[\s{2,}\]"
)


def think_leak_tool_aware(
    raws: Sequence[Mapping[str, Any]], final_text: str, *, separate_channel: bool = False
) -> str | None:
    """판 2.5 부터 공용 `G.think_leak` 이 도구 호출의 이름·인수를 보인 글자 수에 셈(판 2.3 에 qagen 만 있던 보정을 공용으로 올림) — 옛 이름을 위한 얇은 위임."""
    return G.think_leak(raws, final_text, separate_channel=separate_channel)


def key_named_check(su: SlotUnit, text: str) -> tuple[str, str | None]:
    """`qg.key_named`(D2-0464 — 「지식을 이름으로 부르는 질문」) — (상태 pass|skip|fail, 실패 이유). 법령·행정규칙은 법령 이름과(조각 글에서 이 사실의 조문 제목 줄이
    있으면) 조문 번호를 질문에 밝혀야 하고, 역방향·응용(할 일) 문항은 핵심어(정답 구간의 반대편 — 정의 용어·주체)를 그대로 써야 한다.
    법령 이름을 알 수 없으면(조각 메타에 없음) 그 몫은 skip(핵심어 몫은 그대로 봄)."""
    flat = K.norm1(text)
    status = "pass"
    if su.legal:
        names = _titled(su, None)  # type: ignore[arg-type]
        if not names:
            status = "skip"
        elif not any(K.norm1(n) in flat for n in names):
            return "fail", f"법령 이름({names[0]!r})이 질문에 없음"
        else:
            art = K.article_key(su.chunk.text, su.slot.sent_start)
            if art and not K.article_named(text, art):
                return (
                    "fail",
                    f"조문 번호({art})가 질문에 없음 — 「{names[0]} {art}」 처럼 법령 이름과 조문을 함께 밝혀야 함",
                )
    anchor = su.anchor
    if anchor and K.norm1(anchor) not in flat:
        return "fail", f"핵심어 {anchor!r} 가 질문에 없음 — 묻는 대상을 이름으로 밝혀야 함"
    # 판 3.3 — 교재·논문·매뉴얼: 주제 이름(절 제목·문서 제목)의 핵심어가 질문에 하나라도 있어야 함(법령 이름이 질문에 있으면 이름을 부른 것). 주제 이름이 없거나 핵심어가 없으면 skip
    if not su.legal and su.chunk.stratum in TOPIC_STRATA:
        names = topic_names(su.chunk, su.slot.sent_start)
        named = K.topic_named(text, names)
        if named is None:
            return status, None
        if not named and not K.law_named(text):
            return (
                "fail",
                f"주제 이름이 질문에 없음 — 이 문항의 주제 {'·'.join(f'「{n}」' for n in names[:2])} 가운데 하나를 질문에 밝혀야 함",
            )
    return status, None


def text_checks(
    ctx: CheckCtx, su: SlotUnit, text: str, final: str | None = None
) -> tuple[dict[str, str], list[dict[str, Any]], dict[str, Any]]:
    """모델 글(질문 또는 참 진술) 하나에 qagen C1 결정적 검사 전부(qagen.md §5) — 반환 (검사 id → pass|fail|skip, 실패 [{check, detail}], 측정 {bm25, overlap}).
    생성 중 C1·자기 점검 도구·postcheck `qg.recheck` 가 같은 함수를 부른다."""
    ch = dict.fromkeys((*BASE_C1[:1], *QG_IDS), "skip")
    failed: list[dict[str, Any]] = []
    info: dict[str, Any] = {}

    def fail(cid: str, detail: str) -> None:
        ch[cid] = "fail"
        failed.append({"check": cid, "detail": detail})

    s, chunk = su.slot, su.chunk
    span, sent = su.span, su.sentence
    final = final if final is not None else final_text(su, text)
    # 꼴
    ch["c1.form_parse"] = "pass"
    ph = _PLACEHOLDER.search(text)
    if ph:
        fail("c1.form_parse", f"빈칸 표시 {ph.group(0)!r} 가 글에 남음")
    if s.form == "truefalse":
        if text.count(span) != 1:
            fail("c1.form_parse", "참거짓 진술에 정답 구절이 정확히 한 번 있어야 함")
        elif re.search(r"[?？]|입니까|무엇인가|고르시오|고르십시오|쓰시오", text):
            fail("c1.form_parse", "진술이 아니라 질문 꼴(의문·발문 어휘)")
    # 코드 몫 — 정답 구간이 조각 글 좌표에 그대로
    probs = K.verify_item(
        chunk.text,
        start=s.start,
        end=s.end,
        span=span,
        sent_start=s.sent_start,
        sent_end=s.sent_end,
        sentence=sent,
        form=s.form,
        kind=s.kind,
        options=s.options,
        truth=s.truth,
        swap={"from": span, "to": s.swap_to} if s.swap_to else None,
        statement=text if s.form == "truefalse" else None,
        reject_in_evidence=ctx.rules.reject_swap_value_in_evidence,
        stratum=chunk.stratum or "",
    )
    ch["qg.span_in_source"] = "pass"
    if probs:
        fail("qg.span_in_source", "; ".join(probs))
    # 정답 노출 — 참거짓 진술은 정답 구절이 진술에 들어 있는 것이 정상이라 해당 없음
    if s.form != "truefalse":
        ch["qg.answer_not_in_question"] = "pass"
        if s.kind == "list":
            items = [re.sub(_LISTHEAD, "", ln) for ln in span.split("\n") if ln.strip()]
            leaked = [i for i in items if K.answer_in_question(i, text, min_len=4)]
            if leaked:
                fail("qg.answer_not_in_question", f"목록 항목이 질문에 있음 {leaked[0][:20]!r}")
        elif K.answer_in_question(span, _without_titles(su, text)):
            fail("qg.answer_not_in_question", f"정답 구절 {span!r} 이 질문에 있음")
        elif ak := K.answer_kind_problem(text, span, s.kind, s.form):
            fail(
                "qg.answer_not_in_question", ak
            )  # 판 3.3 — 질문이 묻는 것과 정답 종류가 어긋남(감사 판 11 Q031)
    # 혼자 섬 / 문맥 귀속 / 서지
    if ctx.rules.self_contained_question:
        phrase = K.has_context_phrase(text)
        ch["qg.no_context_attribution"] = "pass"
        if phrase:
            fail("qg.no_context_attribution", f"문맥 귀속 표현 {phrase!r}")
        ch["qg.self_contained"] = "pass"
        if len(K.norm1(text)) < 8:
            fail("qg.self_contained", "질문이 너무 짧아 혼자 서지 못함")
        else:
            aw = K.article_without_law(
                text, _titled(su, ctx)
            )  # 판 2.6 — 「법 제78조」「조례 제29조」「제8조의2 제1항」: 법령 이름 없는 조항 번호(이 조각의 법령 이름이 글에 있으면 풀린 것)
            dx = K.unresolved_deixis(
                text
            )  # 판 2.5 — 동법·이러한·위 ~·이 사건·제3항에 따라(법령 이름 없이) …
            if aw:
                fail("qg.self_contained", f"법령 이름 없는 조항 번호 {aw!r}")
            elif dx:
                fail("qg.self_contained", f"풀리지 않은 지시어 {dx}")
            elif not su.legal and (lr := K.list_reference(text)):
                fail(
                    "qg.self_contained",
                    f"풀리지 않은 지시어 다음 각 호·목({lr!r}) — 가리키는 목록이 글에 없음",
                )
            elif not su.legal and (ic := K.individual_case_reference(text)):
                fail(
                    "qg.self_contained", f"개별 사건의 인물·표현 {ic!r}"
                )  # 판 2.8 — 원고·피고·소외 N·망인·갑/을·익명(○○)
        # D2-0464 — 지식의 열쇠를 이름으로 밝혔나: 법령·행정규칙은 법령 이름 + 조문 번호, 역방향·응용(할 일) 문항은 핵심어(정의 용어·주체). 그 밖의 갈래의
        # 개념·기관·절차 이름은 코드가 알 수 없어 판정(`key_named`)이 봄
        kstat, kdetail = key_named_check(su, text)
        ch["qg.key_named"] = kstat
        if kdetail:
            fail("qg.key_named", kdetail)
    if ctx.rules.forbid_metadata_questions:
        ch["qg.no_metadata_question"] = "pass"
        m = K.metadata_question(text)
        if m:
            fail("qg.no_metadata_question", f"서지 질문 표현 {m!r}")
    # 사실 보존 · 새 개체 · 언어
    en = ctx.fact_enabled()
    # 판 3.2 — 응용 문항의 상황 값(코드가 정한 x)은 규칙 문장에 없는 값이라 「질문에만 있는 값」으로 잡히지 않게 근거에 보탬
    ev = f"{sent} {su.app['x_text']} {su.app['x_text']}" if su.app else sent
    probs2 = (
        K.statement_fact_problems(text, ev, boundary_terms=ctx.boundary_terms, enabled=en)
        if s.form == "truefalse"
        else K.question_fact_problems(text, ev, boundary_terms=ctx.boundary_terms, enabled=en)
    )
    ch["qg.fact_preserve"] = "pass" if en else "skip"
    if probs2:
        fail("qg.fact_preserve", "; ".join(f"{a}: {b}" for a, b in probs2))
    r = FC.check_no_new_entities(
        chunk.text,
        text,
        known_names=(*ctx.known_names, *K.own_title_names(chunk.title, chunk.abbrs)),
    )  # 판 3.1 — 조각 자신의 법령·규칙 이름(조각 글에는 이름 줄이 없고 `출처:` 로만 줌)과 그 약칭·접미 꼴은 새 이름이 아님
    ch["qg.no_new_entities"] = r.status
    if r.failed:
        fail("qg.no_new_entities", r.detail)
    # 간체자·깨진 글자 + (fc-3) 원문보다 많은 한자·원문에 없는 가나 — 어체·반복은 문항 한 줄에는 재지 않음
    why = (
        K.language_purity(text)
        or K.korean_problem(text, span=span if s.form == "truefalse" else None)
        or FC.foreign_script(chunk.text, text)
        or K.format_problem(
            text, truefalse=s.form == "truefalse", multi_sentence=s.form == "application"
        )  # 판 2.5 — 각주 번호 누출·빈칸 표시·글자 그대로의 \n·잘린 진술·「무엇은 …」 비문
    )
    ch["qg.language_purity"] = "pass"
    if why:
        fail("qg.language_purity", why)
    # 응용 — 짧은 상황 + 질문 꼴, 상황에 사건 고유 날짜·금액·이름이 없음(D2-0464 ③)
    if s.form == "application":
        ch["qg.application_ok"] = "pass"
        # 판 3.2 — 상황 값은 규칙 문장에 없는 값이라 상황 검사의 「사건 고유 금액·날짜」에 걸리지 않게 근거에 보탬 · 적용 판단(상황 값과 규칙 값의 비교)이 있어야 함
        ap = K.application_problem(text, ev) or (
            K.ident_judgment_problem(text, su.ident)
            if su.ident
            else K.application_judgment_problem(text, su.app)
        )
        if ap:
            fail("qg.application_ok", ap)
    # 역검색 답 가능성 — 문턱이 null 이면 순위만 기록(0 이 아님)
    rank = (
        ctx.bm25.rank_of(final, (chunk.id, s.sent_start, bm25_sentence_end(su)))
        if ctx.bm25 is not None
        else None
    )
    info["bm25"] = {"rank": rank, "k": ctx.bm25_k}
    if ctx.bm25_k is not None and rank is not None:
        ch["qg.bm25_retrieve"] = "pass"
        if rank > ctx.bm25_k:
            fail("qg.bm25_retrieve", f"역검색 순위 {rank} > k {ctx.bm25_k}")
    info["overlap"] = K.overlap_with_evidence(final, sent)
    # 출력 쪽 「같음」
    if ctx.eval_keys:
        ch["qg.eval_match"] = "pass"
        hit = K.eval_hit(text, ctx.eval_keys) or K.eval_hit(final, ctx.eval_keys)
        if hit:
            fail("qg.eval_match", f"차단목록 열쇠 {hit[:20]}…")
    return ch, failed, info


def bm25_sentence_end(su: SlotUnit) -> int:
    """BM25 색인의 문장 키 끝 — 호 목록 꼴의 정답 문장은 도입 줄 + 항목들이라, 색인에는 도입 줄(첫 줄)만 문장으로 있음."""
    s = su.slot
    if s.kind != "list":
        return s.sent_end
    t = su.chunk.text
    e = t.find("\n", s.sent_start)
    return len(t[: e if e != -1 else s.sent_end].rstrip())


_LISTHEAD = r"^\s*(?:[-*+]|\d{1,3}[.)]|[①-⑳㉑-㉟]|[가-하][.)]|\(\d{1,2}\))\s*"


def c1_of(env: RunEnv, su: SlotUnit, g: G.GenAttempt, text: str) -> G.C1Result:
    checks = dict.fromkeys(C1_IDS, "skip")
    failed: list[dict[str, Any]] = []

    def fail(cid: str, detail: str) -> None:
        checks[cid] = "fail"
        failed.append({"check": cid, "detail": detail})

    for cid in BASE_C1:
        checks[cid] = "pass"
    if g.form_error:
        fail(
            g.form_error,
            "구조 출력 해석 실패"
            if g.form_error == "c1.form_parse"
            else "생성 칸 모델 호출 상한 도달",
        )
    if g.truncated:
        fail("c1.truncated", "finish_reason = length")
    if g.think:
        fail("c1.think_leak", g.think)
    if g.text is not None:
        if G.is_refusal(text):
            fail("c1.refusal", text[:40])
        elif G.is_empty_form(text):
            fail("c1.empty_form", "정리 뒤 비었거나 빈 양식")
    hard = {f["check"] for f in failed}
    info: dict[str, Any] = {}
    if text and not hard & {
        "c1.form_parse",
        "c1.refusal",
        "c1.empty_form",
        "c1.call_limit",
        "c1.truncated",
    }:
        ch, fl, info = text_checks(env.ctx, su, text)
        for k, v in ch.items():
            if k == "c1.form_parse" and v == "pass":
                continue
            checks[k] = v
        failed += fl
        if checks["qg.dedup"] == "skip":
            checks["qg.dedup"] = (
                "pass"  # 실행 안 근접 중복은 뒤 묶음 단계가 가림(탈락이면 fail 로 바꿈)
            )
    res = G.C1Result(checks, failed)
    res.info = info  # type: ignore[attr-defined]
    return res


def feedback_of(
    res: G.C1Result, g: G.GenAttempt, su: SlotUnit | None = None, ctx: CheckCtx | None = None
) -> str:
    """재시도 피드백(판 2.3) — 지난 시도의 글 + 걸린 검사마다 위치·이유·고치는 법을 쉬운 한국어로(검사 id 만 던지지 않음). su 가 없으면(옛 호출) 검사 id 줄로 내려감."""
    if su is None:
        lines = [
            "[재시도 피드백]",
            "지난 시도는 다음 검사에서 탈락했습니다. 같은 실수를 하지 말고 다시 쓰십시오:",
        ]
        lines += [f"- {f['check']}: {f['detail']}" for f in res.failed]
        return "\n".join(lines) + "\n"
    return FB.build_feedback(
        res.failed,
        text=g.text,
        span=su.span,
        out_key="statement" if su.form == "truefalse" else "question",
        titles=_titled(su, ctx),  # type: ignore[arg-type]
        form=su.form,
    )


# ───────────────────────────── 칸 실행 ─────────────────────────────


def unit_key_fn(env: RunEnv, su: SlotUnit) -> Any:
    names = gen_skill_names(su.stratum, su.form)
    jnames = judge_skill_names(su.stratum, su.form)
    gt = [t.descriptor() for t in gen_tools(env, su)] if env.p.harness == "agent" else []
    jt = [t.descriptor() for t in judge_tools(env, su, None)]
    ji = env.judge_identity()
    base = {
        "tool": TOOL,
        "model": {
            "name": env.model_name,
            "repo": env.p.model.repo if env.p.model else None,
            "revision": env.p.model.revision if env.p.model else None,
            "served_model": env.ledger.served_model,
        },
        "harness": {"kind": env.p.harness, "version": harness_version(env.p.harness)},
        "skills": [env.skill(n).descriptor() for n in names],
        "tools": gt,
        "judge_skills": [env.skill(n).descriptor() for n in jnames],
        "judge_tools": jt,
        "prompt": {"id": PROMPT_GEN_ID, "sha256": prompts_sha256()},
        "sampling": env.p.sampling[env.model_name].model_dump() if env.p.sampling else None,
        "base_seed": env.p.seed,
        "input": {"unit_id": su.id, "chunk_sha256": su.chunk.sha256},
        "assignment": su.assignment,
    }
    if ji is not None:  # 교차 판정 — 같은 모델 판정과 열쇠를 나눔(없으면 옛 열쇠 그대로)
        base["judge_model"] = ji
    if (
        env.p.judge_max_tokens is not None
    ):  # 판정 요청의 max_tokens 가 달라지므로 열쇠에 — 없으면 옛 열쇠 그대로
        base["judge_max_tokens"] = env.p.judge_max_tokens

    def key(attempt: int, fb_sha: str | None) -> str:
        d = {**base, "attempt": attempt}
        if fb_sha:
            d["feedback_sha256"] = fb_sha
        return "sha256:" + G.sha_hex(G.canonical(d))

    return key


_NOTES = {
    "mcq4": "보기는 코드가 같은 문서의 같은 종류 값에서 따로 붙입니다 — 질문 문장만 쓰십시오.",
    "list_question": "정답은 원문의 목록 전부입니다 — 도입 문장을 목록 전체를 묻는 질문으로 바꾸십시오.",
    "truefalse": "정답 구절 「{span}」 을(를) 글자 하나 바꾸지 말고(날짜·숫자 표기, 띄어쓰기, 마침표까지 원문 그대로) 진술에 정확히 한 번 넣으십시오. 거짓 진술은 코드가 그 값을 바꿔 만듭니다. 원문에 없는 숫자·번호·날짜를 더하지 마십시오.",
}
#: 빈칸 표지 — 정답 자리를 비운 문장에 쓰는 기호(질문에 남으면 C1 탈락)
BLANK_MARK = "〔?〕"
_BLANK_NOTE = (
    "`<빈칸 문장>` 은 정답 문장에서 정답 구절 자리를 "
    + BLANK_MARK
    + " 로 비운 것입니다. 이 문장의 나머지(조건·수식어)를 살려 "
    + BLANK_MARK
    + " 자리를 의문사(누구·무엇·어떤·언제·몇)로 묻는 질문으로 쓰십시오. 정답 구절 「{span}」 은 질문에 쓰지 말고, "
    + BLANK_MARK
    + " 기호도 질문에 남기지 마십시오.\n"
)


#: 응용 꼴의 빈칸 안내(판 3.1) — 일반 꼴의 「나머지를 살려 질문으로」 안내를 응용에 그대로 주면 모델이 규칙 문장을 한 문장 질문으로 바꿔 버림(저장 파일럿 첫 시도 98 중 93 이 「문장이 하나뿐」으로 탈락)
_BLANK_NOTE_APPLICATION = (
    "`<빈칸 문장>` 은 정답 문장(규칙)에서 정답 구절 자리를 "
    + BLANK_MARK
    + " 로 비운 것입니다. **이 문장을 그대로 질문으로 바꾸지 마십시오.** 이 규칙의 조건을 충족하는 일반 인물의 짧은 상황을 두세 문장으로 먼저 쓰고, "
    "마지막 한 문장으로 "
    + BLANK_MARK
    + " 자리를 묻습니다. 정답 구절 「{span}」 은 쓰지 말고, "
    + BLANK_MARK
    + " 기호도 남기지 마십시오.\n"
)


def blank_sentence(su: SlotUnit) -> str | None:
    """정답 문장에서 정답 구절 자리를 빈칸 표지로 비운 글 — 목록 꼴·참거짓에는 없음. 모델이 「정답을 빼고 나머지로 묻는」 일을 틀리지 않게(파일럿: Solar 구절 질문 61/158 이 정답을 질문에 씀)."""
    s = su.slot
    if s.form in ("truefalse", "list_question") or s.kind == "list":
        return None
    t = su.chunk.text
    if not (s.sent_start <= s.start < s.end <= s.sent_end):
        return None
    return t[s.sent_start : s.start] + BLANK_MARK + t[s.end : s.sent_end]


_ARTICLE_NOTE = (
    "\n정답 문장의 조항 번호 「{ref}」 에는 법령 이름이 없습니다 — 질문·진술에 이 번호를 쓰려면 **법령 이름을 함께** 써야 합니다(예: 「○○법 제N조」){names}. "
    "조각 글에서 이름을 찾을 수 없으면 조항 번호를 쓰지 말고 그 조항이 말하는 내용을 풀어 쓰십시오(이름 없는 「법 제N조」·「조례 제N조」는 탈락합니다).\n"
)


def _article_note(su: SlotUnit) -> str:
    """정답 문장에 법령 이름 없는 조항 번호가 있으면 법령 이름을 함께 쓰라는 안내(판 2.6). 조각 글에 나온 법령 이름이 있으면 목록으로 보여 줌. 법령 갈래는 `출처:` 줄이 이름을 줌."""
    ref = K.article_without_law(su.sentence, _titled(su, None))  # type: ignore[arg-type]
    if not ref:
        return ""
    names = K.law_names_in(su.chunk.text)
    return _ARTICLE_NOTE.format(
        ref=ref,
        names=(" — 이 조각 글에 나온 법령 이름: " + ", ".join(f"「{n}」" for n in names))
        if names
        else "",
    )


_KEY_NOTE = (
    "\n지식의 열쇠(D2-0464): 이 문항은 지식을 **이름으로 불러** 묻는 연습입니다 — {key} 질문(진술)에 이 이름을 그대로 쓰십시오"
    "(「{eg}」 처럼). 앞뒤 글을 가리키는 말(이 사건·동법·위 ~·이를)로 대신하지 않습니다.\n"
)
_REVERSE_NOTE = {
    "definition_body": (
        "\n**역방향 문항**: 정답 구절은 정의의 본문(원문 「…이란 [정답 구절] 말한다」의 본문)이고, 질문은 정의되는 말 「{anchor}」 의 뜻을 묻습니다. "
        "질문에 「{anchor}」 를 그대로 쓰고 정답 구절(정의 본문)은 쓰지 마십시오(예: 「{anchor}이란 무엇입니까?」).\n"
    ),
    "duty": (
        "\n**역방향 문항**: 정답 구절은 주체 「{anchor}」 가 하여야(할 수 있는·해서는 안 되는) 일입니다. 질문에 「{anchor}」 를 그대로 쓰고 "
        "정답 문장의 조건(언제·어떤 경우)을 살려 그 일을 묻되 정답 구절은 쓰지 마십시오(예: 「{anchor}은(는) … 때 무엇을 하여야 합니까?」).\n"
    ),
}
_APPLICATION_NOTE = (
    "\n**응용 문항(적용 판단)** — 정답은 「예」 또는 「아니오」 이고 **코드가 이미 정했습니다**(정답: {label}). `<정답 문장>` 의 규칙은 「{rule}」(정답 구절 「{span}」)이라는 기준을 "
    "정합니다. 코드는 이 기준과 맞대 볼 **상황의 값 「{x}」** 를 정했습니다. 이렇게 쓰십시오.\n"
    "1. 일반 인물(「경찰관 A」「운전자 B」 — 이름·갑/을·○○ 금지)이 규칙이 적용되는 일을 하는 짧은 상황을 한두 문장으로 쓰고, 그 안에 값 「{x}」 를 **그대로 한 번** 넣습니다"
    "({direction}). 날짜·금액·고유 이름은 쓰지 않습니다.\n"
    "2. 마지막 한 문장은 그 상황이 **규칙의 기준을 충족하는지** 묻는 판단 질문입니다(「…한 것은 규칙의 기준을 충족합니까?」「…을(를) 지킨 것에 해당합니까?」). "
    "「위반입니까」·「~하지 않은 것입니까」처럼 반대 방향으로 묻지 않습니다.\n"
    "3. **규칙의 값 「{n}」 과 정답 구절 「{span}」 은 질문에 쓰지 않습니다**(그 값을 알아야 판단이 서야 합니다). 「얼마입니까」·「언제입니까」처럼 값을 묻지도 않습니다.\n"
    "4. 상황에 규칙에 없는 사실·예외를 더하지 않고, 상황의 값이 규칙의 기준과 같은 기준점·같은 방향을 가리키게 씁니다.\n"
)
_APPLICATION_OR_NOTE = (
    "5. 이 규칙의 요건은 「A 또는 B」 처럼 **여러 갈래 가운데 하나만 충족해도 되는** 꼴입니다. 상황은 위 기준(정답 구절)을 충족하는 사실만 쓰고, 다른 갈래(예: 장애·직무·신분)의 "
    "사실은 쓰지도 부정하지도 마십시오.\n"
)
#: 식별형 응용(판 3.3) — 정답이 규칙 문장에서 코드가 자른 구간(주체 또는 조치), 상황은 규칙의 조건을 채우는 사실만
_IDENT_NOTE_SUBJECT = (
    "\n**응용 문항(식별형 — 누가 하는가)** — 정답은 규칙 문장의 주체 「{span}」 이고 **코드가 이미 정했습니다**. 규칙은 「{cond}」 일 때 「{duty}」 라고 합니다. 이렇게 쓰십시오.\n"
    "1. 규칙의 **조건을 채우는 사실만** 담은 짧은 상황을 한두 문장으로 쓰십시오(일반 인물은 「담당자 A」「관계자 B」 처럼 — 이름·갑/을·○○ 금지). 조건에 든 사실을 그대로 풀어 쓰되 "
    "**정답 「{span}」 은 상황에 쓰지 않고**, 규칙에 없는 사실·수치·예외는 더하지 않습니다. 법령·조항 번호는 상황에 쓰지 않습니다.\n"
    "2. 마지막 한 문장은 「이 상황에서 …(위 조치의 내용)를 하여야 하는 사람(기관)은 누구입니까?」 꼴로 묻습니다 — **「이 상황에서」 로 상황을 가리키고**, 조치의 내용은 질문에 풀어 쓰되 "
    "정답 「{span}」 은 쓰지 않습니다.\n"
    "3. 상황을 지우면 누구를 묻는지 알 수 없어야 합니다(규칙 문장을 그대로 질문으로 바꾸지 마십시오).\n"
)
_IDENT_NOTE_DUTY = (
    "\n**응용 문항(식별형 — 어떤 조치인가)** — 정답은 규칙 문장에서 코드가 자른 조치 「{span}」 이고 **코드가 이미 정했습니다**. 규칙은 「{cond}」 일 때 이 조치를 하라고 합니다"
    "(주체: {subject}). 이렇게 쓰십시오.\n"
    "1. 규칙의 **조건을 채우는 사실만** 담은 짧은 상황을 한두 문장으로 쓰십시오(일반 인물은 「담당자 A」「관계자 B」 처럼 — 이름·갑/을·○○ 금지). 규칙에 주체가 있으면 그 주체를 "
    "상황에 그대로 쓰고, 조건에 든 사실을 풀어 쓰되 **정답 조치의 내용은 상황에 쓰지 않으며** 규칙에 없는 사실·수치·예외도 더하지 않습니다. 법령·조항 번호는 상황에 쓰지 않습니다.\n"
    "2. 마지막 한 문장은 「이 상황에 적용되는 조치는 무엇입니까?」·「이 상황에서 …가 하여야 하는 일은 무엇입니까?」 꼴로 묻습니다 — **「이 상황에서」 로 상황을 가리키고** 정답 조치는 쓰지 않습니다.\n"
    "3. 상황을 지우면 어떤 조치인지 알 수 없어야 합니다(규칙 문장을 그대로 질문으로 바꾸지 마십시오).\n"
)
#: 경계어(op)별로 상황 값을 쓰는 방향 안내 — 모델이 「N일 이내」에 「x일 전」을 쓰는 식의 방향 혼동을 막음
_APP_DIRECTION = {
    "elapsed": "규칙의 기준점(접수·발생·통보 받은 때 등)으로부터 {x}이 지난 시점의 일로 씁니다 — 예: 「…한 지 {x} 만에 …했다」",
    "quantity": "기준이 되는 수량·기간 자체가 {x}인 상황으로 씁니다 — 예: 「…이(가) {x}였다」",
    "before": "기준일의 {x} 전에 한 일로 씁니다 — 예: 「기준일 {x} 전에 …했다」(「{x} 후」로 쓰지 않음)",
}
#: 기한(마감) 뜻의 경계어 + 시간 단위면 「지난 시점」, 그 밖의 수량·기간은 「그 값 자체」로 상황 값을 쓰게 안내
_APP_TIME_UNITS = ("일", "시간", "분", "초", "주", "개월", "년")
_APP_DEADLINE_WORDS = ("이내", "안에", "내에", "까지")


def application_direction(a: Mapping[str, Any]) -> str:
    """상황 값을 규칙의 기준과 같은 방향으로 쓰게 하는 안내 한 줄(`_APP_DIRECTION` 중 하나, 상황 값 채움)."""
    if a["op"] == "ge_before":
        key = "before"
    elif a["op"] == "le" and a["word"] in _APP_DEADLINE_WORDS and a["unit"] in _APP_TIME_UNITS:
        key = "elapsed"
    else:
        key = "quantity"
    return _APP_DIRECTION[key].format(x=a["x_text"])


#: 정답 문장이 외국어일 때(감사 판 9 Q022 — 독일어 원문 조각의 질문이 통째로 독일어) 질문·진술을 한국어로 쓰게 하는 안내
_LANG_NOTE = (
    "\n※ 정답 문장이 한국어가 아닙니다(한글이 아닌 글자가 대부분). 질문(진술)은 **반드시 한국어**로 쓰십시오 — 외국어는 정답 구절·고유명사만 원문 그대로 남기고 "
    "나머지는 한국어로 풀어 씁니다. 질문이 한국어가 아니면 탈락합니다.\n"
)


def _key_note(su: SlotUnit) -> str:
    """지식의 열쇠 안내(D2-0464) — 법령·행정규칙은 법령 이름 + 조문 번호, 역방향·응용(할 일) 문항은 핵심어. 그 밖의 문항은 안내 없음(개념 이름은 모델이 원문에서 고름)."""
    parts: list[str] = []
    eg = ""
    if su.legal and su.chunk.title:
        art = K.article_key(su.chunk.text, su.slot.sent_start)
        parts.append(
            f"법령 이름 「{su.chunk.title}」" + (f" 및 조문 번호 「{art}」" if art else "")
        )
        eg = f"{su.chunk.title}{(' ' + art) if art else ''}에서 …"
        if su.chunk.annex:  # 판 3.3 — 별표 질문은 이 별표도 이름으로
            label, atitle = su.chunk.annex
            parts.append(f"별표 「{label + ' ' if label else ''}{atitle}」")
            eg = f"{su.chunk.title} {label + ' ' if label else '별표 '}{atitle}에서 …"
    elif su.chunk.stratum in TOPIC_STRATA:
        # 판 3.3 — 교재·논문·매뉴얼: 이 문장이 속한 절·문서의 주제 이름(조각 안 머리글·앞 조각의 마지막 머리글·문서 제목)을 질문에 밝히게
        names = [n for n in topic_names(su.chunk, su.slot.sent_start) if K.topic_keywords(n)]
        if names:
            parts.append("주제 이름 " + " 또는 ".join(f"「{n}」" for n in names[:2]) + " 중 하나")
            eg = f"{names[0]}에서 …"
    if su.anchor:
        parts.append(f"핵심어 「{su.anchor}」")
        eg = eg or f"{su.anchor}은(는) …"
    if not parts:
        return ""
    return _KEY_NOTE.format(key=" 및 ".join(parts) + "를", eg=eg)


def _form_note(su: SlotUnit) -> str:
    s = su.slot
    if s.form == "reverse_question":
        return _REVERSE_NOTE[s.kind].format(anchor=su.anchor or "")
    if s.form == "application" and su.ident:
        i = su.ident
        if i["ask"] == "subject":
            return _IDENT_NOTE_SUBJECT.format(span=su.span, cond=i["cond"], duty=i["duty"])
        return _IDENT_NOTE_DUTY.format(
            span=su.span, cond=i["cond"], subject=i["subject"] or "(규칙에 주체가 없음)"
        )
    if s.form == "application" and su.app:
        a = su.app
        return _APPLICATION_NOTE.format(
            label=a["label"],
            rule=a["rule"],
            span=su.span,
            x=a["x_text"],
            n=f"{a['n_text']}{a['unit']}",
            direction=application_direction(a),
        ) + (_APPLICATION_OR_NOTE if a.get("or_cond") else "")
    return _NOTES.get(s.form, "").format(span=su.span)


def user_prompt(su: SlotUnit, feedback: str | None) -> str:
    s = su.slot
    tf = s.form == "truefalse"
    bl = (
        None if (su.app or su.ident) else blank_sentence(su)
    )  # 응용(적용 판단)은 정답이 「예/아니오」, 식별형 응용은 상황이 규칙 문장을 그대로 따라 쓰면 안 되므로 빈칸 문장 없음
    r, n_letters = K.hangul_ratio(su.sentence)
    lang = _LANG_NOTE if r is not None and n_letters >= 6 and r < K.KOREAN_MIN_RATIO else ""
    note = _form_note(su) + _key_note(su) + lang
    art = _article_note(su)
    return prompt_template(PROMPT_GEN_ID).format(
        unit_id=su.id,
        form=s.form,
        source_line=f"출처: {su.chunk.title}\n" if su.chunk.title else "",
        template=K.TEMPLATES_V1[s.form][s.template],
        feedback=(feedback + "\n") if feedback else "",
        source=su.chunk.text,
        span=su.span,
        sentence=su.sentence,
        blank=(f"<빈칸 문장>{bl}</빈칸 문장>\n" if bl else ""),
        note=(
            (
                (_BLANK_NOTE_APPLICATION if s.form == "application" else _BLANK_NOTE).format(
                    span=su.span
                )
            )
            if bl
            else ""
        )
        + note
        + art,
        out_kind="참인 진술 한 문장" if tf else "질문 한 문장",
        out_key="statement" if tf else "question",
    )


async def gen_attempt(
    env: RunEnv, su: SlotUnit, attempt: int, fb: str | None, ukey: Any
) -> G.GenAttempt:
    skills = [env.skill(n) for n in gen_skill_names(su.stratum, su.form)]
    system = G.compose_system_prompt(skills)
    user = user_prompt(su, fb)
    sampling = env.gen_sampling(len(system) + len(user), len(su.chunk.text))
    ctx = G.CallCtx(
        su.id, ukey(attempt, G.sha_hex(fb) if fb else None), attempt, "gen", su.assignment
    )
    tf = su.form == "truefalse"
    schema, final_name, key = (
        (S_SCHEMA, FINAL_S, "statement") if tf else (Q_SCHEMA, FINAL_Q, "question")
    )
    try:
        if env.p.harness == "agent":
            run = await G.run_agent(
                env.ledger,
                ctx,
                system_prompt=system,
                user_prompt=user,
                tools=gen_tools(env, su),
                final_schema=schema,
                final_name=final_name,
                call_limit=int(env.p.agent_max_model_calls or 3),
                sampling=sampling,
                extra_body=env.extra_body,
            )
            structured, status = run.structured, run.status
            keys, raws, n, sc, finish = (
                run.call_keys,
                run.raws,
                run.n_calls,
                run.tool_uses.get("check_question", 0),
                run.finish_reasons,
            )
        else:
            structured, res = await G.run_single(
                env.ledger,
                ctx,
                system_prompt=system,
                user_prompt=user,
                schema=schema,
                schema_name=final_name,
                sampling=sampling,
                extra_body=env.extra_body,
            )
            status = "ok" if structured is not None else "no_structured"
            keys, raws, n, sc = [res.record["call_key"]], [res.raw], 1, 0
            finish = [str(res.raw["choices"][0].get("finish_reason"))]
    except G.AuthFailure as e:
        raise G.GenError(
            "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
        ) from e
    text = (
        structured.get(key)
        if isinstance(structured, dict) and isinstance(structured.get(key), str)
        else None
    )
    if text is not None:
        text = unicodedata.normalize("NFC", FC.fix_fullwidth(text))
    form_error = None
    if status == "call_limit":
        form_error = "c1.call_limit"
    elif text is None:
        form_error = "c1.form_parse"
    return G.GenAttempt(
        text=text,
        form_error=form_error,
        truncated="length" in finish,
        think=G.think_leak(raws, text or "", separate_channel=env.separate_channel),
        call_keys=keys,
        n_calls=n,
        self_check_calls=sc,
        raws=raws,
    )


@dataclass
class RoundtripResult:
    answer: str | None
    match: bool
    call_keys: list[str]
    think: str | None = None


async def roundtrip(
    env: RunEnv, su: SlotUnit, final: str, attempt: int, ukey: Any
) -> RoundtripResult:
    """왕복 답 — 같은 모델 단일 호출(조각 글 + 질문, 객관식은 보기도 / 구조 출력 {answer} / temperature 0)로 답하게 하고 코드 정답과 대조(qagen.md §5 `qg.roundtrip`)."""
    s = su.slot
    opts = ""
    if s.options:
        opts = "<보기>\n" + "\n".join(f"{o['key']} {o['text']}" for o in s.options) + "\n</보기>\n"
    ask = {
        "truefalse": "위 진술이 참인지 거짓인지 답하십시오.",
        "list_question": "원문의 항목을 모두 답하십시오.",
        "application": "상황이 원문 규칙의 기준을 충족하는지 「예」 또는 「아니오」 한 단어로 답하십시오."
        if not su.ident
        else "상황에 비추어 질문이 묻는 주체(또는 조치)를 원문의 규칙 문장에서 찾아 원문 그대로 답하십시오(상황을 옮기지 말고 규칙의 글만).",
        "reverse_question": "원문에서 질문이 묻는 구절(뜻 또는 할 일)을 원문 그대로 답하십시오.",
    }.get(s.form, "질문에 답하십시오.")
    user = prompt_template(PROMPT_RT_ID).format(
        unit_id=su.id, source=su.chunk.text, question=final, options=opts, ask=ask
    )
    ctx = G.CallCtx(su.id, ukey(attempt, None), attempt, "roundtrip", su.assignment)
    try:
        structured, res = await G.run_single(
            env.jledger,
            ctx,
            system_prompt=prompt_template(PROMPT_RT_ID, "system.txt"),
            user_prompt=user,
            schema=RT_SCHEMA,
            schema_name=FINAL_RT,
            sampling=env.judge_sampling,
            extra_body=env.judge_extra_body,
        )
    except G.AuthFailure as e:
        raise G.GenError(
            "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
        ) from e
    ans = (
        structured.get("answer")
        if isinstance(structured, dict) and isinstance(structured.get("answer"), str)
        else None
    )
    think = G.think_leak([res.raw], ans or "", separate_channel=env.judge_separate_channel)
    ok = (
        ans is not None
        and not think
        and K.roundtrip_match(s.form, ans, su.expected_answer, options=s.options)
    )
    return RoundtripResult(ans, bool(ok), [res.record["call_key"]], think)


async def judge_candidate(
    env: RunEnv,
    su: SlotUnit,
    candidate: str,
    c1: G.C1Result | None,
    attempt: int,
    ukey: Any,
    *,
    cell: str = "judge",
) -> G.JudgeOutcome:
    jn = judge_skill_names(su.stratum, su.form)
    skills = [env.skill(n) for n in jn]
    system = G.compose_system_prompt(skills)
    user = prompt_template(PROMPT_JUDGE_ID).format(
        unit_id=su.id, source=su.chunk.text, candidate=candidate
    )
    ctx = G.CallCtx(su.id, ukey(attempt, None), attempt, cell, su.assignment)
    try:
        run = await G.run_agent(
            env.jledger,
            ctx,
            system_prompt=system,
            user_prompt=user,
            tools=judge_tools(env, su, c1),
            final_schema=JUDGE_SCHEMA,
            final_name=FINAL_JUDGE,
            call_limit=int(env.p.judge_max_model_calls or 4),
            sampling=env.judge_sampling,
            extra_body=env.judge_extra_body,
        )
    except G.AuthFailure as e:
        raise G.GenError(
            "endpoint_auth_failed", "끝점이 인증을 거부했습니다(401/403)", "endpoint.key_present"
        ) from e
    except G.TransportFailure:
        return G.JudgeOutcome(
            G.JudgeResult(None, [], [], False, "c2.judge_incomplete"), [], 0, [], "transport"
        )
    # 인용 맞춤(판 2.3 → 판 2.5 공용): 어떤 인용을 원문 실제 글로 맞췄는지 장부에 snapped_from 으로 남김(정직하게 — 원 글과 맞춘 글)
    res = G.check_judge_snapped(
        run.structured,
        su.chunk.text,
        QJ_REASONS_V3,
        status=run.status,
        checklist_items=QJ_CHECKLIST_V4,
    )
    jo = G.JudgeOutcome(
        res, run.call_keys, run.n_calls, [s.descriptor() for s in skills], run.status
    )
    amb = run.structured.get("ambiguous") if isinstance(run.structured, dict) else None
    jo.ambiguous = amb if isinstance(amb, bool) else None  # type: ignore[attr-defined] — 기록만(D2-0464): verdict 에 영향 없음
    return jo


async def process_slot(env: RunEnv, su: SlotUnit) -> G.UnitOutcome:
    ukey = unit_key_fn(env, su)

    async def gen(attempt: int, fb: str | None) -> G.GenAttempt:
        return await gen_attempt(env, su, attempt, fb, ukey)

    state: dict[str, Any] = {}

    def c1(g: G.GenAttempt, text: str) -> G.C1Result:
        r = c1_of(env, su, g, text)
        state["attempt"] = state.get("attempt", -1) + 1
        state["info"] = getattr(r, "info", {})
        return r

    async def judge(text: str, c1res: G.C1Result) -> G.JudgeOutcome:
        final = final_text(su, text)
        att = state["attempt"]
        try:
            rt = await roundtrip(env, su, final, att, ukey)
        except G.TransportFailure:
            state["roundtrip"] = {
                "answer": None,
                "match": False,
                "call_keys": [],
                "transport": True,
            }
            return G.JudgeOutcome(
                G.JudgeResult(None, [], [], False, "c2.judge_incomplete"), [], 0, [], "transport"
            )
        state["roundtrip"] = {"answer": rt.answer, "match": rt.match, "call_keys": rt.call_keys}
        if not rt.match:  # 불일치면 판정 에이전트를 부르지 않음(비용 절약 — 생성 공통 §G6.2 ⑦)
            return G.JudgeOutcome(
                G.JudgeResult(None, [], [], False, "c2.roundtrip_mismatch"), [], 0, [], "ok"
            )
        jo = await judge_candidate(env, su, candidate_text(su, final), c1res, att, ukey)
        state["ambiguous"] = getattr(jo, "ambiguous", None)
        return jo

    out = await G.run_state_machine(
        su.id,
        source=su.chunk.text,
        gen=gen,
        c1=c1,
        judge=judge,
        unit_key=ukey,
        feedback=lambda res, g: feedback_of(res, g, su, env.ctx),
    )
    if out.c2 is not None:
        out.c2["roundtrip"] = state.get("roundtrip")
        if state.get("ambiguous") is not None:  # D2-0464 — 모호함은 기록만(옛 줄은 이 칸이 없음)
            out.c2["ambiguous"] = state["ambiguous"]
        if (
            env.paired
        ):  # 교차 판정 — 왕복·판정을 맡은 모델(같은 모델 판정이면 이 칸이 없음 = 옛 줄과 같음)
            out.c2["judge_model"] = env.judge_identity()
    out.extra = {
        "split": su.chunk.split,
        "stratum": su.stratum,
        "form": su.form,
        "template": su.slot.template,
        "ukey": out.attempts[-1]["unit_key"] if out.attempts else None,
        "final_attempt": state.get("attempt", 0),
        "bm25": (state.get("info") or {}).get("bm25"),
        "overlap": (state.get("info") or {}).get("overlap"),
    }
    return out


# ───────────────────────────── 묶음 단계(근접 중복) · 망침 표본 ─────────────────────────────


def dedup_pass(
    outcomes: Sequence[G.UnitOutcome], units: Mapping[str, SlotUnit]
) -> dict[str, dict[str, Any]]:
    """같은 실행 안 질문 근접 중복(qagen.md §5 `qg.dedup`) — 8-그램 자카드 ≥ 0.8. 같은 조각 안은 질문만, 다른 조각끼리는 질문 + 정답. 슬롯 id 순으로 먼저 온 쪽을 남기고
    나중 쪽을 `check_failed{c1, qg.dedup}` 로 내림(재시도하지 않음 — 다시 써도 같은 자리). 반환 = {탈락 슬롯 id: {of, jaccard}}."""
    kept: list[tuple[str, str, set[str], set[str], str]] = []
    dropped: dict[str, dict[str, Any]] = {}
    for o in sorted(outcomes, key=lambda x: x.unit_id):
        if o.status != "generated" or not o.text:
            continue
        su = units[o.unit_id]
        q = final_text(su, o.text)
        sq = K.shingles(q)
        sqa = K.shingles(q + " ⟂ " + su.expected_answer)
        hit = None
        for kid, kchunk, kq, kqa, kfact in kept:
            if kfact == su.fact_id:
                continue  # 같은 사실의 다른 꼴(역방향·참거짓·응용)은 일부러 같은 사실을 다시 말하므로 중복으로 보지 않음(D2-0464)
            a, b = (sq, kq) if kchunk == su.chunk.id else (sqa, kqa)
            j = K.jaccard(a, b)
            if j >= K.DEDUP_JACCARD:
                hit = (kid, round(j, 3))
                break
        if hit:
            dropped[o.unit_id] = {"of": hit[0], "jaccard": hit[1]}
            o.status, o.stage, o.reasons = "check_failed", "c1", ["qg.dedup"]
            o.text = None
            if o.attempts:
                o.attempts[-1]["c1"]["qg.dedup"] = "fail"
            o.extra["dedup"] = dropped[o.unit_id]
        else:
            kept.append((o.unit_id, su.chunk.id, sq, sqa, su.fact_id))
    return dropped


def probe_order(seed: int, ids: Iterable[str]) -> list[str]:
    return sorted(ids, key=lambda i: (G.sha_hex(f"probe:{seed}:{i}"), i))


def break_candidate(su: SlotUnit, final: str, terms: Iterable[str]) -> tuple[str, str] | None:
    """판정 망침 표본 — 질문(진술)의 사실 하나를 코드로 바꿈(숫자·경계어·극성: `FC.break_fact`), 바꿀 자리가 없으면 정답을 오답 보기로 바꿈. 바꿀 수 없으면 None."""
    br = FC.break_fact(final, terms)
    if br is not None:
        return candidate_text(su, br[0]), br[1]
    s = su.slot
    wrong = next((o["text"] for o in s.options if o["text"] != su.span), None)
    if wrong:
        return candidate_text(su, final).replace(
            f"정답 구절: {su.span}", f"정답 구절: {wrong}"
        ), "answer"
    return None


async def run_probes(
    env: RunEnv, units: Mapping[str, SlotUnit], outcomes: Sequence[G.UnitOutcome]
) -> dict[str, Any] | None:
    """판정 감도 — C2 를 통과한 문항 가운데 sha256 순 앞 judge_probes 개를 사실 하나 바꿔 같은 판정 에이전트(새 대화)로 다시 판정. 망친 글은 산출에 들어가지 않음."""
    k = env.p.judge_probes
    if k <= 0:
        return None
    ok = {o.unit_id: o for o in outcomes if o.status == "generated" and o.text}
    unbreakable = 0
    items: list[tuple[SlotUnit, str, str, G.UnitOutcome]] = []
    for uid in probe_order(env.p.seed, ok):
        if len(items) >= k:
            break
        o = ok[uid]
        su = units[uid]
        br = break_candidate(su, final_text(su, o.text or ""), env.ctx.boundary_terms)
        if br is None:
            unbreakable += 1
            continue
        items.append((su, br[0], br[1], o))

    async def one(it: tuple[SlotUnit, str, str, G.UnitOutcome]) -> bool:
        su, bad, _kind, o = it
        ukey = unit_key_fn(env, su)
        jo = await judge_candidate(
            env, su, bad, None, int(o.extra.get("final_attempt", 0)), ukey, cell="probe"
        )
        return jo.result.outcome != "pass"

    got = await asyncio.gather(*[one(i) for i in items]) if items else []
    n, caught = len(got), sum(1 for g in got if g)
    kinds = Counter(i[2] for i in items)
    return {
        "n": n,
        "caught": caught,
        "sensitivity": G.pct(caught, n),
        "unbreakable": unbreakable,
        "by_kind": dict(sorted(kinds.items())),
        "items": [
            {"unit_id": i[0].id, "kind": i[2], "caught": g} for i, g in zip(items, got, strict=True)
        ],
    }


# ───────────────────────────── 용도 cpt — 등록표에 꽂는 한 자리 ─────────────────────────────
# 지금 열린 용도는 cpt 하나다(공용 gencore 의 PURPOSES_OPEN). sft·rl·bench 는 확장 자리만 — README 「용도 확장 메모」 참고
# (bench 를 열려면 item_origin = generated 표지·사람 전수 검수 표지·문항 단위 차단목록 연결이 필요, D2-0446).


def spec_of(env: RunEnv) -> G.PurposeSpec:
    return G.purpose_spec(env.p.purpose)


def build_cpt_record(
    env: RunEnv,
    su: SlotUnit,
    o: G.UnitOutcome,
    *,
    served_model: str,
    engine: G.Engine,
    flags: list[str],
    tool_version: str,
) -> dict[str, Any]:
    """채택된 문항 자리 하나 → 문항 레코드(synthetic_jsonl, is_a training_jsonl — qagen.md §3). 대화 틀(채팅 템플릿)이 아니라 질문·정답 구조 칸이고, CPT 글 렌더는 mix 몫."""
    p = env.p
    assert p.model is not None and o.text is not None
    att = o.attempts[-1]
    spec = spec_of(env)
    s = su.slot
    final = final_text(su, o.text)
    sampling = p.sampling[p.model.name].model_dump() if p.sampling else None
    rt = (o.c2 or {}).get("roundtrip") or {}
    gen: dict[str, Any] = {
        "purpose": p.purpose,
        "unit_id": su.chunk.id,
        "slot_id": su.id,
        "unit_key": att["unit_key"],
        "source_doc_id": su.chunk.doc_id,
        "chunk_sha256": su.chunk.sha256,
        "form": s.form,
        "slot_rule": s.kind,
        "template": s.template,
        "fact_id": su.fact_id,
        "bundle": {"index": s.bundle, "size": s.bundle_size},
        "use": "pilot_only" if p.scope == "pilot" else "train",
        "attempt": att["attempt"],
        "answer": {
            "span": su.span,
            "start": s.start,
            "end": s.end,
            "sentence": su.sentence,
            "sentence_start": s.sent_start,
            "sentence_end": s.sent_end,
        },
        "generator": {
            "name": p.model.name,
            "family": p.model.family,
            "repo": p.model.repo,
            "revision": p.model.revision,
            "revision_verified": False,
            "served_model": served_model,
        },
        "engine": {"name": engine.name, "version": engine.version},
        "harness": {"kind": p.harness, "version": harness_version(p.harness)},
        "skills": [env.skill(n).descriptor() for n in spec.gen_skills(su.stratum, s.form)],
        "tools": [t.descriptor() for t in gen_tools(env, su)] if p.harness == "agent" else [],
        "prompt": {"id": PROMPT_GEN_ID, "sha256": G.sha_hex(prompt_template(PROMPT_GEN_ID))},
        "sampling": sampling,
        "checks": {k: v for k, v in att["c1"].items() if v in ("pass", "skip")},
        "roundtrip": {"answer": rt.get("answer"), "match": rt.get("match")},
        "judge": {
            "verdict": (o.c2 or {}).get("verdict"),
            "reasons": (o.c2 or {}).get("reasons", []),
            "quotes_ok": (o.c2 or {}).get("quotes_ok"),
            "calls": o.judge_calls,
            "ambiguous": (o.c2 or {}).get("ambiguous"),
        },
        "bm25": o.extra.get("bm25") or {"rank": None, "k": p.bm25_k},
        "cleanup": att["cleanup"],
        "flags": flags,
        "eval_refs": [],
    }
    if s.options:
        gen["options"] = [dict(x) for x in s.options]
    if s.extra.get("ambiguous_value"):
        gen["ambiguous_value"] = (
            True  # 같은 문장에 같은 꼴의 값이 나란히 있음(D2-0464 — 거르지 않고 기록만)
        )
    if s.extra.get("anchor"):
        gen["anchor"] = dict(s.extra["anchor"])  # 역방향(할 일) — 정방향 정답 구간(핵심어)
    if su.app:
        gen["application"] = dict(
            su.app
        )  # 응용(판 3.2) — 규칙의 기준·코드가 정한 상황 값·예/아니오 라벨
    elif su.ident:
        gen["application"] = dict(
            su.ident
        )  # 식별형 응용(판 3.3) — 묻는 것(주체|조치)·규칙의 조건절·조치
    if s.form == "truefalse":
        gen["truth"] = bool(s.truth)
        if s.truth is False:
            gen["swap"] = {"from": su.span, "to": s.swap_to}
    return {
        "id": f"{s.form}:{su.chunk.doc_id}:{su.chunk.id}@{s.start}-{s.end}",
        "task_name": f"qagen.{s.form}",
        "messages": [
            {"role": "user", "content": user_content(su, final)},
            {"role": "assistant", "content": assistant_content(su)},
        ],
        "meta": {
            "source": su.chunk.source,
            "source_doc_id": su.chunk.doc_id,
            "unit_key": su.id,
            "group_id": f"doc:{su.chunk.doc_id}",
            "split": "train",
            "rule_version": RULE_VERSION,
            "qa": {"question": final, "answer": assistant_content(su)},
            "gen": gen,
        },
    }


G.register_purpose(
    G.PurposeSpec(
        name="cpt",
        gen_skills=gen_skill_names,
        judge_skills=judge_skill_names,
        c1_checks=C1_IDS,
        judge_rubric="qj-base",
        record_builder=build_cpt_record,
        output_type="synthetic_jsonl",
        exact_answer=True,
        dialogue=False,
        human_audit=True,
    )
)
