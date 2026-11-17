# SPDX-License-Identifier: Apache-2.0
"""해석례 극성 판정 `pol-1`(계약 상수 — docs/tools/trainset.md §5 T12·§5.9) — 회답 첫 문장 끝말의 극성 시작어 목록.

판정자는 원천 글의 구조(해석례 문서의 `## 질의요지`·`## 회답` 구간)와 닫힌 끝말 표뿐 — 모델 호출 0.
① 질의가 「예/아니오」로 답할 하나의 물음이어야 함: 질의요지 본문(「< 질의 배경 >」 앞)에 물음이 하나(「?」 하나 또는 「…지 여부」), 하위 물음 표지(「나.」) 없음,
   의문사(어떤·어떻게·무엇·누구·언제·어디·어느·얼마·몇·왜)·선택 물음(「아니면」)·필요조건 물음(「…야만」·「비로소」)·이어 붙인 물음(「…지 및」) 없음.
② 회답 첫 문장(「가. 질의 가에 대해」 같은 머리 줄로 시작하면 판정하지 않음, 조건을 붙인 답 「한하여」·「경우에만」·「외에는」 도 판정하지 않음)의
   끝말을 감싼 말(「…다고 할 것입니다」)을 벗긴 뒤 아래 표의 차례로 맞춤 — 먼저 맞는 줄이 이김. 판정하지 않음(None) 줄이 부정·긍정 줄보다 앞.
③ 질의 끝 꼴과 회답 시작어가 맞물려야 함(「…수 있는지」 ↔ 수 있다/없다·아니다, 「…야 하는지」 ↔ 야 한다·아니다, 그 밖은 질의 끝 어절의 줄기가 회답 끝말에).
표를 한 줄이라도 바꾸면 새 판(`pol-2`) — 검수 시트를 다시 뽑아 다시 검수(Q2-170 잠정 ③). 첫 값은 구현 회차 4 의 원천 표본(§18.7)에서 정했다.
"""

from __future__ import annotations

import re

POL_VERSION = "pol-1"
YES = "된다"
NO = "안 된다"
LABELS = (YES, NO)

_WS = re.compile(r"\s+")
_QSEC = re.compile(r"(?:^|\n)## 질의요지\n(.*?)(?=\n## |\Z)", re.S)
_ASEC = re.compile(r"(?:^|\n)## 회답\n(.*?)(?=\n## |\Z)", re.S)
_BACKGROUND = re.compile(r"<\s*질의\s*배경\s*>|※\s*질의\s*배경|\[\s*질의\s*배경\s*\]")
_SUBQ = re.compile(r"(?:^|\s)나\s*[.)]\s*\S")
_WH = re.compile(
    r"어떤|어떻게|어떠한|무엇|누구|언제|어디|어느(?!\s*하나)|얼마|몇|왜"
)  # 조문 문구 「어느 하나에 해당」은 의문사가 아님
_ALT = re.compile(r"아니면|야만|비로소|지\s*및\s")
_ANSWER_HEAD = re.compile(r"^\s*(?:[가-하]\s*[.)]|\d+\s*[.)])\s*질의")
_SENT = re.compile(r"(?<=[다요])\.(?=\s|$)")
#: 끝말을 감싼 말 — 「…수 있다고 할 것입니다」 → 「…수 있다」
_WRAP = re.compile(r"(?:다|라)\s*(?:고)?\s*(?:할|볼|보아야\s*할)\s*것입니다$")
#: (시작어, 극성 | None = 판정하지 않음, 정규식) — 감싼 말을 벗긴 끝말에 `search`, 먼저 맞는 줄이 이김
CUE_TABLE: tuple[tuple[str, str | None, str], ...] = (
    (
        "이중 부정",
        None,
        r"(?:없|않|아니하)는\s*것(?:은|이|도)\s*(?:아닙니다|아니다)$|(?:않|아니하|없)(?:는다|다|는)고?\s*(?:볼|할)\s*수\s*(?:는|도)?\s*없(?:다|습니다)$",
    ),
    ("않아도 된다", None, r"(?:않|아니하)(?:아|여)?도\s*(?:됩니다|된다)$"),
    ("필요·의무 없음", None, r"(?:필요|의무)(?:가|는|도)?\s*없(?:다|습니다)$"),
    ("수 없다", NO, r"수\s*(?:는|도)?\s*없(?:다|습니다)$"),
    (
        "지 않다",
        NO,
        r"지\s*(?:는|도)?\s*(?:않|아니하)(?:는다|다|습니다|한다|합니다|니합니다)$|지\s*(?:는|도)?\s*아니합니다$",
    ),
    ("아니다", NO, r"아닙니다$|아니다$"),
    ("기 어렵다", NO, r"기\s*(?:는|도)?\s*어렵(?:다|습니다)$"),
    ("불가능하다", NO, r"불가능(?:하다|합니다)$"),
    ("수 있다", YES, r"수\s*(?:도)?\s*있(?:다|습니다)$"),
    (
        "해당·포함·적용된다",
        YES,
        r"(?:해당|포함|적용|인정|허용|위반|위배|준용)(?:된다|됩니다|한다|합니다)$",
    ),
    ("가능하다", YES, r"가능(?:하다|합니다)$"),
    ("대상이 된다", YES, r"대상이\s*(?:됩니다|된다)$"),
    ("해도 된다", YES, r"(?:해|하여|아|어)도\s*(?:됩니다|된다)$"),
    ("야 한다", "must", r"(?:야|여야)\s*(?:한다|합니다)$"),
)
_CUES = tuple((name, pol, re.compile(rx)) for name, pol, rx in CUE_TABLE)
#: ③ 질의와 회답이 같은 것을 묻고 답하나 — 질의 끝 꼴마다 받는 시작어, 그 밖은 질의 끝 어절의 줄기(「포함되는지」 → 「포함」)가 회답 끝말에 있어야 함
#: (「적용이 배제되는지?」에 「…적용됩니다」 처럼 물음과 답의 술어가 다르면 극성이 뒤집힐 수 있어 판정하지 않음)
_Q_CAN = re.compile(r"수\s*(?:도|는)?\s*있는지\s*(?:여부)?\s*[?？]?\s*$")
_Q_MUST = re.compile(r"(?:야|여야)\s*하는지\s*(?:여부)?\s*[?？]?\s*$")
_CAN_CUES = frozenset({"수 있다", "수 없다", "아니다"})
_MUST_CUES = frozenset({"야 한다", "아니다"})
_Q_LAST = re.compile(r"([가-힣]+)[^가-힣]*$")
_Q_SUFFIX = ("되는지", "하는지", "되지", "하지", "인지", "한지", "된지", "는지", "지")
_TAIL = 25
#: 회답 첫 문장이 조건을 붙인 답(「…경우에 한하여 해당합니다」·「…경우 외에는 …하여야 합니다」)이면 극성으로 줄이지 않음
_CONDITIONAL = re.compile(r"한하여|한해서?|경우에만|외에는")


