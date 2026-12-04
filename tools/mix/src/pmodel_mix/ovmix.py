# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(M·K·A·P·SM·SQ·OV·GP)·명령 줄 도구(사람용 줄)
"""명령 `sft-pick`·`sft-overlay`(판 12 — docs/tools/mix.md §42, N3 응답 분포 축 · 판 13 §44 — 덧씌움 재검 규칙 ov-2).

sft-pick(규칙 pick-1): 승인된 지시학습 혼합(base)에서 sft 의 몫 표집 `sft-pick-1` 과 **같은 규칙**(sha256("<seed>:pick:<id>") 오름차순 ·
같으면 id 순 · 앞 ⌈몫 × N⌉ — tools/sft data.pick_ids 의 사본, 도구끼리 import 하지 않음)으로 기록을 골라 **원 줄 바이트 그대로**(base 와
같은 id 순) 낸다. 몫 measure 는 base 의 행을 물려받음(ok = base 값 · realized_sample = 이 산출로 다시 셈).

sft-overlay(규칙 ov-2 — 판 12 의 ov-1 에서 덧씌운 기록의 외국 문자 허용 글자에 원 응답을 더함): base(표본 또는 혼합)에 자기 재작성 산출(swap)의 응답을 덧씌우고(사용자 턴·meta 같음 검증 — 다르면 시작 전 거부),
새 응답을 섞기 거름 sq-1 의 응답 쪽 둘 → 13 어절 겹침(§35 규칙 그대로) 순으로 재검해 걸리면 base 줄로 되돌린 뒤, 자기 생성 되새김(replay)
R = 반올림(몫 ÷ (1 − 몫) × N′) 건을 원천 비중으로 얹는다. 경찰 몫 하한의 분모에는 되새김을 넣지 않음(몫 행 realized_sample = base′ 만).

두 명령 모두 시작 전 검사가 입력을 끝까지 읽어 계획을 세우고(실행은 그 계획을 그대로 씀), 사후 검사는 입력에서 계획을 다시 세워 산출 바이트·
measure 를 대조한다. 산출은 PER_SHARD 기록 조각마다 부분 산출 폴더에 먼저 쓰고(이어 가기), 끝나면 manifest 를 마지막에 쓴다.
"""

from __future__ import annotations

import copy
import hashlib
import io
import itertools
import json
import math
import shutil
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

import zstandard
from pydantic import ValidationError

from . import (
    RULES_V12_CONTRACT_VERSION,
    RULES_V13_CONTRACT_VERSION,
    RULES_V15_CONTRACT_VERSION,
    TOOL,
    TOOL_VERSION,
    checks,
)
from . import artifacts as A
from . import benchov as OVB
from . import genprofile as GP
from . import ndb as NDB
from . import overlap as OV
from . import partial as P
from . import rsnshare as RSN
from . import sftfilter as SQ
from . import sftmix as SM
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .params import OV_CACHE_IGNORE, OVERLAY_V15_PARAMS, OverlayParams, PickParams, SftParams
from .sftbalance import percentile
from .shards import dumps, shard_paths, write_jsonl_lines_zst, write_jsonl_zst
from .typechecks import nfc_ok, shard_layout, type_is_a

PICK = "sft-pick"
OVERLAY = "sft-overlay"
COMMANDS = (PICK, OVERLAY)
ROLE = {PICK: "picked", OVERLAY: "overlaid"}
OUT_TYPE = "mixed_training_jsonl"
SWAP_TYPE = "selfrw_jsonl"
REPLAY_TYPE = "general_selfgen_jsonl"
PICK_RULE = "pick-1"
#: sft 쪽 규칙 이름(tools/sft data.PICK_RULE) — 사본 대조 시험이 두 이름·두 함수를 묶음
SFT_PICK_RULE = "sft-pick-1"
#: 판 13(§44.1 ①): ov-1 → ov-2 — 덧씌운 기록의 외국 문자 재검 허용 글자에 원 응답(base 줄 마지막 assistant 글)을 더함
OV_RULE = "ov-2"
#: 명령마다 산출 본문·manifest·도구 키에 적는 계약 판 — sft-pick 은 출력 규칙이 판 12 그대로라 12 고정([compat] §44.2) · sft-overlay 는 판 14(blend 만 바꿈)에서도 13 고정
CONTRACT_OF = {PICK: RULES_V12_CONTRACT_VERSION, OVERLAY: RULES_V13_CONTRACT_VERSION}
#: 판 15 §52.2 — sft-overlay 모든 run 의 풀이 몫 measure(rsn-share-1)
RATIONALE_MEASURE = "mix.overlay.rationale"
#: 판 15 §52.1 ⑥ — 풀이 몫 하한 사후 검사(값이 있을 때만 판정 · 실패 = 오류 share_unmet)
RATIONALE_CHECK = "mix.rationale_share"
LINE = {PICK: "pick", OVERLAY: "overlay"}
SFT_FAMILY = ("sft", "sft-instruct-start")
BASE_COMMANDS = {PICK: SFT_FAMILY, OVERLAY: (*SFT_FAMILY, PICK)}
#: 소비자 sft 가 혼합에 요구하는 일곱(sft checks.RECORDS_REQUIRES 사본) — mix sft·sft-instruct-start 의 [[produces]] mixed 사후 검사에 있음
SFT_REQUIRES = (
    "split.no_registered_units",
    "split.no_registered_docs",
    "split.no_registered_records",
    "split.no_blocklist_hit",
    "record.lineage",
    "gen.no_held_out",
    "mix.shares_recount",
)
#: swap(selfrw_jsonl)에 요구하는 생산자 검사(§42.3 ② — respgen selfrw 의 [[produces]] 사후 검사). manifest 는 사후 검사가 모두 통과해야만
#: 쓰이므로(D2-0048) 생산자 = respgen·명령 selfrw 로 확인한다(이름 목록 ⊆ 생산자 선언은 계약 시험 — 도구는 남의 tool.toml 을 읽지 않음)
SWAP_REQUIRES = (
    "selfrw.ids_preserved",
    "selfrw.user_turn_unchanged",
    "selfrw.meta_unchanged",
    "selfrw.answer_line_kept",
    "selfrw.generator_single",
    "split.no_registered_units",
    "split.no_registered_docs",
    "split.no_registered_records",
    "split.no_blocklist_hit",
    "record.lineage",
)
SWAP_PRODUCER = ("respgen", "selfrw")
REPLAY_PRODUCER = ("respgen", "selfgen")
BOUND_ROLES = ("registry", "registry_v01", "blocklist", "blocklist_add", *OVB.ROLES, "tokenizer")
TYPES = {
    "base": OUT_TYPE,
    "swap": SWAP_TYPE,
    "replay": REPLAY_TYPE,
    "registry": "id_registry",
    "registry_v01": "id_registry",
    "blocklist": "blocklist",
    "blocklist_add": "blocklist",
    "bench_qa": "qa_jsonl",
    "bench_text": "text_jsonl",
    "tokenizer": "tokenizer_line",
}
PER_SHARD = SM.PER_SHARD
#: 되돌림 사유(이 순서로 처음 걸린 하나 — sq-1 의 응답 쪽 둘이 13 어절 겹침보다 앞: sft 의 거름 순서와 같음)
RESTORE = ("foreign_script", "span_not_in_rationale", "bench_overlap")
#: 되새김 후보 제외 사유(이 순서로 처음 걸린 하나)
EXCLUDE = (
    "registry",
    "blocklist",
    "exposure_dup",
    "foreign_script",
    "span_not_in_rationale",
    "bench_overlap",
)
PICK_MEASURES = frozenset(
    {"mix.shares", "mix.line", "mix.pick", "mix.wall_seconds", "mix.peak_rss_mb", "mix.test_knobs"}
)
OVERLAY_MEASURES = frozenset(
    {
        "mix.shares",
        "mix.line",
        "mix.overlay",
        "mix.general_profile",
        "mix.self_gen",
        RATIONALE_MEASURE,
        "mix.wall_seconds",
        "mix.peak_rss_mb",
        "mix.test_knobs",
    }
)
TIME_MEASURES = ("mix.wall_seconds", "mix.peak_rss_mb")
REPLAY_SHARE_KEY = "sft.selfrw.replay_share"


def contract_of(command: str, p: Any) -> int:
    """본문·manifest·열쇠의 계약 판 — sft-overlay 는 판 15 파라미터(§52.3)를 준 run 만 15, 아니면 출력 규칙 판 13 그대로([compat] 골든)."""
    if command == OVERLAY and any(getattr(p, k, None) is not None for k in OVERLAY_V15_PARAMS):
        return RULES_V15_CONTRACT_VERSION
    return CONTRACT_OF[command]


