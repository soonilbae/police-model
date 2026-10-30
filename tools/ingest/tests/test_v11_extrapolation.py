# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 11 외삽(ingest.md §12.4 「외삽 식」·§16.3) 독립 시험(test-engineer) — T24 식 · T25 행 길이 보정 · T26 상태 파일.

기대값은 §12.4·§16.3 문안에서 이 파일이 따로 계산한다. 실측 메모리·시간에는 기대지 않는다: measure 가 스스로 낸 입력값(표본의 byte_ratio·wall_seconds)으로 식을 다시 셈하거나(블랙박스), 함수에 **손으로 준 상수**를 넣고 손으로 푼 값과 대조한다.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import ingest_golden_lib as G
import pytest
import v9_lib as V
import v10_lib as W
import v11_lib as X

EXT_KEYS = {"basis", "multiplier", "fixed_seconds", "wall_seconds"}  # 판 12(§17.2, D2-0256): 메모리 칸이 사라짐 — 시간 외삽만
GONE_KEYS = ("rss_base_mb", "rss_delta_mb", "work_factor", "peak_rss_mb")
BASIS = {"bytes_linear", "bytes_rowbytes_linear", "bytes_records_linear"}
TOL = 0.16  # 측정값 반올림(소수 한 자리) 허용


def _basis_ok(b: str) -> bool:
    return b in BASIS  # 판 12: 「+hw」 꼬리도 사라짐


def sample_cli(kind_or_key: str, shape: str, tag: str = ""):
    return W.run_cli(kind_or_key, extra=("--sample", shape), tag=tag)


SHAPES = [
    ("aya", "files:1,rows:2"),
    ("square", "files:1"),
    ("nemotron", "files:1,rows:1"),
    ("hf_dolly15k", "files:1,rows:2"),
    ("hf_fineweb2_kor", "files:1,rows:2"),
    ("hf_smoltalk2_qwen3", "files:2,rows:1"),
]


@pytest.fixture(scope="module", params=SHAPES, ids=[f"{a}-{s}" for a, s in SHAPES])
def srun(request):
    kind, shape = request.param
    return V.ok(sample_cli(kind, shape), f"{kind} {shape}"), shape


# ═══════════════════ T24 — 식(블랙박스: measure 입력으로 다시 셈) ═══════════════════
def test_t24_extrapolated_full_has_exactly_the_declared_keys(srun):
    r, _ = srun
    for kind, art in r.arts.items():
        ex = V.measures(r, kind)["ingest.extrapolated_full"]
        assert set(ex) == EXT_KEYS, (kind, sorted(set(ex) ^ EXT_KEYS))
        assert _basis_ok(ex["basis"]), ex["basis"]
        assert ex["multiplier"] >= 1
        assert not set(GONE_KEYS) & set(ex), "메모리 외삽 키가 남아 있음"
        assert V.measures(r, kind)["ingest.peak_rss_mb"] > 0, "실측 peak_rss_mb 는 남는다(외삽만 뺌)"


def test_t24_fixed_seconds_is_zero_without_a_language_index_and_never_exceeds_wall(srun):
    r, _ = srun
    for kind in r.arts:
        ex = V.measures(r, kind)["ingest.extrapolated_full"]
        assert 0 <= ex["fixed_seconds"] <= ex["wall_seconds"] + TOL, ex
        assert ex["fixed_seconds"] == 0, f"색인이 없는 원천인데 고정 몫이 있음: {ex}"


def test_t24_wall_seconds_formula_from_stage_time_and_multiplier(srun):
    """wall_seconds = fixed + (그 단계 시간 − fixed) × multiplier (§12.4 시간)."""
    r, _ = srun
    for kind in r.arts:
        m = V.measures(r, kind)
        ex, w = m["ingest.extrapolated_full"], m["ingest.wall_seconds"]
        want = ex["fixed_seconds"] + (w - ex["fixed_seconds"]) * ex["multiplier"]
        assert abs(ex["wall_seconds"] - want) <= TOL + 0.01 * want, (kind, ex, w, want)


