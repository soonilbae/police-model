# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501, SLF001 — assert, 긴 기대 글, 같은 도구의 내부 함수
"""§35.21 덩이 = 청크(문서) 단위 — 구현자 최소 시험(계약 오라클·음성 대조 확장은 test-engineer 몫).

ⓐ qgen 덩이 나눔: 청크 하나 = 덩이 하나(청크 id 순) · 엔진 수와 무관
ⓑ qgen 엔진 1 대 4(가짜 엔진) 산출 바이트·content_id 같음 — 재풀이 표집(self_solve, 온도 1.0) 포함 · 엔진이 받은 씨앗을 산출에 드러내는
   손잡이 `*seed_echo` 로 씨앗 = seed + 시도 번호(엔진·덩이 번호 없음) 단언 · measure respgen.qgen.cost.engines = 실제 띄운 엔진 수
ⓒ 엔진 4 로 일부러 죽였다 재개 → 엔진 1 과 같은 바이트(부분 산출은 덩이 단위)
ⓓ qanswer 엔진 1 대 4 — 끝점(주장 대조) 응답은 가짜 끝점으로 고정한 뒤 산출 바이트·content_id 같음(병렬 배치 차이 0 · 끝점 응답 차이는 이 시험 밖)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import qanswer_fx as W
import qgen_fx as Q
from pmodel_respgen import _frame as F
from pmodel_respgen import qgrun as QR
from pmodel_respgen import qvleak as LK
from pmodel_respgen import selfrun as SRUN


def _pieces() -> list[dict[str, Any]]:
    """다섯 청크(같은 문서를 조문 단위로 — 시작 좌표는 문서 글에서 찾음) — 엔진 4 가 다 쓰이게 덩이 ≥ 4."""
    a, *rest = Q.CH2.split("\n\n## ")
    parts = [Q.CH1, a, *("## " + x for x in rest), Q.CH3]
    parts = [x if x.endswith("\n") else x + "\n" for x in parts]
    rows = []
    for n, t in enumerate(parts, 1):
        start = Q.DOC_TEXT.find(t)
        assert start >= 0, t
        rows.append(Q.chunk_row(n, t, start))
    return rows


def _qgen(
    tmp: Path, name: str, engines: int, mode: str, env: dict[str, str] | None = None
) -> dict[str, Any]:
    out = tmp / name / "out"
    out.mkdir(parents=True)
    p = Q.world(out, mode=mode, rows=_pieces(), num_engines=engines)
    code, st, log = Q.run(p, out, tmp / name / "run", env=env)
    assert code == 0, log[-3000:]
    return Q.read(out, st)


def _bytes(d: Path) -> dict[str, bytes]:
    return {
        x.relative_to(d).as_posix(): x.read_bytes()
        for x in sorted(d.rglob("*"))
        if x.is_file()
        and x.name not in ("manifest.json", "measures.json")
        and "logs" not in x.relative_to(d).parts
    }


# ───────────────────────────── ⓐ 덩이 나눔 ─────────────────────────────


def test_group_by_chunk_one_chunk_per_group() -> None:
    def req(cid: str, ch: str) -> QR.Req:
        return QR.Req(cid, "gen", cid, 1, "p", 0.0, 0, ch)

    reqs = [req("a1", "c2"), req("b1", "c1"), req("a2", "c2"), req("b2", "c1"), req("c1", "c3")]
    g = QR.group_by_chunk(reqs)
    assert [[r.id for r in x] for x in g] == [["b1", "b2"], ["a1", "a2"], ["c1"]]
    big = [req(f"x{i:04d}", "c9") for i in range(QR.CHUNK_PER_GROUP + 3)]
    assert [len(x) for x in QR.group_by_chunk(big)] == [QR.CHUNK_PER_GROUP, 3]
    rows = [{"id": i, "k": k} for i, k in (("1", "b"), ("2", "a"), ("3", "b"))]
    assert SRUN.chunked_by(rows, lambda r: r["k"]) == [[rows[1]], [rows[0], rows[2]]]


# ───────────────────────────── ⓑ 엔진 1 대 4 · ⓒ 죽였다 재개 ─────────────────────────────


@pytest.mark.parametrize("mode", ["cpt", "sft"])
def test_qgen_engines_1_vs_4_same_bytes(tmp_path: Path, mode: str) -> None:
    echo = Q.faults({"*seed_echo": True})
    r1 = _qgen(tmp_path, "e1", 1, mode, env=echo)
    r4 = _qgen(tmp_path, "e4", 4, mode, env=echo)
    assert r1["manifest"]["content_id"] == r4["manifest"]["content_id"]
    assert (
        r1["manifest"]["derivation_key"] == r4["manifest"]["derivation_key"]
    )  # num_engines = cache_ignore
    assert _bytes(r1["dir"]) == _bytes(r4["dir"])
    solves = [c for c in r1["calls"] if c["kind"] == "solve"]
    assert solves, "재풀이 표집 호출이 있어야 함(self_solve_k ≥ 1)"
    for c in solves:
        j = int(c["id"].rsplit("#", 1)[1])
        assert c["sampling"]["seed"] == QR.solve_seed(0, j) == j  # seed(0) + 시도 번호만
        assert c["think"][-1] == f"seed={c['sampling']['seed']}"  # 엔진이 받은 씨앗 = 장부 씨앗
    plans = {c["unit"] for c in r1["calls"] if c["kind"] == "plan"}
    assert len(plans) >= 4
    m1, m4 = (json.loads((r["dir"] / "measures.json").read_text()) for r in (r1, r4))
    assert m1["respgen.qgen.cost"]["engines"] == 1 and m4["respgen.qgen.cost"]["engines"] == 4
    assert m4["respgen.engine"]["num_engines"] == 4
    assert m4["respgen.qgen.cost"]["own"]["gpu_seconds"] >= 0.0


def test_qgen_seed_echo_changes_bytes_negative_control(tmp_path: Path) -> None:
    """음성 대조 — 씨앗 드러내기 손잡이가 실제로 산출을 바꿈(엔진 1 대 4 비교가 씨앗 차이를 볼 수 있는 자인지)."""
    a = _qgen(tmp_path, "n0", 1, "cpt")
    b = _qgen(tmp_path, "n1", 1, "cpt", env=Q.faults({"*seed_echo": True}))
    assert a["manifest"]["content_id"] != b["manifest"]["content_id"]


def test_qgen_kill_resume_engines_4(tmp_path: Path) -> None:
    ref = _qgen(tmp_path, "ref", 1, "sft")
    out = tmp_path / "k" / "out"
    out.mkdir(parents=True)
    p = Q.world(out, mode="sft", rows=_pieces(), num_engines=4)
    code, _st, _log = Q.run(p, out, tmp_path / "k" / "run1", env=Q.faults({"*kill_after": 6}))
    assert code != 0
    left = list((out / "_partial").rglob("chunk_*.jsonl.zst"))
    assert len(left) >= 2  # 덩이 단위로 디스크에 남음
    code, st, log = Q.run(p, out, tmp_path / "k" / "run2")
    assert code == 0, log[-2000:]
    r = Q.read(out, st)
    assert r["manifest"]["content_id"] == ref["manifest"]["content_id"]
    assert r["manifest"]["resumed_from"] is not None


# ───────────────────────────── ⓓ qanswer 엔진 1 대 4 ─────────────────────────────


@pytest.fixture
def _fake_ndb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LK.FAKE_NDB_ENV, "1")
    monkeypatch.setenv("PMODEL_RESPGEN_FAKE_STUDENT", "1")


@pytest.mark.usefixtures("_fake_ndb")
def test_qanswer_engines_1_vs_4_same_bytes(tmp_path: Path) -> None:
    base = W.verified(tmp_path, "base")
    chunks = {W.chunk_of(r) for r in W.items_of(base)}
    got = []
    for nm, n in (("a1", 1), ("a4", 4)):
        w = dict(base)
        w["out"] = W.copy_out(base["out"], tmp_path / nm / "out")
        with W.FakeClaims() as srv:  # 끝점 응답 고정(가짜 gpt-oss — 같은 요청 → 같은 응답)
            p = W.world(w, num_engines=n)
            code, st, log = W.run(p, w["out"], tmp_path / nm / "run", env=W.env(srv.port))
        assert code == 0, log[-3000:]
        got.append(W.read(w["out"], st))
    a, b = got
    assert a["manifest"]["content_id"] == b["manifest"]["content_id"]
    assert a["rep_manifest"]["content_id"] == b["rep_manifest"]["content_id"]
    calls_a = list(F.iter_shards(a["dir"] / "calls"))
    calls_b = list(F.iter_shards(b["dir"] / "calls"))
    assert calls_a == calls_b
    ma, mb = (json.loads((r["dir"] / "measures.json").read_text()) for r in (a, b))
    assert ma["respgen.engine"]["num_engines"] == 1
    assert mb["respgen.engine"]["num_engines"] == min(4, len(chunks))
