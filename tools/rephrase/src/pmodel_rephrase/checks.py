# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·G·U·FC·TC)
"""rephrase 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/rephrase.md §5, 생성 공통 §G15.4, 공통 §A5."""

from __future__ import annotations

import asyncio
import io
import os
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import zstandard
from pydantic import ValidationError

from . import _frame as F
from . import diversity as D
from . import gencore as G
from . import packdata as PK
from . import rpcheck as RC
from . import textcheck as TC
from . import units as U
from ._vendor import manifest as M
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import pack as EP
from .meaning import MEASURES_MEANING
from .params import (
    LAW_KINDS_IMPLEMENTED,
    OUTDATED,
    STYLES_IMPLEMENTED,
    VARIANTS_IMPLEMENTED,
    RephraseParams,
)

MEASURE_NAMES = list(MEASURES_MEANING.get("names", {}))
STATUSES = ("generated", "check_failed", "gen_failed", "skipped")
UNIT_KEYS = {"id", "kind", "unit_id", "status", "stage", "reasons", "attempts", "piece_ids"}
CALL_KEYS = {
    "call_key",
    "unit_key",
    "unit_id",
    "attempt",
    "cell",
    "turn",
    "request",
    "response",
    "http",
    "t_start",
    "cached",
}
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
#: 시험이 끝점 없이 끝점 검사를 돌리게 하는 자리 — 엔진을 만드는 함수 (EndpointInfo) -> Engine
ENGINE_FACTORY: Callable[[G.EndpointInfo], G.Engine] | None = None


def _f(item: str, msg: str, error: str = "postcheck_failed") -> F.Finding:
    return F.Finding(item, error, msg)


# ───────────────────────────── 입력 읽기 ─────────────────────────────


def read_units_dir(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    return F.read_json(d / "units.json"), list(F.iter_shards(d / "units"))


def read_calls(d: Path) -> dict[str, dict[str, Any]]:
    return {r["call_key"]: r for r in F.iter_shards(Path(d) / "calls")}


def validate(raw: dict[str, Any], command: str) -> tuple[RephraseParams | None, list[F.Finding]]:
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    try:
        p = RephraseParams.model_validate(raw)
    except ValidationError as e:
        msgs = "; ".join(
            f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors(include_url=False)
        )
        return None, [
            *f,
            F.Finding(
                "params.schema", "param_invalid", f"파라미터가 스키마에 맞지 않습니다 — {msgs}"
            ),
        ]
    need = ["chunks", "registry", "blocklist", "model"] if command == "generate" else ["arms"]
    miss = [k for k in need if getattr(p, k) is None]
    if miss:
        return None, [
            *f,
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령에 필요한 키가 없습니다: {', '.join(miss)}",
            ),
        ]
    if command == "generate":
        if p.audits is not None:
            f.append(
                F.Finding(
                    "audit.forbidden_in_pilot",
                    "param_invalid",
                    "generate 는 audits 입력을 받지 않습니다(사람 감사는 compare·다음 회차 audit)",
                )
            )
        assert p.model is not None
        undecided = [
            k
            for k in ("agent_max_model_calls", "judge_max_model_calls", "self_check_tool")
            if getattr(p, k) is None
        ]
        if p.sampling is None or p.model.name not in p.sampling:
            undecided.append(f"sampling.{p.model.name}")
        if undecided:
            f.append(
                F.Finding(
                    "params.decided",
                    "params_undecided",
                    f"사람이 정할 값이 비어 있습니다({', '.join(undecided)} — 열린 결정 Q2-162 등) — config.local.yaml 에 값을 적은 뒤 같은 명령",
                )
            )
        if p.purpose not in EP.PURPOSES:  # 용도 어휘(cpt|sft|rl|bench) 밖
            f.append(
                F.Finding(
                    "params.schema",
                    "param_invalid",
                    f"모르는 용도 {p.purpose!r} — 닫힌 어휘: {', '.join(EP.PURPOSES)}",
                )
            )
        elif p.purpose != PK.pack().purpose:
            # 어휘 안이어도 이 도구 묶음이 하는 용도만 허용 — 엔진에 「열림」 상수가 없고 도구 계약이 정함(엔진 설계 §E4.2 〔GE11〕)
            f.append(
                F.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"purpose = {p.purpose!r} 는 이 도구 묶음({PK.pack().id})의 용도({PK.pack().purpose})가 아닙니다",
                )
            )
        if p.scope != "pilot":
            f.append(
                F.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    "scope = all(대량 생성)은 이 판에서 구현되지 않았습니다(구현된 값: pilot) — 다음 회차",
                )
            )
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