def test_t24_multiplier_basis_follows_the_shape_of_the_sample(srun):
    r, shape = srun
    for kind in r.arts:
        m = V.measures(r, kind)
        ex, smp = m["ingest.extrapolated_full"], m["ingest.sample"]
        mult0 = 1 / smp["byte_ratio"]
        if kind == "raw" or "rows" not in shape:
            assert ex["basis"] == "bytes_linear", (kind, ex["basis"])
            assert math.isclose(ex["multiplier"], mult0, rel_tol=1e-6), (kind, ex["multiplier"], mult0)
        else:
            assert ex["basis"] in ("bytes_rowbytes_linear", "bytes_records_linear"), (kind, ex["basis"])
            if ex["basis"].startswith("bytes_records_linear"):
                q = smp["records_in_sampled_files"] / max(smp["records_read"], 1)
                assert math.isclose(ex["multiplier"], mult0 * q, rel_tol=1e-6), (kind, ex["multiplier"], mult0, q)
            else:
                q = smp["row_bytes_in_sampled_files"] / max(smp["row_bytes_read"], 1)
                assert math.isclose(ex["multiplier"], mult0 * q, rel_tol=1e-6), (kind, ex["multiplier"], mult0, q)


def test_t24_full_run_has_null_extrapolation():
    r = V.ok(V.run("hf_dolly15k", tag="t24_full"))
    for kind in r.arts:
        m = V.measures(r, kind)
        assert m["ingest.extrapolated_full"] is None and m["ingest.sample"] is None


# ═══════════════════ T25 — 행 길이 보정 ═══════════════════
def _row_group_bytes(path: Path) -> list[tuple[int, int]]:
    """[(행 수, 비압축 total_byte_size)] — pyarrow 메타데이터(독립 계산)."""
    import pyarrow.parquet as pq

    md = pq.ParquetFile(path).metadata
    return [(md.row_group(i).num_rows, md.row_group(i).total_byte_size) for i in range(md.num_row_groups)]


def _aya_row(q: str, a: str, i: int) -> dict:
    return {"inputs": q, "targets": a, "language": "Korean", "language_code": "kor", "annotation_type": "x", "user_id": f"u{i}"}


def _short_then_long_parquet(base: Path) -> tuple[Path, Path]:
    """앞 행이 짧고 뒤 행이 긴 parquet 하나(행 그룹 2행씩 4개 = 8행). 두 번째 파일은 같은 모양의 작은 파일(표본이 첫 파일만 고르게 경로 이름 정렬은 해시라 고정 못 함 → 파일 하나만 둔다)."""
    c = base / "corpus"
    rows = [_aya_row("짧", "짧", i) for i in range(1, 5)] + [_aya_row("긴 질문 " * 40, "긴 답변 " * 80, i) for i in range(5, 9)]
    p = c / "instruct/aya/data/train-00000-of-00001.parquet"
    V.MK.write_parquet(p, rows, row_group_size=2)
    return c, p


def test_t25_parquet_row_bytes_prorate_partial_row_group_and_q_is_not_the_record_ratio():
    c, p = _short_then_long_parquet(V.fresh_dir("t25p"))
    rg = _row_group_bytes(p)
    assert [n for n, _ in rg] == [2, 2, 2, 2] and rg[0][1] < rg[3][1], rg
    out = X.fresh("t25p")
    X.sample_run("hf_aya", c, out, sample={"files": 1, "rows_per_file": 3})
    arts = V._arts(out, "hf_aya")
    # 앞 3행 = 행 그룹 0 전부 + 행 그룹 1 의 절반(읽은 1행 / 2행)
    want_total = sum(b for _, b in rg)
    want_read = rg[0][1] + rg[1][1] * (1 / 2)
    for kind in ("text", "qa"):
        m = G.measures(arts[kind])
        smp, ex = m["ingest.sample"], m["ingest.extrapolated_full"]
        print(f"[{kind}]", {k: smp.get(k) for k in ("row_bytes_in_sampled_files", "row_bytes_read", "records_read", "records_in_sampled_files")}, ex["basis"], ex["multiplier"])
        assert math.isclose(smp["row_bytes_in_sampled_files"], want_total, rel_tol=1e-6, abs_tol=1)
        assert math.isclose(smp["row_bytes_read"], want_read, rel_tol=1e-6, abs_tol=1)
        assert ex["basis"] == "bytes_rowbytes_linear"
        q = want_total / want_read
        rec_ratio = smp["records_in_sampled_files"] / smp["records_read"]
        assert abs(q - rec_ratio) > 0.3, "시험 자료가 레코드 비와 행 바이트 비를 가르지 못함(자료 오류)"
        assert math.isclose(ex["multiplier"], (1 / smp["byte_ratio"]) * q, rel_tol=1e-4), (ex["multiplier"], q, rec_ratio)
    # raw 는 보정 없음(고른 파일 바이트 전부 해시)
    mr = G.measures(arts["raw"])
    assert mr["ingest.extrapolated_full"]["basis"].split("+")[0] == "bytes_linear"
    assert math.isclose(mr["ingest.extrapolated_full"]["multiplier"], 1 / mr["ingest.sample"]["byte_ratio"], rel_tol=1e-6)


