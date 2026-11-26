# vendored from: packages/pmodel-gen/src/pmodel_gen/gencli.py
# sha256: b6e34776e0c68816ae851b007142f1be6a6dbe6a9499a374f718e06f5a346f4e
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""생성 명령 공통 틀(엔진 설계 §E2.3 `gencli`) — `generate`·`compare`·개발 명령 `postcheck` 의 틀과 시작 전 검사(`precheck`).

두 생성 도구(rephrase·qagen)의 `cli.py` 가 약 95% 같은 글로 갖던 `_run_generate`(입력 읽기·열쇠·끝점 0번 검사·실행·장부·measure 조립·단위 장부 머리·산출 확정)를 한 곳에 둔다.
도구는 `GenTool` 하나를 지어(자기 이름·파라미터 모델·묶음·산출 이름 + 아래 「도구 고유」 훅) `main(tool, argv)` 를 부른다. 훅이 하는 일은 단위 나누기·실행 환경 짓기·단위 장부 줄·도구 고유 measure·
산출 쪽 postcheck 뿐이다. 엔진은 도구 모듈·spine 을 import 하지 않는다 — 실행 틀(`_frame`)·manifest 사본은 `bound.F`·`bound.M`(도구가 `bind` 로 주입)로 닿는다(§E2.4).

흐름은 옛 두 `_run_generate` 의 순서 그대로다(장부·산출 바이트가 같아야 한다 — 재생 동등성 시험).
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import CLEAN_RULE, GENCORE_VERSION, cell_rank, gencore_tree
from . import factcheck as FC
from . import gencheck as GK
from . import packflow as PF
from .bound import F, M
from .canon import canonical, sha_hex
from .cleanup import think_leak
from .compare import precheck_arms
from .compare import run_compare as _run_compare
from .endpoint import PAIRED_ENDPOINT_ENV, EndpointInfo, endpoint_from_env, paired_choice
from .errors import AuthFailure, GenError, TransportFailure
from .fake import FakeKnobs
from .flow import UnitOutcome, run_units
from .ledger import CallCtx, CallLedger
from .measures import gen_measures, quantiles
from .output import commit_outcomes
from .pack import resolve_refs
from .transport import Engine, HttpEngine, replay_setup

#: 추적을 끄려고 지우는 환경 변수(생성 공통 §G4.3 — 끝점 밖으로 아무것도 보내지 않음)
TRACING_VARS = (
    "LANGSMITH_TRACING",
    "LANGCHAIN_TRACING_V2",
    "LANGSMITH_API_KEY",
    "LANGCHAIN_API_KEY",
)


@dataclass(frozen=True)
class HeldUnits:
    """보존 목록 줄(id_registry `units`) — 문서째 보존과 항목(조항) 단위 보존을 가른 것(gc-10).

    `GenTool.held_units = True` 인 도구만 `prepare` 의 보존 자리로 받는다(그 밖은 옛 문서 id 집합 — 바이트 같음).
    문서째 = `item_key` 가 null 인 단위(kind = doc·record — 정책 무관, mix `split.no_registered_docs` 와 같은 뜻),
    항목 = `item_key` 가 있는 단위(kind = item — 열쇠 문법은 생산자 계약)."""

    lines: tuple[Mapping[str, Any], ...] = ()

    @classmethod
    def from_lines(cls, rows: Any) -> HeldUnits:
        return cls(tuple(dict(r) for r in rows))

    @property
    def docs(self) -> frozenset[str]:
        """단위가 하나라도 있는 문서 id 전부(옛 `held` 집합과 같음 — 보수 쪽)."""
        return frozenset(str(u["doc_id"]) for u in self.lines)

    @property
    def whole_docs(self) -> frozenset[str]:
        """문서째 보존 문서 id(`item_key` 가 null 인 단위)."""
        return frozenset(str(u["doc_id"]) for u in self.lines if u.get("item_key") is None)

    @property
    def items(self) -> dict[str, frozenset[str]]:
        """문서 id → 항목 단위 열쇠 집합(`item_key` 가 있는 단위)."""
        out: dict[str, set[str]] = {}
        for u in self.lines:
            if u.get("item_key") is not None:
                out.setdefault(str(u["doc_id"]), set()).add(str(u["item_key"]))
        return {k: frozenset(v) for k, v in sorted(out.items())}


def held_of(tool: GenTool, reg: Any) -> tuple[set[str], HeldUnits | None]:
    """보존 목록 읽기 — (옛 문서 id 집합, 줄 묶음). 줄 묶음은 `tool.held_units` 일 때만(gc-10)."""
    if reg is None:
        return set(), (HeldUnits() if tool.held_units else None)
    rows = list(F.iter_shards(reg.dir / "units"))
    held = {u["doc_id"] for u in rows}
    return held, (HeldUnits.from_lines(rows) if tool.held_units else None)


@dataclass
class Prepared:
    """도구가 입력에서 지은 실행 재료 — 단위(자리) 목록·생성 전에 이미 건너뛴 단위·표본 계수·실행 환경 짓기."""

    units: list[Any]
    skipped: list[UnitOutcome]
    units_taken: int  #: 표본 머리 `units_taken`
    n_input: int  #: 표본 머리 `units_in`(입력 조각 수)
    make_env: Callable[
        [CallLedger, int], Any
    ]  #: (생성 모델 호출 장부, 서빙 최대 길이) → 도구 RunEnv
    state: Any = None  #: 도구 훅끼리 주고받는 자리(조각 배정표 등)
    #: 생성 범위 고르기 계수(gc-11 `selection.Selection`) — 도구가 `[measures]` 에 `<도구>.selection` 을 선언했으면 엔진이 그 값을 채움
    selection: Any = None


