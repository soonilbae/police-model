# SPDX-License-Identifier: Apache-2.0
"""경계 입력 시험 — 실제 레코드를 고친 사본(fixtures/corpus_synth)으로 스텁·CDATA·산출 0 원천을 지나게 한다.

- 126바이트 스텁(v1 판례 27.9% 사고)과 같은 문구 77바이트 판: 크기가 아니라 **내용**으로 response_stub(ingest.md §5).
- CDATA 로 감싼 조문: 안의 글자가 사라지면 v1 「태그 제거 정규식이 CDATA 를 못 다뤄 16배 과소계상」과 같은 사고.
- 산출 0 원천(법령 디렉터리에 스텁만): 문서 0 인 text_jsonl 을 「성공」으로 내면 안 됨(no_documents, exit 1).
"""

from __future__ import annotations

import ingest_golden_lib as G
import pytest
from pmodel_testing import artifacts as A
from pmodel_testing import dialect

SYN = {e["path"]: e for e in G.load_expected("synth")}


@pytest.fixture(scope="module")
def synth_run(tmp_path_factory, fixture_corpus):
    base = tmp_path_factory.mktemp("synth")
    corpus = G.overlay_corpus(base / "corpus", fixture_corpus, G.FIXTURES / "corpus_synth")
    r = G.run_register(corpus, base / "out", base / "work")
    return {"proc": r, "out": base / "out", "corpus": corpus}


def _law(synth_run):
    r = synth_run["proc"]
    arts = G.find_artifacts(synth_run["out"])
    assert "law-raw" in arts, f"law-raw 산출물 없음(종료코드 {r.returncode})\n{r.stderr[-2500:]}"
    return arts


@pytest.mark.parametrize("path", [p for p, e in SYN.items() if e["kind"] == "stub"])
def test_stub_flagged_by_content(synth_run, path):
    arts = _law(synth_run)
    rows = {r["path"]: r for r in A.read_index(G.one(arts, "law-raw"))}
    r = rows.get(path)
    assert r is not None, (
        f"스텁 파일이 raw 행으로 등록되지 않음(입력 파일 = 행, ingest.census_closure): {path}"
    )
    tri = r.get("triage") or {}
    assert (
        "response_stub" in (tri.get("flags") or []) and tri.get("exclude_reason") == "response_stub"
    ), f"{SYN[path]['why']}\n실제 triage={tri}"
    if "law-text" in arts:
        # 계약 v2: 스텁은 문서가 되지 않는다(text_jsonl exclude_reason 닫힌 목록에 response_stub 없음) — 제외 표시가 붙어도 문서가 있으면 실패
        docs = [
            d["id"]
            for d in A.read_documents(G.one(arts, "law-text"))
            if (d.get("metadata") or {}).get("raw_file_id") == r["id"]
        ]
        assert not docs, f"스텁 파일에서 문서가 나옴: {docs}"


def test_stub_counted_in_measures(synth_run):
    arts = _law(synth_run)
    ms = G.measures(G.one(arts, "law-raw"))
    got = (ms.get("ingest.raw_exclude_reason_counts") or {}).get("response_stub")
    assert got == 2, f"raw_exclude_reason_counts.response_stub 기대 2, 실제 {got!r}"


def test_cdata_content_survives(synth_run):
    arts = _law(synth_run)
    assert "law-text" in arts, synth_run["proc"].stderr[-2500:]
    e = next(e for e in SYN.values() if e["kind"] == "cdata")
    docs = [
        d for d in A.read_documents(G.one(arts, "law-text")) if d["id"] == "law:0065951981072900226"
    ]
    assert docs, "CDATA 사본 법령의 main 문서가 없음"
    d = docs[0]
    assert not ((d.get("metadata") or {}).get("triage") or {}).get("exclude_reason"), (
        "CDATA 레코드가 제외됨"
    )
    assert e["inner"] in d["text"], f"{e['why']}\n본문: {d['text'][:400]!r}"


