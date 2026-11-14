# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·M·C·G·U·CK), 명령 줄 도구의 사람용 줄
"""rephrase 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_rephrase {generate|compare} --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_rephrase postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_rephrase toolspec [--check|--write|--sync-copies]
"""

from __future__ import annotations

import asyncio
import os
import shutil
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, toolspec
from . import _frame as F
from . import checks as CK
from . import factcheck as FC
from . import gencore as G
from . import rpcheck as RC
from . import sentcheck as SCK
from . import units as U
from ._vendor import manifest as M
from .diversity import DEFAULT_FLOOR, DEFAULT_JACCARD_MAX
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, RephraseParams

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
    ),
    "compare": ("arms", "audits", "training_licenses", "log_level", "num_workers"),
}


def params_for(p: RephraseParams, command: str, engine: str) -> dict[str, Any]:
    full = p.model_dump(mode="json")
    d = {k: full[k] for k in USED[command] if full.get(k) is not None}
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
    # 판 2.5 의 새 모델 항목 칸(request_fields·reasoning_channel)은 값이 없으면 지워 옛 params_hash(= 파생 열쇠)를 그대로 둠
    for ent in [d.get("model"), *(d.get("paired_model_specs") or {}).values()]:
        for k in ("request_fields", "reasoning_channel"):
            if isinstance(ent, dict) and ent.get(k) is None:
                ent.pop(k, None)
    for ent in (d.get("paired_model_specs") or {}).values():
        for k in ("name", "use"):
            if ent.get(k) is None:
                ent.pop(k, None)
    if command == "generate":
        d["engine"] = engine
    return d


def engine_name(p: RephraseParams) -> str:
    return p.engine


def engine_versions(engine: str, harness: str) -> dict[str, str]:
    import importlib.metadata as md  # noqa: PLC0415

    out = {
        "zstandard": F.zstandard.__version__,
        "gencore": G.GENCORE_VERSION,
        "factcheck": FC.CHECKER_VERSION,
        "sentcheck": SCK.SENTCHECK_VERSION,
        "rpcheck": RC.RPCHECK_VERSION,
    }
    tree = G.gencore_tree()
    if tree:  # 엔진 사본 지문 — 정본 판 이름(gencore)만으로는 같은 판의 다른 바이트를 못 가름(엔진 설계 §E7.3)
        out["gencore_tree"] = tree
    pk = ["httpx"] if engine == "openai_http" else []
    for name in pk:
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            out[name] = "?"
    return out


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


# ───────────────────────────── generate ─────────────────────────────


def _judge_model_measure(env: U.RunEnv, p: RephraseParams) -> dict[str, Any]:
    """rephrase.judge_model — 2차 판정(왕복·망침 표본 포함) 칸을 어느 모델이 맡았나. 같은 모델이 판정하면 paired = false 이고 이름·서빙 id 가 생성 모델과 같다(교차 판정 = true)."""
    assert p.model is not None
    ji = env.judge_identity()
    return {
        "paired": ji is not None,
        "name": ji["name"] if ji else p.model.name,
        "served_model": ji["served_model"] if ji else env.ledger.served_model,
    }


