# SPDX-License-Identifier: Apache-2.0
"""판 2.9 판정 탈락 되돌림 재시도(c2_retry) 종단 시험 — envs/gen-agent 에서 fake 엔진으로(네트워크 없음).
꺼 두면(기본) 옛 동작·옛 장부, 켜면 판정 탈락 한 번 다시 생성(단위당 생성 ≤ 2), 장부·measure·postcheck·재개."""

from __future__ import annotations

import copy
import json

import rephrase_testlib as T
from pmodel_rephrase import _frame as F
from pmodel_rephrase import checks as CK
from test_generate import go, measures, postcheck_all, units_of


def test_c2_retry_off_is_the_old_behaviour_and_same_identity(tmp_path):
    out, rc, st, log, _ = go(tmp_path / "a", n=2, knobs={"judge": "fail"}, judge_probes=0)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    assert all(len(ln["attempts"]) == 1 and ln["stage"] == "c2" for ln in lines)
    assert all("retry_trigger" not in a and "c2" not in a for ln in lines for a in ln["attempts"])
    assert measures(out)["rephrase.c2_retry"] is None  # 재지 않음(0 이 아님)
    assert sum(1 for c in calls if c["cell"] == "gen" and c["attempt"] == 1) == 0
    # 명시적으로 false 를 줘도 정체성(params_hash)이 같음
    out2, rc2, _, log2, _ = go(
        tmp_path / "b", n=2, knobs={"judge": "fail"}, judge_probes=0, c2_retry=False
    )
    assert rc2 == 0, log2
    m1 = json.loads(
        (T.art_dir(out, "rephrase", "rephrase-pilot-units") / "manifest.json").read_text()
    )
    m2 = json.loads(
        (T.art_dir(out2, "rephrase", "rephrase-pilot-units") / "manifest.json").read_text()
    )
    assert m1["params_hash"] == m2["params_hash"] and m1["derivation_key"] == m2["derivation_key"]


def test_c2_retry_recovers_a_judge_failure_with_feedback_and_fresh_judgement(tmp_path):
    out, rc, st, log, _ = go(
        tmp_path, n=2, knobs={"judge": ["fail", "pass"]}, judge_probes=0, c2_retry=True
    )
    assert rc == 0, log
    d, uj, lines, calls = units_of(out)
    assert [ln["status"] for ln in lines] == ["generated"] * 2
    for ln in lines:
        a0, a1 = ln["attempts"]
        assert a0["c2"]["outcome"] == "fail" and a0["c2"]["checklist"][0] == {
            "item": "facts_kept",
            "ok": False,
        }
        assert a1["retry_trigger"] == "c2" and not a1["c1_failed"] and "c2" not in a1
        assert ln["c2"]["outcome"] == "pass"
        # 재시도 호출 순서: 첫 생성 → 첫 판정 → 재생성 → 새 판정 (생성은 합쳐 2번)
        order = [(c["attempt"], c["cell"]) for c in calls if c["unit_id"] == ln["unit_id"]]
        assert (
            order[0] == (0, "gen")
            and (1, "gen") in order
            and order.index((1, "gen")) > order.index((0, "judge"))
        )
        assert {a for a, cell in order if cell == "gen"} == {0, 1}
    # 재시도 생성 호출의 사용자 메시지에 피드백(검수 항목·지난 초안)이 있고, 새 판정 호출에는 앞 판정의 말이 없음
    g1 = [c for c in calls if c["cell"] == "gen" and c["attempt"] == 1 and c["turn"] == 0][0]
    user = g1["request"]["messages"][1]["content"]
    assert (
        "[재시도 피드백]" in user and "검수자가 다음 이유로 탈락" in user and "<지난초안>" in user
    )
    assert "원문의 문장·항목이 초안에서 빠졌습니다" in user  # facts_kept 의 고칠 방향
    j1 = [c for c in calls if c["cell"] == "judge" and c["attempt"] == 1 and c["turn"] == 0][0]
    jtext = j1["request"]["messages"][1]["content"]
    assert "검수자가" not in jtext and "[재시도 피드백]" not in jtext and "문체:" in jtext
    # 단위 장부 머리·측정
    assert uj["harness"]["retry"] == "c1_once+c2_once"
    m = measures(out)["rephrase.c2_retry"]
    assert m == {
        "n": 2,
        "c1_pass": 2,
        "recovered": 2,
        "rate": 1.0,
        "by_trigger": {"c1": 0, "c2": 2},
    }
    assert measures(out)["rephrase.status"]["generated"] == 2
    assert measures(out)["rephrase.calls_per_unit"]["max"] <= 6
    assert postcheck_all(out) == ([], [])
    pieces = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")
    assert [p["metadata"]["gen"]["attempt"] for p in pieces] == [1, 1]


def test_c2_retry_second_failure_is_final_and_generations_stay_two(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=2, knobs={"judge": "fail"}, judge_probes=0, c2_retry=True)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    for ln in lines:
        assert ln["status"] == "check_failed" and ln["stage"] == "c2" and len(ln["attempts"]) == 2
        assert ln["attempts"][0]["c2"]["outcome"] == "fail" and ln["c2"]["outcome"] == "fail"
        gens = {c["attempt"] for c in calls if c["unit_id"] == ln["unit_id"] and c["cell"] == "gen"}
        assert gens == {0, 1}  # 셋째 생성 없음
    m = measures(out)["rephrase.c2_retry"]
    assert m["n"] == 2 and m["recovered"] == 0 and m["rate"] == 0.0
    assert measures(out)["rephrase.status"]["check_failed"]["c2"] == 2
    assert postcheck_all(out) == ([], [])


