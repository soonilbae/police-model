# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 몽키패치·환경 변수 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""qagen generate 종단 시험 — envs/gen-agent 에서 fake 엔진으로(네트워크·실제 끝점 없음).

QG-01(정답은 코드 구간) · QG-02(덮음 빼기 — covered many) · QG-03(문맥 귀속·서지·법령 이름) · QG-04(참거짓 균형) · QG-05(BM25 null) ·
QG-06(왕복 = 같은 모델) · QG-07(생략 — 장부 두 층) · QG-08(정답 꼴 둘) · QG-09(평가 기출 같음) · QG-11(판정 에이전트·인용 재대조) ·
GN-02/04(재개·재사용) · GN-06(상태 기계) · GN-07(비밀) · GN-10(단일 모델) · GN-11(생각 샘). 음성 대조는 「대역(장부 변조·설정 끄기)」로 일부러 망가뜨려 잡히는지 본다."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import qagen_testlib as T
import zstandard
from pmodel_qagen import _frame as F
from pmodel_qagen import checks as CK
from pmodel_qagen import gencore as G
from pmodel_qagen import params as P
from pmodel_qagen import qakit as K
from pmodel_qagen import units as U
from pmodel_qagen._vendor import manifest as M

OUTPUTS = {"items": "qagen-pilot", "units": "qagen-pilot-units"}
#: 판을 올린 skill(판 2.3·2.6) — 나머지는 1. 본문을 바꾸면 여기와 SKILL.md 의 version 을 함께 올림(precheck skills.version_bumped 가 같은 규칙)
SKILL_VERSIONS = {
    "qg-base": 7,
    "qg-form-span-question": 3,
    "qg-form-truefalse": 5,
    "qg-form-value-question": 4,
    "qg-form-mcq4": 2,
    "qg-src-admrule": 3,
    "qg-src-kci": 5,
    "qg-src-law": 4,
    "qg-src-manual": 5,
    "qg-src-precedent": 7,
    "qg-src-textbook": 4,
    "qj-base": 12,  # 판 3.5 — 점검표 V5·대조 표
    "qj-form-list-question": 3,
    "qj-form-mcq4": 3,
    "qj-form-span-question": 4,
    "qj-form-truefalse": 9,
    "qj-form-value-question": 5,
    "qj-src-admrule": 3,
    "qj-src-kci": 7,
    "qj-src-law": 4,
    "qj-src-manual": 7,
    "qj-src-precedent": 7,
    "qj-src-textbook": 6,
}
ONE_FORM = {
    "precedent": ["truefalse"],
    "law": ["value_question"],
    "manual": ["value_question"],
}


def go(tmp, *, n=2, knobs=None, held=(), questions=(), env=None, rows=None, outputs=None, **over):
    out = tmp / "output"
    if rows is not None:
        c = T.make_chunks(out, "pilot-chunks", rows)
        r, b = T.make_registry(out, held), T.make_blocklist(out, questions)
    else:
        c, r, b = T.standard_inputs(out, n, list(held), list(questions))
    rc, st, log = T.run(
        "generate",
        T.params(c, r, b, **over),
        out,
        tmp / "run",
        outputs=outputs or OUTPUTS,
        knobs=knobs,
        env=env,
    )
    return out, rc, st, log, (c, r, b)


def items_dir(out, name="qagen-pilot"):
    return T.art_dir(out, "qagen", name)


def units_dir(out, name="qagen-pilot-units"):
    return T.art_dir(out, "qagen", name)


def items_of(out):
    return T.rows(items_dir(out), "records")


def units_of(out):
    d = units_dir(out)
    return d, json.loads((d / "units.json").read_text()), T.rows(d, "units"), T.rows(d, "calls")


def slots_of(out):
    return [ln for ln in units_of(out)[2] if ln["kind"] == "slot"]


def chunks_of_lines(out):
    return [ln for ln in units_of(out)[2] if ln["kind"] == "unit"]


def measures(out, name="qagen-pilot-units"):
    return json.loads((T.art_dir(out, "qagen", name) / "measures.json").read_text())


def postcheck_all(out, a="qagen-pilot", b="qagen-pilot-units"):
    return CK.postcheck(T.art_dir(out, "qagen", a), out=out), CK.postcheck(
        T.art_dir(out, "qagen", b), out=out
    )


def chunk_text(out, chunk_id):
    d = T.art_dir(out, "chunk", "pilot-chunks")
    return next(r["text"] for r in T.rows(d, "documents") if r["id"] == chunk_id)


def _decode(p: Path) -> bytes:
    return zstandard.ZstdDecompressor().stream_reader(io.BytesIO(p.read_bytes())).read()


# ───────────────────────────── 기본 흐름 · QG-08 ─────────────────────────────


def test_happy_path_records_everything_and_postchecks_pass(tmp_path):
    out, rc, st, log, _ = go(tmp_path)
    assert rc == 0, log
    assert st["cached"] == {"items": False, "units": False}
    assert postcheck_all(out) == ([], [])
    d, uj, lines, calls = units_of(out)
    recs = items_of(out)
    assert recs and {r["task_name"] for r in recs} <= {f"qagen.{f}" for f in K.FORMS}
    ms = measures(out)
    assert ms["qagen.models_used"] == 1 and ms["qagen.held_out_overlap_total"] == 0
    assert ms["qagen.c1_pass_first"]["rate"] == 1.0 and ms["qagen.calls"]["judge"] >= 3
    assert ms["qagen.eval"]["similar_flagged"] is None, "재지 않은 칸은 null(0 이 아님)"
    assert ms["qagen.bm25"]["k"] is None and ms["qagen.bm25"]["over_k"] is None
    assert ms["qagen.coverage"]["derive_input"] is None, "덮음 입력이 없으면 null"
    assert ms["qagen.share_projection"]["model_generated_share"] is None
    assert ms["qagen.ledger"]["in"] == len([ln for ln in lines if ln["kind"] == "slot"])
    assert ms["qagen.chunk_ledger"]["in"] == len([ln for ln in lines if ln["kind"] == "unit"])
    assert uj["endpoint"]["tool_calls"] is True and uj["model"]["license_allowed"] is False
    for r in recs:
        g = r["meta"]["gen"]
        text = chunk_text(out, g["unit_id"])
        a = g["answer"]
        # QG-08: 구절·문장 모두 원문 그대로, 문장 ⊇ 구절
        assert text[a["start"] : a["end"]] == a["span"]
        assert text[a["sentence_start"] : a["sentence_end"]] == a["sentence"]
        assert a["sentence_start"] <= a["start"] and a["end"] <= a["sentence_end"]
        assert r["id"] == f"{g['form']}:{g['source_doc_id']}:{g['unit_id']}@{a['start']}-{a['end']}"
        assert (
            r["meta"]["group_id"] == f"doc:{g['source_doc_id']}" and r["meta"]["split"] == "train"
        )
        assert (
            g["purpose"] == "cpt"
            and g["use"] == "pilot_only"
            and g["generator"]["name"] == "fake-a"
        )
        assert g["harness"]["kind"] == "agent" and g["harness"]["version"] == "own-1"
        assert g["prompt"]["id"] == "qg-7" and g["unit_key"].startswith("sha256:")
        assert [s["name"] for s in g["skills"]][0] == "qg-base" and all(
            s["version"] == SKILL_VERSIONS.get(s["name"], 1) for s in g["skills"]
        )
        assert (
            g["roundtrip"]["match"] is True
            and g["judge"]["verdict"] == "pass"
            and g["judge"]["quotes_ok"]
        )
        assert g["bm25"]["rank"] and g["bm25"]["k"] is None
        msgs = r["messages"]
        assert [m["role"] for m in msgs] == ["user", "assistant"], "대화 틀 없는 질문·정답 칸"
        assert r["meta"]["qa"]["answer"] == msgs[1]["content"]
        if g["form"] == "truefalse":
            assert msgs[1]["content"] == ("참" if g["truth"] else "거짓")
        elif g["form"] == "mcq4":
            assert len(g["options"]) == 4 and msgs[0]["content"].count("①") == 1
        else:
            assert msgs[1]["content"] == a["span"]
        assert {t["name"] for t in g["tools"]} >= {"read_neighbor", "check_question"}
    legal = next(r for r in recs if r["meta"]["source"] == "law")
    assert "law_full_name" in {t["name"] for t in legal["meta"]["gen"]["tools"]}


