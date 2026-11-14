# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(F·M·C·G·U·CK), 명령 줄 도구의 사람용 줄
"""qagen 명령 줄 — spine 실행 규약 protocol 1(docs/tools/spine.md §5.4).

python -m pmodel_qagen generate --params <params.json> --out <output_dir> --run-dir <run_dir> [--precheck-only]
python -m pmodel_qagen postcheck <산출물 디렉터리> [--out <output_dir>]
python -m pmodel_qagen toolspec [--check|--write|--sync-copies]
"""

from __future__ import annotations

import asyncio
import json as _json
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
from . import factmeasure as FM
from . import fakeqa as FQ
from . import gencore as G
from . import packdata as PK
from . import qakit as K
from . import units as U
from ._vendor import manifest as M
from ._vendor import pmodel_verify as V
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import packflow as PF
from .errors import ERRORS
from .meaning import MEASURES_MEANING
from .params import CACHE_IGNORE, QagenParams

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
    ),
}


def params_for(p: QagenParams, command: str, engine: str) -> dict[str, Any]:
    full = p.model_dump(mode="json")
    d = {k: full[k] for k in USED[command] if full.get(k) is not None}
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


def engine_name(p: QagenParams) -> str:
    return p.engine


def engine_versions(engine: str, harness: str) -> dict[str, str]:
    import importlib.metadata as md  # noqa: PLC0415

    out = {
        "zstandard": F.zstandard.__version__,
        "gencore": G.GENCORE_VERSION,
        "factcheck": FC.CHECKER_VERSION,
        "qakit": K.QAKIT_VERSION,
    }
    tree = G.gencore_tree()
    if tree:  # 엔진 사본 지문 — 정본 판 이름(gencore)만으로는 같은 판의 다른 바이트를 못 가름(엔진 설계 §E7.3)
        out["gencore_tree"] = tree
    pk = PK.pack()
    out["pack"] = (
        f"{pk.id}@{pk.version}"  # 묶음 id@판 — 묶음 파일 자체는 소스 지문(source_digest)이 덮음
    )
    out["verify"] = V.VERIFY_VERSION  # 검증기 사본 판(왕복 일치 규칙 qa-roundtrip-1)
    for name in ["httpx"] if engine == "openai_http" else []:
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            out[name] = "?"
    return out


# ───────────────────────────── generate ─────────────────────────────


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
    p: QagenParams,
    env: U.RunEnv,
    endpoint_facts: dict[str, Any],
    inputs: list[dict[str, str]],
    counts: dict[str, Any],
    probes: list[dict[str, Any]],
    sample_unit: U.SlotUnit | None,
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
            "covered",
            "reuse",
        )
    }
    tool_descs: dict[str, str] = {}
    jt: dict[str, str] = {}
    if sample_unit is not None:
        for t in U.gen_tools(env, sample_unit):
            tool_descs[t.name] = t.schema_sha256()
        jt = {t.name: t.schema_sha256() for t in U.judge_tools(env, sample_unit, None)}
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
            **env.harness_identity(),
            "agent_max_model_calls": p.agent_max_model_calls,
            "judge_max_model_calls": p.judge_max_model_calls,
            **({"judge_max_tokens": p.judge_max_tokens} if p.judge_max_tokens is not None else {}),
            "self_check_tool": p.self_check_tool,
            "retry": "c1_once",
        },
        "skills": [s.descriptor() for _n, s in sorted(skills_used.items())],
        "judge_skills": [s.descriptor() for _n, s in sorted(jskills_used.items())],
        "tools": [{"name": n, "schema_sha256": h} for n, h in sorted(tool_descs.items())],
        "judge_tools": [{"name": n, "schema_sha256": h} for n, h in sorted(jt.items())],
        "prompt_ids": [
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
        ],
        "sampling": p.sampling[p.model.name].model_dump() if p.sampling else None,
        "checker_version": U.checker_version_of(env),
        "pack": {**PK.pack().identity(), "check_digest": PK.pack().check_digest},
        "plugins": {
            "request": env.resolved().request_descriptors(),
            "check": env.resolved().check_descriptors(),
        },
        "verifiers": env.resolved().verifier_descriptors(),
        "gencore": env.gencore_identity(),
        "cleanup_rule": G.CLEAN_RULE,
        "numnorm": FC.NUMNORM,
        "inputs": inputs,
        "setup_params_sha256": G.sha_hex(G.canonical(setup_params)),
        "counts": counts,
        "probes": probes,
    }


