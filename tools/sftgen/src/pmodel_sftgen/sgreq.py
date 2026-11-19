# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(C·FC·G·PK·T)
"""요청 쪽 플러그인의 몸 — assign·context·feedback·llm_tool(docs/tools/sftgen.md §7). 결정적(시각·난수·파일·네트워크 없음).

- `sg.context` 는 칸마다 자리를 준다: 생성 두 칸 = 층·문서 이름·꼴·질문자·핵심 표시·값 짝·이름 규칙 / 판정·망침 칸 = 위 일부 + `{question}`(값 = `ctx.state.steps["question"]`).
  판정할 글은 엔진이 넘기는 인자(`text` → 틀 자리 `{candidate}`)로만 받고 맥락 플러그인은 그 글을 읽지 않는다(GE129). 망침 칸(`probe`)에도 `{question}` 을 준다 — 엔진 gc-9 가 통과 단위의 앞 단계 글을 되살림(E1).
- LLM 도구 셋(`read_source`·`verify_quote`·`get_c1_results`)은 이 도구 안에 다시 지었다(qagen 의 같은 이름 도구와 같은 뜻 — import 하지 않음, 계약 §6.1).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from . import core as C
from . import packdata as PK
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen.cells.tool_loop import ToolSpec
from ._vendor.pmodel_gen.pack import compose
from ._vendor.pmodel_gen.quotes import snap_quote, verify_quote
from .sgtypes import SlotUnit, heading_path

STRATUM_LABEL = {
    "manual": "경찰 매뉴얼",
    "textbook": "경찰 교재",
    "law": "경찰 소관 법령",
    "admrule": "경찰청 소관 행정규칙",
    "kci": "연구논문",
}
FORM_LABEL = {
    "definition": "정의 — 용어의 뜻",
    "explanatory": "설명 — 목적·이유·방법(왜·어떻게)",
    "procedure_order": "절차 순서 — 단계와 그 순서",
    "requirement_list": "요건 나열 — 요건·예외·대상 전부",
    "situation_to_rule": "사례 적용 — 상황에 적용되는 규정과 그 이유",
    "two_span_compare": "두 곳 비교 — 두 규정·절차·개념의 차이",
}
ASKER_LABEL = {
    "officer": "현장 경찰관",
    "learner": "경찰 교육생·수험생",
    "citizen": "시민",
}
#: 판정 이유 가운데 질문 쪽(응답을 고쳐도 안 풀림 — 고쳐 쓰지 않음, 계약 §6·§9)
QUESTION_SIDE_REASONS = frozenset(
    {"not_self_contained", "low_value", "situation_invalid", "form_mismatch"}
)  # form_mismatch(묶음 1.2): 꼴 어긋남은 질문이 정한 것이라 응답만 고쳐서는 안 풀림 — 탈락


def gen_skill_names(su: SlotUnit) -> list[str]:
    return [
        sk.name
        for cell in ("gen.question", "gen.answer")
        for sk in compose(PK.pack(), cell, su.axes)
    ]


def judge_skill_names(su: SlotUnit) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "judge", su.axes)]


def assign_axes(ctx: Any) -> dict[str, str]:
    """`sg.assign` — 꼴·층·질문자(자리 계획 때 코드가 정한 값, sha256 순환)."""
    return dict(ctx.unit.axes)


def doc_title(su: SlotUnit) -> str:
    if su.chunk.regulation and su.chunk.law_name:
        return su.chunk.law_name
    path = heading_path(su.chunk, su.core.start)
    return " > ".join(path) if path else "(제목 없음)"


def core_block(su: SlotUnit) -> str:
    c = su.core
    if c.kind == "term":
        return f"용어: {c.key}\n정의 문장: {c.elements[0]}"
    if c.kind == "steps":
        return "절차 단계(원문 순서):\n" + "\n".join(
            f"{i}. {e}" for i, e in enumerate(c.elements, 1)
        )
    if c.kind == "set":
        return "요건 목록(전부):\n" + "\n".join(f"- {e}" for e in c.elements)
    if c.kind == "rule":
        return f"규정 열쇠: {c.key}\n규칙 문장: {c.elements[0]}"
    if c.kind == "pair":
        return f"구간 1: {c.elements[0]}\n구간 2: {c.elements[1]}"
    return "핵심 없음 — 원문 전체가 근거(원문에 있는 내용만으로 설명)"


def core_text(su: SlotUnit) -> str:
    return "\n".join(su.chunk.text[a:b] for a, b in su.core.spans)


def boundary_list(su: SlotUnit, terms: tuple[str, ...]) -> str:
    pairs = sorted(FC.boundary_pairs(core_text(su), terms))
    return ", ".join(f"「{n} {t}」" for n, t in pairs) if pairs else "(없음)"


def _article(su: SlotUnit) -> str | None:
    """핵심 앞 가장 가까운 조 열쇠 — 없으면(설명형처럼 핵심이 조각 처음부터) 조각 안 첫 조, 그것도 없으면 None."""
    return C.article_at(su.chunk.text, su.core.start) or C.first_article(su.chunk.text)


def context_slots(ctx: Any, cell: str, text: str | None) -> dict[str, Any]:
    """`sg.context` — 칸별 프롬프트 자리. 판정·망침 칸은 `{question}` 을 앞 단계 글에서(없으면 자리를 비워 엔진이 pack_invalid 로 멈춤)."""
    del text  # 판정할 글은 엔진이 {candidate} 로 넣음(GE129)
    su: SlotUnit = ctx.unit
    terms = tuple(ctx.params.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS)
    base = {
        "form_label": FORM_LABEL[su.form],
        "core_block": core_block(su),
    }
    if cell in ("judge", "probe"):
        q = (ctx.state.steps or {}).get("question")
        return {**base, **({"question": q} if q is not None else {})}
    law = su.chunk.law_name
    art = _article(su)
    if su.chunk.regulation and law:
        name_rule = f"질문에 법령 이름 「{law}」 을(를) 넣으십시오(「제N조…」만으로 묻지 마십시오)."
        source_rule = (
            f"응답은 「「{law}」 {art}에 따르면」 꼴로 근거 조를 밝히십시오."
            if art
            else f"응답은 「「{law}」에 따르면」 꼴로 근거 법령을 밝히십시오."
        )
    else:
        name_rule = "질문에 묻는 대상(개념·절차·제도)의 이름을 원문에 나오는 말로 넣으십시오."
        source_rule = "응답은 근거가 된 문서·대상의 이름을 밝히십시오."
    return {
        **base,
        "stratum_label": STRATUM_LABEL.get(su.stratum, su.stratum),
        "doc_title": doc_title(su),
        "asker_label": ASKER_LABEL[su.asker],
        "boundary_list": boundary_list(su, terms),
        "name_rule": name_rule,
        "source_rule": source_rule,
    }


# ───────────────────────────── 피드백 ─────────────────────────────

#: 검사 id → (쉬운 이름, 고치는 법)
FIX = {
    "c1.form_parse": ("구조 출력이 깨졌습니다", "정해진 구조 출력 칸에만 답하십시오"),
    "c1.refusal": ("답을 거절했습니다", "원문만 근거로 답을 쓰십시오"),
    "c1.empty_form": ("글이 비었습니다", "한 문장 이상 쓰십시오"),
    "c1.think_leak": ("생각 과정이 글에 섞였습니다", "생각은 쓰지 말고 답만 쓰십시오"),
    "c1.truncated": ("글이 잘렸습니다", "더 짧게 쓰십시오"),
    "sg.q_language": (
        "질문이 한국어 물음·요청 꼴이 아닙니다",
        "「~입니까?」나 「~을 설명하십시오.」 꼴의 한국어 한 문장으로 쓰십시오",
    ),
    "sg.no_context_reference": (
        "옆 글을 가리키는 말이 있습니다",
        "「위 글」「이 자료」「본문」「제시된」을 지우고 대상 이름을 쓰십시오",
    ),
    "sg.key_named": (
        "묻는 대상의 이름이 없습니다",
        "법령이면 법령 이름을, 그 밖이면 개념·절차 이름을 질문에 넣으십시오",
    ),
    "sg.no_metadata_question": (
        "문서 기록(개정일·번호·쪽)을 묻습니다",
        "규칙·정의·요건·절차 같은 지식을 묻으십시오",
    ),
    "sg.answer_not_in_question": (
        "질문에 답이 들어 있습니다",
        "정의 문장·요건 목록·적용 규정 이름을 질문에서 빼십시오",
    ),
    "sg.q_no_new_values": ("원문에 없는 숫자·조문이 질문에 있습니다", "원문에 있는 값만 쓰십시오"),
    "sg.eval_match": ("평가 문항과 같은 질문입니다", "다른 관점에서 질문을 새로 쓰십시오"),
    "sg.eval_near": ("평가 문항과 아주 비슷한 질문입니다", "다른 관점에서 질문을 새로 쓰십시오"),
    "sg.a_language": (
        "합니다체 한 가지가 아닙니다",
        "모든 문장을 「~합니다」 꼴로 끝내십시오(원문 인용은 「」 안에)",
    ),
    "sg.evidence_in_source": (
        "근거 인용이 원문에 없거나 비었습니다",
        "evidence 칸에 원문 문장을 글자 그대로 옮기십시오",
    ),
    "sg.core_present": (
        "핵심이 응답에 빠졌거나 순서가 틀렸습니다",
        "<핵심> 의 항목을 빠짐없이(절차는 원문 순서대로) 담으십시오",
    ),
    "sg.a_no_new_values": (
        "원문에 없는 숫자·기간·조문이 응답에 있습니다",
        "원문에 있는 값만 쓰십시오",
    ),
    "sg.a_no_new_names": (
        "원문에 없는 법령·사람·기관 이름이 응답에 있습니다",
        "원문에 있는 이름만 쓰십시오",
    ),
    "sg.a_quotes_verbatim": (
        "「」 인용이 원문과 다릅니다",
        "인용은 원문 글자 그대로 옮기거나 따옴표를 빼십시오",
    ),
    "sg.a_fact_consistency": (
        "경계어·의무/허용/금지·부정이 원문과 다릅니다",
        "원문의 표현을 그대로 두십시오",
    ),
    "sg.a_no_context_reference": (
        "「위 자료에 따르면」 같은 지시어가 있습니다",
        "지시어를 지우고 근거를 이름으로 밝히십시오",
    ),
    "sg.a_source_named": (
        "근거 법령 이름이 응답에 없습니다",
        "「「법령 이름」 제N조에 따르면」 꼴로 쓰십시오",
    ),
    "sg.not_question_echo": ("응답이 질문을 되풀이합니다", "질문에 바로 답하는 내용을 쓰십시오"),
    "sg.q_situation": (
        "사례 적용 질문에 구체 상황이 없습니다",
        "인물과 그가 한 행위·사실을 한두 문장으로 쓰고(「경찰관 갑은 …했습니다.」) 그 상황에 규정이 어떻게 적용되는지 물으십시오. 제도의 배경·의미·성격만 묻지 마십시오",
    ),
    "sg.q_no_invented_order": (
        "원문에 없는 단계·순서 틀을 씌웠습니다",
        "원문 항목은 순서 없는 나열입니다 — 「단계별」「순서대로」를 빼고 무엇이 있는지 물으십시오",
    ),
    "sg.a_no_invented_order": (
        "원문에 없는 단계·순서 틀을 씌웠습니다",
        "원문 항목은 순서 없는 나열입니다 — 「단계」「순서」라는 말 없이 항목을 그대로 밝히십시오",
    ),
    "sg.a_list_scope": (
        "원문 목록보다 항목을 많이 셌습니다",
        "<핵심> 목록의 항목만, 그 수만큼 담으십시오",
    ),
}


def _cut(s: Any, n: int = 80) -> str:
    t = " ".join(str(s).split())
    return t if len(t) <= n else t[: n - 1] + "…"


def c1_feedback(ctx: Any, report: Any, g: Any) -> str:
    """`sg.c1_feedback` — C1 탈락 → 쉬운 한국어 고칠 점(지난 글 발췌·이유·고치는 법)."""
    lines = [
        "[재시도 피드백]",
        f"지난 글: {_cut(ctx.state.text or '', 160)}",
        "다음을 고쳐 다시 쓰십시오:",
    ]
    seen: set[str] = set()
    for f in report.failed:
        cid = f["check"]
        if cid in seen:
            continue
        seen.add(cid)
        name, how = FIX.get(cid, (cid, "원문에 맞게 고치십시오"))
        lines.append(f"- {name}({_cut(f.get('detail', ''), 60)}) → {how}")
    return "\n".join(lines)


def c2_feedback(ctx: Any, jo: Any, text: str) -> str | None:
    """`sg.c2_feedback` — 판정 탈락 → 응답 고칠 점. 질문 쪽 이유가 하나라도 있으면 None(응답을 고쳐도 안 풀림 — 고쳐 쓰지 않음)."""
    r = jo.result
    if set(r.reasons or []) & QUESTION_SIDE_REASONS:
        return None
    bad = [it.get("item") for it in (r.checklist or []) if it.get("ok") is False]
    lines = [
        "[재시도 피드백]",
        "검수자가 다음 이유로 탈락시켰습니다 — 응답만 고쳐 다시 쓰십시오(질문은 그대로):",
        f"지난 응답: {_cut(text, 160)}",
    ]
    if bad:
        lines.append("- 어긋난 점검 항목: " + ", ".join(str(b) for b in bad))
    if r.reasons:
        lines.append("- 이유: " + ", ".join(str(x) for x in r.reasons))
    for q in (r.quotes or [])[:3]:
        lines.append(f"- 원문 근거: 「{_cut(q.get('quote', ''), 80)}」")
    return "\n".join(lines)


# ───────────────────────────── LLM 도구(판정 칸) ─────────────────────────────


def _spec(name: str, fn: Callable[[Mapping[str, Any]], Any]) -> ToolSpec:
    """LLM 도구 하나 — 정의(name·description·parameters)는 묶음 `tools/<name>.json` 바이트 그대로, 코드는 실행 함수만(엔진 설계 §E4.3)."""
    d = PK.pack().tool_def(name)
    return ToolSpec(d["name"], d["description"], d["parameters"], fn)


def judge_tools(env: Any, su: SlotUnit, c1: Any) -> list[ToolSpec]:
    text = su.chunk.text

    def read_source(a: Mapping[str, Any]) -> Any:
        s, e = a.get("start"), a.get("end")
        s = s if isinstance(s, int) and s >= 0 else 0
        e = e if isinstance(e, int) and e > s else len(text)
        return {"text": text[s:e], "start": s, "end": min(e, len(text)), "length": len(text)}

    def get_c1(a: Mapping[str, Any]) -> Any:
        if c1 is None:
            return {"status": "not_available"}
        return {"checks": c1.checks, "failed": c1.failed}

    def vq(a: Mapping[str, Any]) -> Any:
        quote = str(a.get("quote") or "")
        r = verify_quote(quote, text)
        if r["found"]:
            return r
        real = snap_quote(quote, text)
        if real is not None:
            return {
                **r,
                "close_match": {
                    "quote_to_use": real,
                    "note": "공백·따옴표·부호만 달라 정확히 일치하지는 않습니다 — quote_to_use 를 그대로 복사해 인용하십시오",
                },
            }
        return {
            **r,
            "hint": "원문에 없는 글입니다 — read_source 로 원문을 보고 한 문장을 글자 그대로 복사해 다시 인용하십시오(요약·말바꿈·숫자 바꿈 금지)",
        }

    return [
        _spec("read_source", read_source),
        _spec("verify_quote", vq),
        _spec("get_c1_results", get_c1),
    ]


def gen_tools(env: Any, su: SlotUnit) -> list[ToolSpec]:
    """생성 칸 도구 — 없음(생성 칸은 단일 호출, 계약 §6)."""
    return []


def _judge_tool(name: str) -> Any:
    def build(ctx: Any) -> ToolSpec:
        return next(t for t in judge_tools(ctx.shared, ctx.unit, ctx.state.c1) if t.name == name)

    build.__name__ = f"tool_{name}"
    return build


tool_read_source = _judge_tool("read_source")
tool_verify_quote = _judge_tool("verify_quote")
tool_get_c1_results = _judge_tool("get_c1_results")
