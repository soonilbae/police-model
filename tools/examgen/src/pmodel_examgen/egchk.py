# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(R)
"""검사 쪽 플러그인의 몸 — check(§5 표)·judge_check(판정 칸 코드 대조)·breaker(망침 표본)·record(산출 레코드). docs/tools/examgen.md §5·§7·§8.

검사 몸은 순수 함수 모듈 `egrules` 에 있고, 여기서는 엔진 꼴(`CheckOne`)로 감싼다. postcheck 는 같은 함수를 산출에 다시 돌린다(자기 인증 금지).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from . import egaccept as A
from . import egrules as R
from ._vendor.pmodel_gen.packflow import CheckOne
from .plan import ExamUnit

#: 판정 칸 코드 대조 이름(엔진 gc-14 judge_check — 차례대로 첫째만). c2.eg_codes = 판 3(EJ1 — 계약 §20.2): 결함 코드별 질문 codes 가운데 하나라도 참
C2_CODES = ("c2.eg_label", "c2.eg_elsewhere", "c2.eg_point", "c2.eg_source", "c2.eg_codes")
#: 결함 코드별 질문 칸(계약 §20.2 — 코드 뜻의 정본 trainset §22.32.1 ①): ga (가) · na (나) · ma (마) · ba (바) · sa (사). 순서 = 계약 표(정본 egaccept)
CODE_KEYS: tuple[str, ...] = A.CODE_KEYS
#: 산출 레코드 판(장부·measure 에 남음) — egf-2: judges.vet(참 보기 판정 두 칸) · gen.chunk_sha256 = 풀 meta.doc_sha256(문서 학습 뷰 글 sha — 계약 §8 글자, EG2b) ·
#: egf-3: 채택 규칙 판 2(§20.11 X2) — judges.judge.outcome = 판 2 판단의 판정 칸 몫(채택분은 pass — 모델 verdict 가 fail 이어도) · gen.flags = EG_FLAGS_V1 가운데 켜진 것
RECORD_RULE = "egf-3"
#: 참 보기 판정 세 항목(눈 가린 Qwen 단계 칸 이름 = 판정 칸 src_<이름>)
VET_ITEMS = A.VET_ITEMS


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


def chk_no_delete(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    """묶음 판 6(계약 §20.12 ④ 1) — 지움 금지. 한 자리 차이가 아니면 재지 않음(eg.single_span 이 이미 탈락시킴)."""
    d = _diff(ctx, ctx.unit.text, draft.text)
    if not d.ok:
        return CheckOne("eg.no_delete", None, "한 자리 차이가 아니어서 재지 않음")
    why = R.deletion_only(d)
    return CheckOne("eg.no_delete", why is None, why or "")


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
    """판 5(§20.11 ③ (다)) — **기록만**(탈락시키지 않음): 고친 셈(최소 구간 겹침 — 한 조각 차이를 요구하지 않음)으로 point 밖이면 「통과 + 메모」(표지 assess_point_miss).
    검사는 돌았고 탈락을 내지 않았다는 뜻으로 pass — 건너뜀(skip)으로 두면 밖인 시도만 모인 run 이 eg.checks_ran(「실행 안 함」)에 걸림(EJ3 시험자 지적)."""
    st = _statement(ctx)
    point = str(_fields(draft).get("point") or "")
    if A.point_miss(ctx.unit.text, st, _fields(draft)):
        return CheckOne(
            "eg.assess_point",
            True,
            note=f"eg.assess_point 기록만 — point 「{point[:30]}」 가 바꾼 구간 밖",
        )
    return CheckOne("eg.assess_point", True)


def chk_assess_quote(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    """판 5 — **기록만**: 고친 셈(공백을 지운 포함 관계)으로 quote 가 원문 문장에 없으면 「통과 + 메모」(표지 assess_quote_miss — 까닭은 eg.assess_point 와 같음)."""
    q = str(_fields(draft).get("quote") or "")
    if not A.quote_found(q, ctx.unit.text):
        return CheckOne(
            "eg.assess_quote",
            True,
            note=f"eg.assess_quote 기록만 — quote 「{q[:30]}」 가 원문 문장에 없음",
        )
    return CheckOne("eg.assess_quote", True)


#: 결함 코드별 질문 칸 → 참인 코드 목록(정본 egaccept — 옛 이름 그대로 둠)
codes_flagged = A.codes_flagged


def codes_problem(out: Mapping[str, Any] | None) -> str | None:
    """codes 가 모두 거짓이 아니면 까닭 글(판 3·4 의 채택 조건 — 묶음 판 4 이전 레코드 재검사·measure 용. 판 5 의 판단은 egaccept)."""
    got = codes_flagged(out)
    if got is None:
        return "codes 다섯 칸(ga·na·ma·ba·sa)이 참·거짓으로 다 있지 않음"
    if got:
        return "결함 코드 질문에 「예」: " + "·".join(got)
    return None


def hard_codes_problem(out: Mapping[str, Any] | None) -> str | None:
    """판 5(§20.11 ③ (가)) — 경성 코드 (나)·(사) 가 참이거나 codes 칸을 못 읽으면 까닭 글. (가)(마) 는 기록만, (바) 는 쉬움 표."""
    got = codes_flagged(out)
    if got is None:
        return "codes 다섯 칸(ga·na·ma·ba·sa)이 참·거짓으로 다 있지 않음"
    bad = [k for k in got if k in A.HARD_CODES]
    if bad:
        return "경성 결함 코드 질문에 「예」: " + "·".join(bad)
    return None


def chk_assess_codes(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    """판 5 — 경성 (나)(사)·칸 못 읽음만 탈락. 켜진 (가)(마)(바) 는 메모(기록만·쉬움 표는 eg.easy_vote)."""
    why = hard_codes_problem(_fields(draft))
    if why is not None:
        return CheckOne("eg.assess_codes", False, why)
    soft = [k for k in (codes_flagged(_fields(draft)) or []) if k not in A.HARD_CODES]
    if soft:
        return CheckOne(
            "eg.assess_codes", True, note="eg.assess_codes 기록만·표 — " + "·".join(soft)
        )
    return CheckOne("eg.assess_codes", True)


def chk_easy_vote(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    """판 5(§20.11 ③ (나)) — 눈 가린 판정 단계 쉬움 표: 엔진 gc-16 반복 표(`steps[].votes`)의 답 묶음이 모두 codes.ba 면 탈락(판정을 부르지 않음).
    반복 표가 없으면(첫 호출이 이미 탈락해 둘째를 부르지 않음 · 보정의 반복 없는 단계) 재지 않음."""
    votes = ((ctx.state.memo.get("votes") or {}) if ctx.state is not None else {}).get(
        draft.step or ""
    )
    if not votes:
        return CheckOne(A.EASY_VOTE, None, "반복 표 없음 — 재지 않음")
    why = A.assess_vote_problem(votes)
    n = A.vote_count(A.ba_vote(v) for v in votes)
    if why is None and n:
        return CheckOne(A.EASY_VOTE, True, note=f"eg.easy_vote 쉬움 표 {n}/{len(votes)}")
    return CheckOne(A.EASY_VOTE, why is None, why or "")


CHECKS = {
    "eg.vet_ok": chk_vet_ok,
    "eg.abstain": chk_abstain,
    "eg.form": chk_form,
    "eg.single_span": chk_single_span,
    "eg.declared_match": chk_declared_match,
    "eg.neg_not_added": chk_neg_not_added,
    "eg.neg_only": chk_neg_only,
    "eg.trivial": chk_trivial,
    "eg.no_delete": chk_no_delete,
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
    "eg.easy_vote": chk_easy_vote,
}


# ───────────────────────────── 판정 칸 코드 대조 ─────────────────────────────


def source_problem(out: Mapping[str, Any] | None) -> list[str]:
    """판정 칸의 원문 점검 세 칸 가운데 참이 아닌 것(true_vet 켬일 때 — 빠진 칸도 아님으로 셈)."""
    return A.source_problem(out)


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
    if A.point_miss(
        anchor, statement, o
    ):  # 판 5(§20.11 X1): 고친 셈 — 최소 구간 겹침(한 조각 차이를 요구하지 않음)
        return "c2.eg_point"
    if true_vet and source_problem(o):
        return "c2.eg_source"
    if codes_problem(o) is not None:
        return "c2.eg_codes"
    return None


def judge_decide(ctx: Any, structured: Mapping[str, Any] | None, res: Any, cell: str) -> str | None:
    """`eg.judge_decide`(엔진 gc-16 plugins.judge_decide — 채택 규칙 판 2, 계약 §20.11 ③) — 판정 칸만(망침 칸은 None → 판정의 pass/fail 그대로 감도를 잼, 계약 §7).
    판정 칸 최종 결과 = J 경성 → 그 이름 · 표(눈 가린 판정 반복 표의 ba + J 쉬움) ≥ 2 → c2.eg.easy_vote · 그 밖 pass(모델 verdict 가 fail 이어도 기록만 항목뿐이면 pass).
    레코드 표지 재료로 구조 출력·인용 재대조 결과를 단위 메모에 남긴다."""
    if cell != "judge":
        return None
    votes = ((ctx.state.memo.get("votes") or {}) if ctx.state is not None else {}).get(
        "assess"
    ) or []
    if ctx.state is not None:
        ctx.state.memo["eg.judge_raw"] = {
            "structured": dict(structured or {}),
            "quote_miss": A.quote_miss(res.verdict, res.quotes),
        }
    return A.decide_judge(structured, votes)


def judge_check(ctx: Any, structured: Mapping[str, Any] | None, cell: str) -> str | None:
    """`eg.judge_check`(엔진 gc-14 plugins.judge_check) — 판정 칸만. 망침 칸(probe)은 판정의 pass/fail 그대로 감도를 잼(계약 §7).
    묶음 판 5 에서는 판정 결정 훅(`eg.judge_decide`)이 판정 칸 결과를 정해 엔진이 이 플러그인을 부르지 않는다(판 4 이하 묶음·시험용으로 남김)."""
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
    votes = (ctx.state.memo.get("votes") or {}).get("assess") or []
    raw = ctx.state.memo.get("eg.judge_raw") or {}
    flags = A.flags_of(
        anchor=u.text,
        statement=statement,
        a1=votes[0] if votes else None,
        a2=votes[1] if len(votes) > 1 else None,
        j=raw.get("structured"),
        j_quote_miss=bool(raw.get("quote_miss")),
        true_vet=bool(getattr(p, "true_vet", False)),
    )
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
            # 판 5(§20.11 X2): 채택 규칙 판 2 의 기록만 표지(EG_FLAGS_V1 가운데 켜진 것 — 정렬). postcheck eg.rederive 가 장부에서 다시 셈
            "flags": flags,
        },
    }
    outcome.piece_ids = [rec["id"]]
    return [rec]


__all__ = [
    "CODE_KEYS",
    "chk_assess_codes",
    "chk_easy_vote",
    "hard_codes_problem",
    "judge_decide",
    "chk_no_delete",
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