def test_t25_parquet_whole_row_groups_read_gives_exact_sum():
    """읽은 행이 행 그룹 경계에 딱 맞으면 안분 없이 합."""
    c, p = _short_then_long_parquet(V.fresh_dir("t25q"))
    rg = _row_group_bytes(p)
    out = X.fresh("t25q")
    X.sample_run("hf_aya", c, out, sample={"files": 1, "rows_per_file": 4})
    smp = G.measures(V._arts(out, "hf_aya")["qa"])["ingest.sample"]
    assert math.isclose(smp["row_bytes_read"], rg[0][1] + rg[1][1], rel_tol=1e-6, abs_tol=1)


def test_t25_jsonl_row_bytes_are_line_bytes():
    c = V.fresh_dir("t25j") / "corpus"
    rows = [{"instruction": "짧", "context": "", "response": "짧", "category": "open_qa"}] * 3 + [
        {"instruction": "긴 질문 " * 50, "context": "", "response": "긴 답 " * 90, "category": "open_qa"}
    ] * 3
    V.MK.write_jsonl(c / "instruct/dolly/databricks-dolly-15k.jsonl", rows)
    lines = (c / "instruct/dolly/databricks-dolly-15k.jsonl").read_bytes().splitlines()
    out = X.fresh("t25j")
    X.sample_run("hf_dolly15k", c, out, sample={"files": 1, "rows_per_file": 2})
    arts = V._arts(out, "hf_dolly15k")
    m = G.measures(arts["qa"])
    smp, ex = m["ingest.sample"], m["ingest.extrapolated_full"]
    tot_nl = sum(len(x) + 1 for x in lines)
    read_nl = sum(len(x) + 1 for x in lines[:2])
    tot, read = sum(len(x) for x in lines), sum(len(x) for x in lines[:2])
    print("jsonl:", smp["row_bytes_in_sampled_files"], smp["row_bytes_read"], "기대(줄바꿈 포함)", tot_nl, read_nl, "(제외)", tot, read)
    assert (smp["row_bytes_in_sampled_files"], smp["row_bytes_read"]) in {(tot_nl, read_nl), (tot, read)}, "줄 바이트가 아님"
    assert ex["basis"] == "bytes_rowbytes_linear"
    q = smp["row_bytes_in_sampled_files"] / smp["row_bytes_read"]
    assert q > 2.5 and abs(q - 3.0) > 0.4, "자료 오류: 레코드 비(3)와 행 바이트 비가 같음"
    assert math.isclose(ex["multiplier"], (1 / smp["byte_ratio"]) * q, rel_tol=1e-4)


def test_t25_json_array_has_null_row_bytes_and_uses_the_record_ratio():
    r = V.ok(W.run_cli("square", extra=("--sample", "files:1,rows:1")), "square 행 표본")
    for kind in ("text", "qa"):
        if kind not in r.arts:
            continue
        m = V.measures(r, kind)
        smp, ex = m["ingest.sample"], m["ingest.extrapolated_full"]
        assert smp["row_bytes_in_sampled_files"] is None and smp["row_bytes_read"] is None, smp
        assert ex["basis"] == "bytes_records_linear"
        q = smp["records_in_sampled_files"] / max(smp["records_read"], 1)
        assert math.isclose(ex["multiplier"], (1 / smp["byte_ratio"]) * q, rel_tol=1e-6)


