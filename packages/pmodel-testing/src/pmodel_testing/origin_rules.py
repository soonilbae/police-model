# SPDX-License-Identifier: Apache-2.0
"""생산자 규칙의 독립 오라클 — 계약 판 7(docs/tools/ingest.md §12.1·§12.2·§12.4·§12.5·§12.6) 문안에서 따로 짰다.

qa_oracle(타입 검사 — 모양만)과 달리 생산자가 받은 파라미터(원천 항목 값)를 알아야 셀 수 있는 규칙이다:
- 구성요소 채우기(`ingest.origin_parts_rule` 의 뜻, §12.1) · 문서 쪽 생성 출처(§12.1 text_jsonl 선택 키)
- provenance 유도(`ingest.provenance_derivation` 의 뜻, §12.2)
- 손실 장부 보존식(`ingest.ledger_closure` 의 ①②, §12.5)
- 표본 고르기(§12.4)·원천 목록 digest(§12.6)
제품 코드(tools/*/src)를 import 하지 않는다.
"""

from __future__ import annotations

import hashlib
import math
import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any

PARTS = ("question", "answer", "summary", "context", "reference")
REVIEW_DEFAULT = {"level": "none", "by": "unknown", "coverage": []}  # §12.3 「review 가 없으면」


def _has(v: Any) -> bool:
    """「값이 있음」 = null·빈 문자열(공백뿐 포함)·빈 목록이 아님(0·False 는 값) — qa_oracle._empty 와 같은 뜻."""
    return not (v is None or v == [] or (isinstance(v, str) and not v.strip()))


