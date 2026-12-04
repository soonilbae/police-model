# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 별칭(A·K·M·NF·NDB·OV·RSN·SM·AL)·명령 줄 도구(사람용 줄)
"""지시학습 교체 갈래 명령 셋 `swap-plan`·`swap-apply`·`swap-exposure`(판 16 — docs/tools/mix.md §55.2, 구현 회차 MX-qg).

대조군 = 이미 학습한 기준 혼합 그대로(다시 만들지 않음). 처리군 혼합만 교체 계획으로 새로 짓고, 학습 뒤 두 run 의 sft `trained-ids`(sft.md §42.32)를
계획의 id 표와 이어 층별 실제 노출량·비교 성립을 판정한다. 셋 다 CPU · GPU·가중치 없음 · 결정적(같은 입력 → 같은 바이트).

- **swap-plan**(규칙 `gswap-2`): 층 = (원천 갈래 `meta.source` × 꼴 묶음 {mcq4, ox, short} — 답 줄 기록만, `GSWAP_GROUPS_V1`) ·
  후보 = qgen SFT 응답 기록(사용자 턴에 `ndb-1` — 적중·대조 불가는 후보에서 뺌) · n_s = min(반올림(몫 × 층 기준 답 줄 수), 층 후보 수) ·
  빠질 기록 S = 층 기준 답 줄 기록의 sha256("gswap:<seed>:<id>") 순 앞 n_s · 들어갈 기록 = 같은 층 후보의 같은 순 앞 n_s 에서 출발해
  층 토큰 차가 허용 밖이면 남은 후보를 그 순서로 한 번 훑으며 |Δ| 를 가장 줄이는 자리와 바꿔 끼움(`gswap-fit-1` — n_s 고정) ·
  학습 전 판정 `pre_status`(boundary_mismatch → leak_list_mismatch → swap_none → tokens_mismatch → ok — 처음 걸린 값 · D2-1118) ·
  보존 경계 `boundary`(들어갈 기록의 계보 qanswer → 부모 qverify 본문의 registry·blocklist = 기준 혼합 본문의 같은 두 목록 — 새 입력 없이 계보로) ·
  학습 전 집계 `totals`(층 합계 — 기준 답 줄·후보·교체 가능 수 n_s) ·
  산출 `plan.json`·`pairs.jsonl.zst`·`map.jsonl.zst`(mix_swap_plan). 토큰 = 학생 토크나이저로 기록의 모든 턴 글을 센 합(`rnd-tok-1` — 틀 토큰 밖).
- **swap-apply**: 시작 전 `inputs.plan_link`(계획의 기준·후보·토크나이저 = 이 run 입력 · 기준 혼합 전체 줄 해시 같음) ·
  `inputs.control_link`(대조군 trained-ids 의 records_content_id = plan.base · 저장점 역할 = 판정 저장점 final) ·
  `inputs.plan_pre_status`(≠ ok 면 오류 swap_not_comparable — 산출 없음). 기준 혼합 줄을 같은 순서로 옮기되 S 자리만 짝의 qgen 기록
  (+ meta.mix — 빠진 기록의 칸에서 generated 참·input = gen_swap[i])으로 바꿔 씀. measure mix.gen_swap · mix.overlay.rationale(rsn-share-1).
- **swap-exposure**(규칙 `gswap-exp-2`, 읽기 전용): 입력 잇기 `inputs.exposure_link`(ⓐ~ⓓ) · 공통 집합 C(shared·replay)의 양방향 차 ·
  compare-ids 전체 값 맞춰 보기 · 층별 tokens×trained_times·loss_tokens×trained_times · 노출 0 처분 · 걸음 · status.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import CONTRACT_VERSION as PKG_CONTRACT_VERSION
from . import TOOL, TOOL_VERSION, checks
from . import _rsn_answer_line as AL
from . import artifacts as A
from . import ndb as NDB
from . import ndbflow as NF
from . import rsnshare as RSN
from . import sftmix as SM
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .ovmix import iter_lines
from .params import SwapApplyParams, SwapExposureParams, SwapPlanParams
from .sftbalance import percentile
from .shards import dumps, read_jsonl_zst, shard_paths, write_jsonl_lines_zst, write_jsonl_zst
from .typechecks import nfc_ok, registry_problems, type_is_a

PLAN = "swap-plan"
APPLY = "swap-apply"
EXPOSURE = "swap-exposure"
COMMANDS = (PLAN, APPLY, EXPOSURE)
ROLE = {PLAN: "plan", APPLY: "mixed", EXPOSURE: "exposure"}
#: swap-apply·swap-exposure 가 계획을 받는 입력 역할(〔D2-1122 ① (b)〕 §55.2 — 산출 역할 `plan` 과 갈라 tool.toml 선언 parents 에 실음)
PLAN_IN = "swap_plan"
OUT_TYPE = {PLAN: "mix_swap_plan", APPLY: "mixed_training_jsonl", EXPOSURE: "mix_swap_exposure"}
PARAMS_MODEL = {PLAN: SwapPlanParams, APPLY: SwapApplyParams, EXPOSURE: SwapExposureParams}
#: 판 16(mix.md §55) — 세 명령이 산출 본문·manifest·도구 키에 적는 계약 판
SWAP_CONTRACT_VERSION = PKG_CONTRACT_VERSION
PLAN_RULE = "gswap-2"
EXP_RULE = "gswap-exp-2"
#: 설계 범위 안의 결정(구현 회차 MX-qg — 장부 후보): 꼴 묶음 가름 · 토큰 셈 · 바꿔 끼움
GROUP_RULE = "gswap-group-1"
TOKENS_RULE = "rnd-tok-1"
FIT_RULE = "gswap-fit-1"
#: 꼴 묶음(계약 §55.2 ① {4지, O/X, 단답}) — 답 줄(answer-line-1)의 답 글로 가름(기준 기록·qgen 기록 같은 함수)
GSWAP_GROUPS_V1 = ("mcq4", "ox", "short")
_MCQ = re.compile(r"^(?:[A-Ea-e]|[①-⑤])[.)]?$")
_OX = frozenset({"O", "X", "o", "x", "○", "×"})
PRE_STATUS = ("boundary_mismatch", "leak_list_mismatch", "swap_none", "tokens_mismatch", "ok")  # 위에서부터 처음 걸린 값(§55.2 ⑤ · D2-1118)
#: 보존 경계(§55.2 ⑤ boundary_mismatch · D2-1118): 들어갈 qgen 기록의 계보(qgen_sft_jsonl = qanswer 산출 → 본문 params items = 부모 qverify 산출)에서
#: qverify 본문 params 의 registry·blocklist content_id 가 기준 혼합 본문 params 의 같은 두 목록과 같아야 함. 보존 목록(〔193042Z ③〕 §55.2 「구현이
#: 정한 것 수록」 — 옛 「v0·v0.1 가운데 하나와 같으면 통과」를 강화): 계보 목록(qverify·qanswer 본문 registry) 각각이 기준 혼합이 쓴 판
#: (registry v0 · registry_v01 v0.1) 가운데 하나이고, 기준 혼합이 쓴 **모든** 판을 계보가 덮어야 통과 — 덮음 = 같은 판이 계보에 있음, 또는 계보의
#: 어느 판이 그 판을 품음을 증명(registry.json inputs 에 그 판의 content_id · 단위 ⊇ — sft 의 inputs.registry_v01_contains 와 같은 근거 = 합집합 적용).
#: 기준 혼합이 v0·v0.1 을 썼는데 계보가 v0 하나뿐이면 v0.1 이 더한 단위를 뺐다는 근거가 없어 registry_mismatch.
BOUNDARY_KEYS = ("registry_mismatch", "blocklist_mismatch", "lineage_missing")
BASE_REGISTRY_KEYS = ("registry", "registry_v01")
BASE_BLOCKLIST_KEYS = ("blocklist",)
PLACES = ("shared", "s", "replay")
#: 판정 저장점 역할(§55.2 「판정 저장점」 — 기본 final: 두 갈래 모두 2바퀴 끝)
JUDGE_ROLE = "final"
EXP_STATUS = ("comparable", "not_comparable", "exposure_none")
GEN_SWAP_MEASURE = "mix.gen_swap"
CACHE_IGNORE = ("log_level",)
TYPES = {
    "base": "mixed_training_jsonl",
    "gen_swap": "qgen_sft_jsonl",
    "tokenizer": "tokenizer_line",
    PLAN_IN: "mix_swap_plan",
    "control_trained": "sft_trained_ids",
    "treatment_trained": "sft_trained_ids",
    "treatment": "mixed_training_jsonl",
}
ROLES = {
    PLAN: (("base", False), ("gen_swap", True), ("tokenizer", False)),
    APPLY: (
        ("base", False),
        (PLAN_IN, False),
        ("gen_swap", True),
        ("control_trained", False),
        ("tokenizer", False),
    ),
    EXPOSURE: (
        (PLAN_IN, False),
        ("control_trained", False),
        ("treatment_trained", False),
        ("treatment", False),
    ),
}
_COMMON = {"mix.wall_seconds", "mix.peak_rss_mb", "mix.test_knobs"}
MEASURES = {
    PLAN: frozenset({NDB.MEASURE, *_COMMON}),
    APPLY: frozenset({GEN_SWAP_MEASURE, "mix.overlay.rationale", *_COMMON}),
    EXPOSURE: frozenset(_COMMON),
}
PLAN_FILES = ("plan.json", "pairs.jsonl.zst", "map.jsonl.zst")
PLAN_KEYS = (
    "rule",
    "rules",
    "base",
    "gen_swap",
    "leak_list_content_id",
    "tokenizer_content_id",
    "share",
    "token_tol",
    "seed",
    "strata",
    "strata_empty",
    "pre_status",
    "hashes",
    "boundary",
    "totals",
)
#: plan.json 의 rules·base 칸(§55.2 「`mix_swap_plan` 산출」 15 칸의 하위 칸 — 〔193042Z ②〕 타입 사전과 같은 목록)
RULES_KEYS = ("groups", "tokens", "fit", "ndb", "ndb_text")
BASE_KEYS = ("content_id", "records", "all_records_ordered_sha256")
#: 학습 전 집계(§55.2 「학습 전 집계 보고」 — 191015Z 「빠진 것」): 층 합계. 층별 값은 strata 칸(기준 답 줄 · 후보(지문 적중 뺀 뒤) · 교체 가능 수 n_s)
TOTALS_KEYS = ("strata", "strata_empty", "base_answer_line", "candidates", "leak_dropped", "n_s")
STRATUM_KEYS = (
    "base_answer_line",
    "candidates",
    "leak_dropped",
    "n_s",
    "s_tokens",
    "in_tokens",
    "delta_share",
)
HASH_KEYS = ("s_ids_sha256", "in_ids_sha256", "shared_ids_sha256", "shared_bytes_sha256")
PAIR_KEYS = ("stratum", "out_id", "in_id", "out_tokens", "in_tokens")
MAP_KEYS = ("id", "stratum", "place")
EXP_KEYS = (
    "rule",
    "plan",
    "control",
    "treatment",
    "steps",
    "shared",
    "replay",
    "strata",
    "strata_unexposed",
    "token_tol",
    "status",
    "reasons",
)
PER_SHARD = SM.PER_SHARD


def _f(item: str, error: str, msg: str) -> checks.Finding:
    return checks.Finding(item, error, msg)


def _body_of(d: Path) -> dict[str, Any]:
    try:
        return dict(M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"])
    except (M.ManifestError, OSError, ValueError, KeyError):
        return {}


def _sha(seed: int, rid: str) -> str:
    return hashlib.sha256(f"gswap:{seed}:{rid}".encode()).hexdigest()


def half_up(x: Fraction) -> int:
    """반올림(.5 는 올림) — 정확한 분수로(부동소수 경계 흔들림 없음)."""
    return int((x + Fraction(1, 2)).__floor__())


# ───────────────────────────── 층 · 토큰 ─────────────────────────────


def group_of(rec: Mapping[str, Any]) -> str | None:
    """꼴 묶음 `gswap-group-1` — 답 줄 기록(srw-split-1 = answer_line)만: 답 글이 보기 글자 하나(A–E·①–⑤ · 뒤 「.」「)」 허용)면 mcq4,
    O·X(○·×)면 ox, 그 밖은 short. 답 줄 기록이 아니면 None(자유 글·다턴 — 층 밖)."""
    if RSN.split_kind(rec) != "answer_line":
        return None
    t = RSN.turns(rec)
    assert t is not None
    ll = RSN.last_line(t[1])
    assert ll is not None
    a = (AL.extract(ll[1]) or "").strip()
    if _MCQ.match(a):
        return "mcq4"
    if a in _OX:
        return "ox"
    return "short"


def stratum_of(rec: Mapping[str, Any]) -> str | None:
    g = group_of(rec)
    return None if g is None else f"{SM.record_source(rec)}|{g}"


def is_replay(rec: Mapping[str, Any]) -> bool:
    mx = (rec.get("meta") or {}).get("mix")
    return isinstance(mx, Mapping) and mx.get("replay") is True


def token_counts(tok: Any, recs: list[Mapping[str, Any]]) -> list[int]:
    """`rnd-tok-1` — 기록마다 모든 턴 글(content)의 학생 토큰 수 합(특수 토큰·대화 틀 밖 — 두 쪽을 같은 자로 잼)."""
    texts: list[str] = []
    owner: list[int] = []
    for i, r in enumerate(recs):
        for m in r.get("messages") or []:
            if isinstance(m, Mapping) and isinstance(m.get("content"), str):
                texts.append(m["content"])
                owner.append(i)
    out = [0] * len(recs)
    if texts:
        for i, e in zip(
            owner, tok.encode_batch(texts, add_special_tokens=False), strict=True
        ):
            out[i] += len(e.ids)
    return out


# ───────────────────────────── 입력 적재 ─────────────────────────────


@dataclass
class Ctx:
    command: str = PLAN
    params: Any = None
    inputs: list[SM.In] = field(default_factory=list)
    lst: NDB.LeakList | None = None
    tok: Any = None
    tokenizer_line: str | None = None
    plan: PlanResult | None = None
    plan_doc: dict[str, Any] | None = None
    lines: list[str] | None = None
    gen_measure: dict[str, Any] | None = None
    rationale: dict[str, Any] | None = None
    exposure: dict[str, Any] | None = None
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None

    def of(self, role: str) -> list[SM.In]:
        return [x for x in self.inputs if x.role == role]

    def one(self, role: str) -> SM.In:
        return self.of(role)[0]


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
    if m is None or m.get("content_id") != ref.content_id:
        f.append(
            _f(
                "inputs.manifest",
                "input_missing",
                f"{label}: 산출물이 없거나 content_id 가 파라미터와 다르다({ref.path})",
            )
        )
        return None
    if not type_is_a(m.get("type"), TYPES[role]):
        f.append(
            _f(
                "inputs.types",
                "input_invalid",
                f"{label}: 타입 {m.get('type')!r} ≠ {TYPES[role]!r}(mix.md §55.2 — {role} 는 {TYPES[role]} 만 받음)",
            )
        )
        return None
    return SM.In(role, index, ref, d, m)


def _validate(command: str, raw: Mapping[str, Any], f: list[checks.Finding]) -> Any:
    model = PARAMS_MODEL[command]
    try:
        return model.model_validate(dict(raw))
    except ValidationError as e:
        for x in e.errors(include_url=False):
            role = str(x["loc"][0]) if x["loc"] else ""
            if x["type"] == "missing" and role in (*TYPES, "leak_list"):
                f.append(
                    _f(
                        "inputs.leak_list_parts" if role == "leak_list" else "inputs.manifest",
                        "input_invalid" if role == "leak_list" else "input_missing",
                        f"{command}: 필수 입력 {role} 이 없다"
                        + (f" — {NF.NO_LIST}" if role == "leak_list" else ""),
                    )
                )
            else:
                f.append(
                    _f(
                        "params.schema",
                        "param_invalid",
                        f"{command}: {'.'.join(map(str, x['loc']))}: {x['msg']}",
                    )
                )
        return None


def _load_all(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    p = ctx.params
    for role, many in ROLES[ctx.command]:
        v = getattr(p, role)
        for i, ref in enumerate(v) if many else ((None, v),):
            if (x := _load(out, role, i, ref, f)) is not None:
                ctx.inputs.append(x)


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


def _producer(x: SM.In) -> tuple[Any, Any]:
    return (x.manifest.get("producer") or {}).get("tool"), _body_of(x.dir).get("command")


def _base_findings(ctx: Ctx, f: list[checks.Finding]) -> None:
    for x in [*ctx.of("base"), *ctx.of("treatment")]:
        tool, cmd = _producer(x)
        want = (APPLY,) if x.role == "treatment" else None
        if tool != TOOL or (want is not None and cmd not in want):
            f.append(
                _f(
                    "inputs.types",
                    "input_invalid",
                    f"{x.key}({x.name}) 의 생산자가 {tool} {cmd} 입니다 — "
                    + (
                        "treatment 는 mix swap-apply 산출만 받습니다"
                        if want
                        else "기준 혼합은 mix 산출(대조군이 학습한 혼합)만 받습니다"
                    )
                    + "(mix.md §55.2)",
                )
            )


def _tokenizer(ctx: Ctx, f: list[checks.Finding]) -> None:
    tctx = checks.Ctx(
        inputs=[
            checks.Input(x.role, x.index, x.ref, x.dir, x.manifest) for x in ctx.of("tokenizer")
        ]
    )
    checks._tokenizer_findings(tctx, f)
    ctx.tokenizer_line = tctx.tokenizer_line
    if f:
        return
    from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리(tokenizer.probes_match 가 있음을 확인)

    assert tctx.tok_dir is not None
    ctx.tok = Tokenizer.from_file(str(tctx.tok_dir / "tokenizer.json"))


def _json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def qanswer_head(d: Path) -> dict[str, Any]:
    p = Path(d) / "qanswer.json"
    return dict(_json(p)) if p.is_file() else {}


def _passthrough(x: Mapping[str, Any]) -> Any:
    lp = x.get("leak_list_passthrough")
    return lp.get("input_list_content_id") if isinstance(lp, Mapping) else None


def gen_findings(ctx: Ctx, leak_cid: str | None, f: list[checks.Finding]) -> None:
    """qgen SFT 응답 입력(gen_swap)의 소비자 검사 — 머리 mode = sft · 생산자 respgen qanswer(inputs.qgen_mode) ·
    머리·기록의 leak_list_passthrough = 이 run 의 지문 목록(inputs.qgen_leak_same — 타입 요구 qga.leak_passthrough) ·
    기록 meta.qgen.mode = sft · 답 줄 기록(srw-split-1 — 타입 요구 qga.answer_line_last)."""
    for x in ctx.of("gen_swap"):
        tool, cmd = _producer(x)
        h = qanswer_head(x.dir)
        if tool != "respgen" or cmd != "qanswer" or h.get("mode") != "sft":
            f.append(
                _f(
                    "inputs.qgen_mode",
                    "input_invalid",
                    f"{x.key}({x.name}): 생산자 {tool} {cmd} · 머리 mode {h.get('mode')!r} — 교체 후보는 respgen qanswer 의 mode sft 산출만"
                    "(한 문항은 한 용도에만 — respgen.md §35.4)",
                )
            )
            continue
        if leak_cid is not None and _passthrough(h) != leak_cid:
            f.append(
                _f(
                    "inputs.qgen_leak_same",
                    "input_invalid",
                    f"{x.key}({x.name}): 머리 leak_list_passthrough.input_list_content_id {str(_passthrough(h))[:26]} ≠ "
                    f"이 run 의 지문 목록 {leak_cid[:26]} — 같은 판의 목록으로 검증·응답한 산출을 받거나 목록을 맞춥니다(mix.md §55.1 ③ ⓑ)",
                )
            )
        bad_mode = bad_line = bad_leak = 0
        for r in _recs(x.dir):
            q = (r.get("meta") or {}).get("qgen") or {}
            if q.get("mode") != "sft":
                bad_mode += 1
            if RSN.split_kind(r) != "answer_line":
                bad_line += 1
            if leak_cid is not None and _passthrough(q) != leak_cid:
                bad_leak += 1
        if bad_mode or bad_line:
            f.append(
                _f(
                    "inputs.qgen_mode",
                    "input_invalid",
                    f"{x.key}({x.name}): meta.qgen.mode ≠ sft {bad_mode} 건 · 마지막 줄이 답 줄이 아닌 기록 {bad_line} 건"
                    "(타입 요구 qga.answer_line_last)",
                )
            )
        if bad_leak:
            f.append(
                _f(
                    "inputs.qgen_leak_same",
                    "input_invalid",
                    f"{x.key}({x.name}): 기록 meta.qgen.leak_list_passthrough 가 이 run 의 지문 목록과 다른 기록 {bad_leak} 건(타입 요구 qga.leak_passthrough)",
                )
            )


def _recs(d: Path) -> Iterator[dict[str, Any]]:
    for p in shard_paths(Path(d) / "records"):
        yield from read_jsonl_zst(p)


# ───────────────────────────── swap-plan 셈(실행·사후 검사가 같은 함수) ─────────────────────────────


@dataclass
class PlanResult:
    doc: dict[str, Any]
    pairs: list[dict[str, Any]]
    map_rows: list[dict[str, Any]]
    tally: NDB.Tally


def all_records_sha(lines: Iterable[str]) -> str:
    """기준 혼합 **전체** 기록 줄 바이트를 학습 입력 순서(샤드·줄 순)로 이은 해시 — 줄마다 「<줄>\\n」 UTF-8."""
    h = hashlib.sha256()
    for s in lines:
        h.update(s.encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def _fit(
    s_tok: int, cands: list[tuple[str, int]], n_s: int, tol: float
) -> list[tuple[str, int]]:
    """`gswap-fit-1` — 들어갈 n_s 개: 후보 순 앞 n_s 에서 출발, |Δ| > tol × S 토큰이면 남은 후보를 그 순서로 한 번 훑으며
    「바꾸면 |Δ| 가 가장 작아지는 자리(같으면 앞 자리)」와 바꿈(|Δ| 가 줄 때만). 허용 안에 들면 멈춤. n_s 고정."""
    chosen = list(cands[:n_s])
    if n_s == 0:
        return chosen
    tot = sum(t for _i, t in chosen)

    def ok(v: int) -> bool:
        return s_tok > 0 and abs(v - s_tok) <= tol * s_tok

    if ok(tot):
        return chosen
    for c in cands[n_s:]:
        best_j, best = None, abs(tot - s_tok)
        for j, (_i, t) in enumerate(chosen):
            d = abs(tot - t + c[1] - s_tok)
            if d < best:
                best_j, best = j, d
        if best_j is not None:
            tot += c[1] - chosen[best_j][1]
            chosen[best_j] = c
            if ok(tot):
                break
    return chosen


def _cid_of(v: Any) -> str | None:
    c = v.get("content_id") if isinstance(v, Mapping) else None
    return c if isinstance(c, str) else None


@dataclass(frozen=True)
class GenBoundary:
    """gen_swap 입력 하나의 보존 경계 계보 — missing = 부모 qverify 를 찾지 못했거나 칸이 없음 · ids = 부모 qverify 기록 id."""

    missing: bool
    registry_bad: bool
    blocklist_bad: bool
    ids: frozenset[str]


def _registry_units(out: Path, cid: str) -> tuple[dict[str, Any], frozenset[str]] | None:
    """보존 목록 산출(content_id) → (registry.json, 단위 id 집합). 찾지 못하거나 id_registry 검사에 걸리면 None(증명 재료 없음)."""
    d = A.find_dir(out, cid)
    if d is None:
        return None
    probs, head, units = registry_problems(d)
    if probs or not isinstance(head, Mapping):
        return None
    return dict(head), frozenset(str(u["unit_id"]) for u in units)


def registry_covered(out: Path, lineage: set[str], base_regs: set[str]) -> bool:
    """〔193042Z ③〕 계보 목록 L 이 기준 혼합이 쓴 모든 판 B 를 덮는가 — L ⊆ B 이고, B 의 판마다 L 에 같은 판이 있거나 L 의 어느 판 l 이
    그 판 b 를 품음이 증명됨(l 의 registry.json inputs 에 b 의 content_id · l 의 단위 ⊇ b 의 단위 = l 이 b ∪ l 을 적용)."""
    if not lineage or not lineage <= base_regs:
        return False
    for b in base_regs - lineage:
        rb = _registry_units(out, b)
        if rb is None:
            return False
        for l_cid in lineage:
            rl = _registry_units(out, l_cid)
            ins = [x.get("content_id") for x in (rl[0].get("inputs") or []) if isinstance(x, Mapping)] if rl else []
            if rl is not None and b in ins and rb[1] <= rl[1]:
                break
        else:
            return False
    return True


def gen_boundary(out: Path, base_dir: Path, gen_dir: Path) -> GenBoundary:
    """§55.2 ⑤ boundary — qanswer 본문 params(items·registry) → 부모 qverify 본문 params(registry·blocklist) ↔ 기준 혼합 본문 params(registry·registry_v01 · blocklist).
    보존 목록은 registry_covered(〔193042Z ③〕 — 기준 혼합이 쓴 모든 판을 계보가 덮어야 함)."""
    bp = A.resolved_params(base_dir)
    regs = {c for k in BASE_REGISTRY_KEYS if (c := _cid_of(bp.get(k)))}
    bls = {c for k in BASE_BLOCKLIST_KEYS if (c := _cid_of(bp.get(k)))}
    qa = A.resolved_params(gen_dir)
    items = _cid_of(qa.get("items"))
    qd = A.find_dir(out, items) if items else None
    if qd is None or not regs or not bls:
        return GenBoundary(True, False, False, frozenset())
    qv = A.resolved_params(qd)
    qreg, qbl, areg = _cid_of(qv.get("registry")), _cid_of(qv.get("blocklist")), _cid_of(qa.get("registry"))
    if qreg is None or qbl is None:
        return GenBoundary(True, False, False, frozenset())
    ids = frozenset(str(r.get("id")) for r in _recs(qd))
    lineage = {qreg} | ({areg} if areg is not None else set())
    return GenBoundary(False, not registry_covered(out, lineage, regs), qbl not in bls, ids)


def boundary_counts(
    in_by_input: Mapping[str, list[str]], bounds: Mapping[str, GenBoundary]
) -> dict[str, int]:
    """들어갈 기록마다 — 계보를 찾을 수 없음(부모 없음·칸 없음·부모 qverify 에 그 id 없음) = lineage_missing · 아니면 registry·blocklist 판 불일치를 셈."""
    out = dict.fromkeys(BOUNDARY_KEYS, 0)
    for key, ids in in_by_input.items():
        b = bounds[key]
        for i in ids:
            if b.missing or i not in b.ids:
                out["lineage_missing"] += 1
                continue
            out["registry_mismatch"] += int(b.registry_bad)
            out["blocklist_mismatch"] += int(b.blocklist_bad)
    return out


def compute_plan(
    p: SwapPlanParams,
    base: SM.In,
    gens: list[SM.In],
    lst: NDB.LeakList,
    tok: Any,
    tok_cid: str,
    out: Path,
) -> PlanResult:
    """교체 계획(gswap-2) — 기록 id 가 글이 아니거나 겹치면 ValueError."""
    seed, tol = p.gen_swap_seed, p.gen_swap_token_tol
    share = Fraction(str(p.gen_swap_share))
    order: list[tuple[str, str | None, str]] = []  # (id, stratum, 출처 줄 — 해시 재료)
    base_al: dict[str, list[str]] = defaultdict(list)
    base_rec: dict[str, dict[str, Any]] = {}
    replay: set[str] = set()
    seen: set[str] = set()
    lines: list[str] = []
    for s in iter_lines(base.dir):
        r = json.loads(s)
        rid = r.get("id")
        if not isinstance(rid, str) or not rid or rid in seen:
            raise ValueError(f"기준 혼합 기록 id 가 글이 아니거나 겹침: {str(rid)[:60]}")
        seen.add(rid)
        lines.append(s)
        if is_replay(r):
            replay.add(rid)
            order.append((rid, None, s))
            continue
        st = stratum_of(r)
        order.append((rid, st, s))
        if st is not None:
            base_al[st].append(rid)
            base_rec[rid] = r
    tally = NDB.Tally(NDB.Judge.of(lst), "turns")
    cand: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    from_input: dict[str, str] = {}
    leak_dropped: Counter[str] = Counter()
    gseen: set[str] = set()
    for x in gens:
        for r in _recs(x.dir):
            rid = r.get("id")
            if not isinstance(rid, str) or not rid or rid in gseen or rid in seen:
                raise ValueError(
                    f"교체 후보 id 가 글이 아니거나 기준 혼합·다른 후보와 겹침: {str(rid)[:60]}"
                )
            gseen.add(rid)
            st = stratum_of(r)
            if st is None:
                raise ValueError(f"교체 후보 {rid[:60]} 가 답 줄 기록이 아님(qga.answer_line_last)")
            if tally.scan(r, SM.record_source(r)) is not None:
                leak_dropped[st] += 1
                continue
            cand[st].append((rid, r))
            from_input[rid] = x.key
    strata: dict[str, dict[str, Any]] = {}
    pairs: list[dict[str, Any]] = []
    s_ids: set[str] = set()
    in_ids: set[str] = set()
    place_s: dict[str, str] = {}
    for st in sorted(set(base_al) | set(cand) | set(leak_dropped)):
        b_ids = base_al.get(st, [])
        c_rows = cand.get(st, [])
        n_s = min(half_up(share * len(b_ids)), len(c_rows))
        s_pick = sorted(b_ids, key=lambda i: (_sha(seed, i), i))[:n_s]
        c_sorted = sorted(c_rows, key=lambda t: (_sha(seed, t[0]), t[0]))
        s_tok_l = token_counts(tok, [base_rec[i] for i in s_pick])
        # 후보 토큰은 바꿔 끼움이 훑는 데까지만 필요하지만, 사후 다시 셈이 같은 값을 내도록 층 후보 전부를 셈(층 크기 ≤ 수만)
        c_tok_l = token_counts(tok, [r for _i, r in c_sorted]) if n_s else [0] * len(c_sorted)
        s_tok = sum(s_tok_l)
        chosen = _fit(s_tok, [(i, t) for (i, _r), t in zip(c_sorted, c_tok_l, strict=True)], n_s, tol)
        in_sorted = sorted(chosen, key=lambda t: (_sha(seed, t[0]), t[0]))
        in_tok = sum(t for _i, t in in_sorted)
        for (o, ot), (i, it) in zip(zip(s_pick, s_tok_l, strict=True), in_sorted, strict=True):
            pairs.append({"stratum": st, "out_id": o, "in_id": i, "out_tokens": ot, "in_tokens": it})
            s_ids.add(o)
            in_ids.add(i)
            place_s[o] = st
        strata[st] = {
            "base_answer_line": len(b_ids),
            "candidates": len(c_rows),
            "leak_dropped": int(leak_dropped.get(st, 0)),
            "n_s": n_s,
            "s_tokens": s_tok,
            "in_tokens": in_tok,
            "delta_share": (in_tok - s_tok) / s_tok if n_s and s_tok else None,
        }
    map_rows = [
        {
            "id": rid,
            "stratum": st,
            "place": "replay" if rid in replay else ("s" if rid in s_ids else "shared"),
        }
        for rid, st, _s in order
    ]
    shared_lines = [s for rid, _st, s in order if rid not in s_ids]
    bm = A.read_measures(base.dir).get(NDB.MEASURE)
    lc = bm.get("list_content_id") if isinstance(bm, Mapping) else None
    live = [v for v in strata.values() if v["n_s"]]
    in_by_input: dict[str, list[str]] = defaultdict(list)
    for i in sorted(in_ids):
        in_by_input[from_input[i]].append(i)
    bounds = {x.key: gen_boundary(out, base.dir, x.dir) for x in gens}
    boundary = boundary_counts(in_by_input, bounds)
    if any(boundary.values()):
        pre = "boundary_mismatch"
    elif lc is None or lc != lst.content_id:
        pre = "leak_list_mismatch"
    elif not live:
        pre = "swap_none"
    elif any(v["delta_share"] is None or abs(v["delta_share"]) > tol for v in live):
        pre = "tokens_mismatch"
    else:
        pre = "ok"
    doc = {
        "rule": PLAN_RULE,
        "rules": {
            "groups": GROUP_RULE,
            "tokens": TOKENS_RULE,
            "fit": FIT_RULE,
            "ndb": NDB.RULE,
            "ndb_text": NDB.TEXT_RULE,
        },
        "base": {
            "content_id": base.manifest["content_id"],
            "records": len(lines),
            "all_records_ordered_sha256": all_records_sha(lines),
        },
        "gen_swap": [x.manifest["content_id"] for x in gens],
        "leak_list_content_id": lst.content_id,
        "tokenizer_content_id": tok_cid,
        "share": p.gen_swap_share,
        "token_tol": tol,
        "seed": seed,
        "strata": strata,
        "strata_empty": sum(1 for v in strata.values() if not v["n_s"]),
        "pre_status": pre,
        "hashes": {
            "s_ids_sha256": NDB.ids_sha256(s_ids),
            "in_ids_sha256": NDB.ids_sha256(in_ids),
            "shared_ids_sha256": NDB.ids_sha256(
                rid for rid, _st, _s in order if rid not in s_ids
            ),
            "shared_bytes_sha256": all_records_sha(shared_lines),
        },
        "boundary": boundary,
        "totals": {
            "strata": len(strata),
            "strata_empty": sum(1 for v in strata.values() if not v["n_s"]),
            **{k: sum(int(v[k]) for v in strata.values()) for k in ("base_answer_line", "candidates", "leak_dropped", "n_s")},
        },
    }
    return PlanResult(doc, pairs, map_rows, tally)


def read_plan(d: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    return (
        dict(_json(Path(d) / "plan.json")),
        list(read_jsonl_zst(Path(d) / "pairs.jsonl.zst")),
        list(read_jsonl_zst(Path(d) / "map.jsonl.zst")),
    )


# ───────────────────────────── swap-apply 셈 ─────────────────────────────


def treated_lines(
    base_dir: Path, pairs: list[dict[str, Any]], gens: list[SM.In]
) -> Iterator[tuple[str, str, Mapping[str, Any]]]:
    """처리군 줄 흐름 — (출처 SWAP_ORIGINS 의 하나, 줄, 기록). 기준 혼합 줄을 같은 순서로 옮기되 S 자리만 짝의 qgen 기록으로 바꿈:
    들어간 기록 = qgen 기록 그대로 + meta.mix(빠진 기록의 meta.mix 에서 generated 참 · input = gen_swap[i] — 몫 칸·되새김 표시는 빠진 기록 것)."""
    want = {pr["in_id"] for pr in pairs}
    by_out = {pr["out_id"]: pr["in_id"] for pr in pairs}
    got: dict[str, tuple[str, dict[str, Any]]] = {}
    for x in gens:
        for r in _recs(x.dir):
            if r.get("id") in want:
                got[str(r["id"])] = (x.key, r)
    if set(got) != want:
        raise ValueError(f"계획의 들어갈 기록 {len(want - set(got))} 건을 gen_swap 입력에서 찾지 못함")
    for s in iter_lines(base_dir):
        r = json.loads(s)
        rid = r["id"]
        if rid in by_out:
            key, g = got[by_out[rid]]
            o = json.loads(dumps(g))
            mx = dict((r.get("meta") or {}).get("mix") or {})
            mx.pop("replay", None)
            o.setdefault("meta", {})["mix"] = {**mx, "generated": True, "input": key}
            yield "gen_swap", dumps(o), o
        elif is_replay(r):
            yield "replay", s, r
        else:
            sr = (r.get("meta") or {}).get("selfrw")
            how = (
                "base_only"
                if not isinstance(sr, Mapping)
                else ("swapped_new" if sr.get("applied") is True else "kept_original")
            )
            yield how, s, r


def _p5090(vals: list[int]) -> dict[str, int | None]:
    v = sorted(vals)
    return {"p50": percentile(v, 0.5), "p90": percentile(v, 0.9)}


def rationale_of(tok: Any, rows: list[tuple[str, Mapping[str, Any]]], min_share: Any) -> dict[str, Any]:
    def count(texts: list[str]) -> list[int]:
        if not texts:
            return []
        return [len(e.ids) for e in tok.encode_batch(texts, add_special_tokens=False)]

    return RSN.measure(rows, count, min_share, _p5090, origins=RSN.SWAP_ORIGINS)


def trained_doc(d: Path) -> dict[str, Any]:
    """sft trained-ids 산출(sft.md §42.32) 의 ids.json — 꼴이 틀리면 ValueError."""
    doc = _json(Path(d) / "ids.json")
    if not isinstance(doc, Mapping):
        raise ValueError("ids.json 이 객체가 아님")
    st = doc.get("steps")
    if not isinstance(doc.get("records_content_id"), str) or not isinstance(st, Mapping):
        raise ValueError("ids.json 에 records_content_id·steps 가 없음(sft.md §42.32)")
    ck = doc.get("checkpoint")
    if ck is not None and not isinstance(ck, Mapping):
        raise ValueError("ids.json checkpoint 꼴이 객체·null 이 아님")
    return dict(doc)


def control_link_findings(ctrl: SM.In, plan_base_cid: str, f: list[checks.Finding]) -> None:
    """inputs.control_link(§55.2 swap-apply — 094030Z ③ 직접 일치만): records_content_id = plan.base.content_id · checkpoint 있음 · 역할 = 판정 저장점."""
    try:
        doc = trained_doc(ctrl.dir)
    except (OSError, ValueError) as e:
        f.append(_f("inputs.control_link", "input_invalid", f"control_trained: {e}"))
        return
    ck = doc.get("checkpoint") or {}
    if doc["records_content_id"] != plan_base_cid:
        f.append(
            _f(
                "inputs.control_link",
                "input_invalid",
                f"control_trained 의 학습 혼합 {doc['records_content_id'][:26]} ≠ 계획의 기준 혼합 {plan_base_cid[:26]} — "
                "대조군이 실제로 학습한 혼합으로 swap-plan 을 다시 짓습니다(다른 산출을 해시로 잇지 않음 · mix.md §55.2.1 다른 경우 3)",
            )
        )
    if not ck or ck.get("role") != JUDGE_ROLE:
        f.append(
            _f(
                "inputs.control_link",
                "input_invalid",
                f"control_trained 의 저장점 {('역할 ' + repr(ck.get('role'))) if ck else '없음(null)'} — 판정 저장점 {JUDGE_ROLE!r} 와 함께 돌린 "
                "trained-ids 가 필요합니다(두 갈래 같은 저장점 역할끼리 비교 · mix.md §55.2 「판정 저장점」)",
            )
        )


# ───────────────────────────── swap-exposure 셈 ─────────────────────────────


def _trained(d: Path) -> tuple[dict[str, Any], set[str], dict[str, dict[str, Any]]]:
    doc = trained_doc(d)
    tl = _json(Path(d) / "lists" / "trained.json")
    if not isinstance(tl, list) or not all(isinstance(x, str) for x in tl):
        raise ValueError("lists/trained.json 이 id 글 목록이 아님")
    rows: dict[str, dict[str, Any]] = {}
    for r in read_jsonl_zst(Path(d) / "records.jsonl.zst"):
        if not isinstance(r, Mapping) or not isinstance(r.get("id"), str):
            raise ValueError("records.jsonl.zst 줄 꼴이 {id, tokens, loss_tokens, trained_times, …} 가 아님")
        rows[r["id"]] = dict(r)
    return doc, set(tl), rows


def _art_params(v: Any) -> bool:
    if isinstance(v, Mapping):
        return {"ref", "content_id", "path"} <= set(v)
    return isinstance(v, list) and bool(v) and all(_art_params(x) for x in v)


def trace_params(out: Path, doc: Mapping[str, Any]) -> dict[str, Any] | None:
    """trained-ids 의 run.trace_content_id 가 가리키는 sft trace 의 resolved params — 입력 칸(art 참조)을 뺀 본문. 못 찾으면 None."""
    cid = (doc.get("run") or {}).get("trace_content_id")
    d = A.find_dir(out, cid) if isinstance(cid, str) else None
    if d is None:
        return None
    return {k: v for k, v in A.resolved_params(d).items() if not _art_params(v)}


def link_findings(ctx: Ctx, out: Path, f: list[checks.Finding]) -> dict[str, Any] | None:
    """inputs.exposure_link(§55.2 gswap-exp-2 「입력 잇기」 ⓐ~ⓓ) — 통과하면 셈 재료, 아니면 None."""
    p = ctx.params
    pl_x, c_x, t_x, tr_x = (
        ctx.one(PLAN_IN),
        ctx.one("control_trained"),
        ctx.one("treatment_trained"),
        ctx.one("treatment"),
    )
    n0 = len(f)

    def bad(msg: str) -> None:
        f.append(_f("inputs.exposure_link", "input_invalid", msg))

    try:
        plan_doc, pairs, map_rows = read_plan(pl_x.dir)
        c_doc, t0, c_rows = _trained(c_x.dir)
        t_doc, t1, t_rows = _trained(t_x.dir)
    except (OSError, ValueError, KeyError) as e:
        bad(f"계획·trained-ids 를 읽지 못함 — {e}")
        return None
    gm = A.read_measures(tr_x.dir).get(GEN_SWAP_MEASURE) or {}
    # ⓐ 대조군 = swap-apply 가 받은 것 · 기준 혼합 직접 일치
    if gm.get("control_trained_content_id") != c_x.manifest["content_id"]:
        bad(
            "ⓐ control_trained 가 처리군 혼합(swap-apply)이 받은 대조군 trained-ids 와 다름(measure mix.gen_swap.control_trained_content_id)"
        )
    if c_doc["records_content_id"] != (plan_doc.get("base") or {}).get("content_id"):
        bad("ⓐ control_trained 의 records_content_id ≠ plan.base.content_id(직접 일치만 — 094030Z ③)")
    # ⓑ 처리군 학습 혼합 = treatment · treatment 의 계획 = plan
    if t_doc["records_content_id"] != tr_x.manifest["content_id"]:
        bad("ⓑ treatment_trained 의 records_content_id ≠ treatment content_id")
    if gm.get("plan_content_id") != pl_x.manifest["content_id"]:
        bad("ⓑ treatment 의 measure mix.gen_swap.plan_content_id ≠ plan")
    # ⓒ 저장점 둘 다 있고 같은 역할
    ck0, ck1 = c_doc.get("checkpoint") or {}, t_doc.get("checkpoint") or {}
    if not ck0 or not ck1 or ck0.get("role") != ck1.get("role"):
        bad(
            f"ⓒ 두 trained-ids 의 저장점 역할이 같아야 함(대조 {ck0.get('role') if ck0 else None} · 처리 {ck1.get('role') if ck1 else None}) — "
            "판정 저장점 규칙(같은 역할끼리 · 기본 final)"
        )
    # ⓓ init 같음 · 학습 파라미터 본문(입력 칸 뺀) 같음
    if c_doc.get("init_content_id") != t_doc.get("init_content_id"):
        bad("ⓓ 두 학습의 init_content_id 가 다름")
    # ⓓ 부모 역할별 대조(D2-1118 · 191015Z ① — sft.md §42.32 ids.json.run.parents): 역할 집합 같음 · records 만 content_id 차이 허용
    rp0, rp1 = (c_doc.get("run") or {}).get("parents"), (t_doc.get("run") or {}).get("parents")
    if not isinstance(rp0, Mapping) or not isinstance(rp1, Mapping):
        bad("ⓓ trained-ids ids.json.run.parents{<역할>: content_id} 가 없음 — 두 학습의 부모를 역할별로 견줄 수 없음(sft.md §42.32)")
    else:
        if set(rp0) != set(rp1):
            bad(f"ⓓ 두 학습의 부모 역할 집합이 다름 — 한쪽에만 {sorted(set(rp0) ^ set(rp1))}(있고 없음이 같아야 함 · records 만 차이 허용)")
        diff = sorted(k for k in set(rp0) & set(rp1) if k != "records" and rp0[k] != rp1[k])
        if diff:
            bad(f"ⓓ 두 학습의 부모 content_id 가 역할 {diff} 에서 다름 — records 밖 역할(init·chat_source·split 등)은 같아야 함(공통 분할 — sft.md §42.31)")
    tp0, tp1 = trace_params(out, c_doc), trace_params(out, t_doc)
    if tp0 is None or tp1 is None:
        bad("ⓓ trained-ids 의 run.trace_content_id 가 가리키는 sft trace 산출을 출력 루트에서 찾지 못함 — 학습 파라미터 본문을 견줄 수 없음")
    elif tp0 != tp1:
        diff = sorted(k for k in set(tp0) | set(tp1) if tp0.get(k) != tp1.get(k))
        bad(f"ⓓ 두 학습의 파라미터 본문(입력 칸 뺀)이 다름 — 칸 {diff[:6]}")
    if p.gen_swap_token_tol != plan_doc.get("token_tol"):
        bad(
            f"gen_swap_token_tol {p.gen_swap_token_tol} ≠ plan.token_tol {plan_doc.get('token_tol')} — 학습 전·뒤 판정은 같은 설정 잎(sft.selfrw.gen_swap_token_tol)"
        )
    if len(f) > n0:
        return None
    return {
        "plan_doc": plan_doc,
        "pairs": pairs,
        "map": map_rows,
        "c": (c_doc, t0, c_rows),
        "t": (t_doc, t1, t_rows),
    }


def _side(ids: list[str], rows: Mapping[str, Mapping[str, Any]]) -> dict[str, int]:
    tr = tok = lt = 0
    for i in ids:
        r = rows.get(i) or {}
        n = int(r.get("trained_times") or 0)
        if n > 0:
            tr += 1
        tok += int(r.get("tokens") or 0) * n
        lt += int(r.get("loss_tokens") or 0) * n
    return {"trained_records": tr, "tokens_exposed": tok, "loss_tokens_exposed": lt}


def _ratio(a: int, b: int) -> float | None:
    return (a - b) / b if b else None


def compute_exposure(
    plan_cid: str, c_cid: str, t_cid: str, tol: float, mat: Mapping[str, Any]
) -> dict[str, Any]:
    """gswap-exp-2 — 계획의 map·pairs 와 두 trained-ids(lists/trained.json · records.jsonl.zst)를 id 로 이어서만 셈."""
    c_doc, t0, c_rows = mat["c"]
    t_doc, t1, t_rows = mat["t"]
    reasons: list[str] = []
    place = {r["id"]: r["place"] for r in mat["map"]}
    common = {i for i, pl in place.items() if pl in ("shared", "replay")}
    rep = {i for i, pl in place.items() if pl == "replay"}
    s_set = {pr["out_id"] for pr in mat["pairs"]}
    in_set = {pr["in_id"] for pr in mat["pairs"]}
    c_only, t_only = (common & t0) - t1, (common & t1) - t0
    both_c = common & t0 & t1
    st0, st1 = c_doc.get("steps") or {}, t_doc.get("steps") or {}
    rps, ep = st0.get("records_per_step"), st0.get("epochs_counted")
    allowed = int(ep) * (int(rps) - 1) if isinstance(rps, int) and isinstance(ep, int) else None
    if allowed is None:
        reasons.append("대조군 trained-ids steps.records_per_step·epochs_counted 가 없어 허용량을 셀 수 없음")
    else:
        if len(c_only) > allowed:
            reasons.append(
                f"공통 기록 구성 다름 — 대조군에서만 학습된 공통 기록 {len(c_only)} > 허용 {allowed}(바퀴 끝 버림으로 설명 안 됨)"
            )
        if len(t_only) > allowed:
            reasons.append(
                f"공통 기록 구성 다름 — 처리군에서만 학습된 공통 기록 {len(t_only)} > 허용 {allowed}(바퀴 끝 버림으로 설명 안 됨)"
            )
    if (st1.get("records_per_step"), st1.get("epochs_counted")) != (rps, ep):
        reasons.append("두 학습의 걸음당 기록 수·바퀴 수가 다름")
    out_of = len(t0 - set(place)) + len(t1 - (set(place) - s_set) - in_set)
    if out_of:
        reasons.append(f"trained 목록에 혼합 밖 id {out_of} 건(셈 오류)")
    cmp = {"both": len(t0 & t1), "left_only": len(t0 - t1), "right_only": len(t1 - t0)}
    if (
        cmp["both"] != len(both_c)
        or cmp["left_only"] != len(c_only) + len(s_set & t0)
        or cmp["right_only"] != len(t_only) + len(in_set & t1)
    ):
        reasons.append(
            f"compare-ids 전체 값 맞춰 보기 실패 — both {cmp['both']}·left_only {cmp['left_only']}·right_only {cmp['right_only']} ≠ "
            f"공통 {len(both_c)}·{len(c_only)}+S {len(s_set & t0)}·{len(t_only)}+들어간 {len(in_set & t1)}(셈 오류)"
        )
    if st0.get("counted") != st1.get("counted"):
        reasons.append(f"걸음 수 다름 — 대조 {st0.get('counted')} · 처리 {st1.get('counted')}")
    by_st: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pr in mat["pairs"]:
        by_st[pr["stratum"]].append(pr)
    strata: dict[str, dict[str, Any]] = {}
    unexposed = 0
    for st in sorted(by_st):
        prs = by_st[st]
        c = _side([pr["out_id"] for pr in prs], c_rows)
        t = _side([pr["in_id"] for pr in prs], t_rows)
        z0, z1 = c["tokens_exposed"] == 0, t["tokens_exposed"] == 0
        if z0 and z1:
            excl: str | None = "unexposed"
            unexposed += 1
        elif z0 or z1:
            excl = "one_side_zero"
            reasons.append(
                f"층 {st}: {'대조' if z0 else '처리'} 쪽 실제 노출 0 — 한쪽만 0 이라 비교 불성립(효과 판정 보류 · 같은 입력으로 다시 학습하지 않음)"
            )
        else:
            excl = None
        ds = None if excl else _ratio(t["tokens_exposed"], c["tokens_exposed"])
        lds = None if excl else _ratio(t["loss_tokens_exposed"], c["loss_tokens_exposed"])
        if ds is not None and abs(ds) > tol:
            reasons.append(f"층 {st}: 실제 노출 토큰 차 {ds:+.4f} > 허용 {tol}")
        strata[st] = {
            "n_s": len(prs),
            "control": c,
            "treatment": t,
            "delta_share": ds,
            "loss_delta_share": lds,
            "excluded": excl,
        }
    # 세 경우 배타(D2-1118 · 191015Z ③): 사유 있음 → not_comparable · 사유 없음·모든 층 양쪽 노출 0 → exposure_none(유효 산출 — 효과 비교에서만 빠짐) ·
    # 사유 없음·노출 있음 → comparable
    if reasons:
        status = "not_comparable"
    elif not strata or unexposed == len(strata):
        status = "exposure_none"
    else:
        status = "comparable"

    def side(doc: Mapping[str, Any], cid: str) -> dict[str, Any]:
        ck = doc.get("checkpoint") or {}
        return {
            "trained": cid,
            "records_content_id": doc.get("records_content_id"),
            "checkpoint": {k: ck.get(k) for k in ("content_id", "role", "step")},
        }

    return {
        "rule": EXP_RULE,
        "plan": plan_cid,
        "control": side(c_doc, c_cid),
        "treatment": side(t_doc, t_cid),
        "steps": {"control": st0.get("counted"), "treatment": st1.get("counted")},
        "shared": {
            "both": len(both_c),
            "control_only": len(c_only),
            "treatment_only": len(t_only),
            "allowed_each": allowed,
            "compare_ids": cmp,
        },
        "replay": {"control_only": len(c_only & rep), "treatment_only": len(t_only & rep)},
        "strata": strata,
        "strata_unexposed": unexposed,
        "token_tol": tol,
        "status": status,
        "reasons": reasons,
    }


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def precheck(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None, command: str = PLAN
) -> tuple[list[checks.Finding], Ctx]:
    if command not in COMMANDS:
        raise ValueError(f"swapmix 명령이 아님: {command!r}")
    f: list[checks.Finding] = []
    out = Path(out)
    ctx = Ctx(command=command)
    p = _validate(command, raw, f)
    if p is None:
        return f, ctx
    ctx.params = p
    if command == PLAN and p.gen_swap_share is None:
        f.append(
            _f(
                "params.values_present",
                "param_value_missing",
                "gen_swap_share(config sft.selfrw.gen_swap_share) 가 null — 교체 몫은 사람 값(Q2-255·Q2-273)이라 기본값으로 대신하지 않음",
            )
        )
    _load_all(ctx, out, f)
    if command == PLAN:
        ctx.lst = NF.load(out, p.leak_list, f)
    if f:
        return f, ctx
    _base_findings(ctx, f)
    if len({x.manifest["content_id"] for x in ctx.of("gen_swap")}) != len(ctx.of("gen_swap")):
        f.append(_f("inputs.types", "input_invalid", "같은 gen_swap 입력이 두 번 들어옴"))
    _common_findings(ctx, out, f)
    if f:
        return f, ctx
    if command == PLAN:
        _plan_precheck(ctx, f, out)
    elif command == APPLY:
        _apply_precheck(ctx, f, out)
    else:
        mat = link_findings(ctx, out, f)
        if mat is not None:
            ctx.exposure = compute_exposure(
                ctx.one(PLAN_IN).manifest["content_id"],
                ctx.one("control_trained").manifest["content_id"],
                ctx.one("treatment_trained").manifest["content_id"],
                p.gen_swap_token_tol,
                mat,
            )
    if f:
        return f, ctx
    checks._output_findings(ctx, f, out, key_of)  # type: ignore[arg-type]
    return f, ctx


def _plan_precheck(ctx: Ctx, f: list[checks.Finding], out: Path) -> None:
    assert ctx.lst is not None
    gen_findings(ctx, ctx.lst.content_id, f)
    _tokenizer(ctx, f)
    if f:
        return
    try:
        ctx.plan = compute_plan(
            ctx.params,
            ctx.one("base"),
            ctx.of("gen_swap"),
            ctx.lst,
            ctx.tok,
            ctx.one("tokenizer").manifest["content_id"],
            out,
        )
    except (OSError, ValueError) as e:
        f.append(_f("inputs.ids_disjoint", "input_invalid", f"계획을 세우지 못함 — {e}"))


def _apply_precheck(ctx: Ctx, f: list[checks.Finding], out: Path) -> None:
    p = ctx.params
    px, bx = ctx.one(PLAN_IN), ctx.one("base")
    tool, cmd = _producer(px)
    try:
        doc, pairs, _map = read_plan(px.dir)
    except (OSError, ValueError) as e:
        f.append(_f("inputs.plan_link", "input_invalid", f"swap_plan(교체 계획)을 읽지 못함 — {e}"))
        return
    ctx.plan_doc = doc
    pb = doc.get("base") or {}
    why = []
    if tool != TOOL or cmd != PLAN:
        why.append(f"swap_plan(교체 계획)의 생산자가 {tool} {cmd}(mix swap-plan 산출만)")
    if pb.get("content_id") != bx.manifest["content_id"]:
        why.append(f"plan.base {str(pb.get('content_id'))[:26]} ≠ 이 run 의 base")
    if doc.get("gen_swap") != [x.manifest["content_id"] for x in ctx.of("gen_swap")]:
        why.append("plan.gen_swap ≠ 이 run 의 gen_swap(같은 참조·같은 순서)")
    if doc.get("tokenizer_content_id") != ctx.one("tokenizer").manifest["content_id"]:
        why.append("plan.tokenizer_content_id ≠ 이 run 의 tokenizer")
    if not why and pb.get("all_records_ordered_sha256") != all_records_sha(iter_lines(bx.dir)):
        why.append("기준 혼합 전체 줄 해시(all_records_ordered_sha256)가 계획과 다름")
    for w in why:
        f.append(_f("inputs.plan_link", "input_invalid", f"{w} — 같은 입력으로 지은 계획을 받습니다(mix.md §55.2)"))
    control_link_findings(ctx.one("control_trained"), str(pb.get("content_id")), f)
    # inputs.control_no_split(§55.2 · D2-1121): 첫 파일럿은 양군 split 없이 — 대조군 학습 부모에 split 역할이 있으면 거부
    try:
        rp = (trained_doc(ctx.one("control_trained").dir).get("run") or {}).get("parents")
    except (OSError, ValueError):
        rp = None
    if isinstance(rp, Mapping) and "split" in rp:
        f.append(
            _f(
                "inputs.control_no_split",
                "input_invalid",
                f"control_trained 의 학습 부모에 split 역할({str(rp['split'])[:26]})이 있음 — 첫 파일럿은 두 갈래 모두 분할 없이 학습한 run 끼리 견줌"
                "(mix.md §55.2 · D2-1121). 분할 없이 학습한 대조군의 trained-ids 를 받습니다",
            )
        )
    if f:
        return
    if doc.get("pre_status") != "ok":
        f.append(
            _f(
                "inputs.plan_pre_status",
                "swap_not_comparable",
                f"교체 계획의 학습 전 판정이 {doc.get('pre_status')!r} — 처리군 혼합을 내지 않음(처리군 학습 시작 불가 · 대조군도 다시 학습하지 않음 → GPU 0). "
                "입력·규칙 값을 고친 새 swap-plan run 이 필요합니다(장부 기록 뒤 · mix.md §55.2 ⑤)",
            )
        )
    # inputs.boundary_same(§55.2 swap-apply · D2-1118): 계획의 boundary 셈을 입력 계보에서 다시 지어 대조 — 모두 0 이어야 함
    in_set = {pr["in_id"] for pr in pairs}
    in_by_input: dict[str, list[str]] = defaultdict(list)
    for x in ctx.of("gen_swap"):
        for r in _recs(x.dir):
            if r.get("id") in in_set:
                in_by_input[x.key].append(str(r["id"]))
    again = boundary_counts(in_by_input, {x.key: gen_boundary(out, bx.dir, x.dir) for x in ctx.of("gen_swap")})
    if again != doc.get("boundary") or any(again.values()):
        f.append(
            _f(
                "inputs.boundary_same",
                "input_invalid",
                f"교체 기록 보존 경계 — 입력 계보에서 다시 센 {again} · 계획 {doc.get('boundary')} — 들어갈 qgen 기록의 registry·blocklist 판이 기준 혼합과 같고 "
                "계보(qanswer → qverify)를 찾을 수 있어야 함(셈 모두 0 · mix.md §55.2 ⑤ boundary_mismatch)",
            )
        )
    if f:
        return
    for x in ctx.of("gen_swap"):
        if _passthrough(qanswer_head(x.dir)) != doc.get("leak_list_content_id"):
            f.append(
                _f(
                    "inputs.qgen_leak_same",
                    "input_invalid",
                    f"{x.key}({x.name}) 머리 leak_list_passthrough ≠ plan.leak_list_content_id",
                )
            )
    _tokenizer(ctx, f)
    if f:
        return
    try:
        rows = list(treated_lines(bx.dir, pairs, ctx.of("gen_swap")))
    except (OSError, ValueError, KeyError) as e:
        f.append(_f("inputs.plan_link", "input_invalid", f"처리군 줄을 짓지 못함 — {e}"))
        return
    ctx.lines = [s for _o, s, _r in rows]
    ctx.rationale = rationale_of(ctx.tok, [(o, r) for o, _s, r in rows], p.rationale_min_share)
    ctx.gen_measure = {
        "plan_content_id": px.manifest["content_id"],
        "base_content_id": bx.manifest["content_id"],
        "control_trained_content_id": ctx.one("control_trained").manifest["content_id"],
        "swapped": len(pairs),
        "records": len(rows),
    }


# ───────────────────────────── 본문 · 열쇠 · 실행 ─────────────────────────────


def parents_of(ctx: Ctx) -> list[dict[str, str]]:
    return [{"role": x.role, "content_id": x.manifest["content_id"]} for x in ctx.inputs]


def body_and_key(ctx: Ctx) -> tuple[dict[str, Any], str]:
    from .cli import ROOT, SRC_DIR, engine_versions  # noqa: PLC0415 — cli 가 이 모듈을 부름(순환 방지)

    p = ctx.params
    params = {k: v for k, v in p.model_dump(mode="json").items() if k not in CACHE_IGNORE}
    if ctx.command == APPLY and params.get("rationale_min_share") is None:
        params.pop("rationale_min_share", None)
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE[ctx.command],
        "command": ctx.command,
        "contract_version": SWAP_CONTRACT_VERSION,
        "params": params,
        "params_hash_excludes": list(CACHE_IGNORE),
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
        contract_version=SWAP_CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=ctx.tokenizer_line,
        chat_line=None,
        seed=None,
    )
    return body, key


def meaning(command: str) -> dict[str, Any]:
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in MEASURES[command]},
    }


def _write_json(path: Path, doc: Any) -> None:
    path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _write_content(ctx: Ctx, d: Path) -> dict[str, Any]:
    """내용 파일 쓰기 — measures(시간 칸 빼고)를 돌려줌."""
    if ctx.command == PLAN:
        assert ctx.plan is not None and ctx.lst is not None
        _write_json(d / "plan.json", ctx.plan.doc)
        write_jsonl_zst(d / "pairs.jsonl.zst", ctx.plan.pairs)
        write_jsonl_zst(d / "map.jsonl.zst", ctx.plan.map_rows)
        return {NDB.MEASURE: ctx.plan.tally.measure(ctx.lst)}
    if ctx.command == APPLY:
        assert ctx.lines is not None
        lines = ctx.lines
        for c in range(max(1, -(-len(lines) // PER_SHARD))):
            write_jsonl_lines_zst(
                d / "records" / f"shard_{c:06d}.jsonl.zst", lines[c * PER_SHARD : (c + 1) * PER_SHARD]
            )
        return {GEN_SWAP_MEASURE: ctx.gen_measure, "mix.overlay.rationale": ctx.rationale}
    assert ctx.exposure is not None
    _write_json(d / "exposure.json", ctx.exposure)
    return {}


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
    assert ctx.key is not None and ctx.body is not None and ctx.params is not None
    from .cli import _peak_rss_mb, engine_versions, test_knobs  # noqa: PLC0415

    knobs = test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, ctx.key, ctx.hit)
        return {role: ctx.hit.relative_to(out).as_posix(), "cached": {role: True}}
    if command == APPLY and (msg := RSN.unmet_message(ctx.rationale or {})) is not None:
        raise Fail("share_unmet", f"[mix.rationale_share] 처리군 혼합 {msg}")
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    meas: dict[str, Any] = {
        **_write_content(ctx, w.path),
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.test_knobs": knobs,
    }
    M.write_resolved_config(w.path, body=ctx.body)
    probs = postcheck(w.path, out=out, measures=meas, params_raw=ctx.body["params"])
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
    _write_json(w.path / M.MEASURES_NAME, meas)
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
        params_ignored={k: getattr(ctx.params, k) for k in CACHE_IGNORE},
    )
    final = w.commit(
        {
            "contract_version": SWAP_CONTRACT_VERSION,
            "resumed_from": None,
            "derivation_key": ctx.key,
            "name": name,
            "type": OUT_TYPE[command],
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
            "tokenizer_line": ctx.tokenizer_line,
            "chat_line": None,
            # 계획·노출 보고는 글이 없음(id·수만) — 입력 권리 가운데 가장 좁은 것(되돌려 쓸 때 넓히지 않게). 처리군 혼합도 같은 규칙
            "rights": A.rights_min(
                [x.manifest.get("rights") or {} for x in ctx.inputs if x.role in ("base", "gen_swap", "treatment")]
                or [x.manifest.get("rights") or {} for x in ctx.inputs]
            ),
            "measures": M.MEASURES_NAME,
        }
    )
    if post := postcheck(final, out=out):
        print(f"{TOOL}: 경고 — commit 뒤 재검사 실패 {post[:3]}", file=sys.stderr)
    if knobs is None:
        K.record(out, ctx.key, final)
    return {role: final.relative_to(out).as_posix(), "cached": {role: False}}


# ───────────────────────────── 사후 검사 ─────────────────────────────


def _reload(command: str, raw: Mapping[str, Any], out: Path) -> tuple[Ctx | None, list[str]]:
    """본문 params 로 입력을 다시 적재(사후 다시 셈의 재료) — 검사 셈은 시작 전 검사와 같은 함수."""
    f: list[checks.Finding] = []
    ctx = Ctx(command=command)
    p = _validate(command, raw, f)
    if p is None:
        return None, [x.message for x in f]
    ctx.params = p
    _load_all(ctx, out, f)
    if command == PLAN:
        ctx.lst = NF.load(out, p.leak_list, f)
    if command in (PLAN, APPLY) and not f:
        _tokenizer(ctx, f)
    bad = [x.message for x in f if x.item != "upstream.revoked"]
    return (None if bad else ctx), bad


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
) -> list[tuple[str, str]]:
    """types mix_swap_plan·mix_swap_exposure checks · swap-apply(mixed) 의 mix.swap_applied 등 + 공통(artifact.* · manifest.files_sha256 · mix.no_absolute_paths)."""
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    probs: list[tuple[str, str]] = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    probs += [("artifact.resolved_config", x) for x in M.check_resolved_body(body)]
    command = body.get("command")
    if body.get("tool") != TOOL or command not in COMMANDS or body.get("role") != ROLE[command]:
        return [
            *probs,
            (
                "artifact.resolved_config",
                f"본문 tool·role·command = {body.get('tool')}·{body.get('role')}·{command}",
            ),
        ]
    if body.get("contract_version") != SWAP_CONTRACT_VERSION:
        probs.append(("artifact.resolved_config", f"본문 contract_version {body.get('contract_version')} ≠ {SWAP_CONTRACT_VERSION}"))
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    if set(meas) != MEASURES[command]:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ {command} 가 내는 이름: 빠짐 {sorted(MEASURES[command] - set(meas))}, 남음 {sorted(set(meas) - MEASURES[command])}",
            )
        )
    if mf is not None:
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
        rec = {
            e.get("path"): e.get("sha256") for e in mf.get("files") or [] if isinstance(e, Mapping)
        }
        now = {e["path"]: e["sha256"] for e in M.file_entries(d)}
        if not mf.get("files") or rec != now:
            probs.append(("manifest.files_sha256", "files[] 의 sha256 이 비었거나 디스크와 다름"))
    have = set(A.content_paths(d))
    ctx, bad = _reload(command, raw, out)
    if command == PLAN:
        probs += _plan_post(d, have, meas, ctx, bad, out)
    elif command == APPLY:
        probs += _apply_post(d, have, meas, ctx, bad)
    else:
        probs += _exposure_post(d, have, ctx, bad, out)
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("mix.no_absolute_paths", x) for x in checks._abs_problems(d, roots)]
    return probs


def plan_shape_problems(doc: Any, pairs: list[Any], map_rows: list[Any]) -> list[tuple[str, str]]:
    """plan.fields · plan.pairs_recount · plan.map_recount · plan.hashes_recount — 산출 파일만으로."""
    probs: list[tuple[str, str]] = []
    if not isinstance(doc, Mapping) or set(doc) != set(PLAN_KEYS):
        return [("plan.fields", f"plan.json 키 ≠ {list(PLAN_KEYS)}")]
    if doc.get("rule") != PLAN_RULE or doc.get("pre_status") not in PRE_STATUS:
        probs.append(("plan.fields", f"rule·pre_status = {doc.get('rule')}·{doc.get('pre_status')}"))
    rl, bs, gs = doc.get("rules"), doc.get("base"), doc.get("gen_swap")
    if not isinstance(rl, Mapping) or set(rl) != set(RULES_KEYS) or not all(isinstance(v, str) for v in rl.values()):
        probs.append(("plan.fields", f"rules 칸 ≠ {list(RULES_KEYS)}(규칙 이름 글)"))
    if (
        not isinstance(bs, Mapping) or set(bs) != set(BASE_KEYS) or not isinstance(bs.get("content_id"), str)
        or type(bs.get("records")) is not int or not isinstance(bs.get("all_records_ordered_sha256"), str)
    ):  # fmt: skip
        probs.append(("plan.fields", f"base 칸 ≠ {list(BASE_KEYS)}(content_id·해시 글 · records 정수)"))
    if not isinstance(gs, list) or not gs or not all(isinstance(c, str) for c in gs):
        probs.append(("plan.fields", "gen_swap = content_id 목록(비지 않음)이 아님"))
    st = doc.get("strata")
    if not isinstance(st, Mapping) or any(
        not isinstance(v, Mapping) or set(v) != set(STRATUM_KEYS) for v in st.values()
    ):
        return [*probs, ("plan.fields", f"strata 칸 ≠ {list(STRATUM_KEYS)}")]
    if not isinstance(doc.get("hashes"), Mapping) or set(doc["hashes"]) != set(HASH_KEYS):
        probs.append(("plan.fields", f"hashes 칸 ≠ {list(HASH_KEYS)}"))
        return probs
    bd, tt = doc.get("boundary"), doc.get("totals")
    if not isinstance(bd, Mapping) or set(bd) != set(BOUNDARY_KEYS) or not all(type(v) is int and v >= 0 for v in bd.values()):
        return [*probs, ("plan.fields", f"boundary 칸 ≠ {list(BOUNDARY_KEYS)}(0 이상 정수)")]
    if not isinstance(tt, Mapping) or set(tt) != set(TOTALS_KEYS):
        return [*probs, ("plan.fields", f"totals 칸 ≠ {list(TOTALS_KEYS)}")]
    if (doc["pre_status"] == "boundary_mismatch") != any(bd.values()):
        probs.append(("plan.fields", f"pre_status {doc['pre_status']} ↔ boundary {dict(bd)} 이 어긋남(셈이 0 이 아니면 boundary_mismatch)"))
    want_tt = {
        "strata": len(st), "strata_empty": sum(1 for v in st.values() if not v["n_s"]),
        **{k: sum(int(v[k]) for v in st.values()) for k in ("base_answer_line", "candidates", "leak_dropped", "n_s")},
    }  # fmt: skip
    if dict(tt) != want_tt:
        probs.append(("plan.pairs_recount", "totals ≠ strata 합계"))
    if any(not isinstance(r, Mapping) or set(r) != set(PAIR_KEYS) for r in pairs):
        return [*probs, ("plan.fields", f"pairs 줄 칸 ≠ {list(PAIR_KEYS)}")]
    if any(
        not isinstance(r, Mapping) or set(r) != set(MAP_KEYS) or r.get("place") not in PLACES
        for r in map_rows
    ):
        return [*probs, ("plan.fields", f"map 줄 칸 ≠ {list(MAP_KEYS)} 또는 place ∉ {list(PLACES)}")]
    n_s = sum(int(v["n_s"]) for v in st.values())
    s_ids = [r["out_id"] for r in pairs]
    in_ids = [r["in_id"] for r in pairs]
    if len(pairs) != n_s:
        probs.append(("plan.pairs_recount", f"짝 {len(pairs)} ≠ Σ n_s {n_s}"))
    if set(s_ids) & set(in_ids) or len(set(s_ids)) != len(s_ids) or len(set(in_ids)) != len(in_ids):
        probs.append(("plan.pairs_recount", "빠질 id·들어갈 id 가 겹치거나 중복"))
    per = Counter(r["stratum"] for r in pairs)
    for k, v in st.items():
        if per.get(k, 0) != v["n_s"]:
            probs.append(("plan.pairs_recount", f"층 {k}: 짝 {per.get(k, 0)} ≠ n_s {v['n_s']}"))
        ot = sum(r["out_tokens"] for r in pairs if r["stratum"] == k)
        it = sum(r["in_tokens"] for r in pairs if r["stratum"] == k)
        if (ot, it) != (v["s_tokens"], v["in_tokens"]):
            probs.append(("plan.pairs_recount", f"층 {k}: 짝 토큰 합 ≠ s_tokens·in_tokens"))
    if doc.get("strata_empty") != sum(1 for v in st.values() if not v["n_s"]):
        probs.append(("plan.pairs_recount", "strata_empty ≠ n_s 0 층 수"))
    if len(map_rows) != (doc.get("base") or {}).get("records"):
        probs.append(("plan.map_recount", f"map 줄 {len(map_rows)} ≠ 기준 기록 수 {(doc.get('base') or {}).get('records')}"))
    if sorted(r["id"] for r in map_rows if r["place"] == "s") != sorted(s_ids):
        probs.append(("plan.map_recount", "map 의 place s ≠ 짝의 빠질 id"))
    h = doc["hashes"]
    if h.get("s_ids_sha256") != NDB.ids_sha256(s_ids) or h.get("in_ids_sha256") != NDB.ids_sha256(in_ids):
        probs.append(("plan.hashes_recount", "s_ids_sha256·in_ids_sha256 ≠ 짝에서 다시 셈"))
    if h.get("shared_ids_sha256") != NDB.ids_sha256(r["id"] for r in map_rows if r["place"] != "s"):
        probs.append(("plan.hashes_recount", "shared_ids_sha256 ≠ map 에서 다시 셈"))
    return probs


def _plan_post(
    d: Path, have: set[str], meas: Mapping[str, Any], ctx: Ctx | None, bad: list[str], out: Path
) -> list[tuple[str, str]]:
    probs: list[tuple[str, str]] = []
    if extra := sorted(have - {*PLAN_FILES, M.RESOLVED_CONFIG_NAME}):
        probs.append(("layout.swap_plan", f"모르는 파일 {extra[:5]}"))
    if missing := sorted(set(PLAN_FILES) - have):
        return [*probs, ("layout.swap_plan", f"빠진 파일 {missing}")]
    try:
        doc, pairs, map_rows = read_plan(d)
    except (OSError, ValueError) as e:
        return [*probs, ("plan.fields", f"계획 파일을 읽지 못함: {e}")]
    probs += plan_shape_problems(doc, pairs, map_rows)
    if probs:
        return probs
    if ctx is None:
        return [("plan.recount", f"입력을 다시 읽지 못함: {bad[:2]}")]
    assert ctx.lst is not None
    try:
        again = compute_plan(
            ctx.params,
            ctx.one("base"),
            ctx.of("gen_swap"),
            ctx.lst,
            ctx.tok,
            ctx.one("tokenizer").manifest["content_id"],
            out,
        )
    except (OSError, ValueError) as e:
        return [("plan.recount", f"입력에서 계획을 다시 짓지 못함: {e}")]
    if again.doc != doc:
        diff = sorted(k for k in PLAN_KEYS if again.doc.get(k) != doc.get(k))
        probs.append(("plan.recount", f"plan.json ≠ 입력에서 다시 지은 계획(칸 {diff})"))
    if again.pairs != pairs:
        probs.append(("plan.recount", "pairs ≠ 입력에서 다시 지은 짝"))
    if again.map_rows != map_rows:
        probs.append(("plan.recount", "map ≠ 입력에서 다시 지은 id 표"))
    if meas.get(NDB.MEASURE) != again.tally.measure(ctx.lst):
        probs.append(("plan.recount", f"measure {NDB.MEASURE} ≠ 입력에서 다시 셈"))
    probs += [(NDB.RESIDUAL_CHECK, x) for x in NDB.measure_problems(meas.get(NDB.MEASURE), ctx.lst)]
    # mix.near_block_residual — 들어갈 기록을 같은 함수로 다시 보면 적중 0 · 대조 불가 0
    want = {r["in_id"] for r in pairs}
    recs = (r for x in ctx.of("gen_swap") for r in _recs(x.dir) if r.get("id") in want)
    n, hit, unsc = NDB.residual(NDB.Judge.of(ctx.lst), recs, "turns")
    if hit or unsc or n != len(want):
        probs.append((NDB.RESIDUAL_CHECK, f"들어갈 기록 {n}/{len(want)} 가운데 근접 지문 적중 {hit} · 대조 불가 {unsc}"))
    return probs


def _apply_post(
    d: Path, have: set[str], meas: Mapping[str, Any], ctx: Ctx | None, bad: list[str]
) -> list[tuple[str, str]]:
    probs: list[tuple[str, str]] = []
    shards = sorted(x for x in have if x.startswith("records/"))
    if not shards or shards != [f"records/shard_{i:06d}.jsonl.zst" for i in range(len(shards))]:
        probs.append(("layout.records_shards", f"records 샤드 {shards[:3]} 가 0 부터 연속이 아님"))
    if extra := sorted(have - {M.RESOLVED_CONFIG_NAME, *shards}):
        probs.append(("layout.records_shards", f"모르는 파일 {extra[:5]}"))
    got = list(iter_lines(d))
    seen: set[str] = set()
    for s in got:
        try:
            o = json.loads(s)
        except ValueError:
            probs.append(("jsonl.parse_utf8", s[:60]))
            continue
        why = SM.record_problems(o)
        if why is not None:
            probs.append((why, str(o.get("id"))[:80]))
            continue
        if o["id"] in seen:
            probs.append(("record.id_unique", o["id"]))
        seen.add(o["id"])
        if not nfc_ok(o):
            probs.append(("text.nfc", o["id"]))
        mx = (o.get("meta") or {}).get("mix") or {}
        rest = {k: v for k, v in mx.items() if k != "replay"} if mx.get("replay") is True else mx
        if (mp := SM._mixrec_problem({"meta": {"mix": rest}})) is not None:
            probs.append(("mixrec.fields", f"{o['id']}: {mp}"))
    if ctx is None:
        return [*probs, ("mix.swap_applied", f"입력을 다시 읽지 못함: {bad[:2]}")]
    px, bx = ctx.one(PLAN_IN), ctx.one("base")
    try:
        doc, pairs, _m = read_plan(px.dir)
        rows = list(treated_lines(bx.dir, pairs, ctx.of("gen_swap")))
    except (OSError, ValueError, KeyError) as e:
        return [*probs, ("mix.swap_applied", f"처리군 줄을 다시 짓지 못함: {e}")]
    want = [s for _o, s, _r in rows]
    if doc.get("pre_status") != "ok":
        probs.append(("mix.swap_applied", f"계획 pre_status {doc.get('pre_status')!r} 인데 산출이 있음"))
    if got != want:
        n_diff = sum(1 for a, b in zip(got, want, strict=False) if a != b) + abs(len(got) - len(want))
        probs.append(
            (
                "mix.swap_applied",
                f"처리군 줄 ≠ 기준 혼합에서 짝만 바꾼 줄(다른 줄 {n_diff} · 줄 수 {len(got)}/{len(want)}) — 순서·나머지 바이트가 같아야 함",
            )
        )
    gm = {
        "plan_content_id": px.manifest["content_id"],
        "base_content_id": bx.manifest["content_id"],
        "control_trained_content_id": ctx.one("control_trained").manifest["content_id"],
        "swapped": len(pairs),
        "records": len(want),
    }
    if meas.get(GEN_SWAP_MEASURE) != gm:
        probs.append(("mix.swap_applied", f"measure {GEN_SWAP_MEASURE} ≠ 입력에서 다시 셈"))
    rat = rationale_of(ctx.tok, [(o, r) for o, _s, r in rows], ctx.params.rationale_min_share)
    if meas.get("mix.overlay.rationale") != rat:
        probs.append(("mix.rationale_share", "measure mix.overlay.rationale ≠ 산출에서 다시 셈"))
    if (msg := RSN.unmet_message(rat)) is not None:
        probs.append(("mix.rationale_share", msg))
    return probs


def exposure_shape_problems(doc: Any) -> list[tuple[str, str]]:
    if not isinstance(doc, Mapping) or set(doc) != set(EXP_KEYS):
        return [("exposure.fields", f"exposure.json 키 ≠ {list(EXP_KEYS)}")]
    out: list[tuple[str, str]] = []
    if doc.get("rule") != EXP_RULE or doc.get("status") not in EXP_STATUS:
        out.append(("exposure.fields", f"rule·status = {doc.get('rule')}·{doc.get('status')}"))
    sh = doc.get("shared")
    if not isinstance(sh, Mapping) or set(sh) != {"both", "control_only", "treatment_only", "allowed_each", "compare_ids"}:
        out.append(("exposure.fields", "shared 칸 ≠ {both, control_only, treatment_only, allowed_each, compare_ids}"))
    elif set(sh.get("compare_ids") or {}) != {"both", "left_only", "right_only"}:
        out.append(("exposure.fields", "shared.compare_ids 칸 ≠ {both, left_only, right_only}"))
    st = doc.get("strata") if isinstance(doc.get("strata"), Mapping) else {}
    exposed = any(isinstance(v, Mapping) and v.get("excluded") is None for v in st.values())
    want = "not_comparable" if doc.get("reasons") else ("comparable" if exposed else "exposure_none")
    if doc.get("status") != want:
        out.append(("exposure.fields", f"status {doc.get('status')} ≠ {want} — 사유 있음 → not_comparable · 사유 없음·노출 없음 → exposure_none · 사유 없음·노출 있음 → comparable"))
    return out


def _exposure_post(
    d: Path, have: set[str], ctx: Ctx | None, bad: list[str], out: Path
) -> list[tuple[str, str]]:
    probs: list[tuple[str, str]] = []
    if have != {"exposure.json", M.RESOLVED_CONFIG_NAME}:
        probs.append(("layout.swap_exposure", f"파일 {sorted(have)[:5]} ≠ exposure.json"))
    try:
        doc = _json(d / "exposure.json")
    except (OSError, ValueError) as e:
        return [*probs, ("exposure.fields", f"exposure.json 을 읽지 못함: {e}")]
    probs += exposure_shape_problems(doc)
    if probs:
        return probs
    if ctx is None:
        return [("exposure.recount", f"입력을 다시 읽지 못함: {bad[:2]}")]
    f: list[checks.Finding] = []
    mat = link_findings(ctx, out, f)
    if mat is None:
        return [("exposure.recount", f"입력 잇기 실패: {[x.message for x in f][:2]}")]
    again = compute_exposure(
        ctx.one(PLAN_IN).manifest["content_id"],
        ctx.one("control_trained").manifest["content_id"],
        ctx.one("treatment_trained").manifest["content_id"],
        ctx.params.gen_swap_token_tol,
        mat,
    )
    if again != doc:
        diff = sorted(k for k in EXP_KEYS if again.get(k) != doc.get(k))
        probs.append(("exposure.recount", f"exposure.json ≠ 입력에서 다시 셈(칸 {diff})"))
    return probs
