# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, N812 — 한글 문장부호 · 모듈 한 글자 별칭
"""EX3(계약 §22.32.9 ⑤ · 장부 D2-0777) 구현자 최소 자기 시험 — R1 가리키는 말 · R2 시행 전 조문 · R3 양태 바꿈 틀(양성·음성), 판 이름.
문장·부칙은 모두 지어낸 법령꼴(검수 시트 글 아님). 실례 둘(상법 제542조의15 · 의료법 제34조의8)은 같은 꼴의 지어낸 부칙으로 — 실데이터 확인은 건조 실행.
수용 시험(규칙마다 양성·음성 대조·규칙 끄면 실패·골든)은 test-engineer 몫."""

from __future__ import annotations

import pytest
from pmodel_trainset import exam as E
from pmodel_trainset import examfalse as EF
from pmodel_trainset import exampool as EP
from pmodel_trainset import examrules as X


def test_versions_and_pool_unchanged() -> None:
    assert X.RULES == {
        "true": "ex-true-5",
        "edit": "ex-edit-8",  # ★ EX4 판 올림(§22.32.10 ⑦ 4 — R3 M2′)
        "item": "ex-item-8",  # ★ EX4 판 올림(R1′·R2 확장) · ★ EX5 판 올림(R2′ 항·호 꼬리표 — §22.32.11)
        "resp": "ex-resp-1",
    }
    # 생성판은 R1·R2 를 지나지 않음 — 판 그대로(끝난 생성판 시트 판정 대조 유지)
    assert EF.rules_of("norm")["item"] == "ex-item-5"
    # 풀 장부 이름은 SENT_DROPS 의 참 문장 규칙 앞머리만 씀 — EX3 의 새 이름(article_not_in_force)은 풀 장부에 들지 않음
    assert "article_not_in_force" in E.SENT_DROPS and "article_not_in_force" not in EP.POOL_DROPS


# ── R1 ──


@pytest.mark.parametrize(
    "st",
    [
        "본장의 죄를 범한 사람이 자수한 때에는 그 형을 감경한다.",
        "가목 및 나목에 해당하는 사람은 신고하여야 한다.",
        "제1항 각 목의 사항은 대통령령으로 정한다.",
        "이 장에서 정하지 아니한 사항은 위원회가 정한다.",
        "같은 장의 규정은 조합에 준용한다.",
        "이 조에 따른 신고는 서면으로 하여야 한다.",
        "위원장은 전항의 회의를 소집할 수 있다.",
        "다목부터 마목까지의 시설은 허가를 받아야 한다.",
    ],
)
def test_r1_positive(st: str) -> None:
    assert X.ex3_anaphora(st) is not None


@pytest.mark.parametrize(
    "st",
    [
        "이 법에 따른 신고는 서면으로 하여야 한다.",  # 「이 법」은 발문이 법령 이름을 댐
        "다목적 댐의 관리자는 수위를 기록하여야 한다.",  # 다목적
        "이 조례에서 정한 사항은 시장이 정한다.",  # 이 조례
        "이 장소에서는 흡연을 하여서는 아니 된다.",  # 이 장소
        "평가목표는 위원회가 정한다.",  # 낱말 안 「가목」
        "이장은 주민의 의견을 들어야 한다.",  # 이장(里長)
        '회사는 사원(이하 이 조에서 "사원"이라 한다)에게 알려야 한다.',  # 정의 범위 표지
        "업무의 범위(이하 이 장에서 같다)는 대통령령으로 정한다.",
        "교육 과목과 수목의 관리는 조례로 정한다.",  # 낱말 안 「과목」·「수목」(목 표지 아님)
        "제2조제4호가목부터 다목까지의 죄를 범한 사람은 가중처벌한다.",  # 호에 매인 목
        "제2조제3호가목의 학교 및 같은 호 다목의 교습소는 신고하여야 한다.",
        "영업자가 제6조제2호 각 목의 사항에 해당하면 허가를 취소하여야 한다.",
    ],
)
def test_r1_negative(st: str) -> None:
    assert X.ex3_anaphora(st) is None


# ── R2 ──

_ADD = """# 가법 부칙

## 부칙 <제100호,2020.1.1>

이 법은 공포한 날부터 시행한다.

## 부칙 <제200호,2025.7.22>

제1조(시행일) 이 법은 공포 후 1년이 경과한 날부터 시행한다. 다만, 제3조의2의 개정규정은 공포한 날부터 시행하고, 제10조, 제12조, 제20조의14 및 제20조의15의 개정규정은 2027년 1월 1일부터 시행한다.

제2조(경과조치) 생략

## 부칙 <제300호,2025.12.23>

제1조(시행일) 이 법은 공포 후 1년이 경과한 날부터 시행한다.

## 부칙(나법) <제400호,2026.3.10>

제1조(시행일) 이 법은 공포 후 6개월이 경과한 날부터 시행한다. 다만, 제5조의 개정규정은 2030년 1월 1일부터 시행한다.

## 부칙 <제500호,2026.4.1>

제1조(시행일) 이 법은 대통령령으로 정하는 날부터 시행한다.
"""


def _st(key: str, tag: str | None, eff: str = "20260910") -> tuple[str, str | None, bool]:
    return X.article_in_force(key, tag, X.addenda_blocks(_ADD), eff)


def test_r2_proviso_date_like_commercial_act() -> None:
    # 상법 제542조의15 꼴 — 단서가 그 조를 대고 2027-01-01 > 문서 시행일자
    assert _st("제20조의15", "[본조신설 2025.7.22]") == ("not_in_force", "20270101", False)
    # 같은 덩이 본문 날(공포 후 1년 = 2026-07-23) ≤ 문서 시행일자 → 시행
    assert _st("제20조의16", "[본조신설 2025.7.22]") == ("in_force", "20260723", False)
    assert _st("제3조의2", "[전문개정 2025.7.22]") == ("in_force", "20250722", False)


