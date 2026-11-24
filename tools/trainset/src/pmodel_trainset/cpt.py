# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(B·BL·CF·D·NH)
"""`cpt` 의 몸 — 꼴 후보 → 규칙·단위당 상한 → 경계 B1~B7 → 조각 잇기 → `cpt_qa_jsonl` 레코드 · 장부 · measures(docs/tools/trainset.md §19).

순수 함수 `build(...)` — 같은 입력(학습 뷰 문서·원 정제 제외 표·잘린 자리·조각 표·경계 재료·파라미터)이면 같은 결과. 사후 검사 `trainset.cpt_rederive` 가 그대로 다시 부른다.
판정 순서(장부 이름이 걸리는 차례): 정제 제외(excluded_upstream) → 단위 열쇠 경계(B1 → B1′ → B2 → B3 id → B7 id — 준용 대상 조도) → 꼴 규칙(cptforms) →
단위당 상한(per_unit_cap — 경계 재료와 무관하게 고르려고 글 경계 앞) → 글 경계(B3 파생 → B4 근접 → B7 파생) → B5 표시 겹 → 조각(no_chunk·list_open).
"""

from __future__ import annotations

import difflib
import hashlib
from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import boundary as B
from . import build as BL
from . import cptdocs as CD
from . import cptforms as CF
from . import doctasks as D
from . import nearhash as NH

#: 장부 dropped 이름(고정 순서 — 값 0 도 「재어 보니 0」). 4지 새 꼴(D2-0679 ①)을 낼 때만 그 사유 셋을 뒤에 더함(옛 꼴만 내는 run 의 measures 바이트 그대로)
DROP_NAMES: tuple[str, ...] = B.BOUNDARY_DROPS + CF.RULE_DROPS


def drop_names(forms: Iterable[str]) -> tuple[str, ...]:
    return DROP_NAMES + (CF.CHOICE_DROPS if set(forms) & set(CF.CHOICE_FORMS) else ())


def rule_version_of(form: str) -> str:
    """레코드의 규칙 판 — 4지 새 꼴은 cpt-rule-2, 옛 꼴은 cpt-rule-1 그대로."""
    return CF.CHOICE_RULE_VERSION if form in CF.CHOICE_FORMS else CF.RULE_VERSION


#: 꼴 규칙이 읽는 문서 종류(조 구조 — 법령·행정규칙 본문). 부칙·별표 문서는 이 판의 꼴을 내지 않음
LAW_KINDS = frozenset(CF.NAME_FIELD)


def rule_kind(doc: Mapping[str, Any]) -> str | None:
    """문서 → 꼴 규칙 갈래 — "law"(조 구조 본문) · "prec"(판례) · "doc"(구조 적은 원천 — 행정규칙 첨부 포함) · "judgment"(AI Hub 판결류) · None(이 판의 꼴 없음:
    법령·행정규칙의 부칙·별표 문서, 판례 원천의 판례 아닌 문서)."""
    kind = (doc.get("metadata") or {}).get("doc_kind")
    src = str(doc.get("source"))
    if kind in LAW_KINDS:
        return "law"
    if src == "precedent":
        return "prec" if kind == "precedent" else None
    if src in ("law", "admrul"):
        # 행정규칙 첨부(hwp) — 문서 종류 칸 없음(㉠ admrul-hwp-md-clean). 부칙·별표 문서는 꼴 없음
        return "doc" if kind is None else None
    if src in CF.JUDGMENT_SOURCES:
        return "judgment"
    if src in CF.DOC_SOURCES:
        return "doc"
    return None


def doc_cands(
    doc: Mapping[str, Any], forms: set[str], seed: int, statute: Any, charges: Any = None
) -> list[CF.Cand] | None:
    """문서 하나 → 꼴 후보(갈래별 규칙). 이 판의 꼴이 없는 문서는 None. charges = 죄명 4지의 오답 풀(CD.ChargePool — 원천 run 전체에서 한 번)."""
    rk = rule_kind(doc)
    if rk == "law":
        return list(CF.law_doc_cands(doc, forms, seed))
    if rk == "prec":
        return list(CD.prec_doc_cands(doc, forms, seed, statute, charges))
    if rk in ("doc", "judgment"):
        return list(CD.doc_doc_cands(doc, forms, seed, judgment=rk == "judgment"))
    return None


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Chunk:
    start: int
    end: int
    id: str
    sha256: str


