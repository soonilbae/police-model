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

BASE_KEYS = {
    "basis",
    "multiplier",
    "fixed_seconds",
    "wall_seconds",
}  # 판 12(§17.2, D2-0256): 메모리 칸이 사라짐 — 시간 외삽만
ROWS_KEYS = BASE_KEYS | {
    "parse_seconds",
    "build_seconds",
}  # 판 15(§21.4, D2-0276): 행 단위 표본의 text·qa 는 읽기·짓기 두 몫
GONE_KEYS = ("rss_base_mb", "rss_delta_mb", "work_factor", "peak_rss_mb")
BASIS = {
    "bytes_linear",
    "bytes_parse_rows_build",
}  # 판 11 의 bytes_rowbytes_linear·bytes_records_linear 는 두 몫 식으로 대체됨
TOL = 0.16  # 측정값 반올림(소수 한 자리) 허용


def keys_ok(ex: dict) -> bool:
    return set(ex) == (ROWS_KEYS if ex["basis"] == "bytes_parse_rows_build" else BASE_KEYS)


def _basis_ok(b: str) -> bool:
    return b in BASIS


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
    r, shape = srun
    for kind in r.arts:
        ex = V.measures(r, kind)["ingest.extrapolated_full"]
        assert keys_ok(ex), (kind, ex["basis"], sorted(ex))
        assert _basis_ok(ex["basis"]), ex["basis"]
        assert ex["multiplier"] >= 1
        assert not set(GONE_KEYS) & set(ex), "메모리 외삽 키가 남아 있음"
        assert V.measures(r, kind)["ingest.peak_rss_mb"] > 0, (
            "실측 peak_rss_mb 는 남는다(외삽만 뺌)"
        )
        # raw 와 행 단위가 아닌 표본은 한 몫 식(bytes_linear), 행 단위 표본의 text·qa 는 두 몫 식
        two = kind != "raw" and "rows" in shape
        assert (ex["basis"] == "bytes_parse_rows_build") == two, (kind, shape, ex["basis"])


def test_t24_fixed_seconds_is_within_the_stage_time(srun):
    """판 15: 고정 몫 = 단계 시작~첫 청크 처리 시작(청크 시작 시각의 최솟값) — 단계 시간을 넘지 않고 0 이상."""
    r, _ = srun
    for kind in r.arts:
        m = V.measures(r, kind)
        ex = m["ingest.extrapolated_full"]
        assert 0 <= ex["fixed_seconds"] <= m["ingest.wall_seconds"] + TOL, (
            kind,
            ex,
            m["ingest.wall_seconds"],
        )


def test_t24_wall_seconds_formula_from_stage_time_and_multipliers(srun):
    """한 몫 식: wall = fixed + (단계 시간 − fixed) × (1/byte_ratio). 두 몫 식: wall = fixed + parse × (1/byte_ratio) × (읽은 바이트 비) + build × (1/byte_ratio) × (레코드 비),
    parse + build = 단계 시간 − fixed(§21.4)."""
    r, _ = srun
    for kind in r.arts:
        m = V.measures(r, kind)
        ex, w, smp = m["ingest.extrapolated_full"], m["ingest.wall_seconds"], m["ingest.sample"]
        mult0 = 1 / smp["byte_ratio"]
        if ex["basis"] == "bytes_linear":
            want = ex["fixed_seconds"] + (w - ex["fixed_seconds"]) * mult0
            assert abs(ex["wall_seconds"] - want) <= TOL + 0.01 * want + 0.06 * mult0, (
                kind,
                ex,
                w,
                want,
            )
        else:
            rb, rr = smp["row_bytes_in_sampled_files"], smp["row_bytes_read"]
            read_mult = mult0 * (rb / max(rr, 1) if (rb is not None and rr is not None) else 1.0)
            build_mult = mult0 * smp["records_in_sampled_files"] / max(smp["records_read"], 1)
            assert math.isclose(ex["multiplier"], build_mult, rel_tol=1e-6), (
                kind,
                ex["multiplier"],
                build_mult,
            )
            assert (
                abs(ex["parse_seconds"] + ex["build_seconds"] - (w - ex["fixed_seconds"])) <= 0.11
            ), (kind, ex, w)
            want = (
                ex["fixed_seconds"]
                + ex["parse_seconds"] * read_mult
                + ex["build_seconds"] * build_mult
            )
            assert (
                abs(ex["wall_seconds"] - want)
                <= TOL + 0.06 * (read_mult + build_mult) + 0.01 * want
            ), (kind, ex, want)


