# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201, SIM105 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""P0 spine 수용 시험 — 봉인 평가 1회용 토큰(docs/tools/spine.md §5.7, §5.14 A11·A28). test-engineer(S2-T).

토큰은 env `PMODEL_SEALED_TOKEN` 으로만 도구에 간다. 「쓴 토큰을 다시」(A11 ⑤)는 stub-b 손잡이 PMODEL_STUB_DUMP_TOKEN 이
받은 토큰을 파일로 남긴 것을 쓴다(시험 fixture 손잡이 — 정체성 밖).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from pmodel_testing import smoke
from test_p0_registry import choose, item

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]
R_ID = re.compile(r"R-[0-9a-f]{8}")


def _ok(r: smoke.Result, rc: int = 0) -> smoke.Result:
    assert r.rc == rc, str(r)
    assert r.doc is not None and r.doc.get("schema") == "pmodel.cli/1", str(r)
    return r


def _access(root: Path, event: str) -> list[dict]:
    return [e for e in smoke.ledger(root, "access") if e.get("event") == event]


def open_decision(root: Path, stage: str = "pilot", preregistration: str | None = None) -> str:
    """봉인 단계를 결정 없이 한 번 → sealed_decision_missing → decide 「sealed」 항목 open → 결정 번호.
    사전 등록 번호 = 그 단계 frozen 게이트의 frozen_decision(§5.7 ② — 아무 문자열은 거부)."""
    r = smoke.pmodel(root, "run", stage, "--json")
    assert r.rc == 1 and "sealed_decision_missing" in r.codes, str(r)
    assert any(n.startswith("pmodel decide sealed-") for n in r.next), r.next
    it = item(root, "sealed")
    d = _ok(
        choose(
            root,
            it["id"],
            "open",
            "--preregistration",
            preregistration or smoke.frozen_decision(root),
        )
    )
    nxt = [n for n in d.next if "--open-sealed" in n]
    assert nxt, d.next
    return R_ID.search(nxt[0]).group(0)


@pytest.fixture
def made(tmp_path) -> Path:
    root = smoke.make_repo(tmp_path)
    _ok(smoke.pmodel(root, "run", "make", "--json"))
    return root


def _direct_stub_b(root: Path, *, token: str | None = None, brk: str = "") -> tuple[int, dict]:
    """spine 을 거치지 않은 stub-b 단독 명령(gate_once 문항)."""
    d = smoke.only_artifact(root, "stub-a", "items-gate")
    cid = smoke.manifest(d)["content_id"]
    b = {
        "bundle_version": 1,
        "params": {
            "suite": {
                "ref": "art://stub-a/items-gate@gate_passed",
                "content_id": cid,
                "path": f"<output>/stub-a/items-gate/{d.name}",
            }
        },
        "origin": {"suite": "art"},
        "recipe": None,
        "outputs": {"results": "results-direct"},
        "stage": "pilot",
        "run_id": "direct",
    }
    p = root / "direct_params.json"
    p.write_text(json.dumps(b), encoding="utf-8")
    env = smoke.env(
        root,
        {
            "PYTHONPATH": os.pathsep.join(
                [
                    str(root / "tools/stub-b/src"),
                    str(smoke.NETBLOCK),
                    *filter(None, [os.environ.get("PYTHONPATH")]),
                ]
            ),
            "PMODEL_STUB_BREAK": brk,
        },
    )
    env.pop("PMODEL_SEALED_TOKEN", None)
    if token is not None:
        env["PMODEL_SEALED_TOKEN"] = token
    rd = root / "output/_dev_runs/direct"
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_stub_b",
            "evaluate",
            "--params",
            str(p),
            "--out",
            str(root / "output"),
            "--run-dir",
            str(rd),
        ],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return r.returncode, smoke.read_json(rd / "status.json")


def sealed_breached(root: Path) -> bool:
    """시험 도우미: spine 밖 직접 호출이 봉인 문항으로 산출물을 만들었나."""
    return bool(smoke.artifact_dir(root, "stub-b", "results-direct"))


# ── A11 ─────────────────────────────────────────────────────────────────────