@dataclass
class CptIn:
    """build 재료 — 학습 뷰 문서(prepview train=True)·원 정제 제외 표·문서 → 조각(시작 순)·문서 → 학습 뷰가 잘라 낸 자리(뷰 좌표)."""

    docs: list[dict[str, Any]]
    orig_excluded: Mapping[str, str | None]
    chunks: Mapping[str, list[Chunk]]
    cuts: Mapping[str, list[int]] = field(default_factory=dict)
    #: 지운 구간을 다시 모아도 뷰 글과 바이트가 맞지 않아 원문·뷰 글 차이로 이음매를 센 문서 수(0 이 정상 — prepview 모음 규칙이 갈리면 늘어남)
    cut_fallback_docs: int = 0
    #: 판례 참조조문 참거짓의 거짓 값 대조 — statute(법령 정제 문서 학습 뷰)의 법령 색인(qatasks.StatuteIndex). 없으면 그 진술을 버림
    statute: Any = None


@dataclass
class CptBuilt:
    records: list[dict[str, Any]] = field(default_factory=list)
    found: Counter[str] = field(default_factory=Counter)
    dropped: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    near_how: Counter[str] = field(default_factory=Counter)
    near_owner: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    near_kept: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    marked_why: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    sample: dict[str, Any] | None = None
    #: 꼴 규칙을 읽은 문서(조 구조 문서 — 학습 뷰에 남은 것) 가운데 조각이 하나도 없는 문서 수
    chunks_missing_docs: int = 0
    docs_read: int = 0
    #: 학습 뷰가 구간을 잘라 낸 문서 수(이음매를 센 문서) · 그 가운데 원문·뷰 글 차이로 센 문서 수
    view_cut_docs: int = 0
    cut_fallback_docs: int = 0


def cut_points(original: str, view: str) -> list[int]:
    """학습 뷰가 원문에서 지운 구간이 뷰 글에서 남긴 자리(이음매) — 원문과 뷰 글의 차이에서(뷰 = 원문 − 구간들, prepview cut_spans)."""
    if original == view:
        return []
    sm = difflib.SequenceMatcher(None, original, view, autojunk=False)
    return sorted({j1 for tag, _i1, _i2, j1, _j2 in sm.get_opcodes() if tag != "equal"})


def chunk_at(chs: list[Chunk], at: int) -> Chunk | None:
    """근거 끝자리(at = evidence.end, 마지막 글자 at−1)를 담은 조각 — start < at ≤ end."""
    i = bisect_left([c.end for c in chs], at)
    if i < len(chs) and chs[i].start < at <= chs[i].end:
        return chs[i]
    return None


def chunk_of_start(chs: list[Chunk], pos: int) -> Chunk | None:
    for c in chs:
        if c.start <= pos < c.end:
            return c
    return None


def block_keys(question: str, answer: str, title: str | None, unit_key: str | None) -> list[str]:
    """차단목록 파생 층 열쇠 — 질문 · 질문 + 정답 · (단위 제목이 있으면) 제목 + 단위 열쇠(꼴과 무관한 (제목, 조) 짝 — §19.6 B3)."""
    keys = [NH.key_question(question), NH.key_question_answer(question, answer)]
    if isinstance(title, str) and title.strip() and unit_key:
        keys.append(NH.key_title_answer(title, unit_key))
    return keys


def record_block_keys(r: Mapping[str, Any]) -> list[str]:
    """레코드 → 차단목록 열쇠(소비자가 meta.qa·meta.unit_key 로 다시 짓는 것과 같은 재료)."""
    meta = r.get("meta") or {}
    qa = meta.get("qa") or {}
    return block_keys(
        str(qa.get("question", "")),
        str(qa.get("answer", "")),
        qa.get("title"),
        meta.get("unit_key"),
    )


