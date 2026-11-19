# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·G·U·K·CK·GC)
"""qagen 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_qagen generate --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_qagen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_qagen toolspec [--check|--write|--sync-copies]

명령 틀(입력 읽기·열쇠·끝점 0번 검사·실행·장부·measure 조립·단위 장부 머리·산출 확정·precheck)은 **엔진 `gencli`**(엔진 설계 §E2.3)가 갖고,
이 파일은 문답 고유 몫만 둔다 — 명령별 파라미터 키·조각 → 문항 자리 배정·조각/자리 두 층 단위 장부 줄·고유 measure(덮음·꼴 혼합·왕복·BM25…)·`GenTool` 등록.
(qagen 은 `compare` 명령을 열지 않는다.)
"""

from __future__ import annotations

import sys
from collections import Counter
from types import SimpleNamespace
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, toolspec
from . import _frame as F
from . import auditsheet as AUS
from . import checks as CK
from . import factmeasure as FM
from . import fakeqa as FQ
from . import gencore as G
from . import heldmap as HM
from . import packdata as PK
from . import qakit as K
from . import qgpost as QP
from . import qgreq as RQ
from . import rjcand as RJC
from . import units as U
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, OUTDATED, QagenParams

#: 명령마다 쓰는 파라미터 키(안 쓰는 키는 정체성에서 뺌)
USED = {
    "generate": (
        "chunks",
        "registry",
        "blocklist",
        "eval_index",
        "covered",
        "reuse",
        "model",
        "purpose",
        "scope",
        "harness",
        "agent_max_model_calls",
        "judge_max_model_calls",
        "judge_max_tokens",
        "self_check_tool",
        "http_retries",
        "abort_after_consecutive_failures",
        "judge_probes",
        "sampling",
        "strata",
        "forms",
        "open_slots",
        "max_items_per_chunk",
        "forms_per_span",
        "exclude_addenda",
        "bm25_k",
        "qa_rules",
        "fact_checks",
        "boundary_terms",
        "min_chars",
        "training_licenses",
        "seed",
        "limit",
        "log_level",
        "num_workers",
        "paired_models",
        "paired_model_specs",
        "topic_name_hint",  # 판 3.5 — 주제 이름 안내(요청 쪽 칸 — 켜고 끈 run 이 같은 정체면 안 됨)
        # 생성 범위 고르기(엔진 gc-11 — D2-0498)·동시 단위 수 — null(기본)이면 엔진이 빼서 옛 params_hash 그대로
        "part",
        "subsets",
        "police_ministries",
        "src_filters",
        "concurrency",
    ),
    "audit_import": (
        "origin_units",
        "origin_texts",
        "rounds",
        "audit_dir",
        "audit_pins",
        "log_level",
        "num_workers",
    ),
    "rejudge": (
        "base",
        "audits",
        "chunks",
        "registry",
        "blocklist",
        "judge_reuse",
        "judge_arm",
        "limit",
        "engine",
        "model",
        "paired_models",
        "paired_model_specs",
        "http_retries",
        "abort_after_consecutive_failures",
        "log_level",
        "num_workers",
    ),
    "judge_compare": (
        "judge_arms",
        "audits",
        "base",
        "acceptance_drop_max_pp",
        "defect_rise_max_pp",
        "require_cost_reduction",
        "quality_cost_cap",
        "defect_decide_on",
        "new_pass_topup_max",
        "quality_target",
        "log_level",
        "num_workers",
    ),
}


def params_for(p: QagenParams, command: str, engine: str) -> dict[str, Any]:
    return GC.base_params_for(p, USED[command], command, engine)


def engine_name(p: QagenParams) -> str:
    return p.engine


def engine_versions(engine: str, harness: str) -> dict[str, str]:
    return GC.base_engine_versions(
        engine,
        harness,
        pack=PK.pack(),
        early={"qakit": K.QAKIT_VERSION},
        late={"verify": V.VERIFY_VERSION},  # 검증기 사본 판(왕복 일치 규칙 qa-roundtrip-1)
    )


def _qs(vals: list[float]) -> dict[str, float | None]:
    return {**G.quantiles(vals), "n": len(vals)}  # type: ignore[dict-item]


