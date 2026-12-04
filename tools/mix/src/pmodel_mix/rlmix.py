# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(M·K·A·P·CR·S)·명령 줄 도구(사람용 줄)
"""`rl` 명령(판 7, mix.md §19.4.3) — 강화학습 과제(trainset rl_tasks 여럿)와 선호 쌍(trainset 규칙 쌍 + 선택 외부 쌍)을 합치고
보존·차단을 다시 거른 뒤 `mixed_rl_tasks` + `mixed_preference_jsonl` + 노출 장부 둘을 낸다.

이 판이 하는 일과 하지 않는 일:
- 값을 대신 정하지 않는다: 외부 선호 쌍 몫 상한이 `pending` 인데 외부 쌍 입력을 주면 멈춘다(param_value_missing — 끝 코드 2). 주지 않은 실행은 몫 0 으로 적는다.
- **혼합은 검증기를 실행하지 않는다**: 과제의 (verifier_ref, verifier_sha256) 가 받은 검증기 묶음에 있는지, 별칭표(보상 갈래 → 검증기)와 맞는지만 대조한다.
- **결정적 과제만**: 과제의 우연 정답률(meta.task.chance)이 trainset 계약 상수(< 0.25 — trainset.md §6.3)를 넘으면 입력 결함으로 거부한다(몫을 만들려고 넘는 과제를 빼지 않음).
- 외부 쌍 상한을 넘으면 넘는 쪽을 sha256("<seed>:<입력>␟<레코드 id>") 순 끝에서 덜어낸다(measure `mix.shares.external_pairs`·장부 external_cap).
- 출력 레코드 = 입력 레코드 그대로 + `meta.mix{bucket, repeat, input}`(반복 없음 — repeat 은 늘 0). 과제 bucket = 과제 갈래(task.family), 쌍 bucket = rule | external.
- 「기권률 보고용 표지」: 쌍의 pair.kind·과제의 task.form(unanswerable)은 그대로 두고 `mix.rl_abstention` 으로 센다(config rl.report_abstention_rate 는 보고 쪽 값 — 혼합은 읽지 않음).
"""

from __future__ import annotations

import copy
import hashlib
import heapq
import itertools
import json
import re
import shutil
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

# 판 12 가 이 명령의 출력 규칙을 바꾸지 않음 — 본문·manifest 에 판 11 을 그대로 적음(__init__ 주석)
from . import RULES_V11_CONTRACT_VERSION as CONTRACT_VERSION
from . import TOOL, TOOL_VERSION, checks, extrap
from . import artifacts as A
from . import configreads as CR
from . import ndb as NDB
from . import ndbflow as NF
from . import norm as N
from . import partial as P
from . import sftmix as S
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .params import RL_CACHE_IGNORE, VIEW_PARAMS, RlParams
from .shards import dumps, iter_shards, read_jsonl_zst, write_jsonl_zst
from .typechecks import (
    TRAIN_META_KEYS,
    blocklist_problems,
    nfc_ok,
    registry_problems,
    shard_layout,
    type_is_a,
)

