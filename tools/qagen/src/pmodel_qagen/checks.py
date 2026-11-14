# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·M·G·U·K·RC)
"""qagen 시작 전 검사(precheck)·사후 검사(postcheck) — docs/tools/qagen.md §8, 생성 공통 §G15.4, 공통 §A5.

postcheck 는 산출물을 **처음부터 다시** 셈한다(자기 인증 금지): 정답 구간·보기·거짓 값은 코드가 같은 입력에서 다시 배정해 대조하고(`qg.span_recompute`),
질문 C1 은 같은 순수 함수로 다시 돌린다(`qg.recheck`). 판정 인용은 원문에서 다시 찾는다(`qg.quotes_recheck`)."""

from __future__ import annotations

import asyncio
import io
import os
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import zstandard
from pydantic import ValidationError

from . import _frame as F
from . import gencore as G
from . import packdata as PK
from . import qakit as K
from . import reccheck as RC
from . import units as U
from ._vendor import manifest as M
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import pack as EP
from .meaning import MEASURES_MEANING
from .params import (
    OPEN_SLOT_OF,
    OUTDATED,
    STRATA,
    QagenParams,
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
    "verifiers",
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
GEN_KEYS_REQUIRED = {
    "pack",
    "gencore",
    "purpose",
    "unit_id",
    "slot_id",
    "unit_key",
    "source_doc_id",
    "chunk_sha256",
    "form",
    "slot_rule",
    "template",
    "fact_id",
    "bundle",
    "use",
    "attempt",
    "answer",
    "generator",
    "engine",
    "harness",
    "skills",
    "tools",
    "prompt",
    "sampling",
    "checks",
    "roundtrip",
    "judge",
    "bm25",
    "cleanup",
    "flags",
    "eval_refs",
}
GEN_KEYS_OPTIONAL = {
    "options",
    "truth",
    "swap",
    "ambiguous_value",
    "anchor",
    "application",
    "recorded",  # 판 3.4 — 탈락시키지 않고 기록만 한 규칙 이름들(비어 있으면 칸 자체가 없음)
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


def read_covered(
    inputs: Iterable[F.Input], docs: set[str], *, per_doc_max: int = 5000
) -> tuple[dict[str, list[str]], dict[str, int]]:
    """derive 학습 산출(covered)의 meta.qa.answer 를 조각이 속한 문서(docs)만 모음 — 큰 산출을 스트리밍으로 읽고 문서 몫만 메모리에. 반환 (문서 id → 답 글들, 센 것)."""
    out: dict[str, list[str]] = {}
    st = {"inputs": 0, "records_read": 0, "records_matched": 0}
    for inp in inputs:
        st["inputs"] += 1
        for r in F.iter_shards(inp.dir / "records"):
            st["records_read"] += 1
            meta = r.get("meta") or {}
            doc = meta.get("source_doc_id")
            ans = (meta.get("qa") or {}).get("answer")
            if doc in docs and isinstance(ans, str) and ans.strip():
                lst = out.setdefault(doc, [])
                if len(lst) < per_doc_max:
                    lst.append(ans)
                    st["records_matched"] += 1
    return {k: sorted(set(v)) for k, v in out.items()}, st


def validate(raw: dict[str, Any], command: str) -> tuple[QagenParams | None, list[F.Finding]]:
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {OUTDATED[k]}")
        for k in sorted(set(raw) & set(OUTDATED))
    ]
    try:
        p = QagenParams.model_validate(raw)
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
    miss = [k for k in ("chunks", "registry", "blocklist", "model") if getattr(p, k) is None]
    if miss:
        return None, [
            *f,
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령에 필요한 키가 없습니다: {', '.join(miss)}",
            ),
        ]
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
    bad = sorted(set(p.forms) - set(STRATA))
    if bad:
        f.append(
            F.Finding(
                "params.forms_allowed",
                "param_invalid",
                f"forms 의 갈래 이름 {', '.join(bad)} 는 원천 갈래({', '.join(STRATA)})가 아닙니다",
            )
        )
    if not p.qa_rules.distractors_by_code:
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                "qa_rules.distractors_by_code = false 는 구현되지 않았습니다(구현된 값: true — 거짓 진술·오답 보기는 언제나 코드가 만듦)",
            )
        )
    for st, forms in sorted(p.forms.items()):
        if forms and st in OPEN_SLOT_OF and OPEN_SLOT_OF[st] not in p.open_slots:
            f.append(
                F.Finding(
                    "scope.open_slot",
                    "forms_not_open",
                    f"원천 갈래 {st} 는 생성을 연 자리({OPEN_SLOT_OF[st]})가 아닙니다(synth.open_slots = {p.open_slots}) — 열려면 사람 결정을 먼저",
                )
            )
    return p, f