def _h(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def pick_ids(ids: list[str], share: float, seed: int) -> set[str]:
    """규칙 pick-1 — tools/sft `data.pick_ids`(sft-pick-1)의 사본. 몫 ≥ 1 이면 전부."""
    if share >= 1.0:
        return set(ids)
    n = math.ceil(share * len(ids))
    return set(sorted(ids, key=lambda i: (_h(f"{seed}:pick:{i}"), i))[:n])


def replay_order(seed: str, rid: str) -> str:
    return _h(f"ov:{seed}:{rid}")


def replay_count(share: float, n: int) -> int:
    """R = 반올림(몫 ÷ (1 − 몫) × N′) — 반 올림(.5 는 위로). 설정 소수 글자 그대로의 유리수로 셈(부동소수 끝자리 흔들림 없음)."""
    s = Fraction(str(share))
    x = s / (1 - s) * n
    return math.floor(x + Fraction(1, 2))


def quotas(r: int, weights: Mapping[str, float]) -> dict[str, int]:
    """원천 몫 q_s = ⌊R × w_s⌋ · 남는 수는 소수부가 큰 원천부터 하나씩(같으면 원천 이름 순)."""
    exact = {s: Fraction(str(w)) * r for s, w in weights.items()}
    q = {s: math.floor(x) for s, x in exact.items()}
    left = r - sum(q.values())
    for s in sorted(exact, key=lambda s: (-(exact[s] - q[s]), s))[: max(0, left)]:
        q[s] += 1
    return dict(sorted(q.items()))


# ───────────────────────────── 읽기 ─────────────────────────────


def iter_lines(d: Path) -> Iterator[str]:
    """records/ 샤드의 줄(끝 줄바꿈 뺀 글 — 바이트 그대로 다시 쓰려고 파싱 전 글을 들고 다님)."""
    for p in shard_paths(d / "records"):
        with open(p, "rb") as f:
            text = io.TextIOWrapper(
                zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8", newline="\n"
            )
            for line in text:
                s = line[:-1] if line.endswith("\n") else line
                if s.strip():
                    yield s


def iter_recs(d: Path) -> Iterator[tuple[str, dict[str, Any]]]:
    for s in iter_lines(d):
        yield s, json.loads(s)


@dataclass
class Ctx:
    command: str = PICK
    params: Any = None
    inputs: list[SM.In] = field(default_factory=list)
    base_cmd: str | None = None
    base_body: dict[str, Any] | None = None
    #: base 를 낸 지시학습 혼합(sft·sft-instruct-start)의 파라미터·명령 — 몫 행 다시 셈(realized_sample)의 정의
    origin_params: SftParams | None = None
    origin_cmd: str | None = None
    tokenizer_line: str | None = None
    tok: Any = None
    sm: Any = None  # sftmix.Ctx — 보존·차단·벤치 재료를 sftmix 함수 그대로 읽음
    plan: Any = None
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None
    #: 판 15 §54.3 — 허용 기록 집합(allow_ids 를 받은 sft-overlay 만): allow.json · {from: id 집합} · 그 산출 content_id
    allow_doc: dict[str, Any] | None = None
    allow: dict[str, set[str]] | None = None
    allow_cid: str | None = None

    def of(self, role: str) -> list[SM.In]:
        return [x for x in self.inputs if x.role == role]

    def one(self, role: str) -> SM.In:
        return self.of(role)[0]


def _f(item: str, error: str, msg: str) -> checks.Finding:
    return checks.Finding(item, error, msg)


def _load(
    out: Path, role: str, index: int | None, ref: Any, f: list[checks.Finding]
) -> SM.In | None:
    label = role if index is None else f"{role}[{index}]"
    try:
        d = A.art_dir(out, ref.path)
        m = M.read_manifest(d) if d.is_dir() else None
    except (ValueError, M.ManifestError, OSError) as e:
        f.append(_f("inputs.manifest", "input_missing", f"{label}: {e}"))
        return None
    if m is None:
        f.append(
            _f(
                "inputs.manifest",
                "input_missing",
                f"{label}: 산출물이 없다({ref.path} — manifest 없음)",
            )
        )
        return None
    if m.get("content_id") != ref.content_id:
        f.append(
            _f("inputs.manifest", "input_missing", f"{label}: content_id 가 파라미터와 다르다")
        )
        return None
    if not type_is_a(m.get("type"), TYPES[role]):
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                f"{label}: 타입 {m.get('type')!r} ≠ {TYPES[role]!r}(mix.md §42 — {role} 는 {TYPES[role]} 만 받음)",
            )
        )
        return None
    return SM.In(role, index, ref, d, m)


def _validate(raw: Mapping[str, Any], model: Any, f: list[checks.Finding]) -> Any:
    try:
        return model.model_validate(dict(raw))
    except ValidationError as e:
        for x in e.errors(include_url=False):
            role = str(x["loc"][0]) if x["loc"] else ""
            if x["type"] in ("missing", "too_short") and role in TYPES:
                f.append(_f("inputs.manifest", "input_missing", f"필수 입력 {role} 이 없다"))
            else:
                f.append(
                    _f(
                        "params.schema",
                        "param_invalid",
                        f"{'.'.join(map(str, x['loc']))}: {x['msg']}",
                    )
                )
        f.sort(key=lambda x: x.error != "input_missing")
        return None


def _body_of(d: Path) -> dict[str, Any]:
    try:
        return dict(M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"])
    except (M.ManifestError, OSError, ValueError, KeyError):
        return {}


def _producer(m: Mapping[str, Any], d: Path) -> tuple[str | None, str | None]:
    return (m.get("producer") or {}).get("tool"), _body_of(d).get("command")


def parent_cid(m: Mapping[str, Any], role: str) -> str | None:
    got = [pp.get("content_id") for pp in m.get("parents") or [] if pp.get("role") == role]
    return str(got[0]) if len(got) == 1 and got[0] else None


def has_parent_role(m: Mapping[str, Any], role: str) -> bool:
    return any(pp.get("role") == role for pp in m.get("parents") or [])


def swap_answer_model(m: Mapping[str, Any]) -> tuple[str | None, str]:
    """swap 의 「응답이 학습될 모델」 — 대조 대상(inputs.rewriter_single).

    교사 모드 selfrw(respgen.md §28 — 부모 역할 `student` 가 있음)는 응답을 교사가 쓰고 학생이 학습하므로 학생 판,
    아니면 재작성 모델(부모 `model`) 판. 돌려주는 둘째 값은 어느 칸을 읽었는지(오류 글·measure 용).
    """
    if has_parent_role(m, "student"):
        return parent_cid(m, "student"), "student"
    return parent_cid(m, "model"), "model"


def origin_of(
    out: Path, d: Path, m: Mapping[str, Any]
) -> tuple[Path | None, dict[str, Any], str | None]:
    """base 를 거슬러 그 표본·덧씌움의 바탕이 된 지시학습 혼합(sft·sft-instruct-start) — (dir, manifest, 명령). 못 찾으면 (None, {}, None)."""
    seen: set[str] = set()
    while True:
        tool, cmd = _producer(m, d)
        if tool != TOOL:
            return None, {}, None
        if cmd in SFT_FAMILY:
            return d, dict(m), cmd
        if cmd not in COMMANDS:
            return None, {}, None
        cid = parent_cid(m, "base")
        if cid is None or cid in seen:
            return None, {}, None
        seen.add(cid)
        nd = A.find_dir(out, cid)
        if nd is None:
            return None, {}, None
        d, m = nd, M.read_manifest(nd) or {}


def _origin_params(ctx: Ctx, out: Path, base: SM.In, f: list[checks.Finding]) -> None:
    od, _om, cmd = origin_of(out, base.dir, base.manifest)
    if od is None:
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                f"base({base.name}): 바탕 지시학습 혼합(mix sft·sft-instruct-start)을 거슬러 찾지 못함 — 몫 행을 다시 셀 정의가 없습니다",
            )
        )
        return
    try:
        ctx.origin_params = SftParams.model_validate(_body_of(od).get("params") or {})
        ctx.origin_cmd = cmd
    except ValidationError as e:
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                f"base 의 바탕 혼합 {od.parent.name} 의 resolved_config params 를 읽지 못함 — {e.errors(include_url=False)[:2]}",
            )
        )


ALLOW_TYPE = "near_allow_ids"
ALLOW_CHECK = "inputs.allow_ids_match"


def _allow_findings(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    """판 15 §54.3 ⓒ — allow_ids(near-allow 산출)를 읽고 inputs.base·replay content_id 가 이 run 의 base·replay 와 같은지(다르면 input_invalid)."""
    from . import nearallow as NA  # noqa: PLC0415, N812 — nearallow 가 sftmix 를 부름(순환 방지)

    p: OverlayParams = ctx.params
    ref = p.allow_ids
    assert ref is not None
    try:
        d = A.art_dir(out, ref.path)
        m = M.read_manifest(d) if d.is_dir() else None
    except (ValueError, M.ManifestError, OSError) as e:
        f.append(_f("inputs.manifest", "input_missing", f"allow_ids: {e}"))
        return
    if m is None or m.get("content_id") != ref.content_id:
        f.append(
            _f(
                "inputs.manifest",
                "input_missing",
                f"allow_ids: 산출물이 없거나 content_id 가 파라미터와 다르다({ref.path})",
            )
        )
        return
    if not type_is_a(m.get("type"), ALLOW_TYPE):
        f.append(
            _f(
                ALLOW_CHECK,
                "input_invalid",
                f"allow_ids: 타입 {m.get('type')!r} ≠ {ALLOW_TYPE!r} — mix near-allow 산출을 줍니다(mix.md §54.3)",
            )
        )
        return
    for msg in A.revoked_problems(out, [ref.content_id]):
        f.append(_f("upstream.revoked", "upstream_revoked", f"allow_ids: {msg}"))
    try:
        doc, sets = NA.read_allow(d)
    except (OSError, ValueError) as e:
        f.append(_f(ALLOW_CHECK, "input_invalid", f"allow_ids 를 읽지 못함 — {e}"))
        return
    inp = doc.get("inputs") or {}
    want_rep = sorted(r.content_id for r in p.replay)
    if inp.get("base") != p.base.content_id or sorted(inp.get("replay") or []) != want_rep:
        f.append(
            _f(
                ALLOW_CHECK,
                "input_invalid",
                f"허용 집합({m.get('name')})의 입력이 이 run 과 다릅니다 — base {str(inp.get('base'))[:26]} ≠ {p.base.content_id[:26]} "
                f"또는 replay {len(inp.get('replay') or [])} ≠ {len(want_rep)} 개 · 같은 표본 혼합·되새김 후보로 near-allow 를 다시 돌린 산출을 줍니다(mix.md §54.3 ⓒ)",
            )
        )
        return
    ctx.allow_doc, ctx.allow, ctx.allow_cid = doc, sets, ref.content_id


def _base_findings(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    """inputs.types(base) — 생산자 mix · 명령이 허용 목록 안(표본의 표본·덧씌움의 덧씌움 금지)."""
    b = ctx.one("base")
    tool, cmd = _producer(b.manifest, b.dir)
    ctx.base_cmd, ctx.base_body = cmd, _body_of(b.dir)
    allowed = BASE_COMMANDS[ctx.command]
    if tool != TOOL or cmd not in allowed:
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                f"base({b.name}) 의 생산자가 {tool} {cmd} 입니다 — {ctx.command} 는 mix {'·'.join(allowed)} 산출만 받습니다"
                "(표본의 표본·덧씌움의 덧씌움 금지 — mix.md §42.2 ①·§42.3 ⑨)",
            )
        )
        return
    _origin_params(ctx, out, b, f)