RL = "rl"
ROLE_TASKS = "tasks_mixed"
ROLE_PAIRS = "pairs_mixed"
#: cli 가 「끝 — …」 한 줄에 쓰는 대표 역할(둘 다 status 에 적음)
ROLE = ROLE_TASKS
ROLES = (ROLE_TASKS, ROLE_PAIRS)
OUT_TYPE = {ROLE_TASKS: "mixed_rl_tasks", ROLE_PAIRS: "mixed_preference_jsonl"}
STAGE = {ROLE_TASKS: "rl_tasks", ROLE_PAIRS: "rl_pairs"}
CHANNEL = {ROLE_TASKS: "rl", ROLE_PAIRS: "pref"}
#: 산출 역할 → 그 산출이 받는 입력 역할(소비 역할 이름 — spine 이 역할 이름을 파라미터 이름으로 씀)
GROUP = {ROLE_TASKS: ("tasks",), ROLE_PAIRS: ("pairs", "pairs_external")}
PER_SHARD = 50_000
#: 강화학습 과제의 우연 정답률 문턱 — 이상이면 강화학습에서 뺌(trainset 계약 상수 docs/tools/trainset.md §6.3 · tools/trainset build.CHANCE_MAX 와 같은 값,
#: 시험 test_chance_threshold_matches_trainset 이 두 곳을 대조). config 에 두 곳 기재 금지(rl.rlvr_rewards 주석) — 바꾸려면 trainset 계약 판
RL_CHANCE_MAX = 0.25
PAIR_KINDS = ("abstain_preferred", "answer_preferred")
BUCKET_RULE, BUCKET_EXTERNAL = "rule", "external"
MIX_KEYS = ("bucket", "repeat", "input")
REASONS = (
    "excluded_source",
    "exclude_doc_v01",
    "registered_unit_v01",
    "blocklist",
    "exposure_cap",
    "external_cap",
)
TYPES = {
    "tasks": "rl_tasks",
    "pairs": "preference_jsonl",
    "pairs_external": "preference_jsonl",
    "verifier": "verifier",
    "registry": "id_registry",
    "registry_v01": "id_registry",
    "blocklist": "blocklist",
    "blocklist_add": "blocklist",
}
_REF = re.compile(r"^[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*-\d+$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_THINK = re.compile(r"</?think>")
_ROLE_NAMES = ("system", "user", "assistant")

#: 새 measure(rl 전용) — 나머지는 sft·blend 와 같은 이름·뜻
RL_ONLY_MEASURES = checks.RL_ONLY_MEASURES
RL_MEASURES = RL_ONLY_MEASURES | {
    "mix.shares",
    "mix.config_reads",
    "mix.exposure",
    "mix.eval_marked_residual",
    "mix.eval_similar",
    "mix.v01",
    "mix.blocklist_dropped_by_source",
    *checks.BM1_MEASURES,
    "mix.sample",
    "mix.extrapolated_full",
    "mix.wall_seconds",
    "mix.peak_rss_mb",
    "mix.test_knobs",
}


def _order(seed: str, key: str) -> str:
    return hashlib.sha256(f"{seed}:{key}".encode()).hexdigest()


@dataclass(slots=True)
class Rec:
    """계획 재료 — 레코드 본문은 들고 있지 않는다(실규모 구조, D2-0532 ③): id·열쇠·셈 칸만. 본문은 쓰기·사후 검사가 입력을 다시 흘려 읽음."""

    rid: str
    inp: str  # 입력 키(tasks[0] · pairs[1] · pairs_external[0])
    role: str  # tasks | pairs | pairs_external
    source: str
    bucket: str
    order: str
    ekey: str  # meta.exposure_key
    fact: tuple[Any, ...]  # 내용 measure 재료(과제 = task_fact, 쌍 = pair_fact)
    why: str | None = None
    block_from: str | None = None


@dataclass
class Ctx(S.Ctx):
    """S.Ctx(보존 단위·차단목록 적재 — sft 와 같은 함수가 부름) + 검증기 묶음·산출 열쇠 둘."""

    bundle: dict[str, Any] | None = None
    ver_pairs: set[tuple[str, str]] = field(default_factory=set)
    aliases: dict[str, list[str]] = field(default_factory=dict)
    keys: dict[str, str] = field(default_factory=dict)
    bodies: dict[str, dict[str, Any]] = field(default_factory=dict)
    hits: dict[str, Path] = field(default_factory=dict)
    sel: dict[str, list[Rec]] = field(default_factory=dict)  # 산출 역할 → 고른 레코드
    t_start: float = 0.0
    fixed_seconds: float = (
        0.0  # 표본 크기와 무관한 몫(입력 적재·계보 색인) — 외삽에서 비율을 곱하지 않음
    )
    fixed_rss_mb: float = 0.0
    shares: dict[str, dict[str, dict[str, Any]]] = field(
        default_factory=dict
    )  # 산출 역할 → mix.shares
    #: 판 15 §54 — 산출 역할 → 근접 지문 차단 셈(near_block 참일 때만 — 과제·선호 쌍을 따로 셈)
    ndb_by: dict[str, Any] = field(default_factory=dict)


# ───────────────────────────── 입력 읽기 ─────────────────────────────

#: 계보 색인 캐시 — (출력 루트, 입력 content_id) → {문서 id: exclude_reason}. 산출물은 content_id 로 못 박힌 불변이라 한 실행 안에서
#: precheck·산출 둘의 사후 검사가 같은 입력을 다시 읽지 않게 함(정제 문서 전체를 읽는 일이 실행 시간의 거의 전부). run_rl 이 끝나면 비움.
_LINEAGE: dict[tuple[str, str], dict[str, str | None] | None] = {}


def lineage_of(out: Path, x: S.In) -> dict[str, str | None] | None:
    k = (str(Path(out).resolve()), str(x.manifest["content_id"]))
    if k not in _LINEAGE:
        _LINEAGE[k] = S.lineage_index(Path(out), x.manifest)[0]
    return _LINEAGE[k]


def _load(
    out: Path, role: str, index: int | None, ref: Any, f: list[checks.Finding]
) -> S.In | None:
    label = role if index is None else f"{role}[{index}]"
    try:
        d = A.art_dir(out, ref.path)
        m = M.read_manifest(d) if d.is_dir() else None
    except (ValueError, M.ManifestError, OSError) as e:
        f.append(checks.Finding("inputs.manifest", "input_missing", f"{label}: {e}"))
        return None
    if m is None:
        f.append(
            checks.Finding(
                "inputs.manifest",
                "input_missing",
                f"{label}: 산출물이 없다({ref.path} — manifest 없음)",
            )
        )
        return None
    if m.get("content_id") != ref.content_id:
        f.append(
            checks.Finding(
                "inputs.manifest", "input_missing", f"{label}: content_id 가 파라미터와 다르다"
            )
        )
        return None
    if not type_is_a(m.get("type"), TYPES[role]):  # 판 8 회차 MX — 같은 타입 또는 is_a 하위
        f.append(
            checks.Finding(
                "inputs.manifest",
                "input_missing",
                f"{label}: 타입 {m.get('type')!r} ≠ 선언 {TYPES[role]!r}(그 하위 타입도 아님)",
            )
        )
        return None
    return S.In(role, index, ref, d, m)


def _validate(raw: Mapping[str, Any], f: list[checks.Finding]) -> RlParams | None:
    try:
        return RlParams.model_validate(dict(raw))
    except ValidationError as e:
        for x in e.errors(include_url=False):
            role = str(x["loc"][0]) if x["loc"] else ""
            if x["type"] in ("missing", "too_short") and role in TYPES:
                f.append(
                    checks.Finding("inputs.manifest", "input_missing", f"필수 입력 {role} 이 없다")
                )
            else:
                f.append(
                    checks.Finding(
                        "params.schema",
                        "param_invalid",
                        f"{'.'.join(map(str, x['loc']))}: {x['msg']}",
                    )
                )
        f.sort(key=lambda x: x.error != "input_missing")
        return None


def load_inputs(raw: Mapping[str, Any], out: Path, f: list[checks.Finding]) -> Ctx:
    ctx = Ctx()
    p = _validate(raw, f)
    if p is None:
        return ctx
    ctx.params = p  # type: ignore[assignment]
    for role, need in (
        ("registry_v01", p.registry_v01 is None),
        ("blocklist", p.blocklist is None),
        ("blocklist_add", not p.blocklist_add),
    ):
        if need:
            f.append(
                checks.Finding(
                    "inputs.manifest",
                    "input_missing",
                    f"필수 입력 {role} 이 없다(본 학습 명령 rl — 판 6 §18·§19.4.4)",
                )
            )
    if f:
        return ctx
    for role in ("tasks", "pairs", "pairs_external", "blocklist_add"):
        for i, ref in enumerate(getattr(p, role)):
            if (x := _load(out, role, i, ref, f)) is not None:
                ctx.inputs.append(x)
    for role in ("registry", "registry_v01", "blocklist", "verifier"):
        if (x := _load(out, role, None, getattr(p, role), f)) is not None:
            ctx.inputs.append(x)
    return ctx


# ───────────────────────────── 레코드 꼴(types.toml rl_tasks · preference_jsonl) ─────────────────────────────


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _prompt_ok(msgs: Any) -> bool:
    """messages.prompt_roles — role ∈ {system, user, assistant}, system 은 맨 앞만, 마지막이 user, content 는 비지 않은 글."""
    if not isinstance(msgs, list) or not msgs:
        return False
    roles = []
    for m in msgs:
        if not (
            isinstance(m, Mapping)
            and m.get("role") in _ROLE_NAMES
            and isinstance(m.get("content"), str)
            and m["content"]
        ):
            return False
        roles.append(m["role"])
    return "system" not in roles[1:] and roles[-1] == "user"


def _one_assistant(turn: Any) -> bool:
    return (
        isinstance(turn, list)
        and len(turn) == 1
        and isinstance(turn[0], Mapping)
        and turn[0].get("role") == "assistant"
        and isinstance(turn[0].get("content"), str)
        and bool(turn[0]["content"])
    )


def task_problems(r: Any) -> str | None:
    """rl_tasks 레코드 꼴 — 어긋나면 검사 이름(record.required_fields · messages.prompt_roles · reward.fields)."""
    meta = r.get("meta") if isinstance(r, Mapping) else None
    if not (
        isinstance(r, Mapping)
        and isinstance(r.get("id"), str)
        and r["id"]
        and isinstance(r.get("task_name"), str)
        and isinstance(r.get("messages"), list)
        and r["messages"]
        and isinstance(meta, Mapping)
        and all(k in meta for k in TRAIN_META_KEYS)
        and isinstance(meta.get("source"), str)
        and isinstance(meta.get("task"), Mapping)
        and isinstance(meta.get("exposure_key"), str)
        and meta["exposure_key"]
    ):
        return "record.required_fields"
    if not _prompt_ok(r["messages"]):
        return "messages.prompt_roles"
    t, rw = meta["task"], meta.get("reward")
    ok = (
        isinstance(t.get("family"), str)
        and bool(t["family"])
        and isinstance(t.get("form"), str)
        and isinstance(t.get("share_tags"), list)
        and _is_num(t.get("chance"))
        and 0 <= t["chance"] <= 1
        and isinstance(rw, Mapping)
        and isinstance(rw.get("verifier_ref"), str)
        and bool(_REF.match(rw["verifier_ref"]))
        and isinstance(rw.get("verifier_sha256"), str)
        and bool(_SHA.match(rw["verifier_sha256"]))
        and isinstance(rw.get("family"), str)
        and bool(rw["family"])
        and rw.get("expected") not in (None, "", [], {})
        and isinstance(rw.get("args"), Mapping)
    )
    return None if ok else "reward.fields"


def _fold(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def pair_problems(r: Any, *, external: bool) -> str | None:
    """preference_jsonl 레코드 꼴 — 어긋나면 검사 이름(record.required_fields · pair.roles · pair.distinct · pair.enums).
    규칙 쌍(trainset)은 pair.kind 가 enums 안이어야 하고 계보 칸(source_doc_id·unit_key)이 있어야 함. 외부 쌍은 변환기 계약이 없어 pair.kind 가 비지 않은 글이면 받음(계약 질문)."""
    meta = r.get("meta") if isinstance(r, Mapping) else None
    if not (
        isinstance(r, Mapping)
        and isinstance(r.get("id"), str)
        and r["id"]
        and isinstance(r.get("task_name"), str)
        and isinstance(meta, Mapping)
        and isinstance(meta.get("source"), str)
        and isinstance(meta.get("exposure_key"), str)
        and meta["exposure_key"]
        and isinstance(meta.get("pair"), Mapping)
        and (external or ("source_doc_id" in meta and "unit_key" in meta))
    ):
        return "record.required_fields"
    if not (
        _prompt_ok(r.get("prompt"))
        and _one_assistant(r.get("chosen"))
        and _one_assistant(r.get("rejected"))
    ):
        return "pair.roles"
    if _fold(r["chosen"][0]["content"]) == _fold(r["rejected"][0]["content"]):
        return "pair.distinct"
    kind = meta["pair"].get("kind")
    if not isinstance(kind, str) or not kind or (not external and kind not in PAIR_KINDS):
        return "pair.enums"
    return None


def think_unbalanced(r: Mapping[str, Any]) -> bool:
    """쌍의 글 하나(prompt·chosen·rejected 의 턴마다)에서 <think> … </think> 가 짝이 맞지 않으면 True — 열고 닫는 순서가 어긋나거나 한쪽만 있음."""
    turns = [*(r.get("prompt") or []), *(r.get("chosen") or []), *(r.get("rejected") or [])]
    for m in turns:
        depth = 0
        for tag in _THINK.findall(str(m.get("content") if isinstance(m, Mapping) else "")):
            depth += 1 if tag == "<think>" else -1
            if depth not in (0, 1):
                return True
        if depth != 0:
            return True
    return False


def has_think(r: Mapping[str, Any]) -> bool:
    turns = [*(r.get("prompt") or []), *(r.get("chosen") or []), *(r.get("rejected") or [])]
    return any(
        isinstance(m, Mapping) and _THINK.search(str(m.get("content"))) is not None for m in turns
    )


def task_fact(r: Mapping[str, Any]) -> tuple[Any, ...]:
    """과제 내용 measure 재료 — (갈래, 꼴, 원천, 보상 갈래, 검증기, 우연 정답률). 계획(입력)과 사후 재셈(산출)이 같은 함수를 씀."""
    m = r["meta"]
    t, rw = m["task"], m["reward"]
    return (t["family"], t["form"], m["source"], rw["family"], rw["verifier_ref"], t["chance"])


def pair_fact(r: Mapping[str, Any], bucket: str) -> tuple[Any, ...]:
    """쌍 내용 measure 재료 — (pair.kind, 갈래 rule|external, 원천, <think> 표시 있음, 짝 어긋남)."""
    th = has_think(r)
    return (r["meta"]["pair"]["kind"], bucket, r["meta"]["source"], th, th and think_unbalanced(r))


def classify(rec: dict[str, Any], role: str, inp: str, seed: str) -> Rec:
    meta = rec["meta"]
    if role == "tasks":
        bucket = str(meta["task"]["family"])
        fact = task_fact(rec)
    else:
        bucket = BUCKET_EXTERNAL if role == "pairs_external" else BUCKET_RULE
        fact = pair_fact(rec, bucket)
    return Rec(
        rid=rec["id"],
        inp=inp,
        role=role,
        source=str(meta["source"]),
        bucket=bucket,
        order=_order(seed, f"{inp}\x1f{rec['id']}"),
        ekey=str(meta["exposure_key"]),
        fact=fact,
    )


# ───────────────────────────── 검증기 묶음 ─────────────────────────────


def read_bundle(d: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """verifier 산출(verifiers.json) — (묶음, 문제). 모든 검증기의 사전 검증 셋 통과율이 1 이어야 함(types verifier requires)."""
    probs: list[str] = []
    try:
        b = json.loads((d / "verifiers.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, [f"verifiers.json 을 읽지 못함: {e}"]
    vs = b.get("verifiers") if isinstance(b, Mapping) else None
    al = b.get("aliases") if isinstance(b, Mapping) else None
    pr = b.get("probes") if isinstance(b, Mapping) else None
    if not (
        isinstance(vs, list)
        and vs
        and all(
            isinstance(v, Mapping)
            and isinstance(v.get("ref"), str)
            and isinstance(v.get("sha256"), str)
            for v in vs
        )
        and isinstance(al, Mapping)
        and isinstance(pr, Mapping)
    ):
        return None, ["verifiers.json 꼴이 아님(verifiers[{ref, sha256}]·aliases·probes)"]
    for ref in sorted({v["ref"] for v in vs}):
        by = (pr.get(ref) or {}).get("by_kind") if isinstance(pr.get(ref), Mapping) else None
        if not isinstance(by, Mapping) or not by:
            probs.append(f"검증기 {ref}: 사전 검증 셋 결과(probes)가 없음")
            continue
        bad = {
            k: v
            for k, v in by.items()
            if not (isinstance(v, Mapping) and v.get("n") == v.get("pass"))
        }
        if bad:
            probs.append(f"검증기 {ref}: 사전 검증 셋 통과율 < 1 — {sorted(bad)}")
    return dict(b), probs


def bundle_summary(ctx: Ctx) -> dict[str, Any]:
    b = ctx.bundle or {}
    return {
        "content_id": ctx.one("verifier").manifest["content_id"],
        "verify_version": b.get("verify_version"),
        "tree_digest": b.get("tree_digest"),
        "verifiers": len(b.get("verifiers") or []),
        "aliases": {k: sorted(v) for k, v in sorted((b.get("aliases") or {}).items())},
    }


# ───────────────────────────── precheck ─────────────────────────────


def _view_values(p: RlParams) -> dict[str, Any]:
    return {v: getattr(p, v) for v in VIEW_PARAMS}


def _value_findings(p: RlParams) -> list[checks.Finding]:
    """params.values_present — 사람이 정할 값이 비었으면 기본값으로 대신하지 않음. 외부 쌍 몫 상한은 외부 쌍 입력을 준 실행만."""
    f = []
    mx = p.external_preference_max_share
    if mx != "pending" and not (0 <= mx <= 1):
        f.append(
            checks.Finding(
                "params.schema",
                "param_invalid",
                f"rl.external_preference.max_share = {mx!r} — 0 이상 1 이하의 몫이거나 pending 이어야 함",
            )
        )
    if p.seed is None:
        f.append(
            checks.Finding(
                "params.values_present",
                "param_value_missing",
                "설정 `mix.seed` 가 아직 정해지지 않았습니다(None) — 기본값으로 대신하지 않음",
            )
        )
    if p.max_tasks_per_exposure_key is None:
        f.append(
            checks.Finding(
                "params.values_present",
                "param_value_missing",
                "설정 `rl.mix.max_tasks_per_exposure_key` 가 아직 정해지지 않았습니다(None) — 노출 열쇠당 과제 상한은 사람이 정하는 값이라 "
                "기본값으로 대신하지 않음(D2-0532 ①). config.local.yaml 에 적고 다시 실행합니다",
            )
        )
    if mx == "pending" and p.pairs_external:
        f.append(
            checks.Finding(
                "params.values_present",
                "param_value_missing",
                "설정 `rl.external_preference.max_share` 가 아직 정해지지 않았습니다('pending') — 외부 선호 쌍(pairs_external)을 받았으므로 "
                "상한 없이는 몫을 지킬 수 없음. 사람이 Q2-087 을 정해 config.local.yaml 에 적거나, 외부 쌍 입력을 빼고 다시 실행합니다(그 경우 몫 0 으로 기록)",
            )
        )
    return f


def _bundle_findings(ctx: Ctx, f: list[checks.Finding]) -> None:
    b, probs = read_bundle(ctx.one("verifier").dir)
    f += [
        checks.Finding("inputs.boundary_recheck", "input_invalid", f"verifier: {m}") for m in probs
    ]
    ctx.bundle = b
    if b is not None:
        ctx.ver_pairs = {(v["ref"], v["sha256"]) for v in b["verifiers"]}
        ctx.aliases = {str(k): [str(x) for x in v] for k, v in (b.get("aliases") or {}).items()}


def _item_of(kind: str) -> str:
    return {
        "rl.chance": "inputs.rl_chance",
        "reward.verifier_in_bundle": "inputs.verifier_in_bundle",
        "pair.thinking_span": "inputs.thinking_span",
        "inputs.gen_no_held_out": "inputs.gen_no_held_out",
    }.get(kind, "inputs.boundary_recheck")


def row_problems(r: Any, role: str, ctx: Ctx, think_checked: bool) -> list[str]:
    """레코드 하나의 꼴·계약 문제 이름 목록(첫 문제 + 소비자 재확인 — 과제: 검증기 묶음 소속·우연 정답률, 쌍: 생각 구간 짝)."""
    if role == "tasks":
        why = task_problems(r)
        if why is not None:
            return [why]
        out = []
        rw, t = r["meta"]["reward"], r["meta"]["task"]
        if (rw["verifier_ref"], rw["verifier_sha256"]) not in ctx.ver_pairs or rw[
            "verifier_ref"
        ] not in ctx.aliases.get(rw["family"], []):
            out.append("reward.verifier_in_bundle")
        if t["chance"] >= RL_CHANCE_MAX:
            out.append("rl.chance")
        return out
    why = pair_problems(r, external=role == "pairs_external")
    if why is not None:
        return [why]
    return ["pair.thinking_span"] if think_checked and think_unbalanced(r) else []


def read_records(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    """입력 레코드 전수 — 꼴·id 순서·보존 단위 v0(split.* — 어기면 입력 결함)·계보(record.lineage)·검증기 묶음·우연 정답률·생각 구간을 소비자로서 다시 보고,
    판 6 거름(원천 제외·v0.1 추가 단위·차단목록)을 레코드마다 적는다. 외부 쌍은 코퍼스 계보·보존 목록 parent 가 없어 계보·parent 대조에서 뺌."""
    p = ctx.params
    assert p is not None
    v0 = S.unit_index(ctx.v0_units)
    v01 = S.unit_index(S.added_units(ctx.v0_units, ctx.v01_units))
    think_checked = p.thinking_span_in_loss is False  # type: ignore[attr-defined]
    allowed = {
        ctx.one("registry").manifest["content_id"],
        ctx.one("registry_v01").manifest["content_id"],
    }
    for x in [*ctx.of("tasks"), *ctx.of("pairs"), *ctx.of("pairs_external")]:
        ctx.bm.start(x.key)
        ext = x.role == "pairs_external"
        if not ext:
            regs = {
                pp["content_id"]
                for pp in x.manifest.get("parents") or []
                if pp.get("role") == "registry"
            }
            if not regs or not regs <= allowed:
                f.append(
                    checks.Finding(
                        "inputs.registry_same",
                        "input_invalid",
                        f"{x.key}: parent registry {sorted(regs)} 가 이 실행의 registry·registry_v01 가 아님",
                    )
                )
        for msg in shard_layout(x.dir, "records"):
            f.append(
                checks.Finding(
                    "inputs.boundary_recheck",
                    "input_invalid",
                    f"{x.key} layout.records_shards: {msg}",
                )
            )
        docs: dict[str, str | None] | None = {}
        if not ext:
            try:
                t_lin = time.monotonic()
                cached = (str(Path(out).resolve()), str(x.manifest["content_id"])) in _LINEAGE
                docs = lineage_of(out, x)
                if not cached:
                    ctx.fixed_seconds += time.monotonic() - t_lin
                    ctx.fixed_rss_mb = max(ctx.fixed_rss_mb, extrap.rss_now_mb())
            except (OSError, ValueError, KeyError) as e:
                f.append(
                    checks.Finding(
                        "inputs.boundary_recheck",
                        "input_invalid",
                        f"{x.key} record.lineage: parent 를 읽지 못함 — {e}",
                    )
                )
                docs = {}
        rows = sample_rows(x, p.limit)
        bad: Counter[str] = Counter()
        example: dict[str, str] = {}
        prev = None
        for r in rows:
            probs = row_problems(r, x.role, ctx, think_checked)
            if probs and probs[0] not in (
                "reward.verifier_in_bundle",
                "rl.chance",
                "pair.thinking_span",
            ):
                bad[probs[0]] += 1
                example.setdefault(probs[0], str(r.get("id") if isinstance(r, Mapping) else r)[:80])
                continue
            for k in probs:
                bad[k] += 1
                detail = (
                    f"chance {r['meta']['task']['chance']} ≥ 문턱 {RL_CHANCE_MAX}"
                    if k == "rl.chance"
                    else ""
                )
                example.setdefault(k, f"{r['id']} {detail}".strip())
            if prev is not None and not prev < r["id"]:
                bad["record.order_by_id"] += 1
                example.setdefault("record.order_by_id", r["id"])
            prev = r["id"]
            if not nfc_ok(r):
                bad["text.nfc"] += 1
                example.setdefault("text.nfc", r["id"])
            if (h := S.unit_hit(r, v0)) is not None:
                bad["split.no_registered_units"] += 1
                example.setdefault("split.no_registered_units", f"{r['id']} ↔ {h[1]['unit_id']}")
            if not ext:
                sd = r["meta"]["source_doc_id"]
                if docs is None or sd not in docs:
                    bad["record.lineage"] += 1
                    example.setdefault(
                        "record.lineage", f"{r['id']}: 원천 문서 {sd} 가 text 계열 parent 에 없음"
                    )
                elif docs[sd] is not None:
                    bad["record.lineage"] += 1
                    example.setdefault(
                        "record.lineage", f"{r['id']}: 원천 문서가 제외 라벨({docs[sd]})"
                    )
            rec = classify(r, x.role, x.key, p.seed or "")  # type: ignore[arg-type]
            rec.why, rec.block_from = drop_reason(r, rec.source, p, v01, ctx, x.key)
            ctx.recs.append(rec)
        for k, n in sorted(bad.items()):
            f.append(
                checks.Finding(
                    _item_of(k),
                    "input_invalid",
                    f"{x.key}({x.name}) {k}: {n} 건 — 예 {example.get(k, '')}",
                )
            )
    f += ctx.bm.findings({x.key: x.name for x in ctx.inputs})  # inputs.block_material(판 8 §26.2 ③)
    for grp, roles in (("과제", ("tasks",)), ("선호 쌍", ("pairs", "pairs_external"))):
        ids = Counter(r.rid for r in ctx.recs if r.role in roles)
        if dup := [k for k, n in ids.items() if n > 1]:
            f.append(
                checks.Finding(
                    "inputs.boundary_recheck",
                    "input_invalid",
                    f"record.id_unique: {grp} 입력들 사이에 같은 id {len(dup)} — {dup[:3]}(산출은 id 하나에 레코드 하나)",
                )
            )


def drop_reason(
    r: Mapping[str, Any], source: str, p: RlParams, v01: Mapping[str, Any], ctx: Ctx, inp: str = ""
) -> tuple[str | None, str | None]:
    """거름(판 6 · 원천 · 차단) — 사유는 앞에서부터 하나: (사유, 차단목록 출처)."""
    if source in p.excluded_sources:
        return "excluded_source", None
    if (h := S.unit_hit(r, v01)) is not None:
        return (
            "exclude_doc_v01"
            if h[1].get("train_policy") == "exclude_doc"
            else "registered_unit_v01"
        ), None
    if (
        b := S.block_source(r, ctx.block, ctx.block_ids, ctx.bm, inp)
    ) is not None:  # bm-1(판 8 §26.2)
        ctx.bm.dropped(S.record_source(r), b)
        return "blocklist", b
    # 판 15 §54 — 다섯 평가 몫 근접 지문(ndb-1 — 사용자 턴마다): 적중·대조 불가는 사유 blocklist(출처 near)
    t = ctx.ndb_by.get(ROLE_TASKS if inp.split("[", 1)[0] == "tasks" else ROLE_PAIRS)
    if t is not None and t.scan(r, S.record_source(r)) is not None:
        return "blocklist", S.NEAR_FROM
    return None, None


def sample_rows(x: S.In, limit: int | None) -> Iterator[dict[str, Any]]:
    """입력 레코드를 흘려 읽음 — 표본 실행(limit)이고 입력이 전체 산출이면 id 해시 순 앞 N 만(먼저 id 만 한 번 훑음)."""
    if limit is None or A.is_sample(x.manifest, x.dir):
        yield from iter_shards(x.dir / "records")
        return
    keep = set(
        sorted(
            (r.get("id", "") for r in iter_shards(x.dir / "records")),
            key=lambda i: hashlib.sha256(i.encode()).hexdigest(),
        )[:limit]
    )
    for r in iter_shards(x.dir / "records"):
        if r.get("id") in keep:
            yield r


# ───────────────────────────── 계획(외부 쌍 상한) ─────────────────────────────


def ext_allowed(share: float | str, rule: int, ext: int) -> int:
    """외부 쌍 몫(외부 ÷ 규칙 쌍 — D2-0532 ②, D2-0116 ⑪ 「규칙 파생 쌍 대비」) ≤ share 가 되는 외부 쌍 최대 수: ext ≤ share × rule."""
    if share == "pending":
        return 0
    return min(ext, int(float(share) * rule + 1e-9))


def shares_of_pairs(p: RlParams, ext_n: int, rule_n: int) -> dict[str, dict[str, Any]]:
    """mix.shares(쌍 산출) — rl `external_pairs`: 외부 쌍 수 ÷ 규칙 선호 쌍 수(상한, 오차 0 — D2-0532 ②). pending 이면 외부 쌍 0 이어야 함(명목은 받은 글 그대로)."""
    nominal = p.external_preference_max_share
    real = (ext_n / rule_n) if rule_n else None
    ok = ext_n == 0 if nominal == "pending" else ext_n <= float(nominal) * rule_n + 1e-9
    return {
        "external_pairs": {
            "key": "rl.external_preference.max_share",
            "kind": "cap",
            "nominal": nominal,
            "realized": real,
            "tolerance": 0.0,
            "granularity": (0.5 / rule_n) if rule_n else None,
            "basis": "records",
            "numerator": ext_n,
            "denominator": rule_n,
            "ok": bool(ok),
        }
    }


def shares_of_tasks(
    p: RlParams, counts: Mapping[str, int], keys_over: int | None, dropped: int | None
) -> dict[str, dict[str, Any]]:
    """mix.shares(과제 산출) — rl `tasks_per_exposure_key`: 노출 열쇠 하나에서 나온 과제 수의 최댓값(상한 rl.mix.max_tasks_per_exposure_key, 오차 0 —
    D2-0532 ①). 몫이 아니라 열쇠당 건수라 분모는 null. keys_over·dropped = 계획이 상한으로 덜어낸 열쇠 수·과제 수(산출만으로는 셀 수 없음 —
    사후 검사는 장부 dropped.exposure_cap 과 대조)."""
    cap = p.max_tasks_per_exposure_key
    mx = max(counts.values(), default=0)
    return {
        "tasks_per_exposure_key": {
            "key": "rl.mix.max_tasks_per_exposure_key",
            "kind": "cap",
            "nominal": cap,
            "realized": mx,
            "tolerance": 0.0,
            "granularity": None,
            "basis": "records_per_exposure_key",
            "numerator": mx,
            "denominator": None,
            "keys_over": keys_over,
            "dropped": dropped,
            "ok": cap is not None and mx <= cap,
        }
    }


def plan(ctx: Ctx) -> None:
    """과제: 노출 열쇠당 상한(rl.mix.max_tasks_per_exposure_key)을 넘으면 그 열쇠의 과제를 순서(sha256(seed:입력␟id)) 끝에서 덜어냄.
    쌍: 외부 쌍이 상한을 넘으면 넘는 쪽을 순서 끝에서 덜어냄. 나머지는 거름을 통과한 것 전부."""
    p = ctx.params
    assert p is not None
    el = [r for r in ctx.recs if r.why is None]
    cap = p.max_tasks_per_exposure_key
    by_key: dict[str, list[Rec]] = {}
    for r in el:
        if r.role == "tasks":
            by_key.setdefault(r.ekey, []).append(r)
    keys_over = dropped = 0
    for rs in by_key.values():
        if cap is not None and len(rs) > cap:
            keys_over += 1
            rs.sort(key=lambda r: r.order)
            for r in rs[cap:]:
                r.why = "exposure_cap"
                dropped += 1
    tasks = [r for r in el if r.role == "tasks" and r.why is None]
    rule = [r for r in el if r.role == "pairs"]
    ext = sorted((r for r in el if r.role == "pairs_external"), key=lambda r: r.order)
    keep = ext_allowed(p.external_preference_max_share, len(rule), len(ext))
    for r in ext[keep:]:
        r.why = "external_cap"
    pairs = [*rule, *ext[:keep]]
    ctx.sel = {ROLE_TASKS: tasks, ROLE_PAIRS: pairs}
    ctx.shares = {
        ROLE_TASKS: shares_of_tasks(p, Counter(r.ekey for r in tasks), keys_over, dropped),
        ROLE_PAIRS: shares_of_pairs(p, len(ext[:keep]), len(rule)),
    }


def precheck(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None
) -> tuple[list[checks.Finding], Ctx]:
    """rl 의 시작 전 전수 조사 — 설정 읽기·값·입력 경계·판 6·검증기 묶음·계획(외부 쌍 상한)·출력 자리까지. 레코드를 모두 읽어 계획을 세운다(run 이 그대로 씀)."""
    t_pre = time.monotonic()
    f: list[checks.Finding] = []
    out = Path(out)
    ctx = load_inputs(raw, out, f)
    p = ctx.params
    if p is None:
        return f, ctx
    cf, ctx.config_counts = CR.check(
        _view_values(p),  # type: ignore[arg-type]
        p.model_dump(mode="json"),
        {k: (v.default if not v.is_required() else None) for k, v in RlParams.model_fields.items()},
        RL,
        CR.CONFIG_READS,
    )
    f += [checks.Finding(x.item, x.error, x.message) for x in cf]
    f += _value_findings(p)  # type: ignore[arg-type]
    if len(ctx.inputs) != (
        len(p.tasks) + len(p.pairs) + len(p.pairs_external) + len(p.blocklist_add) + 4
    ):
        return f, ctx
    for x in ctx.inputs:
        try:
            why = checks._sample_problem(x.manifest, x.dir, consumer_is_sample=p.limit is not None)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(checks.Finding("inputs.not_sample", "input_is_sample", f"{x.key}: {why}"))
    S._registry_findings(ctx, f)
    S._blocklist_findings(ctx, f)
    _bundle_findings(ctx, f)
    f += S.ext_findings(
        ctx, [*ctx.of("tasks"), *ctx.of("pairs"), *ctx.of("pairs_external")]
    )  # 판 8 §26.3
    # 판 15 §54 — 다섯 평가 몫 지문 목록(제어 입력 — near_block 참일 때만)
    f += NF.param_findings(p, RL)
    if NF.on(p) and p.leak_list is not None:
        ctx.ndb_list = NF.load(out, p.leak_list, f)
        if ctx.ndb_list is not None:
            ctx.ndb_by = {r: NF.tally(ctx.ndb_list, "turns") for r in ROLES}
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(checks.Finding("upstream.revoked", "upstream_revoked", msg))
    for x in [*ctx.of("tasks"), *ctx.of("pairs"), *ctx.of("pairs_external")]:
        if (x.manifest.get("rights") or {}).get("train", "deny") == "deny":
            f.append(
                checks.Finding(
                    "rights.train_allowed",
                    "rights_action_denied",
                    f"{x.key}({x.name}): rights.train = deny",
                )
            )
    if any(x.error in ("input_missing", "input_invalid", "edges_tokenizer_mismatch") for x in f):
        return f, ctx
    ctx.fixed_seconds = (
        time.monotonic() - t_pre
    )  # 입력 적재·보존 목록·차단목록·검증기 묶음(표본 크기와 무관)
    ctx.fixed_rss_mb = extrap.rss_now_mb()
    read_records(ctx, out, f)
    if f:
        return f, ctx
    plan(ctx)
    for role, rows in ctx.sel.items():
        if rows:
            continue
        cap_out = role == ROLE_PAIRS and any(r.why == "external_cap" for r in ctx.recs)
        f.append(
            checks.Finding(
                "inputs.shares_feasible",
                "share_unmet" if cap_out else "input_invalid",
                f"{OUT_TYPE[role]} 산출이 0 건 — 입력 {len(ctx.recs)} 건이 거름(원천 제외·보존 목록·차단목록)"
                f"{'·외부 쌍 상한' if cap_out else ''}으로 모두 빠짐. 산출 0 은 실패로 봄(디렉터리만 있고 내용이 없는 산출을 막음)",
            )
        )
    if f:
        return f, ctx
    sh = ctx.shares[ROLE_PAIRS]["external_pairs"]
    if not sh["ok"]:
        f.append(
            checks.Finding(
                "inputs.shares_feasible",
                "share_unmet",
                f"external_pairs 몫이 설정과 맞지 않습니다 — 설정 {sh['nominal']}({sh['key']}, {sh['kind']}), 지금 재료로 {sh['realized']}"
                f"({sh['numerator']}/{sh['denominator']})",
            )
        )
        return f, ctx
    _output_findings(ctx, f, out, key_of)
    return f, ctx


def _output_findings(ctx: Ctx, f: list[checks.Finding], out: Path, key_of: Any) -> None:
    """`output.dir_writable`·`output.by_key`(산출 둘의 열쇠 — 완성본 재사용은 둘 다 있을 때만)."""
    import uuid  # noqa: PLC0415

    try:
        out.mkdir(parents=True, exist_ok=True)
        probe = out / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        f.append(
            checks.Finding(
                "output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없다: {e}"
            )
        )
    if key_of is None or f:
        return
    for role in ROLES:
        ctx.keys[role], ctx.bodies[role] = key_of(ctx, role)
        hit, _how = K.lookup(out, ctx.keys[role], tool=TOOL, name=key_of.names[role])
        if hit is None:
            continue
        vp = M.verify_dir(hit)
        if vp:
            f.append(
                checks.Finding(
                    "output.by_key",
                    "artifact_check_failed",
                    f"재사용하려던 완성본 {hit.name} 이 manifest 와 다르다: {vp[:3]}",
                )
            )
        else:
            ctx.hits[role] = hit


# ───────────────────────────── 실행 ─────────────────────────────


def parents_of(p: RlParams, role: str) -> list[dict[str, str]]:
    if role == ROLE_TASKS:
        out = [{"role": "tasks", "content_id": r.content_id} for r in p.tasks]
    else:
        out = [{"role": "pairs", "content_id": r.content_id} for r in p.pairs]
        out += [{"role": "pairs_external", "content_id": r.content_id} for r in p.pairs_external]
    out += [
        {"role": k, "content_id": getattr(p, k).content_id}  # type: ignore[union-attr]
        for k in ("registry", "registry_v01", "blocklist")
    ]
    out += [{"role": "blocklist_add", "content_id": r.content_id} for r in p.blocklist_add]
    if role == ROLE_TASKS:
        out.append({"role": "verifier", "content_id": p.verifier.content_id})
    return out


def body_and_key(p: RlParams, role: str) -> tuple[dict[str, Any], str]:
    from .cli import ROOT, SRC_DIR, engine_versions  # noqa: PLC0415 — cli 가 이 모듈을 부름(순환 방지)

    params = {k: v for k, v in p.model_dump(mode="json").items() if k not in RL_CACHE_IGNORE}
    # 판 15 §54: 근접 지문 차단을 끈 실행(기본)은 near_block·leak_list 를 본문에 적지 않음 — 판 11 본문과 바이트 같음
    NF.pop_off(params)
    cv = NF.contract_of(p, CONTRACT_VERSION)
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": role,
        "command": RL,
        "contract_version": cv,
        "params": params,
        "params_hash_excludes": list(RL_CACHE_IGNORE),
        "parents_in_run": {},
    }
    key = M.derivation_key(
        parents=parents_of(p, role),
        params_hash=M.params_hash(params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions=engine_versions(),
        contract_version=cv,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=None,
        chat_line=None,
        seed=None,
    )
    return body, key


def with_mix(r: Mapping[str, Any], rec: Rec) -> dict[str, Any]:
    o = copy.deepcopy(dict(r))
    o["meta"]["mix"] = {"bucket": rec.bucket, "repeat": 0, "input": rec.inp}
    return o


def output_stream(ctx: Ctx, role: str) -> Iterator[dict[str, Any]]:
    """산출 레코드를 id 순으로 흘려 냄 — 입력마다 다시 흘려 읽고(입력은 id 오름차순 — precheck record.order_by_id) 고른 것만 meta.mix 를 붙여
    id 로 합침(heapq.merge). 산출은 id 하나에 레코드 하나(record.id_unique)라 합친 순서 = id 정렬 순서(옛 판의 목록 정렬과 같은 바이트)."""
    p = ctx.params
    assert p is not None
    picked: dict[str, dict[str, Rec]] = {}
    for r in ctx.sel[role]:
        picked.setdefault(r.inp, {})[r.rid] = r

    def one(x: S.In) -> Iterator[dict[str, Any]]:
        want = picked.get(x.key) or {}
        if not want:
            return
        for r in sample_rows(x, p.limit):
            rec = want.get(r.get("id"))  # type: ignore[arg-type]
            if rec is not None:
                yield with_mix(r, rec)

    streams = [one(x) for rr in GROUP[role] for x in ctx.of(rr)]
    yield from heapq.merge(*streams, key=lambda o: o["id"])


def rl_meaning() -> dict[str, Any]:
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in RL_MEASURES},
    }


def exposure_rows(ekeys: Iterable[str], role: str) -> list[dict[str, Any]]:
    c = Counter(ekeys)
    ch = CHANNEL[role]
    return [{"exposure_key": k, "count": n, "by_channel": {ch: n}} for k, n in sorted(c.items())]


def _group_recs(ctx: Ctx, role: str) -> list[Rec]:
    return [r for r in ctx.recs if r.role in GROUP[role]]


def ledger(ctx: Ctx, role: str) -> dict[str, Any]:
    """단위 = 입력 레코드 — in = out + Σ dropped(들어온 것 = 거른 것 + 나간 것). 입력마다도 같은 식."""
    by: dict[str, dict[str, Any]] = {
        x.key: {"in": 0, "out": 0, "dropped": dict.fromkeys(REASONS, 0)}
        for rr in GROUP[role]
        for x in ctx.of(rr)
    }
    for r in _group_recs(ctx, role):
        b = by[r.inp]
        b["in"] += 1
        if r.why is not None:
            b["dropped"][r.why] += 1
        else:
            b["out"] += 1
    tot: dict[str, Any] = {"in": 0, "out": 0, "dropped": dict.fromkeys(REASONS, 0)}
    for b in by.values():
        tot["in"] += b["in"]
        tot["out"] += b["out"]
        for k in REASONS:
            tot["dropped"][k] += b["dropped"][k]
    return {**tot, "by_input": dict(sorted(by.items()))}


def tasks_content(facts: list[tuple[Any, ...]]) -> dict[str, Any]:
    """mix.rl_tasks — 산출 과제를 센 값(갈래·꼴·원천·보상 갈래·검증기·우연 정답률). 재료 = task_fact — 계획과 사후 재셈이 같은 정의를 씀."""
    chances = [f[5] for f in facts]
    return {
        "records": len(facts),
        "by_family": dict(sorted(Counter(f[0] for f in facts).items())),
        "by_form": dict(sorted(Counter(f[1] for f in facts).items())),
        "by_source": dict(sorted(Counter(f[2] for f in facts).items())),
        "by_reward_family": dict(sorted(Counter(f[3] for f in facts).items())),
        "by_verifier_ref": dict(sorted(Counter(f[4] for f in facts).items())),
        "chance": {
            "max": max(chances) if chances else None,
            "threshold": RL_CHANCE_MAX,
            "over_threshold": sum(1 for c in chances if c >= RL_CHANCE_MAX),
        },
    }


def pairs_content(facts: list[tuple[Any, ...]]) -> dict[str, Any]:
    """mix.rl_pairs — 재료 = pair_fact."""
    return {
        "records": len(facts),
        "by_kind": dict(sorted(Counter(f[0] for f in facts).items())),
        "by_bucket": dict(sorted(Counter(f[1] for f in facts).items())),
        "by_source": dict(sorted(Counter(f[2] for f in facts).items())),
        "thinking": {
            "pairs_with_think_tag": sum(1 for f in facts if f[3]),
            "unbalanced": sum(1 for f in facts if f[4]),
        },
    }


def abstention(role: str, facts: list[tuple[Any, ...]]) -> dict[str, Any]:
    """mix.rl_abstention — 기권률 보고용 표지를 산출에서 센 값(이 산출 쪽만, 다른 쪽은 null). 과제: 독해 갈래에서 답 없음 꼴(form = unanswerable)의 몫.
    쌍: pair.kind 별 수와 기권 선호 몫."""
    if role == ROLE_TASKS:
        read = [f for f in facts if f[0] == "reading"]
        un = sum(1 for f in read if f[1] == "unanswerable")
        return {
            "tasks": {
                "reading": len(read),
                "unanswerable": un,
                "unanswerable_share": (un / len(read)) if read else None,
            },
            "pairs": None,
        }
    c = Counter(f[0] for f in facts)
    n = sum(c.values())
    return {
        "tasks": None,
        "pairs": {
            "abstain_preferred": c.get("abstain_preferred", 0),
            "answer_preferred": c.get("answer_preferred", 0),
            "other": n - c.get("abstain_preferred", 0) - c.get("answer_preferred", 0),
            "abstain_share": (c.get("abstain_preferred", 0) / n) if n else None,
        },
    }


def exposure_measure(expo: list[dict[str, Any]]) -> dict[str, Any]:
    hist = Counter(e["count"] for e in expo)
    return {
        "keys": len(expo),
        "max_count": max((e["count"] for e in expo), default=0),
        "hist": {str(k): v for k, v in sorted(hist.items())},
    }


def measures_of(
    ctx: Ctx, role: str, facts: list[tuple[Any, ...]], expo: list[dict[str, Any]], knobs: Any
) -> dict[str, Any]:
    p = ctx.params
    assert p is not None
    led = ledger(ctx, role)
    v01_add = S.added_units(ctx.v0_units, ctx.v01_units)
    grp = _group_recs(ctx, role)
    sample = None
    if p.limit is not None:
        sample = {
            "limit": p.limit,
            "units_in": sum(
                sum(1 for _ in iter_shards(x.dir / "records"))
                for rr in GROUP[role]
                for x in ctx.of(rr)
            ),
            "units_taken": led["in"],
        }
    return {
        "mix.shares": ctx.shares[role],
        "mix.rl_ledger": led,
        "mix.rl_tasks": {**tasks_content(facts), "verifier": bundle_summary(ctx)}
        if role == ROLE_TASKS
        else None,
        "mix.rl_pairs": pairs_content(facts) if role == ROLE_PAIRS else None,
        "mix.rl_abstention": abstention(role, facts),
        "mix.config_reads": ctx.config_counts,
        "mix.exposure": exposure_measure(expo),
        "mix.eval_marked_residual": None,
        "mix.eval_similar": None,
        "mix.v01": {
            "added_units": len(v01_add),
            "by_policy": {
                pol: sum(1 for u in v01_add if u.get("train_policy") == pol)
                for pol in ("exclude_doc", "exclude_item")
            },
            "dropped_docs": led["dropped"]["exclude_doc_v01"],
            "dropped_dup_cluster": None,
            "dropped_records": led["dropped"]["registered_unit_v01"],
        },
        "mix.blocklist_dropped_by_source": {
            s: sum(1 for r in grp if r.why == "blocklist" and r.block_from == s)
            for s in ("blocklist", "add")
        },
        "mix.block_material": {
            k: v for k, v in ctx.bm.measure().items() if k.split("[", 1)[0] in GROUP[role]
        },
        "mix.blocklist_dropped_by_input_source": by_input_source(grp),
        "mix.sample": sample,
        "mix.extrapolated_full": None,
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.test_knobs": knobs,
    }


def by_input_source(grp: list[Rec]) -> dict[str, dict[str, int]]:
    """mix.blocklist_dropped_by_input_source(판 8 §26.4) — 이 산출 쪽 레코드의 원천(meta.source)별 차단 탈락(출처 blocklist·add)."""
    c: dict[str, Counter] = {}
    for r in grp:
        if r.why == "blocklist" and r.block_from is not None:
            c.setdefault(r.source, Counter())[r.block_from] += 1
    return {s: {b: int(v.get(b, 0)) for b in ("blocklist", "add")} for s, v in sorted(c.items())}


def run_rl(bundle: Mapping[str, Any], out: Path, t0: float) -> dict[str, Any]:
    try:
        return _run_rl(bundle, out, t0)
    finally:
        _LINEAGE.clear()


def _run_rl(bundle: Mapping[str, Any], out: Path, t0: float) -> dict[str, Any]:
    base_rss = extrap.rss_now_mb()
    raw = dict(bundle.get("params") or {})
    names = {r: (bundle.get("outputs") or {}).get(r) for r in ROLES}
    for r, n in names.items():
        if not isinstance(n, str) or not n:
            raise Fail(
                "param_invalid",
                f"params 꾸러미에 outputs.{r}(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
            )

    def key_of(ctx: Any, role: str) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(ctx.params, role)
        return k, b

    key_of.names = names  # type: ignore[attr-defined]
    findings, ctx = precheck(raw, out, key_of=key_of)
    if findings:
        from .cli import _precheck_fail  # noqa: PLC0415

        raise _precheck_fail(findings)
    p = ctx.params
    assert p is not None and len(ctx.keys) == 2 and ctx.sel
    from .cli import BREAK_ENV, CRASH_EXIT, _crash_after, _peak_rss_mb, engine_versions, test_knobs  # noqa: PLC0415

    knobs = test_knobs()
    if len(ctx.hits) == 2 and knobs is None:
        for r in ROLES:
            K.record(out, ctx.keys[r], ctx.hits[r])
        return {
            **{r: ctx.hits[r].relative_to(out).as_posix() for r in ROLES},
            "cached": dict.fromkeys(ROLES, True),
        }
    crash_after = _crash_after(knobs)
    written = 0
    parts: dict[str, P.Partial] = {}
    files: dict[str, list[str]] = {}
    for role in ROLES:
        # 샤드 경계·서명은 계획의 id 만으로(옛 판과 같은 경계) — 본문은 아직 안 끝난 샤드가 있을 때만 입력을 다시 흘려 읽어 채움
        ids = sorted(r.rid for r in ctx.sel[role])
        part = parts[role] = P.Partial(out, ctx.keys[role], STAGE[role])
        files[role] = []
        plan_chunks = [
            ids[c * PER_SHARD : (c + 1) * PER_SHARD] for c in range(-(-len(ids) // PER_SHARD))
        ]
        sigs = [
            "sha256:"
            + hashlib.sha256(
                (ctx.keys[role] + "\n" + f"records.c{c:06d}" + "\n" + "\n".join(cids)).encode()
            ).hexdigest()
            for c, cids in enumerate(plan_chunks)
        ]
        todo = {
            c for c in range(len(plan_chunks)) if part.done(f"records.c{c:06d}", sigs[c]) is None
        }
        stream = output_stream(ctx, role) if todo else None
        for c, cids in enumerate(plan_chunks):
            rname = f"records.c{c:06d}"
            fname = f"shard_{c:06d}.jsonl.zst"
            assert stream is not None or c not in todo
            chunk = list(itertools.islice(stream, len(cids))) if stream is not None else []
            if c in todo:
                if [o["id"] for o in chunk] != cids:
                    raise Fail(
                        "postcheck_failed",
                        f"{OUT_TYPE[role]} 샤드 {c}: 입력을 다시 읽은 레코드 id 가 계획과 다름(입력이 실행 중에 바뀜?)",
                    )
                part.claim(rname, sigs[c])
                tmp = part.dir / (fname + ".w")
                write_jsonl_zst(tmp, chunk)
                part.write_file(fname, tmp.read_bytes())
                tmp.unlink()
                part.complete(rname, sigs[c], {"records": len(chunk)}, [fname])
                written += 1
                if crash_after and written >= crash_after:
                    print(f"{TOOL}: 시험용 중단({BREAK_ENV}={knobs})", file=sys.stderr, flush=True)
                    import os  # noqa: PLC0415

                    os._exit(CRASH_EXIT)
            del chunk
            files[role].append(fname)
    finals: dict[str, Path] = {}
    walls: dict[str, float] = {}
    for role in ROLES:
        w = M.ArtifactWriter(out, tool=TOOL, name=names[role])
        (w.path / "records").mkdir()
        for fname in files[role]:
            with (
                open(parts[role].dir / fname, "rb") as src,
                open(w.path / "records" / fname, "wb") as dst,
            ):
                shutil.copyfileobj(src, dst)
        expo = exposure_rows((r.ekey for r in ctx.sel[role]), role)
        write_jsonl_zst(w.path / "exposure.jsonl.zst", expo)
        M.write_resolved_config(w.path, body=ctx.bodies[role])
        meas = measures_of(ctx, role, [r.fact for r in ctx.sel[role]], expo, knobs)
        if ctx.ndb_by:  # 판 15 §54.4 — 근접 지문 차단을 켠 run 만(이 산출 쪽 기록의 셈)
            meas[NDB.MEASURE] = ctx.ndb_by[role].measure(ctx.ndb_list)
        probs = postcheck(w.path, out=out, measures=meas, params_raw=ctx.bodies[role]["params"])
        if probs:
            raise Fail(
                "postcheck_failed",
                "; ".join(f"[{n}] {m}" for n, m in probs[:8]),
                [
                    {
                        "item": n,
                        "error": "postcheck_failed",
                        "message": m,
                        "recovery": recovery("postcheck_failed"),
                    }
                    for n, m in probs
                ],
            )
        wall = round(time.monotonic() - t0, 3)
        walls[role] = wall
        meas["mix.wall_seconds"], meas["mix.peak_rss_mb"] = wall, _peak_rss_mb()
        if meas["mix.sample"] is not None:
            up = extrap.upstream_basis((x.manifest, x.dir) for x in ctx.inputs)
            meas["mix.extrapolated_full"] = extrap.extrapolate(
                meas["mix.sample"],
                by="레코드",
                wall=wall,
                peak=meas["mix.peak_rss_mb"],
                base=base_rss,
                inputs_sample=all(
                    A.is_sample(x.manifest, x.dir) for rr in GROUP[role] for x in ctx.of(rr)
                ),
                upstream=up[0] if up else None,
                upstream_by=up[1] if up else None,
                fixed_seconds=ctx.fixed_seconds,
                fixed_rss_mb=ctx.fixed_rss_mb,
            )
        assert set(meas) == RL_MEASURES | ({NDB.MEASURE} if ctx.ndb_by else set())
        (w.path / M.MEASURES_NAME).write_text(
            json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
        (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
            json.dumps(rl_meaning(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        M.write_run_context(
            w.path,
            argv=sys.argv,
            recipe=bundle.get("recipe"),
            origin=bundle.get("origin") or {},
            paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
            re_run=f"pmodel tool {TOOL} {RL} -c {M.RESOLVED_CONFIG_NAME}",
            params_ignored={k: getattr(p, k) for k in RL_CACHE_IGNORE},
        )
        finals[role] = w.commit(
            {
                "contract_version": NF.contract_of(p, CONTRACT_VERSION),
                "resumed_from": P.resumed_from(parts[role]),
                "derivation_key": ctx.keys[role],
                "name": names[role],
                "type": OUT_TYPE[role],
                "provenance_class": "derived",
                "parents": parents_of(p, role),  # type: ignore[arg-type]
                "producer": {
                    "tool": TOOL,
                    "tool_version": TOOL_VERSION,
                    "engine": "builtin",
                    "engine_versions": engine_versions(),
                    "image_digest": None,
                    "git_sha": None,
                },
                "params_hash": M.params_hash(ctx.bodies[role]["params"]),
                "resolved_config": M.RESOLVED_CONFIG_NAME,
                "tokenizer_line": None,
                "chat_line": None,
                "rights": A.rights_min(
                    [x.manifest.get("rights") or {} for rr in GROUP[role] for x in ctx.of(rr)]
                ),
                "measures": M.MEASURES_NAME,
            }
        )
        if post := postcheck(finals[role], out=out):
            print(f"{TOOL}: 경고 — commit 뒤 재검사 실패 {post[:3]}", file=sys.stderr)
        if knobs is None:
            K.record(out, ctx.keys[role], finals[role])
    for role in ROLES:
        if not P.cleanup(out, ctx.keys[role]):
            print(
                f"{TOOL}: 경고 — 부분 산출물(_partial)을 지우지 못함(산출물은 완성)",
                file=sys.stderr,
            )
    return {
        **{r: finals[r].relative_to(out).as_posix() for r in ROLES},
        "cached": dict.fromkeys(ROLES, False),
    }


# ───────────────────────────── postcheck(산출 파일만 읽어 독립으로 다시 셈) ─────────────────────────────


def _mixrec_problem(o: Mapping[str, Any], role: str) -> str | None:
    mx = (o.get("meta") or {}).get("mix")
    if not isinstance(mx, Mapping) or set(mx) != set(MIX_KEYS):
        return f"meta.mix 칸 {sorted(mx) if isinstance(mx, Mapping) else mx!r} ≠ {list(MIX_KEYS)}"
    if not (isinstance(mx["bucket"], str) and mx["bucket"]):
        return f"meta.mix.bucket 꼴: {dict(mx)}"
    if mx["repeat"] != 0 or isinstance(mx["repeat"], bool) or not isinstance(mx["input"], str):
        return f"meta.mix repeat(늘 0)·input 꼴: {dict(mx)}"
    if role == ROLE_PAIRS and mx["bucket"] not in (BUCKET_RULE, BUCKET_EXTERNAL):
        return f"쌍 bucket ∈ {{rule, external}}: {dict(mx)}"
    return None


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
) -> list[tuple[str, str]]:
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    probs: list[tuple[str, str]] = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        rc = M.check_resolved_body(body)
        if body.get("tool") != TOOL or body.get("command") != RL or body.get("role") not in ROLES:
            rc.append(
                f"본문 tool·role·command = {body.get('tool')}·{body.get('role')}·{body.get('command')}"
            )
        probs += [("artifact.resolved_config", x) for x in rc]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    role = str(body.get("role"))
    if role not in ROLES:
        return probs
    if mf is not None and mf.get("type") != OUT_TYPE[role]:
        probs.append(
            ("artifact.resolved_config", f"manifest 타입 {mf.get('type')!r} ≠ {OUT_TYPE[role]!r}")
        )
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    want_meas = RL_MEASURES | ({NDB.MEASURE} if raw.get("near_block") else set())
    if set(meas) != want_meas:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ rl 이 내는 이름: 빠짐 {sorted(want_meas - set(meas))}, 남음 {sorted(set(meas) - want_meas)}",
            )
        )
    if mf is not None:
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
        rec = {
            e.get("path"): e.get("sha256") for e in mf.get("files") or [] if isinstance(e, Mapping)
        }
        now = {e["path"]: e["sha256"] for e in M.file_entries(d)}
        if (
            not mf.get("files")
            or any(not v for v in rec.values())
            or sorted(k for k in set(rec) | set(now) if rec.get(k) != now.get(k))
        ):
            probs.append(("manifest.files_sha256", "files[] 의 sha256 이 비었거나 디스크와 다름"))
    want_files = {"exposure.jsonl.zst", M.RESOLVED_CONFIG_NAME}
    have = set(A.content_paths(d))
    for msg in shard_layout(d, "records", extra_ok=("resolved_config.yaml", "exposure.jsonl.zst")):
        probs.append(("layout.records_shards", msg))
    if extra := sorted(x for x in have - want_files if not x.startswith("records/")):
        probs.append(("layout.records_shards", f"모르는 파일 {extra[:5]}"))
    f: list[checks.Finding] = []
    ctx = load_inputs(raw, out, f)
    p = ctx.params
    if p is None or f:
        return [
            *probs,
            ("record.required_fields", f"입력을 다시 읽지 못함: {[x.message for x in f][:3]}"),
        ]
    bundle, bprobs = read_bundle(ctx.one("verifier").dir)
    probs += [("reward.verifier_in_bundle", f"검증기 묶음: {m}") for m in bprobs]
    ctx.bundle = bundle
    if bundle is not None:
        ctx.ver_pairs = {(v["ref"], v["sha256"]) for v in bundle["verifiers"]}
        ctx.aliases = {
            str(k): [str(x) for x in v] for k, v in (bundle.get("aliases") or {}).items()
        }
    think_checked = p.thinking_span_in_loss is False
    v0, v1 = (
        registry_problems(ctx.one("registry").dir)[2],
        registry_problems(ctx.one("registry_v01").dir)[2],
    )
    allu = S.unit_index([*v0, *v1])
    block = {
        "blocklist": {
            str(r["key"]) for r in blocklist_problems(ctx.one("blocklist").dir, N.KNOWN_NORMS)[2]
        },
        "add": set(),
    }
    for x in ctx.of("blocklist_add"):
        block["add"] |= {str(r["key"]) for r in blocklist_problems(x.dir, N.KNOWN_NORMS)[2]}
    ids = {(r["doc_id"], r.get("item_key")) for r in iter_shards(ctx.one("blocklist").dir / "ids")}
    lineage: dict[str, dict[str, str | None] | None] = {}
    for rr in GROUP[role]:
        for x in ctx.of(rr):
            lineage[x.key] = None if rr == "pairs_external" else lineage_of(out, x)
    # 산출을 한 번 흘려 읽음(실규모 구조 — 레코드를 목록에 올리지 않음): 꼴 검사(first)와 대조 검사(second)를 함께 모으고,
    # 꼴이 깨진 레코드가 있으면 옛 판처럼 꼴 검사 결과만 돌려줌. 입력과의 대조는 레코드 지문(meta.mix 를 뺀 정규 JSON 의 sha256)으로 — 입력을 다시 흘려 읽어 맞춤.
    structural = (
        "record.required_fields",
        "mixrec.fields",
        "reward.fields",
        "pair.roles",
        "pair.enums",
        "messages.prompt_roles",
    )
    first: list[tuple[str, str]] = []
    second: list[tuple[str, str]] = []
    prev = None
    seen: set[str] = set()
    digests: dict[tuple[str, str], bytes] = {}
    facts: list[tuple[Any, ...]] = []
    want_c: Counter[str] = Counter()
    n_in_out: Counter[str] = Counter()
    n_rows = ext_n = 0
    try:
        for o in iter_shards(d / "records"):
            n_rows += 1
            shape = (
                task_problems(o)
                if role == ROLE_TASKS
                else pair_problems(o, external=_is_ext_row(o))
            )
            if shape is not None:
                first.append((shape, str(o.get("id"))[:80]))
                if shape in structural:
                    continue
            else:
                if o["id"] in seen:
                    first.append(("record.id_unique", o["id"]))
                seen.add(o["id"])
                if prev is not None and not prev < o["id"]:
                    first.append(("record.order_by_id", f"{prev} ≥ {o['id']}"))
                prev = o["id"]
                if not nfc_ok(o):
                    first.append(("text.nfc", o["id"]))
                if (mp := _mixrec_problem(o, role)) is not None:
                    first.append(("mixrec.fields", f"{o['id']}: {mp}"))
                    continue
            meta = o["meta"]
            mx = meta.get("mix")
            if not isinstance(mx, Mapping) or _mixrec_problem(o, role) is not None:
                continue
            digests[(str(mx["input"]), o["id"])] = _digest(o)
            ext = mx["input"].startswith("pairs_external[")
            if role == ROLE_TASKS:
                want_bucket = str(meta["task"]["family"])
                facts.append(task_fact(o))
            else:
                want_bucket = BUCKET_EXTERNAL if ext else BUCKET_RULE
                facts.append(pair_fact(o, mx["bucket"]))
            want_c[meta["exposure_key"]] += 1
            n_in_out[mx["input"]] += 1
            if mx["bucket"] != want_bucket:
                second.append(
                    (
                        "mix.shares_recount",
                        f"{o['id']}: meta.mix.bucket {mx['bucket']!r} ≠ 다시 판정한 값 {want_bucket!r}",
                    )
                )
            ext_n += ext
            if S.unit_hit(o, allu) is not None:
                name = (
                    "split.no_registered_records"
                    if (meta.get("qa_ref") or {}).get("qa_id") in allu["record"]
                    else (
                        "split.no_registered_docs"
                        if meta.get("source_doc_id") in allu["doc"]
                        else "split.no_registered_units"
                    )
                )
                second.append((name, f"{o['id']}: 보존 단위(v0·v0.1)에 걸림"))
            if S.block_source(o, block, ids) is not None:
                second.append(("split.no_blocklist_hit", f"{o['id']}: 차단목록 적중"))
            elif S.BM.material(o)[0] is None:  # 판 8 bm-1 — 재료 없는 기록은 대조되지 않음
                second.append(("split.no_blocklist_hit", f"{o['id']}: 차단 대조 재료 없음(bm-1)"))
            if not ext:
                lin = lineage.get(mx["input"])
                if lin is None or lin.get(meta["source_doc_id"], "∅") is not None:
                    second.append(
                        (
                            "record.lineage",
                            f"{o['id']}: 원천 문서 {meta['source_doc_id']} 가 text 계열 parent 에 없거나 제외 라벨",
                        )
                    )
            if role == ROLE_TASKS:
                for k in row_problems(o, "tasks", ctx, think_checked):
                    second.append(
                        (
                            "reward.verifier_in_bundle"
                            if k == "reward.verifier_in_bundle"
                            else "reward.fields",
                            f"{o['id']}: {k}"
                            + (
                                f"(chance {meta['task']['chance']} ≥ {RL_CHANCE_MAX})"
                                if k == "rl.chance"
                                else ""
                            ),
                        )
                    )
            elif think_checked and think_unbalanced(o):
                second.append(("pair.enums", f"{o['id']}: <think> 표시가 짝이 맞지 않음"))
    except (OSError, ValueError) as e:
        return [*probs, ("jsonl.parse_utf8", str(e))]
    probs += first
    if any(n in structural for n, _m in first):
        return probs
    # 입력 대조(mixrec.fields — 산출 = 입력 그대로 + meta.mix): 입력을 다시 흘려 읽어 지문 비교
    found: set[tuple[str, str]] = set()
    for rr in GROUP[role]:
        for x in ctx.of(rr):
            for r in iter_shards(x.dir / "records"):
                k = (x.key, str(r.get("id")))
                dg = digests.get(k)
                if dg is None:
                    continue
                found.add(k)
                if _digest(r, strip=False) != dg:
                    second.insert(
                        0,
                        (
                            "mixrec.fields",
                            f"{k[1]}: 입력 {k[0]} 의 레코드와 같지 않음(meta.mix 를 뺀 나머지)",
                        ),
                    )
    for k in sorted(set(digests) - found):
        second.insert(
            0,
            (
                "mixrec.fields",
                f"{k[1]}: 입력 {k[0]} 의 레코드와 같지 않음(meta.mix 를 뺀 나머지 — 입력에 없음)",
            ),
        )
    probs += second
    # 몫(mix.shares_recount) — 과제: 노출 열쇠당 과제 수 상한, 쌍: 외부 쌍 몫
    if role == ROLE_PAIRS:
        re_sh = shares_of_pairs(p, ext_n, n_rows - ext_n)
    else:
        m_t = (meas.get("mix.shares") or {}).get("tasks_per_exposure_key") or {}
        re_sh = shares_of_tasks(p, want_c, m_t.get("keys_over"), m_t.get("dropped"))
    m_sh = meas.get("mix.shares")
    if not isinstance(m_sh, Mapping) or set(re_sh) != set(m_sh):
        probs.append(("mix.shares_recount", f"규칙 이름 {m_sh!r} ≠ 다시 센 {sorted(re_sh)}"))
    else:
        for k, s in re_sh.items():
            got = m_sh.get(k) or {}
            for fld in s:
                if got.get(fld) != s[fld]:
                    probs.append(
                        (
                            "mix.shares_recount",
                            f"{k}.{fld}: measure {got.get(fld)!r} ≠ 산출을 다시 센 값 {s[fld]!r}",
                        )
                    )
            if not s["ok"]:
                probs.append(
                    (
                        "mix.shares_recount",
                        f"{k}: 다시 센 몫 {s['realized']} 이 설정 {s['nominal']}({s['kind']}) 밖",
                    )
                )
    # 내용 measure 재셈(mix.rl_tasks · mix.rl_pairs · mix.rl_abstention)
    if role == ROLE_TASKS:
        want = (
            {**tasks_content(facts), "verifier": bundle_summary(ctx)}
            if bundle is not None
            else None
        )
        if meas.get("mix.rl_pairs") is not None:
            probs.append(("mix.shares_recount", "mix.rl_pairs 는 과제 산출에서 null 이어야 함"))
        if want is not None and meas.get("mix.rl_tasks") != want:
            probs.append(("mix.shares_recount", "mix.rl_tasks ≠ 산출을 다시 센 값"))
    else:
        if meas.get("mix.rl_tasks") is not None:
            probs.append(("mix.shares_recount", "mix.rl_tasks 는 쌍 산출에서 null 이어야 함"))
        if meas.get("mix.rl_pairs") != pairs_content(facts):
            probs.append(("mix.shares_recount", "mix.rl_pairs ≠ 산출을 다시 센 값"))
    if meas.get("mix.rl_abstention") != abstention(role, facts):
        probs.append(("mix.shares_recount", "mix.rl_abstention ≠ 산출을 다시 센 값"))
    # 노출 장부(mix.exposure_closure)
    try:
        expo = list(read_jsonl_zst(d / "exposure.jsonl.zst"))
    except (OSError, ValueError) as e:
        expo = []
        probs.append(("mix.exposure_closure", f"exposure.jsonl.zst 를 읽지 못함: {e}"))
    got_e = {e.get("exposure_key"): e for e in expo}
    keys = [e.get("exposure_key") for e in expo]
    if keys != sorted(want_c):
        probs.append(
            (
                "mix.exposure_closure",
                f"노출 장부 열쇠(줄 {len(keys)})가 산출 레코드의 exposure_key 정렬 목록({len(want_c)})과 다름",
            )
        )
    for k, n in want_c.items():
        e = got_e.get(k) or {}
        if e.get("count") != n or e.get("by_channel") != {CHANNEL[role]: n}:
            probs.append(
                (
                    "mix.exposure_closure",
                    f"{k}: 장부 {e.get('count')}·{e.get('by_channel')} ≠ 산출 수 {n}({CHANNEL[role]})",
                )
            )
            break
    if meas.get("mix.exposure") != exposure_measure(
        [{"count": n} for _k, n in sorted(want_c.items())]
    ):
        probs.append(("mix.exposure_closure", "mix.exposure ≠ 장부를 다시 센 값"))
    # 장부(mix.rl_ledger_closure)
    led = meas.get("mix.rl_ledger") or {}
    try:
        if led["in"] != led["out"] + sum(led["dropped"].values()):
            probs.append(("mix.rl_ledger_closure", "in ≠ out + Σ dropped"))
        if set(led["dropped"]) != set(REASONS):
            probs.append(
                (
                    "mix.rl_ledger_closure",
                    f"dropped 사유 {sorted(led['dropped'])} ≠ 닫힌 목록 {list(REASONS)}",
                )
            )
        if led["out"] != n_rows:
            probs.append(("mix.rl_ledger_closure", f"out {led['out']} ≠ 산출 {n_rows}"))
        want_in = {x.key for rr in GROUP[role] for x in ctx.of(rr)}
        if set(led["by_input"]) != want_in:
            probs.append(("mix.rl_ledger_closure", "by_input 이 입력 역할과 맞지 않음"))
        for k, v in led["by_input"].items():
            if v["in"] != v["out"] + sum(v["dropped"].values()):
                probs.append(("mix.rl_ledger_closure", f"by_input.{k}: in ≠ out + Σ dropped"))
        for k in ("in", "out"):
            if sum(v[k] for v in led["by_input"].values()) != led[k]:
                probs.append(("mix.rl_ledger_closure", f"Σ by_input.{k} ≠ {k}"))
        if role == ROLE_TASKS and led["dropped"]["external_cap"] != 0:
            probs.append(("mix.rl_ledger_closure", "과제 산출에 external_cap 으로 뺀 수가 있음"))
        if role == ROLE_PAIRS and led["dropped"]["exposure_cap"] != 0:
            probs.append(("mix.rl_ledger_closure", "쌍 산출에 exposure_cap 으로 뺀 수가 있음"))
        if role == ROLE_TASKS:
            st = (meas.get("mix.shares") or {}).get("tasks_per_exposure_key") or {}
            if st.get("dropped") != led["dropped"]["exposure_cap"]:
                probs.append(
                    (
                        "mix.rl_ledger_closure",
                        f"mix.shares.tasks_per_exposure_key.dropped {st.get('dropped')} ≠ dropped.exposure_cap {led['dropped']['exposure_cap']}",
                    )
                )
        if any(led["by_input"].get(k, {}).get("out") != n for k, n in n_in_out.items()):
            probs.append(
                (
                    "mix.rl_ledger_closure",
                    "by_input.out 이 산출 레코드의 meta.mix.input 별 수와 다름",
                )
            )
    except (KeyError, TypeError) as e:
        probs.append(("mix.rl_ledger_closure", f"mix.rl_ledger 꼴이 아님: {e}"))
    bds = meas.get("mix.blocklist_dropped_by_source") or {}
    # 판 15 §54.2 — 근접 지문 차단(사유 blocklist · 출처 near)은 measure mix.near_block.dropped 를 더해 닫음
    if isinstance(led.get("dropped"), Mapping) and sum(
        v for v in bds.values() if isinstance(v, int)
    ) + NF.near_dropped(meas) != led["dropped"].get("blocklist"):
        probs.append(
            (
                "mix.rl_ledger_closure",
                f"mix.blocklist_dropped_by_source 합(+ 근접 지문 차단 {NF.near_dropped(meas)}) ≠ dropped.blocklist {led['dropped'].get('blocklist')}",
            )
        )
    probs += [("mix.rl_ledger_closure", x) for x in S.bm_closure(meas)]
    # 판 15 §54.4 — 산출을 다시 읽어 같은 함수로 근접 지문 적중 0 · 대조 불가 0(끈 run 은 measure 가 없어야 함)
    led_bl = (led.get("dropped") or {}).get("blocklist") if isinstance(led, Mapping) else None
    probs += [
        (NDB.RESIDUAL_CHECK, x)
        for x in NF.residual_problems(
            out,
            raw,
            meas,
            iter_shards(d / "records") if raw.get("near_block") else (),
            mode="turns",
            dropped_ledger=led_bl if isinstance(led_bl, int) else None,
        )
    ]
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("mix.rl_no_absolute_paths", x) for x in checks._abs_problems(d, roots)]
    return probs


def _digest(o: Mapping[str, Any], *, strip: bool = True) -> bytes:
    """레코드 지문 — 정규 JSON(shards.dumps: 열쇠 정렬)의 sha256. strip 이면 meta.mix 를 뺀 나머지(산출 → 입력 꼴)."""
    if strip:
        o = {**o, "meta": {k: v for k, v in (o.get("meta") or {}).items() if k != "mix"}}
    return hashlib.sha256(dumps(o).encode("utf-8")).digest()


def _is_ext_row(o: Mapping[str, Any]) -> bool:
    """쌍 산출 레코드가 외부 쌍 입력에서 왔나 — meta.mix.input 으로(없거나 꼴이 틀리면 규칙 쌍 기준으로 꼴 검사 → mixrec.fields 가 따로 잡음)."""
    mx = (o.get("meta") or {}).get("mix") if isinstance(o, Mapping) else None
    return isinstance(mx, Mapping) and str(mx.get("input", "")).startswith("pairs_external[")
