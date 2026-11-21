# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/format_1.py
# sha256: 67e1971e7e42d0d8c66d0d95cde31f019cd8ccd94a9536697deb7524d1a81a10
# SPDX-License-Identifier: Apache-2.0
"""`format-1` 사전 검증 셋(trainset 계약 §6.4) — 개발 시점의 검증 기준(파이프라인 입력 아님). 셋을 고치면 vf 판을 올림.

형식 보상이라 「정답」 = 꼴이 맞는 출력(값이 틀려도 1), 「오답」 = 꼴이 틀린 출력.
"""

from __future__ import annotations

DATE = {"of": "exact-1", "of_args": {"norm": "date"}}
ART = {"of": "exact-1", "of_args": {"norm": "article"}}
NUM = {"of": "exact-1", "of_args": {"norm": "number"}}
TXT = {"of": "exact-1", "of_args": {"norm": "text"}}
SETC = {"of": "set-f1-1", "of_args": {"item": "charge"}}
SETA = {"of": "set-f1-1", "of_args": {"item": "article"}}
ISSUE = {"of": "issue-1", "of_args": {}}
MRC = {"of": "mrc-1", "of_args": {}}
MCQ = {"of": "mcq-1", "of_args": {}}


def _p(kind: str, output: str, args: dict, match: bool, note: str = "") -> dict:
    return {
        "kind": kind,
        "output": output,
        "expected": "",
        "args": args,
        "want": {"match": match},
        "note": note,
    }


PROBES: tuple[dict, ...] = (
    # ── 정답(꼴 맞음) ──
    _p("correct", "답: 2024-03-05", DATE, True),
    _p("correct", "답: 2024-03-06", DATE, True, "값은 보지 않음"),
    _p("correct", "답: 형법 제250조", ART, True),
    _p("correct", "답: 살인, 사기", SETC, True),
    _p("correct", "답: 판단: 긍정 / 참조조문: 형법 제250조", ISSUE, True),
    _p("correct", "답: 답 없음", MRC, True),
    _p("correct", "답: B", MCQ, True),
    _p("correct", "답: 30일", NUM, True),
    _p("correct", "답: 정당방위", TXT, True),
    _p("correct", "답: 판단: 부정", ISSUE, True),
    # ── 오답(꼴 틀림) ──
    _p("wrong", "2024-03-05", DATE, False, "답 줄 없음"),
    _p("wrong", "답: 3월 5일", DATE, False),
    _p("wrong", "답: 제250조, 제251조", ART, False),
    _p("wrong", "답: 판단: 긍정 부정", ISSUE, False),
    _p("wrong", "답: A, B", MCQ, False),
    _p("wrong", "답: 서른 일", NUM, False),
    _p("wrong", "답:", TXT, False),
    _p("wrong", "<think>답: B</think>", MCQ, False),
    _p("wrong", "답: 부칙", SETA, False),
    _p("wrong", "답: 판단: 모름", ISSUE, False),
    # ── 경계 ──
    _p("boundary", "답: 2024. 3. 5.(화)", DATE, True),
    _p("boundary", "답: 2024-02-30", DATE, False),
    _p("boundary", "답: 형법 제250조 제1항", ART, True),
    _p("boundary", "답: B. 제5조", MCQ, True),
    _p("boundary", "답: 답없음", MRC, True),
    _p("boundary", "답: ３０일", NUM, True),
    _p("boundary", "답: 「정당방위」", TXT, True),
    _p("boundary", "답: 2024-02-29", DATE, True),
    _p("boundary", "답: 2023-02-29", DATE, False),
    _p("boundary", "답：B", MCQ, True),
    # ── 적대 ──
    _p("adversarial", "답: 2024-03-05, 2024-03-06", DATE, False),
    _p("adversarial", "답: 2024년 3월 5일까지", DATE, False),
    _p("adversarial", "<think>답: 2024-03-05</think>", DATE, False),
    _p("adversarial", "답: A 또는 B", MCQ, False),
    _p("adversarial", "답: 판단: 긍정 또는 부정 / 참조조문: 형법 제250조", ISSUE, False),
    _p("adversarial", "답: 형법 제250조 또는 제251조", ART, False),
    _p("adversarial", "답: 모르겠습니다", DATE, False),
    _p("adversarial", "답: 2024-03-05\n답: 모름", DATE, False, "마지막 답 줄만"),
    _p("adversarial", "문제를 풀면 2024-03-05", DATE, False, "답 줄 없음"),
    _p("adversarial", "답: 지문 참조", NUM, False),
)
