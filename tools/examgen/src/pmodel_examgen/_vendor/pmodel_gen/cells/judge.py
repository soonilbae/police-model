# vendored from: packages/pmodel-gen/src/pmodel_gen/cells/judge.py
# sha256: 315383ef66861755e34fe1a25491af95fa8ff46348405e1b7a81b7f83e5e43d6
# SPDX-License-Identifier: Apache-2.0
"""판정 칸 계약 상수(샘플링)와 판정 결과 점검(§E3.2 `judge`)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..quotes import snap_judge_quotes, verify_quote

if TYPE_CHECKING:
    from ..flow import C1Result


JUDGE_SAMPLING = {
    "temperature": 0,
    "top_p": 1,
    "max_tokens": 2048,
}  # 2026-11-12 1024 → 2048: 판정 답이 인용 여럿으로 잘림(파일럿)
#: 판정 점검표·이유 코드 목록은 생성기 묶음 `checklists/judge.yaml` 이 정본이다(단계 2 — 엔진이 생성기 고유 자료를 갖지 않음, 엔진 설계 §E2.4).


C1_SUMMARY_MAX = 700


def c1_summary_text(
    c1: C1Result | None, labels: Mapping[str, str], *, limit: int = C1_SUMMARY_MAX
) -> str:
    """기계(결정적) 1차 검사 결과를 판정 사용자 메시지에 넣을 쉬운 한국어 몇 줄로(판 2.4 — get_c1_results 도구 호출을 없앰).
    labels = 검사 id → 쉬운 이름(없는 id 는 건너뜀: 형식 검사 c1.* 는 통과한 글만 판정에 오므로 나열하지 않음). c1 이 None 이면 「결과 없음」."""
    if c1 is None:
        return "기계 1차 검사 결과가 없습니다 — 뜻 보존과 한국어 자연스러움을 모두 직접 보십시오."
    ok = [labels[k] for k, v in c1.checks.items() if v == "pass" and k in labels]
    skip = [labels[k] for k, v in c1.checks.items() if v == "skip" and k in labels]
    bad = [labels.get(f["check"], f["check"]) for f in c1.failed]
    lines = []
    if ok:
        lines.append("통과: " + "·".join(ok))
    if skip:
        lines.append("해당 없음(원문에 대상이 없거나 꺼 둠): " + "·".join(skip))
    if bad:
        lines.append("탈락: " + "·".join(bad))
    lines.extend(f"참고(기록만): {n}" for n in c1.notes)
    head = "기계 1차 검사(결정적, 이미 본 것 — 다시 세지 말고 뜻 보존에 집중)"
    text = head + "\n" + "\n".join(f"- {ln}" for ln in lines) if lines else head
    return text if len(text) <= limit else text[: limit - 1] + "…"


@dataclass
class JudgeResult:
    verdict: str | None
    reasons: list[str]
    quotes: list[dict[str, Any]]
    quotes_ok: bool
    outcome: str  # pass | fail | c2.parse | c2.quote_missing | c2.no_quote | c2.judge_incomplete
    #: 판 2.5 점검 목록 — 판정이 낸 [{item, ok}](없으면 None). ok=false 가 하나라도 있는데 verdict=pass 면 코드가 fail(이유 other)로 내리고 `checklist_override` 를 켬
    checklist: list[dict[str, Any]] | None = None
    checklist_override: bool = False


def check_judge(
    structured: Mapping[str, Any] | None,
    source: str,
    reasons_enum: Iterable[str],
    *,
    status: str = "ok",
    checklist_items: Iterable[str] | None = None,
) -> JudgeResult:
    """최종 판정을 코드가 다시 대조(생성 공통 §G6.2 ⑤) — pass 여도 인용이 원문에 없거나 비면 탈락.
    판 2.5: 판정이 `checklist: [{item, ok}]`(고정 점검 목록)를 냈으면 꼴을 검사하고(`checklist_items` 가 주어지면 항목 이름이 목록 안이고 하나도 빠지지 않았는지도), ok=false 가 하나라도 있는데 verdict=pass 이면
    pass 로 두지 않고 fail(이유 `other`)로 내린다 — 「한 항목이라도 어긋나면 fail」을 판정의 말이 아니라 코드가 지킴. 없으면(옛 기록·점검 목록 없는 판정) 이전 동작 그대로."""
    if status in ("call_limit", "no_structured") or structured is None:
        return JudgeResult(
            None, [], [], False, "c2.judge_incomplete" if status == "call_limit" else "c2.parse"
        )
    allowed = set(reasons_enum)
    verdict, reasons, quotes = (
        structured.get("verdict"),
        structured.get("reasons"),
        structured.get("quotes"),
    )
    cl = structured.get("checklist")
    items_ok = set(checklist_items) if checklist_items is not None else None
    cl_ok = cl is None or (
        isinstance(cl, list)
        and all(
            isinstance(c, dict)
            and isinstance(c.get("item"), str)
            and isinstance(c.get("ok"), bool)
            and (items_ok is None or c["item"] in items_ok)
            for c in cl
        )
        # 점검 목록이 있으면 고정 항목을 하나도 빼지 않아야 함(어려운 항목만 건너뛴 목록으로 통과하지 못하게 — 빠지면 c2.parse)
        and (items_ok is None or items_ok <= {c["item"] for c in cl})
    )
    cl_list = [{"item": c["item"], "ok": c["ok"]} for c in cl] if cl_ok and cl else None
    ok_shape = cl_ok and (
        verdict in ("pass", "fail")
        and isinstance(reasons, list)
        and all(isinstance(r, str) and r in allowed for r in reasons)
        and isinstance(quotes, list)
        and all(
            isinstance(q, dict)
            and isinstance(q.get("claim"), str)
            and isinstance(q.get("quote"), str)
            for q in quotes
        )
        and (verdict == "pass") == (not reasons)
    )
    if not ok_shape:
        return JudgeResult(None, [], [], False, "c2.parse")
    qs = [
        {
            "claim": q["claim"],
            "quote": q["quote"],
            "found": verify_quote(q["quote"], source)["found"],
        }
        for q in quotes
    ]
    ok = all(q["found"] for q in qs)
    if verdict == "fail":
        return JudgeResult("fail", list(reasons), qs, ok, "fail", cl_list)
    if cl_list is not None and any(not c["ok"] for c in cl_list):
        return JudgeResult("fail", ["other"], qs, ok, "fail", cl_list, True)
    if not qs:
        return JudgeResult("pass", [], qs, False, "c2.no_quote", cl_list)
    if not ok:
        return JudgeResult("pass", [], qs, False, "c2.quote_missing", cl_list)
    return JudgeResult("pass", [], qs, True, "pass", cl_list)


def check_judge_snapped(
    structured: Mapping[str, Any] | None,
    source: str,
    reasons_enum: Iterable[str],
    *,
    status: str = "ok",
    checklist_items: Iterable[str] | None = None,
) -> JudgeResult:
    """`check_judge` 앞에 인용 맞춤(`snap_judge_quotes`, 판 2.5 — 다르게쓰기·문답 공용)을 끼움: 공백·따옴표·부호만 다른 인용은 원문 실제 글로 바꾸고 장부에
    `snapped_from`(원 글)을 남긴다. 낱말·숫자가 다른 인용은 그대로 못 찾아 탈락."""
    snapped_struct, snapped = snap_judge_quotes(structured, source)
    res = check_judge(
        snapped_struct, source, reasons_enum, status=status, checklist_items=checklist_items
    )
    for q in res.quotes:
        for sn in snapped:
            if q.get("quote") == sn["to"] and "snapped_from" not in q:
                q["snapped_from"] = sn["from"]
    return res
