# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""ingest 「막힌 곳 고침 회차」(spine.md §5.21) 구현자(tool-builder)의 최소 자기 시험.

AD1 — 행정규칙 표본의 첨부 색인 범위: 표본이면 표본 레코드가 가리키는 첨부 행만, 전체 실행은 전 행(바이트 불변).
"""

from __future__ import annotations

import json
import shutil
import unicodedata
from pathlib import Path

import ingest_golden_lib as G
import pytest
import zstandard

HERE = Path(__file__).resolve().parent
CORPUS = HERE / "fixtures" / "corpus"
ADM = "lawcorpus/admrul"

pytestmark = pytest.mark.skipif(
    not (CORPUS / ADM / "files.jsonl").is_file(),
    reason="행정규칙 fixture 발췌 없음 — tools/ingest/tests/fixtures/corpus/lawcorpus/admrul (git 밖: 원천 corpus 가 있는 기계에서 make_fixtures.py 가 만듦)",
)


def _index(art: Path) -> list[dict]:
    out: list[dict] = []
    for f in sorted((art / "index").glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return out


def _measures(art: Path) -> dict:
    m = json.loads((art / "measures.json").read_text(encoding="utf-8"))
    lst = m if isinstance(m, list) else m.get("measures", m)
    return {x["name"]: x.get("value") for x in lst} if isinstance(lst, list) else dict(lst)


def _run(tmp: Path, tag: str, sample: str | None, corpus: Path = CORPUS):
    out = tmp / f"out_{tag}"
    args = ["--recipe", str(G.ROOT / "recipes/police"), "--out", str(out), "--source", "admrul"]
    if sample:
        args += ["--sample", sample]
    r = G.run_register(corpus, out, tmp / f"work_{tag}", args=args)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-800:]
    return G.one(G.find_artifacts(out), "admrul-raw")


def _index_rows() -> list[dict]:
    return [
        json.loads(x)
        for x in (CORPUS / ADM / "files.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]


@pytest.fixture(scope="module")
def tmp(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("v18")


def test_ad1_full_registers_every_index_row(tmp):
    art = _run(tmp, "full", None)
    ms = _measures(art)
    rows = _index_rows()
    att = [r for r in _index(art) if "/files/" in r["path"]]
    assert ms["ingest.attach_index_rows"] == len(rows) == len(att)
    assert ms["ingest.attach_unindexed_files"] == 0


def test_ad1_sample_registers_only_pointed_rows(tmp):
    art = _run(tmp, "s2", "files:2")
    recs = [r for r in _index(art) if "/raw/" in r["path"]]
    stems = {unicodedata.normalize("NFC", Path(r["path"]).stem) for r in recs}
    want = {
        r["path"]
        for r in _index_rows()
        if stems & {unicodedata.normalize("NFC", x) for x in r["rules"]}
    }
    got = {r["path"] for r in _index(art) if "/files/" in r["path"]}
    got = {p.removeprefix(ADM + "/") for p in got}
    assert len(recs) == 2 and want and got == want and len(want) < len(_index_rows())
    ms = _measures(art)
    assert ms["ingest.attach_index_rows"] == len(want)
    assert ms["ingest.attach_rows_missing"] == 0
    # 표본이 안 고른 행의 파일은 「색인 밖 파일」이 아니다(다른 행이 가리킴)
    assert ms["ingest.attach_unindexed_files"] == 0


def test_ad1_stray_file_stays_unindexed_in_sample_and_full(tmp):
    corpus = tmp / "corpus_stray"
    shutil.copytree(CORPUS, corpus)
    stray = corpus / ADM / "files" / "999" / "stray.bin"
    stray.parent.mkdir(parents=True)
    stray.write_bytes(b"stray")
    for tag, sample in (("stray_full", None), ("stray_s2", "files:2")):
        art = _run(tmp, tag, sample, corpus)
        assert _measures(art)["ingest.attach_unindexed_files"] == 1, tag
