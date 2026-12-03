# SPDX-License-Identifier: Apache-2.0
"""respgen §24·§25.8 독립 계약 시험. 모든 입력은 합성한다."""

import json
import unicodedata

import pytest

import self_fx as S
from pmodel_respgen import _frame as F
from pmodel_respgen import selfchecks, selfrules


def _check_citations(detector):
    user = unicodedata.normalize("NFD", "아래\t자료를 읽으세요.")
    for phrase in ("위자료를", "위자료.", "위자료 지급", "행위의 근거", "범위의 자료",
                   "행위의 조문", "아래 자료", "지문에 따르면"):
        assert not detector(phrase, user, passage=True), phrase
    for phrase in ("위 자료", "위의자료", "(위의 자료", "아래 자료와 참고 풀이"):
        assert detector(phrase, user, passage=False), phrase
    assert detector("(앞의 조문", user, passage=True)
    assert not detector("(앞의 조문", user, passage=False)


def test_citation_boundaries():
    _check_citations(selfrules.hidden_cites)


def test_disabled_detector(monkeypatch):
    monkeypatch.setattr(selfrules, "hidden_cites", lambda *args, **kwargs: ())
    with pytest.raises(AssertionError, match="위 자료"):
        _check_citations(selfrules.hidden_cites)


def test_keep_bytes_and_report_shape(tmp_path):
    inputs = {rec["id"]: rec for rec in S.mixed_records()}
    row = inputs["article_number:law:FX1:제2조"]
    visible = inputs["mrc_boolean:qa:fx:1"]
    out = tmp_path / "out"
    params = S.srw_world(out, records=[row, visible])
    code, status, log = S.run("selfrw", params, out, tmp_path / "run",
                              env=S.faults_env(extra={row["id"]: "hidden_cite"}))
    assert code == 0, log
    directory = out / status["selfrw"]
    rows = {rec["id"]: rec for rec in F.iter_shards(directory / "records")}
    result = rows[row["id"]]
    accepted = rows[visible["id"]]
    meta = accepted["meta"]["selfrw"]
    assert (meta["applied"], meta["rule_ref"], meta["prompt_ref"]) == (
        True, "srw-3", "srw-prompt-2"
    )
    assert result["meta"]["selfrw"]["reason"] == "cites_hidden_context"
    assert result["meta"]["selfrw"]["applied"] is False
    assert result["messages"] == row["messages"]
    report = out / status["srw_report"]
    assert selfchecks.srw_report_postcheck(report, out) == []
    path = report / "report.json"
    data = json.loads(path.read_bytes())
    assert data["counts"]["kept_original"]["cites_hidden_context"] == 1
    assert data["counts"]["dropped"].pop("cites_hidden_context") == 0
    path.write_text(json.dumps(data), encoding="utf-8")
    assert "report.shape" in {issue.item for issue in selfchecks.srw_report_postcheck(report, out)}
    assert selfchecks.srw_records_postcheck(directory, out) == []
    accepted["messages"][-1]["content"] += "!"
    F.write_jsonl_zst(directory / "records" / "shard_000000.jsonl.zst", list(rows.values()))
    assert "selfrw.answer_line_kept" in {
        issue.item for issue in selfchecks.srw_records_postcheck(directory, out)
    }


def test_prompt_wording():
    ref = selfrules.answer_ref("가상의 답입니다.\n답: B")
    hidden = (
        "[근거]와 [참고 풀이]는 문제를 푸는 사람에게 보이지 않습니다. "
        "제공된 근거 자료·지문을 언급하거나 인용 출처처럼 쓰지 말고, "
        "답을 설명하는 데 필요한 조문 내용은 자기 지식처럼 서술하세요."
    )
    visible = "[참고 풀이]는 문제를 푸는 사람에게 보이지 않으니 참고 풀이를 언급하거나 인용 출처처럼 쓰지 마세요."
    for kind in ("span", "lookup", "none", "turn"):
        prompt = selfrules.prompt_answer("합성 문제", ref, "합성 근거", kind)
        head, _ = prompt.split("\n\n[문제]\n", 1)
        assert head.endswith(visible if kind == "turn" else hidden)
    prompt = selfrules.prompt_free("합성 질문", "합성 답")
    head, _ = prompt.split("\n\n[질문]\n", 1)
    assert head.endswith(
        "[참고 답]은 질문한 사람에게 보이지 않습니다. 참고 답이나 제공된 자료를 "
        "언급하거나 인용 출처처럼 쓰지 말고, 필요한 내용은 자기 지식처럼 서술하세요."
    )
