# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭·필요한 자리의 늦은 import·사람용 출력
"""문서 하나의 정제(판 2) — text 입력·md 입력·만든 문서(발췌·해설) 모두 같은 줄을 거친다(docs/tools/prep.md §17.3~§17.5).

순서: 0 쪽 정보(md) → 원천 줄 규칙(머리·쪽 번호·인쇄 줄) → 생각 구간 → 수식 구분자 → 1 표 → 2~6 → 6a → 7~12 → 13 PII → 14 게이트.
출력 한 줄 = {id, text, source, metadata, attributes{}, labels, page_spans}, 속성은 사이드카 몫이라 줄 안은 비움.
"""

from __future__ import annotations

import copy
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from . import hygiene as H
from . import pages as PG
from . import srules as SR
from . import tableconv as TC
from . import textrules as T
from .buf import Buf
from .params import PrepParams
from .regmod import Marks

QUALITY_UNJUDGED = "unjudged"
TIER_UNJUDGED = "U"
ANNEX_DOC_KINDS = frozenset({"law_annex", "admrul_annex"})
ATTR_NAMES = (
    "reserved_doc",
    "reserved_item",
    "table_digit_low",
    "page_digit_low",
    "form_table",
    "table_excluded",
    "table_cpt_excluded",
    "figure_excluded",
    "overlap_page",
    "spacing_fail_page",
    "think",
    "ad",
    "ad_strong",
    "context_dependent",
    "short_paragraph",
    "surrogate",
    "court_masked",
)
MD_RENDER = {"dialect": "md-v1", "renderer": "prep.md", "version": "2"}
COMMENTARY_RENDER = {"dialect": "md-v1", "renderer": "prep.commentary", "version": "2"}
ORIGIN_OK = (
    "human",
    "llm_permitted",
    "llm_assisted",
    "llm_prohibited",
    "synthetic",
    "machine_noise",
    "unknown",
)


@dataclass
class Run:
    params: PrepParams
    cx: H.Ctx
    source: str
    kind: str  # "text" | "md"
    marks: Marks
    digits: dict[str, list[dict[str, Any]]] | None = None
    overlap: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    ccl: frozenset[str] | None = None
    train_exclude: frozenset[str] = frozenset()
    exclude_docs: dict[str, str] = field(default_factory=dict)
    annex_keep: frozenset[str] = frozenset({"별표"})
    book: bool = False
    md_origin: str = "human"
    near_empty_exclude: bool = True
    ad_on: bool = False
    ad_keywords: tuple[str, ...] = ()
    join_dictionary: Any = None


@dataclass
class DocOut:
    rec: dict[str, Any]
    attrs: dict[str, list[list[Any]]]
    st: Counter[str]
    gate: H.Gate
    removed: dict[str, int]
    codes: dict[str, dict[str, int]]
    dropped: str | None = (
        None  # 내보내지 않은 문서의 사유 = empty_input_body | empty_body_after_clean (출력에 없음)
    )
    input_reason: str | None = (
        None  # 입력 본문이 처음부터 빈 md 문서의 변환 사유(triage.exclude_reason) — 장부 logs/dropped_docs.jsonl 용
    )


def _annex_reason(meta: dict[str, Any], keep: frozenset[str]) -> str | None:
    if meta.get("doc_kind") not in ANNEX_DOC_KINDS:
        return None
    gu = str((meta.get("src") or {}).get("별표구분") or "").strip() or "별표"
    return None if gu in keep else "annex_form"


def exclude_reason(
    rec: dict[str, Any], run: Run, *, jamo_unrestored: bool, regrouped: bool
) -> str | None:
    """제외 사유 하나 — 우선순위: 상류 표시 → excluded_from_train → conversion_loss → license_not_allowed → annex_form → jamo_unrestored → regrouped."""
    if run.params.train_enabled is False:
        return "excluded_from_train"
    if run.kind == "md":
        tri = rec.get("triage") or {}
        er = tri.get("exclude_reason")
        if er == "near_empty" and not run.near_empty_exclude:
            er = None
        if er:
            return str(er)
        if rec["id"][3:] in run.train_exclude:
            return "excluded_from_train"
        if run.exclude_docs.get(rec["id"]):
            return run.exclude_docs[rec["id"]]
        return "jamo_unrestored" if jamo_unrestored else None
    meta = rec["metadata"]
    er = (meta.get("triage") or {}).get("exclude_reason")
    if er:
        return str(er)
    if run.exclude_docs.get(rec["id"]):
        return run.exclude_docs[rec["id"]]
    if run.cx.rule.doc_license is not None:
        v = SR.get_path(meta, run.cx.rule.doc_license.field)
        if run.ccl is None or not isinstance(v, str) or v not in run.ccl:
            return "license_not_allowed"
    ar = _annex_reason(meta, run.annex_keep)
    if ar:
        return ar
    if jamo_unrestored:
        return "jamo_unrestored"
    return "regrouped" if regrouped else None


