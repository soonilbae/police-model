# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 한글 문장
"""ingest 계약 판 15(ingest.md §21 — 선언한 기록 제외 record_exclusions·표본 시간 외삽 고정비) 구현자(tool-builder)의 최소 자기 시험.

합성 KBL 꼴(변호사시험 두 해)로 끝까지 + 음성(목록이 원천과 안 맞음) + 외삽 식 단위. 사본 레시피(sources.toml 의 bench_kbl 행에 목록을 넣은 것)로 돈다.
계약 시험 C1~C9 의 본격 판은 test-engineer 몫이다.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import ingest_golden_lib as G
import pytest
import zstandard

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "fixtures" / "v14_dev"))
import make_v14 as MK  # noqa: E402

KBL = "eval/KBL"


def _row(q: str, label: str) -> dict:
    return {"question": q, "A": "가", "B": "나", "C": "다", "D": "라", "E": "마", "label": label}


#: 2019: 1 정답 엇갈림 · 2 같은 문항 같은 정답 · 3 다른 문항 · 4 기타 / 2020: 같은 위치에 짝
ROWS_2019 = [
    _row("문항 하나?", "A"),
    _row("문항 둘?", "B"),
    _row("문항 셋 2019?", "C"),
    _row("문항 넷 2019?", "D"),
]
ROWS_2020 = [
    _row("문항  하나?", "B"),
    _row("문항 둘?", "B"),
    _row("문항 셋 2020?", "C"),
    _row("문항 넷 2020?", "D"),
]
P19, P20 = "bar_exam/criminal/criminal2019.json", "bar_exam/criminal/criminal2020.json"
GOOD = [
    {"id": f"{P19}:1", "reason": "answer_conflict", "decision": "D2-0273", "pair": f"{P20}:1"},
    {"id": f"{P20}:1", "reason": "answer_conflict", "decision": "D2-0273", "pair": f"{P19}:1"},
    {"id": f"{P20}:2", "reason": "duplicate_item", "decision": "D2-0273", "pair": f"{P19}:2"},
]


def _toml_list(items: list[dict]) -> str:
    rows = [
        f'  {{ id = "{x["id"]}", reason = "{x["reason"]}", decision = "{x["decision"]}", pair = "{x["pair"]}" }},'
        for x in items
    ]
    return "record_exclusions = [\n" + "\n".join(rows) + "\n]\n"


def _recipe(tmp: Path, items: list[dict], name: str = "recipe") -> Path:
    dst = tmp / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(G.ROOT / "recipes/police", dst)
    st = dst / "sources.toml"
    s = st.read_text(encoding="utf-8")
    s = re.sub(
        r"^# record_exclusions = \[.*?^# \]\n", "", s, flags=re.S | re.M
    )  # 레시피 주석 블록이 있으면 지움
    s = re.sub(r"^record_exclusions = \[.*?^\]\n", "", s, flags=re.S | re.M)
    assert "\n[bench_kbl]" in s
    if items:
        s = re.sub(
            r"(^\[bench_kbl\][^\n]*\n)",
            lambda m: m.group(1) + _toml_list(items),
            s,
            count=1,
            flags=re.M,
        )
    st.write_text(s, encoding="utf-8")
    return dst


def _corpus(tmp: Path) -> Path:
    c = tmp / "corpus"
    MK.jd(c / KBL / "knowledge/k1.json", [_row("지식 문항?", "A")])
    MK.jd(c / KBL / "reasoning/r1.json", [_row("추론 문항?", "B")])
    MK.jd(c / KBL / P19, ROWS_2019)
    MK.jd(c / KBL / P20, ROWS_2020)
    return c


def _qa(out: Path) -> list[dict]:
    d = G.one(G.find_artifacts(out), "bench-kbl-qa")
    rows: list[dict] = []
    for f in sorted((d / "records").glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        rows += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return rows


def _run(tmp: Path, items: list[dict], tag: str):
    recipe = _recipe(tmp, items, f"recipe_{tag}")
    corpus = _corpus(tmp) if not (tmp / "corpus").exists() else tmp / "corpus"
    out = tmp / f"out_{tag}"
    r = G.run_register(
        corpus,
        out,
        tmp / f"work_{tag}",
        args=["--recipe", str(recipe), "--out", str(out), "--source", "bench_kbl"],
    )
    return r, out


@pytest.fixture(scope="module")
def tmp(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("v15")


def test_declared_records_are_not_emitted_and_are_counted(tmp):
    r, out = _run(tmp, GOOD, "ok")
    assert r.returncode == 0, r.stdout[-2500:] + r.stderr[-800:]
    recs = _qa(out)
    items = {x["metadata"]["src_item_id"] for x in recs}
    assert not ({g["id"] for g in GOOD} & items)
    assert len(recs) == 1 + 1 + 4 + 4 - 3
    for role in ("raw", "text", "qa"):
        m = G.measures(G.one(G.find_artifacts(out), f"bench-kbl-{role}"))
        x = m["ingest.records_declared_excluded"]
        if role == "raw":
            assert x == {
                "total": 0,
                "by_reason": {"answer_conflict": 0, "duplicate_item": 0},
                "by_decision": {},
                "ids": [],
            }
            assert m["ingest.ledger"]["records_excluded"]["declared"] == 0
        else:
            assert (
                x["total"] == 3
                and x["by_reason"] == {"answer_conflict": 2, "duplicate_item": 1}
                and x["by_decision"] == {"D2-0273": 3}
            )
            assert x["ids"] == sorted(g["id"] for g in GOOD)
            led = m["ingest.ledger"]
            assert led["records_excluded"]["declared"] == 3 and led["records_read"] == 10
        assert m["ingest.records_read"] == 10


def test_no_list_means_null_measure_and_zero_ledger_cell(tmp):
    r, out = _run(tmp, [], "none")
    assert r.returncode == 0, r.stdout[-2000:]
    for role in ("raw", "text", "qa"):
        m = G.measures(G.one(G.find_artifacts(out), f"bench-kbl-{role}"))
        assert (
            m["ingest.records_declared_excluded"] is None
            and m["ingest.ledger"]["records_excluded"]["declared"] == 0
        )


@pytest.mark.parametrize(
    ("name", "mutate"),
    [
        ("missing_id", lambda g: [{**g[0], "id": f"{P19}:99"}, *g[1:]]),
        ("question_differs", lambda g: [{**g[2], "pair": f"{P19}:3"}, *g[:2]]),
        ("conflict_one_sided", lambda g: g[:1] + g[2:]),
        (
            "duplicate_but_answers_differ",
            lambda g: [
                {
                    "id": f"{P20}:3",
                    "reason": "duplicate_item",
                    "decision": "D2-0273",
                    "pair": f"{P19}:3",
                },
                *g[:2],
            ],
        ),
        (
            "duplicate_pair_also_listed",
            lambda g: [
                *g,
                {
                    "id": f"{P19}:2",
                    "reason": "duplicate_item",
                    "decision": "D2-0273",
                    "pair": f"{P20}:2",
                },
            ],
        ),
    ],
)
def test_unmatched_list_stops_before_anything_is_written(tmp, name, mutate):
    r, out = _run(tmp, mutate(GOOD), f"bad_{name}")
    assert r.returncode == 2, r.stdout[-1500:]
    assert "record_exclusion_unmatched" in r.stdout + r.stderr
    assert not G.find_artifacts(out)


def test_malformed_entries_are_param_invalid():
    from pmodel_ingest.checks import precheck

    base = {
        "source": "bench_kbl",
        "adapter": "bench_items",
        "inputs": ["*.json"],
        "id_fields": [],
        "rights": {"store": "allow"},
        "qa_extract": "all",
        "origin_method": "human",
    }
    sr = {"source": "bench_kbl", "pending_human_decision": False, "basis": []}
    for bad in (
        {**GOOD[0], "reason": "other"},
        {**GOOD[0], "decision": "D2-12"},
        {**GOOD[0], "pair": GOOD[0]["id"]},
        {**GOOD[0], "extra": 1},
    ):
        p, fail, _ = precheck(
            {**base, "record_exclusions": [bad]},
            Path("/nonexistent"),
            Path("/x/out"),
            source_review=sr,
            create_output=False,
        )
        assert p is None and fail[0].error == "param_invalid", bad
    p, fail, _ = precheck(
        {**base, "record_exclusions": [GOOD[0], GOOD[0]]},
        Path("/nonexistent"),
        Path("/x/out"),
        source_review=sr,
        create_output=False,
    )
    assert p is None and fail[0].error == "param_invalid", "id 겹침"
    p, fail, _ = precheck(
        {**base, "adapter": "replay", "record_exclusions": [GOOD[0]]},
        Path("/nonexistent"),
        Path("/x/out"),
        source_review=sr,
        create_output=False,
    )
    assert any(f.error == "param_not_applicable" and "record_exclusions" in f.message for f in fail)


def test_empty_list_is_omitted_from_the_hash():
    from pmodel_ingest.params import RegisterParams

    base = {
        "source": "bench_kbl",
        "adapter": "bench_items",
        "inputs": ["*.json"],
        "id_fields": [],
        "rights": {"store": "allow"},
    }
    assert "record_exclusions" not in RegisterParams.model_validate(base).hashed()
    assert (
        RegisterParams.model_validate({**base, "record_exclusions": [GOOD[0]]}).hashed()[
            "record_exclusions"
        ][0]["id"]
        == GOOD[0]["id"]
    )


# ═══════════════════ 외삽(§21.4) ═══════════════════
def test_extrapolation_fixed_part_is_not_multiplied():
    from pmodel_ingest import ledger

    def est(rows: int) -> float:  # 고정 몫 10초, 레코드당 0.01초, 전체 100,000행 — 표본 rows 행
        sample = {
            "byte_ratio": 1.0,
            "rows_per_file": rows,
            "records_in_sampled_files": 100_000,
            "records_read": rows,
            "row_bytes_in_sampled_files": None,
            "row_bytes_read": None,
        }
        return ledger.extrapolate(sample, 10 + rows * 0.01, stage="text", fixed_seconds=10.0)[
            "wall_seconds"
        ]

    assert abs(est(100) - est(2500)) / est(2500) < 0.01 and abs(est(100) - (10 + 1000)) < 1
    old = lambda rows: 10 + rows * 0.01 + 0  # noqa: E731
    assert old(100) < 100  # 음성 대조: 고정비를 곱하는 옛 식은 (10+1)×1000 = 11,000 → 과대
    assert est(100) * 10 < (10 + 100 * 0.01) * (100_000 / 100)


def test_zero_record_stage_is_all_fixed():
    from pmodel_ingest.register import stage_fixed_seconds

    assert (
        stage_fixed_seconds([1.0], 0.0, 5.0, 0) == 5.0
        and stage_fixed_seconds([], 0.0, 5.0, 7) == 5.0
    )
    assert stage_fixed_seconds([2.0, 3.5], 1.0, 5.0, 7) == 1.0, "워커 최솟값 − 단계 시작"
    assert stage_fixed_seconds([0.5], 1.0, 5.0, 7) == 5.0, (
        "단계 시작보다 이른 시각(재개로 건너뛴 옛 영수증)은 무시"
    )


def test_read_and_build_shares_scale_by_bytes_and_rows():
    from pmodel_ingest import ledger

    sample = {
        "byte_ratio": 0.1,
        "rows_per_file": 10,
        "records_in_sampled_files": 1000,
        "records_read": 100,
        "row_bytes_in_sampled_files": None,
        "row_bytes_read": None,
    }
    e = ledger.extrapolate(sample, 11.0, stage="text", fixed_seconds=1.0, parse_fraction=0.5)
    assert (
        e["basis"] == "bytes_parse_rows_build"
        and e["parse_seconds"] == 5.0
        and e["build_seconds"] == 5.0
    )
    assert (
        e["wall_seconds"] == round(1.0 + 5.0 * 10 + 5.0 * 10 * 10, 1) and e["multiplier"] == 100.0
    )
    sample2 = {
        **sample,
        "row_bytes_in_sampled_files": 4000,
        "row_bytes_read": 1000,
    }  # 읽은 행 그룹·줄 바이트가 고른 파일의 1/4 → 읽기 몫 ×4
    e2 = ledger.extrapolate(sample2, 11.0, stage="text", fixed_seconds=1.0, parse_fraction=0.5)
    assert e2["wall_seconds"] == round(1.0 + 5.0 * 40 + 5.0 * 100, 1)
    assert (
        ledger.extrapolate(sample, 11.0, stage="text", fixed_seconds=1.0)["parse_seconds"] == 0.0
    ), "읽기 몫을 모르면 전부 짓기 몫"
    assert (
        ledger.extrapolate(sample, 11.0, stage="raw", fixed_seconds=1.0, parse_fraction=0.5)[
            "basis"
        ]
        == "bytes_linear"
    )
    files_only = {**sample, "rows_per_file": None}
    assert (
        ledger.extrapolate(files_only, 11.0, stage="qa", fixed_seconds=1.0)["basis"]
        == "bytes_linear"
    )


def test_unreliable_estimate_floor():
    from pmodel_ingest.cli import estimate_reliable

    assert (
        not estimate_reliable(999, 5.0)
        and not estimate_reliable(5000, 0.9)
        and not estimate_reliable(None, 5.0)
    )
    assert estimate_reliable(1000, 1.0)
