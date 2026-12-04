# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: S101, E501, SLF001 — assert, 긴 기대 글, 같은 도구의 내부 함수
"""§35.21 덩이 균등 묶음(〔D2-1136〕) — 구현자 최소 시험(계약 오라클·음성 대조 확장은 test-engineer 몫).

ⓐ 덩이 나눔: 입력 청크를 청크 id 순으로 num_engines 묶음에 연속 균등 분할(크기 차 ≤ 1 · 덩이 수 = min(엔진 수, 청크 수)) · 묶음 안 = 청크 id 순 ·
   한 묶음이 256 요청을 넘으면 그 안에서 더 자름
ⓑ qgen 엔진 1 대 4(**가짜 엔진 한정** — 배치 모양에 따라 글이 바뀌지 않음) 내용 파일 바이트 같음 — 재풀이 표집(self_solve, 온도 1.0) 포함 ·
   엔진이 받은 씨앗을 산출에 드러내는 손잡이 `*seed_echo` 로 씨앗 = seed + 시도 번호(엔진·덩이 번호 없음) 단언 · num_engines 는 실행 열쇠·본문 안
   (§35.20 — content_id·derivation_key 는 다르고 resolved_config 차이는 params.num_engines 한 칸뿐) · measure respgen.qgen.cost.engines = 실제 띄운 엔진 수
ⓒ 엔진 4 로 일부러 죽였다 재개 → 엔진 4 한 번에 돈 것과 같은 content_id(부분 산출은 덩이 단위 · 열쇠에 엔진 수가 들어 다른 엔진 수의 부분 산출은 안 씀)
ⓓ qanswer 엔진 1 대 4 — 끝점(주장 대조) 응답은 가짜 끝점으로 고정한 뒤 내용 파일 바이트 같음 · content_id 는 엔진 수만큼 다름
"""

from __future__ import annotations

import json
from collections import Counter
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
    """내용 파일(§35.21 「같아야 하는 것」 — 머리·facts·candidates·calls · qanswer 는 records·calls) — resolved_config(엔진 수가 든 본문)·
    manifest·measures·logs 는 뺌."""
    return {
        x.relative_to(d).as_posix(): x.read_bytes()
        for x in sorted(d.rglob("*"))
        if x.is_file()
        and x.name not in ("manifest.json", "measures.json", "resolved_config.yaml")
        and "logs" not in x.relative_to(d).parts
    }


def _body_diff(a: Path, b: Path) -> dict[str, tuple[Any, Any]]:
    """두 산출 resolved_config 본문 params 의 다른 칸."""
    import yaml  # noqa: PLC0415

    pa, pb = (
        yaml.safe_load((x / "resolved_config.yaml").read_text(encoding="utf-8"))["params"]
        for x in (a, b)
    )
    return {k: (pa.get(k), pb.get(k)) for k in sorted(set(pa) | set(pb)) if pa.get(k) != pb.get(k)}


# ───────────────────────────── ⓐ 덩이 나눔 ─────────────────────────────


def test_partition_balanced_contiguous() -> None:
    ks = [f"c{i}" for i in (3, 1, 5, 2, 4, 1)]  # 중복·순서 섞임
    assert SRUN.partition_keys(ks, 2) == {"c1": 0, "c2": 0, "c3": 0, "c4": 1, "c5": 1}
    assert SRUN.partition_keys(ks, 3) == {"c1": 0, "c2": 0, "c3": 1, "c4": 1, "c5": 2}
    assert SRUN.partition_keys(ks, 1) == dict.fromkeys(["c1", "c2", "c3", "c4", "c5"], 0)
    assert SRUN.partition_keys(ks, 8) == {
        f"c{i}": i - 1 for i in range(1, 6)
    }  # 청크 < 엔진 → 청크마다 한 묶음
    sizes = Counter(SRUN.partition_keys([f"k{i:03d}" for i in range(48)], 8).values())
    assert sorted(sizes.values()) == [6] * 8
    sizes = Counter(SRUN.partition_keys([f"k{i:03d}" for i in range(50)], 8).values())
    assert [sizes[g] for g in range(8)] == [7, 7, 6, 6, 6, 6, 6, 6]


def test_group_by_chunk_balanced() -> None:
    def req(cid: str, ch: str) -> QR.Req:
        return QR.Req(cid, "gen", cid, 1, "p", 0.0, 0, ch)

    reqs = [req("a1", "c2"), req("b1", "c1"), req("a2", "c2"), req("b2", "c1"), req("c1", "c3")]
    part1 = SRUN.partition_keys(["c1", "c2", "c3"], 1)
    assert [[r.id for r in x] for x in QR.group_by_chunk(reqs, part1)] == [
        ["b1", "b2", "a1", "a2", "c1"]
    ]
    part2 = SRUN.partition_keys(["c1", "c2", "c3"], 2)
    assert [[r.id for r in x] for x in QR.group_by_chunk(reqs, part2)] == [
        ["b1", "b2", "a1", "a2"],
        ["c1"],
    ]
    part4 = SRUN.partition_keys(["c1", "c2", "c3", "c4"], 4)
    assert [[r.id for r in x] for x in QR.group_by_chunk(reqs, part4)] == [
        ["b1", "b2"],
        ["a1", "a2"],
        ["c1"],
    ]  # 요청 없는 묶음(c4)은 덩이 없음
    big = [req(f"x{i:04d}", "c9") for i in range(QR.CHUNK_PER_GROUP + 3)] + [req("y", "c8")]
    assert [len(x) for x in QR.group_by_chunk(big, SRUN.partition_keys(["c8", "c9"], 1))] == [
        QR.CHUNK_PER_GROUP,
        4,
    ]
    with pytest.raises(KeyError):
        QR.group_by_chunk(reqs, SRUN.partition_keys(["c1"], 1))
    rows = [{"id": i, "k": k} for i, k in (("1", "b"), ("2", "a"), ("3", "b"))]
    assert SRUN.grouped(rows, lambda r: r["k"], SRUN.partition_keys("ab", 2)) == [
        [rows[1]],
        [rows[0], rows[2]],
    ]