def test_cdata_markers_not_in_text(synth_run):
    """ingest.md §4.1 정규화 1: CDATA 표지만 지우고 안의 내용은 둔다(text·metadata 모두). 지운 수는 measure."""
    arts = _law(synth_run)
    d = next(
        d for d in A.read_documents(G.one(arts, "law-text")) if d["id"] == "law:0065951981072900226"
    )
    assert "<![CDATA[" not in d["text"] and "]]>" not in d["text"], d["text"][:300]
    meta = str(d.get("metadata"))
    assert "<![CDATA[" not in meta and "]]>" not in meta, "metadata 에 CDATA 표지가 남음"
    ms = G.measures(G.one(arts, "law-text"))
    assert (
        isinstance(ms.get("ingest.cdata_markers_removed"), int)
        and ms["ingest.cdata_markers_removed"] >= 1
    ), f"cdata_markers_removed 기대 ≥ 1, 실제 {ms.get('ingest.cdata_markers_removed')!r}"


def test_nfd_unindexed_attachment(synth_run):
    e = next(e for e in SYN.values() if e["kind"] == "nfd_unindexed")
    arts = G.find_artifacts(synth_run["out"])
    assert "admrul-raw" in arts, synth_run["proc"].stderr[-2000:]
    rows = {r["path"]: r for r in A.read_index(G.one(arts, "admrul-raw"))}
    r = rows.get(e["path"])
    assert r is not None, (
        f"{e['why']}\nNFC path 행 없음. NFD 로 남은 행: {[p for p in rows if p != __import__('unicodedata').normalize('NFC', p)]}"
    )
    tri = r.get("triage") or {}
    probs = []
    if r.get("id") != f"raw:{e['path']}":
        probs.append(f"id {r.get('id')!r}")
    if r.get("path_on_disk") != e["path_on_disk"]:
        probs.append(f"path_on_disk 기대 NFD 실제 이름, 실제 {r.get('path_on_disk')!r}")
    if "unindexed" not in (tri.get("flags") or []):
        probs.append(f"flag unindexed 없음: {tri.get('flags')}")
    if r.get("attached_to") != []:
        probs.append(f"attached_to {r.get('attached_to')}")
    if r.get("magic") != "ole" or r.get("format") != "hwp":
        probs.append(f"magic/format {r.get('magic')}/{r.get('format')}")
    ms = G.measures(G.one(arts, "admrul-raw"))
    if ms.get("ingest.attach_unindexed_files") != 1:
        probs.append(
            f"attach_unindexed_files 기대 1, 실제 {ms.get('ingest.attach_unindexed_files')!r}"
        )
    assert not probs, e["why"] + "\n" + "\n".join(probs)


def test_nfd_row_passes_oracle(synth_run, types_toml):
    """path(NFC)·path_on_disk(NFD)로 entry.path_relative_nfc 와 entry.files_exist_size_match 가 함께 성립."""
    arts = G.find_artifacts(synth_run["out"])
    rep = A.check_raw_files(
        G.one(arts, "admrul-raw"), types_toml, corpus_dir=synth_run["corpus"], source_key="admrul"
    )
    assert not A.failures(rep), A.failures(rep)


def test_zero_document_source_is_not_published(tmp_path, fixture_corpus):
    """법령 디렉터리에 스텁 둘만 → 문서 0. text_jsonl 완성본(manifest)이 없어야 하고 종료코드 ≠ 0(no_documents=1).
    raw_files 는 먼저 확정되므로 남아도 됨(ingest.md §2.2)."""
    corpus = G.overlay_corpus(
        tmp_path / "corpus", fixture_corpus, drop=("lawcorpus/data/raw/*.json",)
    )
    for p in ("003000_1.json", "004000_1.json"):
        (corpus / "lawcorpus/data/raw" / p).write_bytes(
            (G.FIXTURES / "corpus_synth/lawcorpus/data/raw" / p).read_bytes()
        )
    r = G.run_register(corpus, tmp_path / "out", tmp_path / "work")
    arts = G.find_artifacts(tmp_path / "out")
    texts = [A.read_documents(p) for p in arts.get("law-text", [])]
    assert r.returncode in (1, 2), f"문서 0 원천인데 종료코드 {r.returncode}\n{r.stderr[-1500:]}"
    assert not texts, f"문서 0 원천의 law-text 완성본이 생김(문서 수 {[len(t) for t in texts]})"
    # 모두 스텁이면 precheck 의 input_schema_mismatch(2)도, 실행 뒤 no_documents(1)도 선언과 맞음 — 어느 쪽이든 선언된 오류 이름으로 말해야 함
    msg = r.stdout + r.stderr
    assert any(k in msg for k in ("no_documents", "input_schema_mismatch")), (
        f"선언된 오류 이름이 메시지에 없음\n{msg[-1500:]}"
    )