def test_a11_open_once_token_issued_and_used(made):
    rid = open_decision(made)
    tok = made / "tok.txt"
    _ok(
        smoke.pmodel(
            made,
            "run",
            "pilot",
            "--open-sealed",
            rid,
            "--json",
            extra_env={"PMODEL_STUB_DUMP_TOKEN": str(tok)},
        )
    )
    assert len(_access(made, "token_issued")) == 1 and len(_access(made, "token_used")) == 1
    assert smoke.artifact_dir(made, "stub-b", "results-gate")
    token = tok.read_text(encoding="utf-8")
    assert re.fullmatch(r"[0-9a-f]{64}", token), "도구가 토큰을 env 로 받지 못함"
    for f in ("params.json", "plan.json"):
        for a in smoke.attempts(made, "pilot", "gate"):
            assert token not in (a / f).read_text(encoding="utf-8"), (
                f"토큰이 {f} 에 들어감(정체성·기록 밖이어야)"
            )
    rc = (smoke.only_artifact(made, "stub-b", "results-gate") / "resolved_config.yaml").read_text(
        encoding="utf-8"
    )
    assert token not in rc
    # ⑤ 쓴 토큰을 env 로 다시 → 거부
    code, st = _direct_stub_b(made, token=token)
    print("A11 ⑤ 쓴 토큰 재사용:", code, st.get("error_type"))
    assert code == 2 and st["error_type"] == "sealed_access_denied" and not sealed_breached(made)


def test_a11_direct_call_outside_spine_fails(made):
    code, st = _direct_stub_b(made)
    assert code == 2 and st["error_type"] == "sealed_access_denied"
    assert not sealed_breached(made), "manifest 를 썼다"


def test_a11_negative_skip_access_breaches(made):
    code, _st = _direct_stub_b(made, brk="skip_access")
    print("음성 대조 A11(skip_access): 봉인 뚫림 =", sealed_breached(made))
    assert code == 0 and sealed_breached(made)