def _set_attr(attrs: dict[str, list[list[Any]]], name: str, s: int, e: int, n: int) -> None:
    s, e = max(0, min(s, n)), max(0, min(e, n))
    if e > s:
        attrs.setdefault(name, []).append([s, e, 1.0])


def _whole(attrs: dict[str, list[list[Any]]], name: str, n: int) -> None:
    attrs.setdefault(name, []).append([0, n, 1.0])


def _overlap_ranges(spec: str) -> list[tuple[int, int]]:
    out = []
    for part in (spec or "").replace(" ", "").split(","):
        if not part or part in ("-", "none"):
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            if a.isdigit() and b.isdigit():
                out.append((int(a), int(b)))
        elif part.isdigit():
            out.append((int(part), int(part)))
    return out


def process(
    rec: dict[str, Any],
    run: Run,
    *,
    regrouped: bool = False,
    created: str | None = None,
    qa_ref: str | None = None,
) -> DocOut:
    """한 문서를 정제한다. created ∈ {None, 'regroup', 'commentary'}(만든 문서 — 입력 metadata 를 그대로 옮기지 않음)."""
    st: Counter[str] = Counter()
    cx, p = run.cx, run.params
    doc_id = rec["id"]
    md_info: PG.MdInfo | None = None
    # 입력 본문이 처음부터 빈 문서 — 정제할 것이 없고 출력에 낼 수도 없음(text.nonempty)
    body_in = rec["md"] if run.kind == "md" and created is None else rec["text"]
    if not body_in.strip():
        reason = (rec.get("triage") or {}).get("exclude_reason") if run.kind == "md" else None
        return DocOut(
            {}, {}, st, H.Gate(), {}, {}, dropped="empty_input_body",
            input_reason=reason if isinstance(reason, str) else None,
        )  # fmt: skip
    if run.kind == "md" and created is None:
        buf, md_info = PG.build(
            rec,
            book=run.book,
            near_empty=int(p.near_empty_page_chars or 0),
            roles_mark=list(p.page_roles_mark or []),
            figure_policy=p.figure_policy,
            page_join=p.page_join,
            dictionary=run.join_dictionary,
        )
        for k, v in md_info.counters.items():
            st[k] += v
        meta_in: dict[str, Any] = {}
    else:
        buf = Buf(rec["text"])
        meta_in = rec["metadata"]
    n_in = len(buf.text)
    st["body_chars.in"] += len(rec["md"]) if run.kind == "md" and created is None else n_in
    # 원천 줄 규칙(쪽 정보가 없는 text 입력)
    if created is None and run.kind == "text":
        SR.apply_text_rules(buf, meta_in, cx, st)
    if cx.rule.think_markers and p.think_spans:
        SR.think_spans(buf, list(cx.rule.think_markers), st)
    if cx.math:
        SR.math_delimiters(buf)
    # 1 표
    tr = p.table_rules
    assert tr is not None
    sep = tr.multiline_cell_separator
    TC.convert_box_tables(
        buf,
        convert=p.box_tables == "normalize_to_gfm",
        sep=sep,
        st=st,
        cpt_by_outcome=tr.cpt_by_outcome,
    )
    for attr, s, e in TC.convert_html_tables(
        buf,
        H.fence_zones(buf.text),
        sep=sep,
        min_cells=tr.form_table_min_cells,
        empty_share=tr.form_table_empty_share,
        st=st,
        cpt_by_outcome=tr.cpt_by_outcome,
    ):
        buf.add_span(attr, s, e)
    # 2~6, 6a, 7~12
    H.run_steps(buf, cx, st)
    H.step_surrogate(buf, cx, doc_id, st)
    H.step_rest(buf, cx, st)
    # 13 PII
    masked = dict.fromkeys(p.pii_mask or [], 0)
    protected = dict.fromkeys(T.KEEP_CATEGORIES, 0)
    if masked:  # 가릴 범주가 없으면(설정 pii_mask = []) 탐지를 돌리지 않음 — 보호 구간으로 가리지 않은 수도 0
        spans, prot_n = T.detect(buf.text, p.pii_keep or [])
        for k, v in prot_n.items():
            protected[k] += v
        sur = [(s, e) for kind in ("surrogate", "court_masked") for s, e, _ in buf.spans(kind)]
        edits = []
        for s, e, c in spans:
            if c in masked and not any(s < b and a < e for a, b in sur):
                edits.append((s, e, T.marker(c)))
                masked[c] += 1
        buf.apply(edits)
    for k, v in masked.items():
        st[f"pii.{k}"] += v
    for k, v in protected.items():
        st[f"pii_protected.{k}"] += v
    # 최종 NFC(바뀔 일이 없어야 함 — 고정점 보장)
    H.step_nfc(buf, cx, st)
    st["normalize_reverted_lines"] = H.normalize_reverted_lines(buf)
    st["normalize_forced_lines"] = H.normalize_reverted_lines(buf, "normalize_forced")
    text = buf.text
    jam_left = bool(cx.restore_jamo and H._RX_CONJ.search(text))
    if jam_left:
        st["jamo_unrestored_docs"] += 1
    # 빈 본문 — 출력에 낼 수 없음(text.nonempty)
    if not text.strip():
        return DocOut({}, {}, st, H.Gate(), {}, {}, dropped="empty_body_after_clean")
    # 쪽 구간·쪽 속성
    page_spans: list[dict[str, Any]] = []
    attrs: dict[str, list[list[Any]]] = {}
    n = len(text)
    if md_info is not None and md_info.pages:
        page_spans = PG.page_spans(buf, md_info)
        _page_attrs(rec, run, md_info, page_spans, buf, attrs, st)
    for kind in (
        "form_table",
        "table_excluded",
        "table_cpt_excluded",
        "figure_excluded",
        "think",
        "surrogate",
        "court_masked",
    ):
        for s, e, _ in buf.spans(kind):
            _set_attr(attrs, kind, s, e, n)
    # 보존 표시
    for a in sorted(run.marks.doc.get(doc_id, ())):
        _whole(attrs, a, n)
    # 원천 규칙 표시
    nows = len("".join(text.split()))
    if cx.rule.short_paragraph_chars and nows < cx.rule.short_paragraph_chars:
        _whole(attrs, "short_paragraph", n)
    if (
        cx.rule.context_dependent
        and created == "commentary"
        and SR.has_phrase(text, cx.ts.context_phrases)
    ):
        _whole(attrs, "context_dependent", n)
        st["source_rules.context_dependent"] += 1
    if run.ad_on:
        hits, contact = SR.ad_counts(text, run.ad_keywords)
        am = p.ad_marking
        assert am is not None
        marked = hits >= am.keyword_hits_mark or (
            am.contact_lines_mark is not None and contact >= am.contact_lines_mark
        )
        if marked:
            _whole(attrs, "ad", n)
            st["ad_marked.ad"] += 1
        if hits >= am.keyword_hits_strong:
            _whole(attrs, "ad_strong", n)
            st["ad_marked.ad_strong"] += 1
    # 제외 사유·라벨
    if created is not None:
        er = "jamo_unrestored" if jam_left else None
    else:
        er = exclude_reason(rec, run, jamo_unrestored=jam_left, regrouped=regrouped)
    out_meta, page_basis = _metadata(rec, run, created, qa_ref)
    labels = {
        "quality_bucket": QUALITY_UNJUDGED,
        "relevance_tier": TIER_UNJUDGED,
        "exclude_reason": er,
        "page_basis": page_basis,
        "pii": {"rules": T.PII_RULES, "masked": masked},
    }
    out = {
        "id": doc_id,
        "text": text,
        "source": run.source if (run.kind == "md" or created) else rec["source"],
        "metadata": out_meta,
        "attributes": {},
        "labels": labels,
        "page_spans": page_spans,
    }
    # 휴리스틱 셈(고치지 않음 — 측정만)
    _heuristics(text, st)
    # 게이트
    gate = H.gate(
        text,
        cx,
        jamo_unrestored=jam_left,
        page_lines=md_info.part_lines if md_info is not None else None,
        page_spans=[(s["start"], s["end"]) for s in page_spans] if md_info is not None else None,
    )
    # 방언 검사는 출력 검사(typechecks)와 같은 조건 — render 가 md-v1 인 문서만
    md_v1 = ((out_meta or {}).get("render") or {}).get("dialect") == "md-v1"
    dialect = T.dialect_problems(text) if md_v1 else []
    if p.hygiene.gate_fail_drop_max_rate is not None and (sum(gate.chars.values()) or dialect):
        # D2-0372: 문서 하나의 드문 모양 때문에 원천 전체를 멈추지 않음 — 이 문서만 내보내지 않음
        for cls in H.GATE_CLASSES:
            st[f"gate_dropped_chars.{cls}"] += gate.chars.get(cls, 0)
        st["gate_dropped_chars.dialect"] += len(dialect)
        return DocOut({}, {}, st, H.Gate(), {}, {}, dropped="hygiene_gate_failed")
    for cls in H.GATE_CLASSES:
        st[f"gate_chars.{cls}"] += gate.chars.get(cls, 0)
        st[f"gate_items.{cls}"] += gate.items.get(cls, 0)
    for w, c in H.uppercase_angle(text, cx).items():
        st[f"uppercase_angle.{w}"] += c
    for w, c in H.kept_entities(text, cx).items():
        st[f"entities_kept.{w}"] += c
    st["body_chars.out"] += n
    st["docs.out"] += 1
    st[f"origin.{(out_meta or {}).get('origin_method') or 'human'}"] += 1
    if er:
        st[f"excluded.{er}"] += 1
    for k in ("header_lines", "page_number_lines", "print_stamp_lines"):
        if st.get(f"removed_lines.{k}"):
            st[f"source_rules_docs.{k}"] += 1
    if st.get("jamo_restored"):
        st["source_rules_docs.restore_jamo"] += 1
    if er == "license_not_allowed":
        st["source_rules_docs.doc_license"] += 1
    if er == "conversion_loss":
        st["source_rules_docs.exclude_docs"] += 1
    if er == "regrouped":
        st["source_rules_docs.regroup"] += 1
    if created == "commentary":
        st["source_rules_docs.commentary_from_qa"] += 1
    for a, rn in (
        ("overlap_page", "page_overlap_list"),
        ("table_digit_low", "table_digit_check"),
        ("page_digit_low", "table_digit_check"),
        ("short_paragraph", "short_paragraph_chars"),
        ("ad", "ad"),
        ("think", "think_markers"),
    ):
        if a in attrs and not st.get(f"_seen.{rn}"):
            st[f"source_rules_docs.{rn}"] += 1
            st[f"_seen.{rn}"] = 1
    for a in ("reserved_doc", "reserved_item"):
        if a in attrs:
            st[f"reserved_docs.{a}"] += 1
    if run.cx.rule.doc_license is not None and created is None:
        v = SR.get_path(rec["metadata"], run.cx.rule.doc_license.field)
        st[f"license_docs.{v if isinstance(v, str) else '(없음)'}"] += 1
    if any(k.startswith("mask_tag_items.") for k in st):
        st["source_rules_docs.mask_tags"] += 1
    removed, codes = _removed(st)
    for k in [k for k in st if k.startswith("_seen.")]:
        del st[k]
    return DocOut(out, attrs, st, gate, removed, codes)