def _accepted_units(
    outcomes: list[G.UnitOutcome], unit_by_id: dict[str, U.SlotUnit]
) -> list[tuple[G.UnitOutcome, U.SlotUnit]]:
    return [(o, unit_by_id[o.unit_id]) for o in outcomes if o.status == "generated"]


def _fact_coverage(
    plans: dict[str, U.ChunkPlan], outcomes: list[G.UnitOutcome], unit_by_id: dict[str, U.SlotUnit]
) -> dict[str, Any]:
    """`qagen.coverage` 의 사실 덮음 칸(D2-0464 ③) — 사실 = 생성이 열린 조각의 후보 구간 전부."""
    facts = sum(pl.stats.get("candidates", 0) for pl in plans.values())
    planned = [su.fact_id for pl in plans.values() for su in pl.slots]
    accepted = [su.fact_id for _o, su in _accepted_units(outcomes, unit_by_id)]
    return FM.fact_coverage(facts, planned, accepted)


def _forms_per_fact(
    units: list[U.SlotUnit], outcomes: list[G.UnitOutcome], unit_by_id: dict[str, U.SlotUnit]
) -> dict[str, Any]:
    planned: dict[str, list[str]] = {}
    for su in units:
        planned.setdefault(su.fact_id, []).append(su.form)
    acc: dict[str, list[str]] = {}
    for _o, su in _accepted_units(outcomes, unit_by_id):
        acc.setdefault(su.fact_id, []).append(su.form)
    return FM.forms_per_fact(planned, acc)


def _form_mix(outcomes: list[G.UnitOutcome], unit_by_id: dict[str, U.SlotUnit]) -> dict[str, Any]:
    return FM.form_mix(su.form for _o, su in _accepted_units(outcomes, unit_by_id))


def _ambiguous_recorded(
    outcomes: list[G.UnitOutcome], unit_by_id: dict[str, U.SlotUnit]
) -> dict[str, Any]:
    return FM.ambiguous_recorded(
        ((o.c2 or {}).get("ambiguous"), bool(su.slot.extra.get("ambiguous_value")))
        for o, su in _accepted_units(outcomes, unit_by_id)
    )


def _share_projection(
    p: QagenParams,
    items: list[dict[str, Any]],
    cov_inputs: list[F.Input],
    cov_stats: dict[str, int],
) -> dict[str, Any]:
    """유형 몫 미리 셈(qagen.md §6 — 강제는 mix): 갈래별 「qagen 채택 + derive 문항」 가운데 꼴 몫과 모델 생성 몫. 파일럿 표본의 채택 수라 대량의 몫이 아님(basis 에 밝힘).
    derive 입력(covered)이 없으면 derive 몫을 알 수 없어 null."""
    if not cov_inputs:
        return {"basis": "derive_input_null", "model_generated_share": None}
    per: Counter[str] = Counter()
    for r in items:
        per[r["meta"]["source"]] += 1
    derive_n = cov_stats.get("records_read", 0)
    tot = len(items) + derive_n
    return {
        "basis": "pilot_sample_accepted + derive_records_read(표본 규모 — 대량의 몫이 아님)",
        "model_generated_share": G.pct(len(items), tot),
        "qagen_accepted": len(items),
        "derive_records": derive_n,
        "by_form": {
            f: G.pct(sum(1 for r in items if r["meta"]["gen"]["form"] == f), tot)
            for f in sorted({r["meta"]["gen"]["form"] for r in items})
        },
    }


def _plan_slots(*a: Any) -> Any:
    """단위·자리 나누기 — 묶음이 고른 `units` 플러그인(`qg.units`)을 이름으로 불러 씀."""
    from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

    return REGISTRY.resolve(PK.pack()).of("units")[0].fn(PF.PluginCtx.for_build(a[0]), *a[1:])


# ───────────────────────────── 엔진 틀에 다는 고유 훅 ─────────────────────────────


