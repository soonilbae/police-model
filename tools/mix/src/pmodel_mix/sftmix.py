# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(M·K·A·P·CR)·명령 줄 도구(사람용 줄)
"""`sft` 명령(판 7, mix.md §19.4.2) — 사람 저작(trainset sft_jsonl)·생성(sftgen synthetic_sft_jsonl) 지시학습 레코드를
닫힌 원천 목록 셋(일반·안전·도메인)과 설정 몫으로 고르고 `mixed_training_jsonl` + 노출 장부를 낸다.

이 판이 하는 일과 하지 않는 일:
- 설정 값을 대신 정하지 않는다: 값이 비었거나(`pending`·null) 재료가 모자라면 멈춘다(param_value_missing·share_unmet — 끝 코드 2).
- 상한은 넘는 쪽을 sha256("<seed>:<레코드 id>") 순 끝에서 덜어내고, 하한·목표는 반복을 `sft_max_repeats` 안에서만 쓴다.
- 출력 레코드 = 입력 레코드 그대로 + `meta.mix{bucket, police, generated, reading, repeat, input}`(반복한 사본의 id 는 `<id>~r<k>`).
  채팅 틀·손실 마스크는 학습 도구 sft 몫(§19.4.2 ⑤).
- 판 6(§18) 규칙: 보존 목록 v0.1 에서 더해진 단위·덧붙는 차단목록(파생 층만)으로 거른다. sft 는 표시(clean_marks) 입력이 없어
  중복 묶음 동반 제거(dropped_dup_cluster)는 재지 않음(null).
"""

from __future__ import annotations

import copy
import hashlib
import heapq
import itertools
import json
import math
import re
import shutil
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

# 판 12 가 이 명령의 출력 규칙을 바꾸지 않음 — 본문·manifest 에 판 11 을 그대로 적음(__init__ 주석)
from . import RULES_V11_CONTRACT_VERSION as CONTRACT_VERSION
from . import TOOL, TOOL_VERSION, checks, extrap
from . import artifacts as A
from . import benchov as OVB
from . import blockmat as BM
from . import configreads as CR
from . import ndb as NDB
from . import ndbflow as NF
from . import norm as N
from . import partial as P
from . import prepview as VP
from . import sftbalance as BAL
from . import sftfilter as SQ
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .params import SFT_CACHE_IGNORE, VIEW_PARAMS, SftParams
from .shards import dumps, iter_shards, read_jsonl_zst, write_jsonl_zst
from .typechecks import (
    CONTEXT_LINEAGE_TYPES_V1,
    DOC_LINEAGE_TYPES_V1,
    EXTRA_SHARE_TYPES_V1,
    FORMED_TYPES_V1,
    TRAIN_META_KEYS,
    blocklist_problems,
    nfc_ok,
    registry_problems,
    shard_layout,
    type_in,
    type_is_a,
)

SFT = "sft"
#: 판 9(§31.4) — C 갈래 혼합 S_C. sft 와 같은 길(같은 파라미터 이름)이고 세 값(경찰 하한·일반 몫·총 건수)의 설정 키만 다름
SFT_INSTRUCT = "sft-instruct-start"
COMMANDS = (SFT, SFT_INSTRUCT)
#: measure mix.line — 소비자(sft 학습 단계)가 받은 혼합이 S 인지 S_C 인지 보는 자리
LINE = {SFT: "S", SFT_INSTRUCT: "S_C"}
#: 명령마다 다른 세 값의 설정 키(메시지·mix.shares 의 key 칸 — 나머지 키는 두 명령이 같음)
CMD_KEYS = {
    SFT: {
        "police_share_min": "sft.mix.police_share_min",
        "general_ratio": "sft.general_ratio",
        "sft_total_records": "mix.sft_total_records",
    },
    SFT_INSTRUCT: {
        "police_share_min": "sft.mix.instruct_start_police_share_min",
        "general_ratio": "sft.mix.instruct_start_general_ratio",
        "sft_total_records": "sft.instruct_start.max_records",
    },
}
#: 응답 재작성 산출(respgen — sft_jsonl 의 is_a 하위, §31.5). human 역할로 받음
REWRITTEN_TYPE = "sft_rewritten_jsonl"
#: respgen 대상 표 RW_SCOPE_V1 의 꼴 열 사본(respgen consts.FORMS — 같은지는 계약 시험). 이 꼴의 기록은 응답 재작성을 거쳐야 함(§31.5 ③)
RW_FORMS_V1 = ("mcq", "polarity", "span", "unanswerable", "cloze", "set", "date")
#: config sft.response_form.form 의 값 가운데 재작성을 요구하는 것(사람 결정 D2-0579 [2] — 다른 값 없음)
RESPONSE_FORM_REWRITE = "rationale_then_answer_line"
ROLE = "mixed"
OUT_TYPE = "mixed_training_jsonl"
STAGE = "sft"
PER_SHARD = 50_000
#: 017 뉴스 MRC 의 원천 행 이름(config sft.mix.news_mrc_share = general — 일반 몫, 도메인 독해 상한 밖)
NEWS_MRC_SOURCE = "aihub_news_mrc"
#: 「행정문서 독해」 판정자 = 원천 행 이름(C9a — 제목 휴리스틱 금지). 016 행정 문서 대상 기계독해(sources.toml aihub_mrc016 — trainset T3 의 문서 독해 원천 셋
#: 016·151·017 가운데 행정문서는 016 하나, 151 은 금융·법률 문서, 017 은 일반 몫). 회차 메모 docs/tools/mix.md §20
ADMIN_DOC_READING_SOURCES = ("aihub_mrc016",)
#: 사람 결정 D2-0522 끝 문장(D2-0520 ③) 「045 최대 사용」 — 일반 몫을 채울 때 이 원천을 먼저(가진 만큼, 반복 상한 안). 키는 아직 없음(§19.1 C9b)
GENERAL_FIRST_SOURCES = ("aihub_knowledge_dialog",)
#: 안전 몫 안 거절·수행 판정자(C4 — 「원천이 적은 라벨」, 변환은 trainset 판 2). 레코드 칸은 계약에 아직 없어 이 판은 meta.task.safety 를 읽음(계약 질문 — 회차 메모)
SAFETY_LABELS = ("refuse", "comply")
REASONS = (
    "excluded_source",
    "exclude_doc_v01",
    "registered_unit_v01",
    "blocklist",
    "bench_overlap",  # 판 9 보강 §35(D2-0654 ④) — 평가 벤치 문항과 13 어절 겹침(benchov·overlap ov-1)
    "long_response",
    *SQ.REASONS,  # 거름 규칙 넷 sq-1(지시학습 원재료 감사 2026-11-25 §7) — 끈 규칙도 칸은 0 으로 있음(닫힌 목록)
)
TYPES = {
    "human": "sft_jsonl",
    "generated": "synthetic_sft_jsonl",
    "registry": "id_registry",
    "registry_v01": "id_registry",
    "blocklist": "blocklist",
    "blocklist_add": "blocklist",
    "tokenizer": "tokenizer_line",
    **OVB.TYPES,  # 판 9 보강 §35 — 13 어절 겹침 대조 재료(선택)
}
TEXT_PARENTS = ("text_jsonl", "clean_text_jsonl", "synthetic_text_jsonl", "source_chunks")
MIX_KEYS = ("bucket", "police", "generated", "reading", "repeat", "input")
#: 경찰 출제 법령 가상 몫 이름(판 9 보강 §33 — 사람 결정 D2-0628 ①). 입력 기록의 meta.task.share_tags 에는 쓰지 않음(trainset 불변) —
#: 혼합이 판정할 때만 붙이는 이름이고, 몫 이름 목록(기존 ∪ 덧붙임)에 들어 있어야 경찰로 셈(params.share_tags_known)
POLICE_STATUTE_TAG = "law_statute_qa_police"
STATUTE_SOURCE = "law"  # 판정자 = 원천 칸 meta.source
#: 판정자 = 원천 칸 meta.task.family — 법령 조문 과제(norm: 조문 번호·빈칸) · 기간 계산(calc: deadline_calc — 조율자 선택 D2-0639 ①, §33.6)
STATUTE_FAMILIES = ("norm", "calc")
STATUTE_PARAMS = ("police_statute_ids_path", "police_statute_ids_sha256")
STATUTE_DOC_PREFIX = "law:"  # meta.source_doc_id = law:<법령ID 6 자리><…>
_STATUTE_ID = re.compile(r"^[0-9]{6}$")
BUCKETS = ("domain", "general", "safety")
#: 판 15 §54 — 근접 지문 차단으로 뺀 기록의 차단 출처 이름(mix.blocklist_dropped_by_source 의 blocklist·add 밖 — 장부 사유는 blocklist)
NEAR_FROM = "near"


def _order(seed: str, rid: str) -> str:
    return hashlib.sha256(f"{seed}:{rid}".encode()).hexdigest()


def _half_up(x: float) -> int:
    return int(math.floor(x + 0.5 + 1e-9))


@dataclass
class In:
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


@dataclass(slots=True)
class Rec:
    """계획 재료 — 레코드 본문은 들고 있지 않는다(실규모 구조, D2-0532 ③): id·열쇠·셈 칸만. 본문은 쓰기·사후 검사가 입력을 다시 흘려 읽음."""

    rid: str
    inp: str
    role: str
    source: str
    bucket: str | None
    police: bool
    generated: bool
    reading: bool
    admin_reading: bool
    explanatory: bool
    safety: str | None
    order: str
    ekey: str = ""  # meta.exposure_key
    flags: tuple[
        str, ...
    ] = ()  # 생성분 meta.gen.flags 가운데 eval_similar 로 시작하는 것(mix.eval_similar)
    why: str | None = None
    block_from: str | None = None
    resp_tokens: int | None = None
    form: str = "none"  # meta.task.form(없으면 none — mix.sft_forms, 판 9 §31.7)
    applied: bool = (
        False  # meta.rewrite.applied 가 참(재작성 입력의 다시 쓴 기록 — mix.rewrite.applied_share)
    )
    statute: bool = False  # 경찰 출제 법령 가상 몫으로만 경찰이 된 기록(mix.police_statute — §33)
    #: 가상 몫 기록의 meta.task.family(STATUTE_FAMILIES 가운데 — mix.police_statute.by_family, §33.6)
    statute_family: str | None = None
    task: str = ""  # task_name(measure mix.sft_filters 의 과제별 빠짐)
    #: 기출꼴 규칙판(human 역할 · 답 줄 보증 타입) — D2-0695 [라] 경찰 몫 안에서 전부 먼저
    exam: bool = False


@dataclass
class Ctx:
    params: SftParams | None = None
    inputs: list[In] = field(default_factory=list)
    v0_units: list[dict[str, Any]] = field(default_factory=list)
    v01_units: list[dict[str, Any]] = field(default_factory=list)
    block: dict[str, set[str]] = field(default_factory=dict)  # 출처(blocklist|add) → 파생 층 열쇠
    block_ids: set[tuple[str, Any]] = field(default_factory=set)
    bm: Any = field(default_factory=lambda: BlockTally())  # 규칙 bm-1 셈(판 8 §26)
    recs: list[Rec] = field(default_factory=list)
    plan: Plan | None = None
    capacity: dict[str, Any] | None = None
    config_counts: dict[str, int] | None = None
    tok: Any = None
    tokenizer_line: str | None = None
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None
    command: str = SFT
    #: 입력 키 → 생산자 기록을 읽을 산출(dir, manifest) — 재작성 입력이면 부모 records(trainset), 아니면 자신(§31.5 ⑤)
    producer: dict[str, tuple[Path | None, dict[str, Any]]] = field(default_factory=dict)
    #: 재작성 입력 키 → mix.rewrite.by_input 칸(§31.5 ⑨)
    rw: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: 경찰 출제 법령 ID(§33 — 목록을 받지 않았으면 None)·목록 정보{path, sha256, ids}·입력별·갈래별 가상 몫 기록 수
    statute_ids: frozenset[str] | None = None
    statute_info: dict[str, Any] | None = None
    statute_by_input: dict[str, int] = field(default_factory=dict)
    statute_by_family: dict[str, int] = field(default_factory=dict)
    #: 판 9 보강 §35(D2-0654 ④) — 벤치 슁글 색인(bench_qa 없으면 None)·기록별 적중·measure mix.bench_overlap
    ov: Any = None
    ov_dec: Any = field(default_factory=lambda: OVB.OV.Decision())
    ov_measure: dict[str, Any] | None = None
    #: 거름 규칙 넷 sq-1 의 셈(대상·적중·설정에 적은 과제·원천을 본 수)
    sq: Any = field(default_factory=lambda: SQ.Tally())
    #: 판 15 §54 — 다섯 평가 몫 지문 목록(near_block 참일 때만)·근접 차단 셈(ndb.Tally — drop_reason 이 기록마다 scan)
    ndb_list: Any = None
    ndb: Any = None

    def of(self, role: str) -> list[In]:
        return [x for x in self.inputs if x.role == role]

    def one(self, role: str) -> In:
        return self.of(role)[0]


# ───────────────────────────── 보존 단위(판 6 §18 · split.* 요구) ─────────────────────────────


def unit_hit(
    rec: Mapping[str, Any], units: Iterable[Mapping[str, Any]] | Mapping[str, Any]
) -> tuple[str, dict[str, Any]] | None:
    """레코드가 보존 단위에 걸리면 (doc | unit, 단위). `units` 는 `unit_index()` 결과.

    doc  = source_doc_id 가 정책 exclude_doc 단위 또는 item_key 가 null 인 단위의 doc_id(split.no_registered_docs)
    unit = (source_doc_id, unit_key) 가 item 단위, 또는 qa_ref.qa_id 가 record 단위의 doc_id(split.no_registered_units·records)."""
    idx = units if isinstance(units, Mapping) else unit_index(units)
    meta = rec["meta"]
    sd = meta.get("source_doc_id")
    if (u := idx["doc"].get(sd)) is not None:
        return "doc", u
    if (u := idx["item"].get((sd, meta.get("unit_key")))) is not None:
        return "unit", u
    qa = (
        (meta.get("qa_ref") or {}).get("qa_id") if isinstance(meta.get("qa_ref"), Mapping) else None
    )
    if qa is not None and (u := idx["record"].get(qa)) is not None:
        return "unit", u
    return None


def unit_index(units: Iterable[Mapping[str, Any]]) -> dict[str, dict[Any, dict[str, Any]]]:
    out: dict[str, dict[Any, dict[str, Any]]] = {"doc": {}, "item": {}, "record": {}}
    for u in units:
        if u.get("kind") == "record":
            # record 단위의 doc_id 는 QA 기록 id — 레코드의 qa_ref.qa_id 와만 대조(source_doc_id 와 대조하지 않음)
            out["record"].setdefault(u["doc_id"], dict(u))
        elif u.get("kind") == "item" and u.get("item_key") is not None:
            out["item"].setdefault((u["doc_id"], u["item_key"]), dict(u))
        elif u.get("train_policy") == "exclude_doc" or u.get("item_key") is None:
            out["doc"].setdefault(u["doc_id"], dict(u))
    return out


def added_units(v0: list[dict[str, Any]], v01: list[dict[str, Any]]) -> list[dict[str, Any]]:
    have = {u["unit_id"] for u in v0}
    return [u for u in v01 if u["unit_id"] not in have]


@dataclass
class BlockTally:
    """규칙 bm-1(§26) 의 셈 — 입력별 재료 출처(meta_qa·from_messages·user_turns)·재료 없는 기록·원천별 차단 탈락."""

    material: dict[str, Counter] = field(default_factory=dict)
    missing: dict[str, list[str]] = field(default_factory=dict)
    by_source: dict[str, Counter] = field(default_factory=dict)

    def start(self, inp: str) -> None:
        self.material.setdefault(inp, Counter())
        self.missing.setdefault(inp, [])

    def note(self, inp: str, rec: Mapping[str, Any], kind: str | None, turns: int) -> None:
        self.start(inp)
        if kind is None:
            self.missing[inp].append(str(rec.get("id")))
            return
        self.material[inp][kind] += 1
        self.material[inp]["user_turns"] += turns

    def dropped(self, source: str, b: str) -> None:
        self.by_source.setdefault(source, Counter())[b] += 1

    def measure(self) -> dict[str, Any]:
        """mix.block_material — {<입력 역할>[<i>]: {meta_qa, from_messages, user_turns}}(차단 대조에 닿은 기록만 — 앞 거름으로 빠진 기록은 세지 않음)."""
        return {
            k: {n: int(c.get(n, 0)) for n in (BM.META_QA, BM.FROM_MESSAGES, "user_turns")}
            for k, c in sorted(self.material.items())
        }

    def by_source_measure(self) -> dict[str, Any]:
        """mix.blocklist_dropped_by_input_source — {<기록 meta.source>: {blocklist, add}}."""
        return {
            s: {b: int(c.get(b, 0)) for b in ("blocklist", "add")}
            for s, c in sorted(self.by_source.items())
        }

    def findings(self, names: Mapping[str, str]) -> list[checks.Finding]:
        """inputs.block_material(§26.2 ③) — 질문 글을 하나도 못 지은 기록이 있는 입력마다 하나."""
        return [
            checks.Finding(
                "inputs.block_material",
                "input_invalid",
                f"학습 기록 {ids[0]} 에서 차단 대조용 질문 글을 지을 수 없습니다(`meta.qa` 도 사용자 발화도 없음) — 그 생산자 산출을 확인합니다"
                f"({inp}({names.get(inp, '')}) 에서 {len(ids)} 건 — 예 {ids[:3]})",
            )
            for inp, ids in sorted(self.missing.items())
            if ids
        ]


def record_source(rec: Mapping[str, Any]) -> str:
    """원천별 탈락 셈(mix.blocklist_dropped_by_input_source)의 원천 = 기록 meta.source(없으면 「(meta.source 없음)」 — 0 과 가름)."""
    meta = rec.get("meta") or {}
    s = meta.get("source") if isinstance(meta, Mapping) else None
    return str(s) if s is not None else "(meta.source 없음)"


