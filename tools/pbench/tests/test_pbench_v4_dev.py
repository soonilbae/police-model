# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항)
"""pbench 계약 판 4(pbench.md §17, 연구용 보존 목록 v0) 구현자(tool-builder)의 최소 자기 시험.

핵심 규칙은 합성 기록으로 직접(PB-42~46), 도구 전체는 합성 상류(vslice) + ingest 가 만든 합성 qa 산출물로 돌린다(PB-40·41·47·49).
독립 시험(PB-40~49 본격 판)은 test-engineer 몫 — 여기는 구현이 돌고 핵심 칸이 맞는지만.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pbench_testlib as P
import pytest
from pmodel_pbench import _frame as F
from pmodel_pbench import study as S
from pmodel_pbench import units as U

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools/ingest/tests"))
from test_pbench_v3_te import World, lrow  # noqa: E402
from test_pbench_v4_te import V6_NEW_MEASURES  # noqa: E402

ALL_KEYS = ["doc_id", "case_key", "context_hash", "question_near_dup"]
ALL_ALLOW = dict.fromkeys(
    (
        "download",
        "store",
        "train",
        "evaluate",
        "rag_index",
        "serve_output",
        "serve_passage",
        "distribute",
        "release_weights",
        "cross_border_process",
    ),
    "allow",
)


def prm(**kw):
    base = {
        "seed": 0,
        "limit": None,
        "regroup_keys": ALL_KEYS,
        "qa_reserve": {},
        "eval_use_sources": [],
        "duty_precedent_articles": [],
        "duty_precedent_max": None,
    }
    base.update(kw)
    return SimpleNamespace(**{k: v for k, v in base.items()})


def rec(
    i,
    source="s",
    *,
    key=None,
    kind="case",
    group="",
    doc=None,
    court="",
    nos=(),
    excl=False,
    vals=None,
):
    return S.DRec(
        f"qa:{source}:{i}",
        source,
        0,
        group,
        doc,
        key if key is not None else f"k{i}",
        kind,
        court,
        tuple(nos),
        None,
        excl,
        dict(vals or {}),
    )


def reserve_params(**kw):
    return prm(qa_reserve={"s": SimpleNamespace(target_items=kw.pop("target", 5))}, **kw)


# ═════════════════ PB-42·43 — 사건·문서 단위로 목표 문항 수까지 ═════════════════
def _cases(n_cases=40, per=3):
    return [[rec(f"{c}-{j}", key=f"case{c}") for c in range(n_cases) for j in range(per)]]


def test_pb42_case_units_stay_whole_and_stop_at_target():
    per = _cases()
    got = S.reserve(per, reserve_params(target=10))
    by_case = {}
    for r in per[0]:
        by_case.setdefault(r.unit_key, []).append(r.id in got)
    for k, flags in by_case.items():  # 같은 사건의 문항은 모두 같은 쪽
        assert len(set(flags)) == 1, k
    assert all(v == S.REASON_CASE for v in got.values())
    n = len(got)
    assert 10 <= n <= 12  # 사건 단위(3문항)라 목표 10 에 닿는 첫 사건에서 멈춤
    assert S.reserve(per, reserve_params(target=10)) == got  # 결정적
    assert S.reserve(per, reserve_params(target=10, seed=7)) != got  # 시드가 손잡이


def test_pb42_excluded_records_do_not_count_toward_target():
    per = [[rec(f"{c}-{j}", key=f"c{c}", excl=(j == 0)) for c in range(30) for j in range(3)]]
    got = S.reserve(per, reserve_params(target=8))
    live = sum(1 for r in per[0] if r.id in got and not r.excluded)
    assert 8 <= live <= 9 and sum(1 for r in per[0] if r.id in got and r.excluded) >= 4


def test_pb43_doc_units_and_unlisted_sources_and_eval_use():
    per = [
        [rec(f"d{c}-{j}", key=f"doc{c}", kind="doc") for c in range(20) for j in range(2)],
        [rec(i, source="t") for i in range(5)]
        + [rec(i, source="u", key=f"x{i}") for i in range(5)],
    ]
    p = prm(
        qa_reserve={"s": SimpleNamespace(target_items=6), "u": SimpleNamespace(target_items=0)},
        eval_use_sources=["t"],
    )
    got = S.reserve(per, p)
    assert {v for k, v in got.items() if ":s:" in k} == {S.REASON_DOC}
    assert sum(1 for k in got if ":s:" in k) in (6, 7)
    assert {v for k, v in got.items() if ":t:" in k} == {S.REASON_EVAL_USE} and sum(
        1 for k in got if ":t:" in k
    ) == 5  # 쓰임이 평가 전용 → 전부
    assert not any(":u:" in k for k in got)  # 목표 0 = 학습만
    assert S.sample_take(per, 3) <= {r.id for recs in per for r in recs}


def test_pb46_source_split_is_never_read():
    base = {"id": "qa:s:1", "source": "s", "group_id": "g", "doc_ref": None, "triage": {}}
    a = S.summarize({**base, "metadata": {"src_split": "train", "src": {"caseNo": "2020다1"}}}, 0)
    b = S.summarize(
        {**base, "metadata": {"src_split": "validation", "src": {"caseNo": "2020다1"}}}, 0
    )
    assert a == b and a.unit_kind == "case"


def test_case_key_reads_both_adapter_spellings():
    """형사법 원천은 courtName·caseNum, 나머지는 courtNm·caseNo — 같은 사건이면 같은 열쇠. 사건번호가 없으면 precedId(단위만 — 잇지 않음)."""
    base = {"id": "qa:s:1", "source": "s", "group_id": "g", "doc_ref": None, "triage": {}}

    def one(src):
        return S.summarize({**base, "metadata": {"src": src}}, 0)

    a = one({"courtNm": "서울고등법원", "caseNo": "2020노5", "precedId": "9"})
    b = one({"courtName": "서울고등법원", "caseNum": "2020노5", "precedId": "10"})
    assert (a.unit_kind, a.unit_key, a.case_court, a.case_nos) == (
        b.unit_kind,
        b.unit_key,
        b.case_court,
        b.case_nos,
    )
    assert a.case_court == "서울고등법원" and a.case_nos == ("2020노5",)
    c = one({"courtName": "서울고등법원", "precedId": "123456"})
    assert c.unit_kind == "case" and c.case_nos == ()  # 단위만 — 판례 원문과 잇지 않음
    assert one({}).unit_kind == "rec"


# ═════════════════ PB-50 — 셈 조건(count_where·count_except) ═════════════════
def _cond_params(target, where=None, exc=None):
    return prm(
        qa_reserve={"s": SimpleNamespace(target_items=target, count_where=where, count_except=exc)}
    )


def test_pb50_units_without_countable_records_are_never_opened_but_follow_when_opened():
    # 사건 c: 이슈 문항 2 + 요약 문항 3(셈 밖) — 셈 2. 사건 n: 요약 문항만 — 셈 0(열지 않음)
    per = [
        [
            rec(f"c{c}-i{j}", key=f"c{c}", vals={"subset": "issue_qa"})
            for c in range(20)
            for j in range(2)
        ]
        + [
            rec(f"c{c}-s{j}", key=f"c{c}", vals={"subset": "sum"})
            for c in range(20)
            for j in range(3)
        ]
        + [rec(f"n{c}-s", key=f"n{c}", vals={"subset": "sum"}) for c in range(20)]
    ]
    p = _cond_params(6, where={"subset": ["issue_qa"]})
    got = S.reserve(per, p)
    opened = {r.unit_key for r in per[0] if r.id in got}
    assert all(k.startswith("c") for k in opened) and len(opened) == 3  # 셈 2 × 3 사건 = 6
    for r in per[0]:  # 연 사건의 요약 문항은 셈 밖이어도 함께(같은 사유·같은 쪽)
        assert (r.id in got) == (r.unit_key in opened)
    assert not any(r.unit_key.startswith("n") for r in per[0] if r.id in got)
    # 셈 대상 수가 목표와 맞음
    rule = S.count_rule(p, "s")
    assert sum(S.is_counted(r, rule) for r in per[0] if r.id in got) == 6


def test_pb50_count_except_and_missing_key_and_excluded():
    per = [
        [
            rec("a", key="a", vals={"src.courtNm": "국민권익위원회"}),
            rec("b", key="b", vals={"src.courtNm": "서울행정법원"}),
            rec("c", key="c", vals={}),  # 키 없음 = 「맞지 않음」 → except 에 안 걸려 셈 대상
            rec("d", key="d", vals={"src.courtNm": "서울행정법원"}, excl=True),  # 제외 표시 = 셈 밖
        ]
    ]
    rule = S.count_rule(_cond_params(9, exc={"src.courtNm": ["국민권익위원회"]}), "s")
    assert [S.is_counted(r, rule) for r in per[0]] == [False, True, True, False]
    where = S.count_rule(_cond_params(9, where={"subset": ["issue_qa"]}), "s")
    assert not any(S.is_counted(r, where) for r in per[0])  # 키 없는 기록은 where 에 맞지 않음
    assert all(S.is_counted(r, S.count_rule(_cond_params(9), "s")) for r in per[0][:3])  # 조건 없음


def test_pb50_param_shape_rejects_other_key_forms_and_empty_lists():
    from pmodel_pbench.params import QaReserve
    from pydantic import ValidationError

    QaReserve(target_items=1, count_where={"subset": ["a"]}, count_except={"src.courtNm": ["b"]})
    for bad in ({"metadata.subset": ["a"]}, {"src.": ["a"]}, {"subset": []}):
        with pytest.raises(ValidationError):
            QaReserve(target_items=1, count_where=bad)


# ═════════════════ PB-45 — 직무 판례 조문 대조 ═════════════════
@pytest.mark.parametrize(
    "ref, want",
    [
        ("형사소송법 제200조의3", True),
        ("교통사고처리특례법 제3조 제1항, 형사소송법 제200조의3 제1항", True),
        ("형사소송법 제200조의3제1항", True),
        ("형사소송법 제2000조", False),  # 숫자가 이어짐 — 다른 조
        ("형사소송법 제200조의35", False),
        ("구 형사소송법 제200조의3", True),  # 「구」를 지움(§17.11 ② 규칙 3 — 알려진 한계)
        ("형사소송법 제200조의 3", True),  # 「의」 뒤 공백을 지움
        ("형사소송법 제211조, 같은 법 제200조의3", True),  # 「같은 법」은 앞 이름을 이어받음
        ("민법 제1조, 제200조의3", False),  # 이름을 이어받는 조는 앞 조각의 법령 이름
        ("형사소송법 제44조, 제200조의3", True),  # 뒤 조가 앞 법령 이름을 이어받아 걸림
        ("[1] 민법 제1조 [2] 형사소송법 제200조의3", True),  # [n] 은 구분자
        ("가. 형사소송법 제200조의3", True),  # 앞머리 「가.」 표시를 지움
        ("형사소송법 제200조의4 제1항", False),
        (
            "형사소송법(2007. 6. 1. 법률 제8496호로 개정되기 전의 것) 제200조의3",
            True,
        ),  # 괄호 안을 지움
        ("도로교통법시행령 제44조", False),  # 이름이 달라(시행령) 걸리지 않음
        ("경찰관 직무집행법", True),  # 조 없이 법 이름만 인용 = 전 조문 인용
        ("도로교통법 제44조의2", False),
        ("도로교통법 제440조", False),
        ("도로교통법 제44조", True),
        ("경찰관 직무집행법 제3조", True),  # 법령 이름만 적은 항목 = 전 조문
        ("경찰관 직무집행법시행령 제3조", False),
        (None, False),
    ],
)
def test_pb45_duty_articles_cite_as_written(ref, want):
    arts = ["형사소송법 제200조의3", "도로교통법 제44조", "경찰관 직무집행법"]
    assert S.cites(ref, arts) is want


def test_pb51_parse_refs_matches_the_four_oracle_examples():
    """기준 = work/holdout-study/de/ref_parse.py 의 예 넷(셈 오라클) — 읽은 (법령 이름, 조) 집합이 같음."""
    cases = [
        (
            "[1] 민법 제766조 제1항 / [2] 민법 제766조 제1항, 형사소송법 제200조의3",
            {("민법", "766"), ("형사소송법", "200의3")},
        ),
        (
            "구 형사소송법(2007. 6. 1. 법률 제8496호로 개정되기 전의 것) 제115조 제1항, 제196조 제2항, 제200조의3, 제200조의4 제1항",
            {
                ("형사소송법", "115"),
                ("형사소송법", "196"),
                ("형사소송법", "200의3"),
                ("형사소송법", "200의4"),
            },
        ),
        (
            "도로교통법 제44조 제1항, 제148조의2, 도로교통법시행령 제3조, 경찰관 직무집행법 제3조 제1항",
            {
                ("도로교통법", "44"),
                ("도로교통법", "148의2"),
                ("도로교통법시행령", "3"),
                ("경찰관직무집행법", "3"),
            },
        ),
        (
            "형사소송법 제200조의 3, 같은 법 제211조",
            {("형사소송법", "200의3"), ("형사소송법", "211")},
        ),
    ]
    for ref, want in cases:
        assert set(S.parse_refs(ref)) == want, ref


def test_pb45_duty_cap_is_hash_order_and_skips_held():
    docs = []
    for i in range(30):
        d = U.Doc(f"prec:{i}", "precedent", "precedent", 0, str(1000 + i), str(1000 + i), None)
        d.duty_ref = "형사소송법 제200조의3"
        docs.append(d)
    p = prm(duty_precedent_articles=["형사소송법 제200조의3"], duty_precedent_max=5)
    got = S.duty_pick(docs, set(), p)
    assert len(got) == 5 and got == S.duty_pick(docs, set(), p)
    held = {got[0].id}
    again = S.duty_pick(docs, held, p)  # 이미 보존된 판례는 후보에서 빠지고 다음 순서가 채움
    assert len(again) == 5 and got[0].id not in {d.id for d in again}
    assert S.duty_pick(docs, set(), prm(duty_precedent_articles=[], duty_precedent_max=5)) == []


# ═════════════════ 옛 판 품음(PB-40 핵심) ═════════════════
def test_pb40_prior_check_reports_missing_and_changed_units():
    prior = [
        {
            "unit_id": "doc:a",
            "reason": "time_split",
            "train_policy": "exclude_doc",
            "group_id": "group:1",
        },
        {
            "unit_id": "doc:b",
            "reason": "group_closure",
            "train_policy": "exclude_doc",
            "group_id": "group:1",
        },
        {
            "unit_id": "item:c#1",
            "reason": "item_sample",
            "train_policy": "exclude_item",
            "group_id": "group:c#1",
        },
        {
            "unit_id": "doc:z",
            "reason": "time_split",
            "train_policy": "exclude_doc",
            "group_id": "group:9",
        },
    ]
    new = [
        {
            "unit_id": "doc:a",
            "reason": "time_split",
            "train_policy": "exclude_doc",
            "group_id": "group:0",
        },
        {
            "unit_id": "doc:b",
            "reason": "group_closure",
            "train_policy": "exclude_doc",
            "group_id": "group:0",
        },
        {
            "unit_id": "item:c#1",
            "reason": "item_sample",
            "train_policy": "exclude_item",
            "group_id": "group:c#1",
        },
        {
            "unit_id": "doc:z",
            "reason": "time_split",
            "train_policy": "exclude_doc",
            "group_id": "group:0",
        },
    ]
    bad, merged = S.prior_check(prior, new)
    assert bad == [] and merged == 1  # 옛 묶음 둘(group:1·group:9)이 새 묶음 하나로 합쳐짐
    bad, _ = S.prior_check(prior, new[:3])
    assert bad == ["doc:z: 새 판에 없음"]
    changed = [*new[:3], {**new[3], "reason": "follows_doc"}]
    bad, _ = S.prior_check(prior, changed)
    assert len(bad) == 1 and "doc:z" in bad[0]


# ═════════════════ PB-44 — follows_doc·묶음 닫기 ═════════════════
def _study_core(dom, *, extra_docs=(), target=1):
    def prec(i, no, court="서울고등법원", date=20251001):
        d = U.Doc(f"prec:{i}", "precedent", "precedent", 0, str(i), str(i), None)
        d.date_raw, d.court, d.case_nos = date, court, (no,)
        return d

    docs = [prec(1, "2025노123"), prec(2, "2020노5", date=20200101), *extra_docs]
    p = prm(
        time_split_after="2025-07",
        item_sampling=SimpleNamespace(per_statute=1, police_statute_max=5, police_ministries=[]),
        qa_reserve={"s": SimpleNamespace(target_items=target)} if target else {},
    )
    return S.build([docs], ["precedent", "s"], p, [dom])


def test_pb44_qa_pointing_at_a_held_precedent_joins_its_group_with_the_docs_policy():
    dom = [
        rec(
            "1", key="A", court="서울고등법원", nos=("2025노123",)
        ),  # 사건 열쇠가 시점 분리 판례와 같음
        rec("2", key="B", doc="prec:1", kind="doc"),  # doc_ref 가 그 문서
        rec(
            "3", key="C", court="부산고등법원", nos=("2025노123",)
        ),  # 번호만 같고 법원이 다름 — 잇지 않음
        rec(
            "4", key="D", court="서울고등법원", nos=("2020노5",)
        ),  # 보존 안 된 판례를 가리킴 — 따라가지 않음
    ]
    res = _study_core(dom, target=0)  # 보존 규칙이 고르는 사건 없음 — follows_doc 만
    by = {u["unit_id"]: u for u in res.units}
    held = by["doc:prec:1"]
    assert held["reason"] == "time_split" and held["train_policy"] == "exclude_doc"
    for rid in ("1", "2"):
        u = by[f"record:qa:s:{rid}"]
        assert u["reason"] == S.REASON_FOLLOWS and u["group_id"] == held["group_id"]
        assert u["train_policy"] == "exclude_doc"  # 문서의 정책 — 같은 묶음은 같은 쪽
    assert "record:qa:s:3" not in by or by["record:qa:s:3"]["group_id"] != held["group_id"]
    assert "doc:prec:2" not in by  # 보존 안 된 판례는 단위가 아님
    assert res.counts[S.REASON_FOLLOWS] == 2


def test_pb44_reserved_case_pulls_a_linked_unheld_precedent_in_as_group_closure():
    dom = [
        rec("1", key="A", court="서울고등법원", nos=("2020노5",))
    ]  # 목표 1 에 닿는 사건 — 가리키는 판례(2020)가 묶음으로 따라옴
    res = _study_core(dom)
    by = {u["unit_id"]: u for u in res.units}
    assert by["record:qa:s:1"]["reason"] == S.REASON_CASE
    assert by["doc:prec:2"]["reason"] == "group_closure"
    assert by["doc:prec:2"]["group_id"] == by["record:qa:s:1"]["group_id"]
    assert by["doc:prec:2"]["train_policy"] == by["record:qa:s:1"]["train_policy"] == "exclude_item"


def test_pb44_dup_group_edge_skips_excluded_docs_and_counts_edges():
    """제외 표시가 있는 문서는 지문 해시(dup_group) 간선을 만들지 않음 + qa_doc_edges 가 간선 열쇠별로 셈(§17.11 ③-5)."""

    def run(excluded):
        def prec(i, no, date, dup, ex=False):
            d = U.Doc(f"prec:{i}", "precedent", "precedent", 0, str(i), str(i), dup)
            d.date_raw, d.court, d.case_nos, d.excluded = date, "서울고등법원", (no,), ex
            return d

        docs = [
            prec(1, "2025노123", 20251001, "sha256:h1", excluded),
            prec(2, "2020노5", 20200101, None),
        ]
        r = rec("1", key="A", court="", nos=())
        r.dup = "sha256:h1"  # 지문 본문 해시가 보존된 판례와 같은 QA 기록
        p = prm(
            time_split_after="2025-07",
            item_sampling=SimpleNamespace(
                per_statute=1, police_statute_max=5, police_ministries=[]
            ),
        )
        return S.build([docs], ["precedent", "s"], p, [[r]])

    on = run(False)
    by = {u["unit_id"]: u for u in on.units}
    assert by["record:qa:s:1"]["reason"] == S.REASON_FOLLOWS
    assert by["record:qa:s:1"]["group_id"] == by["doc:prec:1"]["group_id"]
    assert on.measures["pbench.qa_units"]["qa_doc_edges"] == {
        "doc_ref": 0,
        "case_key": 0,
        "dup_group": 1,
        "group_id": 0,
    }
    off = run(True)  # 문서가 제외 표시 — 간선 없음
    assert "record:qa:s:1" not in {u["unit_id"] for u in off.units}
    assert off.measures["pbench.qa_units"]["qa_doc_edges"]["dup_group"] == 0


def test_pb44_read_inputs_skips_excluded_parent_docs_for_dup_group(monkeypatch, tmp_path):
    """QA 기록의 지문(parent text) 문서에 제외 표시(triage.exclude_reason)가 있으면 그 문서의 dup_group 을 기록에 채우지 않음."""
    docs = [
        {
            "id": "d1",
            "metadata": {"triage": {"dup_group": "sha256:a", "exclude_reason": "junk_file"}},
        },
        {"id": "d2", "metadata": {"triage": {"dup_group": "sha256:a"}}},
    ]
    recs = [
        {
            "id": f"q{i}",
            "source": "s",
            "group_id": f"g{i}",
            "doc_ref": {"doc_id": f"d{i}", "resolved": True},
        }
        for i in (1, 2)
    ]
    monkeypatch.setattr(F, "find_artifact", lambda out, cid: tmp_path)
    monkeypatch.setattr(
        F, "iter_shards", lambda d: iter(recs if Path(d).name == "records" else docs)
    )
    inp = SimpleNamespace(
        dir=tmp_path, manifest={"parents": [{"role": "text", "content_id": "merkle:sha256:x"}]}
    )
    got = S.read_inputs([inp], tmp_path, {"sha256:a"})[0]
    assert {r.id: r.dup for r in got} == {"q1": None, "q2": "sha256:a"}


# ═════════════════ §17.12 — 문항 ↔ 문항 간선(같은 사건·같은 지문) ═════════════════
def _link_build(dom, *, target=1, keys=None, sources=("a", "b", "c")):
    p = prm(
        time_split_after="2025-07",
        item_sampling=SimpleNamespace(per_statute=1, police_statute_max=5, police_ministries=[]),
        qa_reserve={"a": SimpleNamespace(target_items=target)} if target else {},
        **({"regroup_keys": keys} if keys is not None else {}),
    )
    return S.build([[]], ["precedent", *sources], p, [dom])


def test_link_court_normalizes_abbreviations_parens_and_trailing_panel():
    import unicodedata

    lc = S.link_court
    assert lc("서울행법") == lc("서울행정법원") == "서울행정법원"
    assert lc("서울가법") == "서울가정법원" and lc("서울고법") == "서울고등법원"
    assert lc("수원지법") == "수원지방법원"
    # 원외재판부 표기 셋이 하나로
    assert lc("부산고등법원(창원)") == lc("부산고등법원창원") == lc("부산고등법원창원재판부")
    assert lc(" 서울 고등 법원 ") == "서울고등법원"
    assert lc(unicodedata.normalize("NFD", "서울고등법원")) == "서울고등법원"  # NFC 로
    assert lc("대구지방법원") != lc("울산지방법원")
    assert lc(None) == lc("") == lc("   ")  # 빈 값 = 열쇠 없음


def test_summarize_link_key_leaves_the_unit_key_untouched():
    base = {"id": "qa:s:1", "source": "s", "group_id": "g", "doc_ref": None, "triage": {}}

    def one(src):
        return S.summarize({**base, "metadata": {"src": src}}, 0)

    a = one({"courtNm": "서울행법", "caseNo": "2019구합 123, 2019구합456(병합)"})
    b = one({"courtName": "서울행정법원", "caseNum": "2019구합123"})
    assert a.case_court == b.case_court == "서울행정법원"
    assert a.case_nos == ("2019구합123", "2019구합456") and b.case_nos == ("2019구합123",)
    # 단위 열쇠(1차 몫 해시 순의 재료)는 판 2 정규화 그대로 — 약칭을 풀지 않음
    assert a.unit_key == "서울행법|" + U.norm_case("2019구합 123, 2019구합456(병합)")
    assert b.unit_key == "서울행정법원|2019구합123"
    # 법원 없이 번호만 / 번호 꼴 없음 / precedId 만 — 열쇠 없음
    assert one({"caseNo": "2019구합123"}).case_nos == ()
    assert one({"courtNm": "서울행법", "caseNo": "…호"}).case_nos == ()
    assert one({"courtNm": "서울행법", "precedId": "9"}).case_nos == ()
    assert one({"courtNm": "(빈)", "caseNo": "2019구합1"}).case_court == "빈"


def test_case_edge_pulls_the_other_source_in_as_group_closure_and_counts_edges():
    dom = [
        rec("1", "a", key="A", court="서울고등법원", nos=("2019나1234", "2019나5678")),
        rec(
            "2", "b", key="B", court="서울고등법원", nos=("2019나5678",), excl=True
        ),  # 제외 표시도 이음
        rec("3", "b", key="C", court="대구지방법원", nos=("2019나5678",)),  # 법원이 다름
        rec("4", "c", key="D", court="서울고등법원", nos=("2019나1234",)),
    ]
    res = _link_build(dom)
    by = {u["unit_id"]: u for u in res.units}
    assert by["record:qa:a:1"]["reason"] == S.REASON_CASE
    for rid in ("b:2", "c:4"):
        u = by[f"record:qa:{rid}"]
        assert u["reason"] == "group_closure" and u["group_id"] == by["record:qa:a:1"]["group_id"]
    assert "record:qa:b:3" not in by
    q = res.measures["pbench.qa_units"]
    assert q["cross_source_case_edges"] == 2  # 2019나1234: a·c, 2019나5678: a·b
    assert q["same_source_case_edges"] == 0 and q["passage_record_edges"] == 0
    assert q["cross_source_edges"] is None  # 판 3 의 값은 도메인 입력에서 재지 않음(0 아님)
    assert q["qa_doc_edges"] == {"doc_ref": 0, "case_key": 0, "dup_group": 0, "group_id": 0}


def test_case_edge_off_when_case_key_is_not_requested():
    dom = [
        rec("1", "a", key="A", court="서울고등법원", nos=("2019나1",)),
        rec("2", "b", key="B", court="서울고등법원", nos=("2019나1",)),
    ]
    off = _link_build(dom, keys=["doc_id", "context_hash"])
    assert {u["unit_id"] for u in off.units} == {"record:qa:a:1"}
    on = _link_build(dom)
    assert {u["unit_id"] for u in on.units} == {"record:qa:a:1", "record:qa:b:2"}


def test_primary_share_is_unchanged_by_the_new_edges():
    dom = [
        rec(f"{i}", "a", key=f"A{i}", court="서울고등법원", nos=(f"2019나{i}",)) for i in range(30)
    ]
    dom += [
        rec(f"{i}", "b", key=f"B{i}", court="서울고등법원", nos=(f"2019나{i}",)) for i in range(30)
    ]
    on = _link_build(dom, target=7)
    off = _link_build(dom, target=7, keys=["doc_id", "context_hash"])
    prim = lambda r: {u["unit_id"] for u in r.units if u["reason"] in S.PRIMARY_REASONS}  # noqa: E731
    assert prim(on) == prim(off) and len(prim(on)) == 7
    ba = on.measures["pbench.qa_units"]["by_source"]
    assert ba["a"]["counted_primary"] == 7 and ba["a"]["counted_reserved"] == 7
    # b 는 목표가 없음 — 1차 몫 0(잰 값), 끌려온 7 은 counted_reserved
    assert ba["b"]["counted_primary"] == 0 and ba["b"]["counted_reserved"] == 7
    assert ba["a"]["counted_primary"] <= ba["a"]["counted_reserved"]


def test_edge_measure_values_three_sources_same_source_units_and_same_passage():
    dom = [
        rec("1", "a", key="A1", court="서울고등법원", nos=("2019나1",)),
        rec("2", "b", key="B1", court="서울고등법원", nos=("2019나1",)),
        rec("3", "c", key="C1", court="서울고등법원", nos=("2019나1",)),
        # 같은 원천 안 다른 단위(번호 둘로 이어진 두 사건 단위)
        rec("4", "a", key="A2", court="서울고등법원", nos=("2019나2",)),
        rec("5", "a", key="A3", court="서울고등법원", nos=("2019나2",)),
    ]
    h1 = rec("6", "b", key="B6", kind="doc")
    h2 = rec("7", "c", key="C7", kind="doc")
    h3 = rec("8", "c", key="C8", kind="doc")
    for r in (h1, h2):
        r.dup = "sha256:same"
    h3.dup = "sha256:other"
    res = _link_build([*dom, h1, h2, h3])
    q = res.measures["pbench.qa_units"]
    assert q["cross_source_case_edges"] == 2 and q["same_source_case_edges"] == 1
    assert q["passage_record_edges"] == 1


def test_edge_measures_are_null_when_key_not_requested_and_zero_when_measured():
    """재지 않은 것은 null, 재어 보니 없으면 0 — 요청한 열쇠에 따라 칸이 갈린다."""
    dom = [
        rec("1", "a", key="A", court="서울고등법원", nos=("2019나1",)),
        rec("2", "b", key="B", court="서울고등법원", nos=("2019나2",)),  # 사건이 달라 간선 0
    ]
    keys = ("cross_source_case_edges", "same_source_case_edges", "passage_record_edges")
    q = lambda ks: _link_build(dom, keys=ks).measures["pbench.qa_units"]  # noqa: E731
    only_hash = q(["doc_id", "context_hash"])
    assert [only_hash[k] for k in keys] == [None, None, 0]  # case_key 미요청 → 앞 둘 null
    only_case = q(["doc_id", "case_key"])
    assert [only_case[k] for k in keys] == [0, 0, None]  # context_hash 미요청 → 셋째 null
    both = q(["doc_id", "case_key", "context_hash"])
    assert [both[k] for k in keys] == [0, 0, 0]  # 둘 다 요청 + 간선 없음 = 잰 0
    neither = q(["doc_id"])
    assert [neither[k] for k in keys] == [None, None, None]


def test_passage_edge_joins_records_without_any_text_doc_and_skips_missing_hash():
    r1, r2, r3 = (
        rec(str(i), s, key=f"K{i}", kind="doc") for i, s in ((1, "a"), (2, "b"), (3, "b"))
    )
    r1.dup = r2.dup = "sha256:h"  # r3 는 지문 해시 없음(제외 표시 문서·미해결 doc_ref)
    res = _link_build([r1, r2, r3])
    by = {u["unit_id"]: u for u in res.units}
    assert by["record:qa:b:2"]["group_id"] == by["record:qa:a:1"]["group_id"]
    assert by["record:qa:b:2"]["reason"] == "group_closure" and "record:qa:b:3" not in by
    off = _link_build([r1, r2, r3], keys=["doc_id", "case_key"])
    assert "record:qa:b:2" not in {u["unit_id"] for u in off.units}


def test_link_split_problems_reports_only_counts_and_source_pairs():
    r1 = rec("1", "a", key="A", court="서울고등법원", nos=("2019나1",))
    r2 = rec("2", "b", key="B", court="서울고등법원", nos=("2019나1",))
    r3, r4 = rec("3", "a", key="C", kind="doc"), rec("4", "c", key="D", kind="doc")
    r3.dup = r4.dup = "sha256:secret-hash"
    per = [[r1, r2, r3, r4]]
    both = {"record:qa:a:1", "record:qa:b:2", "record:qa:a:3", "record:qa:c:4"}
    assert S.link_split_problems(per, both, ALL_KEYS) == []
    got = S.link_split_problems(per, both - {"record:qa:b:2", "record:qa:c:4"}, ALL_KEYS)
    assert len(got) == 2 and "사건 열쇠 1" in got[0] and "지문 해시 1" in got[1]
    text = " ".join(got)
    assert "2019나1" not in text and "secret" not in text and "서울고등법원" not in text
    assert "a↔b" in text and "a↔c" in text
    assert S.link_split_problems(per, set(), ALL_KEYS) == []  # 모두 없음은 정상
    assert S.link_split_problems(per, {"record:qa:a:1"}, ["doc_id"]) == []  # 열쇠를 안 쓰면 안 봄


def test_read_inputs_fills_the_passage_hash_without_a_text_overlap_filter(monkeypatch, tmp_path):
    docs = [
        {"id": "d1", "metadata": {"triage": {"dup_group": "sha256:a", "exclude_reason": "x"}}},
        {"id": "d2", "metadata": {"triage": {"dup_group": "sha256:b"}}},
        {"id": "d3", "metadata": {}},
    ]
    recs = [
        {"id": f"q{i}", "source": "s", "doc_ref": {"doc_id": f"d{i}", "resolved": True}}
        for i in (1, 2, 3)
    ]
    monkeypatch.setattr(F, "find_artifact", lambda out, cid: tmp_path)
    monkeypatch.setattr(
        F, "iter_shards", lambda d: iter(recs if Path(d).name == "records" else docs)
    )
    inp = SimpleNamespace(
        dir=tmp_path, manifest={"parents": [{"role": "text", "content_id": "merkle:sha256:x"}]}
    )
    got = S.read_inputs([inp], tmp_path, set())[0]  # text 쪽 해시 집합이 비어도 채움
    assert {r.id: r.dup for r in got} == {"q1": None, "q2": "sha256:b", "q3": None}
    assert {r.dup for r in S.read_inputs([inp], tmp_path, None)[0]} == {None}  # context_hash 안 씀


# ═════════════════ 도구 전체(합성 상류 + 합성 qa) ═════════════════
@pytest.fixture
def world(fresh):
    w = World(fresh.parent)
    w.root, w.out = fresh.parent, fresh
    return w


STUDY_ARGS = {
    "regroup_keys": ALL_KEYS,
    "time_split_after": "2025-07",
    "item_sampling": {"per_statute": 1, "police_statute_max": 5, "police_ministries": ["경찰청"]},
    "source_doc_policy": "keep_in_cpt",
}


def _text(w):
    return [P.ref(w.out, "ingest", f"{s}-text") for s in ("law", "precedent", "admrul")]


def _run(w, tag, params, *, out_name="id-registry-study-v0", limit=None):
    if limit is not None:
        params = {**params, "limit": limit}
    w.n += 1
    return P.run(
        "pbench",
        "ids",
        params,
        w.out,
        w.root / f"run_{tag}{w.n}",
        outputs={"id_registry": out_name},
    )


def _latest(w, name):
    d = max(
        (w.out / "pbench" / name).glob("*/manifest.json"), key=lambda p: p.stat().st_mtime_ns
    ).parent
    return (
        d,
        json.loads((d / "registry.json").read_text(encoding="utf-8")),
        list(F.iter_shards(d / "units")),
    )


def _approved(w, params, out_name="id-registry-study-v0", decision="D2-0001"):
    """표본(--limit)을 먼저 돌려 그 산출물 id 앞 12자로 승인 값을 만든다(사람이 config.local.yaml 에 적는 일의 시험판)."""
    rc, _st, txt = _run(w, "smp", params, out_name=out_name, limit=3)
    assert rc == 0, txt[-800:]
    d, _reg, _u = _latest(w, out_name)
    return {**params, "full_run_approval": f"{decision}@{d.name}"}


ROWS = [lrow(f"학습용 질문 {i} 번?", ("가", "나")) for i in range(1, 9)]


def _domain(w):
    w.ingest("bench_kbl", {"a.json": ("json", ROWS)}, over={"rights": ALL_ALLOW})
    return w.qa("bench_kbl")


def test_pb40_study_run_contains_the_wiring_registry_and_reports_merges(world):
    rc, _st, txt = _run(world, "w", {**STUDY_ARGS, "text": _text(world)}, out_name="id-registry-v0")
    assert rc == 0, txt[-1500:]
    wd, wreg, wunits = _latest(world, "id-registry-v0")
    assert wreg["purpose"] == "wiring" and wreg["rules_version"] == 1
    params = {
        **STUDY_ARGS,
        "text": _text(world),
        "qa_domain": _domain(world),
        "qa_reserve": {"bench_kbl": {"target_items": 4}},
        "registry_prior": P.ref(world.out, "pbench", "id-registry-v0"),
    }
    params = _approved(world, params)
    rc, st, txt = _run(world, "s", params)
    assert rc == 0, txt[-1800:]
    d, reg, units = _latest(world, "id-registry-study-v0")
    assert (reg["purpose"], reg["rules_version"]) == ("study", 2)
    assert [i["role"] for i in reg["inputs"]] == ["text", "text", "text", "qa_domain"]
    new = {u["unit_id"]: u for u in units}
    for u in wunits:  # 옛 단위를 같은 id·사유·정책으로 품음
        n = new[u["unit_id"]]
        assert (n["reason"], n["train_policy"]) == (u["reason"], u["train_policy"]), u
    rec_units = [u for u in units if u["kind"] == "record"]
    assert 4 <= len(rec_units) <= 8 and {u["reason"] for u in rec_units} == {S.REASON_DOC}
    meas = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    assert meas["pbench.prior_groups_merged"] == 0
    assert meas["pbench.qa_units"]["by_source"]["bench_kbl"]["records"] == 8
    assert meas["pbench.qa_units"]["keys_not_applied"] == ["question_near_dup"]
    # 같은 입력 → 같은 바이트(결정성)
    first = {p.name: p.read_bytes() for p in (d / "units").glob("*")}
    shutil.rmtree(world.out / "pbench" / "id-registry-study-v0")
    params = _approved(world, {k: v for k, v in params.items() if k != "full_run_approval"})
    rc, _st, txt = _run(world, "s2", params)
    assert rc == 0, txt[-800:]
    d2, _, _ = _latest(world, "id-registry-study-v0")
    assert {p.name: p.read_bytes() for p in (d2 / "units").glob("*")} == first


def test_pb40_negative_dropping_a_prior_input_fails_contains_prior(world):
    rc, _st, txt = _run(world, "w", {**STUDY_ARGS, "text": _text(world)}, out_name="id-registry-v0")
    assert rc == 0, txt[-800:]
    law_adm = [
        _text(world)[0],
        _text(world)[2],
    ]  # 판례 입력을 뺌 — 옛 판의 시점 분리 판례 단위가 새 판에서 빠짐
    params = {
        **STUDY_ARGS,
        "text": law_adm,
        "qa_domain": _domain(world),
        "registry_prior": P.ref(world.out, "pbench", "id-registry-v0"),
    }
    params = _approved(world, params)
    rc, st, txt = _run(world, "n", params)
    assert rc != 0 and "pbench.contains_prior" in json.dumps(st, ensure_ascii=False), txt[-800:]
    mine = {
        m.parent.name
        for m in (world.out / "pbench" / "id-registry-study-v0").glob("*/manifest.json")
    }
    assert mine == {
        params["full_run_approval"].split("@")[1]
    }  # 실패한 전체 실행은 manifest 를 쓰지 않음(승인 근거 표본만 있음)


def test_pb48_no_record_text_in_outputs(world):
    params = {
        **STUDY_ARGS,
        "text": _text(world),
        "qa_domain": _domain(world),
        "qa_reserve": {"bench_kbl": {"target_items": 8}},
    }
    params = _approved(world, params)
    rc, _st, txt = _run(world, "t", params)
    assert rc == 0, txt[-800:]
    d, _reg, _u = _latest(world, "id-registry-study-v0")
    import zstandard

    blob = b""
    for f in d.rglob("*"):
        if f.is_file():
            raw = f.read_bytes()
            blob += (
                zstandard.ZstdDecompressor().stream_reader(raw).read()
                if f.suffix == ".zst"
                else raw
            )
    assert "학습용 질문".encode() not in blob  # 합성 문항의 글이 산출에 없음(id·해시·셈만)


def test_pb41_eval_only_source_as_qa_domain_is_refused(world):
    world.ingest("bench_kbl", {"a.json": ("json", ROWS)})  # 진짜 권리(평가 전용)
    rc, st, txt = _run(world, "e", {**STUDY_ARGS, "qa_domain": world.qa("bench_kbl")})
    assert rc != 0 and any(
        f.get("item") == "inputs.qa_domain_not_eval_only" and f.get("error") == "input_invalid"
        for f in (st or {}).get("failures", [])
    ), txt[-800:]


def test_qa_and_qa_domain_together_are_refused(world):
    qa = _domain(world)
    rc, st, _txt = _run(
        world, "m", {**STUDY_ARGS, "qa": qa, "qa_domain": qa, "final_heldout_sources": []}
    )
    assert rc != 0


def test_pb49_sample_keeps_a_duty_candidate(world):
    params = {
        **STUDY_ARGS,
        "text": _text(world),
        "qa_domain": _domain(world),
        "qa_reserve": {"bench_kbl": {"target_items": 2}},
        "duty_precedent_articles": ["가상교통안내법"],
        "duty_precedent_max": 3,
    }
    rc, st, txt = _run(world, "p", params, limit=2)
    assert rc == 0, txt[-1500:]
    d, reg, units = _latest(world, "id-registry-study-v0")
    assert any(u["reason"] == S.REASON_DUTY for u in units), reg["counts"]
    assert st["failures"] == [] if "failures" in (st or {}) else True


def _stable_measures(d):
    """measures.json 에서 실행마다 달라지는 칸(벽시계·메모리)만 뺀 것 — 옛 run 불변 대조용."""
    m = json.loads((d / "measures.json").read_text(encoding="utf-8"))
    for k in ("pbench.wall_seconds", "pbench.peak_rss_mb", "pbench.extrapolated_full"):
        m.pop(k, None)
    # 판 4 앞 회차(§17.4)가 더한 null 칸 — HEAD 에는 없음(이번 §17.12 와 무관). 값이 있으면 그대로 비교
    if m.get("pbench.prior_groups_merged", 0) is None:
        m.pop("pbench.prior_groups_merged")
    for k in V6_NEW_MEASURES:  # 판 6 이 더한 null 칸 — 옛 명령의 옛 값은 그대로
        if m.get(k, 0) is None:
            m.pop(k)
    return m


def test_pb47_text_only_run_is_byte_identical_to_the_previous_version(tmp_path, fresh):
    """판 4 가 text 만 입력인 run(배선 판)의 단위·registry.json 을 건드리지 않음 — 직전 판(HEAD) 소스와 바이트 같음, params 해시도 같음(판 4 키는 기본이면 안 적음)."""
    base = tmp_path / "base"
    base.mkdir()
    p = subprocess.run(
        f"git -C {REPO} archive HEAD tools/pbench/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (base / "tools/pbench/src/pmodel_pbench").is_dir():
        pytest.skip("기준 커밋의 pbench 소스를 꺼내지 못함")
    outs = {}
    for tag, pp in (("old", str(base / "tools/pbench/src")), ("new", None)):
        out = tmp_path / f"o_{tag}" / "output"
        shutil.copytree(fresh, out)
        params = P.ids_params(out)
        pf = tmp_path / f"{tag}.json"
        pf.write_text(
            json.dumps({"bundle_version": 1, "params": params, "outputs": {}}), encoding="utf-8"
        )
        import os

        env = dict(os.environ)
        if pp:
            env["PYTHONPATH"] = pp
        r = subprocess.run(
            [
                sys.executable,
                "-m",
                "pmodel_pbench",
                "ids",
                "--params",
                str(pf),
                "--out",
                str(out),
                "--run-dir",
                str(tmp_path / f"r_{tag}"),
            ],
            capture_output=True,
            text=True,
            cwd=tmp_path,
            env=env,
        )
        assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
        d, _reg, _u = _latest(SimpleNamespace(out=out), "id-registry-v0")
        outs[tag] = (
            {p_.name: p_.read_bytes() for p_ in (d / "units").glob("*")},
            (d / "registry.json").read_bytes(),
            json.loads((d / "manifest.json").read_text(encoding="utf-8"))["params_hash"],
            _stable_measures(d),
        )
    assert outs["old"][0] == outs["new"][0] and outs["old"][1] == outs["new"][1]
    assert outs["old"][2] == outs["new"][2]  # params 해시 불변
    assert (
        outs["old"][3] == outs["new"][3] and outs["new"][3]["pbench.qa_units"] is None
    )  # measure 꼴·값 불변


# ═════════════════ PB-50(도구 전체) — 셈 조건 오타·measure 칸 / PB-52 / PB-53 ═════════════════
def _first_value(w, ref):
    """합성 qa 산출물의 첫 기록에서 셈 조건에 쓸 (키, 값) 하나 — 문자열인 src 칸."""
    d = w.out / ref["path"].removeprefix("<output>/")
    r = next(F.iter_shards(d / "records"))
    src = (r.get("metadata") or {}).get("src") or {}
    meta = r.get("metadata") or {}
    if isinstance(meta.get("subset"), str) and meta["subset"]:
        return "subset", meta["subset"]
    k = next((k for k, v in src.items() if isinstance(v, str) and v), None)
    assert k is not None, json.dumps(meta, ensure_ascii=False)[:400]
    return f"src.{k}", src[k]


def test_pb50_count_condition_typo_is_input_invalid_before_writing(world):
    dom = _domain(world)
    key, val = _first_value(world, dom[0])
    base = {**STUDY_ARGS, "text": _text(world), "qa_domain": dom}
    bad = {
        **base,
        "qa_reserve": {"bench_kbl": {"target_items": 2, "count_where": {key: [val + "X"]}}},
    }
    for lim in (3, None):  # 표본·전체 모두 — 값이 맞는 기록이 표본 밖에 있을 수 있어 입력 전체를 봄
        rc, st, txt = _run(world, "typo", bad, limit=lim)
        assert rc != 0, txt[-500:]
        rows = (st or {}).get("failures", [])
        assert any(
            f.get("error") == "input_invalid" and "count_where" in f.get("message", "")
            for f in rows
        ), rows
    assert not list((world.out / "pbench" / "id-registry-study-v0").glob("*/manifest.json"))
    ok = {**base, "qa_reserve": {"bench_kbl": {"target_items": 2, "count_where": {key: [val]}}}}
    rc, _st, txt = _run(world, "okc", ok, limit=3)
    assert rc == 0, txt[-800:]
    d, _reg, _u = _latest(world, "id-registry-study-v0")
    by = json.loads((d / "measures.json").read_text(encoding="utf-8"))["pbench.qa_units"]
    row = by["by_source"]["bench_kbl"]
    assert 1 <= row["counted_records"] <= row["records"] - row["excluded"]
    assert row["counted_reserved"] <= row["counted_records"]
    assert set(by["qa_doc_edges"]) == {"doc_ref", "case_key", "dup_group", "group_id"}


def test_pb52_study_only_params_without_qa_domain_are_param_invalid(world):
    for extra in (
        {"qa_reserve": {"bench_kbl": {"target_items": 1}}},
        {"duty_precedent_articles": ["가상교통안내법"], "duty_precedent_max": 3},
        {"eval_use_sources": ["bench_kbl"]},
    ):
        rc, st, txt = _run(world, "np", {**STUDY_ARGS, "text": _text(world), **extra}, limit=3)
        assert rc != 0, txt[-500:]
        rows = (st or {}).get("failures", [])
        assert any(
            f.get("error") == "param_invalid" and "qa_domain" in f.get("message", "") for f in rows
        ), (extra, rows)
    rc, _st, txt = _run(world, "ok", {**STUDY_ARGS, "text": _text(world)}, limit=3)
    assert rc == 0, txt[-500:]  # 설정이 없으면 text 만인 실행은 그대로


def test_pb53_full_run_needs_a_matching_approved_sample(world):
    params = {
        **STUDY_ARGS,
        "text": _text(world),
        "qa_domain": _domain(world),
        "qa_reserve": {"bench_kbl": {"target_items": 4}},
    }

    def refused(p, needle):
        rc, st, txt = _run(world, "nr", p)
        rows = (st or {}).get("failures", [])
        assert rc == 2 and rows and rows[0]["error"] == "full_run_not_approved", txt[-600:]
        assert needle in " ".join(f["message"] for f in rows), rows

    refused(params, "비었음")  # null
    refused({**params, "full_run_approval": "D2-0001@" + "0" * 12}, "없음")  # 표본 산출물 없음
    ok = _approved(world, params)
    assert ok["full_run_approval"].startswith("D2-0001@")
    refused({**ok, "seed": 7}, "파라미터 seed")  # 표본과 파라미터가 다름
    refused({**ok, "qa_reserve": {"bench_kbl": {"target_items": 5}}}, "파라미터 qa_reserve")
    rc, _st, txt = _run(world, "go", ok)
    assert rc == 0, txt[-800:]
    d, _reg, _u = _latest(world, "id-registry-study-v0")
    assert d.name != ok["full_run_approval"].split("@")[1]  # 전체 실행은 표본과 다른 산출물
    # 승인 값은 산출물 정체 밖 — 같은 입력·설정이면 승인 값이 달라도 같은 산출물(캐시 적중)
    other = {**ok, "full_run_approval": "D2-0002@" + ok["full_run_approval"].split("@")[1]}
    rc, st, txt = _run(world, "go2", other)
    assert rc == 0 and st["cached"] == {"id_registry": True}, txt[-500:]
    body = (d / "resolved_config.yaml").read_text(encoding="utf-8")
    assert "full_run_approval" not in body.split("params_hash_excludes")[0]


def test_pb47_eval_run_is_byte_identical_to_the_previous_version(tmp_path, world):
    """평가 판(text + qa 평가 전용 원천) run 의 단위·registry.json·params 해시도 직전 판(HEAD) 소스와 같음 — 이번 고침(역할 이름·셈 조건·승인·사건 열쇠 칸)이 옛 run 을 건드리지 않음."""
    base = tmp_path / "base"
    base.mkdir()
    p = subprocess.run(
        f"git -C {REPO} archive HEAD tools/pbench/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (base / "tools/pbench/src/pmodel_pbench").is_dir():
        pytest.skip("기준 커밋의 pbench 소스를 꺼내지 못함")
    world.ingest("bench_kbl", {"a.json": ("json", ROWS)})  # 진짜 권리 = 평가 전용
    qa = world.qa("bench_kbl")
    outs = {}
    import os

    for tag, pp in (("old", str(base / "tools/pbench/src")), ("new", None)):
        out = tmp_path / f"o_{tag}" / "output"
        shutil.copytree(world.out, out)
        params = {
            **STUDY_ARGS,
            "text": [P.ref(out, "ingest", f"{s}-text") for s in ("law", "precedent", "admrul")],
            "qa": [P.ref(out, "ingest", "bench-kbl-qa")],
            "final_heldout_sources": [],
        }
        pf = tmp_path / f"{tag}.json"
        pf.write_text(
            json.dumps(
                {
                    "bundle_version": 1,
                    "params": params,
                    "outputs": {"id_registry": "id-registry-eval-v0"},
                }
            ),
            encoding="utf-8",
        )
        env = dict(os.environ)
        if pp:
            env["PYTHONPATH"] = pp
        r = subprocess.run(
            [
                sys.executable,
                "-m",
                "pmodel_pbench",
                "ids",
                "--params",
                str(pf),
                "--out",
                str(out),
                "--run-dir",
                str(tmp_path / f"r_{tag}"),
            ],
            capture_output=True,
            text=True,
            cwd=tmp_path,
            env=env,
        )
        assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
        d, _reg, _u = _latest(SimpleNamespace(out=out), "id-registry-eval-v0")
        outs[tag] = (
            {p_.name: p_.read_bytes() for p_ in (d / "units").glob("*")},
            (d / "registry.json").read_bytes(),
            json.loads((d / "manifest.json").read_text(encoding="utf-8"))["params_hash"],
            _stable_measures(d),
        )
    assert outs["old"][0] and outs["old"][0] == outs["new"][0]
    assert outs["old"][1] == outs["new"][1] and outs["old"][2] == outs["new"][2]
    assert (
        outs["old"][3] == outs["new"][3]
    )  # measure 꼴·값 불변(eval 의 cross_source_edges·keys_not_applied 포함)
    qu = outs["new"][3]["pbench.qa_units"]
    assert qu["cross_source_edges"] is not None and "cross_source_case_edges" not in qu
    assert qa  # 평가 전용 입력이 실제로 들어갔음
