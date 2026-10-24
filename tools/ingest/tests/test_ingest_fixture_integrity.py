# SPDX-License-Identifier: Apache-2.0
"""fixture 자체의 시험 — 기대값이 실제 입력 레코드를 가리키는지, 생성이 결정적인지(기대값이 틀리면 시험이 틀린다)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys

import ingest_golden_lib as G
import pyarrow.parquet as pq  # noqa: F401 — 판례 fixture 를 읽는 데 필요(없으면 여기서 실패를 보임)
import pytest

if not (G.FIXTURES / "make_fixtures.py").is_file():
    # 이 파일은 실제 원천 발췌 층(git 제외, D2-0059 ③) 자체의 시험 — 그 층이 없는 기계(CI)에서는 대상이 없다
    pytest.skip("실제 원천 발췌 생성기 make_fixtures.py 가 없는 기계", allow_module_level=True)


@pytest.mark.parametrize("name", ["law", "precedent", "admrul", "synth"])
def test_expected_loads(name):
    rows = G.load_expected(name)
    assert len(rows) >= 3, f"{name}: 기대 레코드 {len(rows)}개(5표본 안팎이어야 함)"
    assert all(r.get("why") for r in rows), "고른 이유(why)가 없는 기대 레코드"


def _input_keys(corpus):
    keys = {"law": set(), "precedent": set(), "admrul": set()}
    for f in (corpus / "lawcorpus/data/raw").glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))["법령"]
        keys["law"].add((d["기본정보"]["법령ID"], d["법령키"]))
    for f in (corpus / "lawcorpus/hf_joonhok/data").glob("*.parquet"):
        for v in pq.read_table(f).column("판례정보일련번호").to_pylist():
            keys["precedent"].add((str(v),))
    for f in (corpus / "lawcorpus/admrul/raw").glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))["AdmRulService"]["행정규칙기본정보"]
        keys["admrul"].add((d["행정규칙일련번호"],))
    return keys


def test_every_expectation_points_at_an_input(fixture_corpus):
    keys = _input_keys(fixture_corpus)
    miss = []
    for src in G.SOURCES:
        exps = G.load_expected(src)
        want = {G.exp_key(e) for e in exps}
        if want != keys[src]:
            miss.append(
                f"{src}: 기대만 {sorted(want - keys[src])} / 입력만 {sorted(keys[src] - want)}"
            )
    assert not miss, "\n".join(miss)


def test_attachment_index_matches_disk(fixture_corpus):
    a = fixture_corpus / "lawcorpus/admrul"
    rows = [
        json.loads(x)
        for x in (a / "files.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    bad = []
    for o in rows:
        f = a / o["path"]
        if not f.is_file():
            bad.append(f"없음 {o['path']}")
        elif (
            hashlib.sha256(f.read_bytes()).hexdigest() != o["sha256"]
            or f.stat().st_size != o["bytes"]
        ):
            bad.append(f"해시·크기 불일치 {o['path']}")
    assert rows and not bad, bad


def test_expected_raw_rows_match_disk(fixture_corpus):
    bad = []
    for e in G.load_expected("admrul"):
        for r in e.get("raw", []):
            f = fixture_corpus / r["path"]
            if (
                not f.is_file()
                or f.stat().st_size != r["size"]
                or hashlib.sha256(f.read_bytes()).hexdigest() != r["sha256"]
            ):
                bad.append(r["path"])
    assert not bad, bad


def test_make_fixtures_is_deterministic(tmp_path, fixture_corpus):
    """생성 스크립트를 **임시 디렉터리 둘**에 같은 인터프리터로 돌려 corpus·기대값 트리가 바이트 단위로 같다.
    소스 트리의 fixture 는 건드리지 않는다(세션 중 제자리 재생성은 다른 시험의 입력을 바꿈, 감사 A9)."""
    src = G.ROOT / "corpus"
    if not (src / "lawcorpus").is_dir():
        pytest.skip("원 corpus 가 없는 기계 — 재생성 비교 불가")
    before = G.tree_digest_of(G.FIXTURES)
    outs = []
    for k in ("a", "b"):
        r = subprocess.run(
            [
                sys.executable,
                "-I",
                str(G.FIXTURES / "make_fixtures.py"),
                "--corpus",
                str(src),
                "--out",
                str(tmp_path / k),
            ],
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, r.stderr
        outs.append(G.tree_digest_of(tmp_path / k))
    assert outs[0] == outs[1], "같은 입력·같은 인터프리터로 두 번 만든 fixture 가 다르다"
    committed = {p.name: p.read_bytes() for p in (G.FIXTURES / "expected").glob("*.jsonl.gz")}
    fresh = {p.name: p.read_bytes() for p in (tmp_path / "a/expected").glob("*.jsonl.gz")}
    assert committed == fresh, (
        "작업 트리의 expected/*.jsonl.gz(git 밖) 가 생성 스크립트 결과와 다름(재생성 필요)"
    )
    assert G.tree_digest_of(G.FIXTURES) == before, "결정성 시험이 소스 트리 fixture 를 바꿨다"


def test_stale_fixture_detected(tmp_path):
    """낡음 감지의 음성 대조: stamp 의 트리 해시와 다른 corpus 는 「낡음」으로 판정된다."""
    spec = importlib.util.spec_from_file_location("_mkfx", G.FIXTURES / "make_fixtures.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus/a.json").write_text("{}")
    (tmp_path / "corpus_synth").mkdir()
    h1 = mk.tree_sha256(tmp_path / "corpus", tmp_path / "corpus_synth")
    (tmp_path / "corpus/a.json").write_text("{ }")
    assert mk.tree_sha256(tmp_path / "corpus", tmp_path / "corpus_synth") != h1
    ok, _ = G._stamp_ok()
    assert ok, "현재 소스 트리 fixture 가 stamp 와 맞지 않음"
