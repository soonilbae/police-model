# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 늦은 import
"""eval heldsuite 시험 — 구현 회차 H2(docs/tools/eval.md §21.3.2 ③④⑥ · D2-0554 ④): issue·grounding·deadline·판례 참조조문 깨진 이름 제외.

구현자의 최소 시험(정식 판 EV-30~44 는 test-engineer 몫). 재료는 합성(held_support·held_support_h2). 도구는 하위 프로세스로.
"""

from __future__ import annotations

import datetime as dt
import json

import held_support as HSP
import held_support_h2 as H2
import pytest
from pmodel_eval import grounding as G
from pmodel_eval import heldcalc as HC
from pmodel_eval import heldflow, heldsuite
from pmodel_eval import rules_calc as R

FX = HSP.FX

EV1 = "증거 문장은 여기에 있다."
EV3 = "다른 증거 문장도 여기에 있다."


# ═══════════════════════════ 115 재료 ═══════════════════════════


@pytest.fixture
def w115(tmp_path):
    out = tmp_path / "o"
    recs = [
        H2.rec115("r01", ev=EV1),  # 형사 · 근거가 지문에 있음
        H2.rec115(
            "r02", pol="no", refs="다라법 제7조", ev="지문에 없는 근거."
        ),  # 형사 · 지문 본문에 다라법 제7조(노출 표시)
        H2.rec115("r03", cls="민사", ev=EV3, refs="가나법 제5조"),  # 그 밖
        H2.rec115("r04", pol="unknown"),  # polarity_unknown
        H2.rec115("r05", refs="", ev=EV1),  # reference_missing(쟁점) — 근거 충실성은 적격
        H2.rec115("r06", resolved=False),  # passage_unresolved
        H2.rec115(
            "r07", refs="구 가나법(2016. 3. 29. 법률 제1호로 개정되기 전의 것) 제3조"
        ),  # 깨진 이름 꼴(셈만)
        H2.rec115("r08", cls="행정", refs="다라법 제2조", ev=EV3),  # 그 밖
        H2.rec115("r99"),  # 보존 목록 밖
    ]
    q = HSP.make_records(out, name="aihub-115-qa", records=recs)
    body = {
        "r02": "이 사건은 다라법 제7조 에 관한 것이다. 증거 문장은 여기에 있다.",
        "r03": "앞 문장. 다른 증거 문장도 여기에 있다. 뒤 문장.",
        "r08": "다른 증거 문장도 여기에 있다.",
    }
    docs = [H2.passage115(k, body=body.get(k, f"앞 문장. {EV1} 뒤 문장.")) for k in
            ("r01", "r02", "r03", "r04", "r05", "r07", "r08", "r99")]  # fmt: skip
    pas = HSP.make_docs(out, name="aihub-115-clean", docs=docs)
    qm = json.loads((q / "manifest.json").read_text())
    units = [
        HSP.unit("record", "aihub_115", f"qa:aihub_115:r0{i}", "case_reserve") for i in range(1, 9)
    ]
    units.append(
        HSP.unit("record", "aihub_115", "qa:aihub_115:r01x", "case_reserve")
    )  # 반입에 없는 단위 → 혈통 불일치 시험용(아래에서 뺌)
    units = units[:-1]
    reg = HSP.make_registry(out, units, parents=[qm["content_id"]])
    r = lambda a: FX.ref(out, a)  # noqa: E731
    return {
        "tmp": tmp_path,
        "out": out,
        "issue": {
            "task": "issue",
            "seed": 0,
            "size": 4,
            "strata": ["criminal", "other"],
            "registry": r(reg),
            "issue_qa": r(q),
            "passage": r(pas),
        },  # fmt: skip
        "arts": {"q": q, "pas": pas, "reg": reg},
    }


def ok(w, params, tag):
    res, st = HSP.run(w["tmp"], w["out"], params, tag)
    assert res.returncode == 0, res.stderr + res.stdout
    d = w["out"] / st["held_suite"]
    return d, *HSP.read_suite(d)