def _extra_inputs(p: QagenParams, out: Any) -> list[tuple[str, F.Input]]:
    """derive 가 이미 만든 학습 문항(`covered`) — 같은 자리를 다시 만들지 않게(사본 입력, 표본으로만 읽음)."""
    return [
        (
            "covered",
            F.load_input(
                out,
                f"covered[{i}]",
                r.model_dump(),
                expect_type="training_jsonl",
                consumer_is_sample=True,
            ),
        )
        for i, r in enumerate(p.covered or [])
    ]


def _extra_findings(
    p: QagenParams, out: Any, extras: list[tuple[str, F.Input]], chunks: F.Input
) -> list[F.Finding]:
    return CK.covered_findings(out, p, [i for _r, i in extras], chunks)


def _prepare(
    p: QagenParams,
    chunks: F.Input,
    held: Any,  # 엔진 gc-10 `HeldUnits`(GENTOOL.held_units = True — 문서째·조항 단위 보존, D2-0497 ②)
    keys: set[str],
    extras: list[tuple[str, F.Input]],
) -> GC.Prepared:
    """조각 → 문항 자리 배정(덮음 반영). 실행 환경은 호출 장부가 생긴 뒤 짓는다."""
    rows = sorted(F.iter_shards(chunks.dir / "documents"), key=lambda r: r["id"])
    all_chunks = [U.make_chunk(r, p.strata) for r in rows]
    if p.topic_name_hint:  # 판 3.5 — 주제 이름 안내는 기본 끔(D2-0492 ② (가)): 재료가 없으면 안내·기록만 규칙·이름 가리기가 모두 빠짐
        U.attach_topics(all_chunks)  # 판 3.3 — 주제 이름 재료(머리글·문서 제목)
    terms = tuple(p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS)
    cov_inputs = [i for _r, i in extras]
    box: dict[str, Any] = {}

    def covered_of(cs: Any) -> Any:
        cov, box["stats"] = CK.read_covered(cov_inputs, {c.doc_id for c in cs})
        box["n"] = len(cs)
        return cov

    # 문서 풀과 자리 배정이 같은 조각의 후보를 한 번만 뽑음(`candidate_memo` — 결과 같음, 계획 시간 약 절반)
    with K.candidate_memo():
        pool = K.build_doc_pool(
            [(c.doc_id, c.text, c.stratum) for c in all_chunks if c.stratum], boundary_terms=terms
        )
        # 몫(엔진 gc-11 part·subsets)·표본(limit)으로 이 run 의 조각을 정하되, 실행 전체 결정(BM25 색인·이웃 조각·보존 판정 꼴·참거짓 균형)은 입력 전부로 지음 —
        # 보존 판정은 조 단위라 앞 조각을 거슬러 보려면 입력 조각 **전체**로 지은 판정 꼴을 넘김(요청 바이트·자리 배정은 그대로)
        taken, plans, sel = U.plan_run(
            p, all_chunks, HM.held_view(held, all_chunks), covered_of, pool, plan_fn=_plan_slots
        )
    cov_stats = box["stats"]
    # 몫 밖 조각까지 계획했으면(참거짓 균형) 덮음 계수는 장부에 오른 조각 문서로 다시 셈
    if box["n"] != len(taken):
        _cov, cov_stats = CK.read_covered(cov_inputs, {c.doc_id for c in taken})
    units = [su for c in taken for su in plans[c.id].slots]

    def make_env(ledger: G.CallLedger, max_len: int) -> U.RunEnv:
        law_names = U.law_name_table(rows)
        ctx = U.check_ctx(p, K.build_bm25((c.id, c.text) for c in all_chunks), keys, law_names)
        return U.RunEnv(p, ledger, U.neighbor_index(rows), law_names, ctx, max_len)

    state = SimpleNamespace(
        taken=taken, plans=plans, cov_inputs=cov_inputs, cov_stats=cov_stats, all_chunks=all_chunks
    )
    return GC.Prepared(units, [], len(taken), len(rows), make_env, state, selection=sel)


