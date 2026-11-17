# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(F·FC·G·K)
"""문답 **요청 쪽** 코드 — 요청 본문의 바이트를 짓는 것(엔진 설계 §E4.4·GE47): 프롬프트 틀·skill 이름·사용자 메시지(빈칸·응용·핵심어 안내)·LLM 도구·고쳐 쓰기 피드백.

`check_question` 도구와 피드백은 검사 결과를 말로 풀어 요청에 싣는 길이라 요청 쪽이고, 그래서 검사 쪽(`qgchk`)을 import 한다(닫힘 지문에 듦).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Mapping
from typing import Any

from . import feedback as FB
from . import gencore as G
from . import packdata as PK
from . import qakit as K
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen.pack import compose
from .qgchk import text_checks
from .qgtypes import (
    SELF_CHECK_IDS,
    TOPIC_STRATA,
    CheckCtx,
    SlotUnit,
    _titled,
    candidate_text,
    final_text,
    form_axes,
    topic_names,
)

PROMPT_GEN_ID, PROMPT_RT_ID, PROMPT_JUDGE_ID = (
    PK.pack().prompt_id("gen"),
    PK.pack().prompt_id("roundtrip"),
    PK.pack().prompt_id("judge"),
)

_PROMPT_CELL = {PROMPT_GEN_ID: "gen", PROMPT_RT_ID: "roundtrip", PROMPT_JUDGE_ID: "judge"}


def prompt_template(pid: str, name: str = "user.txt") -> str:
    """프롬프트 틀 글 — 묶음 `prompts/<칸>.user.txt`·`<칸>.system.txt`(id 는 사람이 읽는 판 이름)."""
    return PK.pack().prompt(_PROMPT_CELL[pid], "system" if name == "system.txt" else "user")


def gen_skill_names(stratum: str, form: str) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "gen", form_axes(stratum, form))]


def judge_skill_names(stratum: str, form: str | None = None) -> list[str]:
    return [sk.name for sk in compose(PK.pack(), "judge", form_axes(stratum, form))]


def _spec(
    name: str, fn: Callable[[Mapping[str, Any]], Any], *, self_check: bool = False
) -> G.ToolSpec:
    """LLM 도구 하나 — 정의(name·description·parameters)는 묶음 `tools/<name>.json` 바이트 그대로, 코드는 실행 함수만(엔진 설계 §E4.3)."""
    d = PK.pack().tool_def(name)
    return G.ToolSpec(d["name"], d["description"], d["parameters"], fn, self_check=self_check)


def neighbor_tool(env: Any, su: SlotUnit) -> G.ToolSpec:
    used: set[str] = set()

    def fn(a: Mapping[str, Any]) -> Any:
        which = a.get("which")
        if which not in ("prev", "next") or which in used:
            return {
                "found": False,
                "error": "which 는 prev|next 각 1회"
                if which in ("prev", "next")
                else "which 는 prev|next",
            }
        used.add(which)
        c = su.chunk
        t = env.neighbors.get((c.doc_id, c.n + (-1 if which == "prev" else 1)))
        return {"found": t is not None, "text": t}

    return _spec("read_neighbor", fn)


def check_question_tool(env: Any, su: SlotUnit) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        text = unicodedata.normalize("NFC", FC.fix_fullwidth(str(a.get("question") or "")))
        # 돌려주는 검사(SELF_CHECK_IDS)에 역검색이 없어 순위는 재지 않음 — 큰 원천에서 자리마다 수백 ms 를 버리던 것
        checks, failed, _info = text_checks(env.ctx, su, text, retrieval=False)
        bad = [f for f in failed if f["check"] in SELF_CHECK_IDS]
        return FB.tool_report(
            bad,
            text=text,
            span=su.span,
            out_key="statement" if su.form == "truefalse" else "question",
            titles=_titled(su, env.ctx),
            form=su.form,
        )

    return _spec("check_question", fn, self_check=True)


def law_name_tool(env: Any) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        return {
            "name": env.law_names.get(
                unicodedata.normalize("NFC", str(a.get("abbr") or "").strip())
            )
        }

    return _spec("law_full_name", fn)


def gen_tools(env: Any, su: SlotUnit) -> list[G.ToolSpec]:
    tools = [neighbor_tool(env, su)]
    if env.p.self_check_tool:
        tools.append(check_question_tool(env, su))
    if su.legal:
        tools.append(law_name_tool(env))
    return tools


def answer_info(su: SlotUnit) -> dict[str, Any]:
    s = su.slot
    d: dict[str, Any] = {
        "form": s.form,
        "span": su.span,
        "start": s.start,
        "end": s.end,
        "sentence": su.sentence,
        "sentence_start": s.sent_start,
        "sentence_end": s.sent_end,
    }
    if s.form == "truefalse":
        d["label"] = "참" if s.truth else "거짓"
    if su.app:
        d["label"] = su.expected_answer
        d["application"] = {k: su.app[k] for k in ("rule", "x_text", "fits", "op") if k in su.app}
    return d


QUOTE_SNAP_MIN = (
    G.QUOTE_SNAP_MIN
)  # 판 2.5: 인용 맞춤은 공용 gencore 로 옮김(다르게쓰기도 같은 규칙) — 옛 이름은 그대로 둠


def snap_quote(quote: str, source: str) -> str | None:
    """`G.snap_quote` 그대로(판 2.3 의 규칙 — 공백·문장부호·따옴표 종류만 다른 인용을 원문 실제 글로)."""
    return G.snap_quote(quote, source)


def snap_judge_quotes(
    structured: Mapping[str, Any] | None, source: str
) -> tuple[Mapping[str, Any] | None, list[dict[str, str]]]:
    """`G.snap_judge_quotes` 그대로."""
    return G.snap_judge_quotes(structured, source)


def judge_tools(env: Any, su: SlotUnit, c1: G.C1Result | None) -> list[G.ToolSpec]:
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
        r = G.verify_quote(quote, text)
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

    def answer_span(a: Mapping[str, Any]) -> Any:
        return answer_info(su)

    return [
        _spec("read_source", read_source),
        neighbor_tool(env, su),
        _spec("verify_quote", vq),
        _spec("get_c1_results", get_c1),
        _spec("answer_span", answer_span),
    ]


def feedback_of(
    res: G.C1Result, g: G.GenAttempt, su: SlotUnit | None = None, ctx: CheckCtx | None = None
) -> str:
    """재시도 피드백(판 2.3) — 지난 시도의 글 + 걸린 검사마다 위치·이유·고치는 법을 쉬운 한국어로(검사 id 만 던지지 않음). su 가 없으면(옛 호출) 검사 id 줄로 내려감."""
    if su is None:
        lines = [
            "[재시도 피드백]",
            "지난 시도는 다음 검사에서 탈락했습니다. 같은 실수를 하지 말고 다시 쓰십시오:",
        ]
        lines += [f"- {f['check']}: {f['detail']}" for f in res.failed]
        return "\n".join(lines) + "\n"
    return FB.build_feedback(
        res.failed,
        text=g.text,
        span=su.span,
        out_key="statement" if su.form == "truefalse" else "question",
        titles=_titled(su, ctx),  # type: ignore[arg-type]
        form=su.form,
    )


_NOTES = {
    "mcq4": "보기는 코드가 같은 문서의 같은 종류 값에서 따로 붙입니다 — 질문 문장만 쓰십시오.",
    "list_question": "정답은 원문의 목록 전부입니다 — 도입 문장을 목록 전체를 묻는 질문으로 바꾸십시오.",
    "truefalse": "정답 구절 「{span}」 을(를) 글자 하나 바꾸지 말고(날짜·숫자 표기, 띄어쓰기, 마침표까지 원문 그대로) 진술에 정확히 한 번 넣으십시오. 거짓 진술은 코드가 그 값을 바꿔 만듭니다. 원문에 없는 숫자·번호·날짜를 더하지 마십시오.",
}


#: 빈칸 표지 — 정답 자리를 비운 문장에 쓰는 기호(질문에 남으면 C1 탈락)
BLANK_MARK = "〔?〕"


_BLANK_NOTE = (
    "`<빈칸 문장>` 은 정답 문장에서 정답 구절 자리를 "
    + BLANK_MARK
    + " 로 비운 것입니다. 이 문장의 나머지(조건·수식어)를 살려 "
    + BLANK_MARK
    + " 자리를 의문사(누구·무엇·어떤·언제·몇)로 묻는 질문으로 쓰십시오. 정답 구절 「{span}」 은 질문에 쓰지 말고, "
    + BLANK_MARK
    + " 기호도 질문에 남기지 마십시오.\n"
)


#: 응용 꼴의 빈칸 안내(판 3.1) — 일반 꼴의 「나머지를 살려 질문으로」 안내를 응용에 그대로 주면 모델이 규칙 문장을 한 문장 질문으로 바꿔 버림(저장 파일럿 첫 시도 98 중 93 이 「문장이 하나뿐」으로 탈락)
_BLANK_NOTE_APPLICATION = (
    "`<빈칸 문장>` 은 정답 문장(규칙)에서 정답 구절 자리를 "
    + BLANK_MARK
    + " 로 비운 것입니다. **이 문장을 그대로 질문으로 바꾸지 마십시오.** 이 규칙의 조건을 충족하는 일반 인물의 짧은 상황을 두세 문장으로 먼저 쓰고, "
    "마지막 한 문장으로 "
    + BLANK_MARK
    + " 자리를 묻습니다. 정답 구절 「{span}」 은 쓰지 말고, "
    + BLANK_MARK
    + " 기호도 남기지 마십시오.\n"
)


def blank_sentence(su: SlotUnit) -> str | None:
    """정답 문장에서 정답 구절 자리를 빈칸 표지로 비운 글 — 목록 꼴·참거짓에는 없음. 모델이 「정답을 빼고 나머지로 묻는」 일을 틀리지 않게(파일럿: Solar 구절 질문 61/158 이 정답을 질문에 씀)."""
    s = su.slot
    if s.form in ("truefalse", "list_question") or s.kind == "list":
        return None
    t = su.chunk.text
    if not (s.sent_start <= s.start < s.end <= s.sent_end):
        return None
    return t[s.sent_start : s.start] + BLANK_MARK + t[s.end : s.sent_end]


_ARTICLE_NOTE = (
    "\n정답 문장의 조항 번호 「{ref}」 에는 법령 이름이 없습니다 — 질문·진술에 이 번호를 쓰려면 **법령 이름을 함께** 써야 합니다(예: 「○○법 제N조」){names}. "
    "조각 글에서 이름을 찾을 수 없으면 조항 번호를 쓰지 말고 그 조항이 말하는 내용을 풀어 쓰십시오(이름 없는 「법 제N조」·「조례 제N조」는 탈락합니다).\n"
)


def _article_note(su: SlotUnit) -> str:
    """정답 문장에 법령 이름 없는 조항 번호가 있으면 법령 이름을 함께 쓰라는 안내(판 2.6). 조각 글에 나온 법령 이름이 있으면 목록으로 보여 줌. 법령 갈래는 `출처:` 줄이 이름을 줌."""
    ref = K.article_without_law(su.sentence, _titled(su, None))  # type: ignore[arg-type]
    if not ref:
        return ""
    names = K.law_names_in(su.chunk.text)
    return _ARTICLE_NOTE.format(
        ref=ref,
        names=(" — 이 조각 글에 나온 법령 이름: " + ", ".join(f"「{n}」" for n in names))
        if names
        else "",
    )


_KEY_NOTE = (
    "\n지식의 열쇠(D2-0464): 이 문항은 지식을 **이름으로 불러** 묻는 연습입니다 — {key} 질문(진술)에 이 이름을 그대로 쓰십시오"
    "(「{eg}」 처럼). 앞뒤 글을 가리키는 말(이 사건·동법·위 ~·이를)로 대신하지 않습니다.\n"
)


_REVERSE_NOTE = {
    "definition_body": (
        "\n**역방향 문항**: 정답 구절은 정의의 본문(원문 「…이란 [정답 구절] 말한다」의 본문)이고, 질문은 정의되는 말 「{anchor}」 의 뜻을 묻습니다. "
        "질문에 「{anchor}」 를 그대로 쓰고 정답 구절(정의 본문)은 쓰지 마십시오(예: 「{anchor}이란 무엇입니까?」).\n"
    ),
    "duty": (
        "\n**역방향 문항**: 정답 구절은 주체 「{anchor}」 가 하여야(할 수 있는·해서는 안 되는) 일입니다. 질문에 「{anchor}」 를 그대로 쓰고 "
        "정답 문장의 조건(언제·어떤 경우)을 살려 그 일을 묻되 정답 구절은 쓰지 마십시오(예: 「{anchor}은(는) … 때 무엇을 하여야 합니까?」).\n"
    ),
}


_APPLICATION_NOTE = (
    "\n**응용 문항(적용 판단)** — 정답은 「예」 또는 「아니오」 이고 **코드가 이미 정했습니다**(정답: {label}). `<정답 문장>` 의 규칙은 「{rule}」(정답 구절 「{span}」)이라는 기준을 "
    "정합니다. 코드는 이 기준과 맞대 볼 **상황의 값 「{x}」** 를 정했습니다. 이렇게 쓰십시오.\n"
    "1. 일반 인물(「경찰관 A」「운전자 B」 — 이름·갑/을·○○ 금지)이 규칙이 적용되는 일을 하는 짧은 상황을 한두 문장으로 쓰고, 그 안에 값 「{x}」 를 **그대로 한 번** 넣습니다"
    "({direction}). 날짜·금액·고유 이름은 쓰지 않습니다.\n"
    "2. 마지막 한 문장은 그 상황이 **규칙의 기준을 충족하는지** 묻는 판단 질문입니다(「…한 것은 규칙의 기준을 충족합니까?」「…을(를) 지킨 것에 해당합니까?」). "
    "「위반입니까」·「~하지 않은 것입니까」처럼 반대 방향으로 묻지 않습니다.\n"
    "3. **규칙의 값 「{n}」 과 정답 구절 「{span}」 은 질문에 쓰지 않습니다**(그 값을 알아야 판단이 서야 합니다). 「얼마입니까」·「언제입니까」처럼 값을 묻지도 않습니다.\n"
    "4. 상황에 규칙에 없는 사실·예외를 더하지 않고, 상황의 값이 규칙의 기준과 같은 기준점·같은 방향을 가리키게 씁니다.\n"
)


#: 경계어(op)별로 상황 값을 쓰는 방향 안내 — 모델이 「N일 이내」에 「x일 전」을 쓰는 식의 방향 혼동을 막음
_APP_DIRECTION = {
    "elapsed": "규칙의 기준점(접수·발생·통보 받은 때 등)으로부터 {x}이 지난 시점의 일로 씁니다 — 예: 「…한 지 {x} 만에 …했다」",
    "quantity": "기준이 되는 수량·기간 자체가 {x}인 상황으로 씁니다 — 예: 「…이(가) {x}였다」",
    "before": "기준일의 {x} 전에 한 일로 씁니다 — 예: 「기준일 {x} 전에 …했다」(「{x} 후」로 쓰지 않음)",
}


#: 기한(마감) 뜻의 경계어 + 시간 단위면 「지난 시점」, 그 밖의 수량·기간은 「그 값 자체」로 상황 값을 쓰게 안내
_APP_TIME_UNITS = ("일", "시간", "분", "초", "주", "개월", "년")


_APP_DEADLINE_WORDS = ("이내", "안에", "내에", "까지")


def application_direction(a: Mapping[str, Any]) -> str:
    """상황 값을 규칙의 기준과 같은 방향으로 쓰게 하는 안내 한 줄(`_APP_DIRECTION` 중 하나, 상황 값 채움)."""
    if a["op"] == "ge_before":
        key = "before"
    elif a["op"] == "le" and a["word"] in _APP_DEADLINE_WORDS and a["unit"] in _APP_TIME_UNITS:
        key = "elapsed"
    else:
        key = "quantity"
    return _APP_DIRECTION[key].format(x=a["x_text"])


#: 정답 문장이 외국어일 때(감사 판 9 Q022 — 독일어 원문 조각의 질문이 통째로 독일어) 질문·진술을 한국어로 쓰게 하는 안내
_LANG_NOTE = (
    "\n※ 정답 문장이 한국어가 아닙니다(한글이 아닌 글자가 대부분). 질문(진술)은 **반드시 한국어**로 쓰십시오 — 외국어는 정답 구절·고유명사만 원문 그대로 남기고 "
    "나머지는 한국어로 풀어 씁니다. 질문이 한국어가 아니면 탈락합니다.\n"
)


def _key_note(su: SlotUnit) -> str:
    """지식의 열쇠 안내(D2-0464) — 법령·행정규칙은 법령 이름 + 조문 번호, 역방향·응용(할 일) 문항은 핵심어. 그 밖의 문항은 안내 없음(개념 이름은 모델이 원문에서 고름)."""
    parts: list[str] = []
    eg = ""
    if su.legal and su.chunk.title:
        art = K.article_key(su.chunk.text, su.slot.sent_start)
        parts.append(
            f"법령 이름 「{su.chunk.title}」" + (f" 및 조문 번호 「{art}」" if art else "")
        )
        eg = f"{su.chunk.title}{(' ' + art) if art else ''}에서 …"
        if su.chunk.annex:  # 판 3.3 — 별표 질문은 이 별표도 이름으로
            label, atitle = su.chunk.annex
            parts.append(f"별표 「{label + ' ' if label else ''}{atitle}」")
            eg = f"{su.chunk.title} {label + ' ' if label else '별표 '}{atitle}에서 …"
    elif su.chunk.stratum in TOPIC_STRATA:
        # 판 3.3 — 교재·논문·매뉴얼: 이 문장이 속한 절·문서의 주제 이름(조각 안 머리글·앞 조각의 마지막 머리글·문서 제목)을 질문에 밝히게
        names = [
            n for n in topic_names(su.chunk, su.slot.sent_start, su.span) if K.topic_keywords(n)
        ]
        if names:
            parts.append("주제 이름 " + " 또는 ".join(f"「{n}」" for n in names[:2]) + " 중 하나")
            eg = f"{names[0]}에서 …"
    if su.anchor:
        parts.append(f"핵심어 「{su.anchor}」")
        eg = eg or f"{su.anchor}은(는) …"
    if not parts:
        return ""
    return _KEY_NOTE.format(key=" 및 ".join(parts) + "를", eg=eg)


def _form_note(su: SlotUnit) -> str:
    s = su.slot
    if s.form == "reverse_question":
        return _REVERSE_NOTE[s.kind].format(anchor=su.anchor or "")
    if s.form == "application" and su.app:
        a = su.app
        return _APPLICATION_NOTE.format(
            label=a["label"],
            rule=a["rule"],
            span=su.span,
            x=a["x_text"],
            n=f"{a['n_text']}{a['unit']}",
            direction=application_direction(a),
        )
    return _NOTES.get(s.form, "").format(span=su.span)


def gen_slots(su: SlotUnit) -> dict[str, str]:
    """생성 칸 사용자 메시지 틀의 자리 값(단위 번호·원문·피드백 자리는 엔진이 채움) — 꼴·출처·틀 문장·정답 구간·근거 문장·빈칸 문장·안내 글·출력 종류."""
    s = su.slot
    tf = s.form == "truefalse"
    bl = (
        None if su.app else blank_sentence(su)
    )  # 응용(적용 판단)은 정답이 「예/아니오」라 빈칸 문장 없음
    r, n_letters = K.hangul_ratio(su.sentence)
    lang = _LANG_NOTE if r is not None and n_letters >= 6 and r < K.KOREAN_MIN_RATIO else ""
    note = _form_note(su) + _key_note(su) + lang
    art = _article_note(su)
    return {
        "form": s.form,
        "source_line": f"출처: {su.chunk.title}\n" if su.chunk.title else "",
        "template": K.TEMPLATES_V1[s.form][s.template],
        "span": su.span,
        "sentence": su.sentence,
        "blank": (f"<빈칸 문장>{bl}</빈칸 문장>\n" if bl else ""),
        "note": (
            (
                (_BLANK_NOTE_APPLICATION if s.form == "application" else _BLANK_NOTE).format(
                    span=su.span
                )
            )
            if bl
            else ""
        )
        + note
        + art,
        "out_kind": "참인 진술 한 문장" if tf else "질문 한 문장",
        "out_key": "statement" if tf else "question",
    }


def user_prompt(su: SlotUnit, feedback: str | None) -> str:
    return prompt_template(PROMPT_GEN_ID).format(
        unit_id=su.id,
        feedback=(feedback + "\n") if feedback else "",
        source=su.chunk.text,
        **gen_slots(su),
    )


_ASK = {
    "truefalse": "위 진술이 참인지 거짓인지 답하십시오.",
    "list_question": "원문의 항목을 모두 답하십시오.",
    "application": "상황이 원문 규칙의 기준을 충족하는지 「예」 또는 「아니오」 한 단어로 답하십시오.",
    "reverse_question": "원문에서 질문이 묻는 구절(뜻 또는 할 일)을 원문 그대로 답하십시오.",
}


def solve_slots(su: SlotUnit, final: str) -> dict[str, str]:
    """왕복 답(풀이 칸) 사용자 메시지 틀의 자리 값 — 질문(객관식은 보기 블록도)과 꼴별 답하기 안내."""
    s = su.slot
    opts = ""
    if s.options:
        opts = "<보기>\n" + "\n".join(f"{o['key']} {o['text']}" for o in s.options) + "\n</보기>\n"
    return {"question": final, "options": opts, "ask": _ASK.get(s.form, "질문에 답하십시오.")}


# ───────────────────────────── 엔진 플러그인 꼴(PluginCtx 첫 인자 — 엔진 설계 §E5.1) ─────────────────────────────
# 아래 함수들은 엔진 흐름(`packflow`)이 이름으로 골라 부른다. 구현은 위의 같은 코드이고, 여기서는 엔진 호출 꼴로 감싸기만 한다.


def assign_axes(ctx: Any) -> dict[str, str]:
    """`assign` 플러그인 `qg.assign` — compose 틀의 `{축}` 값(갈래·꼴·꼴의 skill 폴더 이름 꼴). 꼴은 `span` 플러그인이 정해 둔 자리의 꼴이다."""
    return form_axes(ctx.unit.stratum, ctx.unit.form)


def context_slots(ctx: Any, cell: str, text: str | None) -> dict[str, str]:
    """`context` 플러그인 `qg.slots` — 칸의 사용자 메시지 틀 자리 값. 생성 칸: 꼴·정답 구간·빈칸 문장·안내 글. 풀이(왕복) 칸: 질문(코드가 거짓 진술로 바꾼 뒤)·보기·답하기 안내.
    판정 칸: 판정이 볼 후보(질문·코드 정답·참거짓 안내). 망침 칸: 없음 — 망침 플러그인이 후보 글을 이미 지어 줌."""
    su = ctx.unit
    if cell == "gen":
        return gen_slots(su)
    if cell == "solve":
        return solve_slots(su, final_text(su, text or ""))
    if cell == "judge":
        return {"candidate": candidate_text(su, final_text(su, text or ""))}
    return {}


def c1_feedback(ctx: Any, res: Any, g: Any) -> str:
    """`feedback` 플러그인 `qg.feedback` — C1 탈락 → 위치·이유·고치는 법을 쉬운 한국어로."""
    return feedback_of(res, g, ctx.unit, ctx.shared.ctx)


def tool_read_neighbor(ctx: Any) -> G.ToolSpec:
    return neighbor_tool(ctx.shared, ctx.unit)


def tool_check_question(ctx: Any) -> G.ToolSpec | None:
    """생성 칸의 자기 점검 도구 — 파라미터 `self_check_tool` 이 꺼져 있으면 이 단위에 안 붙음."""
    return check_question_tool(ctx.shared, ctx.unit) if ctx.params.self_check_tool else None


def tool_law_full_name(ctx: Any) -> G.ToolSpec | None:
    """법령·행정규칙 층 단위에만 붙는 약칭 조회 도구."""
    return law_name_tool(ctx.shared) if ctx.unit.legal else None


def _judge_tool(name: str) -> Any:
    def build(ctx: Any) -> G.ToolSpec:
        return next(t for t in judge_tools(ctx.shared, ctx.unit, ctx.state.c1) if t.name == name)

    build.__name__ = f"tool_{name}"
    return build


tool_read_source = _judge_tool("read_source")
tool_verify_quote = _judge_tool("verify_quote")
tool_get_c1_results = _judge_tool("get_c1_results")
tool_answer_span = _judge_tool("answer_span")