def fails(w, params, tag):
    res, st = HSP.run(w["tmp"], w["out"], params, tag)
    assert res.returncode != 0, res.stdout
    return st


def test_issue_criminal_first_cut_passage_and_exposure_flag(w115):
    d, h, lines = ok(w115, w115["issue"], "i")
    by = {ln["id"].rsplit(":", 1)[1]: ln for ln in lines}
    assert h["counts"]["eligible"] == 5  # r01·r02·r07(형사) · r03·r08(그 밖)
    assert h["excluded"] == {"passage_unresolved": 1, "polarity_unknown": 1, "reference_missing": 1}
    assert {"r01", "r02", "r07"} <= set(by) and len(by) == 4  # 형사부터 채움
    assert h["counts"]["by_stratum"] == {"criminal": 3, "other": 1}
    ctx = by["r01"]["context"]["text"]
    assert (
        "## 참조조문" not in ctx and "고유문장XQ" not in ctx and "## 판시사항" in ctx
    )  # 정답 구간을 뺀 지문
    assert by["r01"]["prompt"]["text"] == "합성 쟁점 r01 은 인정되는가?"
    assert by["r01"]["expected"] == ["판단: 긍정 / 참조조문: 가나법 제3조"]
    assert by["r02"]["expected"] == ["판단: 부정 / 참조조문: 다라법 제7조"]
    assert by["r02"]["answer_in_prompt"] is True and by["r01"]["answer_in_prompt"] is False
    assert (
        by["r01"]["verifier"]["ref"] == "issue-1"
        and by["r01"]["exposure"]["source_text"] == "in_cpt"
    )
    assert by["r01"]["block_view"] == {
        "question": by["r01"]["prompt"]["text"],
        "answer": by["r01"]["expected"][0],
    }
    m = json.loads((d / "measures.json").read_text())["eval.held_suite"]
    assert m["detail"]["reference_unparsed_selected"] == 1  # r07 — 계약 문안대로 넣고 셈만
    assert m["counts"]["unexposed"] == {"issue": 3}
    c = h["chance"]["issue"]
    assert c["n"] == 4 and 0 < c["f1"] <= 1


def test_issue_lineage_mismatch(w115):
    other = HSP.make_records(w115["out"], name="aihub-115-qa-x", records=[H2.rec115("r01")])
    st = fails(w115, {**w115["issue"], "issue_qa": FX.ref(w115["out"], other)}, "lin")
    assert st["error_type"] == "held_input_mismatch"


def test_grounding_disjoint_from_issue_and_gold_spans(w115):
    w = w115
    di, _hi, li = ok(w, w["issue"], "i2")
    ex = FX.ref(w["out"], di)
    p = {**w["issue"], "task": "grounding", "size": 2, "exclude_suite": ex}
    d, h, lines = ok(w, p, "g")
    ids = {ln["id"] for ln in lines}
    assert not ids & {ln["id"] for ln in li}
    for ln in lines:
        ((s, e),) = ln["gold"]["evidence_spans"]
        assert ln["context"]["text"][s:e] == ln["gold"]["evidence"][0]
        assert ln["verifier"] == {"ref": "gr-1", "args": {}, "sha256": G.source_sha256()}
        assert ln["expected"] == [ln["gold"]["polarity"]]
    assert h["verifier"] == {"ref": "gr-1", "version": "gr-1", "sha256": G.source_sha256()}
    m = json.loads((d / "measures.json").read_text())["eval.held_suite"]
    assert m["detail"]["in_exclude_suite"] == 4
    # 노출 판정 대상이 아닌 과제 — 다른 과제 묶음을 exclude_suite 로 주면 거부
    st = fails(w, {**p, "exclude_suite": FX.ref(w["out"], d)}, "gx")
    assert st["error_type"] == "held_input_mismatch"
    assert st["failures"][0]["item"] == "inputs.exclude_suite_match"


