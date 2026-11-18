# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(M·K·A·P·R·S·V·CR)·명령 줄 도구(사람용 줄)
"""`blend` 명령(판 7, mix.md §19.4.1) — 본 학습 CPT 자료: 도메인 원문(반복 그룹별 등장) + 조각마다 붙인 문답 + 되새김(채널 표)을
구간 둘(main·anneal)의 binidx 로 낸다.

이 판이 하는 일과 하지 않는 일(회차 메모 mix.md §21):
- 값을 대신 정하지 않는다: 예산·seed·반복 그룹 표·채널 표가 비었으면 param_value_missing, 예산이 실현 총 토큰과 맞지 않으면 share_unmet
  (자동 조정 없음 — D2-0522 Q2-175 ③). 되새김 재료 부족은 반복으로 메우지 않고 실현 비율을 보고(D2-0522 Q2-175 ⑦).
- 꼴 몫 상한(D2-0213 — 원천 갈래별, 건수)은 넘는 꼴의 문항을 순서 끝에서 빼고 남은 풀로 다시 채운다. 문답 풀이 있는 갈래가 상한 때문에
  문항을 하나도 붙이지 못하면 share_unmet(규칙 문답이 없는 갈래의 「모델 생성 ≤ 30%」 — D2-0522 Q2-175 ①).
- 재서술은 몫 0(D2-0511 ①) — 입력으로 오면 거부. 갈래 덮어쓰기(arm)·장르 판정 표·회의록 판정 표는 다음 회차(값이 있으면 거부).
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
import shutil
import sys
import time
from array import array
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from pydantic import ValidationError

from . import CONTRACT_VERSION, TOOL, TOOL_VERSION, checks
from . import artifacts as A
from . import binidx as B
from . import configreads as CR
from . import norm as N
from . import partial as P
from . import prepview as V
from . import rules as R
from . import sftmix as S
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .params import BLEND_CACHE_IGNORE, BLEND_IMPLEMENTED, VIEW_PARAMS, BlendParams
from .shards import dumps, iter_shards, read_jsonl_zst, write_jsonl_lines_zst, write_jsonl_zst

BLEND = "blend"
ROLE = "binidx"
OUT_TYPE = "binidx"
STAGE = "blend"
PHASES = ("main", "anneal")
DOCS_PER_PIECE = 10_000
ENCODE_BATCH = 256
RENDER = "cpt-qa-plain-1"  # 문답 렌더 판 — 생성: 「물음: …\n답: …[\n근거: <원문 문장>]」, 규칙: plain-1(messages 를 \n 으로)
QA_Q, QA_A, QA_E = "물음: ", "답: ", "근거: "
TYPES = {
    "corpus": "clean_text_jsonl",
    "marks": "clean_marks",
    "chunks": "source_chunks",
    "qa": "synthetic_jsonl",
    "derived": "training_jsonl",
    "rephrase": "synthetic_text_jsonl",
    "registry": "id_registry",
    "registry_v01": "id_registry",
    "blocklist": "blocklist",
    "blocklist_add": "blocklist",
    "tokenizer": "tokenizer_line",
}
#: 꼴 대응표(설계 범위 — mix.md §21.2). 생성(qagen) 꼴 → synth 꼴 이름(cpt_forms_* 대조용)·판정 과제와 같은 꼴·구조 2-hop.
#: qagen application 은 D2-0464 ②·D2-0465 로 CPT 에 열린 꼴이라 synth situation_to_rule 과 대응시키지 않음(뒤 결정이 이김).
GEN_FORMS: dict[str, dict[str, Any]] = {
    "span_question": {"synth": "span_question", "judged": False, "two_hop": False},
    "value_question": {"synth": "value_question", "judged": False, "two_hop": False},
    "list_question": {"synth": "list_question", "judged": False, "two_hop": False},
    "reverse_question": {"synth": "reverse_question", "judged": False, "two_hop": False},
    "application": {"synth": None, "judged": False, "two_hop": False},
    "truefalse": {"synth": "truefalse", "judged": False, "two_hop": False},
    "mcq4": {
        "synth": "mcq4",
        "judged": True,
        "two_hop": False,
    },  # 보기 넷 — 판정 과제(객관식)와 같은 꼴
}
#: 규칙(derive) 과제 → 판정 과제와 같은 꼴인가. 조문 번호 4지·판시사항 극성은 벤치 후보를 같은 과제로 만듦(D2-0213 「조문 번호 4지와 같은 꼴」)
RULE_FORMS: dict[str, dict[str, Any]] = {
    "article_number": {"synth": "article_number", "judged": True, "two_hop": False},
    "holding_polarity": {"synth": "holding_polarity", "judged": True, "two_hop": False},
}
#: 영어 채널 1순위 값 → 원천 행(config replay.english_channel.primary 주석 「pes2o = sources.toml 원천 aihub_pes2o」)
ENGLISH_PRIMARY = {"pes2o": "aihub_pes2o"}
GUTENBERG = "aihub_gutenberg"
COUNCIL_SOURCE = "aihub_121_corpus"
KO_CHANNEL, EN_CHANNEL = "ko", "en"
#: 경찰 관련성이 낮은 판례 판정자(D2-0523 Q2-008 — 원천이 적은 칸, ㉠ 2026-11-18 precedent-clean 앞 문서 실측):
#: src.데이터출처명 ∈ {근로복지공단산재판례, 지방세법령정보시스템} 또는 src.사건종류명 ∈ {세무, 특허}
LOW_RELEVANCE = {
    "데이터출처명": frozenset({"근로복지공단산재판례", "지방세법령정보시스템"}),
    "사건종류명": frozenset({"세무", "특허"}),
}
PRECEDENT_GROUP = "precedent"
KCI_SOURCE = "kci"
LAW_ARTICLE = re.compile(r"^제(\d+)조(?:의(\d+))?$")
DOC_DROPS = (
    "excluded_upstream",
    "doc_role",
    "exclude_doc",
    "exclude_doc_v01",
    "kci_gate",
    "low_relevance",
)
QA_DROPS = (
    "no_doc",
    "no_chunk",
    "chunk_sha",
    "form_removed",
    "blocklist",
    "registered_unit_v01",
    "exclude_doc_v01",
    "dup_rule",
)


def _h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


@dataclass(slots=True)
class Doc:
    """계획 재료 — 글·토큰은 들고 있지 않는다(실규모 구조, D2-0532 ③): 조각 경계·끝 두 글자(tail — 문답 앞 이음 판정)·조각별 토큰 수·법령 조 머리 위치만.
    글과 토큰은 쓰기 때 입력을 다시 흘려 읽어 토큰화한다."""

    id: str
    source: str
    inp: str
    kind: str  # domain | replay
    group: str | None
    channel: str | None
    low: bool = False
    chunks: list[dict[str, Any]] = field(default_factory=list)  # [{id, start, end, sha, tail}]
    piece_lens: list[int] = field(default_factory=list)  # 조각별(없으면 문서 전체 하나) 토큰 수
    tokens_text: int = 0
    heads: dict[tuple[str, str | None], int] | None = (
        None  # 법령 조 머리(제N조[의M]) → 그 조 글이 끝나는 자리(_rule_chunk)
    )


@dataclass(slots=True)
class Item:
    id: str
    kind: str  # gen | rule
    source: str
    doc: str
    chunk: str | None
    form: str
    judged: bool
    two_hop: bool
    exposure_key: str
    order: str = ""
    flags: tuple[str, ...] = ()
    lens: dict[str, int] = field(
        default_factory=dict
    )  # 앞 이음 → 토큰 수(글·토큰은 쓰기 때 다시 읽음)
    inp: str = ""  # 입력 키(qa[0] · derived[1] …)
    pos: int = -1  # 그 입력 레코드 흐름에서의 순번(쓰기 때 같은 레코드를 다시 찾음)
    ans_key: str = ""  # (생성) 같은 사실 열쇠 norm(답) — 규칙이 이김(§19.4.1 ④)


@dataclass
class Ctx:
    params: BlendParams | None = None
    inputs: list[S.In] = field(default_factory=list)
    sx: S.Ctx | None = None
    cctx: checks.Ctx | None = None
    docs: dict[str, Doc] = field(default_factory=dict)
    doc_ledger: dict[str, dict[str, Any]] = field(default_factory=dict)
    items: list[Item] = field(default_factory=list)
    qa_ledger: dict[str, dict[str, Any]] = field(default_factory=dict)
    block_from: Counter = field(default_factory=Counter)
    config_counts: dict[str, int] | None = None
    tok: Any = None
    tokenizer_line: str | None = None
    plan: Plan | None = None
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None
    sample_in: int = 0

    def of(self, role: str) -> list[S.In]:
        return [x for x in self.inputs if x.role == role]

    def one(self, role: str) -> S.In:
        return self.of(role)[0]


class _CCtx(checks.Ctx):
    """checks.Ctx 의 `exclude_doc`·`exclude_item` 을 한 번만 셈 — 원래 속성은 부를 때마다 보존 단위 전체로 집합을 다시 지어,
    문서마다 부르는 `checks.dataset_items`(표시 뷰 경로)가 문서 수 × 단위 수가 됨(㉠ 2026-11-18 건조 실행: 판례 12만 문서에서 15분 넘게 멈춘 듯 보임).
    결과는 같고(같은 집합) cpt·count 코드는 건드리지 않음."""

    @functools.cached_property
    def exclude_doc(self) -> set[str]:  # type: ignore[override]
        return {u["doc_id"] for u in self.reg_units if u.get("train_policy") == "exclude_doc"}

    @functools.cached_property
    def exclude_item(self) -> set[tuple[str, Any]]:  # type: ignore[override]
        return {(u["doc_id"], u["item_key"]) for u in self.reg_units if u.get("kind") == "item"}


# ───────────────────────────── 입력 ─────────────────────────────


def _validate(raw: Mapping[str, Any], f: list[checks.Finding]) -> BlendParams | None:
    try:
        return BlendParams.model_validate(dict(raw))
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
        return None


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
                "inputs.manifest", "input_missing", f"{label}: 산출물이 없다({ref.path})"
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
    t = m.get("type")
    if role in ("qa", "derived") and t in checks.INSTRUCTION_TYPES:
        f.append(
            checks.Finding(
                "inputs.instruction_types_excluded",
                "input_invalid",
                f"{label}({m.get('name')}): 지시학습 타입 {t} 은 사전학습 문답 자리에 넣지 않음(§19.4.4)",
            )
        )
        return None
    if t != TYPES[role]:
        f.append(
            checks.Finding(
                "inputs.manifest", "input_missing", f"{label}: 타입 {t!r} ≠ 선언 {TYPES[role]!r}"
            )
        )
        return None
    return S.In(role, index, ref, d, m)


def load_inputs(raw: Mapping[str, Any], out: Path, f: list[checks.Finding]) -> Ctx:
    ctx = Ctx()
    p = _validate(raw, f)
    if p is None:
        return ctx
    ctx.params = p
    for role, need in (
        ("registry_v01", p.registry_v01 is None),
        ("blocklist", p.blocklist is None),
        ("blocklist_add", not p.blocklist_add),
        ("chunks", bool(p.qa or p.derived) and not p.chunks),
    ):
        if need:
            f.append(
                checks.Finding(
                    "inputs.manifest",
                    "input_missing",
                    f"필수 입력 {role} 이 없다(본 학습 명령 blend — §18·§19.2)",
                )
            )
    if f:
        return ctx
    for role in ("corpus", "chunks", "qa", "derived", "rephrase", "blocklist_add"):
        for i, ref in enumerate(getattr(p, role)):
            if (x := _load(out, role, i, ref, f)) is not None:
                ctx.inputs.append(x)
    for role in ("registry", "registry_v01", "blocklist", "tokenizer", "marks"):
        ref = getattr(p, role)
        if ref is not None and (x := _load(out, role, None, ref, f)) is not None:
            ctx.inputs.append(x)
    return ctx


# ───────────────────────────── 값 검사 ─────────────────────────────


def _value_findings(p: BlendParams) -> list[checks.Finding]:
    f: list[checks.Finding] = []
    miss = [
        (k, v)
        for k, v in (
            ("mix.seed", p.seed),
            ("cpt.epochs_group", p.epochs_group),
            ("replay.channel_sources", p.channel_sources),
            ("cpt.instruction_mix_per_1k_source_tokens", p.instruction_mix_per_1k),
            ("cpt.qa_type_caps", p.qa_type_caps),
            ("mix.share_tolerance", p.share_tolerance),
            ("cpt.precedent_low_relevance_max_share", p.precedent_low_relevance_max_share),
            ("replay.english_channel", p.english_channel),
        )
        if v is None
    ]
    for k, v in miss:
        f.append(
            checks.Finding(
                "params.values_present",
                "param_value_missing",
                f"설정 `{k}` 가 아직 정해지지 않았습니다({v!r}) — 기본값으로 대신하지 않음",
            )
        )
    impl = {
        "instruction_mix_denominator": p.instruction_mix_denominator,
        "kci_gate": p.kci_gate,
        "qa_share_unit": p.qa_share_unit,
        "empty_channel": p.empty_channel,
        "rephrase_replace_repeat_share": float(p.rephrase_replace_repeat_share),
    }
    for k, v in impl.items():
        if v not in BLEND_IMPLEMENTED[k]:
            f.append(
                checks.Finding(
                    "params.implemented",
                    "param_value_not_implemented",
                    f"{k} = {v!r} 은 이 판에서 구현되지 않았습니다(구현된 값 {BLEND_IMPLEMENTED[k]})",
                )
            )
    if p.arm is not None:
        f.append(
            checks.Finding(
                "params.arm_overrides",
                "param_value_not_implemented",
                f"갈래 덮어쓰기(arm = {p.arm!r}, §19.3 ⑤)는 다음 회차 — 이 판은 본 학습 run 만 받음",
            )
        )
    if p.epochs_group is not None:
        for g in p.epochs_group:
            if g not in p.epochs_max:
                f.append(
                    checks.Finding(
                        "params.values_present",
                        "param_value_missing",
                        f"반복 그룹 `{g}`(cpt.epochs_group)의 반복 상한이 cpt.epochs_max 에 없음",
                    )
                )
            elif p.rephrase_min_original_occurrences > p.epochs_max[g]:
                f.append(
                    checks.Finding(
                        "params.values_present",
                        "param_invalid",
                        f"synth.rephrase_min_original_occurrences {p.rephrase_min_original_occurrences} > 그룹 `{g}` 반복 상한 {p.epochs_max[g]}",
                    )
                )
    if p.channel_sources is not None and p.channel_ratio:
        for c in p.channel_ratio:
            if c not in p.channel_sources:
                f.append(
                    checks.Finding(
                        "params.values_present",
                        "param_value_missing",
                        f"채널 `{c}`(replay.channel_ratio)의 원천 목록이 replay.channel_sources 에 없음",
                    )
                )
    if p.english_channel is not None and p.english_channel.primary not in ENGLISH_PRIMARY:
        f.append(
            checks.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"replay.english_channel.primary = {p.english_channel.primary!r} 의 원천 대응이 없음(구현 값 {sorted(ENGLISH_PRIMARY)})",
            )
        )
    return f


def _assign(p: BlendParams) -> tuple[dict[str, str], dict[str, str], list[checks.Finding]]:
    """원천 → 반복 그룹, 원천 → 되새김 채널. 두 표에 다 있으면 거부(어디에도 없는 원천은 문서를 읽은 뒤 판정)."""
    grp = {s: g for g, ss in (p.epochs_group or {}).items() for s in ss}
    chan = {s: c for c, ss in (p.channel_sources or {}).items() for s in ss}
    f = [
        checks.Finding(
            "inputs.sources_assigned",
            "source_unassigned",
            f"원천 `{s}` 가 도메인 반복 그룹(`cpt.epochs_group` {grp[s]})과 되새김 채널(`replay.channel_sources` {chan[s]}) 둘 다에 있음 — 한 곳에만",
        )
        for s in sorted(set(grp) & set(chan))
    ]
    return grp, chan, f


# ───────────────────────────── 문서·조각·문답 읽기 ─────────────────────────────


def doc_source(x: S.In, cctx: checks.Ctx, p: BlendParams) -> Any:
    """정제 입력 하나의 문서 흐름 — 표시 판이 있거나 대리 문자 제외면 표시 뷰(train), 아니면 원본 샤드. corpus_items·쓰기(materialize)가 같이 씀."""
    if cctx.marks is not None or p.exclude_surrogate:
        return V.documents(
            x.dir,
            x.manifest["content_id"],
            cctx.marks,
            train=True,
            exclude_surrogate=p.exclude_surrogate,
        )
    return iter_shards(x.dir / "documents")


def corpus_items(x: S.In, cctx: checks.Ctx, p: BlendParams, cnt: list[int]) -> Any:
    """정제 입력 하나 → (문서 id, 거름 사유 | None, 보기 글, 원천, metadata) 를 차례로 — `checks.dataset_items` 의 corpus 갈래와 같은 규칙
    (표시 뷰 전 원본 사유가 이김 → 뷰 문서의 corpus_drop; 표본은 문서 id 해시 순 앞 N)이되 **흘려 읽음**(문서 전부를 목록에 올리지 않음 —
    ㉠ 2026-11-18 건조 실행에서 목록으로 읽으면 표본 2,000 인데 15 GB). cnt[0] = 표본 전 문서 수."""
    allowed = R.allowed_roles(p.context_to_cpt)
    use_view = cctx.marks is not None or p.exclude_surrogate
    keep: set[str] | None = None
    sampling = p.limit is not None and not A.is_sample(x.manifest, x.dir)
    orig: dict[str, str | None] = {}
    if sampling or use_view:  # 원본 한 번 훑기 — 표본 id 와 표시 뷰 전 원본 사유를 함께
        ids = []
        for r in iter_shards(x.dir / "documents"):
            ids.append(r["id"])
            if use_view:
                orig[r["id"]] = R.corpus_drop(
                    r, allowed, cctx.exclude_doc, excluded_sources=p.excluded_sources
                )
        if sampling:
            keep = R.take_sample(ids, p.limit)  # type: ignore[arg-type]
            cnt[0] = len(ids)
            orig = {k: v for k, v in orig.items() if k in keep}
        del ids
    n = 0
    for r in doc_source(x, cctx, p):
        n += 1
        if keep is not None and r["id"] not in keep:
            continue
        why = R.corpus_reason(
            r, orig.get(r["id"]), allowed, cctx.exclude_doc, excluded_sources=p.excluded_sources
        )
        yield r["id"], why, r["text"], r.get("source"), r.get("metadata") or {}
    if keep is None:
        cnt[0] = n


class _Enc:
    """글을 ENCODE_BATCH 개씩 모아 encode_batch 로 토큰화하고 글마다 콜백에 토큰 id 를 넘김(하나씩 encode 한 것과 같은 결과) — 본문을 한꺼번에 올리지 않음."""

    def __init__(self, tok: Any) -> None:
        self.tok = tok
        self.buf: list[tuple[str, Any]] = []

    def add(self, text: str, cb: Any) -> None:
        self.buf.append((text, cb))
        if len(self.buf) >= ENCODE_BATCH:
            self.flush()

    def flush(self) -> None:
        if not self.buf:
            return
        encs = self.tok.encode_batch([t for t, _cb in self.buf], add_special_tokens=False)
        for (_t, cb), enc in zip(self.buf, encs, strict=True):
            cb(enc.ids)
        self.buf = []


_HEAD = re.compile(r"## 제(\d+)조(?:의(\d+))?(?![0-9의])")


def article_heads(text: str) -> dict[tuple[str, str | None], int] | None:
    """법령 조 머리(`## 제N조` · `## 제N조의M` — 뒤에 숫자·「의」가 붙지 않음)마다 처음 나온 자리에서 그 조 글이 끝나는 자리
    (다음 `\\n## ` 앞 글자, 없으면 글 끝 글자) — _rule_chunk 가 쓰는 값을 읽을 때 한 번 셈(글을 들고 있지 않으려고)."""
    out: dict[tuple[str, str | None], int] = {}
    for mm in _HEAD.finditer(text):
        k = (mm.group(1), mm.group(2))
        if k in out:
            continue
        nxt = text.find("\n## ", mm.start() + 1)
        out[k] = (nxt if nxt >= 0 else len(text)) - 1
    return out or None


def read_chunk_metas(
    ctx: Ctx,
) -> tuple[dict[str, list[tuple[Any, ...]]], list[checks.Finding]]:
    """조각 산출 → 문서 id 별 조각 머리 [(n, start, end, id, sha, 글 sha256)] — 글은 지문만(덮음 검사는 문서를 읽을 때 문서 글로).
    조각 산출의 조상 clean 이 corpus 에 있고 표시 판(marks)이 같아야 함(chunk.lineage — 검사 결과는 옛 판과 같은 자리에서 알림)."""
    corpus_cids = {x.manifest["content_id"] for x in ctx.of("corpus")}
    marks = ctx.params.marks.content_id if ctx.params and ctx.params.marks else None
    per_doc: dict[str, list[tuple[Any, ...]]] = defaultdict(list)
    fl: list[checks.Finding] = []
    for x in ctx.of("chunks"):
        par = {pp["role"]: pp["content_id"] for pp in x.manifest.get("parents") or []}
        if par.get("clean") not in corpus_cids:
            fl.append(
                checks.Finding(
                    "inputs.chunk_lineage",
                    "input_invalid",
                    f"{x.key}({x.name}): 조상 정제 산출 {str(par.get('clean'))[:26]} 가 corpus 입력에 없음",
                )
            )
            continue
        if par.get("marks") != marks:
            fl.append(
                checks.Finding(
                    "inputs.chunk_lineage",
                    "input_invalid",
                    f"{x.key}({x.name}): 조각의 표시 판 {str(par.get('marks'))[:26]} ≠ 이 실행의 marks {str(marks)[:26]}",
                )
            )
            continue
        for r in iter_shards(x.dir / "documents"):
            c = (r.get("metadata") or {}).get("chunk") or {}
            t = r.get("text", "")
            per_doc[c.get("doc_id")].append(
                (
                    c.get("n"),
                    c.get("start"),
                    c.get("end"),
                    r["id"],
                    c.get("sha256"),
                    hashlib.sha256(t.encode("utf-8")).digest(),
                )
            )
    return per_doc, fl


def _cover(d: Doc, text: str, rows: list[tuple[Any, ...]]) -> bool:
    """조각을 이은 글 = 문서의 표시 뷰 글(덮음) — 옛 판의 「조각 글 = 문서 글[start:end]」를 글 지문으로 같게 봄. 맞으면 d.chunks 를 채움."""
    rows.sort(key=lambda r: r[0])
    pos = 0
    for _n, start, end, _cid, _sha, tsha in rows:
        if start != pos or hashlib.sha256(text[start:end].encode("utf-8")).digest() != tsha:
            return False
        pos = end
    if pos != len(text):
        return False
    d.chunks = [
        {"id": cid, "start": s, "end": e, "sha": sha, "tail": text[max(s, e - 2) : e]}
        for _n, s, e, cid, sha, _t in rows
    ]
    return True


def read_docs(
    ctx: Ctx,
    grp: dict[str, str],
    chan: dict[str, str],
    f: list[checks.Finding],
    per_doc: dict[str, list[tuple[Any, ...]]],
) -> list[str]:
    """정제 문서를 cpt 와 같은 표시 뷰·거름(판 1~6)으로 흘려 읽고, 남은 문서를 반복 그룹·채널에 배정한다. 읽는 김에 조각 덮음을 보고
    조각별(조각이 없으면 문서 하나) 토큰 수를 셈 — 글·토큰은 남기지 않음(실규모 구조). 반환 = 덮음이 깨진 문서 id."""
    p = ctx.params
    assert p is not None and ctx.cctx is not None and ctx.sx is not None
    v01 = S.unit_index(S.added_units(ctx.sx.v0_units, ctx.sx.v01_units))
    unassigned: Counter[str] = Counter()
    enc = _Enc(ctx.tok)
    bad: list[str] = []

    def piece_cb(d: Doc, i: int) -> Any:
        def cb(ids: list[int]) -> None:
            d.piece_lens[i] = len(ids)

        return cb

    for x in ctx.of("corpus"):
        cnt = [0]
        led = {"in": 0, "out": 0, "dropped": dict.fromkeys(DOC_DROPS, 0)}
        for did, why, text, src, md in corpus_items(x, ctx.cctx, p, cnt):
            led["in"] += 1
            if why is None and (v01["doc"].get(did) is not None):
                why = "exclude_doc_v01"
            if why is None and src == KCI_SOURCE and p.kci_gate == "never":
                why = "kci_gate"
            if why is not None:
                led["dropped"][why] += 1
                continue
            g, c = grp.get(str(src)), chan.get(str(src))
            if g is None and c is None:
                unassigned[str(src)] += 1
                continue
            low = False
            if g == PRECEDENT_GROUP:
                s = md.get("src") or {}
                low = any(str(s.get(k)) in vals for k, vals in LOW_RELEVANCE.items())
            d = Doc(did, str(src), x.key, "domain" if g else "replay", g, c, low)
            ctx.docs[did] = d
            rows = per_doc.get(did)
            if rows and not _cover(d, text, rows):
                bad.append(did)
            if d.chunks:
                d.heads = article_heads(text)
            pieces = [text[ch["start"] : ch["end"]] for ch in d.chunks] if d.chunks else [text]
            d.piece_lens = [0] * len(pieces)
            for i, t in enumerate(pieces):
                enc.add(t, piece_cb(d, i))
            led["out"] += 1
        ctx.doc_ledger[x.key] = led
        ctx.sample_in += cnt[0]
    enc.flush()
    for d in ctx.docs.values():
        d.tokens_text = sum(d.piece_lens)
    for s, n in sorted(unassigned.items()):
        f.append(
            checks.Finding(
                "inputs.sources_assigned",
                "source_unassigned",
                f"원천 `{s}`(남은 문서 {n})가 도메인 반복 그룹(`cpt.epochs_group`)에도 되새김 채널(`replay.channel_sources`)에도 없음",
            )
        )
    if p.kci_gate == "always" and not any(d.source == KCI_SOURCE for d in ctx.docs.values()):
        f.append(
            checks.Finding(
                "inputs.kci_gate",
                "input_missing",
                "cpt.kci_gate = always 인데 학술논문(kci) 문서가 입력에 없음 — kci 정제 산출을 corpus 에 더합니다",
            )
        )
    ko = [d for d in ctx.docs.values() if d.channel == KO_CHANNEL]
    if p.genre_caps and ko:
        f.append(
            checks.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"replay.genre_caps({sorted(p.genre_caps)})의 장르 판정 표(원천 칸)가 아직 없음 — 한국어 되새김 문서 {len(ko)} 를 상한 없이 넣지 않음(판정 표는 data-engineer 실측 뒤 계약 표로)",
            )
        )
    if p.council_max_share is not None and any(d.source == COUNCIL_SOURCE for d in ko):
        f.append(
            checks.Finding(
                "params.implemented",
                "param_value_not_implemented",
                f"replay.aihub121_council_max_share 의 회의록 판정 표(원천 칸)가 아직 없음 — {COUNCIL_SOURCE} 문서를 상한 없이 넣지 않음",
            )
        )
    return bad


def chunk_index(
    ctx: Ctx, per_doc: dict[str, list[tuple[Any, ...]]], bad: list[str], fl: list[checks.Finding]
) -> dict[str, tuple[str, Any]]:
    """옛 read_chunks 의 자리 — 조각 계보 검사(read_chunk_metas 가 모은 것)·덮음 깨짐을 알리고 {조각 id: (문서 id, 조각 sha)} 를 돌려줌(남은 문서의 조각만)."""
    if bad:
        fl.append(
            checks.Finding(
                "inputs.chunk_lineage",
                "input_invalid",
                f"조각을 이은 글이 문서의 표시 뷰 글과 다름(덮음 깨짐) {len(bad)} 문서 — 예 {bad[:3]}(조각과 정제·표시 판을 맞춰 다시 만듦)",
            )
        )
    return {r[3]: (did, r[4]) for did, rows in per_doc.items() if did in ctx.docs for r in rows}


def _qa_text(rec: Mapping[str, Any], mode: str) -> str:
    g = rec["meta"].get("gen") or {}
    q = str((rec["meta"].get("qa") or {}).get("question") or rec["messages"][0]["content"])
    a = str((rec["meta"].get("qa") or {}).get("answer") or rec["messages"][-1]["content"])
    s = f"{QA_Q}{q}\n{QA_A}{a}"
    sent = str((g.get("answer") or {}).get("sentence") or "")
    if mode == "span_sentence" and sent and N.norm(sent) not in N.norm(a):
        s += f"\n{QA_E}{sent}"
    return s


def _rule_chunk(d: Doc, unit_key: Any) -> tuple[str | None, bool]:
    """규칙 문답이 붙을 조각 — 법령 조(`제N조`)는 그 조 글이 끝나는 자리를 담은 조각, 그 밖은 문서 끝 조각(rule_qa_doc_end)."""
    if not d.chunks:
        return None, True
    m = LAW_ARTICLE.match(str(unit_key or ""))
    if m:
        end = (d.heads or {}).get((m.group(1), m.group(2)))
        if end is not None:
            for c in d.chunks:
                if c["start"] <= end < c["end"]:
                    return c["id"], False
    return d.chunks[-1]["id"], True


def item_text(rec: Mapping[str, Any], gen: bool, mode: str) -> str:
    return _qa_text(rec, mode) if gen else R.plain_render(rec)


def _chunk_tail(ctx: Ctx, doc: str, chunk: str | None) -> str:
    d = ctx.docs.get(doc)
    for c in d.chunks if d is not None else ():
        if c["id"] == chunk:
            return str(c["tail"])
    return ""


def item_leads(ctx: Ctx, it: Item) -> list[str]:
    """문항이 붙을 때 쓰일 수 있는 앞 이음 — 조각의 첫 문항은 조각 끝 글자로(_lead), 그 뒤 문항은 앞 문항이 「\\n\\n」 으로 끝나 늘 「」."""
    a = _lead(_chunk_tail(ctx, it.doc, it.chunk))
    return [a] if a == "" else [a, ""]


def read_qa(ctx: Ctx, chunk_by_id: dict[str, tuple[str, Any]], f: list[checks.Finding]) -> None:
    """생성 문답(qa)·규칙 문답(derived)을 흘려 읽어 조각에 잇고 거른다. 입력 보증(split.*·gen.*)을 소비자로서 다시 본다(§19.4.4).
    문항 글은 앞 이음별 토큰 수만 남김(쓰기 때 같은 레코드를 다시 읽음)."""
    p = ctx.params
    assert p is not None and ctx.sx is not None
    v0 = S.unit_index(ctx.sx.v0_units)
    v01 = S.unit_index(S.added_units(ctx.sx.v0_units, ctx.sx.v01_units))
    removed = set(p.cpt_forms_removed) | set(p.cpt_forms_start_share_zero)
    rule_keys: set[tuple[str, str]] = set()
    pending_gen: list[tuple[Item, str]] = []
    enc = _Enc(ctx.tok)

    def lens_cb(it: Item, lead: str) -> Any:
        def cb(ids: list[int]) -> None:
            it.lens[lead] = len(ids)

        return cb

    for x in [*ctx.of("derived"), *ctx.of("qa")]:
        gen = x.role == "qa"
        led = {
            "in": 0,
            "attachable": 0,
            "dropped": dict.fromkeys(QA_DROPS, 0),
            "rule_qa_doc_end": 0,
        }
        if gen:
            ash = (A.read_measures(x.dir) or {}).get("qagen.answer_shape")
            if not isinstance(ash, Mapping) or ash.get("checked") is None:
                f.append(
                    checks.Finding(
                        "inputs.refiltered",
                        "input_not_refiltered",
                        f"문답 입력 `{x.name}` 의 measures 에 qagen.answer_shape.checked 가 없음 — 사후 정답 검사(재거름)를 거치지 않은 산출",
                    )
                )
                continue
        sampled = p.limit is not None and not A.is_sample(x.manifest, x.dir)
        bad: Counter[str] = Counter()
        gens: set[str] = set()
        for pos, r in enumerate(iter_shards(x.dir / "records")):
            if sampled and r.get("meta", {}).get("source_doc_id") not in ctx.docs:
                continue
            led["in"] += 1
            meta = r.get("meta") or {}
            sd = str(meta.get("source_doc_id"))
            if S.unit_hit(r, v0) is not None:
                bad["split.no_registered_units" if not gen else "gen.no_held_out"] += 1
                continue
            if gen:
                g = meta.get("gen") or {}
                gens.add(str((g.get("generator") or {}).get("name")))
                form = str(g.get("form"))
                tbl = GEN_FORMS.get(form)
            else:
                form = str(r.get("task_name"))
                tbl = RULE_FORMS.get(form)
            if tbl is None:
                bad[f"꼴 대응표에 없는 꼴 {form}"] += 1
                continue
            why = None
            d = ctx.docs.get(sd)
            if (h := S.unit_hit(r, v01)) is not None:
                why = (
                    "exclude_doc_v01"
                    if h[1].get("train_policy") == "exclude_doc"
                    else "registered_unit_v01"
                )
            elif d is None or d.kind != "domain":
                why = "no_doc"
            elif tbl["synth"] in removed:
                why = "form_removed"
            elif (b := S.block_source(r, ctx.sx.block, ctx.sx.block_ids)) is not None:
                why = "blocklist"
                ctx.block_from[b] += 1
            chunk = None
            if why is None and gen:
                g = meta.get("gen") or {}
                c = chunk_by_id.get(str(g.get("unit_id")))
                if c is None or c[0] != sd:
                    why = "no_chunk"
                elif c[1] != g.get("chunk_sha256"):
                    why = "chunk_sha"
                else:
                    chunk = str(g.get("unit_id"))
            elif why is None:
                assert d is not None
                chunk, at_end = _rule_chunk(d, meta.get("unit_key"))
                if chunk is None:
                    why = "no_chunk"
                led["rule_qa_doc_end"] += int(at_end and chunk is not None)
            if why is not None:
                led["dropped"][why] += 1
                continue
            ans = str((meta.get("qa") or {}).get("answer") or r["messages"][-1]["content"])
            text = item_text(r, gen, p.qa_answer_render)
            it = Item(
                id=str(r["id"]),
                kind="gen" if gen else "rule",
                source=str(meta.get("source") or (d.source if d else "")),
                doc=sd,
                chunk=chunk,
                form=form,
                judged=bool(tbl["judged"]),
                two_hop=bool(tbl["two_hop"]),
                exposure_key=f"{sd}#{meta.get('unit_key') or ''}",
                flags=tuple(
                    str(x)
                    for x in (meta.get("gen") or {}).get("flags") or []
                    if str(x).startswith("eval_similar")
                ),
                inp=x.key,
                pos=pos,
            )
            for lead in item_leads(ctx, it):
                enc.add(qa_piece_text(text, lead), lens_cb(it, lead))
            if gen:
                # 같은 사실 열쇠의 답 = 렌더 글의 「답: 」 뒤(근거 줄 앞) — 옛 판과 같은 자름
                it.ans_key = N.norm(
                    text.split(f"\n{QA_A}", 1)[1].split(f"\n{QA_E}", 1)[0]
                    if f"\n{QA_A}" in text
                    else ""
                )
                pending_gen.append((it, x.key))
            else:
                rule_keys.add((sd, N.norm(ans)))
                ctx.items.append(it)
                led["attachable"] += 1
        if gen and len(gens) > 1:
            bad["gen.single_model"] += 1
        for k, n in sorted(bad.items()):
            f.append(
                checks.Finding(
                    "inputs.gen_no_held_out"
                    if k == "gen.no_held_out"
                    else "inputs.boundary_recheck",
                    "input_invalid",
                    f"{x.key}({x.name}) {k}: {n} 건",
                )
            )
        ctx.qa_ledger[x.key] = led
    enc.flush()
    for (
        it,
        key,
    ) in (
        pending_gen
    ):  # 같은 사실이 두 생산자에서 오면 생성 쪽을 버림(qagen 「덮음」 열쇠 — §19.4.1 ④)
        if (it.doc, it.ans_key) in rule_keys:
            ctx.qa_ledger[key]["dropped"]["dup_rule"] += 1
            continue
        ctx.items.append(it)
        ctx.qa_ledger[key]["attachable"] += 1


def _lead(prev: str) -> str:
    return "" if prev.endswith("\n\n") else ("\n" if prev.endswith("\n") else "\n\n")


def qa_piece_text(text: str, lead: str) -> str:
    return lead + text + "\n\n"


def item_len(it: Item, lead: str) -> int:
    return it.lens[lead]


# ───────────────────────────── 계획 ─────────────────────────────


@dataclass
class Unit:
    doc: str
    occ: int  # 도메인 = 등장 번호(0..), 되새김 = 0
    order: str
    phase: str = "main"
    qa: list[list[str]] = field(default_factory=list)  # 조각별 붙인 문항 id
    tokens: int = 0
    text_tokens: int = 0
    qa_tokens: int = 0


@dataclass
class Plan:
    units: list[Unit]
    shares: dict[str, dict[str, Any]]
    epochs: dict[str, Any]
    qa_attach: dict[str, Any]
    replay_plan: dict[str, Any]
    phases: dict[str, Any]
    low_dropped: int
    failing: list[str]


def _rule(
    key: str,
    kind: str,
    nominal: Any,
    num: float,
    den: float,
    tol: float,
    basis: str,
    *,
    enforced: bool = True,
    slack: float | None = None,
) -> dict[str, Any]:
    real = (num / den) if den else None
    if kind == "cap":
        ok = real is None or num <= nominal * den + 1e-9
    elif real is None:
        ok = False
    else:
        ok = abs(real - nominal) <= (slack if slack is not None else tol) + 1e-12
    return {
        "key": key,
        "kind": kind,
        "nominal": nominal,
        "realized": real,
        "tolerance": tol if kind != "cap" else 0.0,
        "basis": basis,
        "numerator": num,
        "denominator": den,
        "enforced": enforced,
        "ok": bool(ok),
    }


def _select(ctx: Ctx, units: list[Unit], pools: dict[str, list[Item]], banned: set[str]) -> Counter:
    """등장마다 조각별로 문항을 고른다 — 순서 sha256(seed:조각:등장:문항), 안 쓴 문항 먼저(distinct), 다 쓰면 반복 상한까지.
    양 = 그 구간 값 × 조각 토큰 ÷ 1000 을 넘지 않는 데까지(넘는 문항은 건너뜀). 반환 = 문항별 사용 수."""
    p = ctx.params
    assert p is not None and p.instruction_mix_per_1k is not None
    used: Counter[str] = Counter()
    for u in units:
        d = ctx.docs[u.doc]
        u.qa = [[] for _ in d.piece_lens]
        if d.kind != "domain" or not d.chunks:
            continue
        rate = (
            p.instruction_mix_per_1k.anneal
            if u.phase == "anneal"
            else p.instruction_mix_per_1k.main
        )
        if p.instruction_mix_placement == "anneal_only" and u.phase != "anneal":
            rate = 0.0
        if rate <= 0:
            continue
        for ci, c in enumerate(d.chunks):
            pool = [it for it in pools.get(c["id"], ()) if it.id not in banned]
            if not pool:
                continue
            budget = rate * d.piece_lens[ci] / 1000.0
            cand = sorted(pool, key=lambda it: _h(f"{p.seed}:{c['id']}:{u.occ}:{it.id}"))
            if p.instruction_mix_distinct_per_occurrence:
                cand = sorted(
                    cand, key=lambda it: used[it.id]
                )  # 안정 정렬 — 덜 쓴 문항 먼저, 같은 수 안은 sha 순
            acc, lead = 0, _lead(c["tail"])  # 붙인 문항 뒤는 늘 「\n\n」 으로 끝나 앞 이음 「」
            for it in cand:
                if used[it.id] >= p.instruction_mix_max_repeats:
                    continue
                n = item_len(it, lead)
                if acc + n > budget:
                    continue
                acc += n
                lead = ""
                u.qa[ci].append(it.id)
                used[it.id] += 1
    return used


def _unit_tokens(ctx: Ctx, u: Unit, items: dict[str, Item], extra: int) -> None:
    d = ctx.docs[u.doc]
    qa = 0
    for ci, ids in enumerate(u.qa):
        lead = (
            _lead(d.chunks[ci]["tail"]) if d.chunks else ""
        )  # 조각 없는 문서에는 문항이 붙지 않음
        for qid in ids:
            qa += item_len(items[qid], lead)
            lead = ""
    u.text_tokens, u.qa_tokens = d.tokens_text, qa
    u.tokens = extra + d.tokens_text + qa


def _caps_violations(
    ctx: Ctx, units: list[Unit], items: dict[str, Item]
) -> tuple[dict[str, Counter], set[str]]:
    """원천 갈래별 꼴 몫을 붙인 쓰임(등장·조각·문항) 단위로 덜어 맞춤 — 넘는 꼴 가운데 가장 많이 넘은 꼴의 쓰임을 순서 끝(마지막 등장)부터 하나씩 뺌.
    뺄수록 분모도 줄므로 매번 다시 잼(단조 감소라 끝남). 반환 = (갈래별 꼴 수, 뺀 쓰임 수 — 갈래별). 뺀 자리를 다른 꼴로 다시 채우지는 않음(회차 메모)."""
    p = ctx.params
    assert p is not None and p.qa_type_caps is not None
    caps = p.qa_type_caps
    uses: dict[str, list[tuple[int, int, str]]] = defaultdict(
        list
    )  # 갈래 → [(등장 순번, 조각, 문항)] 순서대로
    for ui, u in enumerate(units):
        for ci, ids in enumerate(u.qa):
            for q in ids:
                uses[items[q].source].append((ui, ci, q))
    counts: dict[str, Counter] = {}
    removed: Counter[str] = Counter()

    def use_key(
        x: tuple[int, int, str],
    ) -> str:  # 고르기와 같은 열쇠 — 구간(순서 위치)과 무관하게 고루 덜어냄
        u = units[x[0]]
        return _h(f"{p.seed}:{ctx.docs[u.doc].chunks[x[1]]['id']}:{u.occ}:{x[2]}")

    for br, us in uses.items():
        us.sort(key=use_key)
        c: Counter[str] = Counter()
        stacks: dict[str, list[int]] = defaultdict(list)
        for j, (_ui, _ci, q) in enumerate(us):
            for k in _cats(items[q]):
                c[k] += 1
                stacks[k].append(j)
        t = len(us)
        gone: set[int] = set()
        while t > 0:
            worst, excess = None, 0.0
            for k, n in c.items():
                ex = n - _cap_of(caps, k) * t
                if ex > excess + 1e-9:
                    worst, excess = k, ex
            if worst is None:
                break
            st = stacks[worst]
            while st and st[-1] in gone:
                st.pop()
            j = st.pop()
            gone.add(j)
            ui, ci, q = us[j]
            units[ui].qa[ci].remove(q)
            for k in _cats(items[q]):
                c[k] -= 1
            t -= 1
            removed[br] += 1
        c["_total"] = t
        counts[br] = c
    return counts, removed


def _cats(it: Item) -> list[str]:
    out = [f"form.{it.form}"]
    if it.judged:
        out.append("judged_task_like")
    if it.two_hop:
        out.append("structural_2hop")
    if it.kind == "gen":
        out.append("model_generated")
    return out


def _cap_of(caps: Any, k: str) -> float:
    if k.startswith("form."):
        return float(caps.per_form_max)
    return float(getattr(caps, f"{k}_max"))


def _boundary(units: list[Unit], share: float) -> int:
    """끝에서부터 누적 토큰이 전체의 share 이상이 되는 첫 자리(뒤쪽 = 감쇠 구간)."""
    total = sum(u.tokens for u in units)
    acc, b = 0, len(units)
    while b > 0 and acc < share * total:
        b -= 1
        acc += units[b].tokens
    return b


def plan(ctx: Ctx, prefix_len: int) -> Plan:
    p = ctx.params
    assert (
        p is not None
        and p.seed is not None
        and p.share_tolerance is not None
        and p.qa_type_caps is not None
    )
    extra = prefix_len + 1
    tol = p.share_tolerance
    fail: list[str] = []
    # ① 저관련 판례 상한(판례 그룹 원문 토큰 × 반복) — 넘으면 저관련 문서를 sha256(seed:문서) 순 끝에서 덜어냄
    shares: dict[str, dict[str, Any]] = {}
    low_dropped = 0
    prec = [d for d in ctx.docs.values() if d.group == PRECEDENT_GROUP]
    if prec and p.precedent_low_relevance_max_share is not None:
        ep = p.epochs_max.get(PRECEDENT_GROUP, 1)
        tot = sum((d.tokens_text + extra) * ep for d in prec)
        low = sorted((d for d in prec if d.low), key=lambda d: _h(f"{p.seed}:{d.id}"))
        lt = sum((d.tokens_text + extra) * ep for d in low)
        cap = p.precedent_low_relevance_max_share
        while low and lt > cap * tot + 1e-9:
            d = low.pop()
            lt -= (d.tokens_text + extra) * ep
            tot -= (d.tokens_text + extra) * ep
            del ctx.docs[d.id]
            ctx.doc_ledger[d.inp]["out"] -= 1
            ctx.doc_ledger[d.inp]["dropped"]["low_relevance"] += 1
            low_dropped += 1
        shares["precedent_low_relevance"] = _rule(
            "cpt.precedent_low_relevance_max_share", "cap", cap, lt, tot, 0.0, "source_tokens"
        )
    # ② 등장 계획 — 도메인 문서는 그룹 반복 상한만큼 원문으로(재서술 몫 0)
    dom = sorted(
        (
            Unit(d.id, k, _h(f"{p.seed}:{d.id}:{k}"))
            for d in ctx.docs.values()
            if d.kind == "domain"
            for k in range(p.epochs_max[d.group or ""])
        ),
        key=lambda u: u.order,
    )
    items = {it.id: it for it in ctx.items if it.doc in ctx.docs}
    pools: dict[str, list[Item]] = defaultdict(list)
    for it in items.values():
        if it.chunk is not None:
            pools[it.chunk].append(it)
    # ③④⑤ 고르기 ↔ 구간 — 구간 값이 고르기를 바꾸므로 경계가 멈출 때까지(최대 6번), 안에서 꼴 몫 상한(빼고 다시 채움)
    b_prev = None
    counts: dict[str, Counter] = {}
    removed: Counter[str] = Counter()
    used_free: Counter[str] = Counter()
    for it_n in range(7):
        used_free = _select(ctx, dom, pools, set())
        counts, removed = _caps_violations(ctx, dom, items)
        for u in dom:
            _unit_tokens(ctx, u, items, extra)
        if it_n == 6:
            break
        b = _boundary(dom, p.anneal_share)
        if b == b_prev:
            break
        for i, u in enumerate(dom):
            u.phase = "anneal" if i >= b else "main"
        b_prev = b
    # 문답 풀이 있는데 상한 때문에 하나도 못 붙인 갈래 — 계약 「그래도 못 맞추면 share_unmet」(규칙 문답 없는 갈래의 모델 생성 상한)
    pool_by_br = Counter(it.source for it in items.values() if it.chunk is not None)
    used_by_br = Counter(items[q].source for u in dom for ids in u.qa for q in ids)
    free_by_br: Counter[str] = Counter()
    for q, n in used_free.items():
        free_by_br[items[q].source] += n
    caps = p.qa_type_caps
    for br in sorted(pool_by_br):
        c = counts.get(br, Counter())
        t = c.get("_total", 0)
        for k in sorted({k for it in items.values() if it.source == br for k in _cats(it)}):
            shares[f"qa_type.{br}.{k}"] = _rule(
                f"cpt.qa_type_caps.{'per_form_max' if k.startswith('form.') else k + '_max'}",
                "cap",
                _cap_of(caps, k),
                c.get(k, 0),
                t,
                0.0,
                "items",
            )
        if t == 0 and free_by_br.get(br, 0) > 0:
            shares[f"qa_type.{br}.attachable"] = {
                "key": "cpt.qa_type_caps",
                "kind": "min",
                "nominal": "> 0",
                "realized": 0,
                "tolerance": 0.0,
                "basis": "items",
                "numerator": 0,
                "denominator": free_by_br[br],
                "enforced": True,
                "ok": False,
            }
    # ⑥ 되새김 — 명목 총량 = 도메인 ÷ (1 − 비율), 채널 몫 = 되새김 명목 × 채널 비율. 반복 없음(D2-0522 Q2-175 ⑦)
    dom_t = sum(u.tokens for u in dom)
    r = p.replay_ratio
    rep_nominal = dom_t * r / (1 - r) if r < 1 else 0.0
    tot_ratio = sum(p.channel_ratio.values()) or 1.0
    rep_units: list[Unit] = []
    replay_plan: dict[str, Any] = {}
    en = p.english_channel
    for ch in sorted(p.channel_ratio):
        quota = rep_nominal * p.channel_ratio[ch] / tot_ratio
        docs = [d for d in ctx.docs.values() if d.kind == "replay" and d.channel == ch]
        eligible = sum(d.tokens_text + extra for d in docs)
        first = ENGLISH_PRIMARY.get(en.primary) if (ch == EN_CHANNEL and en is not None) else None
        docs.sort(key=lambda d: (d.source != first, _h(f"{p.seed}:{d.id}")))
        # Gutenberg 상한은 실현 채널 토큰에 대해(재료가 모자라 채널이 덜 차도 몫을 넘지 않게) — 들일 때마다 gut + n ≤ 상한 × (acc + n)
        gut_cap = en.gutenberg_max_share if (ch == EN_CHANNEL and en is not None) else None
        acc = gut = 0
        took: list[Doc] = []
        for d in docs:
            if acc >= quota:
                break
            n = d.tokens_text + extra
            if (
                d.source == GUTENBERG
                and gut_cap is not None
                and gut + n > gut_cap * (acc + n) + 1e-9
            ):
                continue
            took.append(d)
            acc += n
            gut += n if d.source == GUTENBERG else 0
        rep_units += [Unit(d.id, 0, _h(f"{p.seed}:{d.id}")) for d in took]
        replay_plan[ch] = {
            "planned": round(quota),
            "eligible": eligible,
            "realized": acc,
            "lost": max(0, round(quota) - acc),
        }
        if ch == EN_CHANNEL and en is not None:
            shares["gutenberg"] = _rule(
                "replay.english_channel.gutenberg_max_share",
                "cap",
                en.gutenberg_max_share,
                gut,
                acc,
                0.0,
                "tokens",
            )
    for u in rep_units:
        _unit_tokens(ctx, u, items, extra)
    rep_units.sort(key=lambda u: u.order)
    rep_t = sum(u.tokens for u in rep_units)
    total = dom_t + rep_t
    # 되새김을 두 구간에 같은 비율로 — 도메인 감쇠 몫과 같은 몫이 되는 자리에서 자름
    dom_anneal = sum(u.tokens for u in dom if u.phase == "anneal")
    share_d = (dom_anneal / dom_t) if dom_t else p.anneal_share
    acc = 0
    for u in rep_units:
        u.phase = "main" if acc < (1 - share_d) * rep_t else "anneal"
        acc += u.tokens
    units = dom + rep_units
    anneal_t = sum(u.tokens for u in units if u.phase == "anneal")
    big = max((u.tokens for u in units), default=0)
    shares["anneal_tokens"] = _rule(
        "cpt.anneal_share",
        "target",
        p.anneal_share,
        anneal_t,
        total,
        tol.share_abs,
        "tokens",
        slack=max(tol.share_abs, (big / total) if total else 0.0),
    )
    shares["replay"] = _rule(
        "cpt.replay_ratio", "target", r, rep_t, total, tol.share_abs, "tokens", enforced=False
    )
    for ch in sorted(p.channel_ratio):
        shares[f"channel.{ch}"] = _rule(
            f"replay.channel_ratio.{ch}",
            "target",
            p.channel_ratio[ch] / tot_ratio,
            replay_plan[ch]["realized"],
            rep_t,
            tol.share_abs,
            "tokens",
            enforced=False,
        )
    for ph in PHASES:
        txt = sum(u.text_tokens for u in dom if u.phase == ph and ctx.docs[u.doc].chunks)
        qa = sum(u.qa_tokens for u in dom if u.phase == ph)
        nom = getattr(p.instruction_mix_per_1k, ph)
        if p.instruction_mix_placement == "anneal_only" and ph == "main":
            nom = 0.0
        shares[f"qa_per_1k.{ph}"] = _rule(
            f"cpt.instruction_mix_per_1k_source_tokens.{ph}",
            "cap",
            nom / 1000.0,
            qa,
            txt,
            0.0,
            "tokens",
        )
    budget = p.budget_tokens
    shares["budget"] = _rule(
        "cpt.budget_tokens", "target", 1.0, total, budget or 0, tol.budget_rel, "tokens"
    )
    for k, s in shares.items():
        if s["enforced"] and not s["ok"] and k not in fail:
            fail.append(k)
    # measures 재료
    occ = Counter(u.doc for u in dom)
    epochs = {
        g: {
            "cap": p.epochs_max[g],
            "docs": sum(1 for d in ctx.docs.values() if d.group == g),
            "occurrences": sum(n for dd, n in occ.items() if ctx.docs[dd].group == g),
        }
        for g in sorted({d.group for d in ctx.docs.values() if d.group})
    }
    used = Counter(q for u in dom for ids in u.qa for q in ids)
    qa_attach: dict[str, Any] = {}
    for ph in PHASES:
        us = [u for u in dom if u.phase == ph]
        rep = Counter()
        seen: Counter[str] = Counter()
        for u in us:
            for ids in u.qa:
                for q in ids:
                    seen[q] += 1
        rep.update(seen.values())
        short = sum(
            1
            for u in us
            for ci, ids in enumerate(u.qa)
            if not ids and ctx.docs[u.doc].chunks and pools.get(ctx.docs[u.doc].chunks[ci]["id"])
        )
        qa_attach[ph] = {
            "attached": sum(seen.values()),
            "items": len(seen),
            "pool_short_chunks": short,
            "repeats": {str(k): v for k, v in sorted(rep.items())},
        }
    qa_attach["total"] = {
        "pool_items": len(items),
        "attached": sum(used.values()),
        "distinct": len(used),
        "max_repeats": max(used.values(), default=0),
        "dropped_by_cap": sum(removed.values()),
        "by_source": {
            br: {
                "pool": pool_by_br[br],
                "attached": used_by_br.get(br, 0),
                "attached_without_caps": free_by_br.get(br, 0),
                "dropped_by_cap": removed.get(br, 0),
            }
            for br in sorted(pool_by_br)
        },
    }
    phases = {
        ph: {
            "tokens": sum(u.tokens for u in units if u.phase == ph),
            "docs": sum(1 for u in units if u.phase == ph),
            "token_share": (sum(u.tokens for u in units if u.phase == ph) / total)
            if total
            else None,
        }
        for ph in PHASES
    }
    return Plan(units, shares, epochs, qa_attach, replay_plan, phases, low_dropped, fail)


# ───────────────────────────── precheck ─────────────────────────────


def precheck(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None
) -> tuple[list[checks.Finding], Ctx]:
    """blend 의 시작 전 전수 조사 — 설정 읽기·값·입력 경계·판 6·원천 배정·조각 덮음·문답 잇기·계획(몫·예산)·출력 자리. 계획은 run 이 그대로 씀."""
    f: list[checks.Finding] = []
    out = Path(out)
    ctx = load_inputs(raw, out, f)
    p = ctx.params
    if p is None:
        return f, ctx
    cf, ctx.config_counts = CR.check(
        {v: getattr(p, v) for v in VIEW_PARAMS},
        p.model_dump(mode="json"),
        {
            k: (v.default if not v.is_required() else None)
            for k, v in BlendParams.model_fields.items()
        },
        BLEND,
        CR.CONFIG_READS,
    )
    f += [checks.Finding(x.item, x.error, x.message) for x in cf]
    f += _value_findings(p)
    grp, chan, fa = _assign(p)
    f += fa
    if p.rephrase:
        f.append(
            checks.Finding(
                "inputs.rephrase_allowed",
                "rephrase_not_allowed",
                f"재서술 몫이 {p.rephrase_replace_repeat_share} 인데 재서술 입력 {len(p.rephrase)} 개가 들어옴(D2-0511) — 레시피에서 뺍니다",
            )
        )
    want = (
        len(p.corpus)
        + len(p.chunks)
        + len(p.qa)
        + len(p.derived)
        + len(p.rephrase)
        + len(p.blocklist_add)
        + 4
        + int(p.marks is not None)
    )
    if len(ctx.inputs) != want or f:
        return f, ctx
    for x in ctx.inputs:
        try:
            why = checks._sample_problem(x.manifest, x.dir, consumer_is_sample=p.limit is not None)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(checks.Finding("inputs.not_sample", "input_is_sample", f"{x.key}: {why}"))
    ctx.sx = S.Ctx(
        inputs=[
            x
            for x in ctx.inputs
            if x.role in ("registry", "registry_v01", "blocklist", "blocklist_add", "tokenizer")
        ]
    )
    S._registry_findings(ctx.sx, f)
    S._blocklist_findings(ctx.sx, f)
    tctx = checks.Ctx(
        inputs=[
            checks.Input(x.role, x.index, x.ref, x.dir, x.manifest) for x in ctx.of("tokenizer")
        ]
    )
    checks._tokenizer_findings(tctx, f)
    ctx.tokenizer_line = tctx.tokenizer_line
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(checks.Finding("upstream.revoked", "upstream_revoked", msg))
    for x in [*ctx.of("corpus"), *ctx.of("qa"), *ctx.of("derived")]:
        if (x.manifest.get("rights") or {}).get("train", "deny") == "deny":
            f.append(
                checks.Finding(
                    "rights.train_allowed",
                    "rights_action_denied",
                    f"{x.key}({x.name}): rights.train = deny",
                )
            )
    reg = ctx.one("registry").manifest["content_id"]
    allowed = {reg, ctx.one("registry_v01").manifest["content_id"]}
    for x in [*ctx.of("corpus"), *ctx.of("qa"), *ctx.of("derived")]:
        regs = {
            pp["content_id"]
            for pp in x.manifest.get("parents") or []
            if pp.get("role") == "registry"
        }
        if regs and not regs <= allowed:
            f.append(
                checks.Finding(
                    "inputs.registry_same",
                    "input_invalid",
                    f"{x.key}({x.name}): parent registry 가 이 실행의 registry·registry_v01 가 아님",
                )
            )
    if f:
        return f, ctx
    marks = None
    if p.marks is not None:
        mx = ctx.one("marks")
        try:
            marks = V.Marks.read(mx.dir)
            for x in ctx.of("corpus"):
                V.require_marks(x.manifest, marks, x.manifest["content_id"])
        except (OSError, ValueError, KeyError) as e:
            f.append(checks.Finding("inputs.boundary_recheck", "input_invalid", f"marks: {e}"))
            return f, ctx
    shim = SimpleNamespace(
        context_to_cpt=p.context_to_cpt,
        exclude_surrogate=p.exclude_surrogate,
        excluded_sources=p.excluded_sources,
        limit=p.limit,
        doc_sample_share=1.0,
        doc_sample_seed=R.DOC_SAMPLE_SEED,
    )
    ctx.cctx = _CCtx(params=shim, reg_units=list(ctx.sx.v0_units), marks=marks)  # type: ignore[arg-type]
    from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리

    assert tctx.tok_dir is not None and tctx.audit is not None
    ctx.tok = Tokenizer.from_file(str(tctx.tok_dir / "tokenizer.json"))
    # 실규모 구조(D2-0532 ③): 조각 머리를 먼저 모으고(글은 지문만), 문서를 한 번 흘려 읽으며 덮음 검사·조각별 토큰 수를 셈 — 글·토큰은 남기지 않음
    per_doc, chunk_f = read_chunk_metas(ctx)
    bad = read_docs(ctx, grp, chan, f, per_doc)
    if f:
        return f, ctx
    f += chunk_f
    chunk_by_id = chunk_index(ctx, per_doc, bad, f)
    del per_doc
    read_qa(ctx, chunk_by_id, f)
    if f:
        return f, ctx
    ctx.plan = plan(ctx, len(tctx.bos_prefix or []))
    ctx._prefix = list(tctx.bos_prefix or [])  # type: ignore[attr-defined]
    ctx._eos = int(tctx.audit["doc_sep_id"])  # type: ignore[attr-defined]
    total = sum(u.tokens for u in ctx.plan.units)
    if p.budget_tokens is None:
        f.append(
            checks.Finding(
                "params.values_present",
                "param_value_missing",
                f"설정 `cpt.budget_tokens` 가 아직 정해지지 않았습니다(None). 지금 재료·설정으로 실현 총 토큰 = {total:,}"
                f"(도메인 {sum(u.tokens for u in ctx.plan.units if ctx.docs[u.doc].kind == 'domain'):,} · 되새김 {sum(u.tokens for u in ctx.plan.units if ctx.docs[u.doc].kind == 'replay'):,}) — 사람이 값을 정해 config.local.yaml 에 적습니다",
            )
        )
        return f, ctx
    for k in ctx.plan.failing:
        s = ctx.plan.shares.get(k)
        if s is None:
            continue
        if k.endswith(".attachable"):
            br = k.split(".")[1]
            f.append(
                checks.Finding(
                    "inputs.shares_feasible",
                    "share_unmet",
                    f"원천 갈래 `{br}`: 꼴 몫 상한(cpt.qa_type_caps) 안에서는 문답을 하나도 붙일 수 없습니다(상한 없이는 {s['denominator']} 건). "
                    f"이 갈래 문답 풀의 꼴 몫 {_pool_mix(ctx, br)} — 규칙 문답이 없거나 모자라 「모델 생성 ≤ {ctx.params.qa_type_caps.model_generated_max}」·"  # type: ignore[union-attr]
                    "「판정 과제와 같은 꼴」 상한을 지킬 수 없음(D2-0522 Q2-175 ①: 규칙 문답 경로를 먼저 만들거나 사람이 그 갈래 상한을 거둠)",
                )
            )
            continue
        f.append(
            checks.Finding(
                "inputs.shares_feasible",
                "share_unmet",
                f"{k} 몫이 설정과 맞지 않습니다 — 설정 {s['nominal']}({s['key']}, {s['kind']}), 지금 재료로 {s['realized']}({s['numerator']}/{s['denominator']}, 허용 ±{s['tolerance']})",
            )
        )
    if f:
        return f, ctx
    checks._output_findings(ctx, f, out, key_of)  # type: ignore[arg-type]
    return f, ctx


def _pool_mix(ctx: Ctx, br: str) -> dict[str, int]:
    c: Counter[str] = Counter()
    for it in ctx.items:
        if it.source == br and it.doc in ctx.docs:
            c["rule" if it.kind == "rule" else "generated"] += 1
            c["judged_task_like"] += it.judged
    return dict(sorted(c.items()))


# ───────────────────────────── 실행 ─────────────────────────────


def parents_of(p: BlendParams) -> list[dict[str, str]]:
    out = [{"role": "corpus", "content_id": r.content_id} for r in p.corpus]
    for role in ("chunks", "qa", "derived"):
        out += [{"role": role, "content_id": r.content_id} for r in getattr(p, role)]
    out += [
        {"role": k, "content_id": getattr(p, k).content_id}
        for k in ("registry", "registry_v01", "blocklist")
    ]
    out += [{"role": "blocklist_add", "content_id": r.content_id} for r in p.blocklist_add]
    out.append({"role": "tokenizer", "content_id": p.tokenizer.content_id})
    if p.marks is not None:
        out.append({"role": "marks", "content_id": p.marks.content_id})
    return out


def body_and_key(p: BlendParams, tokenizer_line: str | None) -> tuple[dict[str, Any], str]:
    from .cli import ROOT, SRC_DIR, engine_versions  # noqa: PLC0415 — 순환 방지

    params = {k: v for k, v in p.model_dump(mode="json").items() if k not in BLEND_CACHE_IGNORE}
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": BLEND,
        "contract_version": CONTRACT_VERSION,
        "params": params,
        "params_hash_excludes": list(BLEND_CACHE_IGNORE),
        "parents_in_run": {},
    }
    key = M.derivation_key(
        parents=parents_of(p),
        params_hash=M.params_hash(params),
        resolved_config_sha256=M.resolved_config_sha256(body=body),
        tool=TOOL,
        tool_version=TOOL_VERSION,
        engine="builtin",
        engine_versions=engine_versions(),
        contract_version=CONTRACT_VERSION,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=tokenizer_line,
        chat_line=None,
        seed=None,
    )
    return body, key


@dataclass
class Toks:
    """쓰기 때 다시 토큰화한 토큰의 임시 저장(부분 산출 폴더의 spool/tokens.i32 — 기계 바이트 순서 int32) — 문서는 조각을 차례로 이어 한 자리,
    문항은 (문항, 앞 이음) 마다 한 자리. 등장은 계획 순서(sha256)라 입력 순서와 달라 임시 저장이 필요함(같은 문서의 반복 등장은 한 벌만)."""

    path: Path
    doc_off: dict[str, int] = field(default_factory=dict)
    item_off: dict[tuple[str, str], tuple[int, int]] = field(default_factory=dict)
    doc_text: dict[str, str] = field(
        default_factory=dict
    )  # 재토큰화 검사(mix.retokenize)용 — 구간마다 앞 8 등장의 문서만
    item_text: dict[str, str] = field(default_factory=dict)
    mm: Any = None

    def get(self, off: int, n: int) -> bytes:
        return self.mm[off * 4 : (off + n) * 4] if n else b""

    def close(self) -> None:
        if self.mm is not None:
            self.mm.close()
            self.mm = None


def retok_units(pl: Plan) -> list[Unit]:
    """사후 검사 mix.retokenize 가 보는 등장 — 구간마다 쓰는 순서(sha256) 앞 8."""
    out: list[Unit] = []
    for ph in PHASES:
        out += sorted((u for u in pl.units if u.phase == ph), key=lambda u: u.order)[:8]
    return out


def materialize(ctx: Ctx, pl: Plan, spool: Path) -> Toks:
    """쓰기 때 입력을 다시 흘려 읽어 계획에 든 문서(조각별)·붙인 문항(쓰이는 앞 이음별)만 토큰화해 임시 저장에 씀.
    토큰 수가 계획 때 센 값과 다르면 입력이 실행 중에 바뀐 것이라 멈춤."""
    import mmap  # noqa: PLC0415

    p = ctx.params
    assert p is not None and ctx.cctx is not None
    shutil.rmtree(spool, ignore_errors=True)
    spool.mkdir(parents=True)
    toks = Toks(spool / "tokens.i32")
    items = _items_by_id(ctx)
    need_docs = {u.doc for u in pl.units}
    need: dict[str, set[str]] = defaultdict(set)
    for u in pl.units:
        d = ctx.docs[u.doc]
        for ci, ids in enumerate(u.qa):
            lead = _lead(d.chunks[ci]["tail"]) if d.chunks else ""
            for q in ids:
                need[q].add(lead)
                lead = ""
    rt = retok_units(pl)
    rt_docs = {u.doc for u in rt}
    rt_items = {q for u in rt for ids in u.qa for q in ids}
    off = 0
    bad: list[str] = []
    fh = open(toks.path, "wb")  # noqa: SIM115 — 콜백이 차례로 덧붙임

    def put(ids: list[int]) -> tuple[int, int]:
        nonlocal off
        a = array("i", ids)
        fh.write(a.tobytes())
        at, off = off, off + len(a)
        return at, len(a)

    def doc_cb(d: Doc, i: int) -> Any:
        def cb(ids: list[int]) -> None:
            at, n = put(ids)
            if i == 0:
                toks.doc_off[d.id] = at
            if n != d.piece_lens[i]:
                bad.append(f"문서 {d.id} 조각 {i}: 토큰 {n} ≠ 계획 {d.piece_lens[i]}")

        return cb

    def item_cb(it: Item, lead: str) -> Any:
        def cb(ids: list[int]) -> None:
            at, n = put(ids)
            toks.item_off[(it.id, lead)] = (at, n)
            if n != it.lens.get(lead):
                bad.append(f"문항 {it.id}: 토큰 {n} ≠ 계획 {it.lens.get(lead)}")

        return cb

    enc = _Enc(ctx.tok)
    try:
        for x in ctx.of("corpus"):
            # 계획에 든 문서는 이미 거름을 통과한 것 — 표본 id 훑기·거름 판정은 다시 하지 않음
            for r in doc_source(x, ctx.cctx, p):
                did, text = r["id"], r["text"]
                if did not in need_docs:
                    continue
                d = ctx.docs[did]
                if d.inp != x.key:
                    continue
                pieces = [text[c["start"] : c["end"]] for c in d.chunks] if d.chunks else [text]
                if len(pieces) != len(d.piece_lens):
                    bad.append(f"문서 {did}: 조각 수 {len(pieces)} ≠ 계획 {len(d.piece_lens)}")
                    continue
                for i, t in enumerate(pieces):
                    enc.add(t, doc_cb(d, i))
                if did in rt_docs:
                    toks.doc_text[did] = text
        enc.flush()
        want: dict[str, dict[int, Item]] = defaultdict(dict)
        for q in need:
            want[items[q].inp][items[q].pos] = items[q]
        for x in [*ctx.of("derived"), *ctx.of("qa")]:
            wp = want.get(x.key)
            if not wp:
                continue
            for pos, r in enumerate(iter_shards(x.dir / "records")):
                it = wp.get(pos)
                if it is None:
                    continue
                text = item_text(r, x.role == "qa", p.qa_answer_render)
                for lead in sorted(need[it.id]):
                    enc.add(qa_piece_text(text, lead), item_cb(it, lead))
                if it.id in rt_items:
                    toks.item_text[it.id] = text
        enc.flush()
    finally:
        fh.close()
    missing = len(need_docs - set(toks.doc_off)) + sum(
        1 for q, leads in need.items() for lead in leads if (q, lead) not in toks.item_off
    )
    if bad or missing:
        raise Fail(
            "postcheck_failed",
            f"쓰기 때 입력을 다시 읽은 토큰이 계획과 다름(입력이 실행 중에 바뀜?) — 어긋남 {len(bad)}·빠짐 {missing}: {bad[:3]}",
        )
    if off:
        with open(toks.path, "rb") as f:
            toks.mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    return toks


def unit_tokens(ctx: Ctx, u: Unit, prefix: list[int], eos: int, toks: Toks) -> array:
    """한 등장의 토큰열 = 접두 + (조각 → 그 조각에 붙인 문답)… + EOS — 문서 머리 BOS·끝 EOS 는 등장마다 한 번(판 5)."""
    d = ctx.docs[u.doc]
    seq = array("i", prefix)
    off = toks.doc_off[u.doc]
    for ci, n in enumerate(d.piece_lens):
        seq.frombytes(toks.get(off, n))
        off += n
        lead = _lead(d.chunks[ci]["tail"]) if d.chunks else ""
        for q in u.qa[ci] if ci < len(u.qa) else []:
            o, m = toks.item_off[(q, lead)]
            seq.frombytes(toks.get(o, m))
            lead = ""
    seq.append(eos)
    return seq


def unit_text(ctx: Ctx, u: Unit) -> list[str]:
    """한 등장의 글 조각들(재토큰화 검사용) — 조각 글과 문답 조각을 차례로(쓰기 때 다시 읽은 글로)."""
    d = ctx.docs[u.doc]
    toks: Toks = ctx._toks  # type: ignore[attr-defined]
    text = toks.doc_text[u.doc]
    parts: list[str] = []
    for ci in range(len(d.piece_lens)):
        prev = text[d.chunks[ci]["start"] : d.chunks[ci]["end"]] if d.chunks else text
        parts.append(prev)
        for q in u.qa[ci] if ci < len(u.qa) else []:
            piece = qa_piece_text(toks.item_text[q], _lead(prev))
            parts.append(piece)
            prev = piece
    return parts


def _items_by_id(ctx: Ctx) -> dict[str, Item]:
    m = getattr(ctx, "_items_map", None)
    if m is None:
        m = {it.id: it for it in ctx.items}
        ctx._items_map = m  # type: ignore[attr-defined]
    return m


def blend_meaning() -> dict[str, Any]:
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in checks.BLEND_MEASURES},
    }


def run_blend(bundle: Mapping[str, Any], out: Path, t0: float) -> dict[str, Any]:
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(ROLE)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            "params 꾸러미에 outputs.binidx(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(c: Any) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(c.params, c.tokenizer_line)
        return k, b

    key_of.name = name  # type: ignore[attr-defined]
    findings, ctx = precheck(raw, out, key_of=key_of)
    if findings:
        from .cli import _precheck_fail  # noqa: PLC0415

        raise _precheck_fail(findings)
    p, pl = ctx.params, ctx.plan
    assert p is not None and pl is not None and ctx.key is not None and ctx.body is not None
    from .cli import BREAK_ENV, CRASH_EXIT, _crash_after, _peak_rss_mb, engine_versions, test_knobs  # noqa: PLC0415

    knobs = test_knobs()
    if ctx.hit is not None and knobs is None:
        K.record(out, ctx.key, ctx.hit)
        return {ROLE: ctx.hit.relative_to(out).as_posix(), "cached": {ROLE: True}}
    prefix, eos = ctx._prefix, ctx._eos  # type: ignore[attr-defined]
    part = P.Partial(out, ctx.key, STAGE)
    crash_after = _crash_after(knobs)
    written = 0
    datasets: list[dict[str, Any]] = []
    lines: list[str] = []  # docs.jsonl.zst 줄 — 사전 대신 dumps 한 글로(실규모 구조)
    used: Counter[str] = Counter()
    items = _items_by_id(ctx)
    spool = part.root / "spool"
    toks = materialize(
        ctx, pl, spool
    )  # 입력을 다시 흘려 읽어 계획에 든 문서·문항만 토큰화(D2-0532 ③)
    ctx._toks = toks  # type: ignore[attr-defined]
    for ph in PHASES:
        us = sorted((u for u in pl.units if u.phase == ph), key=lambda u: u.order)
        lengths: list[int] = []
        files: list[str] = []
        for c in range(0, max(1, -(-len(us) // DOCS_PER_PIECE))):
            chunk = us[c * DOCS_PER_PIECE : (c + 1) * DOCS_PER_PIECE]
            if not chunk:
                break
            rname = f"{ph}.c{c:06d}"
            fname = f"{rname}.bin"
            sig = "sha256:" + _h(
                ctx.key
                + "\n"
                + rname
                + "\n"
                + "\n".join(
                    f"{u.doc}\x1f{u.occ}\x1f{','.join(q for ids in u.qa for q in ids)}"
                    for u in chunk
                )
            )
            r = part.done(rname, sig)
            if r is None:
                part.claim(rname, sig)
                ids = array("i")
                ln: list[int] = []
                for u in chunk:
                    seq = unit_tokens(ctx, u, prefix, eos, toks)
                    ids += seq
                    ln.append(len(seq))
                part.write_file(fname, B.tokens_bytes(ids))
                r = part.complete(rname, sig, {"lengths": ln}, [fname])
                written += 1
                if crash_after and written >= crash_after:
                    print(f"{TOOL}: 시험용 중단({BREAK_ENV}={knobs})", file=sys.stderr, flush=True)
                    import os  # noqa: PLC0415

                    os._exit(CRASH_EXIT)
            files.append(fname)
            base = len(lengths)
            lengths += r["lengths"]
            for k, u in enumerate(chunk):
                d = ctx.docs[u.doc]
                qids = [q for ids_ in u.qa for q in ids_]
                used.update(qids)
                lines.append(
                    dumps(
                        {
                            "dataset": ph,
                            "index": base + k,
                            "doc_id": u.doc,
                            "tokens": r["lengths"][k],
                            "doc_role": "corpus",
                            "phase": ph,
                            "occurrence": u.occ,
                            "kind": d.kind,
                            "source": d.source,
                            "group": d.group,
                            "channel": d.channel,
                            "low_relevance": d.low,
                            "chunked": bool(d.chunks),
                            "text_tokens": u.text_tokens,
                            "qa_tokens": u.qa_tokens,
                            "qa_ids": qids,
                        }
                    )
                )
        datasets.append(
            {
                "name": ph,
                "path": f"data/{ph}",
                "docs": len(lengths),
                "tokens": sum(lengths),
                "_lengths": lengths,
                "_files": files,
            }
        )
    total = sum(ds["tokens"] for ds in datasets)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / "data").mkdir()
    for ds in datasets:
        with open(w.path / f"{ds['path']}.bin", "wb") as fh:
            for fname in ds["_files"]:
                with open(part.dir / fname, "rb") as src:
                    shutil.copyfileobj(src, fh)
        (w.path / f"{ds['path']}.idx").write_bytes(B.index_bytes(ds["_lengths"]))
    toks.close()
    write_jsonl_lines_zst(w.path / "docs.jsonl.zst", lines)
    del lines
    qa_rows = [
        {
            "id": q,
            "kind": items[q].kind,
            "source": items[q].source,
            "doc": items[q].doc,
            "chunk": items[q].chunk,
            "form": items[q].form,
            "cats": _cats(items[q]),
            "exposure_key": items[q].exposure_key,
            "count": used[q],
        }
        for q in sorted(used)
    ]
    write_jsonl_zst(w.path / "qa_items.jsonl.zst", qa_rows)
    expo = Counter()
    for q, n in used.items():
        expo[items[q].exposure_key] += n
    expo_rows = [
        {"exposure_key": k, "count": n, "by_channel": {"cpt_qa": n}}
        for k, n in sorted(expo.items())
    ]
    write_jsonl_zst(w.path / "exposure.jsonl.zst", expo_rows)
    blend = {
        "format": checks.BLEND_FORMAT,
        "dtype": B.DTYPE,
        "tokenizer_line": ctx.tokenizer_line,
        "doc_sep_id": eos,
        "bos_prefix_ids": prefix,
        "seq_len_hint": None,
        "render": RENDER,
        "qa_answer_render": p.qa_answer_render,
        "phases": [
            {
                "name": ds["name"],
                "token_share": (ds["tokens"] / total) if total else 0.0,
                "datasets": [
                    {
                        "name": ds["name"],
                        "path": ds["path"],
                        "docs": ds["docs"],
                        "tokens": ds["tokens"],
                        "parent_role": "corpus",
                        "doc_role": "corpus",
                        "weight": 1.0,
                    }
                ],
            }
            for ds in datasets
        ],
        "anneal_share": p.anneal_share,
    }
    (w.path / "blend.json").write_text(
        json.dumps(blend, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    M.write_resolved_config(w.path, body=ctx.body)
    v01_add = S.added_units(ctx.sx.v0_units, ctx.sx.v01_units) if ctx.sx else []
    doc_drop = {k: sum(v["dropped"][k] for v in ctx.doc_ledger.values()) for k in DOC_DROPS}
    qa_drop = {k: sum(v["dropped"][k] for v in ctx.qa_ledger.values()) for k in QA_DROPS}
    sample = None
    if p.limit is not None:
        sample = {
            "limit": p.limit,
            "units_in": ctx.sample_in,
            "units_taken": sum(v["in"] for v in ctx.doc_ledger.values()),
            "no_extrapolation": "blend 는 이 판에서 외삽하지 않음(계획이 전체 문서를 봄 — 표본 실측으로 따로 잼)",
        }
    hist = Counter(expo.values())
    meas: dict[str, Any] = {
        "mix.datasets": {
            ds["name"]: {
                "docs": ds["docs"],
                "tokens": ds["tokens"],
                "chars": None,
                "weight": (ds["tokens"] / total) if total else 0.0,
            }
            for ds in datasets
        },
        "mix.tokens_total": total,
        "mix.shares": pl.shares,
        "mix.blend_ledger": {
            "docs": {
                "in": sum(v["in"] for v in ctx.doc_ledger.values()),
                "out": sum(v["out"] for v in ctx.doc_ledger.values()),
                "dropped": doc_drop,
                "by_input": ctx.doc_ledger,
            },
            "qa": {
                "in": sum(v["in"] for v in ctx.qa_ledger.values()),
                "attachable": sum(v["attachable"] for v in ctx.qa_ledger.values()),
                "dropped": qa_drop,
                "rule_qa_doc_end": sum(v["rule_qa_doc_end"] for v in ctx.qa_ledger.values()),
                "by_input": ctx.qa_ledger,
            },
            "units": {
                "domain_occurrences": sum(1 for u in pl.units if ctx.docs[u.doc].kind == "domain"),
                "replay_docs": sum(1 for u in pl.units if ctx.docs[u.doc].kind == "replay"),
            },
        },
        "mix.domain_epochs": pl.epochs,
        "mix.qa_attach": pl.qa_attach,
        "mix.replay_plan": pl.replay_plan,
        "mix.phases": pl.phases,
        "mix.instruction_mix_status": p.instruction_mix_status,
        "mix.rephrase": {"share": p.rephrase_replace_repeat_share, "records": 0},
        "mix.config_reads": ctx.config_counts,
        "mix.exposure": {
            "keys": len(expo_rows),
            "max_count": max(expo.values(), default=0),
            "hist": {str(k): v for k, v in sorted(hist.items())},
        },
        "mix.eval_marked_residual": None,
        "mix.eval_similar": dict(
            sorted(
                Counter(
                    fl for q, n in used.items() for fl in items[q].flags for _ in range(n)
                ).items()
            )
        ),
        "mix.v01": {
            "added_units": len(v01_add),
            "by_policy": {
                pol: sum(1 for u in v01_add if u.get("train_policy") == pol)
                for pol in ("exclude_doc", "exclude_item")
            },
            "dropped_docs": doc_drop["exclude_doc_v01"],
            "dropped_dup_cluster": None,
            "dropped_records": qa_drop["registered_unit_v01"] + qa_drop["exclude_doc_v01"],
        },
        "mix.blocklist_dropped_by_source": {
            s: ctx.block_from.get(s, 0) for s in ("blocklist", "add")
        },
        "mix.sample": sample,
        "mix.extrapolated_full": None,
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.test_knobs": knobs,
    }
    probs = postcheck(w.path, out=out, measures=meas, params_raw=ctx.body["params"], ctx=ctx)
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
    assert set(meas) == checks.BLEND_MEASURES, sorted(set(meas) ^ checks.BLEND_MEASURES)
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(blend_meaning(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {STAGE} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(p, k) for k in BLEND_CACHE_IGNORE},
    )
    final = w.commit(
        {
            "contract_version": CONTRACT_VERSION,
            "resumed_from": P.resumed_from(part),
            "derivation_key": ctx.key,
            "name": name,
            "type": OUT_TYPE,
            "provenance_class": "derived",
            "parents": parents_of(p),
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
            "rights": A.rights_min(
                [
                    x.manifest.get("rights") or {}
                    for x in [*ctx.of("corpus"), *ctx.of("qa"), *ctx.of("derived")]
                ]
            ),
            "measures": M.MEASURES_NAME,
        }
    )
    if post := postcheck(final, out=out):
        print(f"{TOOL}: 경고 — commit 뒤 재검사 실패 {post[:3]}", file=sys.stderr)
    if knobs is None:
        K.record(out, ctx.key, final)
    if not P.cleanup(out, ctx.key):
        print(f"{TOOL}: 경고 — 부분 산출물(_partial)을 지우지 못함(산출물은 완성)", file=sys.stderr)
    return {ROLE: final.relative_to(out).as_posix(), "cached": {ROLE: False}}


# ───────────────────────────── postcheck(산출 파일만 읽어 다시 셈) ─────────────────────────────


class _BinView:
    """bin 을 통째로 올리지 않고 int32(리틀 엔디언 — binidx 꼴) 자리를 읽음(mmap) — 사후 검사가 산출 크기에 비례하는 메모리를 쓰지 않게."""

    def __init__(self, p: Path) -> None:
        self.p = p
        self.f: Any = None
        self.mm: Any = None

    def __enter__(self) -> _BinView:
        import mmap  # noqa: PLC0415

        self.f = open(self.p, "rb")  # noqa: SIM115 — __exit__ 가 닫음
        if self.p.stat().st_size:
            self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        return self

    def __exit__(self, *_a: Any) -> None:
        if self.mm is not None:
            self.mm.close()
        self.f.close()

    def span(self, i: int, n: int) -> list[int]:
        if n <= 0 or self.mm is None or i < 0:
            return []
        a = array("i")
        b = self.mm[i * 4 : (i + n) * 4]
        a.frombytes(b[: len(b) - len(b) % 4])
        if sys.byteorder != "little":
            a.byteswap()
        return a.tolist()

    def at(self, i: int) -> int | None:
        v = self.span(i, 1)
        return v[0] if v else None


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
    ctx: Ctx | None = None,
) -> list[tuple[str, str]]:
    """binidx(구간 둘) 꼴 + 사후 재셈(mix.shares_recount·epochs_recount·qa_attach_recount·exposure_closure) + retokenize(실행 중에만 — 계획 글로)."""
    d = Path(artifact_dir)
    probs: list[tuple[str, str]] = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        rc = M.check_resolved_body(body)
        if body.get("tool") != TOOL or body.get("role") != ROLE or body.get("command") != BLEND:
            rc.append(
                f"본문 tool·role·command = {body.get('tool')}·{body.get('role')}·{body.get('command')}"
            )
        probs += [("artifact.resolved_config", x) for x in rc]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    if set(meas) != checks.BLEND_MEASURES:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ blend 가 내는 이름: 빠짐 {sorted(checks.BLEND_MEASURES - set(meas))}, 남음 {sorted(set(meas) - checks.BLEND_MEASURES)}",
            )
        )
    if mf is not None:
        probs += [("artifact.files_listed", x) for x in M.verify_dir(d)]
        rec = {
            e.get("path"): e.get("sha256") for e in mf.get("files") or [] if isinstance(e, Mapping)
        }
        now = {e["path"]: e["sha256"] for e in M.file_entries(d)}
        if rec != now:
            probs.append(("manifest.files_sha256", "manifest.files 의 sha256 이 파일과 다름"))
    try:
        bl = json.loads((d / "blend.json").read_text(encoding="utf-8"))
        qrows = {r["id"]: r for r in read_jsonl_zst(d / "qa_items.jsonl.zst")}
        expo = list(read_jsonl_zst(d / "exposure.jsonl.zst"))
    except (OSError, ValueError, KeyError) as e:
        return [*probs, ("binidx.layout", f"blend.json·docs·qa_items·exposure 를 읽지 못함: {e}")]
    prefix, eos = list(bl.get("bos_prefix_ids") or []), bl.get("doc_sep_id")
    # docs.jsonl 을 한 번 흘려 읽어 셈만 모음(실규모 구조 — 줄을 목록에 올리지 않음)
    names = {ds["name"] for ph in bl.get("phases") or [] for ds in ph.get("datasets") or []}
    tok_at: dict[str, dict[int, int]] = {n: {} for n in names}
    head: dict[str, list[dict[str, Any]]] = {n: [] for n in names}  # 재토큰화 검사용 앞 8 줄
    nrows: Counter[str] = Counter()
    big = 0
    rep = 0
    rep_ch: Counter[str] = Counter()
    qa_ph: Counter[str] = Counter()
    txt_ph: Counter[str] = Counter()
    cnt: dict[str, Counter] = defaultdict(Counter)
    occ: Counter[str] = Counter()
    grp_of: dict[str, str] = {}
    used: Counter[str] = Counter()
    try:
        for r in read_jsonl_zst(d / "docs.jsonl.zst"):
            ds = r["dataset"]
            tok_at.setdefault(ds, {})[r["index"]] = r["tokens"]
            nrows[ds] += 1
            if r["index"] < 8:
                head.setdefault(ds, []).append(r)
            big = max(big, r["tokens"])
            if r["kind"] == "replay":
                rep += r["tokens"]
                rep_ch[r["channel"]] += r["tokens"]
            if r["kind"] == "domain":
                qa_ph[r["phase"]] += r["qa_tokens"]
                if r["chunked"]:
                    txt_ph[r["phase"]] += r["text_tokens"]
                occ[r["doc_id"]] += 1
                grp_of[r["doc_id"]] = r["group"]
            for q in r["qa_ids"]:
                used[q] += 1
                qr = qrows.get(q)
                if qr is None:
                    probs.append(
                        (
                            "mix.qa_attach_recount",
                            f"{r['doc_id']}: 붙은 문항 {q} 가 qa_items 에 없음",
                        )
                    )
                    continue
                if qr["doc"] != r["doc_id"]:
                    probs.append(
                        (
                            "mix.qa_attach_recount",
                            f"문항 {q} 의 문서 {qr['doc']} ≠ 붙은 문서 {r['doc_id']}",
                        )
                    )
                for k in qr["cats"]:
                    cnt[qr["source"]][k] += 1
                cnt[qr["source"]]["_total"] += 1
    except (OSError, ValueError, KeyError) as e:
        return [*probs, ("binidx.layout", f"docs.jsonl.zst 를 읽지 못함: {e}")]
    total = 0
    tok_by_phase: dict[str, int] = {}
    for ph in bl.get("phases") or []:
        for ds in ph.get("datasets") or []:
            ip, bp = d / f"{ds['path']}.idx", d / f"{ds['path']}.bin"
            if not ip.is_file() or not bp.is_file():
                probs.append(("binidx.layout", f"{ds['path']}.bin/.idx 없음"))
                continue
            pr, idx = B.read_index(ip)
            probs += [("binidx.index_consistent", x) for x in pr]
            ln = idx.get("lengths") or []
            if bp.stat().st_size != sum(ln) * B.ITEMSIZE:
                probs.append(
                    ("binidx.index_consistent", f"{ds['name']}: bin 크기 ≠ 길이 합 × {B.ITEMSIZE}")
                )
            at = tok_at.get(ds["name"], {})
            if nrows[ds["name"]] != len(ln) or [at.get(i) for i in range(len(at))] != ln:
                probs.append(
                    ("binidx.docs_listed", f"{ds['name']}: docs.jsonl 의 토큰 수 ≠ idx 길이")
                )
            del at
            # bin 은 통째로 올리지 않고 문서 경계만 읽음(mmap)
            pos, bad_e, bad_b = 0, 0, 0
            with _BinView(bp) as a:
                for n in ln:
                    if n < len(prefix) + 1 or a.at(pos + n - 1) != eos:
                        bad_e += 1
                    if a.span(pos, len(prefix)) != prefix:
                        bad_b += 1
                    pos += n
                if bad_e:
                    probs.append(
                        ("binidx.eos_terminated", f"{ds['name']}: EOS 로 끝나지 않는 문서 {bad_e}")
                    )
                if bad_b:
                    probs.append(
                        (
                            "binidx.bos_prefixed",
                            f"{ds['name']}: BOS 접두로 시작하지 않는 문서 {bad_b}",
                        )
                    )
                tok_by_phase[ph["name"]] = sum(ln)
                total += sum(ln)
                if (
                    ctx is not None
                ):  # mix.retokenize — 앞 8 문서를 계획 글로 다시 토큰화해 대조(조각·문답을 차례로 이음)
                    um = {(u.doc, u.occ, u.phase): u for u in ctx.plan.units} if ctx.plan else {}
                    rr = sorted(head.get(ds["name"], []), key=lambda r: r["index"])
                    for r in rr[:8]:
                        u = um.get((r["doc_id"], r["occurrence"], r["phase"]))
                        if u is None:
                            probs.append(("mix.retokenize", f"{r['doc_id']}: 계획에 없는 문서"))
                            continue
                        seq = list(prefix)
                        for t in unit_text(ctx, u):
                            seq += ctx.tok.encode(t, add_special_tokens=False).ids
                        seq.append(eos)
                        s0 = sum(ln[: r["index"]])
                        if a.span(s0, r["tokens"]) != seq:
                            probs.append(
                                (
                                    "mix.retokenize",
                                    f"{ds['name']}[{r['index']}] {r['doc_id']}: bin 토큰 ≠ 다시 토큰화",
                                )
                            )
    # binidx.phases — 구간 토큰 몫 합 = 1, 감쇠 몫 = anneal_share ± 1 문서
    shs = [ph.get("token_share") for ph in bl.get("phases") or []]
    if total and abs(sum(shs) - 1.0) > 1e-9:
        probs.append(("binidx.phases", f"구간 토큰 몫 합 {sum(shs)} ≠ 1"))
    if (
        total
        and abs(tok_by_phase.get("anneal", 0) / total - float(raw.get("anneal_share", 0)))
        > max(big / total, float((raw.get("share_tolerance") or {}).get("share_abs", 0))) + 1e-12
    ):
        probs.append(
            (
                "binidx.phases",
                f"감쇠 구간 몫 {tok_by_phase.get('anneal', 0) / total:.4f} ≠ {raw.get('anneal_share')} ± 1 문서",
            )
        )
    # mix.shares_recount — 산출 파일만으로 실현 값을 다시 셈(계획 값과 같아야)
    sh = meas.get("mix.shares") or {}
    chk = {
        "replay": (rep, total),
        "anneal_tokens": (tok_by_phase.get("anneal", 0), total),
        "budget": (total, raw.get("budget_tokens") or 0),
    }
    for ch in raw.get("channel_ratio") or {}:
        chk[f"channel.{ch}"] = (rep_ch.get(ch, 0), rep)
    for ph in PHASES:
        chk[f"qa_per_1k.{ph}"] = (qa_ph.get(ph, 0), txt_ph.get(ph, 0))
    for br, c in cnt.items():
        for k, n in c.items():
            if k != "_total":
                chk[f"qa_type.{br}.{k}"] = (n, c["_total"])
    for k, (num, den) in chk.items():
        s = sh.get(k)
        if s is None:
            if k.startswith("qa_type."):
                probs.append(("mix.shares_recount", f"{k}: 산출에 붙은 꼴인데 measure 에 없음"))
            continue
        if (s["numerator"], s["denominator"]) != (num, den):
            probs.append(
                (
                    "mix.shares_recount",
                    f"{k}: measure {s['numerator']}/{s['denominator']} ≠ 산출 {num}/{den}",
                )
            )
        if s.get("kind") == "cap" and den and num > s["nominal"] * den + 1e-9:
            probs.append(("mix.shares_recount", f"{k}: 상한 {s['nominal']} 을 넘음({num}/{den})"))
    # mix.epochs_recount — 도메인 문서마다 원문 등장 수 = 그룹 상한
    em = raw.get("epochs_max") or {}
    bad = [dd for dd, n in occ.items() if n != em.get(grp_of[dd])]
    if bad:
        probs.append(
            ("mix.epochs_recount", f"원문 등장 수 ≠ 그룹 상한 {len(bad)} 문서 — 예 {bad[:3]}")
        )
    # mix.qa_attach_recount — 문항 반복 ≤ 상한
    mx = int(raw.get("instruction_mix_max_repeats") or 1)
    over = [q for q, n in used.items() if n > mx]
    if over:
        probs.append(
            ("mix.qa_attach_recount", f"반복 상한 {mx} 를 넘은 문항 {len(over)} — 예 {over[:3]}")
        )
    if any(qrows[q]["count"] != n for q, n in used.items() if q in qrows) or set(qrows) != set(
        used
    ):
        probs.append(("mix.qa_attach_recount", "qa_items.count ≠ docs 의 붙은 수"))
    # mix.exposure_closure — 노출 장부 합 = 붙인 문항 수
    if sum(e["count"] for e in expo) != sum(used.values()):
        probs.append(
            (
                "mix.exposure_closure",
                f"노출 장부 합 {sum(e['count'] for e in expo)} ≠ 붙인 문항 {sum(used.values())}",
            )
        )
    # mix.no_absolute_paths
    for p_ in ("blend.json", M.RESOLVED_CONFIG_NAME):
        if checks._ABS.search((d / p_).read_text(encoding="utf-8")):
            probs.append(("mix.no_absolute_paths", f"{p_} 에 절대 경로"))
    return probs