def _units_from(
    p: RephraseParams, rows: list[dict[str, Any]], held_docs: set[str]
) -> tuple[list[U.Unit], list[G.UnitOutcome]]:
    rows = sorted(rows, key=lambda r: r["id"])
    if p.limit is not None:
        rows = U.take_spread(rows, p.limit, lambda r: U.stratum_of(r, p.strata))
    units: list[U.Unit] = []
    skipped: list[G.UnitOutcome] = []
    for r in rows:
        c = r["metadata"]["chunk"]
        why = None
        om = r["metadata"].get("origin_method")
        if om not in (None, "human"):
            why = "generated_input"
        elif c["short"] or len(r["text"].strip()) < p.min_chars:
            why = "short"
        elif c["doc_id"] in held_docs:
            why = "held_out"
        stratum = U.stratum_of(r, p.strata)
        if why is None and stratum is None:
            why = "out_of_scope"
        if why is None and FC.table_share(r["text"]) > U.TABLE_HEAVY_SHARE:
            why = "table_heavy"
        if why:
            o = G.UnitOutcome(r["id"], "skipped", reasons=[why])
            o.extra = {"split": (c.get("pilot") or {}).get("split")}
            skipped.append(o)
            continue
        assert stratum is not None
        style, aud = U.assign(
            r["id"],
            p.seed,
            legal=stratum in U.LEGAL_STRATA,
            styles=U.styles_for(p, stratum),
            audiences=p.audiences,
        )
        units.append(
            U.Unit(
                r["id"],
                r["text"],
                r["source"],
                stratum,
                c["doc_id"],
                c["n"],
                c["sha256"],
                (c.get("pilot") or {}).get("split"),
                style,
                aud,
                r,
            )
        )
    return units, skipped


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


def _novel_bigram_share(src: str, out: str) -> float:
    a = {src[i : i + 2] for i in range(len(src) - 1)}
    b = [out[i : i + 2] for i in range(len(out) - 1)]
    return 0.0 if not b else sum(1 for x in b if x not in a) / len(b)