def test_grounding_short_is_refused(w115):
    w = w115
    di, _h, _l = ok(w, w["issue"], "i3")
    st = fails(
        w,
        {**w["issue"], "task": "grounding", "size": 9, "exclude_suite": FX.ref(w["out"], di)},
        "gs",
    )
    assert st["error_type"] == "held_short"


# ═══════════════════════════ gr-1 채점 ═══════════════════════════


CTX = "첫 문장이다. 핵심 근거 문장이다. 끝 문장이다. 핵심 근거 문장이다."
GOLD = {"polarity": "긍정", "evidence": ["핵심 근거 문장이다."], "evidence_spans": [[8, 19]]}


def test_gr1_scoring_rules():
    assert CTX[8:19] == "핵심 근거 문장이다."
    full = G.score("생각해 보면…\n판단: 긍정\n근거: 「핵심 근거 문장이다.」", CTX, GOLD)
    assert G.full_marks(full) and full["citations"] == [{"chars": 11, "found": True}]
    made = G.score("판단: 긍정\n근거: 핵심 근거 문장이다.\n근거: 지어낸 문장이다.", CTX, GOLD)
    assert (
        made["faithful"] is False and made["hit"] is True and made["evidence_f1"] == 1.0
    )  # 글자 F1 은 찾은 인용만(지어낸 인용은 충실 비율이 깎음)
    short = G.score("판단: 긍정\n근거: 핵심 근거", CTX, GOLD)
    assert short["faithful"] and 0 < short["evidence_f1"] < 1  # 짧은 인용은 글자 F1 이 깎음
    wrong = G.score("판단: 부정\n근거: 첫 문장이다.", CTX, GOLD)
    assert wrong["polarity_ok"] is False and wrong["faithful"] is True and wrong["hit"] is False
    none = G.score("판단: 긍정", CTX, GOLD)
    assert none["no_citation"] and not none["faithful"] and none["evidence_f1"] == 0
    both = G.score("판단: 긍정 아니면 부정\n근거: 핵심 근거 문장이다.", CTX, GOLD)
    assert both["polarity"] is None
    last = G.score(
        "판단: 부정\n근거: 끝 문장이다.\n판단: 긍정\n근거: 핵심 근거 문장이다.", CTX, GOLD
    )
    assert G.full_marks(last)  # 마지막 판단 줄과 그 뒤 근거만
    # 여러 자리 — 사람 근거와 겹치는 자리를 고름(뒤 자리가 아니라 8~19)
    assert G.locate("핵심 근거 문장이다.", CTX, G.positions([[8, 19]], CTX)) == (8, 19)


# ═══════════════════════════ 판례 참조조문 — 깨진 이름 제외(D2-0554 ④) ═══════════════════════════


def test_prec_excludes_broken_reference_names(tmp_path):
    out = tmp_path / "o"
    docs = [
        HSP.prec_doc("prec:1", holding="계약의 효력(소극)", ref="가나법 제3조"),
        HSP.prec_doc(
            "prec:2",
            holding="허가의 뜻",
            ref="구 가나법(2016. 3. 29. 법률 제1호로 개정되기 전의 것) 제5조",
        ),
        HSP.prec_doc("prec:3", holding="범위", ref="가나법 및 다라법 제7조"),
        HSP.prec_doc("prec:4", holding="정의", ref="다라법 제2조"),
    ]
    prec = HSP.make_docs(out, name="precedent-clean", docs=docs)
    units = [
        HSP.unit("doc", "precedent", f"prec:{i}", "time_split", policy="exclude_doc")
        for i in range(1, 5)
    ]
    reg = HSP.make_registry(out, units, parents=[])
    p = {"task": "prec_articles", "seed": 0, "size": 2, "strata": ["time_split", "other"],
         "registry": FX.ref(out, reg), "prec": FX.ref(out, prec)}  # fmt: skip
    res, st = HSP.run(tmp_path, out, p, "p")
    assert res.returncode == 0, res.stderr
    h, lines = HSP.read_suite(out / st["held_suite"])
    assert sorted(ln["id"] for ln in lines) == ["prec:1", "prec:4"]
    assert h["excluded"] == {"reference_unparsed": 2} and h["rule"] == "hs-prec-3"


