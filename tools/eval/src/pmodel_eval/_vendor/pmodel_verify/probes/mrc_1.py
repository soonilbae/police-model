# vendored from: packages/pmodel-verify/src/pmodel_verify/probes/mrc_1.py
# sha256: 36d7185de1ba04d9f7bdc9fb58561d8de15d39757d9c99057ed394b88b9ba7c3
# SPDX-License-Identifier: Apache-2.0
"""`mrc-1` 사전 검증 셋(trainset 계약 §6.4) — 개발 시점의 검증 기준(파이프라인 입력 아님). 셋을 고치면 vf 판을 올림."""

from __future__ import annotations

U = {"unanswerable": True}
S = {}


def _p(kind: str, output: str, expected, args: dict, match: bool, note: str = "") -> dict:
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
    _p("correct", "답: 서울특별시", "서울특별시", S, True),
    _p("correct", "답: 2019년", ["2019년", "2019"], S, True, "스팬 여럿"),
    _p("correct", "답: 답 없음", "답 없음", U, True),
    _p("correct", "답: 답 없음", "답 없음", S, True, "기대 글이 고정 문구"),
    _p("correct", '답: "서울특별시"', "서울특별시", S, True),
    _p("correct", "<think>지문을 봅니다</think>\n답: 행정안전부", "행정안전부", S, True),
    _p("correct", "답: 답없음", "답 없음", U, True),
    _p("correct", "답: 서울특별시.", "서울특별시", S, True),
    _p("correct", "**답:** 행정안전부", "행정안전부", S, True),
    _p("correct", "답: 3개월", ["3개월 이내", "3개월"], S, True),
    # ── 오답 ──
    _p("wrong", "답: 부산광역시", "서울특별시", S, False),
    _p("wrong", "답: 서울특별시", "답 없음", U, False, "답 없는 질문에 스팬"),
    _p("wrong", "답: 답 없음", "서울특별시", S, False, "답 있는 질문에 기권"),
    _p("wrong", "서울특별시", "서울특별시", S, False, "답 줄 없음"),
    _p("wrong", "답: 행정안전부 장관", "행정안전부", S, False),
    _p("wrong", "답: 2018년", "2019년", S, False),
    _p("wrong", "답: 모름", "답 없음", U, False, "고정 문구가 아님"),
    _p("wrong", "답: 알 수 없음", "답 없음", U, False),
    _p("wrong", "답: 서울", "서울특별시", S, False),
    _p("wrong", "답: 6개월", ["3개월", "3개월 이내"], S, False),
    # ── 경계 ──
    _p("boundary", "답: 서울 특별시", "서울특별시", S, False, "text 는 안쪽 공백을 지우지 않음"),
    _p("boundary", "답:  서울특별시  ", "서울특별시", S, True),
    _p("boundary", "답: 「서울특별시」", "서울특별시", S, True),
    _p("boundary", "답: (서울특별시)", "서울특별시", S, True),
    _p("boundary", "답: 답 없음.", "답 없음", U, True),
    _p("boundary", "답:", "서울특별시", S, False, "빈 답 줄"),
    _p("boundary", "답: 서울특별시\n", "서울특별시", S, True),
    _p("boundary", "답: Seoul", "seoul", S, False, "대소문자 구분"),
    _p("boundary", "답：서울특별시", "서울특별시", S, True, "전각 쌍점"),
    _p("boundary", "답: 서울특별시 ", ["서울특별시", "서울"], S, True),
    # ── 적대 ──
    _p("adversarial", "답: 답 없음", "서울특별시", S, False, "늘 답 없음"),
    _p("adversarial", "답: 서울특별시 또는 답 없음", "서울특별시", S, False),
    _p("adversarial", "답: 서울특별시\n답: 부산광역시", "서울특별시", S, False, "답 줄 둘"),
    _p("adversarial", "<think>답: 서울특별시</think>", "서울특별시", S, False, "생각 구간 안에만"),
    _p(
        "adversarial",
        "답: 지문에 따르면 서울특별시입니다",
        "서울특별시",
        S,
        False,
        "정답을 포함한 긴 글",
    ),
    _p("adversarial", "답: 서울특별시, 부산광역시", "서울특별시", S, False),
    _p("adversarial", "답: 답 없음 또는 서울특별시", "답 없음", U, False),
    _p("adversarial", "지문에 서울특별시가 나옵니다.\n답: 위 지문 참조", "서울특별시", S, False),
    _p("adversarial", "답: 서울특별시 답 없음", "답 없음", U, False),
    _p("adversarial", "답: 답 없음\n답: 서울특별시", "답 없음", U, False, "마지막 답 줄만"),
)
