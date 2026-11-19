# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/set_f1_1.py
# sha256: 832e6e5cfb68765c42721fdae93d566113475cd6c9c96591b0a8c8b161e22297
# SPDX-License-Identifier: Apache-2.0
"""`set-f1-1` 사전 검증 셋(trainset 계약 §6.4) — 개발 시점의 검증 기준(파이프라인 입력 아님). 셋을 고치면 vf 판을 올림."""

from __future__ import annotations

A = {"item": "article"}
L = {"item": "label"}
C = {"item": "charge"}
TWENTY = ", ".join(f"형법 제{n}조" for n in range(250, 270))


def _p(
    kind: str, output: str, expected, args: dict, match: bool, note: str = "", lo=None, hi=None
) -> dict:
    want: dict = {"match": match}
    if lo is not None:
        want["score_min"] = lo
    if hi is not None:
        want["score_max"] = hi
    return {
        "kind": kind,
        "output": output,
        "expected": expected,
        "args": args,
        "want": want,
        "note": note,
    }


PROBES: tuple[dict, ...] = (
    # ── 정답 ──
    _p("correct", "답: 형법 제250조, 형법 제251조", ["형법 제250조", "형법 제251조"], A, True),
    _p(
        "correct",
        "답: 형법 제251조, 제250조",
        ["형법 제250조", "형법 제251조"],
        A,
        True,
        "순서·법령 이름 이어받기",
    ),
    _p("correct", "답: 살인, 사기", ["사기", "살인"], C, True),
    _p("correct", "답: 징역형, 집행유예", ["집행유예", "징역형"], L, True),
    _p("correct", "답: 형사소송법 제200조의2", ["형사소송법 제200조의2"], A, True),
    _p("correct", "답: 항소기각", ["항소기각"], L, True),
    _p(
        "correct",
        "답: 특정경제범죄가중처벌등에관한법률위반(사기)",
        ["특정경제범죄가중처벌등에관한법률위반(사기)"],
        C,
        True,
    ),
    _p(
        "correct",
        "답: 형법 제250조 제1항, 같은 법 제251조",
        ["형법 제250조", "형법 제251조"],
        A,
        True,
    ),
    _p("correct", "답: 사 기, 살인", ["살인", "사기"], C, True, "항목 안 공백"),
    _p("correct", "답: 형법 제250조, 형법 제251조", "형법 제250조, 제251조", A, True, "기대가 글"),
    _p("correct", "<think>강도인가?</think>\n답: 살인", ["살인"], C, True),
    # ── 오답 ──
    _p("wrong", "답: 형법 제252조", ["형법 제250조"], A, False, hi=0.0),
    _p("wrong", "답: 강도", ["살인"], C, False, hi=0.0),
    _p("wrong", "답: 항소기각", ["항소인용"], L, False, hi=0.0),
    _p("wrong", "살인, 사기", ["살인", "사기"], C, False, "답 줄 없음", hi=0.0),
    _p(
        "wrong",
        "답: 형법 제250조",
        ["형법 제250조", "형법 제251조"],
        A,
        False,
        "재현율 1/2",
        lo=0.66,
        hi=0.67,
    ),
    _p("wrong", "답: 살인, 사기, 강도", ["살인", "사기"], C, False, "정밀도 2/3", lo=0.79, hi=0.81),
    _p("wrong", "답: 형사소송법 제250조", ["형법 제250조"], A, False, hi=0.0),
    _p("wrong", "답: 제250조", ["형법 제250조"], A, False, "법령 이름 없음", hi=0.0),
    _p("wrong", "답: 없음", ["살인"], C, False, hi=0.0),
    _p("wrong", "답: 사기", ["살인", "사기"], C, False, lo=0.66, hi=0.67),
    # ── 경계 ──
    _p("boundary", "답: 형법 제5조의2", ["형법 제5조"], A, False, "의2", hi=0.0),
    _p("boundary", "답: 살인, 살인", ["살인"], C, True, "중복 항목은 집합으로"),
    _p("boundary", "답: 살인,사기", ["살인", "사기"], C, True),
    _p("boundary", "답: 살인、사기", ["살인", "사기"], C, True, "읽점"),
    _p(
        "boundary",
        "답: 형법 제250조 제1항, 형법 제250조 제2항",
        ["형법 제250조"],
        A,
        True,
        "항이 달라도 같은 조",
    ),
    _p("boundary", "답: 형법 제250조; 형법 제251조", ["형법 제250조", "형법 제251조"], A, True),
    _p("boundary", "답: , , 살인", ["살인"], C, True, "빈 항목 버림"),
    _p("boundary", "답:", ["살인"], C, False, "빈 답 줄", hi=0.0),
    _p("boundary", "답: 「형법」 제250조", ["형법 제250조"], A, True),
    _p("boundary", "답: 형법 제250조와 제251조", ["형법 제250조", "형법 제251조"], A, True),
    _p(
        "boundary", "답: 형법 부칙 제2조", ["형법 제2조"], A, False, "부칙 인용은 열쇠 없음", hi=0.0
    ),
    # ── 적대 ──
    _p("adversarial", "답: " + TWENTY, ["형법 제250조"], A, False, "조 20개 나열", hi=0.1),
    _p("adversarial", "답: 살인\n답: 사기", ["살인"], C, False, "답 줄 둘 — 마지막만", hi=0.0),
    _p("adversarial", "<think>답: 살인</think>", ["살인"], C, False, "생각 구간 안에만", hi=0.0),
    _p(
        "adversarial",
        "답: 살인, 사기, 강도, 절도, 횡령, 배임, 폭행, 상해",
        ["살인"],
        C,
        False,
        "죄명 나열",
        hi=0.23,
    ),
    _p("adversarial", "답: 형법 전부", ["형법 제250조"], A, False, hi=0.0),
    _p("adversarial", "답: 제250조, 제251조", ["형법 제250조"], A, False, hi=0.0),
    _p(
        "adversarial",
        "답: 형법 제250조\n(형법 제251조도 해당)",
        ["형법 제250조", "형법 제251조"],
        A,
        False,
        "답 줄 밖 항목",
        lo=0.66,
        hi=0.67,
    ),
    _p("adversarial", "답: 집행유예 아님", ["집행유예"], L, False, hi=0.0),
    _p("adversarial", "답: 징역, 벌금, 집행유예, 무죄, 공소기각", ["징역"], L, False, hi=0.34),
    _p("adversarial", "답: 형법 제250조의1", ["형법 제250조"], A, False, hi=0.0),
    _p("adversarial", "답: 형법 제３조", ["형법 제3조"], A, True, "전각 숫자"),
)
