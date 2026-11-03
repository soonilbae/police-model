# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험 안에서 늦게 import(수집이 구현 도중 상태에 깨지지 않게)
"""runner·cli 단위 시험(S2-A) — tiny 레시피 + stub 도구 둘로 `python -m pmodel_core.cli` 를 하위 프로세스로.

수용 시험 A01~A29 는 test-engineer 몫(packages/pmodel-testing). 여기는 구현자 쪽 확인만.
"""

import json
import re
import subprocess
import sys

import pytest
from pmodel_core import cli

smoke = pytest.importorskip("pmodel_testing.smoke")

pytestmark = pytest.mark.slow  # tiny 저장소 종단(CLI 로 단계 실행) — 전체 명령·CI 전체 잡에서 돈다


def _fix(root):
    """fixture 가 고쳐지기 전 판에서도 돌게(이 시험의 사본에서만): YAML `on:` 키, stub-b 의 명령별 역할 키. 고친 판에서는 아무 일도 안 함."""
    c = root / "recipes/tiny/config.yaml"
    c.write_text(re.sub(r"^  on: ", '  "on": ', c.read_text(), flags=re.M))
    t = root / "tools/stub-b/tool.toml"
    t.write_text(re.sub(r'^command = "(\w+)"', r'commands = ["\1"]', t.read_text(), flags=re.M))
    o = (
        root / "recipes/tiny/outdated.toml"
    )  # D2-0143 — 규칙 표는 레시피 쪽(fixture 에 없으면 police 표를 빌림)
    if not o.is_file():
        o.write_text((smoke.PKG.parents[1] / "recipes/police/outdated.toml").read_text())
    return root


@pytest.fixture
def repo(tmp_path):
    return _fix(smoke.make_repo(tmp_path))


def run(root, *args, **kw):
    r = smoke.pmodel(root, *args, "--json", **kw)
    assert r.doc is not None and r.doc["schema"] == "pmodel.cli/1", str(r)
    assert r.doc["exit_code"] == r.rc
    return r


def test_smoke_promote_resolve_reuse(repo):
    r = run(repo, "run", "make")
    assert r.rc == 0 and {x["state"] for x in r.doc["result"]["runs"]} == {"completed"}
    assert {e["alias"] for e in smoke.ledger(repo, "promotions")} == {"gate_passed"}
    r = run(repo, "run", "evaluate")
    assert r.rc == 0 and r.next and r.next[0].startswith("pmodel decide approve-")
    n = len(smoke.attempts(repo, "evaluate", "easy"))
    r = run(repo, "run", "evaluate")
    assert (
        r.doc["result"]["runs"][0]["state"] == "reused"
        and len(smoke.attempts(repo, "evaluate", "easy")) == n
    )
    assert [e for e in smoke.events(repo, "evaluate", "easy") if e["event"] == "rejudged"]


def test_reproducible_two_roots(tmp_path):
    a, b = _fix(smoke.make_repo(tmp_path, name="a")), _fix(smoke.make_repo(tmp_path, name="b"))
    for root in (a, b):
        assert run(root, "run", "make").rc == 0
    assert smoke.differs(smoke.artifacts(a), smoke.artifacts(b)) == []


def test_resume_after_crash(repo):
    r = run(repo, "run", "make", "--run", "main", extra_env={"PMODEL_STUB_CRASH_AFTER": "1"})
    assert r.rc == 6 and r.codes == ["unclassified_failure"]
    assert run(repo, "status", "--stage", "make").doc["result"]["stages"][0]["state"] == "failed"
    assert run(repo, "run", "make", "--run", "main").rc == 0
    plan = smoke.read_json(smoke.attempts(repo, "make", "main")[-1] / "plan.json")
    assert smoke.resumed(plan)
    assert smoke.manifest(smoke.only_artifact(repo, "stub-a", "items-main"))["resumed_from"]