def ext_findings(ctx: Ctx, learning: list[In]) -> list[checks.Finding]:
    """판 8 시작 전 검사 둘(§26.3) — 덧붙는 차단목록 가운데 eval 산출과 이 혼합의 짝(판정 재료 = 입력 manifest 의 measures).
    inputs.registry_v01_matches_ext: `eval.trainblock.registry` 가 null 이 아니면 = 이 혼합의 registry_v01 content_id.
    inputs.near_covered: `eval.gennear` 산출이 있으면 이 혼합의 학습 입력 content_id 가 모두 그 산출의 학습 입력 parents(역할 near_*)에 있음."""
    f: list[checks.Finding] = []
    reg01 = ctx.one("registry_v01").manifest["content_id"]
    for x in ctx.of("blocklist_add"):
        meas = A.read_measures(x.dir) or {}
        tb = meas.get("eval.trainblock")
        reg = tb.get("registry") if isinstance(tb, Mapping) else None
        if reg is not None and reg != reg01:
            f.append(
                checks.Finding(
                    "inputs.registry_v01_matches_ext",
                    "input_invalid",
                    f"평가 묶음이 쓴 보존 목록({str(reg)[:26]})과 혼합의 보존 목록({reg01[:26]})이 다릅니다 — 두 run 의 `@v<N>` 을 같은 판으로 맞춥니다({x.key}({x.name}))",
                )
            )
        if "eval.gennear" not in meas:
            continue
        near = {
            pp.get("content_id")
            for pp in x.manifest.get("parents") or []
            if str(pp.get("role") or "").startswith("near_")
        }
        for y in learning:
            if y.manifest["content_id"] not in near:
                f.append(
                    checks.Finding(
                        "inputs.near_covered",
                        "input_invalid",
                        f"학습 입력 {y.key}({y.name}) 가 근접 대조({x.name})를 거치지 않았습니다 — `eval_gennear` 를 그 입력까지 넣어 다시 돌린 뒤 혼합합니다",
                    )
                )
    return f


def block_source(
    rec: Mapping[str, Any],
    block: Mapping[str, set[str]],
    ids: set[tuple[str, Any]],
    tally: BlockTally | None = None,
    inp: str = "",
) -> str | None:
    """차단목록 적중의 출처 — blocklist(파생 층 열쇠 또는 id 층 (source_doc_id, unit_key)) → add(덧붙는 파생 층). 없으면 None.
    파생 층 열쇠는 규칙 bm-1(blockmat — `meta.qa.question` 이 없으면 사용자 발화마다, 판 8). 재료가 없는 기록은 tally 에 적혀 시작 전 거부되고
    여기서는 파생 층 적중 없음으로 셈(사후 검사는 재료 없음을 따로 실패로)."""
    kind, keys_, turns = BM.material(rec)
    if tally is not None:
        tally.note(inp, rec, kind, turns)
    keys = set(keys_)
    meta = rec.get("meta") or {}
    if (
        keys & block.get("blocklist", set())
        or (meta.get("source_doc_id"), meta.get("unit_key")) in ids
        or (meta.get("source_doc_id"), None) in ids
    ):
        return "blocklist"
    if keys & block.get("add", set()):
        return "add"
    return None


# ───────────────────────────── 입력 읽기 ─────────────────────────────


def _load(out: Path, role: str, index: int | None, ref: Any, f: list[checks.Finding]) -> In | None:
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
    if not type_is_a(
        m.get("type"), TYPES[role]
    ):  # 판 8 회차 MX — 같은 타입 또는 is_a 하위(casegen case_sft_jsonl)
        f.append(
            checks.Finding(
                "inputs.manifest",
                "input_missing",
                f"{label}: 타입 {m.get('type')!r} ≠ 선언 {TYPES[role]!r}(그 하위 타입도 아님)",
            )
        )
        return None
    return In(role, index, ref, d, m)


def _validate(raw: Mapping[str, Any], f: list[checks.Finding]) -> SftParams | None:
    try:
        return SftParams.model_validate(dict(raw))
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
    ctx.params = p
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
                    f"필수 입력 {role} 이 없다(본 학습 명령 sft — 판 6 §18·§19.4.4)",
                )
            )
    if f:
        return ctx
    for role in ("human", "generated", "blocklist_add", *OVB.ROLES):
        for i, ref in enumerate(getattr(p, role)):
            if (x := _load(out, role, i, ref, f)) is not None:
                ctx.inputs.append(x)
    for role in ("registry", "registry_v01", "blocklist", "tokenizer"):
        if (x := _load(out, role, None, getattr(p, role), f)) is not None:
            ctx.inputs.append(x)
    return ctx


def _parent_dirs(out: Path, m: Mapping[str, Any]) -> list[tuple[str, Path | None, dict[str, Any]]]:
    rows = []
    for pp in m.get("parents") or []:
        d = A.find_dir(out, pp["content_id"])
        rows.append((pp["role"], d, (M.read_manifest(d) or {}) if d is not None else {}))
    return rows


def is_rewritten(m: Mapping[str, Any]) -> bool:
    """응답 재작성 산출(sft_rewritten_jsonl 또는 그 하위)인가 — 판 9 §31.5."""
    return type_is_a(m.get("type"), REWRITTEN_TYPE)


def producer_of(out: Path, x: In) -> tuple[Path | None, dict[str, Any]]:
    """생산자 기록(보존 목록 부모·resolved_config 의 몫 이름 목록·text 계열 부모)을 읽을 산출(§31.5 ⑤).
    재작성 입력이면 manifest 부모 역할 `records`(trainset 산출)를 content_id 로 찾고(못 찾으면 (None, {})), 아니면 자신."""
    if not is_rewritten(x.manifest):
        return x.dir, x.manifest
    recs = [
        pp.get("content_id")
        for pp in x.manifest.get("parents") or []
        if isinstance(pp, Mapping) and pp.get("role") == "records"
    ]
    if len(recs) != 1 or not isinstance(recs[0], str):
        return None, {}
    d = A.find_dir(out, recs[0])
    if d is None:
        return None, {}
    try:
        return d, M.read_manifest(d) or {}
    except (M.ManifestError, OSError, ValueError):
        return None, {}


def source_corpora(ctx: Ctx, out: Path) -> Iterator[tuple[str, Iterator[str]]]:
    """§35 원천 지식 예외의 재료 — 지시학습 입력(재작성 입력은 부모 records 산출)의 text 계열 parent(정제 문서·조각) 글.
    같은 parent 는 한 번(content_id 순). 문서 글 = text(없으면 빈 글)."""
    seen: dict[str, Path] = {}
    for x in [*ctx.of("human"), *ctx.of("generated")]:
        _pd, pman = ctx.producer.get(x.key, producer_of(out, x))
        for pp in pman.get("parents") or []:
            cid = str(pp.get("content_id"))
            if cid in seen:
                continue
            d = A.find_dir(out, cid)
            if d is None:
                continue
            if (M.read_manifest(d) or {}).get("type") in TEXT_PARENTS:
                seen[cid] = d
    for cid in sorted(seen):
        yield cid, (str(r.get("text") or "") for r in iter_shards(seen[cid] / "documents"))


def lineage_index(
    out: Path, m: Mapping[str, Any]
) -> tuple[dict[str, str | None] | None, dict[str, str]]:
    """record.lineage 재료 — text 계열 parent(정제·조각 등) 문서의 {문서 id 또는 조각의 source_doc_id: exclude_reason}과 조각 {id: sha256}.
    text 계열 parent 가 없으면 (None, {})."""
    docs: dict[str, str | None] | None = None
    chunks: dict[str, str] = {}
    for _role, d, pm in _parent_dirs(out, m):
        if d is None or pm.get("type") not in TEXT_PARENTS:
            continue
        docs = docs if docs is not None else {}
        for r in iter_shards(d / "documents"):
            ex = (
                (r.get("labels") or {}).get("exclude_reason")
                if isinstance(r.get("labels"), Mapping)
                else None
            )
            docs.setdefault(r["id"], ex)
            md = r.get("metadata") or {}
            if pm.get("type") == "source_chunks":
                if md.get("source_doc_id"):
                    docs.setdefault(str(md["source_doc_id"]), ex)
                ch = md.get("chunk") or {}
                if isinstance(ch, Mapping) and ch.get("sha256"):
                    chunks[r["id"]] = str(ch["sha256"])
    return docs, chunks


_ANCHOR_KEY = re.compile(r"^(.+)#[0-9]+-[0-9]+$")


def unit_doc(unit_id: Any) -> str:
    """문서 단위 계보의 gen.unit_id → 원문 문서 id — 「<문서 id>#<시작>-<끝>」(닻 문장 열쇠)이면 앞, 아니면 그대로(문서 id)."""
    u = str(unit_id)
    m = _ANCHOR_KEY.match(u)
    return m.group(1) if m else u


def doc_view_sha(out: Path, m: Mapping[str, Any]) -> dict[str, str]:
    """문서 단위 계보(회차 EG4) 재료 — 생산자의 정제 문서 parent(clean_text_jsonl)마다 **학습 뷰**(prepview, train=True — 생산자 parent
    역할 `marks` 가 그 정제를 덮으면 그 표시 겹으로) 글의 {문서 id: sha256}. 생산자(trainset exam_pool)가 meta.doc_sha256 을 같은 뷰로 셈."""
    rows = _parent_dirs(out, m)
    marks = None
    for role, d, pm in rows:
        if role == "marks" and d is not None and pm.get("type") == "clean_marks":
            marks = VP.Marks.read(d)
    got: dict[str, str] = {}
    for _role, d, pm in rows:
        if d is None or not type_is_a(pm.get("type"), "clean_text_jsonl"):
            continue
        cid = str(pm.get("content_id"))
        use = marks if marks is not None and cid in marks.inputs else None
        for r in VP.documents(d, cid, use, train=True):
            got.setdefault(
                str(r["id"]), hashlib.sha256(str(r.get("text") or "").encode("utf-8")).hexdigest()
            )
    return got


def record_problems(r: Any) -> str | None:
    """training_jsonl 꼴 + sft 가 읽는 칸(meta.task·exposure_key) — 어긋나면 사유."""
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
    roles = [m.get("role") if isinstance(m, Mapping) else None for m in r["messages"]]
    body = [x for x in roles if x != "system"]
    ok = (
        all(
            isinstance(m, Mapping) and isinstance(m.get("content"), str) and m["content"]
            for m in r["messages"]
        )
        and all(x in ("system", "user", "assistant") for x in roles)
        and "system" not in roles[1:]
        and body
        and body[0] == "user"
        and body[-1] == "assistant"
        and all(body[i] != body[i + 1] for i in range(len(body) - 1))
    )
    return None if ok else "messages.roles"


def response_text(rec: Mapping[str, Any]) -> str:
    return next(m["content"] for m in reversed(rec["messages"]) if m.get("role") == "assistant")


def police_names(p: Any) -> set[str]:
    """경찰 몫 판정의 몫 이름 = 기존 목록 ∪ 덧붙임 목록(판 8 회차 MX — casegen.md §10.1 ⓒ, 사람 결정 D2-0557 ②)."""
    return set(p.police_share_targets) | set(getattr(p, "police_share_extra", None) or [])


