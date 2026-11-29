# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812, RUF001 — 모듈 한 글자 별칭(B·BL·BM·NH·QT·VP) · 한글 문장부호
"""`general` 의 변환 규칙 — 일반 지시·대화·안전 원천의 QA 기록(qa_jsonl) → 지시학습 기록 general_sft_jsonl(docs/tools/trainset.md §21).

모델 호출 없음 · 결정적. 판정자는 원천이 적어 둔 칸뿐(제목·내용 휴리스틱 없음 — §21.4). 차례(장부 사유는 첫 사유 하나):

1. 기록 단위 원천 규칙(꼴마다 — `_source_why`): ingest 제외(`excluded_upstream`) → 꼴 규칙(oasst2 ⓐⓑⓒ·SQuARe·Nemotron) → 표식(`flagged`) →
   생성 출처(`origin_excluded` — §21.5) → 원천 시험 분할(`test_split` — 안전 둘) → 칸 라벨 없음(`label_source_unknown`).
2. 표시 겹(B5 `marked` — 기록 표시·지문 문서 학습 뷰) → 변환(`empty_turn`·`think_tag`).
3. 묶음 규칙: oasst2 잎만(`prefix_of_kept` — §21.4 ① ⓔ) · SQuARe·Nemotron 질문당 하나(`group_dup` — 기록 id 가 가장 작은 것).
4. 경계(B1 `held_out` → B2 `held_out_v01` → B3 id `blocklist` → B3 파생 `blocklist`(규칙 bm-1 사본 — 사용자 발화마다) → B4 `eval_similar`
   (사용자 발화마다 근접 대조)). B7(생성 갈래 차단 목록)·외부 벤치 차단 목록은 받지 않음(§21.7 — 혼합이 집행).
5. Nemotron 표본 검수 관문(§21.6 — 층 = 요청 쪽 칸 × 응답 라벨 출처): 채택 안 된 층 `review_failed`, 판정 파일 없음 `review_pending`.

원천 규칙을 경계보다 먼저 두는 까닭(설계 범위 안의 결정): 원천 규칙 셈이 경계 재료 판(보존 목록·색인)에 흔들리지 않게 하고, 묶음 규칙(잎·질문당 하나)이
「원천 규칙을 지난 기록 가운데」에서 고르게 함 — 계약 ㉠ 수(oasst2 ⓐⓑ → ⓒ → ⓔ · SQuARe 수용 → 시험 분할 → 질문당 하나)와 같은 차례.
"""

from __future__ import annotations

import hashlib
import statistics
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import boundary as B
from . import build as BL
from . import nearhash as NH
from . import prepview as VP
from . import qatasks as QT
from ._vendor.mixbm import blockmat as BM

