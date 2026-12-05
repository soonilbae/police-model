# SPDX-License-Identifier: Apache-2.0
"""§24·§25.8 숨은 근거 인용의 독립 계약 시험."""

import json
import tomllib
import unicodedata
from pathlib import Path

import pytest
import self_fx
from pmodel_respgen import (
    CONTRACT_VERSION,
    SELFRW_CONTRACT_VERSION,
    _frame,
    consts,
    selfchecks,
    selfrules,
)


@pytest.mark.parametrize(
    ("candidate", "user", "passage", "expected"),
    [
        ("범위의 자료와 행위의 조문", "", True, set()),
        ("지문에 따르면", "", True, set()),
        ("(앞의 조문)", "", False, set()),
        ("(앞의 조문)", "", True, {"passage"}),
        ("아래 자료와 제시된 글", "아래\n자료", True, {"passage"}),
        ("위의 근거와 제시된 글", "", True, {"label", "passage"}),
        ("참고 답과 아래 자료", "아래 자료", False, {"label"}),
    ],
)
def test_visible_fragment(candidate, user, passage, expected):
    decomposed = unicodedata.normalize("NFD", candidate)
    assert set(selfrules.hidden_cites(decomposed, user, passage=passage)) == expected


def test_disabled_filter_changes_acceptance(monkeypatch):
    record = {
        "messages": [
            {"role": "user", "content": "무엇이 열렸나요?"},
            {"role": "assistant", "content": "도서관이 열렸습니다."},
        ],
        "meta": {},
    }

    def evaluate():
        return selfrules.accept(
            record,
            "free",
            "참고 답에 따르면 도서관이 열렸습니다.",
            None,
            truncated=False,
            facts_keep_min=1.0,
        )

    assert evaluate().reason == "cites_hidden_context"
    monkeypatch.setattr(selfrules, "hidden_cites", lambda *args, **kwargs: ())
    assert evaluate().ok


@pytest.mark.parametrize("kind", ["turn", "lookup", "none", "span", "free"])
def test_prompt_visibility(kind):
    hidden = (
        "[근거]와 [참고 풀이]는 문제를 푸는 사람에게 보이지 않습니다. "
        "제공된 근거 자료·지문을 언급하거나 인용 출처처럼 쓰지 말고, "
        "답을 설명하는 데 필요한 조문 내용은 자기 지식처럼 서술하세요."
    )
    visible = "[참고 풀이]는 문제를 푸는 사람에게 보이지 않으니 참고 풀이를 언급하거나 인용 출처처럼 쓰지 마세요."
    free = (
        "[참고 답]은 질문한 사람에게 보이지 않습니다. 참고 답이나 제공된 자료를 "
        "언급하거나 인용 출처처럼 쓰지 말고, 필요한 내용은 자기 지식처럼 서술하세요."
    )
    if kind == "free":
        prompt = selfrules.prompt_free("질문", "원문")
    else:
        prompt = selfrules.prompt_answer("질문", selfrules.answer_ref("원문\n답: 가"), "근거", kind)
    expected = {"turn": visible, "free": free}.get(kind, hidden)
    assert [sentence for sentence in (hidden, visible, free) if sentence in prompt] == [expected]


