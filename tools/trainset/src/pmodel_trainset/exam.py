# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(B·BL·CD·CF·D·NH·X) · 한글 문장부호
"""`exam` 의 몸 — 참 문장 → 변형 → 주제 묶음 → 문항 짓기(문항 단위 단서 거부) → 경계(네 출처 B1·B2·B3·B5 · 문항 글 B3·B4·B7) → 검수 관문 →
부정 표지 균형 → 양 상한 → `exam_sft_jsonl` 레코드 · 장부 · measures(docs/tools/trainset.md §22.4~§22.11).

순수 함수 `build(...)` — 같은 입력(학습 뷰 문서·법령 문서·원 정제 제외 표·잘린 자리·경계 재료·관문 상태·파라미터)이면 같은 결과.
사후 검사 `trainset.exam_rederive` 가 그대로 다시 부른다. 검수 시트(`sheet --frame exam_item`)는 관문 앞 문항(`pre_gate`)에서 뽑는다 —
관문이 문항을 바꾸지 않고 빼기만 하므로 시트 문항 = 채택 뒤 산출 문항(같은 id·같은 바이트).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import combinations, product
from typing import Any

from . import boundary as B
from . import build as BL
from . import cptdocs as CD
from . import cptforms as CF
from . import doctasks as D
from . import examrules as X
from . import nearhash as NH

#: 판례 원천의 범위(원천 칸 `src.사건종류명`) — §22.3
PREC_KINDS = ("형사", "일반행정")
SOURCES = {"law": "norm", "precedent": "case"}
#: 짝 후보 창 — 앞 문장(닻) 뒤 해시 순으로 남은 문장 가운데 이만큼만 봄(조합 수 상한 — 결정적)
WINDOW = 24
FALSE_TRY = 8
#: ★ EX1c 판례는 짝 후보 창·거짓 후보를 넓게(죄명·끝맺음 조건으로 맞는 짝이 드묾 — 판례 건조 실행 문항 335 → 397)
WINDOW_CASE = 48
FALSE_TRY_CASE = 16
TRUE_TRY = 10
#: 긍정 발문의 짝 후보 창(★ EX1b — 거짓 셋이 서로 다른 꼴이어야 해서 더 넓게 봄)
POS_WINDOW = 48
#: 긍정 발문에서 문장 셋마다 볼 서로 다른 꼴 배정 수(앞에서부터 — 변형 차례는 해시 순)
POS_ASSIGN_MAX = 3
#: ★ EX1c 긍정 발문 한 문항 안에 하나만 쓰는 꼴(조율자 처분 §22.19 ② (a) 양태 + 눈 확인 주체)
POS_KIND_ONCE = ("modal", "agent")
#: 긍정 발문 정답 후보 = 닻 + 창의 참 후보 이만큼
POS_KEY_EXTRA = 16
#: 문항 장부 이름(고정 차례 — 0 도 「재어 보니 0」)
ITEM_DROPS = (
    "blocklist",
    "eval_similar",
    "blocklist_gen",
    "subject_quota",
    "review_pending",
    "review_failed",
    "cue_balance",
    "max_items",
)
#: 참 문장 장부 이름(고정 차례) — 경계 → 참 문장 규칙 → 표시 겹 → ★ EX3 규칙판 고르기(R1 은 not_self_contained 에 셈 · R2 article_not_in_force) → 묶음
SENT_DROPS = (
    "excluded_upstream", "held_out", "distractor_of_held_out", "held_out_v01", "blocklist", "blocklist_gen",
    "overruled", *X.CONTEXT_DROPS, *X.TRUE_DROPS, "marked", "article_not_in_force", "group_too_small",
)  # fmt: skip


@dataclass
class ExamIn:
    """build 재료 — 학습 뷰 문서(원천 하나) · 법령 학습 뷰 문서(판례 run 의 statute) · 원 정제 제외 표 · 학습 뷰가 잘라 낸 자리 · 출제 법령 ID."""

    docs: list[dict[str, Any]]
    statute_docs: list[dict[str, Any]]
    orig_excluded: Mapping[str, str | None]
    cuts: Mapping[str, list[int]]
    listed: frozenset[str]
    #: 출제 법령 목록 칸 「소관경찰청」 = 1 인 법령 ID(★ EX1b 과목 몫의 우선 법령)
    police_jur: frozenset[str] = frozenset()
    #: ★ EX1e 판례 참 문장의 선고 연도 하한(config trainset.exam.prec_min_year — None = 거르지 않음)
    prec_min_year: int | None = X.PREC_MIN_YEAR_DEFAULT


@dataclass(frozen=True)
class Subjects:
    """★ EX1b 과목 몫(조율자 처분) — 민사·상사 법령 문항 몫 상한 · 양 상한으로 자를 때 앞세우는 법령(우선 → 그 밖 → 민사·상사 차례)."""

    civil: frozenset[str] = frozenset()
    civil_share_max: float = 1.0
    priority: frozenset[str] = frozenset()

    def law_of(self, it: Item) -> str:
        return it.topic_key.split(":", 1)[0]

    def tier(self, it: Item) -> int:
        law = self.law_of(it)
        return 0 if law in self.priority else 2 if law in self.civil else 1


@dataclass
class Review:
    """검수 관문 상태(examsheet.gate 가 지음) — status ∈ pending · decided. adopted·failed = 변형 꼴."""

    status: str = "pending"
    adopted: frozenset[str] = frozenset()
    failed: frozenset[str] = frozenset()
    info: dict[str, Any] = field(default_factory=dict)


@dataclass
class Opt:
    sent: X.Sent
    edit: X.Edit | None
    text: str

    @property
    def truth(self) -> bool:
        return self.edit is None

    @property
    def okey(self) -> str:
        k = self.sent.origin.key
        if self.edit is None:
            return k
        e = self.edit
        if e.kind == "gen":  # ★ EG1 생성 거짓 — 같은 닻에 거짓 문장이 여럿일 수 있어 거짓 id 로
            return f"{k}:gen:{getattr(e, 'false_id', '')}"
        # ★ EX1c: 죄명은 같은 자리에 후보가 여럿 — 바꾼 글까지 열쇠에
        return f"{k}:{e.kind}:{e.at[0]}-{e.at[1]}" + (f"={e.to}" if e.kind == "charge" else "")


@dataclass
class Item:
    id: str
    source: str
    stem_kind: str
    topic_key: str
    topic_text: str
    family: str
    options: list[Opt]  # A~D 차례
    key: int

    @property
    def kinds(self) -> list[str]:
        return [o.edit.kind for o in self.options if o.edit is not None]


@dataclass
class ExamBuilt:
    records: list[dict[str, Any]] = field(default_factory=list)
    pre_gate: list[Item] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    sent_found: int = 0
    sent_dropped: Counter[str] = field(default_factory=Counter)
    sent_usable: int = 0
    edits: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    edit_ok: Counter[str] = field(default_factory=Counter)
    edit_tried: Counter[str] = field(default_factory=Counter)
    item_dropped: Counter[str] = field(default_factory=Counter)
    items_formed: int = 0
    assembly: Counter[str] = field(default_factory=Counter)
    near_how: Counter[str] = field(default_factory=Counter)
    docs: Counter[str] = field(default_factory=Counter)
    sample: dict[str, Any] | None = None
    marked_why: Counter[str] = field(default_factory=Counter)
    #: ★ EX1c 조합 거부 이름별 수(진단 — measures 에 넣지 않음)
    reject_why: Counter[str] = field(default_factory=Counter)
    subjects: Subjects | None = None
    #: ★ EG1 판례 변경 목록(판례 run 만 — 법령 run 은 None)
    overruled: X.Overruled | None = None
    #: ★ EX1e 판례 참 문장 후보의 주제 맞음 점수 셈(0 = 조 번호·제목 낱말 모두 문장에 없음 · 1 = 제목 낱말 · 2 = 조 번호 · 3 = 둘 다)
    topic_score: Counter[int] = field(default_factory=Counter)
    #: ★ EX2 한 문장 안 모순 금지(EX_COHERE_V1) — 꼴 → 규칙 → 걸린 후보 수(「다음 후보」로 살아난 문장 포함) · 꼴 → 후보가 모두 걸린 문장 수
    cohere: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    cohere_exhausted: Counter[str] = field(default_factory=Counter)
    #: ★ EX3 규칙판 참 문장 고르기 — R1 가리키는 말로 뺀 문장 수 · R2 조 상태(X.IN_FORCE_STATES + other_law_proviso)별 조 수(법령 run 만)
    select: Counter[str] = field(default_factory=Counter)
    in_force: Counter[str] = field(default_factory=Counter)


def source_of(docs: Sequence[Mapping[str, Any]]) -> str | None:
    s = {str(d.get("source")) for d in docs}
    return next(iter(s)) if len(s) == 1 else None


# ───────────────────────────── 재료 → 참 문장 ─────────────────────────────


def _law_index(
    statute_docs: Sequence[Mapping[str, Any]], listed: frozenset[str]
) -> dict[str, X.LawDoc]:
    """법령 이름(공백 무시) → 법령 문서 — 같은 이름이 여럿이면 목록 안 법령 · 문서 id 순 첫째."""
    out: dict[str, X.LawDoc] = {}
    for d in sorted(statute_docs, key=lambda x: str(x["id"])):
        ld = X.LawDoc.of(d)
        if ld is None or not ld.name:
            continue
        k = X.compact(ld.name)
        cur = out.get(k)
        if cur is None or (cur.law_id not in listed and ld.law_id in listed):
            out[k] = ld
    return out


def _law_sents(ld: X.LawDoc) -> list[tuple[CF.Art, CF.Sent]]:
    keys = Counter(a.key for a in ld.arts)
    out = []
    for a in ld.arts:
        body = ld.text[a.body[0] : a.body[1]]
        if keys[a.key] > 1 or not body.strip() or body.lstrip("- ").startswith("삭제"):
            continue
        out += [(a, s) for s in X.law_sentences(ld.text, a)]
    return out


def _loc(key: str, para: int | None) -> str:
    return key if para is None else f"{key} 제{para}항"


@dataclass
class _Cand:
    origin: X.Origin
    text: str
    topic_key: str
    topic_text: str
    law: str
    loc: str
    ec_key: str  # 대조 재료 열쇠(법령 = 문서 id · 판례 = 주제)
    #: ★ EX1e 판례 = 문서 단위 대조 범위 열쇠(참조조문 목록 안 첫 조의 장 — ex-item-3 까지의 주제, 대조 풀·죄명 풀·exam_pool 이웃 범위) · 법령 = ""
    pool_key: str = ""


def _boundary(
    o: X.Origin, ein: ExamIn, bd: B.Boundary, wrong: set[str], out_of_view: bool
) -> str | None:
    if ein.orig_excluded.get(o.doc_id) is not None:
        return "excluded_upstream"
    return bd.by_unit(o.doc_id, o.unit_key, wrong)


def _marked(o: X.Origin, ein: ExamIn, out_of_view: bool, o_: ExamBuilt) -> str | None:
    if out_of_view:
        o_.marked_why["doc_view_out"] += 1
        return "marked"
    if any(o.start < p < o.end for p in ein.cuts.get(o.doc_id) or []):
        o_.marked_why["span_cut"] += 1
        return "marked"
    return None


def law_material(
    ein: ExamIn,
    bd: B.Boundary,
    o_: ExamBuilt,
    take: set[str] | None,
    seed: int,
    in_force_on: str | None = None,
) -> tuple[list[_Cand], dict[str, X.EditCtx], dict[str, dict[str, Any]]]:
    """법령 run — 출제 법령 문서마다 조 문장 → 참 문장 후보 · 문서별 대조 재료."""
    cands: list[_Cand] = []
    ecs: dict[str, X.EditCtx] = {}
    per_art: dict[str, dict[str, Any]] = {}
    for d in sorted(ein.docs, key=lambda x: str(x["id"])):
        ld = X.LawDoc.of(d)
        if ld is None:
            o_.docs["not_law_main"] += 1
            continue
        if ld.law_id not in ein.listed:
            o_.docs["out_of_scope"] += 1
            continue
        # ★ EX1b: 시행 전 법령 문서(원천 칸 시행일자 > 현행 기준일)는 지금 법이 아님 — 문서째 뺌(조율자 처분, 2027 시행 문서)
        eff = str(((d.get("metadata") or {}).get("src") or {}).get("시행일자") or "")
        if in_force_on is not None and eff.isdigit() and eff > in_force_on.replace("-", ""):
            o_.docs["not_in_force"] += 1
            continue
        o_.docs["in_scope"] += 1
        did, text = ld.id, ld.text
        out_of_view = (d.get("labels") or {}).get("exclude_reason") is not None
        sents = _law_sents(ld)
        allv: list[CF.Val] = []
        pens: list[tuple[str, str]] = []
        for a, s in sents:
            allv += CF.values_in(text, s.start, s.end)
            got = X.penalty_of(text[s.start : s.end])
            if got is not None:
                pens.append((a.key, got[1]))
        norm_all = [X.nz(text[s.start : s.end]) for _a, s in sents]
        doc_blob = "\n".join(X.nz(text[a.body[0] : a.body[1]]) for a in ld.arts)
        ecs[did] = X.EditCtx(
            text=text,
            scope="",
            pool_set=frozenset(norm_all),
            pool_blob="\n".join(norm_all),
            law_vals=allv,
            penalties=pens,
            doc_text=text,
            # ★ EX2 C3: 호·목 줄과 항 단위 글(바꾼 문장이 원문의 다른 호·항과 같아지는 꼴)
            unit_pool=frozenset(
                u for a in ld.arts for u in X.unit_lines(text[a.body[0] : a.body[1]])
            ),
        )
        per_art[did] = {a.key: text[a.body[0] : a.body[1]] for a in ld.arts} | {
            "__blob__": doc_blob
        }
        if take is not None and did not in take:
            continue
        held = bd.held.held_items_of(did)
        wrong = D.held_wrong_of(did, text, held) if held else set()
        seen: set[str] = set()
        for a, s in sents:
            o = X.Origin(did, a.key, s.start, s.end, s.para)
            st = text[s.start : s.end]
            o_.sent_found += 1
            w = _boundary(o, ein, bd, wrong, out_of_view)
            # ★ EX1e: 효력 잃은 조문(EX_VOID_V1 · 본문 헌재 결정 주석)
            if w is None and X.void_law_sentence(
                ld.law_id, a.key, s.para, text[a.body[0] : a.body[1]]
            ):
                w = "void_article"
            w = w or X.true_reason(st, "norm")
            # ★ EX1e: 호·목 조각(본문 없는 「…인 경우에는 …에 처한다」)
            if w is None and X.item_fragment(text, s):
                w = "item_fragment"
            w = w or _marked(o, ein, out_of_view, o_)
            if w is None and X.nz(st) in seen:
                w = "duplicate_sentence"
            if w is not None:
                o_.sent_dropped[w] += 1
                continue
            seen.add(X.nz(st))
            cands.append(_Cand(o, st, ld.law_id, ld.name, ld.name, _loc(a.key, s.para), did))
    return cands, ecs, per_art


def rule_select(
    cands: list[_Cand],
    ein: ExamIn,
    ecs: Mapping[str, X.EditCtx],
    o_: ExamBuilt,
    in_force_on: str | None = None,
) -> list[_Cand]:
    """★ EX3(계약 §22.32.9 ⑤ — 규칙 판 ex-item-6) 규칙판 법령 문항의 참 문장 고르기 — R1 가리키는 말(not_self_contained) · R2 시행 전 조문
    (article_not_in_force). law_material(exam_pool 이 함께 부름) 뒤에서만 걸러 풀 바이트를 바꾸지 않는다. 조 상태는 출제 범위 문서의 모든 조를 셈.
    ★ EX4(§22.32.10 ⑦ — ex-item-7): R1′ 「다음 + 이름」도 not_self_contained · R2 꼬리표·호 목록 단서 넓힘 · 기준일 = in_force_on(없으면 문서 시행일자).
    ★ EX5(§22.32.11 ④ — ex-item-8): R2′ 본문 꼬리표 anchor 가 항·호여도 그 조의 시행일 재료(examrules.article_tags — 조 단위)."""
    adds: dict[str, Mapping[str, Any]] = {}
    for d in ein.docs:
        md = d.get("metadata") or {}
        k = str((md.get("src") or {}).get("법령키") or "")
        if md.get("doc_kind") == "law_addenda" and k:
            adds[k] = d
    status: dict[str, dict[str, tuple[str, str | None, bool]]] = {}
    for d in sorted(ein.docs, key=lambda x: str(x["id"])):
        if str(d["id"]) not in ecs:
            continue
        ld = X.LawDoc.of(d)
        if ld is None:
            continue
        arts = _law_arts(ld)
        k = str(((d.get("metadata") or {}).get("src") or {}).get("법령키") or "")
        res = X.law_in_force(d, adds.get(k), arts, in_force_on)
        status[ld.id] = res
        for st, _d, other in res.values():
            o_.in_force[st] += 1
            o_.in_force["other_law_proviso"] += int(other)
    out: list[_Cand] = []
    for c in cands:
        if X.ex3_anaphora(c.text) is not None or X.ex4_next_name(c.text) is not None:
            o_.sent_dropped["not_self_contained"] += 1
            o_.select["not_self_contained"] += 1
            continue
        st = status.get(c.origin.doc_id, {}).get(c.origin.unit_key or "")
        if st is not None and st[0] == "not_in_force":
            o_.sent_dropped["article_not_in_force"] += 1
            continue
        out.append(c)
    return out


def _law_arts(ld: X.LawDoc) -> list[CF.Art]:
    """_law_sents 와 같은 조(같은 열쇠가 여럿·빈 본문·「삭제」 조 뺌) — 문장 없이 조만."""
    keys = Counter(a.key for a in ld.arts)
    out: list[CF.Art] = []
    for a in ld.arts:
        body = ld.text[a.body[0] : a.body[1]]
        if keys[a.key] > 1 or not body.strip() or body.lstrip("- ").startswith("삭제"):
            continue
        out.append(a)
    return out


def prec_material(
    ein: ExamIn, bd: B.Boundary, o_: ExamBuilt, take: set[str] | None, seed: int
) -> tuple[list[_Cand], dict[str, X.EditCtx], dict[str, frozenset[str]]]:
    """판례 run — 형사·일반행정 + 참조조문에 출제 법령 → 판결요지 문장 → 참 문장 후보 · 문서별 대조 재료 · ★ EX1e 문장 주제(조)별 죄명 풀."""
    laws = _law_index(ein.statute_docs, ein.listed)
    charges = CD.ChargePool.of_docs(ein.docs)
    # ★ EG1(ex-true-4): 뒤 판결로 변경된 판례 — 판결요지가 지금 법이 아님(문서째 참 문장에서 뺌, 대조 풀·주제 범위에는 남김 — 보수 쪽)
    if o_.overruled is None:
        o_.overruled = X.overruled_cases(ein.docs)
    over = o_.overruled.docs
    rows: list[tuple[Mapping[str, Any], str, str, X.LawDoc]] = []
    for d in sorted(ein.docs, key=lambda x: str(x["id"])):
        meta = d.get("metadata") or {}
        if meta.get("doc_kind") != "precedent":
            o_.docs["not_precedent"] += 1
            continue
        if (meta.get("src") or {}).get("사건종류명") not in PREC_KINDS:
            o_.docs["out_of_scope"] += 1
            continue
        t = X.precedent_topic(d, laws, ein.listed)
        if t is None:
            o_.docs["out_of_scope"] += 1
            continue
        if t == "no_topic":
            o_.docs["no_topic"] += 1
            continue
        tk, tt, ld, _art = t  # type: ignore[misc]
        o_.docs["in_scope"] += 1
        rows.append((d, tk, tt, ld))
    # 주제별 대조 풀 = 같은 주제 판례의 판결요지 문장 전부 + 그 주제 법령 문서 문장 · 주제 죄명(사건명 칸)
    pool: dict[str, list[str]] = defaultdict(list)
    topic_charges: dict[str, set[str]] = defaultdict(set)
    topic_law: dict[str, X.LawDoc] = {}
    for d, tk, _tt, ld in rows:
        text = str(d.get("text") or "")
        pool[tk] += [X.nz(text[s:e]) for s, e in X.holding_sentences(text)]
        topic_law[tk] = ld
        nm = ((d.get("metadata") or {}).get("src") or {}).get("사건명")
        if isinstance(nm, str):
            topic_charges[tk] |= {x.strip() for x in CD.CHARGE_SPLIT.split(nm) if x.strip()}
    law_norm: dict[str, list[str]] = {}
    for tk, ld in topic_law.items():
        if ld.id not in law_norm:
            law_norm[ld.id] = [X.nz(ld.text[s.start : s.end]) for _a, s in _law_sents(ld)]
        pool[tk] += law_norm[ld.id]
    blobs = {tk: ("\n".join(v), frozenset(v)) for tk, v in pool.items()}
    # ★ EX1e: 죄명 바꾸기의 현행 죄명 대조 — 법령 이름 → 조 → 현행 제목(statute 문서 하나를 모든 대조 재료가 나눠 씀)
    titles = {k: ld.title_of for k, ld in laws.items()}
    doc_charges: dict[str, set[str]] = {}
    for d, _tk, _tt, _ld in rows:
        nm = ((d.get("metadata") or {}).get("src") or {}).get("사건명")
        if isinstance(nm, str):
            doc_charges[str(d["id"])] = {x.strip() for x in CD.CHARGE_SPLIT.split(nm) if x.strip()}
    tc_title: dict[str, str] = {}
    tc_docs: dict[str, set[str]] = defaultdict(set)
    cands: list[_Cand] = []
    ecs: dict[str, X.EditCtx] = {}
    for d, tk, _tt, tld in rows:
        did, text = str(d["id"]), str(d.get("text") or "")
        blob, pset = blobs[tk]
        ecs[did] = X.EditCtx(
            text=text,
            scope=text,
            pool_set=pset,
            pool_blob=blob,
            charges=charges,
            topic_charges=frozenset(topic_charges.get(tk, set())),
            doc_text=text,
            art_titles=titles,
            default_law=X.compact(tld.name),
        )
        if take is not None and did not in take:
            continue
        out_of_view = (d.get("labels") or {}).get("exclude_reason") is not None
        seen: set[str] = set()
        # ★ EX1e: 문서 문맥 — 다수의견 밖 의견 구간 · 선고 연도 · 문장 단위 주제(판결요지 항목의 참조조문 조)
        minority = X.minority_spans(text)
        src_ = (d.get("metadata") or {}).get("src") or {}
        year = X.case_year(src_)
        decided = X.case_date(src_)
        # ★ EX1e 둘째: 하급심 판결요지는 판례(대법원) 보기로 쓰지 않음 — 발문이 「판례에 의함」(data-engineer: 보기의 4.1%)
        lower = src_.get("법원명") != X.SUPREME
        old = ein.prec_min_year is not None and (year is None or year < ein.prec_min_year)
        stp = X.sentence_topics(d, laws, ein.listed)
        for s, e in X.holding_sentences(text):
            o = X.Origin(did, None, s, e)
            st = text[s:e]
            o_.sent_found += 1
            w = _boundary(o, ein, bd, set(), out_of_view) or ("overruled" if did in over else None)
            top = stp.get((s, e))
            if w is None and any(a <= s < b for a, b in minority):
                w = "minority_opinion"
            if w is None and old:
                w = "old_case"
            if w is None and lower:
                w = "lower_court"
            if w is None and X.void_case_sentence(
                st, (top[2].law_id, top[3]) if top else None, decided
            ):
                w = "void_article"
            if w is None and X.stale_citation(st, laws) is not None:
                w = "stale_citation"
            if w is None and top is None:
                w = "no_topic"
            if w is None and top is not None and top[4] < 1:
                w = "topic_unmatched"
            w = w or X.true_reason(st, "case")
            w = w or _marked(o, ein, out_of_view, o_)
            if w is None and X.nz(st) in seen:
                w = "duplicate_sentence"
            if w is not None:
                o_.sent_dropped[w] += 1
                continue
            assert top is not None
            seen.add(X.nz(st))
            o_.topic_score[min(top[4], 3)] += 1
            cands.append(_Cand(o, st, top[0], top[1], "", "", did, tk))
            tc_title.setdefault(top[0], top[2].title_of.get(top[3]) or "")
            tc_docs[top[0]] |= doc_charges.get(did, set())
    # ★ EX1e: 죄명 바꾸기 풀 = 문장 주제(조)의 판례 사건명 죄명 가운데 그 조 제목 낱말을 담은 것 — 주제 밖 죄명(「사기」 발문에 「횡령죄」)은 발문만 보고 거짓이 드러남
    tcharges = {
        k: frozenset(n for n in v if tc_title[k] and X.charge_is_current(n, [tc_title[k]]))
        for k, v in tc_docs.items()
    }
    return cands, ecs, tcharges


# ───────────────────────────── 문항 짓기 ─────────────────────────────


def item_id(
    source: str, topic_key: str, stem_kind: str, opts: Sequence[Opt], prefix: str = "exam"
) -> str:
    body = stem_kind + "|" + "|".join(sorted(o.okey for o in opts))
    return f"{prefix}:{source}:{topic_key}:" + X.sha(body)[:16]


def arrange(
    source: str,
    topic_key: str,
    stem_kind: str,
    key_opt: Opt,
    others: Sequence[Opt],
    seed: int,
    prefix: str = "exam",
) -> tuple[str, list[Opt], int]:
    """정답 자리 = sha256("expos:<seed>:<문항 id>") mod 4 · 나머지 보기는 해시 순(§22.6 ⑤). prefix = 문항 id 머리(★ EG1 생성 몫 = examgen)."""
    iid = item_id(source, topic_key, stem_kind, [key_opt, *others], prefix)
    k = int(X.sha(f"expos:{seed}:{iid}"), 16) % 4
    rest = sorted(others, key=lambda o: X.sha(f"exopt:{seed}:{iid}:{o.okey}"))
    return iid, [*rest[:k], key_opt, *rest[k:]], k


def stem_kind_of(anchor: X.Sent, seed: int) -> str:
    return "neg" if int(X.sha(f"exstem:{seed}:{anchor.origin.key}"), 16) % 3 < 2 else "pos"


STEM_JOIN = "에 관한 설명으로 "


def stem_text(it: Item, seed: int) -> str:
    choices = X.EX_STEM_V1[it.stem_kind]
    s = choices[int(X.sha(f"exstemtxt:{seed}:{it.id}"), 16) % len(choices)]
    head = f"{it.topic_text}{STEM_JOIN}{s}"
    return head + (X.PREC_STEM_TAIL if it.family == "case" else "")


def near_question(family: str, stem: str) -> str:
    """★ EX1b(조율자 처분 — 막힘 선택 (a)) 문항 글 근접 대조(B4)의 질문 글 = 발문에서 정해진 틀 글을 뺀 주제 —
    「…에 관한 설명으로 … 것은?」·「(다툼이 있는 경우 판례에 의함)」을 빼고, 법령 문항은 주제가 곧 법령 이름(발문의 「법령 이름 머리」)이라 빈 글.
    보기 넷과 함께 대조한다(D2-0546 막는 것은 문제 자체). 문항 짓기와 사후 검사 trainset.near_recheck 가 같은 함수를 씀."""
    if family == "norm":
        return ""
    return stem.rsplit(STEM_JOIN, 1)[0] if STEM_JOIN in stem else stem


def _opt(s: X.Sent, e: X.Edit | None, doc_text: str) -> Opt:
    return Opt(s, e, s.text if e is None else e.apply(doc_text, s.origin))


#: 문항 안 겉 특징 맞추기(★ 설계 범위 안 — §22.7 산출 단위 겉모양 기준선을 지키려고): 정답 보기와 나머지 보기가 같은 겉 특징(부정 표지·숫자·
#: 양태 낱말·이음말)을 갖는 조합을 먼저 고르고, 정답 보기의 길이 순위가 해시로 정한 순위에 오는 조합을 앞세움(길이 순위가 정답을 가리키지 않게)
MODAL_TOKENS = ("하여야", "할 수 있")
CONJ_TOKENS = ("및", "또는")
NFEAT = 13 + len(X.EX_ANTONYMS_V1) * 2
#: ★ EX1c: 문항 단위 겉 특징 = 보기 겉 특징 + 죄명 고립(문항 안에서 정해짐) + 긴 보기(LONG_CHARS 자 이상)
NF = NFEAT + 3
LONG_CHARS = 100
#: ★ EX1c 꼴별 「바꾼 글이 다른 보기에도」 조건 — (변형, 다른 보기 글) → 참이면 됨
SHAPE_KINDS: Mapping[str, Any] = {
    "antonym": lambda e, t: e.to[:2] in t,
    "agent": lambda e, t: e.to[:-1] in t,
    "neg_drop": lambda e, t: t.endswith(e.to + "."),
}
#: ★ EX1c 혼자 다른 겉 특징 균형(「혼자 긴 보기는 정답이 아님」 0.08 · 「혼자 「및·또는」 든 보기」 0.15 — 어휘 자 진단)
UNIQ_TOL = 0.08
#: ★ EX1c 죄명 고립 보기의 거짓 몫 허용 벗어남
ISO_TOL = 0.10
UNIQ_WARM = 20
MODAL_END = 6
#: 겉 특징 관문(★ EX1b) — 발문 꼴별 받은 문항이 GATE_WARM 이상이면 특징마다 |P(특징 | 정답) − P(특징 | 오답)| ≤ GATE_TOL 을 지킴
#: 긍정 발문은 관문 없음(1.0) — 거짓 셋이 서로 다른 꼴이라 후보가 적어 관문이 문항을 거의 다 막음(판례 314 → 85), 점수 순 맞추기만
GATE_TOL = {"neg": 0.04, "pos": 1.0}
GATE_WARM = 40
ANT_WORDS = tuple(w for pair in X.EX_ANTONYMS_V1 for w in pair)
END_NEG = re.compile(r"(?:아니한다|않는다|없다|아니하다|아니다|않다)\.$")
MODAL_ENDS = tuple(f"{a}." for pair in X.EX_MODAL_V1 for a in pair)

#: ★ EX1c 어휘 관문 — 발문 꼴마다 받은 문항의 낱말별 (거짓 보기 수, 참 보기 수)를 들고, 보기 낱말(참 문장 후보 df ≥ 10 + 변형이 넣거나 뺀 낱말)의
#: 거짓 몫이 기대 몫(neg 0.25 · pos 0.75)에서 LEX_TOL 넘게 벗어나게 하는 조합은 버림(낱말 보기 LEX_WARM 이상일 때, 벗어남을 줄이는 조합은 받음).
#: 부정 발문 0.10: 어휘 자의 긍정 발문 정확도는 부정 발문에서 배운 「거짓 낱말」이 거짓 보기 셋에 조금씩 새는 몫이 쌓인 것(긍정 발문만 학습 0.22 ·
#: 함께 학습 0.354 ㉠) — 부정 발문 0.15 면 법령 긍정 발문 0.354(문턱 밖)·판례 0.388, 0.10 이면 0.336·0.255(문항 법령 1,834 → 1,196 · 판례 383 → 278 ㉠ 건조 실행)
LEX_TOL = {"neg": 0.10, "pos": 0.15}
LEX_WARM = 8
LEX_BASE = {"neg": 0.25, "pos": 0.75}

#: (보기, 겉 특징, 5-그램, 변형 낱말, 낱말, 죄명 덩이)
_OptF = tuple[Opt, tuple[bool, ...], set[str], frozenset[str], frozenset[str], frozenset[str]]


def surface_vec(t: str) -> tuple[bool, ...]:
    toks = set(X.tokens_in(t))
    return (
        X.neg_count(t) > 0,
        X.has_digit(t),
        "하여야" in toks,
        "할 수 있" in toks,
        any(w in toks for w in CONJ_TOKENS),
        # ★ EX1b — 양태 낱말 어느 하나(「양태 낱말 없는 보기 고르기」 단서) · 양태 끝맺음
        any(w in toks for w in MODAL_TOKENS),
        t.endswith(MODAL_ENDS),
        "(" in t,  # ★ EX1b — 괄호(정의·준용 괄호가 변형 가능한 문장에 많음 — 독립 자 pos 0.18/0.26)
        X.AGENT_RE.search(t) is not None,  # ★ EX1b — 주체 이름(agent 꼴 자리)
        X.ANT_RE.search(t) is not None,  # ★ EX1b — 반의어 낱말(antonym 꼴 자리)
        # ★ EX1b(판례 독립 자): 반의어 짝의 앞쪽 낱말(적법·유효·…) · 뒤쪽 낱말(위법·무효·…) — 판결요지 결론은 뒤쪽이 많아 뒤집으면 거짓 보기에 앞쪽이 몰림
        *(w in t for w in ANT_WORDS),
        # 「…할 수 없다」→「…할 수 있다」(neg_drop) 끝맺음
        t.endswith(("수 있다.", "수 있는 것이다.")),
        END_NEG.search(t) is not None,  # 부정 끝맺음
        "죄" in t,  # 죄명(charge 꼴 자리)
    )


def once_kind(e: X.Edit) -> str:
    """긍정 발문 「같은 꼴 거짓 ≤ 1」 셈의 꼴 — 규칙 변형은 kind, 생성 거짓은 gen_kind(agent → agent · modality → modal — ★ EG1 §22.22.2 ②)."""
    if e.kind == "gen":
        g = str(getattr(e, "gen_kind", ""))
        return {"modality": "modal"}.get(g, g)
    return e.kind


class _Assembler:
    #: 문항 id 머리(★ EG1 — 생성 몫은 examgen)
    id_prefix = "exam"

    def __init__(
        self,
        source: str,
        seed: int,
        texts: Mapping[str, str],
        bd: B.Boundary,
        o_: ExamBuilt,
        vocab: frozenset[str] = frozenset(),
    ) -> None:
        self.source, self.seed, self.texts, self.bd, self.o = source, seed, texts, bd, o_
        #: ★ EX1c 어휘 관문이 지키는 낱말 — 참 문장 후보에서 LEX_MIN_DF 번 이상 나온 낱말(+ 변형이 넣거나 뺀 낱말은 늘)
        self.vocab = vocab
        #: ★ EX1c 혼자 다른 겉 특징 균형 — 발문 꼴 → (특징, 있음/없음) → [혼자 다른 보기가 정답인 문항 수, 혼자 다른 보기가 있는 문항 수]
        self.ucnt: dict[str, dict[tuple[int, bool], list[int]]] = {"neg": {}, "pos": {}}
        #: ★ EX1c 죄명 고립 보기 셈 — 발문 꼴 → [거짓 고립 보기 수, 고립 보기 수]
        self.isoc: dict[str, list[int]] = {"neg": [0, 0], "pos": [0, 0]}
        #: 원 문장 쓰임 — 열쇠 = 정규화 글(★ EX1b: 다른 판례에 같은 판결요지 문장이 되풀이돼도 같은 문장으로 셈)
        self.use: Counter[str] = Counter()
        #: ★ EX1b: 거짓 보기로 쓴 원 문장(정규화 글) — 한 거짓 보기는 한 문항에만(재사용 0, 조율자 처분)
        self.false_used: set[str] = set()
        self.unit_items: Counter[tuple[str, str | None]] = Counter()
        self._opt: dict[str, _OptF] = {}
        #: 받아들인 문항의 정답 보기 길이 순위(0 = 가장 긺) 셈 — 덜 쓰인 순위의 조합을 앞세워 순위가 정답을 가리키지 않게(결정적 — 문항 차례가 고정)
        #: ★ EX1b 발문 꼴별
        self.rank_used: dict[str, Counter[int]] = {"neg": Counter(), "pos": Counter()}
        self.seen: set[frozenset[str]] = set()
        #: 발문 꼴 → (정답 보기 특징 셈 4, 오답 보기 특징 셈 4, 문항 수)
        self.feat: dict[str, tuple[list[int], list[int], int]] = {
            "neg": ([0] * NF, [0] * NF, 0),
            "pos": ([0] * NF, [0] * NF, 0),
        }
        #: ★ EX1c 어휘 관문 셈 — 발문 꼴 → 낱말 → [거짓 보기 수, 참 보기 수]
        self.lex: dict[str, dict[str, list[int]]] = {"neg": {}, "pos": {}}

    def free(self, s: X.Sent) -> bool:
        return (
            self.use[s.nkey] < X.EX_USE_MAX_V1 and self.unit_items[s.origin.unit] < X.EX_PER_DOC_V1
        )

    def alike(self, s: X.Sent, fv: tuple[bool, ...]) -> int:
        """참 문장 s 의 겉 특징이 fv 와 같은 칸 수."""
        v = self.opt(s, None)[1]
        return sum(1 for i in range(NFEAT) if v[i] == fv[i])

    @staticmethod
    def uniq_of(vec: Sequence[Sequence[bool]]) -> list[tuple[tuple[int, bool], bool]]:
        """문항 안에서 혼자 다른 겉 특징 — ((특징, 혼자 있음?), 그 보기가 정답(0번)인가)."""
        out = []
        for f in range(NF):
            col = [v[f] for v in vec]
            s = sum(col)
            if s == 1:
                out.append(((f, True), bool(col[0])))
            elif s == len(col) - 1:
                out.append(((f, False), not col[0]))
        return out

    def uniq_gap(self, stem: str, vec: Sequence[Sequence[bool]]) -> float | None:
        """★ EX1c 혼자 다른 겉 특징 균형 — 그 보기가 정답인 몫이 0.25 에서 UNIQ_TOL 넘게 벗어나게 하는 조합은 버림(문항 UNIQ_WARM 이상일 때)."""
        uc = self.ucnt[stem]
        gap = 0.0
        for fk, is_key in self.uniq_of(vec):
            k0, t0 = uc.get(fk, (0, 0))
            k1, t1 = k0 + is_key, t0 + 1
            d1 = abs(k1 / t1 - 0.25)
            d0 = abs(k0 / t0 - 0.25) if t0 else 0.0
            if t1 >= UNIQ_WARM and d1 > UNIQ_TOL and d1 > d0:
                return None
            gap += d1
        return gap

    def lex_gap(self, stem: str, key: _OptF, others: Sequence[_OptF]) -> float | None:
        """★ EX1c 어휘 관문 — 변형 낱말마다 거짓 몫의 기대 몫 벗어남 합(작을수록 앞). 관문을 어기면 None."""
        opts = (key, *others)
        words: set[str] = set()
        for o in opts:
            words |= o[3]
        if not words:
            return 0.0
        base = LEX_BASE[stem]
        lex = self.lex[stem]
        gap = 0.0
        for w in sorted(words):
            f0, t0 = lex.get(w, (0, 0))
            df = dt = 0
            for i, o in enumerate(opts):
                if w in o[4]:
                    false = (i == 0) if stem == "neg" else (i != 0)
                    df += false
                    dt += not false
            f1, t1 = f0 + df, t0 + dt
            if f1 + t1 == 0:
                continue
            d1 = abs(f1 / (f1 + t1) - base)
            d0 = abs(f0 / (f0 + t0) - base) if f0 + t0 else 0.0
            if f1 + t1 >= LEX_WARM and d1 > LEX_TOL[stem] and d1 > d0:
                return None
            gap += d1
        return gap

    def free_false(self, s: X.Sent) -> bool:
        return bool(s.edits) and s.nkey not in self.false_used

    def opt(self, s: X.Sent, e: X.Edit | None) -> _OptF:
        k = s.origin.key if e is None else f"{s.origin.key}:{e.kind}:{e.at[0]}:{e.to}"
        got = self._opt.get(k)
        if got is None:
            o = _opt(s, e, self.texts[s.origin.doc_id] if e is not None else "")
            ew = X.edit_words(s.text, o.text) if e is not None else frozenset()
            lw = X.lex_words(o.text)
            got = self._opt[k] = (
                o, surface_vec(o.text), X.ngrams(o.text), (lw & self.vocab) | ew, lw, X.charge_set(o.text),
            )  # fmt: skip
        return got

    def score(
        self, stem: str, key: _OptF, others: Sequence[_OptF]
    ) -> tuple[int, float, int, int] | None:
        """조합의 점수(작을수록 앞) — 문항 단위 단서(§22.7 ①~④)를 어기면 None(거부 이름은 self.o.reject_why 에 셈)."""
        got = self._score(stem, key, others)
        if isinstance(got, str):
            self.o.reject_why[got] += 1
            return None
        return got

    def _score(
        self, stem: str, key: _OptF, others: Sequence[_OptF]
    ) -> tuple[int, float, int, int] | str:
        lens = [len(key[0].text)] + [len(o[0].text) for o in others]
        k = lens[0]
        rest = sorted(lens[1:])
        if k > rest[-1] and (k - rest[-1]) > X.ITEM_LEN_GAP * rest[-1]:
            return "length"
        if k < rest[0] and (rest[0] - k) > X.ITEM_LEN_GAP * rest[0]:
            return "length"
        # ★ EX1c: 죄명 바꾸기는 바꾼 죄명이 문항 안 다른 보기에 나올 때만(조율자 처분 — 바꾼 죄명이 다른 보기에 없으면 「다른 보기와 죄명을
        # 나누지 않는 보기 고르기」로 풀림, data-engineer 판례 neg 0.385) · 죄명 고립(죄명이 있는데 다른 보기와 하나도 안 나눔)을 겉 특징에 더함
        opts = (key, *others)
        for i, o in enumerate(opts):
            e = o[0].edit
            if (
                e is not None
                and e.kind == "charge"
                and not any(e.to + "죄" in opts[j][5] for j in range(4) if j != i)
            ):
                return "charge_target"
        # ★ EX1c: 수치 바꾸기가 든 문항은 네 보기 모두 숫자 + 바꾼 단위(「일」·「년」…)가 다른 보기에도 숫자 뒤에 나옴, 벌칙 끼워 넣기가 든 문항은
        # 네 보기 모두 「…에 처한다.」 — 양태 규칙(EX1b)과 같은 생각: 그 꼴의 거짓 보기만 갖는 꼴(기한·벌칙 문장)이 정답을 가리키지 않게
        # (어휘 자 진단 — 수치 꼴 문항 0.55: 「이내에」「날부터」가 거짓 보기에만)
        for i, o in enumerate(opts):
            e = o[0].edit
            if e is None:
                continue
            if e.kind == "value":
                unit = e.to.lstrip("0123456789,. ")
                if not all(x[1][1] for x in opts) or (
                    unit
                    and not any(
                        re.search(r"\d\s*" + re.escape(unit), opts[j][0].text)
                        for j in range(4)
                        if j != i
                    )
                ):
                    return "value_shape"
            elif e.kind == "penalty_swap" and not all(
                x[0].text.endswith(X.PENALTY_END) for x in opts
            ):
                return "penalty_shape"
            # ★ EX1c: 반의어·주체 바꾸기는 바꾼 낱말(반의어 낱말 · 기관 이름)이, 부정 걷어내기는 바꾼 끝맺음(「…있다.」·「…한다.」)이
            # 다른 보기에도 나올 때만 — 그 꼴의 거짓 보기만 갖는 낱말(「제외한다」·「사법경찰리는」·「수 있다.」)이 정답을 가리키지 않게(어휘 자 진단)
            elif e.kind in SHAPE_KINDS and not any(
                SHAPE_KINDS[e.kind](e, opts[j][0].text) for j in range(4) if j != i
            ):
                return f"{e.kind}_shape"
        iso = X.charge_isolated([o[0].text for o in opts])
        # ★ EX1c: 죄명 고립 보기의 거짓 몫을 기대 몫(neg 0.25 · pos 0.75) 근처로 — 죄명 바꾸기의 거짓 보기는 늘 다른 보기와 죄명을 나누므로(위 조건)
        # 고립 보기가 참이라는 단서가 됨(어휘 자 진단: 판례 긍정 발문 고립 보기의 거짓 몫 0.48). 어휘 관문과 같은 꼴(벗어남을 줄이면 받음)
        if any(iso):
            f0, t0 = self.isoc[stem]
            df = sum(1 for i in range(4) if iso[i] and ((i == 0) == (stem == "neg")))
            f1, t1 = f0 + df, t0 + sum(iso)
            base = LEX_BASE[stem]
            d1 = abs(f1 / t1 - base)
            d0 = abs(f0 / t0 - base) if t0 else 0.0
            if t1 >= UNIQ_WARM and d1 > ISO_TOL and d1 > d0:
                return "charge_isolated"
        # ★ EX1c(data-engineer 검증): 죄명 덩이 유무도 문항 단위 특징 — 「죄명 없는 보기 혼자」가 판례 pos 정답(0.363)
        vec = [
            o[1] + (iso[i], len(o[0].text) >= LONG_CHARS, bool(o[5])) for i, o in enumerate(opts)
        ]
        # ★ EX1b: 양태 바꾸기(modal) 거짓 보기가 든 문항은 네 보기 모두 양태 끝맺음(「할 수 있다/하여야 한다」) — 거짓 보기만 양태 끝맺음이면
        # 「양태 끝맺음 보기 고르기」(neg)·「양태 없는 보기 고르기」(pos)로 풀림(data-engineer 독립 자 pos 56.8%)
        if any(
            o[0].edit is not None and o[0].edit.kind == "modal" for o in (key, *others)
        ) and not all(v[MODAL_END] for v in vec):
            return "modal_shape"
        for f in (0, 1):  # ② 부정 표지 · ③ 숫자 — 정답만 다르면 거부
            col = [v[f] for v in vec]
            if col.count(col[0]) == 1:
                return "neg_num_unique"
            # ★ EX1b: 정답이 아닌 보기 하나만 달라도 거부 — 「정답만 다르면 거부」만 두면 「하나만 다른 보기는 정답이 아님」이 거꾸로 단서가 됨(독립 자 로지스틱)
            if sum(col) in (1, 3):
                return "neg_num_unique"
        gs = [key[2]] + [o[2] for o in others]
        for i in range(4):
            for j in range(i + 1, 4):
                lim = X.ITEM_JACCARD_MAX_CASE if self.source == "precedent" else X.ITEM_JACCARD_MAX
                if X.jaccard(gs[i], gs[j]) > lim:
                    return "jaccard"
        lex = self.lex_gap(stem, key, others)
        if lex is None:
            return "lexical"
        ugap = self.uniq_gap(stem, vec)
        if ugap is None:
            return "unique_feature"
        lex += ugap
        mismatch = sum(1 for v in vec[1:] for f in range(NF) if v[f] != vec[0][f])
        # ★ EX1b: 넷 가운데 하나만 다른 겉 특징의 수(정답이든 아니든) — 「하나만 양태 낱말이 없는 보기 고르기」·「하나만 다른 보기 빼고 고르기」 단서를 줄임
        uniq = sum(1 for f in range(NF) if sum(v[f] for v in vec) in (1, 3))
        rank = sum(1 for n in lens[1:] if n > k)
        ru = self.rank_used[stem]
        lo = min(ru[r] for r in range(4))
        # 발문 꼴(neg·pos)마다 겉 특징의 정답·오답 비율 차가 덜 벌어지는 조합(발문을 보는 모델이 「옳지 않은 것 = 양태 낱말 든 보기」를 배우지 않게)
        kh, nh, n = self.feat[stem]
        imb = 0.0
        for f in range(NF):
            kr = (kh[f] + vec[0][f]) / (n + 1)
            nr = (nh[f] + sum(v[f] for v in vec[1:])) / (3 * (n + 1))
            gap = abs(kr - nr)
            # ★ EX1b 겉 특징 관문: 발문 꼴마다 정답·오답 보기의 특징 비율 차가 GATE_TOL 을 넘게 벌어지는 조합은 버림(벌어진 차를 줄이는 조합은 받음) —
            # 거짓 보기만 갖는 겉 표지(반의어 앞쪽 낱말·「수 있다」 끝맺음·부정 걷어냄)가 몰려 판례 독립 자 0.42~0.47 이던 것
            if (
                n + 1 >= GATE_WARM
                and gap > GATE_TOL[stem]
                and n > 0
                and gap > abs(kh[f] / n - nh[f] / (3 * n))
            ):
                return "surface_gate"
            imb += gap
        return ru[rank] - lo, round(imb + lex, 6), uniq, mismatch

    def finish(
        self, stem: str, key_opt: Opt, others: list[Opt], group: X.Sent
    ) -> Item | str | None:
        """문항 하나 — 안 되면 None(다음 조합), 문항 글 경계에 걸리면 "blocked"(★ EX1b: 닻마다 경계 대조는 한 번 — 그 닻은 끝)."""
        # 같은 원 문장 넷으로 된 문항은 한 번만(재사용 상한 2 안에서도 같은 넷이 다시 뭉치면 같은 문항 id·거의 같은 문항이 됨 — 실데이터 건조 실행 record.id_unique)
        if frozenset(o.sent.origin.key for o in (key_opt, *others)) in self.seen:
            return None
        # ★ EX2 I1(§22.7 ⑥ · §22.32.2): 긍정 발문 거짓 셋이 같은 꼴·같은 바꾼 글이면 정답이 드러남 — 조합 포기(cue_reject 쪽)
        rid = X.item_cohere_reason(stem, [o.edit for o in (key_opt, *others)])
        if rid is not None:
            for kd in sorted({o.edit.kind for o in others if o.edit is not None}):
                self.o.cohere[kd][rid] += 1
            return None
        iid, opts, k = arrange(
            self.source, group.topic_key, stem, key_opt, others, self.seed, self.id_prefix
        )
        if (
            X.item_cue_reason([o.text for o in opts], k) is not None
        ):  # 순서와 무관한 같은 판정 — 안전 대조
            return None
        it = Item(iid, self.source, stem, group.topic_key, group.topic_text, group.family, opts, k)
        why, how = text_boundary(it, self.bd, self.seed)
        if how is not None:
            self.o.near_how[how] += 1
        if why is not None:
            self.o.item_dropped[why] += 1
            self.o.items_formed += 1
            return "blocked"
        return it

    def take(self, it: Item) -> None:
        self.o.items_formed += 1
        self.seen.add(frozenset(o.sent.origin.key for o in it.options))
        k = len(it.options[it.key].text)
        self.rank_used[it.stem_kind][sum(1 for o in it.options if len(o.text) > k)] += 1
        kh, nh, n = self.feat[it.stem_kind]
        iso = X.charge_isolated([o.text for o in it.options])
        lex = self.lex[it.stem_kind]
        vecs = [
            (*surface_vec(o.text), iso[i], len(o.text) >= LONG_CHARS, bool(X.charge_set(o.text)))
            for i, o in enumerate(it.options)
        ]
        order = [it.key] + [i for i in range(4) if i != it.key]
        uc = self.ucnt[it.stem_kind]
        ic = self.isoc[it.stem_kind]
        for i, o in enumerate(it.options):
            if iso[i]:
                ic[0] += o.edit is not None
                ic[1] += 1
        for fk, is_key in self.uniq_of([vecs[i] for i in order]):
            c = uc.setdefault(fk, [0, 0])
            c[0] += is_key
            c[1] += 1
        for i, o in enumerate(it.options):
            v = vecs[i]
            for f in range(NF):
                (kh if i == it.key else nh)[f] += v[f]
            false = o.edit is not None
            for w in X.lex_words(o.text):
                c = lex.setdefault(w, [0, 0])
                c[0 if false else 1] += 1
        self.feat[it.stem_kind] = (kh, nh, n + 1)
        for o in it.options:
            self.use[o.sent.nkey] += 1
            self.unit_items[o.sent.origin.unit] += 1
            if o.edit is not None:
                self.false_used.add(o.sent.nkey)

    def group(self, sents: list[X.Sent]) -> list[Item]:
        order = sorted(sents, key=lambda s: X.sha(f"exsel:{self.seed}:{s.origin.key}"))
        n = len(order)
        out: list[Item] = []
        # ★ EX1b: 긍정 발문 닻을 먼저(거짓 셋이 서로 다른 꼴이어야 해서 드문 꼴 — 양태 밖 — 을 먼저 씀), 그다음 부정 발문 닻 — 차례 안은 해시 순 그대로
        if sents and sents[0].family == "norm":
            passes = [
                [ai for ai in range(n) if stem_kind_of(order[ai], self.seed) == k]
                for k in ("pos", "neg")
            ]
        else:  # 판례는 꼴이 고루 있어(반의어·부정 걷어냄·죄명·양태·주체) 해시 순 그대로
            passes = [list(range(n))]
        for ai in (x for p in passes for x in p):
            a = order[ai]
            if not self.free(a):
                continue
            self.o.assembly["anchors"] += 1
            stem = stem_kind_of(a, self.seed)
            cands: list[X.Sent] = []
            win = (WINDOW_CASE if a.family == "case" else WINDOW) if stem == "neg" else POS_WINDOW
            for j in range(1, n):
                b = order[(ai + j) % n]
                if self.free(b) and b.origin.unit != a.origin.unit:
                    cands.append(b)
                    if len(cands) >= win:
                        break
            it = self._neg(a, cands) if stem == "neg" else self._pos(a, cands)
            if it is None:
                enough = len({c.origin.unit for c in cands}) >= 3
                self.o.assembly["cue_reject" if enough else "no_partner"] += 1
                continue
            self.take(it)
            out.append(it)
        return out

    def _pick(self, stem: str, a: X.Sent, combos: list[tuple[_OptF, list[_OptF]]]) -> Item | None:
        """점수 순으로 문항 단위 검사 — 문항 글 경계에 걸리면 그 닻은 끝(★ EX1b: 조합마다 근접 대조를 되풀이하지 않음)."""
        scored = []
        for i, (key, others) in enumerate(combos):
            sc = self.score(stem, key, others)
            if sc is not None:
                scored.append((sc, i))
        for _sc, i in sorted(scored):
            key, others = combos[i]
            it = self.finish(stem, key[0], [o[0] for o in others], a)
            if it == "blocked":
                return None
            if isinstance(it, Item):
                return it
        return None

    def _neg(self, a: X.Sent, cands: list[X.Sent]) -> Item | None:
        combos = []
        ao = self.opt(a, None)
        ft = FALSE_TRY_CASE if a.family == "case" else FALSE_TRY
        for f in [c for c in cands if self.free_false(c)][:ft]:
            pool = [c for c in cands if c is not f and c.origin.unit != f.origin.unit]
            for e in self.edits_for(f, [a, *pool]):
                fo = self.opt(f, e)
                # ★ EX1b: 참 보기 후보를 거짓 보기와 겉모양이 닮은 차례로(같은 겉 특징 수 많은 쪽 먼저, 같으면 해시 순) — 거짓 보기만 가진 겉 표지(반의어 낱말·끝맺음·죄명)가 정답 단서가 되지 않게
                # ★ EX1c: 바꾼 죄명이 든 참 후보를 맨 앞에(죄명 바꾸기는 바꾼 죄명이 문항 안 다른 보기에 나와야 함)
                need = e.to + "죄" if e.kind == "charge" else None
                trues = sorted(
                    pool,
                    key=lambda c, fv=fo[1], need=need: (
                        need is not None and need not in self.opt(c, None)[5],
                        -self.alike(c, fv),
                    ),
                )[:TRUE_TRY]
                for t1, t2 in combinations(trues, 2):
                    if t1.origin.unit != t2.origin.unit:
                        combos.append((fo, [ao, self.opt(t1, None), self.opt(t2, None)]))
        return self._pick("neg", a, combos)

    def edits_for(self, f: X.Sent, others: Sequence[X.Sent]) -> list[X.Edit]:
        """★ EX1c 문장 f 의 변형 가운데 이 문항 후보들과 맞는 것 — 죄명 바꾸기는 바꾼 죄명이 다른 후보 문장(원문)에 나오는 것만(차례 그대로)."""
        if not any(e.kind == "charge" for e in f.edits):
            return f.edits
        have: set[str] = set()
        for c in others:
            have |= self.opt(c, None)[5]
        return [e for e in f.edits if e.kind != "charge" or e.to + "죄" in have]

    def _pos(self, a: X.Sent, cands: list[X.Sent]) -> Item | None:
        """긍정 발문 — 거짓 셋은 서로 다른 변형 꼴(★ EX1b: 같은 꼴 거짓 ≤ 1, 특히 modal — 「양태 낱말 없는 보기 고르기」 단서)."""
        # 드문 꼴(양태 밖)이 든 문장을 앞에 — 거짓 셋이 서로 다른 꼴이 되려면 양태 밖 꼴이 둘 이상 있어야 함(차례 안에서는 해시 순 그대로)
        falses = sorted(
            (c for c in cands if self.free_false(c)),
            key=lambda c: not any(e.kind != "modal" for e in c.edits),
        )[:TRUE_TRY]
        # ★ EX1b: 정답(참) 보기 = 닻 + 창의 참 후보 몇(거짓 후보 밖) — 닻만 정답이면 정답 겉모양이 무작위라 거짓 셋(숫자·괄호가 많은 꼴)과 어긋남
        rest = [c for c in cands if c not in falses]
        if falses:
            # 거짓 후보들의 겉 특징 다수결과 닮은 참 후보를 앞에(★ EX1b — 위 _neg 와 같은 생각)
            fv = [self.opt(c, c.edits[0])[1] for c in falses]
            maj = tuple(sum(v[i] for v in fv) * 2 >= len(fv) for i in range(NFEAT))
            # ★ EX1c: 변형할 자리가 있는 참 문장(거짓 후보와 같은 꼴의 문장 — 기한·벌칙·양태 끝맺음)을 먼저 — 정답만 「변형 못 하는 꼴의 문장」이면
            # 그 낱말(「일 이내에」 없음 등)로 정답이 드러남(어휘 자 진단: 법령 긍정 발문)
            rest.sort(key=lambda c: (not c.edits, -self.alike(c, maj)))
        keys = [a] + rest[:POS_KEY_EXTRA]
        combos = []
        for c3 in combinations(falses, 3):
            if len({c.origin.unit for c in c3}) != 3 or len({c.nkey for c in c3}) != 3:
                continue
            assigns = []
            for picks in product(
                *(self.edits_for(c, [x for x in (*c3, *keys) if x is not c]) for c in c3)
            ):
                # ★ EX1b: 긍정 발문에는 「…수 없다→…수 있다」 부정 걷어냄을 쓰지 않음 — 참 정답 쪽에 「수 있다」 끝맺음이 드물어(판례) 거짓 표지가 됨(독립 자 0.05/0.15)
                if any(e.kind == "neg_drop" and e.to == "있다" for e in picks):
                    continue
                # ★ EX1c: 「같은 꼴 거짓 ≤ 1」은 양태만(조율자 처분 §22.19 ② (a)) — 다른 꼴은 둘·셋도 받음(서로 다른 문장이므로 거짓 글은 다름)
                # ★ EX1c 눈 확인: 주체 바꾸기도 문항 안 하나만 — 둘·셋이면 거짓 보기 주어가 모두 같은 이름(「법원은」)이 되고 참 보기만 다른
                # 주어라 「주어가 혼자 다른 보기 고르기」로 풀림(법령 긍정 발문 표본)
                if all(sum(1 for e in picks if once_kind(e) == k) <= 1 for k in POS_KIND_ONCE):
                    assigns.append([self.opt(c, e) for c, e in zip(c3, picks, strict=True)])
                    if len(assigns) >= POS_ASSIGN_MAX:
                        break
            for k in keys:
                if k.origin.unit in {c.origin.unit for c in c3} or k.nkey in {c.nkey for c in c3}:
                    continue
                ko = self.opt(k, None)
                combos += [(ko, fs) for fs in assigns]
        return self._pick("pos", a, combos)


def qa_question(it: Item, seed: int) -> str:
    return (
        stem_text(it, seed)
        + "\n\n"
        + "\n".join(f"{X.LETTERS[i]}. {o.text}" for i, o in enumerate(it.options))
    )


def text_boundary(it: Item, bd: B.Boundary, seed: int) -> tuple[str | None, str | None]:
    """문항 글 경계(B3 파생 → B4 근접 → B7 파생) — 발문 + 보기 넷(meta.qa 와 같은 재료)."""
    q = qa_question(it, seed)
    ans = it.options[it.key].text
    keys = NH.derived_keys(q, ans, None)
    if any(k in bd.block_keys for k in keys):
        return "blocklist", None
    # ★ EX1b: 근접 대조 글 = 주제 + 보기 넷(near_question) — 봉인 기출의 같은 틀 글 탓 적중(판례 탐침 96%·법령 71 건 모두 발문 탓)을 없앰
    stem = near_question(it.family, stem_text(it, seed))
    opts = [o.text for o in it.options]
    mk = (stem, tuple(opts))
    r = bd.near_memo.get(mk)
    if r is None:
        r = bd.near_memo[mk] = NH.near_check(
            stem,
            opts,
            bd.near,
            short_min_words=bd.short_min_words,
            answer_token_vocab=bd.answer_token_vocab,
        )
    if r.near:
        return "eval_similar", r.how
    if bd.gen_keys is not None and any(k in bd.gen_keys for k in keys):
        return "blocklist_gen", None
    return None, None


# ───────────────────────────── 응답 ─────────────────────────────


def render_user(it: Item, seed: int) -> str:
    return qa_question(it, seed) + D.RL_TAIL


def _basis(o: Opt) -> str:
    s = o.sent
    if s.family == "norm":
        return f"(근거: {s.law} {s.loc})"
    if s.family == "text":  # ★ EG1 교재(law 칸 = 책 이름)·매뉴얼(빈 칸) — 틀 판 ex-resp-2
        return f"(근거: 경찰대학 교재 「{s.law}」)" if s.law else "(근거: 경찰 업무 매뉴얼)"
    return "(근거: 판례)"


def render_assistant(it: Item) -> str:
    """결정적 풀이(틀 판 ex-resp-1 — §22.8): 보기 차례대로 한 줄씩 · 결론 · 마지막 줄 답."""
    lines = []
    for i, o in enumerate(it.options):
        lt = X.LETTERS[i]
        if o.edit is None:
            lines.append(f"{lt}. 옳은 설명이다. {_basis(o)}")
        elif o.sent.family == "norm":
            lines.append(
                f"{lt}. 틀린 설명이다. 원문은 「{o.sent.text}」이다. 「{o.edit.to}」{CF.subj(o.edit.to)} 아니라 「{o.edit.frm}」이다. {_basis(o)}"
            )
        else:
            lines.append(f"{lt}. 틀린 설명이다. 원문은 「{o.sent.text}」이다. {_basis(o)}")
    head = "가장 적절하지 않은 것은" if it.stem_kind == "neg" else "가장 적절한 것은"
    lines.append(f"따라서 {head} {X.LETTERS[it.key]}이다.")
    lines.append(f"답: {X.LETTERS[it.key]}")
    return "\n".join(lines)


def record(it: Item, seed: int) -> dict[str, Any]:
    k = it.options[it.key]
    o = k.sent.origin
    return {
        "id": it.id,
        "task_name": X.TASK_NAME,
        "messages": [
            {"role": "user", "content": render_user(it, seed)},
            {"role": "assistant", "content": render_assistant(it)},
        ],
        "meta": {
            "source": it.source,
            "source_doc_id": o.doc_id,
            "unit_key": o.unit_key,
            "group_id": f"doc:{o.doc_id}",
            "split": "train",
            "rule_version": X.ITEM_VERSION,
            "qa": {"question": qa_question(it, seed), "answer": k.text},
            "task": {
                "family": it.family,
                "form": "mcq",
                "share_tags": [X.SHARE_TAG],
                "evidence_span": None,
            },
            "qa_ref": None,
            "context": None,
            "exposure_key": f"{o.doc_id}#{o.unit_key or ''}",
            "exam": {
                "stem_kind": it.stem_kind,
                "topic_key": it.topic_key,
                "key": X.LETTERS[it.key],
                "options": [
                    {
                        "letter": X.LETTERS[i],
                        "text": op.text,
                        "truth": op.truth,
                        "origin": {
                            "doc_id": op.sent.origin.doc_id,
                            "unit_key": op.sent.origin.unit_key,
                            "start": op.sent.origin.start,
                            "end": op.sent.origin.end,
                        },
                        "edit": op.edit.as_json() if op.edit is not None else None,
                    }
                    for i, op in enumerate(it.options)
                ],
                "rules": dict(X.RULES),
            },
        },
    }


# ───────────────────────────── 산출 단위 단서 ─────────────────────────────


def cue_stats(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """§22.7 산출 단위 잼 — 레코드(meta.exam)에서. 사후 검사 exam.cue_balance 와 measure 가 같은 함수를 씀."""
    n = len(items)
    pos = Counter()
    kn = kd = on = od = 0
    kl = ks = 0
    tok_n: Counter[str] = Counter()
    tok_k: Counter[str] = Counter()
    feats = []
    stems: list[str] = []
    lexi: list[tuple[list[str], int, str, str, str]] = []
    for r in items:
        ex = r["meta"]["exam"]
        texts = [o["text"] for o in ex["options"]]
        key = X.LETTERS.index(ex["key"])
        eks = sorted({str(o["edit"]["kind"]) for o in ex["options"] if o.get("edit")})
        kind = (eks[0] if eks else "-") if ex["stem_kind"] == "neg" else "pos"
        lexi.append((texts, key, str(ex["stem_kind"]), str(ex["topic_key"]), kind))
        pos[ex["key"]] += 1
        for i, t in enumerate(texts):
            ng, dg = X.neg_count(t) > 0, X.has_digit(t)
            if i == key:
                kn += ng
                kd += dg
            else:
                on += ng
                od += dg
            for w in X.tokens_in(t):
                tok_n[w] += 1
                tok_k[w] += i == key
        lens = [len(t) for t in texts]
        kl += lens[key] == max(lens)
        ks += lens[key] == min(lens)
        feats.append((str(r["id"]), X.surface_features(texts), key))
        stems.append(str(ex["stem_kind"]))
    # ★ EX1b: 발문 꼴(neg·pos)별 겉모양 기준선 — 발문을 보는 모델은 꼴마다 다른 단서를 배울 수 있음(pos 에서 「양태 낱말 없는 보기 고르기」 56.8%)
    by_stem = {
        k: {
            "n": sum(1 for x in stems if x == k),
            "surface_baseline": X.surface_baseline(
                [f for f, x in zip(feats, stems, strict=True) if x == k]
            ),
        }
        for k in ("neg", "pos")
    }
    # ★ EX1c 어휘 학습 자(data-engineer 자 이식) — 발문 꼴별 · 꼴별
    lexical = X.lexical_ruler(lexi)
    for k in (
        "neg",
        "pos",
    ):  # 사후 검사가 이 발문 꼴을 판정했나(꼴 문항 surface_stem_min 이상 — 기록 수 400 과 무관)
        lexical[k]["judged"] = lexical[k]["n"] >= X.EX_CUE_V1["surface_stem_min"]
    if n == 0:
        return {"n": 0, "key_positions": dict.fromkeys(X.LETTERS, 0), "neg_parity": None, "num_parity": None,
                "key_longest": None, "key_shortest": None, "tokens": {}, "surface_baseline": None, "by_stem": by_stem,
                "lexical": lexical}  # fmt: skip
    return {
        "n": n,
        "key_positions": {L: int(pos.get(L, 0)) for L in X.LETTERS},
        "neg_parity": round(abs(kn / n - on / (3 * n)), 6),
        "num_parity": round(abs(kd / n - od / (3 * n)), 6),
        "key_longest": round(kl / n, 6),
        "key_shortest": round(ks / n, 6),
        "tokens": {
            w: {"options": int(tok_n[w]), "key_share": round(tok_k[w] / tok_n[w], 6)}
            for w in X.EX_CUE_TOKENS_V1
            if tok_n[w]
        },
        "surface_baseline": X.surface_baseline(feats),
        "by_stem": by_stem,
        "lexical": lexical,
    }


def cue_problems(st: Mapping[str, Any]) -> list[str]:
    """exam.cue_balance — 기록 400 이상일 때만 판정(그 아래는 measure 보고만). ★ EX1c 어휘 학습 자는 기록 수와 무관하게 발문 꼴 문항
    surface_stem_min 이상이면 판정(법령 run 이 판례 run × 1.5 로 잘려 400 아래여도 큰 발문 꼴은 판정 — 조율자 처분 「넘으면 그 꼴 산출 실패」)."""
    c = X.EX_CUE_V1
    lex = lexical_problems(st)
    if st.get("n", 0) < c["min_records"]:
        return lex
    out = []
    n = st["n"]
    for lt, v in st["key_positions"].items():
        share = v / n
        if not c["key_share"][0] <= share <= c["key_share"][1]:
            out.append(f"정답 자리 {lt} 몫 {share:.3f} 이(가) 문턱 {c['key_share']} 밖")
    if st["neg_parity"] > c["neg_parity_max"]:
        out.append(f"부정 표지 균형 {st['neg_parity']:.3f} > {c['neg_parity_max']}")
    if st["num_parity"] > c["num_parity_max"]:
        out.append(f"숫자 유무 균형 {st['num_parity']:.3f} > {c['num_parity_max']}")
    for k in ("key_longest", "key_shortest"):
        lo, hi = c[k]
        if not lo <= st[k] <= hi:
            out.append(
                f"정답이 가장 {'긴' if k == 'key_longest' else '짧은'} 보기인 몫 {st[k]:.3f} 이(가) 문턱 ({lo}, {hi}) 밖"
            )
    for w, v in st["tokens"].items():
        if (
            v["options"] >= c["token_min_options"]
            and abs(v["key_share"] - 0.25) > c["token_dev_max"]
        ):
            out.append(
                f"낱말 단서 「{w}」 든 보기의 정답 몫 {v['key_share']:.3f}(보기 {v['options']}) — |몫 − 0.25| > {c['token_dev_max']}"
            )
    sb = st.get("surface_baseline")
    if sb is not None and sb > c["surface_max"]:
        out.append(f"겉모양 기준선 정확도 {sb:.3f} > {c['surface_max']}")
    for k, v in (st.get("by_stem") or {}).items():
        b = v.get("surface_baseline")
        if v.get("n", 0) >= c["surface_stem_min"] and b is not None and b > c["surface_max"]:
            out.append(
                f"발문 꼴 {k} 의 겉모양 기준선 정확도 {b:.3f} > {c['surface_max']}(문항 {v['n']})"
            )
    return out + lex


def lexical_problems(st: Mapping[str, Any]) -> list[str]:
    """★ EX1c 어휘 학습 자 문턱 — 발문 꼴 문항 surface_stem_min 이상인 꼴만."""
    c = X.EX_CUE_V1
    out = []
    lx = st.get("lexical") or {}
    for k in ("neg", "pos"):
        v = lx.get(k) or {}
        a = v.get("accuracy")
        if v.get("n", 0) >= c["surface_stem_min"] and a is not None and a > c["lexical_max"]:
            out.append(
                f"발문 꼴 {k} 의 어휘 학습 자 정확도 {a:.3f} > {c['lexical_max']}(문항 {v['n']} — 보기 낱말만으로 정답이 드러남)"
            )
    return out


def subject_select(
    items: list[Item], subj: Subjects, n_max: int | None, o_: ExamBuilt
) -> list[Item]:
    """★ EX1b 과목 몫 — 민사·상사 법령 문항을 몫 상한 안으로(문항 id sha256 순), 양 상한이 있으면 (우선 → 그 밖 → 민사·상사, sha256) 차례로 자름."""
    civil = sorted((it for it in items if subj.tier(it) == 2), key=lambda it: X.sha(it.id))
    rest = [it for it in items if subj.tier(it) != 2]
    sh = subj.civil_share_max
    cap = len(civil) if sh >= 1.0 else int(sh * len(rest) / (1.0 - sh) + 1e-9)
    drop = {it.id for it in civil[cap:]}
    o_.item_dropped["subject_quota"] += len(drop)
    kept = [it for it in items if it.id not in drop]
    if n_max is not None and len(kept) > n_max:
        keep = {it.id for it in sorted(kept, key=lambda it: (subj.tier(it), X.sha(it.id)))[:n_max]}
        o_.item_dropped["max_items"] += len(kept) - len(keep)
        kept = [it for it in kept if it.id in keep]
    return kept


def balance_negation(items: list[Item], seed: int, o_: ExamBuilt) -> list[Item]:
    """부정 표지 균형(§22.7 ②) — 넘치면 neg_drop 보기를 쓰는 문항을 해시 순으로 덜어 냄(덜어 내면 균형이 나아지는 문항만)."""
    if len(items) < X.EX_CUE_V1["min_records"]:
        return items
    kn = sum(X.neg_count(it.options[it.key].text) > 0 for it in items)
    on = sum(
        X.neg_count(o.text) > 0 for it in items for i, o in enumerate(it.options) if i != it.key
    )
    n = len(items)

    def par(kn: int, on: int, n: int) -> float:
        return abs(kn / n - on / (3 * n)) if n else 0.0

    drop: set[str] = set()
    cands = sorted(
        (it for it in items if "neg_drop" in it.kinds),
        key=lambda it: X.sha(f"excue:{seed}:{it.id}"),
    )
    for it in cands:
        if par(kn, on, n) <= X.EX_CUE_V1["neg_parity_max"] or n - 1 < X.EX_CUE_V1["min_records"]:
            break
        dk = X.neg_count(it.options[it.key].text) > 0
        do = sum(X.neg_count(o.text) > 0 for i, o in enumerate(it.options) if i != it.key)
        if par(kn - dk, on - do, n - 1) < par(kn, on, n):
            kn, on, n = kn - dk, on - do, n - 1
            drop.add(it.id)
    o_.item_dropped["cue_balance"] += len(drop)
    return [it for it in items if it.id not in drop]


# ───────────────────────────── build ─────────────────────────────


def build(
    ein: ExamIn,
    bd: B.Boundary,
    review: Review,
    *,
    seed: int,
    limit: int | None,
    max_items: int | None,
    input_is_sample: bool,
    subjects: Subjects | None = None,
    in_force_on: str | None = None,
) -> ExamBuilt:
    o = ExamBuilt()
    src = source_of(ein.docs)
    if src not in SOURCES:
        return o
    family = SOURCES[src]
    docs = sorted(ein.docs, key=lambda d: str(d["id"]))
    took, o.sample = BL.sample_docs(docs, limit, input_is_sample)
    take = {str(d["id"]) for d in took} if limit is not None else None
    if family == "norm":
        cands, ecs, per_art = law_material(ein, bd, o, take, seed, in_force_on)
        cands = rule_select(cands, ein, ecs, o, in_force_on)
    else:
        cands, ecs, per_art = prec_material(ein, bd, o, take, seed)  # type: ignore[assignment]
    texts = {did: ec.text for did, ec in ecs.items()}
    # ★ EX1c: 참 문장 후보의 주어 빈도(주체 바꾸기가 고를 이름의 무게 — 참에 안 나오는 이름 금지)
    afreq = Counter(n for c in cands for n in X.subject_names(c.text))
    for ec in ecs.values():
        ec.agent_freq = afreq
    sents: list[X.Sent] = []
    for c in cands:
        ec = ecs[c.ec_key]
        if family == "norm":
            arts = per_art[c.ec_key]  # type: ignore[index]
            body = arts.get(c.origin.unit_key or "", "")
            ec.scope = body
            ec.art_key = c.origin.unit_key
            nb = X.nz(body)
            blob = arts["__blob__"]
            # 다른 조 본문(구성요건 대조) — 문서 전체 글에서 이 조 글을 뺀 셈으로 판정(문서 글이 크니 이은 글을 다시 짓지 않음)
            ec.other_arts_blob = _OtherArts(blob, nb)  # type: ignore[assignment]
        else:
            # ★ EX1e: 죄명 풀은 문장 주제(조) 단위(prec_material 셋째 값) — 한 문서의 문장이 서로 다른 조를 주제로 할 수 있음
            ec.topic_charges = per_art.get(c.topic_key, frozenset())  # type: ignore[assignment]
        coh: dict[str, dict[str, int]] = {}
        edits, why = X.sentence_edits(c.origin, ec.text, family, ec, seed, coh)
        for k, hs in coh.items():
            o.cohere[k].update(hs)
        for k in X.EDITS_OF[family]:
            o.edit_tried[k] += 1
            if k in why:
                o.edits[k][why[k]] += 1
                if why[k] == X.COHERE_DROP:
                    o.cohere_exhausted[k] += 1
            else:
                o.edit_ok[k] += 1
        sents.append(
            X.Sent(c.origin, c.text, family, c.topic_key, c.topic_text, c.law, c.loc, edits, why)
        )
    groups: dict[str, list[X.Sent]] = defaultdict(list)
    for s in sents:
        groups[s.topic_key].append(s)
    vc = Counter(w for s in sents for w in X.lex_words(s.text))
    vocab = frozenset(w for w, c in vc.items() if c >= X.LEX_MIN_DF)
    asm = _Assembler(src, seed, texts, bd, o, vocab)
    pre: list[Item] = []
    for tk in sorted(groups):
        g = groups[tk]
        if len({s.origin.unit for s in g}) < 4:
            o.sent_dropped["group_too_small"] += len(g)
            continue
        o.sent_usable += len(g)
        pre += asm.group(g)
    o.assembly["sentences_used"] = len(asm.use)
    subj = subjects or Subjects()
    # 과목 몫은 관문 앞에서 한 번(검수 시트 = 산출 분포) · 관문 뒤 양 상한에서 한 번 더(관문이 뺀 뒤에도 몫 상한 안)
    o.pre_gate = sorted(subject_select(pre, subj, None, o), key=lambda it: it.id)
    # 검수 관문 — 채택된 꼴의 거짓 보기만(§22.9 ②)
    kept: list[Item] = []
    for it in o.pre_gate:
        ks = set(it.kinds)
        if ks <= review.adopted:
            kept.append(it)
        elif review.status == "pending" or not (ks & review.failed):
            o.item_dropped["review_pending"] += 1
        else:
            o.item_dropped["review_failed"] += 1
    kept = balance_negation(kept, seed, o)
    kept = subject_select(kept, subj, max_items, o)
    o.items = kept
    o.subjects = subj
    o.records = sorted((record(it, seed) for it in kept), key=lambda r: r["id"])
    return o


class _OtherArts(str):
    """다른 조 본문에 글이 있나(`in`) — 문서 전체 정규화 글의 출현 수 > 이 조 본문 안 출현 수."""

    def __new__(cls, blob: str, own: str) -> _OtherArts:
        obj = super().__new__(cls, blob)
        obj._own = own  # type: ignore[attr-defined]
        return obj

    def __contains__(self, x: object) -> bool:
        s = str(x)
        return str.count(self, s) > self._own.count(s)  # type: ignore[attr-defined]


# ───────────────────────────── measures ─────────────────────────────


def measures(o: ExamBuilt, review: Review, family: str | None) -> dict[str, Any]:
    kinds = list(X.EDITS_OF.get(family or "", ()))
    recs = o.records
    counts = {
        "stem_kind": {
            k: sum(1 for r in recs if r["meta"]["exam"]["stem_kind"] == k) for k in ("neg", "pos")
        },
        "edit_kind": {
            k: sum(
                1
                for r in recs
                for op in r["meta"]["exam"]["options"]
                if (op["edit"] or {}).get("kind") == k
            )
            for k in kinds
        },
        "family": {
            f: sum(1 for r in recs if r["meta"]["task"]["family"] == f) for f in ("norm", "case")
        },
        "records": len(recs),
        # ★ EX1c 법령 문항 상한(법령 run 이 판례 run 산출을 받을 때 examcmd 가 채움 — 아니면 null = 적용 안 함)
        "law_cap": None,
    }
    sent_drops = {n: int(o.sent_dropped.get(n, 0)) for n in SENT_DROPS}
    edit_names = {k: X.EDIT_DROPS[k] + X.EDIT_COMMON_DROPS for k in kinds}
    ledger = {
        "docs": dict(sorted(o.docs.items())),
        "sentences": {
            "in": o.sent_found,
            "out": o.sent_usable,
            "dropped": sent_drops,
        },
        "edits": {
            k: {
                "tried": int(o.edit_tried.get(k, 0)),
                "ok": int(o.edit_ok.get(k, 0)),
                "dropped": {n: int(o.edits.get(k, Counter()).get(n, 0)) for n in edit_names[k]},
            }
            for k in kinds
        },
        "assembly": {
            k: int(o.assembly.get(k, 0))
            for k in ("anchors", "cue_reject", "no_partner", "sentences_used")
        },
        "items": {
            "in": o.items_formed,
            "pre_gate": len(o.pre_gate),
            "out": len(recs),
            "dropped": {n: int(o.item_dropped.get(n, 0)) for n in ITEM_DROPS},
        },
        "marked_why": dict(sorted(o.marked_why.items())),
        "near_how": dict(sorted(o.near_how.items())),
        # ★ EG1 판례 변경 목록 요약(판례 run 만 — 목록 전체는 logs/overruled.jsonl)
        "overruled": o.overruled.summary() if o.overruled is not None else None,
        # ★ EX3 규칙판 참 문장 고르기(법령 run 만 — 판례 run = null): R1 으로 뺀 문장(sentences.dropped.not_self_contained 에 든 몫) ·
        # R2 로 뺀 문장 · 출제 범위 문서의 조 상태별 조 수(other_law_proviso = 다른 법률 부칙의 단서를 두고 본문 날로 정한 조 — 덧셈)
        "item_select": (
            {
                "not_self_contained": int(o.select.get("not_self_contained", 0)),
                "article_not_in_force": int(o.sent_dropped.get("article_not_in_force", 0)),
                "articles": {
                    k: int(o.in_force.get(k, 0)) for k in (*X.IN_FORCE_STATES, "other_law_proviso")
                },
            }
            if family == "norm"
            else None
        ),
    }
    st = cue_stats(recs)
    lens = sorted(len(op["text"]) for r in recs for op in r["meta"]["exam"]["options"])
    reuse = Counter()
    seen = Counter(op_key(op) for r in recs for op in r["meta"]["exam"]["options"])
    for v in seen.values():
        reuse[str(min(v, 2))] += 1
    # ★ EX1b: 같은 거짓 보기 글이 두 문항 이상에 나온 수(재사용 0 이 규칙 — 0 이어야 함)
    fl = Counter(
        X.nz(op["text"])
        for r in recs
        for op in r["meta"]["exam"]["options"]
        if op["edit"] is not None
    )
    false_repeat = sum(1 for v in fl.values() if v > 1)
    return {
        "trainset.exam.counts": counts,
        "trainset.exam.ledger": ledger,
        "trainset.exam.choice_key_positions": st["key_positions"],
        "trainset.exam.cue": {
            k: st[k]
            for k in (
                "neg_parity",
                "num_parity",
                "key_longest",
                "key_shortest",
                "tokens",
                "surface_baseline",
                "by_stem",
                "lexical",
            )
        }
        | {"n": st["n"], "judged": st["n"] >= X.EX_CUE_V1["min_records"]},
        "trainset.exam.option_chars": {
            "p10": lens[len(lens) // 10] if lens else None,
            "p50": lens[len(lens) // 2] if lens else None,
            "p90": lens[min(len(lens) - 1, len(lens) * 9 // 10)] if lens else None,
            "mean": round(sum(lens) / len(lens), 2) if lens else None,
        },
        "trainset.exam.reuse": {"1": int(reuse.get("1", 0)), "2": int(reuse.get("2", 0))}
        | {"false_repeat": false_repeat},
        "trainset.exam.subjects": subject_stats(o),
        "trainset.exam.review": {
            "status": review.status,
            "adopted": sorted(review.adopted),
            "failed": sorted(review.failed),
            "pending": sorted(set(kinds) - set(review.adopted) - set(review.failed)),
        }
        | dict(review.info),
        "trainset.rule_version": dict(X.RULES),
        "trainset.ledger": _closure_ledger(o),
        # ★ EX2(§22.32.2): 한 문장 안 모순 금지 — 꼴 → 규칙 → 걸린 후보 수(0 도 「재어 보니 0」). 문장 규칙(C·V·P·A·T·N)은 법령 run 의 다섯 꼴만 보므로
        # 그 밖(판례 run · modal·charge)은 칸을 두지 않음(재지 않음 ≠ 0) · I1 은 문항 단위라 모든 꼴. cohere_exhausted = 후보가 모두 걸린 문장 수(판례 run = null)
        "trainset.exam.cohere": {
            k: {
                r: int(o.cohere.get(k, Counter()).get(r, 0))
                for r, rule in X.EX_COHERE_V1.items()
                if r == "I1" or (family == "norm" and k in rule.kinds)
            }
            for k in kinds
        },
        "trainset.exam.cohere_exhausted": (
            {k: int(o.cohere_exhausted.get(k, 0)) for k in kinds if k in X.COHERE_KINDS}
            if family == "norm"
            else None
        ),
    }


def subject_stats(o: ExamBuilt) -> dict[str, Any]:
    """★ EX1b 과목 분포 — 산출 문항의 주제 법령별 수 · 몫 층(우선·그 밖·민사상사) · 민사상사 몫."""
    subj = o.subjects or Subjects()
    laws = Counter(subj.law_of(it) for it in o.items)
    tiers = Counter(("priority", "other", "civil")[subj.tier(it)] for it in o.items)
    n = len(o.items)
    return {
        "tiers": {k: int(tiers.get(k, 0)) for k in ("priority", "other", "civil")},
        "civil_share": round(tiers.get("civil", 0) / n, 6) if n else None,
        "civil_share_max": subj.civil_share_max,
        "laws": dict(sorted(laws.items())),
    }


def op_key(op: Mapping[str, Any]) -> str:
    g = op["origin"]
    return f"{g['doc_id']}#{g['start']}-{g['end']}"


def _closure_ledger(o: ExamBuilt) -> dict[str, Any]:
    """trainset.ledger(닫힘 검사 대상) — 단위 = 문항(지어진 조합). in = out + Σdropped."""
    dropped = {n: int(o.item_dropped.get(n, 0)) for n in ITEM_DROPS}
    return {
        "unit": "문항(문항 단위 단서 검사를 지난 조합 — 문항 글 경계·검수 관문·부정 표지 균형·양 상한으로 빠진 것 포함)",
        "in": o.items_formed,
        "out": len(o.records),
        "dropped": dropped,
    }