def _common_findings(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    for x in ctx.inputs:
        try:
            why = checks._sample_problem(x.manifest, x.dir, consumer_is_sample=False)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(_f("inputs.not_sample", "input_is_sample", f"{x.key}: {why}"))
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(_f("upstream.revoked", "upstream_revoked", msg))
    for x in [*ctx.of("base"), *ctx.of("swap"), *ctx.of("replay")]:
        if (x.manifest.get("rights") or {}).get("train", "deny") == "deny":
            f.append(
                _f(
                    "rights.train_allowed",
                    "rights_action_denied",
                    f"{x.key}({x.name}): rights.train = deny",
                )
            )


# ───────────────────────────── 몫 행(물려받음 + 표본 다시 셈) ─────────────────────────────


def share_row(o: Mapping[str, Any]) -> tuple[Any, ...]:
    """산출 기록 → sftmix.shares_of 의 행(bucket, police, generated, reading, admin_reading, explanatory, safety, source) — meta.mix 의 판정을 씀."""
    meta = o["meta"]
    mx = meta.get("mix") or {}
    task = meta.get("task") or {}
    src = str(meta.get("source"))
    gen = bool(mx.get("generated"))
    rd = bool(mx.get("reading"))
    b = mx.get("bucket")
    return (
        b,
        bool(mx.get("police")),
        gen,
        rd,
        rd and src in SM.ADMIN_DOC_READING_SOURCES,
        gen and task.get("form") == "explanatory",
        task.get("safety") if b == "safety" else None,
        src,
    )


def inherited_shares(
    base_shares: Mapping[str, Any], rows: list[tuple[Any, ...]], ctx: Ctx
) -> dict[str, dict[str, Any]]:
    """base 의 행을 그대로 + inherited: true + realized_sample(이 산출 기록으로 다시 셈 — 같은 분모 규칙). ok 는 base 값 그대로."""
    p = ctx.origin_params
    assert p is not None and ctx.origin_cmd is not None
    again = SM.shares_of(rows, p, p.sft_total_records, ctx.origin_cmd)
    out: dict[str, dict[str, Any]] = {}
    for k, row in base_shares.items():
        if k == "replay":  # 덧씌움 산출을 다시 받지 않으므로 base 에 없음 — 있으면 사후 검사가 잡음
            continue
        out[k] = {**row, "inherited": True, "realized_sample": (again.get(k) or {}).get("realized")}
    return out


# ───────────────────────────── sft-pick ─────────────────────────────


@dataclass
class PickPlan:
    n_in: int
    picked: set[str]
    order: list[str]  # 고른 id(base 순서)


def precheck_pick(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None
) -> tuple[list[checks.Finding], Ctx]:
    f: list[checks.Finding] = []
    out = Path(out)
    ctx = Ctx(command=PICK)
    p = _validate(raw, PickParams, f)
    if p is None:
        return f, ctx
    ctx.params = p
    if (x := _load(out, "base", None, p.base, f)) is not None:
        ctx.inputs.append(x)
    if f:
        return f, ctx
    _base_findings(ctx, out, f)
    _common_findings(ctx, out, f)
    if f:
        return f, ctx
    b = ctx.one("base")
    ids: list[str] = []
    seen: set[str] = set()
    try:
        for _s, rec in iter_recs(b.dir):
            rid = rec.get("id")
            if not isinstance(rid, str) or rid in seen:
                f.append(
                    _f(
                        "inputs.boundary_recheck",
                        "input_invalid",
                        f"base 의 기록 id {rid!r} 가 비었거나 겹침",
                    )
                )
                break
            seen.add(rid)
            ids.append(rid)
    except (OSError, ValueError, zstandard.ZstdError) as e:
        f.append(_f("inputs.boundary_recheck", "input_invalid", f"base 기록을 읽지 못함 — {e}"))
    if f:
        return f, ctx
    got = pick_ids(ids, p.pick_share, p.pick_seed)
    ctx.plan = PickPlan(len(ids), got, [i for i in ids if i in got])
    checks._output_findings(ctx, f, out, key_of)  # type: ignore[arg-type]
    return f, ctx


def pick_lines(ctx: Ctx) -> Iterator[str]:
    pl: PickPlan = ctx.plan
    for s, rec in iter_recs(ctx.one("base").dir):
        if rec["id"] in pl.picked:
            yield s


def pick_measures(ctx: Ctx, recs: list[dict[str, Any]]) -> dict[str, Any]:
    p, pl = ctx.params, ctx.plan
    base_sh = A.read_measures(ctx.one("base").dir).get("mix.shares") or {}
    return {
        "mix.shares": inherited_shares(base_sh, [share_row(o) for o in recs], ctx),
        "mix.line": LINE[PICK],
        "mix.pick": {
            "rule": PICK_RULE,
            "share": p.pick_share,
            "seed": p.pick_seed,
            "in": pl.n_in,
            "picked": len(pl.order),
        },
    }


# ───────────────────────────── sft-overlay ─────────────────────────────


@dataclass
class OvPlan:
    n_base: int = 0
    #: id → 산출 줄의 출처: "swap"(덧씌움 줄 — 적용·원 응답 유지 모두) | "base"(swap 없음 또는 되돌림)
    kept: dict[str, str] = field(default_factory=dict)
    dropped_by_swap: list[str] = field(default_factory=list)
    swap_applied_in: int = 0
    restored: dict[str, str] = field(default_factory=dict)  # id → 사유(RESTORE)
    #: 덧씌워 적용된 기록 id → 원 응답(base 줄 마지막 assistant 글)의 글자 모음(ov-2 외국 문자 허용 글자 — 사후 검사도 같은 인자로)
    orig_chars: dict[str, str] = field(default_factory=dict)
    base_ekeys: set[str] = field(default_factory=set)
    base_ids: set[str] = field(default_factory=set)
    replay_share: float = 0.0
    r: int = 0
    weights: dict[str, float] = field(default_factory=dict)
    quota: dict[str, int] = field(default_factory=dict)
    source_of: dict[str, str] = field(default_factory=dict)  # 되새김 입력 키 → 원천
    in_count: dict[str, int] = field(default_factory=dict)  # 되새김 입력 키 → 기록 수
    excluded: dict[str, Counter] = field(default_factory=dict)  # 원천 → 사유별
    candidates: dict[str, int] = field(default_factory=dict)
    chosen: dict[str, tuple[str, str]] = field(default_factory=dict)  # id → (입력 키, 원 줄)
    ov_applied: bool = False
    #: 판 15 §54.3 — 허용 집합 밖이라 뺀 base 기록 id(덧씌움 여부와 무관)·되새김 후보 수
    dropped_by_allow: list[str] = field(default_factory=list)
    replay_dropped_by_allow: int = 0


def _bench_on(ctx: Ctx) -> bool:
    return ctx.sm.ov is not None


def orig_chars(base_rec: Mapping[str, Any]) -> str:
    """원 응답(base 줄 마지막 assistant 글)의 글자 모음 — 허용 글자 판정은 글자 집합만 보므로 중복을 빼 들고 있음(ov-2)."""
    return "".join(sorted(set(SQ._assistant(base_rec))))


def sq_reason(rec: Mapping[str, Any], p: OverlayParams, *, orig: str = "") -> str | None:
    """sq-1 응답 쪽 둘을 새 응답에 — 규칙 함수는 sftfilter 그대로(대상 표시 meta.rewrite.applied 대신 「이 혼합이 받은 새 응답」 전부).

    ov-2(판 13 §44.1 ①): 외국 문자 허용 글 = 사용자 턴 + meta.qa.answer + `orig`. 덧씌운 기록은 `orig` = 원 응답 글자(orig_chars),
    되새김 기록은 빈 글(대조할 원 응답이 혼합 밖 — 판 12 와 같은 판정)."""
    if p.drop_foreign_script:
        qa = rec["meta"].get("qa")
        gold = qa.get("answer") if isinstance(qa, Mapping) else None
        if SQ.foreign_script(
            SQ._user(rec), SQ._assistant(rec), (gold if isinstance(gold, str) else "") + orig
        ):
            return "foreign_script"
    form = (rec["meta"].get("task") or {}).get("form")
    if (
        p.drop_span_answer_not_in_rationale
        and form in SQ.SPAN_FORMS
        and not SQ.span_answer_in_rationale(SQ._assistant(rec))
    ):
        return "span_not_in_rationale"
    return None


def _strip_meta(meta: Mapping[str, Any]) -> dict[str, Any]:
    """meta 대조 꼴 — selfrw 칸을 빼고 task.evidence_span 을 지움(생산자가 새 응답이면 null 로 둠 — respgen.md §22.4 ⑦)."""
    m = {k: v for k, v in meta.items() if k != "selfrw"}
    if isinstance(m.get("task"), Mapping):
        m["task"] = {k: v for k, v in m["task"].items() if k != "evidence_span"}
    return m


def swap_mismatch(base: Mapping[str, Any], swap: Mapping[str, Any]) -> str | None:
    """덧씌움 기록이 base 기록과 맞나 — 사용자 턴(마지막 assistant 앞 모든 턴) 바이트 같음 · 마지막 턴 assistant · meta 같음(selfrw·evidence_span 밖)."""
    bm, sm = base.get("messages") or [], swap.get("messages") or []
    if not bm or not sm or bm[-1].get("role") != "assistant" or sm[-1].get("role") != "assistant":
        return "마지막 턴이 assistant 가 아님"
    if dumps(bm[:-1]) != dumps(sm[:-1]):
        return "사용자 턴(마지막 assistant 앞 턴)이 base 와 다름"
    if dumps(_strip_meta(base.get("meta") or {})) != dumps(_strip_meta(swap.get("meta") or {})):
        return "meta 가 base 와 다름(selfrw·task.evidence_span 밖)"
    sr = (swap.get("meta") or {}).get("selfrw")
    if not isinstance(sr, Mapping) or not isinstance(sr.get("applied"), bool):
        return "meta.selfrw.applied 가 없음"
    if not sr["applied"] and dumps(bm[-1]) != dumps(sm[-1]):
        return "적용 안 된 기록(selfrw.applied = false)의 응답이 base 와 다름"
    return None


def merged(ctx: Ctx) -> Iterator[tuple[str, dict[str, Any], str | None, dict[str, Any] | None]]:
    """base 와 swap 을 id 순으로 맞물려 읽음(둘 다 id 순 — record.order_by_id). swap 에만 있는 id·순서 어긋남은 ValueError."""
    sw = iter_recs(ctx.one("swap").dir) if ctx.of("swap") else iter(())
    nxt = next(sw, None)
    prev_b = prev_s = None
    for bl, br in iter_recs(ctx.one("base").dir):
        bid = br["id"]
        if prev_b is not None and not prev_b < bid:
            raise ValueError(f"base 기록이 id 순이 아님({prev_b} ≥ {bid})")
        prev_b = bid
        while nxt is not None and nxt[1].get("id") < bid:
            raise ValueError(
                f"swap 에만 있는 id {nxt[1].get('id')!r} — 생산자 처분 밖(selfrw.ids_preserved)"
            )
        if nxt is not None and nxt[1].get("id") == bid:
            sl, sr = nxt
            if prev_s is not None and not prev_s < bid:
                raise ValueError(f"swap 기록이 id 순이 아님({prev_s} ≥ {bid})")
            prev_s = bid
            nxt = next(sw, None)
            yield bl, br, sl, sr
        else:
            yield bl, br, None, None
    if nxt is not None:
        raise ValueError(
            f"swap 에만 있는 id {nxt[1].get('id')!r} — 생산자 처분 밖(selfrw.ids_preserved)"
        )


def _corpora_dirs(out: Path, ctx: Ctx) -> dict[str, Path]:
    """§35 원천 지식 예외 재료 — base 를 거슬러 바탕 혼합의 학습 입력(재작성 입력은 부모 records) · 되새김 입력의 부모 records 의 text 계열 parent."""
    prods: list[Mapping[str, Any]] = []
    od, om, _cmd = origin_of(out, ctx.one("base").dir, ctx.one("base").manifest)
    if od is not None:
        for pp in om.get("parents") or []:
            if pp.get("role") not in ("human", "generated"):
                continue
            d = A.find_dir(out, str(pp.get("content_id")))
            if d is None:
                continue
            m = M.read_manifest(d) or {}
            if (
                SM.is_rewritten(m)
                and (rc := parent_cid(m, "records"))
                and (rd := A.find_dir(out, rc))
            ):
                m = M.read_manifest(rd) or {}
            prods.append(m)
    for x in ctx.of("replay"):
        if (rc := parent_cid(x.manifest, "records")) and (rd := A.find_dir(out, rc)):
            prods.append(M.read_manifest(rd) or {})
    seen: dict[str, Path] = {}
    for m in prods:
        for pp in m.get("parents") or []:
            cid = str(pp.get("content_id"))
            if cid in seen:
                continue
            d = A.find_dir(out, cid)
            if d is not None and (M.read_manifest(d) or {}).get("type") in SM.TEXT_PARENTS:
                seen[cid] = d
    return seen


def corpora(out: Path, ctx: Ctx) -> Iterator[tuple[str, Iterator[str]]]:
    from .shards import iter_shards  # noqa: PLC0415

    for cid, d in sorted(_corpora_dirs(out, ctx).items()):
        yield cid, (str(r.get("text") or "") for r in iter_shards(d / "documents"))


def _bound_hit(rec: Mapping[str, Any], ctx: Ctx) -> str | None:
    """경계 검사(split.* · bm-1) — registry | blocklist | None."""
    sm = ctx.sm
    if SM.unit_hit(rec, sm.allu) is not None:
        return "registry"
    if SM.block_source(rec, sm.block, sm.block_ids) is not None or SM.BM.material(rec)[0] is None:
        return "blocklist"
    return None


def plan_overlay(ctx: Ctx, out: Path, f: list[checks.Finding]) -> OvPlan | None:
    """계획 — 덧씌움·되돌림·되새김 고르기. 시작 전 검사와 사후 검사가 같은 함수를 씀(사후는 입력에서 다시 세워 산출과 대조)."""
    p: OverlayParams = ctx.params
    pl = OvPlan(replay_share=p.replay_share, weights=dict(p.replay_weights))
    dec = OV.Decision()
    have_swap = bool(ctx.of("swap"))
    try:
        for _bl, br, _sl, sr in merged(ctx):
            pl.n_base += 1
            bid = br["id"]
            pl.base_ids.add(bid)
            if (why := SM.record_problems(br)) is not None:
                f.append(_f("inputs.boundary_recheck", "input_invalid", f"base {bid}: {why}"))
                return None
            pl.base_ekeys.add(str(br["meta"]["exposure_key"]))
            if ctx.allow is not None and bid not in ctx.allow["base"]:
                pl.dropped_by_allow.append(
                    bid
                )  # 판 15 §54.3 ⓐ — 허용 밖 base 줄은 덧씌움 여부와 무관하게 뺌
                continue
            out_rec = br
            if not have_swap:
                pl.kept[bid] = "base"
            elif sr is None:
                pl.dropped_by_swap.append(bid)
                continue
            elif (why := SM.record_problems(sr)) is not None or (
                why := swap_mismatch(br, sr)
            ) is not None:
                f.append(
                    _f(
                        "inputs.swap_matches_base",
                        "input_invalid",
                        f"swap 기록 {bid}: {why} — 덧씌움은 같은 기록·같은 사용자 턴에 응답만 바꾼 것이어야 합니다(mix.md §42.3 ②)",
                    )
                )
                return None
            else:
                pl.kept[bid] = "swap"
                out_rec = sr
            if sr is not None and sr["meta"]["selfrw"]["applied"]:
                pl.swap_applied_in += 1
                pl.orig_chars[bid] = orig_chars(br)
                if (q := sq_reason(sr, p, orig=pl.orig_chars[bid])) is not None:
                    pl.restored[bid] = q
                    out_rec = br
                elif _bench_on(ctx):
                    dec.note(("swap", bid), ctx.sm.ov.hits(OV.train_text_tokens(sr)))
            if (b := _bound_hit(out_rec, ctx)) is not None:
                f.append(
                    _f(
                        "inputs.boundary_recheck",
                        "input_invalid",
                        f"덧씌운 기록 {bid} 이 경계 검사({b})에 걸림 — base 와 같은 보존·차단 판을 주었는지 확인합니다(sft_main 과 같은 판)",
                    )
                )
                return None
    except (OSError, ValueError, KeyError, TypeError, zstandard.ZstdError) as e:
        f.append(
            _f("inputs.swap_matches_base", "input_invalid", f"base·swap 을 맞물려 읽지 못함 — {e}")
        )
        return None
    # 되새김 후보(입력마다 한 원천)
    cand_rows: dict[
        str, list[tuple[str, str, str, dict[str, Any], str]]
    ] = {}  # 원천 → [(순서, id, 입력 키, 줄)]
    for x in ctx.of("replay"):
        srcs: set[str] = set()
        n = 0
        try:
            for line, rec in iter_recs(x.dir):
                n += 1
                if (why := SM.record_problems(rec)) is not None:
                    f.append(
                        _f(
                            "inputs.boundary_recheck",
                            "input_invalid",
                            f"{x.key} {rec.get('id')}: {why}",
                        )
                    )
                    return None
                srcs.add(str(rec["meta"]["source"]))
                src = str(rec["meta"]["source"])
                rid = rec["id"]
                ex = pl.excluded.setdefault(src, Counter())
                if (b := _bound_hit(rec, ctx)) is not None:
                    ex[b] += 1
                    continue
                if ctx.allow is not None and rid not in ctx.allow["replay"]:
                    ex["blocklist"] += (
                        1  # 판 15 §54.3 ⓑ — 허용 밖 되새김 후보는 몫 채우기 전에 뺌(excluded.blocklist)
                    )
                    pl.replay_dropped_by_allow += 1
                    continue
                if str(rec["meta"]["exposure_key"]) in pl.base_ekeys or rid in pl.base_ids:
                    ex["exposure_dup"] += 1
                    continue
                if (q := sq_reason(rec, p)) is not None:
                    ex[q] += 1
                    continue
                if _bench_on(ctx):
                    dec.note(
                        ("replay", f"{x.key}\x1f{rid}"), ctx.sm.ov.hits(OV.train_text_tokens(rec))
                    )
                cand_rows.setdefault(src, []).append(
                    (replay_order(p.seed, rid), rid, x.key, rec, line)
                )
        except (OSError, ValueError, zstandard.ZstdError) as e:
            f.append(
                _f("inputs.boundary_recheck", "input_invalid", f"{x.key} 기록을 읽지 못함 — {e}")
            )
            return None
        pl.in_count[x.key] = n
        if len(srcs) != 1:
            f.append(
                _f(
                    "inputs.replay_sources_known",
                    "input_invalid",
                    f"{x.key}({x.name}) 의 원천(meta.source)이 {sorted(srcs)} — 되새김 입력은 원천 하나씩(respgen selfgen 의 원천마다 run 하나)",
                )
            )
            return None
        pl.source_of[x.key] = next(iter(srcs))
    # 13 어절 겹침(§35 그대로 — 원천 지식 예외 포함). 걸린 덧씌움은 되돌리고 걸린 되새김은 후보에서 뺌
    if _bench_on(ctx):
        pl.ov_applied = True
        src_ex, _cst = OVB.source_exempt(ctx.sm.ov, dec, corpora(out, ctx))
        drop, _n = dec.decide(OVB.TRAIN_COMMON_MIN, src_ex)
        for side, k in drop:
            if side == "swap":
                pl.restored[k] = "bench_overlap"
        hit_replay = {k for side, k in drop if side == "replay"}
    else:
        hit_replay = set()
    # 되새김 사이 같은 열쇠(원천 이름 순 · 순서 열쇠 순 — 앞 것이 남음)
    taken_keys: set[str] = set()
    taken_ids: set[str] = set()
    ordered: dict[str, list[tuple[str, str, str, str]]] = {}
    for src in sorted(cand_rows):
        ex = pl.excluded[src]
        for order, rid, key, rec, line in sorted(cand_rows[src], key=lambda t: (t[0], t[1])):
            if f"{key}\x1f{rid}" in hit_replay:
                ex["bench_overlap"] += 1
                continue
            ek = str(rec["meta"]["exposure_key"])
            if ek in taken_keys or rid in taken_ids:
                ex["exposure_dup"] += 1
                continue
            taken_keys.add(ek)
            taken_ids.add(rid)
            ordered.setdefault(src, []).append((order, rid, key, line))
    for src in pl.excluded:
        pl.candidates[src] = len(ordered.get(src, []))
    n2 = n_prime(pl)
    pl.r = replay_count(p.replay_share, n2)
    if pl.r > 0:
        pl.quota = quotas(pl.r, p.replay_weights)
        for src, q in pl.quota.items():
            have = pl.candidates.get(src, 0)
            if have < q:
                f.append(
                    _f(
                        "inputs.shares_feasible",
                        "replay_insufficient",
                        f"되새김 원천 {src} 의 쓸 수 있는 기록이 {have} 건으로 필요한 {q} 건보다 적습니다 — "
                        f"config sft.selfrw.replay_take.{src} 을 늘려 그 원천의 자기 생성 단계를 다시 돌립니다",
                    )
                )
                continue
            for _o, rid, key, line in ordered.get(src, [])[:q]:
                pl.chosen[rid] = (key, line)
    return pl


def n_prime(pl: OvPlan) -> int:
    """N′ = 산출에 남는 base 쪽 기록 수(swap 에 없어 뺀 것·허용 밖 — §54.3 — 을 뺌)."""
    return pl.n_base - len(pl.dropped_by_swap) - len(pl.dropped_by_allow)


def replay_out(line: str, key: str) -> dict[str, Any]:
    o = json.loads(line)
    o["meta"]["mix"] = {
        "bucket": "general",
        "replay": True,
        "police": False,
        "reading": False,
        "generated": False,
        "repeat": 0,
        "input": key,
    }
    return o


def overlay_lines(ctx: Ctx) -> Iterator[tuple[str, str, str]]:
    """산출 줄 흐름(id 순) — (id, 줄, 출처 swap|base|replay). base′ 와 고른 되새김을 id 순으로 맞물림."""
    pl: OvPlan = ctx.plan
    rep = sorted(pl.chosen.items())
    ri = 0

    def base_side() -> Iterator[tuple[str, str, str]]:
        for bl, br, sl, _sr in merged(ctx):
            bid = br["id"]
            how = pl.kept.get(bid)
            if how is None:
                continue
            if how == "swap" and bid not in pl.restored:
                assert sl is not None
                yield bid, sl, "swap"
            else:
                yield bid, bl, "base"

    for item in base_side():
        while ri < len(rep) and rep[ri][0] < item[0]:
            rid, (key, line) = rep[ri]
            yield rid, dumps(replay_out(line, key)), "replay"
            ri += 1
        yield item
    while ri < len(rep):
        rid, (key, line) = rep[ri]
        yield rid, dumps(replay_out(line, key)), "replay"
        ri += 1


def _tok_counts(ctx: Ctx) -> Callable[[list[str]], list[int]]:
    def count(texts: list[str]) -> list[int]:
        if not texts:
            return []
        return [len(e.ids) for e in ctx.tok.encode_batch(texts, add_special_tokens=False)]

    return count


def _p5090(vals: list[int]) -> dict[str, int | None]:
    v = sorted(vals)
    return {"p50": percentile(v, 0.5), "p90": percentile(v, 0.9)}


def overlay_measures(ctx: Ctx, rows: list[tuple[str, dict[str, Any], str]]) -> dict[str, Any]:
    """measure 값(시간 칸 밖) — 산출 기록 [(id, 기록, 출처)] 에서. 실행과 사후 검사가 같은 함수로 셈."""
    p: OverlayParams = ctx.params
    pl: OvPlan = ctx.plan
    count = _tok_counts(ctx)
    base_sh = A.read_measures(ctx.one("base").dir).get("mix.shares") or {}
    base_rows = [o for _i, o, how in rows if how != "replay"]
    n2 = len(base_rows)
    shares = inherited_shares(base_sh, [share_row(o) for o in base_rows], ctx)
    tol = p.share_tolerance.share_abs
    den = n2 + pl.r
    real = pl.r / den if den else None
    slack = max(tol * den, 0.5) if den else 0.0
    shares["replay"] = {
        "kind": "target",
        "key": REPLAY_SHARE_KEY,
        "nominal": p.replay_share,
        "realized": real,
        "tolerance": tol,
        "ok": bool(den) and abs(pl.r - p.replay_share * den) <= slack + 1e-9,
    }
    # 응답 토큰(마지막 assistant 글)
    applied = [o for _i, o, how in rows if how == "swap" and o["meta"]["selfrw"]["applied"]]
    new_t = count([SM.response_text(o) for o in applied])
    swapped_ids = {o["id"] for o in applied}
    orig_t: list[int] = []
    if swapped_ids:
        orig = [
            SM.response_text(br) for _bl, br, _sl, _sr in merged(ctx) if br["id"] in swapped_ids
        ]
        orig_t = count(orig)
    rep = [o for _i, o, how in rows if how == "replay"]
    rep_t = count([SM.response_text(o) for o in rep])
    police = sum(1 for o in base_rows if (o["meta"].get("mix") or {}).get("police") is True)
    sw = A.read_measures(ctx.one("swap").dir) if ctx.of("swap") else {}
    kept_orig = ((sw.get("respgen.selfrw.counts") or {}) if isinstance(sw, Mapping) else {}).get(
        "kept_original"
    )
    rc = Counter(pl.restored.values())
    sq_on = {
        "foreign_script": p.drop_foreign_script,
        "span_not_in_rationale": p.drop_span_answer_not_in_rationale,
        "bench_overlap": pl.ov_applied,
    }
    by_source = {}
    srcs = sorted(set(pl.excluded) | set(pl.quota) | set(p.replay_weights if pl.r else {}))
    for s in srcs:
        ex = pl.excluded.get(s, Counter())
        by_source[s] = {
            "weight": p.replay_weights.get(s),
            "quota": pl.quota.get(s, 0),
            "candidates": pl.candidates.get(s, 0),
            "excluded": {k: (ex.get(k, 0) if sq_on.get(k, True) else None) for k in EXCLUDE},
        }
    ov = {
        "rule": OV_RULE,
        "n_base": pl.n_base,
        "swap": {
            "applied": len(applied),
            "kept_original": copy.deepcopy(kept_orig) if ctx.of("swap") else None,
            "dropped_by_swap": len(pl.dropped_by_swap),
            "restored": {k: (rc.get(k, 0) if sq_on[k] else None) for k in RESTORE},
        }
        if ctx.of("swap")
        else None,
        "replay": {"share": p.replay_share, "R": pl.r, "by_source": by_source},
        "police_share_total": police / den if den else None,
        "resp_tokens": {
            "swapped_new": _p5090(new_t),
            "swapped_original": _p5090(orig_t),
            "replay": _p5090(rep_t),
        },
    }
    if ctx.of("swap") and has_parent_role(ctx.one("swap").manifest, "student"):
        # 교사 모드 swap 만 — 학생 없는 갈래는 measure 바이트 그대로(칸 없음 = 교사 모드 아님)
        sm_ = ctx.one("swap").manifest
        t = sw.get("respgen.selfrw.teacher") if isinstance(sw, Mapping) else None
        t = t if isinstance(t, Mapping) else {}
        ov["teacher_model"] = {
            "mode": t.get("mode"),
            "name": t.get("name"),
            "content_id": parent_cid(sm_, "model"),
            "student_content_id": parent_cid(sm_, "student"),
            "student_name": t.get("student"),
        }
    self_gen = {"by_input": {}, "general_self_gen_share": None}
    for x in ctx.of("replay"):
        pm = A.read_measures(x.dir) or {}
        self_gen["by_input"][x.key] = {
            "source": pl.source_of.get(x.key),
            "model_content_id": parent_cid(x.manifest, "model"),
            "records_seen": pl.in_count.get(x.key),
            "producer_dropped": copy.deepcopy(
                ((pm.get("respgen.selfgen.counts") or {}).get("dropped"))
                if isinstance(pm.get("respgen.selfgen.counts"), Mapping)
                else None
            ),
        }
    gen_rows = [o for _i, o, _h2 in rows if (o["meta"].get("mix") or {}).get("bucket") == "general"]
    if ctx.of("replay"):
        self_gen["general_self_gen_share"] = (
            sum(1 for o in gen_rows if "selfgen" in o["meta"]) / len(gen_rows) if gen_rows else None
        )
    rsn_rows = [
        (RSN.origin_of(how, o, o["id"] in pl.restored), o) for _i, o, how in rows
    ]  # 판 15 §52 — 산출 순서
    nb = {}
    if (
        ctx.allow is not None and ctx.allow_doc is not None
    ):  # 판 15 §54.3 ⓓ — allow_ids 를 받은 run 만
        nb[NDB.MEASURE] = {
            "rule": NDB.RULE,
            "list_content_id": ctx.allow_doc.get("list_content_id"),
            "allow_content_id": ctx.allow_cid,
            # 근거 = (출처, id) 쌍을 산출(학습 입력) 순서대로 이은 해시 · 보조 = id 정렬 해시(순서 무관) — plan-reviewer 141636Z ①
            "final_pairs_ordered_sha256": NDB.pairs_ordered_sha256(
                ("replay" if how == "replay" else "base", str(i)) for i, _o, how in rows
            ),
            "final_ids_sha256": NDB.ids_sha256(str(i) for i, _o, _h2 in rows),
            "dropped": {"base": len(pl.dropped_by_allow), "replay": pl.replay_dropped_by_allow},
        }
    return {
        **nb,
        RATIONALE_MEASURE: RSN.measure(rsn_rows, count, p.rationale_min_share, _p5090),
        "mix.shares": shares,
        "mix.line": LINE[OVERLAY],
        "mix.overlay": ov,
        "mix.general_profile": GP.profile((o for _i, o, _h2 in rows), count),
        "mix.self_gen": self_gen,
    }


def precheck_overlay(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None
) -> tuple[list[checks.Finding], Ctx]:
    f: list[checks.Finding] = []
    out = Path(out)
    ctx = Ctx(command=OVERLAY)
    p = _validate(raw, OverlayParams, f)
    if p is None:
        return f, ctx
    ctx.params = p
    if (x := _load(out, "base", None, p.base, f)) is not None:
        ctx.inputs.append(x)
    if p.swap is not None and (x := _load(out, "swap", None, p.swap, f)) is not None:
        ctx.inputs.append(x)
    for i, ref in enumerate(p.replay):
        if (x := _load(out, "replay", i, ref, f)) is not None:
            ctx.inputs.append(x)
    for role in BOUND_ROLES:
        v = getattr(p, role)
        for i, ref in enumerate(v) if isinstance(v, list) else [(None, v)]:
            if (x := _load(out, role, i, ref, f)) is not None:
                ctx.inputs.append(x)
    if f:
        return f, ctx
    _base_findings(ctx, out, f)
    # inputs.types — swap·replay 의 생산자(타입은 _load 가 봄) · 되새김 0 인데 되새김 입력
    if ctx.of("swap"):
        s = ctx.one("swap")
        if _producer(s.manifest, s.dir) != SWAP_PRODUCER:
            f.append(
                _f(
                    "inputs.swap_requires",
                    "input_invalid",
                    f"swap({s.name}) 의 생산자가 {_producer(s.manifest, s.dir)} 입니다 — 요구 검사({', '.join(SWAP_REQUIRES)})를 "
                    f"사후 검사로 내는 생산자는 respgen selfrw 입니다(mix.md §42.3 ②)",
                )
            )
        if parent_cid(s.manifest, "mixed") != ctx.one("base").manifest["content_id"]:
            f.append(
                _f(
                    "inputs.swap_matches_base",
                    "input_invalid",
                    f"swap({s.name}) 의 부모 mixed {str(parent_cid(s.manifest, 'mixed'))[:26]} ≠ base {ctx.one('base').manifest['content_id'][:26]} — "
                    "같은 표본을 다시 쓴 산출을 줍니다(mix.md §42.3 ②)",
                )
            )
    for x in ctx.of("replay"):
        if _producer(x.manifest, x.dir) != REPLAY_PRODUCER:
            f.append(
                _f(
                    "inputs.types",
                    "input_invalid",
                    f"{x.key}({x.name}) 의 생산자가 {_producer(x.manifest, x.dir)} 입니다 — 되새김은 respgen selfgen 산출만 받습니다",
                )
            )
    if p.replay_share == 0 and ctx.of("replay"):
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                "되새김 몫(config sft.selfrw.replay_share)이 0 인데 되새김 입력이 있습니다 — 쓰지 않는 입력은 결과를 까닭 없이 낡게 하므로 "
                "recipe.yaml 의 이 단계에서 replay 를 뺍니다(「재작성만」 갈래)",
            )
        )
    # inputs.replay_sources_known — 비중 표(되새김이 있을 때)
    if p.replay_share > 0:
        tot = sum(p.replay_weights.values())
        if (
            not p.replay_weights
            or abs(tot - 1.0) > 1e-9
            or any(w < 0 for w in p.replay_weights.values())
        ):
            f.append(
                _f(
                    "inputs.replay_sources_known",
                    "param_invalid",
                    f"되새김 원천 비중(config sft.selfrw.replay_weights)의 합이 {tot} — 0 이상 비중의 합이 1 이어야 합니다",
                )
            )
    # inputs.rewriter_single — 한 혼합 = 응답을 학습할 모델 하나(swap 의 모델 = 되새김들의 생성 모델).
    # swap 이 교사 모드(부모 student)면 swap 쪽은 학생 판으로 대조 — 교사 판은 measure mix.overlay.teacher_model(구현 기록 §50)
    models: dict[str, str | None] = {}
    for x in ctx.of("swap"):
        cid_, via = swap_answer_model(x.manifest)
        models[f"{x.key}" + ("(학생)" if via == "student" else "")] = cid_
    for x in ctx.of("replay"):
        models[f"{x.key}"] = parent_cid(x.manifest, "model")
    if len(set(models.values())) > 1 or None in models.values():
        f.append(
            _f(
                "inputs.rewriter_single",
                "input_invalid",
                f"재작성·자기 생성 입력들의 모델이 하나가 아닙니다({ {k: (v or '없음')[:26] for k, v in sorted(models.items())} }) — "
                "한 혼합의 새 응답은 모델 하나가 씁니다(교사 응답 산출은 그 학생 모델로 대조 — mix.md §42.3 ⑨)",
            )
        )
    _common_findings(ctx, out, f)
    if p.allow_ids is not None:  # 판 15 §54.3 — 허용 기록 집합(제어 입력)
        _allow_findings(ctx, out, f)
    # 보존·차단·벤치 재료(sftmix 함수 그대로 — 같은 판정)
    sm = SM.Ctx()
    sm.inputs = [x for x in ctx.inputs if x.role in BOUND_ROLES]
    SM._registry_findings(sm, f)
    SM._blocklist_findings(sm, f)
    sm.allu = SM.unit_index([*sm.v0_units, *sm.v01_units])  # type: ignore[attr-defined]
    f += OVB.findings(sm)
    tctx = checks.Ctx(
        inputs=[
            checks.Input(x.role, x.index, x.ref, x.dir, x.manifest) for x in ctx.of("tokenizer")
        ]
    )
    checks._tokenizer_findings(tctx, f)
    ctx.tokenizer_line = tctx.tokenizer_line
    ctx.sm = sm
    if f:
        return f, ctx
    sm.ov, fo = OVB.build(sm)
    f += fo
    if f:
        return f, ctx
    # inputs.replay_sources_known — 입력의 원천 집합 = 비중 표의 키 집합(되새김이 있을 때)
    pl = plan_overlay(ctx, out, f)
    if pl is None or any(x.error != "replay_insufficient" for x in f):
        return f, ctx
    if p.replay_share > 0 and set(pl.source_of.values()) != set(p.replay_weights):
        f.insert(
            0,
            _f(
                "inputs.replay_sources_known",
                "param_invalid",
                f"되새김 입력의 원천 {sorted(pl.source_of.values())} ≠ 비중 표의 원천 {sorted(p.replay_weights)} — "
                "config sft.selfrw.replay_weights 의 원천마다 respgen selfgen 산출 하나를 replay 에 줍니다",
            ),
        )
        return f, ctx
    if len(set(pl.source_of.values())) != len(pl.source_of):
        f.append(
            _f(
                "inputs.replay_sources_known",
                "input_invalid",
                "한 원천의 되새김 입력이 둘 이상입니다",
            )
        )
    if f:
        return f, ctx
    ctx.plan = pl
    from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리(tokenizer.probes_match 가 있음을 확인)

    assert tctx.tok_dir is not None
    ctx.tok = Tokenizer.from_file(str(tctx.tok_dir / "tokenizer.json"))
    checks._output_findings(ctx, f, out, key_of)  # type: ignore[arg-type]
    return f, ctx


