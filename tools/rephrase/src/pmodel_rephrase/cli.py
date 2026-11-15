# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·G·U·CK·GC)
"""rephrase 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_rephrase {generate|compare} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_rephrase postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_rephrase toolspec [--check|--write|--sync-copies]

명령 틀(입력 읽기·열쇠·끝점 0번 검사·실행·장부·measure 조립·단위 장부 머리·산출 확정·precheck·compare)은 **엔진 `gencli`**(엔진 설계 §E2.3)가 갖고,
이 파일은 다르게쓰기 고유 몫만 둔다 — 명령별 파라미터 키·단위 나누기·단위 장부 줄·고유 measure(다양성·n-best·유창성·2차 판정 재시도…)·`GenTool` 등록.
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
from . import gencore as G
from . import heldmap as HM
from . import packdata as PK
from . import rjcand as RJC
from . import rpcheck as RC
from . import rpchk as RPC
from . import rpreq as RQ
from . import sentcheck as SCK
from . import units as U
from ._vendor.pmodel_gen import gencli as GC
from ._vendor.pmodel_gen import packflow as PF
from ._vendor.pmodel_gen import selection as SEL
from .diversity import DEFAULT_FLOOR, DEFAULT_JACCARD_MAX
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, OUTDATED, RephraseParams
from .rptypes import law_name_table, neighbor_index, stratum_of

#: 명령마다 쓰는 파라미터 키(안 쓰는 키는 정체성에서 뺌)
USED = {
    "generate": (
        "chunks",
        "registry",
        "blocklist",
        "eval_index",
        "reuse",
        "model",
        "purpose",
        "scope",
        "harness",
        "agent_max_model_calls",
        "judge_max_model_calls",
        "judge_max_tokens",
        "c2_retry",
        "n_candidates",
        "diversity_mode",
        "diversity_floor",
        "jaccard_max",
        "self_check_tool",
        "http_retries",
        "abort_after_consecutive_failures",
        "judge_probes",
        "sampling",
        "strata",
        "variants",
        "styles",
        "styles_by_stratum",
        "audiences",
        "law_variant_kinds",
        "fact_checks",
        "speech_levels",
        "boundary_terms",
        "min_chars",
        "training_licenses",
        "seed",
        "limit",
        "log_level",
        "num_workers",
        "paired_models",
        "paired_model_specs",
        # 생성 범위 고르기(엔진 gc-11 — D2-0498)·부칙·보존 단위·동시 단위 수 — 기본값이면 params_for 가 지움(옛 params_hash 그대로)
        "part",
        "subsets",
        "police_ministries",
        "src_filters",
        "concurrency",
        "exclude_addenda",
        "held_granularity",
    ),
    "compare": ("arms", "audits", "training_licenses", "log_level", "num_workers"),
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


def params_for(p: RephraseParams, command: str, engine: str) -> dict[str, Any]:
    d = GC.base_params_for(p, USED[command], command, engine)
    if not d.get(
        "c2_retry"
    ):  # 판 2.9 — 꺼 두면(기본) 키를 지워 옛 params_hash(= 파생 열쇠)를 그대로 둠
        d.pop("c2_retry", None)
    # 판 2.11 — 기본값(후보 1개·기본 하한/자카드 상한이고 diversity 검사를 안 켬)이면 키를 지워 옛 params_hash 를 그대로 둠
    if d.get("n_candidates") == 1:
        d.pop("n_candidates", None)
    if (
        d.get("diversity_mode") == "enforce"
    ):  # 판 2.13 — 기본(옛 동작)이면 키를 지워 옛 params_hash 를 그대로 둠
        d.pop("diversity_mode", None)
    if "diversity" not in (d.get("fact_checks") or []) and (
        d.get("diversity_floor") == dict(DEFAULT_FLOOR)
        and d.get("jaccard_max") == DEFAULT_JACCARD_MAX
    ):
        d.pop("diversity_floor", None)
        d.pop("jaccard_max", None)
    # gc-11 회차(D2-0498) — 부칙 제외 꺼짐·문서째 보존(옛 동작)이면 키를 지워 옛 params_hash 를 그대로 둠(null 인 범위 칸은 엔진이 이미 뺌)
    if d.get("exclude_addenda") is False:
        d.pop("exclude_addenda", None)
    if d.get("held_granularity") == "doc":
        d.pop("held_granularity", None)
    return d


def engine_name(p: RephraseParams) -> str:
    return p.engine


def engine_versions(engine: str, harness: str) -> dict[str, str]:
    return GC.base_engine_versions(
        engine,
        harness,
        pack=PK.pack(),
        early={"sentcheck": SCK.SENTCHECK_VERSION, "rpcheck": RC.RPCHECK_VERSION},
    )


def _c2_retry_measure(outcomes: list[G.UnitOutcome]) -> dict[str, Any]:
    """판 2.9 `rephrase.c2_retry` — 2차 판정 탈락으로 다시 생성한 단위의 회복. 장부(단위 줄)에서 셈: 첫 시도 줄에 `c2`(그때의 판정)가 있고 둘째 시도가 있는 단위.
    n = 그런 단위, c1_pass = 재시도 글이 C1 을 통과, recovered = 끝내 generated(새 판정 통과), by_trigger = 재시도를 일으킨 단계(c1|c2)별 단위 수."""
    retried = [o for o in outcomes if len(o.attempts) == 2 and "c2" in o.attempts[0]]
    c1_pass = [
        o
        for o in retried
        if "transport" not in o.attempts[1] and not o.attempts[1].get("c1_failed")
    ]
    recovered = [o for o in retried if o.status == "generated"]
    trig: Counter[str] = Counter(
        o.attempts[1]["retry_trigger"]
        for o in outcomes
        if len(o.attempts) == 2 and o.attempts[1].get("retry_trigger")
    )
    return {
        "n": len(retried),
        "c1_pass": len(c1_pass),
        "recovered": len(recovered),
        "rate": G.pct(len(recovered), len(retried)),
        "by_trigger": {"c1": trig.get("c1", 0), "c2": trig.get("c2", 0)},
    }


def _fluency_measure(outcomes: list[G.UnitOutcome]) -> dict[str, Any] | None:
    """rephrase.fluency — 마지막 시도 글이 있는 단위의 신호별 단위 수. 글이 하나도 없으면 None(재지 않음 — 0 이 아님).
    wrong_level 은 기대 어체가 정해진 단위(n_level)에서만 잼 — 하나도 없으면 null."""
    sigs = [s for o in outcomes if (s := o.extra.get("fluency"))]
    if not sigs:
        return None
    known = [s for s in sigs if s["level_known"]]
    return {
        "n": len(sigs),
        "n_level": len(known),
        "foreign_script": sum(s["foreign_script"] > 0 for s in sigs),
        "mixed_level": sum(s["mixed_level"] > 0 for s in sigs),
        "wrong_level": sum(s["wrong_level"] > 0 for s in known) if known else None,
        "repeated": sum(s["repeated"] > 0 for s in sigs),
        "new_latin_words": sum(s["new_latin_words"] > 0 for s in sigs),
    }


def _units_from(p: RephraseParams, rows: list[dict[str, Any]], held: Any) -> Any:
    """단위 나누기 — 묶음이 고른 `units` 플러그인(`rp.units`)을 이름으로 불러 씀."""
    from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

    return REGISTRY.resolve(PK.pack()).of("units")[0].fn(PF.PluginCtx.for_build(p), rows, held)


def _q3(vals: list[float]) -> dict[str, float | None]:
    return G.quantiles(vals, (0.1, 0.5, 0.9))


def _diversity_measure(
    outcomes: list[G.UnitOutcome], div_a: dict[str, list[float]], unit_style: dict[str, str]
) -> dict[str, Any]:
    """rephrase.diversity — 채택분의 문체별 분포. 옛 칸(novel_bigram_p50·p90·n = 공백 포함 전체 글 자)은 그대로 두고 판 2.11 자유 글 기준 `free` 를 더함(장부 단위 줄의 diversity 에서 셈)."""
    free: dict[str, dict[str, list[Any]]] = {}
    for o in outcomes:
        if o.status != "generated" or not o.extra.get("diversity"):
            continue
        dv = o.extra["diversity"]
        f = free.setdefault(unit_style[o.unit_id], {"novel": [], "jac": [], "st": []})
        f["st"].append(dv["status"])
        if dv["novel"] is not None:
            f["novel"].append(dv["novel"])
        if dv["jaccard"] is not None:
            f["jac"].append(dv["jaccard"])
    out: dict[str, Any] = {}
    for k, v in sorted(div_a.items()):
        f = free.get(k, {"novel": [], "jac": [], "st": []})
        c = Counter(f["st"])
        out[k] = {
            "novel_bigram_p50": G.quantiles(v)["p50"],
            "p90": G.quantiles(v)["p90"],
            "n": len(v),
            "free": {
                "n": len(f["st"]),
                "novel_bigram": _q3(f["novel"]),
                "jaccard5": _q3(f["jac"]),
                "exact_copy": c["exact_copy"],
                "floor_met": c["ok"],
                "below_floor": c["below_floor"],
                "not_applicable": c["not_applicable"],
            },
        }
    return out


def _effective_measure(outcomes: list[G.UnitOutcome], mode: str) -> dict[str, Any]:
    """rephrase.effective_accept_rate — 채택(generated)이면서 다양성 하한을 넘은 단위 ÷ 생성이 돈 단위. 판 비교의 주 지표(채택률은 보조)."""
    units = [o for o in outcomes if o.status != "skipped"]
    gen = [o for o in units if o.status == "generated"]
    st = Counter((o.extra.get("diversity") or {}).get("status") for o in gen)
    return {
        "n": len(units),
        "generated": len(gen),
        "floor_met": st["ok"],
        "not_applicable": st["not_applicable"],
        "below_floor_units": sum(1 for o in units if o.extra.get("below_floor")),
        "rate": G.pct(st["ok"], len(units)),
        "accept_rate": G.pct(len(gen), len(units)),
        "floor_enforced": mode == "enforce",
        "floor_mode": mode,
    }


def _nbest_measure(
    outcomes: list[G.UnitOutcome], records: list[dict[str, Any]], n: int
) -> dict[str, Any] | None:
    """rephrase.nbest — 후보 수 n > 1 일 때만. 후보 0(= n 이 1 이었다면 나왔을 글)과 고른 후보를 견주고 후보 전체의 비용을 셈."""
    if n <= 1:
        return None
    by_key = {r["call_key"]: G.usage_of(r)[1] for r in records}
    units = [o for o in outcomes if o.extra.get("nbest")]
    pass0 = anyp = 0
    nov0: list[float] = []
    novp: list[float] = []
    calls = toks = toks0 = 0
    for o in units:
        cs = o.extra["nbest"]["candidates"]
        c0 = next((c for c in cs if c["cand"] == 0), None)
        pass0 += int(c0 is not None and not c0["c1_failed"])
        anyp += int(any(not c["c1_failed"] for c in cs))
        pk = next(c for c in cs if c["cand"] == o.extra["nbest"]["picked"])
        if c0 and c0["diversity"] and c0["diversity"]["novel"] is not None:
            nov0.append(c0["diversity"]["novel"])
        if pk["diversity"] and pk["diversity"]["novel"] is not None:
            novp.append(pk["diversity"]["novel"])
        for c in cs:
            calls += c["n_calls"]
            toks += sum(by_key.get(k, 0) for k in c["call_keys"])
        toks0 += sum(by_key.get(k, 0) for k in (c0 or {"call_keys": []})["call_keys"])
    return {
        "n": n,
        "units": len(units),
        "c1_pass_cand0": pass0,
        "c1_pass_any": anyp,
        "novel_p50_cand0": G.quantiles(nov0)["p50"],
        "novel_p50_picked": G.quantiles(novp)["p50"],
        "gen_calls": calls,
        "gen_out_tokens": toks,
        "gen_out_tokens_per_unit": None if not units else round(toks / len(units), 1),
        "cost_vs_single": None if not toks0 else round(toks / toks0, 3),
    }


_novel_bigram_share = RPC.novel_bigram_share  # 옛 이름(시험 호환) — 구현은 검사 쪽 `rpchk`


# ───────────────────────────── 엔진 틀에 다는 고유 훅 ─────────────────────────────


def _prepare(
    p: RephraseParams, chunks: F.Input, held: set[str], keys: set[str], extras: list[Any]
) -> GC.Prepared:
    """조각 → 단위(변종) 나누기. 실행 환경은 호출 장부가 생긴 뒤 짓는다."""
    del extras
    rows = list(F.iter_shards(chunks.dir / "documents"))
    # 보존 판정 색인·이웃 조각·법령 이름 표는 몫으로 거르기 전 입력 전부로(시범 자리 = 전체 run 의 같은 자리 — 엔진 selection 머리 글)
    hv = RQ.held_view_of(p, held, rows)
    scoped, sel = RQ.run_rows(p, rows)
    units, skipped = _units_from(p, scoped, hv)
    why_of = {o.unit_id: o.reasons[0] for o in skipped if o.reasons}
    addenda: Counter[str] = Counter()
    for r in scoped:
        why = why_of.get(r["id"])
        if why in (SEL.SKIP_MINISTRY, SEL.SKIP_SRC_FIELD):
            sel.gated[why] += 1
        elif why == "addenda":
            addenda[str(stratum_of(r, p.strata))] += 1
    excluded_addenda = {
        "enabled": p.exclude_addenda,
        "chunks": sum(addenda.values()),
        "by_stratum": dict(sorted(addenda.items())),
        "present_in_input": sum(1 for r in scoped if RQ.is_addenda(r)),
    }

    def make_env(ledger: G.CallLedger, max_len: int) -> U.RunEnv:
        return U.RunEnv(p, ledger, neighbor_index(rows), law_name_table(rows), keys, max_len)

    return GC.Prepared(
        units,
        skipped,
        len(units) + len(skipped),
        len(rows),
        make_env,
        state=SimpleNamespace(hv=hv, excluded_addenda=excluded_addenda),
        selection=sel,
    )


def _ledger_lines(c: GC.RunCtx) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """단위 장부 줄(조각 하나 = 줄 하나) + 머리의 상태별 계수."""
    unit_lines = []
    for o in c.outcomes:
        line = {
            "id": o.unit_id,
            "kind": "unit",
            "unit_id": o.unit_id,
            "status": o.status,
            "stage": o.stage,
            "reasons": o.reasons,
            "attempts": o.attempts,
            "piece_ids": o.piece_ids,
        }
        if o.c2 is not None:
            line["c2"] = o.c2
        sp = o.extra.get("split")
        if sp:
            line["split"] = sp
        # 판 2.11 — 마지막 시도 글의 다양성 · 하한 미달로 끝내 탈락한 단위 표지(below_floor — 혼합이 채울 때 씀) · n-best 후보 기록. 값이 없는 칸은 안 적음(옛 줄 모양 그대로)
        if o.extra.get("diversity"):
            line["diversity"] = o.extra["diversity"]
        if o.extra.get("below_floor"):
            line["below_floor"] = True
        if o.extra.get("nbest"):
            line["nbest"] = o.extra["nbest"]
        if o.extra.get("held"):  # gc-11 회차 — 조항 단위 보존 run 의 보존 판정(doc·item·unsure)
            line["held"] = o.extra["held"]
        unit_lines.append(line)
    counts = {
        st: sum(1 for o in c.outcomes if o.status == st)
        for st in ("generated", "check_failed", "gen_failed", "skipped")
    }
    return unit_lines, counts


def _measures(c: GC.RunCtx, m: dict[str, Any]) -> None:
    """다르게쓰기 고유 measure — 다양성·유효 채택률·n-best·2차 판정 재시도·유창성·규칙 변종."""
    p, outcomes = c.p, c.outcomes
    div: dict[str, list[float]] = {}
    for o in outcomes:
        if o.status == "generated":
            u = c.unit_by_id[o.unit_id]
            div.setdefault(u.style, []).append(_novel_bigram_share(u.text, o.text or ""))
    m["rephrase.diversity"] = _diversity_measure(outcomes, div, {u.id: u.style for u in c.units})
    m["rephrase.effective_accept_rate"] = _effective_measure(
        outcomes,
        ("off" if "rp.diversity" not in c.env.enabled_checks() else p.diversity_mode),
    )
    m["rephrase.nbest"] = _nbest_measure(outcomes, c.calls, p.n_candidates)
    m["rephrase.rule_variant_c2_fail"] = (
        None  # 규칙 변종 없음(이 판은 quoted_explain 만) — 재지 않음
    )
    m["rephrase.c2_retry"] = _c2_retry_measure(outcomes) if p.c2_retry else None
    m["rephrase.fluency"] = _fluency_measure(outcomes)
    st = c.prepared.state
    m["rephrase.excluded_addenda"] = getattr(st, "excluded_addenda", None)


def _held_overlap(c: GC.RunCtx) -> tuple[int, int]:
    """(보존 겹침, 차단목록 겹침) — 보존 겹침은 단위 나누기와 같은 판정(문서째 run = 보존 단위가 있는 문서, 조항 단위 run = heldmap)."""
    hv = getattr(c.prepared.state, "hv", None)
    if hv is None:
        over_docs = sum(1 for r in c.records if r["metadata"]["gen"]["source_doc_id"] in c.held)
    else:
        over_docs = sum(
            1
            for r in c.records
            if (u := c.unit_by_id.get(r["metadata"]["gen"]["unit_id"])) is not None
            and hv.verdict(HM.chunk_of(u.row))[0] is not None
        )
    over_eval = sum(1 for r in c.records if RPC.eval_hit(r["text"], c.keys))
    return over_docs, over_eval


def _prompt_ids() -> list[dict[str, str]]:
    return [
        {"id": U.PROMPT_GEN_ID, "sha256": G.sha_hex(U.prompt_template(U.PROMPT_GEN_ID))},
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
    params_cls=RephraseParams,
    cache_ignore=CACHE_IGNORE,
    outdated=OUTDATED,
    meaning=MEASURES_MEANING,
    errors=ERRORS,
    pack=PK.pack,
    registry=_registry,
    pack_dir=PK.PACK_DIR,
    pack_output=("synthetic_text_jsonl", "pieces"),
    out_role="pieces",
    out_dir="documents",
    out_name="rephrase-pilot",
    units_name="rephrase-pilot-units",
    units_head=CK.UNITS_HEAD,
    check_prefix="rp",
    unit_label="단위",
    measure_names=CK.MEASURE_NAMES,
    params_for=params_for,
    engine_versions=engine_versions,
    prepare=_prepare,
    runtime_of=lambda env, engine: U.runtime_of(env, tool_version=TOOL_VERSION, engine=engine),
    fake_engine=lambda knobs, served: G.FakeEngine(knobs, served_model=served),
    ledger_lines=_ledger_lines,
    measures=_measures,
    held_overlap=_held_overlap,
    gen_skill_names=lambda u: U.gen_skill_names(u.stratum, u.style),
    judge_skill_names=lambda u: U.judge_skill_names(u.stratum),
    gen_tools=RQ.gen_tools,
    judge_tools=RQ.judge_tools,
    prompt_ids=_prompt_ids,
    post_out=CK.post_pieces,
    post_units=CK.post_units,
    validate=CK.validate,
    postcheck=CK.postcheck,
    skills_check=lambda out: CK.skills_findings(None, out),
    toolspec_main=toolspec.main,
    retry_label=lambda p: "c1_once+c2_once" if p.c2_retry else "c1_once",
    engine_factory=lambda: CK.ENGINE_FACTORY,
    compare_enabled=True,
    audit_enabled=True,
    audit_hooks=AUS.HOOKS,
    rejudge_enabled=True,
    audit_marker="rp",
    audit_task="rephrase",
    judge_cells=("judge", "probe"),
    judge_candidate_of=RJC.judge_candidate_of,
    held_units=True,  # 엔진 gc-10 보존 목록 줄 — 조항 단위 보존(held_granularity = item, D2-0498 ②). doc 이면 옛 문서 집합과 같은 판정
)


def run_generate(**kw: Any) -> dict[str, Any]:
    return GC.run_generate(GENTOOL, **kw)


def main(argv: list[str] | None = None) -> int:
    return GC.main(GENTOOL, argv)


if __name__ == "__main__":
    sys.exit(main())