def near_options(r: Mapping[str, Any]) -> list[str]:
    return [str(o) for o in (r.get("qa") or {}).get("options") or []]


def fact_key(doc_id: str, c: CF.Cand, text: str) -> str:
    fact = text[c.ev[0] : c.ev[1]] if c.form in CF.STATEMENT_FORMS else c.answer
    return f"{doc_id}|{NH.norm(fact)}"


def record(c: CF.Cand, text: str, ch: Chunk) -> dict[str, Any]:
    judged, two_hop = CF.CPT_FORMS_V1[c.form]
    qa: dict[str, Any] = {"form": c.form, "question": c.question, "answer": c.answer}
    if c.options is not None:
        qa["options"] = list(c.options)
        qa["key"] = c.key
    qa["evidence"] = {"text": text[c.ev[0] : c.ev[1]], "start": c.ev[0], "end": c.ev[1]}
    if c.target is not None:
        qa["target"] = {"start": c.target[0], "end": c.target[1]}
    mqa: dict[str, Any] = {"question": c.question, "answer": c.answer}
    if c.title is not None:
        mqa["title"] = c.title
    return {
        "id": c.rid,
        "qa": qa,
        "flags": {"judged_task_like": judged, "structural_2hop": two_hop, "model_generated": False},
        "attach": {"doc_id": c.doc_id, "chunk_id": ch.id, "chunk_sha256": ch.sha256, "at": c.ev[1]},
        "meta": {
            "source": c.source,
            "source_doc_id": c.doc_id,
            "unit_key": c.unit_key,
            "group_id": f"doc:{c.doc_id}",
            "split": "train",
            "rule_version": rule_version_of(c.form),
            "exposure_key": f"{c.doc_id}#{c.unit_key or ''}",
            "fact_key": fact_key(c.doc_id, c, text),
            "qa": mqa,
        },
    }


def _cap(cands: list[CF.Cand], why: dict[str, str | None]) -> None:
    """단위당 상한 — (문서, 단위, 꼴)마다 아직 남은 후보를 레코드 id 해시 순 앞 PER_UNIT_MAX 개만."""
    groups: dict[tuple[str, str | None, str], list[CF.Cand]] = defaultdict(list)
    for c in cands:
        if why[c.rid] is None:
            unit = c.cap_unit if c.cap_unit is not None else c.unit_key
            groups[(c.doc_id, unit, c.form)].append(c)
    for cs in groups.values():
        for c in sorted(cs, key=lambda c: sha(f"cap:{c.rid}"))[CF.PER_UNIT_MAX :]:
            why[c.rid] = "per_unit_cap"


