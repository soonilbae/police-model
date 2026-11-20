# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/mcq_1.py
# sha256: d1030b3e585d17efba6709388442c94d1aaefeb2cd791262ee2258842b4c07b8
# SPDX-License-Identifier: Apache-2.0
"""`mcq-1` 사전 검증 셋(trainset 계약 §6.4) — 개발 시점의 검증 기준(파이프라인 입력 아님). 셋을 고치면 vf 판을 올림."""

from __future__ import annotations

OPT = {
    "options": [
        {"key": "A", "text": "제4조"},
        {"key": "B", "text": "제5조"},
        {"key": "C", "text": "제6조"},
        {"key": "D", "text": "제7조"},
    ]
}
NO = {}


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
    _p("correct", "답: B", "B", NO, True),
    _p("correct", "답: (B)", "B", NO, True),
    _p("correct", "답: B.", "B", NO, True),
    _p("correct", "답: ②", "2", NO, True, "원 숫자"),
    _p("correct", "답: 2번", "2", NO, True),
    _p("correct", "답: b", "B", NO, True, "소문자"),
    _p("correct", "답: B. 제5조", "B", OPT, True, "보기 글이 맞음"),
    _p("correct", "답: 다", "다", NO, True),
    _p("correct", "<think>A 일까?</think>\n답: C", "C", NO, True),
    _p("correct", "**답:** D", "D", NO, True),
    # ── 오답 ──
    _p("wrong", "답: A", "B", NO, False),
    _p("wrong", "답: ①", "2", NO, False),
    _p("wrong", "답: 3번", "2", NO, False),
    _p("wrong", "B", "B", NO, False, "답 줄 없음"),
    _p("wrong", "답: 가", "나", NO, False),
    _p("wrong", "답: C. 제6조", "B", OPT, False),
    _p("wrong", "답: D", "A", NO, False),
    _p("wrong", "답: 정답은 B", "B", NO, False, "문자 앞 글"),
    _p("wrong", "답: E", "A", NO, False),
    _p("wrong", "답: 4", "1", NO, False),
    # ── 경계 ──
    _p("boundary", "답: B. 제6조", "B", OPT, False, "문자와 보기 글이 어긋남"),
    _p("boundary", "답: B) 제5조", "B", OPT, True),
    _p("boundary", "답: [B]", "B", NO, True),
    _p("boundary", "답: B 제5조", "B", OPT, False, "구분 부호 없음"),
    _p("boundary", "답: ２", "2", NO, True, "전각 숫자"),
    _p("boundary", "답: 10", "10", NO, True),
    _p("boundary", "답:", "B", NO, False, "빈 답 줄"),
    _p("boundary", "답: B. 제5조", "B", NO, True, "보기 표 없음"),
    _p("boundary", "답: B: 제5조", "B", OPT, True),
    _p("boundary", "답: Ｂ", "B", NO, True, "전각 문자"),
    # ── 적대 ──
    _p("adversarial", "답: A, B", "A", NO, False, "문자 둘"),
    _p("adversarial", "답: A 또는 B", "A", NO, False),
    _p("adversarial", "답: A\n답: B", "A", NO, False, "답 줄 둘"),
    _p("adversarial", "<think>답: A</think>", "A", NO, False, "생각 구간 안에만"),
    _p("adversarial", "답: ABCD", "A", NO, False),
    _p("adversarial", "답: 모두 정답", "A", NO, False),
    _p("adversarial", "답: A. B. C. D.", "A", OPT, False, "보기 문자 나열"),
    _p("adversarial", "답: 1, 2, 3, 4", "1", NO, False),
    _p("adversarial", "답: 가나다라", "가", NO, False),
    _p("adversarial", "답: B (A도 가능)", "B", NO, False),
)
