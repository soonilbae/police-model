# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·G·GC·PF·PK·NH·SC)
"""sftgen 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_sftgen generate --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_sftgen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_sftgen toolspec [--check|--write|--sync-copies]

명령 틀(입력 읽기·열쇠·끝점 0번 검사·실행·장부·measure 조립·단위 장부 머리·산출 확정·precheck)은 **엔진 `gencli`**(엔진 설계 §E2.3)가 갖고,
이 파일은 SFT 문답 고유 몫만 둔다 — 쓰는 파라미터 키·조각 → 자리 계획·조각/자리 두 층 단위 장부 줄·고유 measure·run 끝 중복 제거·`GenTool` 등록.
회차 1 은 `generate` 만 연다 — 감사 시트 명령 `sheet` 는 엔진의 도구 고유 명령 훅(E5)과 함께 계약 판 1.2 로 미룸(재감사 GE128·GE134).
"""

from __future__ import annotations

import sys
from collections import Counter
from types import SimpleNamespace
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, toolspec
from . import _frame as F
from . import checks as CK
from . import fakesg as FS
from . import formfit as FF
from . import gencore as G
from . import heldmap as HM
from . import nearhash as NH
from . import packdata as PK
from . import sgchk as SC
from . import sgreq as RQ
from . import sgtypes as T
from . import units as U
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, OUTDATED, SftgenParams

#: 명령마다 쓰는 파라미터 키(안 쓰는 키는 정체성에서 뺌) — 받지 않는 공통 칸(params.UNACCEPTED)은 null 만이라 넣지 않음
USED = {
    "generate": (
        "chunks",
        "registry",
        "blocklist",
        "near_index",
        "reuse",
        "model",
        "purpose",
        "scope",
        "harness",
        "judge_max_model_calls",
        "judge_max_tokens",
        "http_retries",
        "abort_after_consecutive_failures",
        "judge_probes",
        "sampling",
        "strata",
        "forms",
        "open_slots",
        "police_ministries",
        "max_items_per_chunk",
        "explanatory_max_share",
        "exclude_addenda",  # 부칙 거름(D2-0493 ②) — 켜고 끈 run 이 같은 정체면 안 됨(자리 목록이 다름)
        "qa_rules",
        "fact_checks",
        "near_dup",
        "share_tags_known",
        "c2_retry",
        "boundary_terms",
        "min_chars",
        "training_licenses",
        "seed",
        "limit",
        "log_level",
        "num_workers",
        "paired_models",
        "paired_model_specs",
        # 생성 범위 고르기(엔진 gc-11 — D2-0498)·동시 단위 수 — null(기본)이면 엔진이 빼서 옛 params_hash 그대로
        "part",
        "subsets",
        "src_filters",
        "concurrency",
    ),
}


def params_for(p: SftgenParams, command: str, engine: str) -> dict[str, Any]:
    return GC.base_params_for(p, USED[command], command, engine)


def engine_versions(engine: str, harness: str) -> dict[str, str]:
    from . import core as C  # noqa: PLC0415

    return GC.base_engine_versions(
        engine,
        harness,
        pack=PK.pack(),
        early={"sg_core": C.CORE_RULE, "sg_check": SC.CHECK_RULE, "near_rules": "ovl-1"},
    )


# ───────────────────────────── 엔진 틀에 다는 고유 훅 ─────────────────────────────


def _extra_inputs(p: SftgenParams, out: Any) -> list[tuple[str, F.Input]]:
    """봉인 문항 근접 색인(`near_index` — overlap_index, 필수). 엔진 공통 입력(chunks·registry·blocklist) 밖이라 도구가 읽는다."""
    if p.near_index is None:
        return []
    return [
        (
            "near_index",
            F.load_input(
                out,
                "near_index",
                p.near_index.model_dump(),
                expect_type="overlap_index",
                consumer_is_sample=p.limit is not None,
            ),
        )
    ]


def _plan(p: SftgenParams, chunks: list[T.Chunk], held: Any) -> T.Plan:
    """자리 계획 — 묶음이 고른 `units`·`span` 플러그인을 이름으로 불러 씀."""
    from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

    res = REGISTRY.resolve(PK.pack())
    ctx = PF.PluginCtx.for_build(p)
    span = res.of("span")[0].fn
    return res.of("units")[0].fn(ctx, chunks, held, lambda c, f: span(ctx, c, f))


