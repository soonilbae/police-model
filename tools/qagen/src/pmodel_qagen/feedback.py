# SPDX-License-Identifier: Apache-2.0
"""qagen 재시도 피드백·자기 점검 도구 출력의 쉬운 한국어 문안(판 2.3 — 순수 함수).

검사 id(`qg.answer_not_in_question` 등)만 던지면 모델이 무엇을·어디를 고칠지 몰라 같은 실수를 되풀이한다(파일럿: C1 재시도 회복률 42~45%).
여기서는 걸린 검사마다 「어디가(질문·정답 구절의 짧은 발췌) · 왜 안 되고 · 어떻게 고치나」를 한 줄로 풀어 쓰고, 지난 시도의 글을 함께 보여
「지적된 부분만 고치라」고 한다. 길이는 항마다·전체로 자름. 결정적(같은 입력 → 같은 글) — 재시도 열쇠(feedback_sha256)가 안정해야 하므로.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

FEEDBACK_VERSION = "fb-1"
#: 항 하나·전체 길이 상한(글자 수) — 재시도 프롬프트가 길어져 본 문제를 가리지 않게
ITEM_MAX = 240
TOTAL_MAX = 1300
EXCERPT = 48


def _cut(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _around(text: str, needle: str, width: int = EXCERPT) -> str:
    """text 에서 needle(공백·부호 무시)이 나오는 자리 둘레의 발췌 — 못 찾으면 글머리."""
    i = text.find(needle)
    if i < 0:
        # 공백 차이로 못 찾으면 띄어쓰기를 걷고 찾아 대략의 위치를 보여줌
        flat = re.sub(r"\s+", "", text)
        j = flat.find(re.sub(r"\s+", "", needle))
        if j >= 0:
            # flat 위치를 원문 위치로 되돌림
            cnt = 0
            for k, ch in enumerate(text):
                if not ch.isspace():
                    if cnt == j:
                        i = k
                        break
                    cnt += 1
    if i < 0:
        return _cut(text, width)
    a = max(0, i - width // 3)
    b = min(len(text), i + len(needle) + width // 3)
    return ("…" if a > 0 else "") + text[a:b] + ("…" if b < len(text) else "")


_KIND_TEXT = {
    "numbers": "정답 문장에 없는 수치·날짜 {d}",
    "boundary_pairs": "정답 문장에 없는 「수치 + 경계어」 짝 {d}",
}


def explain(
    check: str,
    detail: str,
    *,
    text: str,
    span: str,
    out_key: str = "question",
    titles: Sequence[str] = (),
    form: str = "span_question",
) -> list[str]:
    """걸린 검사 하나 → 쉬운 한국어 문장들(보통 하나, fact_preserve 는 종류마다). 검사 id 는 글에 넣지 않음."""
    kind = "진술" if out_key == "statement" else "질문"
    ex = _cut(text, EXCERPT * 2)
    d = detail or ""
    if check == "c1.form_parse":
        if "정확히 한 번" in d:
            n = text.count(span)
            if n == 0:
                return [
                    f"진술에 정답 구절 「{_cut(span, 30)}」 이 없습니다 — 원문 표기 그대로(숫자·날짜의 표기, 띄어쓰기, 마침표까지) 진술에 정확히 한 번 넣으십시오. "
                    "날짜를 「2016년 3월 18일」처럼 고쳐 쓰거나 숫자를 말로 풀지 마십시오"
                ]
            return [
                f"진술에 정답 구절 「{_cut(span, 30)}」 이 {n}번 들어 있습니다 — 정확히 한 번만 쓰십시오"
            ]
        if "질문 꼴" in d:
            return [
                f"진술 「{ex}」 이 질문 꼴입니다(의문·발문 어휘) — 「…한다」·「…이다」로 끝나는 평서문 한 문장으로 쓰십시오"
            ]
        if "빈칸" in d:
            return [
                f"{kind}에 빈칸·정답 자리표시({_cut(d, 40)})가 남아 있습니다 — 자리표시 대신 의문사(누구·무엇·어떤·언제·몇)로 묻는 문장을 쓰십시오"
            ]
        return [
            f"최종 답이 구조 출력 도구의 `{out_key}` 칸에 문장 하나로 담기지 않았습니다 — 도구를 불러 `{out_key}` 에 {kind} 한 문장만 담아 답하십시오"
        ]
    if check == "qg.span_in_source":
        if "참 진술에 정답 구절이 없음" in d:
            return explain(
                "c1.form_parse",
                "정확히 한 번",
                text=text,
                span=span,
                out_key=out_key,
                titles=titles,
                form=form,
            )
        if "이 조각에 없음" in d:  # 거짓 진술의 바꾼 이름 — 코드 몫(모델 글을 고쳐도 해결되지 않음)
            return [
                f"정답 구간 점검에서 걸렸습니다({_cut(d, 80)}) — 거짓으로 바꾸는 이름은 코드가 정하는 것이라 글을 고쳐도 달라지지 않습니다. 정답 구절만 그대로 쓰십시오"
            ]
        return [
            f"정답 구간 점검에서 걸렸습니다({_cut(d, 80)}) — 정답 구절을 바꾸거나 다른 곳으로 옮기지 마십시오"
        ]
    if check == "qg.answer_not_in_question":
        if "측정값의 이름" in d:  # 판 3.3 — 질문이 묻는 것과 정답 종류가 어긋남
            return [
                f"{kind} 「{ex}」 이 묻는 것과 정답 「{_cut(span, 30)}」 의 종류가 맞지 않습니다 — 정답은 측정값(횟수·시간·거리…)의 이름인데 {kind}은 행위·자세·절차를 묻고 있습니다. "
                "정답 문장에서 정답이 가리키는 값을 묻는 말(「몇 회·얼마·몇 초」·「…을(를) 측정하는 횟수」)로 다시 쓰십시오"
            ]
        return [
            f"{kind} 「{_around(text, span if span in text else _first_item(d, span))}」 에 정답 구절 「{_cut(_first_item(d, span), 30)}」 이 "
            "그대로 들어 있습니다 — 정답 구절을 빼고, 그 자리를 의문사(누구·무엇·어떤·언제·몇)로 바꿔 물으십시오"
        ]
    if check == "qg.self_contained":
        if "법령 이름 없는 조항 번호" in d:
            return [
                f"{kind}에 법령 이름 없이 조항 번호({_cut(d, 40)})가 있습니다 — 「법 제78조」·「조례 제29조」·「제8조의2 제1항」 은 어느 법령인지 알 수 없어 혼자 서지 못합니다. "
                "조각 글에서 그 법령의 정식 이름을 찾아 「○○법 제N조」 로 쓰거나, 찾을 수 없으면 조항 번호를 빼고 그 조항이 말하는 내용을 풀어 쓰십시오"
            ]
        if "법령 이름" in d:
            nm = titles[0] if titles else ""
            return [
                f"{kind}에 법령 이름 「{_cut(nm, 40)}」 이 없습니다 — 법령 이름을 넣어 어느 법령인지 특정하십시오(약칭이면 `law_full_name` 으로 정식 이름을 확인)"
            ]
        if "개별 사건의 인물" in d:
            return [
                f"{kind}에 개별 사건의 인물·표현({_cut(d, 40)})이 있습니다 — 원고·피고·소외 N·망인·갑/을·익명(○○) 은 한 사건의 당사자라 원문 없이는 누구 이야기인지 알 수 없습니다. "
                "그 사건만의 사실을 묻지 말고, 사건과 무관하게 성립하는 규칙·정의·기준(법리·일반 지식)을 물으십시오"
            ]
        if "풀리지 않은 지시어" in d:
            return [
                f"{kind}에 {_cut(d, 70)} 이 있습니다 — 「동법」·「이러한」·「위 …」·「이 사건」·「제3항에 따라」 같은 말은 원문을 봐야 뜻이 서므로, 가리키는 대상(법령 이름·사건의 쟁점·의무의 내용)을 직접 풀어 쓰십시오"
            ]
        return [
            f"{kind} 「{ex}」 이 너무 짧아 혼자 서지 못합니다 — 정답 문장의 조건(주체·상황·요건)을 넣어 무엇을 묻는지 알 수 있게 쓰십시오"
        ]
    if check == "qg.key_named":
        nm = titles[0] if titles else ""
        if "조문 번호" in d:
            return [
                f"{kind}에 조문 번호가 없습니다({_cut(d, 80)}) — 이 문항은 지식을 이름으로 불러 묻는 연습이라, 법령 이름 「{_cut(nm, 40)}」 과 이 내용이 든 조문 번호를 함께 밝혀야 합니다"
                "(조각 글의 `## 제N조` 제목 줄의 번호)"
            ]
        if "핵심어" in d:
            return [
                f"{kind}에 묻는 대상의 이름이 없습니다({_cut(d, 80)}) — 정답 구절의 반대편 말(정의되는 용어·주체)을 질문에 그대로 쓰십시오. 「이것」「이 규정」 같은 말로 대신하지 않습니다"
            ]
        return [
            f"{kind}에 법령 이름 「{_cut(nm, 40)}」 이 없습니다 — 법령 이름을 넣어 어느 법령인지 특정하십시오(약칭이면 `law_full_name` 으로 정식 이름을 확인)"
        ]
    if check == "qg.application_ok":
        if "식별형" in d:  # 판 3.3 — 식별형 응용(주체·조치가 정답)
            return [
                f"응용 질문 「{ex}」 이 식별형 응용 꼴이 아닙니다({_cut(d, 120)}) — 안내의 순서대로 쓰십시오: ① 규칙의 조건을 채우는 사실만 담은 짧은 상황(정답 주체·조치는 쓰지 않음) ② 마지막 문장은 "
                "「이 상황에서 …(조치)를 하여야 하는 사람은 누구입니까?」 또는 「이 상황에 적용되는 조치는 무엇입니까?」 처럼 **「이 상황에서」 로 상황을 가리키며** 묻습니다. 상황을 지우면 정답을 알 수 없어야 합니다"
            ]
        if any(
            k in d
            for k in ("적용 판단", "상황 값", "규칙의 값", "예/아니오", "충족", "기준을 충족")
        ):
            # 판 3.2 — 적용 판단 점검(상황 값과 규칙 값의 비교): 이유를 그대로 알리고 올바른 꼴의 예를 보임
            return [
                f"응용 질문 「{ex}」 이 적용 판단이 아닙니다({_cut(d, 110)}) — 응용은 **상황의 값이 규칙의 기준을 충족하는지** 묻는 질문입니다. 안내에 적힌 상황의 값을 그대로 한 번 쓴 "
                "짧은 상황 뒤에 「…한 것은 규칙의 기준을 충족합니까?」 처럼 충족 여부를 묻고, 규칙의 값(정답 구절)은 질문에 쓰지 마십시오"
                "(예: 「○○법 제5조에 따를 때, 경찰관 A 는 접수한 지 10일 만에 서류를 처리했다. 이는 규칙이 정한 처리 기한을 지킨 것에 해당합니까?」)"
            ]
        return [
            f"응용 질문 「{ex}」 이 형식에 맞지 않습니다({_cut(d, 80)}) — 규칙 문장을 그대로 질문으로 바꾸지 말고, 일반 인물(「경찰관 A」「운전자 B」)이 나오는 짧은 상황 두세 문장 뒤에 "
            "질문 한 문장을 쓰십시오(예: 「○○법 제5조에 따를 때, 경찰관 A 는 …을 접수했다. …한 상태다. 이때 …은 얼마입니까?」). 상황에는 날짜·금액·고유 이름 없이 규칙 문장에 있는 조건만 씁니다. "
            "한 문장으로 쓰려면 「경찰관 A 가 …한 경우, …은 무엇입니까?」 처럼 인물이 나오는 상황절 + 쉼표 + 질문이어야 합니다"
        ]
    if check == "qg.no_context_attribution":
        ph = _first_quoted(d)
        return [
            f"{kind}에 「{ph}」 표현이 있습니다 — 주어진 글을 가리키는 말이라 혼자 서지 못합니다. 가리키는 대상을 직접 풀어 쓰십시오(예: 「이 사건」 대신 쟁점을 서술)"
        ]
    if check == "qg.no_metadata_question":
        ph = _first_quoted(d)
        return [
            f"{kind}에 서지 표현 「{ph}」 이 있습니다 — 시행일·사건번호·선고일·재판부·저자·출판 정보를 묻거나 쓰지 말고 내용(요건·기간·주체·정의·결론)을 물으십시오"
        ]
    if check == "qg.fact_preserve":
        out: list[str] = []
        for part in [p for p in d.split("; ") if p]:
            m = re.match(r"(\w+):\s*(.*)", part)
            k, v = (m.group(1), m.group(2)) if m else ("", part)
            if k in _KIND_TEXT:
                out.append(
                    f"{kind}에 {_KIND_TEXT[k].format(d=_cut(_clean_counter(v), 70))} 이 들어 있습니다 — 정답 문장에 있는 값만 쓰고, 공포일·조문·호 번호·다른 문장의 수치를 더하지 마십시오"
                )
            elif k == "polarity":
                out.append(
                    f"{kind}에 정답 문장에 없는 부정 표현(아니·않·없)이 더해졌습니다 — 부정의 수를 원문보다 늘리지 말고 원문의 긍정·부정을 그대로 두십시오"
                )
            elif k == "modality":
                out.append(
                    f"{kind}의 의무·허용·금지 표현(~하여야 한다 / ~할 수 있다 / ~하여서는 아니 된다)이 정답 문장에 없는 것입니다 — 정답 문장의 표현 그대로 쓰십시오"
                )
            elif k == "proviso":
                out.append(
                    f"{kind}에 정답 문장에 없는 단서(다만·단서)가 생겼습니다 — 단서를 더하지 마십시오"
                )
            else:
                out.append(
                    f"{kind}이 정답 문장의 조건을 바꿨습니다({_cut(part, 80)}) — 원문 조건 그대로 쓰십시오"
                )
        return out or [f"{kind}이 정답 문장의 조건을 바꿨습니다 — 원문 조건 그대로 쓰십시오"]
    if check == "qg.no_new_entities":
        return [
            f"원문에 없는 수·조문·법령 이름·사람 이름이 들어 있습니다({_cut(d, 90)}) — 원문에 있는 것만 쓰십시오"
        ]
    if check == "qg.language_purity":
        if "한국어가 아님" in d:
            return [
                f"{kind}이 한국어가 아닙니다({_cut(d, 60)}) — 원문(정답 문장)이 외국어여도 {kind}은 반드시 한국어로 쓰십시오. 외국어는 정답 구절·고유명사만 원문 그대로 남깁니다"
            ]
        if any(
            k in d
            for k in (
                "각주 번호",
                "빈칸",
                "끝맺지",
                "비문",
                "꼬리표",
                "글자 그대로",
                "닫히지",
                "두 문장",
            )
        ):
            return [
                f"{kind}의 형식이 깨졌습니다({_cut(d, 70)}) — 원문의 각주 번호·빈칸 표시·번호(①)·\\n 같은 찌꺼기를 지우고, 의문사를 뒤에 두어(「…은 무엇입니까?」) 끝맺은 한 문장으로 쓰십시오(진술은 주어와 서술어(…다)를 갖춘 온전한 한 문장, 괄호·따옴표는 닫아서)"
            ]
        return [
            f"{_cut(d, 60)} — 한국어로만 쓰십시오(필요한 「한글(漢字)」 병기 외에 한자·중국어 간체자를 섞지 마십시오)"
        ]
    if check == "c1.think_leak":
        return [
            "응답에 생각 과정이 섞였습니다 — 설명 없이 최종 답 하나만 구조 출력 도구로 내십시오"
        ]
    if check == "c1.empty_form":
        return [f"최종 답이 비었습니다 — {kind} 한 문장을 반드시 담으십시오(빈 문자열 금지)"]
    if check == "c1.refusal":
        return ["답을 거절하는 글이었습니다 — 정해진 정답 구절을 바탕으로 문장을 쓰십시오"]
    if check == "c1.truncated":
        return [f"답이 도중에 끊겼습니다 — {kind}을 더 짧은 한 문장으로 쓰십시오"]
    if check == "c1.call_limit":
        return [
            "도구를 너무 많이 불러 답을 내지 못했습니다 — 도구는 꼭 필요할 때만 쓰고, 마지막에는 반드시 구조 출력 도구로 답을 내십시오"
        ]
    if check == "qg.bm25_retrieve":
        return [
            f"{kind}이 원문 문장과 너무 달라 근거를 찾을 수 없습니다 — 정답 문장의 표현을 더 살려 쓰십시오"
        ]
    if check == "qg.eval_match":
        return [f"{kind}이 평가 문항과 같은 글입니다 — 다른 표현으로 쓰십시오"]
    return [
        f"{kind}이 점검에서 걸렸습니다({_cut(d, 100)}) — 정답 문장의 조건을 지키며 다시 쓰십시오"
    ]


def _first_quoted(d: str) -> str:
    m = re.search(r"['‘「](.+?)['’」]", d)
    return _cut(m.group(1), 30) if m else _cut(d, 30)


def _first_item(d: str, default: str) -> str:
    m = re.search(r"['‘「](.+?)['’」]", d)
    return m.group(1) if m else default


def _clean_counter(v: str) -> str:
    """「질문에만 있는 값 {'1명': 1}」 → 「'1명'」 꼴로 읽기 쉽게."""
    v = re.sub(r"^질문에만 있는 (?:값|짝)\s*", "", v)
    keys = re.findall(r"'([^']+)'", v)
    return "、".join(f"「{k}」" for k in keys[:4]) if keys else v


def build_feedback(
    failed: Sequence[Mapping[str, Any]],
    *,
    text: str | None,
    span: str,
    out_key: str = "question",
    titles: Sequence[str] = (),
    form: str = "span_question",
) -> str:
    """재시도 피드백 — 지난 시도의 글 + 걸린 문제(쉬운 말·위치·고치는 법). `[재시도 피드백]` 머리는 옛 판과 같음(시험·사용자 문서가 이 머리로 찾음)."""
    items: list[str] = []
    for f in failed:
        for msg in explain(
            str(f.get("check")),
            str(f.get("detail") or ""),
            text=text or "",
            span=span,
            out_key=out_key,
            titles=titles,
            form=form,
        ):
            msg = _cut(msg, ITEM_MAX)
            if msg not in items:
                items.append(msg)
    lines = ["[재시도 피드백]"]
    if text:
        label = "진술" if out_key == "statement" else "질문"
        lines.append(f"지난 시도의 {label}(고칠 대상): 「{_cut(text, 220)}」")
    lines.append(
        "다음 문제 때문에 탈락했습니다. 문제로 지적된 부분만 고치고, 문제 없는 부분(정답 문장의 조건·표현)은 그대로 유지해 다시 쓰십시오:"
    )
    total = 0
    for n, it in enumerate(items[:6], 1):
        if total + len(it) > TOTAL_MAX:
            break
        lines.append(f"{n}. {it}")
        total += len(it)
    return "\n".join(lines) + "\n"


def tool_report(
    failed: Sequence[Mapping[str, Any]],
    *,
    text: str,
    span: str,
    out_key: str = "question",
    titles: Sequence[str] = (),
    form: str = "span_question",
) -> dict[str, Any]:
    """자기 점검 도구(`check_question`)의 출력 — 통과 여부 + 문제마다 쉬운 말(위치·고치는 법). 검사 id 는 맨 id 만 돌려주지 않고 문장에 딸려 줌."""
    problems: list[str] = []
    for f in failed:
        for msg in explain(
            str(f.get("check")),
            str(f.get("detail") or ""),
            text=text,
            span=span,
            out_key=out_key,
            titles=titles,
            form=form,
        ):
            msg = _cut(msg, ITEM_MAX)
            if msg not in problems:
                problems.append(msg)
    if not problems:
        return {
            "passed": True,
            "problems": [],
            "next": "통과했습니다 — 이 글 그대로 구조 출력 도구로 답하십시오",
        }
    return {
        "passed": False,
        "problems": problems[:6],
        "next": "지적된 부분만 고쳐서 한 번 더 확인하거나, 고쳤다고 판단되면 구조 출력 도구로 답하십시오(같은 글을 반복해 확인하지 마십시오)",
    }
