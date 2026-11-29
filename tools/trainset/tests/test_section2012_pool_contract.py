"""§20.12 생성판 풀 전용 거름과 규칙판 참 문장의 경계."""

from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from pmodel_trainset import exampoolcmd, examrules, poolcur


def filtered(family, texts):
    inputs = poolcur.E.ExamIn([], [], {}, {}, frozenset())
    rows = [SimpleNamespace(text=t, origin=SimpleNamespace(doc_id="모형")) for t in texts]
    return poolcur.apply(family, rows, inputs, {}, "2026-01-01")


@pytest.mark.parametrize("name", [
    "지방경찰청", "학교폭력대책자치위원회", "자치위원회", "안전행정부",
    "행정자치부", "국민안전처", "지방경찰정",
])
def test_text_pool(name):
    keep = "모임은 이 절차에 따라 이름을 기록한다."
    result = filtered("text", [f"{name} 자료를 정리한다.", "여기서는 이름을 기록한다.", keep])
    assert [row.text for row in result.keep] == [keep]
    measure = result.measure()
    assert measure["rule"] == "ex-pool-2"
    assert measure["dropped"] == dict(not_in_force_article=None, prec_stale_article=None,
                                      stale_org=1, not_self_contained_v2=1, prec_fact_sentence=None)


def test_case_past():
    rows = ["회의는 연기되었다.", "회의는 매년 열린다."]
    result = filtered("case", rows)
    assert [row.text for row in result.keep] == rows[1:]
    assert result.measure()["dropped"]["prec_fact_sentence"] == 1
    assert result.measure()["dropped"]["not_self_contained_v2"] == 0
    assert [row.text for row in filtered("text", rows).keep] == rows


def test_amendment_boundaries():
    ref = "구 모형법(2020. 3. 4. 법률 제123호로 개정되기 전의 것) 제8조"
    table = dict(poolcur.amend_keys(ref))
    assert table == {("모형법", "제8조"): 20200304}
    for article, date, stale, undated in [
        ("제8조", "20200303", True, False), ("제8조", "20200304", False, False),
        ("제9조", "20200303", False, False), ("제8조", "", False, True),
    ]:
        hits, missing = poolcur.stale_hits({"참조조문": f"모형법 {article}", "선고일자": date}, table)
        assert (bool(hits), missing) == (stale, undated)


def test_rule_based_sentence_bytes():
    ending = "모임이 기록한 물품의 수량을 확인하고 누락된 물품의 이름을 목록에 추가한다."
    starts = ["본장에서는", "자료실에서는", "여기서는", "이 절차에서는", "지방경찰정에서는"]
    rows = [f"{start} {ending}" for start in starts]
    accepted = [row for row in rows if examrules.true_reason(row, "text") is None]
    expected = [rows[0], rows[1], rows[4]]  # 변경 전 ex-true-5가 채택한 순서
    assert "\n".join(accepted).encode() == "\n".join(expected).encode()
    assert [row.text for row in filtered("text", rows).keep] == [rows[1], rows[3]]


def test_rederive_missing_pool_row(tmp_path, monkeypatch):
    (tmp_path / "measures.json").write_text("{}", encoding="utf-8")
    rebuilt = exampoolcmd.EP.PoolBuilt()
    build = Mock(return_value=rebuilt)
    monkeypatch.setattr(exampoolcmd, "build_of", build)
    for records, expected in [([], False), ([{"id": "누락된문장"}], True)]:
        rebuilt.records = records
        findings = exampoolcmd.post_pool(tmp_path, tmp_path, MagicMock(), None)
        build.assert_called_once()
        build.reset_mock()
        assert any(f.item == "trainset.exam_pool_rederive" and f.error == "postcheck_failed"
                   for f in findings) is expected


def test_article_cutoff(monkeypatch):
    base = "20260101"
    blocks = [examrules.AddendaBlock("20251201", "20260102", ())]
    states = {
        "제1조": examrules.article_in_force("제1조", "[본조신설 2025.12.1]", blocks, base),
        "제2조": examrules.article_in_force("제2조", None, blocks, base),
    }
    monkeypatch.setattr(poolcur, "law_status", lambda *args: ({"모형": states}, {}))
    rows = [SimpleNamespace(text="모임은 물품을 기록한다.",
                            origin=SimpleNamespace(doc_id="모형", unit_key=article)) for article in states]
    inputs = poolcur.E.ExamIn([], [], {}, {}, frozenset())
    result = poolcur.apply("norm", rows, inputs, {}, "2026-01-01")
    assert result.keep == rows[1:]
    assert result.measure()["dropped"]["not_in_force_article"] == 1


def test_disabled_demonstrative_rule(monkeypatch):
    rows = ["여기서는 이름을 기록한다."]
    assert filtered("text", rows).keep == []
    monkeypatch.setattr(poolcur, "demonstrative", lambda text: None)
    assert [row.text for row in filtered("text", rows).keep] == rows
