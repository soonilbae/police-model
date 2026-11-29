# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, N812 — 한글 문장부호 · 모듈 한 글자 별칭
"""EX4(계약 §22.32.10 ⑦ · 장부 D2-0785) 구현자 최소 자기 시험 — R1′ 「다음 + 이름」 · R2 확장(㉮ 꼬리표 · ㉯ 호 목록 단서 · ㉰ 기준일) · R3 M2′.
문장·부칙은 모두 지어낸 법령꼴(검수 시트 글 아님). 꼬리표는 실데이터 꼴 그대로 metadata.amend_tags(reference_field · inline_tag)로,
부칙은 같은 법령키의 doc_kind law_addenda 문서로 싣는다(D2-0779). 실례(근로기준법 제13조 · 형사소송법 제244조의6 꼴)는 같은 꼴의 지어낸 부칙 —
실데이터 확인은 건조 실행. 수용 시험(규칙마다 양성·음성 · 규칙 끄면 실패 · 옛 판 재현)은 test-engineer 몫."""

from __future__ import annotations

import pytest
from pmodel_trainset import exam as E
from pmodel_trainset import examrules as X


def test_versions() -> None:
    assert (X.ITEM_VERSION, X.EDIT_VERSION, X.GEN_ITEM_VERSION) == (
        "ex-item-8",  # ★ EX5 R2′
        "ex-edit-8",
        "ex-item-5",
    )


# ── R1′ ──


@pytest.mark.parametrize(
    "st",
    [
        "신청인은 다음 서류등을 갖추어 시장에게 제출하여야 한다.",
        "보존 기간은 다음 각 기간으로 한다.",
        "회사는 다음 사항을 공고하여야 한다.",
        "위원장은 다음 해당 사항을 보고하여야 한다.",  # 「해」로 시작하나 때가 아님
    ],
)
def test_r1p_positive(st: str) -> None:
    assert X.ex4_next_name(st) is not None


@pytest.mark.parametrize(
    "st",
    [
        "신고는 사유가 발생한 날의 다음 날부터 7일 이내에 하여야 한다.",
        "보고서는 다음 해 3월 말일까지 제출하여야 한다.",
        "회비는 다음 달 10일까지 납부하여야 한다.",
        "예산은 다음 연도에 이월하여 사용할 수 있다.",
        "기간은 다음 날에 끝난다.",
        "그 사실을 다음과 같이 공고하여야 한다.",  # 붙여 쓴 「다음과」는 자족성 거름 몫
    ],
)
def test_r1p_negative(st: str) -> None:
    assert X.ex4_next_name(st) is None


# ── R2 — 실데이터 꼴 문서 ──

_ADD = """# 가법 부칙

## 부칙 <제100호,2010.6.4>

이 법은 공포한 날부터 시행한다.

## 부칙 <제21533호,2026.4.7>

제1조(시행일) 이 법은 공포한 날부터 시행한다. 다만, 제13조 및 제108조의 개정규정은 공포 후 8개월이 경과한 날부터 시행한다.

## 부칙 <제21857호,2026.8.4>

제1조(시행일) 이 법은 2026년 10월 2일부터 시행한다. 다만, 다음 각 호의 개정규정은 해당 각 호의 구분에 따른 날부터 시행한다.

1. 제197조의4, 제260조제1항, 제261조, 부칙 제15조제1항에 따라 개정되는 법률(제260조제1항의 개정규정과 관련된 부분으로 한정한다)의 개정규정: 공포 후 6개월이 경과한 날

2. 제220조의2 및 제244조의6의 개정규정: 공포 후 1년이 경과한 날

3. 제199조의2의 개정규정: 다음 각 목의 구분에 따른 날

가. 공소청: 공포 후 1년이 경과한 날

나. 그 밖의 기관: 공포한 날부터 3년을 넘지 아니하는 범위에서 대통령령으로 정하는 날

4. 부칙 제15조제23항에 따라 개정되는 법률 제21765호 나법 일부개정법률 제59조의3제4항의 개정규정: 2026년 12월 10일

제2조(적용례) 제197조의2의 개정규정은 이 법 시행 당시 송치받은 사건에 대해서도 적용한다.

## 부칙 <제22001호,2026.6.10>

이 법은 공포한 날부터 시행한다. 다만, 다음 각 호의 개정규정은 2027년 1월 1일부터 시행한다.

1. 제40조의 개정규정

2. 제41조제2항의 개정규정
"""