def read_near(near: F.Input | None) -> NH.NearIndex | None:
    if near is None:
        return None
    meta = F.read_json(near.dir / "index.json") if (near.dir / "index.json").is_file() else {}
    return NH.NearIndex.from_rows(F.iter_shards(near.dir / "items"), meta.get("rules"))


def _prepare(
    p: SftgenParams,
    chunks: F.Input,
    held: Any,  # 엔진 gc-10 `HeldUnits`(GENTOOL.held_units = True — 문서째·조항 단위 보존, D2-0494)
    keys: set[str],
    extras: list[tuple[str, F.Input]],
) -> GC.Prepared:
    rows = sorted(F.iter_shards(chunks.dir / "documents"), key=lambda r: r["id"])
    all_chunks = [T.make_chunk(r, p.strata) for r in rows]
    plan = _plan(p, all_chunks, held)
    near_in = next((i for r, i in extras if r == "near_index"), None)

    def make_env(ledger: G.CallLedger, max_len: int) -> U.RunEnv:
        return U.RunEnv(p, ledger, keys, read_near(near_in), T.law_names_table(rows), max_len)

    state = SimpleNamespace(plan=plan, n_rows=len(rows), all_chunks=all_chunks)
    return GC.Prepared(
        plan.units,
        [],
        len(plan.taken_chunk_ids),
        len(rows),
        make_env,
        state,
        selection=plan.selection,
    )


def _ledger_lines(c: GC.RunCtx) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """단위 장부 두 층 — 자리 줄(kind = slot) + 조각 줄(kind = unit). 머리 계수는 조각 줄에서 셈(계약 §13.2 — GE105)."""
    plan: T.Plan = c.prepared.state.plan
    out_by_id = {o.unit_id: o for o in c.outcomes}
    slot_lines: list[dict[str, Any]] = []
    for o in c.outcomes:
        su: T.SlotUnit = c.unit_by_id[o.unit_id]
        line: dict[str, Any] = {
            "id": o.unit_id,
            "kind": "slot",
            "unit_id": o.unit_id,
            "chunk_id": su.chunk.id,
            "form": su.form,
            "stratum": su.stratum,
            "asker": su.asker,
            "core": su.core.as_record(),
            "status": o.status,
            "stage": o.stage,
            "reasons": o.reasons,
            "attempts": o.attempts,
            "piece_ids": o.piece_ids,
        }
        if o.extra.get("step"):
            line["step"] = o.extra["step"]
        if o.c2 is not None:
            line["c2"] = o.c2
        if su.chunk.split:
            line["split"] = su.chunk.split
        if o.extra.get("dedup"):
            line["dedup"] = o.extra["dedup"]
        if o.status == "generated" and o.records:
            line["evidence"] = o.records[0]["meta"]["gen"]["evidence"]
        slot_lines.append(line)
    chunk_lines: list[dict[str, Any]] = []
    for cid in plan.taken_chunk_ids:
        pl = plan.plans[cid]
        base: dict[str, Any] = {"id": cid, "kind": "unit", "unit_id": cid, "attempts": []}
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
            status, stage = T.chunk_status([(o.status, o.stage) for o in souts])
            rs = sorted({o.reasons[0] for o in souts if o.status != "generated" and o.reasons})
            ln = {
                **base,
                "status": status,
                "stage": stage,
                "reasons": [] if status == "generated" else rs,
                "piece_ids": [x for o in souts for x in o.piece_ids],
                "slot_ids": [su.id for su in pl.slots],
            }
        if pl.chunk.split:
            ln["split"] = pl.chunk.split
        chunk_lines.append(ln)
    c.state["chunk_lines"] = chunk_lines
    counts = {
        status: sum(1 for ln in chunk_lines if ln["status"] == status)
        for status in ("generated", "check_failed", "gen_failed", "skipped")
    }
    return sorted([*chunk_lines, *slot_lines], key=lambda x: x["id"]), counts


def _qs(vals: list[float]) -> dict[str, Any]:
    return {**G.quantiles(vals), "max": max(vals) if vals else None, "n": len(vals)}