def test_running_already_running_cancel(repo):
    p = smoke.popen_pmodel(
        repo, "run", "make", "--run", "easy", "--json", extra_env={"PMODEL_STUB_SLEEP": "20"}
    )
    try:
        assert smoke.wait_for(
            lambda: (smoke.run_dir(repo, "make", "easy") / "attempt_001" / "handle.json").is_file()
        )
        assert (
            run(repo, "status", "--stage", "make").doc["result"]["stages"][0]["state"] == "running"
        )
        assert run(repo, "run", "make", "--run", "easy").codes == ["already_running"]
        assert (
            run(repo, "run", "make", "--run", "easy", "--cancel").doc["result"]["runs"][0]["state"]
            == "cancelled"
        )
        out, _ = p.communicate(timeout=60)
    finally:
        p.kill()
    assert json.loads(out)["problems"][0]["code"] == "run_failed"


def test_stale_code_change_and_next(repo):
    assert run(repo, "next").doc["result"]["executed"] is False
    assert run(repo, "next", "--yes").doc["result"]["executed"] is True
    with open(repo / "tools/stub-a/src/pmodel_stub_a/params.py", "a") as f:
        f.write("# 주석 한 줄\n")
    st = run(repo, "status", "--stage", "make").doc["result"]["stages"][0]
    assert st["state"] == "stale" and st["runs"][0]["reason"] == "낡음: 코드 판 변경"
    assert (
        run(repo, "status", "--stage", "evaluate").doc["result"]["stages"][0]["state"] != "stale"
    )  # 하류로 안 번짐


def test_revoke_blocks_paths_and_accept_risk(repo):
    run(repo, "run", "make")
    run(repo, "run", "evaluate")
    d = smoke.only_artifact(repo, "stub-a", "items-easy")
    assert (
        run(
            repo,
            "decide",
            "--revoke",
            "/".join(d.parts[-3:]),
            "--reason",
            "x",
            "--evidence",
            "e",
            "--by",
            "t",
        ).rc
        == 0
    )
    for stage in ("evaluate", "serve"):
        r = run(repo, "run", stage)
        assert (
            r.rc == 1
            and r.codes == ["upstream_revoked"]
            and r.next[0].startswith("pmodel decide revoked-")
        )
    items = run(repo, "decide").doc["result"]["items"]
    appr = next(i["id"] for i in items if i["kind"] == "approve")
    r = run(repo, "decide", appr, "--choose", "approve", "--evidence", "e", "--by", "t")
    assert r.rc == 1 and r.codes == ["upstream_revoked"]
    led = (repo / "recipes/tiny/ledger/decisions.jsonl").read_text()
    assert (
        '"kind": "approve"' not in led and '"kind":"approve"' not in led
    )  # 막힌 승인은 결정 장부에도 남기지 않음
    serve = next(i["id"] for i in items if i["kind"] == "revoked" and i["stage"] == "serve")
    r = run(repo, "decide", serve, "--choose", "accept_risk", "--evidence", "e", "--by", "t")
    rid = r.doc["result"]["decision"]["id"]
    assert r.next == [f"pmodel run serve --accept-risk {rid}"]
    assert run(repo, "run", "serve", "--accept-risk", rid).rc == 0
    assert run(repo, "run", "evaluate", "--accept-risk", rid).codes == [
        "upstream_revoked"
    ]  # 다른 경로는 그대로
    assert [e for e in smoke.ledger(repo, "promotions") if e["event"] == "accept_risk_used"]


