# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201, SIM105 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""P0 spine 수용 시험 — tiny smoke·실행기(docs/tools/spine.md §5.14 A01~A04·A06·A07 ②③·A16·A21·A22·A25·A26).

모든 smoke 는 네트워크 차단: 이 프로세스는 pytest-socket, 하위 프로세스(spine → stub)는 netblock sitecustomize(§5.13).
CLI 는 하위 프로세스 `python -m pmodel_core.cli`(조율자 통지 — argparse CLI). test-engineer(S2-T), 구현과 분리.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from pmodel_testing import smoke

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]


def _ok(r: smoke.Result, rc: int = 0) -> smoke.Result:
    assert r.rc == rc, str(r)
    assert r.doc is not None and r.doc.get("schema") == "pmodel.cli/1", f"--json 모양이 아님\n{r}"
    return r


def _runs(r: smoke.Result) -> dict[str, dict]:
    return {x["run_id"]: x for x in ((r.doc or {}).get("result") or {}).get("runs") or []}


def _promotes(root: Path, name: str | None = None, alias: str | None = None) -> list[dict]:
    return [
        e
        for e in smoke.ledger(root, "promotions")
        if e.get("event") == "promote"
        and (name is None or e.get("name") == name)
        and (alias is None or e.get("alias") == alias)
    ]


def _flow(root: Path, extra_env: dict | None = None) -> tuple[smoke.Result, smoke.Result]:
    a = smoke.pmodel(root, "run", "make", "--json", extra_env=extra_env)
    b = smoke.pmodel(root, "run", "evaluate", "--json", extra_env=extra_env)
    return a, b


@pytest.fixture(scope="module")
def base(tmp_path_factory) -> Path:
    """make → evaluate 를 한 번 돌린 저장소(읽기만 하는 시험이 함께 씀)."""
    root = smoke.make_repo(tmp_path_factory.mktemp("base"))
    a, b = _flow(root)
    _ok(a)
    _ok(b)
    return root


# ── A01 tiny smoke ───────────────────────────────────────────────────────────


def test_a01_smoke_manifests_promotion_and_alias(base):
    from pmodel_core import manifest as M

    arts = smoke.artifacts(base)
    names = {(t, n) for t, n, _ in arts}
    assert {("stub-a", f"items-{r}") for r in ("easy", "main", "gate", "final")} <= names, names
    assert ("stub-b", "results-easy") in names
    for t, n, _cid in arts:
        d = smoke.only_artifact(base, t, n)
        assert M.validate_manifest(smoke.manifest(d), d) == [], d
        assert M.verify_dir(d) == [], d
    easy = smoke.manifest(smoke.only_artifact(base, "stub-a", "items-easy"))
    assert [e["content_id"] for e in _promotes(base, "items-easy", "gate_passed")] == [
        easy["content_id"]
    ]
    rc = M.read_resolved_config(
        smoke.only_artifact(base, "stub-b", "results-easy") / "resolved_config.yaml"
    )
    assert rc["body"]["params"]["suite"]["content_id"] == easy["content_id"]
    assert rc["body"]["params"]["suite"]["path"].startswith("<output>/stub-a/items-easy/")
    assert not (base / "netblock.log").exists(), "보통 흐름에서 네트워크 시도가 있었다"


