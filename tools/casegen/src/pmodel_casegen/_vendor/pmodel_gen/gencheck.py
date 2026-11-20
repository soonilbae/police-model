# vendored from: packages/pmodel-gen/src/pmodel_gen/gencheck.py
# sha256: 083e800333092cb7527687828e77ed0dc24885bd01226bee04578f7a384fe557
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""생성 도구 공통 precheck·postcheck 항목 구현(엔진 설계 §E2.3 `COMMON_PRECHECK`·`COMMON_POSTCHECK`) — 두 생성 도구(rephrase·qagen)의 `checks.py` 가 같은 글로 갖던 몫.

항목 id 는 바꾸지 않는다(GE1) — 이름 목록의 정본은 `scope.py`(stdlib 만)이고, 여기는 그 이름마다 구현 함수를 단다. 도구는 이 함수들을 불러 자기 고유 검사(`rp.*`·`qg.*`)만 더한다.
실행 틀(`_frame`)·manifest 사본은 `bound.F`·`bound.M` 로 늦게 닿는다(엔진은 둘을 import 하지 않음 — §E2.4).
"""

from __future__ import annotations

import asyncio
import io
import os
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import cell_rank
from .bound import F, M
from .endpoint import (
    ENDPOINT_ENV,
    PAIRED_ENDPOINT_ENV,
    check_role_limits,
    endpoint_from_env,
    paired_choice,
)
from .errors import AuthFailure, GenError
from .measures import secrets_problems
from .pack import PURPOSES, Skill, load_skill
from .pack import pack_findings as pack_version_findings
from .request import call_key
from .transport import HttpEngine, replay_setup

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
#: 프록시 환경 변수 — 생성 도구는 끝점 하나에만 닿아야 한다(network.endpoint_only)
PROXY_VARS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")


def _f(item: str, msg: str, error: str = "postcheck_failed") -> Any:
    return F.Finding(item, error, msg)


# ───────────────────────────── 입력 읽기 ─────────────────────────────


def read_units_dir(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    return F.read_json(d / "units.json"), list(F.iter_shards(d / "units"))


def read_calls(d: Path) -> dict[str, dict[str, Any]]:
    return {r["call_key"]: r for r in F.iter_shards(Path(d) / "calls")}


# ───────────────────────────── precheck ─────────────────────────────


def audit_forbidden_findings(p: Any, command: str) -> list[Any]:
    """`audit.forbidden_in_pilot` — 사람 감사 묶음(audits)은 **generate 명령에만** 금지(GE81). rejudge·judge_compare·compare 는 audits 를 받아야 한다."""
    if command != "generate" or getattr(p, "audits", None) is None:
        return []
    return [
        F.Finding(
            "audit.forbidden_in_pilot",
            "param_invalid",
            "generate 는 audits 입력을 받지 않습니다(사람 감사 묶음은 rejudge·judge_compare·compare 의 입력 — 지난 감사는 고치는 데만, D2-0468 ②)",
        )
    ]


def validate_params(
    raw: Mapping[str, Any],
    command: str,
    *,
    params_cls: Any,
    outdated: Mapping[str, str],
    pack: Callable[[], Any],
    need: Mapping[str, Sequence[str]],
    after_required: Callable[[Any, str], list[Any]] | None = None,
    undecided_keys: Sequence[str] = (
        "agent_max_model_calls",
        "judge_max_model_calls",
        "self_check_tool",
    ),
) -> tuple[Any, list[Any]]:
    """`params.outdated`·`params.schema`·필요한 키·`params.decided`(사람이 정할 값)·용도(`params.schema`·`params.implemented`)·범위(`scope = all` 이면 `generator.license_allowed` — gc-11) — 두 도구 공통.
    `need[command]` = 그 명령에 필요한 키. `after_required(p, command)` 는 필요한 키 검사 뒤 「사람이 정할 값」 검사 앞에 도구 고유 지적을 더함(옛 순서 그대로 — 지적 순서가 장부에 남음).
    스키마가 안 맞거나 필요한 키가 없으면 (None, 지적)을 돌려주고, 그 밖에는 (p, 지적 목록 — 도구가 이어서 고유 검사를 더함)."""
    f = [
        F.Finding("params.outdated", "param_invalid", f"없어진 키 {k!r}: {outdated[k]}")
        for k in sorted(set(raw) & set(outdated))
    ]
    try:
        p = params_cls.model_validate(raw)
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
    miss = [k for k in need[command] if getattr(p, k) is None]
    if miss:
        return None, [
            *f,
            F.Finding(
                "params.schema",
                "param_invalid",
                f"{command} 명령에 필요한 키가 없습니다: {', '.join(miss)}",
            ),
        ]
    if command != "generate":
        return p, f
    f += audit_forbidden_findings(p, command)
    if after_required is not None:
        f += after_required(p, command)
    assert p.model is not None
    undecided = [
        k
        for k in undecided_keys  # 「사람이 정할 값」 칸 — 생성 칸 도구가 없는 생성기는 판정 칸 상한만(gc-9)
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
    if p.purpose not in PURPOSES:  # 용도 어휘(cpt|sft|rl|bench) 밖
        f.append(
            F.Finding(
                "params.schema",
                "param_invalid",
                f"모르는 용도 {p.purpose!r} — 닫힌 어휘: {', '.join(PURPOSES)}",
            )
        )
    elif p.purpose != pack().purpose:
        # 어휘 안이어도 이 도구 묶음이 하는 용도만 허용 — 엔진에 「열림」 상수가 없고 도구 계약이 정함(엔진 설계 §E4.2 〔GE11〕)
        f.append(
            F.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"purpose = {p.purpose!r} 는 이 도구 묶음({pack().id})의 용도({pack().purpose})가 아닙니다",
            )
        )
    if p.scope == "all" and p.model.license not in p.training_licenses:
        # 대량 생성(gc-11) — 산출 용도가 학습 재료(gen.use = train)라 생성 모델 라이선스가 학습 허용 목록 안이어야 함(파일럿은 기록만)
        f.append(
            F.Finding(
                "generator.license_allowed",
                "generator_license_denied",
                f"생성 모델 {p.model.name} 의 라이선스 {p.model.license!r} 가 학습 허용 목록({', '.join(p.training_licenses) or '비어 있음'}) 밖입니다 — 대량 생성(scope = all)은 학습 재료를 내므로 막습니다",
            )
        )
    return p, f


async def _get_models(eng: Any) -> dict[str, Any]:
    try:
        r = await eng.get_json("models")
    except Exception as e:  # noqa: BLE001
        status = getattr(getattr(e, "response", None), "status_code", None)
        if status in (401, 403):
            raise AuthFailure(str(status)) from e
        raise
    finally:
        await eng.close()
    return r  # type: ignore[no-any-return]


def _endpoint_one(
    var: str = ENDPOINT_ENV, *, judge: str | None = None, engine_factory: Any = None
) -> list[Any]:
    """끝점 하나의 호출 없는 몫 + /v1/models 대조. judge 가 있으면 교차 판정 모델(이름)의 끝점. `engine_factory` = 시험이 끝점 없이 이 검사를 돌리게 하는 자리 — `(EndpointInfo) -> Engine`."""
    who = f"교차 판정 모델({judge}) " if judge else ""
    pre = "paired_" if judge else ""
    f: list[Any] = []
    try:
        info = endpoint_from_env(var=var)
    except GenError as e:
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
        eng = engine_factory(info) if engine_factory else HttpEngine(info)
        models = asyncio.run(_get_models(eng))
    except AuthFailure:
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


def endpoint_findings(p: Any, engine_factory: Any = None) -> list[Any]:
    """0번 검사 중 호출 없는 몫(생성 공통 §G15.4) — declared·key_present·reachable·model_matches. fake 엔진은 해당 없음.
    교차 판정(판 2.5)이면 판정 모델의 끝점(env PMODEL_PAIRED_ENDPOINT)에도 같은 검사를 하고 항목 이름만 `endpoint.paired_*` 로 가른다 — 끝점 표가 없거나
    서빙 모델이 표와 다르면 시작 전에 막는다(2차 판정 칸이 한참 뒤에 죽지 않게)."""
    if p.engine != "openai_http":
        return []
    f = _endpoint_one(engine_factory=engine_factory)
    pc = None
    try:
        pc = paired_choice(p.model.name if p.model else None, p.paired_models, p.paired_model_specs)
    except GenError as e:
        f.append(F.Finding(e.item, e.error, e.message))
    if pc is not None:
        f += _endpoint_one(PAIRED_ENDPOINT_ENV, judge=pc[0], engine_factory=engine_factory)
    return f


def roles_findings(p: Any) -> list[Any]:
    """`endpoint.roles` — 모델 역할별 상한(생성 모델 하나·판정 모델 짝 하나·풀이 칸은 상한 없음, 엔진 설계 §E3.6). 실행 때 흐름을 짓기 직전에도 같은 함수를 부르지만,
    시작 전에 잡아 `--precheck-only` 로도 드러나게 한다(판 3 §E9.9 ②). 판정 모델 등록부 항목이 없는 오류는 `endpoint_findings` 가 이미 지적한다."""
    roles: dict[str, list[Any]] = {"generator": [p.model]}
    try:
        pc = paired_choice(p.model.name if p.model else None, p.paired_models, p.paired_model_specs)
    except GenError:
        return []
    if pc is not None:
        roles["judge"] = [pc[1]]
    try:
        check_role_limits(roles)
    except GenError as e:
        return [F.Finding(e.item, e.error, e.message)]
    return []


def previous_units_json(out: Path, tool_name: str) -> Path | None:
    """같은 도구의 가장 최근 단위 장부 머리(`<도구>/*/*/units.json` 이름 순 마지막) — `skills.version_bumped`·`pack.version_bumped` 의 직전 산출."""
    prev = None
    for mp in sorted(Path(out).glob(f"{tool_name}/*/*/units.json")):
        prev = mp
    return prev


def skills_findings(tool_name: str, skills_dir: Path, names: Sequence[str], out: Path) -> list[Any]:
    """`skills.present`(모든 skill 이 읽힘) · `skills.version_bumped`(직전 산출과 sha 가 다른데 version 이 같으면 거부)."""
    f: list[Any] = []
    got: dict[str, Skill] = {}
    for n in names:
        try:
            got[n] = load_skill(skills_dir, n)
        except GenError as e:
            f.append(F.Finding("skills.present", e.error, e.message))
    # skills.version_bumped — 같은 이름 skill 의 직전 산출(같은 도구의 가장 최근 단위 장부)과 sha 가 다른데 version 이 같으면 거부
    prev = previous_units_json(out, tool_name)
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


def pack_precheck(tool: Any, out: Path) -> list[Any]:
    """묶음 선언 검사(엔진 설계 §E4.2): `pack.valid`(읽힘·꼴·파일·파라미터 참조) · `pack.output_matches`(산출 타입 = tool.toml produces) · `plugins.registered`(켠 플러그인·검증기 이름이 등록표에 있음) ·
    `pack.version_bumped`(직전 산출과 요청 쪽 묶음 지문이 다른데 묶음 version 이 같으면 거부)."""
    f: list[Any] = []
    try:
        pk = tool.pack()
    except GenError as e:
        return [F.Finding("pack.valid", e.error, e.message)]
    otype, orole = tool.pack_output
    if pk.decl["output"].get("type") != otype or pk.decl["output"].get("role") != orole:
        f.append(
            F.Finding(
                "pack.output_matches",
                "pack_invalid",
                f"묶음 output {pk.decl['output']} 이 tool.toml produces({otype}·{orole})와 다릅니다",
            )
        )
    try:
        tool.registry().resolve(pk)
    except GenError as e:
        f.append(F.Finding("plugins.registered", e.error, e.message))
    prev = previous_units_json(out, tool.name)
    if prev is not None:
        try:
            old = F.read_json(prev).get("pack")
        except (OSError, ValueError):
            old = None
        for item, msg in pack_version_findings(pk, old):
            f.append(F.Finding(item, "pack_version_not_bumped", msg))
    return f


def replay_findings(p: Any, out: Path) -> list[Any]:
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
        replay_setup(
            F.art_dir(out, p.reuse.path),
            want_judge=paired_choice(
                p.model.name if p.model else None, p.paired_models, p.paired_model_specs
            )
            is not None,
        )
    except (GenError, F.Fail) as e:
        return [
            F.Finding(
                "replay.reuse_present",
                getattr(e, "error", "replay_needs_reuse"),
                getattr(e, "message", str(e)),
            )
        ]
    return []


def replay_sent_zero(tool_name: str, d: Path, uj: Mapping[str, Any]) -> list[Any]:
    """`replay.sent_zero` — 재생 run(units.json 에 replayed_from)은 보낸 호출이 0 이어야 한다(엔진 설계 §E2.5)."""
    if not uj.get("replayed_from"):
        return []
    ms = F.read_json(d / M.MEASURES_NAME) if (d / M.MEASURES_NAME).is_file() else {}
    sent = (ms.get(f"{tool_name}.calls") or {}).get("sent")
    if sent != 0:
        return [_f("replay.sent_zero", f"재생 run 인데 보낸 호출이 {sent} 입니다(0 이어야 함)")]
    return []


def reuse_findings(tool_name: str, p: Any, reuse: Any) -> list[Any]:
    """`reuse.same_tool`·`reuse.same_model` — reuse 는 같은 도구·같은 모델의 단위 장부여야 한다(한 run = 한 모델)."""
    f: list[Any] = []
    uj = F.read_json(reuse.dir / "units.json") if (reuse.dir / "units.json").is_file() else {}
    if uj.get("tool") != tool_name:
        f.append(
            F.Finding(
                "reuse.same_tool",
                "input_invalid",
                f"reuse 는 같은 도구({tool_name})의 단위 장부여야 합니다(받은 도구 {uj.get('tool')!r})",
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
    return f


def proxy_findings() -> list[Any]:
    """`network.endpoint_only` — 생성 도구는 끝점 하나에만 닿아야 하므로 프록시 환경 변수가 있으면 거부."""
    return [
        F.Finding(
            "network.endpoint_only",
            "endpoint_unavailable",
            f"환경 변수 {k} 가 있습니다 — 생성 도구는 끝점 하나에만 닿아야 하므로 프록시를 쓰지 않습니다",
        )
        for k in PROXY_VARS
        if os.environ.get(k)
    ]


def generate_precheck(tool: Any, p: Any, out: Path, f: list[Any]) -> list[Any]:
    """`generate` 의 시작 전 전수 조사 — 입력 읽기·계보·폐기·권리·프록시·skill·묶음·재생·끝점·산출 폴더. 도구는 `extra_inputs`·`extra_findings` 로 자기 입력(qagen `covered`)만 더함."""
    ins: list[Any] = []
    try:
        s = p.limit is not None
        main_role, main_type = getattr(tool, "main_input", ("chunks", "source_chunks"))
        main_ref = getattr(p, main_role)
        assert main_ref and p.registry and p.blocklist
        chunks = F.load_input(
            out,
            main_role,
            main_ref.model_dump(),
            expect_type=main_type,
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
        extras = tool.extra_inputs(p, out)
        ins += [i for _r, i in extras]
        if p.reuse:
            reuse = F.load_input(
                out,
                "reuse",
                p.reuse.model_dump(),
                expect_type="generation_units",
                consumer_is_sample=True,
            )
            ins.append(reuse)
            f += reuse_findings(tool.name, p, reuse)
        cm = (
            F.read_json(chunks.dir / "chunks.json")
            if (chunks.dir / "chunks.json").is_file()
            else {}
        )
        # 문서 입력 생성기(gc-13 — GenTool.main_lineage 거짓)는 조각 계보 검사가 없음
        if getattr(tool, "main_lineage", True) and not cm.get("rule_digest"):
            f.append(
                F.Finding(
                    "inputs.chunks_lineage",
                    "input_invalid",
                    "조각 산출물의 chunks.json 이 없거나 rule_digest 가 없습니다",
                )
            )
        f += tool.extra_findings(p, out, extras, chunks)
    except F.Fail as e:
        return f + e.findings
    for why in F.revoked_problems(out, [i.content_id for i in ins]):
        f.append(F.Finding("upstream.revoked", "upstream_revoked", why))
    why = F.rights_action_problem(ins[0], "train")
    if why:
        f.append(F.Finding("rights.train_allowed", "rights_action_denied", why))
    f += proxy_findings()
    # (옛 precheck env.no_tracing 은 LangSmith 가 없어져 계약 판 2 에서 지움 — 엔진 설계 §E9.7)
    f += tool.skills_check(out)
    f += pack_precheck(tool, out)
    f += replay_findings(p, out)
    f += roles_findings(p)
    f += endpoint_findings(p, tool.engine_factory() if tool.engine_factory else None)
    return f


# ───────────────────────────── postcheck ─────────────────────────────


def units_dir(
    tool_name: str, d: Path, out: Path, siblings: Mapping[str, Path] | None
) -> Path | None:
    """형제 단위 장부 폴더 — 같은 실행이면 siblings, 아니면 같은 이름 `-units` 의 마지막."""
    if siblings and "units" in siblings:
        return siblings["units"]
    m = M.read_manifest(d) or {}
    cand = Path(out) / tool_name / (str(m.get("name", "")) + "-units")
    ds = sorted(x.parent for x in cand.glob("*/manifest.json"))
    return ds[-1] if ds else None


def _decode(path: Path) -> str:
    import zstandard  # noqa: PLC0415 — 엔진 의존 넷 가운데 하나(이미지에 있음)

    data = path.read_bytes()
    if path.name.endswith(".zst"):
        data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
    return data.decode("utf-8", "replace")


def secret_scan(d: Path) -> list[Any]:
    """`gen.no_secrets` — 산출 파일 어디에도 키 값·끝점 주소가 없다."""
    keys = [v for k, v in os.environ.items() if k.startswith("PMODEL_KEY") and v]
    ep = os.environ.get("PMODEL_ENDPOINT")
    urls: list[str] = []
    if ep:
        try:
            info = endpoint_from_env()
            urls.append(info.url)
            if info.key:
                keys.append(info.key)
        except GenError:
            pass
    texts = [(rel, _decode(p)) for rel, p in M.content_files(Path(d))]
    return [_f("gen.no_secrets", x) for x in secrets_problems(texts, key_values=keys, urls=urls)]


def units_header_problems(
    tool_name: str,
    units_head: set[str],
    d: Path,
    uj: Mapping[str, Any],
    lines: Sequence[Mapping[str, Any]],
    p: Any,
    *,
    count_lines: Sequence[Mapping[str, Any]],
    count_what: str,
) -> tuple[list[Any], bool]:
    """`units.header`(머리 키·재생 표지·counts·tool/scope/use) · `units.order_by_id` → (지적, 치명 여부). 머리 키가 모자라면 그 지적 하나만 돌려주고 치명(호출자가 postcheck 를 거기서 끝냄 —
    `replay.sent_zero`·나머지 검사 생략). `count_lines` = counts 를 다시 셀 줄(rephrase = 전부, qagen = 조각 층), `count_what` = 지적 문안의 그 줄 이름."""
    miss = sorted(units_head - set(uj))
    if miss:
        return [_f("units.header", f"units.json 에 없는 키 {miss}")], True
    f: list[Any] = replay_sent_zero(tool_name, d, uj)
    cnt = Counter(ln["status"] for ln in count_lines)
    if {k: cnt.get(k, 0) for k in STATUSES} != {k: uj["counts"].get(k, 0) for k in STATUSES}:
        f.append(_f("units.header", f"counts {uj['counts']} ≠ {count_what}에서 센 값 {dict(cnt)}"))
    if (
        uj["tool"] != tool_name
        or uj["scope"] != p.scope
        or uj["use"] != ("pilot_only" if p.scope == "pilot" else "train")
    ):
        f.append(_f("units.header", "tool·scope·use 가 파라미터와 다릅니다"))
    ids = [ln.get("id") for ln in lines]
    if ids != sorted(ids) or len(set(ids)) != len(ids):
        f.append(_f("units.order_by_id", "단위 줄이 id 순이 아니거나 중복입니다"))
    return f, False


def calls_problems(calls: Sequence[Mapping[str, Any]], uj: Mapping[str, Any]) -> list[Any]:
    """`calls.fields`·`calls.single_model`·`calls.paired_routing` — 호출 기록 키·열쇠 재계산·모델·교차 판정 경로·정렬. 첫 어긋남에서 멈춤."""
    f: list[Any] = []
    served, name = uj["model"]["served_model"], uj["model"]["name"]
    # 교차 판정(판 2.5): 단위 장부 머리에 judge_model 이 있으면 호출 기록에 두 모델이 나옴 — 열쇠는 호출의 모델로 다시 셈하고, 칸별 경로(생성 칸 = 생성 모델, 판정·왕복·
    # 판정 망침 표본 칸 = 판정 모델)를 확인한다. 없으면 옛 규칙 그대로(한 run = 한 모델).
    jm = uj.get("judge_model")
    models = {served: name}
    if jm:
        models[jm["served_model"]] = jm["name"]
    prev = None
    for c in calls:
        try:
            rank = cell_rank(str(c.get("cell")))  # 여러 단계 생성 칸 gen.<단계> 는 gen 순위(gc-9)
        except ValueError:
            rank = None
        if not set(c) >= CALL_KEYS or rank is None:
            f.append(_f("calls.fields", f"호출 기록 키·cell 어긋남: {sorted(CALL_KEYS - set(c))}"))
            break
        rm = c["request"]["model"]
        sv = rm if rm in models else served
        if call_key(sv, models.get(sv, name), c["request"]) != c["call_key"]:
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
        cur = (str(c["unit_id"] or ""), c["attempt"], rank, c["turn"], c["call_key"])
        if prev is not None and cur < prev:
            f.append(_f("calls.fields", "호출 기록이 (unit_id, attempt, cell, turn) 순이 아닙니다"))
            break
        prev = cur
    return f


def call_keys_resolve_problem(unit_id: str, call_keys: Iterable[str], known: set[str]) -> Any:
    """`calls.keys_resolve` — 단위 줄이 가리키는 호출 열쇠가 모두 calls 에 있다(첫 없는 열쇠에서 지적 하나)."""
    for k in call_keys:
        if k not in known:
            return _f("calls.keys_resolve", f"{unit_id}: call_key {k[:20]}… 가 calls 에 없습니다")
    return None


def judge_compare_findings(tool: Any, p: Any, out: Path, f: list[Any]) -> list[Any]:
    """judge_compare 의 같은 조건 여섯(`judge_compare.*`) — 구현은 `judgecmp.judge_compare_precheck`(늦은 import — 순환 피함)."""
    from . import judgecmp  # noqa: PLC0415

    return judgecmp.judge_compare_precheck(tool, p, out, f)


def devaudit_dir_findings(p: Any) -> list[Any]:
    """`devaudit.rounds_declared`·`devaudit.dir_readable` — audit_import(구현은 `audit.dir_findings` — 지연 import 로 순환 피함)."""
    from . import audit as AU  # noqa: PLC0415, N812

    return AU.dir_findings(p)  # type: ignore[no-any-return]


def devaudit_pins_findings(p: Any) -> list[Any]:
    """`devaudit.files_pinned` — audit_import 감사 폴더 파일 고정(GE63)."""
    from . import audit as AU  # noqa: PLC0415, N812

    return AU.pins_findings(p)  # type: ignore[no-any-return]


#: 공통 precheck 항목 id → 그 항목을 판정하는 함수(엔진 설계 §E2.3 `COMMON_PRECHECK`). 항목 이름 목록의 정본은 도구 `tool.toml [precheck] items`(계약)이고, 여기는 이름마다 구현 자리를 단다.
#: 한 함수가 여러 항목을 내는 경우가 있어(예 `endpoint_findings` 는 `endpoint.*` 넷) 같은 함수가 여러 번 나온다.
COMMON_PRECHECK: dict[str, Callable[..., Any]] = {
    "audit.forbidden_in_pilot": audit_forbidden_findings,
    "params.outdated": validate_params,
    "params.schema": validate_params,
    "params.decided": validate_params,
    "params.implemented": validate_params,
    "endpoint.declared": endpoint_findings,
    "endpoint.key_present": endpoint_findings,
    "endpoint.reachable": endpoint_findings,
    "endpoint.model_matches": endpoint_findings,
    "endpoint.roles": roles_findings,
    "network.endpoint_only": proxy_findings,
    "skills.present": skills_findings,
    "skills.version_bumped": skills_findings,
    "pack.valid": pack_precheck,
    "pack.version_bumped": pack_precheck,
    "pack.output_matches": pack_precheck,
    "plugins.registered": pack_precheck,
    "reuse.same_tool": reuse_findings,
    "reuse.same_model": reuse_findings,
    "replay.reuse_present": replay_findings,
    "judge_compare.same_items": judge_compare_findings,
    "judge_compare.same_base": judge_compare_findings,
    "judge_compare.same_setup": judge_compare_findings,
    "judge_compare.no_rewrite": judge_compare_findings,
    "judge_compare.no_limit": judge_compare_findings,
    "judge_compare.has_reference": judge_compare_findings,
    "devaudit.rounds_declared": devaudit_dir_findings,
    "devaudit.dir_readable": devaudit_dir_findings,
    "devaudit.files_pinned": devaudit_pins_findings,
}
#: 공통 postcheck 항목 id → 판정 함수(엔진 설계 §E2.3 `COMMON_POSTCHECK`). 레코드 모양에 닿는 항목(`gen.fields`·`gen.unit_lineage`·`gen.no_held_out`·`gen.single_model`·`gen.use_matches_scope`)은 산출 레코드 꼴이
#: 도구마다 달라 도구가 구현하고, `compare.recompute` 는 엔진 `compare.post_report` 다. 이름 목록의 정본은 `scope.py`.
COMMON_POSTCHECK: dict[str, Callable[..., Any]] = {
    "gen.no_secrets": secret_scan,
    "calls.fields": calls_problems,
    "calls.single_model": calls_problems,
    "calls.paired_routing": calls_problems,
    "calls.keys_resolve": call_keys_resolve_problem,
    "replay.sent_zero": replay_sent_zero,
    "units.header": units_header_problems,
    "units.order_by_id": units_header_problems,
}