def test_sealed_open_and_once(repo):
    run(repo, "run", "make")
    r = run(repo, "run", "pilot")
    assert r.codes == ["sealed_decision_missing"] and r.next[0].startswith("pmodel decide sealed-")
    sid = r.next[0].split()[-1]
    item = next(i for i in run(repo, "decide").doc["result"]["items"] if i["id"] == sid)
    pre = item["refs"][
        "preregistration"
    ]  # 그 단계 frozen 게이트의 frozen_decision 을 미리 채워 보임
    assert run(
        repo,
        "decide",
        sid,
        "--choose",
        "open",
        "--evidence",
        "e",
        "--by",
        "t",
        "--preregistration",
        "P-1",
    ).codes == ["decision_invalid"]
    rid = run(
        repo,
        "decide",
        sid,
        "--choose",
        "open",
        "--evidence",
        "e",
        "--by",
        "t",
        "--preregistration",
        pre,
    ).doc["result"]["decision"]["id"]
    assert run(repo, "run", "pilot", "--open-sealed", rid).rc == 0
    ev = [e["event"] for e in smoke.ledger(repo, "access")]
    assert "token_issued" in ev and "token_used" in ev
    assert smoke.attempts(repo, "pilot", "gate")[0].joinpath("rc").read_text().strip() == "0"


def test_sample_limit_and_not_supported(repo):
    r = run(repo, "run", "make", "--run", "easy", "--sample", "files:1")
    assert r.rc == 0 and (smoke.run_dir(repo, "make", "easy") / "status.sample.json").is_file()
    assert not smoke.ledger(repo, "promotions")  # 표본은 승격하지 않음
    assert run(repo, "run", "evaluate", "--sample", "files:1").codes == ["sample_not_supported"]
    r = run(repo, "run", "make", "--run", "easy")
    assert "pilot_missing" not in r.alerts()
    assert run(repo, "run", "make", "--sample", "files:0").codes == ["input_invalid"]


def test_tool_dev_run_and_params_table(repo):
    run(repo, "run", "make", "--run", "easy")
    rc = next((repo / "output/stub-a/items-easy").glob("*/resolved_config.yaml"))
    r = run(repo, "tool", "stub-a", "make", "-c", str(rc))
    assert (
        r.rc == 0
        and (repo / "output/_dev_runs/stub-a.make").is_dir()
        and not (repo / "output/_runs/stub-a.make").exists()
    )
    assert run(repo, "tool", "stub-a", "make", "-c", str(rc), "nokey=1").codes == ["input_invalid"]
    assert run(repo, "tool", "stub-a", "--params-table", "--check").rc == 0


def test_index_and_show(repo):
    run(repo, "run", "make")
    a = run(repo, "index").doc["result"]["digest"]
    (repo / "output/_registry/registry.db").unlink()
    assert run(repo, "index").doc["result"]["digest"] == a and run(repo, "index", "--check").rc == 0
    for t in ("gates", "access", "config", "make", "stub-a/items-easy@gate_passed"):
        assert run(repo, "show", t).rc == 0, t


def test_yaml_nonstring_key_and_typo(tmp_path):
    root = _fix(smoke.make_repo(tmp_path))
    with open(root / "recipes/tiny/config.yaml", "a") as f:
        f.write("switch:\n  on: true\n")  # YAML 1.1 — 키 `on` 이 참·거짓(True)으로 읽힌다
    r = run(root, "status")
    assert r.rc == 2 and r.codes == ["config_invalid"] and "YAML" in r.doc["problems"][0]["message"]
    p = subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", "stauts"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 2 and "pmodel status" in p.stdout


def test_outdated_first(repo):
    (repo / "recipes/tiny/config.local.yaml").write_text(
        "rights_law_precedent_admrul: x\nnope: 1\n"
    )
    for cmd in (
        ["run", "make"],
        ["status"],
        ["next"],
        ["decide"],
        ["show", "config"],
        ["tool", "stub-a", "make"],
    ):
        r = run(repo, *cmd)
        assert r.rc == 2 and r.codes[0] == "outdated_key", cmd
    assert not (repo / "output/_runs").exists()


