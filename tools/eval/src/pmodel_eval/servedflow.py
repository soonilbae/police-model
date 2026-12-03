# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, C901, PLR0912, PLR0915 — 모듈 한두 글자 별칭(G·S·M·A·SV·SUB·FR), 시작 전 검사·실행·종료 검사를 한 함수씩(절차를 한눈에)
"""evaluate 의 끝점 채점 갈래(engine = openai_http — docs/tools/eval.md §44, render `render-7c`).

우리 서버가 서빙하는 등록부 모델을 채팅 API 로 채점한다(체크포인트 입력 없음 — 파라미터 model = 등록부 항목 + name·use, spine 이 끝점 env 를 줌).
다른 엔진(hf·vllm)의 경로·산출 바이트는 건드리지 않는다 — checks.precheck·cli.run_evaluate·checks.postcheck 가 engine 으로 이 모듈에 넘김.

- 시작 전 검사(§44.5): inputs.served_no_model · params.served · endpoint.declared·key·local_only·models(served.py — respgen 과 같은 바이트의 사본) +
  지금과 같은 suite·forms·qc 검사(경계·표본·철회·권리).
- 렌더 render-7c(§44.3): 사용자 턴 = render-7 이 채팅 틀에 넣는 messages(genscore.messages — 같은 함수) 그대로 · 틀 렌더는 서버가 그 모델의 틀로.
  요청 = {model, messages, temperature 0, max_tokens GEN_MAX_V1, seed, n 1, chat_template_kwargs, **request_fields}.
- 재개: 묶음(genflow.CHUNK_V1 문항)마다 `<output>/_partial/<key>/served/srv_{k:06d}.jsonl` 에 원자적으로 쓰고, 다시 돌리면 다 쓴 묶음은 보내지 않음.
- 산출(§44.4): 결과 줄 chat_line null · prompt = 사용자 턴 글 · prompt_hash = 요청 messages 정렬 JSON 의 sha256 · scoring_details.think_leak ·
  bundle model_content_id null · render{id render-7c, chat_template_sha256 null, …} · served{…}(url·키·호스트 없음) · measure eval.served.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks, knobs
from . import genflow as GF
from . import genscore as G
from . import scoring as S
from . import served as SV
from ._vendor import access as A
from ._vendor import manifest as M
from .params import EvalParams, ServedModel
from .runtime import (
    Fail,
    input_root,
    read_input,
    revoked_problems,
    rights_of,
    sample_problem,
)

RENDER_SERVED = "render-7c"
SERVED_MEASURE = "eval.served"
PARTIAL_STAGE = "served"
#: 끝점 채점이 받지 않는 입력(체크포인트·few-shot — §44.2)
NO_INPUTS = ("model_native", "model_base", "adapter", "adapter_check", "shots")
SERVED_BUNDLE_KEYS = (
    "name",
    "repo",
    "revision",
    "revision_verified",
    "endpoint_model",
    "max_len",
    "engine_version",
)
SERVED_MEASURE_KEYS = (
    "endpoint_model",
    "calls",
    "resent",
    "think_leak",
    "truncated_rate",
    "latency_ms",
)
INPUT_MSG = "끝점 채점은 체크포인트를 받지 않습니다 — consumes 의 모델 입력을 빼고 each_model 로 등록부 이름을 줍니다"


def is_served(p: EvalParams) -> bool:
    return p.engine == "openai_http"


def messages_hash(msgs: list[dict[str, str]]) -> str:
    """결과 줄 prompt_hash(§44.4) — 요청 messages 의 정렬 JSON sha256."""
    return hashlib.sha256(
        json.dumps(msgs, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def thinking_off(m: ServedModel) -> G.Thinking | None:
    """§44.3 ② — 생각 끄기는 등록부 thinking.off_method = template_kwarg 이고 chat_template_kwargs[off_value] == false 일 때만."""
    th = m.thinking
    if th is None or th.off_method != "template_kwarg" or not th.off_value:
        return None
    if (m.chat_template_kwargs or {}).get(th.off_value) is not False:
        return None
    return G.Thinking("off", "template_kwarg", th.off_value, {th.off_value: False}, None)


# ═══════════════════════════ 시작 전 검사 ═══════════════════════════


def precheck(
    plan: checks.Plan, p: EvalParams, raw: dict[str, Any], out: Path, name: str | None
) -> None:
    """§44.5 — 끝점 채점의 시작 전 검사 전부(통과하면 plan.key·plan.items 를 채움). checks.precheck 가 engine = openai_http 일 때 부름."""
    plan.served = True
    plan.gen = True
    # inputs.served_no_model
    bad = [k for k in NO_INPUTS if getattr(p, k) is not None]
    if not isinstance(p.model, ServedModel) or bad:
        what = bad or (["model(체크포인트 참조)"] if p.model is not None else ["model 없음"])
        plan.fail("inputs.served_no_model", "input_invalid", f"{INPUT_MSG}(받은 것 {what})")
        return
    m = p.model
    # params.served
    if p.scoring != ["generate_parse"]:
        plan.fail("params.served", "param_invalid",
                  f"끝점 채점은 scoring = [generate_parse] 만입니다(받은 값 {p.scoring}) — 끝점은 보기 문자 로그 확률을 같은 렌더로 주지 않습니다")  # fmt: skip
    if p.thinking not in (None, "off"):
        plan.fail(
            "params.served",
            "param_invalid",
            "끝점 채점은 thinking = off(null)만입니다 — on 은 이 판 밖(eval.md §44.2)",
        )
    foreign = [
        k
        for k in ("batch_invariant", "adapter_scale", "fewshot_k", *checks.ENGINE_CTX_KEYS)
        if raw.get(k) is not None
    ]
    if foreign:
        plan.fail("params.served", "param_invalid",
                  f"끝점 채점은 {foreign} 를 받지 않습니다(배치 불변·어댑터 배율·few-shot·엔진 문맥 상한·동시 처리 수는 지역 엔진 몫 — "
                  "끝점은 서빙 쪽 값을 씀) — 레시피 run 에서 그 줄을 뺍니다")  # fmt: skip
    if m.kind != "instruct" or m.thinking is None or m.chat_template_kwargs is None:
        plan.fail("params.served", "model_declaration_missing",
                  f"끝점 모델 {m.name} 의 등록부 항목에 kind = instruct · thinking · chat_template_kwargs 가 다 있어야 합니다"
                  f"(받은 kind {m.kind!r} · thinking {'있음' if m.thinking else '없음'} · chat_template_kwargs {'있음' if m.chat_template_kwargs is not None else '없음'})")  # fmt: skip
    else:
        plan.gen_thinking = thinking_off(m)
        if plan.gen_thinking is None:
            plan.fail("params.served", "thinking_cannot_be_disabled",
                      f"끝점 모델 {m.name} 의 생각을 끌 수 없습니다 — 등록부 thinking.off_method = template_kwarg 이고 "
                      f"chat_template_kwargs[off_value] = false 여야 합니다(받은 off_method {m.thinking.off_method!r})")  # fmt: skip
    rf = sorted(set(m.request_fields or {}) & SV.RESERVED_REQUEST_FIELDS)
    if rf:
        plan.fail(
            "params.served",
            "param_invalid",
            f"끝점 모델 {m.name} 의 request_fields 가 예약된 칸 {rf} 을 덮습니다",
        )
    plan.gen_max_tokens = G.GEN_MAX_V1
    if G.ans_inst_sha256() != G.ANS_INST_SHA256_V1:
        plan.fail("render.ans_inst_same", "input_invalid",
                  f"답 꼴 지시 {G.ANS_INST_ID} 사본의 sha256 {G.ans_inst_sha256()[:12]} 가 고정 기록 {G.ANS_INST_SHA256_V1[:12]} 와 다릅니다")  # fmt: skip
    # endpoint.*(바깥 주소·키 없음이면 끝점을 부르지 않음)
    for item, err, msg in SV.precheck():
        plan.fail(item, err, msg)
    # 입력 — suite(열린 묶음만) · 선택 forms·qc(지금과 같음)
    root = input_root(out)
    is_sample = p.limit is not None
    assert p.suite is not None
    try:
        plan.suite_dir, plan.suite_m = read_input(root, "suite", p.suite, ("eval_suite",))
    except Fail as e:
        plan.fail("inputs.manifest", e.error_type, e.message)
        return
    if p.forms is not None:
        try:
            plan.forms_dir, plan.forms_m = read_input(root, "forms", p.forms, ("item_forms",))
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    for r in p.qc or []:
        try:
            qd, qm = read_input(root, "qc", r, ("qc_exclusions",))
            plan.qc_inputs.append((r.content_id, qd, qm))
        except Fail as e:
            plan.fail("inputs.manifest", e.error_type, e.message)
    roles = [("suite", plan.suite_dir, plan.suite_m)]
    if plan.forms_dir is not None:
        roles.append(("forms", plan.forms_dir, plan.forms_m))
    roles += [("qc", d, mm) for _c, d, mm in plan.qc_inputs]
    for role, d, mm in roles:
        try:
            why = sample_problem(mm, d, consumer_is_sample=is_sample)
        except M.ManifestError as e:
            why = f"입력 `{role}` 의 resolved_config 를 읽지 못해 표본 여부를 모릅니다 — {e}"
        if why:
            plan.fail("inputs.not_sample", "input_is_sample", why)
    try:
        plan.tier = A.read_tier(plan.suite_dir)
    except A.AccessDenied as e:
        plan.fail("access.sealed_token", "input_invalid", str(e))
    if plan.tier in A.SEALED:  # 봉인 문항은 네트워크 단계로 보내지 않음 — 문항을 읽지도 않음
        plan.fail("inputs.served_no_model", "input_invalid",
                  f"끝점 채점은 열린 묶음만 받습니다 — 봉인 tier {plan.tier} 문항은 네트워크 단계로 보내지 않습니다")  # fmt: skip
        return
    t_read = time.monotonic()
    try:
        plan.items_all, sp = checks.SC.boundary_problems(plan.suite_dir)
        plan.read_seconds = time.monotonic() - t_read
    except Fail as e:
        plan.fail(
            "inputs.boundary_recheck", e.error_type, f"suite(eval_suite) 경계 검사: {e.message}"
        )
        sp = None
    plan.suite_ok = sp is not None and not sp
    if sp:
        plan.fail(
            "inputs.boundary_recheck",
            "input_invalid",
            "suite(eval_suite) 경계 검사 실패: " + "; ".join(sp[:5]),
        )
    plan.items_pool = list(plan.items_all)
    if p.qc is not None:
        checks._qc_precheck(plan, p)
    plan.items = plan.items_pool[: p.limit] if p.limit is not None else list(plan.items_pool)
    checks._forms_precheck(plan, p)
    rv = revoked_problems(
        root,
        [p.suite.content_id]
        + ([p.forms.content_id] if p.forms is not None else [])
        + [r.content_id for r in p.qc or []],
    )
    if rv:
        plan.fail("upstream.revoked", "upstream_revoked", "; ".join(rv))
    if rights_of(plan.suite_m)["evaluate"] == "deny":
        plan.fail(
            "rights.evaluate_allowed",
            "rights_action_denied",
            f"평가 묶음 `{plan.suite_m.get('name')}` 의 rights.evaluate = deny",
        )
    plan.engine_versions = {"openai_http": SV.CLIENT_VERSION}
    try:
        Path(out).mkdir(parents=True, exist_ok=True)
        probe = Path(out) / f"{M.TMP_DIR_PREFIX}served-probe-{os.getpid()}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        plan.fail(
            "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없습니다: {out} — {e}"
        )
    if plan.failures:
        return
    plan.key = checks.derivation_key(p, line=None, engine_versions=plan.engine_versions)
    if name:
        hit, why = checks.keyindex.lookup(Path(out), plan.key, tool=TOOL, name=name)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                plan.fail(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 완성본 {hit} 이 manifest 와 다릅니다: {vp[0]}",
                )
            else:
                plan.hit = hit
                plan.notes.append(f"같은 derivation_key 의 완성본을 재사용({why})")


# ═══════════════════════════ 실행 ═══════════════════════════


def _chunk_path(partial: Path, k: int) -> Path:
    return partial / f"srv_{k:06d}.jsonl"


def _load_chunk(path: Path, hashes: list[str]) -> list[dict[str, Any]] | None:
    try:
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        return None
    return rows if [r.get("prompt_hash") for r in rows] == hashes else None


def _write_chunk(path: Path, rows: list[dict[str, Any]]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    os.replace(tmp, path)


def send_resumable(
    client: SV.Client, bodies: list[dict[str, Any]], hashes: list[str], partial: Path, workers: int
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """묶음(genflow.CHUNK_V1 문항)마다 보냄 → 원자적 쓰기. 다 쓴 묶음은 다시 보내지 않음 → (문항별 줄, {chunks, reused})."""
    chunk = GF.CHUNK_V1
    partial.mkdir(parents=True, exist_ok=True)
    out: list[dict[str, Any]] = []
    reused = n_chunks = 0
    for k, i in enumerate(range(0, len(bodies), chunk)):
        n_chunks += 1
        hs = hashes[i : i + chunk]
        got = _load_chunk(_chunk_path(partial, k), hs)
        if got is not None:
            out += got
            reused += 1
            continue
        try:
            res = client.chat_many(bodies[i : i + chunk], workers)
        except SV.ServedError as e:
            raise Fail(e.error, e.message, item=e.item) from e
        rows: list[dict[str, Any]] = []
        for h, r in zip(hs, res, strict=True):
            if isinstance(r, SV.PromptTooLongError):
                rows.append(
                    {
                        "prompt_hash": h,
                        "too_long": True,
                        "tries": r.tries,
                        "latency_ms": r.latency_ms,
                    }
                )
                continue
            cs = SV.choices(r.raw)
            if len(cs) != 1:
                raise Fail(
                    "endpoint_unavailable",
                    f"끝점이 선택지 {len(cs)} 개를 돌려줬습니다(요청 n = 1)",
                    item="endpoint.transport",
                )
            usage = r.raw.get("usage") or {}
            ct = usage.get("completion_tokens")
            rows.append({
                "prompt_hash": h, "too_long": False, "text": cs[0].text, "think_leak": cs[0].think is not None,
                "truncated": cs[0].truncated, "n_tokens": int(ct) if isinstance(ct, int) else None,
                "tries": r.tries, "latency_ms": r.latency_ms,
            })  # fmt: skip
        _write_chunk(_chunk_path(partial, k), rows)
        out += rows
    return out, {"chunks": n_chunks, "reused": reused}


def bundle_render(plan: checks.Plan) -> dict[str, Any]:
    assert plan.gen_thinking is not None
    return {
        "id": RENDER_SERVED,
        "chat_template_sha256": None,
        "thinking": plan.gen_thinking.doc(),
        "ans_inst": G.ANS_INST_ID,
        "ans_inst_sha256": G.ans_inst_sha256(),
    }


def _pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, int(q * (len(s) - 1) + 0.5))]


def run(
    bundle: dict[str, Any], out: Path, argv: list[str], t0: float, plan: checks.Plan, name: str
) -> dict[str, Any]:
    """cli.run_evaluate 의 끝점 채점 갈래 — 시작 전 검사·캐시 확인을 지난 plan 을 받음."""
    from . import cli, extrap  # noqa: PLC0415
    from . import formrules as FR  # noqa: PLC0415
    from . import subscores as SUB  # noqa: PLC0415
    from ._vendor import keyindex  # noqa: PLC0415
    from .meaning import MEASURES_MEANING  # noqa: PLC0415
    from .runtime import peak_rss_mb, rights_min, run_context_paths, write_json  # noqa: PLC0415

    p = plan.params
    assert (
        p is not None
        and plan.key is not None
        and plan.gen_thinking is not None
        and isinstance(p.model, ServedModel)
    )
    m = p.model
    base_rss = extrap.rss_now_mb()
    test_knobs = knobs.measure()
    try:
        ep = SV.endpoint_from_env()
        client = SV.Client(ep)
        models = client.models()
    except SV.ServedError as e:
        raise Fail(e.error, e.message, item=e.item) from e
    row = next(
        (r for r in models.get("data") or [] if isinstance(r, dict) and r.get("id") == ep.model), {}
    )
    max_len = row.get("max_model_len", ep.max_len)
    engine_version = client.server_version()
    tier = plan.tier or "main"
    pre = time.monotonic()
    fixed_rss = extrap.rss_now_mb()
    msgs = [
        G.messages(
            it["prompt"]["question"],
            [o["text"] for o in it["prompt"]["options"]],
            plan.gen_thinking,
        )
        for it in plan.items
    ]
    bodies = [
        SV.chat_body(ep.model, mm, max_tokens=plan.gen_max_tokens, seed=p.ci_seed, n=1, temperature=0.0,
                     chat_template_kwargs=m.chat_template_kwargs, request_fields=m.request_fields)
        for mm in msgs
    ]  # fmt: skip
    hashes = [messages_hash(mm) for mm in msgs]
    partial = Path(out) / "_partial" / plan.key.split(":", 1)[-1] / PARTIAL_STAGE
    got, part_info = send_resumable(client, bodies, hashes, partial, ep.max_concurrency)
    keep = [i for i, g in enumerate(got) if not g["too_long"]]
    long_ids = sorted(plan.items[i]["id"] for i, g in enumerate(got) if g["too_long"])
    plan.kept = [plan.items[i] for i in keep]
    drops = [{"item_id": i, "reason": "prompt_too_long"} for i in long_ids]
    if plan.qc_plan is not None:
        drops = sorted(
            drops + [{"item_id": i, "reason": w} for i, w in plan.qc_plan.drops.items()],
            key=lambda x: x["item_id"],
        )
    plan.dropped = drops
    rows: list[dict[str, Any]] = []
    for idx, i in enumerate(keep):
        it, g = plan.items[i], got[i]
        user = msgs[i][-1]["content"]
        r = G.gen_row(it, idx, user, G.Gen(g["text"], g["n_tokens"], bool(g["truncated"])),
                      ci_seed=p.ci_seed, max_tokens=plan.gen_max_tokens, line="")  # fmt: skip
        r["prompt_hash"] = hashes[i]
        r["chat_line"] = None
        r["scoring_details"]["think_leak"] = bool(g["think_leak"])
        rows.append(r)
    forms_on = plan.forms_dir is not None
    if forms_on:
        SUB.annotate_rows(rows, plan.forms_by_id)
    agg = S.aggregate(rows, plan.kept, tier, bootstrap_n=p.bootstrap_n, ci_seed=p.ci_seed)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / "results.jsonl").write_text(
        "".join(
            json.dumps(r, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n" for r in rows
        ),
        encoding="utf-8",
    )
    assert p.suite is not None
    bundle_doc: dict[str, Any] = {
        "derivation_key": plan.key,
        "eval_suite_content_id": p.suite.content_id,
        "model_content_id": None,  # 부모 모델 없음(§44.4)
        "harness_version": G.HARNESS_VERSION_GEN,
        "render": bundle_render(plan),
        "extract_ref": G.EXTRACT_REF,
        "gen_config": {"temperature": 0, "max_tokens": plan.gen_max_tokens, "seed": p.ci_seed},
        "seeds": [p.ci_seed],
        "scores": agg["scores"],
        "chance": agg["chance"],
        "dropped_items": plan.dropped,
        "served": {
            "name": m.name, "repo": m.repo, "revision": m.revision, "revision_verified": False,
            "endpoint_model": ep.model, "max_len": max_len, "engine_version": engine_version,
        },
    }  # fmt: skip
    qcp = plan.qc_plan
    if qcp is not None:
        bundle_doc["qc"] = qcp.bundle
    sub_doc: dict[str, Any] | None = None
    n_unmarked = 0
    if forms_on:
        assert p.forms is not None
        sub_doc, _n, n_unmarked = SUB.compute(
            rows, {it["id"]: it["source"] for it in plan.kept}, plan.forms_by_id, FR.rules(), tier
        )
        bundle_doc["forms"] = {
            "content_id": p.forms.content_id,
            "rule": plan.forms_header["rule"],
            "task_map": plan.forms_header["task_map"],
        }
        bundle_doc["subscores"] = sub_doc
    write_json(w.path / "bundle.json", bundle_doc)
    (w.path / "eval_trace.jsonl").write_text(
        json.dumps({"_type": "meta", "derivation_key": plan.key}, sort_keys=True)
        + "\n"
        + "".join(
            json.dumps({"item_id": it["id"], "done": True}, ensure_ascii=False, sort_keys=True)
            + "\n"
            for it in plan.kept
        ),
        encoding="utf-8",
    )
    wall = round(time.monotonic() - t0, 3)
    det = {
        "engine": "openai_http",
        "rule": SV.CLIENT_VERSION,
        "ok": False,
        "reason": "끝점 서버의 배치 구성에 따라 비트가 갈릴 수 있음(비결정 — 참고 행, eval.md §44.7)",
    }
    measures = cli._measures(
        agg, tier, det=det, peak=None, n_in=len(plan.items_all), n_taken=len(plan.items),
        n_too_long=len(long_ids), n_pool=None if qcp is None else len(plan.items_pool),
        qc_counts=None if qcp is None else {k: sum(1 for v in qcp.drops.values() if v == k) for k in ("qc_excluded", "qc_unchecked")},
        fewshot=None, limit=p.limit, test_knobs=test_knobs, wall=wall, rss=peak_rss_mb(),
    )  # fmt: skip
    gm = GF.gen_measure(
        rows,
        plan,
        {"name": "openai_http", "openai_http": SV.CLIENT_VERSION, "server": engine_version},
        part_info,
    )
    gm["render"] = RENDER_SERVED
    measures[GF.GEN_MEASURE] = gm
    lat = [float(g.get("latency_ms") or 0.0) for g in got]
    measures[SERVED_MEASURE] = {
        "endpoint_model": ep.model,
        "calls": len(got),
        "resent": sum(int(g.get("tries", 1)) - 1 for g in got),
        "think_leak": sum(1 for r in rows if r["scoring_details"]["think_leak"]),
        "truncated_rate": round(
            sum(1 for r in rows if r["scoring_details"]["truncated"]) / len(rows), 6
        )
        if rows
        else None,
        "latency_ms": {"p50": _pct(lat, 0.5), "p90": _pct(lat, 0.9)},
    }
    if forms_on:
        measures["eval.subscores"] = sub_doc
        measures["eval.forms.unmarked_items"] = n_unmarked
    if qcp is not None:
        measures["eval.qc"] = qcp.measure
    if measures["eval.sample"] is not None:
        ins = [(plan.suite_m, plan.suite_dir)]
        if plan.forms_dir is not None:
            ins.append((plan.forms_m, plan.forms_dir))
        ins += [(mm, d) for _c, d, mm in plan.qc_inputs]
        up = extrap.upstream_basis(ins)
        measures["eval.extrapolated_full"] = extrap.extrapolate(
            measures["eval.sample"], by="문항", wall=wall, peak=measures["eval.peak_rss_mb"], base=base_rss,
            inputs_sample=any(M.is_sample_artifact(mm, d) for mm, d in ins), upstream=up[0] if up else None,
            upstream_by=up[1] if up else None, fixed_seconds=max((pre - t0) - plan.read_seconds, 0.0), fixed_rss_mb=fixed_rss,
        )  # fmt: skip
    body = checks.resolved_body(p)
    M.write_resolved_config(w.path, body=body)
    write_json(w.path / M.MEASURES_NAME, measures)
    M.write_run_context(
        w.path, argv=argv, recipe=bundle.get("recipe"), origin=bundle.get("origin") or {}, paths=run_context_paths(out),
        re_run=f"pmodel tool {TOOL} {checks.COMMAND} -c {M.RESOLVED_CONFIG_NAME}", params_ignored={k: getattr(p, k) for k in checks.CACHE_IGNORE},
    )  # fmt: skip
    write_json(w.path / M.LOGS_DIR / "measures_meaning.json", MEASURES_MEANING)
    probs = checks.postcheck(
        w.path, params=p, suite_items=plan.items, tier=tier, root=checks.input_root(out)
    )
    if probs:
        raise Fail("postcheck_failed", "; ".join(probs), item="postcheck")
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": plan.key,
            "name": name,
            "type": "eval_results",
            "provenance_class": "derived",
            "parents": checks.parents_of(p),
            "producer": {"tool": TOOL, "tool_version": TOOL_VERSION, "engine": p.engine, "engine_versions": plan.engine_versions,
                         "image_digest": None, "git_sha": None},
            "params_hash": M.params_hash(body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": rights_min(rights_of(plan.suite_m)),
            "measures": M.MEASURES_NAME,
        }
    )  # fmt: skip
    shutil.rmtree(partial.parent, ignore_errors=True)
    if test_knobs is None:
        keyindex.record(out, plan.key, final)
    return {checks.ROLE: final.relative_to(out).as_posix(), "cached": {checks.ROLE: False}}


# ═══════════════════════════ 종료 검사 ═══════════════════════════


def results_problems(
    art: Path,
    suite_items: list[dict[str, Any]] | None,
    *,
    tier: str | None,
    bootstrap_n: int,
    ci_seed: int,
) -> list[str]:
    """끝점 채점 묶음(§44.4) — results.*·eval.render_matches_tier(render-7c — 사용자 턴 글 = render-7 messages)·eval.extract_recompute·eval.rescore·
    results.bundle(model_content_id null · 부모에 모델 역할 없음) · 도구 범위 eval.served_shape(served 칸·render id·chat_line null·결과 줄 think_leak·measure)."""
    try:
        rows = [
            json.loads(x)
            for x in (art / "results.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return [f"jsonl.parse_utf8: results.jsonl — {e}"]
    probs: list[str] = []
    for r in rows:
        if not isinstance(r, dict) or any(k not in r for k in checks.RESULT_KEYS):
            return ["results.required_fields: 키가 빠진 줄"]
        mo = r["model_output"]
        sd = r.get("scoring_details") or {}
        ex = sd.get("extract")
        if not (isinstance(mo, list) and len(mo) == 1 and isinstance(mo[0], dict) and set(mo[0]) == checks.OUTPUT_KEYS
                and isinstance(ex, dict) and ex.get("path") in G.PATHS and ex.get("reason") in G.REASONS):  # fmt: skip
            return [f"results.required_fields: {r['item_id']} 의 생성 출력·extract 꼴이 틀림"]
        if not isinstance(sd.get("think_leak"), bool) or r.get("chat_line") is not None:
            probs.append(
                f"eval.served_shape: {r['item_id']} 의 scoring_details.think_leak(참·거짓)·chat_line(null) 꼴이 틀림"
            )
            break
    keys = [(r["problem_idx"], r["repeat"]) for r in rows]
    if keys != sorted(keys) or len(set(keys)) != len(keys):
        probs.append("results.order: (problem_idx, repeat) 오름차순·중복 없음이 아님")
    if any(r["repeat"] != 0 for r in rows):
        probs.append("eval.rotations_complete: 생성 채점은 문항당 한 줄(repeat 0)이어야 함")
    try:
        bundle = json.loads((art / "bundle.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, f"results.bundle: bundle.json 을 읽지 못함 — {e}"]
    miss = [k for k in (*checks.BUNDLE_KEYS, *GF.GEN_BUNDLE_KEYS, "served") if k not in bundle]
    if miss:
        return [*probs, f"results.bundle: 키 없음 {miss}"]
    if bundle.get("model_content_id") is not None:
        probs.append("results.bundle: 끝점 채점(served 칸)인데 model_content_id 가 null 이 아님")
    man = M.read_manifest(art) if (art / M.MANIFEST_NAME).is_file() else None
    if man is not None and any(
        str(x.get("role", "")).startswith(("model", "adapter")) for x in man.get("parents") or []
    ):
        probs.append("results.bundle: 끝점 채점인데 manifest 부모에 모델 역할이 있음")
    sv = bundle.get("served")
    if (
        not isinstance(sv, dict)
        or sorted(sv) != sorted(SERVED_BUNDLE_KEYS)
        or sv.get("revision_verified") is not False
    ):
        probs.append(
            f"eval.served_shape: bundle.served 칸이 {list(SERVED_BUNDLE_KEYS)}(revision_verified false)이 아님"
        )
    dropped = {d.get("item_id") for d in bundle.get("dropped_items") or []}
    if suite_items is not None and sorted({r["item_id"] for r in rows}) != sorted(
        it["id"] for it in suite_items if it["id"] not in dropped
    ):
        probs.append(
            "results.items_match_suite: item_id 집합 ≠ 평가 묶음 문항 id 집합 − dropped_items"
        )
    if sum(int(v["n"]) for v in bundle["scores"].values()) != len(rows):
        probs.append(f"results.bundle: Σ n ≠ results 줄 수 {len(rows)}(분모 = 채점 대상 전체)")
    rd = bundle.get("render") or {}
    if (rd.get("id") != RENDER_SERVED or rd.get("chat_template_sha256") is not None or bundle.get("harness_version") != G.HARNESS_VERSION_GEN
            or bundle.get("extract_ref") != G.EXTRACT_REF or rd.get("ans_inst_sha256") != G.ans_inst_sha256()):  # fmt: skip
        probs.append(
            f"eval.served_shape: 끝점 채점 묶음의 render.id·chat_template_sha256·harness_version·extract_ref·ans_inst_sha256 이 "
            f"{RENDER_SERVED}·null·{G.HARNESS_VERSION_GEN}·{G.EXTRACT_REF}·{G.ans_inst_sha256()[:12]} 가 아님"
        )
    by_id = {it["id"]: it for it in suite_items} if suite_items is not None else {}
    for r in rows:
        it = by_id.get(r["item_id"])
        if it is not None:
            want = G.user_turn(
                it["prompt"]["question"], [o["text"] for o in it["prompt"]["options"]]
            )
            if r["prompt"] != want:
                probs.append(
                    f"eval.render_matches_tier: {r['item_id']} 의 prompt 가 render-7 사용자 턴 글과 다름"
                )
                break
        if r["prompt_hash"] != messages_hash([{"role": "user", "content": r["prompt"]}]):
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 의 prompt_hash 가 요청 messages 의 정렬 JSON sha256 과 다름"
            )
            break
        gc = r["gen_config"]
        if gc.get("temperature") != 0 or gc.get("max_tokens") != bundle["gen_config"].get(
            "max_tokens"
        ):
            probs.append(
                f"eval.render_matches_tier: {r['item_id']} 의 gen_config 가 bundle 과 다름(탐욕·같은 상한)"
            )
            break
    if suite_items is not None:
        probs += G.rescore_rows(rows, by_id)
        kept_items = [by_id[r["item_id"]] for r in rows if r["item_id"] in by_id]
        if len(kept_items) == len(rows):
            agg = S.aggregate(
                rows, kept_items, tier or "main", bootstrap_n=bootstrap_n, ci_seed=ci_seed
            )
            if agg["scores"] != bundle["scores"] or agg["chance"] != bundle["chance"]:
                probs.append(
                    "eval.rescore: results 에서 다시 센 점수·CI·우연 수준이 bundle.json 과 다름"
                )
    try:
        meas = json.loads((art / M.MEASURES_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, f"eval.extract_recompute: measures 를 읽지 못함 — {e}"]
    gm = meas.get(GF.GEN_MEASURE) or {}
    if gm.get("overall") != G.rates(rows) or gm.get("by_task") != G.rates_by_task(rows):
        probs.append(
            f"eval.extract_recompute: measure {GF.GEN_MEASURE} 의 비율이 결과 줄에서 다시 센 것과 다름"
        )
    sm = meas.get(SERVED_MEASURE)
    n_leak = sum(1 for r in rows if (r.get("scoring_details") or {}).get("think_leak") is True)
    if (
        not isinstance(sm, dict)
        or sorted(sm) != sorted(SERVED_MEASURE_KEYS)
        or sm.get("think_leak") != n_leak
    ):
        probs.append(
            f"eval.served_shape: measure {SERVED_MEASURE} 칸이 {list(SERVED_MEASURE_KEYS)} 가 아니거나 think_leak ≠ 결과 줄 {n_leak}"
        )
    probs += GF.bi_problems(bundle, meas.get("eval.determinism"), "required")
    return probs
