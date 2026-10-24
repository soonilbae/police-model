# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 늦은 import, 한글 문자열, print 는 증거
"""P0 spine 2회차 ② — 끝 코드 규약·`status` 의 단계 가두기(spine.md §5.11.4, D2-0151)와
decide 목록의 「끝남」 판정 공용 함수(§5.11.5, D2-0152). test-engineer(T1), 계약만 보고 씀.

기존 시험이 이미 단언하는 「가두지 않는 것」은 여기서 되풀이하지 않는다(그대로 통과해야 함):
- 로드 때 나는 `recipe_invalid`(opens_sealed 잘못) → status 2: `test_p0_sealed.py::test_a11_stage_mismatch_and_recipe_invalid`
- `run_record_invalid` → status 2: `packages/pmodel-core/tests/test_runner_impl.py::test_run_record_unreadable_is_2`·
  `test_broken_token_file_is_run_record_invalid`, `test_p0_d2_0146.py::test_unreadable_run_record_is_run_record_invalid`
음성 대조(가두기 없앰 → 권리 status 시험, completed_outputs 를 _outputs 로 → §5.11.5 시험)는 `test_p0_negative_controls.py`(slow).
"""

from __future__ import annotations

import json
import shutil
import stat
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from pmodel_testing import smoke

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]
STAGES = ["make", "evaluate", "pilot", "report", "serve"]


def jrun(root: Path, *args: str, **kw) -> smoke.Result:
    r = smoke.pmodel(root, *args, "--json", **kw)
    assert r.doc is not None and r.doc.get("schema") == "pmodel.cli/1", str(r)
    assert r.doc["exit_code"] == r.rc and r.doc["ok"] == (r.rc == 0), str(r)
    return r


def human(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pmodel_core.cli", *args],
        cwd=root,
        env=smoke.env(root),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
    )


def text() -> dict:
    import pmodel_core

    return tomllib.loads(
        (Path(pmodel_core.__file__).resolve().parent / "spec/cli_ko.toml").read_text(
            encoding="utf-8"
        )
    )


def rows(r: smoke.Result) -> dict[str, dict]:
    return {s["stage"]: s for s in (r.doc.get("result") or {}).get("stages") or []}


def deploy(root: Path) -> Path:
    smoke.set_local(root, {"project": {"purpose": "deploy"}})
    return root


def blocked_line(stage: str, why: str) -> str:
    return text()["screen"]["status"]["row_blocked"].format(stage=stage, why=why)


def assert_status_reports_all(r: smoke.Result) -> dict[str, dict]:
    """status = 「보고를 끝까지 냈는가」: 끝 0·ok·맨 위 problems 빔·단계 다섯 모두(§5.11.4 표·「--json 은 모양 불변」)."""
    assert r.rc == 0, str(r)
    assert r.doc["problems"] == [], r.doc["problems"]
    st = rows(r)
    assert list(st) == STAGES, list(st)
    for s in st.values():
        assert set(s) >= {"stage", "state", "state_ko", "reasons", "runs", "next"}, sorted(s)
    return st


# ── §5.11.4 ① 배포 목적 + 시험용 권리 — 처음 저장소 ──────────────────────────


@pytest.fixture
def rights_repo(tmp_path) -> Path:
    return deploy(smoke.make_repo(tmp_path))


def test_rights_status_exit0_only_that_stage_blocked(rights_repo):
    r = jrun(rights_repo, "status")
    st = assert_status_reports_all(r)
    mk = st["make"]
    print("권리 status:", {k: (v["state"], v["next"]) for k, v in st.items()})
    assert (mk["state"], mk["state_ko"]) == ("blocked", "막힘"), mk
    assert mk["reasons"], mk
    assert "pmodel run make" in mk["next"], (
        f"「같은 명령」은 pmodel run <그 단계> 로(§5.11.4): {mk['next']}"
    )
    assert "같은 명령" not in mk["next"], mk["next"]
    for s in STAGES[1:]:
        assert st[s]["state"] in ("blocked", "ready", "off"), (
            s,
            st[s],
        )  # 나머지 단계도 계산됨(앞 단계 산출물 없음)
    assert smoke.trace_count(rights_repo) == 0
    one = jrun(rights_repo, "status", "--stage", "make")
    assert one.rc == 0 and one.doc["problems"] == [] and rows(one)["make"]["state"] == "blocked", (
        str(one)
    )


