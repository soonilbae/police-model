# SPDX-License-Identifier: Apache-2.0
"""계약 질문 P (b) 최소 자기 시험 — 차단 목록 이름은 어절 경계 + 조사 꼬리로만 찾고, 일반 낱말인 이름은 빼기 표로 목록에서 뺀다(D2-0610).

계약·골든·음성 대조 전수는 test-engineer 몫."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json

import casegen_testlib as L
import pytest
from pmodel_casegen import casecheck as CC

BLK = frozenset({"홍길순", "이용하", "유지하", "이상의", "김일성", "이양하"})


@pytest.mark.parametrize(
    "text",
    [
        "홍길순",
        "참고인 홍길순이 현장에 있었다",
        "홍길순은",
        "홍길순을",
        "홍길순의 진술",
        "홍길순씨에게는",
        "홍길순에게서",
        "홍길순으로부터",
        "홍길순이라는 사람",
        "피고인은 홍길순이었다",
        "홍길순이었으며",
        "홍길순이므로",
        "홍길순인지",
        "홍길순과 함께",
        "(홍길순)",
        "홍길순, 임꺽정",
        "A홍길순",
        "「홍길순」",
    ],
)
def test_name_at_word_boundary_with_particle_is_caught(text: str) -> None:
    assert CC.blocklist_names_in(text, BLK) == ["홍길순"]


@pytest.mark.parametrize(
    "text",
    [
        "김홍길순",  # 앞이 한글 — 어절 첫머리가 아님
        "홍길순장",  # 꼬리가 조사가 아님
        "홍길순아파트",
        "이를 이용하여 편취하였다",  # 용언 어간 꼴 이름 + 어미(「-여」)
        "상태를 유지하였다",  # 「-였다」 는 꼬리가 아님
        "이용하고",
        "이양하였다",  # 모음 끝 「-였다」 는 꼬리가 아님(어간 꼴 이름)
        "홍길",  # 이름보다 짧음
    ],
)
def test_not_a_name_outside_word_boundary_or_with_verb_ending(text: str) -> None:
    assert CC.blocklist_names_in(text, BLK) == []


def test_tail_is_at_most_three_particle_pieces() -> None:
    assert CC.blocklist_names_in("홍길순씨에게는", BLK) == ["홍길순"]  # 씨+에게+는
    assert CC.blocklist_names_in("홍길순씨에게서는도", BLK) == []  # 넷
    assert all(t and not t.startswith(" ") for t in CC.NAME_TAILS)
    assert not ({"고", "며", "다", "여", "였다", "었다"} & CC.NAME_TAILS)


def _view_with(text: str) -> CC.CaseView:
    from test_casecheck import _view  # noqa: PLC0415 — 같은 폴더 시험의 깨끗한 보기

    v = _view()
    return dataclasses.replace(v, documents=(*v.documents, ("참고인 진술", text)))


def test_k1_names_uses_word_boundary() -> None:
    assert not CC.k1_names(_view_with("피의자는 계좌를 이용하여 돈을 받았다."), BLK)
    assert not CC.k1_names(_view_with("1천만 원 이상의 금액"), BLK - {"이상의"})
    hits = CC.k1_names(_view_with("참고인 홍길순이 현장에 있었습니다."), BLK)
    assert [h.check for h in hits] == ["cg.k1_names"] and "홍길순" in hits[0].detail
    # 음성 대조: 옛 부분 문자열 찾기라면 「이용하여」 가 걸렸다
    assert "이용하" in "피의자는 계좌를 이용하여 돈을 받았다."


# ── 빼기 표 · 짓는 스크립트(오프라인 — 원천 없이 저장소 파일만)

BUILD = L.REPO / "scripts/data/blocklist/build_name_blocklist.py"
TABLES = L.REPO / "recipes/police/clean_tables"


def _build_mod():
    spec = importlib.util.spec_from_file_location("build_name_blocklist", BUILD)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def test_apply_exclusions_removes_and_refuses_stale_table() -> None:
    m = _build_mod()
    kept, removed = m.apply_exclusions({"홍길순", "이상의", "최대한"}, ["이상의"])
    assert kept == ["최대한", "홍길순"] and removed == ["이상의"]
    with pytest.raises(SystemExit):
        m.apply_exclusions({"홍길순"}, ["이상의"])  # 표가 다른 판 목록을 보고 지어짐
    with pytest.raises(SystemExit):
        m.exclusion_names("# 머리\n이름\t판정\n이상의\t-\n이상의\t-\n")  # 겹침
    with pytest.raises(SystemExit):
        m.exclusion_names("# 머리\n이름\t판정\n이상\t-\n")  # 3 글자 아님
    assert m.exclusion_names("# 머리\n이름\t판정\n이상의\t-\n") == ["이상의"]


def test_committed_list_matches_exclusion_table_and_provenance() -> None:
    m = _build_mod()
    lst = (TABLES / "name_blocklist.txt").read_bytes()
    prov = json.loads((TABLES / "name_blocklist.txt.provenance.json").read_text(encoding="utf-8"))
    excl_path = TABLES / "name_blocklist_common_words.tsv"
    excl = m.exclusion_names(excl_path.read_text(encoding="utf-8"))
    names = set(m.data_lines(lst.decode("utf-8")))
    assert prov["output_sha256"] == "sha256:" + hashlib.sha256(lst).hexdigest()
    assert prov["exclusion_table"]["sha256"] == hashlib.sha256(excl_path.read_bytes()).hexdigest()
    assert (
        prov["exclusion_table"]["names"]
        == len(excl)
        == prov["stats"]["common_word_excluded"]["names"]
    )
    assert not names & set(excl)
    assert (
        len(names) + len(excl)
        == prov["stats"]["union_before_exclusion"]
        == prov["stats"]["names"] + len(excl)
    )
    # 실존 인물로 읽히는 이름은 빼기 표에 들지 않음(판정 규칙 — 엇갈리면 남김)
    assert {"김일성", "김정일", "이명박", "박근혜", "노무현"} <= names