def test_stub_at_sort_edge_does_not_stop_source(tmp_path, fixture_corpus):
    """정렬 맨 끝 파일이 스텁이어도 법령 원천 전체가 멈추지 않고, 그 파일은 response_stub 로 표시된다."""
    e = next(e for e in SYN.values() if e["kind"] == "stub_edge")
    corpus = G.overlay_corpus(tmp_path / "corpus", fixture_corpus)
    stub = (G.FIXTURES / "corpus_synth/lawcorpus/data/raw/003000_1.json").read_bytes()
    (corpus / e["path"]).write_bytes(stub)
    r = G.run_register(corpus, tmp_path / "out", tmp_path / "work")
    arts = G.find_artifacts(tmp_path / "out")
    assert "law-text" in arts, f"{e['why']}\n종료코드 {r.returncode}\n{r.stderr[-1500:]}"
    rows = {x["path"]: x for x in A.read_index(G.one(arts, "law-raw"))}
    assert (rows.get(e["path"]) or {}).get("triage", {}).get("exclude_reason") == "response_stub"


def test_box_table_rows_not_folded(synth_run):
    """계약 v2 §4.1 괘선 표 조건 2: 칸이 모두 찬 여러 줄 = 여러 행(셀 안 줄 잇기 없음), 빈 칸이 섞이면 코드 블록 fallback."""
    e = next(e for e in SYN.values() if e["kind"] == "wrap_table")
    arts = _law(synth_run)
    assert "law-text" in arts, synth_run["proc"].stderr[-2000:]
    d = next((d for d in A.read_documents(G.one(arts, "law-text")) if d["id"] == e["doc_id"]), None)
    assert d is not None, f"{e['doc_id']} 문서 없음"
    t = d["text"]
    norm = [[" ".join(c.split()) for c in r] for r in e["gfm_rows"]]
    tables = [[[" ".join(c.split()) for c in r] for r in tb] for tb in dialect.gfm_tables(t)]
    probs = []
    if norm not in tables:
        probs.append(f"(A) GFM 3행 {e['gfm_rows']} 이 없음 — 실제 표 {dialect.gfm_tables(t)}")
    for f in e["not_contains"]:
        if f in t:
            probs.append(f"(A) 셀 안 줄 잇기 흔적 {f!r}")
    if any("절삭기" in c for tb in dialect.gfm_tables(t) for r in tb for c in r):
        probs.append(
            "(B) 빈 칸이 섞인 여러 줄 행이 GFM 으로 바뀜(ambiguous_rows fallback 이어야 함)"
        )
    blocks = dialect.code_blocks(t)
    if not any(all(ln in cb.split("\n") for ln in e["fallback_lines"]) for cb in blocks):
        probs.append(f"(B) fallback 코드 블록에 원문 줄이 그대로 없음: {blocks}")
    for cb in blocks:
        if any(not ln.strip() for ln in cb.split("\n")):
            probs.append("(B) fallback 코드 블록 안 빈 줄")
    ms = G.measures(G.one(arts, "law-text"))
    fb = ms.get("ingest.render_table_fallback_by_reason") or {}
    if not fb.get("ambiguous_rows"):
        probs.append(f"render_table_fallback_by_reason.ambiguous_rows 가 0·없음: {fb}")
    assert not probs, e["why"] + "\n" + "\n".join(probs)