def statute_list(p: Any) -> tuple[frozenset[str] | None, dict[str, Any] | None, list[str]]:
    """경찰 출제 법령 ID 목록(§33) → (법령ID 집합, {path, sha256, ids}, 문제). 경로·sha 둘 다 null 이면 (None, None, []).

    파일 = 저장소 뿌리(실행 위치 — casegen 판정 파일·trainset 판정 파일과 같은 규칙) 기준 상대 경로의 TSV: `#` 줄은 주석, 첫 줄 = 머리(첫 칸 `법령ID`),
    그 뒤 줄의 첫 칸 = 법령ID 6 자리(겹침·빈 목록은 문제). sha256 은 파일 바이트 그대로."""
    path = getattr(p, "police_statute_ids_path", None)
    want = getattr(p, "police_statute_ids_sha256", None)
    if path is None and want is None:
        return None, None, []
    if path is None or want is None:
        return None, None, ["경찰 출제 법령 목록의 경로와 sha256 은 함께 적어야 합니다"]
    rel = Path(path)
    if not path or rel.is_absolute() or ".." in rel.parts:
        return (
            None,
            None,
            [f"경찰 출제 법령 목록 경로 {path!r} 는 저장소 뿌리 기준 상대 경로여야 합니다"],
        )
    fp = Path.cwd() / rel
    try:
        raw = fp.read_bytes()
    except OSError as e:
        return None, None, [f"경찰 출제 법령 목록 {path} 를 읽지 못함(저장소 뿌리 기준) — {e}"]
    got = hashlib.sha256(raw).hexdigest()
    if got != want.split(":", 1)[-1]:
        return (
            None,
            None,
            [
                f"경찰 출제 법령 목록 {path} 의 sha256 {got[:12]} ≠ 설정 {want.split(':', 1)[-1][:12]} — 목록 파일이 바뀌었으면 설정의 sha256 을 사람이 고칩니다"
            ],
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return None, None, [f"경찰 출제 법령 목록 {path} 가 UTF-8 이 아님 — {e}"]
    rows = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    if not rows or rows[0].split("\t", 1)[0].strip() != "법령ID":
        return None, None, [f"경찰 출제 법령 목록 {path} 의 머리 줄 첫 칸이 「법령ID」가 아님"]
    ids: list[str] = [ln.split("\t", 1)[0].strip() for ln in rows[1:]]
    bad = [x for x in ids if not _STATUTE_ID.match(x)]
    dup = sorted(k for k, n in Counter(ids).items() if n > 1)
    if bad or dup or not ids:
        return (
            None,
            None,
            [
                f"경찰 출제 법령 목록 {path}: 법령ID 6 자리가 아닌 값 {bad[:3]} · 겹친 값 {dup[:3]} · 행 {len(ids)}(0 이면 빈 목록)"
            ],
        )
    return frozenset(ids), {"path": path, "sha256": f"sha256:{got}", "ids": len(ids)}, []


def statute_hit(meta: Mapping[str, Any], ids: frozenset[str] | None) -> bool:
    """법령 과제(meta.source = law · task.family ∈ {norm, calc})이고 meta.source_doc_id 의 「law:」 뒤 6 자리가 목록 안인가(원천 칸만 — §33·§33.6)."""
    if ids is None or meta.get("source") != STATUTE_SOURCE:
        return False
    if (meta.get("task") or {}).get("family") not in STATUTE_FAMILIES:
        return False
    sd = str(meta.get("source_doc_id") or "")
    return sd.startswith(STATUTE_DOC_PREFIX) and sd[4:10] in ids


def police_of(
    meta: Mapping[str, Any], p: Any, ids: frozenset[str] | None = None
) -> tuple[bool, bool]:
    """(경찰인가, 가상 몫으로만 경찰인가) — 경찰 = 기록 몫 이름 ∩ (기존 ∪ 덧붙임 목록) 이거나, 가상 몫 이름이 목록에 있고 경찰 출제 법령 기록(§33)."""
    names = police_names(p)
    by_tag = bool(set((meta.get("task") or {}).get("share_tags") or []) & names)
    by_statute = POLICE_STATUTE_TAG in names and statute_hit(meta, ids)
    return by_tag or by_statute, by_statute and not by_tag


def statute_families(c: Mapping[str, int]) -> dict[str, int]:
    """갈래별 셈 — STATUTE_FAMILIES 모두를 0 까지 적음(없는 갈래와 0 건 갈래를 가르지 않게 칸을 고정)."""
    return {k: int(c.get(k, 0)) for k in STATUTE_FAMILIES}


def statute_measure(
    info: Mapping[str, Any] | None,
    by_input: Mapping[str, int],
    picked: int | None,
    in_family: Mapping[str, int] | None = None,
    out_family: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """mix.police_statute(§33·§33.6) — 목록을 받지 않았으면 applied false · 셈 칸 null(by_family 도 null)."""
    if info is None:
        return {
            "applied": False,
            "tag": POLICE_STATUTE_TAG,
            "list": None,
            "input_records": None,
            "output_records": None,
            "by_input": {},
            "by_family": None,
        }
    return {
        "applied": True,
        "tag": POLICE_STATUTE_TAG,
        "list": dict(info),
        "input_records": sum(by_input.values()),
        "output_records": picked,
        "by_input": dict(sorted(by_input.items())),
        "by_family": {
            "input": statute_families(in_family or {}),
            "output": statute_families(out_family or {}),
        },
    }


EXAM_RULE = "exam-first-1"  # D2-0695 [라] — 기출꼴 규칙판은 경찰 몫 안에서 전부 먼저(회차 EX3)


def exam_inputs(ctx: Ctx) -> list[str]:
    """기출꼴 규칙판 입력 키 — human 역할 · 답 줄 보증 타입(FORMED_TYPES_V1). 생성판(generated)은 생성분 상한 안이라 셈 밖(D2-0701 ④)."""
    return sorted(
        x.key for x in ctx.of("human") if type_in(x.manifest.get("type"), FORMED_TYPES_V1)
    )


def exam_measure(
    keys: list[str], recs: Iterable[Rec], picks: Iterable[tuple[Rec, int]]
) -> dict[str, Any]:
    """mix.exam — 규칙판 입력이 없으면 applied false · 셈 칸 null(없음 ≠ 0)."""
    if not keys:
        return {
            "rule": EXAM_RULE,
            "applied": False,
            "inputs": [],
            "input_records": None,
            "eligible": None,
            "dropped": None,
            "output_records": None,
            "output_unique": None,
            "police_human_other_unique": None,
        }
    ex = [r for r in recs if r.exam]
    pk = list(picks)
    return {
        "rule": EXAM_RULE,
        "applied": True,
        "inputs": keys,
        "input_records": len(ex),
        "eligible": sum(1 for r in ex if r.why is None and r.bucket is not None),
        "dropped": dict(sorted(Counter(str(r.why) for r in ex if r.why is not None).items())),
        "output_records": sum(1 for r, _k in pk if r.exam),
        "output_unique": len({(r.inp, r.rid) for r, _k in pk if r.exam}),
        "police_human_other_unique": len(
            {(r.inp, r.rid) for r, _k in pk if r.police and not r.generated and not r.exam}
        ),
    }


def classify(
    rec: dict[str, Any],
    role: str,
    inp: str,
    p: SftParams,
    statute_ids: frozenset[str] | None = None,
) -> Rec:
    meta = rec["meta"]
    task = meta.get("task") or {}
    police, statute = police_of(meta, p, statute_ids)
    src = str(meta["source"])
    lists = {
        "safety": p.general_safety_sources,
        "general": p.general_sources,
        "domain": p.domain_sources or [],
    }
    hits = [b for b, v in lists.items() if src in v]
    reading = task.get("family") == "reading"
    return Rec(
        rid=rec["id"],
        inp=inp,
        role=role,
        source=src,
        bucket=hits[0] if len(hits) == 1 else None,
        police=police,
        statute=statute,
        statute_family=str(task.get("family")) if statute else None,
        generated=role == "generated",
        reading=reading,
        admin_reading=reading and src in ADMIN_DOC_READING_SOURCES,
        explanatory=role == "generated" and task.get("form") == "explanatory",
        safety=task.get("safety") if src in p.general_safety_sources else None,
        order=_order(p.seed or "", f"{inp}\x1f{rec['id']}"),
        ekey=str(meta["exposure_key"]),
        flags=tuple(
            str(fl)
            for fl in ((meta.get("gen") or {}).get("flags") or [])
            if str(fl).startswith("eval_similar")
        )
        if role == "generated"
        else (),
        form=str(task["form"]) if task.get("form") is not None else "none",
        task=str(rec.get("task_name")),
        applied=(meta.get("rewrite") or {}).get("applied") is True
        if isinstance(meta.get("rewrite"), Mapping)
        else False,
    )


# ───────────────────────────── 계획(몫 맞추기) ─────────────────────────────


@dataclass
class Plan:
    total: int
    picks: list[tuple[Rec, int]]  # (레코드, 반복 번호 0..)
    shares: dict[str, dict[str, Any]]
    dropped_by_cap: dict[str, int]
    capped: set[str]
    fill: dict[str, dict[str, int]] = field(
        default_factory=dict
    )  # 채우기 목표·실제(모자라면 어느 갈래가 먼저인지)

    @property
    def ok(self) -> bool:
        return all(s["ok"] for s in self.shares.values())

    def failing(self) -> list[str]:
        """맞지 않는 몫 규칙 + 목표만큼 채우지 못한 갈래(`채우기.<갈래> 목표/실제`) — 총 건수가 모자랄 때 원인 갈래를 함께 알림."""
        short = [
            f"채우기.{k} {v['got']}/{v['target']}"
            for k, v in self.fill.items()
            if v["got"] < v["target"]
        ]
        return [k for k, s in self.shares.items() if not s["ok"]] + short


def targets(p: SftParams, n: int) -> dict[str, int]:
    n_general_all = _half_up(n * p.general_ratio)
    n_safety = min(_half_up(n * p.general_safety), n_general_all)
    n_general = n_general_all - n_safety
    n_domain = n - n_general_all
    refuse = _half_up(n_safety * p.safety_refuse_share)
    return {
        "safety": n_safety,
        "refuse": refuse,
        "comply": n_safety - refuse,
        "general": n_general,
        "domain": n_domain,
        # 판 9(§31.2 ③ — D2-0608): 경찰 하한의 분모 = 총 건수(옛 판 8 = 도메인 몫). 경찰 기록은 도메인 갈래 안에서 채움
        "police_min": math.ceil(n * p.police_share_min - 1e-9),
    }


def plan(recs: list[Rec], p: SftParams, n: int, command: str = SFT) -> Plan:
    """총 건수 n 의 결정적 계획 — 안전(거절·수행) → 일반(045 먼저) → 도메인(경찰: 사람 저작 → 생성 → 반복, 그다음 나머지).
    고를 때 상한(생성분·독해·행정문서 독해·생성 안 설명형·일반 원천별)을 넘는 레코드는 건너뜀(순서 끝이 덜어짐). 몫은 shares_of 가 셈."""
    t = targets(p, n)
    reps = p.sft_max_repeats
    elig = sorted(
        (r for r in recs if r.why is None and r.bucket is not None), key=lambda r: r.order
    )
    count: Counter[str] = Counter()
    picks: list[tuple[Rec, int]] = []
    capped: dict[str, str] = {}
    st: Counter[str] = Counter()
    gcap = {
        s: math.floor(c * t["general"] + 1e-9)
        for s, c in p.general_source_caps.items()
        if c is not None
    }
    dom = t["domain"]
    caps = {
        "generated_in_domain": math.floor(dom * p.generated_share_max + 1e-9),
        "reading_in_domain": math.floor(dom * p.domain_reading_max + 1e-9),
        "admin_reading_in_domain": math.floor(dom * p.admin_doc_reading_max + 1e-9),
    }

    def key(r: Rec) -> str:
        return f"{r.inp}\x1f{r.rid}"

    def cap_reject(r: Rec) -> str | None:
        if r.bucket == "domain":
            if r.generated and st["dom_gen"] + 1 > caps["generated_in_domain"]:
                return "generated_in_domain"
            if r.reading and st["dom_read"] + 1 > caps["reading_in_domain"]:
                return "reading_in_domain"
            if r.admin_reading and st["dom_admin"] + 1 > caps["admin_reading_in_domain"]:
                return "admin_reading_in_domain"
        if r.explanatory and st["expl"] + 1 > p.explanatory_max_share * (st["gen"] + 1) + 1e-9:
            return "explanatory_in_generated"
        if (
            r.bucket == "general"
            and r.source in gcap
            and st[f"gsrc:{r.source}"] + 1 > gcap[r.source]
        ):
            return f"general_source.{r.source}"
        return None

    def add(r: Rec) -> None:
        picks.append((r, count[key(r)]))
        count[key(r)] += 1
        st[r.bucket or ""] += 1
        if r.generated:
            st["gen"] += 1
        if r.explanatory:
            st["expl"] += 1
        if r.bucket == "domain":
            st["dom_gen"] += r.generated
            st["dom_read"] += r.reading
            st["dom_admin"] += r.admin_reading
            st["dom_police"] += r.police
        if r.bucket == "safety":
            st["refuse" if r.safety == "refuse" else "comply"] += 1
        if r.bucket == "general":
            st[f"gsrc:{r.source}"] += 1

    def take(stages: list[tuple[list[Rec], int]], counter: str, target: int) -> None:
        for pool, k in stages:
            for r in pool:
                if st[counter] >= target:
                    return
                if count[key(r)] != k:
                    continue
                why = cap_reject(r)
                if why is not None:
                    capped.setdefault(key(r), why)
                    continue
                add(r)

    def levels(*pools: list[Rec]) -> list[tuple[list[Rec], int]]:
        return [(pool, k) for k in range(reps) for pool in pools]

    by = {b: [r for r in elig if r.bucket == b] for b in BUCKETS}
    refuse = [r for r in by["safety"] if r.safety == "refuse"]
    comply = [r for r in by["safety"] if r.safety == "comply"]
    take(levels(refuse), "refuse", t["refuse"])
    take(levels(comply), "comply", t["comply"])
    first = [r for r in by["general"] if r.source in GENERAL_FIRST_SOURCES]
    rest = [r for r in by["general"] if r.source not in GENERAL_FIRST_SOURCES]
    take(levels(first, rest), "general", t["general"])
    # D2-0695 [라](회차 EX3): 기출꼴 규칙판(r.exam)은 경찰 몫 안에서 **전부 먼저** — 다른 경찰 사람 저작이 그만큼 덜 뽑힘.
    # 규칙판이 없으면 아래 목록은 옛 순서와 같음(바이트 불변)
    pe = [r for r in by["domain"] if r.exam]
    ph = [r for r in by["domain"] if r.police and not r.generated and not r.exam]
    pg = [r for r in by["domain"] if r.police and r.generated]
    take(levels(pe, ph, pg) if pe else levels(ph, pg), "dom_police", t["police_min"])
    # 도메인 나머지도 사람 저작 먼저, 생성분은 모자라는 만큼만(D2-0525 ① — D2-0501 ① 「사람 저작 뼈대」를 경찰 몫 밖에도)
    dh = [r for r in by["domain"] if not r.generated and not r.exam]
    dg = [r for r in by["domain"] if r.generated]
    take(levels(pe, dh, dg) if pe else levels(dh, dg), "domain", t["domain"])
    picked = {key(r) for r, _k in picks}
    dropped = Counter(v for k, v in capped.items() if k not in picked)
    shares = shares_of(
        [
            (
                r.bucket,
                r.police,
                r.generated,
                r.reading,
                r.admin_reading,
                r.explanatory,
                r.safety,
                r.source,
            )
            for r, _k in picks
        ],
        p,
        n,
        command,
    )
    fill = {
        k: {"target": t[c], "got": st[g]}
        for k, c, g in (
            ("safety_refuse", "refuse", "refuse"),
            ("safety_comply", "comply", "comply"),
            ("general", "general", "general"),
            ("police", "police_min", "dom_police"),
            ("domain", "domain", "domain"),
        )
    }
    return Plan(n, picks, shares, dict(sorted(dropped.items())), set(capped) - picked, fill)


def shares_of(
    rows: list[tuple[Any, ...]], p: SftParams, n: int | None, command: str = SFT
) -> dict[str, dict[str, Any]]:
    """mix.shares — 행 = (bucket, police, generated, reading, admin_reading, explanatory, safety, source). 계획과 사후 재셈이 같은 정의를 씀.
    판 9: 규칙 `police` 의 분모 = 총 건수(§31.2), 명령마다 다른 세 값의 key 칸은 CMD_KEYS(S_C — §31.4)."""
    ck = CMD_KEYS[command]
    c: Counter[str] = Counter()
    gsrc: Counter[str] = Counter()
    for b, pol, gen, rd, adm, ex, saf, src in rows:
        c[b] += 1
        c["all"] += 1
        if gen:
            c["gen"] += 1
            c["expl"] += bool(ex)
        if b == "domain":
            c["dom_police"] += bool(pol)
            c["dom_gen"] += bool(gen)
            c["dom_read"] += bool(rd)
            c["dom_admin"] += bool(adm)
        if b == "safety" and saf == "refuse":
            c["refuse"] += 1
        if b == "general":
            gsrc[src] += 1
    tol = p.share_tolerance

    def rule(key: str, kind: str, nominal: Any, num: int, den: int, t: float) -> dict[str, Any]:
        """ok — 상한: 건수 ≤ 명목 × 분모(오차 0). 하한·목표: 건수가 명목 × 분모에서 max(허용 × 분모, 반 건) 안.
        「반 건」 = 정수 눈금(granularity = 0.5 / 분모) — 건수로는 그보다 가까이 맞출 수 없어서(설계 범위 — 회차 메모). 큰 분모에서는 허용이 이김."""
        real = (num / den) if den else None
        gran = (0.5 / den) if den else None
        slack = max(t * den, 0.5) if den else 0.0
        if kind == "cap":
            ok = real is None or num <= nominal * den + 1e-9
        elif kind == "min":
            ok = real is not None and num >= nominal * den - slack - 1e-9
        else:
            ok = real is not None and abs(num - nominal * den) <= slack + 1e-9
        return {
            "key": key,
            "kind": kind,
            "nominal": nominal,
            "realized": real,
            "tolerance": t,
            "granularity": gran,
            "basis": "records",
            "numerator": num,
            "denominator": den,
            "ok": ok,
        }

    out: dict[str, dict[str, Any]] = {}
    total_ok = n is not None and abs(c["all"] - n) <= tol.budget_rel * n + 1e-9
    out["total"] = {
        "key": ck["sft_total_records"],
        "kind": "target",
        "nominal": n,
        "realized": c["all"],
        "tolerance": tol.budget_rel,
        "granularity": None,
        "basis": "records",
        "numerator": c["all"],
        "denominator": None,
        "ok": bool(total_ok),
    }
    out["general"] = rule(
        ck["general_ratio"],
        "target",
        p.general_ratio,
        c["general"] + c["safety"],
        c["all"],
        tol.share_abs,
    )
    out["safety"] = rule(
        "sft.general_safety", "target", p.general_safety, c["safety"], c["all"], tol.share_abs
    )
    out["safety_refuse"] = rule(
        "sft.mix.safety_refuse_share",
        "target",
        p.safety_refuse_share,
        c["refuse"],
        c["safety"],
        tol.share_abs,
    )
    if not c["safety"] and p.general_safety == 0:
        out["safety_refuse"]["ok"] = (
            True  # 안전 몫 0 이면 거절 몫은 뜻이 없음(분모 0 — realized null)
        )
    out["police"] = rule(
        ck["police_share_min"],
        "min",
        p.police_share_min,
        c["dom_police"],
        c["all"],
        tol.share_abs,
    )
    out["generated_in_domain"] = rule(
        "sft.mix.generated_share_max", "cap", p.generated_share_max, c["dom_gen"], c["domain"], 0.0
    )
    out["reading_in_domain"] = rule(
        "sft.mix.domain_reading_max", "cap", p.domain_reading_max, c["dom_read"], c["domain"], 0.0
    )
    out["admin_reading_in_domain"] = rule(
        "sft.mix.admin_doc_reading_max",
        "cap",
        p.admin_doc_reading_max,
        c["dom_admin"],
        c["domain"],
        0.0,
    )
    out["explanatory_in_generated"] = rule(
        "synth.domain_doc_qa.explanatory_max_share",
        "cap",
        p.explanatory_max_share,
        c["expl"],
        c["gen"],
        0.0,
    )
    for s, cap in sorted(p.general_source_caps.items()):
        if cap is not None:
            out[f"general_source.{s}"] = rule(
                f"sft.mix.general_source_caps.{s}", "cap", cap, gsrc[s], c["general"], 0.0
            )
    return out


COMPOSITION_KEYS = ("police", "nonpolice_domain", "general", "safety")


def composition(rows: Iterable[tuple[Any, bool]], total: int) -> dict[str, Any]:
    """mix.sft_composition(판 9 §31.2 ④) — 행 = (갈래, 경찰). 경찰 = 도메인 갈래의 경찰 기록(규칙 police 의 분자와 같음),
    경찰 밖 도메인 = 도메인 − 경찰, 일반 = 일반 갈래(안전 제외 — 넷의 합 = 총 건수), 안전. 분모 = 총 건수(반복 포함). 계획과 사후 재셈이 같은 정의."""
    c: Counter[str] = Counter()
    for b, pol in rows:
        if b == "domain":
            c["police" if pol else "nonpolice_domain"] += 1
        elif b in ("general", "safety"):
            c[b] += 1
    return {
        k: {"records": c[k], "share": (c[k] / total) if total else None} for k in COMPOSITION_KEYS
    }


def forms_of(rows: Iterable[tuple[Any, bool, str, str]], total: int) -> dict[str, Any]:
    """mix.sft_forms(판 9 §31.7 — 목표·문턱 없는 보고) — 행 = (갈래, 경찰, 꼴, 원천). 꼴 = 입력 meta.task.form(없으면 none)."""
    by: dict[str, Counter[str]] = {b: Counter() for b in BUCKETS}
    mcq: Counter[str] = Counter()
    src: Counter[str] = Counter()
    for b, pol, form, source in rows:
        if b in by:
            by[b][form] += 1
        if form == "mcq":
            mcq["records"] += 1
            if b == "domain":
                mcq["police" if pol else "nonpolice_domain"] += 1
            src[source] += 1
    return {
        "by_bucket": {b: dict(sorted(c.items())) for b, c in by.items()},
        "mcq": {
            "records": mcq["records"],
            "share": (mcq["records"] / total) if total else None,
            "police": mcq["police"],
            "nonpolice_domain": mcq["nonpolice_domain"],
            "by_source": dict(sorted(src.items())),
        },
    }


def capacity(recs: list[Rec], p: SftParams, command: str = SFT) -> dict[str, Any]:
    """모든 몫 규칙을 지키는 가장 큰 총 건수 — 같은 계획 함수로 찾음(위에서 반씩 내려가 가능한 점을 찾고, 그 위 경계를 이분 탐색)."""
    elig = sum(1 for r in recs if r.why is None and r.bucket is not None)
    hi = elig * p.sft_max_repeats
    if hi == 0:
        return {"max_total_records": 0, "limited_by": ["재료 없음"]}
    n, ok_n = hi, None
    while n >= 1:
        if plan(recs, p, n, command).ok:
            ok_n = n
            break
        n //= 2
    if ok_n is None:
        return {"max_total_records": 0, "limited_by": plan(recs, p, max(1, hi), command).failing()}
    lo, top = ok_n, min(hi, ok_n * 2)
    while lo < top:
        mid = (lo + top + 1) // 2
        if plan(recs, p, mid, command).ok:
            lo = mid
        else:
            top = mid - 1
    return {
        "max_total_records": lo,
        "limited_by": plan(recs, p, lo + 1, command).failing()
        if lo < hi
        else ["재료 전부 사용(반복 상한까지)"],
    }


#: capacity 가 반복 상한까지 재료를 다 쓴 경우의 표시(반복 상한 1 로 셀 때는 「반복 없이」로 바꿔 보임 — §41.3)
_ALL_USED = "재료 전부 사용(반복 상한까지)"

#: 몫 규칙 종류의 사람 표시(보고 글만 — measure 의 kind 값은 그대로 min·target·cap)
KIND_KO = {"min": "하한", "target": "목표", "cap": "상한"}
#: 채우기 갈래의 사람 표시(보고 글만)
FILL_KO = {
    "domain": "도메인",
    "general": "일반",
    "police": "경찰(하한)",
    "safety_refuse": "안전 거절",
    "safety_comply": "안전 수행",
}


def rule_label(x: str, shares: Mapping[str, Mapping[str, Any]]) -> str:
    """Plan.failing() 항목 하나를 사람 글로(ux 2026-11-30 지적 1-3·1-6) — 몫 규칙이면 설정 키·값·종류, 채우기면 「채운 수/목표」 풀이.

    보고 글만 — measure(mix.sft_capacity.limited_by)는 원래 문자열 그대로(산출 바이트 불변)."""
    if x.startswith("채우기."):
        name, _, frac = x[len("채우기.") :].partition(" ")
        return f"{FILL_KO.get(name, name)} 갈래 채우기 {frac} 건(채운 수/목표)"
    s = shares.get(x)
    if s is None:
        return x
    return f"{x}(설정 `{s['key']}` {s['nominal']}, {KIND_KO.get(s['kind'], s['kind'])})"


def rule_labels(
    xs: Sequence[str], shares: Mapping[str, Mapping[str, Any]], none: str = "없음"
) -> str:
    return ", ".join(rule_label(x, shares) for x in xs) or none


def null_total_message(
    recs: list[Rec], p: SftParams, cap: Mapping[str, Any], command: str = SFT
) -> str:
    """총 건수 null 보고(mix.md §41.3 — 사람 결정 D2-0826 ①): 두 수를 함께 — 「반복 없이」(같은 capacity 를 반복 상한 1 로) · 「반복 상한 N 까지」.

    보고 글만 — 실행 열쇠·산출 바이트에 들지 않음(이 길은 산출 없이 멈춤). 반복 상한이 이미 1 이면 두 수는 같음(다시 세지 않음).
    파일 경로는 말하지 않고 설정 키만 가리킴(ux 2026-11-30 지적 1-2 — 어느 설정 파일이 정본인지는 따로 정함)."""
    one = (
        cap
        if p.sft_max_repeats == 1
        else capacity(recs, p.model_copy(update={"sft_max_repeats": 1}), command)
    )
    # 규칙 이름 → 설정 키·값(총 건수 규칙 total 의 명목값은 이 n=1 계획의 것이라 빼고 키만 보임)
    shares = {k: v for k, v in plan(recs, p, 1, command).shares.items() if k != "total"}

    def why(c: Mapping[str, Any], label: str) -> str:
        return ", ".join(
            label
            if x == _ALL_USED
            else f"total(총 건수 맞춤 — 설정 `{key}`)"
            if x == "total"
            else rule_label(x, shares)
            for x in c["limited_by"]
        )

    key = CMD_KEYS[command]["sft_total_records"]
    return (
        f"설정 `{key}` 가 아직 정해지지 않았습니다(null). 지금 재료로 모든 몫을 지키는 최대 — "
        f"반복 없이 최대 총 건수 = {one['max_total_records']}(그 위에서 먼저 모자라는 규칙: {why(one, '재료 전부 사용(반복 없이)')}) · "
        f"반복 상한 {p.sft_max_repeats} 까지 최대 총 건수 = {cap['max_total_records']}(그 위에서 먼저 모자라는 규칙: {why(cap, _ALL_USED)}). "
        f"총 건수는 「반복 없이」 값({one['max_total_records']})을 씁니다(사람 결정 D2-0826 ① — 반복으로 부풀리지 않은 수를 총 건수로 씀 · Q2-176 ①) — "
        f"그 값을 설정 `{key}` 에 적고 같은 단계를 다시 돌립니다"
    )


def capacity_two(recs: list[Rec], p: SftParams, cap: Mapping[str, Any], command: str = SFT) -> str:
    """share_unmet 보고의 최대 총 건수 — null 보고와 같은 두 수 꼴(반복 없이 먼저·주로, 반복 상한까지는 보조 — ux 2026-11-30 지적 1-1). 보고 글만."""
    one = (
        cap
        if p.sft_max_repeats == 1
        else capacity(recs, p.model_copy(update={"sft_max_repeats": 1}), command)
    )
    key = CMD_KEYS[command]["sft_total_records"]
    aux = (
        f"(참고: 반복 상한 {p.sft_max_repeats} 까지 {cap['max_total_records']})"
        if p.sft_max_repeats != 1
        else "(반복 상한 1 — 두 수 같음)"
    )
    return (
        f"지금 재료의 최대 총 건수 — 반복 없이 {one['max_total_records']}{aux}. "
        f"총 건수는 「반복 없이」 값({one['max_total_records']})을 씁니다(사람 결정 D2-0826 ①) — 설정 `{key}`"
    )


# ───────────────────────────── precheck ─────────────────────────────


def _view_values(p: SftParams) -> dict[str, Any]:
    return {v: getattr(p, v) for v in VIEW_PARAMS}


def _value_findings(p: SftParams, command: str = SFT) -> list[checks.Finding]:
    """params.values_present — 사람이 정할 값이 비었으면 기본값으로 대신하지 않음(총 건수 null 은 최대값을 센 뒤 따로)."""
    f = []
    miss = []
    if p.general_ratio == "pending":  # 판 9 §31.4 — S_C 일반 몫(Q2-230) 결정 전
        miss.append((CMD_KEYS[command]["general_ratio"], "pending"))
    if p.long_response_max_tokens == "pending":
        miss.append(("sft.mix.long_response_max_tokens", "pending"))
    if p.domain_sources is None:
        miss.append(("sft.mix.domain_sources", None))
    if p.seed is None:
        miss.append(("mix.seed", None))
    miss += [
        (f"sft.mix.general_source_caps.{s}", None)
        for s, c in sorted(p.general_source_caps.items())
        if c is None
    ]
    for k, v in miss:
        f.append(
            checks.Finding(
                "params.values_present",
                "param_value_missing",
                f"설정 `{k}` 가 아직 정해지지 않았습니다({v!r}) — 기본값으로 대신하지 않음",
            )
        )
    return f


def _shares_sum_findings(p: SftParams, command: str = SFT) -> list[checks.Finding]:
    """params.shares_sum(판 9 §31.2 ⑤) — 일반 몫 + 경찰 하한 ≤ 1 그리고 안전 몫 ≤ 일반 몫(분모가 모두 총 건수라 둘 다 지킬 수 있어야 함)."""
    gr = p.general_ratio
    if not isinstance(gr, (int, float)):
        return []  # pending — params.values_present 가 막음
    ck = CMD_KEYS[command]
    if gr + p.police_share_min <= 1 + 1e-9 and p.general_safety <= gr + 1e-9:
        return []
    return [
        checks.Finding(
            "params.shares_sum",
            "param_invalid",
            f"일반 몫 {gr}({ck['general_ratio']}) 와 경찰 몫 하한 {p.police_share_min}({ck['police_share_min']}) 의 합이 1 을 넘어"
            f"(또는 안전 몫 {p.general_safety}(sft.general_safety) 가 일반 몫보다 커서) 둘 다 지킬 수 없습니다. 설정을 고치려면 먼저 사람 결정을 받습니다",
        )
    ]


def _list_findings(p: SftParams) -> list[checks.Finding]:
    """닫힌 목록 셋이 서로 겹치지 않고, 017 뉴스 MRC 가 news_mrc_share 대로 일반 목록에 있음."""
    f = []
    lists = {
        "sft.general_sources": p.general_sources,
        "sft.general_safety_sources": p.general_safety_sources,
        "sft.mix.domain_sources": p.domain_sources or [],
    }
    seen: dict[str, list[str]] = {}
    for k, v in lists.items():
        for s in v:
            seen.setdefault(s, []).append(k)
    for s, ks in sorted(seen.items()):
        if len(ks) > 1:
            f.append(
                checks.Finding(
                    "inputs.sources_assigned",
                    "source_not_in_list",
                    f"원천 `{s}` 가 목록 둘 이상({', '.join(ks)})에 있음 — 한 목록에만",
                )
            )
    if p.news_mrc_share == "general" and (
        NEWS_MRC_SOURCE not in p.general_sources or NEWS_MRC_SOURCE in (p.domain_sources or [])
    ):
        f.append(
            checks.Finding(
                "inputs.sources_assigned",
                "source_not_in_list",
                f"sft.mix.news_mrc_share = general 인데 017 뉴스 MRC(`{NEWS_MRC_SOURCE}`)가 일반 목록에 없거나 도메인 목록에 있음",
            )
        )
    # 판 9 보강 §35.7(D2-0654 ⑥ — 일반 몫 안 017 상한): 원천별 상한은 일반 몫 안에서만 걸림(plan — 갈래 general 인 기록) — 그 원천이
    # 안전·도메인 목록에 있으면 상한이 조용히 아무 기록에도 걸리지 않음. 값은 0~1(null 은 params.values_present 가 막음).
    # 잎 이름 오타(어느 목록에도 없는 이름)는 설정 선언 시험(cf1 — 잎마다 선언)이 잡음 — 여기서 막으면 일반 목록에서 원천을 뺀 뒤 남은 상한 줄도 막힘
    other = {
        s: k
        for k, v in (
            ("sft.general_safety_sources", p.general_safety_sources),
            ("sft.mix.domain_sources", p.domain_sources or []),
        )
        for s in v
    }
    for s, c in sorted(p.general_source_caps.items()):
        if s in other and s not in p.general_sources:
            f.append(
                checks.Finding(
                    "params.general_source_caps_known",
                    "param_invalid",
                    f"설정 `sft.mix.general_source_caps.{s}` 의 원천 `{s}` 가 일반 원천 목록이 아니라 {other[s]} 에 있습니다 — 일반 몫 안 상한이 아무 기록에도 걸리지 않습니다. "
                    "그 원천의 몫 자리를 확인하고 상한 줄을 옮기거나 지웁니다",
                )
            )
        elif c is not None and not 0 <= c <= 1:
            f.append(
                checks.Finding(
                    "params.general_source_caps_known",
                    "param_invalid",
                    f"설정 `sft.mix.general_source_caps.{s}` = {c} — 일반 몫 안 몫이라 0 과 1 사이여야 합니다",
                )
            )
    if both := sorted(set(p.police_share_targets) & set(p.police_share_extra)):
        f.append(
            checks.Finding(
                "params.police_share_lists_disjoint",
                "param_invalid",
                f"몫 이름 {both} 이 경찰 몫 기존 목록(sft.mix.police_share_targets)과 덧붙임 목록(sft.mix.police_share_extra_targets) 둘 다에 있음 — 값의 집은 하나(D2-0049)",
            )
        )
    return f


def _statute_findings(ctx: Ctx, f: list[checks.Finding]) -> None:
    """params.police_statute_list · params.share_tags_known(§33) — 목록 파일·sha·꼴, 가상 몫 이름과 몫 이름 목록(기존 ∪ 덧붙임)의 정합."""
    p = ctx.params
    assert p is not None
    ids, info, probs = statute_list(p)
    f += [checks.Finding("params.police_statute_list", "param_invalid", m) for m in probs]
    given = p.police_statute_ids_path is not None or p.police_statute_ids_sha256 is not None
    known = POLICE_STATUTE_TAG in police_names(p)
    if given and not known:
        f.append(
            checks.Finding(
                "params.share_tags_known",
                "param_invalid",
                f"경찰 출제 법령 목록을 받았는데 가상 몫 이름 `{POLICE_STATUTE_TAG}` 가 경찰 몫 이름 목록(sft.mix.police_share_targets · "
                "sft.mix.police_share_extra_targets)에 없어 그 기록을 경찰 몫으로 세지 못합니다 — 덧붙임 목록(sft.mix.police_share_extra_targets)에 넣습니다"
                "(기존 목록은 trainset·sftgen 단계가 받는 값이라 넣으면 그 단계들이 낡음)",
            )
        )
    if known and not given:
        f.append(
            checks.Finding(
                "params.share_tags_known",
                "param_invalid",
                f"가상 몫 이름 `{POLICE_STATUTE_TAG}` 가 경찰 몫 이름 목록에 있는데 경찰 출제 법령 목록(sft.mix.police_statute_ids_path · "
                "sft.mix.police_statute_ids_sha256)이 없어 그 이름이 붙는 기록이 없습니다 — 목록 경로·sha256 을 함께 적거나 이름을 뺍니다",
            )
        )
    ctx.statute_ids, ctx.statute_info = ids, info


def _lineage_overlap_findings(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    """inputs.ids_disjoint(§33 ② — D2-0631) 의 계보 쪽: 지시학습 입력 하나가 다른 입력의 조상이면 시작 전 거부(같은 기록을 두 번 받음).
    재작성 산출과 그 부모 records 를 함께 받은 경우는 inputs.rewrite_not_doubled 가 이미 막으므로 여기서 거듭 적지 않음."""
    learn = [*ctx.of("human"), *ctx.of("generated")]
    cache: dict[str, list[str]] = {}
    anc = {x.key: A.ancestors(out, x.manifest["content_id"], cache) for x in learn}
    for x in learn:
        rw_parent = (
            {
                pp.get("content_id")
                for pp in x.manifest.get("parents") or []
                if pp.get("role") == "records"
            }
            if is_rewritten(x.manifest)
            else set()
        )
        for y in learn:
            cy = y.manifest["content_id"]
            if y is x or cy not in anc[x.key] or cy in rw_parent:
                continue
            f.append(
                checks.Finding(
                    "inputs.ids_disjoint",
                    "input_invalid",
                    f"`{y.name}`({y.key}) 은 `{x.name}`({x.key}) 의 조상입니다 — 같은 기록을 두 번 받게 됩니다. recipe.yaml 의 이 단계 입력에서 둘 가운데 하나를 뺍니다",
                )
            )


def _registry_findings(ctx: Ctx, f: list[checks.Finding]) -> None:
    probs, _h0, ctx.v0_units = registry_problems(ctx.one("registry").dir)
    f += [
        checks.Finding("inputs.boundary_recheck", "input_invalid", f"registry {n}: {m}")
        for n, m in probs
    ]
    v1 = ctx.one("registry_v01")
    probs, h1, ctx.v01_units = registry_problems(v1.dir)
    f += [
        checks.Finding("inputs.boundary_recheck", "input_invalid", f"registry_v01 {n}: {m}")
        for n, m in probs
    ]
    want = ctx.one("registry").manifest["content_id"]
    ins = [x.get("content_id") for x in ((h1 or {}).get("inputs") or []) if isinstance(x, Mapping)]
    if (h1 or {}).get("version") != "v0.1" or want not in ins:
        f.append(
            checks.Finding(
                "inputs.registry_v01_contains",
                "input_invalid",
                f"registry_v01: registry.json version {(h1 or {}).get('version')!r}(v0.1 이어야 함)·inputs 에 이 실행의 registry {want[:19]} 가 {'있음' if want in ins else '없음'}",
            )
        )
    lack = {u["unit_id"] for u in ctx.v0_units} - {u["unit_id"] for u in ctx.v01_units}
    if lack:
        f.append(
            checks.Finding(
                "inputs.registry_v01_contains",
                "input_invalid",
                f"registry_v01 가 v0 단위 {len(lack)} 개를 품지 않음 — {sorted(lack)[:3]}",
            )
        )


def _blocklist_findings(ctx: Ctx, f: list[checks.Finding]) -> None:
    bl = ctx.one("blocklist")
    probs, bhead, rows = blocklist_problems(bl.dir, N.KNOWN_NORMS)
    for n, m in probs:
        f.append(
            checks.Finding(
                "inputs.blocklist_norm"
                if n == "blocklist.norm_declared"
                else "inputs.boundary_recheck",
                "input_invalid",
                f"blocklist {n}: {m}",
            )
        )
    ctx.block["blocklist"] = {str(r["key"]) for r in rows}
    ctx.block_ids = {(r["doc_id"], r.get("item_key")) for r in iter_shards(bl.dir / "ids")}
    regs = [
        pp["content_id"] for pp in bl.manifest.get("parents") or [] if pp.get("role") == "registry"
    ]
    # 사람 결정 D2-0528 ②(mix.md §18.1 끝): 차단목록의 부모 보존 판 = 「같은 pbench final 실행의 v0 또는 v0.1」 —
    # ① parent registry ∈ {이 실행의 registry(v0), registry_v01} ② blocklist.json.inputs = registry_v01 의 registry.json.inputs(목록째 같음)
    v1x = ctx.one("registry_v01")
    v1 = v1x.manifest["content_id"]
    v0 = ctx.one("registry").manifest["content_id"]
    try:
        rin = json.loads((v1x.dir / "registry.json").read_text(encoding="utf-8")).get("inputs")
    except (OSError, ValueError, AttributeError):
        rin = None
    bin_ = (bhead or {}).get("inputs") if isinstance(bhead, Mapping) else None
    if len(regs) != 1 or regs[0] not in (v0, v1):
        f.append(
            checks.Finding(
                "inputs.blocklist_parent",
                "input_invalid",
                f"blocklist: parent registry {[str(r)[:26] for r in regs]} 가 이 실행의 registry(v0) {v0[:26]}·registry_v01 {v1[:26]} 가운데 하나가 아님(§18.1 — D2-0528 ②)",
            )
        )
    elif not isinstance(rin, list) or bin_ != rin:
        f.append(
            checks.Finding(
                "inputs.blocklist_parent",
                "input_invalid",
                "blocklist: blocklist.json.inputs 가 registry_v01 의 registry.json.inputs 와 다름 — 같은 pbench final 실행의 두 산출이 아님(§18.1 — D2-0528 ②)",
            )
        )
    ctx.block["add"] = set()
    for x in ctx.of("blocklist_add"):
        probs, head, rows = blocklist_problems(x.dir, N.KNOWN_NORMS)
        for n, m in probs:
            f.append(
                checks.Finding(
                    "inputs.blocklist_norm"
                    if n == "blocklist.norm_declared"
                    else "inputs.boundary_recheck",
                    "input_invalid",
                    f"{x.key} {n}: {m}",
                )
            )
        if ((head or {}).get("layers") or {}).get("ids") != 0:
            f.append(
                checks.Finding(
                    "inputs.blocklist_add_derived_only",
                    "input_invalid",
                    f"{x.key}({x.name}): id 층 {((head or {}).get('layers') or {}).get('ids')!r} 줄 — 덧붙는 차단목록은 파생 층만(id 층 0 줄)",
                )
            )
        ctx.block["add"] |= {str(r["key"]) for r in rows}


def _producer_findings(ctx: Ctx, f: list[checks.Finding]) -> None:
    """inputs.producer_config_same(§19.3 ⑥) — 입력 산출의 resolved_config 에 같은 뜻의 값이 있으면 이 실행 값과 같아야 함."""
    p = ctx.params
    assert p is not None
    pairs = (
        ("share_tags_known", "sft.mix.police_share_targets", p.police_share_targets),
        (
            "police_share_extra",
            "sft.mix.police_share_extra_targets",
            p.police_share_extra,
        ),  # 판 8 회차 MX(casegen.md §10.1 ⓔ) — casegen 산출의 resolved_config 에만 있음
        (
            "explanatory_max_share",
            "synth.domain_doc_qa.explanatory_max_share",
            p.explanatory_max_share,
        ),
        (
            "knowledge_dialog_reference_loss",
            "qa.knowledge_dialog_reference_loss",
            p.knowledge_dialog_reference_loss,
        ),
    )
    # 회차 EX3·EG4(trainset.md §22.11 · examgen.md §6): 기출꼴 산출(규칙판·생성판)의 share_tags_known 은 덧붙임 목록을 받음
    extra_pair = (
        "share_tags_known",
        "sft.mix.police_share_extra_targets",
        p.police_share_extra,
    )
    for x in [*ctx.of("human"), *ctx.of("generated")]:
        pdir, pman = ctx.producer.get(x.key, (x.dir, x.manifest))
        if pdir is None:
            continue  # 재작성 입력의 부모를 못 찾음 — _rewrite_findings 가 input_missing 으로 막음
        mine_pairs = (
            (extra_pair, *pairs[1:]) if type_in(pman.get("type"), EXTRA_SHARE_TYPES_V1) else pairs
        )
        try:
            rp = A.resolved_params(pdir)
            # 판 9 §31.5 ⑥: 재작성 입력은 자기 resolved_config 의 params.form ↔ 이 실행의 response_form 도 대조(몫 이름 목록 등은 부모 trainset 의 것)
            rw = A.resolved_params(x.dir) if is_rewritten(x.manifest) else None
        except (OSError, ValueError, KeyError) as e:
            f.append(
                checks.Finding(
                    "inputs.producer_config_same",
                    "input_invalid",
                    f"{x.key}: resolved_config 를 읽지 못함 — {e}",
                )
            )
            continue
        if rw is not None and rw.get("form") is not None and rw["form"] != p.response_form:
            f.append(
                checks.Finding(
                    "inputs.producer_config_same",
                    "producer_config_mismatch",
                    f"입력 `{x.name}` 을 만들 때의 설정 `sft.response_form.form`({rw['form']!r})가 지금 설정({p.response_form!r})과 다름",
                )
            )
        for pk, ck, mine in mine_pairs:
            if rp.get(pk) is None:
                continue
            if CR._norm(rp[pk]) != CR._norm(mine):
                f.append(
                    checks.Finding(
                        "inputs.producer_config_same",
                        "producer_config_mismatch",
                        f"입력 `{x.name}` 을 만들 때의 설정 `{ck}`({rp[pk]!r})가 지금 설정({mine!r})과 다름",
                    )
                )


def _rewrite_findings(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    """판 9 §31.5 — 재작성 입력의 생산자(부모 records) 찾기 · 원 산출과 함께 받지 않음(inputs.rewrite_not_doubled) ·
    재작성 모델 하나(inputs.rewriter_single). ctx.producer·ctx.rw 를 채운다."""
    human_cids = {x.manifest["content_id"]: x for x in ctx.of("human")}
    models: dict[str, list[str]] = {}
    for x in [*ctx.of("human"), *ctx.of("generated")]:
        ctx.producer[x.key] = producer_of(out, x)
        if not is_rewritten(x.manifest):
            continue
        if ctx.producer[x.key][0] is None:
            f.append(
                checks.Finding(
                    "inputs.registry_same",
                    "input_missing",
                    f"{x.key}({x.name}): 재작성 산출의 부모 records(원 지시학습 산출)를 출력 루트에서 찾지 못함 — 보존 목록·생산자 설정을 확인할 수 없음(§31.5 ⑤)",
                )
            )
        for pp in x.manifest.get("parents") or []:
            if (
                pp.get("role") == "records"
                and (y := human_cids.get(pp.get("content_id"))) is not None
            ):
                f.append(
                    checks.Finding(
                        "inputs.rewrite_not_doubled",
                        "input_invalid",
                        f"`{y.name}` 과 그 재작성 산출 `{x.name}` 을 함께 받았습니다. recipe.yaml 의 이 단계 입력에서 원 산출을 뺍니다",
                    )
                )
        try:
            rp = A.resolved_params(x.dir)
        except (OSError, ValueError, KeyError):
            rp = {}
        mdl = rp.get("model")
        mcid = mdl.get("content_id") if isinstance(mdl, Mapping) else None
        models.setdefault(str(mcid), []).append(x.name)
        meas = A.read_measures(x.dir) or {}
        cnt = meas.get("respgen.counts")
        ctx.rw[x.key] = {
            "source": None,
            "rewriter_content_id": mcid,
            "records_seen": 0,
            "applied": 0,
            "passed_through": 0,
            # 생산자 measure respgen.counts.dropped 를 옮겨 적은 사본(다시 세지 않음 — 재지 않았으면 null)
            "producer_dropped": copy.deepcopy(cnt.get("dropped"))
            if isinstance(cnt, Mapping)
            else None,
        }
    if len(models) > 1:
        f.append(
            checks.Finding(
                "inputs.rewriter_single",
                "input_invalid",
                f"재작성 입력들의 재작성 모델이 둘 이상입니다({sorted(models)}). 한 혼합은 한 모델이 한 번 다시 쓴 자료만 씁니다 — 같은 모델로 다시 쓴 산출로 맞춥니다",
            )
        )


def rewrite_dropped(ctx: Ctx) -> int | None:
    """재작성에서 빠진 기록 수(생산자 measure 사본의 합) — 재작성 입력이 없거나 하나라도 재지 않았으면 None."""
    if not ctx.rw:
        return None
    tot = 0
    for v in ctx.rw.values():
        d = v.get("producer_dropped")
        if not isinstance(d, Mapping):
            return None
        tot += sum(int(n) for n in d.values() if isinstance(n, int))
    return tot


def sample_rows(x: In, limit: int | None) -> Iterator[dict[str, Any]]:
    """입력 레코드를 흘려 읽음 — 표본 실행(limit)이고 입력이 전체 산출이면 id 해시 순 앞 N 만(먼저 id 만 한 번 훑음). 실규모 구조(D2-0532 ③)."""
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


def drop_reason(
    r: Mapping[str, Any], source: str, p: Any, v01: Mapping[str, Any], ctx: Ctx, inp: str = ""
) -> tuple[str | None, str | None]:
    """거름(판 6 · 원천 · 차단) — 사유는 앞에서부터 하나: (사유, 차단목록 출처). 차단 대조에 닿은 기록은 bm-1 셈(ctx.bm)에 적힘."""
    if source in p.excluded_sources:
        return "excluded_source", None
    if (h := unit_hit(r, v01)) is not None:
        return (
            "exclude_doc_v01"
            if h[1].get("train_policy") == "exclude_doc"
            else "registered_unit_v01"
        ), None
    if (b := block_source(r, ctx.block, ctx.block_ids, ctx.bm, inp)) is not None:
        ctx.bm.dropped(record_source(r), b)
        return "blocklist", b
    # 판 15 §54 — 다섯 평가 몫 근접 지문(ndb-1): 적중·대조 불가 기록은 사유 blocklist(출처 near — 차단목록 출처 셈 밖, measure mix.near_block)
    if ctx.ndb is not None and ctx.ndb.scan(r, record_source(r)) is not None:
        return "blocklist", NEAR_FROM
    # 거름 규칙 넷 sq-1 — 원천·보존·차단 거름 뒤(켜도 그 셈이 바뀌지 않음), 13 어절 겹침·긴 응답 앞
    if (q := SQ.reason(r, p)) is not None:
        return q, None
    return None, None


def read_records(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    """입력 레코드 전수 — 꼴·id 순서·보존 단위 v0(split.* — 어기면 입력 결함)·계보(record.lineage)·생성분 gen.* 를 소비자로서 다시 보고(§19.4.4),
    판 6 거름(v0.1 추가 단위·차단목록)·원천 목록 배정을 레코드마다 적는다."""
    p = ctx.params
    assert p is not None
    v0 = unit_index(ctx.v0_units)
    add = added_units(ctx.v0_units, ctx.v01_units)
    v01 = unit_index(add)
    want_form = p.response_form == RESPONSE_FORM_REWRITE
    for x in [*ctx.of("human"), *ctx.of("generated")]:
        ctx.bm.start(x.key)
        rewritten = is_rewritten(x.manifest)
        # 판 9 §31.5 ⑤: 재작성 입력의 보존 목록 부모·text 계열 부모는 한 단계 거슬러(부모 records 산출)에서 읽음
        _pdir, pman = ctx.producer.get(x.key, (x.dir, x.manifest))
        regs = {
            pp["content_id"] for pp in pman.get("parents") or [] if pp.get("role") == "registry"
        }
        allowed = {
            ctx.one("registry").manifest["content_id"],
            ctx.one("registry_v01").manifest["content_id"],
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
        try:
            docs, chunks = lineage_index(Path(out), pman)
        except (OSError, ValueError, KeyError) as e:
            f.append(
                checks.Finding(
                    "inputs.boundary_recheck",
                    "input_invalid",
                    f"{x.key} record.lineage: parent 를 읽지 못함 — {e}",
                )
            )
            docs, chunks = {}, {}
        rows = sample_rows(x, p.limit)
        bad: Counter[str] = Counter()
        example: dict[str, str] = {}
        prev = None
        gens: set[str] = set()
        # 회차 EX3 — 생산자가 답 줄 꼴을 보증하는 타입(types.toml requires response.answer_line_gold)은 응답 꼴 검사 면제
        formed = type_in(x.manifest.get("type"), FORMED_TYPES_V1)
        # 회차 EG4 — 문서 단위 계보 타입은 gen.chunk_sha256 을 원문 문서 학습 뷰 글 sha256 과 대조(필요할 때 한 번 셈)
        doc_lineage = x.role == "generated" and type_in(
            x.manifest.get("type"), DOC_LINEAGE_TYPES_V1
        )
        doc_sha: dict[str, str] | None = None
        # 회차 G3(§34.2 ②) — 지문 기록만 계보를 보는 타입(일반 지시·대화·안전 변환)
        ctx_lineage = type_in(x.manifest.get("type"), CONTEXT_LINEAGE_TYPES_V1)
        unmet: Counter[str] = Counter()  # inputs.response_form — 재작성 안 된 대상 꼴(§31.5 ③)
        rws = ctx.rw.get(x.key)
        srcs: set[str] = set()
        reserved = 0  # 입력 기록이 가상 몫 이름을 이미 들고 있음(§33 — 혼합만 붙이는 이름)
        if ctx.statute_ids is not None:
            ctx.statute_by_input.setdefault(x.key, 0)
        for r in rows:
            why = record_problems(r)
            if why is not None:
                bad[why] += 1
                example.setdefault(why, str(r.get("id") if isinstance(r, Mapping) else r)[:80])
                continue
            form = (r["meta"].get("task") or {}).get("form")
            rwm = r["meta"].get("rewrite")
            done = isinstance(rwm, Mapping) and rwm.get("applied") is True
            if want_form and x.role == "human" and form in RW_FORMS_V1 and not done and not formed:
                unmet[str(form)] += 1
            if rws is not None:
                rws["records_seen"] += 1
                rws["applied" if done else "passed_through"] += 1
                srcs.add(str(r["meta"]["source"]))
            if prev is not None and not prev < r["id"]:
                bad["record.order_by_id"] += 1
                example.setdefault("record.order_by_id", r["id"])
            prev = r["id"]
            if not nfc_ok(r):
                bad["text.nfc"] += 1
                example.setdefault("text.nfc", r["id"])
            if (h := unit_hit(r, v0)) is not None:
                bad["split.no_registered_units"] += 1
                example.setdefault("split.no_registered_units", f"{r['id']} ↔ {h[1]['unit_id']}")
            sd = r["meta"]["source_doc_id"]
            if ctx_lineage:
                cx = r["meta"].get("context")
                sd = cx.get("doc_id") if isinstance(cx, Mapping) else None
            if ctx_lineage and sd is None:
                pass  # 지문 없는 기록 — 생산자 general.lineage 가 맡음(§34.2 ②)
            elif docs is None or sd not in docs:
                bad["record.lineage"] += 1
                example.setdefault(
                    "record.lineage", f"{r['id']}: 원천 문서 {sd} 가 text 계열 parent 에 없음"
                )
            elif docs[sd] is not None:
                bad["record.lineage"] += 1
                example.setdefault(
                    "record.lineage", f"{r['id']}: 원천 문서가 제외 라벨({docs[sd]})"
                )
            if x.role == "generated":
                g = r["meta"].get("gen") or {}
                gens.add(str((g.get("generator") or {}).get("name")))
                if doc_lineage:
                    if doc_sha is None:
                        try:
                            doc_sha = doc_view_sha(Path(out), pman)
                        except (OSError, ValueError, KeyError) as e:
                            doc_sha = {}
                            bad["gen.unit_lineage"] += 1
                            example.setdefault(
                                "gen.unit_lineage", f"원문 문서 학습 뷰를 읽지 못함 — {e}"
                            )
                    if doc_sha.get(unit_doc(g.get("unit_id"))) != g.get("chunk_sha256"):
                        bad["gen.unit_lineage"] += 1
                        example.setdefault(
                            "gen.unit_lineage",
                            f"{r['id']}: gen.unit_id {g.get('unit_id')} 의 원문 문서 학습 뷰 글 sha 가 gen.chunk_sha256 과 다름(문서 단위 계보)",
                        )
                elif chunks.get(str(g.get("unit_id"))) != g.get("chunk_sha256"):
                    bad["gen.unit_lineage"] += 1
                    example.setdefault(
                        "gen.unit_lineage",
                        f"{r['id']}: gen.unit_id {g.get('unit_id')} 의 조각 sha 가 조상 source_chunks 와 다름",
                    )
                if unit_hit(r, v0) is not None:
                    bad["inputs.gen_no_held_out"] += 1
                    example.setdefault("inputs.gen_no_held_out", r["id"])
            if POLICE_STATUTE_TAG in ((r["meta"].get("task") or {}).get("share_tags") or []):
                reserved += 1
                example.setdefault("share_tags.reserved", r["id"])
            rec = classify(r, x.role, x.key, p, ctx.statute_ids)
            # D2-0695 [라] — 규칙판은 경찰 몫 안에서 먼저(plan)
            rec.exam = formed and x.role == "human"
            if rec.statute:
                ctx.statute_by_input[x.key] = ctx.statute_by_input.get(x.key, 0) + 1
                fam = str(rec.statute_family)
                ctx.statute_by_family[fam] = ctx.statute_by_family.get(fam, 0) + 1
            if rec.bucket == "safety" and rec.safety not in SAFETY_LABELS:
                bad["safety.label"] += 1
                example.setdefault(
                    "safety.label",
                    f"{r['id']}: 안전 레코드의 거절·수행 라벨(meta.task.safety ∈ {list(SAFETY_LABELS)})이 없음",
                )
            ctx.sq.note(r, p)
            rec.why, rec.block_from = drop_reason(r, rec.source, p, v01, ctx, x.key)
            # §35 — 13 어절 겹침 적중은 거름 전 모든 기록에서 셈(사후 재셈이 같은 모집단을 다시 셈)
            OVB.note(ctx, (x.key, rec.rid), r)
            ctx.recs.append(rec)
        if reserved:
            f.append(
                checks.Finding(
                    "params.share_tags_known",
                    "input_invalid",
                    f"입력 `{x.name}` 의 기록 {reserved} 건이 혼합만 붙이는 가상 몫 이름 `{POLICE_STATUTE_TAG}` 를 meta.task.share_tags 에 이미 들고 있습니다"
                    f"(예 {example.get('share_tags.reserved')}) — 생산자 몫 이름 규칙을 확인합니다",
                )
            )
        if x.role == "generated" and len(gens) > 1:
            bad["gen.single_model"] += 1
            example["gen.single_model"] = f"generator 이름 {sorted(gens)}"
        if rws is not None:
            rws["source"] = next(iter(srcs)) if len(srcs) == 1 else (sorted(srcs) or None)
        if unmet:
            f.append(
                checks.Finding(
                    "inputs.response_form",
                    "response_form_unmet",
                    f"입력 `{x.name}` 에 응답을 다시 쓰지 않은 객관식·단답 기록이 {sum(unmet.values())} 건 있습니다(꼴 {dict(sorted(unmet.items()))}"
                    f"{' — 재작성 산출 안 meta.rewrite.applied 가 참이 아닌 대상 꼴' if rewritten else ''}). "
                    "지시학습 응답 꼴(설정 sft.response_form.form — 짧은 근거 + 마지막 줄 답)을 지키려면 그 원천의 응답 재작성 단계(respgen) 산출을 입력으로 씁니다",
                )
            )
        for k, n in sorted(bad.items()):
            item = (
                "inputs.gen_no_held_out"
                if k == "inputs.gen_no_held_out"
                else "inputs.boundary_recheck"
            )
            f.append(
                checks.Finding(
                    item,
                    "input_invalid",
                    f"{x.key}({x.name}) {k}: {n} 건 — 예 {example.get(k, '')}",
                )
            )
    f += ctx.bm.findings({x.key: x.name for x in ctx.inputs})  # inputs.block_material(판 8 §26.2 ③)
    # 판 9 보강 §33 ② — 지시학습 입력끼리 같은 id(D2-0631: 지난 sftgen-bulk 와 새 sftgen-extra 처럼 같은 문항을 둘 다 받음).
    # 산출 id = 입력 id(반복 사본만 ~r<k>)라 이대로면 사후 record.id_unique 에서야 실패 — 시작 전에 막음
    owner: dict[str, str] = {}
    cross: Counter[tuple[str, str]] = Counter()
    cross_ex: dict[tuple[str, str], str] = {}
    for r in ctx.recs:
        o = owner.setdefault(r.rid, r.inp)
        if o != r.inp:
            cross[(o, r.inp)] += 1
            cross_ex.setdefault((o, r.inp), r.rid)
    names = {x.key: x.name for x in ctx.inputs}
    for (a, b), n in sorted(cross.items()):
        f.append(
            checks.Finding(
                "inputs.ids_disjoint",
                "input_invalid",
                f"입력 `{names.get(a)}`({a}) 와 `{names.get(b)}`({b}) 에 같은 기록 id 가 {n} 건 있습니다(예 {cross_ex[(a, b)]}) — 같은 문항을 두 산출로 받고 있습니다. "
                "recipe.yaml 의 이 단계 입력에서 둘 가운데 하나만 남깁니다(예: 같은 조각을 넓힌 추가 생성 산출을 쓰면 지난 대량 산출은 뺌)",
            )
        )
    ids = Counter((r.inp, r.rid) for r in ctx.recs)
    if dup := [k for k, n in ids.items() if n > 1]:
        f.append(
            checks.Finding(
                "inputs.boundary_recheck",
                "input_invalid",
                f"record.id_unique: 같은 입력 안 같은 id {len(dup)} — {dup[:3]}",
            )
        )
    unknown = sorted({r.source for r in ctx.recs if r.why is None and r.bucket is None})
    for s in unknown:
        f.append(
            checks.Finding(
                "inputs.sources_assigned",
                "source_not_in_list",
                f"원천 `{s}` 의 지시학습 레코드 {sum(1 for r in ctx.recs if r.source == s)} 건이 일반·안전·도메인 원천 목록 어디에도 없음(닫힌 목록)",
            )
        )


def sq_findings(ctx: Ctx) -> list[checks.Finding]:
    """거름 규칙 sq-1 의 설정 오타 막기 — 제외 과제·부칙 질문 원천을 적었는데 입력에 그 (원천, 과제)·원천이 한 건도 없으면 시작 전 거부
    (조용히 아무것도 거르지 않는 실행을 막음). 표본 실행(limit)은 표본에 없을 수 있어 measure mix.sft_filters.unmatched 로만."""
    p = ctx.params
    assert p is not None
    if p.limit is not None:
        return []
    um = ctx.sq.unmatched(p)
    out = []
    for k, cfg in (
        ("excluded_tasks", "sft.mix.excluded_tasks"),
        ("addenda_question_sources", "sft.mix.addenda_question_sources"),
    ):
        if um[k]:
            out.append(
                checks.Finding(
                    "params.sft_filters_known",
                    "param_invalid",
                    f"거름 설정 `{cfg}` 에 적은 {um[k]} 이 지시학습 입력 기록에 한 건도 없습니다(meta.source·task_name 기준) — "
                    "원천 이름·과제 이름의 오타이거나 그 원천 산출이 입력에 없습니다. 이름을 고치거나 그 줄을 지웁니다",
                )
            )
    return out


def long_response_filter(ctx: Ctx) -> None:
    """긴 응답(C11): 정수 상한이면 응답 토큰(입력 tokenizer)이 넘는 레코드를 뺌. none 은 상한 없음.
    거름을 통과한 레코드의 응답 글은 입력을 다시 흘려 읽어 256 개씩 토큰화(본문을 목록에 올리지 않음 — 실규모 구조)."""
    p = ctx.params
    assert p is not None
    if not isinstance(p.long_response_max_tokens, int):
        return
    todo = {(r.inp, r.rid): r for r in ctx.recs if r.why is None}
    batch: list[tuple[Rec, str]] = []

    def flush() -> None:
        for (r, _t), enc in zip(
            batch,
            ctx.tok.encode_batch([t for _r, t in batch], add_special_tokens=False),
            strict=True,
        ):
            r.resp_tokens = len(enc.ids)
            if r.resp_tokens > p.long_response_max_tokens:  # type: ignore[operator]
                r.why = "long_response"
        batch.clear()

    for x in [*ctx.of("human"), *ctx.of("generated")]:
        for rec in sample_rows(x, p.limit):
            r = todo.get((x.key, rec.get("id")))  # type: ignore[arg-type]
            if r is None:
                continue
            batch.append((r, response_text(rec)))
            if len(batch) >= 256:
                flush()
    if batch:
        flush()


def precheck(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None, command: str = SFT
) -> tuple[list[checks.Finding], Ctx]:
    """sft·sft-instruct-start 의 시작 전 전수 조사 — 설정 읽기·값·입력 경계·판 6·목록 배정·계획(몫)·출력 자리까지. 레코드를 모두 읽어 계획을 세운다(run 이 그대로 씀)."""
    f: list[checks.Finding] = []
    out = Path(out)
    ctx = load_inputs(raw, out, f)
    ctx.command = command
    p = ctx.params
    if p is None:
        return f, ctx
    cf, ctx.config_counts = CR.check(
        _view_values(p),
        p.model_dump(mode="json"),
        {
            k: (v.default if not v.is_required() else None)
            for k, v in SftParams.model_fields.items()
        },
        command,
        CR.CONFIG_READS,
    )
    f += [checks.Finding(x.item, x.error, x.message) for x in cf]
    f += _value_findings(p, command)
    f += _shares_sum_findings(p, command)
    f += _list_findings(p)
    _statute_findings(ctx, f)  # 판 9 보강 §33 — 경찰 출제 법령 목록
    if (
        len(ctx.inputs)
        != len(p.human)
        + len(p.generated)
        + len(p.blocklist_add)
        + len(p.bench_qa)
        + len(p.bench_text)
        + 4
    ):
        return f, ctx
    for x in ctx.inputs:
        try:
            why = checks._sample_problem(x.manifest, x.dir, consumer_is_sample=p.limit is not None)
        except (M.ManifestError, OSError, ValueError, KeyError) as e:
            why = f"표본 여부를 판정하지 못함 — {e}"
        if why:
            f.append(checks.Finding("inputs.not_sample", "input_is_sample", f"{x.key}: {why}"))
    _registry_findings(ctx, f)
    _blocklist_findings(ctx, f)
    tctx = checks.Ctx(
        inputs=[
            checks.Input(x.role, x.index, x.ref, x.dir, x.manifest) for x in ctx.of("tokenizer")
        ]
    )
    checks._tokenizer_findings(tctx, f)
    ctx.tokenizer_line = tctx.tokenizer_line
    _rewrite_findings(
        ctx, out, f
    )  # 판 9 §31.5 — 생산자(부모 records) 찾기·함께 받기·재작성 모델 하나
    _producer_findings(ctx, f)
    _lineage_overlap_findings(ctx, out, f)  # 판 9 보강 §33 ② — 입력끼리 조상 관계(D2-0631)
    f += ext_findings(ctx, [*ctx.of("human"), *ctx.of("generated")])  # 판 8 §26.3
    # 판 9 보강 §35 — 13 어절 겹침 재료(외부 벤치 차단 목록과 같은 벤치·평가 전용·지문)
    f += OVB.findings(ctx)
    # 판 15 §54 — 다섯 평가 몫 지문 목록(제어 입력 — near_block 참일 때만)
    f += NF.param_findings(p, command)
    if NF.on(p) and p.leak_list is not None:
        ctx.ndb_list = NF.load(out, p.leak_list, f)
        ctx.ndb = NF.tally(ctx.ndb_list, "turns")
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(checks.Finding("upstream.revoked", "upstream_revoked", msg))
    for x in [*ctx.of("human"), *ctx.of("generated")]:
        if (x.manifest.get("rights") or {}).get("train", "deny") == "deny":
            f.append(
                checks.Finding(
                    "rights.train_allowed",
                    "rights_action_denied",
                    f"{x.key}({x.name}): rights.train = deny",
                )
            )
    if any(
        x.error in ("input_missing", "input_invalid", "edges_tokenizer_mismatch")
        and x.item != "inputs.producer_config_same"
        for x in f
    ):
        return f, ctx
    ctx.ov, fo = OVB.build(ctx)  # §35 — 벤치 슁글 색인(bench_qa 없으면 None)
    f += fo
    read_records(ctx, out, f)
    f += sq_findings(ctx)
    if f:
        return f, ctx
    # §35 — 남은 적중이 있는 기록을 bench_overlap 으로 뺌(앞 거름 뒤 · 긴 응답 거름 앞). 원천 말뭉치는 적중이 있을 때만 읽음
    ctx.ov_measure = OVB.apply(ctx, source_corpora(ctx, out))
    from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리(precheck tokenizer.probes_match 가 있음을 확인)

    assert tctx.tok_dir is not None
    ctx.tok = Tokenizer.from_file(str(tctx.tok_dir / "tokenizer.json"))
    long_response_filter(ctx)
    ctx.capacity = capacity(ctx.recs, p, command)
    if p.sft_total_records is None:
        f.append(
            checks.Finding(
                "params.values_present",
                "param_value_missing",
                null_total_message(ctx.recs, p, ctx.capacity, command),
            )
        )
        return f, ctx
    ctx.plan = plan(ctx.recs, p, p.sft_total_records, command)
    short = [x for x in ctx.plan.failing() if x.startswith("채우기.")]
    rwd = rewrite_dropped(ctx)
    rw_note = (
        f" · 재작성에서 빠진 기록 {rwd if rwd is not None else '모름(생산자 measure 없음)'}(mix.rewrite)"
        if ctx.rw
        else ""
    )  # 판 9 §31.5 ④ — 실패분은 원 응답으로 되채우지 않음
    em = exam_measure(exam_inputs(ctx), ctx.recs, ctx.plan.picks)
    if em["applied"] and em["output_unique"] != em["eligible"]:
        f.append(
            checks.Finding(
                "inputs.shares_feasible",
                "share_unmet",
                f"기출꼴 규칙판 {em['eligible']} 건 가운데 {em['output_unique']} 건만 들어갑니다 — 규칙판은 경찰 몫 안에서 전부 넣는 것이 정한 방식입니다"
                f"(D2-0695 [라] · {EXAM_RULE}). 도메인 몫 {(ctx.plan.fill.get('domain') or {}).get('target')} 건이 규칙판보다 작습니다 — 총 건수(설정 "
                f"`{CMD_KEYS[command]['sft_total_records']}`)를 늘리거나 규칙판 양(trainset.exam.max_items)을 줄이는 것은 사람 값입니다",
            )
        )
    for k in [x for x in ctx.plan.failing() if x in ctx.plan.shares]:
        s = ctx.plan.shares[k]

        f.append(
            checks.Finding(
                "inputs.shares_feasible",
                "share_unmet",
                f"{k} 몫이 설정과 맞지 않습니다 — 설정 {s['nominal']}(`{s['key']}`, {KIND_KO.get(s['kind'], s['kind'])}), 지금 재료로 {s['realized']}"
                f"({s['numerator']}/{s['denominator']}, 허용 ±{s['tolerance']}). 모자란 갈래: {rule_labels(short, ctx.plan.shares)} · "
                f"{capacity_two(ctx.recs, p, ctx.capacity, command)}{rw_note}",
            )
        )
    if f:
        return f, ctx
    checks._output_findings(ctx, f, out, key_of)  # type: ignore[arg-type]
    return f, ctx


# ───────────────────────────── 실행 ─────────────────────────────


def parents_of(p: SftParams) -> list[dict[str, str]]:
    out = [{"role": "human", "content_id": r.content_id} for r in p.human]
    out += [{"role": "generated", "content_id": r.content_id} for r in p.generated]
    out += [
        {"role": k, "content_id": getattr(p, k).content_id}
        for k in ("registry", "registry_v01", "blocklist")
    ]
    out += [{"role": "blocklist_add", "content_id": r.content_id} for r in p.blocklist_add]
    out.append({"role": "tokenizer", "content_id": p.tokenizer.content_id})
    # §35 — 13 어절 겹침 대조 재료(권리를 나르지 않음). 비면 parents 가 판 9 와 같음(기존 산출 바이트 불변)
    out += [{"role": r, "content_id": x.content_id} for r in OVB.ROLES for x in getattr(p, r)]
    return out


def body_and_key(
    p: SftParams, tokenizer_line: str | None, command: str = SFT
) -> tuple[dict[str, Any], str]:
    from .cli import ROOT, SRC_DIR, engine_versions  # noqa: PLC0415 — cli 가 이 모듈을 부름(순환 방지)

    params = {k: v for k, v in p.model_dump(mode="json").items() if k not in SFT_CACHE_IGNORE}
    # 판 9 보강 §33: 경찰 출제 법령 목록을 받지 않은 실행(둘 다 null — 배선 전)은 본문에 칸을 적지 않음 — 판 9 본문과 바이트 같음(실행 열쇠 그대로)
    for k in STATUTE_PARAMS:
        if params.get(k) is None:
            params.pop(k, None)
    # 판 9 보강 §35: 13 어절 겹침 재료를 받지 않은 실행(빈 목록)도 같음 — 판 9 본문과 바이트 같음
    for k in OVB.ROLES:
        if params.get(k) == []:
            params.pop(k, None)
    # 거름 규칙 sq-1: 끈 규칙(기본값 — 빈 표·거짓·빈 목록)은 본문에 적지 않음 — 옛 판 본문과 바이트 같음(실행 정체 그대로)
    for k in SQ.PARAMS:
        if not params.get(k):
            params.pop(k, None)
    # 판 15 §54: 근접 지문 차단을 끈 실행(기본)은 near_block·leak_list 를 본문에 적지 않음 — 판 11 본문과 바이트 같음
    NF.pop_off(params)
    cv = NF.contract_of(p, CONTRACT_VERSION)
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": command,
        "contract_version": cv,
        "params": params,
        "params_hash_excludes": list(SFT_CACHE_IGNORE),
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
        contract_version=cv,
        source_digest=M.tree_digest([SRC_DIR], ROOT),
        image_digest=None,
        tokenizer_line=tokenizer_line,
        chat_line=None,
        seed=None,
    )
    return body, key


def out_id(rid: str, k: int) -> str:
    return rid if k == 0 else f"{rid}~r{k}"


#: 바깥 정렬 한 판(메모리에 올리는 산출 레코드 수 상한) — 반복 사본 id(`~r<k>`)가 입력 id 순서를 깨므로 산출을 id 순으로 내려면 정렬이 필요함.
#: 산출이 이 수 이하면 메모리에서 정렬, 넘으면 정렬된 판을 부분 산출 폴더(_partial)에 내려 두고 합침. 바이트에는 영향 없음(정렬 결과가 같음).
SPOOL_ROWS = 20_000


class _Sorter:
    """id 순 바깥 정렬 — 판마다 정렬해 zstd JSONL 로 내려 두고(shards.write_jsonl_zst — 같은 직렬화) heapq.merge 로 합침. 산출 id 는 서로 다름."""

    def __init__(self, tmp: Path | None, run_rows: int) -> None:
        self.tmp, self.run_rows = tmp, run_rows
        self.buf: list[dict[str, Any]] = []
        self.runs: list[Path] = []

    def add(self, o: dict[str, Any]) -> None:
        self.buf.append(o)
        if len(self.buf) >= self.run_rows and self.tmp is not None:
            self._flush()

    def _flush(self) -> None:
        assert self.tmp is not None
        self.buf.sort(key=lambda o: o["id"])
        self.tmp.mkdir(parents=True, exist_ok=True)
        path = self.tmp / f"run_{len(self.runs):06d}.jsonl.zst"
        write_jsonl_zst(path, self.buf)
        self.runs.append(path)
        self.buf = []

    def result(self) -> Iterator[dict[str, Any]]:
        if not self.runs:
            self.buf.sort(key=lambda o: o["id"])
            out, self.buf = self.buf, []
            return iter(out)
        if self.buf:
            self._flush()
        return heapq.merge(*(read_jsonl_zst(r) for r in self.runs), key=lambda o: o["id"])


def with_mix(rec: Mapping[str, Any], r: Rec, k: int) -> dict[str, Any]:
    o = copy.deepcopy(dict(rec))
    o["id"] = out_id(r.rid, k)
    o["meta"]["mix"] = {
        "bucket": r.bucket,
        "police": r.police,
        "generated": r.generated,
        "reading": r.reading,
        "repeat": k,
        "input": r.inp,
    }
    return o


def sft_outputs(
    ctx: Ctx,
    pl: Plan,
    spool: Path | None,
    resp_by_key: dict[tuple[str, str], int] | None = None,
) -> tuple[dict[str, int], Iterator[dict[str, Any]] | None]:
    """입력을 한 번 다시 흘려 읽어 ① 고른 레코드의 응답·근거 토큰을 세고(mix.evidence_tokens — 반복 포함) ② spool 이 있으면 산출 레코드
    (반복 사본 포함)를 바깥 정렬에 넣어 id 순 흐름을 돌려줌. 본문은 정렬 한 판(SPOOL_ROWS) 넘게 메모리에 두지 않음.
    ③ resp_by_key 를 주면 (입력 키, 입력 id) → 응답 토큰(반복 한 번 몫)을 적음 — 출처별 수지 mix.sft_balance(§41.5)의 재료."""
    p = ctx.params
    assert p is not None
    picks: dict[tuple[str, str], list[tuple[Rec, int]]] = {}
    for r, k in pl.picks:
        picks.setdefault((r.inp, r.rid), []).append((r, k))
    sorter = _Sorter(spool, SPOOL_ROWS) if spool is not None else None
    resp = ev = 0
    batch: list[tuple[int, str, str, tuple[str, str]]] = []

    def flush() -> None:
        nonlocal resp, ev
        a = ctx.tok.encode_batch([t for _n, t, _s, _k in batch], add_special_tokens=False)
        b = ctx.tok.encode_batch([s for _n, _t, s, _k in batch], add_special_tokens=False)
        for (n, _t, sp, key), ea, eb in zip(batch, a, b, strict=True):
            resp += len(ea.ids) * n
            ev += (len(eb.ids) if sp else 0) * n
            if resp_by_key is not None:
                resp_by_key[key] = len(ea.ids)
        batch.clear()

    for x in [*ctx.of("human"), *ctx.of("generated")]:
        for rec in sample_rows(x, p.limit):
            ks = picks.get((x.key, rec.get("id")))  # type: ignore[arg-type]
            if ks is None:
                continue
            t = response_text(rec)
            sp = (rec["meta"].get("task") or {}).get("evidence_span")
            batch.append(
                (
                    len(ks),
                    t,
                    t[sp[0] : sp[1]] if isinstance(sp, list) and len(sp) == 2 else "",
                    (x.key, str(rec.get("id"))),
                )
            )
            if len(batch) >= 256:
                flush()
            if sorter is not None:
                for r, k in ks:
                    sorter.add(with_mix(rec, r, k))
    if batch:
        flush()
    evid = {"response_tokens": resp, "evidence_tokens": ev, "without_evidence": resp - ev}
    return evid, (sorter.result() if sorter is not None else None)


def sft_meaning() -> dict[str, Any]:
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in checks.SFT_MEASURES},
    }


def exposure_rows(ekeys: Iterable[str]) -> list[dict[str, Any]]:
    c = Counter(ekeys)
    return [{"exposure_key": k, "count": n, "by_channel": {"sft": n}} for k, n in sorted(c.items())]


def ledger(ctx: Ctx, pl: Plan) -> dict[str, Any]:
    picked = Counter(f"{r.inp}\x1f{r.rid}" for r, _k in pl.picks)
    by: dict[str, dict[str, Any]] = {}
    for r in ctx.recs:
        b = by.setdefault(
            r.inp, {"in": 0, "eligible": 0, "selected": 0, "dropped": dict.fromkeys(REASONS, 0)}
        )
        b["in"] += 1
        if r.why is not None:
            b["dropped"][r.why] += 1
            continue
        b["eligible"] += 1
        b["selected"] += f"{r.inp}\x1f{r.rid}" in picked
    tot = {"in": 0, "eligible": 0, "selected": 0, "dropped": dict.fromkeys(REASONS, 0)}
    for b in by.values():
        for k in ("in", "eligible", "selected"):
            tot[k] += b[k]
        for k in REASONS:
            tot["dropped"][k] += b["dropped"][k]
    return {
        **tot,
        "not_selected": tot["eligible"] - tot["selected"],
        "out": len(pl.picks),
        "by_input": dict(sorted(by.items())),
    }


def run_sft(bundle: Mapping[str, Any], out: Path, t0: float, command: str = SFT) -> dict[str, Any]:
    base_rss = extrap.rss_now_mb()
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(ROLE)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            "params 꾸러미에 outputs.mixed(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(ctx: Any) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(ctx.params, ctx.tokenizer_line, command)
        return k, b

    key_of.name = name  # type: ignore[attr-defined]
    findings, ctx = precheck(raw, out, key_of=key_of, command=command)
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
    part = P.Partial(out, ctx.key, STAGE if command == SFT else command)
    crash_after = _crash_after(knobs)
    written = 0
    files: list[str] = []
    # 샤드 경계·서명은 계획의 산출 id 만으로(옛 판과 같은 경계) — 본문은 입력을 다시 흘려 읽어 바깥 정렬로 id 순에 맞춤(실규모 구조)
    ids = sorted(out_id(r.rid, k) for r, k in pl.picks)
    plan_chunks = [
        ids[c * PER_SHARD : (c + 1) * PER_SHARD] for c in range(-(-len(ids) // PER_SHARD))
    ]
    sigs = [
        "sha256:"
        + hashlib.sha256(
            (ctx.key + "\n" + f"records.c{c:06d}" + "\n" + "\n".join(cids)).encode()
        ).hexdigest()
        for c, cids in enumerate(plan_chunks)
    ]
    todo = {c for c in range(len(plan_chunks)) if part.done(f"records.c{c:06d}", sigs[c]) is None}
    spool = part.root / "spool"
    shutil.rmtree(spool, ignore_errors=True)
    resp_by_key: dict[tuple[str, str], int] = {}
    evid, stream = sft_outputs(ctx, pl, spool if todo else None, resp_by_key)
    for c, cids in enumerate(plan_chunks):
        rname = f"records.c{c:06d}"
        fname = f"shard_{c:06d}.jsonl.zst"
        chunk = list(itertools.islice(stream, len(cids))) if stream is not None else []
        if c in todo:
            if [o["id"] for o in chunk] != cids:
                raise Fail(
                    "postcheck_failed",
                    f"샤드 {c}: 입력을 다시 읽은 레코드 id 가 계획과 다름(입력이 실행 중에 바뀜?)",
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
        files.append(fname)
    shutil.rmtree(spool, ignore_errors=True)
    w = M.ArtifactWriter(out, tool=TOOL, name=name)
    (w.path / "records").mkdir()
    for fname in files:
        with open(part.dir / fname, "rb") as src, open(w.path / "records" / fname, "wb") as dst:
            shutil.copyfileobj(src, dst)
    expo = exposure_rows(r.ekey for r, _k in pl.picks)
    write_jsonl_zst(w.path / "exposure.jsonl.zst", expo)
    M.write_resolved_config(w.path, body=ctx.body)
    led = ledger(ctx, pl)
    hist = Counter(e["count"] for e in expo)
    v01_add = added_units(ctx.v0_units, ctx.v01_units)
    sample = None
    if p.limit is not None:
        sample = {"limit": p.limit, "units_in": None, "units_taken": led["in"]}
        sample["units_in"] = sum(
            sum(1 for _ in iter_shards(x.dir / "records"))
            for x in [*ctx.of("human"), *ctx.of("generated")]
        )
    picked_b = Counter(r.bucket for r, _k in pl.picks)
    meas: dict[str, Any] = {
        "mix.shares": pl.shares,
        "mix.sft_buckets": {
            b: {
                "records": picked_b.get(b, 0),
                "unique": len({(r.inp, r.rid) for r, _k in pl.picks if r.bucket == b}),
                "repeated": sum(1 for r, k in pl.picks if r.bucket == b and k > 0),
                "police": sum(1 for r, _k in pl.picks if r.bucket == b and r.police),
                "generated": sum(1 for r, _k in pl.picks if r.bucket == b and r.generated),
                "reading": sum(1 for r, _k in pl.picks if r.bucket == b and r.reading),
            }
            for b in BUCKETS
        },
        "mix.sft_capacity": ctx.capacity,
        "mix.dropped_by_cap": pl.dropped_by_cap,
        "mix.long_response": {
            "max_tokens": p.long_response_max_tokens,
            "dropped": led["dropped"]["long_response"],
        },
        "mix.evidence_tokens": evid,
        "mix.sft_ledger": led,
        "mix.config_reads": ctx.config_counts,
        "mix.exposure": {
            "keys": len(expo),
            "max_count": max((e["count"] for e in expo), default=0),
            "hist": {str(k): v for k, v in sorted(hist.items())},
        },
        "mix.eval_marked_residual": None,
        "mix.eval_similar": dict(
            sorted(Counter(fl for r, _k in pl.picks if r.generated for fl in r.flags).items())
        ),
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
            s: sum(1 for r in ctx.recs if r.why == "blocklist" and r.block_from == s)
            for s in ("blocklist", "add")
        },
        "mix.block_material": ctx.bm.measure(),
        "mix.blocklist_dropped_by_input_source": ctx.bm.by_source_measure(),
        OVB.MEASURE: ctx.ov_measure if ctx.ov_measure is not None else OVB.not_applied(),
        "mix.sample": sample,
        "mix.extrapolated_full": None,
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.test_knobs": knobs,
        # 판 9(§31.2 ④·§31.5 ⑨·§31.7·§31.4)
        "mix.sft_composition": composition(
            ((r.bucket, r.police) for r, _k in pl.picks), len(pl.picks)
        ),
        "mix.rewrite": {
            "by_input": dict(sorted(copy.deepcopy(ctx.rw).items())),
            "applied_share": (sum(1 for r, _k in pl.picks if r.applied) / len(pl.picks))
            if ctx.rw and pl.picks
            else None,
        },
        "mix.sft_forms": forms_of(
            ((r.bucket, r.police, r.form, r.source) for r, _k in pl.picks), len(pl.picks)
        ),
        "mix.line": LINE[command],
        # 거름 규칙 넷 sq-1(지시학습 원재료 감사 2026-11-25 §7)
        "mix.sft_filters": SQ.measure(
            p,
            ctx.sq,
            led["dropped"],
            SQ.by_source_task((r.why, r.source, r.task) for r in ctx.recs),
        ),
        # 회차 EX3 — 기출꼴 규칙판(D2-0695 [라])
        "mix.exam": exam_measure(exam_inputs(ctx), ctx.recs, pl.picks),
        # §41.5 — 출처별 수지 대사(1차 재점검 권고 5 · 보고 — 문턱 없음)
        BAL.MEASURE: BAL.build(ctx.recs, pl.picks, resp_by_key, p, REASONS, ctx.tokenizer_line),
        # 판 9 보강 §33 — 경찰 출제 법령 가상 몫
        "mix.police_statute": statute_measure(
            ctx.statute_info,
            ctx.statute_by_input,
            sum(1 for r, _k in pl.picks if r.statute) if ctx.statute_info is not None else None,
            ctx.statute_by_family,
            Counter(str(r.statute_family) for r, _k in pl.picks if r.statute),
        ),
    }
    if ctx.ndb is not None:  # 판 15 §54.4 — 근접 지문 차단을 켠 run 만
        meas[NDB.MEASURE] = ctx.ndb.measure(ctx.ndb_list)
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
    wall = round(time.monotonic() - t0, 3)
    meas["mix.wall_seconds"], meas["mix.peak_rss_mb"] = wall, _peak_rss_mb()
    if sample is not None:
        up = extrap.upstream_basis((x.manifest, x.dir) for x in ctx.inputs)
        meas["mix.extrapolated_full"] = extrap.extrapolate(
            sample,
            by="레코드",
            wall=wall,
            peak=meas["mix.peak_rss_mb"],
            base=base_rss,
            inputs_sample=all(
                A.is_sample(x.manifest, x.dir) for x in [*ctx.of("human"), *ctx.of("generated")]
            ),
            upstream=up[0] if up else None,
            upstream_by=up[1] if up else None,
        )
    assert set(meas) == checks.SFT_MEASURES | ({NDB.MEASURE} if ctx.ndb is not None else set())
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(sft_meaning(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(p, k) for k in SFT_CACHE_IGNORE},
    )
    final = w.commit(
        {
            "contract_version": NF.contract_of(p, CONTRACT_VERSION),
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
                [x.manifest.get("rights") or {} for x in [*ctx.of("human"), *ctx.of("generated")]]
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


# ───────────────────────────── postcheck(산출 파일만 읽어 독립으로 다시 셈) ─────────────────────────────


def _digest(o: Mapping[str, Any], base_id: str | None) -> bytes:
    """레코드 지문 — 정규 JSON(shards.dumps: 열쇠 정렬)의 sha256. meta.mix 를 빼고, base_id 가 있으면 id 를 입력 id 로 되돌림(산출 → 입력 꼴)."""
    o2 = {**o, "meta": {k: v for k, v in (o.get("meta") or {}).items() if k != "mix"}}
    if base_id is not None:
        o2["id"] = base_id
    return hashlib.sha256(dumps(o2).encode("utf-8")).digest()


def _mixrec_problem(o: Mapping[str, Any]) -> str | None:
    mx = (o.get("meta") or {}).get("mix")
    if not isinstance(mx, Mapping) or set(mx) != set(MIX_KEYS):
        return f"meta.mix 칸 {sorted(mx) if isinstance(mx, Mapping) else mx!r} ≠ {list(MIX_KEYS)}"
    if mx["bucket"] not in BUCKETS or not all(
        isinstance(mx[k], bool) for k in ("police", "generated", "reading")
    ):
        return f"meta.mix 값 꼴: {dict(mx)}"
    if not (isinstance(mx["repeat"], int) and mx["repeat"] >= 0 and isinstance(mx["input"], str)):
        return f"meta.mix repeat·input 꼴: {dict(mx)}"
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
        if (
            body.get("tool") != TOOL
            or body.get("role") != ROLE
            or body.get("command") not in COMMANDS
        ):
            rc.append(
                f"본문 tool·role·command = {body.get('tool')}·{body.get('role')}·{body.get('command')}"
            )
        probs += [("artifact.resolved_config", x) for x in rc]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    command = body.get("command") if body.get("command") in COMMANDS else SFT
    meas = dict(measures) if measures is not None else A.read_measures(d)
    want_meas = checks.SFT_MEASURES | ({NDB.MEASURE} if raw.get("near_block") else set())
    if set(meas) != want_meas:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ sft 가 내는 이름: 빠짐 {sorted(want_meas - set(meas))}, 남음 {sorted(set(meas) - want_meas)}",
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
    # 보존·차단·계보 재료(id·열쇠만)
    v0, v1 = (
        registry_problems(ctx.one("registry").dir)[2],
        registry_problems(ctx.one("registry_v01").dir)[2],
    )
    allu = unit_index([*v0, *v1])
    block = {
        "blocklist": {
            str(r["key"]) for r in blocklist_problems(ctx.one("blocklist").dir, N.KNOWN_NORMS)[2]
        },
        "add": set(),
    }
    for x in ctx.of("blocklist_add"):
        block["add"] |= {str(r["key"]) for r in blocklist_problems(x.dir, N.KNOWN_NORMS)[2]}
    ids = {(r["doc_id"], r.get("item_key")) for r in iter_shards(ctx.one("blocklist").dir / "ids")}
    # 판 9 보강 §33 — 경찰 출제 법령 목록을 다시 읽어(sha 대조) 같은 규칙으로 경찰을 다시 판정
    s_ids, s_info, s_probs = statute_list(p)
    probs += [("mix.shares_recount", f"경찰 출제 법령 목록: {m}") for m in s_probs]
    n_statute = 0
    fam_statute: Counter[str] = Counter()
    ex_keys = set(exam_inputs(ctx))  # 회차 EX3 — mix.exam 재셈
    ex_rows = 0
    ex_unique: set[tuple[str, str]] = set()
    lineage: dict[str, dict[str, str | None] | None] = {}
    ctx_lin: set[str] = (
        set()
    )  # 회차 G3(§34.2 ②) — 지문 기록만 계보를 보는 입력(일반 지시·대화·안전 변환)
    for x in [*ctx.of("human"), *ctx.of("generated")]:
        _pd, pman = producer_of(
            out, x
        )  # 판 9 §31.5 ⑤ — 재작성 입력은 부모 records 의 text 계열 부모로
        lineage[x.key] = lineage_index(out, pman)[0] if pman else None
        if type_in(x.manifest.get("type"), CONTEXT_LINEAGE_TYPES_V1):
            ctx_lin.add(x.key)
    # §41.5 — 출처별 수지 사후 다시 셈(mix.balance_recount): 산출 응답을 섞기 토크나이저로 다시 셈
    try:
        from tokenizers import Tokenizer  # noqa: PLC0415 — 엔진 라이브러리(precheck 가 있음을 확인)

        bal_rc: BAL.Recount | None = BAL.Recount(
            Tokenizer.from_file(str(ctx.one("tokenizer").dir / "tokenizer" / "tokenizer.json"))
        )
    except Exception as e:  # noqa: BLE001 — tokenizers 는 파일 오류를 자기 예외로 던짐
        bal_rc = None
        probs.append(
            (
                BAL.CHECK,
                f"섞기 토크나이저를 읽지 못함(응답 토큰을 다시 셀 수 없음): {e} — 셈 회귀가 아니라 환경일 수 있음: "
                "tokenizer 입력 산출의 tokenizer/tokenizer.json 과 tokenizers 설치를 먼저 확인합니다",
            )
        )
    # 산출을 한 번 흘려 읽음(실규모 구조 — 레코드를 목록에 올리지 않음): 꼴 검사(first)와 대조 검사(second)를 함께 모으고,
    # 꼴이 깨진 레코드가 있으면 옛 판처럼 꼴 검사 결과만 돌려줌. 입력과의 대조는 레코드 지문(meta.mix 를 빼고 id 를 입력 id 로 되돌린
    # 정규 JSON 의 sha256)으로 — 입력을 다시 흘려 읽어 맞춤.
    first: list[tuple[str, str]] = []
    second: list[tuple[str, str]] = []
    sq_on = SQ.enabled(p)  # 거름 규칙 sq-1 — 산출에 남은 적중 0(mix.sft_filters_residual)
    prev = None
    seen: set[str] = set()
    digests: dict[tuple[str, str], bytes] = {}
    occ: Counter[tuple[str, str]] = Counter()
    want: Counter[str] = Counter()
    rows6 = []
    rows_f: list[
        tuple[Any, bool, str, str]
    ] = []  # (갈래, 경찰, 꼴, 원천) — mix.sft_composition·mix.sft_forms 재셈
    n_applied = 0
    n_rows = 0
    try:
        for o in iter_shards(d / "records"):
            n_rows += 1
            why = record_problems(o)
            if why is not None:
                first.append((why, str(o.get("id"))[:80]))
                continue
            if o["id"] in seen:
                first.append(("record.id_unique", o["id"]))
            seen.add(o["id"])
            if prev is not None and not prev < o["id"]:
                first.append(("record.order_by_id", f"{prev} ≥ {o['id']}"))
            prev = o["id"]
            if not nfc_ok(o) or not all(
                unicodedata.is_normalized("NFC", m["content"]) for m in o["messages"]
            ):
                first.append(("text.nfc", o["id"]))
            if (mp := _mixrec_problem(o)) is not None:
                first.append(("mixrec.fields", f"{o['id']}: {mp}"))
                continue
            # 입력과 대조(mixrec.fields — 출력 = 입력 그대로 + meta.mix, 반복 사본 id 규칙)·보존·차단·계보
            mx = o["meta"]["mix"]
            k = mx["repeat"]
            base_id = o["id"][: -len(f"~r{k}")] if k else o["id"]
            if k and not o["id"].endswith(f"~r{k}"):
                second.append(
                    ("mixrec.fields", f"{o['id']}: 반복 번호 {k} 인데 id 가 ~r{k} 로 끝나지 않음")
                )
            key = (str(mx["input"]), base_id)
            if key[0] in ex_keys:
                ex_rows += 1
                ex_unique.add(key)
            dg = _digest(o, base_id)
            if digests.setdefault(key, dg) != dg:
                second.append(
                    (
                        "mixrec.fields",
                        f"{o['id']}: 같은 입력 레코드의 반복 사본끼리 다름(meta.mix 를 뺀 나머지)",
                    )
                )
                continue
            occ[key] += 1
            want[o["meta"]["exposure_key"]] += 1
            meta = o["meta"]
            if unit_hit(o, allu) is not None:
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
                if "gen" in meta:
                    second.append(("gen.no_held_out", f"{o['id']}: 생성 레코드가 보존 단위에 걸림"))
            if block_source(o, block, ids) is not None:
                second.append(("split.no_blocklist_hit", f"{o['id']}: 차단목록 적중"))
            elif (
                BM.material(o)[0] is None
            ):  # 판 8 bm-1 — 재료 없는 기록은 대조되지 않았으므로 「적중 0」이 아님
                second.append(("split.no_blocklist_hit", f"{o['id']}: 차단 대조 재료 없음(bm-1)"))
            if sq_on and (q := SQ.reason(o, p)) is not None:
                second.append(
                    (
                        "mix.sft_filters_residual",
                        f"{o['id']}: 거름 규칙 {SQ.RULE} 의 {q} 에 걸리는 기록이 산출에 남음",
                    )
                )
            lin = lineage.get(mx["input"])
            lin_doc = meta["source_doc_id"]
            if mx["input"] in ctx_lin:
                cx = meta.get("context")
                lin_doc = cx.get("doc_id") if isinstance(cx, Mapping) else None
            if mx["input"] in ctx_lin and lin_doc is None:
                pass  # 지문 없는 기록 — 생산자 general.lineage 가 맡음(§34.2 ②)
            elif lin is None or lin.get(lin_doc, "∅") is not None:
                second.append(
                    (
                        "record.lineage",
                        f"{o['id']}: 원천 문서 {meta['source_doc_id']} 가 text 계열 parent 에 없거나 제외 라벨",
                    )
                )
            # 독립 판정(meta.mix 를 쓰지 않음): 갈래 = 원천 목록, 생성 = meta.gen 이 있는가, 경찰 = share_tags ∩ (기존 ∪ 덧붙임 목록) 또는 경찰 출제 법령 가상 몫(§33)
            task = meta.get("task") or {}
            srcn = meta["source"]
            bl = [
                b
                for b, v in (
                    ("safety", p.general_safety_sources),
                    ("general", p.general_sources),
                    ("domain", p.domain_sources or []),
                )
                if srcn in v
            ]
            gen = "gen" in meta
            rd = task.get("family") == "reading"
            pol, st_only = police_of(meta, p, s_ids)
            n_statute += st_only
            if st_only:
                fam_statute[str(task.get("family"))] += 1
            row = (
                bl[0] if len(bl) == 1 else None,
                pol,
                gen,
                rd,
                rd and srcn in ADMIN_DOC_READING_SOURCES,
                gen and task.get("form") == "explanatory",
                task.get("safety") if srcn in p.general_safety_sources else None,
                srcn,
            )
            if (row[0], row[1], row[2], row[3]) != (
                mx["bucket"],
                mx["police"],
                mx["generated"],
                mx["reading"],
            ):
                second.append(
                    (
                        "mix.shares_recount",
                        f"{o['id']}: meta.mix {dict(mx)} ≠ 다시 판정한 값 {row[:4]}",
                    )
                )
            rows6.append(row)
            if bal_rc is not None:
                bal_rc.note(srcn, row[0], row[1], str(meta["exposure_key"]), key, response_text(o))
            rows_f.append(
                (
                    row[0],
                    row[1],
                    str(task["form"]) if task.get("form") is not None else "none",
                    srcn,
                )
            )
            rwm = meta.get("rewrite")
            n_applied += isinstance(rwm, Mapping) and rwm.get("applied") is True
    except (OSError, ValueError) as e:
        return [*probs, ("jsonl.parse_utf8", str(e))]
    probs += first
    if any(n in ("record.required_fields", "mixrec.fields") for n, _m in first):
        return probs
    found: set[tuple[str, str]] = set()
    # 거름 규칙 sq-1 의 대상·적중을 입력에서 다시 셈(표본이면 같은 표본 — 산출 기록은 늘 표본 안)
    sq_tally = SQ.Tally()
    for x in [*ctx.of("human"), *ctx.of("generated")]:
        for r in sample_rows(x, p.limit):
            if record_problems(r) is None:
                sq_tally.note(r, p)
            key = (x.key, str(r.get("id")))
            dg = digests.get(key)
            if dg is None:
                continue
            found.add(key)
            if _digest(r, None) != dg:
                second.insert(
                    0,
                    (
                        "mixrec.fields",
                        f"{key[1]}: 입력 {key[0]} 의 레코드와 같지 않음(meta.mix 를 뺀 나머지)",
                    ),
                )
    for key in sorted(set(digests) - found):
        second.insert(
            0,
            (
                "mixrec.fields",
                f"{key[1]}: 입력 {key[0]} 의 레코드와 같지 않음(meta.mix 를 뺀 나머지 — 입력에 없음)",
            ),
        )
    probs += second
    if over := [k for k, n in occ.items() if n > p.sft_max_repeats]:
        probs.append(
            (
                "mix.shares_recount",
                f"반복 상한 {p.sft_max_repeats} 을 넘은 레코드 {len(over)} — {over[:3]}",
            )
        )
    re_sh = shares_of(rows6, p, p.sft_total_records, command)
    # 판 9 — 구성·꼴 보고·재작성 몫·갈래 표시를 산출만으로 다시 셈(같은 정의 — §31.2 ④·§31.7·§31.5 ⑨·§31.4)
    re_comp = composition(((b, pol) for b, pol, _f, _s in rows_f), len(rows_f))
    if meas.get("mix.sft_composition") != re_comp:
        probs.append(
            (
                "mix.shares_recount",
                f"mix.sft_composition {meas.get('mix.sft_composition')} ≠ 산출을 다시 센 값 {re_comp}",
            )
        )
    re_forms = forms_of(rows_f, len(rows_f))
    m_st = meas.get("mix.police_statute") or {}
    if not isinstance(m_st, Mapping) or (
        m_st.get("applied"),
        m_st.get("tag"),
        m_st.get("list"),
        m_st.get("output_records"),
        (m_st.get("by_family") or {}).get("output")
        if isinstance(m_st.get("by_family"), Mapping)
        else m_st.get("by_family"),
    ) != (
        s_info is not None,
        POLICE_STATUTE_TAG,
        s_info,
        n_statute if s_info is not None else None,
        statute_families(fam_statute) if s_info is not None else None,
    ):
        probs.append(
            (
                "mix.shares_recount",
                f"mix.police_statute {dict(m_st) if isinstance(m_st, Mapping) else m_st} ≠ 다시 센 값(목록 {s_info} · 산출 기록 {n_statute} · 갈래별 {statute_families(fam_statute)})",
            )
        )
    m_ex = meas.get("mix.exam") or {}
    if not isinstance(m_ex, Mapping) or sorted(m_ex.get("inputs") or []) != sorted(ex_keys):
        probs.append(("mix.shares_recount", f"mix.exam 의 규칙판 입력 ≠ 다시 센 {sorted(ex_keys)}"))
    elif ex_keys and (
        m_ex.get("output_records") != ex_rows
        or m_ex.get("output_unique") != len(ex_unique)
        or m_ex.get("output_unique") != m_ex.get("eligible")
    ):
        probs.append(
            (
                "mix.shares_recount",
                f"mix.exam 산출 {m_ex.get('output_records')}·고유 {m_ex.get('output_unique')}·넣을 것 {m_ex.get('eligible')} ≠ 다시 센 "
                f"{ex_rows}·{len(ex_unique)} — 규칙판은 전부 들어가야 함({EXAM_RULE})",
            )
        )
    elif not ex_keys and m_ex.get("applied") is not False:
        probs.append(
            ("mix.shares_recount", "mix.exam: 규칙판 입력이 없는데 applied 가 거짓이 아님")
        )
    if meas.get("mix.sft_forms") != re_forms:
        probs.append(("mix.shares_recount", "mix.sft_forms ≠ 산출을 다시 센 값"))
    if meas.get("mix.line") != LINE[command]:
        probs.append(
            (
                "mix.shares_recount",
                f"mix.line {meas.get('mix.line')!r} ≠ 명령 {command} 의 {LINE[command]!r}",
            )
        )
    mrw = meas.get("mix.rewrite") or {}
    rw_keys = sorted(x.key for x in ctx.of("human") if is_rewritten(x.manifest))
    want_share = (n_applied / len(rows_f)) if rw_keys and rows_f else None
    if (
        not isinstance(mrw, Mapping)
        or sorted(mrw.get("by_input") or {}) != rw_keys
        or mrw.get("applied_share") != want_share
    ):
        probs.append(
            (
                "mix.shares_recount",
                f"mix.rewrite 의 재작성 입력 {sorted((mrw.get('by_input') or {}) if isinstance(mrw, Mapping) else [])}·applied_share "
                f"{mrw.get('applied_share') if isinstance(mrw, Mapping) else None} ≠ 다시 센 {rw_keys}·{want_share}",
            )
        )
    m_sh = meas.get("mix.shares") or {}
    if set(re_sh) != set(m_sh):
        probs.append(("mix.shares_recount", f"규칙 이름 {sorted(m_sh)} ≠ 다시 센 {sorted(re_sh)}"))
    for k, s in re_sh.items():
        got = m_sh.get(k) or {}
        for fld in (
            "numerator",
            "denominator",
            "realized",
            "nominal",
            "ok",
            "kind",
            "key",
            "tolerance",
            "granularity",
        ):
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
    # 노출 장부(mix.exposure_closure)
    try:
        from .shards import read_jsonl_zst  # noqa: PLC0415

        expo = list(read_jsonl_zst(d / "exposure.jsonl.zst"))
    except (OSError, ValueError) as e:
        expo = []
        probs.append(("mix.exposure_closure", f"exposure.jsonl.zst 를 읽지 못함: {e}"))
    got = {e.get("exposure_key"): e for e in expo}
    keys = [e.get("exposure_key") for e in expo]
    if keys != sorted(want):
        probs.append(
            (
                "mix.exposure_closure",
                f"노출 장부 열쇠(줄 {len(keys)})가 산출 레코드의 exposure_key 정렬 목록({len(want)})과 다름",
            )
        )
    for k, n in want.items():
        e = got.get(k) or {}
        if e.get("count") != n or e.get("by_channel") != {"sft": n}:
            probs.append(
                (
                    "mix.exposure_closure",
                    f"{k}: 장부 {e.get('count')}·{e.get('by_channel')} ≠ 산출 수 {n}",
                )
            )
            break
    hist = Counter(want.values())
    me = meas.get("mix.exposure") or {}
    if me != {
        "keys": len(want),
        "max_count": max(want.values(), default=0),
        "hist": {str(k): v for k, v in sorted(hist.items())},
    }:
        probs.append(("mix.exposure_closure", f"mix.exposure {me} ≠ 장부를 다시 센 값"))
    probs += [("mix.bench_overlap_residual", x) for x in ov_problems(ctx, p, occ, meas, out)]
    # 장부(mix.sft_ledger_closure)
    led = meas.get("mix.sft_ledger") or {}
    try:
        if led["in"] != led["selected"] + led["not_selected"] + sum(led["dropped"].values()):
            probs.append(("mix.sft_ledger_closure", "in ≠ selected + not_selected + Σ dropped"))
        if set(led["dropped"]) != set(REASONS):
            probs.append(
                (
                    "mix.sft_ledger_closure",
                    f"dropped 사유 {sorted(led['dropped'])} ≠ 닫힌 목록 {list(REASONS)}",
                )
            )
        if led["out"] != n_rows or led["selected"] != len(occ):
            probs.append(
                (
                    "mix.sft_ledger_closure",
                    f"out {led['out']}·selected {led['selected']} ≠ 산출 {n_rows}·서로 다른 입력 레코드 {len(occ)}",
                )
            )
        for k, v in led["by_input"].items():
            if v["in"] != v["eligible"] + sum(v["dropped"].values()):
                probs.append(("mix.sft_ledger_closure", f"by_input.{k}: in ≠ eligible + Σ dropped"))
        for k in ("in", "eligible", "selected"):
            if sum(v[k] for v in led["by_input"].values()) != led[k]:
                probs.append(("mix.sft_ledger_closure", f"Σ by_input.{k} ≠ {k}"))
        if (
            sum(
                led["by_input"].get(x.key, {}).get("in", 0)
                for x in [*ctx.of("human"), *ctx.of("generated")]
            )
            != led["in"]
        ):
            probs.append(("mix.sft_ledger_closure", "by_input 이 입력 역할과 맞지 않음"))
    except (KeyError, TypeError) as e:
        probs.append(("mix.sft_ledger_closure", f"mix.sft_ledger 꼴이 아님: {e}"))
    bds = meas.get("mix.blocklist_dropped_by_source") or {}
    # 판 15 §54.2 — 근접 지문 차단(사유 blocklist · 출처 near)은 차단목록 출처 셈 밖이라 measure mix.near_block.dropped 를 더해 닫음
    if isinstance(led.get("dropped"), Mapping) and sum(
        v for v in bds.values() if isinstance(v, int)
    ) + NF.near_dropped(meas) != led["dropped"].get("blocklist"):
        probs.append(
            (
                "mix.sft_ledger_closure",
                f"mix.blocklist_dropped_by_source 합(+ 근접 지문 차단 {NF.near_dropped(meas)}) ≠ dropped.blocklist {led['dropped'].get('blocklist')}",
            )
        )
    probs += [("mix.sft_ledger_closure", x) for x in bm_closure(meas)]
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
    if bal_rc is not None:  # §41.5 대사 등식 ⓐ~ⓔ + 장부·응답 토큰 대조
        bal_probs = bal_rc.problems(
            meas,
            total=p.sft_total_records,
            reasons=REASONS,
            ledger=meas.get("mix.sft_ledger"),
            evidence=meas.get("mix.evidence_tokens"),
            tokenizer_line=ctx.one("tokenizer").manifest.get("tokenizer_line"),
        )
        # 어긋남이 있으면 맨 앞에 뜻 한 줄(ux 2026-11-30 지적 2-1 — 설정을 만지지 않게)
        probs += [(BAL.CHECK, x) for x in ([BAL.HEADER, *bal_probs] if bal_probs else [])]
    probs += [("mix.sft_filters_residual", x) for x in sq_problems(p, sq_tally, meas)]
    roots = [str(out.resolve()), str(Path(__file__).resolve().parents[4])]
    probs += [("mix.sft_no_absolute_paths", x) for x in checks._abs_problems(d, roots)]
    return probs


def sq_problems(p: SftParams, tally: Any, meas: Mapping[str, Any]) -> list[str]:
    """거름 규칙 sq-1 사후 재셈 — measure mix.sft_filters 의 규칙·켬·파라미터·대상·적중 = 입력을 다시 센 값, 사유별 빠짐 = 장부 dropped,
    빠짐 ≤ 적중(앞 거름에 먼저 걸린 기록은 적중에만 듦), 원천·과제별 빠짐 합 = 빠짐, 꺼진 규칙의 빠짐 0."""
    m = meas.get("mix.sft_filters")
    if not isinstance(m, Mapping):
        return ["mix.sft_filters 가 없음"]
    want = SQ.measure(p, tally, {}, {})
    probs = [
        f"mix.sft_filters.{k} {m.get(k)!r} ≠ 다시 센 값 {want[k]!r}"
        for k in ("rule", "applied", "params", "subject", "hits", "unmatched")
        if m.get(k) != want[k]
    ]
    led = (meas.get("mix.sft_ledger") or {}).get("dropped") or {}
    dr = m.get("dropped") or {}
    bst = m.get("dropped_by_source_task") or {}
    for k in SQ.REASONS:
        n = dr.get(k)
        if n != led.get(k):
            probs.append(f"mix.sft_filters.dropped.{k} {n!r} ≠ 장부 dropped.{k} {led.get(k)!r}")
        if not isinstance(n, int):
            continue
        h = want["hits"][k]
        if (h is None and n != 0) or (h is not None and n > h):
            probs.append(
                f"mix.sft_filters.dropped.{k} {n} 이 적중 {h} 보다 큼(꺼진 규칙이면 0 이어야 함)"
            )
        tot = sum(v for t in (bst.get(k) or {}).values() for v in t.values())
        if tot != n:
            probs.append(f"mix.sft_filters.dropped_by_source_task.{k} 합 {tot} ≠ dropped.{k} {n}")
    return probs


def ov_problems(
    ctx: Ctx, p: SftParams, occ: Mapping[tuple[str, str], int], meas: Mapping[str, Any], out: Path
) -> list[str]:
    """§35(D2-0654 ④) 사후 재셈 — 벤치 색인을 입력에서 다시 짓고 학습 입력을 다시 흘려 읽어(표본이면 같은 표본) 뺄 기록을 다시 정함.
    산출에 남은 적중 기록 0 · measure 칸 = 다시 센 값 · 장부 dropped.bench_overlap = measure dropped."""
    drop, again, msgs = OVB.recount(
        ctx,
        [(x.key, sample_rows(x, p.limit)) for x in [*ctx.of("human"), *ctx.of("generated")]],
        source_corpora(ctx, out),
    )
    probs = list(msgs)
    m = meas.get(OVB.MEASURE)
    if not isinstance(m, Mapping):
        return [*probs, f"{OVB.MEASURE} 가 없음"]
    if drop is None:
        if m.get("applied") is not False:
            probs.append(f"bench_qa 입력이 없는데 {OVB.MEASURE}.applied = {m.get('applied')!r}")
        return probs
    if m.get("applied") is not True:
        probs.append(f"bench_qa 입력이 있는데 {OVB.MEASURE}.applied = {m.get('applied')!r}")
    if left := sorted(k for k in occ if k in drop):
        probs.append(f"산출에 벤치 문항과 13 어절 겹침이 남은 기록 {len(left)} 건 — 예 {left[:3]}")
    for k, v in again.items():
        if m.get(k) != v:
            probs.append(f"{OVB.MEASURE}.{k} = {m.get(k)!r} ≠ 다시 센 값 {v}")
    led = (meas.get("mix.sft_ledger") or {}).get("dropped") or {}
    if led.get(OVB.REASON) != m.get("dropped"):
        probs.append(
            f"장부 dropped.{OVB.REASON} {led.get(OVB.REASON)} ≠ {OVB.MEASURE}.dropped {m.get('dropped')}"
        )
    if isinstance(m.get("dropped"), int) and m["dropped"] > len(drop):
        probs.append(f"{OVB.MEASURE}.dropped {m['dropped']} > 다시 정한 뺄 기록 {len(drop)}")
    return probs


def bm_closure(meas: Mapping[str, Any], dropped_total: Any = None) -> list[str]:
    """판 8 §26.4 — 원천별 탈락 합 = 출처별 탈락 합(sft·rl: mix.blocklist_dropped_by_source, blend: 호출자가 dropped_total 로 줌)."""
    bis = meas.get("mix.blocklist_dropped_by_input_source")
    if not isinstance(bis, Mapping):
        return ["mix.blocklist_dropped_by_input_source 가 없음"]
    by = {b: sum(int(v.get(b, 0)) for v in bis.values()) for b in ("blocklist", "add")}
    if dropped_total is None:
        bds = meas.get("mix.blocklist_dropped_by_source") or {}
        want = {b: bds.get(b) for b in ("blocklist", "add")}
    else:
        want = dropped_total
    return (
        []
        if (by == want if isinstance(want, Mapping) else sum(by.values()) == want)
        else [f"mix.blocklist_dropped_by_input_source 합 {by} ≠ 출처별 탈락 {want}"]
    )
