# SPDX-License-Identifier: Apache-2.0
"""executor 단위 시험(S2-A) — A04·A21 수용 시험은 test-engineer 몫."""

import json
import os
import sys
import time
from types import SimpleNamespace

import pytest
from pmodel_core import config as C
from pmodel_core import executor as E
from pmodel_core import manifest as M


def _job(tmp_path, argv, env=None):
    run = tmp_path / "run"
    a = E.new_attempt(run)
    return E.Job(argv=argv, env=env or {}, cwd=tmp_path, run_dir=run, attempt_dir=a)


def _wait(ex, h, t=20):
    end = time.monotonic() + t
    while ex.status(h)["state"] == "running" and time.monotonic() < end:
        time.sleep(0.05)
    return ex.status(h)


def test_local_submit_status_rc_log_env(tmp_path):
    ex = E.LocalExecutor()
    j = _job(
        tmp_path,
        [sys.executable, "-c", "import os,sys; print(os.environ['X_T']); sys.exit(3)"],
        {"X_T": "hi"},
    )
    h = ex.submit(j)
    assert _wait(ex, h) == {"state": "finished", "rc": 3}
    assert ex.log_path(h).read_text().strip() == "hi"
    hd = json.loads((j.attempt_dir / "handle.json").read_text())
    assert hd["kind"] == "local" and hd["pid"] == h.pid and isinstance(hd["start_time"], int)
    d = E.Executor.detect(j.run_dir)
    assert [(a.n, a.state, a.rc) for a in d.attempts] == [(1, "finished", 3)] and d.running is None


def test_cancel_interrupted_and_pid_reuse(tmp_path):
    ex = E.LocalExecutor()
    j = _job(tmp_path, [sys.executable, "-c", "import time; time.sleep(60)"])
    h = ex.submit(j)
    assert E.Executor.detect(j.run_dir).running.n == 1
    hd = json.loads((j.attempt_dir / "handle.json").read_text())
    (j.attempt_dir / "handle.json").unlink()
    E.write_json_once(j.attempt_dir / "handle.json", {**hd, "start_time": hd["start_time"] + 1})
    assert E.Executor.detect(j.run_dir).attempts[0].state == "interrupted"  # pid 재사용 흉내
    ex.cancel(h)
    assert ex.status(h)["state"] == "interrupted"


def test_new_attempt_numbers_and_lock(tmp_path):
    assert E.new_attempt(tmp_path).name == "attempt_001"
    assert E.new_attempt(tmp_path).name == "attempt_002"
    with E.run_lock(tmp_path), pytest.raises(E.AlreadyRunning) as e, E.run_lock(tmp_path):
        pass
    assert e.value.problems[0].code == "already_running"
    with E.run_lock(tmp_path):
        pass


def _bundle(tmp_path, ext, hosts=None):
    s = C.Settings(
        config_file=None,
        corpus_dir=tmp_path / "c",
        output_dir=tmp_path / "o",
        work_dir=tmp_path / "w",
        hosts=hosts or {},
        origins={k: "인자" for k in C.PATH_KEYS},
    )
    return SimpleNamespace(config={"compute": {"external_gpu": ext}}, settings=s, root=tmp_path)


def test_choose(tmp_path):
    assert E.choose(_bundle(tmp_path, {"enabled": False, "stages": ["a"]}), "a").kind == "local"
    assert E.choose(_bundle(tmp_path, {"enabled": True, "stages": ["b"]}), "a").kind == "local"
    with pytest.raises(E.ExecutorUnavailable) as e:
        E.choose(
            _bundle(tmp_path, {"enabled": True, "stages": ["a"], "executor": "ssh", "host": "g"}),
            "a",
        )
    assert "[hosts.g]" in e.value.problems[0].next
    h = C.HostEntry("g", "u@h", "/r", "/r/py", "/o")
    assert (
        E.choose(
            _bundle(
                tmp_path,
                {"enabled": True, "stages": ["a"], "executor": "ssh", "host": "g"},
                {"g": h},
            ),
            "a",
        ).kind
        == "ssh"
    )


def _fake_ssh(tmp_path, monkeypatch):
    b = tmp_path / "bin"
    b.mkdir()
    (b / "ssh").write_text('#!/bin/sh\nshift\n[ "$1" = "--" ] && shift\nexec sh -c "$*"\n')
    (b / "ssh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{b}:{os.environ['PATH']}")