def _docs(tags: list[dict[str, str]], eff: str = "20261002") -> tuple[dict, dict]:
    main = {
        "id": "law:ga",
        "source": "law",
        "text": "# 가법",
        "metadata": {
            "doc_kind": "law_main",
            "src": {"법령ID": "009999", "법령명_한글": "가법", "법령키": "K9", "시행일자": eff},
            "amend_tags": tags,
        },
    }
    add = {
        "id": "law:ga:add",
        "source": "law",
        "text": _ADD,
        "metadata": {"doc_kind": "law_addenda", "src": {"법령키": "K9", "시행일자": eff}},
    }
    return main, add


def _law(tags: list[dict[str, str]], key: str, on: str | None, eff: str = "20261002") -> tuple:
    main, add = _docs(tags, eff)
    refs = X.article_tags(main["metadata"])
    blocks = X.addenda_blocks(add["text"])
    base = on.replace("-", "") if on else eff
    return X.article_in_force(key, refs.get(key), blocks, base)


def test_r2a_inline_tag_like_labor_act() -> None:
    # 근로기준법 제13조 꼴 — 조 제목 뒤 본문 꼬리표 <개정 2010.6.4, 2026.4.7> · 단서 공포 후 8개월 = 2026-12-08 > 기준일
    tags = [{"kind": "inline_tag", "anchor": "제13조", "tag": "<개정 2010.6.4, 2026.4.7>"}]
    assert _law(tags, "제13조", "2026-11-25") == ("not_in_force", "20261208", False)
    # 음성: 기준일이 시행일 뒤면 시행
    assert _law(tags, "제13조", "2026-12-08")[0] == "in_force"
    # EX3 판(조문참고자료의 본조신설·전문개정만)이었다면 꼬리표 없음
    assert not X.REF_WHOLE.findall("<개정 2010.6.4, 2026.4.7>")


def test_r2a_tag_kinds_and_latest_date() -> None:
    assert X.tag_dates("[본조신설 2020.1.1][제목개정 2026.4.7]") == ["20200101"]
    assert X.tag_dates("<신설 2026.4.7>") == ["20260407"]
    assert X.tag_dates("[개정 2026.4.7]") == ["20260407"]
    assert X.tag_dates("[신설 2026.4.7]") == ["20260407"]
    assert X.tag_dates("<삭제 2026.4.7>") == [] and X.tag_dates("<2026.4.7>") == []
    assert X.tag_dates("[종전 제5조는 제6조로 이동 <2026.4.7>]") == []
    # 조문참고자료 「[전문개정 2010.6.4]」 + 본문 꼬리표 「<개정 2026.4.7>」 — 가장 늦은 날의 덩이를 씀
    tags = [
        {"kind": "reference_field", "anchor": "제108조", "tag": "[전문개정 2010.6.4]"},
        {"kind": "inline_tag", "anchor": "제108조", "tag": "<개정 2026.4.7>"},
    ]
    assert _law(tags, "제108조", "2026-11-25")[0] == "not_in_force"
    # 항에 매인 꼬리표(anchor 「제108조 ②」): EX4(ex-item-7)는 조 꼬리표로 보지 않았음(undated) →
    # ★ EX5 R2′(ex-item-8 — 계약 §22.32.11 ③④): 그 조의 재료로 읽어 시행 전(시험 test_trainset_ex5 가 꼴마다 더 봄)
    tags = [{"kind": "inline_tag", "anchor": "제108조 ②", "tag": "<개정 2026.4.7>"}]
    assert _law(tags, "제108조", "2026-11-25")[0] == "not_in_force"