def _judge_model_measure(env: U.RunEnv, p: QagenParams) -> dict[str, Any]:
    """qagen.judge_model — 2차 판정(왕복·망침 표본 포함) 칸을 어느 모델이 맡았나. 같은 모델이 판정하면 paired = false 이고 이름·서빙 id 가 생성 모델과 같다(교차 판정 = true)."""
    assert p.model is not None
    ji = env.judge_identity()
    return {
        "paired": ji is not None,
        "name": ji["name"] if ji else p.model.name,
        "served_model": ji["served_model"] if ji else env.ledger.served_model,
    }


def _qs(vals: list[float]) -> dict[str, float | None]:
    return {**G.quantiles(vals), "n": len(vals)}  # type: ignore[dict-item]


def _run_generate(
    *, raw: dict[str, Any], out: Path, bundle: dict[str, Any], argv: list[str], t0: float
) -> dict[str, Any]:
    p = QagenParams.model_validate(raw)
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
    cov_inputs = [
        F.load_input(
            out,
            f"covered[{i}]",
            r.model_dump(),
            expect_type="training_jsonl",
            consumer_is_sample=True,
        )
        for i, r in enumerate(p.covered or [])
    ]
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
    base_parents = [("chunks", chunks)] + [
        (r, i) for r, i in (("registry", reg), ("blocklist", blk)) if i is not None
    ]
    base_parents += [("covered", c) for c in cov_inputs]
    if reuse is not None:
        base_parents.append(("reuse", reuse))
    parents_p = [{"role": r, "content_id": i.content_id} for r, i in base_parents]
    parents_u = [{"role": "chunks", "content_id": chunks.content_id}]
    body_p = F.resolved_body(
        role="items", command="generate", params=params, cache_ignore=CACHE_IGNORE
    )
    body_u = F.resolved_body(
        role="units", command="generate", params=params, cache_ignore=CACHE_IGNORE
    )
    versions = engine_versions(eng, p.harness)
    common = {
        "engine": eng,
        "engine_versions": versions,
        "contract_version": CONTRACT_VERSION,
        "source_digest": M.tree_digest([F.SRC_DIR, U.PACK_DIR], F.ROOT),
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
    name_p = str((bundle.get("outputs") or {}).get("items") or "qagen-pilot")
    name_u = str((bundle.get("outputs") or {}).get("units") or "qagen-pilot-units")
    hit_p = F.cached(out, key_p, name_p)
    hit_u = F.cached(out, key_u, name_u)
    if hit_p is not None and hit_u is not None:
        return {
            "items": hit_p.relative_to(out).as_posix(),
            "units": hit_u.relative_to(out).as_posix(),
            "cached": {"items": True, "units": True},
        }
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    rows = sorted(F.iter_shards(chunks.dir / "documents"), key=lambda r: r["id"])
    held = {u["doc_id"] for u in F.iter_shards(reg.dir / "units")} if reg is not None else set()
    keys: set[str] = set()
    if blk is not None:
        keys = {d["key"] for d in F.iter_shards(blk.dir / "derived")}
    all_chunks = [U.make_chunk(r, p.strata) for r in rows]
    U.attach_topics(all_chunks)  # 판 3.3 — 주제 이름 재료(머리글·문서 제목)
    taken = (
        U.take_spread(all_chunks, p.limit, lambda c: c.stratum)
        if p.limit is not None
        else all_chunks
    )
    terms = tuple(p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS)
    pool = K.build_doc_pool(
        [(c.doc_id, c.text, c.stratum) for c in all_chunks if c.stratum], boundary_terms=terms
    )
    covered, cov_stats = CK.read_covered(cov_inputs, {c.doc_id for c in taken})
    plans = _plan_slots(p, taken, held, covered, pool)
    units = [su for c in taken for su in plans[c.id].slots]
    n_all = len(rows)
    sample = (
        {"limit": p.limit, "units_in": n_all, "units_taken": len(taken)}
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
        else FQ.QagenFakeEngine(G.FakeKnobs.from_env(), served_model=endpoint.model)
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
    law_names = U.law_name_table(rows)
    ctx = U.check_ctx(p, K.build_bm25((c.id, c.text) for c in all_chunks), keys, law_names)
    env = U.RunEnv(p, ledger, U.neighbor_index(rows), law_names, ctx, endpoint.max_len)
    # 교차 판정(판 2.5) — 이 run 의 모델이 paired_models 의 열쇠이면 2차 판정·왕복·망침 표본 칸 전부를 판정 모델 끝점으로(자기 호출 장부·동시성). 생성·1차 재시도는 그대로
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
            else FQ.QagenFakeEngine(G.FakeKnobs.from_env(), served_model=jendpoint.model)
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
    rt = U.runtime_of(env, tool_version=TOOL_VERSION, engine=engine)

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
                units, lambda u: PF.run_pack_unit(rt, u), concurrency=endpoint.max_concurrency
            )
            U.dedup_pass(res, unit_by_id)
            probe = await PF.run_pack_probes(rt, unit_by_id, res)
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
    outcomes = sorted(done, key=lambda o: o.unit_id)

    # ── 문항 산출(채택분)
    items: list[dict[str, Any]] = []
    for o in outcomes:
        if o.status != "generated":
            continue
        items.extend(o.records)  # `qg.cpt_record`(record 플러그인)가 엔진 흐름 끝에서 지은 레코드
    items.sort(key=lambda r: r["id"])

    # ── 단위 장부(조각 층 + 문항 자리 층)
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
        slot_lines.append(line)
    chunk_lines: list[dict[str, Any]] = []
    for c in taken:
        pl = plans[c.id]
        base: dict[str, Any] = {"id": c.id, "kind": "unit", "unit_id": c.id, "attempts": []}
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
            st, stage = U.chunk_status([(o.status, o.stage) for o in souts])
            rs = sorted({o.reasons[0] for o in souts if o.status != "generated" and o.reasons})
            ln = {
                **base,
                "status": st,
                "stage": stage,
                "reasons": [] if st == "generated" else rs,
                "piece_ids": [x for o in souts for x in o.piece_ids],
                "slot_ids": [su.id for su in pl.slots],
            }
        if c.split:
            ln["split"] = c.split
        chunk_lines.append(ln)
    unit_lines = sorted([*chunk_lines, *slot_lines], key=lambda x: x["id"])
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
            "qagen",
            outcomes,
            calls,
            wall=wall,
            ledger_counts=all_counts,
            concurrency=endpoint.max_concurrency,
        )
    )
    m["qagen.judge_model"] = _judge_model_measure(env, p)
    m["qagen.pack"] = {**PK.pack().identity(), "check_digest": PK.pack().check_digest}
    m["qagen.pack"] = {**PK.pack().identity(), "check_digest": PK.pack().check_digest}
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
    m["qagen.reasons"]["c1"] = dict(sorted(m["qagen.reasons"]["c1"].items()))
    jc: Counter[str] = Counter(r["unit_id"] for r in calls if r["cell"] == "judge")
    jvals = [float(v) for v in jc.values()]
    m["qagen.judge_calls_per_unit"] = {**G.quantiles(jvals), "max": max(jvals) if jvals else None}
    m["qagen.judge_probe"] = (
        None if probe is None else {k: v for k, v in probe.items() if k != "items"}
    )
    first_prompt = [
        int((r["response"]["raw"].get("usage") or {}).get("prompt_tokens") or 0)
        for r in calls
        if r["cell"] == "gen" and r["turn"] == 0 and r["attempt"] == 0
    ]
    m["qagen.chunk_tokens"] = {
        **G.quantiles(first_prompt),
        "max": max(first_prompt) if first_prompt else None,
        "basis": "각 문항 자리 첫 생성 호출의 prompt_tokens(틀 토큰을 빼지 않음)",
    }
    m["qagen.models_used"] = len({r["request"]["model"] for r in calls})
    m["qagen.endpoint"] = facts
    chk: dict[str, dict[str, int]] = {}
    for o in outcomes:
        for a in o.attempts:
            for cid, st in a.get("c1", {}).items():
                if st != "skip":
                    c = chk.setdefault(cid, {"run": 0, "failed": 0})
                    c["run"] += 1
                    c["failed"] += st == "fail"
    m["qagen.checks"] = dict(sorted(chk.items()))
    ev_fail = sum(
        1
        for o in outcomes
        for a in o.attempts
        for f in a.get("c1_failed", [])
        if f["check"] == "qg.eval_match"
    )
    m["qagen.eval"] = {
        "match_dropped": ev_fail,
        "similar_flagged": None,
        "index": None if blk is None or p.eval_index is None else "present",
    }
    over_docs = sum(1 for r in items if r["meta"]["source_doc_id"] in held)
    over_eval = sum(1 for r in items if K.eval_hit(r["meta"]["qa"]["question"], keys))
    m["qagen.held_out_overlap"] = {"doc": over_docs, "eval_match": over_eval}
    m["qagen.held_out_overlap_total"] = over_docs + over_eval

    # 두 층 장부 — 문항 자리(보존식 in = 자리 수 = out + Σ dropped) · 조각
    drop: Counter[str] = Counter()
    for o in outcomes:
        if o.status == "check_failed" and o.stage == "c1":
            drop["c1_" + o.reasons[0].replace(".", "_")] += 1
        elif o.status == "check_failed":
            drop["c2"] += 1
        elif o.status == "gen_failed":
            drop["gen_failed"] += 1
    m["qagen.ledger"] = {
        "in": len(outcomes),
        "out": sum(1 for o in outcomes if o.status == "generated"),
        "dropped": dict(sorted(drop.items())),
    }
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
            (max(c.values()) / sum(c.values()) for c in tpl.values()), default=None
        ),
        "n": len(qs),
    }
    m["qagen.share_projection"] = _share_projection(p, items, cov_inputs, cov_stats)
    m.update(
        F.sample_measures(
            prefix="qagen",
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
    m["qagen.calls"] = {**m["qagen.calls"], "sent": all_counts.get("sent", 0)}

    counts = {
        st: sum(1 for ln in chunk_lines if ln["status"] == st)
        for st in ("generated", "check_failed", "gen_failed", "skipped")
    }
    skills_used = {n: env.skill(n) for u in units for n in U.gen_skill_names(u.stratum, u.form)}
    jskills_used = {n: env.skill(n) for u in units for n in U.judge_skill_names(u.stratum, u.form)}
    inputs_doc = [{"role": "chunks", "content_id": chunks.content_id}] + [
        {"role": r, "content_id": i.content_id}
        for r, i in (("registry", reg), ("blocklist", blk))
        if i is not None
    ]
    inputs_doc += [{"role": "covered", "content_id": c.content_id} for c in cov_inputs]
    if reuse is not None:
        inputs_doc.append({"role": "reuse", "content_id": reuse.content_id})
    units_doc = _units_json(
        p,
        env,
        facts,
        inputs_doc,
        counts,
        (probe or {}).get("items", []),
        units[0] if units else None,
        skills_used,
        jskills_used,
        judge_facts_box or None,
    )

    if replay is not None:  # 재생 run 표지 — 어느 기준 장부를 재생했나(엔진 설계 §E2.5)
        units_doc["replayed_from"] = replay.replayed_from

    def write_items(d: Path) -> None:
        F.write_sharded(d / "records", items)

    def write_units(d: Path) -> None:
        F.write_json(d / "units.json", units_doc)
        F.write_sharded(d / "units", unit_lines, 5000)
        F.write_sharded(d / "calls", calls, 400)

    rights_p = F.rights_min([chunks.manifest])
    specs = [
        {
            "role": "items",
            "type": PK.pack().decl["output"]["type"],
            "name": name_p,
            "body": body_p,
            "parents": parents_p,
            "rights": rights_p,
            "write": write_items,
            "key": key_p,
            "measures": m,
            "postcheck": lambda d, sib: CK.post_items(d, out, p, sib),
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
        "items": done_paths["items"].relative_to(out).as_posix(),
        "units": done_paths["units"].relative_to(out).as_posix(),
        "cached": {"items": False, "units": False},
    }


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

    return REGISTRY.resolve(PK.pack()).of("units")[0].fn(*a)


def run_generate(**kw: Any) -> dict[str, Any]:
    return _run_generate(**kw)


def _dev_postcheck(args: list[str]) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog="pmodel_qagen postcheck")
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
        commands={"generate": run_generate},
        precheck=CK.precheck,
        errors=ERRORS,
        dev={"postcheck": _dev_postcheck, "toolspec": toolspec.main},
    )


if __name__ == "__main__":
    sys.exit(main())