# ═══════════════════════════ 기한 계산 — 순수 함수 ═══════════════════════════


def test_eval_templates_differ_from_training_and_check_catches_copy():
    from pmodel_eval import calctasks as CT

    assert HC.template_problems() == []
    bad = dict(HC.EVAL_TEMPLATES, e9=CT.TEMPLATES["c1"].replace("{ask}", "{event}"))
    assert any("학습 틀" in x for x in HC.template_problems(bad))
    assert HC.template_problems({"e1": "{date}"})  # 4 개 미만
    assert any(
        "자리" in x for x in HC.template_problems(dict(HC.EVAL_TEMPLATES, e5="{name} {date}"))
    )


def test_window_must_be_outside_training_window():
    assert HC.window_problems(dt.date(2023, 11, 1), dt.date(2024, 12, 31)) == []
    assert HC.window_problems(dt.date(2023, 10, 1), dt.date(2024, 1, 31))  # 학습 창과 겹침
    assert HC.window_problems(dt.date(2024, 1, 1), dt.date(2025, 1, 31))  # 공휴일 표 밖


def test_build_deadline_round_robin_and_disjoint():
    r = heldsuite.rule("deadline")
    rules = ["crim_appeal_7d", "admin_suit_made_1y"]
    b = HC.build_deadline(
        rules,
        r,
        seed=0,
        per_rule=8,
        lo=dt.date(2023, 11, 1),
        hi=dt.date(2024, 12, 31),
        gate_info={},
    )
    assert len(b.lines) == 16 and b.by_stratum == {"admin_suit_made_1y": 8, "crim_appeal_7d": 8}
    from collections import Counter

    per_t = Counter((ln["stratum"], ln["src"]["template"]) for ln in b.lines)
    assert max(per_t.values()) <= 2  # 틀마다 ⌈8 ÷ 4⌉ 이하
    assert b.excluded["rule_not_adopted"] == len(R.RULES) - 2
    assert b.excluded["beyond_holiday_table"] > 0  # 1년 기간 — 만료일이 표 밖인 기산일
    for ln in b.lines:
        assert (
            ln["prompt"]["text"].endswith("끝나는 날은?")
            and ln["expected"][0] not in ln["prompt"]["text"]
        )
        assert ln["group_id"] == f"calc:{ln['stratum']}"
    b2 = HC.build_deadline(
        rules,
        r,
        seed=0,
        per_rule=8,
        lo=dt.date(2023, 11, 1),
        hi=dt.date(2024, 12, 31),
        gate_info={},
    )
    assert b2.lines == b.lines
    b3 = HC.build_deadline(
        rules,
        r,
        seed=1,
        per_rule=8,
        lo=dt.date(2023, 11, 1),
        hi=dt.date(2024, 12, 31),
        gate_info={},
    )
    assert b3.lines != b.lines
    ln = b.lines[0]
    train = [(ln["src"]["rule_id"], ln["src"]["start"], "다른 글")]
    assert HC.disjoint(b.lines, train, "2023-11-01", "2024-12-31")["pair_overlap"] == 1
    assert (
        HC.disjoint(
            b.lines, [("x", "2022-01-03", ln["prompt"]["text"])], "2023-11-01", "2024-12-31"
        )["prompt_equal"]
        == 1
    )
    with pytest.raises(heldsuite.Fail) as e:
        HC.build_deadline(
            rules,
            r,
            seed=0,
            per_rule=500,
            lo=dt.date(2023, 11, 1),
            hi=dt.date(2023, 11, 30),
            gate_info={},
        )
    assert e.value.error_type == "held_short"
    with pytest.raises(heldsuite.Fail) as e:
        HC.build_deadline(
            [],
            r,
            seed=0,
            per_rule=8,
            lo=dt.date(2023, 11, 1),
            hi=dt.date(2024, 12, 31),
            gate_info={},
        )
    assert e.value.error_type == "held_empty"