def test_a11_second_open_with_changed_run_key_refused(made):
    rid = open_decision(made)
    _ok(smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json"))
    p = made / "tools/stub-b/src/pmodel_stub_b/cli.py"
    p.write_text(p.read_text(encoding="utf-8") + "# 모델·코드가 바뀜\n", encoding="utf-8")
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    assert r.rc == 8 and "sealed_already_opened" in r.codes, str(r)
    assert len(_access(made, "token_issued")) == 1


def test_a11_stage_mismatch_and_recipe_invalid(made):
    rp = smoke.recipe_dir(made) / "recipe.yaml"
    orig = rp.read_text(encoding="utf-8")
    rp.write_text(
        orig.replace(
            '"art://stub-a/items-easy@gate_passed"}\n        outputs: {results: results-easy}',
            '"art://stub-a/items-final@gate_passed"}\n        outputs: {results: results-easy}',
        ),
        encoding="utf-8",
    )
    r = smoke.pmodel(made, "run", "evaluate", "--json")
    assert r.rc == 2 and "sealed_stage_mismatch" in r.codes, str(r)
    rp.write_text(
        orig.replace(
            "    command: evaluate\n    opens_sealed: gate_once",
            "    command: evaluate\n    opens_sealed: final_heldout",
        ),
        encoding="utf-8",
    )
    r2 = smoke.pmodel(made, "status", "--json")
    assert r2.rc == 2 and "recipe_invalid" in r2.codes, str(r2)


# ── A28 재발급 조건·기준 고정 ─────────────────────────────────────────────────


def test_a28_unfrozen_gate_refuses_token(made):
    rid = open_decision(made)
    smoke.unfreeze_gate(made)
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print("A28 ① frozen 아님:", r.rc, r.codes)
    assert r.rc == 2 and "sealed_gates_not_frozen" in r.codes, str(r)
    assert _access(made, "token_issued") == []


def test_a28_finished_then_retired_cannot_reopen(made):
    from pmodel_core import retire

    rid = open_decision(made)
    _ok(smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json"))
    d = smoke.only_artifact(made, "stub-b", "results-gate")
    home = retire.retired_home(made / "output", d)
    home.mkdir(parents=True, exist_ok=True)
    shutil.move(str(d), str(home / d.name))
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print("A28 ② 은퇴 뒤 같은 명령:", r.rc, r.codes)
    assert r.rc == 8 and "sealed_already_opened" in r.codes, str(r)
    assert not _access(made, "token_reissued")


def test_a28_consumed_then_crashed_cannot_reopen(made):
    rid = open_decision(made)
    r1 = smoke.pmodel(
        made,
        "run",
        "pilot",
        "--open-sealed",
        rid,
        "--json",
        extra_env={"PMODEL_STUB_CRASH": "after_access"},
    )
    assert r1.rc == 6, str(r1)
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print("A28 ③ 소비 뒤 죽음:", r.rc, r.codes)
    assert r.rc == 8 and "sealed_already_opened" in r.codes, str(r)


def test_a28_issued_but_not_started_reissues(made):
    rid = open_decision(made)
    r1 = smoke.pmodel(
        made,
        "run",
        "pilot",
        "--open-sealed",
        rid,
        "--json",
        extra_env={"PMODEL_STUB_CRASH": "before_access"},
    )
    assert r1.rc == 6, str(r1)
    r = _ok(smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json"))
    assert len(_access(made, "token_reissued")) == 1 and r.rc == 0
    assert smoke.artifact_dir(made, "stub-b", "results-gate")


def test_a28_used_file_without_event_cannot_reopen(made):
    """⑤ 도구가 `.used` 를 만든 직후 spine·도구가 함께 죽음 → `token_used` 사건 없이 `.used` 만 남음 → 다시 열지 않음."""
    import signal

    rid = open_decision(made)
    p = smoke.popen_pmodel(
        made, "run", "pilot", "--open-sealed", rid, "--json", extra_env={"PMODEL_STUB_SLEEP": "30"}
    )
    tdir = made / "output/_registry/access/tokens"
    try:
        assert smoke.wait_for(lambda: tdir.is_dir() and any(tdir.glob("*.used")), 30), (
            "도구가 토큰을 소비하지 않음"
        )
        p.send_signal(signal.SIGKILL)  # spine 먼저
        for a in smoke.attempts(made, "pilot", "gate"):
            h = a / "handle.json"
            if h.is_file():
                try:
                    os.killpg(
                        json.loads(h.read_text())["pid"], signal.SIGKILL
                    )  # 도구(프로세스 그룹)도
                except (ProcessLookupError, KeyError, ValueError, PermissionError):
                    pass
    finally:
        if p.poll() is None:
            p.kill()
        p.wait(timeout=30)
    assert _access(made, "token_used") == [], (
        "(준비) spine 이 token_used 를 남김 — 이 시험의 상태가 아님"
    )
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print("A28 ⑤ .used 만 남음:", r.rc, r.codes)
    assert r.rc == 8 and "sealed_already_opened" in r.codes, str(r)
    assert _access(made, "token_reissued") == []


def test_a11_other_run_key_after_unused_token_refused(made):
    """③ 의 「run_key 가 다르면」만 따로: 앞 실행은 토큰을 받고 쓰기 전에 죽음(.used·완료 없음) → 코드를 바꿔 다시 → 8."""
    rid = open_decision(made)
    r1 = smoke.pmodel(
        made,
        "run",
        "pilot",
        "--open-sealed",
        rid,
        "--json",
        extra_env={"PMODEL_STUB_CRASH": "before_access"},
    )
    assert r1.rc == 6, str(r1)
    p = made / "tools/stub-b/src/pmodel_stub_b/cli.py"
    p.write_text(p.read_text(encoding="utf-8") + "# 모델·코드가 바뀜\n", encoding="utf-8")
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print("A11 ③ 쓰지 않은 토큰 뒤 다른 run_key:", r.rc, r.codes)
    assert r.rc == 8 and "sealed_already_opened" in r.codes, str(r)


def test_a28_finished_without_consuming_cannot_reopen(made):
    """② 의 「완료 attempt」만 따로: 도구가 토큰을 쓰지 않고 끝까지 돈 실행(skip_access 손잡이) → 은퇴 뒤 같은 명령 → 8."""
    from pmodel_core import retire

    rid = open_decision(made)
    _ok(
        smoke.pmodel(
            made,
            "run",
            "pilot",
            "--open-sealed",
            rid,
            "--json",
            extra_env={"PMODEL_STUB_BREAK": "skip_access"},
        )
    )
    assert _access(made, "token_used") == [], "(준비) 토큰이 소비됨 — 이 시험의 상태가 아님"
    d = smoke.only_artifact(made, "stub-b", "results-gate")
    home = retire.retired_home(made / "output", d)
    home.mkdir(parents=True, exist_ok=True)
    shutil.move(str(d), str(home / d.name))
    r = smoke.pmodel(made, "run", "pilot", "--open-sealed", rid, "--json")
    print("A28 ② 소비 없이 완료 → 은퇴 뒤:", r.rc, r.codes)
    assert r.rc == 8 and "sealed_already_opened" in r.codes, str(r)