def endpoint_findings(p: QagenParams) -> list[F.Finding]:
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


def engine_kind(p: QagenParams) -> str:  # cli.engine_name 과 같은 규칙(순환 import 피함)
    return p.engine


def all_skill_names() -> list[str]:
    forms = K.FORMS
    return sorted(
        {
            n
            for st in U.STRATA_ALL
            for form in forms
            for n in [*U.gen_skill_names(st, form), *U.judge_skill_names(st, form)]
        }
    )


def skills_findings(out: Path) -> list[F.Finding]:
    f: list[F.Finding] = []
    got: dict[str, G.Skill] = {}
    for n in all_skill_names():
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


def covered_findings(
    out: Path, p: QagenParams, covered: list[F.Input], chunks: F.Input
) -> list[F.Finding]:
    """`inputs.covered_same_source` — covered 마다 ① 그 산출의 조상 id_registry 가 이 실행의 registry 와 같은 판 ② 원천이 조각의 원천과 겹침(원천마다 하나씩 받는 many)."""
    f: list[F.Finding] = []
    assert p.registry is not None
    chunk_sources = {r["source"] for r in F.iter_shards(chunks.dir / "documents")}
    for i, cv in enumerate(covered):
        reg_ids = {
            x["content_id"]
            for x in cv.manifest.get("parents", [])
            if (F.find_artifact(out, x["content_id"]) is not None)
            and (M.read_manifest(F.find_artifact(out, x["content_id"])) or {}).get("type")  # type: ignore[arg-type]
            == "id_registry"
        }
        if p.registry.content_id not in reg_ids:
            f.append(
                F.Finding(
                    "inputs.covered_same_source",
                    "covered_mismatch",
                    f"covered[{i}]({cv.ref})가 이 실행의 보존 ID 판과 다른 판 위에서 만들어졌습니다 — derive 학습 산출을 같은 정제 산출로 다시 돌린 뒤",
                )
            )
            continue
        srcs: set[str] = set()
        for n, r in enumerate(F.iter_shards(cv.dir / "records")):
            srcs.add(str((r.get("meta") or {}).get("source")))
            if n >= 2000:
                break
        if srcs and not srcs & chunk_sources:
            f.append(
                F.Finding(
                    "inputs.covered_same_source",
                    "covered_mismatch",
                    f"covered[{i}]({cv.ref})의 원천 {sorted(srcs)[:3]} 가 조각의 원천({sorted(chunk_sources)[:4]})과 겹치지 않습니다",
                )
            )
    return f


