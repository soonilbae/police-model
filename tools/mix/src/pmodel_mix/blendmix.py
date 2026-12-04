# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, T201 — 모듈 한 글자 별칭(M·K·A·P·R·S·V·CR)·명령 줄 도구(사람용 줄)
"""`blend` 명령(판 7, mix.md §19.4.1) — 본 학습 CPT 자료: 도메인 원문(반복 그룹별 등장) + 조각마다 붙인 문답 + 되새김(채널 표)을
구간 둘(main·anneal)의 binidx 로 낸다.

이 판이 하는 일과 하지 않는 일(회차 메모 mix.md §21):
- 값을 대신 정하지 않는다: seed·반복 그룹 표·채널 표가 비었으면 param_value_missing. 되새김 재료 부족은 반복으로 메우지 않고 실현 비율을 보고(D2-0522 Q2-175 ⑦).
- 판 8(§27 — D2-0562): 예산 대조를 지웠다. 규칙(반복·문답·되새김)의 결과인 **필요 토큰**과 적정성 점검표 `mix.adequacy` 를 measures 에 싣고, 사람이
  산출 승인(pmodel decide)으로 확인한다. `cpt.budget_tokens` 는 참고값(점검표 한 줄 — 거부 없음). 행정규칙 첨부는 그룹 원소 {source, field, equals} 로
  가르고(§27.4), 문서 하나 = 등장 하나(`blend.json.doc_unit`, §27.3), 파일럿 자료는 도메인 문서 표집(§27.10). 차단 재료는 규칙 bm-1(§26).
- 꼴 몫 상한(D2-0213 — 원천 갈래별, 건수)은 넘는 꼴의 문항을 순서 끝에서 빼고 남은 풀로 다시 채운다. 문답 풀이 있는 갈래가 상한 때문에
  문항을 하나도 붙이지 못하면 share_unmet(규칙 문답이 없는 갈래의 「모델 생성 ≤ 30%」 — D2-0522 Q2-175 ①).
- 재서술은 몫 0(D2-0511 ①) — 입력으로 오면 거부. 갈래 덮어쓰기(arm)·장르 판정 표·회의록 판정 표는 다음 회차(값이 있으면 거부).
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import shutil
import sys
import time
from array import array
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple

from pydantic import ValidationError

# 판 12 가 이 명령의 출력 규칙을 바꾸지 않음 — 본문·manifest 에 판 11 을 그대로 적음(__init__ 주석) · 판 14 파라미터를 준 run 은 판 14(판 15 도 바꾸지 않음)
from . import CONTRACT_VERSION as PKG_CONTRACT_VERSION
from . import RULES_V11_CONTRACT_VERSION as CONTRACT_VERSION
from . import RULES_V14_CONTRACT_VERSION as V14_CONTRACT_VERSION
from . import TOOL, TOOL_VERSION, checks
from . import artifacts as A
from . import binidx as B
from . import configreads as CR
from . import ndb as NDB
from . import ndbflow as NF
from . import norm as N
from . import partial as P
from . import prepview as V
from . import relmix as RX
from . import rules as R
from . import sftmix as S
from ._vendor import keyindex as K
from ._vendor import manifest as M
from .errors import Fail, recovery
from .meaning import MEASURES_MEANING
from .params import (
    BLEND_CACHE_IGNORE,
    BLEND_IMPLEMENTED,
    BLEND_V14_PARAMS,
    VIEW_PARAMS,
    BlendParams,
)
from .shards import dumps, iter_shards, read_jsonl_zst, write_jsonl_lines_zst, write_jsonl_zst
from .typechecks import type_is_a

BLEND = "blend"
#: 판 14 §46.10 ①(Q-rel-1 답): 과목 관련성 재배합 시범 명령 — blend 와 같은 코드 길에 명령 이름만 넘김. 판 14 네 파라미터는 이 명령만 받고
#: (relevance 필수 · epochs_max·epochs_group 받지 않음), blend 는 판 13 파라미터 그대로(네 파라미터를 주면 param_invalid).
BLEND_REL = "blend-relevance"
BLEND_COMMANDS = (BLEND, BLEND_REL)
ROLE = "binidx"
OUT_TYPE = "binidx"
STAGE = "blend"
PHASES = ("main", "anneal")
DOCS_PER_PIECE = 10_000
ENCODE_BATCH = 256
RENDER = "cpt-qa-plain-1"  # 문답 렌더 판 — 「물음: …\n답: …[\n근거: <원문 문장·구절>]」(생성 문답, 보기 없는 규칙 문답)
#: 렌더 판 2(판 8 §23 ④·§29): 판 1 + 보기가 있는 규칙 문답(qa.options) — 물음 다음 줄부터 「A. …」 보기 줄, 답 = 「<문자>. <정답>」.
#: blend.json.render 는 붙은 문항 가운데 규칙 문답이 하나라도 있으면 판 2(생성 문항만이면 판 1 — 글이 판 1 과 같음)
RENDER_V2 = "cpt-qa-plain-2"
QA_Q, QA_A, QA_E = "물음: ", "답: ", "근거: "
TYPES = {
    "corpus": "clean_text_jsonl",
    "marks": "clean_marks",
    "chunks": "source_chunks",
    "qa": "synthetic_jsonl",
    "rule_qa": "cpt_qa_jsonl",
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
#: 규칙 문답 꼴 표 — 생산자 trainset 계약 상수 `CPT_FORMS_V1`(trainset.md §19.4 — 정본 tools/trainset/src/pmodel_trainset/cptforms.py)의
#: **사본**(판 8 §23 ③). 꼴 → (판정 과제와 같은 꼴, 구조 2-hop). 레코드 flags 가 이 표와 다르거나 표에 없는 꼴이면 input_invalid
#: (생산자·소비자 표가 갈라진 것). 두 표가 같은지는 시험(TS-22 짝)이 대조. synth 이름 = 꼴 id(빼는 꼴 대조용 — cpt_forms_* 목록에 없음)
CPT_FORMS_V1: dict[str, tuple[bool, bool]] = {
    "article_title": (False, False),
    "definition": (False, False),
    "definition_reverse": (False, False),
    "value_cloze": (False, False),
    "value_truefalse": (False, False),
    "proviso": (False, False),
    "list_items": (False, False),
    "cross_ref": (False, False),
    "cross_ref_title": (False, True),
    "article_number": (True, False),
    "cited_article": (False, False),
    "cited_article_truefalse": (False, False),
    "case_name": (False, False),
    "holding_polarity": (True, False),
    "gloss": (False, False),
    # ── 4지 새 꼴(D2-0679 ① — trainset.md §19.15, 보기 중에서 고르는 꼴이라 판정 과제 꼴) ──
    "value_choice": (True, False),
    "cited_article_choice": (True, False),
    "charge_choice": (True, False),
}
RULE_FORMS: dict[str, dict[str, Any]] = {
    k: {"synth": k, "judged": j, "two_hop": t} for k, (j, t) in CPT_FORMS_V1.items()
}
#: 판 16 §55.1 「꼴 표지」 — respgen qgen 꼴 집합 `QG_FORMS_V1`(respgen.md §35.7 — 정본 tools/respgen/src/pmodel_respgen/qgforms.py)의 **사본**:
#: 꼴 → (그 꼴의 보기 수 · 판정 과제와 같은 꼴 · 구조 2-hop). model_generated 는 늘 참(생성 문답 — 꼴 몫 상한 model_generated_max 와 같은 풀에서 셈).
#: 원본 표에는 flags 칸이 없어 「판정 과제와 같은 꼴」 = 보기 넷인 꼴(qagen mcq4 와 같은 규칙)·구조 2-hop = 없음으로 정함(설계 범위 — 구현 회차 MX-qg).
#: 원본 표와 꼴·보기 수가 같은지는 시험(tests/test_mix_qg.py)이 원본 소스를 읽어 대조하고, 원본 표의 정규 JSON sha256 을 아래에 적음.
QG_FORMS_V1: dict[str, tuple[int, bool, bool]] = {
    "span_q": (0, False, False),
    "reverse_q": (0, False, False),
    "value_q": (0, False, False),
    "list_q": (0, False, False),
    "tf_fix": (0, False, False),
    "mcq4_v": (4, True, False),
    "ox_k": (0, False, False),
    "ox_pair": (2, False, False),
    "mcq4_p": (4, True, False),
    "ox_a": (0, False, False),
    "mcq4_a": (4, True, False),
    "apply_q": (0, False, False),
}
QG_FORMS_SOURCE_SHA256_V1 = "f14fd1ebd92e52f59a257ec1070c006f274c8e4e4bdfb0c6eab2e9457109023f"  # respgen qgforms.QG_FORMS_V1 의 정규 JSON(canon) sha256
QG_FORMS: dict[str, dict[str, Any]] = {
    k: {"synth": k, "judged": j, "two_hop": t} for k, (_n, j, t) in QG_FORMS_V1.items()
}
QGEN_TYPE = "qgen_verified_jsonl"
#: qgen 검증 판정(타입 요구 qgv.verified — respgen.md §35.14): 기록마다 meta.qgen.verify.outcome ∈ 이 목록 · rule_ref = QV_RULE
QGV_OUTCOMES = ("pass", "pass_split")
QV_RULE = "qv-1"
#: qverify 의 대조 전용 검증 방식·이름(respgen §35.14 R-qg2 ④ — 담금질에 넣지 않음)
QV_VOTE = "teacher_vote"
#: 판 16 §55.1 「처분 둘」(D2-1118 · 191015Z ④ · §57.4 ⑤) — qgen 입력 run 의 share_unmet 문구 머리(지금 규칙 그대로, 처분만 가름)
QG_CAP_STOP = (
    "[qgen 처분 ⓐ 상한에서 멈춤 — 규칙 문답 없는 갈래는 모델 생성 꼴 상한(model_generated_max)으로 qgen 문답을 붙일 수 없음 · "
    "그 학습 효과 갈래는 열린 결정 Q2-277 까지 보류(qgen 품질 결함 아님 · 재실행 없음)] "
)
QG_SHORT = (
    "[qgen 처분 ⓑ 목표 몫 미달 — qgen 공급이 목표 담금질 몫에 못 미침 · 두 갈래를 같은 낮은 담금질 몫으로 맞춘 대조 run 을 새로 두거나 "
    "생성을 더할지 사람이 정함(조용히 덜 섞어 학습하지 않음 — respgen §35.17 ⑤)] "
)
#: 진술 판이 있는 꼴(답 = 참·거짓) — 근거 줄을 답 꼴 설정과 무관하게 늘 냄(§23 ④ 〔GE200〕)
TRUEFALSE_SUFFIX = "_truefalse"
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
#: 문서 경계 단위(판 8 §27.3 — D2-0563 ②): binidx 문서 하나 = 등장 하나(도메인: 접두 + (조각 → 그 조각의 문답)… + EOS, 되새김: 접두 + 문서 + EOS)
DOC_UNIT = "occurrence"
#: 긴 문서 토큰 분포 구간 경계(계약 상수 — §21.4 ④): 등장 하나의 토큰(접두·EOS·문답 포함)
LONG_DOC_BINS = (("le_2k", 2048), ("2k_8k", 8192), ("8k_32k", 32768), ("gt_32k", None))
KCI_SOURCE = "kci"
#: 반복 상한 0 인 그룹의 문서 = 학습에서 뺌(사람 결정 D2-0575 — 행정규칙 첨부, mix.md §29). 그런 그룹이 있을 때만 문서 장부 사유에 더해짐
EXCLUDED_GROUP = "excluded_group"
DOC_DROPS = (
    "excluded_upstream",
    "doc_role",
    "exclude_doc",
    "exclude_doc_v01",
    "kci_gate",
    "low_relevance",
)


def doc_drops(p: Any) -> tuple[str, ...]:
    """문서 장부의 닫힌 사유 목록 — 문서 표집(doc_sample_share < 1)이 켜졌을 때만 doc_sample 이, 반복 상한 0 인 그룹이 있을 때만
    excluded_group 이 더해짐(꺼진 실행은 칸 없음 — §16.2·§27.10·§29). 판 14: 원천 간 같은 판결 하나(xdup-1)를 준 실행만 cross_dup 이
    거름 사유 바로 뒤에 더해짐(§46.3 — 거름 뒤·표집 앞)."""
    out = DOC_DROPS
    if getattr(p, "cross_source_judgments", None) is not None:
        out = (*out, RX.CROSS_DUP)
    if excluded_groups(p):
        out = (*out, EXCLUDED_GROUP)
    return (*out, R.DOC_SAMPLE) if sampling_on(p) else out


def epochs_map(p: Any) -> dict[str, int]:
    """반복 그룹(판 14 relevance 가 있으면 등급) → 원문 등장 수."""
    rel = getattr(p, "relevance", None)
    if rel is not None:
        return {k: int(v.epochs) for k, v in rel.classes.items()}
    return dict(getattr(p, "epochs_max", None) or {})


def sampling_on(p: Any) -> bool:
    """문서 표집이 켜졌나 — run 몫 < 1 이거나(판 14) 값이 1 미만인 등급 표집 몫이 있음."""
    if p.doc_sample_share < 1.0:
        return True
    rel = getattr(p, "relevance", None)
    return rel is not None and any(
        v.sample_share is not None and v.sample_share < 1.0 for v in rel.classes.values()
    )


def excluded_groups(p: Any) -> list[str]:
    """반복 상한 0 인 그룹(그 그룹 문서를 학습에서 뺌 — D2-0575, mix.md §29). 판 14: 등장 수 0 인 등급."""
    return sorted(g for g, n in epochs_map(p).items() if n == 0)


def qa_drops(p: Any) -> tuple[str, ...]:
    """문항 장부의 닫힌 사유 목록 — 표집이 켜졌을 때만 doc_not_sampled(표집으로 뺀 문서의 문답 — 붙을 자리 없음). 판 14: xdup-1 을 준
    실행만 cross_dup(뺀 지울 쪽 판결의 문답)."""
    out = QA_DROPS
    if getattr(p, "cross_source_judgments", None) is not None:
        out = (*out, RX.CROSS_DUP)
    if excluded_groups(p):
        out = (*out, EXCLUDED_GROUP)
    return (*out, "doc_not_sampled") if sampling_on(p) else out


def contract_of(p: Any, qgen: bool = False) -> int:
    """본문·manifest·열쇠의 계약 판 — 판 14 파라미터(§46.5)를 하나라도 준 실행만 14, 아니면 출력 규칙 판 11 그대로(골든 — [compat]).
    판 15 §54: 근접 지문 차단(near_block)을 켠 blend-relevance 실행만 15. 판 16 §55.1: qa 에 qgen 문답 입력이 있는 실행만 16."""
    if qgen:
        return QG_CONTRACT_VERSION
    if NF.on(p):
        return NF.NDB_CONTRACT_VERSION
    return (
        V14_CONTRACT_VERSION
        if any(getattr(p, k, None) is not None for k in BLEND_V14_PARAMS)
        else CONTRACT_VERSION
    )


#: 판 16 §55.1 — qgen 문답(qgen_verified_jsonl)을 받은 blend·blend-relevance 실행의 계약 판
QG_CONTRACT_VERSION = PKG_CONTRACT_VERSION


def is_qgen(x: Any) -> bool:
    return type_is_a((x.manifest or {}).get("type"), QGEN_TYPE)


def qverify_head(d: Path) -> dict[str, Any]:
    p = Path(d) / "qverify.json"
    return dict(json.loads(p.read_text(encoding="utf-8"))) if p.is_file() else {}


def qgen_findings(ctx: Ctx, out: Path, f: list[checks.Finding]) -> None:
    """판 16 §55.1 시작 전 검사 — inputs.qgen_mode(머리 mode = cpt · 생산자 respgen qverify · 참고 행·대조 전용 검증 거부 ·
    답 꼴 profile.answer_form = qa_answer_render) · 지문 차단 필수 두 갈래(params.near_block_inputs · inputs.qgen_leak_same)."""
    p = ctx.params
    assert p is not None
    qg = [x for x in ctx.of("qa") if is_qgen(x)]
    ctx.qgen = bool(qg)
    if not qg:
        return
    for x in qg:
        h = qverify_head(x.dir)
        tool = (x.manifest.get("producer") or {}).get("tool")
        ver = h.get("verifier") or {}
        why = []
        if tool != "respgen" or h.get("command") != "qverify":
            why.append(f"생산자 {tool} {h.get('command')}(respgen qverify 산출만)")
        if h.get("mode") != "cpt":
            why.append(f"머리 mode {h.get('mode')!r} — 담금질은 mode cpt 산출만(한 문항은 한 용도에만 — respgen.md §35.4)")
        if ver.get("reference") is True:
            why.append("참고 행 검증 산출(verifier.reference 참)")
        if h.get("method") == QV_VOTE or ver.get("name") == QV_VOTE:
            why.append("대조 전용 검증 방식(teacher_vote) 산출")
        af = (h.get("profile") or {}).get("answer_form")
        if af != p.qa_answer_render:
            why.append(f"답 꼴 profile.answer_form {af!r} ≠ qa_answer_render {p.qa_answer_render!r}")
        for w in why:
            f.append(checks.Finding("inputs.qgen_mode", "input_invalid", f"{x.key}({x.name}): {w} — mix.md §55.1"))
    if not NF.on(p) or p.leak_list is None:
        f.append(
            checks.Finding(
                NF.PARAM_CHECK,
                "param_invalid",
                f"{ctx.command}: qgen 문답 입력 {len(qg)} 개를 받았는데 "
                + ("near_block 이 거짓" if not NF.on(p) else "지문 목록 leak_list 가 없음")
                + " — qgen 산출은 지문 차단 없이 섞을 수 없습니다(leak_list + near_block: true · mix.md §55.1 ③ ⓐ)",
            )
        )
        return
    lc = p.leak_list.content_id
    for x in qg:
        got = (qverify_head(x.dir).get("leak") or {}).get("list_content_id")
        if got != lc:
            f.append(
                checks.Finding(
                    "inputs.qgen_leak_same",
                    "input_invalid",
                    f"{x.key}({x.name}): 머리 leak.list_content_id {str(got)[:26]} ≠ 이 run 의 지문 목록 {lc[:26]} — 같은 판의 목록으로 검증한 산출을 받거나 "
                    "목록을 맞춥니다(입력을 고침 · mix.md §55.1 ③ ⓑ)",
                )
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
    member: str | None = (
        None  # 반복 그룹 원소(원천 키 또는 "<field>=<equals>" — 점검표 sources 줄, §27.4)
    )
    chunks: list[dict[str, Any]] = field(default_factory=list)  # [{id, start, end, sha, tail}]
    piece_lens: list[int] = field(default_factory=list)  # 조각별(없으면 문서 전체 하나) 토큰 수
    tokens_text: int = 0
    rel_default: bool = False  # 판 14 rel-1: 등급을 원천 기본(source_default)으로 정함(measure mix.relevance.default_hits)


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
    inp: str = ""  # 입력 키(qa[0] · rule_qa[1] …)
    pos: int = -1  # 그 입력 레코드 흐름에서의 순번(쓰기 때 같은 레코드를 다시 찾음)
    ans_key: str = ""  # (생성) 같은 사실 열쇠 norm(답) — 규칙이 이김(§19.4.1 ④)


@dataclass
class Ctx:
    params: BlendParams | None = None
    command: str = BLEND  # blend · blend-relevance(판 14 §46.10 ①)
    inputs: list[S.In] = field(default_factory=list)
    sx: S.Ctx | None = None
    cctx: checks.Ctx | None = None
    docs: dict[str, Doc] = field(default_factory=dict)
    doc_ledger: dict[str, dict[str, Any]] = field(default_factory=dict)
    items: list[Item] = field(default_factory=list)
    qa_ledger: dict[str, dict[str, Any]] = field(default_factory=dict)
    block_from: Counter = field(default_factory=Counter)
    sampled_out: set[str] = field(
        default_factory=set
    )  # 문서 표집(§27.10)으로 뺀 도메인 문서 id — 그 문서의 문답 = doc_not_sampled
    excluded_docs: set[str] = field(
        default_factory=set
    )  # 반복 상한 0 인 그룹(§29 — D2-0575)으로 뺀 문서 id — 그 문서의 문답 = excluded_group
    grader: RX.Grader | None = None  # 판 14 rel-1(relevance 를 준 실행만)
    xdup: RX.XDup | None = (
        None  # 판 14 xdup-1(cross_source_judgments 를 준 실행만) — xdup.dropped = 뺀 지울 쪽 문서 id
    )
    config_counts: dict[str, int] | None = None
    tok: Any = None
    tokenizer_line: str | None = None
    plan: Plan | None = None
    key: str | None = None
    body: dict[str, Any] | None = None
    hit: Path | None = None
    sample_in: int = 0
    qgen: bool = False  # 판 16 §55.1 — qa 에 qgen_verified_jsonl 입력이 있음(본문·manifest 판 16)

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
    if role in ("qa", "rule_qa") and t in checks.INSTRUCTION_TYPES:
        f.append(
            checks.Finding(
                "inputs.instruction_types_excluded",
                "input_invalid",
                f"{label}({m.get('name')}): 지시학습 타입 {t} 은 사전학습 문답 자리에 넣지 않음(§19.4.4)",
            )
        )
        return None
    if t != TYPES[role] and not (role == "qa" and type_is_a(t, TYPES[role])):  # 판 16 §55.1 — qa 는 하위 타입(qgen_verified_jsonl)도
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
        ("chunks", bool(p.qa or p.rule_qa) and not p.chunks),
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
    for role in ("corpus", "chunks", "qa", "rule_qa", "rephrase", "blocklist_add"):
        for i, ref in enumerate(getattr(p, role)):
            if (x := _load(out, role, i, ref, f)) is not None:
                ctx.inputs.append(x)
    for role in ("registry", "registry_v01", "blocklist", "tokenizer", "marks"):
        ref = getattr(p, role)
        if ref is not None and (x := _load(out, role, None, ref, f)) is not None:
            ctx.inputs.append(x)
    return ctx


# ───────────────────────────── 값 검사 ─────────────────────────────


def _value_findings(p: BlendParams, command: str = BLEND) -> list[checks.Finding]:
    f: list[checks.Finding] = []
    # 판 9 §31.6 ②: 되새김 0 이면 되새김 전용 값(채널 원천 목록·영어 채널)이 비어 있어도 막지 않음 — 값이 있으면 읽고 대조는 그대로
    replay_on = p.replay_ratio > 0
    rel_on = command == BLEND_REL
    if rel_on:
        # 판 14 §46.10 ①: blend-relevance 는 relevance 필수 · epochs_max·epochs_group 을 받지 않음(주면 — 빈 값이어도 — param_invalid).
        # 같은 문서의 반복을 두 표가 정하지 않게(§46.2) · 쓰지 않는 값이 열쇠에 들어가 시범 산출이 거짓으로 낡지 않게
        if p.relevance is None:
            f.append(
                checks.Finding(
                    "params.schema",
                    "param_invalid",
                    "blend-relevance 는 relevance(cpt.relevance_pilot.relevance)가 필수입니다 — 반복은 등급 epochs 가 정함(mix.md §46.10 ①)",
                )
            )
        if given := sorted({"epochs_max", "epochs_group"} & p.model_fields_set):
            f.append(
                checks.Finding(
                    "params.schema",
                    "param_invalid",
                    f"blend-relevance 는 {given} 를 받지 않습니다 — 반복은 relevance 의 등급 epochs 가 정함(cpt.epochs_max·cpt.epochs_group 은 blend 명령 전용, mix.md §46.10 ①)",
                )
            )
    elif given := [k for k in BLEND_V14_PARAMS if getattr(p, k) is not None]:
        # 판 14 §46.10 ①: blend 는 판 13 파라미터 그대로 — 판 14 네 파라미터는 blend-relevance 명령 전용
        f.append(
            checks.Finding(
                "params.schema",
                "param_invalid",
                f"{given} 는 blend-relevance 명령 전용입니다 — 레시피 단계의 command 를 blend-relevance 로(mix.md §46.10 ①)",
            )
        )
    if p.anneal_qa_share is not None and not p.closed_book_qa:
        f.append(
            checks.Finding(
                "params.schema",
                "param_invalid",
                f"anneal_qa_share = {p.anneal_qa_share} 는 닫힌 책 문답(cpt.closed_book_qa)이 참일 때만 받습니다(mix.md §46.4)",
            )
        )
    known_forms = set(GEN_FORMS) | set(CPT_FORMS_V1) | set(QG_FORMS_V1)  # 판 16 — qgen 꼴도 묶음에 적을 수 있음
    for g, cap in sorted((p.qa_form_group_caps or {}).items()):
        if unknown := sorted(set(cap.forms) - known_forms):
            f.append(
                checks.Finding(
                    "params.schema",
                    "param_invalid",
                    f"qa_form_group_caps.{g}.forms 에 꼴 표(생성 GEN_FORMS · 규칙 CPT_FORMS_V1)에 없는 꼴 {unknown} — 오타면 조용히 상한이 걸리지 않음",
                )
            )
    miss = [
        (k, v)
        for k, v, need in (
            ("mix.seed", p.seed, True),
            ("cpt.epochs_group", p.epochs_group, not rel_on),
            ("replay.channel_sources", p.channel_sources, replay_on),
            ("cpt.instruction_mix_per_1k_source_tokens", p.instruction_mix_per_1k, True),
            ("cpt.qa_type_caps", p.qa_type_caps, True),
            ("mix.share_tolerance", p.share_tolerance, True),
            ("cpt.precedent_low_relevance_max_share", p.precedent_low_relevance_max_share, True),
            ("replay.english_channel", p.english_channel, replay_on),
        )
        if v is None and need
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
            elif p.epochs_max[g] < 0:
                f.append(
                    checks.Finding(
                        "params.values_present",
                        "param_invalid",
                        f"반복 그룹 `{g}` 반복 상한 {p.epochs_max[g]} < 0 — 0(학습에서 뺌) 이상",
                    )
                )
            elif 0 < p.epochs_max[g] < p.rephrase_min_original_occurrences:
                # 반복 0 = 그 그룹 문서를 학습에서 뺌(D2-0575 — §29): 넣는 문서가 없으니 「문서마다 원문 최소 횟수」(D2-0212 ①)가 걸리지 않음
                f.append(
                    checks.Finding(
                        "params.values_present",
                        "param_invalid",
                        f"synth.rephrase_min_original_occurrences {p.rephrase_min_original_occurrences} > 그룹 `{g}` 반복 상한 {p.epochs_max[g]}",
                    )
                )
    for g, n in sorted(epochs_map(p).items()) if rel_on else ():
        if (
            0 < n < p.rephrase_min_original_occurrences
        ):  # 판 14: 등급 epochs 도 같은 하한(0 = 학습에서 뺌은 예외)
            f.append(
                checks.Finding(
                    "params.values_present",
                    "param_invalid",
                    f"synth.rephrase_min_original_occurrences {p.rephrase_min_original_occurrences} > 등급 `{g}` 등장 수 {n}",
                )
            )
    if replay_on and p.channel_sources is not None and p.channel_ratio:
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


Member = tuple[str, str, Any, str]  # (원천, 점 경로, 값, 그룹)


def _assign(
    p: BlendParams,
) -> tuple[dict[str, str], dict[str, str], list[Member], list[checks.Finding]]:
    """원천 → 반복 그룹(원천 키 원소), 칸 원소 [(원천, 점 경로, 값, 그룹)], 원천 → 되새김 채널. 원천 키가 두 그룹에 있거나 그룹·채널 둘 다에
    있으면 거부(어디에도 없는 원천·칸 원소 둘에 맞는 문서는 문서를 읽은 뒤 판정 — §27.4)."""
    grp: dict[str, str] = {}
    members: list[Member] = []
    f: list[checks.Finding] = []
    for g, ss in (p.epochs_group or {}).items():
        for s in ss:
            if isinstance(s, str):
                if s in grp and grp[s] != g:
                    f.append(
                        checks.Finding(
                            "inputs.sources_assigned",
                            "source_unassigned",
                            f"원천 `{s}` 가 반복 그룹 둘(`cpt.epochs_group` {grp[s]}·{g})에 있음 — 한 그룹에만",
                        )
                    )
                grp[s] = g
            else:
                members.append((s.source, s.field, s.equals, g))
    chan = {s: c for c, ss in (p.channel_sources or {}).items() for s in ss}
    dom = set(grp) | {m[0] for m in members}
    if p.relevance is not None:  # 판 14 rel-1: 등급 규칙·원천 기본에 적힌 원천이 도메인
        dom |= set(p.relevance.source_default) | {r.source for r in p.relevance.rules}
    f += [
        checks.Finding(
            "inputs.sources_assigned",
            "source_unassigned",
            f"원천 `{s}` 가 도메인 반복 그룹(`cpt.epochs_group` {grp.get(s) or [m[3] for m in members if m[0] == s]})과 되새김 채널(`replay.channel_sources` {chan[s]}) 둘 다에 있음 — 한 곳에만"
            if p.relevance is None
            else f"원천 `{s}` 가 관련성 등급표(`relevance` 규칙·source_default)와 되새김 채널(`replay.channel_sources` {chan[s]}) 둘 다에 있음 — 한 곳에만",
        )
        for s in sorted(dom & set(chan))
    ]
    return grp, chan, members, f


def field_value(rec: Mapping[str, Any], dotted: str) -> tuple[bool, Any]:
    """정제 문서의 점 경로 값 — (있음, 값). 중간이 사전이 아니거나 칸이 없으면 (False, None)(「맞지 않음」 — §27.4)."""
    cur: Any = rec
    for k in dotted.split("."):
        if not isinstance(cur, Mapping) or k not in cur:
            return False, None
        cur = cur[k]
    return True, cur


def group_of(
    rec: Mapping[str, Any], src: str, grp: Mapping[str, str], members: list[Member]
) -> tuple[str | None, str | None, list[str]]:
    """문서 하나의 (그룹, 원소 이름, 맞은 칸 원소 그룹들) — 칸 원소에 하나 맞으면 그것(구체적인 쪽이 이김), 둘 이상이면 그룹 None(호출자가
    source_unassigned), 없으면 원천 키 원소의 그룹."""
    hit = []
    for ms, fld, eq, g in members:
        if ms != src:
            continue
        ok, v = field_value(rec, fld)
        if ok and type(v) is type(eq) and v == eq:
            hit.append((g, f"{fld}={eq}"))
    if len(hit) == 1:
        return hit[0][0], hit[0][1], [hit[0][0]]
    if len(hit) > 1:
        return None, None, [h[0] for h in hit]
    g = grp.get(src)
    return g, (src if g is not None else None), []


# ───────────────────────────── 문서·조각·문답 읽기 ─────────────────────────────


def _first_source(x: S.In) -> str | None:
    """정제 입력 첫 문서의 원천(원본 샤드 한 줄만 읽음) — xdup-1 이 남길 쪽 입력을 먼저 읽으려고 씀. 문서가 없으면 None."""
    for r in iter_shards(x.dir / "documents"):
        return str(r.get("source"))
    return None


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
        yield r["id"], why, r["text"], r.get("source"), r.get("metadata") or {}, r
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
    members: list[Member] | None = None,
    spans: dict[str, list[tuple[int, int, bytes, str]]] | None = None,
) -> list[str]:
    """정제 문서를 cpt 와 같은 표시 뷰·거름(판 1~6)으로 흘려 읽고, 남은 문서를 반복 그룹·채널에 배정한다. 읽는 김에 조각 덮음을 보고
    조각별(조각이 없으면 문서 하나) 토큰 수를 셈 — 글·토큰은 남기지 않음(실규모 구조). 반환 = 덮음이 깨진 문서 id."""
    p = ctx.params
    assert p is not None and ctx.cctx is not None and ctx.sx is not None
    v01 = S.unit_index(S.added_units(ctx.sx.v0_units, ctx.sx.v01_units))
    unassigned: Counter[str] = Counter()
    both: Counter[tuple[str, tuple[str, ...]]] = (
        Counter()
    )  # 칸 원소 둘 이상에 맞은 문서(원천, 그룹들) — source_unassigned
    sampling = sampling_on(p)
    excl = set(excluded_groups(p))
    enc = _Enc(ctx.tok)
    bad: list[str] = []
    ev_bad: list[str] = []
    replay_off: Counter[tuple[str, str, str]] = (
        Counter()
    )  # 판 9 §31.6 ① — 되새김 0 인데 들어온 되새김 원천 문서(입력 키, 이름, 원천)
    # 판 14(§46.2·§46.3): 등급 판정기 · 원천 간 같은 판결 처리기 — 준 실행만(안 준 실행은 지금 길 그대로)
    grader = ctx.grader = RX.Grader(p.relevance) if p.relevance is not None else None
    xd = None
    inputs = ctx.of("corpus")
    if p.cross_source_judgments is not None:
        xj = p.cross_source_judgments
        xd = ctx.xdup = RX.XDup(xj.keeper, xj.sources)
        firsts = {x.key: _first_source(x) for x in inputs}
        if miss := sorted({xj.keeper, *xj.sources} - set(firsts.values())):
            f.append(
                checks.Finding(
                    "inputs.sources_assigned",
                    "input_invalid",
                    f"원천 간 같은 판결(cross_source_judgments)의 원천 {miss} 가 corpus 입력에 없음 — 남길 쪽·지울 쪽 원천은 모두 입력에 있어야 함(mix.md §46.3)",
                )
            )
            return []
        # 남길 쪽 원천 입력을 먼저 읽어 일련번호 색인을 채움(입력 첫 문서의 원천으로 가름 — 안정 정렬, 그 밖의 순서는 그대로). 순서가 틀리면 late_keeper
        inputs = sorted(inputs, key=lambda x: firsts.get(x.key) != xj.keeper)

    def piece_cb(d: Doc, i: int) -> Any:
        def cb(ids: list[int]) -> None:
            d.piece_lens[i] = len(ids)

        return cb

    def xdup_cb(source: str) -> Any:
        def cb(ids: list[int]) -> None:
            assert xd is not None
            xd.add_tokens(source, len(ids))

        return cb

    for x in inputs:
        cnt = [0]
        led = {"in": 0, "out": 0, "dropped": dict.fromkeys(doc_drops(p), 0)}
        for did, why, text, src, md, rec in corpus_items(x, ctx.cctx, p, cnt):
            led["in"] += 1
            if why is None and (v01["doc"].get(did) is not None):
                why = "exclude_doc_v01"
            if why is None and src == KCI_SOURCE and p.kci_gate == "never":
                why = "kci_gate"
            if xd is not None and src == xd.keeper:
                xd.keeper_doc(
                    did, md, why
                )  # 거름 결과까지 색인(남길 쪽이 빠졌으면 지울 쪽도 뺌 — §46.3)
            if why is not None:
                led["dropped"][why] += 1
                continue
            if xd is not None and str(src) in xd.stats and xd.decide(did, str(src), md):
                # xdup-1(§46.3): 거름 뒤·표집과 등급 판정 앞 — 남길 쪽 하나만 남음. 뺀 문서의 고유 토큰은 measure 용으로만 셈
                led["dropped"][RX.CROSS_DUP] += 1
                enc.add(text, xdup_cb(str(src)))
                continue
            dflt = False
            if grader is not None:  # 판 14 rel-1 — 등급이 곧 반복 그룹(등장 수 = 등급 epochs)
                g, dflt = grader.grade(rec, str(src))
                mem, hits = (str(src) if g is not None else None), []
            else:
                g, mem, hits = group_of(rec, str(src), grp, members or [])
            c = chan.get(str(src))
            if len(hits) > 1:
                both[(str(src), tuple(sorted(hits)))] += 1
                continue
            if g is None and c is None:
                unassigned[str(src)] += 1
                continue
            if g is None and p.replay_ratio <= 0:
                replay_off[(x.key, x.name, str(src))] += 1
                continue
            if g is not None and g in excl:
                # 반복 상한 0 인 그룹(§29 — D2-0575 행정규칙 첨부): 학습에서 뺌(표집보다 먼저 — 표집 몫이 이 문서로 흔들리지 않게)
                led["dropped"][EXCLUDED_GROUP] += 1
                ctx.excluded_docs.add(did)
                continue
            # 문서 표집(§27.10 — §16.1 과 같은 해시·같은 적용 순서): 거름을 모두 통과한 **도메인** 문서에만. 되새김은 「도메인 ÷ (1 − 비율)」로 따라 줄어듦
            # 판 14: 등급 sample_share 가 값이면 그 등급 문서에 그 몫(같은 해시 — 문턱만 다름, §46.2)
            share = grader.share_of(g, p.doc_sample_share) if (grader and g) else p.doc_sample_share
            if g is not None and sampling and R.doc_sampled_out(share, p.doc_sample_seed, did):
                led["dropped"][R.DOC_SAMPLE] += 1
                ctx.sampled_out.add(did)
                continue
            low = False
            # 저관련 판례(D2-0523): relevance 가 있으면 판례 원천 문서(그룹이 등급으로 바뀜 — §46.2), 없으면 판례 그룹
            if (str(src) if grader is not None else g) == PRECEDENT_GROUP and g is not None:
                s = md.get("src") or {}
                low = any(str(s.get(k)) in vals for k, vals in LOW_RELEVANCE.items())
            d = Doc(did, str(src), x.key, "domain" if g else "replay", g, c, low, mem)
            d.rel_default = dflt
            ctx.docs[did] = d
            rows = per_doc.get(did)
            if rows and not _cover(d, text, rows):
                bad.append(did)
            for s_, e_, h_, rid in (spans or {}).pop(did, ()):
                # cptqa.evidence_in_parent(소비자 재확인 — §23 ⑤): 근거 글 = 이 문서 학습 쪽 보기 글의 [start, end)
                if hashlib.sha256(text[s_:e_].encode("utf-8")).digest()[:16] != h_:
                    ev_bad.append(rid)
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
    if ev_bad:
        f.append(
            checks.Finding(
                "inputs.boundary_recheck",
                "input_invalid",
                f"규칙 문답 근거 글이 정제 문서 학습 쪽 보기 글의 [start, end) 와 다름(cptqa.evidence_in_parent) {len(ev_bad)} 건 — 예 {sorted(ev_bad)[:3]}",
            )
        )
    for (k, nm, s), n in sorted(replay_off.items()):
        f.append(
            checks.Finding(
                "inputs.replay_unused",
                "replay_not_allowed",
                f"되새김 비율(cpt.replay_ratio)이 0 인데 되새김 원천 입력 `{nm}`({k} — 원천 {s}, 문서 {n})이 들어왔습니다. "
                "쓰지 않는 입력은 결과를 까닭 없이 낡게 하므로 시작하지 않습니다 — recipe.yaml 의 이 단계에서 그 입력을 뺍니다",
            )
        )
    for s, n in sorted(unassigned.items()):
        f.append(
            checks.Finding(
                "inputs.sources_assigned",
                "source_unassigned",
                f"원천 `{s}`(남은 문서 {n})가 도메인 반복 그룹(`cpt.epochs_group`)에도 되새김 채널(`replay.channel_sources`)에도 없음"
                if grader is None
                else f"원천 `{s}`(남은 문서 {n})의 문서가 관련성 등급 규칙(`relevance.rules`)에 맞지 않는데 원천 기본 등급(`relevance.source_default`)도 되새김 채널(`replay.channel_sources`)도 없음(mix.md §46.2)",
            )
        )
    if xd is not None and xd.late_keeper:
        f.append(
            checks.Finding(
                "inputs.sources_assigned",
                "input_invalid",
                f"남길 쪽 원천 `{xd.keeper}` 문서 {xd.late_keeper} 가 지울 쪽 문서보다 뒤에 읽힘(한 입력에 원천이 섞임) — 일련번호 색인이 모자라 같은 판결을 놓칠 수 있어 시작하지 않음(원천마다 정제 산출 하나)",
            )
        )
    for (s, gs), n in sorted(both.items()):
        f.append(
            checks.Finding(
                "inputs.sources_assigned",
                "source_unassigned",
                f"원천 `{s}` 의 문서 {n} 이 반복 그룹 표(`cpt.epochs_group`)의 칸 원소 둘 이상(그룹 {list(gs)})에 맞음 — 한 원소에만 맞게 표를 고칩니다(§27.4)",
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
) -> dict[str, tuple[str, Any, int, int]]:
    """옛 read_chunks 의 자리 — 조각 계보 검사(read_chunk_metas 가 모은 것)·덮음 깨짐을 알리고 {조각 id: (문서 id, 조각 sha, start, end)} 를 돌려줌(남은 문서의 조각만)."""
    if bad:
        fl.append(
            checks.Finding(
                "inputs.chunk_lineage",
                "input_invalid",
                f"조각을 이은 글이 문서의 표시 뷰 글과 다름(덮음 깨짐) {len(bad)} 문서 — 예 {bad[:3]}(조각과 정제·표시 판을 맞춰 다시 만듦)",
            )
        )
    return {
        r[3]: (did, r[4], r[1], r[2])
        for did, rows in per_doc.items()
        if did in ctx.docs
        for r in rows
    }


def _qa_text(rec: Mapping[str, Any], mode: str) -> str:
    g = rec["meta"].get("gen") or {}
    q = str((rec["meta"].get("qa") or {}).get("question") or rec["messages"][0]["content"])
    # 판 16 §55.1 「답 렌더」(D2-1118 · 191015Z ④): qgen 기록(meta.qgen)의 보기 구조 칸은 qverify 가 검증한 순서 그대로 「A. …」 줄로 물음 뒤에 —
    # 답 「<글자>. <보기 글>」만 남고 보기가 빠지지 않게. qgen 입력이 있는 run 만(qagen·규칙 문답 글은 그대로 — 판 15 바이트)
    if isinstance(rec["meta"].get("qgen"), Mapping):
        opts = [str(o.get("text") if isinstance(o, Mapping) else o) for o in g.get("options") or []]
        q += "".join(f"\n{chr(65 + i)}. {o}" for i, o in enumerate(opts))
    a = str((rec["meta"].get("qa") or {}).get("answer") or rec["messages"][-1]["content"])
    s = f"{QA_Q}{q}\n{QA_A}{a}"
    sent = str((g.get("answer") or {}).get("sentence") or "")
    if mode == "span_sentence" and sent and N.norm(sent) not in N.norm(a):
        s += f"\n{QA_E}{sent}"
    return s


def _gen_ans_key(text: str) -> str:
    """생성 문답의 같은 사실 열쇠 답 부분 = 렌더 글의 「답: 」 뒤(근거 줄 앞)의 norm-1 — 옛 판과 같은 자름."""
    return N.norm(
        text.split(f"\n{QA_A}", 1)[1].split(f"\n{QA_E}", 1)[0] if f"\n{QA_A}" in text else ""
    )


def _gen_sentence(rec: Mapping[str, Any]) -> str:
    """생성 문답의 근거 문장(meta.gen.answer.sentence — 렌더 근거 줄과 같은 칸)."""
    g = (rec.get("meta") or {}).get("gen") or {}
    return str((g.get("answer") or {}).get("sentence") or "")


def same_fact(gen_sentence: str, rule_evidence: Any) -> bool:
    """같은 사실 판정(사람 결정 D2-0578 ② — 판 8 §30): 열쇠(문서|norm-1(답))가 같은 규칙 문항 가운데 근거 글이 생성 문항의 근거 문장과 norm-1
    뒤 서로 포함(한쪽이 다른 쪽을 담음)인 것이 하나라도 있어야 같은 사실. 규칙 근거는 문장 또는 구절(조 머리·괄호 안 글)이라 「같음」 대신 「서로 포함」.
    생성 근거 문장이 비면 같은 사실로 보지 않음(지우지 않음 — 확인할 수 없는 것을 지우지 않는다). rule_evidence = norm-1 을 마친 글 모음."""
    sn = N.norm(gen_sentence)
    return bool(sn) and any(e and (sn in e or e in sn) for e in rule_evidence)


def _gen_fact_keys(ctx: Ctx) -> set[str]:
    """생성 문답 입력의 같은 사실 열쇠 모음(미리 훑기 — 규칙 근거 글은 이 열쇠를 가진 규칙 문항 것만 들고 있으려고: 규칙 문항은 실규모 130만 건,
    생성은 수만 건). 거르기 전 전부라 read_qa 의 열쇠를 모두 덮음."""
    p = ctx.params
    assert p is not None
    out: set[str] = set()
    for x in ctx.of("qa"):
        for r in iter_shards(x.dir / "records"):
            sd = str((r.get("meta") or {}).get("source_doc_id"))
            out.add(f"{sd}|{_gen_ans_key(_qa_text(r, p.qa_answer_render))}")
    return out


def _rule_text(rec: Mapping[str, Any], mode: str) -> str:
    """규칙 문답 렌더(판 8 §23 ④ — 생성 문답과 같은 틀): 「물음: <질문>[\nA. <보기>…]\n답: [<문자>. ]<정답>[\n근거: <근거 글>]」.
    보기 꼴(qa.options)은 물음 다음 줄부터 보기 줄, 답 = 「<문자>. <정답>」(렌더 판 2). 근거 줄 = qa.evidence.text — 진술 판이 있는 꼴(*_truefalse)은
    답 꼴 설정과 무관하게 늘, 그 밖은 span_sentence 일 때만, 답에 그 글이 이미 들어 있으면 생략."""
    qa = rec["qa"]
    q, a = str(qa["question"]), str(qa["answer"])
    opts = qa.get("options")
    if opts:
        q += "".join(f"\n{chr(65 + i)}. {o}" for i, o in enumerate(opts))
        a = f"{qa['key']}. {a}"
    s = f"{QA_Q}{q}\n{QA_A}{a}"
    ev = str((qa.get("evidence") or {}).get("text") or "")
    tf = str(qa.get("form")).endswith(TRUEFALSE_SUFFIX)
    if ev and (tf or mode == "span_sentence") and N.norm(ev) not in N.norm(a):
        s += f"\n{QA_E}{ev}"
    return s


def item_text(rec: Mapping[str, Any], gen: bool, mode: str) -> str:
    return _qa_text(rec, mode) if gen else _rule_text(rec, mode)


def read_rule_spans(ctx: Ctx) -> dict[str, list[tuple[int, int, bytes, str]]]:
    """규칙 문답 근거 구간을 문서 id 별로 미리 모음(글은 지문 16 바이트만) — read_docs 가 문서 글을 읽는 김에 cptqa.evidence_in_parent 를 봄
    (문서 글을 들고 있지 않는 실규모 구조라 따로 읽지 않으려고). 꼴이 틀린 근거는 read_qa 가 거부."""
    out: dict[str, list[tuple[int, int, bytes, str]]] = defaultdict(list)
    for x in ctx.of("rule_qa"):
        for r in iter_shards(x.dir / "records"):
            ev = (r.get("qa") or {}).get("evidence") or {}
            s_, e_, t_ = ev.get("start"), ev.get("end"), ev.get("text")
            if type(s_) is int and type(e_) is int and isinstance(t_, str):
                out[str((r.get("meta") or {}).get("source_doc_id"))].append(
                    (s_, e_, hashlib.sha256(t_.encode("utf-8")).digest()[:16], str(r.get("id")))
                )
    return out


def _rule_problem(r: Mapping[str, Any]) -> str | None:
    """규칙 문답 레코드의 꼴 표지·보기 짝(소비자 대조 — §23 ③): 꼴이 사본 표에 없거나 flags 가 표와 다르거나 model_generated 가 거짓이 아니면 사유."""
    qa = r.get("qa") or {}
    form = str(qa.get("form"))
    want = CPT_FORMS_V1.get(form)
    if want is None:
        return f"꼴 표(CPT_FORMS_V1 사본)에 없는 꼴 {form}"
    fl = r.get("flags") or {}
    got = (fl.get("judged_task_like"), fl.get("structural_2hop"))
    if any(type(v) is not bool for v in got) or got != want:
        return f"꼴 {form} 의 표지가 계약 표와 다름"
    if fl.get("model_generated") is not False:
        return "규칙 문답의 model_generated 가 거짓이 아님"
    opts = qa.get("options")
    if opts is not None:
        k = qa.get("key")
        i = ord(k) - 65 if isinstance(k, str) and len(k) == 1 else -1
        if not isinstance(opts, list) or not 0 <= i < len(opts) or opts[i] != qa.get("answer"):
            return f"꼴 {form} 의 보기·정답 자리(options·key)가 정답과 맞지 않음"
    meta = r.get("meta") or {}
    if not isinstance(meta.get("fact_key"), str) or not isinstance(meta.get("exposure_key"), str):
        return "meta.fact_key·exposure_key 가 없음"
    ev = qa.get("evidence") or {}
    if (
        type(ev.get("start")) is not int
        or type(ev.get("end")) is not int
        or not isinstance(ev.get("text"), str)
    ):
        return "qa.evidence{start, end, text} 꼴이 아님"
    return None


def _chunk_tail(ctx: Ctx, doc: str, chunk: str | None) -> str:
    tails = getattr(ctx, "_tails", None)
    if tails is not None:
        return str(tails.get(chunk, ""))
    d = ctx.docs.get(doc)
    for c in d.chunks if d is not None else ():
        if c["id"] == chunk:
            return str(c["tail"])
    return ""


def item_leads(ctx: Ctx, it: Item) -> list[str]:
    """문항이 붙을 때 쓰일 수 있는 앞 이음 — 조각의 첫 문항은 조각 끝 글자로(_lead), 그 뒤 문항은 앞 문항이 「\\n\\n」 으로 끝나 늘 「」."""
    a = _lead(_chunk_tail(ctx, it.doc, it.chunk))
    return [a] if a == "" else [a, ""]


def read_qa(
    ctx: Ctx, chunk_by_id: dict[str, tuple[str, Any, int, int]], f: list[checks.Finding]
) -> None:
    """생성 문답(qa)·규칙 문답(rule_qa — trainset cpt_qa_jsonl)을 흘려 읽어 조각에 잇고 거른다. 입력 보증(split.*·gen.*·cptqa.*)을
    소비자로서 다시 본다(§19.4.4·§23 ⑤). 문항 글은 앞 이음별 토큰 수만 남김(쓰기 때 같은 레코드를 다시 읽음).
    규칙 문답 잇기 = 레코드 attach{chunk_id, chunk_sha256} 가 받은 조각과 맞아야(생성 문답과 같은 규칙 — 어긋나면 no_chunk·chunk_sha),
    그 조각이 근거 끝자리를 담음(start < at ≤ end — 생산자 판정과 같음, trainset.md §19 구현 절 ★1). 같은 사실 열쇠 = 레코드 meta.fact_key 그대로."""
    p = ctx.params
    assert p is not None and ctx.sx is not None
    v0 = S.unit_index(ctx.sx.v0_units)
    v01 = S.unit_index(S.added_units(ctx.sx.v0_units, ctx.sx.v01_units))
    removed = set(p.cpt_forms_removed) | set(p.cpt_forms_start_share_zero)
    rule_keys: dict[
        str, str
    ] = {}  # fact_key → 그 열쇠를 가진 규칙 꼴(사전순 가장 앞 — dup_rule_by_form 셈)
    # 같은 사실 판정 재료(D2-0578 ②): 생성 열쇠와 겹치는 fact_key 만 규칙 근거 글(norm-1)을 모음
    gen_keys = _gen_fact_keys(ctx) if ctx.of("rule_qa") else set()
    rule_evs: dict[str, set[str]] = defaultdict(set)
    pending_gen: list[tuple[Item, str, str]] = []
    enc = _Enc(ctx.tok)
    ctx._tails = {c["id"]: c["tail"] for d in ctx.docs.values() for c in d.chunks}  # type: ignore[attr-defined]

    def lens_cb(it: Item, lead: str) -> Any:
        def cb(ids: list[int]) -> None:
            it.lens[lead] = len(ids)

        return cb

    for x in [*ctx.of("rule_qa"), *ctx.of("qa")]:
        gen = x.role == "qa"
        ctx.sx.bm.start(x.key)
        led = {
            "in": 0,
            "attachable": 0,
            "dropped": dict.fromkeys(qa_drops(p), 0),
        }
        qgen = gen and is_qgen(x)
        if qgen:  # 판 16 §55.1 ① — qgen 산출의 재검사 판정자 = measure respgen.qverify.counts + 기록마다 qgv.verified
            qvc = (A.read_measures(x.dir) or {}).get("respgen.qverify.counts")
            if not isinstance(qvc, Mapping):
                f.append(
                    checks.Finding(
                        "inputs.refiltered",
                        "input_not_refiltered",
                        f"qgen 문답 입력 `{x.name}` 의 measures 에 respgen.qverify.counts 가 없음 — 검증(qverify)을 거치지 않은 산출(mix.md §55.1 ①)",
                    )
                )
                continue
        elif gen:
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
                tbl = (QG_FORMS if qgen else GEN_FORMS).get(form)
                if qgen:
                    v = (meta.get("qgen") or {}).get("verify") or {}
                    if v.get("outcome") not in QGV_OUTCOMES or v.get("rule_ref") != QV_RULE:
                        bad["qgv.verified"] += 1
                        continue
                if tbl is None:
                    bad[f"꼴 대응표에 없는 꼴 {form}"] += 1
                    continue
            else:
                if (why0 := _rule_problem(r)) is not None:
                    bad[why0] += 1
                    continue
                form = str(r["qa"]["form"])
                tbl = RULE_FORMS[form]
                if str((r.get("attach") or {}).get("doc_id")) != sd:
                    bad["cptqa.attach_lineage(attach.doc_id ≠ meta.source_doc_id)"] += 1
                    continue
            why = None
            d = ctx.docs.get(sd)
            if (h := S.unit_hit(r, v01)) is not None:
                why = (
                    "exclude_doc_v01"
                    if h[1].get("train_policy") == "exclude_doc"
                    else "registered_unit_v01"
                )
            elif d is None and ctx.xdup is not None and sd in ctx.xdup.dropped:
                why = RX.CROSS_DUP  # 판 14 xdup-1 로 뺀 지울 쪽 판결의 문답(§46.3)
            elif d is None and sd in ctx.excluded_docs:
                why = EXCLUDED_GROUP  # 반복 상한 0 인 그룹(§29 — D2-0575)으로 뺀 문서의 문답
            elif d is None and sd in ctx.sampled_out:
                why = "doc_not_sampled"  # 문서 표집(§27.10)으로 뺀 문서의 문답 — 붙을 자리가 없음
            elif d is None or d.kind != "domain":
                why = "no_doc"
            elif tbl["synth"] in removed:
                why = "form_removed"
            elif (
                (b := S.block_source(r, ctx.sx.block, ctx.sx.block_ids, ctx.sx.bm, x.key))
                is not None
            ):  # 차단 재료 = 규칙 bm-1(판 8 §26 — 문답 입력 qa·rule_qa 만, 정제 문서는 문서 거름)
                why = "blocklist"
                ctx.block_from[b] += 1
                ctx.sx.bm.dropped(S.record_source(r), b)
            elif ctx.sx.ndb is not None and ctx.sx.ndb.scan(r, S.record_source(r)) is not None:
                # 판 15 §54 — 다섯 평가 몫 근접 지문(ndb-1 — 문답 질문 meta.qa.question → instruction): 적중·대조 불가는 사유 blocklist(출처 near)
                why = "blocklist"
                ctx.block_from[S.NEAR_FROM] += 1
            chunk = None
            if why is None:
                if gen:
                    g = meta.get("gen") or {}
                    cid, csha = str(g.get("unit_id")), g.get("chunk_sha256")
                else:
                    att = r.get("attach") or {}
                    cid, csha = str(att.get("chunk_id")), att.get("chunk_sha256")
                c = chunk_by_id.get(cid)
                if c is None or c[0] != sd:
                    why = "no_chunk"
                elif c[1] != csha:
                    why = "chunk_sha"
                else:
                    chunk = cid
                    at = (r.get("attach") or {}).get("at")
                    if not gen and not (type(at) is int and c[2] < at <= c[3]):
                        bad[
                            "cptqa.attach_lineage(조각이 근거 끝자리를 담지 않음 — start < at ≤ end)"
                        ] += 1
                        continue
            if why is not None:
                led["dropped"][why] += 1
                continue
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
                exposure_key=f"{sd}#{meta.get('unit_key') or ''}"
                if gen
                else str(meta["exposure_key"]),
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
                # 같은 사실 열쇠의 답 = 렌더 글의 「답: 」 뒤(근거 줄 앞) — 옛 판과 같은 자름. 규칙 쪽 열쇠(fact_key)와 같은 문법 「<문서>|<norm-1(답)>」
                it.ans_key = _gen_ans_key(text)
                pending_gen.append((it, x.key, _gen_sentence(r)))
            else:
                fk = str(meta["fact_key"])
                if fk not in rule_keys or form < rule_keys[fk]:
                    rule_keys[fk] = form
                if fk in gen_keys:
                    rule_evs[fk].add(N.norm(str(r["qa"]["evidence"]["text"])))
                ctx.items.append(it)
                led["attachable"] += 1
        if gen and len(gens) > 1:
            bad["gen.single_model"] += 1
        for k, n in sorted(bad.items()):
            f.append(
                checks.Finding(
                    "inputs.gen_no_held_out"
                    if k == "gen.no_held_out"
                    else ("inputs.refiltered" if k == "qgv.verified" else "inputs.boundary_recheck"),
                    "input_not_refiltered" if k == "qgv.verified" else "input_invalid",
                    f"{x.key}({x.name}) {k}: {n} 건"
                    + (" — verify.outcome ∉ {pass, pass_split} 또는 rule_ref ≠ qv-1(타입 요구 qgv.verified)" if k == "qgv.verified" else ""),
                )
            )
        ctx.qa_ledger[x.key] = led
    enc.flush()
    del ctx._tails  # type: ignore[attr-defined]
    f += ctx.sx.bm.findings(
        {x.key: x.name for x in ctx.inputs}
    )  # inputs.block_material(판 8 §26.2 ③)
    dup_by_form: Counter[str] = Counter()
    kept_by_form: Counter[str] = Counter()
    # 같은 사실이 두 생산자에서 오면 생성 쪽을 버림(qagen 「덮음」 열쇠 — §19.4.1 ④, 규칙 쪽 = 레코드 meta.fact_key — §23 ⑤) — 열쇠가 같고 근거 문장까지
    # 같을 때만(D2-0578 ② — 열쇠 「문서|답」 만으로는 흔한 값 「24시간」·「5년」이 같은 문서의 다른 문장끼리 겹침). 열쇠만 같고 근거가 다른 것은 남기고 셈.
    for it, key, sent in pending_gen:
        fk = f"{it.doc}|{it.ans_key}"
        rf = rule_keys.get(fk)
        if rf is not None and same_fact(sent, rule_evs.get(fk, ())):
            ctx.qa_ledger[key]["dropped"]["dup_rule"] += 1
            dup_by_form[rf] += 1
            continue
        if rf is not None:
            kept_by_form[rf] += 1
        ctx.items.append(it)
        ctx.qa_ledger[key]["attachable"] += 1
    ctx.dup_rule_by_form = dict(sorted(dup_by_form.items()))  # type: ignore[attr-defined]
    ctx.dup_key_kept_by_form = dict(sorted(kept_by_form.items()))  # type: ignore[attr-defined]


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
    cb: bool = False  # 닫힌 책 문답 문서(판 11 §38.2 (나)) — 그 등장에 고른 문항 하나만, 원문 0
    cb_pos: int = 0  # 닫힌 책 문답 문서의 문항 자리 — 그 등장에 고른 문항 열(조각 순서 → 조각 안 고른 순서)의 몇째(0..)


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
    closed_book: dict[str, Any] = field(
        default_factory=lambda: {"enabled": False}
    )  # measure mix.closed_book
    qa_anneal: dict[str, Any] | None = (
        None  # 판 14 measure mix.qa_anneal(anneal_qa_share 를 준 실행만)
    )
    qa_groups: dict[str, Any] | None = (
        None  # 판 14 measure mix.qa_form_groups(qa_form_group_caps 를 준 실행만)
    )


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
    floor: int | None = None,
) -> dict[str, Any]:
    real = (num / den) if den else None
    if kind == "cap":
        ok = real is None or num <= max(nominal * den, floor or 0) + 1e-9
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
        **({"floor_items": floor} if floor is not None else {}),
    }


def _select(
    ctx: Ctx,
    units: list[Unit],
    pools: dict[str, list[Item]],
    banned: set[str],
    used: Counter[str] | None = None,
    skip_anneal: bool = False,
) -> Counter:
    """등장마다 조각별로 문항을 고른다 — 순서 sha256(seed:조각:등장:문항), 안 쓴 문항 먼저(distinct), 다 쓰면 반복 상한까지.
    양 = 그 구간 값 × 조각 토큰 ÷ 1000 을 넘지 않는 데까지(넘는 문항은 건너뜀). 반환 = 문항별 사용 수.
    판 14 aqa-1: skip_anneal 이면 담금질 등장은 건드리지 않고(먼저 _aqa_attach 가 붙임) used 를 이어 받아 주 구간만 고름."""
    p = ctx.params
    assert p is not None and p.instruction_mix_per_1k is not None
    if used is None:
        used = Counter()
    # 점검표 qa.by_source 재료(셈만 — 고르기를 바꾸지 않음): 문서 원천별 (조각×등장 수, 그 가운데 고르기 시작 때 붙일 수 있는 문항이
    # 하나도 없던 수 — 풀 없음·모두 반복 상한·모두 예산보다 김)
    short: dict[str, Counter] = defaultdict(Counter)
    ctx._qa_short = short  # type: ignore[attr-defined]
    for u in units:
        d = ctx.docs[u.doc]
        if skip_anneal and u.phase == "anneal":
            continue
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
            budget = rate * d.piece_lens[ci] / 1000.0
            short[d.source]["chunk_occurrences"] += 1
            lead0 = _lead(c["tail"])
            if not any(
                used[it.id] < p.instruction_mix_max_repeats and item_len(it, lead0) <= budget
                for it in pool
            ):
                short[d.source]["short"] += 1
            if not pool:
                continue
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


def _anneal_tally(
    ctx: Ctx, units: list[Unit], items: dict[str, Item], extra: int
) -> tuple[int, int]:
    """담금질 등장(도메인)의 (원문 + 경계 토큰 — 닫힌 책이면 문답 문서의 접두 + EOS 포함, 문답 토큰) — aqa-1 목표 셈의 재료.
    닫힌 책이면 문항마다 문답 문서 하나(앞 이음 「」 + 접두 + EOS)."""
    p = ctx.params
    assert p is not None
    base = qa = 0
    for u in units:
        d = ctx.docs[u.doc]
        if u.phase != "anneal" or d.kind != "domain":
            continue
        base += extra + d.tokens_text
        for ci, ids in enumerate(u.qa):
            lead = _lead(d.chunks[ci]["tail"]) if d.chunks else ""
            for q in ids:
                if p.closed_book_qa:
                    qa += item_len(items[q], "")
                    base += extra
                else:
                    qa += item_len(items[q], lead)
                    lead = ""
    return base, qa


def _aqa_attach(
    ctx: Ctx,
    units: list[Unit],
    pools: dict[str, list[Item]],
    items: dict[str, Item],
    extra: int,
    used: Counter[str],
    counts: dict[str, Counter] | None = None,
) -> Counter[str]:
    """aqa-1(판 14 §46.4) — 담금질 등장에 문답을 **먼저** 붙여 담금질 구간 문답 몫을 목표(anneal_qa_share)에 맞춤: 담금질 등장·조각을 계획 순서로
    한 바퀴에 하나씩 돌며(고르기 규칙 그대로 — 순서 sha256(seed:조각:등장:문항)·덜 쓴 문항 먼저·등장마다 다른 문항·반복 상한) 목표에 닿으면 멈춤.
    목표 셈 = 문답 토큰 ÷ 담금질 구간 토큰(원문 + 문답 + 경계; 되새김 몫 r 이 있으면 구간 토큰 ÷ (1 − r) 로 어림 — 실현은 계획 끝에서 정확히 잼).
    counts 를 주면(상한으로 뺀 뒤 다시 채움) 꼴 몫·묶음 상한 안의 문항만 더하고 counts 를 고침. 반환 = 갈래별 더한 쓰임 수."""
    p = ctx.params
    assert p is not None and p.anneal_qa_share is not None
    target = float(p.anneal_qa_share)
    caps, grp = _caps(p), _groups(p)
    keep = 1.0 - p.replay_ratio
    base, qa = _anneal_tally(ctx, units, items, extra)
    cb_extra = extra if p.closed_book_qa else 0
    slots = [
        (u, ci, c)
        for u in units
        if u.phase == "anneal" and ctx.docs[u.doc].kind == "domain"
        for ci, c in enumerate(ctx.docs[u.doc].chunks)
        if pools.get(c["id"])
    ]
    added: Counter[str] = Counter()

    def reached() -> bool:
        return qa >= target * (base + qa) / keep - 1e-9

    progress = True
    while progress and not reached():
        progress = False
        for u, ci, c in slots:
            if reached():
                break
            cur = u.qa[ci]
            have = set(cur)
            best: tuple[tuple[int, str], Item] | None = None
            for it in pools[c["id"]]:
                if it.id in have or used[it.id] >= p.instruction_mix_max_repeats:
                    continue
                if counts is not None:
                    cb = counts.get(it.source, Counter())
                    t = cb.get("_total", 0)
                    if any(
                        cb.get(k, 0) + 1 > _cap_allow(caps, k, t + 1) + 1e-9 for k in _cats(it, grp)
                    ):
                        continue
                key = (
                    used[it.id] if p.instruction_mix_distinct_per_occurrence else 0,
                    _h(f"{p.seed}:{c['id']}:{u.occ}:{it.id}"),
                )
                if best is None or key < best[0]:
                    best = (key, it)
            if best is None:
                continue
            it = best[1]
            lead = "" if (cur or p.closed_book_qa) else _lead(c["tail"])
            cur.append(it.id)
            used[it.id] += 1
            qa += item_len(it, lead)
            base += cb_extra
            added[it.source] += 1
            progress = True
            if counts is not None:
                cb = counts.setdefault(it.source, Counter())
                for k in _cats(it, grp):
                    cb[k] += 1
                cb["_total"] = cb.get("_total", 0) + 1
    return added


def _caps_violations(
    ctx: Ctx, units: list[Unit], items: dict[str, Item]
) -> tuple[dict[str, Counter], set[str]]:
    """원천 갈래별 꼴 몫을 붙인 쓰임(등장·조각·문항) 단위로 덜어 맞춤 — 넘는 꼴 가운데 가장 많이 넘은 꼴의 쓰임을 순서 끝(마지막 등장)부터 하나씩 뺌.
    뺄수록 분모도 줄므로 매번 다시 잼(단조 감소라 끝남). 넘음 = 건수 − max(상한 × 분모, 바닥 — _cap_allow, D2-0578 ③). 반환 = (갈래별 꼴 수,
    뺀 쓰임 수 — 갈래별). 뺀 자리는 _refill 이 상한 안에서만 다시 채움."""
    p = ctx.params
    assert p is not None and p.qa_type_caps is not None
    caps = _caps(p)
    grp = _groups(p)
    uses: dict[str, list[tuple[int, int, str]]] = defaultdict(
        list
    )  # 갈래 → [(등장 순번, 조각, 문항)] 순서대로
    for ui, u in enumerate(units):
        for ci, ids in enumerate(u.qa):
            for q in ids:
                uses[items[q].source].append((ui, ci, q))
    counts: dict[str, Counter] = {}
    removed: Counter[str] = Counter()
    by_cat: Counter[str] = (
        Counter()
    )  # 뺀 쓰임을 넘은 꼴 갈래(worst)별로 — measure mix.qa_form_groups.dropped_rows·share_unmet 메시지 재료
    ctx._cap_removed = by_cat  # type: ignore[attr-defined]
    aqa = getattr(p, "anneal_qa_share", None) is not None  # 시험이 짓는 가벼운 params 꼴도 받음

    def use_key(
        x: tuple[int, int, str],
    ) -> str:  # 고르기와 같은 열쇠 — 구간(순서 위치)과 무관하게 고루 덜어냄
        u = units[x[0]]
        return _h(f"{p.seed}:{ctx.docs[u.doc].chunks[x[1]]['id']}:{u.occ}:{x[2]}")

    def use_key_aqa(x: tuple[int, int, str]) -> tuple[bool, str]:
        # 판 14 aqa-1(§46.4 「담금질 먼저」): 담금질 쓰임을 앞에 두어 주 구간 쓰임부터 덜어냄(같은 구간 안은 고르기 열쇠 순)
        return units[x[0]].phase != "anneal", use_key(x)

    for br, us in uses.items():
        us.sort(key=use_key_aqa if aqa else use_key)
        c: Counter[str] = Counter()
        stacks: dict[str, list[int]] = defaultdict(list)
        for j, (_ui, _ci, q) in enumerate(us):
            for k in _cats(items[q], grp):
                c[k] += 1
                stacks[k].append(j)
        t = len(us)
        gone: set[int] = set()
        while t > 0:
            worst, excess = None, 0.0
            for k, n in c.items():
                ex = n - _cap_allow(caps, k, t)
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
            for k in _cats(items[q], grp):
                c[k] -= 1
            t -= 1
            removed[br] += 1
            by_cat[worst] += 1
        c["_total"] = t
        counts[br] = c
    return counts, removed


#: 꼴 몫 다시 채움의 바퀴 한도(§19.4.1 ⑧ — 「상한 안에서만 다시 채움(바퀴 한도는 구현 회차)」, D2-0528 남은 일)
REFILL_PASSES = 1


def _refill(
    ctx: Ctx,
    units: list[Unit],
    pools: dict[str, list[Item]],
    items: dict[str, Item],
    counts: dict[str, Counter],
    removed: Counter[str],
) -> Counter[str]:
    """꼴 몫 상한 안에서만 다시 채움(§19.4.1 ⑧ — 판 8 §29): 빼기(_caps_violations)를 마친 뒤 상한 때문에 뺀 것이 있는 갈래의 조각만, 등장 순서
    (계획 순서)대로 남은 예산에 고르기 순서(sha256(seed:조각:등장:문항), 덜 쓴 문항 먼저)로 문항을 더한다 — 더한 뒤에도 그 갈래의 꼴 몫이 모두
    상한 안일 때만(c[k] + 1 ≤ 상한 × (t + 1); 그 문항의 꼴만 보면 됨 — 다른 꼴은 분모만 커져 느슨해짐). 같은 등장·조각에 같은 문항 두 번 없음,
    문항 반복 ≤ 상한. 더할수록 분모가 커지는 단조이고 바퀴 한도가 있어 결정적으로 끝남. counts 를 그 자리에서 고침. 반환 = 갈래별 더한 쓰임 수."""
    p = ctx.params
    assert p is not None and p.instruction_mix_per_1k is not None and p.qa_type_caps is not None
    caps = _caps(p)
    grp = _groups(p)
    aqa = getattr(p, "anneal_qa_share", None) is not None
    need = {br for br, n in removed.items() if n > 0}
    added: Counter[str] = Counter()
    if not need:
        return added
    used = Counter(q for u in units for ids in u.qa for q in ids)
    for _pass in range(REFILL_PASSES):
        for u in units:
            d = ctx.docs[u.doc]
            if d.kind != "domain" or not d.chunks:
                continue
            if aqa and u.phase == "anneal":
                continue  # 판 14 aqa-1: 담금질 구간은 목표 몫으로 따로 다시 채움(_aqa_attach — 구간 값 per_1k.anneal 은 대체됨)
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
                pool = pools.get(c["id"])
                if not pool or not any(it.source in need for it in pool):
                    continue
                budget = rate * d.piece_lens[ci] / 1000.0
                cur = u.qa[ci]
                lead0 = _lead(c["tail"])
                acc = sum(item_len(items[q], lead0 if j == 0 else "") for j, q in enumerate(cur))
                have = set(cur)
                cand = sorted(pool, key=lambda it: _h(f"{p.seed}:{c['id']}:{u.occ}:{it.id}"))
                if p.instruction_mix_distinct_per_occurrence:
                    cand = sorted(cand, key=lambda it: used[it.id])
                for it in cand:
                    if it.id in have or used[it.id] >= p.instruction_mix_max_repeats:
                        continue
                    n = item_len(it, lead0 if not cur else "")
                    if acc + n > budget:
                        continue
                    cb = counts.setdefault(it.source, Counter())
                    t = cb.get("_total", 0)
                    if any(
                        cb.get(k, 0) + 1 > _cap_allow(caps, k, t + 1) + 1e-9 for k in _cats(it, grp)
                    ):
                        continue
                    cur.append(it.id)
                    have.add(it.id)
                    used[it.id] += 1
                    acc += n
                    for k in _cats(it, grp):
                        cb[k] += 1
                    cb["_total"] = t + 1
                    added[it.source] += 1
    return added


#: 꼴 묶음 상한 갈래 이름의 머리(판 14 §46.4 — `qa_type_caps` 셈과 같은 자리: 원천 갈래별 풀 안 건수)
GROUP_CAT = "group."


def _groups(p: Any) -> dict[str, frozenset[str]] | None:
    """꼴 묶음(판 14 qa_form_group_caps) → 꼴 집합. 주지 않은 실행은 None(_cats 가 지금 갈래 그대로)."""
    g = getattr(p, "qa_form_group_caps", None)
    return {k: frozenset(v.forms) for k, v in g.items()} if g else None


class _CapsView:
    """qa_type_caps + 꼴 묶음 상한(groups: 이름 → max_share) — 묶음을 준 실행만(아니면 qa_type_caps 그대로)."""

    def __init__(self, base: Any, groups: Mapping[str, Any]) -> None:
        self._base = base
        self.groups = {k: float(v.max_share) for k, v in groups.items()}

    def __getattr__(self, n: str) -> Any:
        return getattr(self._base, n)


def _caps(p: Any) -> Any:
    g = getattr(p, "qa_form_group_caps", None)
    return _CapsView(p.qa_type_caps, g) if g else p.qa_type_caps


def _cats(it: Item, groups: Mapping[str, frozenset[str]] | None = None) -> list[str]:
    out = [f"form.{it.form}"]
    if it.judged:
        out.append("judged_task_like")
    if it.two_hop:
        out.append("structural_2hop")
    if it.kind == "gen":
        out.append("model_generated")
    for g, forms in sorted(
        (groups or {}).items()
    ):  # 판 14 꼴 묶음 — 묶음 안 꼴이면 그 묶음 갈래에도 셈
        if it.form in forms:
            out.append(f"{GROUP_CAT}{g}")
    return out


def _cap_of(caps: Any, k: str) -> float:
    if k.startswith("form."):
        return float(caps.per_form_max)
    if k.startswith(GROUP_CAT):
        return float(caps.groups[k[len(GROUP_CAT) :]])
    return float(getattr(caps, f"{k}_max"))


#: 꼴 몫 상한의 정수 눈금 바닥(사람 결정 D2-0578 ③ — 작은 갈래에서 상한을 느슨하게, 판 8 §30): 꼴·판정 과제 꼴·구조 2-hop 갈래는 한 원천 갈래에서
#: 「상한 × 붙인 쓰임 수」가 1 보다 작아도 한 쓰임까지 허용(쓰임은 한 건씩이라 그보다 가까이 맞출 수 없음 — sft 「반 건」·감쇠 몫 「한 등장」과 같은 정수
#: 눈금 생각). 상한 × 쓰임 ≥ 1 이면(꼴 0.25 는 쓰임 4 이상, 0.15 는 7 이상) 바닥이 상한보다 작아 아무것도 바뀌지 않음 — 작은 갈래에서만 갈림.
#: 모델 생성 몫(model_generated)은 바닥 없음: 규칙 문답이 없는 갈래는 크기와 무관하게 몫이 100% 라 「한 건도 못 붙임 → share_unmet」(D2-0522 Q2-175 ①) 그대로.
CAP_FLOOR_ITEMS = 1
CAP_FLOOR_EXEMPT = frozenset({"model_generated"})


def _cap_floor(k: str) -> int:
    # 판 14 꼴 묶음 상한은 「오차 없음」(§46.4 — 넘으면 실패): 정수 눈금 바닥을 두지 않음
    return 0 if k in CAP_FLOOR_EXEMPT or k.startswith(GROUP_CAT) else CAP_FLOOR_ITEMS


def _realized_ratio(realized: float | None, nominal: float) -> float | None:
    """qa_per_1k 행의 realized_ratio = 실현 ÷ 명목(소수 여섯째 자리 반올림 — 계획·사후 검사가 같은 식). 명목 0·실현 null 이면 null."""
    if realized is None or not nominal:
        return None
    return round(realized / nominal, 6)


def _cap_allow(caps: Any, k: str, t: int) -> float:
    """꼴 갈래 k 가 붙인 쓰임 t 개인 원천 갈래에서 가질 수 있는 쓰임 수 = max(상한 × t, 바닥)."""
    return max(_cap_of(caps, k) * t, float(_cap_floor(k)))


def anneal_tolerance(share_abs: float, biggest: int, total: int) -> float:
    """감쇠 구간 토큰 몫의 허용 — **한 곳**(mix.md §21.2 ⑤): max(`share_abs`, 가장 큰 등장 한 개의 토큰 몫). 계획(mix.shares.anneal_tokens 의
    tolerance)·사후 검사(binidx.phases)·cpt 의 edges.anneal_phase(그 행의 tolerance 를 그대로 읽음 — cpt.md §15.4 〔PT6〕)가 같은 값."""
    return max(share_abs, (biggest / total) if total else 0.0)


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
    em = epochs_map(p)
    rel_on = getattr(p, "relevance", None) is not None
    # 판 14(§46.2): relevance 가 있으면 분모 = 판례 원천 문서의 등장 토큰 합(그룹이 등급으로 바뀜 — 문서마다 자기 등급의 등장 수)
    prec = [
        d
        for d in ctx.docs.values()
        if d.kind == "domain"
        and ((d.source == PRECEDENT_GROUP) if rel_on else (d.group == PRECEDENT_GROUP))
    ]
    if prec and p.precedent_low_relevance_max_share is not None:

        def ep_of(d: Doc) -> int:
            return em[d.group or ""] if rel_on else em.get(PRECEDENT_GROUP, 1)

        tot = sum((d.tokens_text + extra) * ep_of(d) for d in prec)
        low = sorted((d for d in prec if d.low), key=lambda d: _h(f"{p.seed}:{d.id}"))
        lt = sum((d.tokens_text + extra) * ep_of(d) for d in low)
        cap = p.precedent_low_relevance_max_share
        while low and lt > cap * tot + 1e-9:
            d = low.pop()
            lt -= (d.tokens_text + extra) * ep_of(d)
            tot -= (d.tokens_text + extra) * ep_of(d)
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
            for k in range(em[d.group or ""])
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
    refilled: Counter[str] = Counter()
    used_free: Counter[str] = Counter()
    aqa = getattr(p, "anneal_qa_share", None) is not None
    for it_n in range(7):
        if aqa:
            # 판 14 aqa-1(§46.4): 담금질 등장에 먼저(목표에서 멈춤) → 남은 풀로 주 구간을 지금 규칙대로 → 꼴 몫·묶음 상한(주 구간 쓰임부터 덞)
            # → 담금질을 상한 안에서 목표까지 다시 채움 → 주 구간 다시 채움(지금 규칙)
            for u in dom:
                u.qa = [[] for _ in ctx.docs[u.doc].piece_lens]
            used_free = Counter()
            _aqa_attach(ctx, dom, pools, items, extra, used_free)
            _select(ctx, dom, pools, set(), used=used_free, skip_anneal=True)
            counts, removed = _caps_violations(ctx, dom, items)
            used_now = Counter(q for u in dom for ids in u.qa for q in ids)
            refilled = _aqa_attach(ctx, dom, pools, items, extra, used_now, counts)
            refilled += _refill(ctx, dom, pools, items, counts, removed)
        else:
            used_free = _select(ctx, dom, pools, set())
            counts, removed = _caps_violations(ctx, dom, items)
            refilled = _refill(ctx, dom, pools, items, counts, removed)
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
    caps = _caps(p)
    grp = _groups(p)
    for br in sorted(pool_by_br):
        c = counts.get(br, Counter())
        t = c.get("_total", 0)
        for k in sorted({k for it in items.values() if it.source == br for k in _cats(it, grp)}):
            shares[f"qa_type.{br}.{k}"] = _rule(
                f"cpt.relevance_pilot.qa_form_group_caps.{k[len(GROUP_CAT) :]}.max_share"
                if k.startswith(GROUP_CAT)
                else f"cpt.qa_type_caps.{'per_form_max' if k.startswith('form.') else k + '_max'}",
                "cap",
                _cap_of(caps, k),
                c.get(k, 0),
                t,
                0.0,
                "items",
                floor=_cap_floor(
                    k
                ),  # 정수 눈금 바닥(D2-0578 ③ — 판 8 §30): ok = 건수 ≤ max(상한 × 분모, floor_items)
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
    # 판 11 §38.2(cb-1): 고르기·꼴 몫·구간 경계를 정한 **뒤** 등장마다 원문 문서(가)·문답 문서(나)로 나눔 — sel 은 나누기 전 등장(측정
    # mix.domain_epochs·mix.qa_attach 의 재료 — 고르기 결과 그대로), dom 은 쓰는 문서(토큰·구간 몫·되새김 명목은 실제로 쓰는 토큰으로)
    sel = dom
    if p.closed_book_qa:
        dom = split_closed_book(ctx, sel, items, extra)
    # ⑥ 되새김 — 명목 총량 = 도메인 ÷ (1 − 비율), 채널 몫 = 되새김 명목 × 채널 비율. 반복 없음(D2-0522 Q2-175 ⑦)
    dom_t = sum(u.tokens for u in dom)
    r = p.replay_ratio
    rep_nominal = dom_t * r / (1 - r) if r < 1 else 0.0
    tot_ratio = sum(p.channel_ratio.values()) or 1.0
    rep_units: list[Unit] = []
    replay_plan: dict[str, Any] = {}
    en = p.english_channel
    # 판 9 §31.6 ④: 되새김 0 이면 채널 칸을 두지 않음(mix.replay_plan = {} — 「빈 채널 손실」로 적지 않음, channel.* 몫 행도 없음)
    chans = sorted(p.channel_ratio) if r > 0 else []
    for ch in chans:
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
    shares["anneal_tokens"] = _rule(
        "cpt.anneal_share",
        "target",
        p.anneal_share,
        anneal_t,
        total,
        anneal_tolerance(tol.share_abs, max((u.tokens for u in units), default=0), total),
        "tokens",
    )
    shares["replay"] = _rule(
        "cpt.replay_ratio", "target", r, rep_t, total, tol.share_abs, "tokens", enforced=False
    )
    for ch in chans:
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
        # 실현 ÷ 명목(판 8 §30 — §29.4 ⑩): 상한 종류라 실현이 명목의 1/10 이어도 ok 가 참 — 모자람을 이 칸이 드러냄(명목 0·분모 0 이면 null)
        row = shares[f"qa_per_1k.{ph}"]
        row["realized_ratio"] = _realized_ratio(row["realized"], row["nominal"])
        if aqa and ph == "anneal":
            # 판 14 aqa-1: 이 run 에서 구간 값 per_1k.anneal 은 「대체됨」 — 상한 행이 아니라 보고 행(조용히 버리지 않음 — measure mix.qa_anneal 에도)
            row.update(kind="replaced", enforced=False, ok=True, replaced_by=RX.AQA_RULE)
    # 판 14 aqa-1 실현(§46.4): 담금질 구간(되새김 포함 — 실제로 쓰는 문서)의 문답 토큰 ÷ 구간 전체 토큰
    qa_anneal = None
    if aqa:
        qa_anneal = _qa_anneal_measure(ctx, units, items, anneal_t)
        if (
            qa_anneal["realized"] is None
            or qa_anneal["realized"] < float(p.anneal_qa_share) - tol.share_abs - 1e-12
        ):
            fail.append("qa_anneal")
    # 판 8(§27.1 — D2-0562): 예산 대조 없음 — cpt.budget_tokens 는 점검표 mix.adequacy.budget_reference 의 참고값 한 줄(규칙 행이 아님)
    for k, s in shares.items():
        if s["enforced"] and not s["ok"] and k not in fail:
            fail.append(k)
    # measures 재료 — 고르기 결과(나누기 전 등장 sel)로
    occ = Counter(u.doc for u in sel)
    epochs = {
        g: {
            "cap": em[g],
            "docs": sum(1 for d in ctx.docs.values() if d.group == g),
            "occurrences": sum(n for dd, n in occ.items() if ctx.docs[dd].group == g),
        }
        for g in sorted({d.group for d in ctx.docs.values() if d.group})
    }
    used = Counter(q for u in sel for ids in u.qa for q in ids)
    qa_attach: dict[str, Any] = {}
    for ph in PHASES:
        us = [u for u in sel if u.phase == ph]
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
        "refilled_within_caps": sum(refilled.values()),
        "by_source": {
            br: {
                "pool": pool_by_br[br],
                "pool_rule": sum(
                    1
                    for it in items.values()
                    if it.chunk is not None and it.source == br and it.kind == "rule"
                ),
                "attached": used_by_br.get(br, 0),
                "attached_without_caps": free_by_br.get(br, 0),
                "dropped_by_cap": removed.get(br, 0),
                "refilled_within_caps": refilled.get(br, 0),
            }
            for br in sorted(pool_by_br)
        },
    }
    # 같은 사실 열쇠로 지운 생성 문답 수 — 그 열쇠를 가진 규칙 꼴별(§23 ⑤ 〔GE201〕 — 열쇠를 좁힐지는 이 수를 보고 정함)
    qa_attach["dup_rule_by_form"] = dict(getattr(ctx, "dup_rule_by_form", {}) or {})
    # 열쇠는 같으나 근거 문장이 달라 남긴 생성 문항 수 — 그 열쇠를 가진 규칙 꼴별(D2-0578 ② — 판 8 §30: 좁히기 전이면 지워졌을 수)
    qa_attach["dup_key_kept_by_form"] = dict(getattr(ctx, "dup_key_kept_by_form", {}) or {})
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
    cb = (
        closed_book_measure(
            ctx, units, total, sum(u.tokens for u in dom) - sum(u.tokens for u in sel)
        )
        if p.closed_book_qa
        else {"enabled": False}
    )
    pl = Plan(units, shares, epochs, qa_attach, replay_plan, phases, low_dropped, fail, cb)
    pl.qa_anneal = qa_anneal
    if grp:  # 판 14 measure mix.qa_form_groups(§46.4) — 묶음을 준 실행만
        by_cat: Counter[str] = getattr(ctx, "_cap_removed", Counter())
        tot_uses = sum(c.get("_total", 0) for c in counts.values())
        pl.qa_groups = {
            g: {
                "forms": list(p.qa_form_group_caps[g].forms),  # type: ignore[index]
                "max_share": float(p.qa_form_group_caps[g].max_share),  # type: ignore[index]
                "realized_share": _ratio(
                    sum(c.get(f"{GROUP_CAT}{g}", 0) for c in counts.values()), tot_uses
                ),
                "dropped_rows": int(by_cat.get(f"{GROUP_CAT}{g}", 0)),
            }
            for g in sorted(grp)
        }
    return pl


def _qa_anneal_measure(
    ctx: Ctx, units: list[Unit], items: dict[str, Item], anneal_t: int
) -> dict[str, Any]:
    """measure mix.qa_anneal(aqa-1 — §46.4): 실제로 쓰는 문서(닫힌 책이면 나눈 뒤 · 되새김 포함)의 담금질 구간에서 셈.
    realized = 문답 토큰 ÷ 구간 전체 토큰 · shortfall_tokens = max(0, ⌈목표 × 구간 토큰 − 문답 토큰⌉)(지금 분모에서 모자란 문답 토큰) ·
    by_form = 담금질 구간 쓰임의 꼴별 건수 · per_1k_anneal_replaced = 이 run 이 쓰지 않은 구간 값(받은 값 그대로 — 「대체됨」)."""
    p = ctx.params
    assert p is not None and p.anneal_qa_share is not None and p.instruction_mix_per_1k is not None
    ann = [u for u in units if u.phase == "anneal" and ctx.docs[u.doc].kind == "domain"]
    qa_t = sum(u.qa_tokens for u in ann)
    target = float(p.anneal_qa_share)
    by_form = Counter(items[q].form for u in ann for ids in u.qa for q in ids)
    return {
        "rule": RX.AQA_RULE,
        "target": target,
        "realized": (qa_t / anneal_t) if anneal_t else None,
        "qa_tokens": qa_t,
        "phase_tokens": anneal_t,
        "shortfall_tokens": max(0, math.ceil(target * anneal_t - qa_t - 1e-9)),
        "per_1k_anneal_replaced": p.instruction_mix_per_1k.anneal,
        "by_form": dict(sorted(by_form.items())),
    }


CB_RULE = "cb-1"  # 닫힌 책 문답 blend 규칙(판 11 §38.2)
CB_ORDER_RULE = "sha256-doc-phase-after-1"  # 받는 쪽(cpt)이 고를 순서 규칙(§38.3) — blend.json.closed_book.order_rule


def split_closed_book(
    ctx: Ctx, units: list[Unit], items: dict[str, Item], extra: int
) -> list[Unit]:
    """cb-1(§38.2 ②③④ · 회차 MX-cb2 — D2-0678 Q-cb-2 (b)): 고른 뒤의 등장마다 (가) 원문 문서 = 접두 + 조각 원문 + EOS(문답 0) ·
    (나) 문답 문서 = 그 등장에 고른 문항마다 하나씩 — 접두 + 문항 렌더(앞 이음 「」) + EOS. 문항 자리 k 는 조각 순서 → 조각 안 고른 순서.
    (나) 는 (가) 와 같은 구간(경계는 나누기 전에 정함), 쓰는 열쇠 sha256(seed:문서:등장:cb:k). 고른 문항이 0 이면 (나) 없음.
    문항마다 문서가 따로라 문서 경계 마스킹(cpt §15.5)에서 문항끼리 서로 못 봄 — 앞 문항의 근거 줄이 뒤 문항 정답을 보여 주는 길이 없음."""
    p = ctx.params
    assert p is not None
    out: list[Unit] = []
    for u in units:
        d = ctx.docs[u.doc]
        a = Unit(u.doc, u.occ, u.order, u.phase, [[] for _ in u.qa])
        a.text_tokens, a.qa_tokens = d.tokens_text, 0
        a.tokens = extra + d.tokens_text
        out.append(a)
        k = 0
        for ci, ids in enumerate(u.qa):
            for q in ids:
                qa: list[list[str]] = [[] for _ in u.qa]
                qa[ci] = [q]
                b = Unit(
                    u.doc,
                    u.occ,
                    _h(f"{p.seed}:{u.doc}:{u.occ}:cb:{k}"),
                    u.phase,
                    qa,
                    cb=True,
                    cb_pos=k,
                )
                b.qa_tokens = item_len(items[q], "")
                b.text_tokens, b.tokens = 0, extra + b.qa_tokens
                out.append(b)
                k += 1
    out.sort(key=lambda u: u.order)
    return out


def closed_book_measure(
    ctx: Ctx, units: list[Unit], total: int, extra_tokens: int
) -> dict[str, Any]:
    """measure mix.closed_book(§38.4) — 계획 등장에서 셈(사후 검사 mix.closed_book_recount 가 산출 파일에서 다시 셈).
    docs = 도메인 원문 문서(등장) 수, qa_docs = 문답 문서 수(문항 하나에 하나 — MX-cb2), item_uses = 문답 문서에 쓴 문항 쓰임,
    qa_tokens = 문답 문서의 문답 토큰(앞 이음 포함·접두·EOS 뺌), extra_tokens = 켬 − 끔 토큰 차이(문답 문서마다 접두 + EOS ·
    조각 첫 문항의 앞 이음 차이), share_of_qa_tokens = qa_tokens ÷ 모든 문서의 문답 토큰(1.0 이어야), share_of_all_tokens = qa_tokens ÷ 전체 토큰,
    items_per_qa_doc_max = 문답 문서 하나에 든 문항 수의 최댓값(1 이어야), qa_doc_tokens = 문답 문서(접두·EOS 포함) 토큰 수 분포."""
    by: dict[str, Counter] = {}
    all_qa = 0
    lens: list[int] = []
    per: list[int] = []
    for u in units:
        d = ctx.docs[u.doc]
        if d.kind != "domain":
            continue
        g = by.setdefault(str(d.group), Counter())
        all_qa += u.qa_tokens
        if u.cb:
            g["qa_docs"] += 1
            g["item_uses"] += sum(len(ids) for ids in u.qa)
            g["qa_tokens"] += u.qa_tokens
            lens.append(u.tokens)
            per.append(sum(len(ids) for ids in u.qa))
        else:
            g["docs"] += 1
    return closed_book_shape(by, all_qa, total, extra_tokens, lens, per)


def _dist(vals: list[int]) -> dict[str, Any]:
    """정수 분포 {min, p10, p50, p90, max, mean} — 분위수는 가장 가까운 순위(정렬 뒤 ceil(q·n) 째, 정수 셈). 값이 없으면 칸마다 null."""
    if not vals:
        return {k: None for k in ("min", "p10", "p50", "p90", "max", "mean")}
    v = sorted(vals)
    n = len(v)

    def q(pct: int) -> int:  # 정수 셈 — ceil(pct·n/100) 째(1부터)
        return v[max(0, (pct * n + 99) // 100 - 1)]

    return {
        "min": v[0],
        "p10": q(10),
        "p50": q(50),
        "p90": q(90),
        "max": v[-1],
        "mean": round(sum(v) / n, 2),
    }


def closed_book_shape(
    by: Mapping[str, Counter],
    all_qa: int,
    total: int,
    extra_tokens: int | None,
    qa_doc_lens: list[int],
    items_per_doc: list[int],
) -> dict[str, Any]:
    keys = ("docs", "qa_docs", "item_uses", "qa_tokens")
    qa_t = sum(c["qa_tokens"] for c in by.values())
    return {
        "rule": CB_RULE,
        "enabled": True,
        **{k: sum(c[k] for c in by.values()) for k in keys},
        "extra_tokens": extra_tokens,
        "share_of_qa_tokens": _ratio(qa_t, all_qa),
        "share_of_all_tokens": _ratio(qa_t, total),
        "items_per_qa_doc_max": max(items_per_doc) if items_per_doc else None,
        "qa_doc_tokens": _dist(qa_doc_lens),
        "by_group": {g: {k: int(c[k]) for k in keys} for g, c in sorted(by.items())},
    }


# ───────────────────────────── precheck ─────────────────────────────


def precheck(
    raw: Mapping[str, Any], out: Path, *, key_of: Any = None, command: str = BLEND
) -> tuple[list[checks.Finding], Ctx]:
    """blend·blend-relevance 의 시작 전 전수 조사 — 설정 읽기·값·입력 경계·판 6·원천 배정·조각 덮음·문답 잇기·계획(몫·예산)·출력 자리. 계획은 run 이 그대로 씀."""
    f: list[checks.Finding] = []
    out = Path(out)
    if command not in BLEND_COMMANDS:
        raise ValueError(f"blendmix 명령이 아님: {command!r}")
    ctx = load_inputs(raw, out, f)
    ctx.command = command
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
        command,
        CR.CONFIG_READS,
    )
    f += [checks.Finding(x.item, x.error, x.message) for x in cf]
    f += _value_findings(p, command)
    grp, chan, members, fa = _assign(p)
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
        + len(p.rule_qa)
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
    # 판 8 §26.3 — 학습 입력 = 문답 입력(qa·rule_qa — §23, 재감사 S23·S24 ②)
    f += S.ext_findings(ctx.sx, [*ctx.of("qa"), *ctx.of("rule_qa")])
    # 판 16 §55.1 — qa 에 qgen 문답이 있으면 지문 차단 필수(blend 도) · 용도·목록 판
    qgen_findings(ctx, out, f)
    # 판 15 §54 — 다섯 평가 몫 지문 목록(제어 입력 — blend-relevance 에서 near_block 참일 때만 · 판 16: qgen 문답을 받은 blend 도)
    if ctx.qgen and (not NF.on(p) or p.leak_list is None):
        pass  # qgen_findings 가 params.near_block_inputs 로 이미 거부
    elif command == BLEND and not ctx.qgen and (NF.on(p) or p.leak_list is not None):
        f.append(
            checks.Finding(
                "params.schema",
                "param_invalid",
                "near_block·leak_list 는 지금 blend-relevance 명령 전용입니다(본 혼합이 blend 로 돌면 그 판에서 blend 에도 — mix.md §54.1 표)",
            )
        )
    else:
        f += NF.param_findings(p, command)
        if NF.on(p) and p.leak_list is not None:
            ctx.sx.ndb_list = NF.load(out, p.leak_list, f)
            ctx.sx.ndb = NF.tally(ctx.sx.ndb_list, "qa")
    tctx = checks.Ctx(
        inputs=[
            checks.Input(x.role, x.index, x.ref, x.dir, x.manifest) for x in ctx.of("tokenizer")
        ]
    )
    checks._tokenizer_findings(tctx, f)
    ctx.tokenizer_line = tctx.tokenizer_line
    for msg in A.revoked_problems(out, [x.manifest["content_id"] for x in ctx.inputs]):
        f.append(checks.Finding("upstream.revoked", "upstream_revoked", msg))
    for x in [*ctx.of("corpus"), *ctx.of("qa"), *ctx.of("rule_qa")]:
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
    for x in [*ctx.of("corpus"), *ctx.of("qa"), *ctx.of("rule_qa")]:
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
    # inputs.rule_qa_chunks_same(§23 ②): 규칙 문답 산출의 parent 조각(역할 chunks) content_id ∈ 이 실행의 chunks 입력
    chunk_cids = {x.manifest["content_id"] for x in ctx.of("chunks")}
    for x in ctx.of("rule_qa"):
        pc = [
            pp.get("content_id")
            for pp in x.manifest.get("parents") or []
            if pp.get("role") == "chunks"
        ]
        if not pc or not set(pc) <= chunk_cids:
            f.append(
                checks.Finding(
                    "inputs.rule_qa_chunks_same",
                    "input_invalid",
                    f"{x.key}({x.name}): 규칙 문답이 쓴 조각 산출 {[str(c)[:26] for c in pc]} 가 이 실행의 chunks 입력에 없음 — 같은 판의 조각을 chunks 에 넣습니다",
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
    spans = read_rule_spans(ctx)
    bad = read_docs(ctx, grp, chan, f, per_doc, members, spans)
    del spans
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
    for k in ctx.plan.failing:
        if k == "qa_anneal" and ctx.plan.qa_anneal is not None:
            x = _aqa_unmet(ctx)
            f.append(checks.Finding(x.item, x.error, QG_SHORT + x.message) if ctx.qgen else x)
            continue
        s = ctx.plan.shares.get(k)
        if s is None:
            continue
        if k.endswith(".attachable"):
            br = k.split(".")[1]
            f.append(
                checks.Finding(
                    "inputs.shares_feasible",
                    "share_unmet",
                    (QG_CAP_STOP if ctx.qgen else "")
                    + f"원천 갈래 `{br}`: 꼴 몫 상한(cpt.qa_type_caps) 안에서는 문답을 하나도 붙일 수 없습니다(상한 없이는 {s['denominator']} 건). "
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


def _aqa_unmet(ctx: Ctx) -> checks.Finding:
    """aqa-1 share_unmet(§46.4) — 실현 몫·모자란 토큰·꼴별 남은 풀(담금질 조각의 풀 가운데 아직 반복 상한까지 쓰이지 않은 문항 수)·걸린 상한(상한으로
    덜어낸 쓰임 수 — 넘은 꼴 갈래별). 처분은 사람·조율자(도구가 고르지 않음)."""
    p, pl = ctx.params, ctx.plan
    assert p is not None and pl is not None and pl.qa_anneal is not None
    m = pl.qa_anneal
    used = Counter(q for u in pl.units for ids in u.qa for q in ids)
    ann_chunks = {
        c["id"]
        for u in pl.units
        if u.phase == "anneal" and ctx.docs[u.doc].kind == "domain"
        for c in ctx.docs[u.doc].chunks
    }
    left = Counter(
        it.form
        for it in ctx.items
        if it.chunk in ann_chunks
        and it.doc in ctx.docs
        and used.get(it.id, 0) < p.instruction_mix_max_repeats
    )
    hit = {k: n for k, n in sorted(getattr(ctx, "_cap_removed", Counter()).items()) if n}
    real = m["realized"]
    return checks.Finding(
        "inputs.shares_feasible",
        "share_unmet",
        f"담금질 구간 문답 몫(aqa-1 · cpt.relevance_pilot.anneal_qa_share {m['target']})을 채우지 못함 — 실현 "
        f"{'null' if real is None else f'{real:.4f}'}(문답 {m['qa_tokens']} / 구간 {m['phase_tokens']} 토큰, 허용 −{p.share_tolerance.share_abs if p.share_tolerance else 0}), "  # noqa: E501
        f"모자란 문답 토큰 {m['shortfall_tokens']} · 꼴별 남은 풀 {dict(sorted(left.items()))} · 걸린 상한(덜어낸 쓰임) {hit}. "
        "처분(사람·조율자 — 도구가 고르지 않음): 표집 몫을 올림(총 토큰이 늚) · 목표를 낮춤(사람 결정 D2-0948 [3]) · 반복 상한을 바꿈(사람 값 D2-0523)",
    )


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
    for role in ("chunks", "qa", "rule_qa"):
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


def body_and_key(
    p: BlendParams, tokenizer_line: str | None, command: str = BLEND, qgen: bool = False
) -> tuple[dict[str, Any], str]:
    from .cli import ROOT, SRC_DIR, engine_versions  # noqa: PLC0415 — 순환 방지

    params = {k: v for k, v in p.model_dump(mode="json").items() if k not in BLEND_CACHE_IGNORE}
    if command == BLEND_REL:
        # 판 14 §46.10 ①: blend-relevance 는 epochs_max·epochs_group 을 받지 않음 — 본문·열쇠에 기본값도 싣지 않음(cpt.epochs_* 를 고쳐도 시범 산출이 낡지 않게)
        params.pop("epochs_max", None)
        params.pop("epochs_group", None)
    if not sampling_on(p):
        params.pop("doc_sample_share")
        params.pop("doc_sample_seed")
    if (
        not p.closed_book_qa
    ):  # 판 11 §38.6: 기본값(끔)이면 본문에서 빠짐 — 옛 blend 산출의 정체 불변
        params.pop("closed_book_qa")
    for k in (
        BLEND_V14_PARAMS
    ):  # 판 14 §46.5: 주지 않은(None) 새 파라미터는 본문에서 빠짐 — 판 11 열쇠 그대로
        if params.get(k) is None:
            params.pop(k, None)
    NF.pop_off(
        params
    )  # 판 15 §54: 근접 지문 차단을 끈 실행은 두 칸을 본문에 적지 않음 — 판 14 본문과 바이트 같음
    cv = contract_of(p, qgen)
    body = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "role": ROLE,
        "command": command,
        "contract_version": cv,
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
        contract_version=cv,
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
    block_residual: int = 0  # 붙인 문항을 쓰기 때 다시 읽어 차단목록과 다시 대조한 남은 적중 수(mix.blocklist_residual — 0 이어야 함)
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
            # 닫힌 책 문답 문서(§38.2 (나))는 앞 이음이 모두 「」 — 잇던 원문 꼬리가 없음
            lead = _lead(d.chunks[ci]["tail"]) if d.chunks and not u.cb else ""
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
        for x in [*ctx.of("rule_qa"), *ctx.of("qa")]:
            wp = want.get(x.key)
            if not wp:
                continue
            for pos, r in enumerate(iter_shards(x.dir / "records")):
                it = wp.get(pos)
                if it is None:
                    continue
                if S.block_source(r, ctx.sx.block, ctx.sx.block_ids) is not None:
                    toks.block_residual += 1  # binidx.exclusions_applied 재료(types.toml — 생산자 measure blocklist_residual)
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
    """한 등장의 토큰열 = 접두 + (조각 → 그 조각에 붙인 문답)… + EOS — 문서 머리 BOS·끝 EOS 는 등장마다 한 번(판 5).
    닫힌 책 문답 문서(판 11 §38.2 (나))는 접두 + 고른 문항(앞 이음 「」)… + EOS — 원문 토큰 0."""
    d = ctx.docs[u.doc]
    seq = array("i", prefix)
    if u.cb:
        for ids in u.qa:
            for q in ids:
                o, m = toks.item_off[(q, "")]
                seq.frombytes(toks.get(o, m))
        seq.append(eos)
        return seq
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
    if u.cb:  # 닫힌 책 문답 문서 — 문항만(앞 이음 「」)
        return [qa_piece_text(toks.item_text[q], "") for ids in u.qa for q in ids]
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


# ───────────────────────────── 적정성 점검표(판 8 §27.5) ─────────────────────────────


def long_doc_bins(tokens: Any) -> dict[str, dict[str, int]]:
    """mix.long_doc_tokens 의 한 갈래 — 등장 토큰(접두·EOS·문답 포함)을 계약 상수 구간에(문턱 없음 — 보고만, §21.4 ④)."""
    out = {name: {"docs": 0, "tokens": 0} for name, _hi in LONG_DOC_BINS}
    for t in tokens:
        name = next(n for n, hi in LONG_DOC_BINS if hi is None or t <= hi)
        out[name]["docs"] += 1
        out[name]["tokens"] += t
    return out


def _ratio(a: float, b: float) -> float | None:
    return (a / b) if b else None


def adequacy(ctx: Ctx, pl: Plan) -> dict[str, Any]:
    """mix.adequacy — 필요 토큰(규칙의 결과 그대로)과 적정성 점검표(문턱 없음 — 사람이 산출 승인 때 봄, D2-0562). 계획 등장에서 셈;
    사후 검사 mix.adequacy_recount 가 산출 파일(docs.jsonl·qa_items)에서 따로 다시 셈."""
    p = ctx.params
    assert p is not None
    dom = [u for u in pl.units if ctx.docs[u.doc].kind == "domain"]
    rep = [u for u in pl.units if ctx.docs[u.doc].kind == "replay"]
    dom_text = sum(u.tokens - u.qa_tokens for u in dom)
    dom_qa = sum(u.qa_tokens for u in dom)
    rep_t = sum(u.tokens for u in rep)
    total = dom_text + dom_qa + rep_t
    ph_tok = {ph: sum(u.tokens for u in pl.units if u.phase == ph) for ph in PHASES}
    # 원천 몫 — 도메인: (그룹, 원천, 원소) 줄마다 고유(첫 등장의 원문 토큰 — 접두·EOS 포함, 문답 뺌)·통과(등장 전부)
    acc: dict[tuple[Any, ...], dict[str, Any]] = {}
    for u in [*dom, *rep]:
        d = ctx.docs[u.doc]
        k = (d.group, d.source, d.member) if d.kind == "domain" else (None, d.source, None)
        r = acc.setdefault(k, {"unique": 0, "pass": 0})
        t = u.tokens - u.qa_tokens
        r["pass"] += t
        if u.occ == 0:
            r["unique"] += t
    uniq_dom = sum(v["unique"] for k, v in acc.items() if k[0] is not None)
    sources = []
    for (g, src, mem), v in sorted(acc.items(), key=lambda kv: (kv[0][0] is None, str(kv[0]))):
        sources.append(
            {
                "group": g,
                "source": src,
                "member": mem,
                "unique_tokens": v["unique"],
                "epochs": epochs_map(p)[g] if g is not None else 1,
                "pass_tokens": v["pass"],
                "share_of_domain": _ratio(v["pass"], dom_text) if g is not None else None,
                "share_of_total": _ratio(v["pass"], total),
                "natural_share": _ratio(v["unique"], uniq_dom) if g is not None else None,
            }
        )
    dsrc = [r for r in sources if r["group"] is not None]
    by_g: Counter[str] = Counter()
    by_s: Counter[str] = Counter()
    for r in dsrc:
        by_g[r["group"]] += r["pass_tokens"]
        by_s[r["source"]] += r["pass_tokens"]
    top_g = max(sorted(by_g), key=lambda k: by_g[k], default=None)
    top_s = max(sorted(by_s), key=lambda k: by_s[k], default=None)
    mult = [
        (
            f"{r['group']}/{r['source']}"
            + (f"[{r['member']}]" if r["member"] != r["source"] else ""),
            r["share_of_domain"] / r["natural_share"],
        )
        for r in dsrc
        if r["natural_share"]
    ]
    top_m = max((v for _n, v in mult), default=None)
    mx = (
        (sorted(n for n, v in mult if abs(v - top_m) <= 1e-12 * max(1.0, top_m)), top_m)
        if top_m is not None
        else None
    )  # 같은 값(반복 수가 같은 그룹 — 고유 몫에 반복을 곱하면 배수가 같음)은 모두 이름에
    # 반복 — 원문 등장만(닫힌 책 문답 문서는 원문 등장이 아님)
    occ = Counter(u.doc for u in dom if not u.cb)
    groups = {}
    for g in sorted({ctx.docs[d].group for d in occ}):
        ns = [n for d, n in occ.items() if ctx.docs[d].group == g]
        groups[g] = {
            "cap": epochs_map(p)[g],
            "docs": len(ns),
            "occurrences_max": max(ns, default=0),
            "docs_at_cap": sum(1 for n in ns if n == epochs_map(p)[g]),
        }
    used = Counter(q for u in dom for ids in u.qa for q in ids)
    # 문답 — 구간별 명목·실현(붙는 글 1,000 토큰당), 생성 몫(건수), 재료가 모자란 원천(문서 원천별: 실현 < 명목이고 그 원천 조각의 풀이 반복 상한까지 다 쓰임)
    per_1k = {
        ph: {
            "nominal": pl.shares[f"qa_per_1k.{ph}"]["nominal"] * 1000.0,
            "realized": (pl.shares[f"qa_per_1k.{ph}"]["realized"] or 0.0) * 1000.0
            if pl.shares[f"qa_per_1k.{ph}"]["realized"] is not None
            else None,
        }
        for ph in PHASES
    }
    items = _items_by_id(ctx)
    gen_uses = sum(n for q, n in used.items() if items[q].kind == "gen")
    pool_of: dict[str, list[str]] = defaultdict(list)
    unreach: set[str] = (
        set()
    )  # 그 조각의 한 등장 예산(가장 큰 구간 값 × 조각 토큰 ÷ 1000)보다 길어 붙을 수 없는 문항
    rmax = max(per_1k[ph]["nominal"] for ph in PHASES)
    for it in items.values():
        if it.chunk is not None and it.doc in ctx.docs:
            d = ctx.docs[it.doc]
            pool_of[d.source].append(it.id)
            ci = next((i for i, c in enumerate(d.chunks) if c["id"] == it.chunk), None)
            if ci is None or min(it.lens.values(), default=0) > rmax * d.piece_lens[ci] / 1000.0:
                unreach.add(it.id)
    qa_src: dict[str, dict[str, Any]] = {}
    for u in dom:
        d = ctx.docs[u.doc]
        if not d.chunks:
            continue
        r = qa_src.setdefault(d.source, {"text": 0.0, "qa": 0, "nom": 0.0})
        r["text"] += u.text_tokens
        r["qa"] += u.qa_tokens
        r["nom"] += per_1k[u.phase]["nominal"] * u.text_tokens
    by_source = {}
    qshort: dict[str, Counter] = getattr(ctx, "_qa_short", {})
    for src, r in sorted(qa_src.items()):
        pool = pool_of.get(src, [])
        sh_ = qshort.get(src, Counter())
        by_source[src] = {
            "chunk_occurrences": int(sh_.get("chunk_occurrences", 0)),
            "short_chunk_occurrences": int(sh_.get("short", 0)),
            "text_tokens": int(r["text"]),
            "qa_tokens": r["qa"],
            "nominal": _ratio(r["nom"], r["text"]),
            "realized": _ratio(r["qa"] * 1000.0, r["text"]),
            "pool_items": len(pool),
            "pool_unreachable": sum(1 for q in pool if q in unreach),
            # 재료 부족 = 아직 붙일 수 있는 문항이 남지 않음(반복 상한까지 쓰였거나 조각 예산보다 길어 닿지 못함). 꼴 몫 상한으로 빠진 문항은
            # 닿을 수 있는 문항이라 「부족」이 아님(상한 탓 — mix.qa_attach.total.dropped_by_cap)
            "pool_exhausted": all(
                q in unreach or used.get(q, 0) >= p.instruction_mix_max_repeats for q in pool
            ),
        }
    below = [
        s_
        for s_, r in by_source.items()
        if r["realized"] is not None
        and r["nominal"] is not None
        and r["realized"] < r["nominal"]
        and r["short_chunk_occurrences"] > 0
    ]
    ch = {
        c: {**{k: v[k] for k in ("planned", "realized", "lost")}, "empty": v["eligible"] == 0}
        for c, v in sorted(pl.replay_plan.items())
    }  # empty = 재료가 0 인 채널 — 총량에서 뺌(replay.empty_channel = shrink_total), planned·lost 는 계획 값 그대로
    tr = sum(p.channel_ratio.values()) or 1.0
    e = sum(p.channel_ratio[c] for c, v in pl.replay_plan.items() if v["eligible"] == 0) / tr
    r_ = p.replay_ratio
    eff = r_ * (1 - e) / (1 - r_ * e) if r_ * e < 1 else None  # 빈 채널을 뺀 뒤의 명목 되새김 몫
    out: dict[str, Any] = {
        "required_tokens": {
            "total": total,
            "domain_text": dom_text,
            "domain_qa": dom_qa,
            "replay": rep_t,
            "by_phase": ph_tok,
        },
        "budget_reference": {"value": p.budget_tokens, "ratio": _ratio(total, p.budget_tokens)}
        if p.budget_tokens is not None
        else None,
        "sources": sources,
        "concentration": {
            "top_group": {"name": top_g, "share_of_domain": _ratio(by_g[top_g], dom_text)}
            if top_g is not None
            else None,
            "top_source": {"name": top_s, "share_of_domain": _ratio(by_s[top_s], dom_text)}
            if top_s is not None
            else None,
            "multiplier_max": {"names": mx[0], "value": mx[1]} if mx is not None else None,
        },
        "repeats": {
            "groups": groups,
            "qa_item_repeat_max": max(used.values(), default=0),
            "qa_item_repeat_cap": p.instruction_mix_max_repeats,
            "replay_repeat": 0,
        },
        "forgetting_risk": {
            "replay_nominal": p.replay_ratio,
            "replay_nominal_after_empty": eff,
            "replay_realized": _ratio(rep_t, total),
            "by_phase": {
                ph: _ratio(sum(u.tokens for u in rep if u.phase == ph), ph_tok[ph]) for ph in PHASES
            },
            "channels": ch,
            "domain_share": _ratio(dom_text + dom_qa, total),
        },
        "qa": {
            "per_1k": per_1k,
            "generated_share": _ratio(gen_uses, sum(used.values())),
            "by_source": by_source,
            "sources_below_nominal": below,
            # 닫힌 책 문답 몫(판 11 §38.4 — 문턱 없음): 문답 문서의 문답 토큰 ÷ 모든 문답 토큰. 규칙을 끈 실행은 null(재지 않음 — 0 이 아님)
            "closed_book_share": pl.closed_book.get("share_of_qa_tokens")
            if pl.closed_book.get("enabled")
            else None,
        },
        "long_doc_tokens": long_docs(ctx, pl),
        "device_time": None,
        "tokenizer_line": ctx.tokenizer_line,
    }
    if sampling_on(p):
        out["doc_sample"] = {"share": p.doc_sample_share, "seed": p.doc_sample_seed}
    return out


def long_docs(ctx: Ctx, pl: Plan) -> dict[str, Any]:
    """mix.long_doc_tokens — {domain|replay: {le_2k|2k_8k|8k_32k|gt_32k: {docs, tokens}}}(등장 단위)."""
    return {
        k: long_doc_bins(u.tokens for u in pl.units if ctx.docs[u.doc].kind == k)
        for k in ("domain", "replay")
    }


def blend_meaning(names: frozenset[str] | set[str] | None = None) -> dict[str, Any]:
    keep = checks.BLEND_MEASURES if names is None else names
    return {
        **MEASURES_MEANING,
        "names": {n: m for n, m in MEASURES_MEANING["names"].items() if n in keep},
    }


def v14_measures(ctx: Ctx, pl: Plan) -> dict[str, Any]:
    """판 14 measure 넷(§46) — 그 파라미터를 준 run 만(안 준 run 에는 이름 자체가 없음 — 판 11 measures 바이트 그대로)."""
    out: dict[str, Any] = {}
    if ctx.grader is not None:
        rows = [
            (str(d.group), d.source, u.text_tokens, u.occ, d.rel_default)
            for u in pl.units
            if not u.cb
            for d in (ctx.docs[u.doc],)
            if d.kind == "domain"
        ]
        out["mix.relevance"] = RX.relevance_measure(ctx.grader, rows)
    if ctx.xdup is not None:
        out["mix.cross_dup"] = ctx.xdup.measure()
    if pl.qa_anneal is not None:
        out["mix.qa_anneal"] = pl.qa_anneal
    if pl.qa_groups is not None:
        out["mix.qa_form_groups"] = pl.qa_groups
    return out


def run_blend(
    bundle: Mapping[str, Any], out: Path, t0: float, command: str = BLEND
) -> dict[str, Any]:
    raw = dict(bundle.get("params") or {})
    name = (bundle.get("outputs") or {}).get(ROLE)
    if not isinstance(name, str) or not name:
        raise Fail(
            "param_invalid",
            "params 꾸러미에 outputs.binidx(산출물 이름)이 없다 — spine 이 넘기는 꼴(공통 §A1)",
        )

    def key_of(c: Any) -> tuple[str, dict[str, Any]]:
        b, k = body_and_key(c.params, c.tokenizer_line, command, c.qgen)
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
    prefix, eos = ctx._prefix, ctx._eos  # type: ignore[attr-defined]
    part = P.Partial(out, ctx.key, STAGE if command == BLEND else command)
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
                    + ("\x1fcb" if u.cb else "")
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
                cbf: dict[str, Any] = (
                    {"closed_book": u.cb} if p.closed_book_qa else {}
                )  # 판 11 §38.4 — 규칙을 켠 실행만(끔이면 판 9 줄 바이트)
                if u.cb:  # 문답 문서의 문항 자리(MX-cb2 — 등장마다 0..; 사후 재셈이 붙였을 때의 앞 이음 자리를 되살림)
                    cbf["closed_book_pos"] = u.cb_pos
                if (
                    p.relevance is not None
                ):  # 판 14 §46.2 — 준 run 만(등급 이름 · 되새김 문서는 null)
                    cbf["relevance_class"] = d.group if d.kind == "domain" else None
                lines.append(
                    dumps(
                        {
                            **cbf,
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
    # 사후 검사 mix.closed_book_recount ③(정확 구성 대조 — MX-cb2)의 실행 중 재료: 문답 문서에 쓴 문항마다 쓰기 때 따로 토큰화한 렌더(앞 이음 「」)의
    # 토큰 수·바이트 지문. bin 의 문답 문서 본문이 이것과 바이트 같아야 함(원문이 섞이면 반드시 다름, 근거 줄 인용은 문항 글이라 같음)
    ctx._cb_items = {  # type: ignore[attr-defined]
        q: (m, _digest(toks.get(o, m)))
        for q in {q for u in pl.units if u.cb for ids in u.qa for q in ids}
        for o, m in [toks.item_off[(q, "")]]
    }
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
        "render": RENDER_V2 if any(items[q].kind == "rule" for q in used) else RENDER,
        "doc_unit": DOC_UNIT,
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
    if sampling_on(p):  # 표집이 꺼진 실행은 칸 자체가 없음(§16.2 와 같은 규칙)
        blend["doc_sample"] = {"share": p.doc_sample_share, "seed": p.doc_sample_seed}
    if p.closed_book_qa:  # 판 11 §38.4 — 받는 쪽 cpt 가 이 칸으로 순서 규칙을 고름(끈 실행은 칸 없음 — 판 9 blend.json 바이트)
        blend["closed_book"] = {"rule": CB_RULE, "order_rule": CB_ORDER_RULE}
    if (
        ctx.grader is not None
    ):  # 판 14 §46.2 — relevance 를 준 run 만(안 준 run 의 blend.json 바이트 그대로)
        blend["relevance"] = {
            "rule": RX.REL_RULE,
            "classes": {
                k: {
                    "tier": v["tier"],
                    "epochs": int(v["epochs"]),
                    "sample_share": v.get("sample_share"),
                }
                for k, v in sorted(ctx.grader.classes.items())
            },
        }
    (w.path / "blend.json").write_text(
        json.dumps(blend, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    M.write_resolved_config(w.path, body=ctx.body)
    v01_add = S.added_units(ctx.sx.v0_units, ctx.sx.v01_units) if ctx.sx else []
    doc_drop = {k: sum(v["dropped"][k] for v in ctx.doc_ledger.values()) for k in doc_drops(p)}
    qa_drop = {k: sum(v["dropped"][k] for v in ctx.qa_ledger.values()) for k in qa_drops(p)}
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
        # binidx.exclusions_applied(types.toml — 소비자 cpt 가 읽음, D2-0576 ①): 붙인 문답 문항을 차단목록(파생·id 층 + 덧붙는 차단목록)과
        # 다시 대조한 남은 적중 수(0 이어야 함)와 뺀 수(= mix.blend_ledger.qa.dropped.blocklist)
        "mix.blocklist_residual": toks.block_residual,
        "mix.blocklist_dropped": sum(
            v["dropped"].get("blocklist", 0) for v in ctx.qa_ledger.values()
        ),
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
                "by_input": ctx.qa_ledger,
            },
            "units": {
                "domain_occurrences": sum(1 for u in pl.units if ctx.docs[u.doc].kind == "domain"),
                "replay_docs": sum(1 for u in pl.units if ctx.docs[u.doc].kind == "replay"),
            },
            **(
                {"doc_sample": {"share": p.doc_sample_share, "seed": p.doc_sample_seed}}
                if sampling_on(p)
                else {}
            ),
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
            # 단위 열쇠 없는 열쇠(「<문서>#」 — 매뉴얼·교재·학술지 규칙 문답 등, 생산자 문법 그대로): 이 열쇠의 노출은 문서 단위로 쌓임(판 8 §30 — §29.4 ⑨)
            "doc_level_keys": {
                "keys": sum(1 for k in expo if k.endswith("#")),
                "count": sum(n for k, n in expo.items() if k.endswith("#")),
                "max_count": max((n for k, n in expo.items() if k.endswith("#")), default=0),
            },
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
        "mix.block_material": ctx.sx.bm.measure() if ctx.sx else {},
        "mix.blocklist_dropped_by_input_source": ctx.sx.bm.by_source_measure() if ctx.sx else {},
        "mix.adequacy": adequacy(ctx, pl),
        "mix.long_doc_tokens": long_docs(ctx, pl),
        "mix.closed_book": pl.closed_book,
        "mix.sample": sample,
        "mix.extrapolated_full": None,
        "mix.wall_seconds": None,
        "mix.peak_rss_mb": None,
        "mix.test_knobs": knobs,
        **v14_measures(ctx, pl),
    }
    if ctx.sx is not None and ctx.sx.ndb is not None:  # 판 15 §54.4 — 근접 지문 차단을 켠 run 만
        meas[NDB.MEASURE] = ctx.sx.ndb.measure(ctx.sx.ndb_list)
        unsc = meas[NDB.MEASURE]["unscannable"]
        if unsc and unsc > 0.01 * max(meas[NDB.MEASURE]["checked_records"], 1):
            print(
                f"{TOOL}: 알림 — 대조할 글이 없어 뺀 문답(질문·지시 칸 없음)이 {unsc} 건으로 검사한 문답의 1% 를 넘습니다 "
                f"(원천별 {meas[NDB.MEASURE]['unscannable_by_source']}) — 문답 생산자 칸 결함 신호, 혼합을 보류할지는 사람 판단(mix.md §54.2)",
                file=sys.stderr,
            )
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
    want_names = checks.blend_measure_names(ctx.body["params"])
    assert set(meas) == want_names, sorted(set(meas) ^ want_names)
    (w.path / M.MEASURES_NAME).write_text(
        json.dumps(meas, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (w.path / M.LOGS_DIR).mkdir(exist_ok=True)
    (w.path / M.LOGS_DIR / "measures_meaning.json").write_text(
        json.dumps(blend_meaning(want_names), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    M.write_run_context(
        w.path,
        argv=sys.argv,
        recipe=bundle.get("recipe"),
        origin=bundle.get("origin") or {},
        paths={"output_dir": {"path": str(out.resolve()), "origin": "인자"}},
        re_run=f"pmodel tool {TOOL} {command} -c {M.RESOLVED_CONFIG_NAME}",
        params_ignored={k: getattr(p, k) for k in BLEND_CACHE_IGNORE},
    )
    final = w.commit(
        {
            "contract_version": contract_of(p, ctx.qgen),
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
                    for x in [*ctx.of("corpus"), *ctx.of("qa"), *ctx.of("rule_qa")]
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


CB_WINDOW = 64  # §38.5 ③ commit 뒤 재검사 — 문답 문서 본문 머리와 자기 원문 머리를 대조하는 토큰 수(둘 중 짧은 쪽까지)


def _digest(b: bytes) -> bytes:
    return hashlib.blake2b(b, digest_size=16).digest()


class _CbRow(NamedTuple):
    pi: int  # 구간 순번
    ds: str
    i: int  # 데이터셋 안 순번
    doc: str
    occ: int
    phase: str
    pos: Any  # closed_book_pos(없으면 None)
    n: int  # 토큰(접두·EOS 포함)
    qa_tokens: int
    qids: list[str]


class _CbRecount:
    """mix.closed_book_recount(§38.5 · 회차 MX-cb2) — docs.jsonl 을 한 번 흘려 읽으며 모은 재료로 ①~④ 를 다시 셈."""

    def __init__(self) -> None:
        self.flagged = 0  # closed_book·closed_book_pos 칸이 있는 줄 수
        self.by: dict[str, Counter] = {}
        self.all_qa = 0
        self.open_qa: list[str] = []  # ① 원문 줄인데 문답 토큰이 있는 줄(예)
        self.n_open_qa = 0
        self.src: dict[
            str, tuple[int, str, int]
        ] = {}  # 문서 → 가장 앞 원문 줄(구간 순번, 데이터셋, 순번)
        self.cb: list[_CbRow] = []
        self.lengths: dict[str, list[int]] = {}

    def row(self, r: Mapping[str, Any]) -> None:
        if "closed_book" in r or "closed_book_pos" in r:
            self.flagged += 1
        if r.get("kind") != "domain":
            return
        pi = PHASES.index(r["phase"]) if r["phase"] in PHASES else len(PHASES)
        g = self.by.setdefault(str(r["group"]), Counter())
        self.all_qa += r["qa_tokens"]
        if r.get("closed_book"):
            g["qa_docs"] += 1
            g["item_uses"] += len(r["qa_ids"])
            g["qa_tokens"] += r["qa_tokens"]
            self.cb.append(
                _CbRow(
                    pi,
                    r["dataset"],
                    r["index"],
                    r["doc_id"],
                    r["occurrence"],
                    r["phase"],
                    r.get("closed_book_pos"),
                    r["tokens"],
                    r["qa_tokens"],
                    list(r["qa_ids"]),
                )
            )
            return
        g["docs"] += 1
        if r["qa_tokens"]:
            self.n_open_qa += 1
            if len(self.open_qa) < 3:
                self.open_qa.append(f"{r['dataset']}[{r['index']}] {r['doc_id']}")
        k = (pi, r["dataset"], r["index"])
        if r["doc_id"] not in self.src or k < self.src[r["doc_id"]]:
            self.src[r["doc_id"]] = k

    def check(
        self,
        d: Path,
        bl: Mapping[str, Any],
        meas: Mapping[str, Any],
        raw: Mapping[str, Any],
        prefix: list[int],
        eos: Any,
        total: int,
        ctx: Ctx | None,
        names: set[str],
    ) -> list[str]:
        out: list[str] = []
        on = bool(raw.get("closed_book_qa", False))
        m = meas.get("mix.closed_book")
        want_bl = {"rule": CB_RULE, "order_rule": CB_ORDER_RULE} if on else None
        if bl.get("closed_book") != want_bl:
            out.append(
                f"blend.json closed_book {bl.get('closed_book')!r} ≠ {want_bl!r}(규칙 {'켬' if on else '끔'})"
            )
        if not on:
            if self.flagged:
                out.append(f"규칙을 껐는데 closed_book 칸이 있는 줄 {self.flagged}")
            if m != {"enabled": False}:
                out.append(f"규칙을 껐는데 mix.closed_book {m!r} ≠ {{'enabled': False}}")
            return out
        # ① 원문 줄에 문답 0(닫힌 책 몫 1.0)
        if self.n_open_qa:
            out.append(f"원문 문서인데 문답 토큰이 있는 줄 {self.n_open_qa} — 예 {self.open_qa}")
        # ② 문답 문서마다 같은 문서의 원문이 같은 구간이나 앞 구간에
        late = [
            f"{c.ds}[{c.i}] {c.doc}"
            for c in self.cb
            if c.doc not in self.src or self.src[c.doc][0] > c.pi
        ]
        if late:
            out.append(
                f"자기 원문이 같은 구간이나 앞 구간에 없는 문답 문서 {len(late)} — 예 {late[:3]}"
            )
        # ③ 정확 구성 대조 — 문답 문서 = 접두 + 문항 하나의 렌더(앞 이음 「」) + EOS
        out += self._exact_composition(d, bl, prefix, eos, ctx, names)
        # ④ 다시 센 mix.closed_book = measure
        extra = self._extra_tokens(ctx)
        got = closed_book_shape(
            self.by,
            self.all_qa,
            total,
            extra,
            [c.n for c in self.cb],
            [len(c.qids) for c in self.cb],
        )
        if not isinstance(m, Mapping):
            out.append("mix.closed_book 이 없음")
            return out
        keys = [k for k in got if k != "extra_tokens" or extra is not None]
        diff = [k for k in keys if m.get(k) != got[k]]
        if diff:
            out.append(
                "mix.closed_book ≠ 산출로 다시 셈: "
                + ", ".join(f"{k} {m.get(k)!r}≠{got[k]!r}" for k in diff[:4])
            )
        if extra is None and (not isinstance(m.get("extra_tokens"), int) or m["extra_tokens"] < 0):
            out.append(
                f"mix.closed_book.extra_tokens {m.get('extra_tokens')!r} 가 0 이상 정수가 아님"
            )
        if got["share_of_qa_tokens"] not in (None, 1.0):
            out.append(f"닫힌 책 몫 {got['share_of_qa_tokens']} ≠ 1.0")
        a = (meas.get("mix.adequacy") or {}).get("qa") or {}
        if a.get("closed_book_share") != got["share_of_qa_tokens"]:
            out.append(
                f"mix.adequacy.qa.closed_book_share {a.get('closed_book_share')!r} ≠ {got['share_of_qa_tokens']!r}"
            )
        return out

    def _extra_tokens(self, ctx: Ctx | None) -> int | None:
        """켬 − 끔 토큰 차이 = Σ 문답 문서 토큰 − Σ 등장마다(같은 문항을 원문 뒤에 붙였을 때의 문답 토큰). 붙였을 때의 앞 이음은 등장마다
        문항 자리(closed_book_pos) 순서로 조각이 바뀌는 첫 문항만 조각 끝 글자 — 앞 이음·문항 토큰 수는 실행 중 계획 재료에만 있어
        ctx 가 없으면(commit 뒤 재검사) 재지 않음."""
        if ctx is None or ctx.plan is None:
            return None
        items = _items_by_id(ctx)
        occ: dict[tuple[str, int, str], list[tuple[int, str]]] = defaultdict(list)
        tot = 0
        for c in self.cb:
            tot += c.n
            for q in c.qids:
                occ[(c.doc, c.occ, c.phase)].append((c.pos if isinstance(c.pos, int) else -1, q))
        for (doc, _o, _ph), qs in occ.items():
            prev = None
            for _k, q in sorted(qs, key=lambda x: x[0]):
                it = items[q]
                lead = _lead(_chunk_tail(ctx, doc, it.chunk)) if it.chunk != prev else ""
                prev = it.chunk
                tot -= item_len(it, lead)
        return tot

    def _exact_composition(
        self,
        d: Path,
        bl: Mapping[str, Any],
        prefix: list[int],
        eos: Any,
        ctx: Ctx | None,
        names: set[str],
    ) -> list[str]:
        """③ 정확 구성 대조(D2-0678 Q-cb-1 (a) · Q-cb-2 (b)). 산출만으로(commit 뒤 재검사 포함): 문답 문서마다 문항 하나 · 토큰 = 접두 + 문답 토큰 + EOS ·
        bin 이 접두로 시작하고 EOS 로 끝남 · 등장마다 문항 자리가 0..n−1 · 같은 문항의 문답 문서 본문은 모두 바이트 같음 · 본문 머리가
        자기 원문 머리(CB_WINDOW 토큰)로 시작하지 않음. 실행 중에는 더해 본문 = 그 문항을 따로 토큰화한 렌더(앞 이음 「」)와 바이트 같음 —
        원문이 섞이면 반드시 걸리고, 근거 줄의 원문 인용은 문항 글이라 통과."""
        out: list[str] = []
        many = [f"{c.ds}[{c.i}] {c.doc}({len(c.qids)})" for c in self.cb if len(c.qids) != 1]
        if many:
            out.append(f"문항이 하나가 아닌 문답 문서 {len(many)} — 예 {many[:3]}")
        sizes = [f"{c.ds}[{c.i}] {c.doc}" for c in self.cb if c.n != len(prefix) + c.qa_tokens + 1]
        if sizes:
            out.append(f"토큰 ≠ 접두 + 문답 토큰 + EOS 인 문답 문서 {len(sizes)} — 예 {sizes[:3]}")
        pos: dict[tuple[str, int, str], list[Any]] = defaultdict(list)
        for c in self.cb:
            pos[(c.doc, c.occ, c.phase)].append(c.pos)
        badpos = [
            f"{doc} 등장 {o}"
            for (doc, o, _ph), ps in pos.items()
            if any(not isinstance(x, int) for x in ps) or sorted(ps) != list(range(len(ps)))
        ]
        if badpos:
            out.append(
                f"문항 자리(closed_book_pos)가 0..n−1 이 아닌 등장 {len(badpos)} — 예 {badpos[:3]}"
            )
        starts: dict[str, list[int]] = {}
        for ds, ln in self.lengths.items():
            acc, st = 0, []
            for n in ln:
                st.append(acc)
                acc += n
            starts[ds] = st
        paths = {
            ds["name"]: d / f"{ds['path']}.bin"
            for ph in bl.get("phases") or []
            for ds in ph.get("datasets") or []
        }
        want = getattr(ctx, "_cb_items", None) if ctx is not None else None
        seen: dict[str, bytes] = {}
        n_frame = n_same = n_head = n_exact = 0
        ex: dict[str, list[str]] = defaultdict(list)
        with ExitStack() as es:
            views = {
                n: es.enter_context(_BinView(paths[n]))
                for n in sorted(names)
                if n in paths and n in starts and paths[n].is_file()
            }
            for c in self.cb:
                if c.ds not in views or c.i >= len(starts[c.ds]):
                    continue
                at = f"{c.ds}[{c.i}] {c.doc}"
                t = views[c.ds].span(starts[c.ds][c.i], c.n)
                if t[: len(prefix)] != prefix or not t or t[-1] != eos:
                    n_frame += 1
                    ex["frame"].append(at)
                    continue
                body = array("i", t[len(prefix) : -1]).tobytes()
                h = _digest(body)
                if seen.setdefault(",".join(c.qids), h) != h:
                    n_same += 1
                    ex["same"].append(at)
                if (
                    want is not None
                    and len(c.qids) == 1
                    and want.get(c.qids[0]) != (len(body) // 4, h)
                ):
                    n_exact += 1
                    ex["exact"].append(at)
                if c.doc in self.src:
                    _spi, sds, si = self.src[c.doc]
                    if sds in views and si < len(starts[sds]):
                        s_len = self.lengths[sds][si] - len(prefix) - 1
                        w_ = min(CB_WINDOW, s_len, len(body) // 4)
                        if w_ > 0:
                            head = array(
                                "i", views[sds].span(starts[sds][si] + len(prefix), w_)
                            ).tobytes()
                            if body[: w_ * 4] == head:
                                n_head += 1
                                ex["head"].append(at)
        if n_frame:
            out.append(
                f"접두로 시작하고 EOS 로 끝나지 않는 문답 문서 {n_frame} — 예 {ex['frame'][:3]}"
            )
        if n_same:
            out.append(f"같은 문항인데 본문 바이트가 다른 문답 문서 {n_same} — 예 {ex['same'][:3]}")
        if n_exact:
            out.append(
                f"본문 ≠ 그 문항의 렌더(앞 이음 「」) 토큰인 문답 문서 {n_exact} — 예 {ex['exact'][:3]}"
            )
        if n_head:
            out.append(
                f"본문 머리가 자기 원문 머리({CB_WINDOW} 토큰)로 시작하는 문답 문서 {n_head} — 예 {ex['head'][:3]}"
            )
        return out


def postcheck(
    artifact_dir: Path,
    *,
    out: Path | None = None,
    measures: Mapping[str, Any] | None = None,
    params_raw: Mapping[str, Any] | None = None,
    ctx: Ctx | None = None,
) -> list[tuple[str, str]]:
    """binidx(구간 둘) 꼴 + 문서 경계(binidx.doc_index — 판 8 §27.3) + 사후 재셈(mix.shares_recount·epochs_recount·qa_attach_recount·exposure_closure·
    adequacy_recount — 판 8 §27.2) + retokenize(실행 중에만 — 계획 글로)."""
    d = Path(artifact_dir)
    probs: list[tuple[str, str]] = []
    mf = M.read_manifest(d) if (d / M.MANIFEST_NAME).is_file() else None
    try:
        body = M.read_resolved_config(d / M.RESOLVED_CONFIG_NAME)["body"]
        rc = M.check_resolved_body(body)
        if (
            body.get("tool") != TOOL
            or body.get("role") != ROLE
            or body.get("command") not in BLEND_COMMANDS
        ):
            rc.append(
                f"본문 tool·role·command = {body.get('tool')}·{body.get('role')}·{body.get('command')}"
            )
        probs += [("artifact.resolved_config", x) for x in rc]
    except (M.ManifestError, OSError, ValueError, KeyError) as e:
        return [("artifact.resolved_config", f"resolved_config 를 읽지 못함: {e}")]
    raw = dict(params_raw) if params_raw is not None else dict(body.get("params") or {})
    meas = dict(measures) if measures is not None else A.read_measures(d)
    want_names = checks.blend_measure_names(raw)  # 판 14: 준 파라미터의 measure 만 더해짐
    if set(meas) != want_names:
        probs.append(
            (
                "artifact.measures_present",
                f"measures 키 ≠ blend 가 내는 이름: 빠짐 {sorted(want_names - set(meas))}, 남음 {sorted(set(meas) - want_names)}",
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
    req: Counter[str] = Counter()  # mix.adequacy_recount 재료(판 8 §27.2)
    src_pass: Counter[tuple[Any, str]] = Counter()
    src_uniq: Counter[tuple[Any, str]] = Counter()
    ld: dict[str, list[int]] = {"domain": [], "replay": []}
    dom_docs: set[str] = set()
    all_docs: set[str] = set()
    cbr = _CbRecount()  # mix.closed_book_recount 재료(판 11 §38.5)
    rel_on = isinstance(raw.get("relevance"), Mapping)
    rel_rows: list[
        tuple[str, Any, str, int, int]
    ] = []  # 판 14 mix.relevance_recount 재료 — 원문 등장(도메인)
    rel_bad: list[str] = []  # relevance_class 칸이 그룹과 다르거나 없는 줄
    ann_form: Counter[str] = Counter()  # 판 14 mix.qa_anneal_share 재료 — 담금질 구간 쓰임의 꼴
    try:
        for r in read_jsonl_zst(d / "docs.jsonl.zst"):
            ds = r["dataset"]
            cbr.row(r)
            if rel_on:
                want_rc = r["group"] if r["kind"] == "domain" else None
                if "relevance_class" not in r or r["relevance_class"] != want_rc:
                    rel_bad.append(r["doc_id"])
                if r["kind"] == "domain" and not r.get("closed_book"):
                    rel_rows.append(
                        (
                            r["doc_id"],
                            r.get("relevance_class"),
                            r["source"],
                            r["text_tokens"],
                            r["occurrence"],
                        )
                    )
            elif "relevance_class" in r:
                rel_bad.append(r["doc_id"])
            if r["phase"] == "anneal" and r["kind"] == "domain":
                for q in r["qa_ids"]:
                    if q in qrows:
                        ann_form[qrows[q]["form"]] += 1
            tok_at.setdefault(ds, {})[r["index"]] = r["tokens"]
            nrows[ds] += 1
            all_docs.add(r["doc_id"])
            t_txt = r["tokens"] - r["qa_tokens"]
            req[r["phase"]] += r["tokens"]
            ld.setdefault(r["kind"], []).append(r["tokens"])
            if r["kind"] == "domain":
                req["domain_text"] += t_txt
                req["domain_qa"] += r["qa_tokens"]
                src_pass[(r["group"], r["source"])] += t_txt
                if r["occurrence"] == 0:
                    src_uniq[(r["group"], r["source"])] += t_txt
                dom_docs.add(r["doc_id"])
            else:
                req["replay"] += r["tokens"]
                src_pass[(None, r["source"])] += r["tokens"]
                src_uniq[(None, r["source"])] += r["tokens"]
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
                if not r.get(
                    "closed_book"
                ):  # 원문 등장만(닫힌 책 문답 문서는 원문 등장이 아님 — §38.2 ⑤)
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
            cbr.lengths[ds["name"]] = ln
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
                    probs.append(
                        (
                            "binidx.doc_index",
                            f"{ph['name']}/{ds['name']}: 문서(등장) 경계가 doc_sep_id 로 끝나지 않는 자리 {bad_e} — 등장 하나가 문서 하나가 아님",
                        )
                    )
                if nrows[ds["name"]] != len(ln):
                    probs.append(
                        (
                            "binidx.doc_index",
                            f"{ph['name']}/{ds['name']}: .idx 문서 수 {len(ln)} ≠ docs.jsonl 줄 수 {nrows[ds['name']]}",
                        )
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
                    um = (
                        {(u.doc, u.occ, u.phase, u.cb, u.cb_pos): u for u in ctx.plan.units}
                        if ctx.plan
                        else {}
                    )
                    rr = sorted(head.get(ds["name"], []), key=lambda r: r["index"])
                    for r in rr[:8]:
                        u = um.get(
                            (
                                r["doc_id"],
                                r["occurrence"],
                                r["phase"],
                                bool(r.get("closed_book")),
                                int(r.get("closed_book_pos", 0)),
                            )
                        )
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
    if bl.get("doc_unit") != DOC_UNIT:
        probs.append(
            ("binidx.doc_index", f"blend.json doc_unit {bl.get('doc_unit')!r} ≠ {DOC_UNIT!r}")
        )
    # binidx.phases — 구간 토큰 몫 합 = 1, 감쇠 몫 = anneal_share ± 허용(한 곳 — anneal_tolerance)
    shs = [ph.get("token_share") for ph in bl.get("phases") or []]
    if total and abs(sum(shs) - 1.0) > 1e-9:
        probs.append(("binidx.phases", f"구간 토큰 몫 합 {sum(shs)} ≠ 1"))
    tol_a = anneal_tolerance(
        float((raw.get("share_tolerance") or {}).get("share_abs", 0)), big, total
    )
    if (
        total
        and abs(tok_by_phase.get("anneal", 0) / total - float(raw.get("anneal_share", 0)))
        > tol_a + 1e-12
    ):
        probs.append(
            (
                "binidx.phases",
                f"감쇠 구간 몫 {tok_by_phase.get('anneal', 0) / total:.4f} ≠ {raw.get('anneal_share')} ± 1 문서",
            )
        )
    # 판 9 §31.6 ④: 되새김 0 이면 산출에 되새김 문서가 없고 채널 계획이 빈 표여야 함
    if float(raw.get("replay_ratio") or 0) <= 0:
        n_rep = len(ld.get("replay") or [])
        if n_rep or rep:
            probs.append(
                (
                    "mix.shares_recount",
                    f"되새김 비율 0 인데 산출에 되새김 문서 등장 {n_rep}(토큰 {rep})이 있음",
                )
            )
        if meas.get("mix.replay_plan") != {}:
            probs.append(
                (
                    "mix.shares_recount",
                    f"되새김 비율 0 인데 mix.replay_plan {meas.get('mix.replay_plan')!r} ≠ {{}}(채널 칸을 두지 않음)",
                )
            )
    # mix.shares_recount — 산출 파일만으로 실현 값을 다시 셈(계획 값과 같아야)
    sh = meas.get("mix.shares") or {}
    chk = {
        "replay": (rep, total),
        "anneal_tokens": (tok_by_phase.get("anneal", 0), total),
    }
    if "budget" in sh:  # 판 8(§27.1): 본 학습 run 에는 예산 규칙 행이 없음
        probs.append(
            ("mix.shares_recount", "mix.shares 에 budget 행이 있음(판 8 — 예산 대조 없음)")
        )
    at = sh.get("anneal_tokens") or {}
    if at and abs(float(at.get("tolerance", -1)) - tol_a) > 1e-12:
        probs.append(
            (
                "mix.shares_recount",
                f"anneal_tokens.tolerance {at.get('tolerance')} ≠ 산출로 다시 잰 허용 {tol_a}(max(share_abs, 가장 큰 등장 몫))",
            )
        )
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
        # 꼴 몫 행의 정수 눈금 바닥은 measure 칸을 믿지 않고 규칙으로 다시 정함(D2-0578 ③ — 판 8 §30)
        fl = _cap_floor(k.split(".", 2)[2]) if k.startswith("qa_type.") else 0
        if k.startswith("qa_type.") and s.get("floor_items") != fl:
            probs.append(
                (
                    "mix.shares_recount",
                    f"{k}: floor_items {s.get('floor_items')!r} ≠ 규칙의 정수 눈금 바닥 {fl}",
                )
            )
        if s.get("kind") == "cap" and den and num > max(s["nominal"] * den, fl) + 1e-9:
            probs.append(("mix.shares_recount", f"{k}: 상한 {s['nominal']} 을 넘음({num}/{den})"))
        if k.startswith("qa_per_1k.") and s.get("realized_ratio") != _realized_ratio(
            (num / den) if den else None, s["nominal"]
        ):
            probs.append(
                (
                    "mix.shares_recount",
                    f"{k}: realized_ratio {s.get('realized_ratio')!r} ≠ 산출로 다시 잰 실현 ÷ 명목",
                )
            )
    # mix.epochs_recount — 도메인 문서마다 원문 등장 수 = 그룹 상한
    em = RX.raw_epochs(raw)  # 판 14: relevance 가 있으면 등급 epochs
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
    # mix.adequacy_recount(판 8 §27.2 ④) — 점검표의 숫자를 산출 파일만으로 다시 셈
    probs += [
        ("mix.adequacy_recount", x)
        for x in adequacy_recount(
            meas, raw, req, src_pass, src_uniq, ld, occ, grp_of, qrows, total, dom_docs, bl
        )
    ]
    led = (meas.get("mix.blend_ledger") or {}).get("qa") or {}
    # 판 15 §54.2 — 장부 사유 blocklist 안 근접 지문 차단 몫(measure mix.near_block.dropped)은 차단목록 원천별 셈 밖
    probs += [
        ("mix.ledger_closure", x)
        for x in S.bm_closure(
            meas, int((led.get("dropped") or {}).get("blocklist", 0)) - NF.near_dropped(meas)
        )
    ]
    # binidx.exclusions_applied(types.toml — D2-0576 ①): 산출 파일 + 입력을 다시 읽어 셈
    probs += [
        ("binidx.exclusions_applied", x)
        for x in exclusions_recount(
            d,
            out,
            raw,
            mf,
            meas,
            set(qrows),
            all_docs,
            int((led.get("dropped") or {}).get("blocklist", 0)),
        )
    ]
    # 판 15 §54.4 mix.near_block_residual — 붙인 문답 문항(qa_items)을 입력에서 다시 읽어 같은 함수로 근접 지문 적중 0 · 대조 불가 0
    probs += [
        (NDB.RESIDUAL_CHECK, x)
        for x in NF.residual_problems(
            Path(out) if out is not None else d.parents[2],
            raw,
            meas,
            _used_qa_rows(Path(out) if out is not None else d.parents[2], raw, set(qrows))
            if raw.get("near_block")
            else (),
            mode="qa",
            dropped_ledger=int((led.get("dropped") or {}).get("blocklist", 0)),
        )
    ]
    # mix.closed_book_recount(판 11 §38.5) — 산출 파일만 읽어 다시 셈(③ 의 조각 머리 자리·④ 의 extra_tokens 는 실행 중 계획 재료로 더 셈)
    probs += [
        ("mix.closed_book_recount", x)
        for x in cbr.check(d, bl, meas, raw, prefix, eos, total, ctx, set(names))
    ]
    # 판 14(§46) 사후 검사 넷 — 그 파라미터를 준 실행만 일함(안 준 실행에서는 판 14 칸이 산출에 없어야 함)
    probs += [
        ("mix.relevance_recount", x)
        for x in relevance_recount(d, out, raw, meas, bl, rel_rows, rel_bad)
    ]
    probs += [
        ("mix.cross_dup_recount", x) for x in cross_dup_recount(d, out, raw, meas, all_docs, ctx)
    ]
    probs += [
        ("mix.qa_anneal_share", x)
        for x in qa_anneal_recount(
            raw, meas, req.get("anneal", 0), qa_ph.get("anneal", 0), ann_form
        )
    ]
    probs += [("mix.qa_form_group_caps", x) for x in form_group_recount(raw, meas, qrows, used)]
    # mix.no_absolute_paths
    for p_ in ("blend.json", M.RESOLVED_CONFIG_NAME):
        if checks._ABS.search((d / p_).read_text(encoding="utf-8")):
            probs.append(("mix.no_absolute_paths", f"{p_} 에 절대 경로"))
    return probs


def _used_qa_rows(root: Path, raw: Mapping[str, Any], qids: set[str]) -> Iterator[dict[str, Any]]:
    """붙인 문답 문항의 입력 기록(규칙 문답 → 생성 문답 — 본문 params 의 참조를 다시 읽음)."""
    for ref in [*(raw.get("rule_qa") or []), *(raw.get("qa") or [])]:
        for r in iter_shards(A.art_dir(root, ref["path"]) / "records"):
            if str(r.get("id")) in qids:
                yield r


def _corpus_raw(root: Path, raw: Mapping[str, Any]) -> Any:
    """사후 검사용 — 본문 params 의 corpus 입력을 원본 샤드로 흘려 읽음(입력 키, 문서). 표본 실행(limit)이면 corpus_items 와 같은 규칙으로
    입력마다 문서 id 해시 순 앞 N 만(입력이 이미 표본이면 그대로). 원천 칸·metadata 는 표시 뷰와 같음(뷰는 글·문서 집합만 바꿈)."""
    lim = raw.get("limit")
    for i, ref in enumerate(raw.get("corpus") or []):
        xd = A.art_dir(root, ref["path"])
        keep = None
        if lim is not None and not A.is_sample(M.read_manifest(xd), xd):
            keep = R.take_sample([r["id"] for r in iter_shards(xd / "documents")], int(lim))
        for r in iter_shards(xd / "documents"):
            if keep is None or r["id"] in keep:
                yield f"corpus[{i}]", r


def relevance_recount(
    d: Path,
    out: Path | None,
    raw: Mapping[str, Any],
    meas: Mapping[str, Any],
    bl: Mapping[str, Any],
    rel_rows: list[tuple[str, Any, str, int, int]],
    rel_bad: list[str],
) -> list[str]:
    """mix.relevance_recount(판 14 §46.2): docs.jsonl 의 문서마다 relevance_class 를 corpus 칸으로 다시 판정해 같음 · 원문 등장 수 = 등급 epochs ·
    measure mix.relevance·blend.json relevance 를 산출에서 다시 셈. relevance 를 안 준 실행은 판 14 칸이 하나도 없어야 함."""
    rel = raw.get("relevance")
    if not isinstance(rel, Mapping):
        probs = []
        if rel_bad or "relevance" in bl:
            probs.append(
                f"relevance 를 주지 않았는데 산출에 relevance 칸이 있음(docs 줄 {len(rel_bad)} · blend.json {'relevance' in bl})"
            )
        return probs
    probs: list[str] = []
    if rel_bad:
        probs.append(
            f"docs.jsonl relevance_class 칸이 없거나 그룹(도메인 = 등급, 되새김 = null)과 다름 {len(rel_bad)} 줄 — 예 {rel_bad[:3]}"
        )
    g = RX.Grader(rel)
    want_bl = {
        "rule": RX.REL_RULE,
        "classes": {
            k: {
                "tier": v["tier"],
                "epochs": int(v["epochs"]),
                "sample_share": v.get("sample_share"),
            }
            for k, v in sorted(g.classes.items())
        },
    }
    if bl.get("relevance") != want_bl:
        probs.append(f"blend.json relevance {bl.get('relevance')!r} ≠ 파라미터 등급표 {want_bl!r}")
    root = Path(out) if out is not None else d.parents[2]
    want = {r[0] for r in rel_rows}
    graded: dict[str, tuple[str | None, bool]] = {}
    try:
        for _k, r in _corpus_raw(root, raw):
            if r["id"] in want:
                graded[r["id"]] = g.grade(r, str(r.get("source")))
    except (OSError, ValueError, KeyError, TypeError, M.ManifestError) as e:
        return [*probs, f"corpus 를 다시 읽지 못함: {e}"]
    if miss := sorted(want - set(graded)):
        probs.append(f"산출 문서가 corpus 입력에 없음 {len(miss)} — 예 {miss[:3]}")
    wrong = sorted({did for did, cls, *_ in rel_rows if did in graded and graded[did][0] != cls})
    if wrong:
        probs.append(
            f"relevance_class ≠ corpus 칸으로 다시 판정한 등급 {len(wrong)} 문서 — 예 {wrong[:3]}"
        )
    if unknown := sorted({did for did, cls, *_ in rel_rows if str(cls) not in g.classes}):
        # 등급표 밖 이름(손상·조작된 장부) — 다시 셈을 멈추지 않고 문제로 셈(measure 다시 셈에서는 뺌 — 아래 비교가 어긋남으로 잡음)
        probs.append(
            f"relevance_class 가 등급표에 없는 이름 {len(unknown)} 문서 — 예 {unknown[:3]}"
        )
    occ = Counter(r[0] for r in rel_rows)
    ep = g.epochs()
    cls_of = {r[0]: r[1] for r in rel_rows}
    if bad := sorted(did for did, n in occ.items() if n != ep.get(str(cls_of[did]))):
        probs.append(f"원문 등장 수 ≠ 등급 epochs {len(bad)} 문서 — 예 {bad[:3]}")
    rows = [
        (str(cls), src, t, o, graded.get(did, (None, False))[1])
        for did, cls, src, t, o in rel_rows
        if str(cls) in g.classes
    ]
    if meas.get("mix.relevance") != (m := RX.relevance_measure(g, rows)):
        probs.append(f"mix.relevance ≠ 산출에서 다시 셈({m.get('tiers')})")
    return probs


def cross_dup_recount(
    d: Path,
    out: Path | None,
    raw: Mapping[str, Any],
    meas: Mapping[str, Any],
    all_docs: set[str],
    ctx: Ctx | None,
) -> list[str]:
    """mix.cross_dup_recount(판 14 §46.3): ① 원본 칸으로 다시 이은 「확인을 지난 지울 쪽 문서」가 docs.jsonl 에 하나도 없음(남길 쪽이 빠졌어도
    지울 쪽은 빠져야 하므로 남길 쪽 거름과 무관) ② measure 셈의 항등식(잇김 + 남길 쪽 없음 = 번호 있음 · 확인 + 어긋남 = 잇김 · 뺌 = 확인) ·
    장부 cross_dup 합 = 뺀 문서 ③ 뺀 수 ≤ 원본으로 다시 셈한 확인 수(지울 쪽 자기 거름으로 먼저 빠진 문서가 있어 같지 않을 수 있음) ·
    실행 중이면 뺀 id 집합 ⊆ 다시 셈한 확인 집합 · 크기 = measure."""
    xj = raw.get("cross_source_judgments")
    if not isinstance(xj, Mapping):
        return []
    probs: list[str] = []
    m = meas.get("mix.cross_dup") or {}
    if (m.get("rule"), m.get("keeper"), m.get("date_rule"), m.get("case_rule")) != (
        RX.XDUP_RULE,
        xj.get("keeper"),
        RX.DATE_RULE,
        RX.CASE_RULE,
    ):
        probs.append(
            f"mix.cross_dup 머리 {m.get('rule')}·{m.get('keeper')}·{m.get('date_rule')}·{m.get('case_rule')} ≠ 규칙·파라미터"
        )
    srcs = m.get("sources") or {}
    if sorted(srcs) != sorted(xj.get("sources") or []):
        probs.append(
            f"mix.cross_dup.sources {sorted(srcs)} ≠ 파라미터 {sorted(xj.get('sources') or [])}"
        )
    dropped = 0
    for s, v in sorted(srcs.items()):
        cf = v.get("confirmed") or {}
        conf = sum(cf.values())
        mism = sum((v.get("kept_mismatch") or {}).values())
        if sorted(cf) != sorted(RX.CONFIRMED):
            probs.append(f"{s}: confirmed 열쇠 {sorted(cf)} ≠ 넷 {sorted(RX.CONFIRMED)}")
        if (
            not 0
            <= v.get("case_set_inclusion", -1)
            <= cf.get("both", 0) + cf.get("case_number_only", 0)
        ):
            probs.append(f"{s}: case_set_inclusion 가 없거나 both + case_number_only 보다 큼")
        if v.get("linked", 0) + v.get("no_keeper", 0) != v.get("docs_with_link"):
            probs.append(f"{s}: linked + no_keeper ≠ docs_with_link")
        if conf + mism != v.get("linked"):
            probs.append(f"{s}: confirmed + kept_mismatch ≠ linked")
        if (v.get("dropped") or {}).get("docs") != conf:
            probs.append(f"{s}: dropped.docs ≠ confirmed 합")
        if sum((v.get("keeper_excluded") or {}).values()) > conf:
            probs.append(f"{s}: keeper_excluded 합 > confirmed 합")
        dropped += conf
    led = ((meas.get("mix.blend_ledger") or {}).get("docs") or {}).get("dropped") or {}
    if led.get(RX.CROSS_DUP) != dropped:
        probs.append(
            f"장부 docs.dropped.cross_dup {led.get(RX.CROSS_DUP)!r} ≠ measure 뺀 문서 {dropped}"
        )
    root = Path(out) if out is not None else d.parents[2]
    keeper, dels = str(xj.get("keeper")), set(xj.get("sources") or [])
    kd: list[tuple[str, Mapping[str, Any]]] = []
    dd: list[tuple[str, str, Mapping[str, Any]]] = []
    try:
        for _k, r in _corpus_raw(root, raw):
            s = str(r.get("source"))
            if s == keeper:
                kd.append((r["id"], {"src": (r.get("metadata") or {}).get("src") or {}}))
            elif s in dels:
                dd.append((r["id"], s, {"src": (r.get("metadata") or {}).get("src") or {}}))
    except (OSError, ValueError, KeyError, TypeError, M.ManifestError) as e:
        return [*probs, f"corpus 를 다시 읽지 못함: {e}"]
    conf_raw, _mism = RX.raw_confirmed(kd, dd)
    if leak := sorted(conf_raw & all_docs):
        probs.append(f"같은 판결로 확인된 지울 쪽 문서가 산출에 남음 {len(leak)} — 예 {leak[:3]}")
    if dropped > len(conf_raw):
        probs.append(f"measure 뺀 문서 {dropped} > 원본으로 다시 셈한 확인 {len(conf_raw)}")
    if ctx is not None and ctx.xdup is not None:
        if len(ctx.xdup.dropped) != dropped or not ctx.xdup.dropped <= conf_raw:
            probs.append(
                f"실행 중 뺀 문서 {len(ctx.xdup.dropped)} ≠ measure {dropped} 이거나 다시 셈한 확인 집합 밖 문서가 있음"
            )
        if ctx.xdup.dropped & all_docs:
            probs.append("실행 중 뺀 문서가 산출에 있음")
    return probs


def qa_anneal_recount(
    raw: Mapping[str, Any],
    meas: Mapping[str, Any],
    ann_tokens: int,
    ann_qa: int,
    ann_form: Mapping[str, int],
) -> list[str]:
    """mix.qa_anneal_share(판 14 §46.4): 문서 장부(docs.jsonl)로 담금질 구간 문답 몫을 다시 셈 — measure 칸이 같고 실현이 목표 ± share_abs 안."""
    tgt = raw.get("anneal_qa_share")
    if tgt is None:
        return []
    probs: list[str] = []
    m = meas.get("mix.qa_anneal") or {}
    real = (ann_qa / ann_tokens) if ann_tokens else None
    want = {
        "rule": RX.AQA_RULE,
        "target": float(tgt),
        "realized": real,
        "qa_tokens": ann_qa,
        "phase_tokens": ann_tokens,
        "shortfall_tokens": max(0, math.ceil(float(tgt) * ann_tokens - ann_qa - 1e-9)),
        "per_1k_anneal_replaced": (raw.get("instruction_mix_per_1k") or {}).get("anneal"),
        "by_form": dict(sorted(ann_form.items())),
    }
    if m != want:
        bad = sorted(k for k in set(m) | set(want) if m.get(k) != want.get(k))
        probs.append(f"mix.qa_anneal ≠ 문서 장부로 다시 셈(칸 {bad})")
    tol = float((raw.get("share_tolerance") or {}).get("share_abs", 0))
    if real is None or abs(real - float(tgt)) > tol + 1e-12:
        probs.append(f"담금질 구간 문답 몫 {real} ≠ 목표 {tgt} ± {tol}")
    return probs


def form_group_recount(
    raw: Mapping[str, Any],
    meas: Mapping[str, Any],
    qrows: Mapping[str, Mapping[str, Any]],
    used: Mapping[str, int],
) -> list[str]:
    """mix.qa_form_group_caps(판 14 §46.4): 붙인 쓰임을 원천 갈래마다 다시 세어 묶음 안 꼴 합 몫 ≤ 상한(오차·바닥 없음) · measure
    realized_share(전체)·forms·max_share 가 같음. 꼴 판정은 qa_items 의 form 으로(cats 칸을 믿지 않음). 쓰임은 두 장부로 셈 —
    문서 장부(docs 의 qa_ids) · 문항 장부(qa_items 의 count). 묶음 꼴 문항의 두 장부가 다르면 그것도 문제(장부 하나만 고쳐 상한을 숨기지 못하게),
    상한은 두 장부 각각으로 대조."""
    caps = raw.get("qa_form_group_caps")
    if not isinstance(caps, Mapping):
        return []
    probs: list[str] = []
    ledgers: dict[str, Mapping[str, int]] = {
        "docs.qa_ids": used,
        "qa_items.count": {q: int(r.get("count") or 0) for q, r in qrows.items()},
    }
    mg = meas.get("mix.qa_form_groups") or {}
    for gname, cap in sorted(caps.items()):
        forms = set(cap.get("forms") or [])
        mx = float(cap.get("max_share"))
        if diff := sorted(
            q
            for q in set(used) | set(qrows)
            if q in qrows
            and qrows[q]["form"] in forms
            and used.get(q, 0) != ledgers["qa_items.count"][q]
        ):
            probs.append(
                f"{gname}: 묶음 꼴 문항의 쓰임이 두 장부(docs qa_ids · qa_items count)에서 다름 {len(diff)} — 예 {diff[:3]}"
            )
        for lname, led in ledgers.items():
            tot_l: Counter[str] = Counter()
            hit_l: Counter[str] = Counter()
            for q, n in led.items():
                if q in qrows:
                    tot_l[str(qrows[q]["source"])] += n
                    if qrows[q]["form"] in forms:
                        hit_l[str(qrows[q]["source"])] += n
            for br, t in sorted(tot_l.items()):
                if t and hit_l.get(br, 0) > mx * t + 1e-9:
                    probs.append(
                        f"{gname}: 원천 갈래 {br} 묶음 몫 {hit_l[br]}/{t} > 상한 {mx}({lname} 로 셈)"
                    )
        tot: Counter[str] = Counter()
        hit: Counter[str] = Counter()
        for q, n in used.items():
            if q in qrows:
                tot[str(qrows[q]["source"])] += n
                if qrows[q]["form"] in forms:
                    hit[str(qrows[q]["source"])] += n
        allt = sum(tot.values())
        e = mg.get(gname) or {}
        if (
            e.get("forms") != list(cap.get("forms") or [])
            or e.get("max_share") != mx
            or e.get("realized_share") != _ratio(sum(hit.values()), allt)
        ):
            probs.append(f"mix.qa_form_groups.{gname} 칸 ≠ 산출에서 다시 셈")
    return probs


def exclusions_recount(
    d: Path,
    out: Path | None,
    raw: Mapping[str, Any],
    mf: Mapping[str, Any] | None,
    meas: Mapping[str, Any],
    qa_ids: set[str],
    doc_ids: set[str],
    dropped: int,
) -> list[str]:
    """binidx.exclusions_applied(타입 사전 binidx 요구 — 소비자 cpt 가 생산자 measure 를 읽음): ① manifest parents 에 registry·blocklist
    ② 넣은 문서가 보존 목록(v0·v0.1)의 exclude_doc 단위가 아님 ③ 붙인 문답 문항(qa_items)을 입력에서 다시 읽어 차단목록(파생·id 층 +
    덧붙는 차단목록)과 다시 대조한 남은 적중 = 0 이고 measure mix.blocklist_residual = 그 값 = 0 ④ mix.blocklist_dropped = 장부의 차단 탈락."""
    probs: list[str] = []
    if mf is not None and not (
        {"registry", "blocklist"} <= {pp.get("role") for pp in mf.get("parents") or []}
    ):
        probs.append("manifest parents 에 id_registry·blocklist 가 없음")
    if meas.get("mix.blocklist_dropped") != dropped:
        probs.append(
            f"mix.blocklist_dropped {meas.get('mix.blocklist_dropped')!r} ≠ 장부 차단 탈락 {dropped}"
        )
    root = Path(out) if out is not None else d.parents[2]

    def adir(ref: Any) -> Path:
        return A.art_dir(root, ref["path"])

    try:
        excl: set[str] = set()
        for k in ("registry", "registry_v01"):
            if raw.get(k):
                excl |= {
                    str(u.get("doc_id"))
                    for u in S.registry_problems(adir(raw[k]))[2]
                    if u.get("train_policy") == "exclude_doc"
                }
        block = {"blocklist": set(), "add": set()}
        ids: set[tuple[str, Any]] = set()
        if raw.get("blocklist"):
            bd = adir(raw["blocklist"])
            block["blocklist"] = {str(r["key"]) for r in S.blocklist_problems(bd, N.KNOWN_NORMS)[2]}
            ids = {(r["doc_id"], r.get("item_key")) for r in iter_shards(bd / "ids")}
        for ref in raw.get("blocklist_add") or []:
            block["add"] |= {
                str(r["key"]) for r in S.blocklist_problems(adir(ref), N.KNOWN_NORMS)[2]
            }
        resid = 0
        for ref in [*(raw.get("rule_qa") or []), *(raw.get("qa") or [])]:
            for r in iter_shards(adir(ref) / "records"):
                if str(r.get("id")) in qa_ids and S.block_source(r, block, ids) is not None:
                    resid += 1
    except (OSError, ValueError, KeyError, TypeError, M.ManifestError) as e:
        return [*probs, f"입력(보존 목록·차단목록·문답)을 다시 읽지 못함: {e}"]
    if leak := sorted(doc_ids & excl):
        probs.append(f"시점 분리 보존 문서(exclude_doc)가 들어감 {len(leak)} — 예 {leak[:3]}")
    if resid or meas.get("mix.blocklist_residual") != resid:
        probs.append(
            f"차단목록 남은 적중 {resid}(measure mix.blocklist_residual {meas.get('mix.blocklist_residual')!r}) — 0 이어야 함"
        )
    return probs


def adequacy_recount(
    meas: Mapping[str, Any],
    raw: Mapping[str, Any],
    req: Mapping[str, int],
    src_pass: Mapping[tuple[Any, str], int],
    src_uniq: Mapping[tuple[Any, str], int],
    ld: Mapping[str, list[int]],
    occ: Mapping[str, int],
    grp_of: Mapping[str, str],
    qrows: Mapping[str, Any],
    total: int,
    dom_docs: set[str],
    bl: Mapping[str, Any],
) -> list[str]:
    """점검표(mix.adequacy)·긴 문서 분포(mix.long_doc_tokens)·표집 칸을 산출 파일(docs·qa_items·blend.json·idx 합)에서 따로 다시 셈."""
    out: list[str] = []
    a = meas.get("mix.adequacy")
    if not isinstance(a, Mapping):
        return ["mix.adequacy 가 없음"]
    rt = a.get("required_tokens") or {}
    want = {
        "total": total,
        "domain_text": req.get("domain_text", 0),
        "domain_qa": req.get("domain_qa", 0),
        "replay": req.get("replay", 0),
        "by_phase": {ph: req.get(ph, 0) for ph in PHASES},
    }
    if dict(rt) != want:
        out.append(f"required_tokens {dict(rt)} ≠ 산출 {want}")
    if rt.get("total") != (meas.get("mix.tokens_total")):
        out.append(
            f"required_tokens.total {rt.get('total')} ≠ mix.tokens_total {meas.get('mix.tokens_total')}"
        )
    bv = raw.get("budget_tokens")
    br = a.get("budget_reference")
    if (bv is None) != (br is None) or (
        bv is not None
        and (br.get("value") != bv or abs(float(br.get("ratio")) - total / bv) > 1e-9)
    ):
        out.append(f"budget_reference {br} ≠ 참고값 {bv}(필요 토큰 ÷ 값)")
    got_p: Counter[tuple[Any, str]] = Counter()
    got_u: Counter[tuple[Any, str]] = Counter()
    for r in a.get("sources") or []:
        got_p[(r["group"], r["source"])] += r["pass_tokens"]
        got_u[(r["group"], r["source"])] += r["unique_tokens"]
        em = RX.raw_epochs(raw).get(r["group"], 1) if r["group"] is not None else 1
        if r["epochs"] != em:
            out.append(f"sources {r['group']}/{r['source']}: epochs {r['epochs']} ≠ 반복 상한 {em}")
    if dict(got_p) != dict(src_pass) or dict(got_u) != dict(src_uniq):
        bad = sorted(
            str(k)
            for k in set(got_p) | set(src_pass)
            if got_p.get(k) != src_pass.get(k) or got_u.get(k) != src_uniq.get(k)
        )
        out.append(f"sources 의 통과·고유 토큰 ≠ 산출(그룹·원천) — 예 {bad[:3]}")
    em = RX.raw_epochs(raw)
    groups: dict[str, dict[str, int]] = {}
    for dd, n in occ.items():
        g = grp_of[dd]
        e = groups.setdefault(
            g, {"cap": em.get(g), "docs": 0, "occurrences_max": 0, "docs_at_cap": 0}
        )
        e["docs"] += 1
        e["occurrences_max"] = max(e["occurrences_max"], n)
        e["docs_at_cap"] += int(n == em.get(g))
    rp = a.get("repeats") or {}
    if dict(rp.get("groups") or {}) != groups:
        out.append(f"repeats.groups {rp.get('groups')} ≠ 산출 {groups}")
    qmax = max((int(q["count"]) for q in qrows.values()), default=0)
    if rp.get("qa_item_repeat_max") != qmax or rp.get("qa_item_repeat_cap") != int(
        raw.get("instruction_mix_max_repeats") or 1
    ):
        out.append(f"repeats.qa_item_repeat_max·cap ≠ 산출(최댓값 {qmax})")
    want_ld = {k: long_doc_bins(v) for k, v in sorted(ld.items()) if k in ("domain", "replay")}
    for k in ("domain", "replay"):
        want_ld.setdefault(k, long_doc_bins([]))
    if meas.get("mix.long_doc_tokens") != want_ld or a.get("long_doc_tokens") != want_ld:
        out.append("mix.long_doc_tokens(또는 점검표 사본) ≠ 산출 등장 토큰 분포")
    # 문서 표집(§27.10) — blend.json·점검표 칸이 파라미터와 같고, 넣은 도메인 문서는 모두 해시 값 < share(rules 를 거치지 않고 다시 셈)
    share = float(raw.get("doc_sample_share", 1.0))
    # 판 14(§46.2): 등급 sample_share 가 값이면 그 등급 문서의 문턱은 그 값(같은 해시) — 등급은 docs 줄의 그룹(= relevance_class)
    rel = raw.get("relevance")
    cls_share = (
        {k: v.get("sample_share") for k, v in (rel.get("classes") or {}).items()}
        if isinstance(rel, Mapping)
        else {}
    )
    on = share < 1.0 or any(s is not None and s < 1.0 for s in cls_share.values())
    want_ds = {"share": share, "seed": raw.get("doc_sample_seed")} if on else None
    if bl.get("doc_sample") != want_ds or a.get("doc_sample") != want_ds:
        out.append(
            f"doc_sample 칸 {bl.get('doc_sample')}·{a.get('doc_sample')} ≠ 표집 설정 {want_ds}"
        )
    if want_ds is not None:
        seed = str(want_ds["seed"])

        def th(i: str) -> float:
            s = cls_share.get(grp_of.get(i)) if cls_share else None  # type: ignore[arg-type]
            return float(share if s is None else s)

        over = [
            i
            for i in sorted(dom_docs)
            if not int.from_bytes(hashlib.sha256(f"{seed}:{i}".encode()).digest()[:8], "big")
            / 2**64
            < th(i)
        ]
        if over:
            out.append(
                f"표집 몫 밖(해시 ≥ {share})인 도메인 문서 {len(over)} 가 들어감 — 예 {over[:3]}"
            )
    return out