def test_rights_status_screen_says_blocked_rights(rights_repo):
    t = text()
    p = human(rights_repo, "status")
    print("권리 status 화면:\n" + p.stdout)
    assert p.returncode == 0, p.stdout + p.stderr
    lines = p.stdout.splitlines()
    assert blocked_line("make", t["blocked_reason"]["rights_purpose_blocked"]) in lines, (
        "「make: 막힘(권리)」 줄이 없다"
    )
    assert blocked_line("make", "권리") in lines
    for s in STAGES[1:]:
        assert any(ln.strip().startswith(f"{s}:") for ln in lines), f"단계 {s} 줄이 없다"
    pr = t["problem"]["rights_purpose_blocked"]
    assert any(ln.strip().startswith("무엇이:") for ln in lines), "가둔 단계의 「무엇이」 줄이 없다"
    assert any(ln.strip().startswith("다음에 무엇을:") and pr["todo"] in ln for ln in lines), (
        "가둔 단계의 「다음에 무엇을」(todo) 줄이 없다"
    )
    assert t["screen"]["status"]["next"].format(cmd="pmodel run make") in lines, (
        "→ pmodel run make 줄이 없다"
    )
    assert not [ln for ln in lines if ln.startswith("결과:")], "status 끝 0 인데 맺음 줄"


def test_rights_show_stage_is_2(rights_repo):
    r = jrun(rights_repo, "show", "make")
    print("권리 show make:", r.rc, r.codes)
    assert r.rc == 2 and r.codes[:1] == ["rights_purpose_blocked"], str(r)
    ok = jrun(rights_repo, "show", "config")
    assert ok.rc == 0, str(ok)


def test_rights_next_is_2_when_that_stage_is_first(rights_repo):
    r = jrun(rights_repo, "next")
    print("권리 next:", r.rc, r.codes)
    assert r.rc == 2 and r.codes[:1] == ["rights_purpose_blocked"], str(r)
    assert smoke.trace_count(rights_repo) == 0


def test_rights_decide_list_0_with_stage_unreadable(rights_repo):
    r = jrun(rights_repo, "decide")
    al = [a for a in r.doc["alerts"] if a["code"] == "stage_unreadable"]
    print("권리 decide:", r.rc, [(a["where"], a["message"][:60], a["next"]) for a in al])
    assert r.rc == 0 and r.doc["problems"] == [], str(r)
    assert "items" in (r.doc.get("result") or {}), r.doc
    mk = [a for a in al if a["where"] == "make"]
    assert len(mk) == 1, al
    assert mk[0]["message"].startswith("make: ") and len(mk[0]["message"]) > len("make: "), mk
    assert mk[0]["next"] == "pmodel status --stage make", mk
    t = text()
    p = human(rights_repo, "decide")
    assert p.returncode == 0 and t["alert"]["stage_unreadable"]["what"] in p.stdout, p.stdout


# ── ② 이미 돈 단계가 있을 때 — 다른 단계의 항목·상태는 그대로 ──────────────────