def test_r2b_list_proviso_like_criminal_procedure() -> None:
    blocks = X.addenda_blocks(_ADD)
    b = next(x for x in blocks if x.pub == "20260804")
    assert b.main == "20261002"
    # 형사소송법 제244조의6 꼴 — 2호 「공포 후 1년이 경과한 날」 = 2027-08-05
    assert b.date_of((244, 6)) == ("20270805", True)
    assert b.date_of((197, 4)) == ("20270205", True)
    assert b.date_of((261, 0)) == ("20270205", True)
    # 「다음 각 목의 구분에 따른 날」은 읽지 못함 — 그 조는 None(빼지 않고 셈)
    assert b.date_of((199, 2)) == (None, True)
    # 다른 법률(「…에 따라 개정되는 법률 …」)의 조 번호는 이 법 조로 읽지 않음 · 단서에 없는 조는 본문 날
    assert b.date_of((59, 3)) == ("20261002", False)
    tags = [{"kind": "reference_field", "anchor": "제244조의6", "tag": "[본조신설 2026.8.4]"}]
    assert _law(tags, "제244조의6", "2026-11-25") == ("not_in_force", "20270805", False)
    tags = [{"kind": "inline_tag", "anchor": "제199조의2", "tag": "<개정 2026.8.4>"}]
    assert _law(tags, "제199조의2", "2026-11-25")[0] == "unparsed"
    # 음성: 단서에 없는 조(본문 2026-10-02 ≤ 기준일) → 시행
    tags = [{"kind": "inline_tag", "anchor": "제197조의2", "tag": "<신설 2026.8.4>"}]
    assert _law(tags, "제197조의2", "2026-11-25") == ("in_force", "20261002", False)


def test_r2b_list_single_head_date() -> None:
    b = next(x for x in X.addenda_blocks(_ADD) if x.pub == "20260610")
    assert b.date_of((40, 0)) == ("20270101", True)
    assert b.date_of((41, 0)) == ("20270101", True)
    assert b.date_of((42, 0)) == ("20260610", False)


def test_r2c_base_date_is_in_force_on() -> None:
    # 문서 시행일자(2026-10-02)로 보면 시행 전이나 기준일 2026-11-25 로는 이미 시행(이미 시행된 개정 12 조 꼴)
    tags = [{"kind": "inline_tag", "anchor": "제261조", "tag": "<개정 2026.8.4>"}]
    assert _law(tags, "제261조", None, "20261002")[0] == "not_in_force"  # 2027-02-05 > 2026-10-02
    assert _law(tags, "제261조", "2027-02-05", "20261002")[0] == "in_force"
    assert _law(tags, "제261조", "2027-02-04", "20261002")[0] == "not_in_force"
    tags = [{"kind": "inline_tag", "anchor": "제13조", "tag": "<개정 2026.4.7>"}]
    assert _law(tags, "제13조", None, "20261209")[0] == "in_force"
    assert _law(tags, "제13조", "2026-11-25", "20261209")[0] == "not_in_force"


def test_r2_law_in_force_passes_base() -> None:
    main, add = _docs(
        [{"kind": "inline_tag", "anchor": "제13조", "tag": "<개정 2026.4.7>"}], "20261209"
    )

    class _A:  # law_in_force 는 조의 key 만 씀
        key = "제13조"

    assert X.law_in_force(main, add, [_A()])["제13조"][0] == "in_force"  # type: ignore[list-item]
    assert X.law_in_force(main, add, [_A()], "2026-11-25")["제13조"][0] == "not_in_force"  # type: ignore[list-item]


# ── R3 M2′ ──


def _modal(st: str, frm: str, to: str) -> tuple[X.Edit, X.Origin, X.EditCtx]:
    i = st.rindex(frm)
    return (
        X.Edit("modal", (i, i + len(frm)), frm, to),
        X.Origin("law:9", "제3조", 0, len(st)),
        X.EditCtx(text=st, scope=st, pool_set=frozenset(), pool_blob=""),
    )


@pytest.mark.parametrize(
    "st",
    [
        "경비원은 근무 중에만 경적을 휴대할 수 있다.",
        "피고인은 그 사유로만 즉시항고를 할 수 있다.",
        "당사자는 법령 위반을 이유로만 항고할 수 있다.",
        "위원은 회의가 열린 때에만 발언할 수 있다.",
        "조합은 서면으로만 이의를 제기할 수 있다.",
    ],
)
def test_m2p_positive(st: str) -> None:
    e, o, ec = _modal(st, "할 수 있다", "하여야 한다")
    assert X.cohere_rule(e, o, st, ec) == "M2"
    hits: dict[str, int] = {}
    assert X.edit_modal(o, st, ec, 0, hits) == X.COHERE_DROP and hits == {"M2": 1}


