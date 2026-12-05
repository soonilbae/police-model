# SPDX-License-Identifier: Apache-2.0
"""respgen §24 독립 시험. 입력은 합성 기록만 사용한다."""

import json
import shutil
import tomllib
import unicodedata
from pathlib import Path

import pytest
import self_fx as fx
from pmodel_respgen import _frame as frame
from pmodel_respgen import selfchecks, selfrules

REASON = "cites_hidden_context"
REASONS = (
    "multi_turn prompt_too_long think_leak too_long empty no_answer_line "
    "answer_mismatch facts_lost cites_hidden_context lang seq_over"
).split()


def test_compat_scope():
    spec = tomllib.loads((Path(__file__).parents[1] / "tool.toml").read_text())
    assert spec["compat"]["compatible_from"] == 2
    assert set(spec["compat"]["commands"]) == {"rewrite", "selfgen", "selfrw", "qgen", "qverify", "qanswer",
                                               "inspect-sheet", "inspect-import", "qg-tally"}  # 판 4 보강 R-srj §26.2 · R-qg-insp 증거 ⑩(§40.2 ⑩) · R-qg-crit ⑪(§35.29 ②)


def check_fragments():
    visible = unicodedata.normalize("NFD", "아래 자료")
    assert not selfrules.hidden_cites("아래자료를 보세요.", visible, passage=True)
    groups = selfrules.hidden_cites("아래자료와 참고 풀이, 주어진 글을 보세요.", visible, passage=True)
    assert set(groups) == {"label", "passage"}
    assert not selfrules.hidden_cites("주어진 글을 보세요.", "", passage=False)


def test_fragments():
    check_fragments()


def test_disabled_rule(monkeypatch):
    monkeypatch.setattr(selfrules, "hidden_cites", lambda *args, **kwargs: ())
    with pytest.raises(AssertionError, match="label"):
        check_fragments()


@pytest.mark.parametrize("policy", ["keep_original", "drop"])
def test_disposition_and_postcheck(tmp_path, policy):
    identifiers = {
        "article_number:law:FX1:제2조": "passage_cite",
        "mrc_boolean:qa:fx:1": "passage_cite",
    }
    rows = [r for r in fx.mixed_records() if r["id"] in identifiers]
    out = tmp_path / "out"
    params = fx.srw_world(out, records=rows)
    params["on_fail"] = policy
    code, status, log = fx.run("selfrw", params, out, tmp_path / "run",
                               env=fx.faults_env(extra=identifiers))
    assert code == 0, log
    result = {r["id"]: r for r in frame.iter_shards(out / status["selfrw"] / "records")}
    lookup, turn = identifiers
    assert result[turn]["meta"]["selfrw"]["applied"] is True
    if policy == "keep_original":
        assert result[lookup]["meta"]["selfrw"] == {"applied": False, "reason": REASON}
        assert result[lookup]["messages"] == next(r["messages"] for r in rows if r["id"] == lookup)
    else:
        assert lookup not in result

    report = out / status["srw_report"]
    assert selfchecks.srw_report_postcheck(report, out) == []
    damaged = tmp_path / "_tmp-report"
    shutil.copytree(report, damaged)
    path = damaged / "report.json"
    doc = json.loads(path.read_text())
    measures = json.loads((report / "measures.json").read_text())
    assert measures["respgen.selfrw.hidden_cite"] == {
        "checked": 2, "hits": 1, "by_group": {"label": 0, "passage": 1},
        "by_kind": {"answer_line": 1, "free": 0},
        "by_evidence": {"lookup": 1, "turn": 0, "span": 0, "none": 0},
    }
    assert measures["respgen.selfrw.answer_check"] == {"verifier": 2, "fallback": 0, "normalized": 0}
    assert doc["facts"] == measures["respgen.selfrw.facts"] == {
        "checked": 0, "no_keys": 0, "kept_share": {"p10": None, "p50": None},
    }
    for field in ("kept_original", "dropped"):
        counts = doc["counts"][field]
        assert set(counts) == set(REASONS)
        expected = int((policy, field) in {("keep_original", "kept_original"), ("drop", "dropped")})
        assert counts[REASON] == expected
    del doc["counts"]["dropped"][REASON]
    path.write_text(json.dumps(doc))
    failures = {issue.item for issue in selfchecks.srw_report_postcheck(damaged, out)}
    assert failures & {"report.shape", "selfrw.ledger_balanced"}, failures

    doc["counts"]["dropped"][REASON] = 10
    path.write_text(json.dumps(doc))
    failures = {issue.item for issue in selfchecks.srw_report_postcheck(damaged, out)}
    assert "report.ledger_matches_records" in failures, failures


@pytest.mark.parametrize("kind", ["span", "lookup", "none", "turn", "free"])
def test_prompt_golden(kind):
    if kind == "free":
        prompt = selfrules.prompt_free("합성 질문", "합성 답")
        expected = (
            "[참고 답]은 질문한 사람에게 보이지 않습니다. 참고 답이나 제공된 자료를 "
            "언급하거나 인용 출처처럼 쓰지 말고, 필요한 내용은 자기 지식처럼 서술하세요."
        )
    else:
        prompt = selfrules.prompt_answer("합성 문제", selfrules.answer_ref("합성 풀이\n답: 가"), "합성 근거", kind)
        if kind == "turn":
            expected = (
                "[참고 풀이]는 문제를 푸는 사람에게 보이지 않으니 참고 풀이를 "
                "언급하거나 인용 출처처럼 쓰지 마세요."
            )
        else:
            expected = (
                "[근거]와 [참고 풀이]는 문제를 푸는 사람에게 보이지 않습니다. 제공된 근거 자료·지문을 "
                "언급하거나 인용 출처처럼 쓰지 말고, 답을 설명하는 데 필요한 조문 내용은 자기 지식처럼 서술하세요."
            )
    assert expected.encode() in prompt.encode()