def test_kept_bytes_and_recount(tmp_path):
    source = next(row for row in self_fx.mixed_records() if row["id"] == "exam_fx:qa:1")
    out = tmp_path / "out"
    params = self_fx.srw_world(out, records=[source])
    env = self_fx.faults_env(extra={source["id"]: "hidden_cite"})
    code, status, _ = self_fx.run("selfrw", params, out, tmp_path / "run", env=env)
    assert code == 0, status
    (row,) = _frame.iter_shards(out / status["selfrw"] / "records")
    assert row["messages"][1]["content"].encode() == "풀이: 셋째가 옳다.\n답: (3)".encode()
    meta = row["meta"]["selfrw"]
    assert (meta["applied"], meta["reason"]) == (False, "cites_hidden_context")
    directory = out / status["srw_report"]
    path = directory / "report.json"
    report = json.loads(path.read_bytes())
    assert selfchecks.srw_report_postcheck(directory, out) == []
    measures = json.loads((directory / "measures.json").read_bytes())
    assert measures["respgen.selfrw.hidden_cite"] == {
        "checked": 1,
        "hits": 1,
        "by_group": {"label": 1, "passage": 0},
        "by_kind": {"answer_line": 1, "free": 0},
        "by_evidence": {"span": 0, "turn": 0, "lookup": 0, "none": 1},
    }
    assert (
        report["facts"]
        == measures["respgen.selfrw.facts"]
        == {
            "checked": 0,
            "no_keys": 0,
            "kept_share": {"p10": None, "p50": None},
        }
    )
    assert measures["respgen.selfrw.answer_check"] == {
        "normalized": 1,
        "fallback": 0,
        "verifier": 0,
    }
    counts = report["counts"]["kept_original"]
    assert counts["cites_hidden_context"] == 1 and counts["facts_lost"] == 0
    counts.update(cites_hidden_context=0, facts_lost=1)
    path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    failures = {(f.item, f.error) for f in selfchecks.srw_report_postcheck(directory, out)}
    assert ("report.ledger_matches_records", "postcheck_failed") in failures


def test_versions_and_closed_reasons():
    root = Path(__file__).resolve().parents[3]
    spec = tomllib.loads((root / "tools/respgen/tool.toml").read_text())
    assert spec["tool"]["contract_version"] == CONTRACT_VERSION == 5
    assert SELFRW_CONTRACT_VERSION == 4
    assert spec["compat"]["compatible_from"] == 2
    # 판 4 보강 R-srj §26.2 — [compat] 에 selfrw 를 더함
    assert set(spec["compat"]["commands"]) == {"rewrite", "selfgen", "selfrw", "qgen", "qverify", "qanswer",
                                               "inspect-sheet", "inspect-import", "qg-tally"}  # R-qg-insp 증거 ⑩(§40.2 ⑩) · R-qg-crit 증거 ⑪(§35.29 ②)
    assert (consts.SRW_RULE_ID, consts.SRW_PROMPT_ID) == ("srw-3", "srw-prompt-2")
    types = tomllib.loads(
        (root / "packages/pmodel-core/src/pmodel_core/spec/types.toml").read_text()
    )
    reasons = types["types"]["selfrw_report"]["enums"]["selfrw_drop_reason"]
    # 판 4 보강 R-srj §26.5 — 닫힌 목록 열둘(모드별 칸은 consts.srw_reasons)
    assert list(consts.SRW_DROP_REASONS_ALL) == reasons
    assert len(set(reasons)) == len(reasons) == 12
    assert reasons[reasons.index("facts_lost") + 1] == "cites_hidden_context"
    qgen = types["types"]["qgen_candidates"]["enums"]["qg_drop_reason"]
    plans = {
        "plan_malformed",
        "plan_kind_unknown",
        "plan_cand_invalid",
        "plan_scope_not_in_chunk",
        "plan_modality_not_in_chunk",
        "plan_duplicate_span",
        "plan_truncated",
    }
    reserved = {
        "prompt_too_long",
        "blocklist",
        "unscannable",
        "dedup",
        "blind_mismatch",
        "uniqueness_failed",
        "scope_narrow",
        "modality_changed",
        "not_general",
        "claim_contradicted",
        "claim_unsupported",
        "answer_failed",
    }
    assert len(qgen) == len(set(qgen))
    # R-qg-crit(§35.29 ⑤ 〔CR1〕) — 닫힌 목록 = 판 1 목록 뒤에 판 2 더함(계획 지정 구절 다섯 · 출처 표지)을 이은 합집합
    v2_add = {"plan_span_not_in_chunk", "plan_span_not_unique", "plan_span_too_long", "plan_span_cross_sentence", "plan_span_in_scope",
              "qg.source_attributed"}  # fmt: skip
    v3_add = {"qg.source_specific"}  # QG-attr(§35.32 ④) — 판 3 더함(출처 특정)
    assert set(qgen[qgen.index("plan_malformed") :]) == plans | reserved | v2_add | v3_add