def test_a01_negative_open_socket_fails_under_netblock(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = smoke.pmodel(
        root,
        "run",
        "make",
        "--run",
        "easy",
        "--json",
        extra_env={"PMODEL_STUB_BREAK": "open_socket"},
    )
    st = smoke.read_json(smoke.run_dir(root, "make", "easy") / "status.json")
    print(
        "음성 대조 A01(open_socket):",
        r.rc,
        st.get("error_type"),
        (root / "netblock.log").read_text()[:80],
    )
    assert r.rc == 6 and st["error_type"] == "network_blocked"
    assert (root / "netblock.log").is_file()
    # 대조의 대조: 차단 env 없이 같은 손잡이 → 연결 거부일 뿐 실행은 성공(위 실패의 원인이 차단임)
    root2 = smoke.make_repo(tmp_path, name="nonet")
    r2 = smoke.pmodel(
        root2,
        "run",
        "make",
        "--run",
        "easy",
        "--json",
        netblock=False,
        extra_env={"PMODEL_STUB_BREAK": "open_socket"},
    )
    assert r2.rc == 0, str(r2)


def test_a01_negative_missing_alias_blocks_with_7(tmp_path):
    root = smoke.make_repo(tmp_path)
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    rp.write_text(
        rp.read_text(encoding="utf-8").replace(
            'consumes: {suite: "art://stub-a/items-easy@gate_passed"}\n        outputs: {results: results-easy}',
            'consumes: {suite: "art://stub-a/items-easy@approved"}\n        outputs: {results: results-easy}',
        ),
        encoding="utf-8",
    )
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    r = smoke.pmodel(root, "run", "evaluate", "--json")
    print("음성 대조 A01(@approved 없음):", r.rc, r.codes, r.next)
    assert r.rc == 7 and "ref_unresolved" in r.codes
    assert any(n.startswith("pmodel decide approve-") for n in r.next), r.next
    assert smoke.trace_count(root, "stub-b") == 0


# ── A02 재현성 ───────────────────────────────────────────────────────────────


def test_a02_two_roots_same_content_ids_and_rerun_reuses(tmp_path, base):
    other = smoke.make_repo(tmp_path / "아주" / "다른 경로")  # 다른 절대경로(한글·공백 포함)
    a, b = _flow(other)
    _ok(a)
    _ok(b)
    assert smoke.differs(smoke.artifacts(base), smoke.artifacts(other)) == []
    n_b = smoke.trace_count(other, "stub-b")
    again = _ok(smoke.pmodel(other, "run", "evaluate", "--json"))
    assert smoke.trace_count(other, "stub-b") == n_b, (
        "이미 끝난 evaluate 를 다시 띄움(하위 프로세스 0개여야)"
    )
    assert len(smoke.attempts(other, "evaluate", "easy")) == 1
    assert _runs(again)["easy"]["state"] != "failed", _runs(again)
    mk = _ok(
        smoke.pmodel(other, "run", "make", "--json")
    )  # 원천 run 은 언제나 띄움(§5.4 2 예외) — 도구 캐시 적중
    assert all(r["outputs"]["items"]["cached"] is True for r in _runs(mk).values()), _runs(mk)
    assert smoke.differs(smoke.artifacts(base), smoke.artifacts(other)) == []


def test_a02_negative_nondeterministic_differs(tmp_path):
    env = {"PMODEL_STUB_BREAK": "nondeterministic"}
    r1 = smoke.make_repo(tmp_path, name="n1")
    r2 = smoke.make_repo(tmp_path, name="n2")
    _ok(smoke.pmodel(r1, "run", "make", "--run", "easy", "--json", extra_env=env))
    _ok(smoke.pmodel(r2, "run", "make", "--run", "easy", "--json", extra_env=env))
    d = smoke.differs(smoke.artifacts(r1), smoke.artifacts(r2))
    print("음성 대조 A02(nondeterministic):", d)
    assert d


# ── A03 실행기 재개 ──────────────────────────────────────────────────────────


def test_a03_crash_then_same_command_resumes(tmp_path, base):
    root = smoke.make_repo(tmp_path)
    r1 = smoke.pmodel(
        root, "run", "make", "--run", "easy", "--json", extra_env={"PMODEL_STUB_CRASH_AFTER": "1"}
    )
    assert r1.rc == 6, str(r1)
    att = smoke.attempts(root, "make", "easy")
    assert [a.name for a in att] == ["attempt_001"] and (att[0] / "rc").read_text().strip() == "75"
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    att = smoke.attempts(root, "make", "easy")
    plan = smoke.read_json(att[-1] / "plan.json")
    assert (
        len(att) == 2
        and smoke.resumed(plan)
        and plan["resumed_attempt"] in (1, "attempt_001", "001")
    ), plan
    log = (att[-1] / "stdout.log").read_text(encoding="utf-8")
    kv = dict(x.split("=") for x in log.split() if "=" in x and x.startswith("chunks_"))
    assert int(kv["chunks_processed"]) < int(kv["chunks_total"]), log
    m = smoke.manifest(smoke.only_artifact(root, "stub-a", "items-easy"))
    assert m["resumed_from"] is not None
    assert (
        m["content_id"]
        == smoke.manifest(smoke.only_artifact(base, "stub-a", "items-easy"))["content_id"]
    )


def test_a03_negative_config_change_is_not_resume(tmp_path):
    root = smoke.make_repo(tmp_path)
    assert (
        smoke.pmodel(
            root,
            "run",
            "make",
            "--run",
            "easy",
            "--json",
            extra_env={"PMODEL_STUB_CRASH_AFTER": "1"},
        ).rc
        == 6
    )
    smoke.set_local(root, {"stub": {"score": 0.42}})
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    plan = smoke.read_json(smoke.attempts(root, "make", "easy")[-1] / "plan.json")
    print("음성 대조 A03(설정 바꿈):", plan.get("resume"), plan.get("resumed_attempt"))
    assert not smoke.resumed(plan)


# ── A04 실행기(local) 다섯 동작 ─────────────────────────────────────────────


def _detect(root: Path, stage: str, run_id: str):
    from pmodel_core import executor as E

    return E.LocalExecutor.detect(smoke.run_dir(root, stage, run_id))


def test_a04_running_already_running_cancel_detect(tmp_path):
    root = smoke.make_repo(tmp_path)
    p = smoke.popen_pmodel(
        root, "run", "make", "--run", "easy", "--json", extra_env={"PMODEL_STUB_SLEEP": "20"}
    )
    try:
        assert smoke.wait_for(
            lambda: any(
                (a / "handle.json").is_file() for a in smoke.attempts(root, "make", "easy")
            ),
            30,
        )
        assert smoke.wait_for(lambda: _detect(root, "make", "easy").running is not None, 15)
        r = smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
        assert r.rc == 4 and "already_running" in r.codes, str(r)
        c = smoke.pmodel(root, "run", "make", "--run", "easy", "--cancel", "--json")
        assert c.rc == 0, str(c)
        assert smoke.wait_for(lambda: _detect(root, "make", "easy").running is None, 45)
        states = [a.state for a in _detect(root, "make", "easy").attempts]
        assert states[-1] in ("interrupted", "finished"), states
        log = smoke.attempts(root, "make", "easy")[-1] / "stdout.log"
        assert log.is_file()
    finally:
        if p.poll() is None:
            p.kill()
        p.wait(timeout=30)


def test_a04_negative_pid_reuse_is_not_running(tmp_path):
    root = smoke.make_repo(tmp_path)
    p = smoke.popen_pmodel(
        root, "run", "make", "--run", "easy", "--json", extra_env={"PMODEL_STUB_SLEEP": "20"}
    )
    try:
        assert smoke.wait_for(lambda: _detect(root, "make", "easy").running is not None, 30)
        h = smoke.attempts(root, "make", "easy")[-1] / "handle.json"
        doc = smoke.read_json(h)
        doc["start_time"] = (doc.get("start_time") or 0) + 12345
        os.chmod(h, stat.S_IRUSR | stat.S_IWUSR)
        h.write_text(json.dumps(doc), encoding="utf-8")
        run = _detect(root, "make", "easy").running
        print("음성 대조 A04(start_time 바꿈): running =", run)
        assert run is None
    finally:
        p.kill()
        p.wait(timeout=30)
        for g in smoke.attempts(root, "make", "easy"):
            hd = g / "handle.json"
            if hd.is_file():
                try:
                    os.killpg(json.loads(hd.read_text())["pid"], signal.SIGKILL)
                except (ProcessLookupError, KeyError, ValueError, PermissionError):
                    pass


# ── A06 코드만 바꾼 stub 재실행 = 캐시 미적중 ───────────────────────────────


def _cache_verdict(status: dict) -> str:
    """시험 도우미: 코드를 바꾼 뒤의 실행이 캐시를 맞혔으면 「적중(틀림)」."""
    return "적중(틀림)" if status.get("cached", {}).get("items") else "미적중"


def _pointers(root: Path) -> set[str]:
    return {
        p.name for p in (root / "output/_index/by-key").glob("*") if not p.name.endswith(".tmp")
    }


def _touch_code(root: Path) -> None:
    p = root / "tools/stub-a/src/pmodel_stub_a/cli.py"
    p.write_text(p.read_text(encoding="utf-8") + "# 주석 한 줄(코드 판 변경)\n", encoding="utf-8")


def test_a06_code_change_misses_cache_same_content(tmp_path):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    cid = smoke.manifest(smoke.only_artifact(root, "stub-a", "items-easy"))["content_id"]
    before = _pointers(root)
    _touch_code(root)
    st = _ok(smoke.pmodel(root, "status", "--stage", "make", "--json"))
    assert "코드 판 변경" in json.dumps(st.doc, ensure_ascii=False), st.doc
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    status = smoke.read_json(smoke.run_dir(root, "make", "easy") / "status.json")
    assert _cache_verdict(status) == "미적중"
    assert len(_pointers(root) - before) == 1
    assert smoke.manifest(smoke.only_artifact(root, "stub-a", "items-easy"))["content_id"] == cid


def test_a06_negative_omit_source_digest_hits(tmp_path):
    root = smoke.make_repo(tmp_path)
    env = {"PMODEL_STUB_BREAK": "omit_source_digest"}
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json", extra_env=env))
    _touch_code(root)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json", extra_env=env))
    v = _cache_verdict(smoke.read_json(smoke.run_dir(root, "make", "easy") / "status.json"))
    print("음성 대조 A06(omit_source_digest):", v)
    assert v == "적중(틀림)"


# ── A07 ②③ outdated 게이트 — spine 의 모든 진입점이 먼저 부른다 ──────────────

ENTRYPOINTS = [
    ("run", "make"),
    ("tool", "stub-a", "make"),
    ("next",),
    ("status",),
    ("decide",),
    ("show", "config"),
]


@pytest.mark.parametrize(
    "local",
    [{"rights_law_precedent_admrul": "x"}, {"sources": {"use": {"tiny": "sample"}}}],
    ids=["removed_key", "renamed_value"],
)
def test_a07_every_entrypoint_rejects_outdated_first(tmp_path, local):
    root = smoke.make_repo(tmp_path)
    smoke.set_local(root, {**local, "zz_unknown_key": 1})  # 모르는 키도 함께 — outdated 가 먼저여야
    for args in ENTRYPOINTS:
        r = smoke.pmodel(root, *args, "--json")
        assert r.rc == 2, (args, str(r))
        assert r.codes and r.codes[0] == "outdated_key", (args, r.codes)
        assert (r.doc or {}).get("problems")[0].get("next"), (args, "이주 안내 없음")
    assert smoke.trace_count(root) == 0, "outdated 인데 도구를 띄움"


def test_a07_negative_rules_copy_without_item_says_unknown_key(tmp_path):
    """`recipes/police/outdated.toml` 사본에서 삭제 키 항목을 빼면 같은 입력이 「알 수 없는 키」(이주 문구 없음)로 바뀜."""
    import tomllib

    doc = tomllib.loads(smoke.SHIPPED_OUTDATED.read_text(encoding="utf-8"))
    keep = [r for r in doc["rules"] if r["path"] != "rights_law_precedent_admrul"]
    import json as _j

    cp = tmp_path / "outdated.toml"
    cp.write_text(
        "schema_version = 1\n"
        + "".join(
            "\n[[rules]]\n"
            + "".join(f"{k} = {_j.dumps(v, ensure_ascii=False)}\n" for k, v in r.items())
            for r in keep
        ),
        encoding="utf-8",
    )
    root = smoke.make_repo(tmp_path, outdated_rules=cp)
    smoke.set_local(root, {"rights_law_precedent_admrul": "x"})
    r = smoke.pmodel(root, "run", "make", "--json")
    print("음성 대조 A07(규칙 사본에서 항목 뺌):", r.rc, r.codes)
    assert r.rc == 2 and r.codes[:1] == ["config_unknown_key"]


# ── A16 파일럿 표준 모드 ─────────────────────────────────────────────────────


def test_a16_sample_run_not_promoted_and_not_full_input(tmp_path):
    root = smoke.make_repo(tmp_path)
    r = _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--sample", "files:1", "--json"))
    rd = smoke.run_dir(root, "make", "easy")
    assert (rd / "status.sample.json").is_file() and not (rd / "status.json").exists()
    cid = smoke.manifest(smoke.only_artifact(root, "stub-a", "items-easy"))["content_id"]
    assert [e for e in _promotes(root) if e["content_id"] == cid] == [], "표본 산출물이 승격됨"
    from pmodel_core import decisions as D
    from pmodel_core import registry as Rg

    d = D.record(
        smoke.recipe_dir(root),
        kind="approve",
        decision="표본 승인 시도",
        evidence="e",
        approved_by="t",
        refs={"content_id": cid},
    )
    with pytest.raises(
        Rg.PromotionRefused
    ):  # decide 로 승인해도 승격 사건을 받지 않음(config.promotion_problems)
        Rg.promote(
            root / "output",
            artifact_dir=smoke.only_artifact(root, "stub-a", "items-easy"),
            alias="approved",
            scope=None,
            outcome=None,
            gate_eval_ids=[],
            decision_id=d.id,
            actor="decide",
            recipe_dir=smoke.recipe_dir(root),
        )
    assert r.rc == 0
    rp = smoke.recipe_dir(root) / "recipe.yaml"
    rp.write_text(
        rp.read_text(encoding="utf-8").replace(
            '"art://stub-a/items-easy@gate_passed"}\n        outputs: {results',
            '"art://stub-a/items-easy@v1"}\n        outputs: {results',
        ),
        encoding="utf-8",
    )
    full = smoke.pmodel(root, "run", "evaluate", "--json")
    assert full.rc == 7 and "input_is_sample" in full.codes, str(full)
    samp = smoke.pmodel(root, "run", "evaluate", "--limit", "2", "--json")
    assert samp.rc == 0, str(samp)
    assert (smoke.run_dir(root, "evaluate", "easy") / "status.sample.json").is_file()
    ns = smoke.pmodel(root, "run", "evaluate", "--sample", "files:1", "--json")
    assert ns.rc == 2 and "sample_not_supported" in ns.codes, str(ns)


def test_a16_pilot_missing_and_extrapolation_alerts(tmp_path):
    root = smoke.make_repo(tmp_path)
    nop = _ok(smoke.pmodel(root, "run", "make", "--run", "main", "--json"))
    assert "pilot_missing" in nop.alerts(), nop.doc
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--sample", "files:1", "--json"))
    full = _ok(
        smoke.pmodel(
            root, "run", "make", "--run", "easy", "--json", extra_env={"PMODEL_STUB_SLEEP": "3"}
        )
    )
    al = full.alerts()
    assert "pilot_missing" not in al, al
    assert "extrapolation_exceeded" in al, al
    ev = [e for e in smoke.events(root, "make", "easy") if e.get("event") == "alert"]
    assert len([e for e in ev if "extrapolation" in json.dumps(e)]) >= 2, ev  # 실행 중 + 끝난 뒤
    # 배수의 집은 config compute.extrapolation_alert_factor — 크게 올리면 같은 실행에 알림 없음(코드 상수가 아님, X2)
    smoke.set_local(root, {"compute": {"extrapolation_alert_factor": 100000.0}})
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--sample", "files:1", "--json"))
    big = _ok(
        smoke.pmodel(
            root, "run", "make", "--run", "easy", "--json", extra_env={"PMODEL_STUB_SLEEP": "2"}
        )
    )
    assert "extrapolation_exceeded" not in big.alerts(), big.alerts()


# A16 음성 대조(승격 전 표본 검사를 건너뛰는 대역)는 제품 코드 돌연변이라 하네스 work/team/p0-spine/s2_negative_controls.py 에 둔다.


# ── A21 실행기 ssh(가짜 ssh) ─────────────────────────────────────────────────

FAKE_SSH = """#!/bin/sh
# 가짜 ssh: 옵션·목적지를 버리고 나머지를 이 기계에서 sh 로 실행. 호출을 로그에 남김.
printf '%s\\n' "$*" >> "$FAKE_SSH_LOG"
while [ $# -gt 0 ]; do case "$1" in -o|-p|-i|-l) shift 2;; -*) shift;; *) break;; esac; done
shift
[ "$1" = "--" ] && shift
exec sh -c "$*"
"""


def _ssh_repo(
    tmp_path: Path, *, hosts: bool = True, remote_out: str | None = None
) -> tuple[Path, dict]:
    root = smoke.make_repo(tmp_path)
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    (bindir / "ssh").write_text(FAKE_SSH, encoding="utf-8")
    (bindir / "ssh").chmod(0o755)
    if hosts:
        with open(root / "pmodel.toml", "a", encoding="utf-8") as f:
            f.write(
                f'\n[hosts.fake]\nssh = "op@fake"\nroot = "{root}"\npython = "{sys.executable}"\n'
                f'output_dir = "{remote_out or (root / "output")}"\ncorpus_dir = "{root / "corpus"}"\n'
            )
    smoke.set_local(
        root, {"compute": {"external_gpu": {"enabled": True, "host": "fake", "stages": ["make"]}}}
    )
    env = {
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "FAKE_SSH_LOG": str(tmp_path / "ssh.log"),
    }
    return root, env


def test_a21_ssh_executor_with_fake_ssh(tmp_path):
    from pmodel_core import config as C

    root, env = _ssh_repo(tmp_path)
    r = _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json", extra_env=env))
    log = (tmp_path / "ssh.log").read_text(encoding="utf-8")
    print("A21 ssh 호출:\n" + log[:1500])
    assert "test -f" in log, "공유 디스크 탐침이 없다"
    sub = [ln for ln in log.splitlines() if "setsid" in ln]
    assert sub, "제출 줄(setsid sh -c 감싸개)이 없다"
    for k, v in C.OFFLINE_ENV.items():
        assert f"{k}={v}" in sub[0], f"오프라인 env {k} 가 원격 명령에 없다"
    assert "-m pmodel_stub_a make --params" in sub[0]
    h = smoke.read_json(smoke.attempts(root, "make", "easy")[-1] / "handle.json")
    assert h.get("kind") == "ssh" and h.get("host") == "fake", h
    assert _runs(r)["easy"]["state"] in ("completed", "finished", "done"), _runs(r)


@pytest.mark.parametrize("case", ["no_hosts", "other_output_dir"])
def test_a21_negative_executor_unavailable(tmp_path, case):
    other = tmp_path / "elsewhere"
    other.mkdir()
    root, env = _ssh_repo(
        tmp_path, hosts=case != "no_hosts", remote_out=str(other) if case != "no_hosts" else None
    )
    r = smoke.pmodel(root, "run", "make", "--run", "easy", "--json", extra_env=env)
    print(f"음성 대조 A21[{case}]:", r.rc, r.codes)
    assert r.rc == 3 and "executor_unavailable" in r.codes, str(r)
    assert smoke.trace_count(root) == 0


# ── A22 next·status ──────────────────────────────────────────────────────────


def _stage_state(r: smoke.Result, stage: str) -> dict:
    s = next(s for s in (r.doc or {})["result"]["stages"] if s["stage"] == stage)
    return {
        **s,
        "state": s.get("state_ko", s["state"]),
    }  # 계약의 상태 이름(§5.11)은 한국어 — 구현은 state_ko 에 둠


def test_a22_next_json_does_not_execute_and_no_auto_downstream(tmp_path):
    root = smoke.make_repo(tmp_path)
    n = _ok(smoke.pmodel(root, "next", "--json"))
    assert n.doc["result"]["stage"] == "make" and n.doc["result"]["executed"] is False
    assert smoke.trace_count(root) == 0
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    assert smoke.trace_count(root, "stub-b") == 0, "run make 가 하류 단계를 이어 돌림"
    st = _ok(smoke.pmodel(root, "status", "--json"))
    ev = _stage_state(st, "evaluate")
    assert ev["state"] == "실행 가능", ev


def test_a22_gate_only_change_rejudges_without_tool(tmp_path):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    _ok(smoke.pmodel(root, "run", "evaluate", "--json"))
    n = smoke.trace_count(root, "stub-b")
    smoke.set_local(root, {"gates_tiny": {"accuracy_advisory": 0.9}})
    _ok(smoke.pmodel(root, "run", "evaluate", "--json"))
    assert smoke.trace_count(root, "stub-b") == n, "게이트 기준만 바꿨는데 도구를 띄움"
    assert any(e.get("event") == "rejudged" for e in smoke.events(root, "evaluate", "easy"))


def test_a22_stale_reasons_and_no_downstream_propagation(tmp_path):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    _ok(smoke.pmodel(root, "run", "evaluate", "--json"))
    smoke.set_local(root, {"stub": {"score": 0.55}})
    st = _ok(smoke.pmodel(root, "status", "--json"))
    mk = _stage_state(st, "make")
    assert mk["state"] == "낡음" and "설정 변경" in json.dumps(mk, ensure_ascii=False), mk
    ev = _stage_state(st, "evaluate")
    print("A22 make 만 바꿈 → evaluate 상태:", ev["state"])
    assert ev["state"] != "낡음", "make 만 바꿨는데 하류가 낡음(전파 금지 위반)"
    rep = _stage_state(st, "report")
    assert rep["state"] != "낡음"


# ── A25 --json 모양 ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "args",
    [
        ("status",),
        ("next",),
        ("decide",),
        ("show", "config"),
        ("show", "gates"),
        ("show", "access"),
        ("index",),
        ("run", "evaluate"),
    ],
)
def test_a25_json_shape(base, args):
    r = smoke.pmodel(base, *args, "--json")
    assert r.doc is not None, str(r)
    assert set(r.doc) >= {
        "schema",
        "command",
        "ok",
        "exit_code",
        "result",
        "problems",
        "alerts",
        "next",
    }, sorted(r.doc)
    assert (
        r.doc["schema"] == "pmodel.cli/1"
        and r.doc["exit_code"] == r.rc
        and r.doc["ok"] == (r.rc == 0)
    )
    for p in r.doc["problems"]:
        assert set(p) >= {"code", "message", "where", "next"}


