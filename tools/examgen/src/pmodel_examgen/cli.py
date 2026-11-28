# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·GC·PF·PK·PL·R·U·CK·FE)
"""examgen 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_examgen generate --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_examgen calibrate --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]   # 판정 탐지력 보정(계약 §20.3 — calib.py)
python -m pmodel_examgen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_examgen toolspec [--check|--write|--sync-copies]

`generate` 의 틀(입력 읽기·열쇠·끝점 0번 검사·실행·장부·measure 조립·단위 장부 머리·산출 확정·precheck)은 **엔진 `gencli`**(엔진 설계 §E2.3 — gc-13 의 주 입력
`GenTool.main_input = (pool, exam_pool_jsonl)`)가 갖고, 이 파일은 기출꼴 거짓 진술 고유 몫(닻 고르기·단위 장부 줄·고유 measure)만 둔다.
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from types import SimpleNamespace
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, toolspec
from . import _frame as F
from . import checks as CK
from . import egchk as C
from . import egreq as RQ
from . import egrules as R
from . import fakeeg as FE
from . import packdata as PK
from . import plan as PL
from . import units as U
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen.measures import quantiles
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, OUTDATED, ExamgenParams

#: 명령마다 쓰는 파라미터 키(안 쓰는 키는 정체성에서 뺌)
USED = {
    "generate": (
        "pool",
        "registry",
        "blocklist",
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
        "anchor_quota",
        "subject_targets",
        "subject_other_max",
        "article_share_max",
        "share_tags_known",
        "c2_retry",
        "true_vet",
        "training_licenses",
        "seed",
        "limit",
        "log_level",
        "num_workers",
        "paired_models",
        "paired_model_specs",
        "concurrency",
    ),
    # 판 3 판정 탐지력 보정(계약 §20.3) — 생성 run 과 같은 두 판정을 부르는 칸 + 보정 고유 칸. true_vet 은 보기마다 데이터로 정함(calib 모듈 머리)
    "calibrate": (
        "sheets",
        "pools",
        "calib_reuse",
        "answer_sets",
        "targets",
        "split",
        "max_fixes",
        "repeats",
        "model",
        "purpose",
        "harness",
        "judge_max_model_calls",
        "judge_max_tokens",
        "http_retries",
        "abort_after_consecutive_failures",
        "sampling",
        "seed",
        "limit",  # 계약 §20.9 ③ — 표본 표지(resolved_config params.limit)만 남기고 판정 범위는 줄이지 않음
        "log_level",
        "num_workers",
        "paired_models",
        "paired_model_specs",
        "concurrency",
    ),
}


def params_for(p: ExamgenParams, command: str, engine: str) -> dict[str, Any]:
    d = GC.base_params_for(p, USED[command], command, engine)
    if command == "calibrate":
        d["engine"] = (
            engine  # 엔진 공통 식은 generate 에만 엔진 이름을 넣음 — 보정도 같은 뜻(재생·가짜·원격이 다른 산출)
        )
    return d


def engine_versions(engine: str, harness: str) -> dict[str, str]:
    return GC.base_engine_versions(
        engine,
        harness,
        pack=PK.pack(),
        early={
            "eg_check": R.EG_CHECK_RULE,
            "eg_anchor": PL.ANCHOR_RULE,
            "eg_record": C.RECORD_RULE,
        },
    )


# ───────────────────────────── 엔진 틀에 다는 고유 훅 ─────────────────────────────


def _prepare(
    p: ExamgenParams, pool: F.Input, held: Any, keys: set[str], extras: list[tuple[str, F.Input]]
) -> GC.Prepared:
    plan = PL.plan_units(PF.PluginCtx.for_build(p), F.iter_shards(pool.dir / "records"), held)

    def make_env(ledger: Any, max_len: int) -> U.RunEnv:
        return U.RunEnv(p, ledger, keys, max_len)

    return GC.Prepared(
        plan.units, [], len(plan.units), plan.n_input, make_env, SimpleNamespace(plan=plan)
    )


def _ledger_lines(c: GC.RunCtx) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """단위 장부 — 닻마다 줄 하나(건너뜀 포함)."""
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
            "subject": u.subject,
        }
        if o.extra.get("step"):
            ln["step"] = o.extra["step"]
        if o.c2 is not None:
            ln["c2"] = o.c2
        lines.append(ln)
    counts = {
        s: sum(1 for ln in lines if ln["status"] == s)
        for s in ("generated", "check_failed", "gen_failed", "skipped")
    }
    return sorted(lines, key=lambda x: x["id"]), counts


def _qs(vals: list[float]) -> dict[str, Any]:
    return {**quantiles(vals), "max": max(vals) if vals else None, "n": len(vals)}


def _last_by_unit(calls: list[dict[str, Any]], cell: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for r in calls:
        if r["cell"] == cell and r["unit_id"] is not None:
            got = CK._content_json(r)
            if got is not None:
                out[str(r["unit_id"])] = got
    return out


def _abstained(calls: list[dict[str, Any]]) -> set[str]:
    return {
        str(r["unit_id"])
        for r in calls
        if r["cell"] == "gen.write"
        and r["unit_id"] is not None
        and (CK._content_json(r) or {}).get("abstain") is True
    }


def _vet_counts(c: GC.RunCtx, ran: list[Any]) -> dict[str, Any] | None:
    """참 보기 판정(계약 §17) 계수 — 끔이면 null(「재지 않음」). 켬: 눈 가린 Qwen 단계 {ran, ok, bad, reasons} · 판정 칸 원문 점검 {judged, ok, bad{칸: 수}}."""
    p = c.p
    if not getattr(p, "true_vet", False):
        return None
    last = _last_by_unit(c.calls, "gen.vet")
    a_ok, a_bad, why = 0, 0, Counter()
    for o in ran:
        v = last.get(o.unit_id)
        if v is None:
            continue
        if C.vet_problem(v) is None:
            a_ok += 1
        else:
            a_bad += 1
            for r in v.get("reasons") or ["(까닭 없음)"]:
                why[str(r)] += 1
    judged, j_ok, j_bad = 0, 0, Counter()
    for o in ran:
        if o.c2 is None:
            continue
        judged += 1
        miss = [k for k in C.VET_ITEMS if o.c2.get(f"src_{k}") is not True]
        if miss:
            for k in miss:
                j_bad[k] += 1
        else:
            j_ok += 1
    return {
        "assess": {
            "ran": a_ok + a_bad,
            "ok": a_ok,
            "bad": a_bad,
            "reasons": dict(sorted(why.items())),
        },
        "judge": {"judged": judged, "ok": j_ok, "bad": dict(sorted(j_bad.items()))},
    }


def _codes_counts(
    c: GC.RunCtx, ran: list[Any], assess: dict[str, dict[str, Any]]
) -> dict[str, int]:
    """판 3 결함 코드별 질문(계약 §20.2) 계수 — 코드마다 두 판정(눈 가린 판정 단계 · 판정 칸) 가운데 하나라도 「예」라 답한 닻 수(각 판정의 마지막 답).
    missing = 판정 답이 있는데 codes 다섯 칸이 다 있지 않은 답의 수(「없음」을 거짓으로 세지 않음 — 그 답은 코드 대조에서 탈락)."""
    judge = _last_by_unit(c.calls, "judge")
    out: dict[str, int] = dict.fromkeys(C.CODE_KEYS, 0)
    missing = 0
    for o in ran:
        hit: set[str] = set()
        for ans in (assess.get(o.unit_id), judge.get(o.unit_id)):
            if ans is None:
                continue
            got = C.codes_flagged(ans)
            if got is None:
                missing += 1
            else:
                hit.update(got)
        for k in hit:
            out[k] += 1
    return {**out, "missing": missing}


def _measures(c: GC.RunCtx, m: dict[str, Any]) -> None:
    """기출꼴 거짓 진술 고유 measure(계약 §9) — 닻 고르기·계수(만들지 않음·1차 검사·눈 가린 판정·판정)·갈래별·두 판정 일치표·바꾼 구간 크기."""
    plan: PL.Plan = c.prepared.state.plan
    pre = TOOL
    m[f"{pre}.anchors"] = {
        "rule": PL.ANCHOR_RULE,
        "pool": plan.n_input,
        "skipped": plan.skipped,
        # 과목 몫·표본으로 고르지 않은 닻(장부 줄 없음) — pool = 장부 줄 + not_chosen
        "not_chosen": plan.n_input - len(plan.units),
        "by_subject": plan.by_subject,
    }
    # ★ EG2c 과목 목표·조 상한을 준 실행만(안 준 실행은 칸 없음 — 옛 산출 그대로)
    if plan.targets is not None:
        m[f"{pre}.anchors"]["targets"] = plan.targets
    ran = [o for o in c.outcomes if o.status != "skipped"]
    assess = _last_by_unit(c.calls, "gen.assess")
    abst = _abstained(c.calls)
    c1: Counter[str] = Counter()
    jfail: Counter[str] = Counter()
    jpass = 0
    alab: Counter[str] = Counter()
    agree: Counter[str] = Counter()
    for o in ran:
        uid = o.unit_id
        if o.status == "check_failed" and o.stage == "c1" and o.extra.get("step") == "write":
            c1[o.reasons[0]] += (
                1  # 첫 탈락 이유 하나(장부 dropped 와 같은 셈 — 한 시도의 연쇄 탈락을 겹쳐 세지 않음)
            )
        a = assess.get(uid)
        if a is not None:
            lab = str(a.get("label"))
            alab[lab] += 1
            if a.get("made_true_by"):
                alab["elsewhere"] += 1
            if (
                lab == "false"
                and o.status == "check_failed"
                and o.stage == "c1"
                and "eg.assess_point" in o.reasons
            ):
                alab["point_miss"] += 1
        if o.c2 is not None:
            if o.c2.get("outcome") == "pass":
                jpass += 1
            else:
                # 판정 탈락 이유 코드(verdict fail) · 판정 쪽 결과(c2.parse·c2.quote_missing…) · 코드 대조(c2.eg_*) — 판정이 pass 면 이유가 비어 결과 이름으로 셈
                for r in o.c2.get("reasons") or [o.c2.get("outcome")]:
                    jfail[str(r)] += 1
        if a is not None:
            if a.get("label") != "false":
                agree[f"assess_{a.get('label')}"] += 1
            elif o.c2 is None:
                agree["assess_false_not_judged"] += 1
            elif o.status == "generated":
                agree["assess_false_judge_pass"] += 1
            else:
                agree["assess_false_judge_fail"] += 1
    vet = _vet_counts(c, ran)
    codes = _codes_counts(c, ran, assess)
    m[f"{pre}.counts"] = {
        "anchors": len(ran),
        "vet": vet,
        "abstain": len(abst & {o.unit_id for o in ran}),
        "c1": dict(sorted(c1.items())),
        "assess": {
            k: alab.get(k, 0) for k in ("false", "same", "undecidable", "elsewhere", "point_miss")
        },
        "judge": {"pass": jpass, "fail": dict(sorted(jfail.items()))},
        "codes": codes,
        "adopted": len(c.records),
    }
    adopted = {r["anchor"]["key"]: r for r in c.records}
    by: dict[str, dict[str, dict[str, int]]] = {"source": {}, "subject": {}, "gen_kind": {}}
    for o in ran:
        u = c.unit_by_id[o.unit_id]
        r = adopted.get(o.unit_id)
        for axis, val in (("source", u.source), ("subject", u.subject)):
            b = by[axis].setdefault(val, {"anchors": 0, "adopted": 0})
            b["anchors"] += 1
            b["adopted"] += r is not None
        if r is not None:
            # 바꾼 요점 종류는 채택 뒤에만 정해짐 — 닻 수 칸 없음(「없음」을 0 으로 적지 않음)
            b = by["gen_kind"].setdefault(str(r["edit"]["gen_kind"]), {"adopted": 0})
            b["adopted"] += 1
    m[f"{pre}.by"] = {k: dict(sorted(v.items())) for k, v in by.items()}
    m[f"{pre}.agree"] = dict(sorted(agree.items()))
    diffs = [R.diff(r["anchor"]["text"], r["statement"]) for r in c.records]
    m[f"{pre}.span"] = {
        "from_eojeol": _qs([float(d.from_eojeol) for d in diffs]),
        "to_eojeol": _qs([float(d.to_eojeol) for d in diffs]),
        "chars": _qs([float(d.chars) for d in diffs]),
    }


def _held_overlap(c: GC.RunCtx) -> tuple[int, int]:
    """(보존 목록 문장에서 나온 채택 수, 차단목록 열쇠와 같은 진술 수)."""
    held = PL.held_index(c.held_units if c.held_units is not None else set(c.held))
    over_docs = sum(1 for r in c.records if PL.is_held(c.unit_by_id[r["anchor"]["key"]].rec, held))
    over_eval = sum(1 for r in c.records if R.sha256_norm_key(r["statement"]) in c.keys)
    return over_docs, over_eval


def _registry() -> Any:
    from .plugins import REGISTRY  # noqa: PLC0415

    return REGISTRY


GENTOOL = GC.GenTool(
    name=TOOL,
    version=TOOL_VERSION,
    contract_version=CONTRACT_VERSION,
    params_cls=ExamgenParams,
    cache_ignore=CACHE_IGNORE,
    outdated=OUTDATED,
    meaning=MEASURES_MEANING,
    errors=ERRORS,
    pack=PK.pack,
    registry=_registry,
    pack_dir=PK.PACK_DIR,
    pack_output=("exam_false_jsonl", "false"),
    out_role="false",
    out_dir="records",
    out_name="examgen-pilot",
    units_name="examgen-pilot-units",  # 형제 장부 찾기 규칙(엔진 gencheck.units_dir — 산출 이름 + 「-units」)
    units_head=CK.UNITS_HEAD,
    check_prefix="eg",
    unit_label="닻",
    measure_names=CK.MEASURE_NAMES,
    params_for=params_for,
    engine_versions=engine_versions,
    prepare=_prepare,
    runtime_of=lambda env, engine: U.runtime_of(env, tool_version=TOOL_VERSION, engine=engine),
    fake_engine=lambda knobs, served: FE.ExamgenFakeEngine(knobs, served_model=served),
    ledger_lines=_ledger_lines,
    measures=_measures,
    held_overlap=_held_overlap,
    gen_skill_names=RQ.gen_skill_names,
    judge_skill_names=RQ.judge_skill_names,
    gen_tools=RQ.gen_tools,
    judge_tools=RQ.judge_tools,
    prompt_ids=U.prompt_ids,
    post_out=CK.post_out,
    post_units=CK.post_units,
    validate=CK.validate,
    postcheck=CK.postcheck,
    skills_check=lambda out: CK.skills_findings(out),
    toolspec_main=toolspec.main,
    extra_findings=lambda p, out, extras, pool: CK.extra_findings(p, out, extras, pool),
    retry_label=lambda p: "c1_once(write)",
    engine_factory=lambda: CK.ENGINE_FACTORY,
    judge_cells=("judge", "probe"),
    held_units=True,
    main_input=("pool", "exam_pool_jsonl"),
    main_lineage=False,
    input_label="문장",
)


def run_generate(**kw: Any) -> dict[str, Any]:
    return GC.run_generate(GENTOOL, **kw)


def main(argv: list[str] | None = None) -> int:
    """도구 진입점 — 엔진 틀의 `generate`(엔진 `gencli.main` 과 같은 순서: 추적 끔 → run_protocol)."""
    for k in GC.TRACING_VARS:
        os.environ.pop(k, None)  # 추적 끔 — 끝점 밖으로 아무것도 보내지 않음(생성 공통 §G4.3)
    from . import calib as CB  # noqa: PLC0415

    return F.run_protocol(  # type: ignore[no-any-return]
        argv,
        commands={
            "generate": lambda **kw: GC.run_generate(GENTOOL, **kw),
            "calibrate": lambda **kw: CB.run_calibrate(**kw),
        },
        precheck=lambda command, raw, out: CK.precheck(command, raw, out),
        errors=ERRORS,
        dev={"postcheck": lambda a: GC.dev_postcheck(GENTOOL, a), "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
