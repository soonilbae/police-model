# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·FC·G·K)
"""문답 공용 타입·작은 도우미 — 요청 쪽(`qgreq`)과 검사 쪽(`qgchk`)이 함께 쓰되 서로 import 하지 않도록 따로 둔 자리(엔진 설계 §E5.1 GE47): 조각·문항 자리·검사 값 묶음·질문 글 짓기(`final_text`·`candidate_text`)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import heldmap as HM
from . import qakit as K
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import selection as SEL
from .params import QagenParams

TOOL = "qagen"


RULE_VERSION = "qagen-1"


LEGAL_STRATA = ("law", "admrule")


STRATA_ALL = ("law", "admrule", "precedent", "manual", "textbook", "kci")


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


def form_axes(stratum: str, form: str | None) -> dict[str, str]:
    """묶음 compose 틀의 `{축}` 값 — 갈래와 꼴(`form_dash` = 꼴 이름의 밑줄을 줄표로 — skill 폴더 이름 꼴). 꼴이 없으면 빈 값(그 skill 은 건너뜀)."""
    return {
        "stratum": stratum,
        "form": form or "",
        "form_dash": form.replace("_", "-") if form else "",
    }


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


_ARTICLE_TITLE = re.compile(r"^제\s?\d+\s?조")


def topic_name_usable(name: str, answer: str | None = None) -> bool:
    """머리글이 **질문에 밝히게 할 주제 이름**으로 쓸 만한가(판 3.4, D2-0469 ③) — 조항 제목(「제39조(응급구조사의 준수 사항)」)·숫자로 시작하는 머리글(「182경찰민원콜센터 운영규칙」·「3 친족 성폭력의
    특성」 — 질문이 이름 속 숫자를 새 값으로 셈)·정답 구절과 겹치는 이름(정답이 이름 속 낱말이면 이름을 부르는 것이 정답 노출)은 안내하지 않음."""
    if _ARTICLE_TITLE.match(name) or name[:1].isdigit():
        return False
    return not (answer and K.answer_in_question(answer, name))


def topic_names(c: Chunk, pos: int, answer: str | None = None, *, raw: bool = False) -> list[str]:
    """`pos`(조각 안 위치 — 정답 문장 시작) 앞에서 가장 가까운 머리글(없으면 앞 조각의 마지막 머리글) + 문서 제목 + 파일 이름 제목. 중복·빈 글·`TOPIC_NAME_MAX` 자 넘는 글은 뺌.
    판 3.4: `topic_name_usable` 에 걸리는 이름(조항 제목·숫자 머리글·`answer` 와 겹침)도 뺌 — 조항 제목이 유일한 이름이면 빈 목록(안내 없이 법령 이름 검사로만). `raw` 는 거르지 않은 이름 전부(질문 속 이름 가리기용)."""
    sec = None
    for p0, t in c.heads:
        if p0 < pos:
            sec = t
    names: list[str] = []
    for n in (sec or c.lead_head, c.doc_title, c.doc_stem):
        if not n or n in names:
            continue
        if raw or (len(n) <= TOPIC_NAME_MAX and topic_name_usable(n, answer)):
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
    def text(self) -> str:
        """엔진 흐름이 보는 원문 글 — 이 문항 자리가 나온 조각의 글."""
        return self.chunk.text

    @property
    def sha256(self) -> str:
        return self.chunk.sha256

    @property
    def expected(self) -> str:
        """엔진 `verify` 칸이 풀이 답과 대조할 코드 정답."""
        return self.expected_answer

    @property
    def verify_args(self) -> dict[str, Any]:
        """검증기(`qa-roundtrip-1`)의 매개값 — 꼴과 객관식 보기."""
        return {"form": self.slot.form, "options": self.slot.options}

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
        return self.span


@dataclass
class ChunkPlan:
    chunk: Chunk
    skip: str | None = None
    slots: list[SlotUnit] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    #: 보존 판정(heldmap.HELD_KINDS — doc·item·unsure), skip = held_out 일 때만(D2-0497 ②)
    held: str | None = None
    held_keys: tuple[str, ...] = ()  # held = item 일 때 걸친 보존 조항 열쇠


#: 부칙 조각 표지 — 조각 레코드 `metadata.doc_kind`(ingest 어댑터가 문서 종류로 붙이고 chunk 가 옮긴 결정적 표지, 본문 글자 추측 아님). sftgen `sgtypes.ADDENDA_DOC_KINDS` 와 같은 값(복사 — 도구끼리 import 하지 않음)
ADDENDA_DOC_KINDS = ("law_addenda", "admrul_addenda")


def is_addenda(row: Mapping[str, Any]) -> bool:
    """법령·행정규칙 부칙 조각인가 — 조각 레코드 `metadata.doc_kind` 가 `law_addenda`·`admrul_addenda`."""
    return (row.get("metadata") or {}).get("doc_kind") in ADDENDA_DOC_KINDS


def forms_of(p: QagenParams, stratum: str | None) -> list[str]:
    if stratum is None:
        return []
    return list(p.forms.get(stratum) or [])


def plan_slots(
    p: QagenParams,
    chunks: Sequence[Chunk],
    held: Any,
    covered: Mapping[str, Sequence[str]],
    pool: K.DocPool,
) -> dict[str, ChunkPlan]:
    """조각마다 생성 전 제외(held_out·short·generated_input·out_of_scope·ministry·src_field·addenda)와 문항 자리 배정을 한 번에 — 모델과 무관한 결정적 함수(postcheck 가 같은 함수로 다시 셈).

    `held` = 엔진 보존 자리(gc-10 `HeldUnits`)·`heldmap.HeldView`(조 단위 판정에 앞 조각을 거슬러 보려면 **입력 조각 전체**로 지은 것을 넘길 것) 또는
    옛 문서 id 집합(전부 문서째) — 보존 판정은 heldmap(D2-0497 ②)."""
    hv = HM.held_view(held, chunks)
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
        elif hv.verdict(c)[0] is not None:
            pl.skip = "held_out"
            pl.held, hkeys = hv.verdict(c)
            pl.held_keys = tuple(sorted(hkeys))
        elif c.stratum is None or not forms:
            pl.skip = "out_of_scope"
        elif (gate := SEL.gate_reason(p, c.row, c.stratum)) is not None:
            pl.skip = gate  # 소관(ministry)·원천 필드(src_field) 거름(엔진 gc-11 — 기본 꺼짐). 몫과 무관해 시범·전체가 같음
        elif p.exclude_addenda and is_addenda(c.row):
            pl.skip = "addenda"  # 판 3.6 이후(D2-0496) — 부칙은 기록 성격이라 문답 사실이 못 됨. 기존 이유들 뒤에 둬 옛 skip 이름은 그대로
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


def _balance_is_global(p: QagenParams) -> bool:
    """참거짓 균형(`balance_truth`)이 실행 전체에 걸친 결정이라 몫 밖 조각까지 계획해야 하나 — 참거짓 꼴이 허용된 갈래가 있을 때만."""
    return any("truefalse" in (forms or ()) for forms in p.forms.values())


def run_chunks(
    p: QagenParams, all_chunks: Sequence[Chunk]
) -> tuple[list[Chunk], list[Chunk], SEL.Selection]:
    """이 run 의 조각 — 해시 몫·원천별 부분 몫(엔진 gc-11 `selection.take_rows`) → 표본 실행 `limit`. 반환 = (taken = 장부에 줄을 남길 조각, plan_over = 자리 계획을 지을 조각, 몫 계수).

    시범 몫 자리 = 전체 run 의 같은 자리여야 하므로 실행 전체에 걸친 결정(참거짓 균형)은 몫으로 거르기 **전** 조각 전부로 지은 뒤 몫 안 조각만 남긴다(`plan_over` = 입력 전부).
    몫도 `limit` 도 없으면 옛 동작 그대로(taken = plan_over = 입력 전부). `limit`(표본 실행)이면 옛 동작대로 뽑힌 조각 안에서만 계획한다."""
    scoped, sel = SEL.take_rows(p, all_chunks, lambda c: c.stratum, lambda c: c.row)
    taken = take_spread(scoped, p.limit, lambda c: c.stratum) if p.limit is not None else scoped
    wide = p.limit is None and len(scoped) < len(all_chunks) and _balance_is_global(p)
    return taken, (list(all_chunks) if wide else taken), sel


def plan_run(
    p: QagenParams,
    all_chunks: Sequence[Chunk],
    held: Any,
    covered_of: Callable[[Sequence[Chunk]], Mapping[str, Sequence[str]]],
    pool: K.DocPool,
    plan_fn: Callable[..., dict[str, ChunkPlan]] | None = None,
) -> tuple[list[Chunk], dict[str, ChunkPlan], SEL.Selection]:
    """`run_chunks` 로 범위를 정하고 자리 계획을 지어 taken 조각의 계획만 돌려줌(생성 `_prepare` 와 postcheck 가 같은 함수로). `covered_of(조각 목록)` 은 그 조각 문서의 덮음 표(derive 입력).
    소관·원천 필드 거름에 걸린 조각 수는 몫 안 조각에서만 셈(`sel.gated`)."""
    taken, plan_over, sel = run_chunks(p, all_chunks)
    plans = (plan_fn or plan_slots)(p, plan_over, held, covered_of(plan_over), pool)
    if len(plan_over) != len(taken):
        keep = {c.id for c in taken}
        plans = {k: v for k, v in plans.items() if k in keep}
    for pl in plans.values():
        if pl.skip in (SEL.SKIP_MINISTRY, SEL.SKIP_SRC_FIELD):
            sel.gated[pl.skip] += 1
    return taken, plans, sel


def plan_slots_plugin(
    ctx: Any,
    chunks: Sequence[Chunk],
    held: Any,
    covered: Mapping[str, Sequence[str]],
    pool: K.DocPool,
) -> dict[str, ChunkPlan]:
    """`units` 플러그인 `qg.units` — 첫 인자는 엔진 꼴 `PluginCtx`(`for_build`: 파라미터만 있는 맥락, 엔진 설계 §E5.1 〔판 3〕). 순수 함수는 `plan_slots`(postcheck·시험이 파라미터로 직접 부름)."""
    return plan_slots(ctx.params, chunks, held, covered, pool)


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
    else:
        lines.append(f"정답 구절: {su.span}")
    if s.form == "application":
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


def _without_titles(su: SlotUnit, text: str) -> str:
    """법령 이름(질문에 꼭 넣어야 하는 것)을 걷은 글 — 이름에 든 낱말(「경찰관 직무집행법」 속 「경찰관」)이 정답 노출로 잡히지 않게."""
    out = text
    for n in sorted(_titled(su, None), key=len, reverse=True):  # type: ignore[arg-type]
        out = out.replace(n, " ")
    return out


def _titled(su: SlotUnit, ctx: CheckCtx) -> tuple[str, ...]:
    c = su.chunk
    return tuple(n for n in (c.title, *c.abbrs) if n)
