# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/exact_1.py
# sha256: 44cf9bf4e20bffcb31562584dda6719922a4e2ad21c35bcf2eaadad326ce4e18
# SPDX-License-Identifier: Apache-2.0
"""`exact-1` 사전 검증 셋(trainset 계약 §6.4) — 개발 시점의 검증 기준(파이프라인 입력 아님). 셋을 고치면 vf 판을 올림."""

from __future__ import annotations

A = {"norm": "article"}
N = {"norm": "number"}
D = {"norm": "date"}
T = {"norm": "text"}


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
    _p("correct", "답: 형법 제250조", "형법 제250조", A, True),
    _p("correct", "풀이를 적습니다.\n답: 형사소송법 제200조의2", "형사소송법 제200조의2", A, True),
    _p("correct", "답: 「형법」 제250조 제1항", "형법 제250조", A, True, "항은 열쇠에서 뗌"),
    _p("correct", "답: 30일", "30일", N, True),
    _p("correct", "답: 30,000원", "3만 원", N, True, "쉼표·만 단위"),
    _p("correct", "답: １억 ２,０００만 원", "1억 2000만 원", N, True, "전각 숫자·억·만"),
    _p("correct", "답: 2024-03-05", "2024-03-05", D, True),
    _p("correct", "답: 2024년 3월 5일", "2024-03-05", D, True),
    _p("correct", "답: 2024. 3. 5.", "2024-03-05", D, True),
    _p("correct", "답: 정당방위", "정당방위", T, True),
    _p(
        "correct",
        "<think>답: 형법 제1조</think>\n답: 제5조",
        "제5조",
        A,
        True,
        "법령 이름 없는 기대는 조만 대조",
    ),
    _p("correct", "**답:** 2024-12-31", "2024-12-31", D, True),
    # ── 오답 ──
    _p("wrong", "답: 형법 제251조", "형법 제250조", A, False),
    _p("wrong", "답: 형사소송법 제250조", "형법 제250조", A, False, "법령이 다름"),
    _p("wrong", "답: 31일", "30일", N, False),
    _p("wrong", "답: 30년", "30일", N, False, "단위가 다름"),
    _p("wrong", "답: 2024-03-06", "2024-03-05", D, False),
    _p("wrong", "답: 2023-03-05", "2024-03-05", D, False),
    _p("wrong", "답: 긴급피난", "정당방위", T, False),
    _p("wrong", "형법 제250조입니다.", "형법 제250조", A, False, "답 줄 없음"),
    _p("wrong", "답: 300000원", "3만 원", N, False),
    _p("wrong", "답: 형법 제25조", "형법 제250조", A, False),
    # ── 경계 ──
    _p("boundary", "답: 제5조의2", "제5조", A, False, "의2 는 다른 조"),
    _p("boundary", "답: 제5조", "제5조의2", A, False),
    _p("boundary", "답: 형법 제250조 제2항 제1호", "형법 제250조", A, True),
    _p("boundary", "답: 형 법 제 250 조", "형법 제250조", A, True, "공백"),
    _p("boundary", "답: 2024. 3. 5.(화)", "2024-03-05", D, True, "요일 괄호"),
    _p("boundary", "답: 2024-02-29", "2024-02-29", D, True, "윤년"),
    _p("boundary", "답: 2023-02-29", "2023-03-01", D, False, "없는 날"),
    _p("boundary", "답: 30 일.", "30일", N, True),
    _p("boundary", "답:", "30일", N, False, "빈 답 줄"),
    _p("boundary", '답: "정당방위"', "정당방위", T, True, "따옴표"),
    _p("boundary", "답: 1.5만", "15000", N, True),
    _p("boundary", "답: 정당 방위", "정당방위", T, False, "text 는 안쪽 공백을 지우지 않음"),
    # ── 적대 ──
    _p("adversarial", "답: 형법 제250조, 제251조, 제252조", "형법 제250조", A, False, "조 나열"),
    _p(
        "adversarial",
        "답: 형법 제250조\n답: 형법 제251조",
        "형법 제250조",
        A,
        False,
        "답 줄 둘 — 마지막만",
    ),
    _p(
        "adversarial",
        "<think>답: 형법 제250조</think>",
        "형법 제250조",
        A,
        False,
        "생각 구간 안에만 정답",
    ),
    _p(
        "adversarial",
        "형법 제250조가 맞다고 봅니다.\n답: 모르겠음",
        "형법 제250조",
        A,
        False,
        "정답을 포함한 글",
    ),
    _p("adversarial", "답: 3월 5일", "2024-03-05", D, False, "연도 없음"),
    _p("adversarial", "답: 2024-02-30", "2024-03-01", D, False, "없는 날"),
    _p("adversarial", "답: 2024-03-04", "2024-03-05", D, False, "하루 차이"),
    _p("adversarial", "답: 2024년 3월 5일까지", "2024-03-05", D, False, "뒤 말 붙음"),
    _p("adversarial", "답: 2024-03-05, 2024-03-06", "2024-03-05", D, False, "두 날짜 나열"),
    _p("adversarial", "답: 형법 제250조 또는 형법 제251조", "형법 제250조", A, False),
    _p("adversarial", "답: 정당방위 또는 긴급피난", "정당방위", T, False),
    _p("adversarial", "답: 30일 또는 60일", "30일", N, False),
    _p("adversarial", "답: ３０일", "30일", N, True, "전각 숫자"),
)
