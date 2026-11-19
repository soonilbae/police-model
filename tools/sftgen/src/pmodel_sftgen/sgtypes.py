# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(C·FC)
"""조각·자리 타입과 자리 계획(units·span·assign 플러그인의 몸 — docs/tools/sftgen.md §5·§6·§7·§10).

**장부 두 층**(계약 §13.2 — qagen 과 같은 꼴): 입력 조각마다 조각 줄(`kind = unit`), 조각 안 (꼴, 핵심 구간)마다 자리 줄(`kind = slot`, id = `<조각 id>@<꼴>@<시작>-<끝>`).
생성 전 제외는 조각 줄에만(닫힌 목록 `held_out · short · out_of_scope · no_slot · table_heavy · ministry · src_field · addenda`). **재배정 없음** — 배정된 꼴의 핵심을 못 찾으면 그 꼴 자리를 짓지 않는다(X14).

자리 고르기(결정적 — T4): 조각마다 허용 꼴의 핵심 후보를 모두 찾고, 후보마다 순위 sha256(`slot:<seed>:<자리 id>`)으로 꼴을 돌아가며(설명형은 맨 뒤) `max_items_per_chunk` 까지.
그 뒤 실행 전체에서 설명형 자리가 `explanatory_max_share` 를 넘지 않도록 순위가 뒤인 설명형 자리부터 뺀다(계획에서 지킴 — 최종 집행은 mix, D2-0487 ③).
해시 몫(`part`·`subsets` — 엔진 gc-11 `selection`)은 **입력 전부로 계획(설명형 몫 상한 포함)을 지은 뒤** 몫 안 조각만 남긴다(시범 자리 = 전체 run 의 같은 자리 — D2-0498 ②).
표본 실행(`limit`)은 **계획 자리** 가운데 나눔 표지 opt 쪽(첫 보기는 사람이 읽는 쪽 — GE140)에서 (층, 꼴)로 돌아가며 앞 N 자리(계약 §10).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import core as C
from . import formfit as FF
from . import heldmap as HM
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import selection as SEL
from ._vendor.pmodel_gen.canon import sha_hex
from .params import OPEN_SLOT_OF, REGULATION_STRATA, SHARE_TAG_OF, SftgenParams

TOOL = "sftgen"
RULE_VERSION = "sg-1"
#: 마크다운 표 줄이 글자의 이 몫을 넘는 조각은 생성 전 `skipped(table_heavy)` — 다르게쓰기 규칙과 같은 뜻·같은 값(표는 근거 인용·서술 거리가 적음)
TABLE_HEAVY_SHARE = 0.5
#: 질문자 축(층별 허용 — 플러그인 규칙, 사람 값 아님 · 계약 §5.1). 시민은 법령·행정규칙 층만
ASKERS_REGULATION = ("officer", "learner", "citizen")
ASKERS_OTHER = ("officer", "learner")
SKIP_REASONS = (
    "held_out",
    "short",
    "out_of_scope",
    "no_slot",
    "table_heavy",
    "ministry",
    "src_field",
    "addenda",
)
#: 부칙 조각 표지 — 조각 레코드 `metadata.doc_kind`(ingest 어댑터가 문서에 붙이고 chunk 가 그대로 옮김, tools/chunk core.CARRY). 본문 글자를 추측하지 않음(D2-0493 ②)
ADDENDA_DOC_KINDS = ("law_addenda", "admrul_addenda")
FAMILY_OF = {"law": "regulation", "admrule": "regulation"}


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    source: str
    stratum: str | None
    doc_id: str
    n: int
    sha256: str
    split: str | None
    row: Mapping[str, Any] = field(repr=False, hash=False, compare=False)
    law_name: str | None = (
        None  # 법령 층 metadata.src.법령명_한글 · 행정규칙 층 metadata.src.행정규칙명(GE108 — 제목 줄을 파싱하지 않음)
    )

    @property
    def regulation(self) -> bool:
        return self.stratum in REGULATION_STRATA

    @property
    def chunk_key(self) -> str:
        """조각 id 의 `#` 뒤(「k<rule_digest>-<n>」) — 레코드 id 재료."""
        return self.id.split("#", 1)[1] if "#" in self.id else str(self.n)


def stratum_of(row: Mapping[str, Any], strata: Mapping[str, Sequence[str]] | None) -> str | None:
    """층 — 조각의 파일럿 층 표지가 먼저(조각 표본이 적어 둔 원천 필드), 없으면 `strata` 표의 원천 키로."""
    pilot = (row.get("metadata") or {}).get("chunk", {}).get("pilot")
    if pilot and pilot.get("stratum"):
        return str(pilot["stratum"])
    for name, sources in (strata or {}).items():
        if row.get("source") in sources:
            return name
    return None


def law_name_of(row: Mapping[str, Any], stratum: str | None) -> str | None:
    src = (row.get("metadata") or {}).get("src") or {}
    if stratum == "law":
        v = src.get("법령명_한글")
    elif stratum == "admrule":
        v = src.get("행정규칙명")
    else:
        return None
    return str(v).strip() if isinstance(v, str) and v.strip() else None


#: 소관 거름 재료(계약 §5.3 · GE107) — 엔진 gc-11 공통(`selection.ministries_of`)으로 옮김(같은 규칙: 법령 `metadata.src.소관부처` · 행정규칙 `metadata.src.소관부처명`, 쉼표로 나눈 값, 그 밖 층은 None)
ministries_of = SEL.ministries_of


def make_chunk(row: Mapping[str, Any], strata: Mapping[str, Sequence[str]] | None) -> Chunk:
    c = row["metadata"]["chunk"]
    st = stratum_of(row, strata)
    return Chunk(
        str(row["id"]),
        str(row["text"]),
        str(row["source"]),
        st,
        str(c["doc_id"]),
        int(c["n"]),
        str(c["sha256"]),
        (c.get("pilot") or {}).get("split"),
        row,
        law_name_of(row, st),
    )


@dataclass(frozen=True)
class SlotUnit:
    """문항 자리 하나 — 엔진 흐름 단위(`id`·`text`·`sha256`·`assignment`). 꼴·핵심은 코드가 정함."""

    id: str
    chunk: Chunk
    form: str
    core: C.Core
    asker: str
    rank: str  # 고르기 순위 sha256(설명형 몫 상한·표본 고르기에 씀)

    @property
    def text(self) -> str:
        return self.chunk.text

    @property
    def sha256(self) -> str:
        return self.chunk.sha256

    @property
    def stratum(self) -> str:
        return self.chunk.stratum or ""

    @property
    def axes(self) -> dict[str, str]:
        return {
            "form": self.form,
            "form_dash": self.form.replace("_", "-"),
            "stratum": self.stratum,
            "asker": self.asker,
        }

    @property
    def assignment(self) -> str:
        a = self.axes
        return "/".join(f"{k}={a[k]}" for k in sorted(a))

    @property
    def skip_reason(self) -> str | None:
        return None

    @property
    def record_id(self) -> str:
        """레코드 id(계약 §4.1 — 순번 없음, 파생)."""
        return f"sftgen.{self.form}:{self.chunk.doc_id}:{self.chunk_key}@{self.core.start}-{self.core.end}"

    @property
    def chunk_key(self) -> str:
        return self.chunk.chunk_key

    @property
    def family(self) -> str:
        return FAMILY_OF.get(self.stratum, "knowledge")

    @property
    def share_tags(self) -> list[str]:
        return list(SHARE_TAG_OF.get(self.stratum, []))

    @property
    def unit_key_article(self) -> str | None:
        """meta.unit_key — 법령·행정규칙 층은 핵심 구간이 든 조 열쇠(`article-1` 문법 — 「제N조」·「제N조의M」), 그 밖은 None."""
        if not self.chunk.regulation:
            return None
        return C.article_at(self.chunk.text, self.core.start)


@dataclass
class ChunkPlan:
    chunk: Chunk
    skip: str | None
    slots: list[SlotUnit]
    stats: dict[str, Any] = field(default_factory=dict)
    held: str | None = (
        None  # 보존 판정(heldmap.HELD_KINDS — doc·item·unsure), skip = held_out 일 때만
    )
    held_keys: tuple[str, ...] = ()  # held = item 일 때 걸친 보존 조항 열쇠


def slot_id(chunk_id: str, form: str, core: C.Core) -> str:
    return f"{chunk_id}@{form}@{core.start}-{core.end}"


def asker_of(stratum: str, sid: str, seed: int) -> str:
    """질문자 축 — 층별 허용 표에서 sha256 순환(결정적)."""
    allowed = ASKERS_REGULATION if stratum in REGULATION_STRATA else ASKERS_OTHER
    return allowed[int(sha_hex(f"asker:{seed}:{sid}"), 16) % len(allowed)]


def rank_of(sid: str, seed: int) -> str:
    return sha_hex(f"slot:{seed}:{sid}")


def is_addenda(row: Mapping[str, Any]) -> bool:
    """법령·행정규칙 부칙 조각인가 — 조각 레코드 `metadata.doc_kind` 가 `law_addenda`·`admrul_addenda`(결정적 표지, 본문 글자 추측 아님)."""
    return (row.get("metadata") or {}).get("doc_kind") in ADDENDA_DOC_KINDS


def forms_of(p: SftgenParams, stratum: str | None) -> list[str]:
    if stratum is None:
        return []
    return list(p.forms.get(stratum) or [])


def _chunk_skip(p: SftgenParams, ch: Chunk, hv: HM.HeldView) -> str | None:
    if hv.verdict(ch)[0] is not None:
        return "held_out"
    if not forms_of(p, ch.stratum) or ch.stratum not in OPEN_SLOT_OF:
        return "out_of_scope"
    if SEL.ministry_out(ch.row, ch.stratum, p.police_ministries):
        return "ministry"
    if SEL.src_field_out(
        ch.row, ch.stratum, p.src_filters
    ):  # 원천 필드 거름(엔진 gc-11 — 기본 꺼짐)
        return "src_field"
    if p.exclude_addenda and is_addenda(ch.row):
        return "addenda"
    if len(ch.text) < p.min_chars:
        return "short"
    if FC.table_share(ch.text) > TABLE_HEAVY_SHARE:
        return "table_heavy"
    return None


SpanFn = Callable[[Chunk, str], Sequence[C.Core]]


def default_span(p: SftgenParams) -> SpanFn:
    terms = tuple(p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS)
    return lambda ch, form: C.find_cores(
        form, ch.text, law_name=ch.law_name, regulation=ch.regulation, terms=terms
    )


def chunk_slots(
    p: SftgenParams,
    ch: Chunk,
    span: SpanFn | None = None,
    unfit_out: Counter[str] | None = None,
    edges: FF.Edges | None = None,
) -> list[SlotUnit]:
    """한 조각의 자리 — 허용 꼴마다 핵심 후보를 찾고(span 플러그인), 꼴에 맞지 않거나 잘린 조각에 기댄 후보를 거른 뒤(`formfit.unfit` — 묶음 1.2),
    순위로 꼴을 돌아가며 조각당 상한까지(설명형은 다른 꼴 뒤). 거른 후보는 `unfit_out[<꼴>:<이유>]` 로 셈."""
    span = span or default_span(p)
    by_form: dict[str, list[SlotUnit]] = {}
    for form in forms_of(p, ch.stratum):
        seen: set[tuple[int, int]] = set()
        cands = []
        for core in span(ch, form):
            if (core.start, core.end) in seen:
                continue
            seen.add((core.start, core.end))
            why = FF.unfit(ch.text, ch.row, form, core, edges)
            if why is not None:
                if unfit_out is not None:
                    unfit_out[f"{form}:{why}"] += 1
                continue
            sid = slot_id(ch.id, form, core)
            cands.append(
                SlotUnit(
                    sid,
                    ch,
                    form,
                    core,
                    asker_of(ch.stratum or "", sid, p.seed),
                    rank_of(sid, p.seed),
                )
            )
        if cands:
            by_form[form] = sorted(cands, key=lambda s: (s.rank, s.id))
    order = sorted(
        (f for f in by_form if f != "explanatory"), key=lambda f: (by_form[f][0].rank, f)
    )
    if "explanatory" in by_form:
        order.append("explanatory")
    picked: list[SlotUnit] = []
    depth = 0
    while len(picked) < p.max_items_per_chunk and any(depth < len(by_form[f]) for f in order):
        for f in order:
            if depth < len(by_form[f]) and len(picked) < p.max_items_per_chunk:
                picked.append(by_form[f][depth])
        depth += 1
    return sorted(picked, key=lambda s: s.id)


def explanatory_allowed(n_other: int, share: float) -> int:
    """설명형 몫 상한 안에서 둘 수 있는 설명형 자리 수 — e / (e + n_other) ≤ share 를 만족하는 가장 큰 e."""
    if share >= 1:
        return 10**9
    if share <= 0:
        return 0
    e = int(share * n_other / (1 - share))
    while (e + 1) / (e + 1 + n_other) <= share + 1e-12:
        e += 1
    while e > 0 and e / (e + n_other) > share + 1e-12:
        e -= 1
    return e


def _interleave(groups: Mapping[str, Sequence[int]]) -> list[int]:
    """묶음(이름순)마다 돌아가며 하나씩 — 각 묶음 안 순서는 그대로."""
    out: list[int] = []
    rank = 0
    while any(rank < len(v) for v in groups.values()):
        for k in sorted(groups):
            if rank < len(groups[k]):
                out.append(groups[k][rank])
        rank += 1
    return out


def take_spread[T_](
    items: Sequence[T_],
    limit: int,
    stratum: Callable[[T_], str],
    form: Callable[[T_], str],
    *,
    cap: Callable[[T_], bool] | None = None,
    cap_n: int | None = None,
) -> list[T_]:
    """표본 실행: 층(이름순)마다 돌아가며 하나씩, 층 안에서는 꼴(이름순)을 돌아가며 — 앞 N 개가 한 층·한 꼴에 몰리지 않게. 입력 순서(id 순)를 유지해 돌려줌.
    `cap`(예: 설명형인가)이 참인 항목은 `cap_n` 개까지만(표본도 설명형 몫 상한 안 — 계약 §10·§2.4)."""
    by_st: dict[str, dict[str, list[int]]] = {}
    for i, it in enumerate(items):
        by_st.setdefault(stratum(it), {}).setdefault(form(it), []).append(i)
    seqs = {st: _interleave(forms) for st, forms in by_st.items()}
    picked: list[int] = []
    capped = 0
    for i in _interleave(seqs):
        if len(picked) >= limit:
            break
        if cap is not None and cap_n is not None and cap(items[i]):
            if capped >= cap_n:
                continue
            capped += 1
        picked.append(i)
    return [items[i] for i in sorted(picked)]


@dataclass
class Plan:
    """자리 계획 — 조각마다 계획(조각 줄 재료)·흐름 단위(자리)·표본이면 고른 조각 id."""

    plans: dict[str, ChunkPlan]
    units: list[SlotUnit]
    taken_chunk_ids: list[str]  # 조각 줄을 지을 조각(표본이면 고른 자리가 있는 조각만)
    planned: list[SlotUnit]  # 표본 고르기 전 계획 자리 전부(sg.assign_matches_plan 재료)
    selection: Any = None  # 해시 몫 고르기 계수(엔진 gc-11 `selection.Selection`)


def plan_slots(
    p: SftgenParams, chunks: Sequence[Chunk], held: Any, span: SpanFn | None = None
) -> Plan:
    """`held` = 엔진 보존 자리(gc-10 `HeldUnits`) 또는 옛 문서 id 집합(전부 문서째) — 보존 판정은 heldmap(D2-0494)."""
    hv = HM.held_view(held, chunks)
    plans: dict[str, ChunkPlan] = {}
    edges = FF.edges_of(
        [c.row for c in chunks], [c.text for c in chunks]
    )  # 잘린 조각 판정의 이웃 끝자락(묶음 1.2)
    for ch, eg in zip(chunks, edges, strict=True):
        why = _chunk_skip(p, ch, hv)
        if why is not None:
            hk, hkeys = hv.verdict(ch) if why == "held_out" else (None, frozenset())
            plans[ch.id] = ChunkPlan(ch, why, [], held=hk, held_keys=tuple(sorted(hkeys)))
            continue
        uf: Counter[str] = Counter()
        plans[ch.id] = ChunkPlan(ch, None, chunk_slots(p, ch, span, uf, eg))
        if uf:
            plans[ch.id].stats["unfit"] = dict(uf)
    # 설명형 몫 상한(계획에서 지킴)
    all_slots = [s for pl in plans.values() for s in pl.slots]
    expl = sorted((s for s in all_slots if s.form == "explanatory"), key=lambda s: (s.rank, s.id))
    keep_n = explanatory_allowed(len(all_slots) - len(expl), p.explanatory_max_share)
    drop = {s.id for s in expl[keep_n:]}
    for pl in plans.values():
        if drop:
            pl.stats["explanatory_cut"] = sum(1 for s in pl.slots if s.id in drop)
            pl.slots = [s for s in pl.slots if s.id not in drop]
        if pl.skip is None and not pl.slots:
            pl.skip = "no_slot"
    # 해시 몫(엔진 gc-11) — 입력 전부로 지은 계획을 몫 안 조각으로 줄임(몫 밖 조각은 장부에 줄이 없음)
    scoped, sel = SEL.take_rows(p, chunks, lambda c: c.stratum, lambda c: c.row)
    if len(scoped) != len(chunks):
        keep_ids = {c.id for c in scoped}
        plans = {k: v for k, v in plans.items() if k in keep_ids}
    for pl in plans.values():
        if pl.skip in (SEL.SKIP_MINISTRY, SEL.SKIP_SRC_FIELD):
            sel.gated[pl.skip] += 1
    planned = sorted((s for pl in plans.values() for s in pl.slots), key=lambda s: s.id)
    if p.limit is None:
        return Plan(plans, planned, [c.id for c in scoped], planned, sel)
    pool = [s for s in planned if s.chunk.split in (None, "opt")]  # 첫 보기는 opt 쪽에서만(GE140)
    taken = take_spread(
        pool,
        p.limit,
        lambda s: s.stratum,
        lambda s: s.form,
        cap=lambda s: s.form == "explanatory",
        cap_n=int(p.explanatory_max_share * p.limit + 1e-9),
    )
    keep = {s.id for s in taken}
    ids = sorted({s.chunk.id for s in taken})
    for cid in ids:
        plans[cid].slots = [s for s in plans[cid].slots if s.id in keep]
    return Plan(plans, sorted(taken, key=lambda s: s.id), ids, planned, sel)


def chunk_status(slots: Sequence[tuple[str, str | None]]) -> tuple[str, str | None]:
    """조각 줄의 상태 — 자리 하나라도 채택이면 generated, 아니면 가장 늦은 탈락(gen_failed > c2 > c1)."""
    sts = [s for s, _ in slots]
    if "generated" in sts:
        return "generated", None
    if "gen_failed" in sts:
        return "gen_failed", None
    stages = {st for s, st in slots if s == "check_failed"}
    return "check_failed", ("c2" if "c2" in stages else "c1")


def heading_path(ch: Chunk, pos: int) -> list[str]:
    """pos 앞 마크다운 머리 경로(깊이 순) — 질문·응답이 대상 이름을 밝히는 재료."""
    path: dict[int, str] = {}
    for s, _e, d, title in C.headings(ch.text):
        if s > pos:
            break
        path = {k: v for k, v in path.items() if k < d}
        path[d] = title
    return [path[k] for k in sorted(path)]


def law_names_table(rows: Iterable[Mapping[str, Any]]) -> set[str]:
    """법령 정식 이름 표 — 입력 조각의 원천 필드 이름(응답의 법령 이름 대조 재료)."""
    out: set[str] = set()
    for r in rows:
        for st in ("law", "admrule"):
            n = law_name_of(r, st)
            if n:
                out.add(n)
    return out