def _ledger_lines(c: GC.RunCtx) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """단위 장부 두 층 — 문항 자리 줄(kind = slot) + 조각 줄(kind = unit). 머리 계수는 조각 줄에서 셈."""
    st = c.prepared.state
    outcomes, unit_by_id, plans = c.outcomes, c.unit_by_id, st.plans
    slot_lines: list[dict[str, Any]] = []
    out_by_id = {o.unit_id: o for o in outcomes}
    for o in outcomes:
        su = unit_by_id[o.unit_id]
        line: dict[str, Any] = {
            "id": o.unit_id,
            "kind": "slot",
            "unit_id": o.unit_id,
            "chunk_id": su.chunk.id,
            "form": su.form,
            "slot_rule": su.slot.kind,
            "fact_id": su.fact_id,
            "bundle": {"index": su.slot.bundle, "size": su.slot.bundle_size},
            "answer": {"start": su.slot.start, "end": su.slot.end},
            "status": o.status,
            "stage": o.stage,
            "reasons": o.reasons,
            "attempts": o.attempts,
            "piece_ids": o.piece_ids,
        }
        if o.c2 is not None:
            line["c2"] = o.c2
        if su.chunk.split:
            line["split"] = su.chunk.split
        if o.extra.get("dedup"):
            line["dedup"] = o.extra["dedup"]
        if o.extra.get("answer_shape"):
            line["answer_shape"] = o.extra["answer_shape"]
        slot_lines.append(line)
    chunk_lines: list[dict[str, Any]] = []
    for ch in st.taken:
        pl = plans[ch.id]
        base: dict[str, Any] = {"id": ch.id, "kind": "unit", "unit_id": ch.id, "attempts": []}
        if pl.skip:
            ln = {
                **base,
                "status": "skipped",
                "stage": None,
                "reasons": [pl.skip],
                "piece_ids": [],
                "slot_ids": [],
            }
        else:
            souts = [out_by_id[su.id] for su in pl.slots]
            status, stage = U.chunk_status([(o.status, o.stage) for o in souts])
            rs = sorted({o.reasons[0] for o in souts if o.status != "generated" and o.reasons})
            ln = {
                **base,
                "status": status,
                "stage": stage,
                "reasons": [] if status == "generated" else rs,
                "piece_ids": [x for o in souts for x in o.piece_ids],
                "slot_ids": [su.id for su in pl.slots],
            }
        if ch.split:
            ln["split"] = ch.split
        chunk_lines.append(ln)
    c.state["chunk_lines"] = chunk_lines
    counts = {
        status: sum(1 for ln in chunk_lines if ln["status"] == status)
        for status in ("generated", "check_failed", "gen_failed", "skipped")
    }
    return sorted([*chunk_lines, *slot_lines], key=lambda x: x["id"]), counts