def test_train_rows_parse_both_channels():
    q = "2021년 5월 6일에 합성 사건이 있었다. 기간의 마지막 날은 언제인가?"
    rows = HC.train_rows([H2.calc_train_rec("crim_appeal_7d", "c1", "2021-05-06", q, rl=True),
                          H2.calc_train_rec("crim_appeal_7d", "c2", "2021-05-07", q, rl=False)])  # fmt: skip
    assert ("crim_appeal_7d", "2021-05-06", q) in rows and (
        "crim_appeal_7d",
        "2021-05-07",
        q,
    ) in rows


# ═══════════════════════════ 기한 계산 — 하위 프로세스 ═══════════════════════════


@pytest.fixture
def wcalc(tmp_path):
    out = tmp_path / "o"
    law = HSP.make_docs(out, name="law-clean", docs=H2.law_docs())
    sheet = H2.make_sheet(out)
    scid = json.loads((sheet / "manifest.json").read_text())["content_id"]
    _abs, fsha = H2.judgments(sheet, tmp_path / "judgments.jsonl", reject=("traffic_fine_10d",))
    fpath = "judgments.jsonl"  # 실행 위치(시험은 출력 루트의 부모) 기준 상대 경로 — 절대 경로는 resolved_config 에 남아 eval.no_absolute_paths 가 거부
    q = "2021년 5월 6일에 합성 사건이 있었다. 기간의 마지막 날은 언제인가?"
    sft = H2.make_calc_train(out, name="law-sft", type_="sft_jsonl", sheet_cid=scid,
                             records=[H2.calc_train_rec("crim_appeal_7d", "c1", "2021-05-06", q, rl=False)])  # fmt: skip
    rl = H2.make_calc_train(out, name="law-rl", type_="rl_tasks", sheet_cid=scid,
                            records=[H2.calc_train_rec("crim_appeal_7d", "c1", "2021-05-06", q, rl=True)])  # fmt: skip
    r = lambda a: FX.ref(out, a)  # noqa: E731
    p = {
        "task": "deadline",
        "seed": 0,
        "statute": r(law),
        "calc_sft": r(sft),
        "calc_rl": r(rl),
        "calc_sheet": r(sheet),
        "deadline": {"base_window": {"from": "2023-11-01", "to": "2024-12-31"}, "per_rule": 4},
        "rule_calc": {
            "per_rule_max": 100,
            "reviewers": 2,
            "filled_path": fpath,
            "filled_sha256": fsha,
        },
    }
    return {"tmp": tmp_path, "out": out, "p": p, "scid": scid, "q": q}


def test_deadline_end_to_end(wcalc):
    w = wcalc
    d, h, lines = ok(w, w["p"], "d")
    n_rules = len(R.RULES) - 2  # 시트에 없는 규칙 하나 + 「틀림」 규칙 하나
    assert len(lines) == n_rules * 4 and h["counts"]["selected"] == n_rules * 4
    assert (
        h["excluded"]["rule_not_adopted"] == 2
        and h["seed"] == 0
        and h["size"] is None
        and h["strata"] == []
    )
    assert {ln["src"]["rule_id"] for ln in lines}.isdisjoint(
        {"traffic_fine_10d", "license_objection_60d"}
    )
    assert all("2023-11-01" <= ln["src"]["start"] <= "2024-12-31" for ln in lines)
    m = json.loads((d / "measures.json").read_text())["eval.held_suite"]
    assert m["detail"]["train_disjoint"] == {
        "pair_overlap": 0,
        "prompt_equal": 0,
        "train_pairs": 1,
        "train_start_in_window": 0,
    }
    # 정체성 — trainset 의 학습 과제 상한(per_rule_max)은 산출 정체성에 들지 않음
    body = heldflow.identity_params(w["p"])
    assert "per_rule_max" not in body["rule_calc"]
    assert (
        heldflow.identity_params(
            {**w["p"], "rule_calc": {**w["p"]["rule_calc"], "per_rule_max": 7}}
        )
        == body
    )