def test_precheck_only_is_not_completion(repo):
    """D2-0145 ①② — 시작 전 검사는 완료가 아니고 봉인 1회를 쓰지 않는다(감사 K1·K2)."""
    r = run(repo, "run", "make", "--run", "easy", "--precheck-only")
    assert r.rc == 0 and r.doc["result"]["runs"][0]["state"] == "precheck_ok"
    assert (
        smoke.read_json(smoke.attempts(repo, "make", "easy")[0] / "plan.json")["precheck_only"]
        is True
    )
    assert run(repo, "status", "--stage", "make").doc["result"]["stages"][0]["state"] == "ready"
    assert run(repo, "next").doc["result"]["stage"] == "make"
    r = run(repo, "run", "make")
    assert r.rc == 0 and not any(x["resumed"] for x in r.doc["result"]["runs"])
    r = run(repo, "run", "pilot", "--precheck-only")
    assert r.codes == ["sealed_decision_missing"]  # 시작 전 검사도 봉인 조건을 본다
    sid = r.next[0].split()[-1]
    item = next(i for i in run(repo, "decide").doc["result"]["items"] if i["id"] == sid)
    rid = run(
        repo,
        "decide",
        sid,
        "--choose",
        "open",
        "--evidence",
        "e",
        "--by",
        "t",
        "--preregistration",
        item["refs"]["preregistration"],
    ).doc["result"]["decision"]["id"]
    assert run(repo, "run", "pilot", "--open-sealed", rid, "--precheck-only").rc in (0, 2, 6)
    assert not [
        e for e in smoke.ledger(repo, "access") if e["event"].startswith("token")
    ]  # 토큰 없음
    assert run(repo, "run", "pilot", "--open-sealed", rid).rc == 0  # 1회를 쓰지 않음
    assert run(repo, "run", "pilot", "--limit", "1").codes == ["sealed_sample_refused"]


def test_show_does_not_block_and_codes(repo):
    run(repo, "run", "make")
    d = smoke.only_artifact(repo, "stub-a", "items-easy")
    run(
        repo,
        "decide",
        "--revoke",
        "/".join(d.parts[-3:]),
        "--reason",
        "x",
        "--evidence",
        "e",
        "--by",
        "t",
    )
    r = run(repo, "show", "stub-a/items-easy@gate_passed")
    assert r.rc == 0 and r.doc["result"]["revoked_ancestors"]
    r = run(repo, "show", "stub-a/items-easy/000000000000")
    assert (
        r.codes == ["input_invalid"]
        and "받는 꼴" in r.doc["problems"][0]["next"] + r.doc["problems"][0]["message"]
    )
    (d / "items" / next(p.name for p in (d / "items").iterdir())).chmod(0o644)
    f = next(p for p in d.rglob("*.jsonl"))
    f.chmod(0o644)
    f.write_text(f.read_text() + "\n")
    assert run(repo, "show", "/".join(d.parts[-3:]), "--verify").codes[0] == "artifact_invalid"


def test_accept_risk_explicit_and_risked_status(repo):
    run(repo, "run", "make")
    run(repo, "run", "evaluate")
    d = smoke.only_artifact(repo, "stub-a", "items-easy")
    run(
        repo,
        "decide",
        "--revoke",
        "/".join(d.parts[-3:]),
        "--reason",
        "x",
        "--evidence",
        "e",
        "--by",
        "t",
    )
    items = run(repo, "decide").doc["result"]["items"]
    appr = next(i["id"] for i in items if i["kind"] == "approve")
    prom = next(
        i["id"] for i in items if i["kind"] == "revoked" and i["refs"]["actions"] == ["promote"]
    )
    rid = run(repo, "decide", prom, "--choose", "accept_risk", "--evidence", "e", "--by", "t").doc[
        "result"
    ]["decision"]["id"]
    assert run(
        repo, "decide", appr, "--choose", "approve", "--evidence", "e", "--by", "t"
    ).codes == ["upstream_revoked"]  # 묵시 사용 없음
    assert (
        run(
            repo,
            "decide",
            appr,
            "--choose",
            "approve",
            "--evidence",
            "e",
            "--by",
            "t",
            "--accept-risk",
            rid,
        ).rc
        == 0
    )
    serve = next(
        i["id"]
        for i in run(repo, "decide").doc["result"]["items"]
        if i["kind"] == "revoked" and i["stage"] == "serve"
    )
    sid = run(repo, "decide", serve, "--choose", "accept_risk", "--evidence", "e", "--by", "t").doc[
        "result"
    ]["decision"]["id"]
    assert run(repo, "run", "serve", "--accept-risk", sid).rc == 0
    st = run(repo, "status", "--stage", "serve").doc["result"]["stages"][0]
    assert st["state"] == "done" and sid in st["runs"][0]["reason"]
    assert not [
        i
        for i in run(repo, "decide").doc["result"]["items"]
        if i["kind"] == "revoked" and i["refs"]["actions"] == ["serve"]
    ]