def test_r2_after_period_like_medical_act() -> None:
    # 의료법 제34조의8 꼴 — 공포 후 1년(2026-12-24) > 문서 시행일자 2026-10-02
    assert _st("제34조의8", "[본조신설 2025.12.23]", "20261002") == (
        "not_in_force",
        "20261224",
        False,
    )
    # 제목개정·이동은 조 본문의 시행과 무관 · 꼬리표 없음 = 정하지 않음
    assert _st("제34조의8", "[제목개정 2025.12.23]", "20261002")[0] == "undated"
    assert _st("제34조의8", None, "20261002")[0] == "undated"


def test_r2_unreadable_is_counted_not_dropped() -> None:
    assert _st("제9조", "[본조신설 2026.4.1]")[0] == "unparsed"  # 대통령령으로 정하는 날
    assert _st("제9조", "[본조신설 2024.5.5]")[0] == "no_block"
    assert X.article_in_force("제9조", "[본조신설 2026.4.1]", None, "20260910")[0] == "no_addenda"
    # 다른 법률 부칙 — 단서의 조 번호는 그 법률의 조라 쓰지 않고 본문 날(2026-09-11), 단서가 있었음을 셈
    assert _st("제5조", "[전문개정 2026.3.10]", "20261002") == ("in_force", "20260911", True)


def test_r2_ranges_and_period_forms() -> None:
    assert X.named_articles("제34조의2부터 제34조의9까지의 개정규정") == [((34, 2), (34, 9))]
    assert X.named_articles("부칙 제3조 및 제7조의 개정규정") == [((7, 0), (7, 0))]
    assert X.eff_date("공포 후 1년 6개월이 경과한 날", "20140121") == "20150722"
    assert X.eff_date("공포 후 30일이 경과한 날", "20200101") == "20200201"
    assert X.eff_date("공포 후 1개월이 경과한 날", "20250131") == "20250301"  # 달 끝
    assert X.eff_date("그 법 시행일", "20200101") is None


# ── R3 ──


def _modal(st: str, frm: str, to: str) -> tuple[X.Edit, X.Origin, X.EditCtx]:
    i = st.rindex(frm)
    return (
        X.Edit("modal", (i, i + len(frm)), frm, to),
        X.Origin("law:9", "제3조", 0, len(st)),
        X.EditCtx(text=st, scope=st, pool_set=frozenset(), pool_blob=""),
    )


@pytest.mark.parametrize(
    ("st", "frm", "to", "rule"),
    [
        ("조합원은 이사회의 승인을 받아 장부를 열람할 수 있다.", "할 수 있다", "하여야 한다", "M1"),
        ("임차인은 임대인의 동의를 얻어 전대할 수 있다.", "할 수 있다", "하여야 한다", "M1"),
        ("회원은 긴급한 경우에만 임시총회를 소집할 수 있다.", "할 수 있다", "하여야 한다", "M2"),
        ("보호자가 원할 경우 학교는 상담을 실시할 수 있다.", "할 수 있다", "하여야 한다", "M2"),
        (
            "이의신청은 처분이 있음을 안 날부터 30일 이내에 관할 세관장에게 하여야 한다.",
            "하여야 한다",
            "할 수 있다",
            "M3",
        ),
    ],
)
def test_r3_positive(st: str, frm: str, to: str, rule: str) -> None:
    e, o, ec = _modal(st, frm, to)
    assert X.cohere_rule(e, o, st, ec) == rule
    hits: dict[str, int] = {}
    assert X.edit_modal(o, st, ec, 0, hits) == X.COHERE_DROP and hits == {rule: 1}


@pytest.mark.parametrize(
    ("st", "frm", "to"),
    [
        ("시장은 필요한 경우 조사를 실시할 수 있다.", "할 수 있다", "하여야 한다"),  # 경우에만 아님
        (
            "허가를 받은 자는 매년 보고하여야 한다.",
            "하여야 한다",
            "할 수 있다",
        ),  # M1 은 할 수 있다→하여야 쪽만
        (
            "승인을 얻어야 하는 경우에는 주주는 승인을 청구할 수 있다.",
            "할 수 있다",
            "하여야 한다",
        ),  # 「얻어야」는 요건 진술
        (
            "신청인은 서류를 갖추어 시장에게 제출하여야 한다.",
            "하여야 한다",
            "할 수 있다",
        ),  # 「신청·…은」 주어 아님
    ],
)
def test_r3_negative(st: str, frm: str, to: str) -> None:
    e, o, ec = _modal(st, frm, to)
    assert X.cohere_rule(e, o, st, ec) is None
    assert isinstance(X.edit_modal(o, st, ec, 0, {}), X.Edit)


def test_r3_off_and_case_untouched(monkeypatch: pytest.MonkeyPatch) -> None:
    st = "조합원은 이사회의 승인을 받아 장부를 열람할 수 있다."
    e, o, ec = _modal(st, "할 수 있다", "하여야 한다")
    case = X.Origin("case:1", None, 0, len(st))
    assert X.cohere_rule(e, case, st, ec) is None  # 판례 문장은 보지 않음
    monkeypatch.setattr(
        X, "EX_COHERE_V1", {k: v for k, v in X.EX_COHERE_V1.items() if not k.startswith("M")}
    )
    assert X.edit_modal(o, st, ec, 0, {}) == e  # 규칙을 끄면 ex-edit-6 과 같은 변형