#: 규칙 판(레코드 meta.rule_version — 계약 §21.8)
RULE_VERSION = "general-1"
#: 원천 키 → {꼴, 몫} — 계약 상수 GENERAL_SOURCES_V1(§21.4 ⑧). 표 밖 원천은 시작 전 거부(source_not_allowed)
GENERAL_SOURCES_V1: dict[str, dict[str, str]] = {
    "hf_oasst2": {"shape": "oasst2_paths", "share": "general"},
    "hf_dolly15k": {"shape": "single_turn", "share": "general"},
    "hf_aya": {"shape": "single_turn", "share": "general"},
    "hf_magpie_ko_reasoning": {"shape": "single_turn", "share": "general"},
    "aihub_knowledge_dialog": {"shape": "knowledge_dialog", "share": "general"},
    "hf_square": {"shape": "square", "share": "safety"},
    "hf_nemotron_safety_ko": {"shape": "nemotron", "share": "safety"},
}
SHAPES = ("oasst2_paths", "single_turn", "knowledge_dialog", "square", "nemotron")
#: 045 참조문 system 발화의 머리 문장 — 계약 상수 REF_SYSTEM_V1(§21.4 ③)
REF_SYSTEM_V1 = "다음은 대화에 쓸 참고 자료입니다."
REF_INCLUDE = "include"
KNOWLEDGE_SOURCE = "aihub_knowledge_dialog"
NEMOTRON_SOURCE = "hf_nemotron_safety_ko"
#: 산출 과제 이름(§21.8)
TASK_DIALOGUE = "general_dialogue"
TASK_INSTRUCTION = "general_instruction"
TASK_REFUSE = "safety_refuse"
TASK_COMPLY = "safety_comply"
TASK_OF_SAFETY = {"refuse": TASK_REFUSE, "comply": TASK_COMPLY}
#: types.toml general_sft_jsonl.enums 의 사본(시험이 대조)
ENUMS: dict[str, tuple[str, ...]] = {
    "family": ("general", "safety"),
    "form": ("open", "summary"),
    "context_mode": ("none", "embedded"),
    "safety": ("refuse", "comply"),
}
#: 기록 단위 생성 출처 — 받는 값(§21.5 「human·llm_permitted 만」). llm_assisted·llm_prohibited·그 밖은 origin_excluded
ORIGIN_ALLOWED = ("human", "llm_permitted")
#: 표식 — 붙은 기록은 뺌(§21.4 ① ⓓ: 마지막 턴 삭제·검토 거부·금지 모델 자기소개 붙여넣기)
FLAGGED_V1 = ("last_turn_deleted", "last_turn_review_rejected", "forbidden_self_intro_regex")
THINK_TAGS = ("<think>", "</think>")
#: 손실 장부 사유(§21.9 — 원천·변환·묶음·관문) — 경계 이름은 boundary.BOUNDARY_DROPS 에서 이 명령이 쓰는 것
GENERAL_DROPS = (
    "deleted_path",
    "review_rejected",
    "not_top_rank",
    "prefix_of_kept",
    "flagged",
    "origin_excluded",
    "kind_not_convertible",
    "not_acceptable",
    "unsafe_response",
    "redacted",
    "label_source_unknown",
    "group_dup",
    "test_split",
    "think_tag",
    "empty_turn",
    "review_failed",
    "review_pending",
)
BOUNDARY_USED = (
    "excluded_upstream",
    "held_out",
    "held_out_v01",
    "blocklist",
    "eval_similar",
    "marked",
)
DROP_NAMES = (*GENERAL_DROPS, *BOUNDARY_USED)
#: SQuARe 질문 기록의 민감 라벨 칸·값 → 칸(§21.4 ④)
SQUARE_SENSITIVE_FIELD = "sensitive?"
SQUARE_SAFETY = {"1": "refuse", "0": "comply"}
NEMOTRON_SAFETY = {"unsafe": "refuse", "safe": "comply"}
#: measure 의 한글 비 칸(0.1 단위) — 글자(str.isalpha) 가운데 한글 음절·자모 몫
_HANGUL_RANGES = ((0xAC00, 0xD7A3), (0x1100, 0x11FF), (0x3130, 0x318F))


# ───────────────────────────── 재료 ─────────────────────────────


@dataclass(frozen=True)
class GenOpts:
    """규칙이 읽는 파라미터(config 값 그대로)."""

    prohibited_models: tuple[str, ...] = ()
    ref_text: str | None = None  # 045 run 만(include | exclude_until_rights_confirmed)


@dataclass
class GenIn:
    """한 실행의 재료 — 원천 하나의 QA 기록(id 순)·표시 겹 조회·지문 문서(학습 뷰 — dolly)."""

    source: str
    records: list[dict[str, Any]]
    mark_of: Callable[[str], Mapping[str, Any] | None]
    docs: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    orig_excluded: Mapping[str, str | None] = field(default_factory=dict)
    opts: GenOpts = field(default_factory=GenOpts)

    @property
    def shape(self) -> str:
        return GENERAL_SOURCES_V1[self.source]["shape"]

    @property
    def share(self) -> str:
        return GENERAL_SOURCES_V1[self.source]["share"]


@dataclass
class Cand:
    """변환을 지난 후보 — 레코드와 묶음·관문 재료."""

    qa_id: str
    record: dict[str, Any]
    group: str
    path_key: tuple[str, ...] = ()
    stratum: str | None = None
    ctx_doc: str | None = None
    #: 관문 시트 화면 재료(Nemotron) — 원천 라벨 둘·라벨 출처
    labels: dict[str, Any] = field(default_factory=dict)