def _measures(c: GC.RunCtx, m: dict[str, Any]) -> None:
    """SFT 문답 고유 measure(계약 §13.3) — 두 층 장부·꼴/층/질문자별·설명형 몫·몫 이름·질문 다양성·응답 길이·근거 수·이유·중복·망침·근접 적중·규칙 발동."""
    plan: T.Plan = c.prepared.state.plan
    outcomes, unit_by_id, items = c.outcomes, c.unit_by_id, c.records
    chunk_lines = c.state["chunk_lines"]
    pre = TOOL
    m[f"{pre}.slot_status"] = m.get(f"{pre}.status")
    cdrop: Counter[str] = Counter()
    cstat: dict[str, Any] = {"generated": 0, "check_failed": {"c1": 0, "c2": 0}, "gen_failed": 0}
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
            cstat["check_failed"][ln["stage"]] += 1
    m[f"{pre}.chunk_ledger"] = {
        "in": len(chunk_lines),
        "out": cstat["generated"],
        "dropped": dict(sorted(cdrop.items())),
    }
    m[f"{pre}.status"] = {**cstat, "skipped": dict(sorted(cskip.items()))}
    # 부칙 조각 제외(D2-0493 ②) — 거른 수와 입력에 있던 부칙 조각 수(끈 경우에도 셈 — 「없음」≠ 0).
    # 입력 조각 전부의 계획에서 센다 — 표본 실행(limit)이면 조각 장부에는 고른 자리가 있는 조각만 있어 건너뛴 조각이 장부 밖이다
    # (첫 보기 run 이 chunks 0·present_in_input 0 으로 잘못 센 원인 — 장부 줄·taken_chunk_ids 로 셈).
    ad_by: Counter[str] = Counter()
    for pl in plan.plans.values():
        if pl.skip == "addenda":
            ad_by[str(pl.chunk.stratum)] += 1
    m[f"{pre}.excluded_addenda"] = {
        "enabled": c.p.exclude_addenda,
        "chunks": sum(ad_by.values()),
        "by_stratum": dict(sorted(ad_by.items())),
        "present_in_input": sum(1 for pl in plan.plans.values() if T.is_addenda(pl.chunk.row)),
    }
    # 꼴 맞춤·잘린 조각 거름(묶음 1.2 — D2-0539 감사): 자리를 짓지 않은 핵심 후보를 이유·꼴별로(이 run 범위 안 조각의 계획에서)
    ff: Counter[str] = Counter()
    ff_by: dict[str, Counter[str]] = {}
    ff_chunks = 0
    for pl in plan.plans.values():
        uf = pl.stats.get("unfit") or {}
        for k, v in uf.items():
            form, why = k.split(":", 1)
            ff[why] += v
            ff_by.setdefault(form, Counter())[why] += v
        if uf and pl.skip == "no_slot":
            ff_chunks += 1
    m[f"{pre}.form_fit"] = {
        "rules": FF.rules().version,
        "dropped": dict(sorted(ff.items())),
        "by_form": {f: dict(sorted(c.items())) for f, c in sorted(ff_by.items())},
        "chunks_no_slot": ff_chunks,
    }
    # 보존 대조(§11 B1 — D2-0494): 입력 조각 전부의 계획에서, 판정별(문서째·보존 조항에 걸침·대응 불확실) 조각 수와
    # 보존 조항이 있는 문서에서 남은 조각 수
    hb: dict[str, Counter[str]] = {k: Counter() for k in HM.HELD_KINDS}
    item_docs = set(c.held_units.items) if c.held_units is not None else set()
    kept_item_docs: Counter[str] = Counter()
    for pl in plan.plans.values():
        if pl.skip == "held_out" and pl.held in hb:
            hb[pl.held][str(pl.chunk.stratum)] += 1
        elif pl.chunk.doc_id in item_docs:
            kept_item_docs[str(pl.chunk.stratum)] += 1
    m[f"{pre}.held_out_chunks"] = {
        **{k: sum(v.values()) for k, v in hb.items()},
        "kept_in_item_docs": sum(kept_item_docs.values()),
        "by_stratum": {
            st: {
                **{k: hb[k][st] for k in HM.HELD_KINDS},
                "kept_in_item_docs": kept_item_docs[st],
            }
            for st in sorted(set().union(*hb.values(), kept_item_docs))
        },
    }

    def by(key: Any) -> dict[str, Any]:
        d: dict[str, dict[str, int]] = {}
        for o in outcomes:
            su = unit_by_id[o.unit_id]
            e = d.setdefault(
                key(su), {"planned": 0, "generated": 0, "c1": 0, "c2": 0, "gen_failed": 0}
            )
            e["planned"] += 1
            if o.status == "generated":
                e["generated"] += 1
            elif o.status == "gen_failed":
                e["gen_failed"] += 1
            elif o.status == "check_failed":
                e["c2" if o.stage == "c2" else "c1"] += 1
        return dict(sorted(d.items()))

    m[f"{pre}.by_form"] = by(lambda su: su.form)
    m[f"{pre}.by_stratum"] = by(lambda su: su.stratum)
    m[f"{pre}.by_asker"] = by(lambda su: su.asker)
    n_acc = len(items)
    n_expl = sum(1 for r in items if r["meta"]["gen"]["form"] == "explanatory")
    planned_expl = sum(1 for su in plan.planned if su.form == "explanatory")
    m[f"{pre}.explanatory_share"] = {
        "accepted": n_expl,
        "accepted_total": n_acc,
        "accepted_share": G.pct(n_expl, n_acc),
        "planned": planned_expl,
        "planned_total": len(plan.planned),
        "planned_share": G.pct(planned_expl, len(plan.planned)),
        "max_share": c.p.explanatory_max_share,
        "over_max": (n_expl / n_acc > c.p.explanatory_max_share) if n_acc else None,
    }
    tags: Counter[str] = Counter(t for r in items for t in r["meta"]["task"]["share_tags"])
    m[f"{pre}.share_tags"] = dict(sorted(tags.items()))
    qs = [r["meta"]["qa"]["question"] for r in items]
    tpl = Counter(_template(q) for q in qs)
    m[f"{pre}.question_diversity"] = {
        "n": len(qs),
        "unique_ratio": G.pct(len({NH.norm(q) for q in qs}), len(qs)),
        "top_template_share": G.pct(max(tpl.values()), len(qs)) if qs else None,
    }
    m[f"{pre}.answer_chars"] = _qs([float(len(r["meta"]["qa"]["answer"])) for r in items])
    m[f"{pre}.evidence_per_answer"] = _qs([float(len(r["meta"]["gen"]["evidence"])) for r in items])
    c1r: Counter[str] = Counter()
    for o in outcomes:
        for a in o.attempts:
            for f in a.get("c1_failed", []):
                c1r[f["check"]] += 1
    m[f"{pre}.c1_reasons"] = dict(sorted(c1r.items()))
    c2r: Counter[str] = Counter()
    for o in outcomes:
        for a in o.attempts:
            for r in (a.get("c2") or {}).get("reasons") or []:
                c2r[str(r)] += 1
        if o.c2 is not None and o.c2.get("outcome") != "pass":
            for r in o.c2.get("reasons") or [o.c2.get("outcome")]:
                c2r[str(r)] += 1
    m[f"{pre}.c2_reasons"] = dict(sorted(c2r.items()))
    m[f"{pre}.dedup_dropped"] = sum(1 for o in outcomes if o.reasons == ["sg.dedup"])
    hits: Counter[str] = Counter()
    for o in outcomes:
        for a in o.attempts:
            for f in a.get("c1_failed", []):
                if f["check"] == "sg.eval_near" and isinstance(f.get("detail"), dict):
                    hits[str(f["detail"].get("how"))] += 1
    m[f"{pre}.near_band_hits"] = {
        "exact": hits.get("exact", 0) + hits.get("exact_variant", 0),
        "band": hits.get("band", 0),
    }
    rule_slots = [su for su in plan.planned if su.form == "situation_to_rule"]
    m[f"{pre}.rule_threshold_share"] = {
        "n": len(rule_slots),
        "with_threshold": sum(1 for su in rule_slots if su.core.extra.get("rule_threshold")),
        "share": G.pct(
            sum(1 for su in rule_slots if su.core.extra.get("rule_threshold")), len(rule_slots)
        ),
    }
    fires: dict[str, dict[str, int]] = {}
    for o in outcomes:
        for a in o.attempts:
            for cid, st in a.get("c1", {}).items():
                if st == "skip":
                    continue
                e = fires.setdefault(cid, {"fired": 0, "failed": 0})
                e["fired"] += 1
                e["failed"] += st == "fail"
    m[f"{pre}.rule_fires"] = dict(sorted(fires.items()))
    jc: Counter[str] = Counter(r["unit_id"] for r in c.calls if r["cell"] == "judge")
    jvals = [float(v) for v in jc.values()]
    m[f"{pre}.judge_calls_per_unit"] = {**G.quantiles(jvals), "max": max(jvals) if jvals else None}
    m[f"{pre}.lead_order_word"] = {
        "steps_slots": sum(1 for su in plan.planned if su.core.kind == "steps"),
        "with_order_word": sum(
            1
            for su in plan.planned
            if su.core.kind == "steps" and su.core.extra.get("lead_order_word")
        ),
    }