def test_ssh_shared_disk(tmp_path, monkeypatch):
    _fake_ssh(tmp_path, monkeypatch)
    out = tmp_path / "out"
    out.mkdir()
    host = C.HostEntry("fake", "u@h", str(tmp_path), sys.executable, str(out))
    ex = E.SshExecutor(host, local_output=out, local_root=tmp_path)
    run = out / "_runs" / "s" / "r"
    a = E.new_attempt(run)
    h = ex.submit(
        E.Job(
            [sys.executable, "-c", "import os; print(os.environ['HF_HUB_OFFLINE'])"],
            {"HF_HUB_OFFLINE": "1"},
            tmp_path,
            run,
            a,
        )
    )
    assert _wait(ex, h)["rc"] == 0 and ex.log_path(h).read_text().strip() == "1"
    assert json.loads((a / "handle.json").read_text())["kind"] == "ssh"
    other = tmp_path / "elsewhere"
    other.mkdir()
    bad = E.SshExecutor(
        C.HostEntry("fake", "u@h", str(tmp_path), sys.executable, str(other)), local_output=out
    )
    with pytest.raises(E.ExecutorUnavailable) as e:
        bad.probe(E.new_attempt(run))
    assert "공유 마운트" in e.value.problems[0].message


def test_hosts_table_closed_keys(tmp_path):
    p = tmp_path / "pmodel.toml"
    p.write_text('[hosts.g]\nssh = "u@h"\nroot = "/r"\npython = "/r/py"\noutput_dir = "/o"\n')
    assert C.load_settings(tmp_path, env={}).hosts["g"].python == "/r/py"
    p.write_text(
        '[hosts.g]\nssh = "u@h"\nroot = "/r"\npython = "/r/py"\noutput_dir = "/o"\naddr = "x"\n'
    )
    with pytest.raises(C.ConfigError, match="모르는 키"):
        C.load_settings(tmp_path, env={})
    p.write_text('[hosts.g]\nssh = "u@h"\nroot = "r"\npython = "/r/py"\noutput_dir = "/o"\n')
    with pytest.raises(C.ConfigError, match="절대경로"):
        C.load_settings(tmp_path, env={})


def _att(run, n, plan, status=None, handle=True):
    a = run / f"attempt_{n:03d}"
    a.mkdir(parents=True)
    (a / "plan.json").write_text(plan if isinstance(plan, str) else json.dumps(plan))
    if handle:
        (a / "handle.json").write_text("{}")
    time.sleep(0.01)
    if status is not None:
        (run / "status.json").write_text(json.dumps(status))
    return a


def test_attempt_complete_rules(tmp_path):
    out, run = tmp_path / "o", tmp_path / "o" / "_runs" / "s" / "r"
    w = M.ArtifactWriter(out, tool="t", name="n")
    (w.path / "f").write_text("x")
    d = w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": "sha256:" + "0" * 64,
            "name": "n",
            "type": "x",
            "provenance_class": "derived",
            "parents": [],
            "producer": {
                "tool": "t",
                "tool_version": "1",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash({}),
            "resolved_config": None,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": {},
            "measures": None,
        }
    )
    a1 = _att(run, 1, {"run_key": "k"}, {"state": "completed", "out": "/".join(d.parts[-3:])})
    assert E.attempt_complete(out, a1)
    a2 = _att(
        run, 2, {"run_key": "k", "precheck_only": True}
    )  # 시작 전 검사: 완료 아님, 앞 attempt 의 완료를 지우지 않음
    assert not E.attempt_complete(out, a2) and E.attempt_complete(out, a1)
    retired = out / "_retired" / "t" / "n"
    retired.mkdir(parents=True)
    d.rename(retired / d.name)  # 은퇴: 봉인 1회 판정(include_retired)만 끝남으로
    assert not E.attempt_complete(out, a1) and E.attempt_complete(out, a1, include_retired=True)
    a3 = _att(run, 3, "{broken")
    with pytest.raises(E.RunRecordUnreadable) as e:
        E.attempt_complete(out, a3)
    assert e.value.problems[0].code == "run_record_invalid" and e.value.problems[0].where.endswith(
        "plan.json"
    )
