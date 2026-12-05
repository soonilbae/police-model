# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501, SLF001 — assert, 긴 기대 글, 같은 도구의 내부 함수
"""§35.33 ② 서빙 손잡이(R-qg-serve) — 구현자 최소 시험(계약 오라클·골든 확장·음성 대조 확장은 test-engineer 몫).

ⓐ 주지 않으면 본문에서 빠짐(serve_init None · body_params 에 칸 없음) · 다른 명령은 받지 않음 · 짝 검사(fixed ⇔ group_requests · 예산 ≥ batch)
ⓑ 엔진 인자: 주지 않으면 지금 인자 그대로(텐서 병렬 1 · 접두 캐시 끔 · 배치 불변 setdefault) · 엔진 자리 = 장 tp 개 묶음
ⓒ 가짜 엔진 종단: 연속 채움 · fixed 덩이(엔진 1 대 4) · 접두 캐시 덩이 비움 — 내용 파일 바이트 같음(가짜 한정) · 본문 차이 = 준 칸뿐 ·
   respgen.qgen.timing 셈(엔진 호출 수 · 덩이 수 · 캐시 비움) · 캐시 비움 실패 → run 실패 · 연속 채움 죽였다 재개
ⓓ qg-compare bytes_equal — 같은 설정 두 번 같음 · 손잡이로 바꾼 산출은 다름(처음 갈린 호출)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import qgen_fx as Q
from pmodel_respgen import params as PR
from pmodel_respgen import qgcompare as QCMP
from pmodel_respgen import qgrun as QR
from pmodel_respgen.engines import vllm as EV
from test_qg_engines import _body_diff, _bytes, _pieces

SERVE = {
    "engine_fill": "continuous",
    "engine_tp": 2,
    "engine_mem_util": 0.9,
    "engine_prefix_cache": True,
    "engine_max_batched_tokens": 8192,
    "engine_batch_invariant": False,
    "group_rule": "fixed",
    "group_requests": 16,
}


def _params(tmp: Path, **over: Any) -> PR.QgenParams:
    out = tmp / "pp"
    out.mkdir(parents=True, exist_ok=True)
    return PR.QgenParams.model_validate(Q.world(out, **over))


# ───────────────────────────── ⓐ 파라미터 ─────────────────────────────


def test_absent_knobs_drop_from_body(tmp_path: Path) -> None:
    p = _params(tmp_path)
    assert p.serve_init() is None
    assert not set(PR.SERVE_PARAMS) & set(PR.body_params(p))
    assert (p.continuous, p.tp, p.fixed_groups) == (False, 1, False)
    q = _params(tmp_path, **SERVE)
    assert set(PR.SERVE_PARAMS) <= set(PR.body_params(q))
    assert q.serve_init() == {
        "metrics": True,
        "fill": "continuous",
        "tp": 2,
        "mem_util": 0.9,
        "prefix_cache": True,
        "max_batched_tokens": 8192,
        "batch_invariant": False,
    }
    # 덩이 규칙만 준 run 도 서빙 칸(지표 켬)은 생김 — 엔진 인자 칸은 없음
    r = _params(tmp_path, group_rule="fixed", group_requests=8)
    assert r.serve_init() == {"metrics": True}


def test_other_commands_reject_serve_knobs() -> None:
    for cmd in ("qanswer", "selfrw", "qverify"):
        assert "engine_fill" not in PR.COMMAND_FIELDS[cmd]
    assert "engine_fill" in PR.COMMAND_FIELDS["qgen"]


def test_serve_pair_findings(tmp_path: Path) -> None:
    errs = lambda **kw: [f.message for f in QR.serve_findings(_params(tmp_path, **kw))]  # noqa: E731
    assert errs() == []
    assert any("group_requests" in m for m in errs(group_rule="fixed"))
    assert any("fixed 에서만" in m for m in errs(group_requests=8))
    assert any("group_requests" in m for m in errs(group_rule="even", group_requests=8))
    assert errs(group_rule="fixed", group_requests=8) == []
    assert any("batch" in m for m in errs(engine_max_batched_tokens=2))  # batch 4
    with pytest.raises(ValueError, match="engine_mem_util"):
        _params(tmp_path, engine_mem_util=0.99)
    with pytest.raises(ValueError, match="engine_tp"):
        _params(tmp_path, engine_tp=4)


# ───────────────────────────── ⓑ 엔진 인자 · 자리 ─────────────────────────────


def test_vllm_kwargs_default_unchanged() -> None:
    assert EV.serve_kwargs({}) == {"tensor_parallel_size": 1, "enable_prefix_caching": False}
    s = {
        "serve": {
            "metrics": True,
            "tp": 2,
            "prefix_cache": True,
            "mem_util": 0.95,
            "max_batched_tokens": 4096,
        }
    }
    assert EV.serve_kwargs(s) == {
        "tensor_parallel_size": 2,
        "enable_prefix_caching": True,
        "gpu_memory_utilization": 0.95,
        "max_num_batched_tokens": 4096,
        "disable_log_stats": False,
    }
    env: dict[str, str] = {}
    EV.batch_invariant_env({}, env)
    assert env == {"VLLM_BATCH_INVARIANT": "1"}
    env = {"VLLM_BATCH_INVARIANT": "1"}
    EV.batch_invariant_env({"serve": {"batch_invariant": False}}, env)
    assert env == {"VLLM_BATCH_INVARIANT": "0"}
    env = {}
    EV.batch_invariant_env({"serve": {"batch_invariant": True}}, env)
    assert env == {"VLLM_BATCH_INVARIANT": "1"}


def test_engine_slots_tp(tmp_path: Path) -> None:
    g = [{"index": i, "total_mb": 81920} for i in range(8)]
    p = lambda **kw: _params(tmp_path, engine="vllm", **kw)  # noqa: E731
    assert QR.engine_slots(p(num_engines=1), g) == [None]  # 지금 규칙(엔진 하나 = 물려받음)
    assert QR.engine_slots(p(num_engines=8), g) == [str(i) for i in range(8)]
    assert QR.engine_slots(p(num_engines=1, engine_tp=2), g) == ["0,1"]
    assert QR.engine_slots(p(num_engines=1, engine_tp=2), g[4:6]) == [None]  # 보이는 장 = tp
    assert QR.engine_slots(p(num_engines=4, engine_tp=2), g) == ["0,1", "2,3", "4,5", "6,7"]
    assert QR.engine_slots(p(num_engines=8, engine_tp=2), g) == ["0,1", "2,3", "4,5", "6,7"]
    assert QR.engine_slots(p(num_engines=3), None) == [None, None, None]  # 가짜


def test_slices_and_fixed_groups(tmp_path: Path) -> None:
    xs = list(range(10))
    assert QR.slices(xs, _params(tmp_path)) == [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9]]  # batch 4
    assert QR.slices(xs, _params(tmp_path, engine_fill="continuous")) == [xs]
    assert QR.slices([], _params(tmp_path, engine_fill="continuous")) == []

    def req(i: str, ch: str) -> QR.Req:
        return QR.Req(i, "plan", ch, 1, "", 0.0, 0, ch)

    reqs = [req("b2", "c2"), req("a1", "c1"), req("b1", "c2"), req("a2", "c1"), req("c1", "c3")]
    got = [[r.id for r in g] for g in QR.group_fixed(reqs, 2)]
    assert got == [["a1", "a2"], ["b1", "b2"], ["c1"]]  # (청크 id, 요청 id) 순 · 2 개씩
    assert [[r.id for r in g] for g in QR.group_fixed(reqs, 8)] == [["a1", "a2", "b1", "b2", "c1"]]


# ───────────────────────────── ⓒ 가짜 엔진 종단 ─────────────────────────────


def _run(tmp: Path, name: str, env: dict[str, str] | None = None, **over: Any) -> dict[str, Any]:
    out = tmp / name / "out"
    out.mkdir(parents=True)
    p = Q.world(out, mode="cpt", rows=_pieces(), **over)
    code, st, log = Q.run(p, out, tmp / name / "run", env=env)
    assert code == 0, log[-3000:]
    return Q.read(out, st)


def test_continuous_fill_same_bytes_fewer_calls(tmp_path: Path) -> None:
    a = _run(tmp_path, "s", engine_fill="static")
    b = _run(tmp_path, "c", engine_fill="continuous")
    assert _bytes(a["dir"]) == _bytes(b["dir"])  # 가짜 엔진 한정
    assert (
        a["manifest"]["content_id"] != b["manifest"]["content_id"]
    )  # 채움 방식 = 실행 열쇠·본문 안
    assert _body_diff(a["dir"], b["dir"]) == {"engine_fill": ("static", "continuous")}
    ta, tb = a["measures"]["respgen.qgen.timing"], b["measures"]["respgen.qgen.timing"]
    assert set(ta["phases"]) == set(tb["phases"]) and "gen1" in ta["phases"]
    for ph in ta["phases"]:
        assert ta["phases"][ph]["requests"] == tb["phases"][ph]["requests"]
        assert tb["phases"][ph]["engine_calls"] <= tb["phases"][ph]["groups"] * 2
    sa = sum(x["engine_calls"] for x in ta["phases"].values())
    sb = sum(x["engine_calls"] for x in tb["phases"].values())
    assert sb < sa  # 연속 채움 = 덩이마다 탐욕·표집 각 한 호출
    assert ta["engine"]["fill"] == "static" and tb["engine"]["fill"] == "continuous"
    assert ta["preemptions"] is None  # 가짜 엔진은 선점 수를 내지 않음(0 아님)


def test_default_run_timing_and_no_serve(tmp_path: Path) -> None:
    a = _run(tmp_path, "d")
    t = a["measures"]["respgen.qgen.timing"]
    assert t["engine"]["fill"] == "static" and t["engine"]["tp"] == 1 and t["prefix_resets"] == 0
    assert t["engine"]["group_rule"] == "even" and t["preemptions"] is None
    rc = (a["dir"] / "resolved_config.yaml").read_text(encoding="utf-8")
    assert not any(k in rc for k in PR.SERVE_PARAMS)


def test_fixed_groups_engines_1_vs_4(tmp_path: Path) -> None:
    f1 = _run(tmp_path, "f1", group_rule="fixed", group_requests=8, num_engines=1)
    f4 = _run(tmp_path, "f4", group_rule="fixed", group_requests=8, num_engines=4)
    assert _bytes(f1["dir"]) == _bytes(f4["dir"])
    assert _body_diff(f1["dir"], f4["dir"]) == {
        "num_engines": (1, 4)
    }  # 엔진 수는 본문에 남김(리뷰 080207Z ①)
    g1 = {k: v["groups"] for k, v in f1["measures"]["respgen.qgen.timing"]["phases"].items()}
    g4 = {k: v["groups"] for k, v in f4["measures"]["respgen.qgen.timing"]["phases"].items()}
    assert g1 == g4  # 덩이 구성이 엔진 수와 무관
    # 음성 대조 — even 덩이는 엔진 수에 따라 덩이 수가 달라짐(자가 덩이 구성 차이를 볼 수 있는지)
    e1 = _run(tmp_path, "e1", num_engines=1)
    e4 = _run(tmp_path, "e4", num_engines=4)
    h1 = {k: v["groups"] for k, v in e1["measures"]["respgen.qgen.timing"]["phases"].items()}
    h4 = {k: v["groups"] for k, v in e4["measures"]["respgen.qgen.timing"]["phases"].items()}
    assert h1 != h4


def test_prefix_cache_reset_per_group(tmp_path: Path) -> None:
    a = _run(tmp_path, "p", engine_prefix_cache=True, group_rule="fixed", group_requests=8)
    t = a["measures"]["respgen.qgen.timing"]
    assert t["prefix_resets"] == sum(v["groups"] for v in t["phases"].values()) > 0
    out = tmp_path / "pf" / "out"
    out.mkdir(parents=True)
    p = Q.world(out, mode="cpt", rows=_pieces(), engine_prefix_cache=True)
    code, _st, log = Q.run(
        p, out, tmp_path / "pf" / "run", env=Q.faults({"*prefix_reset_fail": True})
    )
    assert code != 0 and "접두 캐시" in log


def test_continuous_kill_resume(tmp_path: Path) -> None:
    ref = _run(tmp_path, "ref", engine_fill="continuous", num_engines=4)
    out = tmp_path / "k" / "out"
    out.mkdir(parents=True)
    p = Q.world(out, mode="cpt", rows=_pieces(), engine_fill="continuous", num_engines=4)
    code, _st, _log = Q.run(p, out, tmp_path / "k" / "run1", env=Q.faults({"*kill_after": 2}))
    assert code != 0
    assert list((out / "_partial").rglob("chunk_*.jsonl.zst"))
    code, st, log = Q.run(p, out, tmp_path / "k" / "run2")
    assert code == 0, log[-2000:]
    r = Q.read(out, st)
    assert r["manifest"]["content_id"] == ref["manifest"]["content_id"]
    assert (
        sum(v["groups_resumed"] for v in r["measures"]["respgen.qgen.timing"]["phases"].values())
        > 0
    )


# ───────────────────────────── ⓓ qg-compare bytes_equal ─────────────────────────────


def test_compare_bytes_equal(tmp_path: Path) -> None:
    a = _run(tmp_path, "a", engine_fill="continuous")
    b = _run(tmp_path, "b", engine_fill="continuous")
    r = QCMP.compare(a["dir"], b["dir"])
    assert r["same"] and r["bytes_equal"]["equal"] and r["bytes_equal"]["files"] >= 4
    assert QCMP.main([str(a["dir"]), str(b["dir"]), "--bytes"]) == 0
    c = _run(tmp_path, "c", env=Q.faults({"*seed_echo": True}), engine_fill="continuous")
    r = QCMP.compare(a["dir"], c["dir"])
    be = r["bytes_equal"]
    assert not be["equal"] and any(x.startswith("calls/") for x in be["differ"])
    assert be["first_call"] is not None and be["first_call"]["kind"] == "solve"
    assert "think" in be["first_call"]["fields"]
    assert QCMP.main([str(a["dir"]), str(c["dir"]), "--bytes"]) == 1
    json.dumps(r)  # 직렬화 가능


# ───────────────────────────── ⓔ 같은 열쇠 · 다른 이름 run — 부분 산출을 나눠 쓰지 않음 ─────────────────────────────


def _run_named(
    tmp: Path, out: Path, name: str, p: dict[str, Any], env: dict[str, str] | None = None
) -> tuple[int, dict, str]:
    """SX.run 과 같되 산출 이름(bundle outputs)을 줌 — 레시피 run 마다 이름이 다른 벤치 두 run(_1 · _2)의 꼴."""
    import os  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415

    import self_fx as SX  # noqa: PLC0415

    run_dir = (
        tmp / f"run-{name}-{len(list(tmp.glob(f'run-{name}-*')))}"
    )  # 같은 이름 다시 돌림 = 새 run 폴더
    run_dir.mkdir(parents=True)
    pf = run_dir / "params.json"
    pf.write_text(
        json.dumps(
            {"params": p, "outputs": {"qgen": name, "qg_report": f"{name}-report"}},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    e = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")} | (env or {})
    code = f"import sys; sys.path.insert(0, {str(SX.TOOL_SRC)!r}); from pmodel_respgen.cli import main; raise SystemExit(main())"
    r = subprocess.run([sys.executable, "-I", "-c", code, "qgen", "--params", str(pf), "--out", str(out), "--run-dir", str(run_dir)],
                       capture_output=True, text=True, timeout=300, cwd=run_dir, env=e, check=False)  # fmt: skip
    st = run_dir / "status.json"
    return r.returncode, (json.loads(st.read_text()) if st.is_file() else {}), r.stdout + r.stderr


def test_same_key_other_name_does_not_share_partial(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    p = Q.world(out, mode="cpt", rows=_pieces(), engine_fill="continuous", num_engines=4)
    code, _st, _log = _run_named(tmp_path, out, "bench-a", p, env=Q.faults({"*kill_after": 2}))
    assert code != 0
    left = sorted(
        x.relative_to(out / "_partial").parts[1]
        for x in (out / "_partial").rglob("chunk_*.jsonl.zst")
    )
    assert left and set(left) == {"bench-a"}  # 부분 산출 자리 = 열쇠/산출 이름/qgen
    code, st, log = _run_named(tmp_path, out, "bench-b", p)
    assert code == 0, log[-2000:]
    r = Q.read(out, st)
    assert r["manifest"]["resumed_from"] is None  # 다른 이름 run 의 덩이를 이어 받지 않음
    assert (
        sum(v["groups_resumed"] for v in r["measures"]["respgen.qgen.timing"]["phases"].values())
        == 0
    )
    assert list(
        (out / "_partial").rglob("chunk_*.jsonl.zst")
    )  # 끝난 run 이 남의 부분 산출을 지우지 않음
    code, st, log = _run_named(tmp_path, out, "bench-a", p)  # 같은 이름 다시 = 이어 받음
    assert code == 0, log[-2000:]
    ra = Q.read(out, st)
    assert ra["manifest"]["resumed_from"] is not None
    assert ra["manifest"]["content_id"] == r["manifest"]["content_id"]
    assert not list((out / "_partial").rglob("chunk_*"))