def _metadata(
    rec: dict[str, Any], run: Run, created: str | None, qa_ref: str | None
) -> tuple[dict[str, Any], str | None]:
    if created == "commentary":
        return (
            {
                "doc_role": "corpus",
                "origin_method": rec["metadata"].get("origin_method"),
                "qa_ref": qa_ref,
                "render": dict(COMMENTARY_RENDER),
            },
            None,
        )
    if run.kind == "md":
        if created:  # 만든 md 문서는 없음(발췌는 text 원천 규칙)
            raise ValueError("md 입력에는 만든 문서가 없다")
        return (
            {
                "doc_role": "corpus",
                "origin_method": run.md_origin if run.md_origin in ORIGIN_OK else "unknown",
                "md_source_id": rec["source_id"],
                "book_id": rec["source_id"] if run.book else None,
                "render": dict(MD_RENDER),
                "extractor": rec.get("extractor"),
            },
            str(rec.get("page_basis") or "none"),
        )
    return rec["metadata"], None


def _page_attrs(
    rec: dict[str, Any],
    run: Run,
    info: PG.MdInfo,
    page_spans: list[dict[str, Any]],
    buf: Buf,
    attrs: dict[str, list[list[Any]]],
    st: Counter[str],
) -> None:
    n = len(buf.text)
    # spacing_fail 쪽
    for row, sp in zip(info.pages, page_spans, strict=True):
        if "spacing_fail" in row.flags:
            _set_attr(attrs, "spacing_fail_page", sp["start"], sp["end"], n)
    # 겹침 목록
    rule = run.cx.rule
    if rule.page_overlap_list is not None:
        base = rec["source_id"].rsplit("/", 1)[-1]
        ranges = run.overlap.get(base)
        if ranges:
            for row, sp in zip(info.pages, page_spans, strict=True):
                if any(a <= row.page <= b for a, b in ranges):
                    _set_attr(attrs, "overlap_page", sp["start"], sp["end"], n)
                    st["overlap_pages"] += 1
    # 표 숫자
    if rule.table_digit_check and run.digits is not None:
        dg = run.digits.get(rec["id"]) or []
        by_page = {int(x["page"]): x for x in dg}
        table_pages = {int(t["page"]) for t in rec.get("tables") or [] if t.get("page") is not None}
        tmin = float(run.params.table_rules.digit_recall_min)  # type: ignore[union-attr]
        tbl = buf.spans("_table")
        low_pages: set[int] = set()
        for row, sp in zip(info.pages, page_spans, strict=True):
            d = by_page.get(row.page)
            if d is None:
                continue
            r = d.get("recall")
            if r is None:
                st["table_digit_pages.unknown"] += 1
                continue
            st["table_digit_pages.judged"] += 1
            if r < tmin:
                if row.page in table_pages or any(
                    sp["start"] <= s < max(sp["end"], sp["start"] + 1) for s, _e, _ in tbl
                ):
                    st["table_digit_pages.table_digit_low"] += 1
                    low_pages.add(row.page)
                else:
                    st["table_digit_pages.page_digit_low"] += 1
                    _set_attr(attrs, "page_digit_low", sp["start"], sp["end"], n)
        if low_pages:
            for s, e, _ in tbl:
                pg = next(
                    (
                        row.page
                        for row, sp in zip(info.pages, page_spans, strict=True)
                        if sp["start"] <= s < max(sp["end"], sp["start"] + 1)
                    ),
                    None,
                )
                if pg in low_pages:
                    _set_attr(attrs, "table_digit_low", s, e, n)


