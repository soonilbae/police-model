# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201, SIM105 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""P0 수용 시험 보강(감사 L3) — A22 단계 상태 여덟 가지 각각·낡음 이유(코드·도구 판·설정·권리·상류),
A21 ssh cancel, 오프라인 env 주입(`compute.offline`·`compute.network_stages`). docs/tools/spine.md §5.4·§5.11. test-engineer(S2-T).

상태 이름은 계약의 한국어 이름(§5.11 「단계 상태」)으로 본다 — 구현은 `state_ko` 에 둠(영문 `state` 는 구현 선택).
"""

from __future__ import annotations

import json
import os
import signal
from pathlib import Path

import pytest
from pmodel_testing import smoke
from test_p0_registry import choose, revoke

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]
STATES = ("실행 중", "실패", "막힘", "결정 대기", "낡음", "실행 가능", "끝남", "꺼짐")


def _ok(r: smoke.Result, rc: int = 0) -> smoke.Result:
    assert r.rc == rc, str(r)
    assert r.doc is not None and r.doc.get("schema") == "pmodel.cli/1", str(r)
    return r


def stage(root: Path, name: str) -> dict:
    r = smoke.pmodel(root, "status", "--json")
    assert r.doc is not None, str(r)
    s = next(x for x in r.doc["result"]["stages"] if x["stage"] == name)
    return {**s, "ko": s.get("state_ko", s["state"]), "text": json.dumps(s, ensure_ascii=False)}


def base_state(s: dict) -> str:
    """「끝남(위험 감수 R-…)」·「막힘(봉인 이미 엶)」처럼 덧붙인 꼴도 그 상태로 센다."""
    return next((k for k in STATES if s["ko"].startswith(k)), s["ko"])


# ── A22 상태 여덟 가지 ────────────────────────────────────────────────────────


def test_a22_eight_states_each(tmp_path):
    seen: dict[str, str] = {}
    root = smoke.make_repo(tmp_path)
    seen["실행 가능"] = base_state(stage(root, "make"))
    seen["막힘"] = base_state(stage(root, "evaluate"))  # 입력 별칭이 아직 없음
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
        seen["실행 중"] = base_state(stage(root, "make"))
    finally:
        _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--cancel", "--json"))
        p.wait(timeout=60)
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
    seen["실패"] = base_state(stage(root, "make"))
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    seen["끝남"] = base_state(stage(root, "make"))
    _ok(smoke.pmodel(root, "run", "evaluate", "--json"))
    seen["결정 대기"] = base_state(stage(root, "evaluate"))  # advisory 만 → 승인 대기
    smoke.set_local(root, {"stub": {"score": 0.21}})
    seen["낡음"] = base_state(stage(root, "make"))
    smoke.set_local(root, {"sources": {"use": {"tiny": False}}})
    seen["꺼짐"] = base_state(stage(root, "make"))
    print("A22 상태:", seen)
    assert seen == {k: k for k in seen} and set(seen) == set(STATES), seen


def test_a22_running_beats_failed_beats_others(tmp_path):
    """나쁜 쪽이 이김(§5.11): 다른 run 이 낡음이어도 run 하나가 실패면 단계는 실패."""
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    smoke.set_local(root, {"stub": {"score": 0.31}})  # 다른 run 은 낡음 — 실패가 이겨야
    assert (
        smoke.pmodel(
            root,
            "run",
            "make",
            "--run",
            "gate",
            "--json",
            extra_env={"PMODEL_STUB_CRASH_AFTER": "1"},
        ).rc
        == 6
    )
    assert base_state(stage(root, "make")) == "실패"


# ── A22 낡음 이유가 성분대로 ──────────────────────────────────────────────────


@pytest.mark.parametrize("why", ["도구 판 변경", "권리 변경", "설정 변경", "코드 판 변경"])
def test_a22_stale_reason_by_component(tmp_path, why):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--run", "easy", "--json"))
    if why == "도구 판 변경":
        p = root / "tools/stub-a/tool.toml"
        p.write_text(
            p.read_text(encoding="utf-8").replace('version = "0.1.0"', 'version = "0.1.1"', 1),
            encoding="utf-8",
        )
    elif why == "권리 변경":
        p = smoke.recipe_dir(root) / "sources.toml"
        p.write_text(
            p.read_text(encoding="utf-8").replace(
                'serve_output = "allow"', 'serve_output = "poc_only"'
            ),
            encoding="utf-8",
        )
    elif why == "설정 변경":
        smoke.set_local(root, {"stub": {"score": 0.44}})
    else:
        p = root / "tools/stub-a/src/pmodel_stub_a/checks.py"
        p.write_text(p.read_text(encoding="utf-8") + "# 코드 판\n", encoding="utf-8")
    s = stage(root, "make")
    print(f"A22 낡음[{why}]:", s["ko"], s.get("reasons"))
    assert base_state(s) == "낡음" and why in s["text"], s
    others = [
        w
        for w in ("도구 판 변경", "권리 변경", "설정 변경", "코드 판 변경", "상류 판 변경")
        if w != why
    ]
    assert not any(w in s["text"] for w in others), (why, s["text"])


def test_a22_stale_upstream_for_own_input_only(tmp_path):
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    _ok(smoke.pmodel(root, "run", "evaluate", "--json"))
    smoke.set_local(root, {"stub": {"score": 0.52}})
    _ok(
        smoke.pmodel(root, "run", "make", "--run", "easy", "--json")
    )  # items-easy 새 판 → gate_passed 가 옮겨 감
    ev = stage(root, "evaluate")
    print("A22 상류 판 변경:", ev["ko"], ev.get("reasons"))
    assert base_state(ev) == "낡음" and "상류 판 변경" in ev["text"], ev
    assert base_state(stage(root, "serve")) != "낡음", "serve 는 아직 돈 적이 없다 — 낡음이 아니다"


# ── 오프라인 env 주입(§5.4 도구 실행 규약 env) ──────────────────────────────────


def _env_seen(root: Path, local: dict | None) -> dict:
    from pmodel_core import config as C

    keys = sorted(C.OFFLINE_ENV)
    if local:
        smoke.set_local(root, local)
    dump = root / f"env-{len(list(root.glob('env-*.json')))}.json"
    env = {"PMODEL_STUB_DUMP_ENV": str(dump), "PMODEL_STUB_DUMP_ENV_KEYS": ",".join(keys)}
    outer = {k: "" for k in keys}  # 바깥 env 에서 지움(이 시험은 spine 의 주입만 본다)
    r = smoke.pmodel(root, "run", "make", "--run", "easy", "--json", extra_env={**env, **outer})
    assert r.rc == 0, str(r)
    return json.loads(dump.read_text(encoding="utf-8"))


def test_offline_env_injected_unless_network_stage_or_offline_false(tmp_path):
    from pmodel_core import config as C

    root = smoke.make_repo(tmp_path)
    got = _env_seen(root, None)
    assert got == dict(C.OFFLINE_ENV), (
        f"compute.offline = true 인데 오프라인 env 가 주입되지 않음: {got}"
    )
    # D2-0391 ④: 네트워크 단계 **와** 그 명령의 `[commands.<명령>] network = true` 선언이 둘 다 있어야 오프라인 env 를 벗는다
    got = _env_seen(root, {"compute": {"network_stages": ["make"]}})
    print("network_stages = [make], 명령 선언 없음:", got)
    assert got == dict(C.OFFLINE_ENV), (
        f"명령이 network 를 선언하지 않았는데 네트워크 단계라는 이유로 오프라인이 풀림: {got}"
    )
    tool = root / "tools/stub-a/tool.toml"
    tool.write_text(
        tool.read_text(encoding="utf-8") + "\n[commands.make]\nnetwork = true\n", encoding="utf-8"
    )
    got = _env_seen(root, None)
    print("network_stages = [make], make 가 network = true:", got)
    assert all(not v for v in got.values()), (
        f"네트워크 단계이고 명령이 선언했는데 오프라인 env 가 주입됨: {got}"
    )
    got = _env_seen(root, {"compute": {"offline": False}})
    print("compute.offline = false:", got)
    assert all(not v for v in got.values()), f"compute.offline = false 인데 주입됨: {got}"


# ── A21 ssh cancel ───────────────────────────────────────────────────────────


def test_a21_ssh_cancel(tmp_path):
    from pmodel_core import executor as E
    from test_p0_smoke import _ssh_repo

    root, env = _ssh_repo(tmp_path)
    p = smoke.popen_pmodel(
        root, "run", "make", "--run", "easy", "--json", extra_env={**env, "PMODEL_STUB_SLEEP": "30"}
    )
    try:
        assert smoke.wait_for(
            lambda: any(
                (a / "handle.json").is_file() for a in smoke.attempts(root, "make", "easy")
            ),
            30,
        )
        h = smoke.read_json(smoke.attempts(root, "make", "easy")[-1] / "handle.json")
        assert h.get("kind") == "ssh", h
        c = smoke.pmodel(root, "run", "make", "--run", "easy", "--cancel", "--json", extra_env=env)
        assert c.rc == 0, str(c)
        log = (tmp_path / "ssh.log").read_text(encoding="utf-8")
        assert f"kill -TERM -{h['remote_pid']}" in log, log[-800:]
        assert smoke.wait_for(
            lambda: E.Executor.detect(smoke.run_dir(root, "make", "easy")).running is None, 45
        )
    finally:
        if p.poll() is None:
            p.send_signal(signal.SIGKILL)
        p.wait(timeout=30)
        for a in smoke.attempts(root, "make", "easy"):
            hp = a / "handle.json"
            if hp.is_file():
                pid = json.loads(hp.read_text()).get("remote_pid")
                if isinstance(pid, int):
                    try:
                        os.killpg(pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        pass


# ── D2-0145: 위험 감수 run 은 「끝남(위험 감수 R-…)」, 같은 사유 항목은 목록에서 빠짐 ─────────


def test_accept_risk_run_shows_finished_with_risk_and_item_disappears(tmp_path):
    import re

    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    revoke(root, "stub-a", "items-easy")
    r = smoke.pmodel(root, "run", "serve", "--json")
    assert r.rc == 1 and "upstream_revoked" in r.codes, str(r)
    it = next(
        i
        for i in smoke.pmodel(root, "decide", "--json").doc["result"]["items"]
        if str(i.get("id", "")).startswith("revoked-") and i.get("stage") == "serve"
    )
    d = _ok(choose(root, it["id"], "accept_risk"))
    rid = re.search(r"R-[0-9a-f]{8}", " ".join(d.next)).group(0)
    _ok(smoke.pmodel(root, "run", "serve", "--accept-risk", rid, "--json"))
    s = stage(root, "serve")
    print("위험 감수 run:", s["ko"])
    assert base_state(s) == "끝남" and rid in s["text"] and "위험 감수" in s["text"], s
    left = [
        i
        for i in smoke.pmodel(root, "decide", "--json").doc["result"]["items"]
        if i.get("id") == it["id"]
    ]
    assert left == [], "위험을 감수하고 끝난 run 의 같은 사유 항목이 목록에 남음"