def test_t24_multiplier_follows_the_shape_of_the_sample(srun):
    r, shape = srun
    for kind in r.arts:
        m = V.measures(r, kind)
        ex, smp = m["ingest.extrapolated_full"], m["ingest.sample"]
        mult0 = 1 / smp["byte_ratio"]
        if ex["basis"] == "bytes_linear":
            assert math.isclose(ex["multiplier"], mult0, rel_tol=1e-6), (
                kind,
                ex["multiplier"],
                mult0,
            )
        else:  # multiplier 칸 = 짓기 몫 배율 = (1/byte_ratio) × (고른 파일의 레코드 수 / 읽은 행 수)
            q = smp["records_in_sampled_files"] / max(smp["records_read"], 1)
            assert math.isclose(ex["multiplier"], mult0 * q, rel_tol=1e-6), (
                kind,
                ex["multiplier"],
                mult0,
                q,
            )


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
    return [
        (md.row_group(i).num_rows, md.row_group(i).total_byte_size)
        for i in range(md.num_row_groups)
    ]


def _aya_row(q: str, a: str, i: int) -> dict:
    return {
        "inputs": q,
        "targets": a,
        "language": "Korean",
        "language_code": "kor",
        "annotation_type": "x",
        "user_id": f"u{i}",
    }


def _short_then_long_parquet(base: Path) -> tuple[Path, Path]:
    """앞 행이 짧고 뒤 행이 긴 parquet 하나(행 그룹 2행씩 4개 = 8행). 두 번째 파일은 같은 모양의 작은 파일(표본이 첫 파일만 고르게 경로 이름 정렬은 해시라 고정 못 함 → 파일 하나만 둔다)."""
    c = base / "corpus"
    rows = [_aya_row("짧", "짧", i) for i in range(1, 5)] + [
        _aya_row("긴 질문 " * 40, "긴 답변 " * 80, i) for i in range(5, 9)
    ]
    p = c / "instruct/aya/data/train-00000-of-00001.parquet"
    V.MK.write_parquet(p, rows, row_group_size=2)
    return c, p


def test_t25_parquet_read_bytes_are_the_whole_row_groups_touched_not_prorated():
    """판 15(§21.4, D2-0276): 읽기 몫의 자 = 읽은 행 그룹 전체의 바이트(행 그룹 하나를 통째로 읽으므로 일부 행만 써도 그 그룹은 전부 읽음) — 판 11 의 안분 없음.
    짓기 몫은 레코드 비. 두 몫 식(bytes_parse_rows_build)."""
    c, p = _short_then_long_parquet(V.fresh_dir("t25p"))
    rg = _row_group_bytes(p)
    assert [n for n, _ in rg] == [2, 2, 2, 2] and rg[0][1] < rg[3][1], rg
    out = X.fresh("t25p")
    X.sample_run("hf_aya", c, out, sample={"files": 1, "rows_per_file": 3})
    arts = V._arts(out, "hf_aya")
    want_total = sum(b for _, b in rg)
    want_read = (
        rg[0][1] + rg[1][1]
    )  # 앞 3행 = 행 그룹 0 전부 + 행 그룹 1(둘째 행은 안 썼어도 그룹은 통째로 읽음)
    for kind in ("text", "qa"):
        m = G.measures(arts[kind])
        smp, ex = m["ingest.sample"], m["ingest.extrapolated_full"]
        print(
            f"[{kind}]",
            {
                k: smp.get(k)
                for k in (
                    "row_bytes_in_sampled_files",
                    "row_bytes_read",
                    "records_read",
                    "records_in_sampled_files",
                )
            },
            ex["basis"],
            ex["multiplier"],
        )
        assert math.isclose(smp["row_bytes_in_sampled_files"], want_total, rel_tol=1e-6, abs_tol=1)
        assert math.isclose(smp["row_bytes_read"], want_read, rel_tol=1e-6, abs_tol=1), (
            "읽은 행 그룹 바이트(안분 아님)"
        )
        assert ex["basis"] == "bytes_parse_rows_build"
        assert math.isclose(
            ex["multiplier"],
            (1 / smp["byte_ratio"]) * smp["records_in_sampled_files"] / smp["records_read"],
            rel_tol=1e-6,
        )
    # raw 는 보정 없음(고른 파일 바이트 전부 해시) — 한 몫 식
    mr = G.measures(arts["raw"])
    assert mr["ingest.extrapolated_full"]["basis"] == "bytes_linear"
    assert math.isclose(
        mr["ingest.extrapolated_full"]["multiplier"],
        1 / mr["ingest.sample"]["byte_ratio"],
        rel_tol=1e-6,
    )


