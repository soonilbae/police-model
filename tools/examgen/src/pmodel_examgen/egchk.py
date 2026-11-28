# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(R)
"""검사 쪽 플러그인의 몸 — check(§5 표)·judge_check(판정 칸 코드 대조)·breaker(망침 표본)·record(산출 레코드). docs/tools/examgen.md §5·§7·§8.

검사 몸은 순수 함수 모듈 `egrules` 에 있고, 여기서는 엔진 꼴(`CheckOne`)로 감싼다. postcheck 는 같은 함수를 산출에 다시 돌린다(자기 인증 금지).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import egrules as R
from ._vendor.pmodel_gen.packflow import CheckOne
from ._vendor.pmodel_gen.quotes import verify_quote
from .plan import ExamUnit

#: 판정 칸 코드 대조 이름(엔진 gc-14 judge_check — 차례대로 첫째만). c2.eg_codes = 판 3(EJ1 — 계약 §20.2): 결함 코드별 질문 codes 가운데 하나라도 참
C2_CODES = ("c2.eg_label", "c2.eg_elsewhere", "c2.eg_point", "c2.eg_source", "c2.eg_codes")
#: 결함 코드별 질문 칸(계약 §20.2 — 코드 뜻의 정본 trainset §22.32.1 ①): ga (가) · na (나) · ma (마) · ba (바) · sa (사). 순서 = 계약 표
CODE_KEYS: tuple[str, ...] = ("ga", "na", "ma", "ba", "sa")
#: 산출 레코드 판(장부·measure 에 남음) — egf-2: judges.vet(참 보기 판정 두 칸) · gen.chunk_sha256 = 풀 meta.doc_sha256(문서 학습 뷰 글 sha — 계약 §8 글자, EG2b)
RECORD_RULE = "egf-2"
#: 참 보기 판정 세 항목(눈 가린 Qwen 단계 칸 이름 = 판정 칸 src_<이름>)
VET_ITEMS = ("standalone", "current_fact", "intact")


def _diff(ctx: Any, anchor: str, statement: str) -> R.Diff:
    memo = ctx.state.memo if ctx is not None and ctx.state is not None else {}
    key = ("eg.diff", anchor, statement)
    if key not in memo:
        memo[key] = R.diff(anchor, statement)
    return memo[key]  # type: ignore[no-any-return]


def _fields(draft: Any) -> Mapping[str, Any]:
    return draft.fields if isinstance(draft.fields, Mapping) else {}


# ───────────────────────────── 쓰기 단계 검사 ─────────────────────────────


def chk_abstain(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    ab = _fields(draft).get("abstain")
    return CheckOne("eg.abstain", ab is not True, "만들지 않음(abstain = true)")


def chk_form(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    f = _fields(draft)
    bad = []
    if f.get("kind") not in R.EG_KINDS_V1:
        bad.append(f"kind {f.get('kind')!r} 가 목록 밖")
    for k in ("statement", "from", "to"):
        if not str(f.get(k) or "").strip():
            bad.append(f"{k} 가 빔")
    if not draft.text.strip():
        bad.append("진술 글이 빔")
    return CheckOne("eg.form", not bad, "; ".join(bad))


def chk_single_span(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    d = _diff(ctx, ctx.unit.text, draft.text)
    return CheckOne("eg.single_span", d.ok, d.why, span=d.at if d.ok else None)


def chk_declared_match(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    d = _diff(ctx, ctx.unit.text, draft.text)
    if not d.ok:
        return CheckOne("eg.declared_match", None, "한 자리 차이가 아니어서 대조 못 함")
    f = _fields(draft)
    why = R.declared_match(d, str(f.get("from") or ""), str(f.get("to") or ""))
    return CheckOne("eg.declared_match", why is None, why or "")


def chk_neg_not_added(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    bad = R.neg_added(ctx.unit.text, draft.text)
    return CheckOne(
        "eg.neg_not_added",
        not bad,
        f"부정 표지 {R.neg_count(ctx.unit.text)} → {R.neg_count(draft.text)}",
    )


def chk_neg_only(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    d = _diff(ctx, ctx.unit.text, draft.text)
    bad = R.neg_only(ctx.unit.text, draft.text, d)
    return CheckOne("eg.neg_only", not bad, "부정만 걷어 냄(규칙판 neg_drop 몫)")


def chk_trivial(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    d = _diff(ctx, ctx.unit.text, draft.text)
    why = R.trivial(ctx.unit.text, draft.text, d)
    return CheckOne("eg.trivial", why is None, why or "")


def chk_absolutizer(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    got = R.absolutizer_added(ctx.unit.text, draft.text)
    return CheckOne("eg.absolutizer", not got, "새로 든 단정어: " + "·".join(got))


def chk_length(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    why = R.length_problem(ctx.unit.text, draft.text)
    return CheckOne("eg.length", why is None, why or "")


def chk_number_scale(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    d = _diff(ctx, ctx.unit.text, draft.text)
    why = R.number_problem(d)
    return CheckOne("eg.number_scale", why is None, why or "")


def chk_self_contained(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    why = R.self_contained_problem(ctx.unit.text, draft.text)
    return CheckOne("eg.self_contained", why is None, why or "")


def chk_repeat_word(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    """판 3(계약 §20.1) — 원형 잔존·새 낱말 기존재(trainset C1·C2 사본). 한 자리 차이가 아니면 재지 않음(eg.single_span 이 이미 탈락시킴)."""
    d = _diff(ctx, ctx.unit.text, draft.text)
    if not d.ok:
        return CheckOne("eg.repeat_word", None, "한 자리 차이가 아니어서 재지 않음")
    why = R.repeat_word(ctx.unit.text, draft.text, d)
    return CheckOne("eg.repeat_word", why is None, why or "")


def chk_ref_only(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    bad = R.ref_only(ctx.unit.text, draft.text)
    return CheckOne("eg.ref_only", not bad, "원문과의 차이가 조·항·호 번호뿐")


def chk_number_order(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    d = _diff(ctx, ctx.unit.text, draft.text)
    if not d.ok:
        return CheckOne("eg.number_order", None, "한 자리 차이가 아니어서 재지 않음")
    why = R.number_order(ctx.unit.text, draft.text, d)
    return CheckOne("eg.number_order", why is None, why or "")


# ───────────────────────────── 참 보기 판정 단계 검사(true_vet 켬일 때만 부름) ─────────────────────────────


def vet_problem(f: Mapping[str, Any] | None) -> str | None:
    """참 보기 판정 단계 답(VetOut) — verdict = ok 이고 세 항목이 모두 참이어야 함. 어기면 까닭 글."""
    f = f or {}
    bad = [k for k in VET_ITEMS if f.get(k) is not True]
    if f.get("verdict") != "ok" or bad:
        return f"verdict {f.get('verdict')!r} · 아니오 {bad} · reasons {f.get('reasons')!r}"
    return None


def chk_vet_ok(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    f = dict(_fields(draft))
    if ctx is not None and ctx.state is not None:
        ctx.state.memo["vet"] = (
            f  # 산출 judges.vet 재료(단계 칸 slots 는 글로 바뀌어 참·거짓·목록을 잃음)
        )
    why = vet_problem(f)
    return CheckOne("eg.vet_ok", why is None, why or "")


# ───────────────────────────── 눈 가린 판정 단계 검사 ─────────────────────────────


def _statement(ctx: Any) -> str:
    return str((ctx.state.steps or {}).get("write", "")) if ctx.state is not None else ""


def chk_assess_false(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    lab = _fields(draft).get("label")
    return CheckOne("eg.assess_false", lab == "false", f"label = {lab!r}")


def chk_assess_elsewhere(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    mt = _fields(draft).get("made_true_by")
    return CheckOne("eg.assess_elsewhere", mt == [], f"made_true_by = {mt!r}")


def chk_assess_point(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    st = _statement(ctx)
    d = _diff(ctx, ctx.unit.text, st)
    point = str(_fields(draft).get("point") or "")
    ok = d.ok and R.point_overlaps(st, point, d.at_new)
    return CheckOne("eg.assess_point", ok, f"point 「{point[:30]}」 가 바꾼 구간 밖")


def chk_assess_quote(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    q = str(_fields(draft).get("quote") or "")
    ok = bool(q.strip()) and bool(verify_quote(q, ctx.unit.text)["found"])
    return CheckOne("eg.assess_quote", ok, f"quote 「{q[:30]}」 가 원문 문장에 없음")


def codes_flagged(out: Mapping[str, Any] | None) -> list[str] | None:
    """결함 코드별 질문 칸(계약 §20.2) → 참인 코드 목록(CODE_KEYS 순). 칸이 없거나 꼴이 틀리면(다섯 칸이 모두 bool 이 아님) None — 「재지 못함」은 통과가 아님."""
    c = (out or {}).get("codes")
    if not isinstance(c, Mapping) or any(not isinstance(c.get(k), bool) for k in CODE_KEYS):
        return None
    return [k for k in CODE_KEYS if c[k]]


def codes_problem(out: Mapping[str, Any] | None) -> str | None:
    """codes 가 모두 거짓이 아니면 까닭 글(채택 = 지금 조건 ∧ codes 모두 거짓 — 계약 §20.2)."""
    got = codes_flagged(out)
    if got is None:
        return "codes 다섯 칸(ga·na·ma·ba·sa)이 참·거짓으로 다 있지 않음"
    if got:
        return "결함 코드 질문에 「예」: " + "·".join(got)
    return None


def chk_assess_codes(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    why = codes_problem(_fields(draft))
    return CheckOne("eg.assess_codes", why is None, why or "")


CHECKS = {
    "eg.vet_ok": chk_vet_ok,
    "eg.abstain": chk_abstain,
    "eg.form": chk_form,
    "eg.single_span": chk_single_span,
    "eg.declared_match": chk_declared_match,
    "eg.neg_not_added": chk_neg_not_added,
    "eg.neg_only": chk_neg_only,
    "eg.trivial": chk_trivial,
    "eg.absolutizer": chk_absolutizer,
    "eg.length": chk_length,
    "eg.number_scale": chk_number_scale,
    "eg.self_contained": chk_self_contained,
    "eg.repeat_word": chk_repeat_word,
    "eg.ref_only": chk_ref_only,
    "eg.number_order": chk_number_order,
    "eg.assess_false": chk_assess_false,
    "eg.assess_elsewhere": chk_assess_elsewhere,
    "eg.assess_point": chk_assess_point,
    "eg.assess_quote": chk_assess_quote,
    "eg.assess_codes": chk_assess_codes,
}


# ───────────────────────────── 판정 칸 코드 대조 ─────────────────────────────


def source_problem(out: Mapping[str, Any] | None) -> list[str]:
    """판정 칸의 원문 점검 세 칸 가운데 참이 아닌 것(true_vet 켬일 때 — 빠진 칸도 아님으로 셈)."""
    o = out or {}
    return [k for k in VET_ITEMS if o.get(f"src_{k}") is not True]


def judge_code_problem(
    anchor: str, statement: str, out: Mapping[str, Any] | None, *, true_vet: bool = False
) -> str | None:
    """판정 칸 최종 답을 코드가 대조 — label = false · made_true_by = [] · point 가 진술의 차이 구간과 겹침 · (true_vet) 원문 점검 세 칸 참 ·
    (판 3 — 계약 §20.2) 결함 코드별 질문 codes 다섯 칸 모두 거짓. 어기면 `c2.eg_*`(차례대로 첫째)."""
    o = out or {}
    if o.get("label") != "false":
        return "c2.eg_label"
    if o.get("made_true_by") != []:
        return "c2.eg_elsewhere"
    d = R.diff(anchor, statement)
    if not (d.ok and R.point_overlaps(statement, str(o.get("point") or ""), d.at_new)):
        return "c2.eg_point"
    if true_vet and source_problem(o):
        return "c2.eg_source"
    if codes_problem(o) is not None:
        return "c2.eg_codes"
    return None


def judge_check(ctx: Any, structured: Mapping[str, Any] | None, cell: str) -> str | None:
    """`eg.judge_check`(엔진 gc-14 plugins.judge_check) — 판정 칸만. 망침 칸(probe)은 판정의 pass/fail 그대로 감도를 잼(계약 §7)."""
    if cell != "judge":
        return None
    return judge_code_problem(
        ctx.unit.text,
        _statement(ctx),
        structured,
        true_vet=bool(getattr(ctx.params, "true_vet", False)),
    )


# ───────────────────────────── 망침 표본 ─────────────────────────────


def break_to_source(ctx: Any, text: str, per_kind: Mapping[str, int]) -> tuple[str, str] | None:
    """`eg.break_to_source` — 채택분의 진술을 원문 문장 그대로로 바꿈(「참을 틀림이라 하나」 — 계약 §7)."""
    u: ExamUnit = ctx.unit
    return ("to_source", u.text) if u.text else None


# ───────────────────────────── 산출 레코드 ─────────────────────────────


def record_id(anchor_key: str, statement: str) -> str:
    return f"egf:{anchor_key}:{R.sha(statement)[:16]}"


def build_record(ctx: Any, outcome: Any) -> list[dict[str, Any]]:
    """`eg.record` — 채택 단위마다 거짓 진술 레코드 하나(계약 §8 — exam_false_jsonl)."""
    if outcome.status != "generated":
        return []
    u: ExamUnit = ctx.unit
    env, p = ctx.shared, ctx.params
    slots = ctx.state.slots or {}
    statement = _statement(ctx)
    d = R.diff(u.text, statement)
    c2 = outcome.c2 or {}
    jx = ctx.state.memo.get("judge_extra") or {}
    pk = env._pack()
    ji = env.judge_identity() if hasattr(env, "judge_identity") else None
    meta = u.rec.get("meta") or {}
    anc = u.rec.get("anchor") or {}
    last_key = (outcome.attempts[-1] if outcome.attempts else {}).get("unit_key")
    vet = ctx.state.memo.get("vet") if getattr(p, "true_vet", False) else None
    rec = {
        "id": record_id(u.id, statement),
        "meta": {
            k: meta.get(k)
            for k in (
                "source",
                "source_doc_id",
                "unit_key",
                "topic_key",
                "subject",
                "split",
                "exposure_key",
            )
        },
        "anchor": {
            "key": u.id,
            "doc_id": anc.get("doc_id"),
            "start": anc.get("start"),
            "end": anc.get("end"),
            "text": u.text,
        },
        "statement": statement,
        "edit": {
            "kind": "gen",
            "gen_kind": slots.get("write.kind"),
            "at": [d.at[0], d.at[1]],
            "from": d.frm,
            "to": d.to,
        },
        "judges": {
            "assess": {
                "model": p.model.name,
                "label": slots.get("assess.label"),
                "point": slots.get("assess.point"),
                "quote": slots.get("assess.quote"),
            },
            "judge": {
                "model": (ji or {}).get("name") or p.model.name,
                "outcome": c2.get("outcome"),
                "label": jx.get("label"),
                "point": jx.get("point"),
                "reasons": list(c2.get("reasons") or []),
                "quotes": [
                    {"claim": q.get("claim"), "quote": q.get("quote")}
                    for q in (c2.get("quotes") or [])
                    if isinstance(q, dict)
                ],
            },
            # 참 보기 판정(계약 §17) — true_vet 끔이면 null. assess = 눈 가린 Qwen 단계 답, judge = 판정 칸의 원문 점검 세 칸
            "vet": None
            if vet is None
            else {
                "assess": {
                    "model": p.model.name,
                    "outcome": vet.get(
                        "verdict"
                    ),  # 단계 답 verdict(ok|bad) — 레코드 칸 이름은 judges.judge 와 같은 outcome
                    **{k: vet.get(k) for k in VET_ITEMS},
                    "reasons": list(vet.get("reasons") or []),
                },
                "judge": {
                    "model": (ji or {}).get("name") or p.model.name,
                    **{k: jx.get(f"src_{k}") for k in VET_ITEMS},
                },
            },
        },
        "gen": {
            "unit_id": u.id,
            "unit_key": last_key,
            # 계약 §8 주석 글자 그대로 = 원문 문서 학습 뷰 글 sha256 — 풀 레코드 meta.doc_sha256 을 옮김(EG1 이 지음 · D2-0703 ③). 단위 열쇠 입력은 그대로 닻 문장 sha
            "chunk_sha256": meta.get("doc_sha256"),
            "use": "pilot_only" if p.scope == "pilot" else "train",
            "pack": {"id": pk.id, "version": pk.version, "request_digest": pk.request_digest},
            "generator": {"name": p.model.name, "family": p.model.family},
            "attempts": len(outcome.attempts),
            "flags": [],
        },
    }
    outcome.piece_ids = [rec["id"]]
    return [rec]


__all__ = [
    "CODE_KEYS",
    "chk_assess_codes",
    "chk_number_order",
    "chk_ref_only",
    "chk_repeat_word",
    "codes_flagged",
    "codes_problem",
    "VET_ITEMS",
    "chk_vet_ok",
    "source_problem",
    "vet_problem",
    "C2_CODES",
    "CHECKS",
    "RECORD_RULE",
    "break_to_source",
    "build_record",
    "judge_check",
    "judge_code_problem",
    "record_id",
]