def test_t25_file_only_sample_has_null_row_bytes_and_bytes_linear():
    r = V.ok(W.run_cli("aya", extra=("--sample", "files:1")), "aya 파일 표본")
    for kind in r.arts:
        m = V.measures(r, kind)
        assert m["ingest.sample"]["row_bytes_in_sampled_files"] is None
        assert m["ingest.extrapolated_full"]["basis"].split("+")[0] == "bytes_linear"


# ═══════════════════ T26 — 상태 파일 ═══════════════════
def _stages(r) -> list[str]:
    return [k for k in ("raw", "text", "qa") if k in r.arts]


def test_t26_sample_status_has_timings_and_run_estimate():
    r = V.ok(sample_cli("aya", "files:1,rows:2", tag="t26"))
    st = V.status(r, "status.sample.json")
    t, ex = st["timings"], st["run_estimate"]
    stages = _stages(r)
    assert set(t) == set(stages) | {"outside_stage_seconds"}, sorted(t)
    for k in stages:
        assert set(t[k]) == {"stage_seconds", "postcheck_seconds"}, t[k]
        assert t[k]["postcheck_seconds"] >= 0
        assert abs(t[k]["stage_seconds"] - V.measures(r, k)["ingest.wall_seconds"]) <= TOL, "stage_seconds = 그 산출물의 ingest.wall_seconds"
    inside = sum(t[k]["stage_seconds"] + t[k]["postcheck_seconds"] for k in stages)
    assert abs(t["outside_stage_seconds"] - (st["seconds"] - inside)) <= 0.5, (t, st["seconds"])
    assert set(ex) == {"wall_seconds"}, "판 12: 상태 파일 run_estimate 에서 peak_rss_mb 가 사라짐(시간만)"
    # fixed + Σ(외삽 단계 시간 + 후검사 × 배율) = extrapolated_full.wall_seconds
    want = t["outside_stage_seconds"] + sum(
        V.measures(r, k)["ingest.extrapolated_full"]["wall_seconds"] + t[k]["postcheck_seconds"] * V.measures(r, k)["ingest.extrapolated_full"]["multiplier"]
        for k in stages
    )
    print("실행 전체 예상 =", ex["wall_seconds"], "다시 셈 =", round(want, 2))
    assert abs(ex["wall_seconds"] - want) <= 0.5 + 0.01 * want, (ex, want)


def test_t26_full_status_has_timings_only():
    r = V.ok(V.run("hf_aya", tag="t26_full"))
    st = V.status(r)
    assert "timings" in st and st["timings"]["outside_stage_seconds"] is not None
    assert not st.get("run_estimate"), st.get("run_estimate")


def test_t26_timings_do_not_enter_identity():
    """같은 입력의 두 번 실행(걸린 시간이 다름) → 산출물 id 가 같다. 상태 파일의 값은 산출물 밖."""
    a = V.ok(sample_cli("aya", "files:1,rows:2", tag="t26a"))
    b = V.ok(sample_cli("aya", "files:1,rows:2", tag="t26b"))
    assert {k: d.name for k, d in a.arts.items()} == {k: d.name for k, d in b.arts.items()}
    for k, d in a.arts.items():
        assert not re.search(r"timings", (d / "manifest.json").read_text(encoding="utf-8")), f"{k}: manifest 에 timings 가 들어감"


# ═══════════════════ T24 — 식을 손으로 준 상수로 대조(실측에 기대지 않음) ═══════════════════
# 합성 실행은 시간이 0 초 안팎이라 배율·고정 몫의 식이 구분되지 않는다 → 함수에 상수를 직접 넣고 손으로 푼 값과 맞춘다.
def _ex(sample, wall, **kw):
    from pmodel_ingest import ledger

    return ledger.extrapolate(sample, wall, **kw)


S4 = {"byte_ratio": 0.25}  # 배율 4


