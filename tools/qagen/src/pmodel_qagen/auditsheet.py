# SPDX-License-Identifier: Apache-2.0
"""문답 감사 시트 꼴 훅(엔진 `audit.AuditHooks` — 엔진 설계 §E9.10 (가), 도구 계약 qagen.md §14).

시트 꼴 둘: 지금 꼴 `{id, source, question, answer, chunk_text, form}`(audit9·11·13·15) · 옛 꼴 `{id, task, prompt_seen_by_judge}`(audit4·5 — 판정 프롬프트 안
`<원문>`·`<후보>` 블록, 후보는 「질문: …/정답 구절: …」 또는 「진술: …/정답: …/바꾼 값: …」). 라벨 꼴: `qa-v1`(verdict — 옛 기준, 판정 비교에 안 씀 → defect null) ·
`qa-v2`(strict/soft — D2-0464). 라벨만 있는 판(audit6)은 라벨 줄의 `sheet` 칸으로 앞 판 행에 붙는다(엔진이 함). 새 통과분 추가 라벨 꼴(audit17 — D2-0478 ②)
`{id, source, original, candidate}`(candidate = 옛 후보 블록과 같은 「질문:/진술: …」 글) + 열쇠 `{id, item_id, arms, unit_id}` 은 층위 new_pass, 행 origin.item_id 로 판정 항목에 붙는다.

행의 글(`text`) = 생성 칸 구조 출력의 글 칸(질문 `question` 또는 진술 `statement` — 기준 장부 시도 `text_sha256` 이 이 글의 sha ㉠). 참거짓의 거짓 진술은 판정에
**코드가 바꾼 글**이 들어가므로(GE53) 시트 글이 시도 글과 다를 수 있다 — `text_is_judge_input` 이 그것을 적는다(옛 꼴은 언제나 판정 프롬프트 안 글 = 참).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from ._vendor.pmodel_gen.audit import AuditHooks, parse_list

MODEL_TAGS = {"qwen": "qwen3-5-122b-a10b", "oss": "gpt-oss-120b"}
DEFAULT_GEN_MODEL = "qwen3-5-122b-a10b"
PREFIX_STRATA = (
    ("law:", "law"),
    ("admrul:", "admrule"),
    ("prec:", "precedent"),
    ("md:policecorpus/manual/", "manual"),
    ("md:policecorpus/textbook/", "textbook"),
    ("md:policecorpus/data/pdf/kci/", "kci"),
)
SOURCE_STRATA = {
    "law": "law",
    "admrul": "admrule",
    "precedent": "precedent",
    "police_manual": "manual",
    "police_textbook": "textbook",
    "police_investigation_textbook": "textbook",
    "kci": "kci",
}
_BLOCK = re.compile(r"<(?P<tag>원문|후보)>\n(?P<body>.*?)\n</(?P=tag)>", re.S)
_SPAN = re.compile(r"@(\d+)-(\d+)")
#: 판정 입력 글이 생성 글과 다를 수 있는 꼴(거짓 진술 — 코드가 값을 바꿈)
CHANGED_FORMS = ("truefalse",)


def stratum(chunk_id: str | None, source: str | None) -> str | None:
    cid = chunk_id or ""
    for pre, name in PREFIX_STRATA:
        if cid.startswith(pre):
            return name
    return SOURCE_STRATA.get(source or "")


def pair_models(pair: Any) -> tuple[str | None, str | None]:
    if not pair:
        return None, None
    g, _, j = str(pair).partition("→")
    return MODEL_TAGS.get(g.strip()), MODEL_TAGS.get(j.replace("판정", "").strip())


def layer_of(key: Mapping[str, Any] | None) -> str:
    k = key or {}
    if k.get("item_id") is not None:
        return "new_pass"  # 새 통과분 추가 라벨(열쇠가 판정 항목 id 를 가리킴 — audit17)
    if k.get("layer") is not None:
        return {"accepted": "judge_pass", "c1_rejected": "c1_fail"}.get(str(k["layer"]), "unknown")
    if k.get("outcome") is not None:
        return "judge_pass" if k["outcome"] == "pass" else "judge_fail"
    return "judge_pass"  # audit9·11·13 — 판정 통과분


def _old_candidate(body: str) -> tuple[str, str | None, str | None]:
    """옛 후보 블록 → (글, 정답, 꼴 추정)."""
    vals: dict[str, str] = {}
    for ln in body.splitlines():
        head, sep, rest = ln.partition(": ")
        if sep and head in ("질문", "진술", "정답 구절", "정답") and head not in vals:
            vals[head] = rest
    if "진술" in vals:
        return vals["진술"], vals.get("정답"), "truefalse"
    return vals.get("질문", body), vals.get("정답 구절"), None


def sheet_row(sheet: Mapping[str, Any], key: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if sheet.get("task") not in (None, "qagen"):
        return None
    k = dict(key or {})
    old = "prompt_seen_by_judge" in sheet
    if old:
        blocks = {
            m.group("tag"): m.group("body")
            for m in _BLOCK.finditer(str(sheet["prompt_seen_by_judge"]))
        }
        text, answer, form = _old_candidate(blocks.get("후보", ""))
        source_text, src_name = blocks.get("원문", ""), None
    elif (
        "candidate" in sheet and "original" in sheet
    ):  # 새 통과분 추가 라벨 꼴(audit17) — 판정에 보인 후보 블록 글
        old = True
        text, answer, form = _old_candidate(str(sheet["candidate"]))
        source_text, src_name = str(sheet.get("original") or ""), sheet.get("source")
    else:
        text, answer, form = (
            str(sheet.get("question") or ""),
            sheet.get("answer"),
            sheet.get("form"),
        )
        source_text, src_name = str(sheet.get("chunk_text") or ""), sheet.get("source")
    form = k.get("form") or form
    uid = k.get("unit_key") or k.get("key") or k.get("unit_id")
    uid = str(uid) if uid else None
    chunk = uid.split("@")[0] if uid else None
    m = _SPAN.search(uid or "")
    g, j = pair_models(k.get("pair"))
    return {
        "sheet_id": str(sheet["id"]),
        "text": text,
        "source_text": source_text,
        "chunk_id": chunk,
        "unit_id": uid,
        "source": src_name or k.get("source"),
        "layer": layer_of(k),
        "gen_model": g,
        "judge_model": j,
        "attempt": None,
        "c1_reasons": parse_list(k.get("reasons")) if layer_of(k) == "c1_fail" else [],
        "c2_outcome": k.get("outcome") if k.get("outcome") not in (None, "pass") else None,
        "fields": {
            "form": form,
            "answer_span": {"start": int(m.group(1)), "end": int(m.group(2))} if m else None,
            "answer": answer,
            "old_sheet": old,
        },
        **({"item_id": str(k["item_id"])} if k.get("item_id") else {}),
    }


def scheme_of(label: Mapping[str, Any]) -> str:
    return "qa-v2" if "strict" in label else "qa-v1"


def label_fields(label: Mapping[str, Any], scheme: str) -> tuple[Any, list[str], list[str], str]:
    if scheme == "qa-v2":
        return (
            label.get("strict"),
            parse_list(label.get("strict_reasons")),
            parse_list(label.get("soft")),
            str(label.get("note") or ""),
        )
    return label.get("verdict"), parse_list(label.get("reasons")), [], str(label.get("note") or "")


def record_text(rec: Mapping[str, Any]) -> str | None:
    msgs = rec.get("messages") or []
    c = msgs[0].get("content") if msgs else None
    return str(c) if isinstance(c, str) else None


def record_info(rec: Mapping[str, Any]) -> dict[str, Any]:
    g = ((rec.get("meta") or {}).get("gen")) or {}
    ans = g.get("answer") or {}
    fields: dict[str, Any] = {}
    if g.get("form"):
        fields["form"] = g["form"]
    if ans.get("start") is not None and ans.get("end") is not None:
        fields["answer_span"] = {"start": int(ans["start"]), "end": int(ans["end"])}
    return {"unit_key": g.get("unit_key"), "unit_id": g.get("fact_id"), "fields": fields}


def request(
    row: Mapping[str, Any], fields: Mapping[str, Any], att: Mapping[str, Any] | None
) -> tuple[dict[str, Any] | None, list[str]]:
    """재구성 칸 — 자리 {form, answer_span, stratum}(출처: 열쇠·자리 id → 통과분 레코드) + 시트 글이 판정 입력 글인지.
    참거짓에서 시트 글이 시도 글과 같으면(바꾸기 전 글) False, 다르고 원본 시도가 있으면 True, 옛 꼴(판정 프롬프트 안 글)은 True, 모르면 모자람."""
    src = dict(fields.get("_sources") or {})
    form = fields.get("form")
    slot = {"form": form, "answer_span": fields.get("answer_span"), "stratum": row.get("stratum")}
    missing = [k for k, v in slot.items() if not v]
    tij: bool | None
    if fields.get("old_sheet"):
        tij = True
    elif att is not None:
        tij = att.get("text_sha256") != row.get("text_sha256")
    elif form not in CHANGED_FORMS:
        tij = False
    else:
        tij = None
        missing.append("text_is_judge_input")
    req = {
        "slot": slot,
        "attempt_fields": {
            "attempt": att.get("attempt") if att is not None else row.get("attempt"),
            "answer": fields.get("answer"),
            "text_is_judge_input": tij,
            "c1_reasons": [x["check"] for x in (att or {}).get("c1_failed") or []]
            if att is not None
            else list(row.get("c1_reasons") or []),
        },
        "sources": {
            "form": src.get("form", "sheet"),
            "answer_span": src.get("answer_span", "key"),
            "stratum": "chunk_id",
            "attempt": "units" if att is not None else None,
        },
    }
    return (None if missing else req), missing


HOOKS = AuditHooks(
    sheet_row=sheet_row,
    scheme_of=scheme_of,
    label_fields=label_fields,
    stratum=stratum,
    record_text=record_text,
    record_info=record_info,
    request=request,
    default_gen_model=DEFAULT_GEN_MODEL,
)