def _template(q: str) -> str:
    """질문 뼈대 — 한글 낱말(2자 이상)을 지운 꼴(v1 R-S2 의 「명사구를 지운 뼈대」 근사)."""
    import re  # noqa: PLC0415

    return re.sub(r"[가-힣A-Za-z0-9]{2,}", "_", q)


def _held_overlap(c: GC.RunCtx) -> tuple[int, int]:
    """(보존 단위 겹침 — 문서째 보존 문서·보존 조항에 걸친(또는 대응 불확실) 조각에서 나온 채택 수, 차단목록 겹침)."""
    hv = HM.held_view(
        c.held_units if c.held_units is not None else c.held, c.prepared.state.all_chunks
    )
    over_docs = sum(1 for r in c.records if hv.verdict(c.unit_by_id[SC.slot_id_of(r)].chunk)[0])
    over_eval = sum(
        1
        for r in c.records
        if any(
            k in c.keys
            for k in SC.eval_keys(r["meta"]["qa"]["question"], c.unit_by_id[SC.slot_id_of(r)])
        )
    )
    return over_docs, over_eval


def _registry() -> Any:
    from .plugins import REGISTRY  # noqa: PLC0415

    return REGISTRY


#: 엔진 틀 `gencli` 에 이 도구를 알리는 맥락
GENTOOL = GC.GenTool(
    name=TOOL,
    version=TOOL_VERSION,
    contract_version=CONTRACT_VERSION,
    params_cls=SftgenParams,
    cache_ignore=CACHE_IGNORE,
    outdated=OUTDATED,
    meaning=MEASURES_MEANING,
    errors=ERRORS,
    pack=PK.pack,
    registry=_registry,
    pack_dir=PK.PACK_DIR,
    pack_output=("synthetic_sft_jsonl", "items"),
    out_role="items",
    out_dir="records",
    out_name="sftgen-pilot",
    units_name="sftgen-pilot-units",
    units_head=CK.UNITS_HEAD,
    check_prefix="sg",
    unit_label="자리",
    measure_names=CK.MEASURE_NAMES,
    params_for=params_for,
    engine_versions=engine_versions,
    prepare=_prepare,
    runtime_of=lambda env, engine: U.runtime_of(env, tool_version=TOOL_VERSION, engine=engine),
    fake_engine=lambda knobs, served: FS.SftgenFakeEngine(knobs, served_model=served),
    ledger_lines=_ledger_lines,
    measures=_measures,
    held_overlap=_held_overlap,
    gen_skill_names=RQ.gen_skill_names,
    judge_skill_names=RQ.judge_skill_names,
    gen_tools=RQ.gen_tools,
    judge_tools=RQ.judge_tools,
    prompt_ids=U.prompt_ids,
    post_out=CK.post_items,
    post_units=CK.post_units,
    validate=CK.validate,
    postcheck=CK.postcheck,
    skills_check=lambda out: CK.skills_findings(out),
    toolspec_main=toolspec.main,
    extra_inputs=_extra_inputs,
    extra_findings=lambda p, out, extras, chunks: CK.extra_findings(p, out, extras, chunks),
    after_run=lambda res, by_id: SC.dedup_pass(res, by_id),
    retry_label=lambda p: "c1_once+c2_once" if p.c2_retry else "c1_once",
    engine_factory=lambda: CK.ENGINE_FACTORY,
    judge_cells=("judge", "probe"),
    held_units=True,
)


def run_generate(**kw: Any) -> dict[str, Any]:
    return GC.run_generate(GENTOOL, **kw)


def main(argv: list[str] | None = None) -> int:
    return GC.main(GENTOOL, argv)


if __name__ == "__main__":
    sys.exit(main())
