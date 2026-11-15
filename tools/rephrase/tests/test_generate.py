# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험은 몽키패치·환경 변수 설정 뒤에 모듈을 불러야 하는 곳에서 지역 import 를 씀
"""rephrase generate 종단 시험 — envs/gen-agent 에서 fake 엔진으로(네트워크·실제 끝점 없음).

GN-02/04(재개·재사용) · GN-06(상태 기계) · GN-07(비밀) · GN-09(정리) · GN-10(단일 모델) · GN-11(생각 샘) · GN-12(인용) · GN-13(use) · GN-14(판정 에이전트) ·
RP-01~08. 음성 대조는 시험마다 「대역(몽키패치·장부 변조)」로 일부러 망가뜨려 postcheck·검사가 잡는지 본다."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import rephrase_testlib as T
from pmodel_rephrase import _frame as F
from pmodel_rephrase import checks as CK
from pmodel_rephrase import gencore as G
from pmodel_rephrase import rpreq as RQ
from pmodel_rephrase import units as U
from pmodel_rephrase._vendor.pmodel_gen import factcheck as FC

OUTPUTS = {"pieces": "rephrase-pilot", "units": "rephrase-pilot-units"}


def go(tmp, *, n=3, knobs=None, held=(), questions=(), env=None, rows=None, **over):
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
        outputs=OUTPUTS,
        knobs=knobs,
        env=env,
    )
    return out, rc, st, log, (c, r, b)


def units_of(out):
    d = T.art_dir(out, "rephrase", "rephrase-pilot-units")
    return d, json.loads((d / "units.json").read_text()), T.rows(d, "units"), T.rows(d, "calls")


def measures(out, name="rephrase-pilot-units"):
    return json.loads((T.art_dir(out, "rephrase", name) / "measures.json").read_text())


def postcheck_all(out):
    p = T.art_dir(out, "rephrase", "rephrase-pilot")
    u = T.art_dir(out, "rephrase", "rephrase-pilot-units")
    return CK.postcheck(p, out=out), CK.postcheck(u, out=out)


# ───────────────────────────── 기본 흐름 ─────────────────────────────


def test_happy_path_records_everything_and_postchecks_pass(tmp_path):
    out, rc, st, log, _ = go(tmp_path)
    assert rc == 0, log
    assert st["cached"] == {"pieces": False, "units": False}
    assert postcheck_all(out) == ([], [])
    d, uj, lines, calls = units_of(out)
    assert [ln["status"] for ln in lines] == ["generated"] * 3
    pieces = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")
    g = pieces[0]["metadata"]["gen"]
    # GN-03 / GN-13: 모델·하네스·skill 판·프롬프트 판·unit_key, use = pilot_only
    assert (
        g["generator"]["name"] == "fake-a"
        and g["use"] == "pilot_only"
        and g["harness"]["kind"] == "agent"
    )
    assert (
        g["harness"]["version"] == "own-1"
        and g["unit_key"].startswith("sha256:")
        and g["prompt"]["id"] == "rp-6"
    )
    # rp-base 는 판 7(판 2.12 — 한정어·끝맺음 12번, 판 6 은 판 2.11 다양성), 문체 skill 은 판 3(구조 요약 5)·원천 skill 은 판 2
    assert [s["name"] for s in g["skills"]][:2] == ["rp-base", "rp-src-precedent"] and all(
        s["version"]
        == {
            "rp-base": 7,
            "rp-style-structured-summary": 5,
            "rp-style-explanatory": 4,
            "rp-style-plain-language": 4,
            "rp-law-quoted-explain": 7,
        }.get(s["name"], 2)
        for s in g["skills"]
    )
    assert {t["name"] for t in g["tools"]} == {"read_neighbor", "check_draft"}
    assert (
        pieces[0]["metadata"]["origin_method"] == "llm_permitted"
        and pieces[0]["metadata"]["origin_model"] == "fake-a"
    )
    ms = measures(out)
    assert ms["rephrase.models_used"] == 1 and ms["rephrase.held_out_overlap_total"] == 0
    assert ms["rephrase.c1_pass_first"]["rate"] == 1.0 and ms["rephrase.calls"]["judge"] >= 3
    assert (
        ms["rephrase.judge_probe"]["sensitivity"] == 1.0
        and ms["rephrase.eval"]["similar_flagged"] is None
    )
    assert ms["rephrase.rule_variant_c2_fail"] is None, "재지 않은 칸은 null(0 이 아님)"
    assert ms["rephrase.ledger"] == {"in": 3, "out": 3, "dropped": {}}
    assert uj["endpoint"]["tool_calls"] is True and uj["model"]["license_allowed"] is False, (
        "허용 목록이 비어 있으면 안/밖 판정은 false 로 기록(파일럿은 막지 않음)"
    )


def test_harness_bound_tools_are_exactly_declared_and_judge_is_isolated(tmp_path):
    out, rc, _, log, _ = go(tmp_path)
    assert rc == 0, log
    _, uj, lines, calls = units_of(out)
    gen = [c for c in calls if c["cell"] == "gen"]
    judge = [c for c in calls if c["cell"] in ("judge", "probe") and c["unit_id"]]
    for c in gen:  # 기본 도구(ls·read_file·write_todos·task …)가 하나도 안 붙음
        assert {t["function"]["name"] for t in c["request"]["tools"]} == {
            "read_neighbor",
            "check_draft",
            "RephraseOut",
        }
        assert c["request"]["tool_choice"] == "required" and c["request"]["extra_body"] == {
            "chat_template_kwargs": {"enable_thinking": False}
        }
    for c in judge:
        # 판 2.14(문장 맞대기 — D2-0486 ①): 판정·망침 칸은 도구 없는 한 번 호출(구조 출력 JudgeOut) + 문장 짝 표
        assert c["request"]["tools"] is None and c["request"]["tool_choice"] is None
        assert c["request"]["response_format"]["json_schema"]["name"] == "JudgeOut"
        umsg = c["request"]["messages"][1]["content"]
        assert "<문장 짝>" in umsg and "짝 1:" in umsg
        assert "<기계 검사>" in umsg and "</기계 검사>" in umsg
        if c["cell"] == "judge":  # 망침 표본은 1차 검사 결과가 없음
            assert "통과:" in umsg and "숫자" in umsg
        else:
            assert "결과가 없습니다" in umsg
        sysmsg = c["request"]["messages"][0]["content"]
        assert (
            "# 판정 공통 지시" in sysmsg
            and "다르게쓰기 공통 지시" not in sysmsg
            and "rp-" not in sysmsg
        ), "판정 호출에 생성 skill 이 섞이지 않음(작성자 가림)"
        assert all(
            "RephraseOut" not in json.dumps(m, ensure_ascii=False) for m in c["request"]["messages"]
        )
        assert c["request"]["sampling"] == {"temperature": 0, "top_p": 1, "max_tokens": 2048}
    assert not any(
        t
        in {
            "ls",
            "read_file",
            "write_file",
            "edit_file",
            "delete",
            "glob",
            "grep",
            "execute",
            "write_todos",
            "task",
        }
        for c in gen + judge
        for t in [x["function"]["name"] for x in c["request"]["tools"] or []]
    )
    # 음성 대조: 생성 대화를 이어 판정하는 대역은 판정 요청에 생성 시스템 프롬프트가 보여 잡힌다
    bad = json.loads(json.dumps(judge[0]))
    bad["request"]["messages"][0]["content"] += "\n# 다르게쓰기 공통 지시"
    assert (
        "다르게쓰기 공통 지시"
        in bad["request"]["messages"][0]["content"]
        != judge[0]["request"]["messages"][0]["content"]
    )


def test_skill_selection_and_order_law_quoted_explain(tmp_path):
    src = {"소관부처명": "경찰청"}
    rows = [
        T.chunk_row("law-1", 1, T.LAW_TEXT, source="law", stratum="law", kind="law_main", src=src)
    ]
    out, rc, _, log, _ = go(tmp_path, rows=rows, knobs={"gen": "quoted"})
    assert rc == 0, log
    _, uj, lines, calls = units_of(out)
    assert lines[0]["status"] == "generated"
    gen = next(c for c in calls if c["cell"] == "gen")
    sysmsg = gen["request"]["messages"][0]["content"]
    assert (
        sysmsg.index("다르게쓰기 공통 지시")
        < sysmsg.index("원천: 법령")
        < sysmsg.index("법령 변종: 조문 인용 + 이어 쓴 풀이")
    )
    assert [s["name"] for s in lines[0]["c2"]["judge_skills"]] == [
        "rj-base",
        "rj-law-verbatim",  # 판 2.13: 법령용 rj-src-law 는 rj-base 와 겹쳐 지움
    ]
    assert "law_full_name" in {t["function"]["name"] for t in gen["request"]["tools"]}
    assert U.gen_skill_names("law", "quoted_explain") == [
        "rp-base",
        "rp-src-law",
        "rp-law-quoted-explain",
    ]
    assert U.gen_skill_names("precedent", "plain_language") == [
        "rp-base",
        "rp-src-precedent",
        "rp-style-plain-language",
    ]
    assert (
        RQ.assign("x#1", 7, legal=True, styles=["plain_language"], audiences=["officer"])[0]
        == "quoted_explain"
    ), "쉬운 말 문체는 법령에 배정하지 않음"
    # 인용 없는 풀이 → rp.law_verbatim 으로 1차 탈락(재시도 1회 뒤에도)
    out2, rc, _, log, _ = go(tmp_path / "b", rows=rows, knobs={"gen": "faithful"})
    assert rc == 0, log
    ln = units_of(out2)[2][0]
    assert (
        ln["status"] == "check_failed"
        and ln["stage"] == "c1"
        and "rp.law_verbatim" in ln["reasons"]
        and len(ln["attempts"]) == 2
    )


# ───────────────────────────── 1차 검사 · 상태 기계 ─────────────────────────────


@pytest.mark.parametrize(
    ("mode", "check"),
    [
        ("drop_number", "rp.numbers"),
        ("swap_boundary", "rp.numbers"),  # 판 2.13: boundary_pairs 는 rp.numbers 의 한 갈래
        ("flip_polarity", "rp.polarity"),
        ("new_entity", "rp.no_new_entities"),
    ],
)
def test_c1_catches_broken_variants_and_retries_exactly_once(tmp_path, mode, check):
    rows = [
        T.chunk_row(
            "prec-9",
            1,
            T.LAW_TEXT.replace("# 경찰관 직무집행법\n\n## 제3조 (불심검문)\n\n", "")
            + " 따라서 제5조에 따른다.",
        )
    ]
    out, rc, _, log, _ = go(tmp_path, rows=rows, knobs={"gen": mode, "judge": "pass"})
    assert rc == 0, log
    ln = units_of(out)[2][0]
    assert ln["status"] == "check_failed" and ln["stage"] == "c1" and len(ln["attempts"]) == 2, (
        "탈락 → 재시도 정확히 1회 → 다시 탈락"
    )
    assert check in ln["reasons"] and ln.get("c2") is None
    assert postcheck_all(out) == ([], [])


def test_state_machine_retry_passes_then_c2_and_c2_fail_has_no_retry(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a", knobs={"gen": ["refuse", "faithful"]})
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    ln = lines[0]
    assert (
        ln["status"] == "generated"
        and len(ln["attempts"]) == 2
        and ln["attempts"][0]["c1_failed"][0]["check"] == "c1.refusal"
    )
    order = [
        (c["attempt"], c["cell"])
        for c in calls
        if c["unit_id"] == ln["unit_id"] and c["cell"] != "probe"
    ]
    assert order[:2] == [(0, "gen"), (1, "gen")] and all(
        cell == "judge" for _, cell in order[2:]
    ), "재시도분도 2차 판정을 거침"
    assert measures(out)["rephrase.retry_recovery"] == {"n": 3, "recovered": 3, "rate": 1.0}
    # 2차 탈락은 재시도 없음
    out2, rc, _, log, _ = go(tmp_path / "b", knobs={"judge": "fail"})
    assert rc == 0, log
    _, _, lines2, calls2 = units_of(out2)
    assert all(
        ln["status"] == "check_failed" and ln["stage"] == "c2" and len(ln["attempts"]) == 1
        for ln in lines2
    )
    assert all(c["attempt"] == 0 for c in calls2)
    # 음성 대조: C2 탈락에도 재시도한 것처럼 장부를 꾸미면 postcheck 가 잡음
    d = T.art_dir(out2, "rephrase", "rephrase-pilot-units")
    lines2[0]["attempts"].append(json.loads(json.dumps(lines2[0]["attempts"][0])))
    F.write_sharded(d / "units", lines2)
    assert any(x.item == "units.fields" for x in CK.postcheck(d, out=out2))


def test_think_leak_truncated_and_call_limit_are_c1_failures_with_one_retry(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a", knobs={"gen": ["think", "faithful"]})
    assert rc == 0, log
    ln = units_of(out)[2][0]
    assert (
        ln["attempts"][0]["c1_failed"][0]["check"] == "c1.think_leak"
        and ln["status"] == "generated"
    )
    out, rc, _, log, _ = go(tmp_path / "b", knobs={"gen": ["length", "faithful"]})
    assert units_of(out)[2][0]["attempts"][0]["c1_failed"][0]["check"] == "c1.truncated"
    out, rc, _, log, _ = go(tmp_path / "c", knobs={"gen": "no_final"})
    ln = units_of(out)[2][0]
    assert (
        ln["status"] == "check_failed"
        # 마지막 호출은 최종 답 도구 강제(판 2.1) — 도구만 부르던 대역은 형식이 깨진 답을 냄
        and "c1.form_parse" in ln["reasons"]
        and len(ln["attempts"]) == 2
    )
    assert len(ln["attempts"][0]["call_keys"]) == 3, "agent_max_model_calls = 3 에서 끊김"
    out, rc, _, log, _ = go(tmp_path / "d", knobs={"gen": ["bad_json", "faithful"]})
    assert units_of(out)[2][0]["attempts"][0]["c1_failed"][0]["check"] == "c1.form_parse"


def test_cleanup_removes_added_annotation_but_keeps_source_footnote(tmp_path):
    foot = "※ 단, 7일 이내에 신고한다."
    rows = [T.chunk_row("prec-1", 1, T.PREC_TEXT + foot + "\n")]
    out, rc, _, log, _ = go(tmp_path / "a", rows=rows, knobs={"gen": "annotate"})
    assert rc == 0, log
    ln = units_of(out)[2][0]
    assert ln["status"] == "generated" and [c["kind"] for c in ln["attempts"][0]["cleanup"]] == [
        "annotation"
    ]
    text = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")[0]["text"]
    assert foot in text and "참고: 이 글은" not in text, (
        "원문에 있는 ※ 줄은 남기고 덧붙인 것만 걷음"
    )
    assert measures(out)["rephrase.cleanup"]["annotation"] == 1


def test_cleanup_negative_control_strip_everything_is_caught_by_numbers(tmp_path, monkeypatch):
    """원문 대조 없이 ※ 줄을 모두 걷는 대역 → 원문 각주의 숫자가 사라져 사실 보존 검사가 잡는다(GN-09 음성 대조)."""
    foot = "※ 단, 7일 이내에 신고한다."
    rows = [T.chunk_row("prec-1", 1, T.PREC_TEXT + foot + "\n")]
    real = G.clean_generated

    def naive(text, source):
        t, rem = real(text, source)
        return "\n".join(ln for ln in t.split("\n") if not ln.lstrip().startswith("※")), rem

    monkeypatch.setattr(G, "clean_generated", naive)  # 도구 쪽(postcheck 다시 돌림)
    from pmodel_rephrase import cli
    from pmodel_rephrase._vendor.pmodel_gen import flow as engine_flow

    monkeypatch.setattr(
        engine_flow, "clean_generated", naive
    )  # 엔진 쪽(상태 기계의 정리 — 엔진은 껍데기가 아니라 자기 모듈 이름을 부른다)

    out = tmp_path / "output"
    c = T.make_chunks(out, "pilot-chunks", rows)
    r, b = T.make_registry(out), T.make_blocklist(out)
    pf = tmp_path / "p.json"
    pf.write_text(json.dumps({"params": T.params(c, r, b), "outputs": OUTPUTS}), encoding="utf-8")
    assert (
        cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
        == 0
    )
    ln = units_of(out)[2][0]
    assert ln["status"] == "check_failed" and "rp.numbers" in ln["reasons"]


# ───────────────────────────── 2차 판정 ─────────────────────────────


@pytest.mark.parametrize(
    ("judge", "outcome"),
    [
        ("bad_quote", "c2.quote_missing"),
        ("no_quote", "c2.no_quote"),
        ("bad_reason", "c2.parse"),
        # 마지막 호출 최종 답 강제(판 2.1) — 도구만 부르던 판정은 형식이 깨진 답
        ("incomplete", "c2.parse"),
        ("fail", "c2.verdict_fail"),
    ],
)
def test_c2_failures(tmp_path, judge, outcome):
    out, rc, _, log, _ = go(tmp_path, n=1, knobs={"judge": judge}, judge_max_model_calls=2)
    assert rc == 0, log
    ln = units_of(out)[2][0]
    assert ln["status"] == "check_failed" and ln["stage"] == "c2" and ln["reasons"] == [outcome]
    assert len(ln["attempts"]) == 1
    assert postcheck_all(out) == ([], [])


def test_quote_recheck_postcheck_catches_forged_quote(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=1)
    assert rc == 0, log
    d, _, lines, _ = units_of(out)
    lines[0]["c2"]["quotes"][0]["quote"] = "원문 어디에도 없는 판정 인용 문장입니다"
    F.write_sharded(d / "units", lines)
    p = T.art_dir(out, "rephrase", "rephrase-pilot")
    assert "rp.quotes_recheck" in {x.item for x in CK.postcheck(p, out=out)}


def test_judge_probes_measure_sensitivity_and_do_not_enter_outputs(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=3, judge_probes=2)
    assert rc == 0, log
    jp = measures(out)["rephrase.judge_probe"]
    assert jp["n"] == 2 and jp["caught"] == 2 and jp["sensitivity"] == 1.0
    _, uj, lines, calls = units_of(out)
    assert (
        len(uj["probes"]) == 2
        and sum(1 for c in calls if c["cell"] == "probe" and c["unit_id"]) >= 2
    )
    pieces = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")
    assert all("probe" not in json.dumps(p) for p in pieces), "망친 표본은 산출에 없음"
    out0, rc, _, log, _ = go(tmp_path / "z", judge_probes=0)
    assert measures(out0)["rephrase.judge_probe"] is None, "0 이면 재지 않음(null)"


# ───────────────────────────── 전송 · 중단 ─────────────────────────────


def test_transport_failure_isolates_one_unit_and_run_completes(tmp_path):
    out, rc, st, log, _ = go(tmp_path, n=3, knobs={"transport": {"prec-1": "transport"}})
    assert rc == 0 and st["state"] == "completed", log
    _, _, lines, _ = units_of(out)
    by = {ln["unit_id"].split("#")[0]: ln for ln in lines}
    assert by["prec-1"]["status"] == "gen_failed" and by["prec-1"]["reasons"] == ["transport"]
    assert by["prec-0"]["status"] == "generated" and by["prec-2"]["status"] == "generated"
    ms = measures(out)
    assert ms["rephrase.status"]["gen_failed"]["transport"] == 1 and ms["rephrase.ledger"][
        "dropped"
    ] == {"gen_failed": 1}
    assert len(T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")) == 2
    out2, rc, _, log, _ = go(tmp_path / "b", knobs={"transport": {"prec-1": "http_4xx"}})
    assert units_of(out2)[2][1]["reasons"] == ["http_4xx"]


def test_auth_failure_stops_the_run(tmp_path):
    out, rc, st, log, _ = go(tmp_path, knobs={"transport": {"prec-1": "auth"}})
    assert rc == 2 and st["error_type"] == "endpoint_auth_failed", log
    assert not (out / "rephrase").exists()


def test_kill_and_resume_resends_nothing_that_finished(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 3)
    params = T.params(c, r, b)
    rc, _, _ = T.run(
        "generate", params, out, tmp_path / "r1", outputs=OUTPUTS, knobs={"die_after_sent": 8}
    )
    assert rc != 0 and not (out / "rephrase").exists(), "죽은 실행은 산출물을 남기지 않음"
    parts = list((out / "_partial").glob("*/calls/*.json"))
    assert len(parts) == 8, "끝난 호출 8 개는 디스크에 있음"
    rc, st, log = T.run("generate", params, out, tmp_path / "r2", outputs=OUTPUTS, knobs={})
    assert rc == 0, log
    calls = measures(out)["rephrase.calls"]
    assert (
        calls["cached_partial"] == 8
        and calls["sent"] == sum(calls[k] for k in ("gen", "judge", "roundtrip", "probe")) - 8
    )
    assert postcheck_all(out) == ([], [])
    assert not (out / "_partial").exists() or not list((out / "_partial").iterdir()), (
        "완성 뒤 부분 산출 정리"
    )


def test_reuse_replays_all_calls_with_engine_dead_and_same_content_files(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 3)
    rc, _, log = T.run("generate", T.params(c, r, b), out, tmp_path / "r1", outputs=OUTPUTS)
    assert rc == 0, log
    ua = T.art_dir(out, "rephrase", "rephrase-pilot-units")
    reuse = T.ref_of(out, ua)
    rc, st, log = T.run(
        "generate",
        T.params(c, r, b, reuse=reuse),
        out,
        tmp_path / "r2",
        outputs={"pieces": "rp-b", "units": "rp-b-units"},
        knobs={"die_after_sent": 0},
    )
    assert rc == 0, log  # 엔진이 첫 호출에서 죽는데도 끝남 — 보낸 호출 0
    ub = T.art_dir(out, "rephrase", "rp-b-units")
    cs = measures(out, "rp-b-units")["rephrase.calls"]
    assert cs["sent"] == 0 and cs["cached_reuse"] > 0
    for sub in ("calls", "units"):
        assert [p.read_bytes() for p in sorted((ua / sub).glob("*.zst"))] == [
            p.read_bytes() for p in sorted((ub / sub).glob("*.zst"))
        ], f"{sub} 바이트가 같음(에이전트 궤적이 캐시 재생으로 같음)"
    pa = T.art_dir(out, "rephrase", "rephrase-pilot")
    pb = T.art_dir(out, "rephrase", "rp-b")
    assert [p.read_bytes() for p in sorted((pa / "documents").glob("*.zst"))] == [
        p.read_bytes() for p in sorted((pb / "documents").glob("*.zst"))
    ]


def test_content_same_when_rerun_with_same_params_is_cached(tmp_path):
    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 2)
    params = T.params(c, r, b)
    rc, st, _ = T.run("generate", params, out, tmp_path / "r1", outputs=OUTPUTS)
    rc, st, _ = T.run(
        "generate", params, out, tmp_path / "r2", outputs=OUTPUTS, knobs={"die_after_sent": 0}
    )
    assert rc == 0 and st["cached"] == {"pieces": True, "units": True}


# ───────────────────────────── 보존 · 비밀 · 단일 모델 ─────────────────────────────


def test_held_out_doc_is_skipped_and_eval_match_is_c1_failure(tmp_path):
    out, rc, _, log, _ = go(tmp_path / "a", n=3, held=["prec-1"])
    assert rc == 0, log
    by = {ln["unit_id"].split("#")[0]: ln for ln in units_of(out)[2]}
    assert (
        by["prec-1"]["status"] == "skipped"
        and by["prec-1"]["reasons"] == ["held_out"]
        and by["prec-1"]["attempts"] == []
    )
    assert measures(out)["rephrase.held_out_overlap_total"] == 0 and measures(out)[
        "rephrase.ledger"
    ]["dropped"] == {"skipped_held_out": 1}
    q = "원심은 피고인에게 징역 1년 6개월에 집행유예 2년을 선고하였다."
    out2, rc, _, log, _ = go(tmp_path / "b", n=1, questions=[q])
    assert rc == 0, log
    ln = units_of(out2)[2][0]
    assert ln["status"] == "check_failed" and "rp.eval_match" in ln["reasons"]
    assert measures(out2)["rephrase.eval"]["match_dropped"] == 2


def test_skips_short_and_generated_input(tmp_path):
    rows = [
        T.chunk_row("a", 1, "짧다", short=True),
        T.chunk_row("b", 1, T.PREC_TEXT, origin="llm_permitted"),
        T.chunk_row("c", 1, T.PREC_TEXT),
        T.chunk_row("d", 1, T.PREC_TEXT, stratum=None),
    ]
    out, rc, _, log, _ = go(tmp_path, rows=rows)
    assert rc == 0, log
    got = {ln["unit_id"].split("#")[0]: (ln["status"], ln["reasons"]) for ln in units_of(out)[2]}
    assert got == {
        "a": ("skipped", ["short"]),
        "b": ("skipped", ["generated_input"]),
        "c": ("generated", []),
        "d": ("skipped", ["out_of_scope"]),
    }
    assert measures(out)["rephrase.status"]["skipped"] == {
        "generated_input": 1,
        "out_of_scope": 1,
        "short": 1,
    }


def test_no_secrets_in_outputs_and_negative_control(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=1, env={"PMODEL_KEY_FAKE": "sk-fake-secret-value-123456"})
    assert rc == 0, log
    for p in T.art_dir(out, "rephrase", "rephrase-pilot-units").rglob("*.zst"):
        assert b"sk-fake-secret" not in _decode(p)
    d, _, _, calls = units_of(out)
    calls[0]["request"]["headers"] = {
        "Authorization": "Bearer abcdefghijklmnop"
    }  # 키를 호출 기록 머리에 남긴 대역
    F.write_sharded(d / "calls", calls)
    assert "gen.no_secrets" in {x.item for x in CK.postcheck(d, out=out)}


def _decode(p: Path) -> bytes:
    import io

    import zstandard

    return zstandard.ZstdDecompressor().stream_reader(io.BytesIO(p.read_bytes())).read()


def test_single_model_postcheck_and_reuse_must_be_same_model(tmp_path):
    out, rc, _, log, (c, r, b) = go(tmp_path, n=1)
    assert rc == 0, log
    d, _, _, calls = units_of(out)
    uj = json.loads((d / "units.json").read_text())
    calls[0]["request"]["model"] = (
        "another-model"  # 판정만 다른 모델로 보낸 대역(열쇠는 맞춰 둠 — 모델 하나 규칙만 보도록)
    )
    calls[0]["call_key"] = G.call_key(
        uj["model"]["served_model"], uj["model"]["name"], calls[0]["request"]
    )
    F.write_sharded(d / "calls", calls)
    assert "calls.single_model" in {x.item for x in CK.postcheck(d, out=out)}
    other = T.params(
        c,
        r,
        b,
        model=T.model("fake-b"),
        reuse=T.ref_of(out, T.art_dir(out, "rephrase", "rephrase-pilot-units")),
    )
    rc, st, log = T.run(
        "generate", other, out, tmp_path / "rb", outputs={"pieces": "x", "units": "x-units"}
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
    rc, et, fl = err(styles=["explanatory", "question_led"])
    assert (rc, et) == (2, "param_value_not_implemented") and "params.style_allowed" in fl, (
        "RP-06 물음 이끔 문체"
    )
    # 엔진 gc-11 — scope = all 구현: 생성 모델 라이선스가 학습 허용 목록(기본 빈 목록) 밖이면 시작 전 거부
    rc, et, fl = err(scope="all")
    assert (rc, et) == (2, "generator_license_denied") and "generator.license_allowed" in fl
    assert err(scope="all", training_licenses=["Apache-2.0"])[1] != "generator_license_denied"
    assert err(variants=2)[:2] == (2, "param_value_not_implemented")
    assert err(law_variant_kinds=["name_expand", "quoted_explain"])[:2] == (
        2,
        "param_value_not_implemented",
    )
    assert err(unknown_key=1)[:2] == (2, "param_invalid")
    assert err(model={**T.model(), "extra": 1})[:2] == (2, "param_invalid"), (
        "중첩까지 extra = forbid"
    )


def test_endpoint_prechecks_without_network(tmp_path, monkeypatch):
    import asyncio

    import httpx

    out = tmp_path / "output"
    c, r, b = T.standard_inputs(out, 1)
    p = T.params(c, r, b, engine="openai_http")
    monkeypatch.delenv("PMODEL_ENDPOINT", raising=False)
    assert [x.error for x in CK.precheck("generate", p, out)] == ["endpoint_not_declared"], (
        "끝점 표가 없을 때의 오류"
    )
    ep = {
        "url": "http://endpoint.invalid:8000/v1",
        "key_env": "PMODEL_KEY_Z",
        "model": "served-x",
        "max_len": 4096,
    }
    monkeypatch.setenv("PMODEL_ENDPOINT", json.dumps(ep))
    monkeypatch.delenv("PMODEL_KEY_Z", raising=False)
    assert [x.error for x in CK.precheck("generate", p, out)] == ["endpoint_key_missing"]
    monkeypatch.setenv("PMODEL_KEY_Z", "k-123456")

    def factory(resp):
        def mk(info):
            return G.HttpEngine(info, transport=httpx.MockTransport(resp))

        return mk

    ok = lambda req: httpx.Response(200, json={"data": [{"id": "served-x", "max_model_len": 4096}]})  # noqa: E731
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory(ok))
    assert CK.precheck("generate", p, out) == []
    bad = lambda req: httpx.Response(200, json={"data": [{"id": "other", "max_model_len": 4096}]})  # noqa: E731
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory(bad))
    assert [x.error for x in CK.precheck("generate", p, out)] == ["endpoint_model_mismatch"]
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory(lambda req: httpx.Response(401)))
    assert [x.error for x in CK.precheck("generate", p, out)] == ["endpoint_auth_failed"]

    def boom(req):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory(boom))
    assert [x.error for x in CK.precheck("generate", p, out)] == ["endpoint_unavailable"]
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy:3128")
    monkeypatch.setattr(CK, "ENGINE_FACTORY", factory(ok))
    assert "network.endpoint_only" in {x.item for x in CK.precheck("generate", p, out)}
    del asyncio


def test_skill_version_must_be_bumped_when_body_changes(tmp_path):
    out, rc, _, log, (c, r, b) = go(tmp_path, n=1)
    assert rc == 0, log
    work = tmp_path / "skills-copy"
    shutil.copytree(U.SKILLS_DIR, work)
    p = work / "rp-base" / "SKILL.md"
    p.write_text(p.read_text(encoding="utf-8") + "\n- 추가 지시.\n", encoding="utf-8")
    from pmodel_rephrase import params as P

    mp = None
    import pytest as _pt

    with _pt.MonkeyPatch.context() as m:
        m.setattr(U, "SKILLS_DIR", work)
        found = CK.skills_findings(P.RephraseParams.model_validate(T.params(c, r, b)), out)
        assert [f.error for f in found] == ["skill_version_not_bumped"]
        p.write_text(
            p.read_text(encoding="utf-8").replace("version: 7", "version: 8"), encoding="utf-8"
        )  # rp-base 는 지금 판 7(판 2.12) — 한 판 더 올림
        assert CK.skills_findings(P.RephraseParams.model_validate(T.params(c, r, b)), out) == []
    del mp


def test_pieces_postcheck_rechecks_deterministic_checks_from_scratch(tmp_path, monkeypatch):
    """C1 숫자 검사를 끈 대역으로 만든 산출 → 진짜 코드의 postcheck(rp.recheck)가 잡는다(RP-01 음성 대조)."""
    from pmodel_rephrase import cli

    rows = [T.chunk_row("prec-9", 1, T.PREC_TEXT)]
    out = tmp_path / "output"
    c = T.make_chunks(out, "pilot-chunks", rows)
    r, b = T.make_registry(out), T.make_blocklist(out)
    pf = tmp_path / "p.json"
    pf.write_text(json.dumps({"params": T.params(c, r, b), "outputs": OUTPUTS}), encoding="utf-8")
    monkeypatch.setenv("PMODEL_FAKE_KNOBS", json.dumps({"gen": "drop_number", "judge": "pass"}))
    monkeypatch.setattr(
        FC, "check_numbers", lambda s, o, **kw: FC.CheckResult("rp.numbers", "pass")
    )
    assert (
        cli.main(
            ["generate", "--params", str(pf), "--out", str(out), "--run-dir", str(tmp_path / "run")]
        )
        == 0
    )
    assert units_of(out)[2][0]["status"] == "generated", "대역은 망친 변종을 통과시킴"
    monkeypatch.undo()
    p = T.art_dir(out, "rephrase", "rephrase-pilot")
    assert "rp.recheck" in {x.item for x in CK.postcheck(p, out=out)}


def test_purpose_recorded_and_unopened_purpose_rejected(tmp_path):
    out, rc, _, log, (c, r, b) = go(tmp_path, n=1)
    assert rc == 0, log
    assert (
        T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")[0]["metadata"]["gen"][
            "purpose"
        ]
        == "cpt"
    )
    assert units_of(out)[1]["purpose"] == "cpt"
    from pmodel_rephrase import packdata as PK

    assert PK.pack().decl["output"]["type"] == "synthetic_text_jsonl"
    assert PK.pack().decl["plugins"]["record"] == ["rp.cpt_piece"]
    for name, err in (
        ("sft", "param_value_not_implemented"),
        ("rl", "param_value_not_implemented"),
        ("bench", "param_value_not_implemented"),
        ("zzz", "param_invalid"),
    ):
        rc, st, log = T.run(
            "generate",
            T.params(c, r, b, purpose=name),
            out,
            tmp_path / f"rp-{name}",
            outputs=OUTPUTS,
        )
        assert rc == 2 and st["error_type"] == err, log


# ───────────────────────────── 자연스러움(rp.fluency · speech_levels) ─────────────────────────────

ALL_HANDA = {"officer": "handa", "examinee": "handa", "citizen": "handa"}
FLUENT_CHECKS = ["numbers", "polarity", "modality", "proviso", "fluency"]


def test_speech_levels_reach_prompt_and_fluency_check_runs(tmp_path):
    out, rc, _, log, _ = go(tmp_path, fact_checks=FLUENT_CHECKS, speech_levels=ALL_HANDA)
    assert rc == 0, log
    assert postcheck_all(out) == ([], [])
    _, _, lines, calls = units_of(out)
    gen = [c for c in calls if c["cell"] == "gen"]
    users = [m["content"] for c in gen for m in c["request"]["messages"] if m["role"] == "user"]
    assert users and all("어체: 한다체(…다.)\n" in u for u in users)
    assert "어체" in G.load_skill(U.SKILLS_DIR, "rp-base").body
    for ln in lines:
        assert ln["status"] == "generated"
        assert ln["attempts"][-1]["c1"]["rp.fluency"] == "pass"
    fl = measures(out)["rephrase.fluency"]
    assert fl == {
        "n": 3,
        "n_level": 3,
        "foreign_script": 0,
        "mixed_level": 0,
        "wrong_level": 0,
        "repeated": 0,
        "new_latin_words": 0,
    }
    assert measures(out)["rephrase.checks"]["rp.fluency"] == {"run": 3, "failed": 0}


def test_fluency_off_by_default_records_skip_and_prompt_has_no_speech_line(tmp_path):
    out, rc, _, log, _ = go(tmp_path)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    assert all(ln["attempts"][-1]["c1"]["rp.fluency"] == "skip" for ln in lines)
    users = [
        m["content"]
        for c in calls
        if c["cell"] == "gen"
        for m in c["request"]["messages"]
        if m["role"] == "user"
    ]
    assert users and not any("어체:" in u for u in users)
    fl = measures(out)["rephrase.fluency"]
    assert fl["n"] == 3 and fl["n_level"] == 0 and fl["wrong_level"] is None, (
        "기대 어체가 없으면 wrong_level 은 재지 않음(null) — 0 이 아님"
    )
    assert measures(out)["rephrase.checks"].get("rp.fluency") is None


def test_wrong_speech_level_is_recorded_not_failed_in_2_13(tmp_path):
    """판 2.13(D2-0469 ②) — 원문이 한다체인데 합니다체를 요구해도 기대 어체 위반(c)은 탈락시키지 않고 기록만(판정 요약의 「참고」 + measure)."""
    out, rc, _, log, _ = go(
        tmp_path,
        n=1,
        fact_checks=FLUENT_CHECKS,
        speech_levels={a: "hamnida" for a in ALL_HANDA},
    )
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    assert lines[0]["status"] == "generated", "기대 어체 위반만으로는 C1 탈락이 아님"
    assert not [f for a in lines[0]["attempts"] for f in a["c1_failed"]]
    judge_users = [
        m["content"]
        for c in calls
        if c["cell"] == "judge"
        for m in c["request"]["messages"]
        if m["role"] == "user"
    ]
    assert judge_users and any("c 기대 어체(합니다체)" in u and "기록만" in u for u in judge_users)
    users = [
        m["content"]
        for c in calls
        if c["cell"] == "gen"
        for m in c["request"]["messages"]
        if m["role"] == "user"
    ]
    assert all("어체: 합니다체(…니다.)" in u for u in users)
    assert measures(out)["rephrase.fluency"]["wrong_level"] == 1


def test_speech_level_changes_unit_key_so_cache_is_not_reused(tmp_path):
    """프롬프트에 어체 줄이 들어가므로 열쇠가 달라야 옛 캐시 응답이 새 프롬프트에 재생되지 않음."""
    keys = []
    for i, over in enumerate(({}, {"speech_levels": ALL_HANDA})):
        out, rc, _, log, _ = go(tmp_path / f"k{i}", n=1, **over)
        assert rc == 0, log
        keys.append(units_of(out)[2][0]["attempts"][0]["unit_key"])
    assert keys[0] != keys[1]


def test_speech_levels_params_validated():
    from pmodel_rephrase.params import RephraseParams

    with pytest.raises(ValueError):
        RephraseParams(speech_levels={"officer": "banmal"})
    with pytest.raises(ValueError):
        RephraseParams(speech_levels={"alien": "handa"})
    assert RephraseParams().speech_levels is None
    assert RephraseParams(fact_checks=["fluency"]).fact_checks == ["fluency"]
