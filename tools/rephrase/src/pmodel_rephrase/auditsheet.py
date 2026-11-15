# SPDX-License-Identifier: Apache-2.0
"""다르게쓰기 감사 시트 꼴 훅(엔진 `audit.AuditHooks` — 엔진 설계 §E9.10 (가), 도구 계약 §14.6).

시트 꼴 넷: 지금 꼴 `{id, source, original, rewrite, style, audience}`(audit10·12·14) · 옛 꼴 `{id, task, prompt_seen_by_judge}`(audit4·5·7 — 판정 프롬프트 안
`<원문>`·`<후보>` 블록) · C1 탈락 꼴 `{id, style, source(=원문 글), candidate}`(audit8) · 새 통과분 추가 라벨 꼴 `{id, source(=원천 이름), original, candidate}` + 열쇠
`{id, item_id, arms, unit_id}`(audit16 — D2-0478 ②, 층위 new_pass, 행 origin.item_id 로 판정 항목에 붙음). 라벨 꼴: `rp-v1`(verdict pass|fail — 옛 판) · `rp-v2`(verdict ok|fail + notes) ·
`rp-v1b`(defective|acceptable).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from ._vendor.pmodel_gen.audit import AuditHooks, parse_list

#: 열쇠 `pair` 의 모델 표지 → 등록부 이름(감사 당시 두 모델 — D2-0453)
MODEL_TAGS = {"qwen": "qwen3-5-122b-a10b", "oss": "gpt-oss-120b"}
DEFAULT_GEN_MODEL = "qwen3-5-122b-a10b"  # 설계 §E9.10 (가) 구성표 「생성 갈래」 — 열쇠에 짝이 없는 판은 모두 Qwen 생성
#: 조각 id 앞머리 → 파일럿 원천 갈래(rptypes.STRATA 어휘 — 파일럿 조각의 metadata.chunk.pilot.stratum 과 같음 ㉠ pilot-chunks 8848a1dc)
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
_STYLE = re.compile(r"^문체: *(\S+)", re.M)
_PIECE = re.compile(r"~r\d+$")


def stratum(chunk_id: str | None, source: str | None) -> str | None:
    cid = chunk_id or ""
    for pre, name in PREFIX_STRATA:
        if cid.startswith(pre):
            return name
    return SOURCE_STRATA.get(source or "")


def pair_models(pair: Any) -> tuple[str | None, str | None]:
    """열쇠 `pair`(예 「qwen→oss판정」) → (생성 모델, 판정 모델)."""
    if not pair:
        return None, None
    g, _, j = str(pair).partition("→")
    j = j.replace("판정", "")
    return MODEL_TAGS.get(g.strip()), MODEL_TAGS.get(j.strip())


def layer_of(key: Mapping[str, Any] | None) -> str:
    k = key or {}
    if k.get("item_id") is not None:
        return "new_pass"  # 새 통과분 추가 라벨(열쇠가 판정 항목 id 를 가리킴 — audit16)
    if k.get("layer") is not None:
        return {"accepted": "judge_pass", "c1_rejected": "c1_fail"}.get(str(k["layer"]), "unknown")
    if k.get("outcome") is not None:
        return "judge_pass" if k["outcome"] == "pass" else "judge_fail"
    if k.get("c1_failed") is not None:
        return "c1_fail"
    return "judge_pass"  # audit7·10·12 — 판정 통과분(설계 (가) 구성표)


def _int(v: Any) -> int | None:
    try:
        return int(v) if v is not None and str(v) not in ("", "None") else None
    except ValueError:
        return None


def sheet_row(sheet: Mapping[str, Any], key: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if sheet.get("task") not in (None, "rephrase"):
        return None
    k = dict(key or {})
    style = audience = src_name = None
    if "prompt_seen_by_judge" in sheet:
        blocks = {
            m.group("tag"): m.group("body")
            for m in _BLOCK.finditer(str(sheet["prompt_seen_by_judge"]))
        }
        text, source_text = blocks.get("후보", ""), blocks.get("원문", "")
        m = _STYLE.search(str(sheet["prompt_seen_by_judge"]))
        style = m.group(1) if m else None
    elif (
        "candidate" in sheet and "original" in sheet
    ):  # 새 통과분 추가 라벨 꼴(audit16) — source 는 원천 이름
        text, source_text = str(sheet["candidate"]), str(sheet.get("original") or "")
        src_name = sheet.get("source")
    elif "candidate" in sheet:
        text, source_text = str(sheet["candidate"]), str(sheet.get("source") or "")
        style = sheet.get("style")
    else:
        text, source_text = str(sheet.get("rewrite") or ""), str(sheet.get("original") or "")
        style, audience, src_name = sheet.get("style"), sheet.get("audience"), sheet.get("source")
    style = style or k.get("style")
    piece = k.get("piece_id") or k.get("piece")
    uid = _PIECE.sub("", str(piece)) if piece else (str(k["unit_id"]) if k.get("unit_id") else None)
    g, j = pair_models(k.get("pair"))
    c1 = parse_list(k.get("c1_failed")) or (
        parse_list(k.get("reasons")) if layer_of(k) == "c1_fail" else []
    )
    return {
        "sheet_id": str(sheet["id"]),
        "text": text,
        "source_text": source_text,
        "chunk_id": uid,
        "unit_id": uid,
        "source": src_name,
        "layer": layer_of(k),
        "gen_model": g,
        "judge_model": j,
        "attempt": _int(k.get("attempt")),
        "c1_reasons": c1,
        "c2_outcome": k.get("outcome") if k.get("outcome") not in (None, "pass") else None,
        "fields": {"style": style, "audience": audience},
        **({"item_id": str(k["item_id"])} if k.get("item_id") else {}),
    }


def scheme_of(label: Mapping[str, Any]) -> str:
    v = str(label.get("verdict"))
    if v in ("defective", "acceptable"):
        return "rp-v1b"
    if v == "ok" or "notes" in label:
        return "rp-v2"
    return "rp-v1"


def label_fields(label: Mapping[str, Any], scheme: str) -> tuple[Any, list[str], list[str], str]:
    del scheme
    return (
        label.get("verdict"),
        parse_list(label.get("reasons")),
        parse_list(label.get("notes")),
        str(label.get("note") or ""),
    )


def record_text(rec: Mapping[str, Any]) -> str | None:
    t = rec.get("text")
    return str(t) if isinstance(t, str) else None


def record_info(rec: Mapping[str, Any]) -> dict[str, Any]:
    g = ((rec.get("metadata") or {}).get("gen")) or {}
    return {
        "unit_key": g.get("unit_key"),
        "unit_id": g.get("unit_id"),
        "fields": {k: g.get(k) for k in ("style", "audience") if g.get(k) is not None},
    }


def reassign(unit_id: str, stratum: str, params: Mapping[str, Any]) -> tuple[str, str] | None:
    """원본 run 파라미터로 변종 0 의 (문체, 독자)를 다시 계산(`rpreq.assign` — 생성 때와 같은 식). 파라미터가 모자라면 None."""
    from .rpreq import assign  # noqa: PLC0415 — 요청 쪽 모듈은 이 훅이 부를 때만 읽음
    from .rptypes import LEGAL_STRATA  # noqa: PLC0415

    auds = params.get("audiences")
    styles = (params.get("styles_by_stratum") or {}).get(stratum) or params.get("styles")
    if not auds or not styles or params.get("seed") is None:
        return None
    return assign(
        unit_id,
        int(params["seed"]),
        legal=stratum in LEGAL_STRATA,
        styles=list(styles),
        audiences=list(auds),
    )


def request(
    row: Mapping[str, Any], fields: Mapping[str, Any], att: Mapping[str, Any] | None
) -> tuple[dict[str, Any] | None, list[str]]:
    """재구성 칸 — 문체·독자(출처: 통과분 레코드 → 시트·열쇠 → 배정 재계산). 재계산은 원본 run 의 resolved_config(시드·문체·독자 목록)로
    `rpreq.assign` 을 다시 부르고, 시트에 문체가 있으면 그것과 같을 때만 믿는다(다르면 그 행은 모자람)."""
    src = dict(fields.get("_sources") or {})
    axes = {
        k: (fields.get(k) if fields.get(k) not in ("None", "") else None)
        for k in ("style", "audience")
    }
    op = fields.get("_origin_params") or {}
    if not all(axes.values()) and op and row.get("stratum") and row.get("unit_id"):
        got = reassign(str(row["unit_id"]), str(row["stratum"]), op)
        if got is not None and (axes["style"] is None or axes["style"] == got[0]):
            for k, v in zip(("style", "audience"), got, strict=True):
                if axes[k] is None:
                    axes[k] = v
                    src[k] = "reassign"
    missing = [k for k, v in axes.items() if not v]
    attempt = att.get("attempt") if att is not None else row.get("attempt")
    req = {
        "axes": axes,
        "attempt_fields": {
            "attempt": attempt,
            "c1_reasons": [x["check"] for x in (att or {}).get("c1_failed") or []]
            if att is not None
            else list(row.get("c1_reasons") or []),
        },
        "sources": {
            **{k: src.get(k, "sheet") for k, v in axes.items() if v},
            "attempt": "units" if att is not None else ("key" if attempt is not None else None),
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
