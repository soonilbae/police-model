# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·G·U·FC·TC·GK)
"""rephrase 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/rephrase.md §5, 생성 공통 §G15.4, 공통 §A5.

공통 항목(끝점·묶음·skill·재생·프록시·입력 읽기·호출 기록·비밀·단위 장부 머리)의 구현은 엔진 `gencheck`·`gencli`(엔진 설계 §E2.3)에 있고,
이 파일은 다르게쓰기 고유 검사(`rp.*`·상태 기계·다양성·조각 산출 재검사)와 도구 고유 파라미터 검사만 갖는다.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import _frame as F
from . import diversity as D
from . import gencore as G
from . import heldmap as HM
from . import packdata as PK
from . import rpcheck as RC
from . import rpchk as RPC
from . import rpreq as RQ
from . import rptypes as RT
from . import textcheck as TC
from . import units as U
from ._vendor import manifest as M
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import gencheck as GK
from ._vendor.pmodel_gen import gencli as GC
from .meaning import MEASURES_MEANING
from .params import (
    LAW_KINDS_IMPLEMENTED,
    OUTDATED,
    STYLES_IMPLEMENTED,
    VARIANTS_IMPLEMENTED,
    RephraseParams,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
STATUSES = GK.STATUSES
UNIT_KEYS = GK.UNIT_KEYS
CALL_KEYS = GK.CALL_KEYS

UNITS_HEAD = {
    "pack",
    "plugins",
    "gencore",
    "tool",
    "contract_version",
    "scope",
    "use",
    "purpose",
    "model",
    "endpoint",
    "harness",
    "skills",
    "judge_skills",
    "tools",
    "judge_tools",
    "prompt_ids",
    "sampling",
    "checker_version",
    "cleanup_rule",
    "numnorm",
    "inputs",
    "setup_params_sha256",
    "counts",
}
GEN_KEYS = {
    "pack",
    "gencore",
    "purpose",
    "unit_id",
    "unit_key",
    "source_doc_id",
    "chunk_sha256",
    "variant",
    "style",
    "audience",
    "use",
    "attempt",
    "generator",
    "engine",
    "harness",
    "skills",
    "tools",
    "prompt",
    "sampling",
    "checks",
    "judge",
    "cleanup",
    "flags",
    "eval_refs",
}
#: 시험이 끝점 없이 끝점 검사를 돌리게 하는 자리 — 엔진을 만드는 함수 (EndpointInfo) -> Engine (엔진 틀이 부를 때마다 값을 읽음)
ENGINE_FACTORY: Callable[[G.EndpointInfo], G.Engine] | None = None


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


# ───────────────────────────── 입력 읽기 ─────────────────────────────

read_units_dir = GK.read_units_dir
read_calls = GK.read_calls


def validate(raw: dict[str, Any], command: str) -> tuple[RephraseParams | None, list[F.Finding]]:
    p, f = GK.validate_params(
        raw,
        command,
        params_cls=RephraseParams,
        outdated=OUTDATED,
        pack=PK.pack,
        need={
            "generate": ["chunks", "registry", "blocklist", "model"],
            "compare": ["arms"],
            "audit_import": ["rounds", "audit_dir"],
            "rejudge": ["base", "chunks", "registry", "blocklist", "judge_arm", "model"],
            "judge_compare": ["judge_arms", "audits", "base"],
        },
    )
    if p is None or command != "generate":
        return p, f
    if p.variants not in VARIANTS_IMPLEMENTED:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"variants = {p.variants} 은 이 판에서 구현되지 않았습니다(구현된 값: {list(VARIANTS_IMPLEMENTED)})",
            )
        )
    bad = [s for s in p.styles if s not in STYLES_IMPLEMENTED]
    if bad:
        f.append(
            F.Finding(
                "params.style_allowed",
                "param_value_not_implemented",
                f"styles = {', '.join(bad)} 은 구현되지 않았습니다(구현된 값: {', '.join(STYLES_IMPLEMENTED)} — 물음 이끔 문체는 D2-0268 ① 로 뺌)",
            )
        )
    bads = sorted(
        {s for v in (p.styles_by_stratum or {}).values() for s in v} - set(STYLES_IMPLEMENTED)
    )
    if bads:
        f.append(
            F.Finding(
                "params.style_allowed",
                "param_value_not_implemented",
                f"styles_by_stratum = {', '.join(bads)} 은 구현되지 않았습니다(구현된 값: {', '.join(STYLES_IMPLEMENTED)})",
            )
        )
    badk = [k for k in p.law_variant_kinds if k not in LAW_KINDS_IMPLEMENTED]
    if badk:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"law_variant_kinds = {', '.join(badk)} 은 이 판에서 구현되지 않았습니다(규칙 변종은 다음 회차 — 구현된 값: {', '.join(LAW_KINDS_IMPLEMENTED)})",
            )
        )
    return p, f


def engine_kind(p: RephraseParams) -> str:  # cli.engine_name 과 같은 규칙(순환 import 피함)
    return p.engine


def all_skill_names() -> list[str]:
    return sorted(
        {
            n
            for st in RT.STRATA_ALL
            for style in ("explanatory", "plain_language", "structured_summary", "quoted_explain")
            for n in [*U.gen_skill_names(st, style), *U.judge_skill_names(st)]
        }
    )


def skills_findings(p: RephraseParams | None, out: Path) -> list[F.Finding]:
    del p
    return GK.skills_findings(RT.TOOL, U.SKILLS_DIR, all_skill_names(), out)


def endpoint_findings(p: RephraseParams) -> list[F.Finding]:
    return GK.endpoint_findings(p, ENGINE_FACTORY)


def replay_findings(p: RephraseParams, out: Path) -> list[F.Finding]:
    return GK.replay_findings(p, out)


def replay_sent_zero(d: Path, uj: dict[str, Any]) -> list[F.Finding]:
    return GK.replay_sent_zero(RT.TOOL, d, uj)


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    from .cli import GENTOOL  # noqa: PLC0415 — 순환 피함(cli 가 이 모듈을 import)

    return GC.precheck(GENTOOL, command, raw, out)


# ───────────────────────────── postcheck ─────────────────────────────


def _units_dir(d: Path, out: Path, siblings: dict[str, Path] | None) -> Path | None:
    return GK.units_dir(RT.TOOL, d, out, siblings)


secret_scan = GK.secret_scan


def post_pieces(
    d: Path, out: Path, p: RephraseParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f = TC.text_checks(d)
    rows = list(F.iter_shards(d / "documents"))
    assert p.chunks and p.registry and p.blocklist and p.model
    chunks = F.load_input(
        out, "chunks", p.chunks.model_dump(), expect_type="source_chunks", consumer_is_sample=True
    )
    src = {r["id"]: r for r in F.iter_shards(chunks.dir / "documents")}
    reg = F.load_input(
        out, "registry", p.registry.model_dump(), expect_type="id_registry", consumer_is_sample=True
    )
    blk = F.load_input(
        out, "blocklist", p.blocklist.model_dump(), expect_type="blocklist", consumer_is_sample=True
    )
    reg_units = list(F.iter_shards(reg.dir / "units"))
    held = {u["doc_id"] for u in reg_units}
    # 조항 단위 보존 run(gc-11 회차 — held_granularity = item)은 단위 나누기와 같은 판정(heldmap, 입력 조각 전부로 지은 색인)
    hv = (
        HM.view_from_units(reg_units, [HM.chunk_of(r) for r in src.values()])
        if p.held_granularity == "item"
        else None
    )
    keys = {x["key"] for x in F.iter_shards(blk.dir / "derived")}
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    use_want = "pilot_only" if p.scope == "pilot" else "train"
    models: set[tuple[Any, Any]] = set()
    on = _enabled(p)
    for r in rows:
        g = (r.get("metadata") or {}).get("gen")
        if not isinstance(g, dict) or set(g) != GEN_KEYS:
            f.append(
                _f(
                    "gen.fields",
                    f"{r['id']}: metadata.gen 키가 어긋남 — {sorted(GEN_KEYS ^ set(g or {}))}",
                )
            )
            continue
        if (
            any(v not in ("pass", "skip") for v in g["checks"].values())
            or g["use"] not in ("pilot_only", "train")
            or not set(g["flags"]) <= {"eval_similar", "diversity_high"}
        ):
            f.append(_f("gen.fields", f"{r['id']}: checks·use·flags 값이 닫힌 목록 밖입니다"))
        if g["use"] != use_want:
            f.append(
                _f(
                    "gen.use_matches_scope",
                    f"{r['id']}: use {g['use']!r} ≠ scope {p.scope!r} 의 {use_want!r}",
                )
            )
        sr = src.get(g["unit_id"])
        if (
            sr is None
            or sr["metadata"]["chunk"]["sha256"] != g["chunk_sha256"]
            or g["source_doc_id"] != sr["metadata"]["chunk"]["doc_id"]
        ):
            f.append(
                _f(
                    "gen.unit_lineage",
                    f"{r['id']}: gen.unit_id {g['unit_id']!r} 가 조상 조각 산출의 레코드(같은 chunk_sha256)가 아닙니다",
                )
            )
            continue
        held_hit = (
            g["source_doc_id"] in held if hv is None else hv.verdict(HM.chunk_of(sr))[0] is not None
        )
        if held_hit or RPC.eval_hit(r["text"], keys):
            f.append(
                _f(
                    "gen.no_held_out",
                    f"{r['id']}: 보존 문서의 조각이거나 차단목록과 같은 줄이 있습니다",
                )
            )
        models.add((g["generator"]["name"], g["generator"]["served_model"]))
        legal = RT.stratum_of(sr, p.strata) in RT.LEGAL_STRATA
        res = RC.run(
            sr["text"],
            r["text"],
            legal=legal,
            style=g[
                "style"
            ],  # 생성 때 C1(run_fact_checks)과 같은 입력 — 구조 요약 문체의 제목·글머리표 면제·길이 구간
            on=on,
            boundary_terms=p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
            boundary_on=bool(p.boundary_terms),
            known_names=RT.law_name_table(src.values()).values(),
            speech_level=RT.speech_level_of(p, g["audience"]),
        )
        bad = [x for x in res if x.failed]
        if (
            D.CHECK_ID in on
        ):  # 판 2.11 — 켠 run 은 채택분의 다양성도 처음부터 다시 잼(판 2.13: record 면 완전 복사만 탈락)
            dv = D.check(
                D.measure(
                    sr["text"],
                    r["text"],
                    g["style"],
                    floors=p.diversity_floor,
                    jaccard_max=p.jaccard_max,
                    boundary_terms=p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
                ),
                mode=p.diversity_mode,
            )
            if dv.failed:
                bad.append(dv)
        if bad:
            f.append(
                _f(
                    "rp.recheck",
                    f"{r['id']}: 처음부터 다시 돌린 결정적 검사가 실패 — {[(x.check, x.detail[:60]) for x in bad]}",
                )
            )
        again, cl = G.clean_generated(r["text"], sr["text"])
        if (
            cl
            or again != r["text"].strip()
            or G.is_refusal(r["text"])
            or G.is_empty_form(r["text"])
        ):
            f.append(
                _f(
                    "rp.recheck",
                    f"{r['id']}: 정리 규칙을 다시 돌리면 걸림(덧붙은 설명·상투어·거절·빈 양식) — {[c['kind'] for c in cl]}",
                )
            )
    if len(models) > 1:
        f.append(
            _f("gen.single_model", f"한 산출물 안 생성 모델이 {len(models)} 개 — {sorted(models)}")
        )
    if ms.get("rephrase.held_out_overlap_total") not in (0,):
        f.append(
            _f(
                "gen.no_held_out",
                f"measure rephrase.held_out_overlap_total = {ms.get('rephrase.held_out_overlap_total')!r} (0 이어야 함 — 파일럿에도)",
            )
        )
    ud = _units_dir(d, out, siblings)
    if ud is None or not (ud / "units.json").is_file():
        f.append(_f("rp.units_agree", "형제 단위 장부(units)를 찾지 못했습니다"))
    else:
        uj, lines = read_units_dir(ud)
        ids = sorted(x for ln in lines if ln["status"] == "generated" for x in ln["piece_ids"])
        if ids != sorted(r["id"] for r in rows) or uj["counts"]["generated"] != len(rows):
            f.append(
                _f(
                    "rp.units_agree",
                    "조각 산출의 레코드 id 가 단위 장부의 generated 단위의 piece_ids 와 다릅니다",
                )
            )
        if (uj["model"]["name"], uj["model"]["served_model"]) not in models and rows:
            f.append(_f("gen.single_model", "조각 산출의 생성 모델이 단위 장부의 모델과 다릅니다"))
        by = {ln["unit_id"]: ln for ln in lines}
        for r in rows:
            ln = by.get(r["metadata"]["gen"]["unit_id"])
            sr = src.get(r["metadata"]["gen"]["unit_id"])
            if ln is None or sr is None:
                continue
            c2 = ln.get("c2") or {}
            qs = c2.get("quotes") or []
            if (
                ln["status"] != "generated"
                or not qs
                or any(not G.verify_quote(q["quote"], sr["text"])["found"] for q in qs)
            ):
                f.append(
                    _f(
                        "rp.quotes_recheck",
                        f"{r['id']}: 판정 인용을 원문에서 다시 대조하니 없거나 비었습니다",
                    )
                )
    led = ms.get("rephrase.ledger")
    for x in F.ledger_closure_problems(led):
        f.append(_f("rephrase.ledger_closure", x))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("rephrase.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _enabled(p: RephraseParams) -> set[str]:
    on = {RPC.CHECK_SHORT[k] for k in p.fact_checks}
    return on | set(RPC.ALWAYS_ON)


def post_units(
    d: Path, out: Path, p: RephraseParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not (d / "units.json").is_file():
        return [_f("units.header", "units.json 이 없습니다")]
    uj, lines = read_units_dir(d)
    calls = list(F.iter_shards(d / "calls"))
    hf, fatal = GK.units_header_problems(
        RT.TOOL, UNITS_HEAD, d, uj, lines, p, count_lines=lines, count_what="줄"
    )
    f += hf
    if fatal:
        return f
    ids = [ln.get("id") for ln in lines]
    keys = {c["call_key"] for c in calls}
    for ln in lines:
        if not set(ln) >= UNIT_KEYS or ln["status"] not in STATUSES or ln["kind"] != "unit":
            f.append(_f("units.fields", f"{ln.get('id')}: 키·status 가 어긋남"))
            continue
        f += _state_machine_problems(ln)
        f += _diversity_problems(ln, p)
        cks = (
            [k for a in ln["attempts"] for k in a.get("call_keys", [])]
            + [k for a in ln["attempts"] for k in (a.get("c2") or {}).get("call_keys", [])]
            + list((ln.get("c2") or {}).get("call_keys", []))
        )
        bad = GK.call_keys_resolve_problem(ln["id"], cks, keys)
        if bad is not None:
            f.append(bad)
    f += GK.calls_problems(calls, uj)
    assert p.chunks
    chunks = F.load_input(
        out, "chunks", p.chunks.model_dump(), expect_type="source_chunks", consumer_is_sample=True
    )
    crow, _sel = RQ.run_rows(
        p, list(F.iter_shards(chunks.dir / "documents"))
    )  # 해시 몫·표본(gc-11)
    cids = [r["id"] for r in crow]
    if sorted(ids) != cids:
        f.append(
            _f(
                "units.covers_input",
                f"입력 조각 {len(cids)} 개와 단위 줄 {len(ids)} 개가 다릅니다(조각마다 정확히 하나)",
            )
        )
    f += secret_scan(d)
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    for x in F.ledger_closure_problems(ms.get("rephrase.ledger")):
        f.append(_f("rephrase.ledger_closure", x))
    if ms.get("rephrase.ledger", {}).get("in") != len(lines):
        f.append(_f("rephrase.ledger_closure", "장부 in 이 단위 줄 수와 다릅니다"))
    ea = ms.get("rephrase.effective_accept_rate")
    if isinstance(ea, dict):  # 판 2.11 — 유효 채택 수를 장부 줄에서 다시 셈
        want = sum(
            1
            for ln in lines
            if ln["status"] == "generated" and (ln.get("diversity") or {}).get("status") == "ok"
        )
        if ea.get("floor_met") != want:
            f.append(
                _f(
                    "rephrase.ledger_closure",
                    f"measure effective_accept_rate.floor_met {ea.get('floor_met')} ≠ 장부에서 다시 센 값 {want}",
                )
            )
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _diversity_problems(ln: dict[str, Any], p: RephraseParams) -> list[F.Finding]:
    """판 2.11 — 단위 줄의 `diversity`·`below_floor`·`nbest` 가 서로·상태와 맞음(없으면 옛 줄 — 건드리지 않음)."""
    f: list[F.Finding] = []
    uid = ln.get("id")
    dv = ln.get("diversity")
    rec = p.diversity_mode == "record" and D.CHECK_ID in _enabled(
        p
    )  # 판 2.13 — 하한 미달을 기록만 하는 run
    if ln.get("below_floor"):
        failed_c1 = (
            ln["status"] == "check_failed"
            and ln.get("stage") == "c1"
            and ln.get("reasons") == [D.CHECK_ID]
        )
        recorded = rec and ln["status"] == "generated" and (dv or {}).get("status") == "below_floor"
        if not (failed_c1 or recorded):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: below_floor 인데 상태가 check_failed{{c1}}·이유 [rp.diversity] 도, 기록만 run 의 채택·하한 미달도 아님",
                )
            )
    elif D.CHECK_ID in _enabled(p) and ln["status"] == "generated":
        okst = ("ok", "not_applicable") if not rec else ("ok", "not_applicable", "below_floor")
        if dv is None or dv.get("status") not in okst:
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: 다양성 검사를 켰는데 generated 단위의 다양성이 하한 통과·재지 못함이 아님({(dv or {}).get('status')})",
                )
            )
        elif rec and dv.get("status") == "below_floor":
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: 기록만 run 의 채택 단위가 하한 미달인데 below_floor 표지가 없음",
                )
            )
    nb = ln.get("nbest")
    if nb is not None:
        att0 = ln["attempts"][0] if ln.get("attempts") else {}
        cands = nb.get("candidates") or []
        cand_keys = {k for c in cands for k in c.get("call_keys", [])}
        if (
            not cands
            or nb.get("picked") not in [c.get("cand") for c in cands]
            or len(cands) + int(nb.get("transport_failed", 0)) != nb.get("n")
            or not cand_keys <= set(att0.get("call_keys", []))
        ):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: nbest 후보 기록이 어긋남(고른 후보·후보 수·첫 시도의 호출 열쇠)",
                )
            )
    return f


def _state_machine_problems(ln: dict[str, Any]) -> list[F.Finding]:
    """상태 기계(생성 공통 §G3)가 장부 줄에서 그대로 읽힘 — 재시도 정확히 1회, C2 탈락 재시도 없음, 재시도분도 C2."""
    f: list[F.Finding] = []
    st, at, uid = ln["status"], ln["attempts"], ln["id"]
    if st == "skipped":
        if at or ln.get("c2") is not None or not ln["reasons"]:
            f.append(_f("units.fields", f"{uid}: skipped 인데 시도·판정이 있거나 이유가 없음"))
        return f
    if not 1 <= len(at) <= 2:
        return [_f("units.fields", f"{uid}: 시도 수 {len(at)}")]
    # 판 2.9 — 재시도는 C1 탈락 때문(retry_trigger c1·옛 줄은 칸 없음)이거나 2차 판정 탈락 때문(retry_trigger c2 — 첫 시도 줄에 그때의 판정 `c2`(탈락)가 남음)
    c2_retried = len(at) == 2 and at[1].get("retry_trigger") == "c2"
    if c2_retried:
        first = at[0].get("c2") or {}
        if at[0].get("c1_failed") or first.get("outcome") != "fail":
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: 판정 탈락으로 재시도했다는데 첫 시도가 C1 탈락이거나 첫 판정이 fail 이 아님",
                )
            )
    elif len(at) == 2 and not at[0].get("c1_failed"):
        f.append(_f("units.fields", f"{uid}: 첫 시도가 C1 을 통과했는데 재시도가 있음"))
    if any("c2" in a for a in at[1:]) or (not c2_retried and "c2" in at[0]):
        f.append(
            _f(
                "units.fields",
                f"{uid}: 시도 줄의 c2 는 판정 탈락 재시도의 첫 시도 줄에만 있어야 함",
            )
        )
    if st == "gen_failed":
        return f
    last = at[-1]
    if st == "generated":
        if (
            last.get("c1_failed")
            or (ln.get("c2") or {}).get("outcome") != "pass"
            or len(ln["piece_ids"]) != 1
        ):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: generated 인데 마지막 시도가 C1 탈락이거나 C2 통과가 아님",
                )
            )
    elif ln.get("stage") == "c1":
        if len(at) != 2 or not last.get("c1_failed") or ln.get("c2") is not None:
            f.append(
                _f("units.fields", f"{uid}: C1 탈락은 재시도 1회 뒤 마지막 시도도 탈락이어야 함")
            )
    elif ln.get("stage") == "c2":
        if last.get("c1_failed") or ln.get("c2") is None or (ln["c2"].get("outcome") == "pass"):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: C2 탈락 줄의 시도·판정이 어긋남(재시도분도 C2 를 거쳐야 하고 C2 탈락은 재시도 없음)",
                )
            )
    else:
        f.append(_f("units.fields", f"{uid}: check_failed 인데 stage 가 c1|c2 가 아님"))
    return f


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사(generate 의 pieces·units, compare 의 report)."""
    d = Path(artifact_dir).resolve()
    m = M.read_manifest(d)
    if m is None:
        return [
            F.Finding(
                "artifact.files_listed", "artifact_check_failed", f"manifest 가 없습니다: {d}"
            )
        ]
    out = Path(out) if out is not None else d.parents[2]
    body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    p = RephraseParams.model_validate(body["params"])
    from .cli import GENTOOL as _GT  # noqa: PLC0415 — 순환 피함

    bench = GC.post_bench_types(
        _GT, m["type"], d, out, p
    )  # 판정 방식 비교 명령 셋의 산출(gen_audit·judge_rerun·judge_compare)
    if bench is not None:
        return bench
    if m["type"] == "synthetic_text_jsonl":
        return post_pieces(d, out, p)
    if m["type"] == "generation_units":
        return post_units(d, out, p)
    from ._vendor.pmodel_gen import compare as CMP  # noqa: PLC0415
    from .cli import GENTOOL  # noqa: PLC0415 — 순환 피함

    return CMP.post_report(GENTOOL, d, out, p)