def test_t25_parquet_single_row_group_is_read_whole_so_read_bytes_equal_total_bytes():
    """KoBBQ 꼴(행 그룹 하나에 전체 행): rows:100 이어도 행 그룹 전체를 읽는다 → 읽은 바이트 = 고른 파일 바이트. 읽기 몫에 행 배율을 곱하면 안 되는 까닭의 구조적 증거."""
    c = V.fresh_dir("t25s") / "corpus"
    rows = [_aya_row(f"질문 {i}", f"답 {i}", i) for i in range(2000)]
    big = c / "instruct/aya/data/train-00000-of-00001.parquet"
    V.MK.write_parquet(big, rows, row_group_size=2000)
    V.MK.write_parquet(
        c / "instruct/aya/data/test-00000-of-00001.parquet", rows[:5], row_group_size=5
    )
    assert len(_row_group_bytes(big)) == 1
    out = X.fresh("t25s")
    X.sample_run("hf_aya", c, out, sample={"files": 1, "rows_per_file": 100})
    arts = V._arts(out, "hf_aya", {"files": 1, "rows_per_file": 100})
    for kind in ("text", "qa"):
        smp = G.measures(arts[kind])["ingest.sample"]
        assert smp["records_read"] == 100 and smp["records_in_sampled_files"] == 2000
        assert smp["row_bytes_read"] == smp["row_bytes_in_sampled_files"], (
            "행 그룹 하나를 통째로 읽음 — 읽은 바이트 = 전체 바이트"
        )


