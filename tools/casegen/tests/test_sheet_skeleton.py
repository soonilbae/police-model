# SPDX-License-Identifier: Apache-2.0
"""죄명 표 시트(`sheet --frame offense_table`)·판결 읽기·뼈대·가상화·꼴 배정의 결정적 동작(지어낸 판결로)."""

from __future__ import annotations

import dataclasses
import json
from types import SimpleNamespace

import casegen_testlib as L
import pytest
from pmodel_casegen import checks as CK
from pmodel_casegen import forms as FM
from pmodel_casegen import judgment as J
from pmodel_casegen import offense_table as OT
from pmodel_casegen import plan as PL
from pmodel_casegen import skeleton as SK
from pmodel_casegen.params import CasegenParams
from pmodel_casegen.statute import StatuteIndex


def test_offense_sheet_rows_match_table_and_postcheck(tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    st = L.make_clean(out, "law-clean", L.statute_rows())
    rc, status, log = L.run(
        "sheet",
        {"statute": st, "frame": "offense_table", "seed": 7},
        out,
        tmp_path / "run",
        cwd=tmp_path,
    )
    assert rc == 0, log[-2000:]
    d = L.art_dir(out, "casegen", "casegen-offense-sheet")
    rows, keys = L.rows(d, "rows"), L.rows(d, "key")
    assert (
        [r["row_id"] for r in rows]
        == [OT.row_id(dict(r)) for r in OT.ROWS]
        == [k["row_id"] for k in keys]
    )
    form = (d / "form" / "judgments.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(form) == len(OT.ROWS) and all(
        set(json.loads(x))
        == {"row_id", "verdict", "basis", "judge", "model", "judged_at", "prompt_sha256"}
        for x in form
    )
    assert all("(현행 조문을 찾지 못함)" not in r["evidence"] for r in rows)
    monkeypatch.chdir(tmp_path)
    assert CK.postcheck(d, out=out) == []
    rc2, _st, log2 = L.run(
        "sheet",
        {"statute": st, "frame": "first_look", "seed": 7},
        out,
        tmp_path / "run2",
        cwd=tmp_path,
    )
    assert rc2 == 2 and "param_value_not_implemented" in log2


def test_offense_phrase_missing_stops_before_start(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    rows = L.statute_rows()
    for r in rows:
        r["text"] = r["text"].replace(
            "20년 이하의 징역", "15년 이하의 징역"
        )  # 법정형이 바뀐 현행 법령
    st = L.make_clean(out, "law-clean", rows)
    rc, _s, log = L.run(
        "sheet",
        {"statute": st, "frame": "offense_table"},
        out,
        tmp_path / "run",
        cwd=tmp_path,
        extra=["--precheck-only"],
    )
    assert rc == 2 and "offense_phrase_missing" in log


def _laws() -> tuple[StatuteIndex, J.LawNames]:
    ix = StatuteIndex.of(L.statute_rows())
    return ix, J.LawNames.of(
        [*ix.names_all, "정보통신망 이용촉진 및 정보보호 등에 관한 법률", "공직선거법"]
    )


@pytest.mark.parametrize(
    ("app", "keys", "old"),
    [
        (
            "1. 범죄사실에 대한 해당법조\n\n각 형법 제347조 제1항, 제30조\n\n1. 경합범가중\n\n형법 제37조 전단",
            ["형법|제347조", "형법|제30조"],
            [],
        ),
        ("1. 범죄사실에 대한 해당법조: 형법 제260조 제1항", ["형법|제260조"], []),
        ("형법 제37조 전단의 경합범이므로 같은 법 제38조", ["형법|제37조", "형법|제38조"], []),
        (
            "정보통신망 이용촉진 및 정보보호 등에 관한 법률 제70조 제1항",
            ["정보통신망이용촉진및정보보호등에관한법률|제70조"],
            [],
        ),
        (
            "구 형법(2016. 1. 6. 법률 제0000호로 개정되기 전의 것) 제260조",
            ["형법|제260조"],
            ["형법|제260조"],
        ),
    ],
)
def test_applied_articles(app, keys, old):
    _ix, laws = _laws()
    aa = J.applied_articles(app, laws, whole="같은 법" in app)
    assert list(aa.keys) == keys
    assert sorted(k for k in aa.keys if aa.is_old(k)) == old, (
        "구법 표지는 「구 ○○법(…) 제N조」로 직접 인용된 조만"
    )


def test_skip_reasons_follow_contract_order_and_skeleton_marks():
    ix, laws = _laws()
    adopt = SK.Adoption(frozenset(OT.row_id(dict(r)) for r in OT.ROWS))
    got = {}
    for row in L.judgment_rows():
        sel = SK.select(
            row, held={"prec:900005"}, laws=laws, statute=ix, adoption=adopt, min_facts_chars=120
        )
        got[sel.doc_id] = sel.skip or "ok"
        if sel.doc_id == "prec:900001":
            sk = sel.skeleton
            assert (
                sk is not None
                and sk.offenses == ("사기",)
                and sk.concurrence == "real"
                and "co_principal" in sk.markers
            )
            assert sk.amount_total == 4000000 and sk.fact_amounts == (1500000, 2500000, 4000000)
            assert sk.repeat == {"prior_end": "2014-01-20"} and L.JUDGE in sk.source_names
    assert got == {
        "prec:900001": "ok",
        "prec:900002": "ok",
        "prec:900003": "ok",
        "prec:900004": "ok",
        "prec:900005": "held_out",
        "prec:900006": "not_criminal",
        "prec:900007": "facts_short",
        "prec:900008": "facts_by_reference",
        "prec:900009": "offense_unknown",
        "prec:900010": "old_law_only",
    }


def _tables(blocked=L.BLOCKED) -> SK.SurrogateTables:
    names = (L.REPO / "recipes/police/clean_tables/surrogate_names.tsv").read_text(encoding="utf-8")
    regions = (L.REPO / "recipes/police/clean_tables/surrogate_regions.tsv").read_text(
        encoding="utf-8"
    )
    return SK.SurrogateTables.parse(names, regions, "\n".join(blocked))


def test_virtualize_avoids_blocklist_source_names_and_regions_and_shifts_years():
    ix, laws = _laws()
    row = L.judgment_rows()[0]
    sel = SK.select(
        row,
        held=set(),
        laws=laws,
        statute=ix,
        adoption=SK.Adoption(frozenset(OT.row_id(dict(r)) for r in OT.ROWS)),
        min_facts_chars=120,
    )
    t = _tables()
    first = SK.virtualize(sel.skeleton, row["text"], t, 7)
    # 음성 대조: 고른 이름을 모두 차단 목록에 넣으면 다른 이름이 골라져야 함
    picked = [n for _r, n in first.cast]
    again = SK.virtualize(sel.skeleton, row["text"], _tables((*L.BLOCKED, *picked)), 7)
    assert not set(n for _r, n in again.cast) & set(picked)
    assert len(set(picked)) == len(picked), "같은 사건 안 이름 겹침 0"
    assert (
        first.region[0]
        and first.region[0] not in row["text"]
        and first.region[1] not in row["text"]
    )
    shifted = [int(x[:4]) for x in first.shifted_dates if not x.startswith(("2013", "2014"))]
    assert all(2023 <= y <= 2025 for y in shifted) or first.year_shift == 2023 - 2013
    assert SK.virtualize(sel.skeleton, row["text"], t, 7) == first, "결정적"


def test_assign_respects_record_ratio_lookup_and_materials():
    ix, laws = _laws()
    adopt = SK.Adoption(frozenset(OT.row_id(dict(r)) for r in OT.ROWS))
    for row in L.judgment_rows()[:4]:
        sk = SK.select(
            row, held=set(), laws=laws, statute=ix, adoption=adopt, min_facts_chars=120
        ).skeleton
        for seed in range(30):
            fs = SK.assign(sk, seed, enabled=FM.FORM_IDS, qmin=3, qmax=5, rmin=2, rof=3)
            assert 3 <= len(fs) <= 5 and len(set(fs)) == len(fs)
            assert sum(FM.is_record_needed(f) for f in fs) >= FM.needed_of(len(fs), 2, 3)
            assert sum(bool(FM.FORMS[f]["lookup"]) for f in fs) <= 1
            have = SK.materials(sk)
            assert all(all(m in have for m in FM.FORMS[f]["needs"]) for f in fs)
    # 음성 대조: 구법·개정 뒤 조문 — 법정형(체포 요건) 꼴 재료가 없음
    sk2 = SK.select(
        L.judgment_rows()[1], held=set(), laws=laws, statute=ix, adoption=adopt, min_facts_chars=120
    ).skeleton
    revised = dataclasses.replace(
        sk2, max_years=None, max_phrase=None, prosecution=(), revised_since=("형법|제260조",)
    )
    assert not ({"max_years", "prosecution"} & SK.materials(revised))
    assert all(
        f not in ("arrest", "prosecution")
        for s in range(30)
        for f in SK.assign(revised, s, enabled=FM.FORM_IDS, qmin=3, qmax=5, rmin=2, rof=3)
    )


def test_revised_since_from_amend_tags():
    rows = L.statute_rows()
    for r in rows:
        if r["metadata"]["src"]["법령명_한글"] == "형법":
            r["metadata"]["amend_tags"] = [
                {"anchor": "제260조 ①", "kind": "inline_tag", "tag": "<개정 2020.12.8>"}
            ]
    ix = StatuteIndex.of(rows)
    assert ix.revised_after("형법|제260조", 20170105) and not ix.revised_after(
        "형법|제260조", 20210101
    )
    assert not ix.revised_after("형법|제347조", 20170105)


def test_plan_limit_takes_hash_ordered_sample():
    ix, _laws_ = _laws()
    p = CasegenParams.model_validate({"limit": 2, "min_facts_chars": 120, "seed": 7})
    inp = PL.PlanInputs(
        ix,
        J.LawNames.of(ix.names_all),
        frozenset({"prec:900005"}),
        frozenset(),
        SK.Adoption(frozenset(OT.row_id(dict(r)) for r in OT.ROWS)),
        _tables(),
    )
    plan = PL.plan_units(SimpleNamespace(params=p), L.judgment_rows(), inp)
    assert len(plan.units) == 2 and all(u.skip_reason is None for u in plan.units)
    assert len(plan.planned) == 4 and plan.n_input == 10
    assert plan.skipped["held_out"] == 1 and sum(plan.skipped.values()) == 6


def test_roles_keep_numbers_before_particles_and_org_names_are_source_tokens():
    """실데이터 건조 실행에서 본 결함의 고정 — 「공소외 2에게」의 번호를 놓치던 것, 기관 이름(경찰서·법원·역)이 원천 조각에서 빠지던 것."""
    facts = "피고인은 피해자 경위 공소외 2에게 전화하고, 공소외 3과 공소외 4대표를 언급하였다. 피고인 A는 함께 갔다."
    assert SK._roles(facts) == ["피고인", "피해자", "공소외 2", "공소외 3", "공소외 4", "피고인 A"]
    toks = SK.source_tokens(
        "피고인은 수원중부경찰서 지령실에 전화하고 합정역 앞에서 기다렸다. 인천지방법원에서 선고받았다.",
        "",
    )
    assert {"수원중부경찰서", "합정역", "인천지방법원"} <= set(toks)


def test_old_law_mark_is_per_cited_article_unless_until_clause():
    _ix, laws = _laws()
    a = J.applied_articles(
        "구 형법(2010. 4. 15. 법률 제0000호로 개정되기 전의 것) 제42조, 형법 제347조 제1항",
        laws,
        whole=True,
    )
    assert a.is_old("형법|제42조") and not a.is_old("형법|제347조")
    b = J.applied_articles(
        "구 형법(2010. 4. 15. 개정되기 전의 것, 이하 같다) 제42조, 형법 제347조", laws, whole=True
    )
    assert b.is_old("형법|제347조"), "「이하 같다」면 그 법령 전체"


def test_by_reference_anywhere_and_amounts_before_won_in():
    assert J.by_reference(
        "1. 범죄사실 일부 고침 "
        + "가" * 600
        + " 나머지는 원심판결 판시와 같으므로 이를 그대로 인용한다."
    )
    assert [v for v, _a, _b in J.amounts("30,000원인 것처럼 속이고 1조 7천억원을 받았다")] == [
        30000,
        1_700_000_000_000,
    ]


def test_region_avoids_metro_abbreviation_in_source():
    """원천이 「서울 마포구」처럼 약칭으로 적으면 가상 지명에 서울특별시를 고르지 않음(건조 실행 prec:233421 — 고른 지명이 원천 조각에 걸림)."""
    assert SK.metro_abbrev("충청북도") == "충북" and SK.metro_abbrev("서울특별시") == "서울"
    ix, laws = _laws()
    row = dict(L.judgment_rows()[1])
    row["text"] = row["text"].replace("지어낸시 골목길", "서울 마포구 골목길")
    sel = SK.select(
        row,
        held=set(),
        laws=laws,
        statute=ix,
        adoption=SK.Adoption(frozenset(OT.row_id(dict(r)) for r in OT.ROWS)),
        min_facts_chars=120,
    )
    for seed in range(20):
        v = SK.virtualize(sel.skeleton, row["text"], _tables(), seed)
        assert "서울" in v.source_tokens and v.region[0] != "서울특별시"