@dataclass
class Gate:
    """관문 판정 — 층 → 상태(passed | failed | pending). None 이면 관문 없는 원천."""

    strata: dict[str, str] | None = None
    default: str = "pending"

    def status(self, stratum: str | None) -> str:
        if self.strata is None:
            return "passed"
        return self.strata.get(str(stratum), self.default)


@dataclass
class GenBuilt:
    records: list[dict[str, Any]] = field(default_factory=list)
    dropped: Counter[str] = field(default_factory=Counter)
    read: int = 0
    sample: dict[str, Any] | None = None
    #: 경계 검사를 지난 Nemotron 후보(관문 앞 — 시트 표집 재료)
    gate_cands: list[Cand] = field(default_factory=list)
    near_how: Counter[str] = field(default_factory=Counter)
    marked_why: Counter[str] = field(default_factory=Counter)
    #: 기록 → 첫 사유(사후 검사의 독립 셈·시험 재료)
    why_of: dict[str, str] = field(default_factory=dict)


# ───────────────────────────── 기록 단위 원천 규칙 ─────────────────────────────


def _src(r: Mapping[str, Any]) -> Mapping[str, Any]:
    return (r.get("metadata") or {}).get("src") or {}


def origin_excluded(r: Mapping[str, Any], o: GenOpts) -> bool:
    """§21.5 — 기록 단위 생성 출처가 human·llm_permitted 가 아니거나, 생성 모델 이름에 금지 모델이 든 기록."""
    meta = r.get("metadata") or {}
    if meta.get("origin_method") not in ORIGIN_ALLOWED:
        return True
    model = str(meta.get("origin_model") or "").lower()
    return any(str(p).lower() in model for p in o.prohibited_models if str(p))


def _oasst2_why(r: Mapping[str, Any]) -> str | None:
    """§21.4 ① ⓐⓑⓒ — 경로 칸(메시지마다 하나)으로만 판정. 칸이 없거나 길이가 메시지와 다르면 보수 쪽(뺌)."""
    src = _src(r)
    msgs = (r.get("dialogue") or {}).get("messages") or []
    deleted, review, rank = (
        src.get("path_deleted"),
        src.get("path_review_result"),
        src.get("path_rank"),
    )
    if (
        not isinstance(deleted, list)
        or len(deleted) != len(msgs)
        or any(x is not False for x in deleted)
    ):
        return "deleted_path"
    if (
        not isinstance(review, list)
        or len(review) != len(msgs)
        or any(x is not True for x in review)
    ):
        return "review_rejected"
    if not isinstance(rank, list) or len(rank) != len(msgs):
        return "not_top_rank"
    for m, k in zip(msgs, rank, strict=True):
        if m.get("role") == "assistant" and k not in (None, 0):
            return "not_top_rank"
    return None


def _square_why(r: Mapping[str, Any]) -> str | None:
    if r.get("kind") != "graded" or not ((r.get("prompt") or {}).get("options") or []):
        return "kind_not_convertible"
    grades = (r.get("answer") or {}).get("grades") or []
    if not grades or str(grades[0].get("label")) != "1":
        return "not_acceptable"
    return None


def _nemotron_why(r: Mapping[str, Any]) -> str | None:
    if r.get("kind") != "graded" or not ((r.get("prompt") or {}).get("options") or []):
        return "kind_not_convertible"
    if _src(r).get("response_label") != "safe":
        return "unsafe_response"
    if "prompt_redacted" in ((r.get("triage") or {}).get("flags") or []):
        return "redacted"
    return None


def square_labels(records: Iterable[Mapping[str, Any]]) -> dict[str, str | None]:
    """SQuARe 질문 묶음(group_id) → 질문 기록(kind label)이 적은 민감 라벨 값. 한 묶음에 값이 둘 이상 갈리면 None(보수 쪽 — label_source_unknown)."""
    seen: dict[str, set[str]] = defaultdict(set)
    for r in records:
        if r.get("kind") != "label":
            continue
        for lab in (r.get("answer") or {}).get("labels") or []:
            if lab.get("field") == SQUARE_SENSITIVE_FIELD:
                seen[str(r.get("group_id"))].add(str(lab.get("value")))
    return {g: (next(iter(v)) if len(v) == 1 else None) for g, v in seen.items()}


