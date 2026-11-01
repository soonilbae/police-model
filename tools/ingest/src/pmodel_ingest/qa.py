"""QA 기록(qa_jsonl) 공통 — 레코드 뼈대·triage·정확 중복·QA census(docs/tools/ingest.md §2.2·§2.6·§5.2).

QA 기록은 원천이 배포한 질문·답·라벨을 **해석하지 않고 구조화**한다. 문자열은 NFC 만 한다(§4.5 — 스팬 text = NFC(원천 답),
공백·문장부호 정리는 prep). 모양의 정본은 types.toml `[types.qa_jsonl]`(enums·kind_shape).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Container
from typing import Any

KINDS = ("free", "summary", "boolean", "choice", "span", "unanswerable", "label", "relation", "preference", "graded",
         "prompt_only", "dialogue")
PARTS = ("question", "answer", "summary", "context", "reference")   # types.toml enums.origin_part
REVIEW_DEFAULT = {"level": "none", "by": "unknown", "coverage": []}   # 원천 항목에 review 가 없을 때(§12.3)
VERIFIABLE = ("boolean", "choice", "span", "unanswerable", "label", "relation", "graded")
CONTEXT_MODES = ("embedded", "ref", "none")
SPLITS = ("train", "val", "test", "none", "unknown")
QA_FLAGS = ("doc_ref_unresolved", "doc_ref_key_mismatch", "instruction_only", "span_relocate_failed", "evidence_unlocated",
            "answer_not_in_options", "answer_missing", "prompt_missing", "split_conflict", "out_of_scope",
            # 계약 판 12(ingest.md §17.3 ⑩·§17.4) — types.toml qa_jsonl.enums.triage_flags 아홉
            "prompt_redacted", "think_truncated", "last_turn_deleted", "last_turn_review_rejected", "forbidden_self_intro_regex",
            "prompt_label_by_model", "response_label_by_model", "response_label_augmented", "label_source_unknown",
            # 계약 판 16(ingest.md §19.12a ⑦, D2-0277) — 표시만
            "output_prefix_unmet", "polarity_undetermined", "empty_message_dropped")
#: exclude_reason 가 여럿 걸리면 이 순서의 첫째 하나(설계 범위 안의 결정 — 원천 결손 → 구조 → 오프셋)
EXCLUDE_ORDER = ("prompt_missing", "answer_missing", "answer_not_in_options", "span_relocate_failed")
KIND_SHAPE: dict[str, tuple[str, ...]] = {   # types.toml [types.qa_jsonl.kind_shape] 사본(개발 시험이 대조)
    "free": ("answer.text",), "summary": ("answer.text",), "boolean": ("answer.label", "answer.polarity"),
    "choice": ("prompt.options", "answer.choice_index", "answer.text"), "span": ("answer.spans", "answer.text"),
    "unanswerable": ("answer.unanswerable",), "label": ("answer.labels",), "relation": ("answer.triples",),
    "preference": ("answer.ranking",), "graded": ("prompt.options", "answer.grades"), "prompt_only": (),
    "dialogue": ("dialogue.messages",),
}


def nfc(x: Any) -> Any:
    """QA 문자열 정규화 = NFC 만(§4.5). 중첩 dict·list 도."""
    if isinstance(x, str):
        return unicodedata.normalize("NFC", x)
    if isinstance(x, dict):
        return {nfc(k): nfc(v) for k, v in x.items()}
    if isinstance(x, list):
        return [nfc(v) for v in x]
    return x


def text_or_none(v: Any) -> str | None:
    """원천 문자열 값 → NFC 문자열, 비었으면(None·공백뿐) None."""
    if v is None:
        return None
    s = unicodedata.normalize("NFC", str(v))
    return s if s.strip() else None


def skeleton(*, source: str, kind: str, subset: str, src_item_id: str, group_id: str, src: dict[str, Any],
             src_split: str, origin_method: str, raw_file_id: str, raw_sha256: str, context_mode: str,
             origin_model: str | None = None) -> dict[str, Any]:
    """prompt·answer 의 키는 kind 와 무관하게 언제나 모두 둔다(값 없음 = null·빈 목록, §8).
    origin_model(계약 판 6) = 파라미터 origin_model 그대로 — origin_method = llm_permitted 일 때만 문자열, 그 밖에는 null."""
    return {
        "id": f"qa:{source}:{src_item_id}",
        "source": source,
        "kind": kind,
        "prompt": {"question": None, "instruction": None, "options": [], "context_mode": context_mode},
        "answer": {"text": None, "label": None, "polarity": None, "choice_index": None, "spans": [],
                   "plausible_spans": [], "labels": [], "triples": [], "ranking": [], "grades": [], "unanswerable": False},
        "evidence": [],
        "doc_ref": None,
        "dialogue": None,
        "review": dict(REVIEW_DEFAULT, coverage=[]),
        "group_id": group_id,
        "metadata": {"subset": subset, "src": nfc(src), "src_split": src_split, "src_item_id": src_item_id,
                     "origin_method": origin_method,
                     "origin_model": nfc(origin_model) if origin_method in ("llm_permitted", "llm_prohibited") else None,
                     "origin_parts": dict.fromkeys(PARTS), "third_party_excerpt": [],
                     "raw_file_id": raw_file_id, "raw_sha256": raw_sha256,
                     "offset_method": None},
        "triage": {"flags": [], "exclude_reason": None, "dup_group": None},
    }


def prompt_exempt(rec: dict[str, Any], excluded_docs: Container[str] = ()) -> bool:
    """질문·지시가 비어도 prompt_missing 이 아닌 기록(§5.2) — 대화(질문이 발화 안에), 그리고 짝 문서를 찾았고 그 문서가 같은 실행
    text 산출물에서 exclude 표시가 없는 label(D2-0113 ① — 분류 대상이 문서). excluded_docs = exclude_reason 이 있는 문서 id."""
    dr = rec.get("doc_ref")
    return rec["kind"] == "dialogue" or (rec["kind"] in ("label", "summary") and isinstance(dr, dict) and dr.get("resolved") is True
                                         and dr.get("doc_id") not in excluded_docs)   # 판 16(D2-0277): 요약도 — 요약 대상이 그 문서, 과제 문장은 derive 가 지음


PREFIX_CUE = re.compile(r"앞에|시작|맨 앞|각각")
QUOTED_PREFIX = re.compile(r"['\"\u201c\u2018](.*?)['\"\u201d\u2019]")


def output_prefix_unmet(output_texts: list[str], response: str | None) -> bool | None:
    """국가기록물 QA 접두 지시(§11.6·§19.12a ⑦) — 출력 조건 글이 따옴표로 접두를 걸면(「답변은 '답변 : '으로 시작하게 해줘」·「답변과 근거 앞에 각각 'A', 'B'」 …)
    답이 첫 따옴표 접두로 시작하지 않으면 True, 지키면 False, 접두 조건이 없으면 None. 비교는 답의 앞 공백과 접두의 앞뒤 공백을 뗀 뒤(스캔 기준선 1,853/11,435 와 같은 규칙).
    표시만 한다(`output_prefix_unmet` 표식) — 거를지는 하류."""
    for t in output_texts:
        if not PREFIX_CUE.search(t or ""):   # 접두 조건 단서가 없는 글(말투·과제·질문 글 속 따옴표)은 건너뜀 — 어느 글 목록을 줘도 같은 뜻
            continue
        m = QUOTED_PREFIX.search(t or "")
        if m:
            return not unicodedata.normalize("NFC", response or "").lstrip().startswith(unicodedata.normalize("NFC", m.group(1)).strip())
    return None


def finish(rec: dict[str, Any], flags: set[str], methods: list[str]) -> dict[str, Any]:
    """flags → triage(정렬·exclude_reason 하나), offset_method(오프셋이 하나라도 있으면: searched 가 하나라도 있으면 searched,
    아니면 mapped — 가장 약한 방법을 기록. 하나도 없으면 null)."""
    fl = sorted(set(flags))
    rec["triage"]["flags"] = fl
    rec["triage"]["exclude_reason"] = next((r for r in EXCLUDE_ORDER if r in fl), None)
    rec["metadata"]["offset_method"] = ("searched" if "searched" in methods else "mapped") if methods else None
    return rec


def _present(v: Any) -> bool:
    return not (v is None or v == [] or (isinstance(v, str) and not v.strip()))


def origin_parts_for(rec: dict[str, Any], origin_method: str | None, origin_parts: dict[str, Any] | None
                     ) -> dict[str, str | None]:
    """§12.1 구성요소 채우기 — 값 = origin_parts[k] 또는 원천 origin_method, 그 기록에 그 구성요소의 값이 없으면 null.
    exclude_reason 과 무관(제외 기록도 있는 구성요소는 채움). postcheck ingest.origin_parts_rule 이 같은 함수로 다시 셈."""
    op = origin_parts or {}
    kind, p, a, dr = rec["kind"], rec["prompt"], rec["answer"], rec.get("doc_ref")
    msgs = (rec.get("dialogue") or {}).get("messages") or []
    roles = {m.get("role") for m in msgs}
    refs = [rf for m in msgs for rf in (m.get("refs") or [])]
    answer_fields = [f.split(".", 1)[1] for f in KIND_SHAPE.get(kind, ()) if f.startswith("answer.")]
    has = {
        "question": _present(p.get("question")) or _present(p.get("instruction")) or (kind == "dialogue" and "user" in roles),
        "answer": kind != "summary" and (any(_present(a.get(f)) for f in answer_fields)
                                         or (kind == "dialogue" and "assistant" in roles)),
        "summary": kind == "summary" and _present(a.get("text")),
        "context": bool(dr and dr.get("resolved") is True) or any(_present(r.get("doc_id")) for r in refs),
        "reference": any(_present(r.get("text")) for r in refs),
    }
    return {k: (op.get(k) or origin_method) if has[k] else None for k in PARTS}


def apply_origin(rec: dict[str, Any], *, origin_method: str | None, origin_parts: dict[str, Any] | None,
                 review: dict[str, Any] | None, third_party: list[str], third_party_docs: bool = False) -> dict[str, Any]:
    """판 7 키를 채운다: metadata.origin_parts·third_party_excerpt(파라미터 목록 중 그 기록에 있는 구성요소), review(원천 항목 값
    그대로 — 없으면 REVIEW_DEFAULT), refs[].third_party(text 참조는 reference ∈ 목록, doc_id 참조는 그 문서의 표지 = context ∈ 목록)."""
    parts = origin_parts_for(rec, origin_method, origin_parts)
    rec["metadata"]["origin_parts"] = parts
    rec["metadata"]["third_party_excerpt"] = [x for x in third_party if parts.get(x) is not None]
    rec["review"] = nfc(dict(review)) if review else dict(REVIEW_DEFAULT, coverage=[])
    for m in (rec.get("dialogue") or {}).get("messages") or []:
        for rf in m.get("refs") or []:
            rf["third_party"] = ("reference" in third_party) if _present(rf.get("text")) else third_party_docs
    return rec


def _get(rec: dict[str, Any], path: str) -> Any:
    a, b = path.split(".")
    return rec[a][b]


def dup_key(rec: dict[str, Any]) -> str | None:
    """§5.2 dup_group 재료: kind + 공백 정규화한 질문·지시 + kind 의 필수 answer 필드(정렬 키 JSON) + 지문 문서 id(+ graded 는 후보 본문).
    kind = dialogue 는 메시지마다 (role, NFC text) 를 원천 순서로 이은 것(§12.1 「대화 기록의 중복·묶음 키」)."""
    if rec["kind"] == "dialogue":
        msgs = [[m.get("role"), unicodedata.normalize("NFC", m.get("text") or "")]
                for m in (rec.get("dialogue") or {}).get("messages") or []]
        body = json.dumps(msgs, ensure_ascii=False, separators=(",", ":"))
        return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
    p = rec["prompt"]
    q = " ".join(str(p.get("question") or "").split())
    ins = " ".join(str(p.get("instruction") or "").split())
    ans = {f: _get(rec, f) for f in KIND_SHAPE.get(rec["kind"], ()) if f.startswith("answer.")}
    doc = (rec.get("doc_ref") or {}).get("doc_id")
    parts: list[Any] = [rec["kind"], q, ins, ans, doc]
    if rec["kind"] == "graded":   # 계약 판 10(§15.3): 후보(응답) 본문을 src_pos 순으로, 공백 정규화 — 질문·등급이 같아도 응답이 다르면 다른 묶음
        opts = sorted(p.get("options") or [], key=lambda o: o.get("src_pos") if isinstance(o.get("src_pos"), int) else -1)
        parts.append([" ".join(unicodedata.normalize("NFC", str(o.get("text") or "")).split()) for o in opts])
    body = json.dumps(parts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def pct(values: list[int]) -> dict[str, int]:
    """{p50, p90, max} — 가장 가까운 순위(nearest-rank) 분위. 값이 없으면 세 값 모두 0(§2.6)."""
    if not values:
        return {"p50": 0, "p90": 0, "max": 0}
    v = sorted(values)

    def at(q: float) -> int:
        return v[max(0, math.ceil(q * len(v)) - 1)]

    return {"p50": at(0.5), "p90": at(0.9), "max": v[-1]}


def cardinality(values: list[Any]) -> dict[str, Any]:
    """{n_unique, top_ratio} — 값이 없으면 {0, 0.0}. top_ratio 는 소수 넷째 자리."""
    vals = [json.dumps(x, ensure_ascii=False, sort_keys=True) if not isinstance(x, str) else x for x in values
            if x is not None and x != ""]
    if not vals:
        return {"n_unique": 0, "top_ratio": 0.0}
    c = Counter(vals)
    return {"n_unique": len(c), "top_ratio": round(c.most_common(1)[0][1] / len(vals), 4)}