def endpoint_findings(p: RephraseParams) -> list[F.Finding]:
    """0번 검사 중 호출 없는 몫(생성 공통 §G15.4) — declared·key_present·reachable·model_matches. fake 엔진은 해당 없음.
    교차 판정(판 2.5)이면 판정 모델의 끝점(env PMODEL_PAIRED_ENDPOINT)에도 같은 검사를 하고 항목 이름만 `endpoint.paired_*` 로 가른다 — 끝점 표가 없거나
    서빙 모델이 표와 다르면 시작 전에 막는다(2차 판정 칸이 한참 뒤에 죽지 않게)."""
    if engine_kind(p) != "openai_http":
        return []
    f = _endpoint_one()
    pc = None
    try:
        pc = G.paired_choice(
            p.model.name if p.model else None, p.paired_models, p.paired_model_specs
        )
    except G.GenError as e:
        f.append(F.Finding(e.item, e.error, e.message))
    if pc is not None:
        f += _endpoint_one(G.PAIRED_ENDPOINT_ENV, judge=pc[0])
    return f


def _endpoint_one(var: str = G.ENDPOINT_ENV, *, judge: str | None = None) -> list[F.Finding]:
    """끝점 하나의 호출 없는 몫 + /v1/models 대조. judge 가 있으면 교차 판정 모델(이름)의 끝점."""
    who = f"교차 판정 모델({judge}) " if judge else ""
    pre = "paired_" if judge else ""
    f: list[F.Finding] = []
    try:
        info = G.endpoint_from_env(var=var)
    except G.GenError as e:
        return [F.Finding(e.item, e.error, e.message)]
    if not info.key:
        f.append(
            F.Finding(
                f"endpoint.{pre}key_present",
                "endpoint_key_missing",
                f"{who}인증 키 변수 {info.key_env} 이 비어 있습니다 — 저장소 밖 인증 파일(pmodel.toml 의 env_file)에 그 변수를 적은 뒤 같은 명령. 키 값은 화면·로그에 쓰지 않습니다",
            )
        )
        return f
    try:
        eng = ENGINE_FACTORY(info) if ENGINE_FACTORY else G.HttpEngine(info)
        models = asyncio.run(_get_models(eng))
    except G.AuthFailure:
        return [
            F.Finding(
                f"endpoint.{pre}reachable",
                "endpoint_auth_failed",
                f"{who}끝점이 인증을 거부했습니다(401/403) — 인증 파일의 키를 확인한 뒤 같은 명령",
            )
        ]
    except Exception as e:  # noqa: BLE001 — 연결 실패 종류가 많음
        return [
            F.Finding(
                f"endpoint.{pre}reachable",
                "endpoint_unavailable",
                f"{who}끝점에 닿지 못했습니다({type(e).__name__}) — 서버가 떠 있는지 확인한 뒤 같은 명령",
            )
        ]
    row = (models.get("data") or [{}])[0]
    if row.get("id") != info.model or (
        row.get("max_model_len") is not None and row.get("max_model_len") != info.max_len
    ):
        f.append(
            F.Finding(
                f"endpoint.{pre}model_matches",
                "endpoint_model_mismatch",
                f"{who}끝점이 서빙하는 모델({row.get('id')!r}, max_model_len {row.get('max_model_len')})이 끝점 표의 model·max_len({info.model!r}, {info.max_len})과 다릅니다 — 끝점 표를 서버에 맞추거나 서버를 확인",
            )
        )
    return f