def _measures(c: GC.RunCtx, m: dict[str, Any]) -> None:
    """문답 고유 measure — 자리/조각 두 층 장부·C2 통과·왕복·BM25·덮음·꼴 혼합·다양성·몫 미리 셈."""
    p, outcomes, units, unit_by_id, items = c.p, c.outcomes, c.units, c.unit_by_id, c.records
    st = c.prepared.state
    plans, cov_inputs, cov_stats, chunk_lines = (
        st.plans,
        st.cov_inputs,
        st.cov_stats,
        c.state["chunk_lines"],
    )
    calls = c.calls
    m["qagen.slot_status"] = m["qagen.status"]
    # 묶음 단계(근접 중복)가 C2 통과 뒤에 탈락시킨 것은 C2 탈락이 아님 — C2 통과율·이유 분포를 장부(c2.outcome)에서 다시
    at_c2 = [o for o in outcomes if o.c2 is not None]
    c2_pass = sum(1 for o in at_c2 if (o.c2 or {}).get("outcome") == "pass")
    m["qagen.c2_pass"] = {"n": len(at_c2), "pass": c2_pass, "rate": G.pct(c2_pass, len(at_c2))}
    c2r = Counter(
        (o.c2 or {}).get("outcome") for o in at_c2 if (o.c2 or {}).get("outcome") != "pass"
    )
    m["qagen.reasons"]["c2"]["roundtrip_mismatch"] = c2r.get("c2.roundtrip_mismatch", 0)
    m["qagen.reasons"]["c1"]["qg.dedup"] = sum(1 for o in outcomes if o.reasons == ["qg.dedup"])
    shape = [o for o in outcomes if o.reasons == [QP.CHECK_ID]]
    m["qagen.reasons"]["c1"][QP.CHECK_ID] = len(shape)
    by_rule: Counter[str] = Counter(r for o in shape for r in o.extra["answer_shape"]["rules"])
    m["qagen.answer_shape"] = {
        "checked": len(shape) + sum(1 for o in outcomes if o.status == "generated"),
        "dropped": len(shape),
        "by_rule": {r: by_rule.get(r, 0) for r in QP.RULES},
        "first_rule": dict(
            sorted(Counter(o.extra["answer_shape"]["rules"][0] for o in shape).items())
        ),
    }
    m["qagen.reasons"]["c1"] = dict(sorted(m["qagen.reasons"]["c1"].items()))
    jc: Counter[str] = Counter(r["unit_id"] for r in calls if r["cell"] == "judge")
    jvals = [float(v) for v in jc.values()]
    m["qagen.judge_calls_per_unit"] = {**G.quantiles(jvals), "max": max(jvals) if jvals else None}
    # 두 층 장부 — 문항 자리(보존식 in = 자리 수 = out + Σ dropped)는 공통 `qagen.ledger`, 조각 층은 아래
    cdrop: Counter[str] = Counter()
    cstat = {"generated": 0, "check_failed": {"c1": 0, "c2": 0}, "gen_failed": 0}
    cskip: Counter[str] = Counter()
    for ln in chunk_lines:
        if ln["status"] == "skipped":
            cdrop["skipped_" + ln["reasons"][0]] += 1
            cskip[ln["reasons"][0]] += 1
        elif ln["status"] == "generated":
            cstat["generated"] += 1
        elif ln["status"] == "gen_failed":
            cdrop["gen_failed"] += 1
            cstat["gen_failed"] += 1
        else:
            cdrop[f"check_failed_{ln['stage']}"] += 1
            cstat["check_failed"][ln["stage"]] += 1  # type: ignore[index]
    m["qagen.chunk_ledger"] = {
        "in": len(chunk_lines),
        "out": cstat["generated"],
        "dropped": dict(sorted(cdrop.items())),
    }
    m["qagen.status"] = {**cstat, "skipped": dict(sorted(cskip.items()))}
    # 부칙 조각 제외(D2-0496) — 거른 수(장부의 skipped addenda 와 같은 수)와 입력에 있던 부칙 조각 수(끈 경우에도 셈 — 「없음」≠ 0). 표본(limit)이면 둘 다 뽑힌 조각 안에서
    ad_by: Counter[str] = Counter()
    for ln in chunk_lines:
        if ln["status"] == "skipped" and ln["reasons"][0] == "addenda":
            ad_by[str(plans[ln["id"]].chunk.stratum)] += 1
    m["qagen.excluded_addenda"] = {
        "enabled": p.exclude_addenda,
        "chunks": sum(ad_by.values()),
        "by_stratum": dict(sorted(ad_by.items())),
        "present_in_input": sum(1 for ch in st.taken if U.is_addenda(ch.row)),
    }
    # 보존 대조(D2-0497 ②): 판정별(문서째·보존 조항에 걸침·대응 불확실) 조각 수와 보존 조항이 있는 문서에서 남은 조각 수. 표본(limit)이면 뽑힌 조각 안에서
    hb: dict[str, Counter[str]] = {k: Counter() for k in HM.HELD_KINDS}
    item_docs = set(c.held_units.items) if c.held_units is not None else set()
    kept_item_docs: Counter[str] = Counter()
    for ch in st.taken:
        pl = plans[ch.id]
        if pl.skip == "held_out" and pl.held in hb:
            hb[pl.held][str(ch.stratum)] += 1
        elif ch.doc_id in item_docs:
            kept_item_docs[str(ch.stratum)] += 1
    m["qagen.held_out_chunks"] = {
        **{k: sum(v.values()) for k, v in hb.items()},
        "kept_in_item_docs": sum(kept_item_docs.values()),
        "by_stratum": {
            st_: {
                **{k: hb[k][st_] for k in HM.HELD_KINDS},
                "kept_in_item_docs": kept_item_docs[st_],
            }
            for st_ in sorted(set().union(*hb.values(), kept_item_docs))
        },
    }
    by_form: dict[str, dict[str, int]] = {}
    for o in outcomes:
        d = by_form.setdefault(unit_by_id[o.unit_id].form, {"slots": 0, "accepted": 0})
        d["slots"] += 1
        d["accepted"] += o.status == "generated"
    m["qagen.by_form"] = dict(sorted(by_form.items()))
    cands = sum(pl.stats.get("candidates", 0) for pl in plans.values())
    ident = sum(pl.stats.get("identical_covered", 0) for pl in plans.values())
    ovl = sum(pl.stats.get("overlap_covered", 0) for pl in plans.values())
    m["qagen.coverage"] = {
        "candidates": cands,
        "covered_by_derive": ident + ovl,
        "dropped_identical": ident,
        "deferred_overlap": ovl,
        "uncovered_used": sum(1 for su in units if not su.slot.covered_overlap),
        "covered_used": sum(1 for su in units if su.slot.covered_overlap),
        "derive_input": None if not cov_inputs else cov_stats,
        **_fact_coverage(plans, outcomes, unit_by_id),
    }
    drops: Counter[str] = Counter()
    for pl in plans.values():
        drops.update(pl.stats.get("drops") or {})
    m["qagen.candidate_drops"] = dict(sorted(drops.items()))
    m["qagen.forms_per_fact"] = _forms_per_fact(units, outcomes, unit_by_id)
    m["qagen.form_mix"] = _form_mix(outcomes, unit_by_id)
    m["qagen.ambiguous_recorded"] = _ambiguous_recorded(outcomes, unit_by_id)
    m["qagen.rules_recorded"] = FM.rules_recorded(
        (pl.stats.get("recorded") or {} for pl in plans.values()),
        (o.extra.get("recorded") or () for o in outcomes),
    )
    ranks = [o.extra["bm25"]["rank"] for o in outcomes if (o.extra.get("bm25") or {}).get("rank")]
    missing = sum(
        1 for o in outcomes if o.extra.get("bm25") is not None and not o.extra["bm25"].get("rank")
    )
    m["qagen.bm25"] = {
        "n": len(ranks),
        "k": p.bm25_k,
        "rank_p50": G.quantiles(ranks)["p50"],
        "rank_p90": G.quantiles(ranks)["p90"],
        "rank_max": max(ranks) if ranks else None,
        "no_rank": missing,
        "over_k": None if p.bm25_k is None else sum(1 for x in ranks if x > p.bm25_k),
    }
    rts = [
        (o.c2 or {}).get("roundtrip")
        for o in outcomes
        if (o.c2 or {}).get("roundtrip") and not (o.c2 or {}).get("roundtrip", {}).get("transport")
    ]
    m["qagen.roundtrip"] = {"run": len(rts), "match": sum(1 for r in rts if r["match"])}
    ovs = [
        float(o.extra["overlap"])
        for o in outcomes
        if o.status == "generated" and o.extra.get("overlap") is not None
    ]
    m["qagen.question_evidence_overlap"] = {**G.quantiles(ovs), "n": len(ovs)}
    tf = [r["meta"]["gen"]["truth"] for r in items if "truth" in r["meta"]["gen"]]
    m["qagen.truth_balance"] = {
        "true": sum(1 for t in tf if t),
        "false": sum(1 for t in tf if not t),
    }
    qs = [r["meta"]["qa"]["question"] for r in items]
    bg: list[str] = []
    for q in qs:
        n = K.norm1(q)
        bg += [n[i : i + 2] for i in range(len(n) - 1)]
    tpl: dict[str, Counter[int]] = {}
    for r in items:
        g = r["meta"]["gen"]
        tpl.setdefault(g["form"], Counter())[g["template"]] += 1
    m["qagen.diversity"] = {
        "distinct_2": G.pct(len(set(bg)), len(bg)),
        "same_template_max_share": max(
            (max(cc.values()) / sum(cc.values()) for cc in tpl.values()), default=None
        ),
        "n": len(qs),
    }
    m["qagen.share_projection"] = _share_projection(p, items, cov_inputs, cov_stats)