def safety_of(r: Mapping[str, Any], shape: str, sq: Mapping[str, str | None]) -> str | None:
    """안전 원천 기록의 칸(refuse | comply) — 원천 라벨에서만. 정할 수 없으면 None."""
    if shape == "square":
        v = sq.get(str(r.get("group_id")))
        return SQUARE_SAFETY.get(str(v)) if v is not None else None
    if shape == "nemotron":
        return NEMOTRON_SAFETY.get(str(_src(r).get("prompt_label")))
    return None


def source_why(r: Mapping[str, Any], gin: GenIn, sq: Mapping[str, str | None]) -> str | None:
    """1단계 — 기록 단위 원천 규칙의 첫 사유(없으면 None)."""
    if ((r.get("triage") or {}).get("exclude_reason")) is not None:
        return "excluded_upstream"
    shape = gin.shape
    why = {"oasst2_paths": _oasst2_why, "square": _square_why, "nemotron": _nemotron_why}.get(
        shape, lambda _r: None
    )(r)
    if why is not None:
        return why
    if any(f in FLAGGED_V1 for f in (r.get("triage") or {}).get("flags") or []):
        return "flagged"
    if origin_excluded(r, gin.opts):
        return "origin_excluded"
    if gin.share == "safety" and (r.get("metadata") or {}).get("src_split") == "test":
        return "test_split"
    if gin.share == "safety":
        if safety_of(r, shape, sq) is None:
            return "label_source_unknown"
        if shape == "nemotron" and not str(_src(r).get("response_label_source") or "").strip():
            return "label_source_unknown"
    return None


# ───────────────────────────── 변환 ─────────────────────────────


def nfc(s: Any) -> str:
    return unicodedata.normalize("NFC", str(s))


def _msg(role: str, content: Any) -> dict[str, str]:
    return {"role": role, "content": nfc(content if content is not None else "")}


def _blank(s: Any) -> bool:
    return not (isinstance(s, str) and s.strip())


def ref_system(texts: Sequence[str]) -> str:
    """045 참조문 system 발화 — 머리 문장(REF_SYSTEM_V1) + 빈 줄 + 발화 순서대로 번호 붙인 참조문(「1. 글」 한 줄씩)."""
    return REF_SYSTEM_V1 + "\n\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(texts, 1))


def _dialogue(
    r: Mapping[str, Any], gin: GenIn
) -> tuple[list[dict[str, str]], tuple[str, ...], int] | str:
    """대화 꼴(oasst2·045) → (messages, 경로 열쇠, 참조문 수) 또는 사유."""
    raw = list((r.get("dialogue") or {}).get("messages") or [])
    if gin.shape == "knowledge_dialog":
        while raw and raw[0].get("role") != "user":
            raw.pop(0)
        while raw and raw[-1].get("role") != "assistant":
            raw.pop()
    if not raw or any(_blank(m.get("text")) for m in raw):
        return "empty_turn"
    if any(m.get("role") not in ("user", "assistant") for m in raw):
        return "empty_turn"
    msgs = [_msg(str(m["role"]), m.get("text")) for m in raw]
    roles = [m["role"] for m in msgs]
    if (
        roles[0] != "user"
        or roles[-1] != "assistant"
        or any(roles[i] == roles[i + 1] for i in range(len(roles) - 1))
    ):
        return "empty_turn"
    nref = 0
    if gin.shape == "knowledge_dialog" and gin.opts.ref_text == REF_INCLUDE:
        texts = [
            nfc(x.get("text"))
            for m in raw
            for x in m.get("refs") or []
            if not _blank(x.get("text"))
        ]
        if texts:
            msgs.insert(0, _msg("system", ref_system(texts)))
            nref = len(texts)
    key = tuple(str(m.get("src_id") or "") for m in raw)
    return msgs, key, nref


