# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(CC·FM·NH·PF·T·V)
"""검사 쪽 플러그인의 몸 — check·breaker·record·run 끝 훅(docs/tools/casegen.md §5·§6.1·§8.1).

- 검사 플러그인은 검사 id 하나마다 등록되지만 몸은 하나: 단계(`render`·`questions`)마다 그 글로 `CaseView` 를 짓고 검사 모듈 `casecheck` 를 한 번 돌려
  (단위 메모에 둠) 그 id 의 지적만 돌려준다. 외부 대조(`cg.eval_match`·`cg.eval_near`)는 사본 밖이라 여기서.
- 레코드 `cg.record` — 판정을 통과한 사건의 문항마다 레코드 하나(부모 꼴 `synthetic_sft_jsonl` 그대로 + `meta.case`).
- run 끝 `after_run` — `cg.dedup`(같은 run 안 같은 질문·같은 틀) → `cg.length_balance`(정답이 가장 긴 보기 몫 ≤ 상한) → 사건의 기록 근거 비율이 깨지면 나머지도 탈락(record_ratio).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from . import casecheck as CC
from . import cgtypes as T
from . import cgview as V
from . import forms as FM
from . import nearhash as NH
from ._vendor.pmodel_gen import packflow as PF
from .cgtypes import CaseUnit
from .params import SHARE_TAG

RECORD_RULE = "cg-record-1"
RENDER_CHECKS = (
    "cg.k0_shape",
    "cg.k1_names",
    "cg.k2_source_ids",
    "cg.k2_copy",
    "cg.k3_consistency",
    "cg.k8_changes",
    "cg.no_meta_phrase",
)
QUESTION_CHECKS = (
    "cg.k5_basis",
    "cg.k5_old_law",
    "cg.k5_held_article",
    "cg.k6_leak",
    "cg.options",
    "cg.record_needed",
    "cg.forms_distinct",
    "cg.k9_law_time",
    "cg.answer_from_skeleton",
    "cg.a_no_new_values",
    "cg.a_no_new_names",
    "cg.eval_match",
    "cg.eval_near",
)
ANSWER_LINE = {
    "choice": "답은 마지막 줄에 「답: 보기 번호」 꼴로 쓰십시오.",
    "short": "답은 마지막 줄에 「답: 단답」 꼴로 쓰십시오.",
    "set": "답은 마지막 줄에 「답: 조문 목록(법령 이름 제N조, …)」 꼴로 쓰십시오.",
    "date": "답은 마지막 줄에 「답: YYYY. M. D.」 꼴로 쓰십시오.",
    "amount": "답은 마지막 줄에 「답: 금액(원)」 꼴로 쓰십시오.",
}
CIRCLED = "①②③④"
#: 풀이가 보기를 숫자(「보기 2」·「3번」)·순서 낱말(「두 번째 보기」·「둘째」·「마지막 보기」)·「(2)」·조 뒤 원문자(「제347조①」)로 가리키면
#: 정답 위치를 섞지 않음 — 번호 옮김을 장담 못 함(data-engineer CG2 검증 ★2)
_OPT_NUM_REF = re.compile(
    r"보기\s*[1-4]|(?<![0-9])[1-4]\s*번|조\s*[①②③④]|(?:첫|두|세|네|둘|셋|넷)\s*(?:번\s*)?째|마지막\s*보기|\(\s*[1-4]\s*\)"
)


def shuffle_choice(
    q: CC.Question, raw_rationale: str, idx: Mapping[str, Any], *, seed: int, unit_id: str, qi: int
) -> CC.Question:
    """정답 위치 섞기(계약 §5.2 `cg.length_balance` 행 「정답 위치는 레코드를 지을 때 seed 로 섞음」) — 객관식 4지만. 결정적(sha256 순).
    풀이의 원문자 ①~④ 는 **번호를 풀기 전** 모델 글에서 옮긴 뒤 근거 번호를 다시 푼다(도구가 자른 법령 인용 속 항 번호 ①② 는 건드리지 않음)."""
    if q.answer_kind != "choice" or len(q.options) != 4 or not q.answer.strip().isdigit():
        return q
    a = int(q.answer.strip()) - 1
    if not 0 <= a < 4 or _OPT_NUM_REF.search(CC.nfc(raw_rationale)):
        return q
    order = sorted(range(4), key=lambda i: sha(f"cg-pos:{seed}:{unit_id}:{qi}:{i}"))
    new_pos = {old: k for k, old in enumerate(order)}
    moved = re.sub(
        "[①②③④]", lambda m: CIRCLED[new_pos[CIRCLED.index(m.group(0))]], CC.nfc(raw_rationale)
    )
    rationale, _bad = V.fill_rationale(moved, idx)
    return dataclasses.replace(
        q,
        options=tuple(q.options[i] for i in order),
        answer=str(new_pos[a] + 1),
        rationale=rationale,
    )


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _sources(u: CaseUnit, env: Any) -> dict[str, str]:
    """근거 좌표 대조용 원천 글 — 판결 문서·법령 문서(자리에 실린 것). 실행 환경이 원천 글을 주지 않으면 빈 표(좌표 대조는 사후 검사가 입력에서 다시)."""
    fn = getattr(env, "source_texts", None)
    return fn(u) if fn is not None else {}


def run_case_checks(ctx: Any, draft: Any) -> list[CC.Hit]:
    """단계 글 → 그 단계 검사 전부(단위 메모 — 같은 시도에서 한 번)."""
    u: CaseUnit = ctx.unit
    env = ctx.shared
    p = ctx.params
    key = ("cg", draft.step, draft.attempt, sha(draft.text or ""))
    memo = ctx.state.memo
    if key in memo:
        return memo[key]  # type: ignore[no-any-return]
    hits: list[CC.Hit] = []
    if draft.step == "render":
        b = V.build_view(u, env, draft.text)
        if b.error:
            hits = [CC.Hit("cg.k0_shape", b.error)]
        else:
            hits, n = CC.case_checks(
                b.view,
                blocklist=env.tables.blocklist,
                facts_text=u.facts,
                copy_max=p.copy_max_chars,
                facts_also=(V.shifted_facts(u), V.shown_facts(u, env.tables.regions)),
            )
            memo[("cg_copy", draft.attempt)] = n
    else:
        render_text = (ctx.state.steps or {}).get("render")
        b = V.build_view(u, env, render_text, draft.text)
        if b.error:
            hits = [CC.Hit("cg.forms_distinct", b.error)]
        else:
            for qid, bad in b.unknown.items():
                hits.append(CC.Hit("cg.k5_basis", f"풀지 못한 근거 번호 {bad[:3]}", qid))
            hits += CC.question_checks(
                b.view,
                sources=_sources(u, env),
                mn=p.record_evidence_min.min,
                of=p.record_evidence_min.of,
            )
            hits += eval_hits(b.view, env, p)
    memo[key] = hits
    return hits


def eval_hits(v: CC.CaseView, env: Any, p: Any) -> list[CC.Hit]:
    """`cg.eval_match`·`cg.eval_near` — 질문(·질문+정답)의 `norm-1` 열쇠가 차단목록 파생 층에 없음 · 봉인 문항 근접 색인과 근접 아님(sftgen 같은 규칙)."""
    h: list[CC.Hit] = []
    for q in v.questions:
        if any(k in env.keys for k in eval_keys(q)):
            h.append(CC.Hit("cg.eval_match", "질문이 차단목록 파생 층 열쇠와 같음", q.qid))
        if env.near is not None and p.near_dup is not None:
            nr = NH.near_check(
                q.question,
                env.near,
                short_min_words=p.near_dup.short_min_words,
                answer_token_vocab=p.near_dup.answer_token_vocab,
            )
            if nr.near:
                h.append(CC.Hit("cg.eval_near", f"봉인 문항과 근접({nr.how})", q.qid))
    return h


def key_question_answer(question: str, answer: str) -> str:
    """질문+정답 열쇠(norm-1 — sftgen key_question_answer 와 같은 규칙)."""
    return NH.sha("qa:" + NH.norm(question) + "\n" + NH.norm(answer))


def eval_keys(q: CC.Question) -> list[str]:
    return [NH.key_question(q.question), key_question_answer(q.question, CC.answer_text(q))]


def _make(cid: str) -> Any:
    def check(ctx: Any, draft: Any, args: Mapping[str, Any]) -> list[PF.CheckOne] | PF.CheckOne:
        hits = [h for h in run_case_checks(ctx, draft) if h.check == cid]
        if not hits:
            return PF.CheckOne(cid, True)
        return [PF.CheckOne(cid, False, f"{h.qid + ': ' if h.qid else ''}{h.detail}") for h in hits]

    check.__name__ = "check_" + cid.replace(".", "_")
    check.__qualname__ = check.__name__
    return check


CHECKS = {cid: _make(cid) for cid in (*RENDER_CHECKS, *QUESTION_CHECKS)}


# ───────────────────────────── 망침(판정 감도) ─────────────────────────────


def break_answer(ctx: Any, text: str, per_kind: Mapping[str, int]) -> tuple[str, str] | None:
    """`cg.break_answer` — 통과 문항의 정답을 다른 보기로(객관식) 또는 값을 바꿔(날짜·금액) 망침. 갈래는 덜 쓴 쪽부터."""
    raw, err = V.parse_questions(text)
    if err or not raw:
        return None
    for kind in sorted(("answer_swap", "value_shift"), key=lambda k: per_kind.get(k, 0)):
        qs = json.loads(json.dumps(raw, ensure_ascii=False))
        for q in qs:
            form = str(q.get("form") or "")
            ak = str(FM.FORMS.get(form, {}).get("answer_kind") or "")
            if kind == "answer_swap" and ak == "choice" and str(q.get("answer")).strip().isdigit():
                a = int(str(q["answer"]).strip())
                q["answer"] = str(a % 4 + 1)
                return kind, json.dumps(qs, ensure_ascii=False)
            if kind == "value_shift" and ak in ("amount", "date"):
                q["answer"] = str(q.get("answer")) + "(정정: 1년 뒤)" if ak == "date" else "1원"
                return kind, json.dumps(qs, ensure_ascii=False)
    return None


# ───────────────────────────── 레코드 ─────────────────────────────


def user_turn(documents: Sequence[tuple[str, str]], q: CC.Question) -> str:
    opts = "\n".join(f"{CIRCLED[i]} {o}" for i, o in enumerate(q.options)) if q.options else ""
    parts = [f"<기록>\n{V.render_record(documents)}\n</기록>", q.question]
    if opts:
        parts.append(opts)
    parts.append(ANSWER_LINE.get(q.answer_kind, ANSWER_LINE["short"]))
    return "\n\n".join(parts[:2]) + "\n" + "\n".join(parts[2:])


def answer_line(q: CC.Question) -> str:
    if q.answer_kind == "choice" and q.answer.strip().isdigit() and 1 <= int(q.answer.strip()) <= 4:
        return f"답: {CIRCLED[int(q.answer.strip()) - 1]}"
    return f"답: {q.answer}"


def build_record(ctx: Any, outcome: Any) -> list[dict[str, Any]]:
    """`cg.record` — 판정을 통과한 사건의 문항마다 레코드(계약 §8.1). 응답 = 풀이(번호를 도구가 자른 근거 글로 푼 것) + 마지막 줄 「답: …」."""
    if outcome.status != "generated":
        return []
    u: CaseUnit = ctx.unit
    env, p = ctx.shared, ctx.params
    steps = ctx.state.steps or {}
    b = V.build_view(u, env, steps.get("render"), outcome.text)
    v = b.view
    sk = u.sk
    assert sk is not None
    c2 = outcome.c2 or {}
    last_key = (outcome.attempts[-1] if outcome.attempts else {}).get("unit_key")
    pk = env._pack()
    judge_name = (
        (env.judge_identity() or {}).get("name") if hasattr(env, "judge_identity") else None
    )
    tool_changes = [
        {
            "kind": "name",
            "what": role,
            "from": role,
            "to": name,
            "affects_conclusion": False,
            "why": "도구가 정한 가상 이름",
        }
        for role, name in sk.cast
    ]
    if sk.region[0]:
        tool_changes.append(
            {
                "kind": "place",
                "what": "사건 장소",
                "from": "원천 장소",
                "to": " ".join(x for x in sk.region if x),
                "affects_conclusion": False,
                "why": "도구가 정한 가상 지명",
            }
        )
    if sk.year_shift:
        tool_changes.append(
            {
                "kind": "date_shift",
                "what": "모든 날짜",
                "from": "원천 날짜",
                "to": f"{sk.year_shift:+d}년",
                "affects_conclusion": False,
                "why": "사건 안 간격을 지키는 해 단위 이동",
            }
        )
    changes = tool_changes + [dict(x) for x in (v.facts_changed or ())]
    recs: list[dict[str, Any]] = []
    record_chars = sum(len(t) for _n, t in v.documents)
    raw_qs, _err = V.parse_questions(outcome.text)
    idx = V.sents_index(u, v.documents)
    for i, q0 in enumerate(v.questions, 1):
        raw_rat = str((raw_qs[i - 1] if i - 1 < len(raw_qs) else {}).get("rationale") or "")
        q = shuffle_choice(q0, raw_rat, idx, seed=p.seed, unit_id=u.id, qi=i)
        user = user_turn(v.documents, q)
        asst = (q.rationale.strip() + "\n" + answer_line(q)).strip()
        rid = f"casegen:{u.id}#{i:02d}-{q.form}"
        recs.append(
            {
                "id": rid,
                "task_name": f"casegen.{q.form}",
                "messages": [
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": asst},
                ],
                "meta": {
                    "source": "precedent",
                    "source_doc_id": u.id,
                    "unit_key": None,
                    "group_id": u.group_id or u.id,
                    "split": "train",
                    "rule_version": RECORD_RULE,
                    "qa": {"question": user, "answer": asst},
                    "task": {"family": "case", "form": q.form, "share_tags": [SHARE_TAG]},
                    "context": {"doc_id": None, "chunk_id": None, "mode": "none", "chars": 0},
                    "exposure_key": f"case:{u.id}",
                    "gen": {
                        "unit_id": u.id,
                        "unit_key": last_key,
                        "chunk_sha256": u.judgment_sha256,
                        "use": "pilot_only" if p.scope == "pilot" else "train",
                        "pack": {
                            "id": pk.id,
                            "version": pk.version,
                            "request_digest": pk.request_digest,
                        },
                        "generator": {"name": p.model.name, "family": p.model.family},
                        "judge": {
                            "model": judge_name or p.model.name,
                            "outcome": "pass",
                            "items": list(c2.get("checklist") or []),
                            # 판정 인용 가운데 범죄사실 절 글은 레코드에 싣지 않음(D2-0602 — 판정 칸은 범죄사실을 보지만 원천 날짜·지명이 레코드에 실리지 않게)
                            "quotes": [
                                x
                                for x in (c2.get("quotes") or [])
                                if not T.quote_in_facts(
                                    u.facts,
                                    str((x or {}).get("quote") or "")
                                    if isinstance(x, dict)
                                    else str(x),
                                )
                            ],
                        },
                        "form": q.form,
                        "stratum": "precedent",
                        "asker": "officer",
                        "core": {"kind": "none", "spans": []},
                        "evidence": [],
                        "attempts": len(outcome.attempts),
                        "flags": [],
                    },
                    "case": {
                        "case_id": u.id,
                        "source_doc_id": u.id,
                        "form": q.form,
                        "answer_kind": q.answer_kind,
                        "answer_fixed_by": q.fixed_by,
                        "record_needed": q.record_needed,
                        "record_chars": record_chars,
                        "facts_changed": changes,
                        "additions": list(v.additions or ()),
                        "evidence": [
                            {
                                "source": e.source,
                                "doc_id": e.doc_id,
                                "start": e.start,
                                "end": e.end,
                                "quote": e.quote,
                            }
                            for e in q.evidence
                        ],
                        "offense": list(sk.offenses),
                        "old_law": list(sk.old_law),
                        "revised_since": list(sk.revised_since),
                        "documents": [{"name": n, "text": t} for n, t in v.documents],
                        "answer": q.answer,
                        "options": list(q.options),
                        "gold": (dict(u.gold[q.form]) if q.form in u.gold else None),
                    },
                },
            }
        )
    outcome.piece_ids = [r["id"] for r in recs]
    return recs


# ───────────────────────────── run 끝 ─────────────────────────────


def _drop(o: Any, reason: str, info: Mapping[str, Any], ids: set[str] | None = None) -> None:
    """채택 사건에서 레코드를 내림 — ids 가 None 이면 사건 전부(상태를 check_failed{c1, reason} 로)."""
    keep = [r for r in o.records if ids is not None and r["id"] not in ids]
    gone = [r["id"] for r in o.records if r not in keep]
    o.extra.setdefault("dropped", []).append({"reason": reason, "ids": gone, **dict(info)})
    o.records = keep
    o.piece_ids = [r["id"] for r in keep]
    if not keep:
        o.status, o.stage, o.reasons = "check_failed", "c1", [reason]
        o.text = None
        if o.attempts:
            o.attempts[-1].setdefault("c1", {})[reason] = "fail"


#: 마지막 run 끝 훅의 셈(같은 프로세스의 measure 훅이 읽음 — 엔진 after_run 은 돌려준 값을 쓰지 않음)
LAST: dict[str, Any] = {}


def after_run(outcomes: Sequence[Any], units: Mapping[str, Any]) -> dict[str, Any]:
    """run 끝 — `cg.dedup`(같은 정규화 질문·같은 숫자·이름 가린 틀은 앞선 것만) → `cg.length_balance` → 기록 근거 비율 재셈(`record_ratio`). 결정적(자리 id 순·sha256 역순)."""
    seen_q: dict[str, str] = {}
    seen_t: dict[str, str] = {}
    info: dict[str, Any] = {"dedup": 0, "length_balance": None, "record_ratio": 0}
    live = sorted(
        (o for o in outcomes if o.status == "generated" and o.records), key=lambda o: o.unit_id
    )
    for o in live:
        u = units[o.unit_id]
        names = [n for _r, n in u.sk.cast] if u.sk else []
        dup = set()
        for r in o.records:
            q = r["meta"]["case"]
            stem = _stem(r)
            k1, k2 = CC.norm_question(stem), CC.masked_template(stem, names)
            if k1 in seen_q or k2 in seen_t:
                dup.add(r["id"])
                continue
            seen_q[k1] = r["id"]
            seen_t[k2] = r["id"]
            del q
        if dup:
            info["dedup"] += len(dup)
            _drop(o, "cg.dedup", {}, dup)
    items = [
        (r["id"], r["meta"]["case"]["options"], r["meta"]["case"]["answer"])
        for o in live
        for r in o.records
        if r["meta"]["case"]["answer_kind"] == "choice"
    ]
    lim = next((units[o.unit_id].limits for o in live), {}) or {}
    drop, lb = CC.length_balance_drop(
        items,
        float(lim.get("longest_option_max", 0.30)),
        order_key=lambda qid: sha(qid.split("#", 1)[0]) + qid,
    )
    info["length_balance"] = lb
    dset = set(drop)
    for o in live:
        hit = {r["id"] for r in o.records if r["id"] in dset}
        if hit:
            _drop(o, "cg.length_balance", {}, hit)
    mn, of = int(lim.get("rmin", 2)), int(lim.get("rof", 3))
    for o in live:
        if not o.records:
            continue
        n = len(o.records)
        with_rec = sum(
            1
            for r in o.records
            if any(e["source"] == "record" for e in r["meta"]["case"]["evidence"])
        )
        if with_rec < FM.needed_of(n, mn, of):
            info["record_ratio"] += 1
            _drop(o, "cg.record_ratio", {"with_record": with_rec, "n": n})
    LAST.clear()
    LAST.update(info)
    return info


def _stem(r: Mapping[str, Any]) -> str:
    """레코드 user 턴에서 질문 글만(기록·보기·답 꼴 줄 뺌)."""
    user = str(r["messages"][0]["content"])
    body = user.split("</기록>", 1)[-1].strip()
    return body.split("\n", 1)[0]


__all__ = [
    "CHECKS",
    "QUESTION_CHECKS",
    "RENDER_CHECKS",
    "after_run",
    "break_answer",
    "build_record",
    "eval_keys",
    "key_question_answer",
    "run_case_checks",
]
