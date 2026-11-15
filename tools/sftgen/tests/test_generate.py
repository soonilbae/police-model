# SPDX-License-Identifier: Apache-2.0
"""가짜 끝점 종단 시험(계약 §15.2 ① — 원격 0): 단위 장부 두 층·레코드 꼴·postcheck 전부 통과 · 망친 응답이 판정에 걸림 · 경계(보존·차단목록·근접) · precheck 거부 · replay 재생.
smoke 겸용(계약 §14 [smoke] max_seconds = 30 — 첫 시험이 한 번의 fake 실행)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import sftgen_testlib as L
from pmodel_sftgen import checks as CK


def _run(tmp: Path, *, held=(), questions=(), near_texts=(), knobs=None, **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    ch, reg, blk, near = L.standard_inputs(
        out, held=held, questions=questions, near_texts=near_texts
    )
    p = L.params(ch, reg, blk, near, **over)
    rc, st, log = L.run("generate", p, out, tmp / "run", knobs=knobs)
    return out, p, rc, st, log


def _arts(out: Path):
    d = L.art_dir(out, "sftgen", "sftgen-pilot")
    u = L.art_dir(out, "sftgen", "sftgen-pilot-units")
    return (
        d,
        u,
        L.rows(d, "records"),
        L.rows(u, "units"),
        json.loads((d / "measures.json").read_text(encoding="utf-8")),
    )


def test_smoke_fake_end_to_end(tmp_path):
    t0 = time.monotonic()
    out, p, rc, st, log = _run(tmp_path, max_items_per_chunk=6)
    assert rc == 0, log[-3000:]
    assert time.monotonic() - t0 < 30, "smoke 상한 30초"
    d, u, recs, lines, ms = _arts(out)
    assert recs, "채택 레코드가 있어야 함"
    for r in recs:
        assert [m["role"] for m in r["messages"]] == ["user", "assistant"]
        assert r["meta"]["qa"] == {
            "question": r["messages"][0]["content"],
            "answer": r["messages"][1]["content"],
        }
        assert (
            r["meta"]["context"]["mode"] == "none"
            and r["meta"]["gen"]["judge"]["outcome"] == "pass"
        )
        assert r["id"].startswith(f"sftgen.{r['meta']['gen']['form']}:")
        assert r["meta"]["task"]["share_tags"] in (["sftgen_law"], ["sftgen_manual"])
    kinds = {ln["kind"] for ln in lines}
    assert kinds == {"unit", "slot"}, "장부 두 층(조각 줄·자리 줄)"
    skipped = {
        ln["unit_id"]: ln["reasons"][0]
        for ln in lines
        if ln["kind"] == "unit" and ln["status"] == "skipped"
    }
    assert skipped == {
        "law:2#kdeadbeef-00001": "ministry",
        "prec:1#kdeadbeef-00001": "out_of_scope",
    }
    assert ms["sftgen.ledger"]["in"] == sum(1 for ln in lines if ln["kind"] == "slot")
    assert ms["sftgen.held_out_overlap_total"] == 0
    probe = ms["sftgen.judge_probe"]
    assert probe and probe["n"] >= 1 and probe["caught"] >= 1, "망친 응답이 판정에 걸려야 함"
    # 판정 몸통에 질문이 들어감(엔진 gc-9 — 앞 단계 글이 판정·망침 칸 자리로)
    calls = L.rows(u, "calls")
    jb = [c for c in calls if c["cell"] in ("judge", "probe") and c["turn"] == 0 and c["unit_id"]]
    assert jb and all("<질문>\n" in c["request"]["messages"][-1]["content"] for c in jb)
    assert {c["cell"] for c in calls} >= {"gen.question", "gen.answer", "judge", "probe"}
    # 단독 postcheck 도 통과(자기 인증 아님 — 입력에서 다시 계산)
    assert CK.postcheck(d, out=out) == [] and CK.postcheck(u, out=out) == []


def test_limit_takes_planned_slots_spread_over_strata(tmp_path):
    out, p, rc, st, log = _run(tmp_path, limit=3)
    assert rc == 0, log[-3000:]
    _d, _u, _recs, lines, ms = _arts(out)
    slots = [ln for ln in lines if ln["kind"] == "slot"]
    assert len(slots) == 3 and {ln["stratum"] for ln in slots} == {"law", "manual"}
    assert ms["sftgen.sample"]["limit"] == 3


def test_boundaries_held_out_blocklist_near(tmp_path):
    q_law = "「경찰관 직무집행법」에서 말하는 보호조치의 뜻은 무엇입니까?"
    out, p, rc, st, log = _run(
        tmp_path,
        held=["md:man-1"],
        questions=[q_law],
        near_texts=["「경찰관 직무집행법」에 따른 처리 절차는 어떤 순서로 진행됩니까?"],
        max_items_per_chunk=6,
    )
    assert rc == 0, log[-3000:]
    _d, _u, recs, lines, ms = _arts(out)
    units = {ln["unit_id"]: ln for ln in lines}
    assert units["md:man-1#kdeadbeef-00001"]["reasons"] == ["held_out"]
    reasons = [
        r
        for ln in lines
        if ln["kind"] == "slot"
        for a in ln["attempts"]
        for r in [f["check"] for f in a.get("c1_failed", [])]
    ]
    assert "sg.eval_match" in reasons, "차단목록과 같은 질문은 1차 탈락"
    assert all(r["meta"]["qa"]["question"] != q_law for r in recs)
    assert ms["sftgen.held_out_overlap_total"] == 0


def test_question_side_judge_fail_is_not_rewritten(tmp_path):
    out, p, rc, st, log = _run(tmp_path, c2_retry=True, knobs={"judge": "fail_question"})
    assert rc == 0, log[-3000:]
    _d, _u, recs, lines, _ms = _arts(out)
    slots = [ln for ln in lines if ln["kind"] == "slot"]
    assert not recs and all(ln["stage"] == "c2" for ln in slots)
    assert all(not any(a.get("retry_trigger") == "c2" for a in ln["attempts"]) for ln in slots), (
        "질문 쪽 이유는 고쳐 쓰지 않음"
    )


def test_answer_side_judge_fail_is_rewritten_once(tmp_path):
    out, p, rc, st, log = _run(tmp_path, c2_retry=True, knobs={"judge": ["fail", "pass"]})
    assert rc == 0, log[-3000:]
    _d, _u, recs, lines, _ms = _arts(out)
    slots = [ln for ln in lines if ln["kind"] == "slot"]
    assert recs and any(any(a.get("retry_trigger") == "c2" for a in ln["attempts"]) for ln in slots)


def test_answer_c1_new_value_fails_and_step_is_recorded(tmp_path):
    out, p, rc, st, log = _run(tmp_path, knobs={"gen": "a:new_value"})
    assert rc == 0, log[-3000:]
    _d, _u, recs, lines, _ms = _arts(out)
    slots = [ln for ln in lines if ln["kind"] == "slot"]
    assert not recs
    assert all(ln["step"] == "answer" and "sg.a_no_new_values" in ln["reasons"] for ln in slots)
    assert all({a["step"] for a in ln["attempts"]} == {"question", "answer"} for ln in slots)


def _pre(tmp: Path, mutate=None, **over):
    out = tmp / "out"
    out.mkdir(parents=True, exist_ok=True)
    ch, reg, blk, near = L.standard_inputs(out)
    if mutate:
        reg, blk, near = mutate(out, reg, blk, near)
    p = L.params(ch, reg, blk, near, **over)
    rc, _st, log = L.run("generate", p, out, tmp / "run", extra=["--precheck-only"])
    pj = tmp / "run" / "precheck.json"
    return rc, (json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else None), log


def test_precheck_rejects_share_tags_harness_and_unaccepted(tmp_path):
    rc, st, log = _pre(
        tmp_path,
        share_tags_known=["sftgen_law"],
        harness="agent",
        eval_index=None,
        agent_max_model_calls=3,
    )
    assert rc != 0
    text = json.dumps(st, ensure_ascii=False) + log
    assert "share_tag_unknown" in text and "params.share_tags_known" in text
    assert "params.not_accepted" in text and "agent_max_model_calls" in text
    assert "harness 는 single_call 만" in text


def test_precheck_rejects_near_rules_registry_version_and_sealed_mix(tmp_path):
    def mutate(out, reg, blk, near):
        reg2 = L.make_registry(out, version="v0", params={"fixture": "other-run"})
        near2 = L.make_near_index(out, [], rules={**L.NH.RULES, "bands": 20})
        return reg2, blk, near2

    rc, st, log = _pre(tmp_path, mutate=mutate)
    assert rc != 0
    text = json.dumps(st, ensure_ascii=False) + log
    assert (
        "inputs.near_rules_known" in text
        and "registry.version" in text
        and "inputs.sealed_same_run" in text
    )


def test_replay_reproduces_with_zero_sent(tmp_path):
    out, p, rc, st, log = _run(tmp_path, max_items_per_chunk=6)
    assert rc == 0, log[-3000:]
    d, u, recs, _lines, _ms = _arts(out)
    reuse = L.ref_of(out, u)
    p2 = {**p, "engine": "replay", "reuse": reuse}
    rc2, st2, log2 = L.run("generate", p2, out, tmp_path / "run2")
    assert rc2 == 0, log2[-3000:]
    d2 = Path(out) / st2["items"]
    recs2 = L.rows(d2, "records")
    assert [r["messages"] for r in recs2] == [r["messages"] for r in recs]
    ms2 = json.loads((d2 / "measures.json").read_text(encoding="utf-8"))
    assert ms2["sftgen.calls"]["sent"] == 0
