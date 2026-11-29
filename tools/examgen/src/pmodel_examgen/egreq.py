# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(PK)
"""요청 쪽 플러그인의 몸 — context·feedback·llm_tool(docs/tools/examgen.md §4). 결정적(시각·난수·파일·네트워크 없음).

- `eg.context` 는 칸마다 자리를 준다: 쓰기 칸(`gen.write`) = 원천 머리·주제·앞뒤 문장·관련 문장(이웃 8, 번호) /
  눈 가린 판정 칸(`gen.assess`) = 관련 문장·진술(쓰기 단계 글만 — why_false·kind·from·to 를 넣지 않음, 계약 §4.2) /
  판정 칸(`judge`) = 관련 문장·진술(같은 눈 가림 — 계약 §4.3) / 망침 칸(`probe`) = 관련 문장·망친 글(원문 그대로).
  원문 문장은 엔진 공통 자리 `{source}`(단위 글).
- `eg.c1_feedback`: 판정 단계와 「만들지 않음」(abstain) 답에는 None — 엔진 gc-14 가 고쳐 쓰지 않는다(계약 §4 ②·§5).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from . import packdata as PK
from ._vendor.pmodel_gen.cells.tool_loop import ToolSpec
from ._vendor.pmodel_gen.pack import compose
from ._vendor.pmodel_gen.quotes import snap_quote, verify_quote
from .plan import ExamUnit

#: 원천 → 머리 글(계약 §4.1 사용자 턴). 법령 이름·조·책 이름은 풀 레코드의 주제 글(topic_label)에서 — 풀이 그 칸을 짓는다(trainset §22.22.1 ② 5)
_HEAD = {
    "law": "{label}",
    "precedent": "판례(판결요지)",
    "police_textbook": "경찰대학 교재 {label}",
    "police_manual": "경찰 업무 매뉴얼 {label}",
}
#: 검사 id → 쉬운 이름·고치는 법(쓰기 단계 고쳐 쓰기 피드백)
FIX: Mapping[str, tuple[str, str]] = {
    "eg.form": (
        "답 칸 꼴",
        "kind 는 정해진 여덟 가지 가운데 하나로, statement·from·to 를 비우지 말고 쓰십시오",
    ),
    "eg.single_span": (
        "바꾼 곳 수",
        "원문과 다른 곳을 이어진 네 어절 안 한 군데로 줄이고 나머지는 원문 글자·띄어쓰기 그대로 두십시오",
    ),
    "eg.declared_match": (
        "from·to 표기",
        "from·to 에는 실제로 바꾼 구절을 원문·새 글 그대로 적으십시오",
    ),
    "eg.neg_not_added": (
        "부정 넣기",
        "「않다·아니다·없다·못」을 넣지 말고 다른 법적 요점을 바꾸십시오",
    ),
    "eg.neg_only": ("부정 걷기", "원문의 부정만 걷어 내지 말고 다른 법적 요점을 바꾸십시오"),
    "eg.trivial": (
        "사소한 바꿈",
        "조사·띄어쓰기·문장부호가 아니라 법적 요점(주체·요건·효과·기간·범위·절차·개념·재량)을 바꾸십시오",
    ),
    "eg.absolutizer": ("단정어", "「반드시·항상·언제나·모든·만·오직·전혀·절대」를 넣지 마십시오"),
    "eg.length": ("길이", "문장 길이를 원문과 비슷하게(차이 20% 안, 40~200자) 두십시오"),
    "eg.number_scale": (
        "엉뚱한 수치",
        "수치는 원 값의 1/10~10 배 안에서, 단위는 그대로 두고 바꾸십시오",
    ),
    "eg.self_contained": ("문장 머리", "지시어·이음말로 시작하지 않게 원문 머리를 그대로 두십시오"),
    # 판 3(계약 §20.1 — 「하지 말 것」 (자)(차)(카)의 결정 검사)
    "eg.repeat_word": (
        "한 문장 안 모순",
        "바꾼 낱말의 원래 글이나 새 낱말이 같은 문장 다른 곳에 있으면 문장 안에서 어긋납니다 — 문장의 다른 곳과 맞물리지 않는 다른 요점을 바꾸십시오",
    ),
    "eg.ref_only": (
        "번호만 바꿈",
        "조·항·호 번호만 바꾸지 말고 법적 요점(주체·요건·효과·기간·범위·절차·개념·재량)을 바꾸십시오",
    ),
    "eg.number_order": (
        "수의 크기 순서",
        "같은 문장의 다른 수·기간과 크기 순서가 뒤바뀌지 않게(예: 하한보다 작은 상한) 값을 고르십시오",
    ),
    # 묶음 판 6(계약 §20.12 ④ 1 — 지움 금지)
    "eg.no_delete": (
        "지우기만 함",
        "나열된 항목 하나나 꾸밈말을 지우기만 하면 남은 진술이 원문에 담겨 사실상 참이 됩니다 — 지우지 말고 그 자리를 원문과 다른 말로 바꾸십시오",
    ),
}


def _cut(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


#: 판정 칸 사용자 턴의 원문 점검 글(true_vet 켬일 때만 — 끄면 빈 글, 계약 §17). 판정 칸은 verdict 와 따로 src_* 세 칸을 답함
SOURCE_CHECK = (
    "<원문 점검>\n"
    "위 판정과 따로, <원문 문장> 자체를 시험의 옳은 보기로 그대로 쓸 수 있는지 세 칸을 참·거짓으로 답하십시오(verdict·reasons 에는 넣지 않음): "
    "src_standalone(혼자 읽혀 뜻이 섬 — 지시어·생략된 주어·앞 글의 사례·법 이름 없는 정의에 기대지 않음) · "
    "src_current_fact(지금 대한민국 경찰·법 제도에 대한 사실 진술 — 저자 의견·평가·당위·외국 제도·통계·사례·지난 일 아님) · "
    "src_intact(띄어쓰기·어순·글자 깨짐·주석 번호·잘림 없음).\n"
    "</원문 점검>\n"
)


def gen_skill_names(u: ExamUnit) -> list[str]:
    return [
        sk.name
        for cell in ("gen.vet", "gen.write", "gen.assess")
        for sk in compose(PK.pack(), cell, {})
    ]


def judge_skill_names(u: ExamUnit) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "judge", {})]


def header_of(u: ExamUnit) -> str:
    label = str((u.rec.get("meta") or {}).get("topic_label") or "").strip()
    return _HEAD.get(u.source, "{label}").format(label=label).strip() or u.source


def neighbors_block(u: ExamUnit) -> str:
    rows = [f"{i}. {n.get('text', '')}" for i, n in enumerate(u.neighbors, 1)]
    return "\n".join(rows) if rows else "(없음)"


def context_slots(ctx: Any, cell: str, text: str | None) -> dict[str, Any]:
    """`eg.context` — 칸별 프롬프트 자리."""
    u: ExamUnit = ctx.unit
    steps = (ctx.state.steps or {}) if ctx.state is not None else {}
    if cell == "gen.vet":
        # 참 보기 판정 — 원천 머리·주제·원문 문장만(앞뒤 문장·관련 문장 없음 — 「혼자 읽힘」을 앞 글로 메우지 않게, 계약 §17)
        return {
            "header": header_of(u),
            "topic": str((u.rec.get("meta") or {}).get("topic_label") or ""),
        }
    if cell == "gen.write":
        c = u.rec.get("context") or {}
        return {
            "header": header_of(u),
            "topic": str((u.rec.get("meta") or {}).get("topic_label") or ""),
            "prev": str(c.get("prev") or ""),
            "next": str(c.get("next") or ""),
            "neighbors": neighbors_block(u),
        }
    if cell == "gen.assess":
        return {"neighbors": neighbors_block(u), "statement": steps.get("write", "")}
    if cell == "judge":
        # 판정 칸의 후보 = 쓰기 단계 진술(마지막 단계 글은 눈 가린 판정의 라벨이라 판정에 넣지 않음)
        return {
            "neighbors": neighbors_block(u),
            "candidate": steps.get("write", ""),
            "source_check": _source_check(ctx),
        }
    if cell == "probe":
        return {
            "neighbors": neighbors_block(u),
            "candidate": text or "",
            "source_check": _source_check(ctx),
        }
    return {}


def _source_check(ctx: Any) -> str:
    return SOURCE_CHECK if getattr(ctx.params, "true_vet", False) else ""


def c1_feedback(ctx: Any, report: Any, g: Any) -> str | None:
    """`eg.c1_feedback` — 쓰기 단계 C1 탈락 → 쉬운 한국어 고칠 점. 판정 단계·「만들지 않음」 답은 None(고쳐 쓰지 않음 — 계약 §4 ②·§5)."""
    if ctx.state is not None and ctx.state.step != "write":
        return None
    fields = getattr(g, "fields", None) or {}
    failed = [f["check"] for f in report.failed]
    if fields.get("abstain") is True or "eg.abstain" in failed:
        return None
    lines = ["[재시도 피드백]", "다음을 고쳐 다시 쓰십시오:"]
    seen: set[str] = set()
    for f in report.failed:
        cid = f["check"]
        if cid in seen:
            continue
        seen.add(cid)
        name, how = FIX.get(cid, (cid, "규칙을 다시 읽고 고쳐 쓰십시오"))
        lines.append(f"- {name}({_cut(f.get('detail', ''), 60)}) → {how}")
    return "\n".join(lines)


# ───────────────────────────── LLM 도구(판정 칸) ─────────────────────────────


def _spec(name: str, fn: Callable[[Mapping[str, Any]], Any]) -> ToolSpec:
    d = PK.pack().tool_def(name)
    return ToolSpec(d["name"], d["description"], d["parameters"], fn)


def judge_tools(env: Any, u: ExamUnit, c1: Any) -> list[ToolSpec]:
    text = u.text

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
                    "note": "공백·따옴표·부호만 달라 정확히 일치하지 않습니다 — quote_to_use 를 그대로 복사해 인용하십시오",
                },
            }
        return {
            **r,
            "hint": "원문 문장에 없는 글입니다 — <원문 문장> 안 구절을 글자 그대로 복사해 다시 인용하십시오(관련 문장·진술은 인용 재대조 원천이 아님)",
        }

    return [_spec("verify_quote", vq)]


def gen_tools(env: Any, u: ExamUnit) -> list[ToolSpec]:
    """생성 칸 도구 — 없음(쓰기·눈 가린 판정 두 단계는 단일 호출, 계약 §4 ⑤)."""
    return []


def tool_verify_quote(ctx: Any) -> ToolSpec:
    return judge_tools(ctx.shared, ctx.unit, ctx.state.c1)[0]


__all__ = [
    "c1_feedback",
    "context_slots",
    "gen_skill_names",
    "gen_tools",
    "header_of",
    "judge_skill_names",
    "judge_tools",
    "neighbors_block",
    "tool_verify_quote",
]