# ───────────────────────────── 공통 — 본문·열쇠·실행 ─────────────────────────────


def precheck(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None, command: str = PICK
) -> tuple[list[checks.Finding], Ctx]:
    if command == PICK:
        return precheck_pick(raw, out, key_of=key_of)
    return precheck_overlay(raw, out, key_of=key_of)


def parents_of(ctx: Ctx) -> list[dict[str, str]]:
    p = ctx.params
    out = [{"role": "base", "content_id": p.base.content_id}]
    if ctx.command == OVERLAY:
        if p.swap is not None:
            out.append({"role": "swap", "content_id": p.swap.content_id})
        out += [{"role": "replay", "content_id": r.content_id} for r in p.replay]
        for role in BOUND_ROLES:
            v = getattr(p, role)
            out += [
                {"role": role, "content_id": r.content_id}
                for r in (v if isinstance(v, list) else [v])
            ]
    return out


def _line_of(ctx: Ctx) -> str | None:
    return (
        ctx.tokenizer_line
        if ctx.command == OVERLAY
        else ctx.one("base").manifest.get("tokenizer_line")
    )


def body_and_key(ctx: Ctx) -> tuple[dict[str, Any], str]:
    from .cli import ROOT, SRC_DIR, engine_versions  # noqa: PLC0415 — cli 가 이 모듈을 부름(순환 방지)

    params = {
        k: v
        for k, v in ctx.params.model_dump(mode="json").items()
        if k not in OV_CACHE_IGNORE and not (k in OVERLAY_V15_PARAMS and v is None)
    }  # 판 15 §52.3: 주지 않은(None) 하한은 본문에서 빠짐 — 판 13 열쇠 그대로
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE[ctx.command],
        "command": ctx.command,
        "contract_version": contract_of(ctx.command, ctx.params),
        "params": params,
        "params_hash_excludes": list(OV_CACHE_IGNORE),
        "parents_in_run": {},
    }
    key = M.derivation_key(
        parents=parents_of(ctx),
        params_hash=M.params_hash(params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions=engine_versions(),
        contract_version=contract_of(ctx.command, ctx.params),
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=_line_of(ctx),
        chat_line=None,
        seed=None,
    )
    return body, key


def exposure_rows(ekeys: Iterable[str]) -> list[dict[str, Any]]:
    return SM.exposure_rows(ekeys)


def meaning(command: str) -> dict[str, Any]:
    names = PICK_MEASURES if command == PICK else OVERLAY_MEASURES
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in names},
    }