def pack_findings(out: Path) -> list[F.Finding]:
    """묶음 선언 검사(엔진 설계 §E4.2): `pack.valid`(읽힘·꼴·파일·파라미터 참조) · `pack.output_matches`(산출 타입 = tool.toml produces) · `plugins.registered`(켠 플러그인·검증기 이름이 등록표에 있음) ·
    `pack.version_bumped`(직전 산출과 요청 쪽 묶음 지문이 다른데 묶음 version 이 같으면 거부)."""
    f: list[F.Finding] = []
    try:
        pk = PK.pack()
    except G.GenError as e:
        return [F.Finding("pack.valid", e.error, e.message)]
    if (
        pk.decl["output"].get("type") != "synthetic_jsonl"
        or pk.decl["output"].get("role") != "items"
    ):
        f.append(
            F.Finding(
                "pack.output_matches",
                "pack_invalid",
                f"묶음 output {pk.decl['output']} 이 tool.toml produces(synthetic_jsonl·items)와 다릅니다",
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


def replay_findings(p: QagenParams, out: Path) -> list[F.Finding]:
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
        covered = [
            F.load_input(
                out,
                f"covered[{i}]",
                r.model_dump(),
                expect_type="training_jsonl",
                consumer_is_sample=True,
            )
            for i, r in enumerate(p.covered or [])
        ]
        ins += covered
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
        f += covered_findings(out, p, covered, chunks)
    except F.Fail as e:
        return f + e.findings
    for why in F.revoked_problems(out, [i.content_id for i in ins]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.rights_action_problem(ins[0], "train")
    if why:
        f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        if os.environ.get(k):
            f.append(
                F.Finding(
                    "network.endpoint_only",
                    "endpoint_unavailable",
                    f"환경 변수 {k} 가 있습니다 — 생성 도구는 끝점 하나에만 닿아야 하므로 프록시를 쓰지 않습니다",
                )
            )
    # env.no_tracing — LangSmith 를 쓰지 않으므로(deepagents·langchain 제거) 언제나 통과. 항목 이름만 남김(계약 판 2 에서 지움 — 엔진 설계 §E9.5)
    f += skills_findings(out)
    f += pack_findings(out)
    f += replay_findings(p, out)
    f += endpoint_findings(p)
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


# ───────────────────────────── postcheck ─────────────────────────────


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


def _units_dir(d: Path, out: Path, siblings: dict[str, Path] | None) -> Path | None:
    if siblings and "units" in siblings:
        return siblings["units"]
    m = M.read_manifest(d) or {}
    cand = Path(out) / U.TOOL / (str(m.get("name", "")) + "-units")
    ds = sorted(x.parent for x in cand.glob("*/manifest.json"))
    return ds[-1] if ds else None


class Inputs:
    """postcheck 가 입력에서 다시 만드는 것 — 조각·보존 ID·차단목록·덮음·문항 자리 배정·검사 맥락."""

    def __init__(self, out: Path, p: QagenParams) -> None:
        assert p.chunks and p.registry and p.blocklist and p.model
        self.chunks_in = F.load_input(
            out,
            "chunks",
            p.chunks.model_dump(),
            expect_type="source_chunks",
            consumer_is_sample=True,
        )
        self.rows = sorted(F.iter_shards(self.chunks_in.dir / "documents"), key=lambda r: r["id"])
        reg = F.load_input(
            out,
            "registry",
            p.registry.model_dump(),
            expect_type="id_registry",
            consumer_is_sample=True,
        )
        blk = F.load_input(
            out,
            "blocklist",
            p.blocklist.model_dump(),
            expect_type="blocklist",
            consumer_is_sample=True,
        )
        units = list(F.iter_shards(reg.dir / "units"))
        _docs, self.held_items = RC.registry_exclusions(units)
        self.held_docs = {
            u["doc_id"] for u in units
        }  # 보존 문서 전체(어느 정책이든 등록된 문서) — 입력 쪽 제외와 같은 셈
        self.keys = {x["key"] for x in F.iter_shards(blk.dir / "derived")}
        self.all_chunks = [U.make_chunk(r, p.strata) for r in self.rows]
        U.attach_topics(self.all_chunks)  # 판 3.3 — 생성 때와 같은 주제 이름 재료
        self.chunk_by_id = {c.id: c for c in self.all_chunks}
        self.law_names = U.law_name_table(self.rows)
        self.bm25 = K.build_bm25((c.id, c.text) for c in self.all_chunks)
        self.pool = K.build_doc_pool(
            [(c.doc_id, c.text, c.stratum or "") for c in self.all_chunks if c.stratum],
            boundary_terms=tuple(p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS),
        )
        taken = (
            U.take_spread(self.all_chunks, p.limit, lambda c: c.stratum)
            if p.limit is not None
            else self.all_chunks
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
        self.covered, self.covered_stats = read_covered(cov_inputs, {c.doc_id for c in taken})
        self.has_covered = bool(cov_inputs)
        self.plans = U.plan_slots(p, taken, self.held_docs, self.covered, self.pool)
        self.slot_by_id = {su.id: su for pl in self.plans.values() for su in pl.slots}
        self.ctx = U.check_ctx(p, self.bm25, self.keys, self.law_names)
        self.taken_ids = [c.id for c in taken]


def post_items(
    d: Path, out: Path, p: QagenParams, siblings: dict[str, Path] | None = None
) -> list[F.Finding]:
    f: list[F.Finding] = []
    rows = RC.read_records(d, f)
    inp = Inputs(out, p)
    f += RC.record_checks(
        rows,
        held_docs={u for u in inp.held_docs},
        held_items=inp.held_items,
        chunk_docs={c.doc_id for c in inp.all_chunks},
    )
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    use_want = "pilot_only" if p.scope == "pilot" else "train"
    models: set[tuple[Any, Any]] = set()
    cov_iv: dict[str, list[tuple[int, int]]] = {}
    for c in inp.all_chunks:
        for ans in inp.covered.get(c.doc_id, ()):
            cov_iv.setdefault(c.id, []).extend(K.find_norm(c.text, ans))
    for r in rows:
        meta = r.get("meta") or {}
        g = meta.get("gen")
        if not isinstance(g, dict) or not (
            GEN_KEYS_REQUIRED <= set(g) <= GEN_KEYS_REQUIRED | GEN_KEYS_OPTIONAL
        ):
            f.append(
                _f(
                    "gen.fields",
                    f"{r.get('id')}: meta.gen 키가 어긋남 — {sorted(GEN_KEYS_REQUIRED ^ set(g or {}))}",
                )
            )
            continue
        if (
            any(v not in ("pass", "skip") for v in g["checks"].values())
            or g["use"] not in ("pilot_only", "train")
            or not set(g["flags"]) <= {"eval_similar", "covered_overlap"}
            or g["purpose"] != p.purpose
        ):
            f.append(
                _f("gen.fields", f"{r['id']}: checks·use·flags·purpose 값이 닫힌 목록 밖입니다")
            )
        if g["use"] != use_want:
            f.append(
                _f(
                    "gen.use_matches_scope",
                    f"{r['id']}: use {g['use']!r} ≠ scope {p.scope!r} 의 {use_want!r}",
                )
            )
        chunk = inp.chunk_by_id.get(g["unit_id"])
        if (
            chunk is None
            or chunk.sha256 != g["chunk_sha256"]
            or g["source_doc_id"] != chunk.doc_id
            or meta.get("source_doc_id") != chunk.doc_id
        ):
            f.append(
                _f(
                    "gen.unit_lineage",
                    f"{r['id']}: gen.unit_id {g['unit_id']!r} 가 조상 조각 산출의 레코드(같은 chunk_sha256)가 아닙니다",
                )
            )
            continue
        ans = g["answer"]
        final = (meta.get("qa") or {}).get("question", "")
        if g["source_doc_id"] in inp.held_docs or K.eval_hit(final, inp.keys):
            f.append(
                _f(
                    "gen.no_held_out",
                    f"{r['id']}: 보존 문서의 조각이거나 차단목록과 같은 줄이 있습니다",
                )
            )
        models.add((g["generator"]["name"], g["generator"]["served_model"]))
        # ── 정답 구간 처음부터 다시(qg.span_recompute)
        probs = K.verify_item(
            chunk.text,
            start=ans["start"],
            end=ans["end"],
            span=ans["span"],
            sent_start=ans["sentence_start"],
            sent_end=ans["sentence_end"],
            sentence=ans["sentence"],
            form=g["form"],
            kind=g["slot_rule"],
            options=g.get("options") or (),
            truth=g.get("truth"),
            swap=g.get("swap"),
            reject_in_evidence=p.qa_rules.reject_swap_value_in_evidence,
        )
        su = inp.slot_by_id.get(g["slot_id"])
        if su is None:
            probs.append("입력에서 다시 배정한 문항 자리에 이 자리가 없음(정답 자리는 코드가 정함)")
        else:
            s = su.slot
            if (s.form, s.start, s.end) != (g["form"], ans["start"], ans["end"]):
                probs.append("다시 배정한 자리의 꼴·구간이 레코드와 다름")
            if g.get("fact_id") != s.fact_id or g.get("bundle") != {
                "index": s.bundle,
                "size": s.bundle_size,
            }:
                probs.append("다시 배정한 사실 id·묶음 순번이 레코드와 다름")
            if [dict(o) for o in s.options] != [dict(o) for o in g.get("options", [])]:
                probs.append("다시 배정한 객관식 보기(순서 포함)가 레코드와 다름")
            if g["form"] == "truefalse" and (
                s.truth != g.get("truth")
                or (s.truth is False and s.swap_to != (g.get("swap") or {}).get("to"))
            ):
                probs.append("다시 배정한 참거짓 라벨·바꾼 값이 레코드와 다름")
            if g["form"] == "application":
                # 판 3.2 — 응용의 상황 값·정답 라벨은 코드가 정함: 레코드와 다시 배정한 것이 같고, 라벨이 규칙 값과 상황 값의 비교(`compare_holds`)와 맞아야 함
                app = g.get("application")
                if not app or app != s.extra.get("app"):
                    probs.append("다시 배정한 응용 상황 값·정답 라벨이 레코드와 다름")
                elif app["label"] != (
                    "예" if K.compare_holds(app["op"], app["x"], app["n"]) else "아니오"
                ):
                    probs.append("응용 정답 라벨이 규칙 값과 상황 값의 비교와 다름")
            msgs = r["messages"]
            if (
                msgs[0]["content"] != U.user_content(su, final)
                or msgs[-1]["content"] != U.assistant_content(su)
                or meta["qa"]["answer"] != U.assistant_content(su)
            ):
                probs.append("messages 가 정답·보기에서 다시 지은 것과 다름")
        if probs:
            f.append(_f("qg.span_recompute", f"{r['id']}: {'; '.join(probs)}"))
        # ── 교차 중복 — derive 가 이미 낸 답 구간과 같은 구간은 내지 않음(qagen.md §4.1 ②)
        if (ans["start"], ans["end"]) in cov_iv.get(g["unit_id"], []):
            f.append(
                _f(
                    "qg.no_cross_duplicate",
                    f"{r['id']}: derive 가 이미 낸 답 구간 [{ans['start']}, {ans['end']}) 과 같음 — 같은 (원천 문서, 답 구간)은 두 도구에서 나오지 않음",
                )
            )
        # ── C1 처음부터 다시(qg.recheck) — 같은 순수 함수
        if su is not None:
            text = final
            if g["form"] == "truefalse" and g.get("truth") is False and g.get("swap"):
                sw = K.swap_in_statement(
                    final,
                    g["swap"]["to"],
                    g["swap"]["from"],
                    fix_josa=su.slot.kind in K.TRUEFALSE_POOL_KINDS,
                )
                text = sw if sw else final
            checks, failed, _info = U.text_checks(inp.ctx, su, text, final)
            bad = [x for x in failed if x["check"] != "qg.dedup"]
            if bad:
                f.append(
                    _f(
                        "qg.recheck",
                        f"{r['id']}: 처음부터 다시 돌린 결정적 검사가 실패 — {[(x['check'], x['detail'][:60]) for x in bad]}",
                    )
                )
            again, cl = G.clean_generated(text, chunk.text)
            if cl or again != text.strip() or G.is_refusal(text) or G.is_empty_form(text):
                f.append(
                    _f(
                        "qg.recheck",
                        f"{r['id']}: 정리 규칙을 다시 돌리면 걸림(덧붙은 설명·상투어·거절·빈 양식) — {[c['kind'] for c in cl]}",
                    )
                )
    if len(models) > 1:
        f.append(
            _f("gen.single_model", f"한 산출물 안 생성 모델이 {len(models)} 개 — {sorted(models)}")
        )
    if ms.get("qagen.held_out_overlap_total") not in (0,):
        f.append(
            _f(
                "gen.no_held_out",
                f"measure qagen.held_out_overlap_total = {ms.get('qagen.held_out_overlap_total')!r} (0 이어야 함 — 파일럿에도)",
            )
        )
    ud = _units_dir(d, out, siblings)
    if ud is None or not (ud / "units.json").is_file():
        f.append(_f("qg.quotes_recheck", "형제 단위 장부(units)를 찾지 못했습니다"))
    else:
        uj, lines = read_units_dir(ud)
        by = {ln["unit_id"]: ln for ln in lines if ln.get("kind") == "slot"}
        gen_ids = sorted(
            ln["piece_ids"][0]
            for ln in lines
            if ln.get("kind") == "slot" and ln["status"] == "generated" and ln["piece_ids"]
        )
        if gen_ids != sorted(r["id"] for r in rows) or uj["counts"]["generated"] != len(
            [ln for ln in lines if ln["kind"] == "unit" and ln["status"] == "generated"]
        ):
            f.append(
                _f(
                    "qagen.ledger_closure",
                    "문항 산출의 레코드 id 가 단위 장부의 generated 자리의 piece_ids 와 다릅니다",
                )
            )
        if (uj["model"]["name"], uj["model"]["served_model"]) not in models and rows:
            f.append(_f("gen.single_model", "문항 산출의 생성 모델이 단위 장부의 모델과 다릅니다"))
        for r in rows:
            g = (r.get("meta") or {}).get("gen") or {}
            ln = by.get(g.get("slot_id"))
            chunk = inp.chunk_by_id.get(g.get("unit_id"))
            if ln is None or chunk is None:
                continue
            c2 = ln.get("c2") or {}
            qs = c2.get("quotes") or []
            if (
                ln["status"] != "generated"
                or not qs
                or any(not G.verify_quote(q["quote"], chunk.text)["found"] for q in qs)
                or c2.get("outcome") != "pass"
                or not (c2.get("roundtrip") or {}).get("match")
            ):
                f.append(
                    _f(
                        "qg.quotes_recheck",
                        f"{r['id']}: 판정 인용을 원문에서 다시 대조하니 없거나 비었거나, 왕복 답이 일치하지 않습니다",
                    )
                )
    for name in ("qagen.ledger", "qagen.chunk_ledger"):
        for x in F.ledger_closure_problems(ms.get(name)):
            f.append(_f("qagen.ledger_closure", f"{name}: {x}"))
    for x in F.no_absolute_paths_problems(d, out):
        f.append(_f("qagen.no_absolute_paths", x))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def post_units(
    d: Path, out: Path, p: QagenParams, siblings: dict[str, Path] | None = None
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
    chunk_lines = [ln for ln in lines if ln.get("kind") == "unit"]
    slot_lines = [ln for ln in lines if ln.get("kind") == "slot"]
    cnt = Counter(ln["status"] for ln in chunk_lines)
    if {k: cnt.get(k, 0) for k in STATUSES} != {k: uj["counts"].get(k, 0) for k in STATUSES}:
        f.append(_f("units.header", f"counts {uj['counts']} ≠ 조각 줄에서 센 값 {dict(cnt)}"))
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
    by_chunk: dict[str, list[dict[str, Any]]] = {}
    for ln in slot_lines:
        by_chunk.setdefault(ln.get("chunk_id"), []).append(ln)
    for ln in lines:
        if (
            not set(ln) >= UNIT_KEYS
            or ln["status"] not in STATUSES
            or ln["kind"] not in ("unit", "slot")
        ):
            f.append(_f("units.fields", f"{ln.get('id')}: 키·status·kind 가 어긋남"))
            continue
        if ln["kind"] == "unit":
            f += _chunk_line_problems(ln, by_chunk.get(ln["unit_id"], []))
            continue
        f += _slot_machine_problems(ln)
        cks = [k for a in ln["attempts"] for k in a.get("call_keys", [])]
        c2 = ln.get("c2") or {}
        cks += list(c2.get("call_keys", [])) + list(
            (c2.get("roundtrip") or {}).get("call_keys", [])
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
    inp = Inputs(out, p)
    cids = sorted(inp.taken_ids)
    if sorted(ln["unit_id"] for ln in chunk_lines) != cids:
        f.append(
            _f(
                "units.covers_input",
                f"입력 조각 {len(cids)} 개와 조각 줄 {len(chunk_lines)} 개가 다릅니다(조각마다 kind = unit 줄이 정확히 하나)",
            )
        )
    want_slots = sorted(su.id for pl in inp.plans.values() for su in pl.slots)
    if sorted(ln["unit_id"] for ln in slot_lines) != want_slots:
        f.append(
            _f(
                "units.covers_input",
                f"입력에서 다시 배정한 문항 자리 {len(want_slots)} 개와 자리 줄 {len(slot_lines)} 개가 다릅니다",
            )
        )
    f += secret_scan(d)
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    for nm, n_in in (("qagen.ledger", len(slot_lines)), ("qagen.chunk_ledger", len(chunk_lines))):
        for x in F.ledger_closure_problems(ms.get(nm)):
            f.append(_f("qagen.ledger_closure", f"{nm}: {x}"))
        if (ms.get(nm) or {}).get("in") != n_in:
            f.append(_f("qagen.ledger_closure", f"{nm}.in 이 단위 줄 수({n_in})와 다릅니다"))
    return f + F.common_postcheck(d, MEASURE_NAMES)


def _chunk_line_problems(ln: dict[str, Any], slots: list[dict[str, Any]]) -> list[F.Finding]:
    """조각 줄 ↔ 자리 줄(장부 두 층): 상태는 자리들의 상태에서 정해지고, 건너뜀은 자리가 없음."""
    uid = ln["id"]
    if ln["status"] == "skipped":
        if slots or ln["attempts"] or not ln["reasons"]:
            return [_f("units.fields", f"{uid}: skipped 인데 자리·시도가 있거나 이유가 없음")]
        return []
    if not slots:
        return [_f("units.fields", f"{uid}: skipped 가 아닌데 문항 자리 줄이 없음")]
    st, stage = U.chunk_status([(x["status"], x.get("stage")) for x in slots])
    probs: list[F.Finding] = []
    if (ln["status"], ln.get("stage")) != (st, stage):
        probs.append(
            _f(
                "units.fields",
                f"{uid}: 조각 상태 {ln['status']}/{ln.get('stage')} ≠ 자리들에서 정해지는 {st}/{stage}",
            )
        )
    if sorted(ln.get("slot_ids", [])) != sorted(x["unit_id"] for x in slots):
        probs.append(_f("units.fields", f"{uid}: slot_ids 가 자리 줄과 다름"))
    return probs


def _slot_machine_problems(ln: dict[str, Any]) -> list[F.Finding]:
    """상태 기계(생성 공통 §G3)가 자리 줄에서 그대로 읽힘 — 재시도 정확히 1회, C2 탈락 재시도 없음, 재시도분도 C2. 근접 중복(qg.dedup)은 C2 통과 뒤 묶음 단계에서 내려옴."""
    f: list[F.Finding] = []
    st, at, uid = ln["status"], ln["attempts"], ln["id"]
    if st == "skipped":
        return [_f("units.fields", f"{uid}: 문항 자리 줄은 skipped 일 수 없음")]
    if not 1 <= len(at) <= 2:
        return [_f("units.fields", f"{uid}: 시도 수 {len(at)}")]
    if len(at) == 2 and not at[0].get("c1_failed"):
        f.append(_f("units.fields", f"{uid}: 첫 시도가 C1 을 통과했는데 재시도가 있음"))
    if st == "gen_failed":
        return f
    last = at[-1]
    dedup = ln.get("reasons") == ["qg.dedup"]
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
    elif dedup:
        if ln.get("stage") != "c1" or (ln.get("c2") or {}).get("outcome") != "pass":
            f.append(
                _f("units.fields", f"{uid}: qg.dedup 탈락은 C2 를 통과한 뒤의 c1 탈락이어야 함")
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
        rt = (ln.get("c2") or {}).get("roundtrip")
        if ln["c2"].get("outcome") == "c2.roundtrip_mismatch" and (
            not rt or rt.get("match") or ln["c2"].get("call_keys")
        ):
            f.append(
                _f(
                    "units.fields",
                    f"{uid}: 왕복 불일치 탈락인데 왕복 기록이 없거나 판정 호출이 있음",
                )
            )
    else:
        f.append(_f("units.fields", f"{uid}: check_failed 인데 stage 가 c1|c2 가 아님"))
    return f


def postcheck(artifact_dir: Path, *, out: Path | None = None) -> list[F.Finding]:
    """개발 명령 `postcheck <산출물 디렉터리>` — 기존 산출물 단독 재검사(generate 의 items·units)."""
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
    p = QagenParams.model_validate(body["params"])
    if m["type"] == "synthetic_jsonl":
        return post_items(d, out, p)
    return post_units(d, out, p)