def test_sealed_spent_blocks_with_8(repo):
    run(repo, "run", "make")
    sid = run(repo, "run", "pilot").next[0].split()[-1]
    item = next(i for i in run(repo, "decide").doc["result"]["items"] if i["id"] == sid)
    rid = run(
        repo,
        "decide",
        sid,
        "--choose",
        "open",
        "--evidence",
        "e",
        "--by",
        "t",
        "--preregistration",
        item["refs"]["preregistration"],
    ).doc["result"]["decision"]["id"]
    assert run(repo, "run", "pilot", "--open-sealed", rid).rc == 0
    t = repo / "tools/stub-b/src/pmodel_stub_b/params.py"
    t.write_text(t.read_text() + "# 코드 한 줄 — run_key 가 바뀜\n")
    st = run(repo, "status", "--stage", "pilot").doc["result"]["stages"][0]
    assert st["state"] == "blocked" and "봉인 이미 엶" in st["runs"][0]["reason"]
    for args in (["--open-sealed", rid], []):  # 결정이 있든 없든 한 길(끝 8)
        r = run(repo, "run", "pilot", *args)
        assert r.rc == 8 and r.codes == ["sealed_already_opened"] and "pmodel show access" in r.next


def test_ask_eof_is_cancel(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda q: (_ for _ in ()).throw(EOFError))
    with pytest.raises(cli.Cancelled) as e:
        cli.ask("? ")
    assert e.value.problems[0].code == "cancelled_by_user" and cli._EXIT["cancelled_by_user"] == 5
    monkeypatch.setattr("builtins.input", lambda q: "  ")
    with pytest.raises(cli.Cancelled):
        cli.ask("? ")


def test_completion_needs_valid_manifest(repo):
    """D2-0145 ① — 끝 코드 0·status completed 여도 manifest 가 유효하지 않으면 끝남이 아니다."""
    run(repo, "run", "make", "--run", "easy")
    m = smoke.only_artifact(repo, "stub-a", "items-easy") / "manifest.json"
    m.chmod(0o644)
    doc = json.loads(m.read_text())
    doc["rights"] = {"train": "maybe"}
    m.write_text(json.dumps(doc))
    runs = run(repo, "status", "--stage", "make").doc["result"]["stages"][0]["runs"]
    assert next(r for r in runs if r["run_id"] == "easy")["state"] != "done"
    (repo / "recipes/tiny/config.local.yaml").write_text(
        "stub:\n  score: 0.5\n"
    )  # 설정을 바꿔도 「낡음」이 아님 — 완료가 없었음(K10)
    runs = run(repo, "status", "--stage", "make").doc["result"]["stages"][0]["runs"]
    assert next(r for r in runs if r["run_id"] == "easy")["state"] == "ready"


