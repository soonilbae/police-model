# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(M·K·A·T·R)
"""시작 전 검사(precheck)와 종료 검사(postcheck) — tool.toml [precheck].items·[[produces]].postcheck 의 이름 그대로.

precheck 는 시작 전 전수 조사(D2-0048): 실패를 모두 모아 돌려준다(앞 항목이 무너져 뒤 항목을 볼 수 없으면 거기서 멈춤).
postcheck 는 binidx 의 checks ∪ requires + 도구 고유 검사 — 통과해야만 manifest 를 쓴다.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import time
import uuid
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import zstandard
from pydantic import ValidationError

from . import TOOL, tokline
from . import artifacts as A
from . import binidx as B
from . import norm as N
from . import prepview as V
from . import rules as R
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .meaning import MEASURES_MEANING
from .params import IMPLEMENTED, OUTDATED, MixParams
from .shards import iter_shards, read_jsonl_zst
from .typechecks import (
    Problems,
    blocklist_problems,
    registry_problems,
    shard_layout,
    text_family_problems,
    tokenizer_problems,
    training_problems,
)

ROLE = "binidx"
OUT_TYPE = "binidx"
CPT = "cpt"
COUNT = "count"
SFT = "sft"
SFT_INSTRUCT = (
    "sft-instruct-start"  # 판 9 §31.4 — C 갈래 혼합 S_C(sft 와 같은 길·같은 measure 집합)
)
COUNT_ROLE = "census"
COUNT_OUT_TYPE = "token_census"
#: count 만 내는 measure(판 4, mix.md §14.6) — 나머지 이름은 cpt 와 같은 이름·뜻으로 둘 다 냄. 이름 목록의 정본은 tool.toml [measures].names
COUNT_ONLY_MEASURES = frozenset(
    {"mix.tokens_by_source", "mix.chars_per_token", "mix.count_ledger", "mix.count_workers"}
)
COUNT_SHARED_MEASURES = frozenset(
    {
        "mix.tokens_total",
        "mix.sample",
        "mix.extrapolated_full",
        "mix.wall_seconds",
        "mix.peak_rss_mb",
        "mix.test_knobs",
    }
)
TYPES = {
    "marks": "clean_marks",
    "corpus": "clean_text_jsonl",
    "derived": "training_jsonl",
    "registry": "id_registry",
    "blocklist": "blocklist",
    "tokenizer": "tokenizer_line",
}
TEXT_FAMILY = ("text_jsonl", "clean_text_jsonl", "synthetic_text_jsonl")
BLEND_FORMAT = "megatron-mmidx-1"
PHASE = "anneal"
RETOKENIZE_N = 32
#: 지시학습 타입 — cpt 의 derived 자리에서 거부(판 7 §19.4.4 inputs.instruction_types_excluded)
INSTRUCTION_TYPES = frozenset({"sft_jsonl", "synthetic_sft_jsonl", "mixed_training_jsonl"})
#: sft 만 내는 measure(판 7 §19.5) — cpt·count 의 measure 집합은 판 5 그대로(동결)
SFT_ONLY_MEASURES = frozenset(
    {
        "mix.shares",
        "mix.sft_buckets",
        "mix.sft_capacity",
        "mix.dropped_by_cap",
        "mix.long_response",
        "mix.evidence_tokens",
        "mix.sft_ledger",
        "mix.config_reads",
        "mix.exposure",
        "mix.eval_marked_residual",
        "mix.eval_similar",
        "mix.v01",
        "mix.blocklist_dropped_by_source",
        # 판 9(§31.8 — 회차 MX-rw): 구성(전체 기준)·재작성 받기·꼴 보고·갈래 표시
        "mix.sft_composition",
        "mix.rewrite",
        "mix.sft_forms",
        "mix.line",
        # 판 9 보강(§33 — 회차 MX-ps): 경찰 출제 법령 가상 몫
        "mix.police_statute",
        # 판 9 보강(§35 — D2-0654 ④): 평가 벤치 13 어절 겹침
        "mix.bench_overlap",
        # 거름 규칙 넷 sq-1(지시학습 원재료 감사 2026-11-25 §7 — sftfilter)
        "mix.sft_filters",
        # 회차 EX3 — 기출꼴 규칙판 경찰 몫 안 전부 먼저(D2-0695 [라])
        "mix.exam",
        # mix.md §41.5 — 출처별 수지 대사(1차 재점검 권고 5 · 회차 SFT-impl-B)
        "mix.sft_balance",
    }
)
SFT_SHARED_MEASURES = frozenset(
    {"mix.sample", "mix.extrapolated_full", "mix.wall_seconds", "mix.peak_rss_mb", "mix.test_knobs"}
)
SFT_MEASURES = (
    SFT_ONLY_MEASURES
    | SFT_SHARED_MEASURES
    | {
        "mix.block_material",
        "mix.blocklist_dropped_by_input_source",
    }
)  # 끝 둘 = 판 8 §26.4(BM1_MEASURES — 아래 정의와 같은 이름)
#: blend 만 내는 measure(판 7 §19.5 — M2)
BLEND_ONLY_MEASURES = frozenset(
    {
        "mix.blend_ledger",
        "mix.domain_epochs",
        "mix.qa_attach",
        "mix.replay_plan",
        "mix.phases",
        "mix.instruction_mix_status",
        "mix.rephrase",
        "mix.adequacy",  # 판 8 §27.5
        "mix.long_doc_tokens",  # 판 8 §27.8 ⑤(§21.4 ④)
        "mix.closed_book",  # 판 11 §38.4(닫힌 책 문답 cb-1)
    }
)
#: 판 8 §26.4 — 차단 재료(bm-1) measure 둘: sft·blend·rl 이 냄(동결 cpt·count 는 내지 않음)
BM1_MEASURES = frozenset({"mix.block_material", "mix.blocklist_dropped_by_input_source"})
BLEND_MEASURES = (
    BLEND_ONLY_MEASURES
    | {
        "mix.datasets",
        "mix.tokens_total",
        "mix.shares",
        "mix.config_reads",
        "mix.exposure",
        "mix.eval_marked_residual",
        "mix.eval_similar",
        "mix.v01",
        "mix.blocklist_dropped_by_source",
        "mix.blocklist_residual",  # binidx.exclusions_applied(types.toml — 소비자 cpt, D2-0576 ① — 회차 M5)
        "mix.blocklist_dropped",
        *BM1_MEASURES,
        *SFT_SHARED_MEASURES,
    }
)
#: 판 14(mix.md §46) blend measure 넷 — 그 파라미터를 준 run 만 냄(이름 → 파라미터). 안 준 run 의 measures 는 BLEND_MEASURES 그대로(판 11 바이트)
BLEND_V14_MEASURES: dict[str, str] = {
    "mix.relevance": "relevance",
    "mix.cross_dup": "cross_source_judgments",
    "mix.qa_anneal": "anneal_qa_share",
    "mix.qa_form_groups": "qa_form_group_caps",
}


def blend_measure_names(params: Mapping[str, Any]) -> frozenset[str]:
    """blend run 하나가 내는 measure 이름 — BLEND_MEASURES + 준 판 14 파라미터의 measure(본문 params 기준 — 안 준 것은 본문에서 빠져 있음)
    + 판 15 §54 근접 지문 차단을 켠 run 의 mix.near_block."""
    return (
        BLEND_MEASURES
        | {n for n, k in BLEND_V14_MEASURES.items() if params.get(k) is not None}
        | (NDB_MEASURES if params.get("near_block") else frozenset())
    )


#: 판 15 §54.4 — 근접 지문 차단 measure(near_block 을 켠 sft·sft-instruct-start·blend-relevance·rl run · allow_ids 를 받은 sft-overlay · near-allow)
NDB_MEASURES = frozenset({"mix.near_block"})
#: rl 만 내는 measure(판 7 §19.5 — M3) — rl 이 내는 전체 집합은 rlmix.RL_MEASURES
RL_ONLY_MEASURES = frozenset({"mix.rl_ledger", "mix.rl_tasks", "mix.rl_pairs", "mix.rl_abstention"})
#: 판 12(§42 — 회차 MX-ov) sft-pick·sft-overlay 만 내는 measure(두 명령의 전체 집합은 ovmix.PICK_MEASURES·OVERLAY_MEASURES)
OV_ONLY_MEASURES = frozenset(
    {"mix.pick", "mix.overlay", "mix.general_profile", "mix.self_gen", "mix.overlay.rationale"}
)  # mix.overlay.rationale = 판 15 §52.2(sft-overlay 풀이 몫 rsn-share-1)
#: 판 16 §55.2(회차 MX-qg) — swap-apply 만 내는 measure(세 교체 명령의 전체 집합은 swapmix.MEASURES)
SWAP_ONLY_MEASURES = frozenset({"mix.gen_swap"})
CPT_MEASURES = (
    frozenset(MEASURES_MEANING["names"])
    - SWAP_ONLY_MEASURES
    - OV_ONLY_MEASURES
    - COUNT_ONLY_MEASURES
    - SFT_ONLY_MEASURES
    - BLEND_ONLY_MEASURES
    - RL_ONLY_MEASURES
    - BM1_MEASURES
    - frozenset(BLEND_V14_MEASURES)
    - NDB_MEASURES
)
BLEND = "blend"
#: 판 14 §46.10 ①(Q-rel-1 답): 과목 관련성 재배합 시범 — blend 와 같은 길(blendmix)·같은 산출 타입(binidx), 판 14 네 파라미터 전용
BLEND_REL = "blend-relevance"
BLEND_COMMANDS = (BLEND, BLEND_REL)
RL = "rl"
#: 판 12(mix.md §42 — N3 응답 분포 축): 지시학습 혼합의 몫 표본 · 응답 덧씌움 + 되새김(ovmix)
OV_COMMANDS = ("sft-pick", "sft-overlay")
#: 판 15(mix.md §54.3): 두 교사 갈래 공통 허용 기록 집합(nearallow — 산출 near_allow_ids)
NEAR_ALLOW = "near-allow"
#: 판 16 §55.2(회차 MX-qg) — 지시학습 교체 갈래 명령 셋
SWAP_COMMANDS = ("swap-plan", "swap-apply", "swap-exposure")
COUNT_MEASURES = COUNT_SHARED_MEASURES | COUNT_ONLY_MEASURES


@dataclass
class Finding:
    item: str
    error: str
    message: str


@dataclass
class Input:
    role: str
    index: int | None
    ref: Any
    dir: Path
    manifest: dict[str, Any]

    @property
    def key(self) -> str:
        return self.role if self.index is None else f"{self.role}[{self.index}]"

    @property
    def name(self) -> str:
        return str(self.manifest.get("name"))


@dataclass
class Ctx:
    params: MixParams | None = None
    inputs: list[Input] = field(default_factory=list)
    reg_units: list[dict[str, Any]] = field(default_factory=list)
    block_keys: set[str] = field(default_factory=set)
    block_head: dict[str, Any] | None = None
    audit: dict[str, Any] | None = None
    tok_dir: Path | None = None
    tokenizer_line: str | None = None
    # 문서 머리 BOS 접두(판 5, D2-0419) — tokenizer.json 에서 ckpt 와 같은 규칙으로(bos_prefix_ids)
    bos_prefix: list[int] | None = None
    lineage: dict[str, dict[str, dict[str, Any]]] = field(
        default_factory=dict
    )  # derived 키 → 원천 문서 표
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None
    marks: V.Marks | None = None

    def of(self, role: str) -> list[Input]:
        return [x for x in self.inputs if x.role == role]

    def one(self, role: str) -> Input:
        return self.of(role)[0]

    @property
    def exclude_doc(self) -> set[str]:
        return {u["doc_id"] for u in self.reg_units if u.get("train_policy") == "exclude_doc"}

    @property
    def exclude_item(self) -> set[tuple[str, Any]]:
        return {(u["doc_id"], u["item_key"]) for u in self.reg_units if u.get("kind") == "item"}


def _load(out: Path, role: str, index: int | None, ref: Any, f: list[Finding]) -> Input | None:
    label = role if index is None else f"{role}[{index}]"
    try:
        d = A.art_dir(out, ref.path)
        m = M.read_manifest(d) if d.is_dir() else None
    except (ValueError, M.ManifestError, OSError) as e:
        f.append(Finding("inputs.manifest", "input_missing", f"{label}: {e}"))
        return None
    if m is None:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{label}: 산출물이 없다({ref.path} — manifest 없음)",
            )
        )
        return None
    if m.get("content_id") != ref.content_id:
        f.append(
            Finding("inputs.manifest", "input_missing", f"{label}: content_id 가 파라미터와 다르다")
        )
        return None
    if role == "derived" and m.get("type") in INSTRUCTION_TYPES:
        # 판 7 §19.4.4(trainset.md §1.3 ④·§15 ③): 지시학습 레코드는 사전학습 문답 자리에 넣지 않음 — spine 의 is_a 가 통과시켜도 여기서 막음
        f.append(
            Finding(
                "inputs.instruction_types_excluded",
                "input_invalid",
                f"{label}({m.get('name')}): 타입 {m.get('type')!r} 은 지시학습 레코드라 사전학습 문답 자리(derived)에 넣을 수 없음",
            )
        )
        return None
    if m.get("type") != TYPES[role]:
        f.append(
            Finding(
                "inputs.manifest",
                "input_missing",
                f"{label}: 타입 {m.get('type')!r} ≠ 선언 {TYPES[role]!r}",
            )
        )
        return None
    return Input(role, index, ref, d, m)


def _parent_dirs(out: Path, m: Mapping[str, Any]) -> list[tuple[str, Path | None, dict[str, Any]]]:
    rows = []
    for p in m.get("parents") or []:
        d = A.find_dir(out, p["content_id"])
        rows.append((p["role"], d, (M.read_manifest(d) or {}) if d is not None else {}))
    return rows


def lineage_docs(
    out: Path, m: Mapping[str, Any], marks: V.Marks | None = None
) -> dict[str, dict[str, Any]] | None:
    """training_jsonl 의 text 계열 parent 문서 표 {id: {exclude_reason, doc_role}}(없으면 None)."""
    found = None
    for _role, d, pm in _parent_dirs(out, m):
        if d is None or pm.get("type") not in TEXT_FAMILY:
            continue
        found = found or {}
        if pm.get("type") == "clean_text_jsonl":
            V.require_marks(pm, marks, pm["content_id"])
        original = {r["id"]: r for r in iter_shards(d / "documents")}
        views = (
            V.documents(d, pm["content_id"], marks, train=True)
            if marks is not None
            else original.values()
        )
        for r in views:
            ex = (
                (r.get("labels") or {}).get("exclude_reason")
                if "labels" in r
                else (r["metadata"].get("triage") or {}).get("exclude_reason")
            )
            found[r["id"]] = {
                "exclude_reason": (original[r["id"]].get("labels") or {}).get("exclude_reason"),
                "prep_excluded": ex is not None or r["text"] != original[r["id"]]["text"],
                "prep_events": r.get("_prep_events") or {},
                "doc_role": r["metadata"].get("doc_role", "corpus"),
            }
    return found


def parent_registry_units(out: Path, m: Mapping[str, Any]) -> list[dict[str, Any]] | None:
    for _role, d, pm in _parent_dirs(out, m):
        if d is not None and pm.get("type") == "id_registry":
            return registry_problems(d)[2]
    return None


def load_inputs(raw: Mapping[str, Any], out: Path, f: list[Finding], *, command: str = CPT) -> Ctx:
    """`command` = cpt(기본 — derived·blocklist 를 받음) | count(판 4 §14 — corpus·registry·tokenizer·marks 만, derived·blocklist 는 거부)."""
    ctx = Ctx()
    for k in sorted(set(raw) & set(OUTDATED)):
        f.append(Finding("params.outdated", "param_invalid", f"없어진 키 {k!r} — {OUTDATED[k]}"))
    try:
        p = MixParams.model_validate(dict(raw))
    except ValidationError as e:
        for x in e.errors(include_url=False):
            role = str(x["loc"][0]) if x["loc"] else ""
            if x["type"] in ("missing", "too_short") and role in TYPES:
                f.append(Finding("inputs.manifest", "input_missing", f"필수 입력 {role} 이 없다"))
            else:
                f.append(
                    Finding(
                        "params.schema",
                        "param_invalid",
                        f"{'.'.join(map(str, x['loc']))}: {x['msg']}",
                    )
                )
        f.sort(key=lambda x: x.error != "input_missing")
        return ctx
    if command == CPT and p.blocklist is None:
        f.append(Finding("inputs.manifest", "input_missing", "필수 입력 blocklist 이 없다"))
        return ctx
    ctx.params = p
    if command == COUNT and (p.derived or p.blocklist is not None):
        f.append(
            Finding(
                "params.schema",
                "param_invalid",
                "count 는 derived·blocklist 를 받지 않음(원문 코퍼스의 토큰만 셈 — 과제·차단목록은 cpt 의 입력, mix.md §14.1)",
            )
        )
    if command == COUNT and p.doc_sample_share < 1.0:
        f.append(
            Finding(
                "params.schema",
                "param_invalid",
                "count 는 doc_sample_share 를 받지 않음(1.0 만 — 토큰 census 는 표집 전 전체 코퍼스의 셈이고, 표집한 집합의 토큰 수는 같은 값을 준 cpt 의 mix.tokens_total 이 냄, mix.md §16)",
            )
        )
    for k, allowed in IMPLEMENTED.items():
        if getattr(p, k) not in allowed:
            f.append(
                Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"{k} = {getattr(p, k)!r} 은 이 판에서 구현되지 않았습니다(구현된 값: {allowed})",
                )
            )
    for role in ("corpus", "derived") if command == CPT else ("corpus",):
        for i, ref in enumerate(getattr(p, role)):
            if (x := _load(out, role, i, ref, f)) is not None:
                ctx.inputs.append(x)
    for role in (
        ("registry", "blocklist", "tokenizer") if command == CPT else ("registry", "tokenizer")
    ):
        if (x := _load(out, role, None, getattr(p, role), f)) is not None:
            ctx.inputs.append(x)
    if p.marks is not None and (x := _load(out, "marks", None, p.marks, f)) is not None:
        ctx.inputs.append(x)
        try:
            ctx.marks = V.Marks.read(x.dir)
        except (OSError, ValueError, KeyError, TypeError) as e:
            f.append(Finding("inputs.boundary_recheck", "input_invalid", str(e)))
    for x in ctx.of("corpus"):
        try:
            V.require_marks(x.manifest, ctx.marks, x.manifest["content_id"])
        except ValueError as e:
            f.append(Finding("inputs.boundary_recheck", "input_invalid", str(e)))
    return ctx


def _sample_problem(m: Mapping[str, Any], d: Path, *, consumer_is_sample: bool) -> str | None:
    """inputs.not_sample — 판정은 spine 공용 규칙(manifest.is_sample_artifact), 문구는 이 도구의 표본 옵션 `--limit`(공통 §A5, D2-0191 ①)."""
    if consumer_is_sample or not M.is_sample_artifact(m, d):
        return None
    name = m.get("name") or d
    return (
        f"입력 `{name}` 은 표본 실행(`--limit`)으로 만든 것이라 전체 실행의 입력이 될 수 없습니다"
    )


#: 토크나이저 산출 audit 의 선택 칸(ckpt 봉인 예외 D2-0716 ② — 채팅 틀 머리에서 접두를 얻은 지시 모델일 때만 ckpt 가 씀)
AUDIT_BOS_PREFIX_KEY = "bos_prefix"
BOS_SOURCE_TEMPLATE = "chat_template_head"


def bos_prefix_ids(tok_art: Path) -> list[int]:
    """문서 머리 BOS 접두 — ckpt 「BOS 규칙」과 같은 두 단계 규칙(docs/tools/mix.md §15.8 규칙 1~3, ckpt.md §14.8). 인자 = 토크나이저 **산출 디렉터리**.

    1. E = `<산출>/tokenizer/tokenizer.json` 으로 빈 문자열을 특수 토큰 포함 인코딩. E 가 비지 않으면 E(이때 audit 에 `bos_prefix` 칸이 있으면 어긋난 기록 — 결함).
    2. E 가 비고 `<산출>/tokenizer-audit.json` 에 `bos_prefix = {prefix_ids, source: "chat_template_head"}` 가 있으면 그 `prefix_ids` — 받기 전에
       비지 않은 정수 목록·원소 모두 = tokenizer_config.json `bos_token` 의 id·그 id 가 tokenizer.json added_tokens 의 특수 토큰인지 확인.
    3. 칸이 없으면 E.
    틀은 렌더하지 않음(jinja2·transformers 없음 — 틀 대조는 생산자 ckpt postcheck 몫). 결함은 ValueError(부르는 곳이 검사 이름의 결함으로 바꿈). 계열 분기 없음.
    값은 ckpt 가 반입 때 `checkpoint.json bos.prefix_ids` 에 적은 값과 같아야 cpt precheck `edges.bos_prefix` 가 통과."""
    from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리(공통 §A8)

    art = Path(tok_art)
    tok = Tokenizer.from_file(str(art / "tokenizer" / "tokenizer.json"))
    empty = [int(i) for i in tok.encode("", add_special_tokens=True).ids]
    audit = json.loads((art / "tokenizer-audit.json").read_text(encoding="utf-8"))
    if not isinstance(audit, dict) or AUDIT_BOS_PREFIX_KEY not in audit:
        return empty
    rec = audit[AUDIT_BOS_PREFIX_KEY]
    if empty:
        raise ValueError(
            f"빈 문자열 인코딩 {empty} 이 비지 않은데 tokenizer-audit.json 에 {AUDIT_BOS_PREFIX_KEY} 칸이 있음(어긋난 기록): {rec!r}"
        )
    ids = rec.get("prefix_ids") if isinstance(rec, dict) else None
    if not (
        isinstance(rec, dict)
        and set(rec) == {"prefix_ids", "source"}
        and rec["source"] == BOS_SOURCE_TEMPLATE
        and isinstance(ids, list)
        and ids
        and all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
    ):
        raise ValueError(
            f"tokenizer-audit.json {AUDIT_BOS_PREFIX_KEY} 칸이 {{prefix_ids(비지 않은 정수 목록), source: {BOS_SOURCE_TEMPLATE!r}}} 꼴이 아님: {rec!r}"
        )
    cfg = json.loads((art / "tokenizer" / "tokenizer_config.json").read_text(encoding="utf-8"))
    bos = cfg.get("bos_token") if isinstance(cfg, dict) else None
    if isinstance(bos, dict):
        bos = bos.get("content")
    b = tok.token_to_id(bos) if isinstance(bos, str) and bos else None
    tj = json.loads((art / "tokenizer" / "tokenizer.json").read_text(encoding="utf-8"))
    special = {
        int(a["id"])
        for a in (tj.get("added_tokens") or [])
        if isinstance(a, dict) and a.get("special") is True and isinstance(a.get("id"), int)
    }
    if b is None or b not in special or any(i != b for i in ids):
        raise ValueError(
            f"tokenizer-audit.json {AUDIT_BOS_PREFIX_KEY}.prefix_ids {ids} 가 이 토크나이저의 BOS 특수 토큰"
            f"(tokenizer_config.json bos_token {bos!r} → id {b}, 특수 토큰 {b in special if b is not None else False}) 이 아님"
        )
    return [int(i) for i in ids]


def _tokenizer_findings(ctx: Ctx, f: list[Finding]) -> None:
    """tokenizer 입력의 경계(`tokenizer.*`)·`tokenizer.probes_match`·doc_sep_id — cpt 와 count 가 같은 줄을 부름."""
    tk = ctx.one("tokenizer")
    ctx.tok_dir = tk.dir / "tokenizer"
    ctx.tokenizer_line = tk.manifest.get("tokenizer_line")
    probs, ctx.audit = tokenizer_problems(tk.dir, ctx.tokenizer_line, tokline)
    tok_findings = [
        Finding("inputs.boundary_recheck", "input_invalid", f"tokenizer {n}: {m}") for n, m in probs
    ]
    pm: list[str] = []
    if ctx.audit is not None:
        try:
            pm = tokline.probes_match_problems(ctx.tok_dir, ctx.audit)
        except ImportError as e:
            pm = [f"tokenizer.probes_match: tokenizers 라이브러리를 불러오지 못함 — {e}"]
        except (OSError, ValueError, Exception) as e:  # noqa: BLE001 — 파일 꼴이 깨져도 판 대조 실패로 보고
            pm = [f"tokenizer.probes_match: 토크나이저를 읽지 못함 — {e}"]
        f += [Finding("tokenizer.probes_match", "edges_tokenizer_mismatch", m) for m in pm]
    if (
        pm
    ):  # probe 인코딩이 다르면 line 재계산도 함께 어긋남 — 원인 하나(라이브러리 판)로 보고(MX-06)
        tok_findings = [
            x
            for x in tok_findings
            if not (
                "tokenizer.line_recomputes" in x.message
                and ("probe" in x.message or "다시 계산한 line" in x.message)
            )
        ]
    f += tok_findings
    if ctx.audit is not None and not pm:
        try:
            ctx.bos_prefix = bos_prefix_ids(tk.dir)
        except Exception as e:  # noqa: BLE001 — 파일 꼴이 깨져도 입력 결함으로 보고(tokenizers 는 Exception 만 던짐)
            f.append(
                Finding(
                    "inputs.boundary_recheck",
                    "input_invalid",
                    f"tokenizer 에서 BOS 접두(빈 문자열의 특수 토큰 포함 인코딩)를 얻지 못함: {e}",
                )
            )
    if ctx.audit is not None and not isinstance(ctx.audit.get("doc_sep_id"), int):
        f.append(
            Finding(
                "inputs.boundary_recheck",
                "input_invalid",
                "tokenizer audit 의 doc_sep_id(문서 구분 토큰)가 정수가 아님 — ckpt 판이 doc_sep_id 를 적기 전 산출물이면 ckpt import 를 다시 돌립니다",
            )
        )


def _output_findings(ctx: Ctx, f: list[Finding], out: Path, key_of: Any) -> None:
    """`output.dir_writable`·`output.by_key`(같은 열쇠의 완성본 재사용) — cpt 와 count 가 같은 줄을 부름."""
    try:
        out.mkdir(parents=True, exist_ok=True)
        probe = out / f"{M.TMP_DIR_PREFIX}{uuid.uuid4().hex}"
        probe.mkdir()
        probe.rmdir()
    except OSError as e:
        f.append(
            Finding("output.dir_writable", "output_not_writable", f"출력 루트에 쓸 수 없다: {e}")
        )
    if key_of is not None and not f:
        ctx.key, ctx.body = key_of(ctx)
        hit, _how = K.lookup(out, ctx.key, tool=TOOL, name=key_of.name)
        if hit is not None:
            vp = M.verify_dir(hit)
            if vp:
                f.append(
                    Finding(
                        "output.by_key",
                        "artifact_check_failed",
                        f"재사용하려던 완성본 {hit.name} 이 manifest 와 다르다: {vp[:3]}",
                    )
                )
            else:
                ctx.hit = hit


def precheck(
    raw_params: Mapping[str, Any], out: Path, *, key_of: Any = None, command: str = CPT
) -> tuple[list[Finding], Ctx]:
    if command == COUNT:
        return precheck_count(raw_params, out, key_of=key_of)
    if command in (SFT, SFT_INSTRUCT):
        from . import sftmix  # noqa: PLC0415 — sftmix 가 이 모듈을 불러옴(순환 방지)

        return sftmix.precheck(raw_params, out, key_of=key_of, command=command)  # type: ignore[return-value]
    if command in OV_COMMANDS:  # 판 12 §42 — sft-pick·sft-overlay
        from . import ovmix  # noqa: PLC0415 — ovmix 가 이 모듈을 불러옴(순환 방지)

        return ovmix.precheck(raw_params, out, key_of=key_of, command=command)  # type: ignore[return-value]
    if command in BLEND_COMMANDS:
        from . import blendmix  # noqa: PLC0415 — blendmix 가 이 모듈을 불러옴(순환 방지)

        return blendmix.precheck(raw_params, out, key_of=key_of, command=command)  # type: ignore[return-value]
    if command == RL:
        from . import rlmix  # noqa: PLC0415 — rlmix 가 이 모듈을 불러옴(순환 방지)

        return rlmix.precheck(raw_params, out, key_of=key_of)  # type: ignore[return-value]
    if command == NEAR_ALLOW:  # 판 15 §54.3
        from . import nearallow  # noqa: PLC0415 — nearallow 가 이 모듈을 불러옴(순환 방지)

        return nearallow.precheck(raw_params, out, key_of=key_of)  # type: ignore[return-value]
    if command in SWAP_COMMANDS:  # 판 16 §55.2
        from . import swapmix  # noqa: PLC0415 — swapmix 가 이 모듈을 불러옴(순환 방지)

        return swapmix.precheck(raw_params, out, key_of=key_of, command=command)  # type: ignore[return-value]
    f: list[Finding] = []
    out = Path(out)
    ctx = load_inputs(raw_params, out, f)
    p = ctx.params
    if p is None:
        return f, ctx
    for x in ctx.inputs:
        try:
            why = _sample_problem(x.manifest, x.dir, consumer_is_sample=p.limit is not None)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(Finding("inputs.not_sample", "input_is_sample", f"{x.key}: {why}"))
    if len(ctx.inputs) != len(p.corpus) + len(p.derived) + 3 + int(p.marks is not None):
        return f, ctx
    names = [x.name for x in ctx.inputs if x.role in ("corpus", "derived")]
    for n in sorted({n for n in names if names.count(n) > 1 or not R.dataset_ok(n)}):
        f.append(
            Finding(
                "inputs.boundary_recheck",
                "input_invalid",
                f"데이터셋 이름 {n!r} 가 겹치거나 [a-z0-9][a-z0-9_-]* 꼴이 아님(입력 산출물 이름 = 데이터셋 이름)",
            )
        )
    # 입력 경계 검사(types checks ∪ requires)
    reg = ctx.one("registry")
    probs, _head, ctx.reg_units = registry_problems(reg.dir)
    f += [
        Finding("inputs.boundary_recheck", "input_invalid", f"registry {n}: {m}") for n, m in probs
    ]
    bl = ctx.one("blocklist")
    probs, ctx.block_head, derived_rows = blocklist_problems(bl.dir, N.KNOWN_NORMS)
    for n, m in probs:
        item = (
            "inputs.blocklist_norm" if n == "blocklist.norm_declared" else "inputs.boundary_recheck"
        )
        f.append(Finding(item, "input_invalid", f"blocklist {n}: {m}"))
    ctx.block_keys = {str(r["key"]) for r in derived_rows}
    # inputs.title_coverage(판 2, mix.md §13.1-6) — 제목 열쇠 줄이 있는데 제목을 안 싣는 학습 과제 입력이면 그 열쇠가 조용히 0 이 됨
    if any(r.get("kind") == "title_answer" for r in derived_rows):
        for x in ctx.of("derived"):
            try:
                has = isinstance(A.read_measures(x.dir).get("derive.titles"), Mapping)
            except (OSError, ValueError) as e:
                f.append(
                    Finding(
                        "inputs.title_coverage",
                        "input_invalid",
                        f"{x.key}: measures 를 읽지 못함 — {e}",
                    )
                )
                continue
            if not has:
                f.append(
                    Finding(
                        "inputs.title_coverage",
                        "input_invalid",
                        f"{x.key}({x.name}): 차단목록에 title_answer 줄이 있는데 이 학습 과제 산출물의 measures 에 "
                        "derive.titles 가 없음 — 제목을 싣지 않는 derive 판(판 1)이 만든 것이라 제목 열쇠가 걸리지 않음",
                    )
                )
    _tokenizer_findings(ctx, f)
    for x in ctx.of("corpus"):
        cp = A.resolved_params(x.dir)
        tdir = A.art_dir(out, cp["text"]["path"]) if isinstance(cp.get("text"), Mapping) else None
        id_fields = (
            A.resolved_params(tdir).get("id_fields") if tdir is not None and tdir.is_dir() else None
        )
        for n, m in text_family_problems(
            x.dir, clean=True, id_fields=id_fields, clean_params=cp, measures=A.read_measures(x.dir)
        ):
            f.append(Finding("inputs.boundary_recheck", "input_invalid", f"{x.key} {n}: {m}"))
    for x in ctx.of("derived"):
        try:
            lin = lineage_docs(out, x.manifest, ctx.marks)
        except (ValueError, OSError, KeyError, TypeError) as e:
            f.append(Finding("inputs.boundary_recheck", "input_invalid", str(e)))
            lin = None
        ctx.lineage[x.key] = lin or {}
        probs, _recs = training_problems(
            x.dir, reg_units=parent_registry_units(out, x.manifest), lineage_docs=lin
        )
        f += [
            Finding("inputs.boundary_recheck", "input_invalid", f"{x.key} {n}: {m}")
            for n, m in probs
        ]
    # 같은 보존 판(registry)
    want = reg.manifest["content_id"]
    for x in [*ctx.of("corpus"), *ctx.of("derived"), bl]:
        regs = [
            pp["content_id"]
            for pp in x.manifest.get("parents") or []
            if pp.get("role") == "registry"
        ]
        if regs != [want]:
            f.append(
                Finding(
                    "inputs.registry_same",
                    "input_invalid",
                    f"{x.key}: parent registry {regs} ≠ 이 실행의 registry {want} — 정제·파생·차단목록이 같은 보존 판이어야 함",
                )
            )
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(Finding("upstream.revoked", "upstream_revoked", msg))
    for x in [*ctx.of("corpus"), *ctx.of("derived")]:
        if (x.manifest.get("rights") or {}).get("train", "deny") == "deny":
            f.append(
                Finding(
                    "rights.train_allowed",
                    "rights_action_denied",
                    f"{x.key}({x.name}): rights.train = deny",
                )
            )
    _output_findings(ctx, f, out, key_of)
    return f, ctx


def precheck_count(
    raw_params: Mapping[str, Any], out: Path, *, key_of: Any = None
) -> tuple[list[Finding], Ctx]:
    """`count`(판 4, mix.md §14.2)의 시작 전 전수 조사 — cpt 의 precheck 에서 과제·차단목록 몫을 뺀 것.

    입력 경계는 **가벼운 재검사**: 입력 manifest·타입·content_id·표본 여부·샤드 번호 빈칸·registry·tokenizer·marks 덮음·같은 보존 판·철회·권리.
    문서마다 보는 검사(`text_family_problems` — 샤드를 통째로 메모리에 올림)는 전체 규모(9.3M 문서)에서 못 하므로, 문서 필수 칸·id 순서는
    일꾼이 샤드를 읽으며 확인(`census.shard_row` → 부모가 샤드 경계 순서까지 대조) — 문서 규칙 전수(nfc·방언·속성 구간)는 생산자 postcheck 가 이미 했음."""
    f: list[Finding] = []
    out = Path(out)
    ctx = load_inputs(raw_params, out, f, command=COUNT)
    p = ctx.params
    if p is None:
        return f, ctx
    for x in ctx.inputs:
        try:
            why = _sample_problem(x.manifest, x.dir, consumer_is_sample=p.limit is not None)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(Finding("inputs.not_sample", "input_is_sample", f"{x.key}: {why}"))
    if len(ctx.inputs) != len(p.corpus) + 2 + int(p.marks is not None):
        return f, ctx
    names = [x.name for x in ctx.of("corpus")]
    for n in sorted({n for n in names if names.count(n) > 1 or not R.dataset_ok(n)}):
        f.append(
            Finding(
                "inputs.boundary_recheck",
                "input_invalid",
                f"입력 이름 {n!r} 가 겹치거나 [a-z0-9][a-z0-9_-]* 꼴이 아님(입력 산출물 이름 = census 의 입력 이름)",
            )
        )
    reg = ctx.one("registry")
    probs, _head, ctx.reg_units = registry_problems(reg.dir)
    f += [
        Finding("inputs.boundary_recheck", "input_invalid", f"registry {n}: {m}") for n, m in probs
    ]
    _tokenizer_findings(ctx, f)
    for x in ctx.of("corpus"):
        for msg in shard_layout(x.dir, "documents", allow_sidecars=True):
            f.append(
                Finding(
                    "inputs.boundary_recheck",
                    "input_invalid",
                    f"{x.key} layout.documents_shards: {msg}",
                )
            )
    want = reg.manifest["content_id"]
    for x in ctx.of("corpus"):
        regs = [
            pp["content_id"]
            for pp in x.manifest.get("parents") or []
            if pp.get("role") == "registry"
        ]
        if regs != [want]:
            f.append(
                Finding(
                    "inputs.registry_same",
                    "input_invalid",
                    f"{x.key}: parent registry {regs} ≠ 이 실행의 registry {want} — 정제가 같은 보존 판이어야 함",
                )
            )
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(Finding("upstream.revoked", "upstream_revoked", msg))
    for x in ctx.of("corpus"):
        if (x.manifest.get("rights") or {}).get("train", "deny") == "deny":
            f.append(
                Finding(
                    "rights.train_allowed",
                    "rights_action_denied",
                    f"{x.key}({x.name}): rights.train = deny",
                )
            )
    _output_findings(ctx, f, out, key_of)
    return f, ctx


# ───────────────────────────── 문서 흐름(실행·postcheck 공용) ─────────────────────────────


def corpus_uses_view(ctx: Ctx) -> bool:
    """정제 문서를 표시 뷰(`prepview.documents`)로 읽나 — marks 가 있거나 가상 값 비교 분기일 때. cpt 와 count 가 같은 판정을 씀."""
    assert ctx.params is not None
    return ctx.marks is not None or ctx.params.exclude_surrogate


def dataset_items(
    x: Input, ctx: Ctx, stats: dict[str, Any] | None = None
) -> tuple[list[tuple[str, str | None, str, str | None]], int]:
    """입력 하나의 문서 흐름 → ([(문서 id, 거름 사유 | None, 넣을 글, doc_role)], 표본 전 문서 수). 순서 = 문서 id 순.

    `stats` 를 주면 학습 과제 입력에 한해 채움(판 2): `block_kinds`(차단 적중 종류별 수 — Counter),
    `records`(표본 뒤 들어온 기록 수)·`with_title`(그중 meta.qa.title 이 있는 수) — 차단으로 빠지기 전 기준."""
    p = ctx.params
    assert p is not None
    allowed = R.allowed_roles(p.context_to_cpt)
    sub = "documents" if x.role == "corpus" else "records"
    # 표시 뷰가 추가한 제외 라벨보다 기존 원천/보존 목록의 사유를 우선한다.
    original_reasons = (
        {
            r["id"]: R.corpus_drop(r, allowed, ctx.exclude_doc, excluded_sources=p.excluded_sources)
            for r in iter_shards(x.dir / sub)
        }
        if x.role == "corpus" and corpus_uses_view(ctx)
        else {}
    )
    recs = (
        list(
            V.documents(
                x.dir,
                x.manifest["content_id"],
                ctx.marks,
                train=True,
                exclude_surrogate=p.exclude_surrogate,
            )
        )
        if x.role == "corpus" and corpus_uses_view(ctx)
        else list(iter_shards(x.dir / sub))
    )
    n_all = len(recs)
    if p.limit is not None and not A.is_sample(x.manifest, x.dir):
        keep = R.take_sample([r["id"] for r in recs], p.limit)
        recs = [r for r in recs if r["id"] in keep]
    out = []
    if stats is not None:
        stats["prep_view"] = V.diagnostics(recs)
    if x.role == "corpus":
        ex = ctx.exclude_doc
        for r in recs:
            why = R.corpus_reason(
                r,
                original_reasons.get(r["id"]),
                allowed,
                ex,
                excluded_sources=p.excluded_sources,
            )
            # 문서 표집(D2-0425) — 제외 규칙을 모두 통과한 문서에만 적용(제외가 먼저). 학습 과제(derived)는 표집하지 않음
            if why is None and R.doc_sampled_out(p.doc_sample_share, p.doc_sample_seed, r["id"]):
                why = R.DOC_SAMPLE
            out.append(
                (
                    r["id"],
                    why,
                    r["text"],
                    r["metadata"].get("doc_role", "corpus"),
                )
            )
    else:
        lin = ctx.lineage.get(x.key) or {}
        ex_doc, ex_item = ctx.exclude_doc, ctx.exclude_item
        kinds: Counter[str] = Counter()
        with_title = 0
        for r in recs:
            role = (lin.get(r["meta"]["source_doc_id"]) or {}).get("doc_role", "corpus")
            with_title += R.has_title(r)
            why, kind = R.derived_drop_kind(
                r,
                block=ctx.block_keys,
                exclude_doc=ex_doc,
                exclude_item=ex_item,
                src_role=role,
                allowed=allowed,
                excluded_sources=p.excluded_sources,
            )
            if (lin.get(r["meta"]["source_doc_id"]) or {}).get("prep_excluded"):
                why = why or "excluded_upstream"
            if kind is not None:
                kinds[kind] += 1
            mark = ctx.marks.get(x.manifest["content_id"], "record", r["id"]) if ctx.marks else None
            view = V.record_view(r, mark)
            if view is None:
                why = why or "excluded_upstream"
                view = r
            out.append((r["id"], why, R.plain_render(view), role))
        if stats is not None:
            stats["block_kinds"] = kinds
            stats["records"], stats["with_title"] = len(recs), with_title
    return out, n_all


# ───────────────────────────── postcheck ─────────────────────────────

_ABS = re.compile(r"(?<![\w<>.])/(?:home|DATA|tmp|raid|root|mnt|Users|var|opt|srv|data)/")


def _abs_problems(d: Path, roots: list[str]) -> list[str]:
    probs = []
    for rel, p in M.content_files(d):
        if rel.endswith(".bin") or rel.endswith(".idx"):
            continue
        data = p.read_bytes()
        if rel.endswith(".zst"):
            data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
        s = data.decode("utf-8", errors="replace")
        if any(r and r in s for r in roots) or _ABS.search(s):
            probs.append(f"{rel}: 절대경로가 있음")
    return probs


def _ledger_problems(led: Any, p_: MixParams | None = None) -> list[str]:
    """`p_` = 이 산출물의 파라미터 — 문서 표집이 켜졌으면(`doc_sample_share` < 1) 닫힌 사유 목록에 `doc_sample` 이 더해지고
    장부의 `doc_sample` 칸{share, seed}이 파라미터와 같아야 하며, 꺼졌으면 두 칸 모두 없어야 함(기본 산출물 바이트 불변)."""
    if not isinstance(led, Mapping) or not all(
        k in led for k in ("in", "out", "dropped", "by_input", "tokens")
    ):
        return [f"mix.ledger 꼴이 아님: {led!r}"]
    p = []
    sampling = p_ is not None and p_.doc_sample_share < 1.0
    reasons = R.drop_reasons(sampling)
    if set(led["dropped"]) != set(reasons):
        p.append(f"dropped 사유 {sorted(led['dropped'])} ≠ 닫힌 목록 {list(reasons)}")
    for k, v in led["by_input"].items():
        if set(v.get("dropped") or {}) != set(reasons):
            p.append(f"by_input.{k}: dropped 사유 ≠ 닫힌 목록 {list(reasons)}")
    if p_ is not None:
        want = {"share": p_.doc_sample_share, "seed": p_.doc_sample_seed} if sampling else None
        if led.get("doc_sample") != want:
            p.append(f"장부 doc_sample {led.get('doc_sample')!r} ≠ 이 산출물의 표집 설정 {want!r}")
    if led["in"] != led["out"] + sum(led["dropped"].values()):
        p.append(f"in {led['in']} ≠ out {led['out']} + Σ dropped {sum(led['dropped'].values())}")
    for k, v in led["by_input"].items():
        if v.get("in") != v.get("out") + sum((v.get("dropped") or {}).values()):
            p.append(f"by_input.{k}: in ≠ out + Σ dropped")
    for k in ("in", "out"):
        if sum(v.get(k, 0) for v in led["by_input"].values()) != led[k]:
            p.append(f"Σ by_input.{k} ≠ {k}")
    return p


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
    timing: dict[str, float] | None = None,
) -> Problems:
    """`timing` 을 주면 `retokenize_seconds`(mix.retokenize 둘레 시간 — 외삽 고정 몫 ②, mix.md §13.2)를 채움. 산출물에는 쓰지 않음."""
    d = Path(artifact_dir)
    out = Path(out) if out is not None else d.parents[2]
    probs: Problems = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    if (
        mf is not None and mf.get("type") == COUNT_OUT_TYPE
    ):  # 완성본 단독 재검사 — count 산출물은 census 의 사후 검사
        from .census import postcheck as census_postcheck  # noqa: PLC0415 — census 가 이 모듈을 불러옴(순환 방지)

        return census_postcheck(d, out=out, measures=measures, params_raw=params_raw, timing=timing)
    if (
        mf is not None and mf.get("type") == "mixed_training_jsonl"
    ):  # 판 7 sft 산출물 · 판 12 sft-pick·sft-overlay 산출물(본문 command 로 가름)
        try:
            cmd = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"].get("command")
        except (M.ManifestError, OSError, ValueError, KeyError):
            cmd = None
        if cmd in OV_COMMANDS:
            from . import ovmix  # noqa: PLC0415 — 순환 방지

            return ovmix.postcheck(d, out=out, measures=measures, params_raw=params_raw)
        if cmd in SWAP_COMMANDS:  # 판 16 §55.2 swap-apply 산출(처리군 혼합)
            from . import swapmix  # noqa: PLC0415 — 순환 방지

            return swapmix.postcheck(d, out=out, measures=measures, params_raw=params_raw)
        from . import sftmix  # noqa: PLC0415 — sftmix 가 이 모듈을 불러옴(순환 방지)

        return sftmix.postcheck(d, out=out, measures=measures, params_raw=params_raw)
    if mf is not None and mf.get("type") in ("mix_swap_plan", "mix_swap_exposure"):  # 판 16 §55.2
        from . import swapmix  # noqa: PLC0415 — 순환 방지

        return swapmix.postcheck(d, out=out, measures=measures, params_raw=params_raw)
    if mf is not None and mf.get("type") == "near_allow_ids":  # 판 15 §54.3 near-allow 산출물
        from . import nearallow  # noqa: PLC0415 — 순환 방지

        return nearallow.postcheck(d, out=out, measures=measures, params_raw=params_raw)
    if mf is not None and mf.get("type") in (
        "mixed_rl_tasks",
        "mixed_preference_jsonl",
    ):  # 판 7 rl 산출물 둘
        from . import rlmix  # noqa: PLC0415 — 순환 방지

        return rlmix.postcheck(d, out=out, measures=measures, params_raw=params_raw)
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        if (
            body.get("command") in BLEND_COMMANDS
        ):  # 판 7 blend·판 14 blend-relevance 산출물(같은 binidx 타입 — 본문 command 로 가름)
            from . import blendmix  # noqa: PLC0415 — 순환 방지

            return blendmix.postcheck(d, out=out, measures=measures, params_raw=params_raw)
        rc = M.check_resolved_body(body)
        if body.get("tool") != TOOL or body.get("role") != ROLE:
            rc.append(f"본문 tool·role = {body.get('tool')}·{body.get('role')}")
        probs += [("artifact.resolved_config", x) for x in rc]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    if set(meas) != CPT_MEASURES:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ cpt 가 내는 [measures].names: 빠짐 {sorted(CPT_MEASURES - set(meas))}, 남음 {sorted(set(meas) - CPT_MEASURES)}",
            )
        )
    if mf is not None:
        vd = M.verify_dir(d)
        probs += [("artifact.files_listed", x) for x in vd]
        if any(
            not (isinstance(e, Mapping) and isinstance(e.get("sha256"), str) and e["sha256"])
            for e in mf.get("files") or []
        ) or not mf.get("files"):
            probs.append(("manifest.files_sha256", "manifest files[] 에 sha256 이 빠진 항목"))
        rec = {
            e.get("path"): e.get("sha256") for e in mf.get("files") or [] if isinstance(e, Mapping)
        }
        now = {e["path"]: e["sha256"] for e in M.file_entries(d)}
        if bad := sorted(p_ for p_ in set(rec) | set(now) if rec.get(p_) != now.get(p_)):
            probs.append(
                ("manifest.files_sha256", f"files[] 의 sha256 이 디스크와 다른 파일 {bad[:5]}")
            )
    f: list[Finding] = []
    ctx = load_inputs(raw, out, f)
    if ctx.params is None or f:
        return [*probs, ("binidx.layout", f"입력을 다시 읽지 못함: {[x.message for x in f][:3]}")]
    p = ctx.params
    ctx.reg_units = registry_problems(ctx.one("registry").dir)[2]
    ctx.block_keys = {
        str(r["key"]) for r in blocklist_problems(ctx.one("blocklist").dir, N.KNOWN_NORMS)[2]
    }
    tk = ctx.one("tokenizer")
    ctx.tok_dir = tk.dir / "tokenizer"
    ctx.audit = json.loads((tk.dir / "tokenizer-audit.json").read_text(encoding="utf-8"))
    try:
        ctx.bos_prefix = bos_prefix_ids(tk.dir)
    except Exception as e:  # noqa: BLE001 — tokenizers 는 Exception 만 던짐
        return [*probs, ("binidx.bos_prefixed", f"tokenizer 에서 BOS 접두를 얻지 못함: {e}")]
    for x in ctx.of("derived"):
        try:
            ctx.lineage[x.key] = lineage_docs(out, x.manifest, ctx.marks) or {}
        except (ValueError, OSError, KeyError, TypeError) as e:
            return [*probs, ("binidx.exclusions_applied", str(e))]
    eos = ctx.audit.get("doc_sep_id")
    line = tk.manifest.get("tokenizer_line")
    # binidx.blend_json · binidx.tokenizer_line
    try:
        blend = json.loads((d / "blend.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [*probs, ("binidx.blend_json", f"blend.json 을 읽지 못함: {e}")]
    need = ("format", "dtype", "tokenizer_line", "doc_sep_id", "seq_len_hint", "phase", "datasets")
    if (
        not all(k in blend for k in need)
        or blend.get("format") != BLEND_FORMAT
        or blend.get("dtype") != B.DTYPE
    ):
        probs.append(
            ("binidx.blend_json", f"blend.json 키·format·dtype 이 규약과 다름: {sorted(blend)}")
        )
    if (
        not line
        or blend.get("tokenizer_line") != line
        or (mf is not None and mf.get("tokenizer_line") != line)
    ):
        probs.append(
            (
                "binidx.tokenizer_line",
                f"blend·manifest tokenizer_line ≠ 입력 tokenizer 의 line {line}",
            )
        )
    if blend.get("doc_sep_id") != eos:
        probs.append(
            (
                "binidx.eos_terminated",
                f"blend.doc_sep_id {blend.get('doc_sep_id')} ≠ audit.doc_sep_id {eos}",
            )
        )
    # binidx.bos_prefixed(판 5) — blend 의 접두(칸이 없으면 빈 접두 — 판 4 이전 산출물)가 tokenizer 에서 얻은 접두와 같음
    prefix = blend.get("bos_prefix_ids", [])
    if (
        not isinstance(prefix, list)
        or any(type(i) is not int for i in prefix)
        or prefix != ctx.bos_prefix
    ):
        probs.append(
            (
                "binidx.bos_prefixed",
                f"blend.bos_prefix_ids {blend.get('bos_prefix_ids', '(칸 없음 = 빈 접두)')!r} ≠ 입력 tokenizer 의 접두 {ctx.bos_prefix}",
            )
        )
        prefix = list(ctx.bos_prefix)
    sampling = p.doc_sample_share < 1.0
    want_ds = {"share": p.doc_sample_share, "seed": p.doc_sample_seed} if sampling else None
    if blend.get("doc_sample") != want_ds:
        probs.append(
            (
                "binidx.blend_json",
                f"blend.doc_sample {blend.get('doc_sample')!r} ≠ 이 산출물의 표집 설정 {want_ds!r}",
            )
        )
    dsets = blend.get("datasets") or []
    expected_names = [x.name for x in [*ctx.of("corpus"), *ctx.of("derived")]]
    if [ds.get("name") for ds in dsets] != expected_names:
        probs.append(
            (
                "binidx.blend_json",
                f"datasets 이름·순서 {[ds.get('name') for ds in dsets]} ≠ 입력 순서 {expected_names}",
            )
        )
    # binidx.layout
    want_files = {"blend.json", "docs.jsonl.zst", M.RESOLVED_CONFIG_NAME} | {
        f"{ds.get('path')}.{e}" for ds in dsets for e in ("bin", "idx")
    }
    have = set(A.content_paths(d))
    if have != want_files:
        probs.append(
            (
                "binidx.layout",
                f"파일 집합이 다름: 남음 {sorted(have - want_files)}, 빠짐 {sorted(want_files - have)}",
            )
        )
    if any(ds.get("path") != f"data/{ds.get('name')}" for ds in dsets):
        probs.append(("binidx.layout", "datasets[].path 가 data/<name> 이 아님"))
    # binidx.index_consistent · eos_terminated
    lengths: dict[str, list[int]] = {}
    for ds in dsets:
        name = str(ds.get("name"))
        ip, bp = d / f"{ds.get('path')}.idx", d / f"{ds.get('path')}.bin"
        if not ip.is_file() or not bp.is_file():
            continue
        ip_probs, idx = B.read_index(ip)
        probs += [("binidx.index_consistent", x) for x in ip_probs]
        if not idx:
            continue
        ln = idx["lengths"]
        lengths[name] = ln
        ptr, acc = [], 0
        for v in ln:
            ptr.append(acc)
            acc += v * B.ITEMSIZE
        if (
            idx["pointers"] != ptr
            or idx["doc_index"] != list(range(len(ln) + 1))
            or bp.stat().st_size != acc
        ):
            probs.append(
                (
                    "binidx.index_consistent",
                    f"{name}: 포인터·문서 색인·bin 크기({bp.stat().st_size} vs {acc})가 길이와 맞지 않음",
                )
            )
        if sum(ln) != ds.get("tokens") or len(ln) != ds.get("docs"):
            probs.append(
                (
                    "binidx.index_consistent",
                    f"{name}: 길이 합 {sum(ln)}·문서 {len(ln)} ≠ blend tokens {ds.get('tokens')}·docs {ds.get('docs')}",
                )
            )
        with open(bp, "rb") as fh:
            data = fh.read()
        bad = 0
        for i, v in enumerate(ln):
            if (
                v < 1
                or int.from_bytes(
                    data[(ptr[i] + (v - 1) * 4) : (ptr[i] + v * 4)], "little", signed=True
                )
                != eos
            ):
                bad += 1
        if bad:
            probs.append(("binidx.eos_terminated", f"{name}: EOS 로 끝나지 않는 문서 {bad}"))
        head = B.tokens_bytes(prefix)
        bad_head = sum(
            1
            for i, v in enumerate(ln)
            if v < len(prefix) + 1 or data[ptr[i] : ptr[i] + len(head)] != head
        )
        if bad_head:
            probs.append(
                (
                    "binidx.bos_prefixed",
                    f"{name}: BOS 접두 {prefix} 로 시작하지 않는 문서 {bad_head}",
                )
            )
    tot = sum(int(ds.get("tokens") or 0) for ds in dsets)
    for ds in dsets:
        w = (int(ds.get("tokens") or 0) / tot) if tot else 0.0
        if ds.get("weight") != w:
            probs.append(
                ("binidx.blend_json", f"{ds.get('name')}: weight {ds.get('weight')} ≠ 토큰 몫 {w}")
            )
    # binidx.docs_listed · doc_role_allowed · exclusions_applied · mix.retokenize
    try:
        rows = list(read_jsonl_zst(d / "docs.jsonl.zst"))
    except (OSError, zstandard.ZstdError, ValueError) as e:
        return [*probs, ("binidx.docs_listed", f"docs.jsonl.zst 를 읽지 못함: {e}")]
    want_order = [(str(ds.get("name")), i) for ds in dsets for i in range(int(ds.get("docs") or 0))]
    if [(r.get("dataset"), r.get("index")) for r in rows] != want_order:
        probs.append(
            (
                "binidx.docs_listed",
                f"docs.jsonl.zst 의 (dataset, index) 순서가 bin 순서와 다름(줄 {len(rows)}, 문서 {len(want_order)})",
            )
        )
    if any(not r.get("doc_id") for r in rows) or any(
        lengths.get(r.get("dataset"), [None] * (r.get("index", 0) + 1))[r.get("index", 0)]
        != r.get("tokens")
        for r in rows
        if r.get("dataset") in lengths
        and isinstance(r.get("index"), int)
        and r["index"] < len(lengths[r["dataset"]])
    ):
        probs.append(("binidx.docs_listed", "doc_id 가 비었거나 tokens 가 idx 길이와 다름"))
    allowed = R.allowed_roles(p.context_to_cpt)
    if bad_roles := [r["doc_id"] for r in rows if r.get("doc_role") not in allowed]:
        probs.append(
            (
                "binidx.doc_role_allowed",
                f"허용 목록 {allowed} 밖 문서 {len(bad_roles)} — {bad_roles[:3]}",
            )
        )
    ex_doc = ctx.exclude_doc
    by_name = {x.name: x for x in [*ctx.of("corpus"), *ctx.of("derived")]}
    included: dict[str, dict[str, tuple[int, str, str]]] = {}
    recount: dict[str, dict[str, Any]] = {}
    sampled_out: dict[str, list[str]] = {}
    for x in by_name.values():
        st: dict[str, Any] = {}
        items, _n = dataset_items(x, ctx, st)
        sampled_out[x.name] = [i for i, why, _t, _r in items if why == R.DOC_SAMPLE]
        if x.role == "derived":
            recount[x.name] = st
        included[x.name] = {
            i: (k, t, role)
            for k, (i, why, t, role) in enumerate([it for it in items if it[1] is None])
        }
    leak = [r["doc_id"] for r in rows if r.get("doc_id") in ex_doc]
    residual = 0
    for name, x in by_name.items():
        if x.role != "derived":
            continue
        recs = {r["id"]: r for r in iter_shards(x.dir / "records")}
        for r in rows:
            if r.get("dataset") == name and (rec := recs.get(r.get("doc_id"))) is not None:
                if R.block_hit(rec, ctx.block_keys):
                    residual += 1
                if rec["meta"]["source_doc_id"] in ex_doc:
                    leak.append(r["doc_id"])
    pt = (
        [pp for pp in (mf or {}).get("parents") or []]
        if mf is not None
        else [{"role": "registry"}, {"role": "blocklist"}]
    )
    if not ({"registry", "blocklist"} <= {pp.get("role") for pp in pt}):
        probs.append(
            ("binidx.exclusions_applied", "manifest parents 에 id_registry·blocklist 가 없음")
        )
    if leak:
        probs.append(
            ("binidx.exclusions_applied", f"시점 분리 보존 문서(exclude_doc)가 들어감: {leak[:5]}")
        )
    if residual or meas.get("mix.blocklist_residual") != 0:
        probs.append(
            (
                "binidx.exclusions_applied",
                f"차단목록 남은 적중 {residual}(measure {meas.get('mix.blocklist_residual')}) — 0 이어야 함",
            )
        )
    for name, rws in ((n, [r for r in rows if r.get("dataset") == n]) for n in included):
        if [r.get("doc_id") for r in rws] != list(included[name]):
            probs.append(
                ("binidx.docs_listed", f"{name}: 넣은 문서 목록이 입력 규칙 재적용과 다름")
            )
    if sampling:  # 독립 대조 — rules 함수를 거치지 않고 해시를 직접 계산해, 넣은 정제 문서가 모두 표집 값 < share 인지·표집으로 뺀 문서가 모두 ≥ share 인지
        for x in ctx.of("corpus"):

            def _val(i: str) -> float:
                return int.from_bytes(
                    hashlib.sha256(f"{p.doc_sample_seed}:{i}".encode()).digest()[:8], "big"
                ) / float(2**64)

            kept = [r["doc_id"] for r in rows if r.get("dataset") == x.name]
            if wrong := [i for i in kept if not _val(i) < p.doc_sample_share]:
                probs.append(
                    (
                        "mix.ledger_closure",
                        f"{x.name}: 표집 값 ≥ share 인데 들어간 문서 {len(wrong)} — {wrong[:3]}",
                    )
                )
            if wrong := [i for i in sampled_out[x.name] if _val(i) < p.doc_sample_share]:
                probs.append(
                    (
                        "mix.ledger_closure",
                        f"{x.name}: 표집 값 < share 인데 표집으로 뺀 문서 {len(wrong)} — {wrong[:3]}",
                    )
                )
    t_rt = time.monotonic()
    probs += retokenize_problems(d, dsets, rows, included, ctx)
    if timing is not None:
        timing["retokenize_seconds"] = round(time.monotonic() - t_rt, 3)
    led = meas.get("mix.ledger")
    probs += [("mix.ledger_closure", x) for x in _ledger_problems(led, p)]
    if isinstance(led, Mapping) and (
        led.get("out") != len(rows)
        or (led.get("tokens") or {}).get("out") != tot
        or meas.get("mix.tokens_total") != tot
    ):
        probs.append(
            (
                "mix.ledger_closure",
                f"장부 out {led.get('out')}·토큰 {(led.get('tokens') or {}).get('out')} ≠ 넣은 문서 {len(rows)}·토큰 {tot}",
            )
        )
    probs += [("mix.ledger_closure", x) for x in _by_kind_problems(meas, recount)]
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("mix.no_absolute_paths", x) for x in _abs_problems(d, roots)]
    return probs


def _by_kind_problems(
    meas: Mapping[str, Any], recount: Mapping[str, Mapping[str, Any]]
) -> list[str]:
    """판 2 measure 둘이 입력 규칙 재적용과 같음 — 차단 종류별 수의 합 = 차단 수, title_coverage = 다시 센 값."""
    probs = []
    bk = meas.get("mix.blocklist_dropped_by_kind")
    want_k = {k: 0 for k in R.BLOCK_KIND_ORDER}
    for st in recount.values():
        for k, n in st["block_kinds"].items():
            want_k[k] += n
    if bk != want_k:
        probs.append(f"mix.blocklist_dropped_by_kind {bk} ≠ 입력 규칙 재적용 {want_k}")
    if isinstance(bk, Mapping) and sum(v for v in bk.values() if isinstance(v, int)) != meas.get(
        "mix.blocklist_dropped"
    ):
        probs.append(
            f"mix.blocklist_dropped_by_kind 의 합 ≠ mix.blocklist_dropped {meas.get('mix.blocklist_dropped')}"
        )
    want_t = {
        n: {"records": st["records"], "with_title": st["with_title"]} for n, st in recount.items()
    }
    if meas.get("mix.title_coverage") != want_t:
        probs.append(
            f"mix.title_coverage {meas.get('mix.title_coverage')} ≠ 입력 규칙 재적용 {want_t}"
        )
    return probs


def retokenize_problems(
    d: Path,
    dsets: list[dict[str, Any]],
    rows: list[dict[str, Any]],
    included: Mapping[str, Mapping[str, tuple[int, str, str]]],
    ctx: Ctx,
) -> Problems:
    """mix.retokenize — 데이터셋마다 첫·끝·해시 순 표본 32 개를 다시 토큰화해 bin 조각과 같음."""
    try:
        from tokenizers import Tokenizer  # noqa: PLC0415 — 이 도구의 엔진 라이브러리(공통 §A8)
    except ImportError as e:
        return [("mix.retokenize", f"tokenizers 를 불러오지 못함 — {e}")]
    assert ctx.tok_dir is not None and ctx.audit is not None
    tok = Tokenizer.from_file(str(ctx.tok_dir / "tokenizer.json"))
    eos = int(ctx.audit["doc_sep_id"])
    prefix = list(ctx.bos_prefix or [])
    probs: Problems = []
    for ds in dsets:
        name = str(ds.get("name"))
        n = int(ds.get("docs") or 0)
        if n == 0 or name not in included:
            continue
        idx = B.read_index(d / f"{ds['path']}.idx")[1]
        if not idx:
            continue
        pick = sorted(
            set(
                [0, n - 1]
                + sorted(
                    range(n),
                    key=lambda i: hashlib.sha256(f"retokenize:{name}:{i}".encode()).hexdigest(),
                )[: RETOKENIZE_N - 2]
            )
        )
        texts = {k: t for _id, (k, t, _r) in included[name].items()}
        bad = []
        for i in pick:
            if i not in texts:  # bin 에 문서가 더 있음 — 멈추지 않고 보고
                bad.append(i)
                continue
            want = B.doc_tokens(prefix, tok.encode(texts[i], add_special_tokens=False).ids, eos)
            got = B.read_tokens(
                d / f"{ds['path']}.bin", idx["pointers"][i] // B.ITEMSIZE, idx["lengths"][i]
            )
            if got != want:
                bad.append(i)
        if bad:
            probs.append(
                (
                    "mix.retokenize",
                    f"{name}: 다시 토큰화한 문서 {len(bad)}/{len(pick)} 가 bin 과 다름(index {bad[:5]})",
                )
            )
    return probs