def test_rights_after_runs_other_stages_keep_items(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert jrun(root, "run", "make").rc == 0
    assert jrun(root, "run", "evaluate").rc == 0
    deploy(root)
    st = assert_status_reports_all(jrun(root, "status"))
    print("돈 뒤 배포:", {k: v["state"] for k, v in st.items()})
    assert st["make"]["state"] == "blocked", st["make"]
    assert st["evaluate"]["state"] == "decision", st[
        "evaluate"
    ]  # 승인 대기 — 남의 막힘에 끌려가지 않음
    d = jrun(root, "decide")
    assert d.rc == 0, str(d)
    kinds = {(i["kind"], i["stage"]) for i in d.doc["result"]["items"]}
    assert ("approve", "evaluate") in kinds, kinds
    assert [a["where"] for a in d.doc["alerts"] if a["code"] == "stage_unreadable"] == ["make"], (
        d.doc["alerts"]
    )


# ── ③ 남의 문제를 가두지 않음(앞 단계 승인 항목 찾기) ────────────────────────


def test_peer_stage_problem_is_not_confined_here(tmp_path):
    root = deploy(smoke.make_repo(tmp_path))
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    s = rp.read_text(encoding="utf-8")
    old = 'consumes: {suite: "art://stub-a/items-easy@gate_passed"}\n        outputs: {results: results-easy}'
    assert old in s
    rp.write_text(s.replace(old, old.replace("@gate_passed", "@approved")), encoding="utf-8")
    st = assert_status_reports_all(jrun(root, "status"))
    ev = st["evaluate"]
    print("남의 문제:", ev)
    assert ev["state"] == "blocked" and "pmodel run make" in ev["next"], ev
    assert not any("배포" in x or "poc_only" in x for x in ev["reasons"]), (
        f"앞 단계의 권리 문제를 이 단계에 가둠: {ev['reasons']}"
    )
    p = human(root, "status")
    t = text()
    assert (
        blocked_line("evaluate", t["blocked_reason"]["ref_unresolved"]) in p.stdout.splitlines()
    ), p.stdout
    assert blocked_line("make", "권리") in p.stdout.splitlines(), p.stdout


# ── ④ 같은 코드, 난 자리로 가름 — 계획 때 난 recipe_invalid 는 가둠 ────────────


def _break_plan(root: Path, stage: str) -> None:
    """한 단계의 계획 때만 나는 recipe_invalid — params_from_config 가 config 에 없는 키(로드 때 모양 검사는 통과)."""
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    s = rp.read_text(encoding="utf-8")
    if stage == "make":
        new = s.replace(
            "params_from_config: {score: stub.score,", "params_from_config: {score: stub.nope,", 1
        )
    else:
        anchor = f"  {stage}:\n"
        i = s.index(anchor)
        j = s.index("        outputs:", i)
        new = s[:j] + "        params_from_config: {limit: stub.nope}\n" + s[j:]
    assert new != s
    rp.write_text(new, encoding="utf-8")


def test_plan_time_recipe_invalid_is_confined(tmp_path):
    root = smoke.make_repo(tmp_path)
    _break_plan(root, "make")
    st = assert_status_reports_all(jrun(root, "status"))
    assert st["make"]["state"] == "blocked", st["make"]
    run = jrun(root, "run", "make")
    assert run.rc == 2 and run.codes[:1] == ["recipe_invalid"], str(
        run
    )  # run 은 첫 문제의 코드 그대로
    show = jrun(root, "show", "make")
    assert show.rc == 2 and show.codes[:1] == ["recipe_invalid"], str(show)
    t = text()
    assert (
        blocked_line("make", t["blocked_reason"]["recipe_invalid"])
        in human(root, "status").stdout.splitlines()
    )


def test_next_not_ended_by_later_stage_problem(tmp_path):
    """뒤 단계(serve)의 계획 문제로 next·status·decide 가 끝나지 않음 — next 는 첫 미완(make)을 고름(§5.11.4 「같은 가두기」)."""
    root = smoke.make_repo(tmp_path)
    _break_plan(root, "serve")
    st = assert_status_reports_all(jrun(root, "status"))
    assert st["serve"]["state"] == "blocked" and st["make"]["state"] == "ready", st
    n = jrun(root, "next")
    print("뒤 단계 문제 + next:", n.rc, n.codes, (n.doc.get("result") or {}).get("stage"))
    assert n.rc == 0 and (n.doc.get("result") or {}).get("stage") == "make", str(n)
    d = jrun(root, "decide")
    assert d.rc == 0 and [
        a["where"] for a in d.doc["alerts"] if a["code"] == "stage_unreadable"
    ] == ["serve"], str(d)


# ── §5.11.5 decide 목록의 「끝남」 = 공용 판정 ───────────────────────────────


def _approve_items(root: Path, name: str = "results-easy") -> list[dict]:
    r = jrun(root, "decide")
    assert r.rc == 0, str(r)
    return [
        i
        for i in r.doc["result"]["items"]
        if i["kind"] == "approve"
        and str(i.get("refs", {}).get("path", "")).startswith(f"stub-b/{name}/")
    ]


def _writable(p: Path) -> None:
    for x in (p, *p.parents[:2]):
        x.chmod(x.stat().st_mode | stat.S_IWUSR)


def _invalidate(d: Path) -> None:
    """읽히지만 검사(validate_manifest)에 걸리는 manifest — rights 를 뺌(`{}` 는 앞단 읽기 검사가 먼저 잡음)."""
    m = smoke.manifest(d)
    del m["rights"]
    _writable(d / "manifest.json")
    (d / "manifest.json").write_text(json.dumps(m), encoding="utf-8")


@pytest.fixture
def evaluated(tmp_path) -> Path:
    root = smoke.make_repo(tmp_path)
    assert jrun(root, "run", "make").rc == 0
    assert jrun(root, "run", "evaluate").rc == 0
    assert len(_approve_items(root)) == 1, "전제: 끝난 evaluate 의 승인 항목"
    return root


def test_unfinished_new_attempt_hides_old_approve_item(evaluated):
    root = evaluated
    st_file = smoke.run_dir(root, "evaluate", "easy") / "status.json"
    old = st_file.read_text(encoding="utf-8")
    n = len(smoke.attempts(root, "evaluate", "easy"))
    src = root / "tools/stub-b/src/pmodel_stub_b/cli.py"
    src.write_text(
        src.read_text(encoding="utf-8") + "# 코드 판 변경(시험)\n", encoding="utf-8"
    )  # 새 run_key
    r = jrun(root, "run", "evaluate", extra_env={"PMODEL_STUB_CRASH": "before_access"})
    assert r.rc != 0 and len(smoke.attempts(root, "evaluate", "easy")) == n + 1, str(r)
    if (
        st_file.read_text(encoding="utf-8") != old
    ):  # 계약의 꼴: status.json 은 옛 완료를 가리킴 — 그 꼴을 확실히 만든다
        _writable(st_file)
        st_file.write_text(old, encoding="utf-8")
    print("새 attempt 끝나지 않음: status.json state =", smoke.read_json(st_file).get("state"))
    assert _approve_items(root) == [], (
        "마지막 전체 attempt 가 끝나지 않았는데 옛 완료로 승인 항목을 냄"
    )
    ev = {s["stage"]: s for s in jrun(root, "status").doc["result"]["stages"]}["evaluate"]
    assert ev["state"] not in ("done", "decision"), ev  # status 와 decide 가 같은 답


def test_invalid_manifest_hides_approve_item(evaluated):
    root = evaluated
    _invalidate(smoke.only_artifact(root, "stub-b", "results-easy"))
    assert _approve_items(root) == [], "manifest 가 무효인데 승인 항목을 냄"
    ev = {s["stage"]: s for s in jrun(root, "status").doc["result"]["stages"]}["evaluate"]
    assert ev["state"] not in ("done", "decision"), ev


def test_tool_only_run_rule_needs_valid_manifest(evaluated):
    """전체 attempt 가 없으면 도구 단독 실행 규칙 — status.json completed + 산출 경로마다 manifest 유효일 때만(§5.11.5 2.)."""
    root = evaluated
    for a in smoke.attempts(root, "evaluate", "easy"):
        _writable(a)
        shutil.rmtree(a)
    assert smoke.attempts(root, "evaluate", "easy") == []
    assert len(_approve_items(root)) == 1, "도구 단독 실행(유효 manifest)의 승인 항목이 사라짐"
    ev = {s["stage"]: s for s in jrun(root, "status").doc["result"]["stages"]}["evaluate"]
    assert ev["state"] == "decision", ev
    _invalidate(smoke.only_artifact(root, "stub-b", "results-easy"))
    assert _approve_items(root) == [], "도구 단독 실행인데 무효 manifest 로 승인 항목을 냄"
    ev = {s["stage"]: s for s in jrun(root, "status").doc["result"]["stages"]}["evaluate"]
    assert ev["state"] not in ("done", "decision"), ev


def test_completed_outputs_is_the_one_function():
    """계약 함수 `runner.completed_outputs(bundle, stage, run_id)` 가 있고, runner 안에서 status.json 을 `_outputs` 로 직접 읽는
    자리(승인·다시 적용 항목, stage_status 의 승인 맞대기·도구 단독 갈래)가 남지 않음."""
    import ast
    import inspect

    from pmodel_core import runner

    assert callable(getattr(runner, "completed_outputs", None)), "runner.completed_outputs 가 없다"
    assert list(inspect.signature(runner.completed_outputs).parameters)[:3] == [
        "bundle",
        "stage",
        "run_id",
    ]
    tree = ast.parse(Path(runner.__file__).read_text(encoding="utf-8"))
    fns = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}

    def calls(name: str) -> set[str]:
        return {
            n.func.id
            for n in ast.walk(fns[name])
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
        }

    def reach(start: str) -> set[str]:
        """runner 안에서 start 가 (거쳐) 부르는 함수들 — 몸을 도우미로 뺀 구현도 같은 자리로 침. completed_outputs 안은 보지 않음."""
        seen, todo = set(), [start]
        while todo:
            f = todo.pop()
            if f in seen or f not in fns or f == "completed_outputs":
                continue
            seen.add(f)
            todo += sorted(calls(f))
        return seen

    for entry in ("pending_decisions", "stage_status"):
        r = reach(entry)
        direct = sorted(f for f in r if "_outputs" in calls(f))
        assert direct == [], (
            f"{entry} 가 거치는 {direct} 가 status.json 을 _outputs 로 직접 읽음(공용 판정 밖)"
        )
        assert any("completed_outputs" in calls(f) for f in r), (
            f"{entry} 가 completed_outputs 를 거치지 않음: {sorted(r)}"
        )