def test_t24_const_raw_and_qa_time_by_hand():
    # 배율 = 1 / 0.25 = 4. raw: 2.0 × 4 = 8.0. qa(고정 1.0): 1 + (3 − 1) × 4 = 9.0
    e = _ex(S4, 2.0, stage="raw")
    assert set(e) == EXT_KEYS, e
    assert (e["multiplier"], e["basis"], e["wall_seconds"], e["fixed_seconds"]) == (4.0, "bytes_linear", 8.0, 0.0), e
    q = _ex(S4, 3.0, stage="qa", fixed_seconds=1.0)
    assert q["wall_seconds"] == 9.0 and q["fixed_seconds"] == 1.0, q


def test_t24_const_none_for_a_full_run_and_unknown_stage_is_an_error():
    assert _ex(None, 1.0, stage="raw") is None
    assert _ex({}, 1.0, stage="raw") is None
    with pytest.raises(ValueError):
        _ex(S4, 1.0, stage="nope")


def test_t24_const_row_length_correction_and_basis_names():
    base = {"byte_ratio": 0.5, "rows_per_file": 2}
    # 행 바이트 비: q = 1000 / 100 = 10 → 배율 2 × 10 = 20
    s1 = {**base, "row_bytes_in_sampled_files": 1000, "row_bytes_read": 100, "records_in_sampled_files": 10, "records_read": 2}
    e1 = _ex(s1, 1.0, stage="qa")
    assert e1["basis"] == "bytes_rowbytes_linear" and e1["multiplier"] == 20.0 and e1["wall_seconds"] == 20.0, e1
    # 못 재는 형식(null) → 레코드 비 q = 10 / 2 = 5 → 배율 10
    s2 = {**base, "row_bytes_in_sampled_files": None, "row_bytes_read": None, "records_in_sampled_files": 10, "records_read": 2}
    e2 = _ex(s2, 1.0, stage="text")
    assert e2["basis"] == "bytes_records_linear" and e2["multiplier"] == 10.0, e2
    # rows_per_file 이 없으면 q = 1 (파일 단위 표본)
    e3 = _ex({"byte_ratio": 0.5}, 1.0, stage="qa")
    assert e3["basis"] == "bytes_linear" and e3["multiplier"] == 2.0
    # raw 는 행 길이를 곱하지 않는다(고른 파일 바이트 전부를 해시)
    e4 = _ex(s1, 1.0, stage="raw")
    assert e4["basis"] == "bytes_linear" and e4["multiplier"] == 2.0, e4
    # 읽은 행 바이트 0 이면 0 으로 나누지 않는다(max(·, 1))
    s3 = {**base, "row_bytes_in_sampled_files": 50, "row_bytes_read": 0}
    assert _ex(s3, 1.0, stage="qa")["multiplier"] == 2.0 * 50


def test_t24_const_fixed_seconds_is_not_multiplied():
    # 고정 몫 4 초는 배율을 안 탄다: 4 + (6 − 4) × 5 = 14 (고정 몫까지 곱하면 30)
    e = _ex({"byte_ratio": 0.2}, 6.0, stage="qa", fixed_seconds=4.0)
    assert e["wall_seconds"] == 14.0 and e["fixed_seconds"] == 4.0, e


# ── T26 상수 대조: 상태 파일 서식(run_timings)을 손으로 준 값으로 — 합성 실행은 시간이 0 초 안팎이라 후검사 × 배율 같은 항이 구분되지 않는다 ──
def _fake_run(tmp_path: Path, stages: dict[str, dict]) -> Any:
    from types import SimpleNamespace

    dirs = {}
    for k, m in stages.items():
        d = tmp_path / k
        d.mkdir()
        (d / "measures.json").write_text(json.dumps(m), encoding="utf-8")
        dirs[k] = d
    return SimpleNamespace(
        raw_dir=dirs.get("raw"), text_dir=dirs.get("text"), qa_dir=dirs.get("qa"), cached={}
    )