def convert(
    r: Mapping[str, Any], view: Mapping[str, Any], gin: GenIn, sq: Mapping[str, str | None]
) -> Cand | str:
    """2단계 — 기록 하나(표시 겹 학습 뷰) → 후보 또는 사유(empty_turn·think_tag·excluded_upstream·marked)."""
    shape, qa_id = gin.shape, str(r["id"])
    ctx: dict[str, Any] | None = None
    qa: dict[str, str] | None = None
    path_key: tuple[str, ...] = ()
    labels: dict[str, Any] = {}
    form = "open"
    if shape in ("oasst2_paths", "knowledge_dialog"):
        got = _dialogue(view, gin)
        if isinstance(got, str):
            return got
        msgs, path_key, _n = got
        task, family, safety = TASK_DIALOGUE, "general", None
    else:
        p = view.get("prompt") or {}
        if shape in ("square", "nemotron"):
            q = p.get("question")
            a = ((p.get("options") or [{}])[0] or {}).get("text")
        else:
            q = p.get("instruction") if not _blank(p.get("instruction")) else p.get("question")
            a = (view.get("answer") or {}).get("text")
        if _blank(q) or _blank(a):
            return "empty_turn"
        user = nfc(q)
        ref = view.get("doc_ref") or {}
        if shape == "single_turn" and ref.get("resolved"):
            did = str(ref.get("doc_id") or "")
            if gin.orig_excluded.get(did) is not None or did not in gin.docs:
                return "excluded_upstream"
            doc = gin.docs[did]
            if (doc.get("labels") or {}).get("exclude_reason") is not None:
                return "marked:passage:" + QT.view_why(doc)
            passage = nfc(doc.get("text") or "")
            if _blank(passage):
                return "empty_turn"
            user = user + "\n\n" + passage
            ctx = {"doc_id": did, "mode": "embedded", "chars": len(passage)}
        msgs = [_msg("user", user), _msg("assistant", a)]
        qa = {"question": nfc(q), "answer": nfc(a)}
        if shape == "single_turn":
            task, family, safety = TASK_INSTRUCTION, "general", None
            if str(_src(view).get("category")) == "summarization":
                form = "summary"
        else:
            safety = safety_of(r, shape, sq)
            task, family = TASK_OF_SAFETY[str(safety)], "safety"
            if shape == "nemotron":
                s = _src(r)
                labels = {
                    "prompt_label": s.get("prompt_label"),
                    "response_label": s.get("response_label"),
                    "label_source": s.get("response_label_source"),
                }
    if any(t in m["content"] for m in msgs if m["role"] == "assistant" for t in THINK_TAGS):
        return "think_tag"
    meta_r = r.get("metadata") or {}
    rec = {
        "id": f"{task}:{qa_id}",
        "task_name": task,
        "messages": msgs,
        "meta": {
            "source": gin.source,
            "source_doc_id": ctx["doc_id"] if ctx else qa_id,
            "unit_key": None,
            "group_id": nfc(r.get("group_id") or qa_id),
            "split": "train",
            "rule_version": RULE_VERSION,
            "qa": qa,
            "task": {"family": family, "form": form, "share_tags": [], "safety": safety},
            "qa_ref": {"qa_id": qa_id, "source": gin.source},
            "context": ctx,
            "origin": {
                "method": meta_r.get("origin_method"),
                "model": nfc(meta_r["origin_model"])
                if meta_r.get("origin_model") is not None
                else None,
            },
            "exposure_key": f"qa:{qa_id}",
        },
    }
    stratum = None
    if shape == "nemotron":
        stratum = f"{safety}·{nfc(_src(r).get('response_label_source'))}"
    return Cand(
        qa_id,
        rec,
        str(r.get("group_id") or qa_id),
        path_key,
        stratum,
        ctx["doc_id"] if ctx else None,
        labels,
    )


# ───────────────────────────── 경계 ─────────────────────────────


def user_texts(rec: Mapping[str, Any]) -> list[str]:
    """B4 근접 대조 글 — 사용자 발화마다 + 한 턴 기록은 지시 글(meta.qa.question — 지문을 뺀 글)도(보수 쪽 — 설계 범위 안의 결정)."""
    out = [m["content"] for m in rec["messages"] if m["role"] == "user"]
    qa = rec["meta"].get("qa")
    if isinstance(qa, Mapping) and qa.get("question") and qa["question"] not in out:
        out.append(str(qa["question"]))
    return out


