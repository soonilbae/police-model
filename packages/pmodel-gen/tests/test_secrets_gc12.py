# SPDX-License-Identifier: Apache-2.0
"""gc-12 — `gen.no_secrets` 인증 머리 꼴을 실제 머리·토큰 꼴로 좁힘(2026-11-18 논문 대량 시범 실패: 판정 모델의 영어 추론 「bearer securities」 오탐)."""

from __future__ import annotations

import pytest
from pmodel_gen import GENCORE_VERSION
from pmodel_gen.measures import secrets_problems

CAUGHT = [
    'headers: {"Authorization": "Bearer abc"}',
    '"Authorization": "Bearer abcdefghijklmnop"',
    "authorization: bearer sk-1234",
    "Authorization=Basic dXNlcjpwYXNzd29yZA==",
    "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.abc",
    "Bearer sk-proj-AbCd1234EfGh5678",
    'api_key="sk1234567890abcdef"',
    "API-KEY: AKIA1234567890ABCDEF",  # 가짜 값 — pmodel: allow-secret
]
NOT_CAUGHT = [
    # 실패를 낸 실제 글(판정 모델 reasoning, KCI 시범 calls/shard_000032)
    "(What is commonly distributed in the form of registered or bearer securities in the market order?)",
    "Bearer Securities and registered bonds",
    "bearer certificates of deposit",
    "Authorization of the agency",
    "prior authorization: the court held",
    "API key 를 발급받아",
    "Bearer abcdefghijklmnopqrstu",  # 숫자 없는 낱말 덩어리
    "authorization: basic",
]


def test_version():
    """gc-12 의 좁힌 인증 머리 규칙이 든 판 이상(gc-13 은 이 규칙을 그대로 두고 문서 입력·목록 글 칸만 더함)."""
    assert int(GENCORE_VERSION.split("-")[1]) >= 12


@pytest.mark.parametrize("t", CAUGHT)
def test_real_header_caught(t):
    assert secrets_problems([("calls/x", t)]) == ["calls/x: 인증 머리 꼴이 있습니다"]


@pytest.mark.parametrize("t", NOT_CAUGHT)
def test_english_words_not_caught(t):
    assert secrets_problems([("calls/x", t)]) == []


def test_needles_unchanged():
    """키 값·끝점 주소 대조는 그대로 — 머리 꼴이 아니어도 값이 있으면 잡힘."""
    got = secrets_problems(
        [("a", "x sk-fake-value-1 y"), ("b", "see http://ep.example:8000/v1 here")],
        key_values=["sk-fake-value-1"],
        urls=["http://ep.example:8000/v1"],
    )
    assert len(got) == 2 and all("키 값 또는 끝점 주소" in g for g in got)