async def _endpoint_probes(
    env: U.RunEnv, engine: G.Engine, harness: str, *, role: str = "gen"
) -> dict[str, Any]:
    """생성 공통 §G15.4 의 호출형 0번 검사 — 고정 요청 셋(생각 끄기·도구 호출·구조 출력). 같은 호출 장부를 지나 기록·캐시된다(cell = probe, unit_id = null).
    role = judge 면 교차 판정 모델(판 2.5)의 끝점·장부·요청 몸통으로 같은 검사를 함. 추론을 따로 칸에 내는 모델(gpt-oss)은 생각을 끌 수 없어 `think_off` 가 null(해당 없음)이고
    그 칸이 차 있어도 거절하지 않는다(본문에 생각이 섞였는지는 C1 think_leak 이 봄) — 추론 몫 때문에 답 토큰 상한을 넉넉히 잡는다."""
    ledger = env.ledger if role == "gen" else env.jledger
    ex = env.extra_body if role == "gen" else env.judge_extra_body
    sep = env.separate_channel if role == "gen" else env.judge_separate_channel
    ctx = G.CallCtx(None, None, 0, "probe", "")
    base = {
        "model": ledger.served_model,
        "tool_choice": None,
        "response_format": None,
        "sampling": dict(G.JUDGE_SAMPLING, max_tokens=1024 if sep else 64),
        "extra_body": ex,
    }
    msgs = [
        {"role": "system", "content": "짧게 답하십시오."},
        {"role": "user", "content": "1 더하기 1 은 얼마입니까? 숫자만 답하십시오."},
    ]
    r0 = await ledger.call({**base, "messages": msgs, "tools": None}, ctx, 0)
    m0 = r0.raw["choices"][0]["message"]
    u0 = r0.raw.get("usage") or {}
    think_off: bool | None
    if sep:
        think_off = None if not G.think_leak([r0.raw], "", separate_channel=True) else False
    else:
        think_off = (
            not (m0.get("reasoning_content") or m0.get("reasoning"))
            and int(u0.get("completion_tokens") or 0) <= 64
        )
    ping = {
        "type": "function",
        "function": {
            "name": "ping",
            "description": "연결 확인",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    }
    r1 = await ledger.call(
        {
            **base,
            "messages": [{"role": "user", "content": "ping 도구를 부르십시오."}],
            "tools": [ping],
            "tool_choice": "required",
        },
        ctx,
        1,
    )
    tool_calls = bool(r1.raw["choices"][0]["message"].get("tool_calls"))
    rf = {
        "type": "json_schema",
        "json_schema": {
            "name": "Answer",
            "schema": {
                "type": "object",
                "properties": {"answer": {"type": "string"}},
                "required": ["answer"],
                "additionalProperties": False,
            },
            "strict": True,
        },
    }
    r2 = await ledger.call(
        {
            **base,
            "messages": [
                {"role": "user", "content": "answer 칸에 ok 를 담아 JSON 으로 답하십시오."}
            ],
            "tools": None,
            "response_format": rf,
        },
        ctx,
        2,
    )
    import json as _json  # noqa: PLC0415

    try:
        _json.loads(r2.raw["choices"][0]["message"].get("content") or "")
        schema_ok = True
    except ValueError:
        schema_ok = False
    models = await engine.get_json("models")
    ids = models.get("data") or [{}]
    facts: dict[str, Any] = {
        "served_model": ids[0].get("id"),
        "max_model_len": ids[0].get("max_model_len"),
        "models_sha256": engine.models_fingerprint(models),
        "json_schema": schema_ok,
        "tool_calls": tool_calls,
        "think_off": think_off,
        "fixed_prompt_tokens": int(u0.get("prompt_tokens") or 0),
    }
    if sep:
        facts["reasoning_channel"] = "separate"
    if think_off is False:
        raise G.GenError(
            "thinking_not_off",
            (
                "추론을 따로 칸에 내는 모델로 선언됐는데 본문에 <think> 꼴 표지가 섞여 나옵니다"
                if sep
                else "생각 끄기 요청에도 끝점이 추론 글을 돌려줍니다"
            ),
            "endpoint.think_off",
        )
    if harness == "agent" and not tool_calls:
        raise G.GenError(
            "endpoint_no_tool_calls", "끝점이 도구 호출을 돌려주지 않습니다", "endpoint.tool_calls"
        )
    return facts


def _units_json(
    p: RephraseParams,
    env: U.RunEnv,
    endpoint_facts: dict[str, Any],
    inputs: list[dict[str, str]],
    counts: dict[str, Any],
    probes: list[dict[str, Any]],
    sample_unit: U.Unit | None,
    skills_used: dict[str, G.Skill],
    jskills_used: dict[str, G.Skill],
    judge_facts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    assert p.model is not None
    allowed = p.model.license in p.training_licenses
    setup_params = {
        k: v
        for k, v in params_for(p, "generate", "x").items()
        if k
        not in (
            "model",
            "sampling",
            "engine",
            "limit",
            "log_level",
            "num_workers",
            "chunks",
            "registry",
            "blocklist",
            "eval_index",
            "reuse",
        )
    }
    tool_descs: dict[str, str] = {}
    if sample_unit is not None:
        for t in U.gen_tools(env, sample_unit):
            tool_descs[t.name] = t.schema_sha256()
    jt = (
        {t.name: t.schema_sha256() for t in U.judge_tools(env, sample_unit, None)}
        if sample_unit is not None
        else {}
    )
    return {
        "tool": TOOL,
        "contract_version": CONTRACT_VERSION,
        "scope": p.scope,
        "use": "pilot_only" if p.scope == "pilot" else "train",
        "purpose": p.purpose,
        "model": {
            "name": p.model.name,
            "family": p.model.family,
            "repo": p.model.repo,
            "revision": p.model.revision,
            "served_model": env.ledger.served_model,
            "license": p.model.license,
            "license_allowed": allowed,
        },
        "endpoint": endpoint_facts,
        **(
            {"judge_model": {**env.judge_identity(), "endpoint": judge_facts}} if env.paired else {}
        ),
        "harness": {
            "kind": p.harness,
            "version": U.harness_version(p.harness),
            "agent_max_model_calls": p.agent_max_model_calls,
            "judge_max_model_calls": p.judge_max_model_calls,
            **({"judge_max_tokens": p.judge_max_tokens} if p.judge_max_tokens is not None else {}),
            "self_check_tool": p.self_check_tool,
            "retry": "c1_once+c2_once" if p.c2_retry else "c1_once",
        },
        "skills": [s.descriptor() for _n, s in sorted(skills_used.items())],
        "judge_skills": [s.descriptor() for _n, s in sorted(jskills_used.items())],
        "tools": [{"name": n, "schema_sha256": h} for n, h in sorted(tool_descs.items())],
        "judge_tools": [{"name": n, "schema_sha256": h} for n, h in sorted(jt.items())],
        "prompt_ids": [
            {"id": U.PROMPT_GEN_ID, "sha256": G.sha_hex(U.prompt_template(U.PROMPT_GEN_ID))},
            {"id": U.PROMPT_JUDGE_ID, "sha256": G.sha_hex(U.prompt_template(U.PROMPT_JUDGE_ID))},
        ],
        "sampling": p.sampling[p.model.name].model_dump() if p.sampling else None,
        "checker_version": FC.checks_digest() + "+" + RC.checks_digest_part()[:8],
        "cleanup_rule": G.CLEAN_RULE,
        "numnorm": FC.NUMNORM,
        "inputs": inputs,
        "setup_params_sha256": G.sha_hex(G.canonical(setup_params)),
        "counts": counts,
        "probes": probes,
    }


def _run_generate(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = RephraseParams.model_validate(raw)
    assert p.model is not None and p.chunks is not None
    eng = engine_name(p)
    params = params_for(p, "generate", eng)
    s = p.limit is not None
    chunks = F.load_input(
        out, "chunks", p.chunks.model_dump(), expect_type="source_chunks", consumer_is_sample=s
    )
    reg = (
        F.load_input(
            out,
            "registry",
            p.registry.model_dump(),
            expect_type="id_registry",
            consumer_is_sample=s,
        )
        if p.registry
        else None
    )
    blk = (
        F.load_input(
            out,
            "blocklist",
            p.blocklist.model_dump(),
            expect_type="blocklist",
            consumer_is_sample=s,
        )
        if p.blocklist
        else None
    )
    reuse = (
        F.load_input(
            out,
            "reuse",
            p.reuse.model_dump(),
            expect_type="generation_units",
            consumer_is_sample=True,
        )
        if p.reuse
        else None
    )
    parents_p = [("chunks", chunks)] + [
        (r, i)
        for r, i in (("registry", reg), ("blocklist", blk), ("reuse", reuse))
        if i is not None
    ]
    parents_p = [{"role": r, "content_id": i.content_id} for r, i in parents_p]
    parents_u = [{"role": "chunks", "content_id": chunks.content_id}]
    body_p = F.resolved_body(
        role="pieces", command="generate", params=params, cache_ignore=CACHE_IGNORE
    )
    body_u = F.resolved_body(
        role="units", command="generate", params=params, cache_ignore=CACHE_IGNORE
    )
    versions = engine_versions(eng, p.harness)
    common = {
        "engine": eng,
        "engine_versions": versions,
        "contract_version": CONTRACT_VERSION,
        "source_digest": M.tree_digest([F.SRC_DIR, U.SKILLS_DIR], F.ROOT),
        "seed": p.seed,
    }

    def key_of(body: dict[str, Any], parents: list[dict[str, str]]) -> str:
        return M.derivation_key(
            parents=parents,
            params_hash=M.params_hash(body["params"]),
            resolved_config_sha256=M.resolved_config_sha256(body=body),
            tool=TOOL,
            tool_version=TOOL_VERSION,
            image_digest=None,
            tokenizer_line=None,
            chat_line=None,
            **common,
        )

    key_p, key_u = key_of(body_p, parents_p), key_of(body_u, parents_u)
    name_p = str((bundle.get("outputs") or {}).get("pieces") or "rephrase-pilot")
    name_u = str((bundle.get("outputs") or {}).get("units") or "rephrase-pilot-units")
    hit_p = F.cached(out, key_p, name_p)
    hit_u = F.cached(out, key_u, name_u)
    if hit_p is not None and hit_u is not None:
        return {
            "pieces": hit_p.relative_to(out).as_posix(),
            "units": hit_u.relative_to(out).as_posix(),
            "cached": {"pieces": True, "units": True},
        }
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    rows = list(F.iter_shards(chunks.dir / "documents"))
    held = {u["doc_id"] for u in F.iter_shards(reg.dir / "units")} if reg is not None else set()
    keys: set[str] = set()
    if blk is not None:
        keys = {d["key"] for d in F.iter_shards(blk.dir / "derived")}
    units, skipped = _units_from(p, rows, held)
    n_all = len(rows)
    sample = (
        {"limit": p.limit, "units_in": n_all, "units_taken": len(units) + len(skipped)}
        if p.limit is not None
        else None
    )
    reuse_calls = CK.read_calls(reuse.dir) if reuse is not None else {}
    replay = None
    if (
        eng == "replay"
    ):  # 장부 재생(엔진 설계 §E2.5) — 끝점 사실은 기준 장부 units.json 에서 읽고 env·네트워크는 쓰지 않음
        assert reuse is not None  # precheck replay.reuse_present 가 보장
        replay = G.replay_setup(
            reuse.dir,
            want_judge=G.paired_choice(p.model.name, p.paired_models, p.paired_model_specs)
            is not None,
            replayed_from=reuse.content_id,
        )
    endpoint = (
        replay.endpoint
        if replay is not None
        else G.endpoint_from_env()
        if eng == "openai_http"
        else G.EndpointInfo("fake://", "FAKE_KEY", "fake-model", 32768, 4)
    )
    engine = (
        replay.engine
        if replay is not None
        else G.FakeEngine(G.FakeKnobs.from_env(), served_model=endpoint.model)
        if eng == "fake"
        else G.HttpEngine(endpoint, http_retries=p.http_retries)
    )
    partial = out / "_partial" / key_u.split(":", 1)[-1] / "calls"
    ledger = G.CallLedger(
        engine,
        tool=TOOL,
        base_seed=p.seed,
        served_model=endpoint.model,
        model_name=p.model.name,
        partial_dir=partial,
        reuse_calls=reuse_calls,
        abort_after=p.abort_after_consecutive_failures,
    )
    env = U.RunEnv(
        p, ledger, U.neighbor_index(rows), U.law_name_table(rows), keys, endpoint.max_len
    )
    # 교차 판정(판 2.5) — 이 run 의 모델이 paired_models 의 열쇠이면 2차 판정·망침 표본 칸 전부를 판정 모델 끝점으로(자기 호출 장부·동시성). 생성·1차 재시도는 그대로
    pc = G.paired_choice(p.model.name, p.paired_models, p.paired_model_specs)
    jengine: G.Engine | None = None
    if pc is not None:
        jname, jspec = pc
        jendpoint = (
            replay.judge_endpoint
            if replay is not None
            else G.endpoint_from_env(var=G.PAIRED_ENDPOINT_ENV)
            if eng == "openai_http"
            else G.EndpointInfo("fake://", "FAKE_KEY", f"fake-judge-{jname}", 32768, 4)
        )
        jengine = (
            replay.judge_engine
            if replay is not None
            else G.FakeEngine(G.FakeKnobs.from_env(), served_model=jendpoint.model)
            if eng == "fake"
            else G.HttpEngine(jendpoint, http_retries=p.http_retries)
        )
        env.judge_ledger = G.CallLedger(
            jengine,
            tool=TOOL,
            base_seed=p.seed,
            served_model=jendpoint.model,
            model_name=jname,
            partial_dir=partial,
            reuse_calls=reuse_calls,
            abort_after=p.abort_after_consecutive_failures,
        )
        env.judge_spec, env.judge_name = jspec, jname
    judge_facts_box: dict[str, Any] = {}
    unit_by_id = {u.id: u for u in units}

    async def probe_one(role: str, eng_: G.Engine, ep: G.EndpointInfo, item: str) -> dict[str, Any]:
        try:
            facts = await _endpoint_probes(env, eng_, p.harness, role=role)
        except G.TransportFailure as e:
            raise G.GenError(
                "endpoint_unavailable",
                f"끝점 0번 검사 호출이 실패했습니다({e.kind}) — 서버가 떠 있는지 확인한 뒤 같은 명령",
                "endpoint.reachable",
            ) from e
        facts["max_model_len"] = (
            facts.get("max_model_len") if facts.get("max_model_len") is not None else ep.max_len
        )
        if eng == "openai_http" and (
            facts["served_model"] != ep.model or facts["max_model_len"] != ep.max_len
        ):
            raise G.GenError(
                "endpoint_model_mismatch",
                f"{'판정 모델 ' if role == 'judge' else ''}끝점이 서빙하는 모델 {facts['served_model']!r}·{facts['max_model_len']} 이 끝점 표 {ep.model!r}·{ep.max_len} 와 다릅니다",
                item,
            )
        return facts

    async def main() -> tuple[list[G.UnitOutcome], dict[str, Any] | None, dict[str, Any]]:
        try:
            facts = await probe_one("gen", engine, endpoint, "endpoint.model_matches")
            if jengine is not None:
                judge_facts_box.update(
                    await probe_one("judge", jengine, jendpoint, "endpoint.paired_model_matches")
                )
            res = await G.run_units(
                units, lambda u: U.process_unit(env, u), concurrency=endpoint.max_concurrency
            )
            probe = await U.run_probes(env, unit_by_id, res)
        finally:
            await engine.close()
            if jengine is not None:
                await jengine.close()
        return res, probe, facts

    t_run = time.monotonic()
    try:
        done, probe, facts = asyncio.run(main())
    except G.AuthFailure as e:
        raise F.Fail(
            "endpoint_auth_failed", f"끝점이 인증을 거부했습니다: {e}", "endpoint.key_present"
        ) from e
    except G.GenError as e:
        raise F.Fail(e.error, e.message, e.item) from e
    wall = time.monotonic() - t_run
    outcomes = sorted([*done, *skipped], key=lambda o: o.unit_id)

    # ── 조각 산출(채택분)
    pieces: list[dict[str, Any]] = []
    div: dict[str, list[float]] = {}
    for o in outcomes:
        if o.status != "generated":
            continue
        u = unit_by_id[o.unit_id]
        share = _novel_bigram_share(u.text, o.text or "")
        div.setdefault(u.style, []).append(share)
        pid = f"{u.id}~r00"
        o.piece_ids = [pid]
        flags = ["diversity_high"] if share > 0.80 else []
        pieces.append(
            U.spec_of(env).record_builder(
                env,
                u,
                o,
                served_model=endpoint.model,
                engine=engine,
                flags=flags,
                tool_version=TOOL_VERSION,
            )
        )
    pieces.sort(key=lambda r: r["id"])

    # ── 단위 장부
    unit_lines = []
    for o in outcomes:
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
        unit_lines.append(line)
    all_records = [*ledger.records, *(env.judge_ledger.records if env.paired else [])]
    all_counts = Counter(ledger.counts)
    if env.paired:
        all_counts.update(env.judge_ledger.counts)
    calls = sorted(
        all_records,
        key=lambda r: (
            str(r["unit_id"] or ""),
            r["attempt"],
            G.CELLS.index(r["cell"]),
            r["turn"],
            r["call_key"],
        ),
    )

    # ── measures
    m: dict[str, Any] = dict.fromkeys(CK.MEASURE_NAMES)
    m.update(
        G.gen_measures(
            "rephrase",
            outcomes,
            calls,
            wall=wall,
            ledger_counts=all_counts,
            concurrency=endpoint.max_concurrency,
        )
    )
    m["rephrase.judge_model"] = _judge_model_measure(env, p)
    m["rephrase.judge_probe"] = (
        None if probe is None else {k: v for k, v in probe.items() if k != "items"}
    )
    m["rephrase.diversity"] = _diversity_measure(outcomes, div, {u.id: u.style for u in units})
    m["rephrase.effective_accept_rate"] = _effective_measure(
        outcomes,
        ("off" if "rp.diversity" not in env.enabled_checks() else p.diversity_mode),
    )
    m["rephrase.nbest"] = _nbest_measure(outcomes, calls, p.n_candidates)
    first_prompt = [
        int((r["response"]["raw"].get("usage") or {}).get("prompt_tokens") or 0)
        for r in calls
        if r["cell"] == "gen" and r["turn"] == 0 and r["attempt"] == 0
    ]
    m["rephrase.chunk_tokens"] = {
        **G.quantiles(first_prompt),
        "max": max(first_prompt) if first_prompt else None,
        "basis": "각 단위 첫 생성 호출의 prompt_tokens(틀 토큰을 빼지 않음)",
    }
    m["rephrase.models_used"] = len({r["request"]["model"] for r in calls})
    m["rephrase.endpoint"] = facts
    m["rephrase.rule_variant_c2_fail"] = (
        None  # 규칙 변종 없음(이 판은 quoted_explain 만) — 재지 않음
    )
    chk: dict[str, dict[str, int]] = {}
    for o in outcomes:
        for a in o.attempts:
            for cid, st in a.get("c1", {}).items():
                if st != "skip":
                    c = chk.setdefault(cid, {"run": 0, "failed": 0})
                    c["run"] += 1
                    c["failed"] += st == "fail"
    m["rephrase.checks"] = dict(sorted(chk.items()))
    m["rephrase.c2_retry"] = _c2_retry_measure(outcomes) if p.c2_retry else None
    m["rephrase.fluency"] = _fluency_measure(outcomes)
    ev_fail = sum(
        1
        for o in outcomes
        for a in o.attempts
        for f in a.get("c1_failed", [])
        if f["check"] == "rp.eval_match"
    )
    m["rephrase.eval"] = {
        "match_dropped": ev_fail,
        "similar_flagged": None,
        "index": None if blk is None or p.eval_index is None else "present",
    }
    over_docs = sum(1 for r in pieces if r["metadata"]["gen"]["source_doc_id"] in held)
    over_eval = sum(1 for r in pieces if U.eval_hit(r["text"], keys))
    m["rephrase.held_out_overlap"] = {"doc": over_docs, "eval_match": over_eval}
    m["rephrase.held_out_overlap_total"] = over_docs + over_eval
    drop: Counter[str] = Counter()
    for o in outcomes:
        if o.status == "check_failed" and o.stage == "c1":
            drop["c1_" + o.reasons[0].replace(".", "_")] += 1
        elif o.status == "check_failed":
            drop["c2"] += 1
        elif o.status == "gen_failed":
            drop["gen_failed"] += 1
        elif o.status == "skipped":
            drop["skipped_" + o.reasons[0]] += 1
    m["rephrase.ledger"] = {
        "in": len(outcomes),
        "out": sum(1 for o in outcomes if o.status == "generated"),
        "dropped": dict(sorted(drop.items())),
    }
    m.update(
        F.sample_measures(
            prefix="rephrase",
            sample=sample,
            inputs=[chunks],
            by="조각",
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    m["rephrase.calls"] = {**m["rephrase.calls"], "sent": all_counts.get("sent", 0)}

    counts = {
        st: sum(1 for o in outcomes if o.status == st)
        for st in ("generated", "check_failed", "gen_failed", "skipped")
    }
    skills_used = {
        n: env.skill(n) for u in units for n in U.spec_of(env).gen_skills(u.stratum, u.style)
    }
    jskills_used = {n: env.skill(n) for u in units for n in U.spec_of(env).judge_skills(u.stratum)}
    units_doc = _units_json(
        p,
        env,
        facts,
        [{"role": "chunks", "content_id": chunks.content_id}]
        + [
            {"role": r, "content_id": i.content_id}
            for r, i in (("registry", reg), ("blocklist", blk), ("reuse", reuse))
            if i is not None
        ],
        counts,
        (probe or {}).get("items", []),
        units[0] if units else None,
        skills_used,
        jskills_used,
        judge_facts_box or None,
    )

    if replay is not None:  # 재생 run 표지 — 어느 기준 장부를 재생했나(엔진 설계 §E2.5)
        units_doc["replayed_from"] = replay.replayed_from

    def write_pieces(d: Path) -> None:
        F.write_sharded(d / "documents", pieces)

    def write_units(d: Path) -> None:
        F.write_json(d / "units.json", units_doc)
        F.write_sharded(d / "units", unit_lines, 5000)
        F.write_sharded(d / "calls", calls, 400)

    rights_p = F.rights_min([chunks.manifest])
    specs = [
        {
            "role": "pieces",
            "type": U.spec_of(env).output_type,
            "name": name_p,
            "body": body_p,
            "parents": parents_p,
            "rights": rights_p,
            "write": write_pieces,
            "key": key_p,
            "measures": m,
            "postcheck": lambda d, sib: CK.post_pieces(d, out, p, sib),
        },
        {
            "role": "units",
            "type": "generation_units",
            "name": name_u,
            "body": body_u,
            "parents": parents_u,
            "rights": rights_p,
            "write": write_units,
            "key": key_u,
            "measures": m,
            "postcheck": lambda d, sib: CK.post_units(d, out, p, sib),
        },
    ]
    done_paths = G.commit_outcomes(
        out,
        specs,
        ledger_tool=TOOL,
        tool_version=TOOL_VERSION,
        contract_version=CONTRACT_VERSION,
        engine={"name": engine.name, "versions": versions},
        argv=argv,
        bundle=bundle,
        command="generate",
        ignored={k: raw[k] for k in CACHE_IGNORE if k in raw},
        meaning=MEASURES_MEANING,
    )
    for k in (key_u.split(":", 1)[-1],):
        shutil.rmtree(out / "_partial" / k, ignore_errors=True)
    return {
        "pieces": done_paths["pieces"].relative_to(out).as_posix(),
        "units": done_paths["units"].relative_to(out).as_posix(),
        "cached": {"pieces": False, "units": False},
    }


def run_generate(**kw: Any) -> dict[str, Any]:
    return _run_generate(**kw)


def run_compare(**kw: Any) -> dict[str, Any]:
    from . import compare as CP  # noqa: PLC0415

    return CP.run_compare(**kw)


def _dev_postcheck(args: list[str]) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="pmodel_rephrase postcheck")
    ap.add_argument("artifact")
    ap.add_argument("--out")
    a = ap.parse_args(args)
    found = CK.postcheck(Path(a.artifact), out=Path(a.out) if a.out else None)
    for x in found:
        print(f"FAIL {x.item}: {x.message}")
    print("postcheck 통과" if not found else f"postcheck 실패 {len(found)}건")
    return 0 if not found else 1


def main(argv: list[str] | None = None) -> int:
    for k in (
        "LANGSMITH_TRACING",
        "LANGCHAIN_TRACING_V2",
        "LANGSMITH_API_KEY",
        "LANGCHAIN_API_KEY",
    ):
        os.environ.pop(k, None)  # 추적 끔 — 끝점 밖으로 아무것도 보내지 않음(생성 공통 §G4.3)
    return F.run_protocol(
        argv,
        commands={"generate": run_generate, "compare": run_compare},
        precheck=CK.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
