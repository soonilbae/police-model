# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101 — assert
"""실행 기록 비용 줄 rg-runcost-1(§35.15 「누적 GPU 초」 ⓒ · §35.17 ⑤ — R-qg 보강 2) — 구현자 최소 시험(계약 오라클·확장은 test-engineer 몫).

ⓐ qgen 성공: 표준 출력 마지막 줄 = 비용 줄 · 호출·토큰 = qgen.json cost.own · own = measure · complete
ⓑ qgen 사후 검사 실패(후보 0): 줄 state failed · error_type postcheck_failed · own(measure) 있음 · 쓴 호출 수 > 0
ⓒ qgen 일부러 죽였다(SIGKILL) 재개: 둘째 시도 줄의 attempt + resumed = own(이어 받은 덩이는 이 시도 비용이 아님)
ⓓ qverify 끝점 중단(endpoint_unavailable): 줄 state failed · own null · 보낸 덩이가 장부에 다 안 적힘(complete false — 값은 하한)
ⓔ qverify 성공: 검증 호출·토큰 = 머리 cost.own · 형식 사전 점검 호출 수 · gpu 0
ⓕ 캐시 적중: cached true · 쓴 것 0
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import qgen_fx as Q
import qverify_fx as V
import self_fx as SX
from pmodel_respgen import runcost as RC


def _merged(
    command: str,
    params: dict[str, Any],
    out: Path,
    run_dir: Path,
    env: dict[str, str] | None = None,
) -> tuple[int, dict, str]:
    """spine 실행기처럼 표준 오류를 표준 출력에 합쳐 받음(attempt_N/stdout.log 와 같은 꼴) — 마지막 줄이 비용 줄인지 보려고."""
    run_dir.mkdir(parents=True, exist_ok=True)
    pf = run_dir / "params.json"
    pf.write_text(json.dumps({"params": params}, ensure_ascii=False), encoding="utf-8")
    e = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    e.update(env or {})
    code = f"import sys; sys.path.insert(0, {str(SX.TOOL_SRC)!r}); from pmodel_respgen.cli import main; raise SystemExit(main())"
    r = subprocess.run([sys.executable, "-I", "-c", code, command, "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300, cwd=run_dir, env=e, check=False)  # fmt: skip
    st = run_dir / "status.json"
    return r.returncode, (json.loads(st.read_text()) if st.is_file() else {}), r.stdout


def _qgen(
    tmp: Path, name: str, env: dict[str, str] | None = None, **kw: Any
) -> tuple[int, dict, str, Path]:
    out = tmp / name / "out"
    out.mkdir(parents=True, exist_ok=True)
    p = Q.world(out, **kw)
    code, st, log = _merged("qgen", p, out, tmp / name / "run", env=env)
    return code, st, log, out


def _last_line(log: str) -> dict[str, Any]:
    tail = [x for x in log.splitlines() if x.strip()][-1]
    return json.loads(tail)[RC.MARK]


def test_qgen_success_line(tmp_path: Path) -> None:
    code, st, log, out = _qgen(tmp_path, "a", mode="cpt")
    assert code == 0, log[-2000:]
    c = RC.parse(log)
    assert c is not None and c == _last_line(log)
    r = Q.read(out, st)
    own = r["header"]["cost"]["own"]
    meas = json.loads((r["dir"] / "measures.json").read_text())["respgen.qgen.cost"]
    a = c["attempt"]
    assert (c["rule"], c["command"], c["state"], c["exit_code"], c["error_type"], c["cached"]) == (
        RC.RULE, "qgen", "completed", 0, None, False,
    )  # fmt: skip
    assert a["gen_calls"] == own["gen_calls"] > 0 and a["gen_tokens"] == own["gen_tokens"]
    assert a["verify_calls"] == 0 and a["complete"] is True and a["engines"] == meas["engines"]
    assert c["own"] == meas["own"] and c["resumed"] == {"gen_calls": 0, "verify_calls": 0}
    assert set(c["outputs"]) == {"qgen", "qg_report"}


def test_qgen_postcheck_failure_line(tmp_path: Path) -> None:
    code, st, log, _out = _qgen(tmp_path, "b", env=Q.faults({"plan:*": "bad_json"}), mode="cpt")
    assert code == 1 and st.get("error_type") == "postcheck_failed"
    c = _last_line(log)
    assert c["state"] == "failed" and c["error_type"] == "postcheck_failed"
    assert c["attempt"]["gen_calls"] > 0 and c["attempt"]["complete"] is True
    assert c["own"] is not None and c["own"]["gen_calls"] == c["attempt"]["gen_calls"]


def test_qgen_kill_then_resume_split(tmp_path: Path) -> None:
    code, _st, log, out = _qgen(
        tmp_path, "k", env=Q.faults({"*kill_after": 2}), mode="sft", num_engines=2
    )
    assert (
        code != 0 and RC.parse(log) is None
    )  # SIGKILL — 줄을 남길 틈이 없음(부분 산출만 남음 — 보고 한계)
    p = Q.world(out, mode="sft", num_engines=2)
    code, st, log = _merged("qgen", p, out, tmp_path / "k" / "run2")
    assert code == 0, log[-2000:]
    c = _last_line(log)
    own = Q.read(out, st)["header"]["cost"]["own"]
    assert c["resumed"]["gen_calls"] > 0 and c["attempt"]["groups"]["gen"]["resumed"] > 0
    assert c["attempt"]["gen_calls"] + c["resumed"]["gen_calls"] == own["gen_calls"]


def _qv(tmp: Path, name: str) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    out, qp, qg = V.qgen_out(tmp, name, mode="cpt")
    return out, V.world(out, qp, qg, mode="cpt"), qg


def test_qverify_abort_and_success_lines(tmp_path: Path) -> None:
    out, p, qg = _qv(tmp_path, "v")
    pk = {**p, "verify": {**p["verify"], "abort_after_consecutive_failures": 1}}
    with V.FakeVerifier(V.info_of(qg), fail_kinds={"blind_b", "blind"}) as srv:
        code, st, log = _merged("qverify", pk, out, tmp_path / "v" / "k1", env=V.env(srv.port))
    assert code == 1 and st.get("error_type") == "endpoint_unavailable"
    c = _last_line(log)
    assert c["state"] == "failed" and c["error_type"] == "endpoint_unavailable" and c["own"] is None
    g = c["attempt"]["groups"]["verify"]
    assert c["attempt"]["complete"] is False and g["dispatched"] > g["recorded"]
    assert c["attempt"]["verify_calls"] >= 1 and c["attempt"]["gpu_seconds"] == 0.0
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, st, log = _merged("qverify", pk, out, tmp_path / "v" / "k2", env=V.env(srv.port))
    assert code == 0, log[-2000:]
    c = _last_line(log)
    r = V.read(out, st)
    own = r["header"]["cost"]["own"]
    assert c["state"] == "completed" and c["attempt"]["complete"] is True
    assert c["attempt"]["verify_calls"] + c["resumed"]["verify_calls"] == own["verify_calls"]
    assert c["attempt"]["probe_calls"] >= 1
    # ⓕ 같은 명령 다시 — 캐시 적중: 쓴 것 0
    with V.FakeVerifier(V.info_of(qg)) as srv:
        code, st, log = _merged("qverify", pk, out, tmp_path / "v" / "k3", env=V.env(srv.port))
    assert code == 0
    c = _last_line(log)
    assert c["cached"] is True and c["attempt"]["verify_calls"] == 0 and c["own"] is None


def test_qanswer_success_line(tmp_path: Path, monkeypatch: Any) -> None:
    import qanswer_fx as W  # noqa: PLC0415
    from pmodel_respgen import qvleak as LK  # noqa: PLC0415

    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")
    monkeypatch.setenv("PMODEL_RESPGEN_FAKE_STUDENT", "1")
    base = W.verified(tmp_path, "base")
    w = dict(base)
    w["out"] = W.copy_out(base["out"], tmp_path / "qa" / "out")
    with W.FakeClaims() as srv:
        p = W.world(w, num_engines=2)
        code, st, log = _merged(
            "qanswer", p, w["out"], tmp_path / "qa" / "run", env=W.env(srv.port)
        )
    assert code == 0, log[-3000:]
    c = _last_line(log)
    r = W.read(w["out"], st)
    own = r["header"]["cost"]["own"]
    meas = json.loads((r["dir"] / "measures.json").read_text())
    a = c["attempt"]
    assert c["command"] == "qanswer" and c["state"] == "completed" and a["complete"] is True
    assert a["gen_calls"] == own["gen_calls"] > 0 and a["gen_tokens"] == own["gen_tokens"]
    assert a["verify_calls"] == own["verify_calls"] and a["verify_tokens"] == own["verify_tokens"]
    assert a["engines"] == meas["respgen.engine"]["num_engines"] and a["gpu_seconds"] >= 0.0
    assert c["own"] == meas["respgen.qanswer.cost"]["own"]