# ───────────────────────────── ⓑ 엔진 1 대 4 · ⓒ 죽였다 재개 ─────────────────────────────


@pytest.mark.parametrize("mode", ["cpt", "sft"])
def test_qgen_engines_1_vs_4_same_bytes(tmp_path: Path, mode: str) -> None:
    echo = Q.faults({"*seed_echo": True})
    r1 = _qgen(tmp_path, "e1", 1, mode, env=echo)
    r4 = _qgen(tmp_path, "e4", 4, mode, env=echo)
    assert _bytes(r1["dir"]) == _bytes(r4["dir"])  # 가짜 엔진 한정(§35.21 골든)
    assert (
        r1["manifest"]["content_id"] != r4["manifest"]["content_id"]
    )  # num_engines = 실행 열쇠·본문 안(§35.20)
    assert r1["manifest"]["derivation_key"] != r4["manifest"]["derivation_key"]
    assert _body_diff(r1["dir"], r4["dir"]) == {"num_engines": (1, 4)}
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
    ref = _qgen(tmp_path, "ref", 4, "sft")
    one = _qgen(tmp_path, "one", 1, "sft")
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
    assert _bytes(r["dir"]) == _bytes(one["dir"])  # 가짜 엔진 — 엔진 1 과 내용 파일 같음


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
    assert _bytes(a["dir"]) == _bytes(b["dir"])  # 가짜 엔진·끝점 응답 고정 — 내용 파일 같음
    assert (
        a["manifest"]["content_id"] != b["manifest"]["content_id"]
    )  # num_engines = 실행 열쇠·본문 안(§35.20)
    assert _body_diff(a["dir"], b["dir"]) == {"num_engines": (1, 4)}
    calls_a = list(F.iter_shards(a["dir"] / "calls"))
    calls_b = list(F.iter_shards(b["dir"] / "calls"))
    assert calls_a == calls_b
    ma, mb = (json.loads((r["dir"] / "measures.json").read_text()) for r in (a, b))
    assert ma["respgen.engine"]["num_engines"] == 1
    assert mb["respgen.engine"]["num_engines"] == min(4, len(chunks))


# ───────────────────────────── 실엔진 비교 보조 qg-cmp-1(§35.21 「골든」 — 처분·좌표·후보 id) ─────────────────────────────


def test_qg_compare_same_and_negative_controls(tmp_path: Path) -> None:
    import shutil  # noqa: PLC0415

    from pmodel_respgen import qgcompare as QGC  # noqa: PLC0415

    r1 = _qgen(tmp_path, "c1", 1, "cpt")
    r2 = _qgen(tmp_path, "c2", 2, "cpt")
    got = QGC.compare(r1["dir"], r2["dir"])
    assert got["same"] is True and got["content_id"]["a"] != got["content_id"]["b"]
    assert got["ids"]["only_a"] == got["ids"]["only_b"] == [] and got["ids"]["both"] == len(
        r1["cands"]
    )
    assert QGC.main([str(r1["dir"]), str(r2["dir"])]) == 0
    # 음성 대조 ① 처분 하나 바꿈 ② 좌표 하나 바꿈 ③ 후보 하나 뺌 — 각각 다름으로 잡힘
    rows = list(F.iter_shards(r2["dir"] / "candidates"))
    for k, edit in enumerate(("status", "coord", "drop")):
        d = tmp_path / f"neg{k}"
        shutil.copytree(r2["dir"], d)
        xs = json.loads(json.dumps(rows))
        if edit == "status":
            xs[0]["status"] = "dropped" if xs[0]["status"] == "candidate" else "candidate"
        elif edit == "coord":
            xs[0]["answer"]["start"] = int(xs[0]["answer"]["start"]) + 1
        else:
            xs = xs[1:]
        for f in (d / "candidates").glob("*.jsonl.zst"):
            f.unlink()
        F.write_jsonl_zst(d / "candidates" / "shard_000000.jsonl.zst", xs)
        bad = QGC.compare(r1["dir"], d)
        assert bad["same"] is False, edit
        if edit == "status":
            assert bad["disposition"]["differ"] == [rows[0]["id"]] and not bad["coords"]["differ"]
        elif edit == "coord":
            assert bad["coords"]["differ"] == [rows[0]["id"]] and not bad["disposition"]["differ"]
        else:
            assert bad["ids"]["only_a"] == [rows[0]["id"]]
        assert QGC.main([str(r1["dir"]), str(d)]) == 1