def test_c2_retry_skips_judge_side_failures_and_c1_retry_unit(tmp_path):
    # 판정 쪽 문제(인용 없음 등)는 글의 결함이 아니므로 다시 생성하지 않음
    out, rc, _, log, _ = go(
        tmp_path / "a", n=1, knobs={"judge": "no_quote"}, judge_probes=0, c2_retry=True
    )
    assert rc == 0, log
    ln = units_of(out)[2][0]
    assert len(ln["attempts"]) == 1 and ln["reasons"] == ["c2.no_quote"]
    assert measures(out)["rephrase.c2_retry"]["n"] == 0
    # C1 재시도를 이미 쓴 단위는 판정이 떨어져도 다시 생성하지 않음(retry_trigger 는 c1)
    out2, rc2, _, log2, _ = go(
        tmp_path / "b",
        n=1,
        knobs={"gen": ["refuse", "faithful"], "judge": "fail"},
        judge_probes=0,
        c2_retry=True,
    )
    assert rc2 == 0, log2
    ln2 = units_of(out2)[2][0]
    assert len(ln2["attempts"]) == 2 and ln2["attempts"][1]["retry_trigger"] == "c1"
    assert ln2["stage"] == "c2" and all("c2" not in a for a in ln2["attempts"])
    m = measures(out2)["rephrase.c2_retry"]
    assert m["n"] == 0 and m["by_trigger"] == {"c1": 1, "c2": 0}
    assert postcheck_all(out2) == ([], [])


def test_c2_retry_postcheck_negative_controls(tmp_path):
    out, rc, _, log, _ = go(
        tmp_path, n=2, knobs={"judge": ["fail", "pass"]}, judge_probes=0, c2_retry=True
    )
    assert rc == 0, log
    d, _, lines, _ = units_of(out)
    # 첫 판정 기록을 지우면(재시도 근거 없음) 잡힘
    bad = copy.deepcopy(lines)
    del bad[0]["attempts"][0]["c2"]
    F.write_sharded(d / "units", bad)
    assert any(x.item == "units.fields" for x in CK.postcheck(d, out=out))
    # 첫 판정을 pass 로 꾸미면 잡힘
    bad = copy.deepcopy(lines)
    bad[0]["attempts"][0]["c2"]["outcome"] = "pass"
    F.write_sharded(d / "units", bad)
    assert any(x.item == "units.fields" for x in CK.postcheck(d, out=out))
    # 첫 판정이 가리키는 호출 기록을 지우면 잡힘
    bad = copy.deepcopy(lines)
    bad[0]["attempts"][0]["c2"]["call_keys"] = ["sha256:" + "0" * 64]
    F.write_sharded(d / "units", bad)
    assert any(x.item == "calls.keys_resolve" for x in CK.postcheck(d, out=out))
    # c1 재시도 표지가 붙은 줄에서 첫 시도가 C1 을 통과했는데 재시도가 있으면 잡힘
    bad = copy.deepcopy(lines)
    bad[0]["attempts"][1]["retry_trigger"] = "c1"
    del bad[0]["attempts"][0]["c2"]
    F.write_sharded(d / "units", bad)
    assert any(x.item == "units.fields" for x in CK.postcheck(d, out=out))
    F.write_sharded(d / "units", lines)  # 원상 복구
    assert CK.postcheck(d, out=out) == []


def test_c2_retry_key_and_resume_replay_from_cache(tmp_path):
    knobs = {"judge": ["fail", "pass"]}
    out, rc, _, log, _ = go(tmp_path, n=1, knobs=knobs, judge_probes=0, c2_retry=True)
    assert rc == 0, log
    d, _, lines, calls = units_of(out)
    ukeys = {a["unit_key"] for ln in lines for a in ln["attempts"]}
    assert len(ukeys) == 2  # 두 시도의 열쇠가 다름(피드백 해시)
    # 열쇠 쪽 분류 기준(GE38): c2_retry 는 같은 요청을 다시 보낼지만 바꾸므로 **검사 쪽** — 켜든 끄든 첫 시도의 단위 열쇠는 같고, 검사기 판(checker_version)이 갈린다
    out_off, rc_off, _, log_off, _ = go(tmp_path / "off", n=1, judge_probes=0)
    assert rc_off == 0, log_off
    d_off, uj_off, lines_off, _ = units_of(out_off)
    first_on = {ln["attempts"][0]["unit_key"] for ln in lines}
    first_off = {ln["attempts"][0]["unit_key"] for ln in lines_off}
    assert first_on == first_off, "c2_retry 는 요청 본문을 짓지 않으므로 첫 시도 열쇠가 같아야 함"
    assert units_of(out)[1]["checker_version"] != uj_off["checker_version"]


def test_judge_prompt_reaches_the_model_with_the_assigned_style(tmp_path):
    out, rc, _, log, _ = go(tmp_path, n=1, judge_probes=0)
    assert rc == 0, log
    _, _, lines, calls = units_of(out)
    j0 = [c for c in calls if c["cell"] == "judge" and c["turn"] == 0][0]
    user = j0["request"]["messages"][1]["content"]
    style = T.rows(T.art_dir(out, "rephrase", "rephrase-pilot"), "documents")[0]["metadata"]["gen"][
        "style"
    ]
    assert f"문체: {style}" in user
    sysmsg = j0["request"]["messages"][0]["content"]
    assert "문체별 허용" in sysmsg