def build(
    cin: CptIn,
    bd: B.Boundary,
    forms: list[str],
    *,
    seed: int,
    limit: int | None,
    input_is_sample: bool,
) -> CptBuilt:
    o = CptBuilt()
    o.view_cut_docs = len(cin.cuts)
    o.cut_fallback_docs = cin.cut_fallback_docs
    want = set(forms)
    docs = sorted(cin.docs, key=lambda d: d["id"])
    # 죄명 4지의 오답 풀은 표본 고르기 전 학습 뷰 문서 전체에서(표본 실행이어도 문서마다 같은 풀 — 전체 실행과 같은 보기)
    charges = CD.ChargePool.of_docs(docs) if "charge_choice" in want else None
    docs, o.sample = BL.sample_docs(docs, limit, input_is_sample)
    for doc in docs:
        got = doc_cands(doc, want, seed, cin.statute, charges)
        if got is None:
            continue
        cands = got
        did, text = str(doc["id"]), str(doc.get("text") or "")
        out_of_view = (doc.get("labels") or {}).get("exclude_reason") is not None
        o.docs_read += 1
        chs = list(cin.chunks.get(did) or [])
        if not chs and not out_of_view:
            o.chunks_missing_docs += 1
        held = bd.held.held_items_of(did)
        wrong = D.held_wrong_of(did, text, held) if held else set()
        why: dict[str, str | None] = {}
        for c in cands:
            o.found[c.form] += 1
            w: str | None
            if cin.orig_excluded.get(did) is not None:
                w = "excluded_upstream"
            else:
                w = bd.by_unit(did, c.unit_key, wrong)
                for k2 in (
                    c.also_units
                ):  # 준용 대상 조(2-hop — B1 ②) · 그 조가 보존 조의 오답 보기여도(B1′)
                    w = w or bd.by_unit(did, k2, wrong)
                w = w or c.reason
            if c.rid in why:
                raise ValueError(f"레코드 id 가 겹칩니다: {c.rid}")
            why[c.rid] = w
        _cap(cands, why)
        cuts = cin.cuts.get(did) or []
        for c in cands:
            w = why[c.rid]
            if w is None:
                w, how, kept = _by_text(bd, c)
                if how is not None:
                    o.near_how[how] += 1
                if w == "eval_similar":
                    o.near_owner[c.form][bd.near_owner_class(c.question, c.near_opts, did)] += 1
                if kept is not None:
                    o.near_kept[c.form][kept] += 1
            if w is None and out_of_view:
                w = "marked"
                o.marked_why[c.form]["doc_view_out"] += 1
            if w is None and any(c.ev[0] < p < c.ev[1] for p in cuts):
                w = "marked"
                o.marked_why[c.form]["span_cut"] += 1
            ch = None
            if w is None:
                ch = chunk_at(chs, c.ev[1])
                if ch is None:
                    w = "no_chunk"
                elif c.form == "list_items" and chunk_of_start(chs, c.ev[0]) is not ch:
                    w = "list_open"
            if w is not None:
                o.dropped[c.form][w] += 1
                continue
            assert ch is not None
            o.records.append(record(c, text, ch))
    o.records.sort(key=lambda r: r["id"])
    return o


def _by_text(bd: B.Boundary, c: CF.Cand) -> tuple[str | None, str | None, str | None]:
    """글 경계(B3 파생 → B4 근접 → B7 파생) — build 의 `Boundary.by_text` 와 같은 차례, 열쇠만 (제목, 단위 열쇠) 짝(§19.6 B3)."""
    keys = block_keys(c.question, c.answer, c.title, c.unit_key)
    if any(k in bd.block_keys for k in keys):
        return "blocklist", None, None
    mk = (c.question, tuple(c.near_opts))
    r = bd.near_memo.get(mk)
    if r is None:
        r = bd.near_memo[mk] = NH.near_check(
            c.question,
            c.near_opts,
            bd.near,
            short_min_words=bd.short_min_words,
            answer_token_vocab=bd.answer_token_vocab,
        )
    relaxed = None
    if r.near:
        relaxed = bd.near_relaxed(c.form, c.question, c.near_opts, c.doc_id)
        if relaxed is None:
            return "eval_similar", r.how, None
    if bd.gen_keys is not None and any(k in bd.gen_keys for k in keys):
        return "blocklist_gen", None, relaxed
    return None, None, relaxed