def _messages(rec: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    dl = rec.get("dialogue")
    return list(dl.get("messages", [])) if isinstance(dl, Mapping) else []


def _refs(rec: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [rf for m in _messages(rec) for rf in (m.get("refs") or [])]


def expected_origin_parts(
    rec: Mapping[str, Any], params: Mapping[str, Any], kind_shape: Mapping[str, list[str]]
) -> dict[str, str | None]:
    """§12.1 「구성요소 채우기 규칙」 — 기본값은 원천 origin_method, 판정은 「그 기록에 그 구성요소의 값이 있나」."""
    om = params.get("origin_method")
    op = params.get("origin_parts") or {}
    kind = rec.get("kind")
    p, a, dr = rec.get("prompt") or {}, rec.get("answer") or {}, rec.get("doc_ref")
    msgs = _messages(rec)
    roles = {m.get("role") for m in msgs}
    answer_fields = [
        f.split(".", 1)[1] for f in kind_shape.get(kind, []) if f.startswith("answer.")
    ]
    has = {
        "question": _has(p.get("question"))
        or _has(p.get("instruction"))
        or (kind == "dialogue" and "user" in roles),
        "answer": kind != "summary"
        and (
            any(_has(a.get(f)) for f in answer_fields)
            or (kind == "dialogue" and "assistant" in roles)
        ),
        # [해석] 요약 구성요소의 「값」 = answer.text(kind_shape summary 의 필드)
        "summary": kind == "summary" and _has(a.get("text")),
        "context": (isinstance(dr, Mapping) and dr.get("resolved") is True)
        or any(_has(r.get("doc_id")) for r in _refs(rec)),
        "reference": any(_has(r.get("text")) for r in _refs(rec)),
    }
    return {k: (op.get(k) or om) if has[k] else None for k in PARTS}


def expected_third_party_excerpt(parts: Mapping[str, Any], params: Mapping[str, Any]) -> list[str]:
    """[해석] 기록의 third_party_excerpt = 파라미터 목록 중 그 기록에 있는 구성요소(origin_parts 가 null 이 아닌 것) —
    qa.origin_review_shape 가 「그 이름의 origin_parts 값이 null 이 아님」을 요구하므로 없는 구성요소 이름은 실을 수 없음."""
    return [x for x in (params.get("third_party_excerpt") or []) if parts.get(x) is not None]


def origin_parts_rule_problems(
    recs: Iterable[Mapping[str, Any]],
    params: Mapping[str, Any],
    kind_shape: Mapping[str, list[str]],
    docs: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[str]:
    """`ingest.origin_parts_rule` 의 뜻 — 파라미터와 기록만으로 다시 셈(+ refs[].third_party 는 문서 표지를 봄)."""
    probs: list[str] = []
    tpe = set(params.get("third_party_excerpt") or [])
    review = params.get("review") or REVIEW_DEFAULT
    for r in recs:
        m = r.get("metadata") or {}
        want = expected_origin_parts(r, params, kind_shape)
        if m.get("origin_parts") != want:
            probs.append(f"{r.get('id')}: origin_parts {m.get('origin_parts')} ≠ 규칙 {want}")
        wt = expected_third_party_excerpt(want, params)
        if m.get("third_party_excerpt") != wt:
            probs.append(
                f"{r.get('id')}: third_party_excerpt {m.get('third_party_excerpt')} ≠ {wt}"
            )
        if r.get("review") != review:
            probs.append(f"{r.get('id')}: review {r.get('review')} ≠ 원천 항목 값 {review}")
        if m.get("origin_method") != params.get("origin_method"):
            probs.append(
                f"{r.get('id')}: origin_method {m.get('origin_method')!r} ≠ 원천 항목 값 {params.get('origin_method')!r}"
            )
        for rf in _refs(r):
            if _has(rf.get("text")):
                exp = "reference" in tpe
            else:
                d = (docs or {}).get(rf.get("doc_id")) or {}
                exp = bool((d.get("metadata") or {}).get("third_party_document", False))
            if rf.get("third_party") is not exp:
                probs.append(
                    f"{r.get('id')}: refs({rf.get('src_field')}).third_party={rf.get('third_party')!r} ≠ {exp}"
                )
    return probs


def expected_doc_origin(doc: Mapping[str, Any], params: Mapping[str, Any]) -> str | None:
    """§12.1 text_jsonl metadata.origin_method — (레코드 단위 값은 4b 밖) qa_context 면 origin_parts.context → 원천 origin_method.
    원천 항목에 둘 다 없으면 None(키를 적지 않음)."""
    om = params.get("origin_method")
    ctx = (params.get("origin_parts") or {}).get("context")
    if (doc.get("metadata") or {}).get("doc_role") == "qa_context" and ctx:
        return ctx
    return om


def doc_origin_problems(docs: Iterable[Mapping[str, Any]], params: Mapping[str, Any]) -> list[str]:
    probs: list[str] = []
    tp_ctx = "context" in (params.get("third_party_excerpt") or [])
    for d in docs:
        meta = d.get("metadata") or {}
        want = expected_doc_origin(d, params)
        if want is None:
            if "origin_method" in meta:
                probs.append(
                    f"{d.get('id')}: 원천에 origin_method 가 없는데 metadata.origin_method={meta['origin_method']!r}"
                )
        elif meta.get("origin_method") != want:
            probs.append(
                f"{d.get('id')}: metadata.origin_method={meta.get('origin_method')!r} ≠ {want!r}"
            )
        if want == "llm_permitted" and meta.get("origin_model") != params.get("origin_model"):
            probs.append(
                f"{d.get('id')}: metadata.origin_model={meta.get('origin_model')!r} ≠ {params.get('origin_model')!r}"
            )
        want_tp = meta.get("doc_role") == "qa_context" and tp_ctx
        if bool(meta.get("third_party_document", False)) != want_tp:
            probs.append(
                f"{d.get('id')}: third_party_document={meta.get('third_party_document')!r} ≠ {want_tp}"
            )
        if not want_tp and "third_party_document" in meta:
            probs.append(
                f"{d.get('id')}: third_party_document 를 적지 않아야 함(그 밖에는 적지 않음)"
            )
    return probs


def derive_provenance(units: Iterable[Mapping[str, Any]], *, default: str | None, qa: bool) -> str:
    """§12.2 — exclude_reason 이 null 인 기록·문서의 생성 출처(키 없으면 human)가 모두 같으면 그 값, 다르면 mixed.
    0 개면 파라미터 origin_method(없으면 human). 문서의 제외 = metadata.triage.exclude_reason."""
    seen: set[str] = set()
    for u in units:
        m = u.get("metadata") or {}
        er = (
            (u.get("triage") or {}).get("exclude_reason")
            if qa
            else (m.get("triage") or {}).get("exclude_reason")
        )
        if er is not None:
            continue
        seen.add(m.get("origin_method") or "human")
    if not seen:
        return default or "human"
    return next(iter(seen)) if len(seen) == 1 else "mixed"


# ── 손실 장부(§12.5) ─────────────────────────────────────────────────────────
LEDGER_KEYS = (
    "files_located",
    "files_sampled_out",
    "files_registered",
    "files_excluded",
    "files_read",
    "records_read",
    "records_excluded",
    "records_emitted",
    "records_without_output",
    "units_emitted",
)
RECORD_EXCLUDE_REASONS = (
    "parse_error",
    "response_stub",
    "noncurrent_version",
    "out_of_scope",
    "register_only",
    "register_only_language",  # 판 10(ingest.md §15.2·§12.5) — 언어 허용 목록 밖이라 등록만 한 레코드
    "duplicate_record",  # 판 14(ingest.md §19.2) — 재배열 판과 글이 같은 구매도서 문단(text 쪽만 값)
    "declared",  # 판 15(ingest.md §21.1) — 레시피가 선언한 기록 제외(text·qa 가 그 수)
)


def ledger_problems(led: Any) -> list[str]:
    """`ingest.ledger` 모양과 보존식 ①② — 「없음」(키 없음·null)은 0 으로 세지 않는다."""
    if not isinstance(led, Mapping):
        return [f"ingest.ledger 가 객체가 아님: {led!r}"]
    p = [f"키 {k} 없음" for k in LEDGER_KEYS if k not in led]
    if p:
        return p
    ints = (
        "files_located",
        "files_sampled_out",
        "files_registered",
        "files_read",
        "records_read",
        "records_emitted",
        "records_without_output",
    )
    p += [
        f"{k}={led[k]!r} 가 0 이상 int 가 아님"
        for k in ints
        if not (isinstance(led[k], int) and not isinstance(led[k], bool) and led[k] >= 0)
    ]
    for k in ("files_excluded", "records_excluded"):
        if not (
            isinstance(led[k], Mapping)
            and all(isinstance(v, int) and v >= 0 for v in led[k].values())
        ):
            p.append(f"{k} 가 {{사유: n}} 이 아님: {led[k]!r}")
    if p:
        return p
    p += [
        f"files_excluded 사유 {k!r} — 판 7 은 junk_file 하나"
        for k in led["files_excluded"]
        if k != "junk_file"
    ]
    p += [
        f"records_excluded 사유 {k!r} 닫힌 목록 밖"
        for k in led["records_excluded"]
        if k not in RECORD_EXCLUDE_REASONS
    ]
    ue = led["units_emitted"]
    if not (isinstance(ue, Mapping) and set(ue) <= {"documents", "qa_records"}):
        p.append(f"units_emitted 모양 {ue!r}")
    if led["files_located"] != led["files_sampled_out"] + led["files_registered"]:
        p.append(
            f"① files_located {led['files_located']} ≠ sampled_out {led['files_sampled_out']} + registered {led['files_registered']}"
        )
    if led["files_registered"] != sum(led["files_excluded"].values()) + led["files_read"]:
        p.append(
            f"① files_registered {led['files_registered']} ≠ Σexcluded {sum(led['files_excluded'].values())} + read {led['files_read']}"
        )
    rhs = (
        sum(led["records_excluded"].values())
        + led["records_emitted"]
        + led["records_without_output"]
    )
    if led["records_read"] != rhs:
        p.append(
            f"② records_read {led['records_read']} ≠ Σexcluded + emitted + without_output = {rhs}"
        )
    return p


# ── 표본 고르기(§12.4)·원천 목록 digest(§12.6) ──────────────────────────────
def nfc(path: str) -> str:
    return unicodedata.normalize("NFC", path)


def sample_order(rel_paths: Iterable[str]) -> list[str]:
    """NFC 상대경로의 sha256(UTF-8) 오름차순."""
    return sorted(
        (nfc(p) for p in rel_paths), key=lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()
    )


def sample_pick(rel_paths: Iterable[str], sample: Mapping[str, Any]) -> list[str]:
    order = sample_order(rel_paths)
    if "files" in sample:
        n = int(sample["files"])
    else:
        n = max(1, math.ceil(float(sample["fraction"]) * len(order)))
    return order[:n]


def inventory_digest(rows: Iterable[tuple[str, int]]) -> str:
    """§12.6 digest = NFC 상대경로 순으로 "<path>\\t<size>\\n" 을 이어 쓴 UTF-8 의 sha256(접두 sha256: 은 manifest 쪽 꼴)."""
    body = "".join(f"{p}\t{s}\n" for p, s in sorted((nfc(p), s) for p, s in rows))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()