def _held_overlap(c: GC.RunCtx) -> tuple[int, int]:
    """(보존 단위 겹침 — 문서째 보존 문서·보존 조항에 걸친(또는 대응 불확실) 조각에서 나온 산출 수, 차단목록 겹침)."""
    all_chunks = c.prepared.state.all_chunks
    hv = HM.held_view(c.held_units if c.held_units is not None else c.held, all_chunks)
    by_id = {ch.id: ch for ch in all_chunks}
    over_docs = sum(1 for r in c.records if hv.verdict(by_id[r["meta"]["gen"]["unit_id"]])[0])
    over_eval = sum(1 for r in c.records if K.eval_hit(r["meta"]["qa"]["question"], c.keys))
    return over_docs, over_eval


def _prompt_ids() -> list[dict[str, str]]:
    return [
        {"id": U.PROMPT_GEN_ID, "sha256": G.sha_hex(U.prompt_template(U.PROMPT_GEN_ID))},
        {
            "id": U.PROMPT_RT_ID,
            "sha256": G.sha_hex(
                U.prompt_template(U.PROMPT_RT_ID)
                + "\x1e"
                + U.prompt_template(U.PROMPT_RT_ID, "system.txt")
            ),
        },
        {"id": U.PROMPT_JUDGE_ID, "sha256": G.sha_hex(U.prompt_template(U.PROMPT_JUDGE_ID))},
    ]