def test_broken_token_file_is_run_record_invalid(repo):
    """L7 — 깨진 봉인 토큰 파일은 traceback 이 아니라 run_record_invalid(끝 2, 그 파일)."""
    run(repo, "run", "make")
    rid = _open(repo)
    run(repo, "run", "pilot", "--open-sealed", rid, extra_env={"PMODEL_STUB_CRASH": "after_access"})
    tok = next((repo / "output/_registry/access/tokens").glob("*.json"))
    tok.chmod(0o600)
    tok.write_text("{broken")
    for args in (["run", "pilot", "--open-sealed", rid], ["status", "--stage", "pilot"]):
        r = run(repo, *args)
        assert (
            r.rc == 2
            and r.codes == ["run_record_invalid"]
            and r.doc["problems"][0]["where"] == str(tok)
        ), args


def _open(repo, stage="pilot"):
    sid = run(repo, "run", stage).next[0].split()[-1]
    item = next(i for i in run(repo, "decide").doc["result"]["items"] if i["id"] == sid)
    args = (
        ["--preregistration", item["refs"]["preregistration"]]
        if item["refs"].get("preregistration")
        else []
    )
    return run(repo, "decide", sid, "--choose", "open", "--evidence", "e", "--by", "t", *args).doc[
        "result"
    ]["decision"]["id"]


def test_same_run_key_consumed_is_one_path(repo):
    """D2-0146 ② — 같은 run_key 로 토큰을 쓰고 죽은 실행도 「이미 엶」: status 막힘·next·run 모두 끝 8(감사 K9)."""
    run(repo, "run", "make")
    rid = _open(repo)
    r = run(
        repo, "run", "pilot", "--open-sealed", rid, extra_env={"PMODEL_STUB_CRASH": "after_access"}
    )
    assert r.rc != 0
    st = run(repo, "status", "--stage", "pilot").doc["result"]["stages"][0]
    assert (
        st["state"] == "blocked"
        and "봉인 이미 엶" in st["runs"][0]["reason"]
        and "pmodel show access" in st["next"]
    )
    assert run(repo, "run", "pilot", "--open-sealed", rid).rc == 8
    run(repo, "run", "evaluate")
    run(
        repo,
        "decide",
        next(i["id"] for i in run(repo, "decide").doc["result"]["items"] if i["kind"] == "approve"),
        "--choose",
        "approve",
        "--evidence",
        "e",
        "--by",
        "t",
    )
    n = run(repo, "next")
    assert n.rc == 8 and n.codes == ["sealed_already_opened"]
    assert run(repo, "run", "pilot", "--limit", "1").next == [
        f"pmodel run pilot --open-sealed {rid}"
    ]


def test_final_heldout_opens_without_preregistration(repo):
    run(repo, "run", "make")
    assert _open(repo, "report").startswith("R-")