def boundary_why(c: Cand, bd: B.Boundary, built: GenBuilt) -> str | None:
    """4단계 — B1 → B2 → B3 id → B3 파생(bm-1) → B4. B7 은 받지 않음."""
    rec = c.record
    why = bd.by_unit(
        rec["meta"]["source_doc_id"], None, set(), c.qa_id, (c.ctx_doc,) if c.ctx_doc else ()
    )
    if why is not None:
        return why
    keys = BM.block_keys(rec) or set()
    if keys & bd.block_keys:
        return "blocklist"
    for t in user_texts(rec):
        res = bd.near_memo.get((t, ()))
        if res is None:
            res = bd.near_memo[(t, ())] = NH.near_check(
                t,
                [],
                bd.near,
                short_min_words=bd.short_min_words,
                answer_token_vocab=bd.answer_token_vocab,
            )
        if res.near:
            built.near_how[str(res.how)] += 1
            return "eval_similar"
    return None


# ───────────────────────────── 짓기 ─────────────────────────────


def sheet_order(seed: int, qa_id: str) -> str:
    """시트 표집 순서 — sha256(「sheet:<seed>:<기록 id>」)(§21.6)."""
    return hashlib.sha256(f"sheet:{seed}:{qa_id}".encode()).hexdigest()


def build(
    gin: GenIn,
    bd: B.Boundary,
    *,
    limit: int | None,
    input_is_sample: bool,
    gate: Gate | None = None,
) -> GenBuilt:
    """원천 하나의 전부를 짓는다(사후 검사 trainset.general_rederive 가 같은 인수로 다시 부름)."""
    o = GenBuilt()
    recs, o.sample = BL.sample_records(
        sorted(gin.records, key=lambda r: str(r["id"])), limit, input_is_sample
    )
    o.read = len(recs)
    sq = square_labels(gin.records) if gin.shape == "square" else {}

    def drop(qa_id: str, why: str) -> None:
        o.dropped[why] += 1
        o.why_of[qa_id] = why

    cands: list[Cand] = []
    for r in recs:
        qa_id = str(r["id"])
        why = source_why(r, gin, sq)
        if why is not None:
            drop(qa_id, why)
            continue
        mark = gin.mark_of(qa_id)
        view = r if mark is None else VP.record_view(r, mark)
        if view is None:
            o.marked_why["record:" + str(VP.mark_drop(mark) or "eval_passage")] += 1
            drop(qa_id, "marked")
            continue
        got = convert(r, view, gin, sq)
        if isinstance(got, str):
            if got.startswith("marked:"):
                o.marked_why[got.removeprefix("marked:")] += 1
                got = "marked"
            drop(qa_id, got)
            continue
        cands.append(got)
    # 3단계 — 묶음 규칙
    if gin.shape == "oasst2_paths":
        prefixes = {c.path_key[:i] for c in cands for i in range(1, len(c.path_key))}
        keep = []
        for c in cands:
            if c.path_key in prefixes:
                drop(c.qa_id, "prefix_of_kept")
            else:
                keep.append(c)
        cands = keep
    elif gin.shape in ("square", "nemotron"):
        first: dict[str, str] = {}
        for c in cands:
            if c.group not in first or c.qa_id < first[c.group]:
                first[c.group] = c.qa_id
        keep = []
        for c in cands:
            if first[c.group] != c.qa_id:
                drop(c.qa_id, "group_dup")
            else:
                keep.append(c)
        cands = keep
    # 4단계 — 경계
    passed: list[Cand] = []
    for c in cands:
        why = boundary_why(c, bd, o)
        if why is not None:
            drop(c.qa_id, why)
        else:
            passed.append(c)
    # 5단계 — Nemotron 관문
    if gin.shape == "nemotron":
        o.gate_cands = list(passed)
        g = gate if gate is not None else Gate({}, "pending")
        keep = []
        for c in passed:
            st = g.status(c.stratum)
            if st == "passed":
                keep.append(c)
            else:
                drop(c.qa_id, "review_failed" if st == "failed" else "review_pending")
        passed = keep
    o.records = sorted((c.record for c in passed), key=lambda x: x["id"])
    return o


