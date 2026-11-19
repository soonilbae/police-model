# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한두 글자 별칭(H·D·G·HS·VN)
"""115 쟁점 판단 `issue`(규칙 `hs-issue-2` — 판 2 는 노출 표시에 법령 이름 정규화 대조, D2-0557 ①)·근거 충실성 `grounding`(`hs-ground-1`, 채점 `gr-1`) 짓기 — 순수 함수(docs/tools/eval.md §21.3.2 ③④, 구현 회차 H2).

재료 = 보존 목록 v0.1 의 115 기록 단위(새로 떼지 않음). 판정자는 원천 칸: 형사 = `class_name` 이 「형사」로 시작(trainset T1 과 같은 판정) ·
극성 = `answer.polarity`(yes/no → 긍정/부정, trainset `ISSUE_ANSWER` 사본) · 참조조문 = `reference_rules` 칸의 `article-1` 열쇠(trainset `reference_keys` 사본) ·
사람 근거 = `evidence` 의 `summ_pass`. 지문 = 115 정제 지문 문서에서 정답 구간을 뺀 글(trainset `cut_answer_sections` 사본 — T1 지시학습 지문과 같음).
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from . import grounding as G
from . import heldsrc as H
from . import heldsrc_doc as D
from . import heldsuite as HS

P115 = "aihub_115"
ISSUE_SUBSET = "issue_qa"
EVIDENCE_FIELD = "summ_pass"


def units_115(units: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return sorted(
        (u for u in units if u.get("source") == P115 and u.get("kind") == "record"),
        key=lambda u: str(u["doc_id"]),
    )


def lineage_missing(units: Sequence[Mapping[str, Any]], records: Mapping[str, Any]) -> None:
    regs = units_115(units)
    missing = [str(u["doc_id"]) for u in regs if str(u["doc_id"]) not in records]
    if missing:
        raise HS.Fail(
            "held_input_mismatch",
            f"보존 목록의 115 기록 {len(missing)}개가 반입 기록에 없습니다(예: {missing[0]}) — 반입 판을 보존 목록을 지은 판으로 맞춥니다",
            item="inputs.registry_qa_lineage",
        )


def stratum_of(src: Mapping[str, Any]) -> str:
    return "criminal" if str(src.get("class_name") or "").startswith("형사") else "other"


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def passage_of(rec: Mapping[str, Any], docs: Mapping[str, Mapping[str, Any]]) -> str | None:
    """정답 구간을 뺀 지문(NFC) — doc_ref 가 안 풀렸거나 지문 입력에 문서가 없으면 None."""
    ref = rec.get("doc_ref") or {}
    did = str(ref.get("doc_id") or "") if ref.get("resolved") else ""
    doc = docs.get(did) if did else None
    if doc is None:
        return None
    text, _cut = H.cut_answer_sections(str(doc.get("text") or ""))
    return nfc(text)


def evidence_of(rec: Mapping[str, Any]) -> str:
    return next(
        (
            str(e.get("text") or "").strip()
            for e in rec.get("evidence") or []
            if e.get("src_field") == EVIDENCE_FIELD
        ),
        "",
    )


def issue_answer_in_prompt(keys: Sequence[str], context: str, question: str) -> bool:
    """지문·질문에 정답 조가 듦 — 판례 참조조문과 같은 판정(H1 이 보강한 줄글 노출 포함: article_keys 겹침 또는 공백 뺀 글에 「법령 이름+제N조」)."""
    return HS.prec_answer_in_prompt(keys, context) or HS.prec_answer_in_prompt(keys, question)


def issue_expected(pol: str, keys: Sequence[str]) -> str:
    """issue-1 의 기대 값 글(검증기 `_expected` 가 같은 꼴로 읽음) — 「판단: 긍정 / 참조조문: A 제1조, B 제2조」."""
    return f"판단: {pol} / 참조조문: {', '.join(D.render_keys(list(keys)))}"


def issue_keys_of(expected: str) -> list[str]:
    _head, refs = expected.split(" / 참조조문: ", 1)
    return sorted(HS.VN.item_keys(refs, "article"))


def _common(
    u: Mapping[str, Any], rec: Mapping[str, Any], docs: Mapping[str, Mapping[str, Any]]
) -> tuple[str | None, dict[str, Any]]:
    """(제외 사유 | None, 재료) — 두 과제가 함께 쓰는 앞 검사(원천 제외·질문·지문·극성)."""
    src = (rec.get("metadata") or {}).get("src") or {}
    q = str((rec.get("prompt") or {}).get("question") or "").strip()
    pol = H.ISSUE_ANSWER.get(str((rec.get("answer") or {}).get("polarity")))
    ctx = passage_of(rec, docs)
    got = {"src": src, "question": q, "polarity": pol, "context": ctx}
    if (rec.get("triage") or {}).get("exclude_reason"):
        return "source_excluded", got
    if not q:
        return "prompt_missing", got
    if ctx is None:
        return "passage_unresolved", got
    if pol is None:
        return "polarity_unknown", got
    return None, got


def _sub(u: Mapping[str, Any], src: Mapping[str, Any]) -> dict[str, Any]:
    return {"class_name": src.get("class_name"), "reason": str(u["reason"])}


def _exposure(u: Mapping[str, Any]) -> str:
    """보존 목록 단위의 train_policy — exclude_doc 이면 지문째 학습에서 빠짐(held_out), exclude_item 이면 지문 문서는 학습·CPT 쪽에 남음(in_cpt)."""
    return "held_out" if u.get("train_policy") == "exclude_doc" else "in_cpt"


def build_issue(
    units: Sequence[Mapping[str, Any]],
    records: Mapping[str, Mapping[str, Any]],
    docs: Mapping[str, Mapping[str, Any]],
    r: HS.Rule,
    *,
    seed: int,
    size: int,
    strata: Sequence[str],
) -> HS.Built:
    lineage_missing(units, records)
    lt = r.line_tasks()["issue"]
    v = HS.verifier_of(lt["verifier"]["ref"], lt["verifier"]["args"])
    excluded: Counter[str] = Counter()
    cands: dict[str, dict[str, Any]] = {}
    elig: list[tuple[str, str]] = []
    unparsed: set[str] = set()
    regs = units_115(units)
    seen = 0
    for u in regs:
        rec = records[str(u["doc_id"])]
        if (rec.get("metadata") or {}).get("subset") != ISSUE_SUBSET:
            continue
        seen += 1
        why, got = _common(u, rec, docs)
        keys: list[str] = []
        kwhy: str | None = None
        if why is None:
            refs = str(got["src"].get("reference_rules") or "").strip()
            keys, kwhy = D.reference_keys(refs) if refs else ([], "reference_unparsed")
            if not keys:
                why = "reference_missing"
        if why is not None:
            excluded[why] += 1
            continue
        rid = str(rec["id"])
        if kwhy is not None:
            unparsed.add(
                rid
            )  # 열쇠는 있으나 trainset 이 강화학습 정답으로 쓰지 않는 이름 꼴 — 계약대로 넣고 셈만(measure detail)
        exp = issue_expected(str(got["polarity"]), keys)
        stratum = stratum_of(got["src"])
        cands[rid] = HS.line(
            id_=rid,
            task="issue",
            group_id=str(u["group_id"]),
            stratum=stratum,
            reason=str(u["reason"]),
            text=got["question"],
            context=got["context"],
            expected=[exp],
            verifier=v,
            answer_in_prompt=issue_answer_in_prompt(keys, got["context"], got["question"]),
            exposure=_exposure(u),
            answer=exp,
            src=_sub(u, got["src"]),
        )
        elig.append((rid, stratum))
    ids = HS.pick("issue", seed, size, strata, elig)
    lines = HS.sort_lines([cands[i] for i in ids])
    pols = Counter(HS.issue_parts(str(ln["expected"][0]))[0] for ln in lines)
    return HS.Built(
        lines,
        ids,
        len(elig),
        dict(sorted(Counter(cands[i]["stratum"] for i in ids).items())),
        dict(sorted(excluded.items())),
        {
            "registry_records": len(regs),
            "issue_records": seen,
            "eligible_by_stratum": dict(sorted(Counter(s for _i, s in elig).items())),
            "reference_unparsed_eligible": len(unparsed),
            "reference_unparsed_selected": sum(1 for i in ids if i in unparsed),
            "answer_in_context_selected": sum(1 for ln in lines if ln["answer_in_prompt"]),
            "polarity_selected": dict(sorted(pols.items())),
            "context_chars_selected": context_chars(lines),
        },
    )


def evidence_spans(evidence: str, context: str) -> list[list[int]]:
    """사람 근거 글의 지문 안 자리(첫 자리 — 코드포인트). 없으면 빈 목록."""
    i = context.find(evidence)
    return [] if i < 0 else [[i, i + len(evidence)]]


def build_grounding(
    units: Sequence[Mapping[str, Any]],
    records: Mapping[str, Mapping[str, Any]],
    docs: Mapping[str, Mapping[str, Any]],
    exclude_ids: set[str],
    r: HS.Rule,
    *,
    seed: int,
    size: int,
    strata: Sequence[str],
) -> HS.Built:
    lineage_missing(units, records)
    excluded: Counter[str] = Counter()
    cands: dict[str, dict[str, Any]] = {}
    elig: list[tuple[str, str]] = []
    regs = units_115(units)
    seen = in_suite = 0
    ev_chars: list[int] = []
    gv = grounding_verifier()
    for u in regs:
        rec = records[str(u["doc_id"])]
        if (rec.get("metadata") or {}).get("subset") != ISSUE_SUBSET:
            continue
        seen += 1
        rid = str(rec["id"])
        if rid in exclude_ids:
            in_suite += 1  # 쟁점 판단 묶음의 문항 — 같은 기록을 두 과제에 쓰지 않음(제외 사유가 아니라 재료 밖)
            continue
        why, got = _common(u, rec, docs)
        ev = nfc(evidence_of(rec))
        spans: list[list[int]] = []
        if why is None:
            if not ev:
                why = "evidence_missing"
            else:
                spans = evidence_spans(ev, got["context"])
                if not spans:
                    why = "evidence_not_in_passage"
        gold = {"polarity": got["polarity"], "evidence": [ev], "evidence_spans": spans}
        if why is None and not G.full_marks(G.score(G.ideal_answer(gold), got["context"], gold)):
            why = "evidence_unscorable"  # 사람 근거를 정답 꼴로 적어도 gr-1 이 만점을 못 줌(감싼 따옴표 등) — 채점 불가 문항
        if why is not None:
            excluded[why] += 1
            continue
        stratum = stratum_of(got["src"])
        ln = HS.line(
            id_=rid,
            task="grounding",
            group_id=str(u["group_id"]),
            stratum=stratum,
            reason=str(u["reason"]),
            text=got["question"],
            context=got["context"],
            expected=[str(got["polarity"])],
            verifier=gv,
            answer_in_prompt=False,
            exposure=_exposure(u),
            answer=G.ideal_answer(gold),
            src=_sub(u, got["src"]),
        )
        ln["gold"] = gold
        cands[rid] = ln
        elig.append((rid, stratum))
        ev_chars.append(len(ev))
    ids = HS.pick("grounding", seed, size, strata, elig)
    lines = HS.sort_lines([cands[i] for i in ids])
    sel_chars = sorted(len(str(ln["gold"]["evidence"][0])) for ln in lines)
    return HS.Built(
        lines,
        ids,
        len(elig),
        dict(sorted(Counter(cands[i]["stratum"] for i in ids).items())),
        dict(sorted(excluded.items())),
        {
            "registry_records": len(regs),
            "issue_records": seen,
            "in_exclude_suite": in_suite,
            "eligible_by_stratum": dict(sorted(Counter(s for _i, s in elig).items())),
            "context_chars_selected": context_chars(lines),
            "evidence_chars_selected": {
                "min": sel_chars[0] if sel_chars else None,
                "median": sel_chars[len(sel_chars) // 2] if sel_chars else None,
                "max": sel_chars[-1] if sel_chars else None,
            },
        },
    )


def context_chars(lines: Sequence[Mapping[str, Any]]) -> dict[str, int | None]:
    """고른 문항 지문 길이(코드포인트) — 소비자 heldeval 의 렌더 길이 예산 재료."""
    xs = sorted(len(str((ln.get("context") or {}).get("text") or "")) for ln in lines)
    if not xs:
        return {"min": None, "median": None, "max": None}
    return {"min": xs[0], "median": xs[len(xs) // 2], "max": xs[-1]}


def grounding_verifier() -> dict[str, Any]:
    return {"ref": G.NAME, "args": {}, "sha256": G.source_sha256()}