async def _get_models(eng: G.Engine) -> dict[str, Any]:
    try:
        r = await eng.get_json("models")
    except Exception as e:  # noqa: BLE001
        status = getattr(getattr(e, "response", None), "status_code", None)
        if status in (401, 403):
            raise G.AuthFailure(str(status)) from e
        raise
    finally:
        await eng.close()
    return r


def engine_kind(p: RephraseParams) -> str:  # cli.engine_name 과 같은 규칙(순환 import 피함)
    return p.engine


def skills_findings(p: RephraseParams, out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    names = sorted(
        {
            n
            for st in U.STRATA_ALL
            for style in ("explanatory", "plain_language", "structured_summary", "quoted_explain")
            for n in [*U.gen_skill_names(st, style), *U.judge_skill_names(st)]
        }
    )
    got: dict[str, G.Skill] = {}
    for n in names:
        try:
            got[n] = G.load_skill(U.SKILLS_DIR, n)
        except G.GenError as e:
            f.append(F.Finding("skills.present", e.error, e.message))
    # skills.version_bumped — 같은 이름 skill 의 직전 산출(같은 도구의 가장 최근 단위 장부)과 sha 가 다른데 version 이 같으면 거부
    prev = None
    for mp in sorted(Path(out).glob(f"{U.TOOL}/*/*/units.json")):
        prev = mp
    if prev is not None:
        try:
            old = {
                s["name"]: s
                for s in F.read_json(prev).get("skills", [])
                + F.read_json(prev).get("judge_skills", [])
            }
        except (OSError, ValueError):
            old = {}
        for n, s in got.items():
            o = old.get(n)
            if o and o["sha256"] != s.sha256 and o["version"] == s.version:
                f.append(
                    F.Finding(
                        "skills.version_bumped",
                        "skill_version_not_bumped",
                        f"skill {n} 의 본문이 바뀌었는데 metadata.version({s.version})이 그대로입니다 — 판 번호를 올린 뒤 같은 명령",
                    )
                )
    return f


def pack_findings(p: RephraseParams, out: Path) -> list[F.Finding]:
    """묶음 선언 검사(엔진 설계 §E4.2): `pack.valid`(읽힘·꼴·파일·파라미터 참조) · `pack.output_matches`(산출 타입 = tool.toml produces) · `plugins.registered`(켠 플러그인 이름이 등록표에 있음) ·
    `pack.version_bumped`(직전 산출과 요청 쪽 묶음 지문이 다른데 묶음 version 이 같으면 거부)."""
    del p
    f: list[F.Finding] = []
    try:
        pk = PK.pack()
    except G.GenError as e:
        return [F.Finding("pack.valid", e.error, e.message)]
    if (
        pk.decl["output"].get("type") != "synthetic_text_jsonl"
        or pk.decl["output"].get("role") != "pieces"
    ):
        f.append(
            F.Finding(
                "pack.output_matches",
                "pack_invalid",
                f"묶음 output {pk.decl['output']} 이 tool.toml produces(synthetic_text_jsonl·pieces)와 다릅니다",
            )
        )
    try:
        from .plugins import REGISTRY  # noqa: PLC0415 — 등록은 plugins 모듈을 import 할 때 일어남

        REGISTRY.resolve(pk)
    except G.GenError as e:
        f.append(F.Finding("plugins.registered", e.error, e.message))
    prev = None
    for mp in sorted(Path(out).glob(f"{U.TOOL}/*/*/units.json")):
        prev = mp
    if prev is not None:
        try:
            old = F.read_json(prev).get("pack")
        except (OSError, ValueError):
            old = None
        for item, msg in EP.pack_findings(pk, old):
            f.append(F.Finding(item, "pack_version_not_bumped", msg))
    return f


def replay_findings(p: RephraseParams, out: Path) -> list[F.Finding]:
    """장부 재생 엔진(엔진 설계 §E2.5) — `replay.reuse_present`: reuse(기준 장부)가 있고 그 units.json 에 끝점 사실이 있어야 한다.
    재생은 끝점을 읽지 않으므로 endpoint.* 호출 없는 검사는 건너뛴다(endpoint_findings 가 openai_http 만 봄)."""
    if p.engine != "replay":
        return []
    if p.reuse is None:
        return [
            F.Finding(
                "replay.reuse_present",
                "replay_needs_reuse",
                "engine = replay 는 재생할 기준 장부(reuse)가 필요합니다 — 파라미터 reuse 에 기준 단위 장부를 넣은 뒤 같은 명령",
            )
        ]
    try:
        G.replay_setup(
            F.art_dir(out, p.reuse.path),
            want_judge=G.paired_choice(
                p.model.name if p.model else None, p.paired_models, p.paired_model_specs
            )
            is not None,
        )
    except (G.GenError, F.Fail) as e:
        return [
            F.Finding(
                "replay.reuse_present",
                getattr(e, "error", "replay_needs_reuse"),
                getattr(e, "message", str(e)),
            )
        ]
    return []


def replay_sent_zero(d: Path, uj: dict[str, Any]) -> list[F.Finding]:
    """`replay.sent_zero` — 재생 run(units.json 에 replayed_from)은 보낸 호출이 0 이어야 한다(엔진 설계 §E2.5)."""
    if not uj.get("replayed_from"):
        return []
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    sent = (ms.get(f"{U.TOOL}.calls") or {}).get("sent")
    if sent != 0:
        return [_f("replay.sent_zero", f"재생 run 인데 보낸 호출이 {sent} 입니다(0 이어야 함)")]
    return []


def precheck(command: str, raw: dict[str, Any], out: Path) -> list[F.Finding]:
    p, f = validate(raw, command)
    if p is None:
        return f
    out = Path(out)
    ins: list[F.Input] = []
    try:
        if command == "generate":
            s = p.limit is not None
            assert p.chunks and p.registry and p.blocklist
            chunks = F.load_input(
                out,
                "chunks",
                p.chunks.model_dump(),
                expect_type="source_chunks",
                consumer_is_sample=s,
            )
            ins = [
                chunks,
                F.load_input(
                    out,
                    "registry",
                    p.registry.model_dump(),
                    expect_type="id_registry",
                    consumer_is_sample=s,
                ),
                F.load_input(
                    out,
                    "blocklist",
                    p.blocklist.model_dump(),
                    expect_type="blocklist",
                    consumer_is_sample=s,
                ),
            ]
            if p.reuse:
                reuse = F.load_input(
                    out,
                    "reuse",
                    p.reuse.model_dump(),
                    expect_type="generation_units",
                    consumer_is_sample=True,
                )
                ins.append(reuse)
                uj = (
                    F.read_json(reuse.dir / "units.json")
                    if (reuse.dir / "units.json").is_file()
                    else {}
                )
                if uj.get("tool") != U.TOOL:
                    f.append(
                        F.Finding(
                            "reuse.same_tool",
                            "input_invalid",
                            f"reuse 는 같은 도구({U.TOOL})의 단위 장부여야 합니다(받은 도구 {uj.get('tool')!r})",
                        )
                    )
                assert p.model is not None
                if (uj.get("model") or {}).get("name") != p.model.name:
                    f.append(
                        F.Finding(
                            "reuse.same_model",
                            "input_invalid",
                            f"reuse 는 같은 모델의 장부여야 합니다(받은 모델 {(uj.get('model') or {}).get('name')!r} ≠ {p.model.name!r}) — 한 run = 한 모델",
                        )
                    )
            cm = (
                F.read_json(chunks.dir / "chunks.json")
                if (chunks.dir / "chunks.json").is_file()
                else {}
            )
            if not cm.get("rule_digest"):
                f.append(
                    F.Finding(
                        "inputs.chunks_lineage",
                        "input_invalid",
                        "조각 산출물의 chunks.json 이 없거나 rule_digest 가 없습니다",
                    )
                )
        else:
            assert p.arms
            ins = [
                F.load_input(
                    out,
                    f"arms[{i}]",
                    r.model_dump(),
                    expect_type="generation_units",
                    consumer_is_sample=True,
                )
                for i, r in enumerate(p.arms)
            ]
    except F.Fail as e:
        return f + e.findings
    for why in F.revoked_problems(out, [i.content_id for i in ins]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    if command == "generate":
        why = F.rights_action_problem(ins[0], "train")
        if why:
            f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
        for k in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        ):
            if os.environ.get(k):
                f.append(
                    F.Finding(
                        "network.endpoint_only",
                        "endpoint_unavailable",
                        f"환경 변수 {k} 가 있습니다 — 생성 도구는 끝점 하나에만 닿아야 하므로 프록시를 쓰지 않습니다",
                    )
                )
        # env.no_tracing — LangSmith 를 쓰지 않으므로(deepagents·langchain 제거) 언제나 통과. 항목 이름만 남김(계약 판 2 에서 지움 — 엔진 설계 §E9.5)
        f += skills_findings(p, out)
        f += pack_findings(p, out)
        f += replay_findings(p, out)
        f += endpoint_findings(p)
    else:
        from . import compare as CP  # noqa: PLC0415

        f += CP.precheck_arms(ins)
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ───────────────────────────── postcheck ─────────────────────────────


def _units_dir(d: Path, out: Path, siblings: dict[str, Path] | None) -> Path | None:
    if siblings and "units" in siblings:
        return siblings["units"]
    m = M.read_manifest(d) or {}
    cand = Path(out) / U.TOOL / (str(m.get("name", "")) + "-units")
    ds = sorted(x.parent for x in cand.glob("*/manifest.json"))
    return ds[-1] if ds else None


def _decode(path: Path) -> str:
    data = path.read_bytes()
    if path.name.endswith(".zst"):
        data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
    return data.decode("utf-8", "replace")


def secret_scan(d: Path) -> list[F.Finding]:
    keys = [v for k, v in os.environ.items() if k.startswith("PMODEL_KEY") and v]
    ep = os.environ.get("PMODEL_ENDPOINT")
    urls: list[str] = []
    if ep:
        try:
            info = G.endpoint_from_env()
            urls.append(info.url)
            if info.key:
                keys.append(info.key)
        except G.GenError:
            pass
    texts = [(rel, _decode(p)) for rel, p in M.content_files(Path(d))]
    return [_f("gen.no_secrets", x) for x in G.secrets_problems(texts, key_values=keys, urls=urls)]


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
    held = {u["doc_id"] for u in F.iter_shards(reg.dir / "units")}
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
        if g["source_doc_id"] in held or U.eval_hit(r["text"], keys):
            f.append(
                _f(
                    "gen.no_held_out",
                    f"{r['id']}: 보존 문서의 조각이거나 차단목록과 같은 줄이 있습니다",
                )
            )
        models.add((g["generator"]["name"], g["generator"]["served_model"]))
        legal = U.stratum_of(sr, p.strata) in U.LEGAL_STRATA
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
            known_names=U.law_name_table(src.values()).values(),
            speech_level=U.speech_level_of(p, g["audience"]),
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
    on = {U.CHECK_SHORT[k] for k in p.fact_checks}
    return on | set(U.ALWAYS_ON)


def post_units(
    d: Path, out: Path, p: RephraseParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    if not (d / "units.json").is_file():
        return [_f("units.header", "units.json 이 없습니다")]
    uj, lines = read_units_dir(d)
    calls = list(F.iter_shards(d / "calls"))
    miss = sorted(UNITS_HEAD - set(uj))
    if miss:
        f.append(_f("units.header", f"units.json 에 없는 키 {miss}"))
        return f
    f += replay_sent_zero(d, uj)
    cnt = Counter(ln["status"] for ln in lines)
    if {k: cnt.get(k, 0) for k in STATUSES} != {k: uj["counts"].get(k, 0) for k in STATUSES}:
        f.append(_f("units.header", f"counts {uj['counts']} ≠ 줄에서 센 값 {dict(cnt)}"))
    if (
        uj["tool"] != U.TOOL
        or uj["scope"] != p.scope
        or uj["use"] != ("pilot_only" if p.scope == "pilot" else "train")
    ):
        f.append(_f("units.header", "tool·scope·use 가 파라미터와 다릅니다"))
    ids = [ln.get("id") for ln in lines]
    if ids != sorted(ids) or len(set(ids)) != len(ids):
        f.append(_f("units.order_by_id", "단위 줄이 id 순이 아니거나 중복입니다"))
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
        for k in cks:
            if k not in keys:
                f.append(
                    _f("calls.keys_resolve", f"{ln['id']}: call_key {k[:20]}… 가 calls 에 없습니다")
                )
                break
    served, name = uj["model"]["served_model"], uj["model"]["name"]
    # 교차 판정(판 2.5): 단위 장부 머리에 judge_model 이 있으면 호출 기록에 두 모델이 나옴 — 열쇠는 호출의 모델로 다시 셈하고, 칸별 경로(생성 칸 = 생성 모델, 판정·왕복·
    # 판정 망침 표본 칸 = 판정 모델)를 확인한다. 없으면 옛 규칙 그대로(한 run = 한 모델).
    jm = uj.get("judge_model")
    models = {served: name}
    if jm:
        models[jm["served_model"]] = jm["name"]
    order = {c: i for i, c in enumerate(G.CELLS)}
    prev = None
    for c in calls:
        if not set(c) >= CALL_KEYS or c["cell"] not in order:
            f.append(_f("calls.fields", f"호출 기록 키·cell 어긋남: {sorted(CALL_KEYS - set(c))}"))
            break
        rm = c["request"]["model"]
        sv = rm if rm in models else served
        if G.call_key(sv, models.get(sv, name), c["request"]) != c["call_key"]:
            f.append(
                _f(
                    "calls.fields",
                    f"call_key 를 요청에서 다시 셈하니 다릅니다({c['call_key'][:20]}…)",
                )
            )
            break
        if rm not in models:
            f.append(
                _f(
                    "calls.single_model",
                    f"호출의 모델 {rm!r} ≠ 서빙 모델 {served!r}"
                    + (f"·판정 모델 {jm['served_model']!r}" if jm else ""),
                )
            )
            break
        if jm:
            # 단위 없는 probe 줄(끝점 0번 검사)은 칸 이름이 아니라 **그 호출이 간 끝점의 역할**로 센다(엔진 설계 §E3.6·GE40) — 예전엔 이 줄을 통째로 면제했다.
            # 판정 끝점으로 간 줄은 판정 역할, 그 밖은 생성 역할이고, 그 역할의 끝점 모델과 같은지 같은 검사를 받는다.
            unitless = c["cell"] == "probe" and c["unit_id"] is None
            judged = (
                (rm == jm["served_model"])
                if unitless
                else c["cell"] in ("judge", "roundtrip", "probe")
            )
            if rm != (jm["served_model"] if judged else served):
                f.append(
                    _f(
                        "calls.paired_routing",
                        f"{c['cell']} 칸 호출이 {'판정' if judged else '생성'} 모델이 아닌 {rm!r} 로 갔습니다(교차 판정은 판정 칸 전부가 판정 모델)",
                    )
                )
                break
        cur = (str(c["unit_id"] or ""), c["attempt"], order[c["cell"]], c["turn"], c["call_key"])
        if prev is not None and cur < prev:
            f.append(_f("calls.fields", "호출 기록이 (unit_id, attempt, cell, turn) 순이 아닙니다"))
            break
        prev = cur
    assert p.chunks
    chunks = F.load_input(
        out, "chunks", p.chunks.model_dump(), expect_type="source_chunks", consumer_is_sample=True
    )
    crow = sorted(F.iter_shards(chunks.dir / "documents"), key=lambda r: r["id"])
    if p.limit is not None:
        crow = U.take_spread(crow, p.limit, lambda r: U.stratum_of(r, p.strata))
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
    if m["type"] == "synthetic_text_jsonl":
        return post_pieces(d, out, p)
    if m["type"] == "generation_units":
        return post_units(d, out, p)
    from . import compare as CP  # noqa: PLC0415

    return CP.post_report(d, out, p)