def _registry() -> Any:
    from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

    return REGISTRY


#: 엔진 틀 `gencli` 에 이 도구를 알리는 맥락 — 틀이 부르는 모든 도구 고유 부분
GENTOOL = GC.GenTool(
    name=TOOL,
    version=TOOL_VERSION,
    contract_version=CONTRACT_VERSION,
    params_cls=QagenParams,
    cache_ignore=CACHE_IGNORE,
    outdated=OUTDATED,
    meaning=MEASURES_MEANING,
    errors=ERRORS,
    pack=PK.pack,
    registry=_registry,
    pack_dir=PK.PACK_DIR,
    pack_output=("synthetic_jsonl", "items"),
    out_role="items",
    out_dir="records",
    out_name="qagen-pilot",
    units_name="qagen-pilot-units",
    units_head=CK.UNITS_HEAD,
    check_prefix="qg",
    unit_label="문항 자리",
    measure_names=CK.MEASURE_NAMES,
    params_for=params_for,
    engine_versions=engine_versions,
    prepare=_prepare,
    runtime_of=lambda env, engine: U.runtime_of(env, tool_version=TOOL_VERSION, engine=engine),
    fake_engine=lambda knobs, served: FQ.QagenFakeEngine(knobs, served_model=served),
    ledger_lines=_ledger_lines,
    measures=_measures,
    held_overlap=_held_overlap,
    held_units=True,
    gen_skill_names=lambda su: U.gen_skill_names(su.stratum, su.form),
    judge_skill_names=lambda su: U.judge_skill_names(su.stratum, su.form),
    gen_tools=RQ.gen_tools,
    judge_tools=RQ.judge_tools,
    prompt_ids=_prompt_ids,
    post_out=CK.post_items,
    post_units=CK.post_units,
    validate=CK.validate,
    postcheck=CK.postcheck,
    skills_check=lambda out: CK.skills_findings(out),
    toolspec_main=toolspec.main,
    extra_inputs=_extra_inputs,
    extra_findings=_extra_findings,
    after_run=lambda res, by_id: U.after_run(res, by_id),  # 근접 중복 → 사후 정답 검사(판 3.7)
    extra_header=lambda env: {"verifiers": env.resolved().verifier_descriptors()},
    setup_exclude=("covered",),
    engine_factory=lambda: CK.ENGINE_FACTORY,
    audit_enabled=True,
    audit_hooks=AUS.HOOKS,
    rejudge_enabled=True,
    audit_marker="qa",
    audit_task="qagen",
    judge_cells=("judge", "roundtrip", "probe"),
    judge_candidate_of=RJC.judge_candidate_of,
)


def run_generate(**kw: Any) -> dict[str, Any]:
    return GC.run_generate(GENTOOL, **kw)


def main(argv: list[str] | None = None) -> int:
    return GC.main(GENTOOL, argv)


if __name__ == "__main__":
    sys.exit(main())
