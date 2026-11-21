# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·GC·PF·PK·NH·CC·CK·FS·FM·PL·RQ·SC·SH·T·U·V)
"""casegen 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_casegen generate --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_casegen sheet    --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_casegen rl       --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_casegen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_casegen toolspec [--check|--write|--sync-copies]

`generate` 의 틀(입력 읽기·열쇠·끝점 0번 검사·실행·장부·measure 조립·단위 장부 머리·산출 확정·precheck)은 **엔진 `gencli`**(엔진 설계 §E2.3 — gc-13 의 문서 입력
`GenTool.main_input = (prec, clean_text_jsonl)`)가 갖고, 이 파일은 판례 사안 적용 고유 몫(입력 더 읽기·자리 계획·단위 장부 줄·고유 measure·run 끝 훅)만 둔다.
`sheet`·`rl` 은 엔진 틀 밖의 도구 고유 명령(같은 실행 규약 `_frame.run_protocol` 위 — 엔진에 도구 고유 명령 훅이 없음).
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from types import SimpleNamespace
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, toolspec
from . import _frame as F
from . import casecheck as CC
from . import cgchk as SC
from . import cgreq as RQ
from . import cgview as V
from . import checks as CK
from . import fakecg as FS
from . import forms as FM
from . import nearhash as NH
from . import packdata as PK
from . import plan as PL
from . import review as RV
from . import units as U
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, OUTDATED, CasegenParams

#: 명령마다 쓰는 파라미터 키(안 쓰는 키는 정체성에서 뺌)
USED = {
    "generate": (
        "prec",
        "statute",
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
        "min_facts_chars",
        "questions_per_case",
        "forms",
        "offense_table_review",
        "name_blocklist",
        "surrogate_names",
        "surrogate_regions",
        "copy_max_chars",
        "record_evidence_min",
        "longest_option_max",
        "police_share_extra",
        "near_dup",
        "c2_retry",
        "training_licenses",
        "seed",
        "limit",
        "log_level",
        "num_workers",
        "paired_models",
        "paired_model_specs",
        "concurrency",
    ),
}


def params_for(p: CasegenParams, command: str, engine: str) -> dict[str, Any]:
    return GC.base_params_for(p, USED[command], command, engine)


def engine_versions(engine: str, harness: str) -> dict[str, str]:
    from . import judgment as J  # noqa: PLC0415
    from . import offense_table as OT  # noqa: PLC0415
    from . import skeleton as SK  # noqa: PLC0415

    return GC.base_engine_versions(
        engine,
        harness,
        pack=PK.pack(),
        early={
            "cg_judgment": J.JUDGMENT_RULE,
            "cg_skeleton": SK.SKELETON_RULE,
            "cg_check": CC.CHECK_RULE,
            "offense_table": f"{OT.OFFENSE_TABLE_VERSION}:{OT.table_digest()[:12]}",
            "forms": FM.FORMS_VERSION,
            "near_rules": "ovl-1",
        },
    )


# ───────────────────────────── 엔진 틀에 다는 고유 훅 ─────────────────────────────


def _extra_inputs(p: CasegenParams, out: Any) -> list[tuple[str, F.Input]]:
    """법령 정제(`statute` — 현행 조문)·봉인 문항 근접 색인(`near_index`). 엔진 공통 입력(prec·registry·blocklist) 밖이라 도구가 읽는다."""
    s = p.limit is not None
    out_l: list[tuple[str, F.Input]] = []
    if p.statute is not None:
        out_l.append(
            (
                "statute",
                F.load_input(
                    out,
                    "statute",
                    p.statute.model_dump(),
                    expect_type="clean_text_jsonl",
                    consumer_is_sample=s,
                ),
            )
        )
    if p.near_index is not None:
        out_l.append(
            (
                "near_index",
                F.load_input(
                    out,
                    "near_index",
                    p.near_index.model_dump(),
                    expect_type="overlap_index",
                    consumer_is_sample=s,
                ),
            )
        )
    return out_l


def read_near(near: F.Input | None) -> NH.NearIndex | None:
    if near is None:
        return None
    meta = F.read_json(near.dir / "index.json") if (near.dir / "index.json").is_file() else {}
    return NH.NearIndex.from_rows(F.iter_shards(near.dir / "items"), meta.get("rules"))


def _prepare(
    p: CasegenParams, prec: F.Input, held: Any, keys: set[str], extras: list[tuple[str, F.Input]]
) -> GC.Prepared:
    statute = next(i for r, i in extras if r == "statute")
    near_in = next((i for r, i in extras if r == "near_index"), None)
    inp = PL.load_inputs(F.iter_shards(statute.dir / "documents"), held, p, RV.files_root())
    plan = PL.plan_units(PF.PluginCtx.for_build(p), F.iter_shards(prec.dir / "documents"), inp)
    near = read_near(near_in)

    def make_env(ledger: Any, max_len: int) -> U.RunEnv:
        return U.RunEnv(
            p,
            ledger,
            keys,
            near,
            inp.tables,
            inp.held_article_keys,
            inp.statute,
            plan.texts,
            max_len,
        )

    state = SimpleNamespace(plan=plan, inp=inp)
    return GC.Prepared(plan.units, [], len(plan.units), plan.n_input, make_env, state)


def _ledger_lines(c: GC.RunCtx) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """단위 장부 — 자리(판결)마다 줄 하나(건너뜀 포함). 꼴·배정 지문·run 끝에 내려간 문항을 함께 적음."""
    lines: list[dict[str, Any]] = []
    for o in c.outcomes:
        u = c.unit_by_id[o.unit_id]
        ln: dict[str, Any] = {
            "id": o.unit_id,
            "kind": "unit",
            "unit_id": o.unit_id,
            "status": o.status,
            "stage": o.stage,
            "reasons": o.reasons,
            "attempts": o.attempts,
            "piece_ids": o.piece_ids,
        }
        if u.skip_reason is None:
            ln["forms"] = list(u.forms)
            ln["assignment_sha256"] = PL.sha(u.assignment or "")
        if o.extra.get("step"):
            ln["step"] = o.extra["step"]
        if o.c2 is not None:
            ln["c2"] = o.c2
        if o.extra.get("dropped"):
            ln["dropped"] = o.extra["dropped"]
        lines.append(ln)
    counts = {
        s: sum(1 for ln in lines if ln["status"] == s)
        for s in ("generated", "check_failed", "gen_failed", "skipped")
    }
    return sorted(lines, key=lambda x: x["id"]), counts


def _qs(vals: list[float]) -> dict[str, Any]:
    from ._vendor.pmodel_gen.measures import quantiles  # noqa: PLC0415

    return {**quantiles(vals), "max": max(vals) if vals else None, "n": len(vals)}


def _measures(c: GC.RunCtx, m: dict[str, Any]) -> None:
    """판례 사안 적용 고유 measure(계약 §10) — 건너뜀 사유·죄명 표 덮음·꼴·정답 최장 보기 몫·기록 근거 몫·바꾼 사실·옮김 길이·판정·정답 위치·run 끝 내림."""
    plan: PL.Plan = c.prepared.state.plan
    inp: PL.PlanInputs = c.prepared.state.inp
    recs = c.records
    pre = TOOL
    m[f"{pre}.skipped"] = dict(sorted(plan.skipped.items()))
    m[f"{pre}.offense_coverage"] = {
        **plan.coverage,
        "review": {
            "adopted_rows": None if inp.adoption.adopted is None else len(inp.adoption.adopted)
        },
    }
    planned = Counter(f for u in plan.units if u.skip_reason is None for f in u.forms)
    accepted = Counter(r["meta"]["case"]["form"] for r in recs)
    m[f"{pre}.forms"] = {
        "planned": dict(sorted(planned.items())),
        "accepted": dict(sorted(accepted.items())),
    }
    m[f"{pre}.top_form_share"] = (max(accepted.values()) / len(recs)) if recs else None
    m[f"{pre}.forms_by_fixed"] = dict(
        sorted(Counter(r["meta"]["case"]["answer_fixed_by"] for r in recs).items())
    )
    lb = SC.LAST.get("length_balance") or {}
    choice = [r for r in recs if r["meta"]["case"]["answer_kind"] == "choice"]
    after = sum(
        1
        for r in choice
        if CC.longest_is_answer(r["meta"]["case"]["options"], r["meta"]["case"]["answer"])
    )
    m[f"{pre}.longest_option_share"] = {
        "before": lb.get("before"),
        "after": (after / len(choice)) if choice else None,
        "n_before": lb.get("n"),
        "n_after": len(choice),
        "dropped": lb.get("dropped"),
        "max": c.p.longest_option_max,
    }
    with_rec = sum(
        1 for r in recs if any(e["source"] == "record" for e in r["meta"]["case"]["evidence"])
    )
    m[f"{pre}.record_needed_share"] = {
        "n": len(recs),
        "with_record_evidence": with_rec,
        "share": (with_rec / len(recs)) if recs else None,
    }
    fk: Counter[str] = Counter()
    seen_case: set[str] = set()
    for r in recs:
        if r["meta"]["source_doc_id"] in seen_case:
            continue
        seen_case.add(r["meta"]["source_doc_id"])
        for x in r["meta"]["case"]["facts_changed"]:
            fk[str(x.get("kind"))] += 1
    m[f"{pre}.facts_changed"] = dict(sorted(fk.items()))
    copy_seen: list[int] = []
    copy_full: list[int] = []
    for sd in sorted(seen_case):
        u = c.unit_by_id[sd]
        r0 = next(r for r in recs if r["meta"]["source_doc_id"] == sd)
        rec_text = "\n".join(str(d["text"]) for d in r0["meta"]["case"]["documents"])
        copy_seen.append(
            max(
                CC.longest_common(rec_text, t)
                for t in (u.facts, V.shifted_facts(u), V.shown_facts(u, inp.tables.regions))
            )
        )
        copy_full.append(CC.longest_common(rec_text, plan.texts.get(sd, "")))
    m[f"{pre}.copy_max_seen"] = max(copy_seen) if copy_seen else None
    m[f"{pre}.copy_max_seen_full"] = max(copy_full) if copy_full else None
    jfail: Counter[str] = Counter()
    jpass = 0
    for o in c.outcomes:
        if o.c2 is None:
            continue
        if o.c2.get("outcome") == "pass":
            jpass += 1
        else:
            for r in o.c2.get("reasons") or [o.c2.get("outcome")]:
                jfail[str(r)] += 1
    m[f"{pre}.judge"] = {"pass": jpass, "fail": dict(sorted(jfail.items()))}
    m[f"{pre}.answer_position"] = dict(
        sorted(Counter(str(r["meta"]["case"]["answer"]) for r in choice).items())
    )
    m[f"{pre}.after_run"] = {k: v for k, v in SC.LAST.items() if k != "length_balance"} or None
    m[f"{pre}.date_span_over"] = sum(
        1
        for u in plan.units
        if u.sk is not None and any(not 2023 <= int(x[:4]) <= 2025 for x in u.sk.shifted_dates)
    )


def _held_overlap(c: GC.RunCtx) -> tuple[int, int]:
    """(보존 판결에서 나온 채택 수, 차단목록 열쇠와 같은 채택 수)."""
    held = c.held_units.docs if c.held_units is not None else set(c.held)
    over_docs = sum(1 for r in c.records if r["meta"]["source_doc_id"] in held)
    over_eval = 0
    for r in c.records:
        user = str(r["messages"][0]["content"])
        stem = user.split("</기록>", 1)[-1].strip().split("\n", 1)[0]
        if NH.key_question(stem) in c.keys:
            over_eval += 1
    return over_docs, over_eval


def _registry() -> Any:
    from .plugins import REGISTRY  # noqa: PLC0415

    return REGISTRY


GENTOOL = GC.GenTool(
    name=TOOL,
    version=TOOL_VERSION,
    contract_version=CONTRACT_VERSION,
    params_cls=CasegenParams,
    cache_ignore=CACHE_IGNORE,
    outdated=OUTDATED,
    meaning=MEASURES_MEANING,
    errors=ERRORS,
    pack=PK.pack,
    registry=_registry,
    pack_dir=PK.PACK_DIR,
    pack_output=("case_sft_jsonl", "items"),
    out_role="items",
    out_dir="records",
    out_name="casegen-pilot",
    units_name="casegen-pilot-units",  # 형제 장부 찾기 규칙(엔진 gencheck.units_dir — 산출 이름 + 「-units」)
    units_head=CK.UNITS_HEAD,
    check_prefix="cg",
    unit_label="사건",
    measure_names=CK.MEASURE_NAMES,
    params_for=params_for,
    engine_versions=engine_versions,
    prepare=_prepare,
    runtime_of=lambda env, engine: U.runtime_of(env, tool_version=TOOL_VERSION, engine=engine),
    fake_engine=lambda knobs, served: FS.CasegenFakeEngine(knobs, served_model=served),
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
    extra_findings=lambda p, out, extras, prec: CK.extra_findings(p, out, extras, prec),
    after_run=lambda res, by_id: SC.after_run(res, by_id),
    retry_label=lambda p: "c1_once+c2_once" if p.c2_retry else "c1_once",
    engine_factory=lambda: CK.ENGINE_FACTORY,
    judge_cells=("judge", "probe"),
    held_units=True,
    main_input=("prec", "clean_text_jsonl"),
    main_lineage=False,
    input_label="판결",
)


def run_generate(**kw: Any) -> dict[str, Any]:
    return GC.run_generate(GENTOOL, **kw)


def main(argv: list[str] | None = None) -> int:
    """도구 진입점 — 엔진 틀의 `generate` 에 도구 고유 `sheet`·`rl` 을 더한 실행 규약(엔진 `gencli.main` 과 같은 순서: 추적 끔 → run_protocol)."""
    from . import rltasks as RL  # noqa: PLC0415
    from . import sheet as SH  # noqa: PLC0415

    for k in GC.TRACING_VARS:
        os.environ.pop(k, None)  # 추적 끔 — 끝점 밖으로 아무것도 보내지 않음(생성 공통 §G4.3)
    return F.run_protocol(  # type: ignore[no-any-return]
        argv,
        commands={
            "generate": lambda **kw: GC.run_generate(GENTOOL, **kw),
            "sheet": SH.run_sheet,
            "rl": RL.run_rl,
        },
        precheck=lambda command, raw, out: CK.precheck(command, raw, out),
        errors=ERRORS,
        dev={"postcheck": lambda a: GC.dev_postcheck(GENTOOL, a), "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
