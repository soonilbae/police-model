# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 15 표본 시간 외삽(ingest.md §21.4, D2-0276) 독립 시험(test-engineer) — C6 고정비 · C7 레코드 0 단계 · C8 읽기 몫 · C10 믿기 어려움 표시.

기대값은 §21.4 문안에서 이 파일이 **손으로** 푼 상수다(실측 시간에 기대지 않음). C8 의 실데이터 ±30%(권장 표본 환산 대 전체 실측)는 구현자 측정이라 시험이 아니다.
"""

from __future__ import annotations

import math
import re

import ingest_golden_lib as G
import pytest
import v9_lib as V
import v10_lib as W
import v11_lib as X

BIG = 100_000  # 합성 원천의 레코드 수
FIXED = 10.0  # 표본 크기와 무관한 고정 몫(초)
PER_REC = 0.01  # 레코드당 변동 시간(초) — 읽기 10% + 짓기 90%
REC_BYTES = 100


def ex(sample, wall, **kw):
    from pmodel_ingest import ledger

    return ledger.extrapolate(sample, wall, **kw)


def jsonl_sample(n: int) -> dict:
    """한 파일(100,000 줄 × 100바이트)에서 앞 n 줄을 읽은 표본 — 줄 단위 흘려 읽기(읽은 바이트 = n × 100)."""
    return {
        "byte_ratio": 1.0,
        "rows_per_file": n,
        "records_in_sampled_files": BIG,
        "records_read": n,
        "row_bytes_in_sampled_files": BIG * REC_BYTES,
        "row_bytes_read": n * REC_BYTES,
    }


# ═══════════════════ C6 — 고정비는 배율 밖 ═══════════════════
@pytest.mark.parametrize("n", [100, 2500, 20000])
def test_c6_estimate_is_the_same_for_small_and_large_samples(n):
    """고정 10초 + 레코드당 0.01초(읽기 0.001 + 짓기 0.009): 표본 크기와 무관하게 전체 = 10 + 100,000 × 0.01 = 1,010 초."""
    wall = FIXED + n * PER_REC
    e = ex(jsonl_sample(n), wall, stage="qa", fixed_seconds=FIXED, parse_fraction=0.1)
    print(f"표본 {n} → 환산 {e['wall_seconds']}")
    assert math.isclose(e["wall_seconds"], 1010.0, rel_tol=0.01), e
    assert e["fixed_seconds"] == FIXED and e["basis"] == "bytes_parse_rows_build"


def test_c6_old_formula_would_overestimate_small_samples_by_a_large_factor():
    """음성 대조(손 계산): 고정비까지 배율에 곱한 옛 식은 표본 100 에서 (10 + 1) × 1000 = 11,000 초 — 새 식 1,010 초의 약 11배."""
    old_100 = (FIXED + 100 * PER_REC) * (BIG / 100)
    old_2500 = (FIXED + 2500 * PER_REC) * (BIG / 2500)
    assert old_100 / old_2500 > 5, (old_100, old_2500)
    new_100 = ex(
        jsonl_sample(100), FIXED + 1.0, stage="qa", fixed_seconds=FIXED, parse_fraction=0.1
    )["wall_seconds"]
    assert old_100 / new_100 > 9


def test_c6_fixed_seconds_is_clamped_to_the_stage_time_and_never_negative():
    s = jsonl_sample(100)
    assert ex(s, 3.0, stage="qa", fixed_seconds=99.0)["wall_seconds"] == 3.0, (
        "고정 몫이 단계 시간을 넘으면 단계 시간으로"
    )
    assert ex(s, 3.0, stage="qa", fixed_seconds=-5.0)["fixed_seconds"] == 0.0


# ═══════════════════ C7 — 레코드 0 단계 ═══════════════════
def test_c7_zero_record_stage_has_nothing_to_multiply():
    """레코드를 하나도 안 처리한 단계는 fixed_seconds = 단계 시간, 곱할 변동 몫이 0 → 환산 = 단계 시간 그대로."""
    s = {**jsonl_sample(100), "byte_ratio": 0.001}  # 배율이 1000 이어도
    e = ex(s, 2.0, stage="text", fixed_seconds=2.0)
    assert e["fixed_seconds"] == 2.0 and e["wall_seconds"] == 2.0, e
    assert e["parse_seconds"] == 0.0 and e["build_seconds"] == 0.0, "곱할 몫 없음"


def test_c7_text_stage_without_any_chunk_has_fixed_equal_to_the_stage_time():
    """지문 없는 Aya 의 text 단계는 청크가 없다 — 고정 몫 = 단계 시간."""
    r = V.ok(W.run_cli("aya", extra=("--sample", "files:1,rows:2"), tag="c7"))
    m = V.measures(r, "text")
    e = m["ingest.extrapolated_full"]
    assert abs(e["fixed_seconds"] - m["ingest.wall_seconds"]) <= 0.11, (e, m["ingest.wall_seconds"])
    assert (
        abs(e["wall_seconds"] - e["fixed_seconds"]) <= 0.11
        and e.get("parse_seconds", 0) == 0
        and e.get("build_seconds", 0) == 0
    ), e


# ═══════════════════ C8 — 읽기 몫을 행 배율로 곱하지 않음 ═══════════════════
def test_c8_single_row_group_parquet_read_share_is_scaled_by_bytes_not_by_rows():
    """KoBBQ 꼴: 행 그룹 하나에 76,568 행 — rows:100 이어도 행 그룹 전체를 읽는다(읽은 바이트 = 고른 파일 바이트 → 읽기 배율 = 1/byte_ratio).
    단계 10초 = 고정 1 + 읽기 9 + 짓기 0 이면 환산 = 1 + 9 × 1 (읽기 몫은 행 배율 765.68 을 타지 않음)."""
    s = {
        "byte_ratio": 1.0,
        "rows_per_file": 100,
        "records_in_sampled_files": 76568,
        "records_read": 100,
        "row_bytes_in_sampled_files": 5_000_000,
        "row_bytes_read": 5_000_000,
    }
    e = ex(s, 10.0, stage="qa", fixed_seconds=1.0, parse_fraction=1.0)
    assert e["wall_seconds"] == 10.0, e
    # 짓기 몫만 행 배율: 단계 10 = 고정 1 + 짓기 9 → 1 + 9 × 765.68 = 6,892.1
    e2 = ex(s, 10.0, stage="qa", fixed_seconds=1.0, parse_fraction=0.0)
    assert math.isclose(e2["wall_seconds"], 1 + 9 * 76568 / 100, abs_tol=0.1), e2
    # 섞이면(읽기 0.9 · 짓기 0.1 — 변동 9 = 읽기 8.1 + 짓기 0.9): 1 + 8.1 × 1 + 0.9 × 765.68
    e3 = ex(s, 10.0, stage="qa", fixed_seconds=1.0, parse_fraction=0.9)
    assert math.isclose(e3["wall_seconds"], 1 + 8.1 + 0.9 * 765.68, abs_tol=0.2), e3
    # 음성 대조: 읽기 몫에도 행 배율을 곱했다면 1 + 9 × 765.68 ≈ 6,892 — 위 e3(≈ 698)의 약 10배
    assert 9 * e3["wall_seconds"] / 1.2 < 1 + 9 * 765.68


def test_c8_read_share_uses_the_bytes_of_the_row_groups_actually_read():
    """행 그룹이 여럿이고 일부만 읽은 표본: 읽기 배율 = (1/byte_ratio) × (고른 파일 바이트 / 읽은 행 그룹 바이트)."""
    s = {
        "byte_ratio": 0.5,
        "rows_per_file": 10,
        "records_in_sampled_files": 1000,
        "records_read": 10,
        "row_bytes_in_sampled_files": 10_000,
        "row_bytes_read": 500,
    }
    e = ex(s, 11.0, stage="text", fixed_seconds=1.0, parse_fraction=1.0)
    assert e["wall_seconds"] == 1 + 10 * 2 * (10_000 / 500) == 401.0, e


# ═══════════════════ C10 — 믿기 어려운 예상의 표시 ═══════════════════
def test_c10_reliability_thresholds_at_the_boundaries():
    from pmodel_ingest import cli

    assert (cli.RELIABLE_MIN_RECORDS, cli.RELIABLE_MIN_VARIABLE_SECONDS) == (1000, 1.0), (
        "문안의 하한 값"
    )
    rel = cli.estimate_reliable
    assert rel(999, 5.0) is False and rel(1000, 5.0) is True, "읽은 행 999 / 1,000"
    assert rel(5000, 0.99) is False and rel(5000, 1.0) is True, "변동 몫 0.99 / 1.0 초"
    assert rel(999, 0.99) is False and rel(1000, 1.0) is True
    assert rel(None, 9.0) is False, "읽은 행을 모르면 믿지 않는다"


def _run_estimate(tmp_path, read, walls):
    from pmodel_ingest import cli
    from test_v11_extrapolation import _fake_run, _meas

    res = _fake_run(
        tmp_path,
        {
            "raw": _meas(walls[0], 1.0, 2.0, read=read, br=0.5),
            "text": _meas(walls[1], 1.0, 2.0),
            "qa": _meas(walls[2], 1.0, 2.0),
        },
    )
    post = {
        "raw_postcheck_seconds": 0.0,
        "text_postcheck_seconds": 0.0,
        "qa_postcheck_seconds": 0.0,
    }
    return res, cli.run_timings(res, post, sum(walls) + 1.0, True)[1]


@pytest.mark.parametrize(
    ("read", "walls", "want"),
    [
        (999, (1.0, 1.0, 1.0), False),
        (1000, (1.0, 1.0, 1.0), True),
        (5000, (0.3, 0.3, 0.39), False),
        (5000, (0.3, 0.3, 0.4), True),
    ],
    ids=["rows_999", "rows_1000", "var_0.99", "var_1.0"],
)
def test_c10_run_estimate_carries_the_reliable_flag_at_the_boundary(tmp_path, read, walls, want):
    _res, est = _run_estimate(tmp_path, read, walls)
    assert est["reliable"] is want, (read, walls, est)


def test_c10_unreliable_line_is_printed_with_read_and_variable_seconds_from_the_measures(tmp_path):
    from pathlib import Path
    from types import SimpleNamespace

    from pmodel_ingest import cli

    (tmp_path / "bad").mkdir()
    (tmp_path / "ok").mkdir()
    res, est = _run_estimate(tmp_path / "bad", 999, (1.0, 1.0, 1.0))
    assert est["reliable"] is False
    doc = {"run_estimate": est, "timings": {"outside_stage_seconds": 1.0}}
    params = SimpleNamespace(sample={"files": 1}, register_only=False)
    lines = cli.end_screen_lines(
        params,
        res.raw_dir,
        Path("/x/status.sample.json"),
        None,
        text_dir=res.text_dir,
        qa_dir=res.qa_dir,
        status_doc=doc,
    )
    tmpl = W.cli_ko()["screen"]["run"]["sample_estimate_unreliable"]
    want = tmpl.format(read=999, var="3.0")
    assert want.strip() in [ln.strip() for ln in lines], (want, lines)
    # 믿을 만하면 그 줄이 없다
    res2, est2 = _run_estimate(tmp_path / "ok", 5000, (1.0, 1.0, 1.0))
    doc2 = {"run_estimate": est2, "timings": {"outside_stage_seconds": 1.0}}
    lines2 = cli.end_screen_lines(
        params,
        res2.raw_dir,
        Path("/x/status.sample.json"),
        None,
        text_dir=res2.text_dir,
        qa_dir=res2.qa_dir,
        status_doc=doc2,
    )
    assert not [ln for ln in lines2 if "믿기 어렵" in ln], lines2
    # 예상 줄은 둘 다 그대로 나온다(숨기지 않음)
    assert any("전체 실행 예상" in ln for ln in lines) and any(
        "전체 실행 예상" in ln for ln in lines2
    )


def test_c10_cli_ko_key_and_the_code_that_uses_it_are_a_pair():
    from pmodel_ingest import cli

    run = W.cli_ko()["screen"]["run"]
    assert "sample_estimate_unreliable" in run and "sample_estimate_unreliable" in cli.SCREEN_RUN
    assert set(re.findall(r"\{(\w+)\}", run["sample_estimate_unreliable"])) == {"read", "var"}
    assert (
        run["sample_estimate_unreliable"].rstrip("\n")
        == cli.SCREEN_RUN["sample_estimate_unreliable"]
    ), "사본과 cli_ko.toml 이 글자 그대로 같음"
    assert (
        "믿기 어렵" in run["sample_estimate_unreliable"]
        and "README" in run["sample_estimate_unreliable"]
    )
    src = (G.TOOL / "src/pmodel_ingest/cli.py").read_text(encoding="utf-8")
    assert 'SCREEN_RUN["sample_estimate_unreliable"]' in src, (
        "문구 키가 쓰는 코드와 짝이어야 한다(쓰지 않는 문구 금지)"
    )


def test_c10_small_sample_run_prints_the_line_and_marks_the_status_file():
    r = V.ok(W.run_cli("aya", extra=("--sample", "files:1,rows:2"), tag="c10"))
    st = V.status(r, "status.sample.json")
    assert st["run_estimate"]["reliable"] is False, "읽은 행 2 개 — 믿기 어렵다"
    out = r.proc.stdout + r.proc.stderr
    line = next((ln for ln in out.splitlines() if "믿기 어렵" in ln), None)
    assert line is not None, out[-600:]
    smp = V.measures(r, "raw")["ingest.sample"]
    assert f"읽은 행 {smp['records_read']}개" in line and re.search(r"변하는 몫 [0-9.]+초", line), (
        line
    )
    assert "전체 실행 예상" in out, "예상 값은 숨기지 않는다"


def test_c10_kobbq_like_rows_100_prints_the_unreliable_line():
    """KoBBQ 꼴(행 그룹 하나·수만 행) rows:100 — 읽은 행 100 < 1,000 이라 「믿기 어려움」 줄이 나온다(예상 숫자의 정확도는 구현자 실측)."""
    c = V.fresh_dir("c10k") / "corpus"
    rows = [
        {
            "inputs": f"질문 {i}",
            "targets": f"답 {i}",
            "language": "Korean",
            "language_code": "kor",
            "annotation_type": "x",
            "user_id": f"u{i}",
        }
        for i in range(3000)
    ]
    V.MK.write_parquet(
        c / "instruct/aya/data/train-00000-of-00001.parquet", rows, row_group_size=3000
    )
    V.MK.write_parquet(
        c / "instruct/aya/data/test-00000-of-00001.parquet", rows[:5], row_group_size=5
    )
    import ingest_qa_te_lib as L

    out = X.fresh("c10k")
    proc = L._exec(
        "hf_aya",
        c,
        out,
        params=X.mkparams("hf_aya", sample={"files": 1, "rows_per_file": 100}),
        extra=(),
        src=L.src_base(),
        timeout=300,
        name="p.json",
    )
    assert proc.returncode == 0, proc.stdout[-500:]
    assert (
        "믿기 어렵" in proc.stdout
        and X.status_of(out, "hf_aya", "status.sample.json")["run_estimate"]["reliable"] is False
    )


def test_c10_full_run_has_no_unreliable_line_and_no_estimate():
    r = V.ok(W.run_cli("aya", tag="c10_full"))
    assert "믿기 어렵" not in (r.proc.stdout + r.proc.stderr)
    assert not (V.status(r) or {}).get("run_estimate")