@dataclass
class RunCtx:
    """한 번의 `generate` 실행에서 도구 훅이 읽는 모든 것."""

    p: Any
    env: Any
    prepared: Prepared
    chunks: Any
    registry: Any
    blocklist: Any
    extras: list[tuple[str, Any]]
    reuse: Any
    held: set[str]
    keys: set[str]
    outcomes: list[UnitOutcome]  #: 단위 id 순(건너뛴 단위 포함)
    calls: list[dict[str, Any]]  #: 호출 기록(unit_id·attempt·칸·turn 순)
    all_counts: Counter[str]
    records: list[dict[str, Any]]  #: 채택분 산출 레코드(id 순)
    probe: dict[str, Any] | None
    facts: dict[str, Any]
    judge_facts: dict[str, Any] | None
    wall: float
    t0: float
    t_read: float
    rss_read: float
    endpoint: EndpointInfo
    unit_by_id: dict[str, Any] = field(default_factory=dict)
    state: dict[str, Any] = field(
        default_factory=dict
    )  #: 훅이 `ledger_lines` → `measures` 로 넘기는 값
    held_units: HeldUnits | None = None  #: 보존 목록 줄(`GenTool.held_units` 일 때만 — gc-10)
    concurrency: int | None = (
        None  #: 실제로 쓴 동시 단위 수(gc-11 — 파라미터 concurrency, 없으면 끝점 표 값)
    )

    @property
    def units(self) -> list[Any]:
        return self.prepared.units


@dataclass
class GenTool:
    """생성 도구 하나의 맥락 — 엔진 틀(`main`·`run_generate`·`precheck`)이 도구에서 받는 값과 훅."""

    name: str
    version: str
    contract_version: int
    params_cls: Any
    cache_ignore: tuple[str, ...]
    outdated: Mapping[str, str]
    meaning: Mapping[str, Any]
    errors: Mapping[str, Any]
    pack: Callable[[], Any]  #: 묶음 읽기(`Pack`)
    registry: Callable[
        [], Any
    ]  #: 플러그인 등록표(늦게 가져옴 — 등록은 도구 `plugins` import 때 일어남)
    pack_dir: Path
    pack_output: tuple[str, str]  #: (산출 타입, 산출 역할) — tool.toml produces 와 같아야 함
    out_role: str  #: 산출 역할 이름(`pieces`·`items`)
    out_dir: str  #: 산출 폴더 이름(`documents`·`records`)
    out_name: str  #: 기본 산출 이름
    units_name: str  #: 기본 단위 장부 이름
    units_head: set[str]  #: 단위 장부 머리가 갖춰야 할 키
    check_prefix: str  #: 검사 id 앞머리(`rp`·`qg`)
    unit_label: str  #: 「각 ○○ 첫 생성 호출」 문안의 ○○
    measure_names: Sequence[str]
    params_for: Callable[[Any, str, str], dict[str, Any]]
    engine_versions: Callable[[str, str], dict[str, str]]
    prepare: Callable[[Any, Any, set[str], set[str], list[tuple[str, Any]]], Prepared]
    runtime_of: Callable[[Any, Any], Any]  #: (env, engine) → `PackRuntime`
    fake_engine: Callable[[Any, str], Engine]  #: (FakeKnobs, served_model) → 가짜 엔진
    ledger_lines: Callable[[RunCtx], tuple[list[dict[str, Any]], dict[str, int]]]
    measures: Callable[[RunCtx, dict[str, Any]], None]
    held_overlap: Callable[[RunCtx], tuple[int, int]]  #: (보존 문서 겹침, 차단목록 겹침)
    gen_skill_names: Callable[[Any], list[str]]  #: 단위 → 생성 칸 skill 이름
    judge_skill_names: Callable[[Any], list[str]]
    gen_tools: Callable[[Any, Any], Sequence[Any]]
    judge_tools: Callable[[Any, Any, Any], Sequence[Any]]
    prompt_ids: Callable[[], list[dict[str, str]]]
    post_out: Callable[[Path, Path, Any, Mapping[str, Path] | None], list[Any]]
    post_units: Callable[[Path, Path, Any, Mapping[str, Path] | None], list[Any]]
    validate: Callable[[Mapping[str, Any], str], tuple[Any, list[Any]]]
    postcheck: Callable[..., list[Any]]
    skills_check: Callable[[Path], list[Any]]  #: skill 읽힘·판 올림 검사(skill 이름 목록은 도구 것)
    toolspec_main: Callable[[list[str]], int]
    #: 선택 훅
    extra_inputs: Callable[[Any, Path], list[tuple[str, Any]]] = lambda _p, _out: []
    extra_findings: Callable[[Any, Path, list[tuple[str, Any]], Any], list[Any]] = (
        lambda _p, _out, _ex, _ch: []
    )
    after_run: Callable[[list[UnitOutcome], dict[str, Any]], None] = lambda _res, _by_id: None
    retry_label: Callable[[Any], str] = lambda _p: "c1_once"
    extra_header: Callable[[Any], dict[str, Any]] = lambda _env: {}
    setup_exclude: tuple[
        str, ...
    ] = ()  #: 설정 지문(`setup_params_sha256`)에서 더 뺄 파라미터(입력 참조 따위)
    engine_factory: Callable[[], Any] | None = (
        None  #: 시험이 끝점 없이 끝점 검사를 돌리는 자리(호출 때 값을 읽음)
    )
    compare_enabled: bool = False
    #: 판정 방식 비교 명령 셋(엔진 설계 §E9.10) — `audit_import`(개발 묶음 반입)·`rejudge`(판정만 다시)·`judge_compare`(갈래 비교)
    audit_enabled: bool = False
    rejudge_enabled: bool = False
    #: 감사 시트 꼴(audit_import) — 두 도구가 섞인 폴더의 도구 몫 표지(`rp`·`qa`)와, 표지 없이 섞인 폴더(audit5)에서 열쇠 `task` 칸 값(GE80)
    audit_marker: str = ""
    audit_task: str = ""
    #: 도구 훅 — 감사 판 하나의 시트·열쇠·라벨 줄을 도구 꼴로 읽어 행·라벨로(`audit.AuditHooks` 꼴 — audit.py 머리 설명)
    audit_hooks: Any = None
    #: rejudge — 판정 탭이 지나가야 하는 호출 칸(`rejudge.base_judge_covered` — 호출 장부 cell 값 그대로, GE79)
    judge_cells: tuple[str, ...] = ("judge", "probe")
    #: rejudge — 개발 묶음 전용 항목의 판정 입력을 짓는 도구 훅(행 → 단위·배정·판정 받을 글 — rejudge.py 머리 설명, GE54)
    judge_candidate_of: Callable[..., Any] | None = None
    #: 보존 목록 줄을 `prepare` 에 넘김(gc-10) — 참이면 `prepare` 의 셋째 인자가 `HeldUnits`(문서째·항목 단위를 가름), 거짓(기본)이면 옛 문서 id 집합
    held_units: bool = False
    #: 주 입력(gc-13 — 자리가 조각이 아니라 문서인 생성기, casegen 계약 §14.3 ①): (역할 = 파라미터 이름, 산출 타입). 기본은 옛 동작(조각 `chunks`: source_chunks)
    main_input: tuple[str, str] = ("chunks", "source_chunks")
    #: 주 입력이 조각 산출이면 시작 전 검사 `inputs.chunks_lineage`(chunks.json 의 rule_digest)를 봄 — 문서 입력 생성기는 거짓
    main_lineage: bool = True
    #: 표본 measure 의 단위 이름(`sample_measures(by=…)`) — 기본 「조각」
    input_label: str = "조각"