def test_a25_tool_command_json(base, tmp_path):
    r = smoke.pmodel(base, "tool", "stub-a", "make", "--json")
    assert r.doc is not None and r.doc["schema"] == "pmodel.cli/1", str(r)


# ── A26 은퇴 점검과의 맞물림 ─────────────────────────────────────────────────


def _retire(root: Path, d: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pmodel_core.retire", str(d)],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=60,
        env=smoke.env(root),
    )


def test_a26_retire_sees_spine_runs(tmp_path):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    old = smoke.only_artifact(root, "stub-a", "items-easy")
    assert _retire(root, old).returncode == 4, (
        "spine run 이 쓰는 산출물을 은퇴 점검이 「지금 쓰는 것」으로 보지 않음"
    )
    smoke.set_local(root, {"stub": {"score": 0.33}})
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    r = _retire(root, old)
    assert r.returncode != 4, r.stdout
    # 음성 대조: run 디렉터리를 run_key 이름으로 두는 대역 — 옛 계획 디렉터리가 남아 옛 산출물이 계속 「지금 쓰는 것」
    plan = smoke.read_json(smoke.attempts(root, "make", "easy")[0] / "plan.json")
    fake = root / "output/_runs/make" / plan["run_key"].split(":")[-1][:16]
    fake.mkdir()
    st = {"state": "completed", "items": "stub-a/items-easy/" + old.name}
    (fake / "status.json").write_text(json.dumps(st), encoding="utf-8")
    r2 = _retire(root, old)
    print("음성 대조 A26(run_key 이름 디렉터리):", r2.returncode)
    assert r2.returncode == 4
    shutil.rmtree(fake)
