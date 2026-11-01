# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""ingest 「막힌 곳 고침 회차」(spine.md §5.21 #5, 시험 기준 AD1) 독립 시험(test-engineer).

AD1: 행정규칙(admrul) 표본은 **고른 레코드가 가리키는 첨부 색인 행만** 등록하고, 전체 실행은 모든 레코드를 고르므로 **지금(기준 커밋 HEAD) 소스와 산출 바이트가 같다**(회귀 — 이미 있는 전체 산출물이 낡지 않음).
기대값은 골든 fixture 의 첨부 색인(files.jsonl)과 표본이 고른 레코드 파일에서 이 파일이 따로 계산한다(제품 함수를 부르지 않음). 음성 대조: 옛 동작(HEAD 소스 — 표본에도 색인 전체)이 같은 판정에서 걸린다.
"""

from __future__ import annotations

import json
import subprocess
import unicodedata
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import ingest_v3_lib as V3
import pytest
import zstandard
from test_v13_compat import compare_runs

ROOT = G.ROOT
CORPUS = G.FIXTURES / "corpus"
ADM = "lawcorpus/admrul"
HEAD = "HEAD"

pytestmark = pytest.mark.skipif(
    not (CORPUS / ADM / "files.jsonl").is_file(),
    reason="행정규칙 fixture 발췌 없음 — tools/ingest/tests/fixtures/corpus/lawcorpus/admrul (git 밖: 원천 corpus 가 있는 기계에서 make_fixtures.py 가 만듦)",
)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def shards(art: Path, sub: str) -> list[dict]:
    out: list[dict] = []
    for f in sorted((art / sub).glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return out


def index_rows() -> list[dict]:
    return [
        json.loads(x)
        for x in (CORPUS / ADM / "files.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]


@pytest.fixture(scope="module")
def head_src(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("ad1_head")
    p = subprocess.run(
        f"git -C {ROOT} archive {HEAD} tools/ingest/src | tar -x -C {base}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (base / "tools/ingest/src/pmodel_ingest").is_dir():
        pytest.skip(f"기준 커밋 {HEAD} 소스를 꺼내지 못함")
    return base / "tools/ingest/src"


@pytest.fixture(scope="module")
def recipe(tmp_path_factory) -> Path:
    """합친 단일 config.yaml 사본 레시피 — 설정을 나누기 전 shim 인 기준 커밋 소스도 읽을 수 있게."""
    return V3.copy_recipe(tmp_path_factory.mktemp("ad1_rec") / "recipe", single_config=True)


def run(recipe: Path, tmp: Path, tag: str, sample: str | None, src: Path | None):
    out = tmp / f"out_{tag}"
    args = [
        "--recipe",
        str(recipe),
        "--out",
        str(out),
        "--source",
        "admrul",
        *(["--sample", sample] if sample else []),
    ]
    r = G.run_register(
        CORPUS, out, tmp / f"w_{tag}", recipe=recipe, args=args, src=src or L.src_base()
    )
    assert r.returncode == 0, f"{tag}: {r.stdout[-900:]}{r.stderr[-400:]}"
    a = G.find_artifacts(out)
    return {k: G.one(a, f"admrul-{k}") for k in ("raw", "text") if f"admrul-{k}" in a}


def pointed_rows(raw_art: Path) -> tuple[set[str], list[dict]]:
    """표본이 고른 레코드 파일의 이름줄기(NFC)를 raw 색인에서 읽고, 첨부 색인 행 가운데 `rules` 가 그 줄기와 겹치는 것의 경로를 문안대로 따로 센다."""
    recs = [
        r for r in shards(raw_art, "index") if (r.get("origin") or {}).get("subtype") == "record"
    ]
    stems = {nfc(Path(r["path"]).stem) for r in recs}
    want = {r["path"] for r in index_rows() if stems & {nfc(x) for x in r["rules"]}}
    return want, recs


def attach_paths(raw_art: Path) -> set[str]:
    return {
        r["path"].removeprefix(ADM + "/")
        for r in shards(raw_art, "index")
        if "/files/" in r["path"]
    }


def test_ad1_sample_registers_exactly_the_attachment_rows_the_picked_records_point_at(
    recipe, tmp_path
):
    raw = run(recipe, tmp_path, "s2", "files:2", None)["raw"]
    want, recs = pointed_rows(raw)
    all_rows = index_rows()
    assert len(recs) == 2 and want and len(want) < len(all_rows), (
        "시험 준비 — 표본이 색인 일부만 가리켜야 의미가 있음"
    )
    assert attach_paths(raw) == want, (
        f"표본이 등록한 첨부 행 ≠ 고른 레코드가 가리킨 행 (넘침 {sorted(attach_paths(raw) - want)[:2]}, 빠짐 {sorted(want - attach_paths(raw))[:2]})"
    )


def test_ad1_full_run_registers_every_index_row_and_matches_the_previous_source_byte_for_byte(
    recipe, head_src, tmp_path
):
    new = run(recipe, tmp_path, "full_new", None, None)
    old = run(recipe, tmp_path, "full_old", None, head_src)
    assert attach_paths(new["raw"]) == {r["path"] for r in index_rows()}, (
        "전체 실행이 색인 행을 다 등록하지 않음"
    )
    bad = compare_runs(old, new)
    assert not bad, (
        f"전체 실행 산출 바이트가 기준 커밋 소스와 다름 — 이미 있는 행정규칙 전체 산출물이 낡아짐: {bad[:3]}"
    )


def test_ad1_sample_differs_from_the_previous_source_only_in_attachment_rows(
    recipe, head_src, tmp_path
):
    new = run(recipe, tmp_path, "s_new", "files:2", None)["raw"]
    old = run(recipe, tmp_path, "s_old", "files:2", head_src)["raw"]
    keep = lambda art: [r for r in shards(art, "index") if "/files/" not in r["path"]]  # noqa: E731
    assert keep(new) == keep(old), "표본의 레코드 행이 바뀜(첨부 행 밖의 변화)"
    assert attach_paths(new) < attach_paths(old) and attach_paths(old) == {
        r["path"] for r in index_rows()
    }, "옛 소스는 색인 전체, 새 소스는 그 일부"


def test_ad1_negative_control_the_old_behaviour_violates_the_pointed_rows_predicate(
    recipe, head_src, tmp_path
):
    """음성 대조: 옛 동작(기준 커밋 소스 — 표본에도 첨부 색인 전체)은 위 시험의 판정(등록한 첨부 행 = 가리킨 행)을 어긴다 — 판정이 값을 보고 있음."""
    raw = run(recipe, tmp_path, "s_old2", "files:2", head_src)["raw"]
    want, _ = pointed_rows(raw)
    assert attach_paths(raw) != want


def test_ad1_every_registered_attachment_row_in_a_sample_points_back_at_a_picked_record(
    recipe, tmp_path
):
    raw = run(recipe, tmp_path, "s3", "files:1", None)["raw"]
    want, _recs = pointed_rows(raw)
    assert attach_paths(raw) == want
    rows = [r for r in shards(raw, "index") if "/files/" in r["path"]]
    assert rows, "시험 준비 — 첨부 행이 하나는 있어야 함"
    for r in rows:
        assert r["attached_to"], r