def measures(o: CptBuilt, forms: list[str]) -> dict[str, Any]:
    """cpt 의 measures(§19.10) — trainset.cpt · trainset.ledger(단위 = 꼴 후보) · trainset.boundary(by_task = 꼴)."""
    kept = Counter(r["qa"]["form"] for r in o.records)
    by_form = {
        f: {
            "candidates": int(o.found.get(f, 0)),
            "kept": int(kept.get(f, 0)),
            "dropped": {n: int(v) for n, v in sorted(o.dropped.get(f, Counter()).items()) if v},
        }
        for f in forms
    }
    nonjudged = sorted(f for f in forms if not CF.CPT_FORMS_V1[f][0] and kept.get(f))
    choice = [f for f in forms if f in CF.CHOICE_FORMS]
    names = drop_names(forms)
    cpt = {
        "rule_version": CF.CHOICE_RULE_VERSION if choice else CF.RULE_VERSION,
        "template": CF.CHOICE_TEMPLATE if choice else CF.TEMPLATE,
        "forms": list(forms),
        "by_form": by_form,
        "records": len(o.records),
        "judged_task_like": sum(1 for r in o.records if r["flags"]["judged_task_like"]),
        "structural_2hop": sum(1 for r in o.records if r["flags"]["structural_2hop"]),
        "nonjudged_forms_with_records": len(nonjudged),
        "nonjudged_forms": nonjudged,
        # 갈래(원천)에서 비판정 규칙 꼴이 넷 이상이어야 mix 의 꼴 몫 상한(한 꼴 ≤ 0.25) 안에서 붙일 수 있음(§19.8)
        "nonjudged_forms_at_least_4": len(nonjudged) >= 4,
        "docs_read": o.docs_read,
        "chunks_missing_docs": o.chunks_missing_docs,
        "view_cut_docs": o.view_cut_docs,
        "view_cut_fallback_docs": o.cut_fallback_docs,
        "answer_chars": _quantiles([len(r["qa"]["answer"]) for r in o.records]),
        "question_chars": _quantiles([len(r["qa"]["question"]) for r in o.records]),
    }
    if choice:
        # 4지 새 꼴의 정답 자리 셈(A~D 고르게 — 씨앗 규칙 확인). 4지 새 꼴을 내지 않는 run 에는 칸 없음(옛 measures 바이트 그대로)
        keys: dict[str, Counter[str]] = defaultdict(Counter)
        for r in o.records:
            if r["qa"]["form"] in CF.CHOICE_FORMS:
                keys[r["qa"]["form"]][r["qa"]["key"]] += 1
        cpt["choice_key_positions"] = {
            f: {k: int(keys[f].get(k, 0)) for k in CF.CHOICE_LETTERS} for f in choice
        }
    by_input = {
        f: {
            "in": int(o.found.get(f, 0)),
            "out": int(kept.get(f, 0)),
            "dropped": {n: int(o.dropped.get(f, Counter()).get(n, 0)) for n in names},
        }
        for f in forms
    }
    total: Counter[str] = Counter()
    for v in by_input.values():
        total.update(v["dropped"])
    ledger = {
        "unit": "꼴 후보(문서 × 단위 × 꼴 × 자리)",
        "in": sum(v["in"] for v in by_input.values()),
        "out": sum(v["out"] for v in by_input.values()),
        "dropped": {n: int(total.get(n, 0)) for n in names},
        "by_input": by_input,
    }
    boundary: dict[str, Any] = {code: 0 for code in B.BOUNDARY_OF.values()}
    by_task = {}
    for f in forms:
        d = o.dropped.get(f, Counter())
        by_task[f] = {n: int(d.get(n, 0)) for n in B.BOUNDARY_OF}
        for n, code in B.BOUNDARY_OF.items():
            boundary[code] += int(d.get(n, 0))
    boundary["excluded_upstream"] = sum(
        int(o.dropped.get(f, Counter()).get("excluded_upstream", 0)) for f in forms
    )
    boundary["near_how"] = dict(sorted(o.near_how.items()))
    boundary["by_task"] = by_task
    boundary["marked_why"] = {
        f: dict(sorted(o.marked_why[f].items())) for f in forms if o.marked_why.get(f)
    }
    boundary["near_owner"] = {
        f: {
            k: int(o.near_owner.get(f, Counter()).get(k, 0))
            for k in ("same_law", "suspect_same_law", "other_law", "not_law_item")
        }
        for f in forms
    }
    boundary["near_kept"] = {
        f: {k: int(o.near_kept.get(f, Counter()).get(k, 0)) for k in ("other_law", "not_law_item")}
        for f in forms
        if f in B.NEAR_RELAXED_TASKS
    }
    return {"trainset.cpt": cpt, "trainset.ledger": ledger, "trainset.boundary": boundary}


def _quantiles(xs: Iterable[int]) -> dict[str, Any]:
    v = sorted(xs)
    if not v:
        return {"n": 0, "p50": None, "p90": None, "max": None}
    return {
        "n": len(v),
        "p50": v[len(v) // 2],
        "p90": v[min(len(v) - 1, (len(v) * 9) // 10)],
        "max": v[-1],
    }