def stream(ctx: Ctx) -> Iterator[tuple[str, str, str]]:
    """산출 (id, 줄, 출처) 흐름."""
    if ctx.command == PICK:
        for s in pick_lines(ctx):
            yield json.loads(s)["id"], s, "base"
        return
    yield from overlay_lines(ctx)


def planned_ids(ctx: Ctx) -> list[str]:
    if ctx.command == PICK:
        return list(ctx.plan.order)
    pl: OvPlan = ctx.plan
    return sorted([*(i for i in pl.kept), *pl.chosen])


def run(bundle: Mapping[str, Any], out: Path, t0: float, command: str) -> dict[str, Any]:
    raw = dict(bundle.get("params") or {})
    role = ROLE[command]
    name = (bundle.get("outputs") or {}).get(role)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            f"params 꾸러미에 outputs.{role}(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(c: Ctx) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(c)
        return k, b

    key_of.name = name  # type: ignore[attr-defined]
    findings, ctx = precheck(raw, out, key_of=key_of, command=command)
    if findings:
        from .cli import _precheck_fail  # noqa: PLC0415

        raise _precheck_fail(findings)
    assert ctx.key is not None and ctx.body is not None
    from .cli import BREAK_ENV, CRASH_EXIT, _crash_after, _peak_rss_mb, engine_versions, test_knobs  # noqa: PLC0415

    knobs = test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, ctx.key, ctx.hit)
        return {role: ctx.hit.relative_to(out).as_posix(), "cached": {role: True}}
    part = P.Partial(out, ctx.key, command)
    crash_after = _crash_after(knobs)
    ids = planned_ids(ctx)
    plan_chunks = [
        ids[c * PER_SHARD : (c + 1) * PER_SHARD] for c in range(-(-len(ids) // PER_SHARD))
    ] or [[]]
    sigs = [
        "sha256:" + _h(ctx.key + "\n" + f"records.c{c:06d}" + "\n" + "\n".join(cids))
        for c, cids in enumerate(plan_chunks)
    ]
    todo = {c for c in range(len(plan_chunks)) if part.done(f"records.c{c:06d}", sigs[c]) is None}
    st = stream(ctx) if todo else iter(())
    files: list[str] = []
    written = 0
    for c, cids in enumerate(plan_chunks):
        rname, fname = f"records.c{c:06d}", f"shard_{c:06d}.jsonl.zst"
        chunk = list(itertools.islice(st, len(cids))) if todo else []
        if c in todo:
            if [i for i, _s, _h2 in chunk] != cids:
                raise Fail(
                    "postcheck_failed",
                    f"샤드 {c}: 입력을 다시 읽은 기록 id 가 계획과 다름(입력이 실행 중에 바뀜?)",
                )
            part.claim(rname, sigs[c])
            tmp = part.dir / (fname + ".w")
            write_jsonl_lines_zst(tmp, [s for _i, s, _h2 in chunk])
            part.write_file(fname, tmp.read_bytes())
            tmp.unlink()
            part.complete(rname, sigs[c], {"records": len(chunk)}, [fname])
            written += 1
            if crash_after and written >= crash_after:
                print(f"{TOOL}: 시험용 중단({BREAK_ENV}={knobs})", file=sys.stderr, flush=True)
                import os  # noqa: PLC0415

                os._exit(CRASH_EXIT)
        files.append(fname)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / "records").mkdir()
    for fname in files:
        with open(part.dir / fname, "rb") as src, open(w.path / "records" / fname, "wb") as dst:
            shutil.copyfileobj(src, dst)
    rows = [(o["id"], o, how) for o, how in _out_rows(w.path, ctx)]
    write_jsonl_zst(
        w.path / "exposure.jsonl.zst",
        exposure_rows(str(o["meta"]["exposure_key"]) for _i, o, _h2 in rows),
    )
    M.write_resolved_config(w.path, body=ctx.body)
    meas = (
        pick_measures(ctx, [o for _i, o, _h2 in rows])
        if command == PICK
        else overlay_measures(ctx, rows)
    )
    meas.update({"mix.wall_seconds": None, "mix.peak_rss_mb": None, "mix.test_knobs": knobs})
    probs = postcheck(w.path, out=out, measures=meas, params_raw=ctx.body["params"])
    if probs and all(n == RATIONALE_CHECK for n, _m in probs):
        # 판 15 §52.1 ⑥ — 풀이 몫 하한 미달은 계약 결함이 아니라 사람 기준 미달: 오류 share_unmet(산출을 내지 않음)
        raise Fail(
            "share_unmet",
            probs[0][1],
            [
                {
                    "item": n,
                    "error": "share_unmet",
                    "message": m,
                    "recovery": recovery("share_unmet"),
                }
                for n, m in probs
            ],
        )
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
    meas["mix.wall_seconds"], meas["mix.peak_rss_mb"] = (
        round(time.monotonic() - t0, 3),
        _peak_rss_mb(),
    )
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(meaning(command), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(ctx.params, k) for k in OV_CACHE_IGNORE},
    )
    carriers = [*ctx.of("base"), *ctx.of("swap"), *ctx.of("replay")]
    final = w.commit(
        {
            "contract_version": contract_of(command, ctx.params),
            "resumed_from": P.resumed_from(part),
            "derivation_key": ctx.key,
            "name": name,
            "type": OUT_TYPE,
            "provenance_class": "derived",
            "parents": parents_of(ctx),
            "producer": {
                "tool": TOOL,
                "tool_version": TOOL_VERSION,
                "engine": "builtin",
                "engine_versions": engine_versions(),
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash(ctx.body["params"]),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": _line_of(ctx),
            "chat_line": None,
            "rights": A.rights_min([x.manifest.get("rights") or {} for x in carriers]),
            "measures": M.MEASURES_NAME,
        }
    )
    if post := postcheck(final, out=out):
        print(f"{TOOL}: 경고 — commit 뒤 재검사 실패 {post[:3]}", file=sys.stderr)
    if knobs is None:
        K.record(out, ctx.key, final)
    if not P.cleanup(out, ctx.key):
        print(f"{TOOL}: 경고 — 부분 산출물(_partial)을 지우지 못함(산출물은 완성)", file=sys.stderr)
    return {role: final.relative_to(out).as_posix(), "cached": {role: False}}


def _out_rows(d: Path, ctx: Ctx) -> Iterator[tuple[dict[str, Any], str]]:
    """산출 기록과 출처 — 출처는 계획에서(pick 은 모두 base · overlay 는 되새김 = 고른 id, 덧씌움 = kept swap 이고 되돌리지 않은 것)."""
    pl = ctx.plan
    for _s, o in iter_recs(d):
        if ctx.command == PICK:
            yield o, "base"
            continue
        rid = o["id"]
        if rid in pl.chosen and pl.kept.get(rid) is None:
            yield o, "replay"
        elif pl.kept.get(rid) == "swap" and rid not in pl.restored:
            yield o, "swap"
        else:
            yield o, "base"


# ───────────────────────────── 사후 검사(입력에서 계획을 다시 세워 산출과 대조) ─────────────────────────────


def _header_problems(
    d: Path,
    command: str,
    meas: Mapping[str, Any],
    mf: Mapping[str, Any] | None,
    raw: Mapping[str, Any] | None = None,
) -> list[tuple[str, str]]:
    probs: list[tuple[str, str]] = []
    want = PICK_MEASURES if command == PICK else OVERLAY_MEASURES
    if command == OVERLAY and (raw or {}).get("allow_ids") is not None:
        want = want | {NDB.MEASURE}  # 판 15 §54.3 ⓓ
    if set(meas) != want:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ {command} 가 내는 이름: 빠짐 {sorted(want - set(meas))}, 남음 {sorted(set(meas) - want)}",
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
    for msg in shard_layout(d, "records", extra_ok=("resolved_config.yaml", "exposure.jsonl.zst")):
        probs.append(("layout.records_shards", msg))
    if not (d / "exposure.jsonl.zst").is_file():
        probs.append(("layout.records_shards", "exposure.jsonl.zst 가 없음"))
    return probs


def _record_checks(
    o: Mapping[str, Any], prev: str | None, seen: set[str], replay: bool
) -> list[tuple[str, str]]:
    probs: list[tuple[str, str]] = []
    why = SM.record_problems(o)
    if why is not None:
        return [(why, str(o.get("id"))[:80])]
    if o["id"] in seen:
        probs.append(("record.id_unique", o["id"]))
    if prev is not None and not prev < o["id"]:
        probs.append(("record.order_by_id", f"{prev} ≥ {o['id']}"))
    if not nfc_ok(o) or not all(
        unicodedata.is_normalized("NFC", m["content"]) for m in o["messages"]
    ):
        probs.append(("text.nfc", o["id"]))
    mx = (o.get("meta") or {}).get("mix")
    if replay:
        if not isinstance(mx, Mapping) or mx.get("replay") is not True:
            probs.append(
                ("mixrec.fields", f"{o['id']}: 되새김 기록의 meta.mix.replay 가 참이 아님")
            )
        elif (
            mp := SM._mixrec_problem(
                {"meta": {"mix": {k: v for k, v in mx.items() if k != "replay"}}}
            )
        ) is not None:
            probs.append(("mixrec.fields", f"{o['id']}: {mp}"))
    elif (mp := SM._mixrec_problem(o)) is not None:
        probs.append(("mixrec.fields", f"{o['id']}: {mp}"))
    return probs


def _inherited_problems(out: Path, ctx: Ctx) -> list[tuple[str, str]]:
    """split.*·record.lineage·gen.no_held_out 의 물려받음 근거 — base 가 그 검사를 사후 검사로 낸 mix 산출인가(표본은 부분집합·줄 바이트 같음)."""
    b = ctx.one("base")
    tool, cmd = _producer(b.manifest, b.dir)
    if tool == TOOL and cmd in (*SFT_FAMILY, PICK):
        return []
    return [
        (n, f"base 생산자 {tool} {cmd} 는 {n} 를 사후 검사로 내지 않음") for n in SFT_REQUIRES[:6]
    ]


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
) -> list[tuple[str, str]]:
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    probs: list[tuple[str, str]] = [
        ("artifact.resolved_config", x) for x in M.check_resolved_body(body)
    ]
    command = body.get("command")
    if body.get("tool") != TOOL or command not in COMMANDS or body.get("role") != ROLE.get(command):
        return [
            *probs,
            (
                "artifact.resolved_config",
                f"본문 tool·role·command = {body.get('tool')}·{body.get('role')}·{command}",
            ),
        ]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    probs += _header_problems(d, command, meas, mf, raw)
    f0, ctx = precheck(raw, out, command=command)
    if f0 or ctx.plan is None:
        return [
            *probs,
            (
                "mix.pick_recount" if command == PICK else "mix.overlay_recount",
                f"입력에서 계획을 다시 세우지 못함: {[x.message for x in f0][:3]}",
            ),
        ]
    recount = "mix.pick_recount" if command == PICK else "mix.overlay_recount"
    # ① 산출 줄 = 계획의 줄(바이트) · 기록 검사
    want = stream(ctx)
    prev = None
    seen: set[str] = set()
    got_rows: list[tuple[str, dict[str, Any], str]] = []
    pl = ctx.plan
    n_out = 0
    try:
        for line, o in iter_recs(d):
            n_out += 1
            exp = next(want, None)
            rid = o.get("id")
            how = "base"
            if command == OVERLAY and isinstance(rid, str):
                how = (
                    "replay"
                    if (rid in pl.chosen and pl.kept.get(rid) is None)
                    else (
                        "swap" if pl.kept.get(rid) == "swap" and rid not in pl.restored else "base"
                    )
                )
            probs += _record_checks(o, prev, seen, how == "replay")
            if isinstance(rid, str):
                seen.add(rid)
                prev = rid
            if exp is None or exp[0] != rid or exp[1] != line:
                what = {
                    "swap": "덧씌운 줄 ≠ swap 줄 바이트",
                    "base": "줄 ≠ base 줄 바이트(고른·되돌린·그대로 둔 기록)",
                    "replay": "되새김 줄 ≠ 입력 줄 + meta.mix",
                }
                probs.append(
                    (
                        recount,
                        f"{rid}: {what.get(how, '')} 또는 id 가 계획과 다름(계획 {exp[0] if exp else '끝'})",
                    )
                )
            got_rows.append((str(rid), o, how))
        if next(want, None) is not None:
            probs.append((recount, f"산출 기록 {n_out} 건 < 계획"))
    except (OSError, ValueError, zstandard.ZstdError) as e:
        return [*probs, ("jsonl.parse_utf8", str(e))]
    if any(n in ("record.required_fields", "messages.roles", "mixrec.fields") for n, _m in probs):
        return probs
    # ② 노출 장부
    from .shards import read_jsonl_zst  # noqa: PLC0415

    try:
        expo = list(read_jsonl_zst(d / "exposure.jsonl.zst"))
    except (OSError, ValueError, zstandard.ZstdError) as e:
        expo = None
        probs.append(
            (
                "mix.exposure_closure" if command == OVERLAY else recount,
                f"노출 장부를 읽지 못함 — {e}",
            )
        )
    if expo is not None and expo != exposure_rows(
        str(o["meta"]["exposure_key"]) for _i, o, _h2 in got_rows
    ):
        probs.append(
            (
                "mix.exposure_closure" if command == OVERLAY else recount,
                "노출 장부 ≠ 산출 기록의 노출 열쇠 셈",
            )
        )
    # ③ measure 다시 셈(시간 칸 밖)
    again = (
        pick_measures(ctx, [o for _i, o, _h2 in got_rows])
        if command == PICK
        else overlay_measures(ctx, got_rows)
    )
    for k, v in again.items():
        if k == "mix.shares":
            continue
        if meas.get(k) != v:
            probs.append((recount, f"measure {k} 가 산출에서 다시 센 값과 다름"))
    sh = meas.get("mix.shares")
    base_sh = A.read_measures(ctx.one("base").dir).get("mix.shares") or {}
    if not isinstance(sh, Mapping) or sh != again["mix.shares"]:
        probs.append(
            (
                "mix.shares_recount",
                "mix.shares 가 base 의 행 + inherited·realized_sample(산출로 다시 셈) 과 다름",
            )
        )
    elif any(sh[k].get("ok") != (base_sh.get(k) or {}).get("ok") for k in sh if k != "replay"):
        probs.append(("mix.shares_recount", "물려받은 몫 행의 ok 가 base 와 다름"))
    elif not all(isinstance(v, Mapping) and v.get("ok") is True for v in sh.values()):
        probs.append(
            (
                "mix.shares_recount",
                f"ok 가 아닌 몫 행 {[k for k, v in sh.items() if not (isinstance(v, Mapping) and v.get('ok') is True)]}",
            )
        )
    if command == PICK:
        probs += _inherited_problems(out, ctx)
        return probs
    # ④ overlay — 경계·계보·겹침·거름 잔여(산출 기록 단위로 다시)
    p: OverlayParams = ctx.params
    # 판 15 §52.1 ⑥ — 풀이 몫 하한(값이 있을 때만 판정 · measure 는 ③ 에서 산출로 다시 셈과 대조함)
    rs = again[RATIONALE_MEASURE]
    if p.rationale_min_share is not None and (msg := RSN.unmet_message(rs)) is not None:
        probs.append((RATIONALE_CHECK, msg))
    # 판 15 §54.3 mix.near_block_residual — 산출 id ⊆ 허용 집합(base 쪽 = base 허용 · 되새김 = replay 허용)
    if ctx.allow is not None:
        out_of = [
            rid
            for rid, _o, how in got_rows
            if rid not in ctx.allow["replay" if how == "replay" else "base"]
        ]
        if out_of:
            probs.append(
                (
                    NDB.RESIDUAL_CHECK,
                    f"허용 집합 밖 산출 기록 {len(out_of)} — 예 {sorted(out_of)[:3]}(산출 id ⊆ 허용 집합이어야 함)",
                )
            )
    od, _om, _c = origin_of(out, ctx.one("base").dir, ctx.one("base").manifest)
    if od is None:
        probs.append(
            ("record.lineage", "base 의 바탕 혼합을 거슬러 찾지 못함(덧씌운 기록의 계보 근거 없음)")
        )
    lin: dict[str, Any] = {}
    for x in ctx.of("replay"):
        rc = parent_cid(x.manifest, "records")
        rd = A.find_dir(out, rc) if rc else None
        lin[x.key] = SM.lineage_index(out, M.read_manifest(rd) or {})[0] if rd is not None else None
    dec = OV.Decision()
    for rid, o, how in got_rows:
        meta = o["meta"]
        if SM.unit_hit(o, ctx.sm.allu) is not None:
            name = (
                "split.no_registered_records"
                if (meta.get("qa_ref") or {}).get("qa_id") in ctx.sm.allu["record"]
                else (
                    "split.no_registered_docs"
                    if meta.get("source_doc_id") in ctx.sm.allu["doc"]
                    else "split.no_registered_units"
                )
            )
            probs.append((name, f"{rid}: 보존 단위(v0·v0.1)에 걸림"))
            if "gen" in meta:
                probs.append(("gen.no_held_out", f"{rid}: 생성 기록이 보존 단위에 걸림"))
        if SM.block_source(o, ctx.sm.block, ctx.sm.block_ids) is not None:
            probs.append(("split.no_blocklist_hit", f"{rid}: 차단목록 적중"))
        elif SM.BM.material(o)[0] is None:
            probs.append(("split.no_blocklist_hit", f"{rid}: 차단 대조 재료 없음(bm-1)"))
        if how == "replay":
            key = str(meta["mix"]["input"])
            cx = meta.get("context")
            doc = cx.get("doc_id") if isinstance(cx, Mapping) else None
            if doc is not None and ((li := lin.get(key)) is None or li.get(doc, "∅") is not None):
                probs.append(
                    (
                        "record.lineage",
                        f"{rid}: 지문 문서 {doc} 가 생산자의 text 계열 parent 에 없거나 제외 라벨",
                    )
                )
        # 거름 잔여 — 대상은 계획과 같게: 덧씌워 적용된 새 응답(원 응답 글자를 허용 — ov-2)과 되새김 기록. 적용 안 된 덧씌움은 응답이 base 와 같음(swap_mismatch)
        if how == "replay" or (how == "swap" and rid in pl.orig_chars):
            if (q := sq_reason(o, p, orig=pl.orig_chars.get(rid, ""))) is not None:
                probs.append(
                    (
                        "mix.sft_filters_residual",
                        f"{rid}: 새 응답이 sq-1 의 {q} 에 걸리는데 산출에 남음",
                    )
                )
            if ctx.sm.ov is not None:
                dec.note(rid, ctx.sm.ov.hits(OV.train_text_tokens(o)))
    if ctx.sm.ov is not None and dec.hits:
        src_ex, _c2 = OVB.source_exempt(ctx.sm.ov, dec, corpora(out, ctx))
        left, _n = dec.decide(OVB.TRAIN_COMMON_MIN, src_ex)
        for rid in sorted(left)[:20]:
            probs.append(
                (
                    "mix.bench_overlap_residual",
                    f"{rid}: 새 응답이 평가 벤치와 13 어절 겹침(규칙 {OV.RULE})",
                )
            )
    # 원천 몫 q_s 다시 셈
    by = Counter(str(o["meta"].get("source")) for _i, o, how in got_rows if how == "replay")
    if dict(sorted(by.items())) != {s: q for s, q in pl.quota.items() if q}:
        probs.append(
            (recount, f"되새김 원천별 건수 {dict(sorted(by.items()))} ≠ 원천 몫 {pl.quota}")
        )
    if pl.r != replay_count(p.replay_share, n_prime(pl)):
        probs.append((recount, "되새김 수 R 다시 셈이 다름"))
    return probs
