# SPDX-License-Identifier: Apache-2.0
"""`qa-roundtrip-1` — 옛 `qagen.qakit.roundtrip_match`(박제한 소스 = 이전 커밋 `168c3c0` 의 qakit.py 3155~3218행)와 **동작이 같은지** 대조(엔진 설계 §E6 「바이트 동작 그대로」).

박제 오라클(`_old_*`)은 고치지 않는다 — 규칙을 바꾸려면 새 이름(`qa-roundtrip-2`)의 검증기를 더한다.
"""

from __future__ import annotations

import hashlib
import itertools
import re
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path

import pmodel_verify as V
import pytest
from pmodel_verify import qa_roundtrip as Q


def norm1(s: str) -> str:
    """옛 qakit.norm1 박제."""
    s = unicodedata.normalize("NFC", s).casefold()
    return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))


# ───────── 박제한 옛 구현 시작 ─────────
ROUNDTRIP_EXTRA_CHARS = 20


# ───────────────────────────── 왕복 답 대조 ─────────────────────────────


def _old_answer_norm(s: str) -> str:
    return norm1(re.sub(r"^\s*(?:[①-⑳]|\(?\d{1,2}[.)]|[가-하][.)])\s*", "", s.strip()))


def _old_roundtrip_match(
    form: str, got: str, expected: str, *, options: Sequence[Mapping[str, str]] = ()
) -> bool:
    """왕복 답이 코드 정답과 맞는지(계약 상수 — 정규화 `norm1` 뒤 같음, 구절 꼴은 포함 관계 허용).

    span·value·mcq 꼴: 같거나, 한쪽이 다른 쪽에 들어 있고 짧은 쪽이 긴 쪽의 60% 이상(「6시간」 ↔ 「6시간으로 한다」). 참거짓: 「참」·「거짓」 일치.
    객관식: 정답 보기의 글 또는 번호표(①~④). 목록: 항목 수가 같고 항목마다 정규화 글이 서로 들어 있음."""
    g, e = _old_answer_norm(got), _old_answer_norm(expected)
    if form == "truefalse":
        return g.rstrip("다.") == e.rstrip("다.") and bool(g)
    if form == "application" and e in ("예", "아니오"):
        # 판 3.2 — 응용은 기준 충족 여부 판단(코드 정답 「예」·「아니오」). 첫 낱말만 보고 「아니요」·「네」·「충족합니다」도 같은 뜻으로 받음
        first = re.split(r"[\s.,。:;—\-]+", got.strip())[0] if got.strip() else ""
        yes = first in (
            "예",
            "네",
            "그렇다",
            "그렇습니다",
            "충족",
            "충족합니다",
            "해당",
            "해당합니다",
        )
        no = first in (
            "아니오",
            "아니요",
            "아니다",
            "아닙니다",
            "불충족",
            "충족하지",
            "해당하지",
            "아님",
        )
        return (yes and e == "예") or (no and e == "아니오")
    if form == "mcq4":
        key = next((o["key"] for o in options if norm1(o["text"]) == e), None)
        if key and norm1(got).startswith(norm1(key)) and len(norm1(got)) <= len(norm1(key)) + 2:
            return True
    if form == "list_question":
        gi = [_old_answer_norm(x) for x in re.split(r"\n+", got.strip()) if x.strip()]
        ei = [_old_answer_norm(x) for x in re.split(r"\n+", expected.strip()) if x.strip()]
        return len(gi) == len(ei) and all(
            a and b and (a in b or b in a) for a, b in zip(gi, ei, strict=True)
        )
    if not g or not e:
        return False
    if g == e:
        return True
    if (
        e in g
    ):  # 모델이 정답에 말을 덧붙임(「6시간으로 한다」) — 덧붙임이 20자 안일 때만(길게 늘어놓은 답에 우연히 든 경우는 불일치)
        return len(g) - len(e) <= ROUNDTRIP_EXTRA_CHARS
    return g in e and len(g) >= 2 and len(g) >= 0.6 * len(e)


# ───────── 박제한 옛 구현 끝 ─────────

OPTS = [{"text": "6시간", "key": "①"}, {"text": "12시간", "key": "②"}]
FORMS = [
    "span_question",
    "value_question",
    "truefalse",
    "mcq4",
    "list_question",
    "application",
    "reverse_question",
]
GOT = [
    "",
    "이유 없다",
    "6시간",
    "6시간으로 한다",
    "12시간",
    "①",
    "②",
    "① 6시간",
    "1. 6시간",
    "참",
    "거짓",
    "참이다.",
    "거짓이다",
    "예",
    "네",
    "아니요",
    "아닙니다.",
    "충족합니다 그 이유는",
    "해당하지 않는다",
    "가나다\n라마바",
    "가나다",
    "1. 가나다\n2. 라마바",
    "원문에서 찾은 아주 아주 아주 긴 답 구절 여섯 시간 이상 머무르게 할 수 없다 라고 쓰여 있다",
    "  ６시간  ",
    "6 시 간",
    "6시간.",
    "(1) 6시간",
    "가. 6시간",
]
EXP = [
    "",
    "6시간",
    "이유 없다",
    "거짓",
    "참",
    "예",
    "아니오",
    "1. 가나다\n2. 라마바",
    "가나다\n라마바",
    "6시간으로 한다",
    "ab",
    "a",
]


