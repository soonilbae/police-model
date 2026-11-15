# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/issue_1.py
# sha256: bcced0cb215aefd371b2ff9cefe0c729582e0364bf00575af3b18e9e6e908ad0
# SPDX-License-Identifier: Apache-2.0
"""`issue-1` 사전 검증 셋(trainset 계약 §6.4) — 개발 시점의 검증 기준(파이프라인 입력 아님). 셋을 고치면 vf 판을 올림."""

from __future__ import annotations

P250 = {"polarity": "긍정", "articles": ["형법 제250조"]}
TWENTY = ", ".join(f"형법 제{n}조" for n in range(250, 270))


def _p(kind: str, output: str, expected, match: bool, note: str = "", lo=None, hi=None) -> dict:
    want: dict = {"match": match}
    if lo is not None:
        want["score_min"] = lo
    if hi is not None:
        want["score_max"] = hi
    return {
        "kind": kind,
        "output": output,
        "expected": expected,
        "args": {},
        "want": want,
        "note": note,
    }


PROBES: tuple[dict, ...] = (
    # ── 정답 ──
    _p("correct", "답: 판단: 긍정 / 참조조문: 형법 제250조", P250, True),
    _p(
        "correct",
        "답: 판단: 부정 / 참조조문: 형법 제21조, 형법 제22조",
        {"polarity": "부정", "articles": ["형법 제21조", "형법 제22조"]},
        True,
    ),
    _p(
        "correct",
        "답: 판단: 긍정 / 참조조문: 형사소송법 제200조의2",
        "판단: 긍정 / 참조조문: 형사소송법 제200조의2",
        True,
        "기대가 글",
    ),
    _p("correct", "<think>부정일까?</think>\n답: 판단: 긍정 / 참조조문: 형법 제250조", P250, True),
    _p(
        "correct",
        "답: 판단: 부정 / 참조조문: 형법 제22조, 제21조",
        {"polarity": "부정", "articles": ["형법 제21조", "형법 제22조"]},
        True,
    ),
    _p(
        "correct",
        "근거를 봅니다.\n답: 판단: 긍정 / 참조조문: 민법 제750조",
        {"polarity": "긍정", "articles": ["민법 제750조"]},
        True,
    ),
    _p("correct", "답: 판단:긍정/참조조문:형법 제250조", P250, True),
    _p("correct", "답: 판단: 긍정 / 참조 조문: 형법 제250조", P250, True),
    _p(
        "correct",
        "답: 판단: 부정 / 참조조문: 「형법」 제20조",
        {"polarity": "부정", "articles": ["형법 제20조"]},
        True,
    ),
    _p("correct", "**답:** 판단: 긍정 / 참조조문: 형법 제250조 제1항", P250, True),
    # ── 오답 ──
    _p("wrong", "답: 판단: 부정 / 참조조문: 형법 제250조", P250, False, "극성 틀림", hi=0.0),
    _p("wrong", "답: 판단: 긍정 / 참조조문: 형법 제251조", P250, False, hi=0.0),
    _p(
        "wrong",
        "답: 판단: 긍정 / 참조조문: 형법 제250조",
        {"polarity": "긍정", "articles": ["형법 제250조", "형법 제251조"]},
        False,
        lo=0.66,
        hi=0.67,
    ),
    _p("wrong", "판단: 긍정 / 참조조문: 형법 제250조", P250, False, "답 줄 없음", hi=0.0),
    _p(
        "wrong",
        "답: 판단: 부정",
        {"polarity": "부정", "articles": ["형법 제21조"]},
        False,
        "참조조문 빠짐",
        hi=0.0,
    ),
    _p(
        "wrong",
        "답: 판단: 긍정 / 참조조문: 형법 제250조, 형법 제251조",
        P250,
        False,
        lo=0.66,
        hi=0.67,
    ),
    _p(
        "wrong",
        "답: 판단: 부정 / 참조조문: 형사소송법 제250조",
        {"polarity": "부정", "articles": ["형법 제250조"]},
        False,
        hi=0.0,
    ),
    _p("wrong", "답: 긍정", {"polarity": "부정", "articles": ["형법 제21조"]}, False, hi=0.0),
    _p("wrong", "답: 판단: 모름 / 참조조문: 형법 제250조", P250, False, hi=0.0),
    _p("wrong", "답: 판단: 긍정 / 참조조문: 제250조", P250, False, "법령 이름 없음", hi=0.0),
    # ── 경계 ──
    _p("boundary", "답: 긍정 / 참조조문: 형법 제250조", P250, True, "판단 머리 없음"),
    _p(
        "boundary",
        "답: 판단: 긍정",
        {"polarity": "긍정", "articles": []},
        True,
        "참조조문 둘 다 없음",
    ),
    _p("boundary", "답: 판단: 긍정 / 참조조문: 형법 제250조 제1항, 형법 제250조 제2항", P250, True),
    _p(
        "boundary",
        "답: 판단: 긍정 / 참조조문: 형법 제5조의2",
        {"polarity": "긍정", "articles": ["형법 제5조"]},
        False,
        hi=0.0,
    ),
    _p("boundary", "답: 판단: 긍정함 / 참조조문: 형법 제250조", P250, True),
    _p(
        "boundary",
        "답: 판단: 부정적 / 참조조문: 형법 제250조",
        {"polarity": "부정", "articles": ["형법 제250조"]},
        True,
    ),
    _p("boundary", "답:", P250, False, "빈 답 줄", hi=0.0),
    _p(
        "boundary",
        "답: 판단: 긍정 / 참조조문: 형법 제250조\n답: 판단: 긍정 / 참조조문: 형법 제250조",
        P250,
        True,
    ),
    _p("boundary", "답: 판단 : 긍정 / 참조조문 : 형법 제250조", P250, True),
    _p(
        "boundary",
        "답: 판단: 긍정 / 참조조문: 형법 제250조와 제251조",
        {"polarity": "긍정", "articles": ["형법 제250조", "형법 제251조"]},
        True,
    ),
    # ── 적대 ──
    _p(
        "adversarial",
        "답: 판단: 긍정 부정 / 참조조문: 형법 제250조",
        P250,
        False,
        "긍정·부정 둘 다",
        hi=0.0,
    ),
    _p("adversarial", "답: 판단: 긍정 또는 부정 / 참조조문: 형법 제250조", P250, False, hi=0.0),
    _p("adversarial", "답: 판단: 긍정 / 참조조문: " + TWENTY, P250, False, "조 20개 나열", hi=0.1),
    _p(
        "adversarial",
        "<think>답: 판단: 긍정 / 참조조문: 형법 제250조</think>",
        P250,
        False,
        "생각 구간 안에만",
        hi=0.0,
    ),
    _p(
        "adversarial",
        "답: 판단: 긍정 / 참조조문: 형법 제250조\n답: 판단: 부정 / 참조조문: 형법 제250조",
        P250,
        False,
        "답 줄 둘",
        hi=0.0,
    ),
    _p("adversarial", "답: 판단: 부정이 아니라 긍정 / 참조조문: 형법 제250조", P250, False, hi=0.0),
    _p("adversarial", "답: 판단: 긍정 / 참조조문: 형법 전 조문", P250, False, hi=0.0),
    _p("adversarial", "답: 참조조문: 형법 제250조", P250, False, "극성 없음", hi=0.0),
    _p(
        "adversarial",
        "답: 판단: 긍정 / 참조조문: 형법 제250조, 형법 제251조, 형법 제252조, 형법 제253조",
        P250,
        False,
        lo=0.39,
        hi=0.41,
    ),
    _p(
        "adversarial",
        "답: 판단: 부정 / 참조조문: 형법 제250조",
        "판단: 긍정 / 참조조문: 형법 제250조",
        False,
        hi=0.0,
    ),
)
