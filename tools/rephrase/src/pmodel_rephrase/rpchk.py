# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·FC·G·RC·SCK)
"""다르게쓰기 **검사 쪽** 코드 — 마지막 요청이 나간 뒤 판정·기록만 바꾸는 것(엔진 설계 §E4.4·GE47): C1 결정 검사·다양성·후보 고르기 순위·망침(breaker)·산출 레코드 짓기.

이 모듈은 `rpreq`(요청 쪽)를 import 하지 않는다 — 그래서 요청 쪽만 고친 것은 `checker_version` 을 바꾸지 않는다(import 닫힘 지문). 요청 쪽 `check_draft` 도구가 이 모듈을 import 하는 것은 의도다(검사 결과가 대화에 들어가는 길).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import diversity as D
from . import gencore as G
from . import rpcheck as RC
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen.packflow import CheckOne, Scored
from .rptypes import TOOL, Unit, norm1, speech_level_of

C1_IDS = (
    "c1.form_parse",
    "c1.refusal",
    "c1.empty_form",
    "c1.think_leak",
    "c1.truncated",
    "c1.call_limit",
    *RC.PARENTS,  # 판 2.13 — 합친 15개(boundary_pairs·proviso·truncation·joined_words·qualifiers 는 다른 검사의 한 갈래로 들어감)
    "rp.eval_match",
    D.CHECK_ID,  # 판 2.11 — config fact_checks 에 diversity 가 있을 때만 c1 표에 나옴(c1_of 가 아니면 지움)
)
CHECK_SHORT = {
    "numbers": "rp.numbers",
    "polarity": "rp.polarity",
    "modality": "rp.modality",
    "fluency": "rp.fluency",
    "conditions": "rp.conditions",
    "table_rows": "rp.table_rows",
    "hedges": "rp.hedges",
    "legal_terms": "rp.legal_terms",
    "diversity": "rp.diversity",
    # 판 2.13 — 합친 검사의 옛 이름은 별칭(합친 검사를 켬)
    "proviso": "rp.conditions",
    "truncation": "rp.fluency",
    "joined_words": "rp.fluency",
    "qualifiers": "rp.hedges",
}
ALWAYS_ON = (
    "rp.no_new_entities",
    "rp.length_ratio",
    "rp.law_verbatim",
    "rp.format_artifacts",
    "rp.structure_added",
    "rp.broken_chars",
    "rp.structured_keep",  # 판 2.10 — 구조 요약 문체만 판정(그 밖은 skip)
)


def eval_hit(text: str, keys: set[str], *, min_len: int = 12) -> str | None:
    """출력 쪽 「같음」(생성 공통 §G7.3) — 출력의 줄·문장 하나가 차단목록 파생 층 열쇠(norm-1)와 같으면 그 열쇠. pbench·mix 의 norm-1 사본 규칙."""
    if not keys:
        return None
    pieces = [text, *text.split("\n")]
    for ln in list(pieces):
        pieces += [s for s in re.split(r"(?<=[.!?。])\s+", ln) if s]
    for s in pieces:
        n = norm1(s)
        if len(n) >= min_len and "sha256:" + hashlib.sha256(n.encode()).hexdigest() in keys:
            return "sha256:" + hashlib.sha256(n.encode()).hexdigest()
    return None


def run_fact_checks(env: Any, unit: Unit, text: str) -> list[FC.CheckResult]:
    """C1 결정적 검사 — 판 2.13: 합친 15개(rpcheck.run) + 다양성(켠 때만). 켜지 않은 검사·합친 뒤에도 탈락시키지 않는 갈래는 「기록만」(2차 판정이 사용자 메시지의 기계 검사 요약에서 봄)."""
    on = env.enabled_checks()
    out = RC.run(
        unit.text,
        text,
        legal=unit.legal,
        style=unit.style,
        on=on,
        boundary_terms=env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
        boundary_on=bool(env.p.boundary_terms),
        known_names=env.law_names.values(),
        speech_level=speech_level_of(env.p, unit.audience),
    )
    if D.CHECK_ID in on:  # 판 2.11 — 켠 때만(끄면 c1 표에도 안 나옴: 옛 장부 모양 그대로)
        out.append(D.check(diversity_of(env, unit, text), mode=env.p.diversity_mode))
    return out


def diversity_of(env: Any, unit: Unit, text: str) -> D.Diversity:
    """글 하나의 다양성 측정(자유 글 기준 — diversity.py). 검사를 껐어도 기록·n-best 선별·measure 에 씀."""
    return D.measure(
        unit.text,
        text,
        unit.style,
        floors=env.p.diversity_floor,
        jaccard_max=env.p.jaccard_max,
        boundary_terms=env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
    )


def c1_of(env: Any, unit: Unit, g: G.GenAttempt, text: str) -> G.C1Result:
    checks = dict.fromkeys(C1_IDS, "skip")
    if D.CHECK_ID not in env.enabled_checks():  # 판 2.11 — 켜지 않은 run 은 옛 c1 표 모양 그대로
        del checks[D.CHECK_ID]
    failed: list[dict[str, Any]] = []
    notes: list[str] = []

    def fail(cid: str, detail: str) -> None:
        checks[cid] = "fail"
        failed.append({"check": cid, "detail": detail})

    for cid in (
        "c1.form_parse",
        "c1.refusal",
        "c1.empty_form",
        "c1.think_leak",
        "c1.truncated",
        "c1.call_limit",
    ):
        checks[cid] = "pass"
    if g.form_error:
        fail(
            g.form_error,
            "구조 출력 해석 실패"
            if g.form_error == "c1.form_parse"
            else "생성 칸 모델 호출 상한 도달",
        )
    if g.truncated:
        fail("c1.truncated", "finish_reason = length")
    if g.think:
        fail("c1.think_leak", g.think)
    if g.text is not None:
        if is_refusal_text(text):
            fail("c1.refusal", text[:40])
        elif G.is_empty_form(text):
            fail("c1.empty_form", "정리 뒤 비었거나 빈 양식")
    hard = {f["check"] for f in failed}
    if text and not hard & {
        "c1.form_parse",
        "c1.refusal",
        "c1.empty_form",
        "c1.call_limit",
        "c1.truncated",
    }:
        for r in run_fact_checks(env, unit, text):
            checks[r.check] = r.status
            if r.failed:
                failed.append({"check": r.check, "detail": r.detail})
            elif r.detail.startswith(
                "기록만"
            ):  # 꺼 둔 검사의 지적 — 재시도는 안 하되 판정 요약에 알림
                notes.append(f"{RC.labels().get(r.check, r.check)} — {r.detail[:120]}")
        hit = eval_hit(text, env.eval_keys)
        checks["rp.eval_match"] = "fail" if hit else ("pass" if env.eval_keys else "skip")
        if hit:
            failed.append({"check": "rp.eval_match", "detail": f"차단목록 열쇠 {hit[:20]}…"})
    return G.C1Result(checks, failed, notes)


def is_refusal_text(text: str) -> bool:
    return G.is_refusal(text)


@dataclass
class Candidate:
    """n-best 후보 하나 — 생성 결과·정리한 글·C1 결과·다양성."""

    j: int
    g: G.GenAttempt
    text: str
    c1: G.C1Result
    dv: D.Diversity

    def rank(self) -> tuple[Any, ...]:
        """고르는 순서 — C1 을 통과한 것이 먼저(탈락 검사 수가 적은 순), 다음은 다양성(새 2-그램 몫)이 높은 것, 같으면 자카드가 낮은 것, 그래도 같으면 후보 번호.
        엔진 규칙 = (탈락 검사 수, select 정렬 열쇠 튜플…, 후보 번호) — 열쇠 튜플은 `rp.most_diverse` 플러그인(`select_keys`)이 낸다."""
        return (len(self.c1.failed), *select_key(self), self.j)


def select_key(c: Candidate) -> tuple[float, float]:
    """후보 하나의 정렬 열쇠 — 다양성 내림(소수 6자리)·자카드 오름(None = 1.0, 소수 6자리). 작을수록 먼저 고름(GE32)."""
    return (-round(c.dv.score, 6), 1.0 if c.dv.jaccard is None else round(c.dv.jaccard, 6))


def rank_scores(cands: Sequence[Candidate]) -> list[Scored]:
    """후보마다 정렬 열쇠 튜플(GE32)과 후보 장부에 남길 다양성 측정 — 순위의 나머지(탈락 수·후보 번호)는 엔진 규칙."""
    return [Scored(select_key(c), {"diversity": c.dv.as_dict() if c.text else None}) for c in cands]


def select_keys(ctx: Any, cands: Sequence[Any]) -> list[Scored]:
    """`select` 플러그인 `rp.most_diverse` — 엔진 후보(`packflow.Cand`)마다 다양성을 재어 `rank_scores` 로 순위 열쇠를 낸다."""
    return rank_scores(
        [
            Candidate(
                c.j,
                c.g,
                c.text,
                c.c1,
                diversity_of(ctx.shared, ctx.unit, c.text)
                if c.text
                else D.measure(ctx.unit.text, "", ctx.unit.style),
            )
            for c in cands
        ]
    )


def break_fact(ctx: Any, text: str, per_kind: Mapping[str, int]) -> tuple[str, str] | None:
    """`breaker` 플러그인 `rp.break_fact` — 이 글에 쓸 망침 갈래를 고르고(pick_break_kind) 사실 하나를 바꾼 글을 돌려준다. 바꿀 자리가 없으면 None. 결정적."""
    terms = ctx.params.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS
    kind = pick_break_kind(text, terms, per_kind)
    if kind is None:
        return None
    return kind, FC.break_fact_kind(text, kind, terms) or ""


def recorded_below_floor(env: Any, status: str, dv: Mapping[str, Any] | None) -> bool:
    """판 2.13 — diversity_mode=record 인 run 에서 채택(generated)된 단위의 다양성이 하한 미달(below_floor)로 **기록만** 된 것. 이 표지는 탈락이 아니라 혼합이
    「원문 반복 취급」 할 후보라는 뜻(D2-0469 ①). enforce 에서는 하한 미달 글이 채택될 수 없으므로 항상 거짓."""
    return bool(
        env.p.diversity_mode == "record"
        and D.CHECK_ID in env.enabled_checks()
        and status == "generated"
        and (dv or {}).get("status") == "below_floor"
    )


# ───────────────────────────── 망침 표본 ─────────────────────────────


def probe_order(seed: int, ids: Iterable[str]) -> list[str]:
    return sorted(ids, key=lambda i: (G.sha_hex(f"probe:{seed}:{i}"), i))


def pick_break_kind(text: str, terms: Iterable[str], per_kind: Mapping[str, int]) -> str | None:
    """이 후보에 쓸 망침 갈래 — 바꿀 자리가 있는 갈래 가운데 지금까지 가장 적게 쓴 것(같으면 FC.BREAK_KINDS 순서). 없으면 None.
    희귀 갈래(단서 삭제·양태 뒤집기)가 후보에 있으면 숫자 바꾸기에 묻히지 않고 먼저 뽑힘(판 2.4, 결정적)."""
    ok = FC.break_kinds_applicable(text, terms)
    return min(ok, key=lambda x: (per_kind.get(x, 0), FC.BREAK_KINDS.index(x))) if ok else None


def build_cpt_piece(
    env: Any,
    u: Unit,
    o: G.UnitOutcome,
    *,
    served_model: str,
    engine: G.Engine,
    flags: list[str],
    tool_version: str,
) -> dict[str, Any]:
    """채택된 단위 하나 → 조각 산출 레코드(synthetic_text_jsonl, 생성 공통 §G9.2)."""
    p = env.p
    assert p.model is not None
    att = o.attempts[-1]
    sampling = p.sampling[p.model.name].model_dump() if p.sampling else None
    return {
        "id": f"{u.id}~r00",
        "text": o.text,
        "source": u.source,
        "metadata": {
            "render": {"dialect": "raw", "renderer": TOOL, "version": tool_version},
            "doc_role": "corpus",
            "origin_method": "llm_permitted",
            "origin_model": p.model.name,
            "gen": {
                "purpose": p.purpose,
                "unit_id": u.id,
                "unit_key": att["unit_key"],
                "source_doc_id": u.doc_id,
                "chunk_sha256": u.sha256,
                "variant": 0,
                "style": u.style,
                "audience": u.audience,
                "use": "pilot_only" if p.scope == "pilot" else "train",
                "attempt": att["attempt"],
                "generator": {
                    "name": p.model.name,
                    "family": p.model.family,
                    "repo": p.model.repo,
                    "revision": p.model.revision,
                    "revision_verified": False,
                    "served_model": served_model,
                },
                "engine": {"name": engine.name, "version": engine.version},
                "harness": env.harness_identity(),
                "skills": env.gen_skill_descriptors(u),
                "tools": env.gen_tool_descriptors(u),
                "prompt": env.gen_prompt_descriptor(),
                "pack": env.pack_identity(),
                "gencore": env.gencore_identity(),
                "sampling": sampling,
                "checks": {k: v for k, v in att["c1"].items() if v in ("pass", "skip")},
                "judge": {
                    "verdict": (o.c2 or {}).get("verdict"),
                    "reasons": (o.c2 or {}).get("reasons", []),
                    "quotes_ok": (o.c2 or {}).get("quotes_ok"),
                    "calls": o.judge_calls,
                },
                "cleanup": att["cleanup"],
                "flags": flags,
                "eval_refs": [],
            },
        },
    }


# ───────────────────────────── check 플러그인(검사 이름 하나 = 함수 하나) ─────────────────────────────


def _facts(ctx: Any, text: str) -> dict[str, FC.CheckResult]:
    """합친 검사 15개와 다양성은 한 번에 돌리는 것이 규칙(`rpcheck.run`)이라 같은 단위·같은 글 안에서는 한 번만 돌려 두고(상태 `memo`) 이름으로 골라 준다."""
    key = ("rp.facts", text)
    memo = ctx.state.memo
    if key not in memo:
        memo[key] = {r.check: r for r in run_fact_checks(ctx.shared, ctx.unit, text)}
    return memo[key]


def _as_one(r: FC.CheckResult) -> CheckOne:
    passed = True if r.status == "pass" else (False if r.status == "fail" else None)
    note = None
    if not r.failed and r.detail.startswith(
        "기록만"
    ):  # 꺼 둔 검사의 지적 — 재시도는 안 하되 판정 요약에 알림
        note = f"{RC.labels().get(r.check, r.check)} — {r.detail[:120]}"
    return CheckOne(r.check, passed, r.detail, None, note)


def check_by_name(name: str) -> Any:
    """검사 하나를 이름으로 — 합친 검사 15개와 다양성은 같은 글의 합쳐 돌린 결과에서 그 이름 것을 골라 돌려준다(모드는 `rpcheck` 가 켠 검사 이름으로 이미 반영 — 켜지 않은 것은 skip + 기록만)."""

    def fn(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
        del args
        return _as_one(_facts(ctx, draft.text)[name])

    fn.__name__ = "check_" + name.replace("rp.", "")
    return fn


def check_eval_match(ctx: Any, draft: Any, args: Mapping[str, Any]) -> CheckOne:
    """`rp.eval_match` — 출력이 평가 차단목록 열쇠와 같은지(생성 공통 §G7.3). 차단목록이 없으면 skip."""
    del args
    keys = ctx.shared.eval_keys
    hit = eval_hit(draft.text, keys)
    status = "fail" if hit else ("pass" if keys else "skip")
    return _as_one(
        FC.CheckResult("rp.eval_match", status, f"차단목록 열쇠 {hit[:20]}…" if hit else "")
    )


#: 이름 → 검사 함수 — 플러그인 등록(plugins_check)이 읽음. 이름은 지금 검사 id 그대로(엔진 설계 GE1)
CHECKS = {
    **{n: check_by_name(n) for n in (*RC.PARENTS, D.CHECK_ID)},
    "rp.eval_match": check_eval_match,
}


# ───────────────────────────── record 플러그인(단위 장부 부가 칸 + 산출 레코드) ─────────────────────────────


def novel_bigram_share(src: str, out: str) -> float:
    a = {src[i : i + 2] for i in range(len(src) - 1)}
    b = [out[i : i + 2] for i in range(len(out) - 1)]
    return 0.0 if not b else sum(1 for x in b if x not in a) / len(b)


def record_unit(ctx: Any, o: G.UnitOutcome) -> list[dict[str, Any]]:
    """`record` 플러그인 `rp.cpt_piece` — 모든 단위의 장부 부가 칸(`o.extra`)을 채우고, 채택된 단위는 조각 산출 레코드를 돌려준다.
    부가 칸: 갈래·문체·독자·마지막 시도 열쇠·마지막 시도 번호·자연스러움 신호(마지막 시도 것만)·다양성·하한 미달 표지·n-best 후보 기록(값이 없는 칸은 안 적음 — 옛 줄 모양 그대로)."""
    env, u, st = ctx.shared, ctx.unit, ctx.state
    lv = speech_level_of(env.p, u.audience)
    # 자연스러움 신호는 마지막 시도 것만 남김(measure rephrase.fluency — 검사를 껐어도 잼). 글이 없으면 재지 않음(None)
    fluency = (
        {**FC.fluency_signals(u.text, st.text, speech_level=lv), "level_known": lv is not None}
        if st.attempt >= 0 and st.text
        else None
    )
    o.extra = {
        "split": (u.row["metadata"]["chunk"].get("pilot") or {}).get("split"),
        "stratum": u.stratum,
        "style": u.style,
        "audience": u.audience,
        "ukey": o.attempts[-1]["unit_key"] if o.attempts else None,
        "final_attempt": max(st.attempt, 0),
        "fluency": fluency,
    }
    # 판 2.11 — 마지막 시도 글의 다양성(검사를 껐어도 잼). 글이 없으면 None(재지 않음 — 0 이 아님)
    last = o.text if o.status == "generated" else st.text
    o.extra["diversity"] = diversity_of(env, u, last).as_dict() if last else None
    o.extra["below_floor"] = bool(
        o.status == "check_failed" and o.stage == "c1" and o.reasons == [D.CHECK_ID]
    ) or recorded_below_floor(env, o.status, o.extra["diversity"])
    if st.nbest is not None and o.attempts and "transport" not in o.attempts[0]:
        o.extra["nbest"] = st.nbest
    if o.status != "generated":
        return []
    pid = f"{u.id}~r00"
    o.piece_ids = [pid]
    flags = ["diversity_high"] if novel_bigram_share(u.text, o.text or "") > 0.80 else []
    rt = ctx.rt
    return [
        build_cpt_piece(
            env,
            u,
            o,
            served_model=rt.ledger.served_model,
            engine=rt.engine,
            flags=flags,
            tool_version=rt.tool_version,
        )
    ]