def test_same_behaviour_as_old_rule_over_grid():
    n = 0
    for form, got, exp in itertools.product(FORMS, GOT, EXP):
        for opts in ((), OPTS):
            want = _old_roundtrip_match(form, got, exp, options=opts)
            assert Q.roundtrip_match(form, got, exp, options=opts) is want, (form, got, exp, opts)
            r = Q.verify(got, exp, {"form": form, "options": opts})
            assert r.match is want and r.score == (1.0 if want else 0.0)
            n += 1
    assert n > 2000, "격자가 충분히 큼"


def test_old_rule_cases_from_qagen_tests():
    assert Q.roundtrip_match("span_question", "이유 없다", "이유 없다")
    assert Q.roundtrip_match("value_question", "6시간으로 한다", "6시간")
    assert not Q.roundtrip_match("value_question", "12시간", "6시간")
    assert not Q.roundtrip_match("value_question", "", "6시간")
    assert Q.roundtrip_match("truefalse", "거짓", "거짓") and not Q.roundtrip_match(
        "truefalse", "참", "거짓"
    )
    assert Q.roundtrip_match("mcq4", "①", "6시간", options=OPTS)
    assert not Q.roundtrip_match("mcq4", "②", "6시간", options=OPTS)
    exp = "1. 가나다\n2. 라마바"
    assert Q.roundtrip_match("list_question", "가나다\n라마바", exp)
    assert not Q.roundtrip_match("list_question", "가나다", exp), "목록 일부만은 불일치"
    # 덧붙임 20자 경계 — 계약 상수
    assert Q.ROUNDTRIP_EXTRA_CHARS == 20
    assert Q.roundtrip_match("value_question", "6시간" + "가" * 20, "6시간")
    assert not Q.roundtrip_match("value_question", "6시간" + "가" * 21, "6시간")


def test_registry_entry_and_source_sha_is_head_independent(tmp_path):
    info = V.REGISTRY["qa-roundtrip-1"]
    assert info.name == "qa-roundtrip-1" and info.version == 1 and info.ref == "qa-roundtrip-1"
    body = Path(Q.__file__).read_bytes()
    assert info.source_sha256 == V.source_sha256(Q.__file__)
    # 사본(머리 두 줄 + 같은 몸)은 같은 값 — 정본과 사본이 같은 `verifier_sha256` 을 내야 함

    copy = tmp_path / "qa_roundtrip.py"
    copy.write_bytes(b"# vendored from: x/y.py\n# sha256: " + b"0" * 64 + b"\n" + body)
    assert V.source_sha256(copy) == hashlib.sha256(body).hexdigest() == info.source_sha256


def test_version_and_releases_file_shape():
    assert re.fullmatch(r"vf-\d+", V.VERIFY_VERSION)
    assert isinstance(V.REGISTRY, Mapping) and all(k == v.name for k, v in V.REGISTRY.items())


def test_stdlib_only_and_relative_imports_only():
    root = Path(V.__file__).parent
    for p in root.glob("*.py"):
        text = p.read_text(encoding="utf-8")
        for m in re.finditer(r"^\s*(?:from|import)\s+([a-zA-Z_][\w.]*)", text, re.M):
            top = m.group(1).split(".")[0]
            assert top in {
                "__future__",
                "re",
                "unicodedata",
                "hashlib",
                "collections",
                "dataclasses",
                "pathlib",
                "typing",
                # 판 vf-2(trainset 계약 §6) — 표준 라이브러리 셋을 더함: 날짜 정규화(datetime)·수 정규화(decimal)·DEPS 지문(json)
                "datetime",
                "decimal",
                "json",
            }, (p.name, top)
        assert not re.search(r"^\s*(?:from|import)\s+pmodel_", text, re.M), (
            f"{p.name}: 절대 import 금지(사본으로 import 됨)"
        )


@pytest.mark.parametrize("form", FORMS)
def test_empty_expected_never_matches_except_list_and_truefalse(form):
    got = "무언가"
    ok = Q.roundtrip_match(form, got, "")
    assert ok is _old_roundtrip_match(form, got, "")
