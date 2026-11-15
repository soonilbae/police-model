# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭(D·FC·G·RC·SCK)
"""다르게쓰기 **요청 쪽** 코드 — 요청 본문의 바이트를 짓는 것(엔진 설계 §E4.4·GE47): 변종 배정·skill 이어 붙이는 축·사용자 메시지(보존 목록·어체 줄)·LLM 도구·고쳐 쓰기 피드백.

피드백(`feedback`)과 `check_draft` 도구는 검사 결과를 말로 풀어 요청에 싣는 길이라 요청 쪽이다 — 그래서 검사 코드(`rpchk`·`rpcheck`·`factcheck`)를 import 한다(닫힘 지문에 듦).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from . import diversity as D
from . import gencore as G
from . import heldmap as HM
from . import packdata as PK
from . import rpcheck as RC
from . import sentcheck as SCK
from ._vendor.pmodel_gen import factcheck as FC
from ._vendor.pmodel_gen import selection as SEL
from ._vendor.pmodel_gen.pack import render
from .params import STYLES_IMPLEMENTED, RephraseParams
from .rpchk import diversity_of, run_fact_checks
from .rptypes import (
    LEGAL_STRATA,
    TABLE_HEAVY_SHARE,
    Unit,
    speech_level_of,
    stratum_of,
    take_spread,
)

#: 독자 → 목적 문장(판 2.11 — 이름표만 넘기면 다양성을 못 만듦: 독자마다 설명의 초점·순서가 달라지게 목적을 말함. 새 의무·허용·사실은 만들지 않는다는 금지를 함께 둠)
AUDIENCE_PURPOSE = {
    "officer": "현장 경찰관이 이 내용을 현장에서 적용할 때 무엇을 어떤 순서로 확인하는지 알도록 한다(말하는 순서와 초점만 정함 — 원문에 없는 의무·허용·사실을 만들지 않는다)",
    "examinee": "수험생이 요건과 예외를 구별해 정리해 읽도록 한다(말하는 순서와 초점만 정함 — 원문에 없는 의무·허용·사실을 만들지 않는다)",
    "citizen": "시민이 이 내용이 자신에게 어떤 일이 생기게 하는지 알도록 한다(말하는 순서와 초점만 정함 — 원문에 없는 의무·허용·사실을 만들지 않는다)",
}
#: 어체 → 프롬프트 한 줄(config rephrase.speech_levels 가 있을 때만 사용자 메시지에 들어감)
SPEECH_LINE = {"handa": "한다체(…다.)", "hamnida": "합니다체(…니다.)"}


# ───────────────────────────── 배정·skill ─────────────────────────────


def assign(
    unit_id: str,
    seed: int,
    *,
    legal: bool,
    styles: Sequence[str],
    audiences: Sequence[str],
    j: int = 0,
) -> tuple[str, str]:
    """변종 j 의 (문체, 독자) — 허용 조합을 sha256("assign:<seed>:<unit_id>:<조합>") 순으로 늘어놓은 j 번째(rephrase.md §3.1)."""
    if legal:
        combos = [("quoted_explain", a) for a in audiences]
    else:
        combos = [(s, a) for s in styles if s in STYLES_IMPLEMENTED for a in audiences]
    order = sorted(combos, key=lambda c: (G.sha_hex(f"assign:{seed}:{unit_id}:{c[0]}/{c[1]}"), c))
    return order[j % len(order)]


def axes_for(stratum: str, style: str) -> dict[str, str]:
    """묶음 compose 틀의 `{축}` 값(엔진 설계 §E4.2) — 갈래·문체와, 문체·갈래에서 정해지는 skill 이름. 폴더 이름은 지금 이름 그대로.
    `style_skill` = 인용 풀이는 `rp-law-quoted-explain`, 나머지는 `rp-style-<문체>`(밑줄은 줄표). `law_verbatim_skill` = 법령·행정규칙 층만 판정에 붙는 `rj-law-verbatim`(아니면 빈 값 → 건너뜀)."""
    return {
        "stratum": stratum,
        "style": style,
        "style_skill": "rp-law-quoted-explain"
        if style == "quoted_explain"
        else "rp-style-" + style.replace("_", "-"),
        "law_verbatim_skill": "rj-law-verbatim" if stratum in LEGAL_STRATA else "",
    }


def styles_for(p: RephraseParams, stratum: str) -> Sequence[str]:
    """갈래의 허용 문체 — styles_by_stratum 에 갈래가 있으면 그 목록, 아니면 styles(판 2.4. 표가 null 이면 이전과 같음)."""
    return (p.styles_by_stratum or {}).get(stratum) or p.styles


def _spec(
    name: str, fn: Callable[[Mapping[str, Any]], Any], *, self_check: bool = False
) -> G.ToolSpec:
    """LLM 도구 하나 — 정의(name·description·parameters)는 묶음 `tools/<name>.json` 바이트 그대로, 코드는 실행 함수만(엔진 설계 §E4.3)."""
    d = PK.pack().tool_def(name)
    return G.ToolSpec(d["name"], d["description"], d["parameters"], fn, self_check=self_check)


def neighbor_tool(env: Any, unit: Unit) -> G.ToolSpec:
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
        t = env.neighbors.get((unit.doc_id, unit.n + (-1 if which == "prev" else 1)))
        return {"found": t is not None, "text": t}

    return _spec("read_neighbor", fn)


def check_draft_tool(env: Any, unit: Unit) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        text = str(a.get("text") or "")
        res = run_fact_checks(env, unit, text)
        bad = G.FC.failures(res)
        if not bad:
            return {"passed": True, "problems": []}
        return {
            "passed": False,
            "problems": explain_failures(env, unit, bad, text),
            "안내": "지적된 곳만 고쳐 다시 확인하십시오(나머지는 그대로).",
        }

    return _spec("check_draft", fn, self_check=True)


def law_name_tool(env: Any) -> G.ToolSpec:
    def fn(a: Mapping[str, Any]) -> Any:
        return {
            "name": env.law_names.get(
                unicodedata.normalize("NFC", str(a.get("abbr") or "").strip())
            )
        }

    return _spec("law_full_name", fn)


def gen_tools(env: Any, unit: Unit) -> list[G.ToolSpec]:
    tools = [neighbor_tool(env, unit)]
    if env.p.self_check_tool:
        tools.append(check_draft_tool(env, unit))
    if unit.legal:
        tools.append(law_name_tool(env))
    return tools


def read_source_tool(env: Any, unit: Unit) -> G.ToolSpec:
    """판정 도구 read_source — 원문 조각 글(또는 start~end 코드포인트 구간)."""
    del env

    def read_source(a: Mapping[str, Any]) -> Any:
        s, e = a.get("start"), a.get("end")
        s = s if isinstance(s, int) and s >= 0 else 0
        e = e if isinstance(e, int) and e > s else len(unit.text)
        return {
            "text": unit.text[s:e],
            "start": s,
            "end": min(e, len(unit.text)),
            "length": len(unit.text),
        }

    return _spec("read_source", read_source)


def verify_quote_tool(env: Any, unit: Unit) -> G.ToolSpec:
    """판정 도구 verify_quote — 인용 여럿을 한 번에 대조(판 2.4). 실행 함수는 엔진 `verify_quotes_tool`, 정의는 묶음 `tools/verify_quote.json`."""
    del env
    return G.verify_quotes_tool(unit.text, PK.pack().tool_def("verify_quote"))


def judge_tools(env: Any, unit: Unit, c1: G.C1Result | None = None) -> list[G.ToolSpec]:
    """판정 도구 — read_source·read_neighbor·verify_quote(quotes 목록). c1 은 더는 도구로 주지 않음(사용자 메시지 요약 — judge_text)."""
    del c1
    return [read_source_tool(env, unit), neighbor_tool(env, unit), verify_quote_tool(env, unit)]


# ───────────────────────────── 맥락(context 플러그인) ─────────────────────────────


def preserve_list_context(unit: Unit, p: RephraseParams) -> dict[str, str]:
    """사용자 메시지 틀의 보존 목록·어체 줄 자리 값 — 켠 검사(`fact_checks` 의 hedges)와 경계어·어체 파라미터를 읽음(reads_params)."""
    on_hedges = "hedges" in (p.fact_checks or []) or "qualifiers" in (p.fact_checks or [])
    lv = speech_level_of(p, unit.audience)
    return {
        "checklist": checklist_block(
            unit.text,
            p.boundary_terms,
            legal=unit.legal,
            style=unit.style,
            extra_lines=SCK.qualifier_lines(unit.text) if on_hedges else (),
        ),
        "speech_line": f"어체: {SPEECH_LINE[lv]}\n" if lv else "",
    }


# ───────────────────────────── 엔진 플러그인 꼴(PluginCtx 첫 인자 — 엔진 설계 §E5.1) ─────────────────────────────
# 아래 함수들은 엔진 흐름(`packflow`)이 이름으로 골라 부른다. 구현은 위의 같은 코드(`axes_for`·`preserve_list_context`·피드백·도구)이고, 여기서는 엔진 호출 꼴로 감싸기만 한다.


def assign_axes(ctx: Any) -> dict[str, str]:
    """`assign` 플러그인 `rp.assign` — 단위의 skill 이어 붙이는 축(갈래·문체). 문체·독자 **고르기**는 단위 나누기(`units_from`)가 `assign` 함수로 이미 함."""
    return axes_for(ctx.unit.stratum, ctx.unit.style)


def context_slots(ctx: Any, cell: str, text: str | None) -> dict[str, str]:
    """`context` 플러그인 `rp.preserve_list` — 칸의 사용자 메시지 틀 자리 값. 생성 칸: 독자 목적·문체·어체 줄·보존 목록. 판정·망침 칸: 문체와 기계 1차 검사 요약(1차 결과가 없으면 그 뜻의 글)."""
    del text
    u = ctx.unit
    if cell == "gen":
        return {
            "audience": AUDIENCE_PURPOSE.get(u.audience, u.audience),
            "style": u.style,
            **preserve_list_context(u, ctx.params),
        }
    if cell in ("judge", "probe"):
        return {"style": u.style, "c1_summary": G.c1_summary_text(ctx.state.c1, RC.labels())}
    return {}


def neighbors_context(ctx: Any, cell: str, text: str | None) -> dict[str, str | None]:
    """`context` 플러그인 `rp.neighbors` — 같은 문서의 앞·뒤 조각 글(자리 값 — 지금 프롬프트 틀은 쓰지 않고 도구 read_neighbor 가 같은 색인을 씀)."""
    del cell, text
    u, nb = ctx.unit, ctx.shared.neighbors
    return {"prev": nb.get((u.doc_id, u.n - 1)), "next": nb.get((u.doc_id, u.n + 1))}


def law_names_context(ctx: Any, cell: str, text: str | None) -> dict[str, str]:
    """`context` 플러그인 `rp.law_names` — 법령 약칭 → 정식 이름 표는 도구 law_full_name 이 같은 표를 직접 쓰므로 프롬프트 자리 값은 없음."""
    del ctx, cell, text
    return {}


def c1_feedback(ctx: Any, res: Any, g: Any) -> str:
    """`feedback` 플러그인 `rp.c1_feedback` — C1 탈락 → 위치·고칠 방향이 있는 쉬운 말 피드백(지난 초안은 상태에서)."""
    return feedback_of(res, g, env=ctx.shared, unit=ctx.unit, text=ctx.state.text)


def c2_feedback(ctx: Any, jo: Any, text: str) -> str | None:
    """`feedback` 플러그인 `rp.c2_feedback` — 2차 판정 탈락(`verdict = fail`)의 쉬운 말 피드백."""
    return c2_feedback_of(ctx.unit, jo, text)


def tool_read_neighbor(ctx: Any) -> G.ToolSpec:
    return neighbor_tool(ctx.shared, ctx.unit)


def tool_check_draft(ctx: Any) -> G.ToolSpec | None:
    """생성 칸의 자기 점검 도구 — 파라미터 `self_check_tool` 이 꺼져 있으면 이 단위에 안 붙음."""
    return check_draft_tool(ctx.shared, ctx.unit) if ctx.params.self_check_tool else None


def tool_law_full_name(ctx: Any) -> G.ToolSpec | None:
    """법령·행정규칙 층 단위에만 붙는 약칭 조회 도구."""
    return law_name_tool(ctx.shared) if ctx.unit.legal else None


def tool_read_source(ctx: Any) -> G.ToolSpec:
    return read_source_tool(ctx.shared, ctx.unit)


def tool_verify_quote(ctx: Any) -> G.ToolSpec:
    return verify_quote_tool(ctx.shared, ctx.unit)


#: 글 없이 코드가 내는 형식 탈락의 쉬운 말(글 두 개로 풀 수 없는 것)
HARD_WHY = {
    "c1.form_parse": "구조 출력(text 하나)을 읽지 못했습니다 — 구조 출력 도구로 text 만 내십시오",
    "c1.refusal": "거절·사과 투의 글이 나왔습니다 — 원문을 다르게 쓴 글만 내십시오",
    "c1.empty_form": "내용이 비었거나 빈 양식입니다 — 원문 전체를 다르게 쓴 글을 내십시오",
    "c1.think_leak": "생각 과정이 글에 섞였습니다 — 결과 글만 내십시오",
    "c1.truncated": "글이 중간에 잘렸습니다 — 더 간결하게 써서 끝까지 내십시오",
    "c1.call_limit": "도구 호출 횟수를 넘겼습니다 — 도구는 꼭 필요할 때만 쓰고 바로 답하십시오",
}


def explain_failures(
    env: Any, unit: Unit, failed: Sequence[Mapping[str, Any]], text: str
) -> list[str]:
    """탈락 검사들을 위치·고칠 방향이 있는 쉬운 한국어 줄 목록으로(≤ 8줄·≤ 1,500자 — FC.format_failures). 다양성 탈락(판 2.11)은 복사 구간을 보이는 줄로 따로(≤ 6줄)."""
    div = [f for f in failed if f["check"] == D.CHECK_ID]
    others = [
        f for f in failed if f["check"] != D.CHECK_ID
    ]  # 판 2.13 — 합친 검사는 탈락한 갈래마다 위치·고칠 방향을 rpcheck 가 말함(한 번에 8줄·1,500자 안)
    lines = (
        RC.explain_failures(
            others,
            unit.text,
            text,
            legal=unit.legal,
            style=unit.style,
            boundary_terms=env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
            boundary_on=bool(env.p.boundary_terms),
            known_names=env.law_names.values(),
            speech_level=speech_level_of(env.p, unit.audience),
        )
        if others
        else []
    )
    if div:
        lines += [
            f"[다양성] {x}"
            for x in D.explain(
                unit.text,
                text,
                diversity_of(env, unit, text),
                unit.style,
                env.p.boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
            )
        ]
    return lines


def feedback_of(
    res: G.C1Result,
    g: G.GenAttempt,
    *,
    env: Any = None,
    unit: Unit | None = None,
    text: str | None = None,
) -> str:
    """재시도 피드백 — 탈락마다 위치·고칠 방향을 쉬운 말로, 지난 초안을 함께 주고 「지적된 곳만 고쳐」 다시 내게 함.
    env·unit·text 가 없으면(옛 호출) 검사 id 별 한 줄 detail 만."""
    del g
    hard = [f for f in res.failed if f["check"] in HARD_WHY]
    soft = [f for f in res.failed if f["check"] not in HARD_WHY]
    lines = ["[재시도 피드백]", "지난 시도의 초안이 다음 이유로 탈락했습니다."]
    if env is None or unit is None or text is None:
        lines += [f"- {f['check']}: {f['detail']}" for f in res.failed]
        return "\n".join(lines) + "\n"
    lines += [f"- {HARD_WHY[f['check']]}" for f in hard]
    if soft:
        lines += [f"- {x}" for x in explain_failures(env, unit, soft, text)]
    if text and not {f["check"] for f in hard} - {"c1.think_leak"}:
        div = any(f["check"] == D.CHECK_ID for f in soft)
        lines += [
            "아래 지난 초안에서 위 「다양성」 지적 구간은 문장 구조부터 새로 쓰고, 다른 지적된 곳은 그 곳만 고쳐 다시 내십시오(지적되지 않은 값·단서는 그대로)."
            if div
            else "아래 지난 초안에서 지적된 곳만 고쳐 다시 내십시오(나머지는 그대로).",
            "<지난초안>",
            text,
            "</지난초안>",
        ]
    else:
        lines.append("처음부터 다시 쓰되 위 문제를 피하십시오.")
    return "\n".join(lines) + "\n"


# ───────────────────────────── 판정 탈락 되돌림(판 2.9) ─────────────────────────────

#: 점검 항목 → 쉬운 말 이름(피드백 줄머리)
ITEM_LABEL = {
    "facts_kept": "원문의 문장·항목(목록·표 포함)이 모두 있음",
    "conditions": "조건·요건·단서·한정어 보존",
    "strength": "의무·허용·금지·간주·정도어·부정의 세기",
    "numbers": "숫자·날짜·경계어",
    "legal_terms_kept": "법령 문언·법률 용어·인용 글자",
    "nothing_added": "원문에 없는 내용·구조 표지를 더하지 않음",
    "natural_korean": "자연스러운 한국어·형식 찌꺼기 없음",
}
#: 점검 항목 → 고칠 방향(문체와 무관한 것)
ITEM_FIX = {
    "facts_kept": "원문의 문장·항목이 초안에서 빠졌습니다(합쳐진 목록·표의 줄 포함) — 빠진 문장·항목(제목·저자·각주 설명 포함)을 모두 다시 넣고, 목록·표는 원문과 같은 수로 두십시오",
    "conditions": "원문의 조건·요건·「다만」 단서·한정어(「급」·「대상이 된」·「주·정차」)가 빠지거나 바뀌었습니다(조건이 단정으로 바뀜·걸린 대상이 달라짐·「하고/하거나」 접속이 바뀜 포함) — 같은 대상에 같은 조건이 걸리게 원문 표현에 가깝게 되돌리고 원문에 없는 단서를 만들지 마십시오",
    "strength": "말의 세기가 바뀌었습니다 — 「하여야 한다/할 수 있다/아니 된다/본다」, 정도어·완곡(「일부」·「~것으로 알려져 있다」·「~경우가 많다」)·권장어(「가급적」)·부정과 긍정을 원문과 같은 자리·같은 세기로 두십시오",
    "numbers": "숫자·날짜·기간·횟수·조문 번호나 경계어(이상·이하·초과·미만·이내)의 뜻이 원문과 다릅니다 — 값과 기간 단위는 원문 그대로 두십시오",
    "legal_terms_kept": "법령 문언·법률 용어·정의된 용어·따옴표 인용의 글자가 다른 말로 바뀌었습니다 — 원문의 낱말 그대로 되돌리십시오",
    "natural_korean": "한국어가 어색하거나 형식 찌꺼기가 있습니다(비문·번역투·어체 혼용·되풀이·오타·끊긴 문장·글자 그대로의 「\\n」·꼬리표) — 해당 문장만 자연스럽게 고치고 찌꺼기는 걷어 내십시오",
}
#: 점검 항목 중 문체에 따라 고칠 방향이 달라지는 것 — 문체 → 문안(없으면 `"*"`)
ITEM_FIX_BY_STYLE = {
    "nothing_added": {
        "*": "원문에 없는 결론·평가·추측·제목·머리말·풀이·사실, 또는 원문에 없는 소제목·글머리표·번호 목록이 더해졌습니다 — 원문에 없는 문장·구조 표지를 모두 빼고 원문 내용만 풀어 쓰며 원문의 줄글은 줄글로 두십시오",
        "quoted_explain": "인용 뒤에 이어 쓴 풀이에 원문에 없는 조건·예·결론·평가가 들어갔거나 원문에 없는 소제목·번호가 생겼습니다 — 풀이는 인용한 조문을 쉬운 말로 다시 말하는 것으로만 쓰고(새 조건·예·결론 금지), 조문 구조를 그대로 따라가며 줄만 나누십시오",
        "structured_summary": "소제목이나 항목에 원문에 없는 해석·결론·평가·사실이 들어갔거나 문장이 다시 쓰였거나 번호 목록(「1)」·「a.」)이 새로 생겼습니다 — 글머리표(-)와 짧은 소제목은 쓰되, 소제목은 원문의 제목이나 원문 낱말로만 짓고(해석하는 말 금지), 항목은 원문 문장을 글자 그대로 옮기십시오(순서 바꿈·소제목 아래로 묶기만 허용, 번호는 새로 매기지 않음)",
    },
}
#: 점검 목록이 없거나 모두 true 인데 fail 인 판정(이유 코드만 있음)의 쉬운 말
REASON_FIX = {
    "meaning_changed": "뜻이 바뀐 곳이 있습니다",
    "fact_added": "원문에 없는 사실이 더해졌습니다",
    "fact_dropped": "원문의 사실이 빠졌습니다",
    "condition_changed": "요건·예외·단서·조건·숫자·세기가 바뀌었습니다",
    "scope_changed": "범위·대상이 바뀌었습니다",
    "law_text_altered": "법령 인용 글자가 바뀌었습니다",
    "unsupported_claim": "원문에 근거가 없는 주장이 있습니다",
    "unnatural_korean": "한국어가 어색합니다",
    "other": "점검 항목 가운데 어긋난 것이 있습니다",
}
C2_FB_QUOTES = 5  #: 피드백에 보이는 검수 인용 수
C2_FB_QUOTE_CHARS = 90  #: 인용 한 개의 최대 글자
C2_FB_MAX_CHARS = 2400  #: 지난 초안을 뺀 피드백의 최대 글자


def c2_failed_items(jo: G.JudgeOutcome) -> list[str]:
    """판정이 ok = false 로 낸 점검 항목(점검 목록 순서) — 점검 목록이 없는 판정이면 빈 목록."""
    return [c["item"] for c in (jo.result.checklist or []) if not c.get("ok")]


def c2_feedback_of(unit: Unit, jo: G.JudgeOutcome, text: str) -> str | None:
    """판 2.9 — 2차 판정 탈락(`verdict = fail`)을 쉬운 한국어 피드백으로: 어긋난 점검 항목·이유 코드마다 고칠 방향, 판정이 근거로 든 원문 문장(위치 포함), 지난 초안과
    「지적된 곳만 고쳐」 안내. 판정 쪽 문제(해석 실패·인용 없음·호출 상한)이거나 내용이 없으면 None(상태 기계가 `outcome == "fail"` 일 때만 부름 — 방어로 한 번 더 거름).
    판정의 이전 의견은 재시도 글의 새 판정에 넘기지 않음(여기서는 생성 쪽 피드백만 만듦)."""
    r = jo.result
    if r.outcome != "fail" or not text.strip():
        return None
    lines = ["[재시도 피드백]", "지난 시도의 초안을 검수자가 다음 이유로 탈락시켰습니다."]
    items = c2_failed_items(jo)
    for it in items:
        by_style = ITEM_FIX_BY_STYLE.get(it)
        fix = (by_style.get(unit.style) or by_style["*"]) if by_style else ITEM_FIX.get(it, "")
        if fix:
            lines.append(f"- [{ITEM_LABEL.get(it, it)}] {fix}")
    if not items:  # 점검 목록이 없는 판정 — 이유 코드로
        lines += [f"- {REASON_FIX[x]}" for x in r.reasons if x in REASON_FIX]
    if len(lines) <= 2:
        return None
    found = [q for q in r.quotes if q.get("found") and str(q.get("quote") or "").strip()]
    if found:
        total = max(1, len(G.norm_cmp(unit.text)))
        lines.append(
            "검수자가 판정의 근거로 든 원문 문장입니다 — 이 문장과 그 둘레가 초안에 같은 뜻으로 있는지 먼저 확인하십시오:"
        )
        for q in found[:C2_FB_QUOTES]:
            pos = G.verify_quote(q["quote"], unit.text)["start"]
            where = f"원문 앞에서 약 {round(100 * pos / total)}% 지점 · " if pos is not None else ""
            qt = " ".join(str(q["quote"]).split())
            qt = qt if len(qt) <= C2_FB_QUOTE_CHARS else qt[: C2_FB_QUOTE_CHARS - 1] + "…"
            claim = " ".join(str(q.get("claim") or "").split())[:50]
            lines.append(f"  · {where}'{qt}'" + (f" (검수 메모: {claim})" if claim else ""))
    head = "\n".join(lines)
    if len(head) > C2_FB_MAX_CHARS:
        head = head[: C2_FB_MAX_CHARS - 1] + "…"
    return (
        head
        + "\n위 지적된 곳만 고쳐 다시 내십시오 — 지적되지 않은 문장은 아래 지난 초안 그대로 두고, 고치면서 새로운 문제(다른 값·조건·단서가 빠지거나 생김)를 만들지 마십시오."
        + "\n<지난초안>\n"
        + text
        + "\n</지난초안>\n"
    )


def checklist_block(
    text: str,
    boundary_terms: Sequence[str] | None = None,
    *,
    legal: bool = False,
    style: str | None = None,
    extra_lines: Sequence[str] = (),
) -> str:
    """사용자 메시지의 「보존 목록」 — 원문에서 결정적으로 뽑은 값·경계어·조문·양태·단서·부정·표와(판 2.9) 정도어·완곡 표현·법령 문언·정의어·조건 구절(비면 빈 글).
    같은 원문 → 같은 글. `legal` = 법령·행정규칙 층(개정 문언 「…로 한다」 도 목록에 올림). 판 2.10: 법령 인용 + 풀이·구조 요약은 항 번호·개정 이력 표지도 목록에 올림."""
    lines = FC.preservation_checklist(
        text,
        boundary_terms or FC.DEFAULT_BOUNDARY_TERMS,
        extras=True,
        legal=legal,
        marks=legal or style == "structured_summary",
    )
    lines = [*lines, *extra_lines]  # 판 2.12 — qualifiers 검사를 켰을 때 한정어·권장어 줄
    if not lines:
        return ""
    head = (
        "다르게 쓰더라도 아래는 원문과 같게 남아야 합니다(숫자 표기를 바꾸는 것은 허용, 값은 그대로). "
        "목록의 값은 하나도 빠짐없이 글에 쓰고, 목록에 없는 개수·값을 새로 세어 쓰지 않습니다:"
    )
    return "\n<보존 목록>\n" + head + "\n" + "\n".join(lines) + "\n</보존 목록>\n"


def user_prompt(
    unit: Unit,
    feedback: str | None,
    speech_level: str | None = None,
    boundary_terms: Sequence[str] | None = None,
    extra_lines: Sequence[str] = (),
) -> str:
    return render(
        PK.pack().prompt("gen"),
        {
            "unit_id": unit.id,
            "audience": AUDIENCE_PURPOSE.get(unit.audience, unit.audience),
            "style": unit.style,
            "speech_line": f"어체: {SPEECH_LINE[speech_level]}\n" if speech_level else "",
            "feedback": (feedback + "\n") if feedback else "",
            "source": unit.text,
            "checklist": checklist_block(
                unit.text,
                boundary_terms,
                legal=getattr(unit, "legal", False),
                style=getattr(unit, "style", None),
                extra_lines=extra_lines,
            ),
        },
    )


# ───────────────────────────── 단위 나누기(units 플러그인) ─────────────────────────────


#: 법령·행정규칙 부칙 조각 표지(조각 `metadata.doc_kind`) — sftgen `sgtypes.ADDENDA_DOC_KINDS` 와 같은 값(D2-0493 ②·D2-0498 ②)
ADDENDA_DOC_KINDS = ("law_addenda", "admrul_addenda")


def is_addenda(row: Mapping[str, Any]) -> bool:
    """법령·행정규칙 부칙 조각인가 — 조각 레코드 `metadata.doc_kind`(결정적 표지, 본문 글자 추측 아님)."""
    return (row.get("metadata") or {}).get("doc_kind") in ADDENDA_DOC_KINDS


def run_rows(
    p: RephraseParams, rows: Sequence[Mapping[str, Any]]
) -> tuple[list[Any], SEL.Selection]:
    """이 run 의 조각 — id 순 → 해시 몫·원천별 부분 몫(엔진 gc-11 `selection.take_rows`) → 표본 실행 `limit`. 두 번 적용해도 같음(멱등)."""
    out = sorted(rows, key=lambda r: r["id"])
    out, sel = SEL.take_rows(p, out, lambda r: stratum_of(r, p.strata))
    if p.limit is not None:
        out = take_spread(out, p.limit, lambda r: stratum_of(r, p.strata))
    return out, sel


def held_view_of(p: RephraseParams, held: Any, rows: Sequence[Mapping[str, Any]]) -> HM.HeldView:
    """보존 판정 꼴 — `held_granularity = item` 이면 엔진 gc-10 `HeldUnits`(문서째·조항)를 조각 대응(heldmap)으로,
    doc(옛 동작)이면 보존 단위가 하나라도 있는 문서 전부를 문서째로. `rows` 는 **몫으로 거르기 전 입력 전부**(앞 조각에서 이어지는 조를 찾는 색인)."""
    if isinstance(held, HM.HeldView):
        return held
    if p.held_granularity == "item" and hasattr(held, "items"):
        return HM.held_view(held, [HM.chunk_of(r) for r in rows])
    docs = held.docs if hasattr(held, "docs") else held
    return HM.held_view(set(docs or ()), [])


def units_from(
    ctx: Any, rows: list[dict[str, Any]], held: Any
) -> tuple[list[Unit], list[G.UnitOutcome]]:
    """`units` 플러그인 `rp.units` — 첫 인자는 엔진 꼴 `PluginCtx`(`for_build`: 파라미터만 있는 맥락, 엔진 설계 §E5.1 〔판 3〕).
    `held` = 보존 판정 꼴(`HeldView` — `_prepare` 가 입력 전부로 지음) 또는 엔진 `HeldUnits`·옛 문서 id 집합."""
    p: RephraseParams = ctx.params
    hv = held_view_of(p, held, rows)
    rows, _sel = run_rows(p, rows)
    units: list[Unit] = []
    skipped: list[G.UnitOutcome] = []
    for r in rows:
        c = r["metadata"]["chunk"]
        why = None
        hk: str | None = None
        om = r["metadata"].get("origin_method")
        if om not in (None, "human"):
            why = "generated_input"
        elif c["short"] or len(r["text"].strip()) < p.min_chars:
            why = "short"
        else:
            hk = hv.verdict(HM.chunk_of(r))[0]
            if hk is not None:
                why = "held_out"
        stratum = stratum_of(r, p.strata)
        if why is None and stratum is None:
            why = "out_of_scope"
        if why is None:
            why = SEL.gate_reason(p, r, stratum)  # 소관·원천 필드 거름(엔진 gc-11) — 기본 꺼짐
        if why is None and p.exclude_addenda and is_addenda(r):
            why = "addenda"
        if why is None and FC.table_share(r["text"]) > TABLE_HEAVY_SHARE:
            why = "table_heavy"
        if why:
            o = G.UnitOutcome(r["id"], "skipped", reasons=[why])
            o.extra = {"split": (c.get("pilot") or {}).get("split")}
            if why == "held_out" and p.held_granularity == "item":
                o.extra["held"] = hk  # doc·item·unsure(조항 단위 run 만 — 옛 줄 모양 그대로)
            skipped.append(o)
            continue
        assert stratum is not None
        style, aud = assign(
            r["id"],
            p.seed,
            legal=stratum in LEGAL_STRATA,
            styles=styles_for(p, stratum),
            audiences=p.audiences,
        )
        units.append(
            Unit(
                r["id"],
                r["text"],
                r["source"],
                stratum,
                c["doc_id"],
                c["n"],
                c["sha256"],
                (c.get("pilot") or {}).get("split"),
                style,
                aud,
                r,
            )
        )
    return units, skipped
