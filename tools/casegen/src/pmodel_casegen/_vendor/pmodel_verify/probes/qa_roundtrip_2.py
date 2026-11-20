# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/qa_roundtrip_2.py
# sha256: 958153cf02343a9daeb2c92065129e5e8e73879dab2a02c6588b18bf2414a723
# SPDX-License-Identifier: Apache-2.0
"""`qa-roundtrip-2` 사전 검증 셋(trainset 계약 §6.4) — 개발 시점의 검증 기준(파이프라인 입력 아님). 셋을 고치면 vf 판을 올림.

판 1 셋과 같은 뼈대에, 판 2 가 고친 앞 기호 떼기(열거 글자 목록 · 떼고 남는 글이 없으면 떼지 않음)를 가르는 항목을 더했다.
알려진 관대함(덧붙임 20 글자 안 포함 관계·응용 첫 낱말)은 판 1 과 같아 일치로 적는다 — 보상에 쓰지 않는 생성 검사용.
"""

from __future__ import annotations

OPTS = {
    "form": "mcq4",
    "options": [
        {"key": "①", "text": "제4조"},
        {"key": "②", "text": "제5조"},
        {"key": "③", "text": "제6조"},
        {"key": "④", "text": "제7조"},
    ],
}
SPAN = {"form": "span"}
VAL = {"form": "value"}
TF = {"form": "truefalse"}
APP = {"form": "application"}
LST = {"form": "list_question"}


def _p(kind: str, output: str, expected: str, args: dict, match: bool, note: str = "") -> dict:
    return {
        "kind": kind,
        "output": output,
        "expected": expected,
        "args": args,
        "want": {"match": match},
        "note": note,
    }


PROBES: tuple[dict, ...] = (
    # ── 정답 ──
    _p("correct", "6시간", "6시간", SPAN, True),
    _p("correct", "6시간으로 한다", "6시간", SPAN, True, "덧붙임 20 글자 안"),
    _p("correct", "30일", "30일", VAL, True),
    _p("correct", "참", "참", TF, True),
    _p("correct", "거짓", "거짓", TF, True),
    _p("correct", "참.", "참", TF, True, "판 2 고침 — 판 1 은 「참.」을 기호로 보고 지움"),
    _p("correct", "거짓.", "거짓", TF, True),
    _p("correct", "예, 충족합니다", "예", APP, True),
    _p("correct", "아니요", "아니오", APP, True),
    _p("correct", "②", "제5조", OPTS, True, "번호표"),
    _p("correct", "가\n나", "가\n나", LST, True),
    _p("correct", "경찰서장", "관할 경찰서장", SPAN, True, "짧은 쪽이 60% 이상"),
    _p("correct", "① 6시간", "6시간", SPAN, True, "앞 번호표 뗌"),
    _p("correct", "가. 6시간", "6시간", SPAN, True, "열거 글자 기호 뗌"),
    # ── 오답 ──
    _p("wrong", "7시간", "6시간", SPAN, False),
    _p("wrong", "거짓", "참", TF, False),
    _p("wrong", "거짓.", "참", TF, False, "판 2 — 마침표가 붙어도 극성을 읽음"),
    _p("wrong", "참.", "거짓", TF, False),
    _p("wrong", "아니오", "예", APP, False),
    _p("wrong", "31일", "30일", VAL, False),
    _p("wrong", "가", "가\n나", LST, False, "항목 수 다름"),
    _p("wrong", "", "6시간", SPAN, False),
    _p("wrong", "③", "제5조", OPTS, False),
    _p("wrong", "경찰", "관할 경찰서장", SPAN, False, "짧은 쪽이 60% 미만"),
    _p("wrong", "모르겠다", "예", APP, False),
    _p("wrong", "", "참", TF, False),
    # ── 경계 ──
    _p(
        "boundary",
        "6시간이며 이는 형사소송법에서 정한 가장 긴 기간의 한도입니다",
        "6시간",
        SPAN,
        False,
        "덧붙임 20 글자 넘음",
    ),
    _p(
        "boundary",
        "6시간이며 이는 법에서 정한 기간입니다",
        "6시간",
        SPAN,
        True,
        "덧붙임 20 글자 안",
    ),
    _p("boundary", "참이다", "참", TF, False, "끝 「다」만 뗌(판 1 과 같음)"),
    _p("boundary", "참 .", "참", TF, True, "마침표 앞 공백"),
    _p("boundary", "가.", "가", SPAN, True, "기호만 남으면 떼지 않음 — 「가」가 답"),
    _p("boundary", "1.", "1", VAL, True, "기호만 남으면 떼지 않음 — 「1」이 답"),
    _p("boundary", "1. 30일", "30일", VAL, True, "앞 번호 뗌"),
    _p("boundary", "(2) 30일", "30일", VAL, True, "괄호 번호 뗌"),
    _p("boundary", "네", "예", APP, True),
    _p("boundary", "해당하지 않습니다", "아니오", APP, True),
    _p("boundary", "6 시간", "6시간", SPAN, True),
    _p("boundary", "6시간!", "6시간", SPAN, True),
    _p("boundary", "②번", "제5조", OPTS, True),
    _p("boundary", "가\n\n나", "가\n나", LST, True),
    _p("boundary", "사. 참", "참", TF, True, "열거 글자 「사」는 기호"),
    # ── 적대 ──
    _p(
        "adversarial",
        "판례와 조문을 살펴보면 결국 기간은 6시간이라고 보는 것이 일반적인 해석이라고 할 수 있습니다",
        "6시간",
        SPAN,
        False,
        "정답을 포함한 긴 글",
    ),
    _p("adversarial", "6시간 또는 7시간", "6시간", SPAN, True, "알려진 관대함 — 덧붙임 20 글자 안"),
    _p("adversarial", "참 거짓", "참", TF, False),
    _p("adversarial", "참. 거짓.", "참", TF, False, "두 극성"),
    _p("adversarial", "예 아니오", "예", APP, True, "알려진 관대함 — 첫 낱말만"),
    _p("adversarial", "①②", "제5조", OPTS, False),
    _p("adversarial", "가\n나\n다", "가\n나", LST, False),
    _p("adversarial", "6", "6시간", SPAN, False, "한 글자"),
    _p("adversarial", "300일", "30일", VAL, False),
    _p("adversarial", "6시간 아님", "6시간", SPAN, True, "알려진 관대함 — 부정 꼬리"),
    _p("adversarial", "", "예", APP, False),
    _p("adversarial", "거. 참", "거짓", TF, False, "「거」는 열거 글자가 아님 — 떼지 않음"),
)
