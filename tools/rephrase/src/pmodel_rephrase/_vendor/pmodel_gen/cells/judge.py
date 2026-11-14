# vendored from: packages/pmodel-gen/src/pmodel_gen/cells/judge.py
# sha256: 7c3dee3c91af2db6f14bd56ca1bf1d9b6a926d534e36069f23c560b634dd7f77
# SPDX-License-Identifier: Apache-2.0
"""판정 칸 계약 상수(샘플링·점검표·이유 코드)와 판정 결과 점검(§E3.2 `judge`)."""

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
RJ_REASONS_V1 = (
    "meaning_changed",
    "fact_added",
    "fact_dropped",
    "condition_changed",
    "scope_changed",
    "law_text_altered",
    "unsupported_claim",
    "unnatural_korean",
    "other",
)
QJ_REASONS_V1 = (
    "not_answerable",
    "multiple_answers",
    "condition_changed",
    "context_dependent",
    "answer_leak",
    "wrong_answer",
    "unnatural_korean",
    "other",
)
#: 판 2.5 판정 점검 목록(고정) — 판정이 항목마다 원문에 대 보고 {item, ok} 를 낸다(구조 출력 `checklist`, verdict 앞). 한 항목이라도 ok=false 면 fail(코드가 지킴 — check_judge).
RJ_CHECKLIST_V1 = (
    "facts_kept",  # 원문의 모든 문장·사실·항목이 후보에 있음(빠진 문장·항목 없음)
    "conditions",  # 조건·요건 구절(필요한 때·~하기 위하여·~한 경우·~에 한하여·인근 등)이 하나도 빠지거나 바뀌지 않음
    "list_items",  # 목록·표의 항목·줄 수가 같음
    "modality",  # 의무·허용·금지·간주의 세기(하여야/할 수 있다/아니 된다/본다)가 같음
    "negation",  # 부정·긍정이 같음
    "proviso",  # 다만·단서·예외가 그대로
    "numbers",  # 숫자·날짜·기간·경계어(이상·이하·초과·미만·이내)가 그대로
    "nothing_added",  # 원문에 없는 결론·제목·머리말·사실·평가가 더해지지 않음
    "natural_korean",  # 한국어가 자연스러움(비문·번역투·어체 혼용·반복 없음)
    "no_format_artifacts",  # 글자 그대로의 \n·<태그>·[라벨] 같은 형식 찌꺼기 없음
)
#: 판 2.7 판정 점검 목록(열세 항목) — V1 에 **얼버무림·법령 용어·덧붙은 구조** 셋을 더함(독립 감사 2인 일치 53/60: 교차 판정 통과분에서 정도어·완곡 표현 탈락, 개정 문언·법률 용어
#: 바꿈, 새 소제목·목록 기호가 판정을 통과). 순서 = 관련 항목 옆. 한 항목이라도 ok=false 면 fail(check_judge). qagen 은 V1 을 계속 씀(QJ_CHECKLIST_V1 은 별개).
RJ_CHECKLIST_V2 = (
    "facts_kept",  # 원문의 모든 문장·사실·항목이 후보에 있음
    "conditions",  # 조건·요건 구절이 하나도 빠지거나 바뀌지 않음
    "list_items",  # 목록·표의 항목·줄 수가 같음
    "modality",  # 의무·허용·금지·간주의 세기가 같음
    "hedges_kept",  # 정도어·완곡 표현(다소·아주·전혀·일부·대체로·~것으로 알려진다/보인다·~경우가 많다·~할 수 있다)이 빠져 단정으로 바뀌거나 새로 생기지 않음
    "negation",  # 부정·긍정이 같음
    "proviso",  # 다만·단서·예외가 그대로
    "numbers",  # 숫자·날짜·기간·경계어가 그대로
    "legal_terms_kept",  # 개정·시행 문언(…로 한다·시행한다·폐지한다)·법률 용어·정의된 용어·인용 문구가 다른 말로 바뀌지 않음
    "nothing_added",  # 원문에 없는 결론·제목·머리말·사실·평가가 더해지지 않음
    "no_added_structure",  # 원문에 없는 소제목·글머리표·목록 기호가 생기거나 가. 나. 가 a. b. 로 바뀌지 않음
    "natural_korean",  # 한국어가 자연스러움(오타·깨진 글자 포함)
    "no_format_artifacts",  # 글자 그대로의 \n·<태그>·[라벨] 같은 형식 찌꺼기 없음
)
QJ_CHECKLIST_V1 = (
    "self_contained",  # 지시어(동법·이러한·위·해당·이 사건·제N항에 따라 …)가 풀리지 않은 채 남지 않고 원문 없이도 뜻이 섬
    "single_answer",  # 원문에서 도출되는 정답이 하나
    "answer_correct",  # 코드 정답이 원문에 비추어 맞음(참거짓은 라벨)
    "answer_whole",  # 정답이 조각난 구절이 아니라 온전한 값·구절
    "worth_learning",  # 배울 만한 내용(사건 절차 날짜·쪽/각주/사건 번호·익명화된 개인 정보가 아님)
    "natural_form",  # 질문·진술이 자연스러운 한국어 문장이고 형식이 깨지지 않음
    "conditions_kept",  # 질문 속 조건·수치·경계어·의무/허용/금지·부정·단서가 원문과 같음
)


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