def section(text: str, rx: re.Pattern[str]) -> str | None:
    m = rx.search(text)
    body = m.group(1).strip() if m else ""
    return body or None


def question_main(text: str) -> str | None:
    """질의요지 본문 — 「< 질의 배경 >」 앞까지, 공백을 하나로. 구간이 없으면 None."""
    q = section(text, _QSEC)
    if q is None:
        return None
    q = _BACKGROUND.split(q, maxsplit=1)[0]
    q = _WS.sub(" ", q).strip()
    return q or None


def answer_text(text: str) -> str | None:
    return section(text, _ASEC)


def first_sentence(answer: str) -> str:
    """회답 첫 문장 — 줄을 공백으로 이은 뒤 첫 「다.」·「요.」(뒤가 공백·끝)까지."""
    a = _WS.sub(" ", answer).strip()
    m = _SENT.search(a)
    return a[: m.end()] if m else a


def single_yes_no(q: str) -> bool:
    """질의가 「예/아니오」로 답할 하나의 물음인가(①)."""
    n_q = q.count("?") + q.count("？")
    if n_q > 1 or (n_q == 0 and not q.rstrip(". ").endswith("여부")):
        return False
    return not (_SUBQ.search(q) or _WH.search(q) or _ALT.search(q))


def judge(question: str | None, answer: str | None) -> tuple[str | None, str | None, str | None]:
    """(극성 | None, 시작어 | None, 회답 첫 문장 | None) — 극성이 None 이면 polarity_undetermined."""
    if not question or not answer:
        return None, None, None
    fs = first_sentence(answer)
    if not single_yes_no(question) or _ANSWER_HEAD.search(answer) or _CONDITIONAL.search(fs):
        return None, None, fs
    end = _WRAP.sub("다", fs.rstrip(" .").rstrip())
    for name, pol, rx in _CUES:
        if rx.search(end):
            if pol is None or not same_question(question, name, end):
                return None, name, fs
            return (YES if pol == "must" else pol), name, fs
    return None, None, fs


def q_stem(question: str) -> str | None:
    """질의 끝 어절의 줄기 — 「…포함되는지?」 → 「포함」, 「…지 여부」 는 「여부」 앞 어절. 두 글자 미만이면 None."""
    q = re.sub(r"\s*여부\s*[?？.]?\s*$", "", question)
    m = _Q_LAST.search(q)
    if m is None:
        return None
    w = m.group(1)
    for suf in _Q_SUFFIX:
        if w.endswith(suf) and len(w) > len(suf):
            w = w[: -len(suf)]
            break
    return w if len(w) >= 2 else None


def same_question(question: str, cue: str, end: str) -> bool:
    """③ — 질의 끝 꼴과 회답 시작어가 맞물리나."""
    if _Q_CAN.search(question):
        return cue in _CAN_CUES
    if _Q_MUST.search(question):
        return cue in _MUST_CUES
    if cue == "야 한다":
        return False  # 「…야 하는지」를 묻지 않은 질의의 「…야 합니다」는 극성이 아님(산정 방법 등)
    st = q_stem(question)
    return st is not None and st in end[-_TAIL:]


def judge_doc(text: str) -> tuple[str | None, str | None, str | None, str | None, str | None]:
    """해석례 문서 → (극성, 시작어, 질의요지 본문, 회답 전체, 회답 첫 문장)."""
    q = question_main(text)
    a = answer_text(text)
    pol, cue, fs = judge(q, a)
    return pol, cue, q, a, fs