def _removed(st: Counter[str]) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
    """문서 단위 흔적(`logs/removed_by_doc`) — 칸 이름은 measure 하위 키 이름."""
    removed: dict[str, int] = {}
    codes: dict[str, dict[str, int]] = {}

    def add(name: str, n: int) -> None:
        if n:
            removed[name] = removed.get(name, 0) + n

    for k, v in st.items():
        head, _, tail = k.partition(".")
        if head == "tags_removed":
            add("tags_removed_items", v)
        elif head == "entities":
            add("entities_unescaped_items", v)
        elif head == "char_map":
            add("char_map_chars", v)
        elif head == "surrogate_places" and tail not in (
            "deleted",
            "josa_mismatch",
            "hanja_paren_removed",
            "check_digit_broken",
            "skipped_protected",
        ):
            add("surrogate", v)
        elif head == "jamo_restored":
            add("jamo_restored_chars", v)
        elif head == "pua_removed":
            add("pua_removed_chars", v)
        elif head == "pua_mapped":
            add("pua_mapped_chars", v)
        elif head == "pua_top":
            codes.setdefault("pua_removed_chars", {})[tail] = v
        elif head == "control":
            add("control_removed_chars", v)
        elif head == "symbols_removed" and tail == "total":
            add("symbols_removed_chars", v)
        elif head == "symbols_top":
            codes.setdefault("symbols_removed_chars", {})[tail] = v
        elif head == "whitespace":
            add("whitespace_fixed_places", v)
        elif head == "gaps":
            add("sentence_gaps_inserted_places", v)
        elif head == "removed_chars":
            add("page_info_removed_chars", v)
    return removed, codes


def norm_nfc(x: Any) -> Any:
    if isinstance(x, str):
        return unicodedata.normalize("NFC", x)
    return x


def copy_meta(m: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(m)


_LETTER_SPACED = re.compile(r"(?<![가-힣])(?:[가-힣][ ]){3,}[가-힣](?![가-힣])")


def _heuristics(text: str, st: Counter[str]) -> None:
    """자간 벌어진 줄 수·한 음절 어절 비율(문서마다 — 분포는 히스토그램 칸으로 쌓음)."""
    n = sum(1 for ln in text.split("\n") if _LETTER_SPACED.search(ln))
    if n:
        st["letter_spaced.lines"] += n
        st["letter_spaced.docs"] += 1
    words = text.split()
    if len(words) >= 20:
        one = sum(1 for w in words if len(w) == 1 and "가" <= w <= "힣")
        st[f"spacing_hist.{min(int(one / len(words) * 20), 19)}"] += 1
        st["spacing_hist.docs"] += 1