def test_t25_jsonl_row_bytes_are_line_bytes():
    c = V.fresh_dir("t25j") / "corpus"
    rows = [{"instruction": "짧", "context": "", "response": "짧", "category": "open_qa"}] * 3 + [
        {
            "instruction": "긴 질문 " * 50,
            "context": "",
            "response": "긴 답 " * 90,
            "category": "open_qa",
        }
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
    print(
        "jsonl:",
        smp["row_bytes_in_sampled_files"],
        smp["row_bytes_read"],
        "기대(줄바꿈 포함)",
        tot_nl,
        read_nl,
        "(제외)",
        tot,
        read,
    )
    assert (smp["row_bytes_in_sampled_files"], smp["row_bytes_read"]) in {
        (tot_nl, read_nl),
        (tot, read),
    }, "줄 바이트가 아님"
    assert ex["basis"] == "bytes_parse_rows_build"
    assert math.isclose(ex["multiplier"], (1 / smp["byte_ratio"]) * 3, rel_tol=1e-6), (
        "짓기 몫 배율 = 레코드 비(6/2)"
    )


def test_t25_json_array_has_null_row_bytes_and_uses_record_ratio_for_building():
    r = V.ok(W.run_cli("square", extra=("--sample", "files:1,rows:1")), "square 행 표본")
    for kind in ("text", "qa"):
        if kind not in r.arts:
            continue
        m = V.measures(r, kind)
        smp, ex = m["ingest.sample"], m["ingest.extrapolated_full"]
        assert smp["row_bytes_in_sampled_files"] is None and smp["row_bytes_read"] is None, smp
        assert ex["basis"] == "bytes_parse_rows_build"
        q = smp["records_in_sampled_files"] / max(smp["records_read"], 1)
        assert math.isclose(ex["multiplier"], (1 / smp["byte_ratio"]) * q, rel_tol=1e-6)


def test_t25_file_only_sample_has_null_row_bytes_and_bytes_linear():
    r = V.ok(W.run_cli("aya", extra=("--sample", "files:1")), "aya 파일 표본")
    for kind in r.arts:
        m = V.measures(r, kind)
        assert m["ingest.sample"]["row_bytes_in_sampled_files"] is None
        assert m["ingest.extrapolated_full"]["basis"] == "bytes_linear"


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
        assert abs(t[k]["stage_seconds"] - V.measures(r, k)["ingest.wall_seconds"]) <= TOL, (
            "stage_seconds = 그 산출물의 ingest.wall_seconds"
        )
    inside = sum(t[k]["stage_seconds"] + t[k]["postcheck_seconds"] for k in stages)
    assert abs(t["outside_stage_seconds"] - (st["seconds"] - inside)) <= 0.5, (t, st["seconds"])
    assert set(ex) == {"wall_seconds", "reliable"}, (
        "판 12: peak_rss_mb 없음(시간만) · 판 15: reliable 칸"
    )
    assert isinstance(ex["reliable"], bool)

    def post_mult(
        k,
    ):  # 후검사는 원천을 다시 통째로 읽는다 — 두 몫 식에서는 짓기 몫 배율이 아니라 바이트 비
        m = V.measures(r, k)
        e = m["ingest.extrapolated_full"]
        return (
            1 / m["ingest.sample"]["byte_ratio"]
            if e["basis"] == "bytes_parse_rows_build"
            else e["multiplier"]
        )

    # outside + Σ(외삽 단계 시간 + 후검사 × 배율) = run_estimate.wall_seconds
    want = t["outside_stage_seconds"] + sum(
        V.measures(r, k)["ingest.extrapolated_full"]["wall_seconds"]
        + t[k]["postcheck_seconds"] * post_mult(k)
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
        assert not re.search(r"timings", (d / "manifest.json").read_text(encoding="utf-8")), (
            f"{k}: manifest 에 timings 가 들어감"
        )


# ═══════════════════ T24 — 식을 손으로 준 상수로 대조(실측에 기대지 않음) ═══════════════════
# 합성 실행은 시간이 0 초 안팎이라 배율·고정 몫의 식이 구분되지 않는다 → 함수에 상수를 직접 넣고 손으로 푼 값과 맞춘다.
def _ex(sample, wall, **kw):
    from pmodel_ingest import ledger

    return ledger.extrapolate(sample, wall, **kw)


S4 = {"byte_ratio": 0.25}  # 배율 4


def test_t24_const_raw_and_qa_time_by_hand():
    # 배율 = 1 / 0.25 = 4. raw: 한 몫 식 — 고정 몫 0: 2.0 × 4 = 8.0. qa(행 표본 아님·고정 1.0): 1 + (3 − 1) × 4 = 9.0
    e = _ex(S4, 2.0, stage="raw")
    assert set(e) == BASE_KEYS, e
    assert (e["multiplier"], e["basis"], e["wall_seconds"], e["fixed_seconds"]) == (
        4.0,
        "bytes_linear",
        8.0,
        0.0,
    ), e
    q = _ex(S4, 3.0, stage="qa", fixed_seconds=1.0)
    assert q["wall_seconds"] == 9.0 and q["fixed_seconds"] == 1.0, q


def test_t24_const_none_for_a_full_run_and_unknown_stage_is_an_error():
    assert _ex(None, 1.0, stage="raw") is None
    assert _ex({}, 1.0, stage="raw") is None
    with pytest.raises(ValueError):
        _ex(S4, 1.0, stage="nope")


def test_t24_const_two_part_formula_by_hand():
    """판 15 두 몫 식(§21.4): wall = fixed + parse × (1/byte_ratio) × (읽은 바이트 비) + build × (1/byte_ratio) × (레코드 비). multiplier 칸 = 짓기 몫 배율."""
    base = {"byte_ratio": 0.5, "rows_per_file": 2}
    s1 = {
        **base,
        "row_bytes_in_sampled_files": 1000,
        "row_bytes_read": 100,
        "records_in_sampled_files": 10,
        "records_read": 2,
    }
    # 단계 10 초, 고정 2 → 변동 8 = 읽기 4(parse_fraction 0.5) + 짓기 4. 읽기 배율 = 2 × (1000/100) = 20, 짓기 배율 = 2 × (10/2) = 10
    e1 = _ex(s1, 10.0, stage="qa", fixed_seconds=2.0, parse_fraction=0.5)
    assert set(e1) == ROWS_KEYS and e1["basis"] == "bytes_parse_rows_build", e1
    assert (e1["multiplier"], e1["fixed_seconds"], e1["parse_seconds"], e1["build_seconds"]) == (
        10.0,
        2.0,
        4.0,
        4.0,
    ), e1
    assert e1["wall_seconds"] == 2 + 4 * 20 + 4 * 10 == 122.0, e1
    # 읽기 몫이 없으면(parse_fraction 없음) 변동 전부가 짓기 몫: 2 + 8 × 10
    assert _ex(s1, 10.0, stage="text", fixed_seconds=2.0)["wall_seconds"] == 82.0
    # 읽은 바이트를 못 재는 형식(JSON 배열 — null)은 읽기 배율 = 바이트 비 2 뿐: 2 + 4 × 2 + 4 × 10
    s2 = {
        **base,
        "row_bytes_in_sampled_files": None,
        "row_bytes_read": None,
        "records_in_sampled_files": 10,
        "records_read": 2,
    }
    assert _ex(s2, 10.0, stage="qa", fixed_seconds=2.0, parse_fraction=0.5)["wall_seconds"] == 50.0
    # rows_per_file 이 없으면(파일 단위 표본) 한 몫 식: 2 + 8 × 2
    e3 = _ex({"byte_ratio": 0.5}, 10.0, stage="qa", fixed_seconds=2.0, parse_fraction=0.5)
    assert (
        e3["basis"] == "bytes_linear" and e3["wall_seconds"] == 18.0 and "parse_seconds" not in e3
    ), e3
    # raw 는 행 표본이어도 한 몫 식(고른 파일 바이트 전부를 해시)
    e4 = _ex(s1, 10.0, stage="raw", fixed_seconds=2.0)
    assert e4["basis"] == "bytes_linear" and e4["wall_seconds"] == 18.0, e4
    # parse_fraction 은 [0, 1] 로 자른다
    assert (
        _ex(s1, 10.0, stage="qa", fixed_seconds=2.0, parse_fraction=7)["wall_seconds"] == 2 + 8 * 20
    )
    assert _ex(s1, 10.0, stage="qa", fixed_seconds=2.0, parse_fraction=-1)["wall_seconds"] == 82.0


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


def _meas(wall, ex_wall, mult, *, basis="bytes_linear", fixed=0.0, read=None, br=None):
    d = {
        "ingest.wall_seconds": wall,
        "ingest.extrapolated_full": {
            "basis": basis,
            "wall_seconds": ex_wall,
            "multiplier": mult,
            "fixed_seconds": fixed,
        },
    }
    if read is not None or br is not None:
        d["ingest.sample"] = {"records_read": read, "byte_ratio": br}
    return d


def test_t26_const_run_timings_by_hand(tmp_path):
    from pmodel_ingest import cli

    # raw 5000 행을 읽은 표본. text 는 두 몫 식(바이트 비 4), raw·qa 는 한 몫 식
    res = _fake_run(
        tmp_path,
        {
            "raw": _meas(2.0, 10.0, 5.0, read=5000, br=0.2),
            "text": _meas(1.0, 6.0, 6.0, basis="bytes_parse_rows_build", br=0.25),
            "qa": _meas(3.0, 18.0, 6.0),
        },
    )
    post = {
        "raw_postcheck_seconds": 0.2,
        "text_postcheck_seconds": 0.1,
        "qa_postcheck_seconds": 0.4,
    }
    # 안 = Σ(단계 + 후검사) = 2.2 + 1.1 + 3.4 = 6.7 → 고정 = 9.0 − 6.7 = 2.3
    # 전체 예상 = 2.3 + (10 + 0.2×5) + (6 + 0.1×4 ← 두 몫 식의 후검사는 바이트 비 1/0.25 = 4) + (18 + 0.4×6) = 2.3 + 11 + 6.4 + 20.4 = 40.1
    out, ex = cli.run_timings(res, post, 9.0, True)
    assert out["outside_stage_seconds"] == pytest.approx(2.3, abs=0.051), out
    assert out["raw"] == {"stage_seconds": 2.0, "postcheck_seconds": 0.2}, out
    assert out["qa"] == {"stage_seconds": 3.0, "postcheck_seconds": 0.4}, out
    assert ex["wall_seconds"] == pytest.approx(40.1, abs=0.11) and set(ex) == {
        "wall_seconds",
        "reliable",
    }, ex
    assert ex["reliable"] is True, "읽은 행 5000 ≥ 1000 이고 변동 몫 6초 ≥ 1초"
    # 전체 실행: timings 만, 예상은 없음
    out2, ex2 = cli.run_timings(res, post, 9.0, False)
    assert ex2 is None and out2["outside_stage_seconds"] == pytest.approx(2.3, abs=0.051)


# ═══════════════════ 외삽 구현 결함 고정 (RP21 후속) ═══════════════════
def test_t24_wall_extrapolation_uses_unrounded_stage_time():
    """(a) 단계 시간은 반올림(0.1 초) 전 값으로 외삽한다 — 반올림한 measure 값에 배율을 곱하면 외삽 시간이 정확히 격자(0.1 × 배율의 배수) 위에 놓인다.
    파일 200개 중 1개 표본(배율 ≈ 200, 격자 간격 ≈ 20 초)에서 단계마다 우연히 격자 위에 놓일 확률은 0.5% 라, 세 단계 중 하나라도 격자 위면 반올림 후 곱한 것."""
    c = V.fresh_dir("t24_unrounded") / "corpus"
    for i in range(200):
        rows = [_aya_row(f"질문 {i}-{j}", f"답 {i}-{j}", j) for j in range(6)]
        V.MK.write_parquet(
            c / f"instruct/aya/data/train-{i:05d}-of-00200.parquet", rows, row_group_size=3
        )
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
    assert len(on_grid) == 3 and not any(on_grid.values()), (
        f"반올림된 단계 시간 × 배율로 외삽한 단계가 있음: {on_grid}"
    )