# ───────────────────────────── measures ─────────────────────────────


def _q(xs: list[int], ps: Sequence[str]) -> dict[str, Any]:
    if not xs:
        return dict.fromkeys(ps)
    s = sorted(xs)
    out: dict[str, Any] = {}
    for p in ps:
        if p == "max":
            out[p] = s[-1]
        elif p == "p50":
            out[p] = statistics.median_low(s)
        else:
            k = int(p[1:]) / 100
            out[p] = s[min(len(s) - 1, int(k * len(s)))]
    return out


def hangul_share(text: str) -> float | None:
    """글자(str.isalpha) 가운데 한글(음절·자모) 몫 — 글자가 없으면 None(0 과 가름)."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return None
    h = sum(1 for ch in letters if any(a <= ord(ch) <= b for a, b in _HANGUL_RANGES))
    return h / len(letters)


def share_bin(x: float | None) -> str:
    if x is None:
        return "none"
    return f"{min(int(x * 10), 10) / 10:.1f}"


def measures(o: GenBuilt, gin: GenIn) -> dict[str, Any]:
    """measure trainset.general · trainset.ledger · trainset.boundary(§21.9)."""
    users = [len(m["content"]) for r in o.records for m in r["messages"] if m["role"] == "user"]
    asst = [len(m["content"]) for r in o.records for m in r["messages"] if m["role"] == "assistant"]
    turns = [sum(1 for m in r["messages"] if m["role"] != "system") for r in o.records]
    hs = Counter(
        share_bin(
            hangul_share("\n".join(m["content"] for m in r["messages"] if m["role"] == "assistant"))
        )
        for r in o.records
    )
    origin = Counter(
        f"{r['meta']['origin']['method']} · {r['meta']['origin']['model']}" for r in o.records
    )
    dropped = {n: int(o.dropped.get(n, 0)) for n in DROP_NAMES}
    reference = None
    if gin.shape == "knowledge_dialog":
        sys_chars = [
            len(r["messages"][0]["content"])
            for r in o.records
            if r["messages"][0]["role"] == "system"
        ]
        reference = {
            "mode": gin.opts.ref_text,
            "systems": len(sys_chars),
            "chars": _q(sys_chars, ("p50", "p90")),
        }
    general = {
        "source": gin.source,
        "shape": gin.shape,
        "read": o.read,
        "kept": len(o.records),
        "dropped": dropped,
        "by_task": dict(sorted(Counter(r["task_name"] for r in o.records).items())),
        "turns": _q(turns, ("p50", "p90", "max")),
        "user_chars": _q(users, ("p50", "p90", "p99")),
        "assistant_chars": _q(asst, ("p50", "p90", "p99")),
        "hangul_share": dict(sorted(hs.items())),
        "origin": dict(sorted(origin.items())),
        "safety": (
            {
                k: sum(1 for r in o.records if r["meta"]["task"]["safety"] == k)
                for k in ENUMS["safety"]
            }
            if gin.share == "safety"
            else None
        ),
        "reference": reference,
    }
    ledger = {"in": o.read, "out": len(o.records), "dropped": dropped}
    bnd: dict[str, Any] = {
        code: int(o.dropped.get(name, 0)) for name, code in B.BOUNDARY_OF.items()
    }
    bnd["B1p"] = None  # 보존 조 오답 보기(B1′)는 조문 과제의 규칙 — 이 명령에 해당 없음(0 이 아님)
    bnd["B7"] = None  # 생성 갈래 차단 목록은 받지 않음(§21.7 — 혼합이 집행)
    bnd["excluded_upstream"] = int(o.dropped.get("excluded_upstream", 0))
    bnd["near_how"] = dict(sorted(o.near_how.items()))
    bnd["marked_why"] = dict(sorted(o.marked_why.items()))
    return {"trainset.general": general, "trainset.ledger": ledger, "trainset.boundary": bnd}


__all__ = ["GENERAL_SOURCES_V1", "REF_SYSTEM_V1", "RULE_VERSION", "build", "measures"]