def test_two_layer_ledger_and_chunk_status_follow_slots(tmp_path):
    out, rc, _, log, _ = go(tmp_path)
    assert rc == 0, log
    _, uj, lines, _ = units_of(out)
    by_chunk = {ln["unit_id"]: ln for ln in lines if ln["kind"] == "unit"}
    for s in (ln for ln in lines if ln["kind"] == "slot"):
        assert s["chunk_id"] in by_chunk and s["id"] in by_chunk[s["chunk_id"]]["slot_ids"]
        assert s["id"].startswith(s["chunk_id"] + "@")
    for c in by_chunk.values():
        assert c["status"] in ("generated", "skipped") and c["attempts"] == []
    assert uj["counts"]["generated"] == len(
        [c for c in by_chunk.values() if c["status"] == "generated"]
    )
    ids = [ln["id"] for ln in lines]
    assert ids == sorted(ids), "units 줄은 id 순"


def test_harness_tools_are_exactly_declared_and_judge_is_isolated(tmp_path):
    out, rc, _, log, _ = go(tmp_path, forms=ONE_FORM)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    gen = [c for c in calls if c["cell"] == "gen"]
    judge = [c for c in calls if c["cell"] in ("judge", "probe") and c["unit_id"]]
    rt = [c for c in calls if c["cell"] == "roundtrip"]
    for c in gen:  # 기본 도구(ls·read_file·write_todos·task …)가 하나도 안 붙음
        names = {t["function"]["name"] for t in c["request"]["tools"]}
        assert names <= {
            "read_neighbor",
            "check_question",
            "law_full_name",
            "QuestionOut",
            "StatementOut",
        }
        assert c["request"]["tool_choice"] == "required"
        assert c["request"]["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}
    gen_sys = {c["request"]["messages"][0]["content"] for c in gen}
    for c in judge:
        assert {t["function"]["name"] for t in c["request"]["tools"]} == {
            "read_source",
            "read_neighbor",
            "verify_quote",
            "get_c1_results",
            "answer_span",
            "JudgeOut",
        }
        sysm = c["request"]["messages"][0]["content"]
        assert sysm not in gen_sys and "출제자" not in sysm, (
            "작성자 가림 — 생성 시스템 프롬프트가 안 섞임"
        )
        assert "생성" not in c["request"]["messages"][1]["content"].split("<후보>")[0]
    for c in rt:  # 왕복 = 도구 없는 단일 호출, temperature 0, 구조 출력
        assert c["request"]["tools"] is None and c["request"]["sampling"]["temperature"] == 0
        assert c["request"]["response_format"]["json_schema"]["name"] == "RoundtripOut"
        assert "정답" not in c["request"]["messages"][1]["content"], (
            "왕복은 눈 가린 답 — 코드 정답을 안 보임"
        )
    # 한 run = 한 모델
    assert len({c["request"]["model"] for c in calls}) == 1


# ───────────────────────────── QG-01 정답은 코드 구간 ─────────────────────────────


def test_answer_in_question_is_c1_failure_and_answer_stays_the_code_span(tmp_path):
    out, rc, _, log, _ = go(
        tmp_path / "a", forms=ONE_FORM, knobs={"gen": ["answer_in_question", "faithful"]}
    )
    assert rc == 0, log
    ln = next(s for s in slots_of(out) if s["form"] == "value_question")
    assert ln["status"] == "generated" and len(ln["attempts"]) == 2
    assert ln["attempts"][0]["c1_failed"][0]["check"] in (
        "qg.answer_not_in_question",
        "c1.form_parse",
    )
    for r in items_of(out):
        a = r["meta"]["gen"]["answer"]
        assert chunk_text(out, r["meta"]["gen"]["unit_id"])[a["start"] : a["end"]] == a["span"]
    # 모델 출력이 정답을 정하는 대역 — 레코드의 정답 구절을 바꾸면 postcheck 가 잡음
    d = items_dir(out)
    recs = items_of(out)
    recs[0]["meta"]["gen"]["answer"]["span"] = "지어낸 정답"
    F.write_sharded(d / "records", recs)
    f = CK.postcheck(d, out=out)
    assert "qg.span_recompute" in {x.item for x in f}
    recs = items_of(out)
    recs[1]["messages"][1]["content"] = "다른 정답"  # 정답 칸을 모델 글로 바꾼 대역
    recs[1]["meta"]["qa"]["answer"] = "다른 정답"
    F.write_sharded(d / "records", recs)
    assert "qg.span_recompute" in {x.item for x in CK.postcheck(d, out=out)}


def test_checks_catch_context_metadata_chinese_and_new_entities_with_one_retry(tmp_path):
    cases = (
        ("context", "qg.no_context_attribution"),
        ("metadata", "qg.no_metadata_question"),
        ("chinese", "qg.language_purity"),
        ("new_entity", "qg.no_new_entities"),
        ("refuse", "c1.refusal"),
        ("empty", "c1.empty_form"),
        ("think", "c1.think_leak"),
        ("length", "c1.truncated"),
        ("bad_json", "c1.form_parse"),
    )
    for i, (mode, check) in enumerate(cases):
        out, rc, _, log, _ = go(
            tmp_path / f"c{i}",
            forms={"manual": ["value_question"]},
            knobs={"gen": [mode, "faithful"]},
        )
        assert rc == 0, log
        ln = next(s for s in slots_of(out) if s["form"] == "value_question")
        assert ln["status"] == "generated" and len(ln["attempts"]) == 2, mode
        assert check in {f["check"] for f in ln["attempts"][0]["c1_failed"]}, (
            mode,
            ln["attempts"][0]["c1_failed"],
        )
        assert measures(out)["qagen.retry_recovery"]["recovered"] >= 1
    out, rc, _, log, _ = go(
        tmp_path / "twice", forms={"manual": ["value_question"]}, knobs={"gen": "context"}
    )
    ln = slots_of(out)[0]
    assert ln["status"] == "check_failed" and ln["stage"] == "c1" and len(ln["attempts"]) == 2
    assert not items_of(out)
    assert postcheck_all(out) == ([], [])


def test_negative_control_empty_rule_list_lets_context_attribution_through(tmp_path):
    """QG-03 음성 대조 — 목록을 비운 대역(self_contained_question = false)은 문맥 귀속 질문을 통과시키고, 그 사실이 레코드의 검사 칸에 skip 으로 남음."""
    out, rc, _, log, _ = go(
        tmp_path,
        forms={"manual": ["value_question"]},
        knobs={
            "gen": "context",
            "judge": "pass",
        },  # 판정 대역도 통과 — C1 이 안 막은 것이 어디서 막히는지 분리해 봄
        qa_rules={"self_contained_question": False},
    )
    assert rc == 0, log
    recs = items_of(out)
    assert recs and recs[0]["meta"]["qa"]["question"].startswith("이 글에 따르면")
    assert recs[0]["meta"]["gen"]["checks"]["qg.no_context_attribution"] == "skip"
    assert measures(out)["qagen.checks"].get("qg.no_context_attribution") is None


def test_law_question_without_law_name_is_c1_failure(tmp_path):
    """법령 질문에는 법령 이름 — fake 가 이름 줄(출처:)을 못 받는 조각은 이름 없는 질문을 씀. 제목을 모르면 skip(통과가 아님)."""
    rows = [
        T.chunk_row(
            "law-x",
            1,
            T.LAW_TEXT.replace("# 경찰관 직무집행법\n\n", ""),
            source="law",
            stratum="law",
            kind="law",
        )
    ]
    out, rc, _, log, _ = go(tmp_path, rows=rows, forms={"law": ["value_question"]})
    assert rc == 0, log
    g = items_of(out)[0]["meta"]["gen"]
    assert g["checks"]["qg.key_named"] == "skip", (
        "이름을 알 수 없으면 대조 못 함 — pass 로 적지 않음"
    )


# ───────────────────────────── QG-02 덮음 ─────────────────────────────


def _covered_run(tmp_path, answers_for):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    base = T.params(
        c,
        r,
        b,
        forms={"law": ["value_question"], "manual": ["value_question"], "precedent": ["truefalse"]},
    )
    rc, _, log = T.run(
        "generate", base, out, tmp_path / "r0", outputs={"items": "a", "units": "a-units"}
    )
    assert rc == 0, log
    first = T.rows(items_dir(out, "a"), "records")
    ans = [
        (x["meta"]["source"], x["meta"]["source_doc_id"], x["meta"]["gen"]["answer"]["span"])
        for x in first
        if answers_for(x)
    ]
    cov = T.make_covered(out, "derive-law-train", r, ans)
    return out, c, r, b, base, first, cov, ans


def test_covered_many_drops_identical_intervals_and_postcheck_catches_cross_duplicates(tmp_path):
    out, c, r, b, base, first, cov, ans = _covered_run(
        tmp_path, lambda x: x["meta"]["source"] == "law"
    )
    assert ans, "법령 문항 하나는 있어야 함"
    p2 = {**base, "covered": [cov]}
    rc, st, log = T.run("generate", p2, out, tmp_path / "r1", outputs=OUTPUTS)
    assert rc == 0, log
    recs = items_of(out)
    cov_iv = {
        (
            x["meta"]["gen"]["unit_id"],
            x["meta"]["gen"]["answer"]["start"],
            x["meta"]["gen"]["answer"]["end"],
        )
        for x in first
        if x["meta"]["source"] == "law"
    }
    new_iv = {
        (
            x["meta"]["gen"]["unit_id"],
            x["meta"]["gen"]["answer"]["start"],
            x["meta"]["gen"]["answer"]["end"],
        )
        for x in recs
    }
    assert cov_iv and not (cov_iv & new_iv), "덮인 (조각, 답 구간)은 다시 내지 않음"
    cv = measures(out)["qagen.coverage"]
    assert cv["derive_input"]["inputs"] == 1 and cv["derive_input"]["records_matched"] >= 1
    assert cv["dropped_identical"] >= 1
    assert postcheck_all(out) == ([], [])
    # 음성 대조 — 덮음을 끈 대역(첫 실행의 산출을 덮음 입력과 함께 다시 검사)은 qg.no_cross_duplicate 로 잡힘
    d_old = items_dir(out, "a")
    body = M.read_resolved_config(d_old / M.RESOLVED_CONFIG_NAME)["body"]
    p_cov = P.QagenParams.model_validate({**body["params"], "covered": [cov]})
    found = CK.post_items(d_old, out, p_cov)
    assert "qg.no_cross_duplicate" in {x.item for x in found}


def test_covered_must_share_the_registry_of_the_chunks(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    other = T.make_registry(out, ["zzz"])  # 다른 보존 ID 판
    other["content_id"] = other["content_id"]
    cov = T.make_covered(out, "derive-x", other, [("law", "law-1", "6시간")])
    rc, st, log = T.run(
        "generate", T.params(c, r, b, covered=[cov]), out, tmp_path / "r", outputs=OUTPUTS
    )
    assert (
        rc == 2 and st["error_type"] == "covered_mismatch" or "covered_mismatch" in json.dumps(st)
    ), log


# ───────────────────────────── QG-04 참거짓 ─────────────────────────────


def test_truefalse_balanced_false_value_from_code_and_not_in_chunk(tmp_path):
    rows = [
        T.chunk_row(f"prec-{i}", 1, T.PREC_TEXT.replace("피고인", f"피고인{i}")) for i in range(6)
    ]
    out, rc, _, log, _ = go(
        tmp_path, rows=rows, forms={"precedent": ["truefalse"]}, max_items_per_chunk=2
    )
    assert rc == 0, log
    recs = [r for r in items_of(out) if r["meta"]["gen"]["form"] == "truefalse"]
    tf = [r["meta"]["gen"]["truth"] for r in recs]
    assert recs and abs(sum(tf) - (len(tf) - sum(tf))) <= 2, "참·거짓 반반(탈락분 때문에 ±2)"
    ms = measures(out)["qagen.truth_balance"]
    assert ms["true"] == sum(tf) and ms["false"] == len(tf) - sum(tf)
    for r in recs:
        g, text = r["meta"]["gen"], chunk_text(out, r["meta"]["gen"]["unit_id"])
        if g["truth"]:
            assert "swap" not in g and r["messages"][1]["content"] == "참"
        else:
            sw = g["swap"]
            assert sw["from"] == g["answer"]["span"] and sw["to"] not in text
            assert (
                sw["to"] in r["messages"][0]["content"]
                and sw["from"] not in r["messages"][0]["content"]
            )
            assert r["messages"][1]["content"] == "거짓"
    assert postcheck_all(out) == ([], [])


def test_mcq4_options_by_code_in_records(tmp_path):
    out, rc, _, log, _ = go(tmp_path, forms={"manual": ["mcq4"]}, max_items_per_chunk=2)
    assert rc == 0, log
    recs = [r for r in items_of(out) if r["meta"]["gen"]["form"] == "mcq4"]
    assert recs
    for r in recs:
        g = r["meta"]["gen"]
        assert [o["key"] for o in g["options"]] == list(K.CIRCLED)
        assert sum(1 for o in g["options"] if o["text"] == g["answer"]["span"]) == 1
        assert r["messages"][1]["content"] == g["answer"]["span"]
        assert all(o["text"] in r["messages"][0]["content"] for o in g["options"])
        assert not any(
            K.norm1(o["text"]) in K.norm1(r["meta"]["qa"]["question"]) for o in g["options"]
        ), "질문에 보기가 새지 않음"
    d = items_dir(out)
    rs = items_of(out)
    rs[0]["meta"]["gen"]["options"][1]["text"] = rs[0]["meta"]["gen"]["options"][0][
        "text"
    ]  # 보기 둘이 같음
    F.write_sharded(d / "records", rs)
    assert "qg.span_recompute" in {x.item for x in CK.postcheck(d, out=out)}


# ───────────────────────────── QG-05 BM25 ─────────────────────────────


def test_bm25_k_null_records_only_and_k_drops_low_rank(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a", forms=ONE_FORM)
    assert rc == 0, log
    ranks = [r["meta"]["gen"]["bm25"]["rank"] for r in items_of(out)]
    assert all(isinstance(x, int) for x in ranks), "k 가 null 이어도 순위는 기록"
    assert max(ranks) >= 1 and measures(out)["qagen.bm25"]["over_k"] is None
    rows = [
        T.chunk_row(f"prec-{i}", 1, T.PREC_TEXT) for i in range(4)
    ]  # 같은 글 넷 — 같은 문장이 여러 조각에 있어 순위가 갈림
    out2, rc, _, log, _ = go(
        tmp_path / "b",
        rows=rows,
        forms={"precedent": ["truefalse"]},
        max_items_per_chunk=2,
        bm25_k=1,
    )
    assert rc == 0, log
    f = [fl for s in slots_of(out2) for a in s["attempts"] for fl in a.get("c1_failed", [])]
    assert any(x["check"] == "qg.bm25_retrieve" for x in f), "k = 1 이면 순위 2 이하인 문항이 탈락"
    assert all(r["meta"]["gen"]["bm25"]["rank"] <= 1 for r in items_of(out2))
    assert postcheck_all(out2) == ([], [])


# ───────────────────────────── QG-06 왕복 = 같은 모델 ─────────────────────────────


def test_roundtrip_mismatch_stops_before_the_judge_agent_and_same_model(tmp_path):
    out, rc, _, log, _ = go(tmp_path, forms=ONE_FORM, knobs={"roundtrip": "wrong"})
    assert rc == 0, log
    _, uj, lines, calls = units_of(out)
    sl = [ln for ln in lines if ln["kind"] == "slot"]
    assert sl and all(
        ln["status"] == "check_failed"
        and ln["stage"] == "c2"
        and ln["reasons"] == ["c2.roundtrip_mismatch"]
        and len(ln["attempts"]) == 1
        and ln["c2"]["call_keys"] == []
        and ln["c2"]["roundtrip"]["match"] is False
        for ln in sl
    )
    assert not [c for c in calls if c["cell"] == "judge" and c["unit_id"]], (
        "왕복 불일치면 판정 에이전트 호출 0"
    )
    assert len({c["request"]["model"] for c in calls}) == 1, (
        "왕복 호출의 request.model = 생성 호출과 같음"
    )
    ms = measures(out)
    assert ms["qagen.reasons"]["c2"]["roundtrip_mismatch"] == len(sl)
    assert ms["qagen.roundtrip"] == {"run": len(sl), "match": 0}
    assert ms["qagen.judge_calls_per_unit"]["p50"] is None, (
        "판정에 안 간 자리는 판정 호출 수에 안 셈"
    )
    assert not items_of(out) and postcheck_all(out) == ([], [])
    # 음성 대조 — 왕복을 다른 모델로 보낸 대역은 calls.single_model 로 잡힘
    d = units_dir(out)
    calls[0]["request"]["model"] = "another-model"
    calls[0]["call_key"] = G.call_key(
        uj["model"]["served_model"], uj["model"]["name"], calls[0]["request"]
    )
    rt = next(i for i, c in enumerate(calls) if c["cell"] == "roundtrip")
    calls[rt]["request"]["model"] = "another-model"
    calls[rt]["call_key"] = G.call_key(
        uj["model"]["served_model"], uj["model"]["name"], calls[rt]["request"]
    )
    F.write_sharded(
        d / "calls",
        sorted(
            calls,
            key=lambda c: (
                str(c["unit_id"] or ""),
                c["attempt"],
                G.CELLS.index(c["cell"]),
                c["turn"],
                c["call_key"],
            ),
        ),
    )
    assert "calls.single_model" in {x.item for x in CK.postcheck(d, out=out)}


def test_c2_judge_failures_and_probe_do_not_enter_outputs(tmp_path):
    for judge, outcome in (
        ("fail", "fail"),
        ("bad_quote", "c2.quote_missing"),
        ("no_quote", "c2.no_quote"),
        ("bad_reason", "c2.parse"),
        ("incomplete", "c2.parse"),  # 마지막 호출 최종 답 강제(판 2.1)
    ):
        out, rc, _, log, _ = go(
            tmp_path / judge, forms=ONE_FORM, knobs={"judge": judge}, judge_max_model_calls=2
        )
        assert rc == 0, log
        sl = slots_of(out)
        assert sl and all(
            ln["status"] == "check_failed" and ln["stage"] == "c2" and len(ln["attempts"]) == 1
            for ln in sl
        )
        assert {ln["c2"]["outcome"] for ln in sl} == {outcome}, judge
        assert not items_of(out), "2차 탈락은 재시도 없이 산출에 안 들어감"
        assert postcheck_all(out) == ([], [])
    out, rc, _, log, _ = go(tmp_path / "ok", forms=ONE_FORM)
    ms = measures(out)
    assert (
        ms["qagen.judge_probe"]["n"] >= 1
        and ms["qagen.calls"]["probe"] >= ms["qagen.judge_probe"]["n"]
    )
    assert not any(r["meta"]["qa"]["question"] == "" for r in items_of(out))
    probes = [c for c in units_of(out)[3] if c["cell"] == "probe" and c["unit_id"]]
    assert probes and all(c["attempt"] in (0, 1) for c in probes)


def test_judge_quote_recheck_catches_forged_quote_and_off_switch_negative_control(
    tmp_path, monkeypatch
):
    """QG-11: 판정이 pass 여도 인용이 원문에 없으면 탈락 — 재대조를 끈 대역은 그것을 통과시키지만 postcheck 가 장부에서 다시 잡음."""
    out, rc, _, log, _ = go(tmp_path, forms=ONE_FORM)
    assert rc == 0, log
    d, _, lines, _ = units_of(out)
    forged = {
        "verdict": "pass",
        "reasons": [],
        "quotes": [{"claim": "x", "quote": "원문에 없는 문장 ZZZ 가나다라마바"}],
    }
    assert (
        G.check_judge(forged, "원문 글입니다 여러 문장", T.QJ_REASONS_V1).outcome
        == "c2.quote_missing"
    )
    from pmodel_qagen._vendor.pmodel_gen import quotes as engine_quotes
    from pmodel_qagen._vendor.pmodel_gen.cells import judge as engine_judge

    # 인용 재대조 함수는 엔진 모듈 안에서 서로를 부른다(판정 칸 judge·인용 모듈 quotes) — 껍데기(G)가 아니라 엔진 쪽 이름을 바꿔야 재대조가 꺼짐
    off = lambda q, s: {"found": True, "start": 0, "end": 1}  # noqa: E731
    for mod in (engine_quotes, engine_judge):
        monkeypatch.setattr(mod, "verify_quote", off)
    assert G.check_judge(forged, "원문 글입니다 여러 문장", T.QJ_REASONS_V1).outcome == "pass", (
        "재대조를 끈 대역"
    )
    monkeypatch.undo()
    gen = next(ln for ln in lines if ln["kind"] == "slot" and ln["status"] == "generated")
    gen["c2"]["quotes"][0]["quote"] = "원문에 없는 문장 ZZZ 가나다라마바"
    F.write_sharded(d / "units", lines)
    f = CK.postcheck(items_dir(out), out=out)
    assert "qg.quotes_recheck" in {x.item for x in f}


def test_answer_span_tool_returns_the_code_answer(tmp_path):
    p = P.QagenParams.model_validate({"min_chars": 100, "seed": 7, "forms": ONE_FORM})
    cs = [
        U.make_chunk(
            T.chunk_row("m-1", 1, T.MANUAL_TEXT, source="police_manual_md", stratum="manual"), None
        )
    ]
    pool = K.build_doc_pool([(c.doc_id, c.text, c.stratum) for c in cs])
    pl = U.plan_slots(p, cs, set(), {}, pool)
    su = next(iter(pl.values())).slots[0]
    env = U.RunEnv(p, None, {}, {}, U.check_ctx(p, None, set(), {}), 1000)  # type: ignore[arg-type]
    tools = {t.name: t for t in U.judge_tools(env, su, None)}
    got = tools["answer_span"].fn({})
    assert (
        got["span"] == su.span and got["start"] == su.slot.start and got["sentence"] == su.sentence
    )
    assert tools["verify_quote"].fn({"quote": su.sentence})["found"] is True
    assert tools["verify_quote"].fn({"quote": "원문에 없는 글 가나다라마바사"})["found"] is False
    assert tools["get_c1_results"].fn({}) == {"status": "not_available"}
    assert not {"write_file", "edit_file"} & set(tools), "판정 도구에 글을 고치는 도구가 없음"


# ───────────────────────────── QG-07 생략 · 장부 두 층 ─────────────────────────────


def test_omission_keeps_only_passing_slot_and_both_ledgers_close(tmp_path):
    forms = {
        "manual": ["value_question", "truefalse", "span_question"],
        "precedent": ["truefalse"],
        "law": ["value_question"],
    }
    out0, rc, _, log, _ = go(tmp_path / "a", n=1, forms=forms)
    assert rc == 0, log
    man = [s for s in slots_of(out0) if s["chunk_id"].startswith("man-1")]
    assert len(man) == 3
    keep, drop = man[0]["id"], [s["id"] for s in man[1:]]
    by_unit = {sid: {"gen": "refuse"} for sid in drop}
    out, rc, _, log, _ = go(tmp_path / "b", n=1, forms=forms, knobs={"by_unit": by_unit})
    assert rc == 0, log
    sl = {s["id"]: s for s in slots_of(out) if s["chunk_id"].startswith("man-1")}
    assert sl[keep]["status"] == "generated"
    assert all(
        sl[d]["status"] == "check_failed" and sl[d]["stage"] == "c1" and len(sl[d]["attempts"]) == 2
        for d in drop
    )
    ch = next(c for c in chunks_of_lines(out) if c["unit_id"].startswith("man-1"))
    assert ch["status"] == "generated" and ch["piece_ids"] == sl[keep]["piece_ids"]
    recs = [r for r in items_of(out) if r["meta"]["source_doc_id"] == "man-1"]
    assert len(recs) == 1
    ms = measures(out)
    led = ms["qagen.ledger"]
    assert led["in"] == led["out"] + sum(led["dropped"].values())
    cl = ms["qagen.chunk_ledger"]
    assert cl["in"] == cl["out"] + sum(cl["dropped"].values())
    assert postcheck_all(out) == ([], [])
    # 음성 대조 — 조각 줄의 상태를 자리와 다르게 꾸미면 postcheck 가 잡음
    d, _, lines, _ = units_of(out)
    next(ln for ln in lines if ln["kind"] == "unit" and ln["unit_id"].startswith("man-1"))[
        "status"
    ] = "check_failed"
    F.write_sharded(d / "units", lines)
    assert "units.fields" in {x.item for x in CK.postcheck(d, out=out)}


def test_skips_held_short_generated_input_out_of_scope_no_slot(tmp_path):
    rows = [
        T.chunk_row("prec-ok", 1, T.PREC_TEXT),
        T.chunk_row("prec-held", 1, T.PREC_TEXT),
        T.chunk_row("prec-short", 1, "짧다. " * 5, short=True),
        T.chunk_row("prec-gen", 1, T.PREC_TEXT, origin="llm_permitted"),
        T.chunk_row("adm-1", 1, T.LAW_TEXT, source="admrul", stratum="admrule", kind="admrule"),
        T.chunk_row(
            "prec-none", 1, "# 제목\n\n" + "아무 숫자도 주체도 없는 평범한 설명 글이다 " * 12
        ),
        T.chunk_row("unmapped", 1, T.PREC_TEXT, stratum=None, source="mystery"),
    ]
    out, rc, _, log, _ = go(
        tmp_path, rows=rows, held=["prec-held"], forms={"precedent": ["truefalse"], "admrule": None}
    )
    assert rc == 0, log
    st = {ln["unit_id"].split("#")[0]: (ln["status"], ln["reasons"]) for ln in chunks_of_lines(out)}
    assert st["prec-held"] == ("skipped", ["held_out"])
    assert st["prec-short"] == ("skipped", ["short"])
    assert st["prec-gen"] == ("skipped", ["generated_input"])
    assert st["adm-1"] == ("skipped", ["out_of_scope"]), "forms 가 null 인 갈래"
    assert st["unmapped"] == ("skipped", ["out_of_scope"])
    assert st["prec-none"] == ("skipped", ["no_slot"]), "후보가 없으면 no_slot"
    assert st["prec-ok"][0] == "generated"
    ms = measures(out)
    assert ms["qagen.chunk_ledger"]["dropped"]["skipped_held_out"] == 1
    assert ms["qagen.status"]["skipped"]["no_slot"] == 1
    assert not [r for r in items_of(out) if r["meta"]["source_doc_id"] == "prec-held"]
    assert ms["qagen.held_out_overlap_total"] == 0
    assert postcheck_all(out) == ([], [])


# ───────────────────────────── QG-09 평가 같음 ─────────────────────────────


def test_eval_same_question_is_c1_failure_and_overlap_total_stays_zero(tmp_path):
    out0, rc, _, log, _ = go(tmp_path / "a", forms=ONE_FORM)
    assert rc == 0, log
    q = next(
        r["meta"]["qa"]["question"]
        for r in items_of(out0)
        if r["meta"]["source"] == "police_manual_md"
    )
    out, rc, _, log, _ = go(tmp_path / "b", forms=ONE_FORM, questions=[q])
    assert rc == 0, log
    assert q not in {r["meta"]["qa"]["question"] for r in items_of(out)}
    f = [fl for s in slots_of(out) for a in s["attempts"] for fl in a.get("c1_failed", [])]
    assert any(x["check"] == "qg.eval_match" for x in f)
    ms = measures(out)
    assert ms["qagen.eval"]["match_dropped"] >= 1 and ms["qagen.held_out_overlap_total"] == 0
    assert postcheck_all(out) == ([], [])


# ───────────────────────────── 재개 · 재사용 · 전송 오류 · 비밀 ─────────────────────────────


def test_kill_and_resume_resends_nothing_that_finished(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    params = T.params(c, r, b, forms=ONE_FORM)
    rc, _, _ = T.run(
        "generate", params, out, tmp_path / "r1", outputs=OUTPUTS, knobs={"die_after_sent": 8}
    )
    assert rc != 0 and not (out / "qagen").exists(), "죽은 실행은 산출물을 남기지 않음"
    parts = list((out / "_partial").glob("*/calls/*.json"))
    assert len(parts) == 8, "끝난 호출 8 개는 디스크에 있음"
    rc, st, log = T.run("generate", params, out, tmp_path / "r2", outputs=OUTPUTS, knobs={})
    assert rc == 0, log
    calls = measures(out)["qagen.calls"]
    assert calls["cached_partial"] == 8
    assert calls["sent"] == sum(calls[k] for k in ("gen", "judge", "roundtrip", "probe")) - 8
    assert postcheck_all(out) == ([], [])
    assert not (out / "_partial").exists() or not list((out / "_partial").iterdir())


def test_reuse_replays_all_calls_with_engine_dead_and_same_content_files(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    base = T.params(c, r, b, forms=ONE_FORM)
    rc, _, log = T.run("generate", base, out, tmp_path / "r1", outputs=OUTPUTS)
    assert rc == 0, log
    ua = units_dir(out)
    rc, st, log = T.run(
        "generate",
        {**base, "reuse": T.ref_of(out, ua)},
        out,
        tmp_path / "r2",
        outputs={"items": "qa-b", "units": "qa-b-units"},
        knobs={"die_after_sent": 0},
    )
    assert rc == 0, log  # 엔진이 첫 호출에서 죽는데도 끝남 — 보낸 호출 0
    ub = units_dir(out, "qa-b-units")
    cs = measures(out, "qa-b-units")["qagen.calls"]
    assert cs["sent"] == 0 and cs["cached_reuse"] > 0
    for sub in ("calls", "units"):
        assert [p.read_bytes() for p in sorted((ua / sub).glob("*.zst"))] == [
            p.read_bytes() for p in sorted((ub / sub).glob("*.zst"))
        ], f"{sub} 바이트가 같음(에이전트 궤적이 캐시 재생으로 같음)"
    ia, ib = items_dir(out), items_dir(out, "qa-b")
    assert [p.read_bytes() for p in sorted((ia / "records").glob("*.zst"))] == [
        p.read_bytes() for p in sorted((ib / "records").glob("*.zst"))
    ]
    # 같은 파라미터 다시 → 같은 산출(캐시)
    rc, st, _ = T.run(
        "generate", base, out, tmp_path / "r3", outputs=OUTPUTS, knobs={"die_after_sent": 0}
    )
    assert rc == 0 and st["cached"] == {"items": True, "units": True}


def test_same_inputs_twice_give_same_items_bytes(tmp_path):
    a, rc, _, log, _ = go(tmp_path / "a", forms=ONE_FORM)
    b, rc2, _, log2, _ = go(tmp_path / "b", forms=ONE_FORM)
    assert rc == 0 and rc2 == 0, log + log2
    for sub in ("records",):
        assert [p.read_bytes() for p in sorted((items_dir(a) / sub).glob("*.zst"))] == [
            p.read_bytes() for p in sorted((items_dir(b) / sub).glob("*.zst"))
        ], "fake 엔진 두 번 = 같은 산출(코드가 고르는 몫은 결정적)"


def test_transport_failure_isolates_slots_of_one_chunk_and_run_completes(tmp_path):
    out, rc, st, log, _ = go(
        tmp_path, n=3, forms=ONE_FORM, knobs={"transport": {"prec-1": "transport"}}
    )
    assert rc == 0 and st["state"] == "completed", log
    lines = units_of(out)[2]
    by = {ln["unit_id"].split("#")[0]: ln for ln in lines if ln["kind"] == "unit"}
    assert by["prec-1"]["status"] == "gen_failed" and by["prec-0"]["status"] == "generated"
    sl = [s for s in lines if s["kind"] == "slot" and s["chunk_id"].startswith("prec-1")]
    assert sl and all(s["status"] == "gen_failed" and s["reasons"] == ["transport"] for s in sl)
    ms = measures(out)
    assert ms["qagen.slot_status"]["gen_failed"]["transport"] == len(sl)
    assert ms["qagen.ledger"]["dropped"]["gen_failed"] == len(sl)
    assert not [r for r in items_of(out) if r["meta"]["source_doc_id"] == "prec-1"]
    assert postcheck_all(out) == ([], [])
    out2, rc, _, log, _ = go(
        tmp_path / "b", forms=ONE_FORM, knobs={"transport": {"prec-1": "auth"}}
    )
    assert rc == 2 and not (out2 / "qagen").exists()


def test_no_secrets_in_outputs_and_negative_control(tmp_path):
    out, rc, _, log, _ = go(
        tmp_path, n=1, forms=ONE_FORM, env={"PMODEL_KEY_FAKE": "sk-fake-secret-value-123456"}
    )
    assert rc == 0, log
    for p in units_dir(out).rglob("*.zst"):
        assert b"sk-fake-secret" not in _decode(p)
    d, _, _, calls = units_of(out)
    calls[0]["request"]["headers"] = {
        "Authorization": "Bearer abcdefghijklmnop"
    }  # 키를 호출 기록 머리에 남긴 대역
    F.write_sharded(d / "calls", calls)
    assert "gen.no_secrets" in {x.item for x in CK.postcheck(d, out=out)}


def test_no_secrets_ignores_english_reasoning_words(tmp_path):
    """gc-12 — 판정 모델의 영어 추론 「bearer securities」(2026-11-18 논문 시범 실패)는 안 잡고, 숫자 섞인 토큰을 단 Bearer 는 잡는다."""
    out, rc, _, log, _ = go(tmp_path, n=1, forms=ONE_FORM)
    assert rc == 0, log
    d, _, _, calls = units_of(out)
    calls[0]["response"]["reasoning_note"] = (
        "(What is commonly distributed in the form of registered or bearer securities?)"
    )
    F.write_sharded(d / "calls", calls)
    assert "gen.no_secrets" not in {x.item for x in CK.postcheck(d, out=out)}
    calls[0]["response"]["reasoning_note"] = "Bearer sk-proj-AbCd1234EfGh5678"
    F.write_sharded(d / "calls", calls)
    assert "gen.no_secrets" in {x.item for x in CK.postcheck(d, out=out)}


def test_reuse_must_be_same_model_and_same_tool(tmp_path):
    out, rc, _, log, (c, r, b) = go(tmp_path, n=1, forms=ONE_FORM)
    assert rc == 0, log
    other = T.params(
        c,
        r,
        b,
        forms=ONE_FORM,
        model=T.model("fake-b"),
        reuse=T.ref_of(out, units_dir(out)),
    )
    rc, st, log = T.run(
        "generate", other, out, tmp_path / "rb", outputs={"items": "x", "units": "x-units"}
    )
    assert rc == 2 and "reuse.same_model" in json.dumps(st["failures"]), log


# ───────────────────────────── 시작 전 검사 ─────────────────────────────


def test_precheck_rejections(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    base = T.params(c, r, b)

    def err(**over):
        p = {**base, **over}
        rc, st, log = T.run("generate", p, out, tmp_path / "rp", outputs=OUTPUTS)
        return (
            rc,
            (st or {}).get("error_type"),
            json.dumps((st or {}).get("failures"), ensure_ascii=False),
        )

    assert err(agent_max_model_calls=None)[:2] == (2, "params_undecided")
    assert err(judge_max_model_calls=None)[:2] == (2, "params_undecided")
    assert err(self_check_tool=None)[:2] == (2, "params_undecided")
    assert err(sampling={"other": base["sampling"]["fake-a"]})[:2] == (2, "params_undecided")
    rc, et, fl = err(open_slots=["police_statute_qa"])
    assert (rc, et) == (2, "forms_not_open") and "scope.open_slot" in fl
    rc, et, fl = err(purpose="bench")
    assert (rc, et) == (2, "param_value_not_implemented")
    # 엔진 gc-11 — scope = all 구현: 생성 모델 라이선스가 학습 허용 목록(기본 빈 목록) 밖이면 시작 전 거부
    rc, et, fl = err(scope="all")
    assert (rc, et) == (2, "generator_license_denied") and "generator.license_allowed" in fl
    assert err(scope="all", training_licenses=["Apache-2.0"])[1] != "generator_license_denied"
    assert err(forms={"law": ["not_a_form"]})[:2] == (2, "param_invalid")
    assert err(forms={"nowhere": ["truefalse"]})[:2] == (2, "param_invalid")
    assert err(unknown_key=1)[:2] == (2, "param_invalid")
    assert err(model={**T.model(), "extra": 1})[:2] == (2, "param_invalid"), (
        "중첩까지 extra = forbid"
    )
    assert err(qa_rules={"unknown": True})[:2] == (2, "param_invalid")
    assert err(audits=[])[:2] == (2, "param_invalid"), "감사 입력은 이 도구가 안 받음"
    assert err()[:2] == (0, None) or err()[0] == 0


def test_endpoint_prechecks_without_network(tmp_path, monkeypatch):
    from pmodel_qagen import checks as ck

    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    p = T.params(c, r, b, engine="openai_http")
    monkeypatch.delenv("PMODEL_ENDPOINT", raising=False)
    f = ck.precheck("generate", p, out)
    assert "endpoint.declared" in {x.item for x in f}
    monkeypatch.setenv(
        "PMODEL_ENDPOINT",
        json.dumps(
            {
                "url": "http://endpoint.invalid:8000/v1",
                "key_env": "PMODEL_KEY_T",
                "model": "served-x",
                "max_len": 8192,
            }
        ),
    )
    monkeypatch.delenv("PMODEL_KEY_T", raising=False)
    f = ck.precheck("generate", p, out)
    assert "endpoint.key_present" in {x.item for x in f}
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy:3128")
    monkeypatch.setenv("PMODEL_KEY_T", "k-1234567")
    f = ck.precheck("generate", p, out)
    assert "network.endpoint_only" in {x.item for x in f}


def test_skill_version_must_be_bumped_when_body_changes(tmp_path, monkeypatch):
    out, rc, _, log, _ = go(tmp_path, n=1, forms=ONE_FORM)
    assert rc == 0, log
    from pmodel_qagen import checks as ck

    base = U.SKILLS_DIR
    work = tmp_path / "skills"
    import shutil

    shutil.copytree(base, work)
    f = work / "qg-base" / "SKILL.md"
    f.write_text(f.read_text(encoding="utf-8") + "\n- 새 항목\n", encoding="utf-8")
    monkeypatch.setattr(U, "SKILLS_DIR", work)
    found = ck.skills_findings(out)
    assert "skills.version_bumped" in {x.item for x in found}
    f.write_text(
        f.read_text(encoding="utf-8").replace("version: 7", "version: 8", 1), encoding="utf-8"
    )
    assert "skills.version_bumped" not in {x.item for x in ck.skills_findings(out)}


# ───────────────────────────── 용도 · compare 연결 ─────────────────────────────


def test_purpose_recorded_in_records_and_ledger(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=1, forms=ONE_FORM)
    assert rc == 0, log
    assert {r["meta"]["gen"]["purpose"] for r in items_of(out)} == {"cpt"}
    assert units_of(out)[1]["purpose"] == "cpt"


def test_rephrase_compare_reads_qagen_ledgers_without_double_counting(tmp_path):
    """compare 는 rephrase 도구의 명령이고 단위 장부(generation_units)만 읽으므로 qagen 장부도 받음 — 조각 층 줄을 같이 세지 않는지(이중 셈)."""
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    refs = []
    for name in ("fake-a", "fake-b"):
        p = T.params(c, r, b, forms=ONE_FORM, model=T.model(name))
        rc, _, log = T.run(
            "generate",
            p,
            out,
            tmp_path / name,
            outputs={"items": f"i-{name}", "units": f"u-{name}"},
        )
        assert rc == 0, log
        refs.append(T.ref_of(out, units_dir(out, f"u-{name}")))
    pf = tmp_path / "cmp.json"
    pf.write_text(
        json.dumps({"bundle_version": 1, "params": {"arms": refs}, "outputs": {"report": "cmp"}}),
        encoding="utf-8",
    )
    rp = T.REPO / "tools" / "rephrase" / "src"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env["PYTHONPATH"] = str(rp)
    run_dir = tmp_path / "cmp-run"
    run_dir.mkdir()
    pr = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_rephrase",
            "compare",
            "--params",
            str(pf),
            "--out",
            str(out),
            "--run-dir",
            str(run_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
        env=env,
        cwd=T.REPO,
    )
    assert pr.returncode == 0, pr.stdout + pr.stderr
    rep = sorted((out / "rephrase" / "cmp").glob("*/compare.json"))[-1]
    doc = json.loads(rep.read_text())
    rows = {x["model"]: x for x in doc["rows"]}
    n_slots = (
        len(slots_of(out))
        if False
        else len([ln for ln in T.rows(units_dir(out, "u-fake-a"), "units") if ln["kind"] == "slot"])
    )
    assert set(rows) == {"fake-a", "fake-b"} and all(x["tool"] == "qagen" for x in rows.values())
    assert all(x["n_units"] == n_slots for x in rows.values()), (
        "비교 단위는 문항 자리(조각 줄을 이중으로 세지 않음)"
    )
    assert rows["fake-a"]["metrics"]["c1_pass_first"]["n"] == n_slots
    assert doc["diff"] and all(d["tool"] == "qagen" for d in doc["diff"])


# ───────────────────────────── 보강: 표본 실행 · 단일 호출 · 자기 점검 · 처음부터 다시 셈 ─────────────────────────────


def test_limit_sample_run_and_single_call_harness(tmp_path):
    out, rc, st, log, _ = go(tmp_path / "a", n=3, forms=ONE_FORM, limit=2)
    assert rc == 0, log
    ms = measures(out)
    assert ms["qagen.sample"]["units_taken"] == 2 and ms["qagen.sample"]["units_in"] == 5
    assert len(chunks_of_lines(out)) == 2 and postcheck_all(out) == ([], [])
    out2, rc, _, log, _ = go(tmp_path / "b", forms=ONE_FORM, harness="single_call")
    assert rc == 0, log
    gen = [c for c in units_of(out2)[3] if c["cell"] == "gen"]
    assert gen and all(c["request"]["tools"] is None for c in gen), (
        "대조 꼴 — 생성 칸에 도구 없음(판정은 언제나 에이전트)"
    )
    assert items_of(out2) and postcheck_all(out2) == ([], [])


def test_self_check_tool_runs_inside_the_generation_cell(tmp_path):
    out, rc, _, log, _ = go(
        tmp_path, forms={"manual": ["value_question"]}, knobs={"gen": "tool_use"}
    )
    assert rc == 0, log
    ln = next(s for s in slots_of(out) if s["form"] == "value_question")
    assert (
        ln["status"] == "generated"
        and len(ln["attempts"]) == 1
        and len(ln["attempts"][0]["call_keys"]) == 3
    )
    assert measures(out)["qagen.self_check_calls"]["max"] == 1, (
        "자기 점검은 재시도(attempt)로 세지 않음"
    )
    out2, rc, _, log, _ = go(
        tmp_path / "off",
        forms={"manual": ["value_question"]},
        knobs={"gen": "tool_use"},
        self_check_tool=False,
    )
    assert rc == 0, log
    names = {
        t["function"]["name"]
        for c in units_of(out2)[3]
        if c["cell"] == "gen"
        for t in c["request"]["tools"]
    }
    assert "check_question" not in names, "Q2-162 로 끄면 도구가 빠짐"


def test_retry_feedback_and_check_tool_speak_plain_korean_and_prompt_has_blank_sentence(tmp_path):
    """판 2.3 — 재시도 2번째 호출의 사용자 메시지에 지난 글 + 쉬운 말 문제(검사 id 없음)가 들어가고, 첫 호출에는 빈칸 문장이 있음. 자기 점검 도구의 응답도 쉬운 말."""
    out, rc, _, log, _ = go(
        tmp_path, forms={"manual": ["value_question"]}, knobs={"gen": ["context", "faithful"]}
    )
    assert rc == 0, log
    _, _, _, calls = units_of(out)
    ln = next(s for s in slots_of(out) if s["form"] == "value_question")
    mine = [c for c in calls if c["cell"] == "gen" and c["unit_id"] == ln["id"]]
    first = next(c for c in mine if c["attempt"] == 0)["request"]["messages"][1]["content"]
    assert "<빈칸 문장>" in first and "〔?〕" in first and "[재시도 피드백]" not in first
    second = next(c for c in mine if c["attempt"] == 1)["request"]["messages"][1]["content"]
    assert "[재시도 피드백]" in second and "지난 시도의 질문" in second
    assert "주어진 글을 가리키는 말" in second, "문맥 귀속 문제를 쉬운 말로"
    assert "qg.no_context_attribution" not in second and "탈락했습니다" in second
    # 음성 대조 — 도구 응답에는 옛 꼴(검사 id 목록)이 더 이상 없음
    out2, rc, _, log, _ = go(
        tmp_path / "tool", forms={"manual": ["value_question"]}, knobs={"gen": "tool_use"}
    )
    assert rc == 0, log
    tool_msgs = [
        m["content"]
        for c in units_of(out2)[3]
        if c["cell"] == "gen"
        for m in c["request"]["messages"]
        if m.get("role") == "tool" and '"passed"' in str(m.get("content"))
    ]
    assert tool_msgs, "자기 점검 도구 응답이 호출 기록에 있음"
    for m in tool_msgs:
        body = json.loads(m)
        assert set(body) >= {"passed", "problems", "next"} and "failed" not in body
        assert "qg." not in m


def test_postcheck_reruns_c1_from_scratch_on_a_forged_question(tmp_path):
    out, rc, _, log, _ = go(tmp_path, forms={"manual": ["value_question"]})
    assert rc == 0, log
    d = items_dir(out)
    recs = items_of(out)
    q = "이 글에 따르면 " + recs[0]["meta"]["qa"]["question"]
    recs[0]["meta"]["qa"]["question"] = q
    recs[0]["messages"][0]["content"] = q
    F.write_sharded(d / "records", recs)
    assert "qg.recheck" in {x.item for x in CK.postcheck(d, out=out)}, (
        "문맥 귀속 표현이 든 레코드를 처음부터 다시 돌려 잡음"
    )


def test_checker_only_change_resends_no_attempt0_call_and_dev_postcheck_command(tmp_path):
    """GN-01: 검사 기준만 바꾼 재실행은 생성 호출을 다시 보내지 않음(검사기 판은 call_key 밖 — boundary_terms·reject_swap_value 는 문항 자리 배정에 들어 검사 기준만의 변경이 아니라 쓰지 않음). + 개발 명령 postcheck 가 산출물 단독 재검사."""
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    base = T.params(c, r, b, forms=ONE_FORM)
    rc, _, log = T.run("generate", base, out, tmp_path / "r1", outputs=OUTPUTS)
    assert rc == 0, log
    p2 = {
        **base,
        "reuse": T.ref_of(out, units_dir(out)),
        "fact_checks": ["numbers"],
        "qa_rules": {"forbid_metadata_questions": False},
    }
    rc, _, log = T.run(
        "generate",
        p2,
        out,
        tmp_path / "r2",
        outputs={"items": "qa-c", "units": "qa-c-units"},
        knobs={"die_after_sent": 0},
    )
    assert rc == 0, log
    cs = measures(out, "qa-c-units")["qagen.calls"]
    assert cs["sent"] == 0 and cs["cached_reuse"] > 0
    ms = measures(out)
    assert ms["qagen.eval"]["index"] is None, "GN-05: 평가 색인이 없으면 null(0 이 아님)"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env["PYTHONPATH"] = str(T.SRC)
    pr = subprocess.run(
        [sys.executable, "-m", "pmodel_qagen", "postcheck", str(items_dir(out)), "--out", str(out)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
        cwd=T.REPO,
    )
    assert pr.returncode == 0 and "postcheck 통과" in pr.stdout, pr.stdout + pr.stderr


def test_transport_error_in_roundtrip_or_judge_cell_drops_only_that_slot_as_incomplete(tmp_path):
    """2차 칸(왕복·판정)의 전송 결함은 run 을 세우지 않고 그 자리만 c2.judge_incomplete 로 — 판정 못 한 것을 통과시키지 않음."""
    out, rc, st, log, _ = go(
        tmp_path,
        forms={"manual": ["value_question"], "precedent": ["truefalse"]},
        knobs={"transport": {"man-1": "transport_after_gen"}},
    )
    assert rc == 0 and st["state"] == "completed", log
    man = [s for s in slots_of(out) if s["chunk_id"].startswith("man-1")]
    assert man and all(
        s["status"] == "check_failed"
        and s["stage"] == "c2"
        and s["c2"]["outcome"] == "c2.judge_incomplete"
        for s in man
    )
    assert [r for r in items_of(out) if r["meta"]["source_doc_id"].startswith("prec")], (
        "다른 조각은 그대로"
    )
    assert not [r for r in items_of(out) if r["meta"]["source_doc_id"] == "man-1"]
    assert postcheck_all(out) == ([], [])