def test_deadline_sheet_pin_and_review_pin(wcalc):
    w = wcalc
    other = H2.make_calc_train(
        w["out"], name="law-sft-x", type_="sft_jsonl", sheet_cid=None, records=[]
    )
    st = fails(w, {**w["p"], "calc_sft": FX.ref(w["out"], other)}, "pin0")
    assert (
        st["error_type"] == "held_input_mismatch"
        and st["failures"][0]["item"] == "inputs.calc_sheet_pin"
    )
    rc = {**w["p"]["rule_calc"], "filled_sha256": "0" * 64}
    st = fails(w, {**w["p"], "rule_calc": rc}, "rev")
    assert (
        st["error_type"] == "held_input_mismatch"
        and st["failures"][0]["item"] == "inputs.review_pin"
    )
    st = fails(
        w,
        {
            **w["p"],
            "deadline": {"base_window": {"from": "2023-10-01", "to": "2024-12-31"}, "per_rule": 4},
        },
        "win",
    )
    assert st["error_type"] == "param_invalid"
    st = fails(w, {**w["p"], "size": 10}, "size")
    assert st["error_type"] == "param_invalid"


def test_deadline_train_overlap_fails_postcheck(wcalc):
    w = wcalc
    d, _h, lines = ok(w, w["p"], "d0")
    ln = lines[0]
    bad = H2.make_calc_train(
        w["out"], name="law-rl-x", type_="rl_tasks", sheet_cid=w["scid"],
        records=[H2.calc_train_rec(ln["src"]["rule_id"], "c1", ln["src"]["start"], ln["prompt"]["text"], rl=True)],
    )  # fmt: skip
    res, st = HSP.run(w["tmp"], w["out"], {**w["p"], "calc_rl": FX.ref(w["out"], bad)}, "ov")
    assert res.returncode != 0 and st["error_type"] == "postcheck_failed"
    assert "eval.calc_disjoint_from_train" in st["message"]


# ═══════════════════════════ postcheck 음성 대조 ═══════════════════════════


def test_postcheck_negative_controls_issue_and_grounding(w115):
    from test_eval_heldsuite import _copy, _rewrite

    w = w115
    di, _h, _l = ok(w, w["issue"], "pi")
    pi = heldflow.identity_params(w["issue"])
    assert heldflow.postcheck(di, pi, w["out"]) == []
    c1 = _copy(di, w["tmp"], "flip")

    def flip(ls):
        ls[0]["answer_in_prompt"] = not ls[0]["answer_in_prompt"]
        return ls

    _rewrite(c1, flip)
    assert any(
        p.startswith("held.prompt_no_expected") for p in heldflow.postcheck(c1, pi, w["out"])
    )
    pg = {**w["issue"], "task": "grounding", "size": 2, "exclude_suite": FX.ref(w["out"], di)}
    dg, _h, _l = ok(w, pg, "pg")
    gp = heldflow.identity_params(pg)
    assert heldflow.postcheck(dg, gp, w["out"]) == []
    c2 = _copy(dg, w["tmp"], "span")

    def shift(ls):
        s, e = ls[0]["gold"]["evidence_spans"][0]
        ls[0]["gold"]["evidence_spans"] = [[s + 1, e + 1]]
        return ls

    _rewrite(c2, shift)
    probs = heldflow.postcheck(c2, gp, w["out"])
    assert any(p.startswith("held.prompt_no_expected") for p in probs)
    assert any(p.startswith("eval.held_gold_passes") for p in probs)
