# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 늦은 import·음성 대조 출력 증거
"""SC-01~SC-12 (docs/tools/spine.md §5.18.7) — spine 정리 회차 수용 시험. SC-00(키 골든)은 test_sc00_keys_golden.py.

구현을 보지 않고 계약대로 쓴 시험이다. 도구는 stub-c(오류 주입 `PMODEL_STUB_FAIL`·외삽 `PMODEL_STUB_EXTRAP_WALL`·잠자기 `PMODEL_STUB_SLEEP`),
저장소는 `pmodel_testing.sc_repo.make_sc_repo`. 항목마다 음성 대조(`test_scNN_negative_*`)가 같은 단언이 깨진 쪽을 실제로 잡음을 보인다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from pmodel_testing import sc_repo, smoke

RECOVERY_INPUT = (
    "corpus_dir 아래 tiny 원천(stubs/make_corpus.py 가 만듦)을 확인합니다. "
    "없으면 stubs/make_corpus.py 로 다시 만든 뒤 같은 명령을 다시 돌립니다"
)
SECOND_SENTENCE = "없으면 stubs/make_corpus.py 로 다시 만든 뒤 같은 명령을 다시 돌립니다"


def fail_env(spec: str, **more: str) -> dict[str, str]:
    return {"PMODEL_STUB_FAIL": spec, **more}


def both(root, *args, env=None, timeout=120):
    """(사람용 화면 Result, --json Result) — 같은 명령을 두 번 낸다(도구 실패는 재개되므로 같은 attempt 가 이어짐)."""
    return smoke.pmodel(root, *args, extra_env=env, timeout=timeout), smoke.pmodel(
        root, *args, "--json", extra_env=env, timeout=timeout
    )


def next_lines(screen: str) -> list[str]:
    """화면의 「다음 명령」 절의 줄들."""
    out, on = [], False
    for ln in screen.splitlines():
        if ln.startswith("다음 명령"):
            on = True
            continue
        if on:
            if ln.startswith("  "):
                out.append(ln.strip())
            else:
                on = False
    return out


def result_line(screen: str) -> str:
    return next((ln for ln in screen.splitlines() if ln.startswith("결과:")), "")


@pytest.fixture
def repo(tmp_path):
    return sc_repo.make_sc_repo(tmp_path)


# ════════════════════════ SC-01  도구 오류가 세 줄 화면에 ═══════════════════════


def check_sc01(scr, js, *, rc_expected=2):
    assert scr.rc == js.rc == rc_expected, (scr, js)
    t = scr.stdout
    assert "input_missing" in t and "입력 X 없음" in t, t  # 「무엇이」
    assert RECOVERY_INPUT in t, t  # 「다음에 무엇을」 = recovery 전문(둘째 문장 포함)
    assert SECOND_SENTENCE in t
    p0 = js.doc["problems"][0]  # --json: 같은 글, 키는 그대로
    assert "input_missing" in p0["message"] and "입력 X 없음" in p0["message"]
    assert RECOVERY_INPUT in p0["next"] and set(p0) == {"code", "message", "where", "next"}


def test_sc01_tool_error_three_lines_and_exact_next_command(repo):
    cmd = ("run", "s", "--run", "r1", "--sample", "files:1")
    scr, js = both(repo, *cmd, env=fail_env("input_missing=입력 X 없음"))
    check_sc01(scr, js)
    line = "pmodel run s --run r1 --sample files:1"
    assert line in next_lines(scr.stdout) and line in js.next  # 낸 줄 그대로(--run·--sample 유지)
    assert js.codes[0] == "input_invalid"


def test_sc01_negative_unknown_error_name_is_unclassified_and_invents_no_recovery(repo):
    scr, js = both(
        repo,
        "run",
        "s",
        "--run",
        "r1",
        "--sample",
        "files:1",
        env=fail_env("mystery_error=정체불명 실패"),
    )
    print("음성 대조 SC-01:", scr.rc, js.codes, result_line(scr.stdout))
    assert scr.rc == js.rc == 6 and js.codes[0] == "unclassified_failure"
    toml = (repo / "tools/stub-c/tool.toml").read_text(encoding="utf-8")
    recs = re.findall(r'recovery = "([^"]+)"', toml)
    assert recs and not any(
        r in scr.stdout or r in json.dumps(js.doc, ensure_ascii=False) for r in recs
    )  # recovery 를 지어내지 않음
    with pytest.raises(AssertionError):  # 같은 단언을 이 결과에 대면 잡힘(양성 단언이 민감함)
        check_sc01(scr, js)


# ════════════════════════ SC-02  --precheck-only 같은 세 줄 ════════════════════════


def test_sc02_precheck_only_same_three_lines_and_keeps_precheck_only(repo):
    cmd = ("run", "s", "--run", "r1", "--sample", "files:1", "--precheck-only")
    scr, js = both(repo, *cmd, env=fail_env("input_missing=입력 X 없음"))
    check_sc01(scr, js)
    line = "pmodel run s --run r1 --sample files:1 --precheck-only"
    assert line in next_lines(scr.stdout) and line in js.next
    assert (smoke.run_dir(repo, "s", "r1") / "precheck.json").is_file()


def test_sc02_negative_stale_precheck_json_is_not_read_as_this_failure(repo):
    import os

    cmd = ("run", "s", "--run", "r1", "--sample", "files:1", "--precheck-only")
    env = fail_env("input_missing=입력 X 없음")
    assert smoke.pmodel(repo, *cmd, extra_env=env).rc == 2
    pj = smoke.run_dir(repo, "s", "r1") / "precheck.json"
    old = pj.stat().st_mtime - 3600
    os.utime(pj, (old, old))  # 옛 기록: 이번 attempt 전 시각
    scr = smoke.pmodel(
        repo,
        *cmd,
        extra_env=fail_env("input_missing=입력 X 없음", PMODEL_STUB_NO_PRECHECK_JSON="1"),
    )
    print("음성 대조 SC-02:", scr.rc, [ln for ln in scr.stdout.splitlines() if "무엇이" in ln])
    assert "도구가 자세한 내용을 남기지 않음" in scr.stdout
    assert (
        "입력 X 없음" not in scr.stdout and SECOND_SENTENCE not in scr.stdout
    )  # 옛 기록을 이번 실패로 읽지 않음


# ════════════════════════ SC-03  class → 문제 코드·끝 코드 ═════════════════════════

# (오류 이름, class) — stub-c tool.toml [errors]
CLASS_OF = {
    "input_missing": "input",
    "param_invalid": "config",
    "rights_store_denied": "rights",
    "full_run_not_approved": "human",
    "network_blocked": "environment",
    "disk_full": "resource",
    "bad_data": "data",
    "postcheck_failed": "contract",
    "internal_error": "bug",
}


def expected(cls: str, mode: str) -> tuple[int, str]:
    """(끝 코드, 문제 코드) — §5.18.1 표. mode = 'precheck' | 'full'."""
    if cls in ("input", "config", "rights"):
        return 2, "input_invalid"
    if cls == "human":
        return 1, "human_input_needed"
    if cls in ("environment", "resource"):
        return (3, "environment") if mode == "precheck" else (6, "run_failed")
    return 6, "run_failed"


def run_class(root, name, mode):
    args = ["run", "s", "--run", "r1", "--sample", "files:1"] + (
        ["--precheck-only"] if mode == "precheck" else []
    )
    return both(root, *args, env=fail_env(f"{name}=주입 {name}"))


@pytest.mark.parametrize("mode", ["precheck", "full"])
@pytest.mark.parametrize("name", sorted(CLASS_OF))
def test_sc03_class_table(repo, name, mode):
    rc, code = expected(CLASS_OF[name], mode)
    scr, js = run_class(repo, name, mode)
    assert (scr.rc, js.rc) == (rc, rc), str(scr)
    assert js.codes[0] == code, js.codes
    assert f"주입 {name}" in scr.stdout


def test_sc03_human_closing_line_does_not_prescribe_decide(repo):
    scr, js = run_class(repo, "full_run_not_approved", "full")
    res = result_line(scr.stdout)
    assert res and "pmodel decide" not in res and "끝 코드 1" in res, scr.stdout
    assert "pmodel decide" not in json.dumps(js.doc.get("next"), ensure_ascii=False)


def test_sc03_first_failure_decides_class_and_all_lines_are_kept(repo):
    a, _ = both(
        repo,
        "run",
        "s",
        "--run",
        "r1",
        "--sample",
        "files:1",
        env=fail_env("bad_data=가가;input_missing=나나"),
    )
    assert a.rc == 6 and "가가" in a.stdout and "나나" in a.stdout
    b = smoke.pmodel(
        repo,
        "run",
        "s",
        "--run",
        "r2",
        "--sample",
        "files:1",
        extra_env=fail_env("input_missing=나나;bad_data=가가"),
    )
    assert b.rc == 2 and "가가" in b.stdout and "나나" in b.stdout


def test_sc03_negative_environment_full_run_as_3_is_caught(tmp_path):
    """network_blocked 를 class=input 으로 선언한 도구(= 환경 실패를 2/… 로 내게 되는 대역) → 표 단언이 어긋남을 잡는다."""
    root = sc_repo.make_sc_repo(
        tmp_path,
        toml_edit={
            "stub-c": lambda t: t.replace(
                'network_blocked = { class = "environment"', 'network_blocked = { class = "input"'
            )
        },
    )
    scr, js = run_class(root, "network_blocked", "precheck")
    rc, code = expected("environment", "precheck")
    print("음성 대조 SC-03: 기대", (rc, code), "실제", (scr.rc, js.codes[:1]))
    assert (scr.rc, js.codes[0]) != (rc, code)
    with pytest.raises(AssertionError):
        assert (scr.rc, js.codes[0]) == (rc, code)
    full = run_class(root, "network_blocked", "full")[0]
    assert full.rc != 6  # 전체 실행도 class 를 따라가지 6 으로 고정이 아님


# ════════════════════════ SC-04  다음 명령 옵션 유지 ═══════════════════════════════


def cmd_of(line: str) -> str:
    """다음 명령 줄에서 명령 부분만(뒤의 `  # 설명` 꼬리는 뺌)."""
    return line.split("  #", 1)[0].strip()


def keeps(res, line: str) -> bool:
    return line in [cmd_of(x) for x in res.next]


def test_sc04_precheck_pass_next_keeps_run_and_limit(repo):
    scr, js = both(repo, "run", "s", "--run", "r1", "--limit", "2", "--precheck-only")
    assert scr.rc == js.rc == 0, str(scr)
    assert keeps(js, "pmodel run s --run r1 --limit 2")
    assert "pmodel run s --run r1 --limit 2" in [cmd_of(x) for x in next_lines(scr.stdout)]


def test_sc04_option_change_guidance_keeps_run(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, chain="simple")
    js = smoke.pmodel(
        root, "run", "d", "--run", "x", "--sample", "files:1", "--json"
    )  # stub-b 는 limit 만 받음
    assert js.rc == 2 and js.codes[0] == "sample_not_supported", str(js)
    guide = [ln for ln in js.next if "--limit" in ln]
    assert guide and all("--run x" in ln for ln in guide), js.next


def test_sc04_negative_without_run_the_same_predicate_fails(repo):
    js = smoke.pmodel(repo, "run", "s", "--limit", "2", "--precheck-only", "--json")
    print("음성 대조 SC-04: --run 없이 낸 명령의 다음 명령 =", js.next)
    assert not keeps(js, "pmodel run s --run r1 --limit 2") and all(
        "--run" not in x for x in js.next
    )


# ════════════════════════ SC-05  표본 사슬 중 문제 줄 ══════════════════════════════


def test_sc05_chain_ref_unresolved_next_has_chain_limit_and_runnable_maker(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, chain="deep")
    assert (
        smoke.pmodel(root, "run", "s", "--run", "r1", "--limit", "2", "--json").rc == 0
    )  # 사슬의 첫 표본
    js = smoke.pmodel(root, "run", "d", "--limit", "2", "--json")
    assert js.rc == 7 and "ref_unresolved" in js.codes
    assert "pmodel run m --limit 2" in js.next, js.next  # m 은 입력(s 표본)이 있어 실행 가능


def recommends_runnable(root, js, blocked_stage: str) -> bool:
    return not any(re.match(rf"pmodel run {blocked_stage}( |$)", ln) for ln in js.next)


def test_sc05_maker_blocked_recommends_nearest_runnable_earlier_stage(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, chain="deep")
    js = smoke.pmodel(
        root, "run", "d", "--limit", "2", "--json"
    )  # s·m 모두 아직 — m 은 입력이 없어 막힘
    assert js.rc == 7 and "ref_unresolved" in js.codes
    assert "pmodel run s --limit 2" in js.next, js.next
    assert recommends_runnable(root, js, "m")


def test_sc05_negative_recommending_the_blocked_maker_is_caught(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, chain="deep")
    bad = smoke.pmodel(
        root, "run", "m", "--limit", "2", "--json"
    )  # 막힌 만드는 단계를 그대로 권한 대역의 결과
    print("음성 대조 SC-05: 막힌 m 을 권하면 =", bad.rc, bad.codes[:1])
    assert bad.rc == 7  # 따라가면 또 막힘 = 권하면 안 되는 줄
    fake = type("R", (), {"next": ["pmodel run m --limit 2"]})()
    assert not recommends_runnable(root, fake, "m")  # 단언이 그 줄을 잡음


# ════════════════════════ SC-06  run 별 표본 수 sample_from_config ═════════════════


def wire_sample(key="stub.pilot", runs=("r1", "r2")):
    def edit(rec):
        for r in rec["stages"]["s"]["runs"]:
            if r["id"] in runs:
                r["sample_from_config"] = key

    return edit


def pilot_alert_text(root, *args):
    js = smoke.pmodel(root, "run", "s", "--run", "r1", *args, "--json")
    return js, json.dumps(js.doc, ensure_ascii=False)


def test_sc06_table_counts_are_summed(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, recipe_edit=wire_sample())
    js, txt = pilot_alert_text(root)
    assert "pilot_missing" in js.alerts() and "--sample files:7" in txt and "files:1" not in txt, (
        txt
    )


def test_sc06_integer_value(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, recipe_edit=wire_sample("stub.pilot_n"))
    js, txt = pilot_alert_text(root)
    assert "pilot_missing" in js.alerts() and "--sample files:5" in txt, txt


def test_sc06_without_key_or_null_value_stays_one(tmp_path):
    root = sc_repo.make_sc_repo(
        tmp_path, config_edit=lambda c: c["stub"].update(pilot=None), recipe_edit=wire_sample()
    )
    js, txt = pilot_alert_text(root)
    assert "--sample files:1" in txt, txt
    js2, txt2 = pilot_alert_text(sc_repo.make_sc_repo(tmp_path, name="sc2"))
    assert "--sample files:1" in txt2, txt2


def test_sc06_negative_first_element_only_would_give_three(tmp_path):
    root = sc_repo.make_sc_repo(
        tmp_path,
        recipe_edit=wire_sample(),
        config_edit=lambda c: c["stub"].update(pilot=[{"count": 3}]),
    )
    _, txt = pilot_alert_text(root)
    print("음성 대조 SC-06: 첫 원소만 있는 설정이면", re.findall(r"files:\d+", txt))
    assert (
        "--sample files:3" in txt and "--sample files:7" not in txt
    )  # 합(7)을 단언하는 시험이 이 결과는 잡음


def _run_key(root, rid="r1"):
    return json.loads(
        (smoke.attempts(root, "s", rid)[-1] / "plan.json").read_text(encoding="utf-8")
    )["run_key"]


def test_sc06_negative_adding_sample_from_config_does_not_change_run_key(tmp_path):
    a = sc_repo.make_sc_repo(tmp_path, name="plain")
    b = sc_repo.make_sc_repo(tmp_path, name="wired", recipe_edit=wire_sample())
    for r in (a, b):
        assert smoke.pmodel(r, "run", "s", "--run", "r1", "--json").rc == 0
    assert _run_key(a) == _run_key(b)
    c = sc_repo.make_sc_repo(
        tmp_path, name="other", config_edit=lambda cfg: cfg["stub"].update(score=0.1)
    )
    assert smoke.pmodel(c, "run", "s", "--run", "r1", "--json").rc == 0
    assert _run_key(c) != _run_key(a)  # 비교가 키 차이를 실제로 가려냄


# ════════════════════════ SC-07  실행 전 사람 승인 ═════════════════════════════════


def one_run(rec):
    rec["stages"]["s"]["runs"] = rec["stages"]["s"]["runs"][:1]
    rec["stages"]["s"]["runs"][0]["sample_from_config"] = "stub.pilot"


def approval_repo(tmp_path, *, name="ap", approval=None, sample_only=False, with_decl=True):
    def rec(r):
        one_run(r)
        if sample_only:
            r["stages"]["s"]["sample_only"] = True

    return sc_repo.make_sc_repo(
        tmp_path,
        name=name,
        recipe_edit=rec,
        config_edit=lambda c: c["stub"].update(approval=approval),
        toml_edit={"stub-c": sc_repo.with_approval} if with_decl else None,
    )


BARE = re.compile(r"pmodel run s(?=\s|$)([^\n→]*)")


def bare_runs(text: str) -> list[str]:
    """표본 옵션(--sample·--limit)도 사전 점검(--precheck-only)도 없는 `pmodel run s …` 줄."""
    return [
        m.group(0).strip()
        for m in BARE.finditer(text)
        if not re.search(r"--(sample|limit|precheck-only)", m.group(0))
    ]


def all_screens(root, extra=None):
    cmds = [("status",), ("next",), ("show", "s"), ("run", "s", "--run", "r1", "--precheck-only")]
    txt = ""
    docs = []
    for c in cmds:
        r = smoke.pmodel(root, *c, extra_env=extra)
        j = smoke.pmodel(root, *c, "--json", extra_env=extra)
        txt += f"\n## {c}\n{r.stdout}{r.stderr}\n{json.dumps(j.doc, ensure_ascii=False)}"
        docs.append(j)
    return txt, docs


def stage_state(root, stage="s"):
    st = smoke.pmodel(root, "status", "--json").doc["result"]["stages"]
    return next(s for s in st if s["stage"] == stage)


def test_sc07_null_approval_before_sample_awaits_with_sample_command(tmp_path):
    root = approval_repo(tmp_path)
    s = stage_state(root)
    assert s["state"] == "awaiting_approval" and s["state_ko"] == "사람 승인 대기", s
    assert "pmodel run s --run r1 --sample files:7" in s["next"], s["next"]
    txt, _ = all_screens(root)
    assert bare_runs(txt) == [], bare_runs(txt)


def test_sc07_after_sample_next_is_show_of_sample_artifact(tmp_path):
    root = approval_repo(tmp_path)
    assert smoke.pmodel(root, "run", "s", "--run", "r1", "--sample", "files:7", "--json").rc == 0
    art = smoke.only_artifact(root, "stub-c", "items-r1")
    short = "/".join(art.parts[-3:])
    s = stage_state(root)
    assert s["state"] == "awaiting_approval" and f"pmodel show {short}" in s["next"], s
    txt, _ = all_screens(root)
    assert bare_runs(txt) == [], bare_runs(txt)  # 표본이 끝난 뒤의 화면도


def test_sc07_bare_run_without_approval_does_not_launch_tool_and_exits_1(tmp_path):
    root = approval_repo(tmp_path)
    n0 = smoke.trace_count(root, "stub-c")
    scr, js = both(root, "run", "s", "--run", "r1")
    assert scr.rc == js.rc == 1 and js.codes[0] == "human_input_needed", str(scr)
    assert smoke.trace_count(root, "stub-c") == n0  # 도구를 띄우지 않음
    p0 = js.doc["problems"][0]
    assert "전체 실행 승인 값이 비었음" in p0["message"] and "stub.approval" in json.dumps(
        p0, ensure_ascii=False
    )
    assert smoke.trace_count(root, "stub-c") == 0


def test_sc07_precheck_only_is_not_blocked_by_spine(tmp_path):
    root = approval_repo(tmp_path)
    js = smoke.pmodel(root, "run", "s", "--run", "r1", "--precheck-only", "--json")
    assert js.rc == 0 and smoke.trace_count(root, "stub-c") == 1, str(js)  # 도구에 넘김


def test_sc07_negative_filled_value_launches_tool_and_next_offers_full_run(tmp_path):
    root = approval_repo(tmp_path, name="ap2", approval="D2-0001@aaaaaaaaaaaa")
    s = stage_state(root)
    assert s["state"] != "awaiting_approval"
    txt, _ = all_screens(root)
    print("음성 대조 SC-07: 값을 채운 저장소의 표본 없는 명령 =", bare_runs(txt)[:2])
    assert bare_runs(txt), "승인 값이 있으면 전체 실행 명령이 다음 명령에 나와야 함"
    n0 = smoke.trace_count(root, "stub-c")
    js = smoke.pmodel(root, "run", "s", "--run", "r1", "--json")
    assert js.rc == 0 and smoke.trace_count(root, "stub-c") == n0 + 1


def test_sc07_negative_approval_param_missing_from_cache_ignore_is_load_problem(tmp_path):
    root = sc_repo.make_sc_repo(
        tmp_path,
        name="bad",
        toml_edit={
            "stub-c": lambda t: sc_repo.with_approval(t).replace(
                'cache_ignore = ["full_run_approval"]', "cache_ignore = []"
            )
        },
    )
    r = smoke.pmodel(root, "status", "--json")
    print(
        "음성 대조 SC-07(cache_ignore 빠짐):",
        r.rc,
        r.codes,
        (r.doc or {}).get("problems", [{}])[0].get("message", "")[:120],
    )
    assert r.rc != 0 and "full_run_approval" in json.dumps(r.doc, ensure_ascii=False)


# ════════════════════════ SC-07b  표본 전용 단계 ═══════════════════════════════════


def test_sc07b_sample_only_stage_is_not_awaiting_and_bare_run_refused(tmp_path):
    root = approval_repo(tmp_path, name="so", sample_only=True)
    s = stage_state(root)
    assert s["state"] != "awaiting_approval", s
    txt, _ = all_screens(root)
    assert bare_runs(txt) == [], bare_runs(txt)
    n0 = smoke.trace_count(root, "stub-c")
    scr, js = both(root, "run", "s", "--run", "r1")
    assert scr.rc == js.rc == 2 and js.codes[0] == "sample_not_supported", str(scr)
    assert (
        "표본 전용 단계" in js.doc["problems"][0]["message"]
        and smoke.trace_count(root, "stub-c") == n0
    )
    assert any("--sample files:7" in x for x in js.next)


def test_sc07b_negative_without_sample_only_the_approval_check_applies(tmp_path):
    root = approval_repo(tmp_path, name="nso", sample_only=False)
    s = stage_state(root)
    print("음성 대조 SC-07b:", s["state"])
    assert s["state"] == "awaiting_approval"


# ════════════════════════ SC-08  승인 값은 정체성 밖 ════════════════════════════════


def full_keys(root):
    assert smoke.pmodel(root, "run", "s", "--run", "r1", "--json").rc == 0
    a = smoke.only_artifact(root, "stub-c", "items-r1")
    m = smoke.manifest(a)
    return _run_key(root), m["derivation_key"], m["content_id"], a


def test_sc08_approval_value_is_outside_identity_and_show_prints_it(tmp_path):
    a = approval_repo(tmp_path, name="a", approval="D2-0001@aaaaaaaaaaaa")
    b = approval_repo(tmp_path, name="b", approval="D2-0002@bbbbbbbbbbbb")
    ka, kb = full_keys(a), full_keys(b)
    assert ka[:3] == kb[:3], (ka[:3], kb[:3])
    ctx = json.loads((ka[3] / "logs/run_context.json").read_text(encoding="utf-8"))
    assert ctx["params_ignored"] == {"full_run_approval": "D2-0001@aaaaaaaaaaaa"}
    short = "/".join(ka[3].parts[-3:])
    shown = smoke.pmodel(a, "show", short).stdout
    line = next(
        (ln for ln in shown.splitlines() if "다시 만드는 명령" in ln or "pmodel tool stub-c" in ln),
        "",
    )
    assert (
        "+full_run_approval=D2-0001@aaaaaaaaaaaa" in line
        and "-c " in line
        and "resolved_config.yaml" in line
    ), shown


def test_sc08_negative_approval_in_run_key_would_make_two_runs_differ(tmp_path):
    """approval 을 cache_ignore 에 두지 않은(= run_key 성분이 된) 도구 대역 → 같은 비교가 달라짐을 잡는다."""
    strip = {
        "stub-c": lambda t: t.replace('cache_ignore = ["full_run_approval"]', "cache_ignore = []")
    }

    def mk(name, ap):
        return sc_repo.make_sc_repo(
            tmp_path,
            name=name,
            toml_edit=strip,
            recipe_edit=one_run,
            config_edit=lambda c: c["stub"].update(approval=ap),
        )

    a, b = mk("na", "D2-0001@aaaaaaaaaaaa"), mk("nb", "D2-0002@bbbbbbbbbbbb")
    ra = smoke.pmodel(a, "run", "s", "--run", "r1", "--json")
    rb = smoke.pmodel(b, "run", "s", "--run", "r1", "--json")
    assert ra.rc == rb.rc == 0
    print("음성 대조 SC-08: run_key 같음?", _run_key(a) == _run_key(b))
    assert _run_key(a) != _run_key(b)


# ════════════════════════ SC-09  사전 점검은 외삽 알림을 내지 않음 ═══════════════════


def ext_in(root, res) -> bool:
    if "extrapolation_exceeded" in res.alerts():
        return True
    return any(
        "extrapolation_exceeded" in p.read_text(encoding="utf-8", errors="replace")
        for p in (root / "output" / "_runs").rglob("events.jsonl")
    )


def sampled(tmp_path, extrap, name="x"):
    root = sc_repo.make_sc_repo(tmp_path, name=name, recipe_edit=one_run)
    r = smoke.pmodel(
        root,
        "run",
        "s",
        "--run",
        "r1",
        "--sample",
        "files:1",
        "--json",
        extra_env={"PMODEL_STUB_EXTRAP_WALL": str(extrap)},
    )
    assert r.rc == 0, str(r)
    return root


SLOW = {"PMODEL_STUB_SLEEP": "3"}


@pytest.mark.slow
def test_sc09_precheck_only_never_raises_extrapolation_alert(tmp_path):
    root = sampled(tmp_path, 1.0)  # 한계 = 1.0 × 2.0 = 2 초, 사전 점검은 3 초
    r = smoke.pmodel(root, "run", "s", "--run", "r1", "--precheck-only", "--json", extra_env=SLOW)
    assert r.rc == 0 and not ext_in(root, r), r.alerts()


@pytest.mark.slow
def test_sc09_negative_full_run_of_same_duration_does_alert(tmp_path):
    root = sampled(tmp_path, 1.0)
    r = smoke.pmodel(root, "run", "s", "--run", "r1", "--json", extra_env=SLOW)
    print("음성 대조 SC-09: 같은 시간의 전체 실행 알림 =", r.alerts())
    assert ext_in(root, r)


# ════════════════════════ SC-10  승격 거부 문구의 옵션 이름 ═══════════════════════


@pytest.mark.parametrize(("opt", "other"), [("--limit", "--sample"), ("--sample", "--limit")])
def test_sc10_promotion_refusal_names_the_option_used(tmp_path, opt, other):
    from pmodel_core import config

    root = sc_repo.make_sc_repo(tmp_path, recipe_edit=one_run)
    arg = ["1"] if opt == "--limit" else ["files:1"]
    assert smoke.pmodel(root, "run", "s", "--run", "r1", opt, *arg, "--json").rc == 0
    msg = "\n".join(config.promotion_problems(smoke.only_artifact(root, "stub-c", "items-r1")))
    print(f"SC-10 ({opt}):", msg[:140])
    assert opt in msg and other not in msg and "원천 단계" not in msg and "그 단계를" in msg


def test_sc10_negative_wrong_option_name_assertion_fails(tmp_path):
    from pmodel_core import config

    root = sc_repo.make_sc_repo(tmp_path, recipe_edit=one_run)
    assert smoke.pmodel(root, "run", "s", "--run", "r1", "--limit", "1", "--json").rc == 0
    msg = "\n".join(config.promotion_problems(smoke.only_artifact(root, "stub-c", "items-r1")))
    with pytest.raises(
        AssertionError
    ):  # --limit 으로 만든 산출물에 --sample 을 기대하는 단언은 잡힘
        assert "--sample" in msg


# ════════════════════════ SC-11  spine 은 외삽값을 다시 셈하지 않음 ═════════════════


def full_alert(tmp_path, name, extrap, env=SLOW):
    root = sc_repo.make_sc_repo(tmp_path, name=name, recipe_edit=one_run)
    sample_env = {"PMODEL_STUB_EXTRAP_WALL": str(extrap)} if extrap is not None else {}
    assert (
        smoke.pmodel(
            root, "run", "s", "--run", "r1", "--sample", "files:1", "--json", extra_env=sample_env
        ).rc
        == 0
    )
    r = smoke.pmodel(root, "run", "s", "--run", "r1", "--json", extra_env=env)
    assert r.rc == 0, str(r)
    return ext_in(root, r)


@pytest.mark.slow
def test_sc11_limit_is_exactly_measure_times_factor(tmp_path):
    assert full_alert(tmp_path, "below", 1.2) is True  # 한계 2.4 초 < 실행 3 초
    assert (
        full_alert(tmp_path, "above", 2.6) is False
    )  # 한계 5.2 초 > 실행 3 초(기동·대기 여유 포함) — 표본 시간×비율이었다면 알림이 남


@pytest.mark.slow
def test_sc11_negative_recomputing_from_sample_time_gives_a_different_answer(tmp_path):
    """표본 measures 를 안 건드린(= 표본 시간 × 비율 로 스스로 곱해도 같은 값인) 경우는 한계가 작아 알림이 남 —
    2.6 을 적은 위 시험이 같은 실행 시간에서 알림이 없는 것과 대비되어, 값을 읽지 않고 스스로 곱하는 구현은 잡힌다."""
    assert full_alert(tmp_path, "unset", None) is True


# ════════════════════════ SC-12  show 의 measure 뜻·고정 몫 ═══════════════════════


def show_text(root, art: Path) -> str:
    return smoke.pmodel(root, "show", "/".join(art.parts[-3:])).stdout


def test_sc12_show_prints_measure_meaning_and_fixed_seconds(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, recipe_edit=one_run)
    assert smoke.pmodel(root, "run", "s", "--run", "r1", "--sample", "files:1", "--json").rc == 0
    t = show_text(root, smoke.only_artifact(root, "stub-c", "items-r1"))
    assert (
        "뜻 글: stub-c.items 의 시험용 설명" in t and "뜻 글: stub-c.score 의 시험용 설명" in t
    ), t
    assert "fixed_seconds" in t and "basis" in t, t
    js = smoke.pmodel(
        root, "show", "/".join(smoke.only_artifact(root, "stub-c", "items-r1").parts[-3:]), "--json"
    )
    assert "뜻 글" not in json.dumps(js.doc, ensure_ascii=False)  # --json 의 키·모양은 그대로


def test_sc12_negative_without_meaning_file_shows_names_only(tmp_path):
    root = sc_repo.make_sc_repo(tmp_path, recipe_edit=one_run)
    assert (
        smoke.pmodel(
            root,
            "run",
            "s",
            "--run",
            "r1",
            "--sample",
            "files:1",
            "--json",
            extra_env={"PMODEL_STUB_NO_MEANING": "1"},
        ).rc
        == 0
    )
    art = smoke.only_artifact(root, "stub-c", "items-r1")
    assert not (art / "logs" / "measures_meaning.json").exists()
    t = show_text(root, art)
    print("음성 대조 SC-12: 뜻 파일 없는 산출물 화면에 뜻 글 =", "뜻 글" in t)
    assert "stub-c.items" in t and "뜻 글" not in t and "시험용 설명" not in t
