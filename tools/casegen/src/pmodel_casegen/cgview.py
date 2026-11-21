# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(CC·FM·T)
"""모델 출력 → 좌표 꼴 `CaseView`(검사 모듈 사본 밖 어댑터 — docs/tools/casegen.md §5 〔GA18〕).

- 서류 단계(`render`) 글 = 구조 출력 `record`{documents[{name, text}], facts_changed[], additions[]} 의 JSON 글(엔진 gc-13 `text_json`).
- 문항 단계(`questions`) 글 = 구조 출력 `questions`[{form, question, options[], answer, basis[], rationale}] 의 JSON 글.
- 근거 번호(`J12`·`L3-2`·`R2-5`) → 원천 좌표·글(`Evidence`) — 도구가 자름(모델이 옮겨 적지 않음, 시범 조사 §4.4 ①).
- 풀이 속 `[번호]` → 「도구가 자른 근거 글」(계약 §6.1).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import casecheck as CC
from . import cgtypes as T
from . import forms as FM
from . import skeleton as SK

_LABEL = re.compile(r"\[?\s*([JLR]\d+(?:-\d+)?)\s*\]?")
_LABEL_IN_TEXT = re.compile(r"\[([JLR]\d+(?:-\d+)?)\]")


@dataclass
class Render:
    documents: tuple[tuple[str, str], ...] = ()
    facts_changed: tuple[Mapping[str, Any], ...] | None = None
    additions: tuple[str, ...] | None = None
    error: str | None = None


def parse_render(text: str | None) -> Render:
    try:
        obj = json.loads(text or "")
    except (TypeError, ValueError) as e:
        return Render(error=f"서류 단계 글이 JSON 이 아님 — {e}")
    if not isinstance(obj, dict):
        return Render(error="서류 단계 글이 객체가 아님")
    docs = obj.get("documents")
    if not isinstance(docs, list):
        return Render(error="documents 칸이 없음")
    out = []
    for d in docs:
        if not isinstance(d, dict):
            return Render(error="서류가 객체가 아님")
        out.append((CC.nfc(str(d.get("name") or "")), CC.nfc(str(d.get("text") or ""))))
    fc = obj.get("facts_changed")
    ad = obj.get("additions")
    return Render(
        tuple(out),
        tuple(x for x in fc if isinstance(x, dict)) if isinstance(fc, list) else None,
        tuple(CC.nfc(str(x)) for x in ad) if isinstance(ad, list) else None,
    )


def parse_questions(text: str | None) -> tuple[list[dict[str, Any]], str | None]:
    try:
        obj = json.loads(text or "")
    except (TypeError, ValueError) as e:
        return [], f"문항 단계 글이 JSON 이 아님 — {e}"
    if not isinstance(obj, list) or not all(isinstance(x, dict) for x in obj):
        return [], "문항 단계 글이 문항 목록이 아님"
    return obj, None


@dataclass
class Resolved:
    """번호 풀이 결과 — 문항마다 근거와 풀지 못한 번호."""

    evidence: tuple[CC.Evidence, ...] = ()
    unknown: tuple[str, ...] = ()


def sents_index(unit: T.CaseUnit, documents: Sequence[tuple[str, str]]) -> dict[str, T.Sent]:
    idx = {s.label: s for s in unit.sents}
    for s in T.record_sents(documents):
        idx[s.label] = s
    return idx


def resolve(labels: Sequence[Any], idx: Mapping[str, T.Sent]) -> Resolved:
    ev: list[CC.Evidence] = []
    unknown: list[str] = []
    for raw in labels:
        m = _LABEL.fullmatch(str(raw).strip())
        lab = m.group(1) if m else str(raw)
        s = idx.get(lab)
        if s is None:
            unknown.append(str(raw))
            continue
        e = CC.Evidence(s.source, s.doc_id, s.start, s.end, s.text, s.key)
        if e not in ev:
            ev.append(e)
    return Resolved(tuple(ev), tuple(unknown))


def fill_rationale(text: str, idx: Mapping[str, T.Sent]) -> tuple[str, list[str]]:
    """풀이 속 `[J3]` → 「그 문장」. 풀지 못한 번호 목록도 돌려줌."""
    bad: list[str] = []

    def sub(m: re.Match[str]) -> str:
        s = idx.get(m.group(1))
        if s is None:
            bad.append(m.group(1))
            return m.group(0)
        return f"「{s.text}」"

    return _LABEL_IN_TEXT.sub(sub, CC.nfc(text or "")), bad


def to_question(
    i: int, q: Mapping[str, Any], idx: Mapping[str, T.Sent]
) -> tuple[CC.Question, list[str]]:
    form = str(q.get("form") or "")
    meta = FM.FORMS.get(form, {})
    res = resolve(list(q.get("basis") or []), idx)
    rationale, bad = fill_rationale(str(q.get("rationale") or ""), idx)
    opts = tuple(CC.nfc(str(x)) for x in (q.get("options") or []))
    return (
        CC.Question(
            qid=f"Q{i}",
            form=form,
            question=CC.nfc(str(q.get("question") or "")),
            options=opts,
            answer=CC.nfc(str(q.get("answer") or "")).strip(),
            evidence=res.evidence,
            rationale=rationale,
            record_needed=bool(meta.get("record_needed")),
            answer_kind=str(meta.get("answer_kind") or "choice"),
            fixed_by=str(meta.get("answer_fixed_by") or "judgment"),
            lookup=bool(meta.get("lookup")),
        ),
        [*res.unknown, *bad],
    )


@dataclass
class Built:
    view: CC.CaseView
    unknown: dict[str, list[str]] = field(default_factory=dict)  #: qid → 풀지 못한 번호
    error: str | None = None


def shifted_facts(unit: T.CaseUnit) -> str:
    """서류 단계에 보이는 범죄사실 — 날짜의 해를 도구가 정한 만큼 옮긴 글(날짜 이동은 도구 몫 — 계약 §5.3. 모델이 옮기다 원래 날짜를 남기는 결함을 막음).
    날짜 꼴은 검사의 날짜 자(`casecheck.dates` — 뼈대 `fact_dates` 와 같은 규칙)와 같고, 윤년 아닌 해의 2월 29일은 28일로(뼈대 `shift_iso` 와 같음). 해 이동 0 이면 원문 그대로."""
    sk = unit.sk
    shift = sk.year_shift if sk is not None else 0
    text = unit.facts or ""
    if not shift:
        return text
    out: list[str] = []
    pos = 0
    for m in CC._DATE.finditer(text):
        y, mo = int(m.group(1)), int(m.group(2))
        d = int(m.group(3)) if m.group(3) else None
        if not 1 <= mo <= 12 or (d is not None and not 1 <= d <= 31):
            continue
        ny = y + shift
        out.append(text[pos : m.start(1)] + f"{ny:04d}")
        pos = m.end(1)
        if mo == 2 and d == 29 and SK.shift_iso(f"{y:04d}-02-29", shift).endswith("-28"):
            out.append(text[pos : m.start(3)] + "28")
            pos = m.end(3)
    out.append(text[pos:])
    return "".join(out)


PLACE_MASK = "○○"


def shown_facts(unit: T.CaseUnit, regions: Sequence[tuple[str, str]]) -> str:
    """서류 단계(`gen.render`)에 보이는 범죄사실 — `shifted_facts`(날짜 옮김) 위에 원천 지명·기관 이름(`skeleton.place_org_tokens` —
    시·도·시·군·구·하위 구역·경찰서·법원·은행 꼴, 상호 꼴·사건번호 없음)을 「○○」 로 가림(〔cg-check-3〕 시범 실생성에서 서류가 범죄사실의 지명·은행·법원 이름을
    그대로 옮긴 시도 8/35 — 보이지 않으면 옮길 수 없음). 「…로」·「…길」 꼴 조각은 가리지 않음(「공동명의로」 같은 일반 낱말이 섞임 — 도로명은 `cg.k2_source_ids` 가 번호로 잡음).
    판정 칸은 원문 범죄사실을 그대로 봄(인용 재대조 원천)."""
    text = shifted_facts(unit)
    sk = unit.sk
    if sk is None:
        return text
    toks = [
        t for t in SK.place_org_tokens(sk.source_tokens, regions) if not t.endswith(("로", "길"))
    ]
    for t in sorted(toks, key=lambda x: (-len(x), x)):
        text = re.sub(r"(?<![가-힣])" + re.escape(t), PLACE_MASK, text)
    return text


def marks_of(unit: T.CaseUnit, env: Any) -> dict[str, Any]:
    sk = unit.sk
    assert sk is not None
    return {
        "offenses": list(sk.offenses),
        "victim_kind": sk.victim_kind,
        "victim_dead": sk.victim_dead,
        "property": sk.property,
        "max_years": sk.max_years,
        "sensitive": list(sk.sensitive),
        "cast_names": [n for _r, n in sk.cast],
        # 바꾼 사실 항목이 도구 몫(가상 이름·지명)을 되풀이했는지 대 볼 때 쓰는 도구 값(cg-check-3 — casecheck.restates_tool_change)
        "cast_roles": [r for r, _n in sk.cast],
        "region_tokens": [x for x in sk.region if x],
        "name_parts": {"surnames": list(env.tables.surnames), "givens": list(env.tables.givens)},
        "source_names": list(sk.source_names),
        "source_tokens": list(sk.source_tokens),
        # 판단 절 문장 근거 막기의 지명·기관명 범위(D2-0609 — cg.k5_basis 가 J 근거 글에서 찾음). 상호 꼴·사건번호는 뺌
        "source_places": SK.place_org_tokens(sk.source_tokens, env.tables.regions),
        "fact_dates": list(sk.fact_dates),
        "allowed_dates": [
            x
            for x in ((sk.repeat or {}).get("prior_end_shifted"), (sk.repeat or {}).get("gold"))
            if x
        ],
        "year_shift": sk.year_shift,
        "fact_amounts": list(sk.fact_amounts),
        "old_law": list(sk.old_law),
        "revised_since": list(sk.revised_since),
        "held_articles": sorted(env.held_article_keys),
        "forms": list(sk.forms),
        "gold": dict(unit.gold),
        "law_names": sorted({s.key.split("|", 1)[0] for s in unit.sents if s.key}),
        # 판결 범죄사실 절 구간 — 이 구간의 judgment 근거는 cg.k5_basis 탈락(D2-0602). 범죄사실 절이 없으면 None
        "facts_span": (
            {"doc_id": unit.id, "start": unit.facts_span[0], "end": unit.facts_span[1]}
            if unit.facts_span is not None
            else None
        ),
    }


def build_view(
    unit: T.CaseUnit, env: Any, render_text: str | None, questions_text: str | None = None
) -> Built:
    r = parse_render(render_text)
    marks = marks_of(unit, env)
    if r.error:
        return Built(CC.CaseView((), None, None, (), marks), error=r.error)
    qs: list[CC.Question] = []
    unknown: dict[str, list[str]] = {}
    err = None
    if questions_text is not None:
        raw, err = parse_questions(questions_text)
        idx = sents_index(unit, r.documents)
        for i, q in enumerate(raw, 1):
            cq, bad = to_question(i, q, idx)
            qs.append(cq)
            if bad:
                unknown[cq.qid] = bad
    return Built(
        CC.CaseView(r.documents, r.facts_changed, r.additions, tuple(qs), marks), unknown, err
    )


def render_record(documents: Sequence[tuple[str, str]]) -> str:
    """레코드 user 턴의 기록 — 서류마다 「[서류 k] 이름」 머리."""
    return "\n\n".join(f"[서류 {k}] {name}\n{text}" for k, (name, text) in enumerate(documents, 1))


def numbered_record(documents: Sequence[tuple[str, str]]) -> str:
    sents = T.record_sents(documents)
    lines: list[str] = []
    cur = None
    for s in sents:
        k = int(s.doc_id.rsplit(":", 1)[-1])
        if k != cur:
            lines.append(f"[서류 {k}] {documents[k - 1][0]}")
            cur = k
        lines.append(f"[{s.label}] {s.text}")
    return "\n".join(lines)


__all__ = [
    "Built",
    "Render",
    "build_view",
    "fill_rationale",
    "marks_of",
    "numbered_record",
    "parse_questions",
    "parse_render",
    "render_record",
    "resolve",
    "sents_index",
    "shifted_facts",
    "shown_facts",
    "to_question",
]