@pytest.mark.parametrize(
    "st",
    [
        "경비원은 법령에 따라 경적을 휴대할 수 있다.",
        "위원은 임기만료 전에 사임할 수 있다.",  # 「만료」는 「…만」 틀이 아님
        "회원은 금액에 만 원을 더하여 납부할 수 있다.",
    ],
)
def test_m2p_negative(st: str) -> None:
    e, o, ec = _modal(st, "할 수 있다", "하여야 한다")
    assert X.cohere_rule(e, o, st, ec) is None
    assert isinstance(X.edit_modal(o, st, ec, 0, {}), X.Edit)


def test_m2p_only_permissive_direction() -> None:
    st = "경비원은 근무 중에만 경적을 휴대하여야 한다."
    e, o, ec = _modal(st, "하여야 한다", "할 수 있다")
    assert X.cohere_rule(e, o, st, ec) is None


# ── 규칙판 고르기(exam.build) — R1′ 이 not_self_contained 에 셈 · 기준일 전달 ──


def _inputs(effective: str, sentence: str, tags: list[dict[str, str]], add: str) -> E.ExamIn:
    arts = [
        f"## 제1조(표지)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 {sentence} 기록실에 보관하여야 한다.",
        "## 제2조(도장)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 도장의 색상을 장부에 표시하여야 한다.",
        "## 제3조(서랍)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 서랍의 번호를 대장에 기재하여야 한다.",
        "## 제4조(색인)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 색인의 위치를 기록하여야 한다.",
        "## 제5조(봉투)\n\n기록물 관리 업무를 맡은 담당자는 보관 기간이 끝날 때까지 봉투의 번호를 확인하여야 한다.",
    ]
    src = {"법령ID": "000001", "법령명_한글": "표지법", "시행일자": effective, "법령키": "K000001"}
    doc = {
        "id": "law:sample",
        "source": "law",
        "text": "\n\n".join(arts),
        "metadata": {"doc_kind": "law_main", "src": src, "amend_tags": tags},
    }
    addenda = {
        "id": "law:sample:add",
        "source": "law",
        "text": add,
        "metadata": {"doc_kind": "law_addenda", "src": dict(src)},
    }
    return E.ExamIn(
        [doc, addenda], [], {}, {}, frozenset({"표지법", "000001", "law:sample", "law:sample:add"})
    )


def _boundary():  # noqa: ANN202
    b = E.B
    return b.Boundary(
        b.HeldView(), b.HeldView(), b.HeldView(), set(), None, None, b.NH.NearIndex(), 3, []
    )


def _select(ein: E.ExamIn, on: str | None) -> dict:
    review = E.Review()
    built = E.build(
        ein,
        _boundary(),
        review,
        seed=1,
        limit=None,
        max_items=None,
        input_is_sample=False,
        in_force_on=on,
    )
    return E.measures(built, review, "norm")["trainset.exam.ledger"]["item_select"]


_ADD2 = "# 표지법 부칙\n\n## 부칙 <제123호,2026.4.7>\n\n이 법은 공포 후 8개월이 경과한 날부터 시행한다.\n"


def test_build_r1p_counts_and_r2_base() -> None:
    plain = _select(_inputs("20261002", "표지를", [], _ADD2), None)
    assert plain["not_self_contained"] == 0
    hit = _select(_inputs("20261002", "다음 서류등을", [], _ADD2), None)
    assert hit["not_self_contained"] == 1
    tags = [{"kind": "inline_tag", "anchor": "제2조", "tag": "<개정 2026.4.7>"}]
    # 기준일 없음 → 문서 시행일자(2026-10-02) < 2026-12-08 → 시행 전
    assert _select(_inputs("20261002", "표지를", tags, _ADD2), None)["article_not_in_force"] == 1
    # 기준일 2026-12-08 → 시행
    on = _select(_inputs("20261002", "표지를", tags, _ADD2), "2026-12-08")
    assert on["article_not_in_force"] == 0 and on["articles"]["in_force"] == 1