def test_t26_const_run_timings_by_hand(tmp_path):
    from pmodel_ingest import cli

    def m(wall, ex_wall, mult):
        return {"ingest.wall_seconds": wall, "ingest.extrapolated_full": {"wall_seconds": ex_wall, "multiplier": mult}}

    res = _fake_run(tmp_path, {"raw": m(2.0, 10.0, 5.0), "text": m(1.0, 6.0, 6.0), "qa": m(3.0, 18.0, 6.0)})
    post = {"raw_postcheck_seconds": 0.2, "text_postcheck_seconds": 0.1, "qa_postcheck_seconds": 0.4}
    # 안 = Σ(단계 + 후검사) = 2.2 + 1.1 + 3.4 = 6.7 → 고정 = 9.0 − 6.7 = 2.3
    # 전체 예상 = 2.3 + (10 + 0.2×5) + (6 + 0.1×6) + (18 + 0.4×6) = 2.3 + 11 + 6.6 + 20.4 = 40.3
    out, ex = cli.run_timings(res, post, 9.0, True)
    assert out["outside_stage_seconds"] == pytest.approx(2.3, abs=0.051), out
    assert out["raw"] == {"stage_seconds": 2.0, "postcheck_seconds": 0.2}, out
    assert out["qa"] == {"stage_seconds": 3.0, "postcheck_seconds": 0.4}, out
    assert ex == {"wall_seconds": pytest.approx(40.3, abs=0.11)}, ex  # 판 12: 메모리 칸 없음
    # 전체 실행: timings 만, 예상은 없음
    out2, ex2 = cli.run_timings(res, post, 9.0, False)
    assert ex2 is None and out2["outside_stage_seconds"] == pytest.approx(2.3, abs=0.051)


def test_t25_tampered_row_bytes_measure_is_caught_by_postcheck(tmp_path):
    """행 길이 보정의 자(row_bytes_*)를 거짓으로 고치면 postcheck 가 원천에서 다시 재서 잡는다(외삽 배율이 이 값에서 나오므로)."""
    r = V.ok(W.run_cli("aya", extra=("--sample", "files:1,rows:2"), tag="t25_tamper"))
    for key, delta in (("row_bytes_read", 1000), ("row_bytes_in_sampled_files", -5)):
        sc = V.scratch(r, tmp_path / key)
        V.set_measure(sc["qa"], "ingest.sample", lambda d, key=key, delta=delta: {**d, key: d[key] + delta})
        probs = V.postcheck("qa", sc["qa"], r, sc)
        print(f"{key} 변조 →", [p[:110] for p in probs][:2])
        assert any("row_bytes" in p for p in probs), (key, probs)
    clean = V.scratch(r, tmp_path / "clean")
    assert not [p for p in V.postcheck("qa", clean["qa"], r, clean) if "row_bytes" in p], "짝 대조: 변조 없는 산출물이 걸림"


# ═══════════════════ 외삽 구현 결함 고정 (RP21 후속) ═══════════════════
def test_t24_wall_extrapolation_uses_unrounded_stage_time():
    """(a) 단계 시간은 반올림(0.1 초) 전 값으로 외삽한다 — 반올림한 measure 값에 배율을 곱하면 외삽 시간이 정확히 격자(0.1 × 배율의 배수) 위에 놓인다.
    파일 200개 중 1개 표본(배율 ≈ 200, 격자 간격 ≈ 20 초)에서 단계마다 우연히 격자 위에 놓일 확률은 0.5% 라, 세 단계 중 하나라도 격자 위면 반올림 후 곱한 것."""
    c = V.fresh_dir("t24_unrounded") / "corpus"
    for i in range(200):
        rows = [_aya_row(f"질문 {i}-{j}", f"답 {i}-{j}", j) for j in range(6)]
        V.MK.write_parquet(c / f"instruct/aya/data/train-{i:05d}-of-00200.parquet", rows, row_group_size=3)
    out = X.fresh("t24_unrounded")
    X.sample_run("hf_aya", c, out, sample={"files": 1})
    arts = V._arts(out, "hf_aya")
    on_grid = {}
    for kind in ("raw", "text", "qa"):
        m = G.measures(arts[kind])
        ex, w = m["ingest.extrapolated_full"], m["ingest.wall_seconds"]
        assert ex["multiplier"] > 150, ex["multiplier"]
        grid = round(ex["fixed_seconds"] + (w - ex["fixed_seconds"]) * ex["multiplier"], 1)
        on_grid[kind] = abs(ex["wall_seconds"] - grid) <= 0.051
    print("외삽 시간이 반올림 후 격자 위:", on_grid)
    assert len(on_grid) == 3 and not any(on_grid.values()), f"반올림된 단계 시간 × 배율로 외삽한 단계가 있음: {on_grid}"