# ───────────────────────────── 공통 보조 ─────────────────────────────


def base_params_for(p: Any, used: Sequence[str], command: str, engine: str) -> dict[str, Any]:
    """명령이 쓰는 파라미터 키만(없는 값 제외) + 모델 항목의 새 칸(`request_fields`·`reasoning_channel`·`name`·`use`)이 비면 지워 옛 params_hash(= 파생 열쇠)를 그대로 둠 + generate 면 엔진 이름."""
    full = p.model_dump(mode="json")
    d = {k: full[k] for k in used if full.get(k) is not None}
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


def base_engine_versions(
    engine: str,
    harness: str,
    *,
    pack: Any,
    early: Mapping[str, str] | None = None,
    late: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """산출 정체(`engine_versions`) — 공통 칸(zstandard·엔진 판·사실 검사 판·엔진 사본 지문·묶음 id@판·httpx)에 도구 고유 판을 `early`(사실 검사 판 뒤)·`late`(묶음 뒤)로 끼움.
    `harness` 는 옛 시그니처를 그대로 받음(값은 안 씀)."""
    del harness
    import importlib.metadata as md  # noqa: PLC0415

    out = {
        "zstandard": F.zstandard.__version__,
        "gencore": GENCORE_VERSION,
        "factcheck": FC.CHECKER_VERSION,
        **dict(early or {}),
    }
    tree = gencore_tree()
    if tree:  # 엔진 사본 지문 — 정본 판 이름(gencore)만으로는 같은 판의 다른 바이트를 못 가름(엔진 설계 §E7.3)
        out["gencore_tree"] = tree
    out["pack"] = (
        f"{pack.id}@{pack.version}"  # 묶음 id@판 — 묶음 파일 자체는 소스 지문(source_digest)이 덮음
    )
    out.update(dict(late or {}))
    for name in ["httpx"] if engine == "openai_http" else []:
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            out[name] = "?"
    return out


def judge_model_measure(env: Any, p: Any) -> dict[str, Any]:
    """`<도구>.judge_model` — 2차 판정(왕복·망침 표본 포함) 칸을 어느 모델이 맡았나. 같은 모델이 판정하면 paired = false 이고 이름·서빙 id 가 생성 모델과 같다(교차 판정 = true)."""
    assert p.model is not None
    ji = env.judge_identity()
    return {
        "paired": ji is not None,
        "name": ji["name"] if ji else p.model.name,
        "served_model": ji["served_model"] if ji else env.ledger.served_model,
    }


async def endpoint_probes(
    env: Any, engine: Engine, harness: str, *, role: str = "gen"
) -> dict[str, Any]:
    """생성 공통 §G15.4 의 호출형 0번 검사 — 고정 요청 셋(생각 끄기·도구 호출·구조 출력). 같은 호출 장부를 지나 기록·캐시된다(cell = probe, unit_id = null).
    role = judge 면 교차 판정 모델(판 2.5)의 끝점·장부·요청 몸통으로 같은 검사를 함. 추론을 따로 칸에 내는 모델(gpt-oss)은 생각을 끌 수 없어 `think_off` 가 null(해당 없음)이고
    그 칸이 차 있어도 거절하지 않는다(본문에 생각이 섞였는지는 C1 think_leak 이 봄) — 추론 몫 때문에 답 토큰 상한을 넉넉히 잡는다."""
    from .cells.judge import JUDGE_SAMPLING  # noqa: PLC0415

    ledger = env.ledger if role == "gen" else env.jledger
    ex = env.extra_body if role == "gen" else env.judge_extra_body
    sep = env.separate_channel if role == "gen" else env.judge_separate_channel
    ctx = CallCtx(None, None, 0, "probe", "")
    base = {
        "model": ledger.served_model,
        "tool_choice": None,
        "response_format": None,
        "sampling": dict(JUDGE_SAMPLING, max_tokens=1024 if sep else 64),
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
        think_off = None if not think_leak([r0.raw], "", separate_channel=True) else False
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
        json.loads(r2.raw["choices"][0]["message"].get("content") or "")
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
        raise GenError(
            "thinking_not_off",
            (
                "추론을 따로 칸에 내는 모델로 선언됐는데 본문에 <think> 꼴 표지가 섞여 나옵니다"
                if sep
                else "생각 끄기 요청에도 끝점이 추론 글을 돌려줍니다"
            ),
            "endpoint.think_off",
        )
    if harness == "agent" and not tool_calls:
        raise GenError(
            "endpoint_no_tool_calls", "끝점이 도구 호출을 돌려주지 않습니다", "endpoint.tool_calls"
        )
    return facts


def units_header(
    tool: GenTool,
    ctx: RunCtx,
    counts: dict[str, int],
    skills_used: dict[str, Any],
    jskills_used: dict[str, Any],
    inputs: list[dict[str, str]],
) -> dict[str, Any]:
    """`units.json` 머리 — 실행 정체(모델·끝점·하네스·skill·도구·프롬프트·검사기·묶음·플러그인·엔진 사본·설정 지문·계수·끝점 0번 검사)."""
    p, env = ctx.p, ctx.env
    assert p.model is not None
    sample_unit = ctx.units[0] if ctx.units else None
    allowed = p.model.license in p.training_licenses
    excluded = (
        "model",
        "sampling",
        "engine",
        "limit",
        "log_level",
        "num_workers",
        "chunks",
        tool.main_input[0],
        "registry",
        "blocklist",
        "eval_index",
        "reuse",
        *tool.setup_exclude,
    )
    setup_params = {
        k: v for k, v in tool.params_for(p, "generate", "x").items() if k not in excluded
    }
    tool_descs: dict[str, str] = {}
    jt: dict[str, str] = {}
    if sample_unit is not None:
        for t in tool.gen_tools(env, sample_unit):
            tool_descs[t.name] = t.schema_sha256()
        jt = {t.name: t.schema_sha256() for t in tool.judge_tools(env, sample_unit, None)}
    return {
        "tool": tool.name,
        "contract_version": tool.contract_version,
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
        "endpoint": ctx.facts,
        **(
            {"judge_model": {**env.judge_identity(), "endpoint": ctx.judge_facts or None}}
            if env.paired
            else {}
        ),
        "harness": {
            **env.harness_identity(),
            "agent_max_model_calls": p.agent_max_model_calls,
            "judge_max_model_calls": p.judge_max_model_calls,
            **({"judge_max_tokens": p.judge_max_tokens} if p.judge_max_tokens is not None else {}),
            "self_check_tool": getattr(
                p, "self_check_tool", None
            ),  # 생성 칸 도구가 없는 생성기(sftgen)는 칸 자체가 없음(gc-9)
            "retry": tool.retry_label(p),
        },
        "skills": [s.descriptor() for _n, s in sorted(skills_used.items())],
        "judge_skills": [s.descriptor() for _n, s in sorted(jskills_used.items())],
        "tools": [{"name": n, "schema_sha256": h} for n, h in sorted(tool_descs.items())],
        "judge_tools": [{"name": n, "schema_sha256": h} for n, h in sorted(jt.items())],
        "prompt_ids": tool.prompt_ids(),
        "sampling": p.sampling[p.model.name].model_dump() if p.sampling else None,
        "checker_version": env.checker_version(),
        "pack": {**tool.pack().identity(), "check_digest": tool.pack().check_digest},
        "plugins": {
            "request": env.resolved().request_descriptors(),
            "check": env.resolved().check_descriptors(),
        },
        **tool.extra_header(env),
        "gencore": env.gencore_identity(),
        "cleanup_rule": CLEAN_RULE,
        "numnorm": FC.NUMNORM,
        "inputs": inputs,
        "setup_params_sha256": sha_hex(canonical(setup_params)),
        "counts": counts,
        "probes": (ctx.probe or {}).get("items", []),
    }


def common_measures(tool: GenTool, ctx: RunCtx, m: dict[str, Any]) -> None:
    """두 도구가 같은 글로 갖던 measure — 모델·묶음·판정 감도·첫 호출 길이·끝점·검사별 수·평가 대조·보존 겹침·상태 손실 장부. 도구 고유 measure(`tool.measures`)는 이 다음에 얹음."""
    pre, p, env, outcomes, calls = tool.name, ctx.p, ctx.env, ctx.outcomes, ctx.calls
    m.update(
        gen_measures(
            pre,
            outcomes,
            calls,
            wall=ctx.wall,
            ledger_counts=ctx.all_counts,
            concurrency=ctx.concurrency or ctx.endpoint.max_concurrency,
        )
    )
    m[f"{pre}.judge_model"] = judge_model_measure(env, p)
    if f"{pre}.selection" in m:  # 생성 범위 고르기(gc-11) — 선언한 도구만
        sel = ctx.prepared.selection
        m[f"{pre}.selection"] = None if sel is None else sel.measure()
    m[f"{pre}.pack"] = {**tool.pack().identity(), "check_digest": tool.pack().check_digest}
    m[f"{pre}.judge_probe"] = (
        None if ctx.probe is None else {k: v for k, v in ctx.probe.items() if k != "items"}
    )
    tool.measures(ctx, m)
    steps = (tool.pack().decl["flow"].get("generate") or {}).get("steps") or [{"name": ""}]
    on = [
        st
        for st in ((resolve_refs(tool.pack(), p).get("flow") or {}).get("generate") or {}).get(
            "steps"
        )
        or steps
        if st.get("when") is not False
    ] or steps  # gc-15: 파라미터로 끈 단계는 첫 단계가 아님(끈 단계가 없으면 옛 셈 그대로)
    first_cell = (
        "gen" if len(steps) == 1 else f"gen.{on[0]['name']}"
    )  # 여러 단계 묶음은 (켜진) 첫 단계 칸(gc-9)
    first_prompt = [
        int((r["response"]["raw"].get("usage") or {}).get("prompt_tokens") or 0)
        for r in calls
        if r["cell"] == first_cell and r["turn"] == 0 and r["attempt"] == 0
    ]
    m[f"{pre}.chunk_tokens"] = {
        **quantiles(first_prompt),
        "max": max(first_prompt) if first_prompt else None,
        "basis": f"각 {tool.unit_label} 첫 생성 호출의 prompt_tokens(틀 토큰을 빼지 않음)",
    }
    m[f"{pre}.models_used"] = len({r["request"]["model"] for r in calls})
    m[f"{pre}.endpoint"] = ctx.facts
    chk: dict[str, dict[str, int]] = {}
    for o in outcomes:
        for a in o.attempts:
            for cid, st in a.get("c1", {}).items():
                if st != "skip":
                    c = chk.setdefault(cid, {"run": 0, "failed": 0})
                    c["run"] += 1
                    c["failed"] += st == "fail"
    m[f"{pre}.checks"] = dict(sorted(chk.items()))
    eval_id = f"{tool.check_prefix}.eval_match"
    ev_fail = sum(
        1
        for o in outcomes
        for a in o.attempts
        for f in a.get("c1_failed", [])
        if f["check"] == eval_id
    )
    m[f"{pre}.eval"] = {
        "match_dropped": ev_fail,
        "similar_flagged": None,
        "index": None if ctx.blocklist is None or p.eval_index is None else "present",
    }
    over_docs, over_eval = tool.held_overlap(ctx)
    m[f"{pre}.held_out_overlap"] = {"doc": over_docs, "eval_match": over_eval}
    m[f"{pre}.held_out_overlap_total"] = over_docs + over_eval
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
    m[f"{pre}.ledger"] = {
        "in": len(outcomes),
        "out": sum(1 for o in outcomes if o.status == "generated"),
        "dropped": dict(sorted(drop.items())),
    }


# ───────────────────────────── generate ─────────────────────────────


def run_generate(
    tool: GenTool,
    *,
    raw: dict[str, Any],
    out: Path,
    bundle: dict[str, Any],
    argv: list[str],
    t0: float,
) -> dict[str, Any]:
    p = tool.params_cls.model_validate(raw)
    main_role, main_type = tool.main_input
    main_ref = getattr(p, main_role)
    assert p.model is not None and main_ref is not None
    eng = p.engine
    params = tool.params_for(p, "generate", eng)
    s = p.limit is not None
    chunks = F.load_input(
        out, main_role, main_ref.model_dump(), expect_type=main_type, consumer_is_sample=s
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
    extras = tool.extra_inputs(p, out)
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
    base_parents: list[tuple[str, Any]] = [(main_role, chunks)] + [
        (r, i) for r, i in (("registry", reg), ("blocklist", blk)) if i is not None
    ]
    base_parents += extras
    if reuse is not None:
        base_parents.append(("reuse", reuse))
    parents_p = [{"role": r, "content_id": i.content_id} for r, i in base_parents]
    parents_u = [{"role": main_role, "content_id": chunks.content_id}]
    body_p = F.resolved_body(
        role=tool.out_role, command="generate", params=params, cache_ignore=tool.cache_ignore
    )
    body_u = F.resolved_body(
        role="units", command="generate", params=params, cache_ignore=tool.cache_ignore
    )
    versions = tool.engine_versions(eng, p.harness)
    common = {
        "engine": eng,
        "engine_versions": versions,
        "contract_version": tool.contract_version,
        "source_digest": M.tree_digest([F.SRC_DIR, tool.pack_dir], F.ROOT),
        "seed": p.seed,
    }

    def key_of(body: dict[str, Any], parents: list[dict[str, str]]) -> str:
        return M.derivation_key(  # type: ignore[no-any-return]
            parents=parents,
            params_hash=M.params_hash(body["params"]),
            resolved_config_sha256=M.resolved_config_sha256(body=body),
            tool=tool.name,
            tool_version=tool.version,
            image_digest=None,
            tokenizer_line=None,
            chat_line=None,
            **common,
        )

    key_p, key_u = key_of(body_p, parents_p), key_of(body_u, parents_u)
    name_p = str((bundle.get("outputs") or {}).get(tool.out_role) or tool.out_name)
    name_u = str((bundle.get("outputs") or {}).get("units") or tool.units_name)
    hit_p = F.cached(out, key_p, name_p)
    hit_u = F.cached(out, key_u, name_u)
    if hit_p is not None and hit_u is not None:
        return {
            tool.out_role: hit_p.relative_to(out).as_posix(),
            "units": hit_u.relative_to(out).as_posix(),
            "cached": {tool.out_role: True, "units": True},
        }
    t_read, rss_read = time.monotonic(), F.peak_rss_mb()
    held, held_units = held_of(tool, reg)
    keys: set[str] = set()
    if blk is not None:
        keys = {d["key"] for d in F.iter_shards(blk.dir / "derived")}
    prepared = tool.prepare(p, chunks, held_units if held_units is not None else held, keys, extras)
    units = prepared.units
    sample = (
        {"limit": p.limit, "units_in": prepared.n_input, "units_taken": prepared.units_taken}
        if p.limit is not None
        else None
    )
    reuse_calls = GK.read_calls(reuse.dir) if reuse is not None else {}
    replay = None
    if (
        eng == "replay"
    ):  # 장부 재생(엔진 설계 §E2.5) — 끝점 사실은 기준 장부 units.json 에서 읽고 env·네트워크는 쓰지 않음
        assert reuse is not None  # precheck replay.reuse_present 가 보장
        replay = replay_setup(
            reuse.dir,
            want_judge=paired_choice(p.model.name, p.paired_models, p.paired_model_specs)
            is not None,
            replayed_from=reuse.content_id,
        )
    endpoint = (
        replay.endpoint
        if replay is not None
        else endpoint_from_env()
        if eng == "openai_http"
        else EndpointInfo("fake://", "FAKE_KEY", "fake-model", 32768, 4)
    )
    engine = (
        replay.engine
        if replay is not None
        else tool.fake_engine(FakeKnobs.from_env(), endpoint.model)
        if eng == "fake"
        else HttpEngine(endpoint, http_retries=p.http_retries)
    )
    partial = out / "_partial" / key_u.split(":", 1)[-1] / "calls"
    ledger = CallLedger(
        engine,
        tool=tool.name,
        base_seed=p.seed,
        served_model=endpoint.model,
        model_name=p.model.name,
        partial_dir=partial,
        reuse_calls=reuse_calls,
        abort_after=p.abort_after_consecutive_failures,
    )
    env = prepared.make_env(ledger, endpoint.max_len)
    # 교차 판정(판 2.5) — 이 run 의 모델이 paired_models 의 열쇠이면 2차 판정·(왕복·)망침 표본 칸 전부를 판정 모델 끝점으로(자기 호출 장부·동시성). 생성·1차 재시도는 그대로
    pc = paired_choice(p.model.name, p.paired_models, p.paired_model_specs)
    jengine: Engine | None = None
    if pc is not None:
        jname, jspec = pc
        jendpoint = (
            replay.judge_endpoint
            if replay is not None
            else endpoint_from_env(var=PAIRED_ENDPOINT_ENV)
            if eng == "openai_http"
            else EndpointInfo("fake://", "FAKE_KEY", f"fake-judge-{jname}", 32768, 4)
        )
        jengine = (
            replay.judge_engine
            if replay is not None
            else tool.fake_engine(FakeKnobs.from_env(), jendpoint.model)
            if eng == "fake"
            else HttpEngine(jendpoint, http_retries=p.http_retries)
        )
        env.judge_ledger = CallLedger(
            jengine,
            tool=tool.name,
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
    rt = tool.runtime_of(env, engine)
    conc = getattr(p, "concurrency", None) or endpoint.max_concurrency

    async def probe_one(role: str, eng_: Engine, ep: EndpointInfo, item: str) -> dict[str, Any]:
        try:
            facts = await endpoint_probes(env, eng_, p.harness, role=role)
        except TransportFailure as e:
            raise GenError(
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
            raise GenError(
                "endpoint_model_mismatch",
                f"{'판정 모델 ' if role == 'judge' else ''}끝점이 서빙하는 모델 {facts['served_model']!r}·{facts['max_model_len']} 이 끝점 표 {ep.model!r}·{ep.max_len} 와 다릅니다",
                item,
            )
        return facts

    async def main() -> tuple[list[UnitOutcome], dict[str, Any] | None, dict[str, Any]]:
        try:
            facts = await probe_one("gen", engine, endpoint, "endpoint.model_matches")
            if jengine is not None:
                judge_facts_box.update(
                    await probe_one("judge", jengine, jendpoint, "endpoint.paired_model_matches")
                )
            res = await run_units(units, lambda u: PF.run_pack_unit(rt, u), concurrency=conc)
            tool.after_run(res, unit_by_id)
            probe = await PF.run_pack_probes(rt, unit_by_id, res)
        finally:
            await engine.close()
            if jengine is not None:
                await jengine.close()
        return res, probe, facts

    t_run = time.monotonic()
    try:
        done, probe, facts = asyncio.run(main())
    except AuthFailure as e:
        raise F.Fail(
            "endpoint_auth_failed", f"끝점이 인증을 거부했습니다: {e}", "endpoint.key_present"
        ) from e
    except GenError as e:
        raise F.Fail(e.error, e.message, e.item) from e
    wall = time.monotonic() - t_run
    outcomes = sorted([*done, *prepared.skipped], key=lambda o: o.unit_id)

    # ── 산출 레코드(채택분) — 레코드는 `record` 플러그인이 엔진 흐름 끝에서 지어 `o.records` 에 있음
    records: list[dict[str, Any]] = []
    for o in outcomes:
        if o.status == "generated":
            records.extend(o.records)
    records.sort(key=lambda r: r["id"])

    all_records = [*ledger.records, *(env.judge_ledger.records if env.paired else [])]
    all_counts: Counter[str] = Counter(ledger.counts)
    if env.paired:
        all_counts.update(env.judge_ledger.counts)
    calls = sorted(
        all_records,
        key=lambda r: (
            str(r["unit_id"] or ""),
            r["attempt"],
            cell_rank(r["cell"]),
            r["turn"],
            r["call_key"],
        ),
    )
    ctx = RunCtx(
        p=p,
        env=env,
        prepared=prepared,
        chunks=chunks,
        registry=reg,
        blocklist=blk,
        extras=extras,
        reuse=reuse,
        held=held,
        keys=keys,
        held_units=held_units,
        outcomes=outcomes,
        calls=calls,
        all_counts=all_counts,
        records=records,
        probe=probe,
        facts=facts,
        judge_facts=judge_facts_box or None,
        wall=wall,
        t0=t0,
        t_read=t_read,
        rss_read=rss_read,
        endpoint=endpoint,
        unit_by_id=unit_by_id,
        concurrency=conc,
    )
    unit_lines, counts = tool.ledger_lines(ctx)

    # ── measures
    m: dict[str, Any] = dict.fromkeys(tool.measure_names)
    common_measures(tool, ctx, m)
    m.update(
        F.sample_measures(
            prefix=tool.name,
            sample=sample,
            inputs=[chunks],
            by=tool.input_label,
            memory_rule="holds_units",
            t0=t0,
            fixed_seconds=round(t_read - t0, 3),
            fixed_rss_mb=rss_read,
            by_from_upstream=True,
        )
    )
    m[f"{tool.name}.calls"] = {**m[f"{tool.name}.calls"], "sent": all_counts.get("sent", 0)}

    skills_used = {n: env.skill(n) for u in units for n in tool.gen_skill_names(u)}
    jskills_used = {n: env.skill(n) for u in units for n in tool.judge_skill_names(u)}
    inputs_doc = [{"role": main_role, "content_id": chunks.content_id}] + [
        {"role": r, "content_id": i.content_id}
        for r, i in (("registry", reg), ("blocklist", blk))
        if i is not None
    ]
    inputs_doc += [{"role": r, "content_id": i.content_id} for r, i in extras]
    if reuse is not None:
        inputs_doc.append({"role": "reuse", "content_id": reuse.content_id})
    units_doc = units_header(tool, ctx, counts, skills_used, jskills_used, inputs_doc)

    if replay is not None:  # 재생 run 표지 — 어느 기준 장부를 재생했나(엔진 설계 §E2.5)
        units_doc["replayed_from"] = replay.replayed_from

    def write_out(d: Path) -> None:
        F.write_sharded(d / tool.out_dir, records)

    def write_units(d: Path) -> None:
        F.write_json(d / "units.json", units_doc)
        F.write_sharded(d / "units", unit_lines, 5000)
        F.write_sharded(d / "calls", calls, 400)

    rights_p = F.rights_min([chunks.manifest])
    specs = [
        {
            "role": tool.out_role,
            "type": tool.pack().decl["output"]["type"],
            "name": name_p,
            "body": body_p,
            "parents": parents_p,
            "rights": rights_p,
            "write": write_out,
            "key": key_p,
            "measures": m,
            "postcheck": lambda d, sib: tool.post_out(d, out, p, sib),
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
            "postcheck": lambda d, sib: tool.post_units(d, out, p, sib),
        },
    ]
    done_paths = commit_outcomes(
        out,
        specs,
        ledger_tool=tool.name,
        tool_version=tool.version,
        contract_version=tool.contract_version,
        engine={"name": engine.name, "versions": versions},
        argv=argv,
        bundle=bundle,
        command="generate",
        ignored={k: raw[k] for k in tool.cache_ignore if k in raw},
        meaning=tool.meaning,
    )
    for k in (key_u.split(":", 1)[-1],):
        shutil.rmtree(out / "_partial" / k, ignore_errors=True)
    return {
        tool.out_role: done_paths[tool.out_role].relative_to(out).as_posix(),
        "units": done_paths["units"].relative_to(out).as_posix(),
        "cached": {tool.out_role: False, "units": False},
    }


# ───────────────────────────── precheck · 개발 명령 · main ─────────────────────────────


def precheck(tool: GenTool, command: str, raw: dict[str, Any], out: Path) -> list[Any]:
    """시작 전 전수 조사 — 파라미터(도구 `validate`) → 입력·폐기·권리·(generate)프록시·skill·묶음·재생·끝점 | (compare)갈래 장부 같은 조건 → 산출 폴더."""
    p, f = tool.validate(raw, command)
    if p is None:
        return f
    out = Path(out)
    if command == "generate":
        f = GK.generate_precheck(tool, p, out, f)
    elif command == "audit_import":
        from . import audit as AU  # noqa: PLC0415 — 명령을 연 도구만 읽음

        f = AU.audit_precheck(tool, p, out, f)
    elif command == "rejudge":
        from . import rejudge as RJ  # noqa: PLC0415

        f = RJ.rejudge_precheck(tool, p, out, f)
    elif command == "judge_compare":
        from . import judgecmp as JC  # noqa: PLC0415

        f = JC.judge_compare_precheck(tool, p, out, f)
    else:
        ins: list[Any] = []
        try:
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
            auds = [
                F.load_input(
                    out,
                    f"audits[{i}]",
                    r.model_dump(),
                    expect_type="gen_audit",
                    consumer_is_sample=True,
                )
                for i, r in enumerate(getattr(p, "audits", None) or [])
            ]
        except F.Fail as e:
            return f + e.findings
        for why in F.revoked_problems(out, [i.content_id for i in [*ins, *auds]]):
            f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
        if auds:  # 짝 라벨 개발 묶음(GE84) — 소비자 경계 재검사(GE86)
            from . import audit as AU  # noqa: PLC0415

            for a in auds:
                for why in AU.dev_audit_boundary_problems(a.dir):
                    f.append(
                        F.Finding("inputs.boundary_recheck", "input_invalid", f"{a.ref}: {why}")
                    )
        f += precheck_arms(ins)
    why = F.output_writable_problem(out)
    if why:
        f.append(F.Finding("output.dir_writable", "output_not_writable", why))
    return f


def post_bench_types(tool: GenTool, mtype: str, d: Path, out: Path, p: Any) -> list[Any] | None:
    """판정 방식 비교 명령 셋의 산출(gen_audit·judge_rerun·judge_compare) 단독 재검사 — 도구 `checks.postcheck` 가 자기 타입보다 먼저 부름. 해당 없는 타입이면 None."""
    if mtype == "gen_audit":
        from . import audit as AU  # noqa: PLC0415

        return AU.post_dev_audit(tool, d, out, p)  # type: ignore[no-any-return]
    if mtype == "judge_rerun":
        from . import rejudge as RJ  # noqa: PLC0415

        return RJ.post_rerun(tool, d, out, p)  # type: ignore[no-any-return]
    if mtype == "judge_compare":
        from . import judgecmp as JC  # noqa: PLC0415

        return JC.post_judge_report(tool, d, out, p)  # type: ignore[no-any-return]
    return None


def dev_postcheck(tool: GenTool, args: list[str]) -> int:
    """개발 명령 `postcheck <산출물 디렉터리> [--out <output_dir>]` — 기존 산출물 단독 재검사."""
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(prog=f"pmodel_{tool.name} postcheck")
    ap.add_argument("artifact")
    ap.add_argument("--out")
    a = ap.parse_args(args)
    found = tool.postcheck(Path(a.artifact), out=Path(a.out) if a.out else None)
    for x in found:
        print(f"FAIL {x.item}: {x.message}")  # noqa: T201 — 개발 명령의 사람용 줄
    print("postcheck 통과" if not found else f"postcheck 실패 {len(found)}건")  # noqa: T201
    return 0 if not found else 1


def main(tool: GenTool, argv: list[str] | None = None) -> int:
    """도구 진입점 — spine 실행 규약 protocol 1(`tool.frame` 이 함) 위에 `generate`(·`compare`)·`precheck`·개발 명령을 단다."""
    for k in TRACING_VARS:
        os.environ.pop(k, None)  # 추적 끔 — 끝점 밖으로 아무것도 보내지 않음(생성 공통 §G4.3)
    commands: dict[str, Callable[..., dict[str, Any]]] = {
        "generate": lambda **kw: run_generate(tool, **kw)
    }
    if tool.compare_enabled:
        commands["compare"] = lambda **kw: _run_compare(tool, **kw)
    if tool.audit_enabled:
        from . import audit as AU  # noqa: PLC0415

        commands["audit_import"] = lambda **kw: AU.run_audit_import(tool, **kw)
    if tool.rejudge_enabled:
        from . import judgecmp as JC  # noqa: PLC0415
        from . import rejudge as RJ  # noqa: PLC0415

        commands["rejudge"] = lambda **kw: RJ.run_rejudge(tool, **kw)
        commands["judge_compare"] = lambda **kw: JC.run_judge_compare(tool, **kw)
    return F.run_protocol(  # type: ignore[no-any-return]
        argv,
        commands=commands,
        precheck=lambda command, raw, out: precheck(tool, command, raw, out),
        errors=tool.errors,
        dev={"postcheck": lambda a: dev_postcheck(tool, a), "toolspec": tool.toolspec_main},
    )


__all__ = [
    "GenTool",
    "Prepared",
    "RunCtx",
    "base_engine_versions",
    "base_params_for",
    "dev_postcheck",
    "endpoint_probes",
    "judge_model_measure",
    "main",
    "post_bench_types",
    "precheck",
    "run_generate",
]