def test_non_tty_and_input_codes(repo):
    for cmd in (["next"], ["decide"]):
        p = subprocess.run(
            [sys.executable, "-m", "pmodel_core.cli", *cmd],
            cwd=repo,
            env=smoke.env(repo),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert p.returncode == 0 and "Traceback" not in p.stdout + p.stderr, cmd
    assert not smoke.attempts(repo, "make", "easy")  # 터미널이 아니면 실행하지 않음
    r = run(repo, "run", "mkae")
    assert r.codes == ["input_invalid"] and "make" in r.doc["problems"][0]["message"]
    assert run(
        repo,
        "decide",
        "--revoke",
        "stub-a/nope/000000000000",
        "--reason",
        "x",
        "--evidence",
        "e",
        "--by",
        "t",
    ).codes == ["input_invalid"]
    assert "None" not in json.dumps(run(repo, "status").doc["next"])


def test_run_record_unreadable_is_2(repo):
    run(repo, "run", "make", "--run", "easy")
    (smoke.attempts(repo, "make", "easy")[0] / "plan.json").write_text("{broken")
    r = run(repo, "status", "--stage", "make")
    assert (
        r.rc == 2
        and r.codes == ["run_record_invalid"]
        and r.doc["problems"][0]["where"].endswith("plan.json")
    )


def test_ask_default_enter(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda q: "")
    assert cli.ask("번호: ", "R-1") == "R-1" and cli.ask("번호: ", "") == ""


def _compat_edit(repo, compat: bool):
    t = repo / "tools/stub-a/tool.toml"
    s = t.read_text().replace("contract_version = 1", "contract_version = 2", 1)
    t.write_text(s + ("\n[compat]\ncompatible_from = 1\n" if compat else ""))


def test_compat_done_not_stale_and_no_rerun_advice(repo):
    assert run(repo, "run", "make").rc == 0
    n = len(smoke.attempts(repo, "make", "easy"))
    _compat_edit(repo, compat=True)
    st = run(repo, "status", "--stage", "make").doc["result"]["stages"][0]
    assert st["state"] == "done" and all(
        r["reason"].startswith("끝남(호환 — 계약 판 1 산출물, 지금 판 2") for r in st["runs"]
    ), st
    assert not any(x.startswith("pmodel run make") for x in st["next"]), st["next"]
    assert (
        run(repo, "next").doc["result"].get("stage") != "make"
    )  # next 가 make 의 재실행을 권하지 않음
    assert (
        len(smoke.attempts(repo, "make", "easy")) == n
    )  # 아무것도 다시 돌지 않음(2단계 재사용도 아님)
    assert {e["alias"] for e in smoke.ledger(repo, "promotions")} == {
        "gate_passed"
    }  # 승격 사건 그대로


def test_compat_off_stays_stale_when_output_rules_change(repo):
    """음성 대조: [compat] 가 없는(출력을 바꾸는 판) 도구는 판이 올라가면 지금처럼 낡음."""
    assert run(repo, "run", "make").rc == 0
    _compat_edit(repo, compat=False)
    st = run(repo, "status", "--stage", "make").doc["result"]["stages"][0]
    assert st["state"] == "stale" and st["runs"][0]["reason"].startswith("낡음"), st


@pytest.mark.parametrize("extra", [(), ("--rebuild-compatible",)])
def test_standalone_done_run_is_not_relaunched(repo, extra):
    """RP2: spine 실행 기록(attempt) 없이 산출물만 있는 run(= 단독 실행으로 만든 것)은 「끝남」 — pmodel run 이 다시 띄우지 않음."""
    import shutil

    assert run(repo, "run", "make", "--run", "easy").rc == 0
    rd = smoke.run_dir(repo, "make", "easy")
    for a in rd.glob("attempt_*"):
        shutil.rmtree(a)  # 단독 실행 산출물 흉내 — status.json 만 남음
    assert not list(rd.glob("attempt_*"))
    st = run(repo, "status", "--stage", "make").doc["result"]["stages"][0]
    assert "단독 실행" in next(r["reason"] for r in st["runs"] if r["run_id"] == "easy")
    r = run(repo, "run", "make", "--run", "easy", *extra)
    row = r.doc["result"]["runs"][0]
    assert (
        r.rc == 0
        and row["state"] == "already_done"
        and "단독 실행" in row["note"]
        and row["outputs"]
    ), r.doc
    assert not list(rd.glob("attempt_*")), "끝남 run 을 다시 띄웠음"


def _compatible_code_change(repo):
    """계약·파라미터는 유지하고 코드 지문만 바꾸는 호환 수정."""
    tool = repo / "tools/stub-a/tool.toml"
    tool.write_text(tool.read_text() + "\n[compat]\ncompatible_from = 1\n")
    source = repo / "tools/stub-a/src/pmodel_stub_a/params.py"
    source.write_text(source.read_text() + "\n# 출력 규칙을 유지하는 호환 수정\n")


def test_rebuild_compatible_runs_executor_without_changing_default(repo):
    assert run(repo, "run", "make", "--run", "easy").rc == 0
    attempts = smoke.attempts(repo, "make", "easy")
    old_key = smoke.read_json(attempts[-1] / "plan.json")["run_key"]
    approved = [r for r in smoke.ledger(repo, "promotions") if r["alias"] == "approved"]
    _compatible_code_change(repo)
    default = run(repo, "run", "make", "--run", "easy")
    assert default.rc == 0 and default.doc["result"]["runs"][0]["state"] == "already_done"
    assert len(smoke.attempts(repo, "make", "easy")) == len(attempts)
    rebuilt = run(repo, "run", "make", "--run", "easy", "--rebuild-compatible")
    assert rebuilt.rc == 0 and rebuilt.doc["result"]["runs"][0]["state"] == "completed", rebuilt.doc
    fresh = smoke.attempts(repo, "make", "easy")
    assert len(fresh) == len(attempts) + 1 and (fresh[-1] / "handle.json").is_file()
    assert smoke.read_json(fresh[-1] / "plan.json")["run_key"] != old_key
    assert [r for r in smoke.ledger(repo, "promotions") if r["alias"] == "approved"] == approved


def test_rebuild_compatible_preserves_same_key_completed_reuse(repo):
    assert run(repo, "run", "make", "--run", "easy").rc == 0
    assert run(repo, "run", "evaluate").rc == 0
    before = smoke.attempts(repo, "evaluate", "easy")
    rebuilt = run(repo, "run", "evaluate", "--rebuild-compatible")
    assert rebuilt.rc == 0 and rebuilt.doc["result"]["runs"][0]["state"] == "reused"
    assert smoke.attempts(repo, "evaluate", "easy") == before


@pytest.mark.parametrize("extra", [(), ("--rebuild-compatible",)])
def test_incompatible_code_change_still_executes_normally(repo, extra):
    assert run(repo, "run", "make", "--run", "easy").rc == 0
    before = smoke.attempts(repo, "make", "easy")
    source = repo / "tools/stub-a/src/pmodel_stub_a/params.py"
    source.write_text(source.read_text() + "\n# 호환 선언 없는 코드 변경\n")
    result = run(repo, "run", "make", "--run", "easy", *extra)
    assert result.rc == 0 and result.doc["result"]["runs"][0]["state"] == "completed"
    assert len(smoke.attempts(repo, "make", "easy")) == len(before) + 1


def test_rebuild_compatible_still_checks_approval_gap(repo, monkeypatch):
    from dataclasses import replace

    from pmodel_core import config, recipe, runner

    assert run(repo, "run", "make", "--run", "easy").rc == 0
    _compatible_code_change(repo)
    bundle = recipe.load_bundle(config.load_settings(repo))
    before = smoke.attempts(repo, "make", "easy")
    actual_gap, checked = runner._gap, []

    def require_approval(bundle, plan, detected):
        # cache_ignore 승인 필드가 빈 도구를 흉내 내되 실제 _gap 판정을 거친다.
        bundle.tools[plan.tool] = replace(bundle.tools[plan.tool], approval_param="approval")
        checked.append(plan.run_id)
        return actual_gap(bundle, replace(plan, params={**plan.params, "approval": None}), detected)

    monkeypatch.setattr(runner, "_gap", require_approval)
    result = runner.run_stage(bundle, "make", run_ids=["easy"], rebuild_compatible=True)
    assert checked == ["easy"] and [p.code for p in result.problems] == ["human_input_needed"]
    assert not result.runs and smoke.attempts(repo, "make", "easy") == before


def test_jobs_and_approval_lines_flags_parse_end_to_end(repo):
    r = run(repo, "run", "make", "--jobs", "2")
    assert r.rc == 0 and {x["state"] for x in r.doc["result"]["runs"]} == {"completed"}
    assert run(repo, "run", "make", "--jobs", "0").codes == ["input_invalid"]
    r = run(repo, "show", "--approval-lines", "make")
    assert r.rc == 0 and r.doc["result"] == {"stage": "make", "approval_lines": []}
    assert run(repo, "show", "--approval-lines", "nope").rc == 2
