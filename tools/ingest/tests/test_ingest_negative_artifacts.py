# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품·무거운 모듈은 시험 안에서 늦게 import(수집만으로 실패하지 않게), print 는 음성 대조 출력 증거
"""산출물 음성 대조 — 완성 산출물의 **스크래치 사본**을 일부러 깨뜨려 (1) 독립 오라클 (2) 제품 postcheck
(3) manifest 재검증(verify_dir)이 잡는지 본다. 제품 코드는 고치지 않는다.

오라클 쪽 assert 가 실패하면 시험이 틀린 것이고, 제품 postcheck 쪽 assert 가 실패하면 제품 postcheck 의 빈틈이다.
"""

from __future__ import annotations

import shutil
import unicodedata

import ingest_golden_lib as G
import pytest
from pmodel_testing import artifacts as A

TABLE_DOC = "law:0100602026012300645:annex:별표:000000E"
STUB_DOC = "prec:361504"


@pytest.fixture()
def scratch(tmp_path, full_run):
    assert full_run["proc"].returncode == 0, full_run["proc"].stderr[-2000:]
    out = tmp_path / "out"
    shutil.copytree(full_run["out"], out)
    arts = G.find_artifacts(out)
    return {"out": out, "arts": arts, "corpus": full_run["corpus"]}


def _mutate_docs(art, fn):
    """documents/ 샤드의 문서를 고쳐 다시 쓴다(manifest 는 그대로 — 고친 뒤의 사본은 「다른 내용」이다)."""
    for sh in sorted((art / "documents").glob("shard_*.jsonl.zst")):
        rows = G.read_zst_rows(sh)
        G.write_zst_lines(sh, [fn(dict(r)) for r in rows])


def _text_and_raw(s, source):
    return G.one(s["arts"], f"{source}-text"), G.one(s["arts"], f"{source}-raw")


def _set_text(doc_id, f):
    def fn(r):
        if r["id"] == doc_id:
            r["text"] = f(r["text"])
        return r

    return fn


MUTATIONS = {
    "NFD 섞기": (
        "law",
        _set_text(TABLE_DOC, lambda t: unicodedata.normalize("NFD", t)),
        "text.nfc",
        ("nfc", "NFC"),
    ),
    "표 셀 줄바꿈": (
        "law",
        _set_text(TABLE_DOC, lambda t: t.replace("| 5급(상당) 공무원 |", "| 5급(상당)\n공무원 |")),
        "dialect.md_v1_syntax",
        ("dialect", "표", "table"),
    ),
    "#### 헤딩": (
        "law",
        _set_text(TABLE_DOC, lambda t: t + "\n\n#### 비고"),
        "dialect.md_v1_syntax",
        ("dialect", "헤딩", "heading"),
    ),
    "쪽 표식": (
        "law",
        _set_text(TABLE_DOC, lambda t: t + "\n\n<!-- page: 2 -->"),
        "dialect.md_v1_syntax",
        ("dialect", "<!--", "주석"),
    ),
    "빈 text": ("law", _set_text(TABLE_DOC, lambda t: ""), "text.nonempty", ("nonempty", "빈")),
    "render 판 지움": (
        "law",
        lambda r: {**r, "metadata": {k: v for k, v in r["metadata"].items() if k != "render"}},
        "metadata.render",
        ("render",),
    ),
    "식별 필드 지움": (
        "law",
        lambda r: {
            **r,
            "metadata": {
                **r["metadata"],
                "src": {k: v for k, v in r["metadata"]["src"].items() if k != "법령키"},
            },
        },
        "metadata.source_identity",
        ("source_identity", "법령키", "src"),
    ),
    "닫힌 목록 밖 exclude_reason": (
        "precedent",
        lambda r: (
            {
                **r,
                "metadata": {
                    **r["metadata"],
                    "triage": {
                        **r["metadata"].get("triage", {}),
                        "exclude_reason": "empty_body_header_only",
                    },
                },
            }
            if r["id"] == STUB_DOC
            else r
        ),
        "metadata.triage_if_present",
        ("triage", "exclude_reason"),
    ),
}


@pytest.mark.parametrize("name", list(MUTATIONS))
def test_oracle_catches(scratch, types_toml, name):
    source, fn, check, _ = MUTATIONS[name]
    text, _raw = _text_and_raw(scratch, source)
    _mutate_docs(text, fn)
    rep = A.check_text_jsonl(text, types_toml, id_fields=G.sources_toml()[source].get("id_fields"))
    print(f"[오라클/{name}] {A.failures(rep)}"[:400])
    assert rep[check], f"{name}: 오라클의 {check} 가 잡지 못함 — {A.failures(rep)}"


@pytest.mark.parametrize("name", list(MUTATIONS))
def test_product_postcheck_catches(scratch, name):
    source, fn, check, needles = MUTATIONS[name]
    text, raw = _text_and_raw(scratch, source)
    _mutate_docs(text, fn)
    how, probs = G.product_postcheck(
        "text", text, source=source, corpus=scratch["corpus"], raw_dir=raw
    )
    print(f"[제품({how})/{name}] {probs[:3]}"[:400])
    assert probs, f"{name}: 제품 postcheck({how}) 가 통과시킴"
    assert any(any(n in p for n in needles) for p in probs), (
        f"{name}: 제품 postcheck 가 다른 이유로만 실패 — {probs[:5]}"
    )


def test_shard_deleted_caught(scratch, types_toml):
    from pmodel_core import manifest as CM

    text, raw = _text_and_raw(scratch, "law")
    (text / "documents/shard_000000.jsonl.zst").unlink()
    rep = A.check_text_jsonl(text, types_toml)
    v = CM.verify_dir(text)
    how, probs = G.product_postcheck(
        "text", text, source="law", corpus=scratch["corpus"], raw_dir=raw
    )
    print(f"[샤드 지움] 오라클 {A.failures(rep)} / verify {v[:2]} / 제품 {probs[:2]}"[:500])
    assert rep["layout.documents_shards"], "오라클이 샤드 결손을 못 잡음"
    assert v, "verify_dir 가 샤드 결손을 못 잡음"
    assert probs, "제품 postcheck 가 샤드 결손을 통과시킴"


def test_manifest_content_id_tamper_caught(scratch):
    """manifest 의 content_id 를 바꾸면 spine verify_dir 와 도구 vendored verify_dir 가 둘 다 잡는다."""
    import importlib
    import json

    from pmodel_core import manifest as CM

    vendored_m = importlib.import_module("pmodel_ingest._vendor.manifest")
    text, _ = _text_and_raw(scratch, "law")
    mp = text / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["content_id"] = "merkle:sha256:" + "0" * 64
    mp.write_text(json.dumps(m), encoding="utf-8")
    a, b = CM.verify_dir(text), vendored_m.verify_dir(text)
    print(f"[content_id 변조] spine {a[:1]} / vendored {b[:1]}")
    assert a and b


def test_raw_row_removed_caught_by_postcheck(scratch, types_toml):
    """raw 행 하나를 지우면(입력 파일 ≠ 행) 제품 raw postcheck(ingest.census_closure)와 text 의 raw_file_ref 가 잡는다."""
    text, raw = _text_and_raw(scratch, "law")
    sh = raw / "index/shard_000000.jsonl.zst"
    rows = G.read_zst_rows(sh)
    G.write_zst_lines(sh, rows[1:])
    how, probs_raw = G.product_postcheck("raw", raw, source="law", corpus=scratch["corpus"])
    how2, probs_text = G.product_postcheck(
        "text", text, source="law", corpus=scratch["corpus"], raw_dir=raw
    )
    print(f"[raw 행 지움] raw {probs_raw[:2]} / text {probs_text[:2]}"[:500])
    assert probs_raw, "제품 raw postcheck 가 행 결손을 통과시킴(census_closure)"
    assert probs_text, "제품 text postcheck 가 없는 raw 행을 가리키는 문서를 통과시킴(raw_file_ref)"


def test_stub_kept_caught_by_triage_recheck(scratch):
    """스텁 남기기(본문 없는 산재 판결의 exclude_reason 을 지움): 골든이 잡고, 제품 postcheck 는 해시 불일치가 아니라
    **의미 검사** ingest.triage_recheck(출력만으로 triage 재계산)로 잡아야 한다(tool.toml 되돌림 1회차)."""
    text, raw = _text_and_raw(scratch, "precedent")
    _mutate_docs(
        text,
        lambda r: (
            {
                **r,
                "metadata": {
                    **r["metadata"],
                    "triage": {**r["metadata"].get("triage", {}), "exclude_reason": None},
                },
            }
            if r["id"] == STUB_DOC
            else r
        ),
    )
    docs = [d for d in A.read_documents(text) if d["id"] == STUB_DOC]
    exp = next(e for e in G.load_expected("precedent") if e["key"]["판례정보일련번호"] == 361504)
    golden = G.expectation_problems(docs, exp)
    how, probs = G.product_postcheck(
        "text", text, source="precedent", corpus=scratch["corpus"], raw_dir=raw
    )
    print(
        f"[스텁 남기기] 골든 {golden[:1]} / 제품 postcheck({how}) {[p for p in probs if 'triage' in p][:2]}"
    )
    assert golden
    assert any("triage_recheck" in p for p in probs), (
        f"제품 postcheck 가 의미 검사로 잡지 못함(해시만): {probs[:4]}"
    )


def test_raw_triage_tamper_caught_by_raw_triage_recheck(scratch):
    """raw 행의 정본 짝을 지움(PDF 쌍둥이를 canonical=true 로): 모양은 맞아 오라클은 통과하지만, 제품
    ingest.raw_triage_recheck 는 색인·이름으로 짝을 다시 계산해 잡아야 한다."""
    raw = G.one(scratch["arts"], "admrul-raw")
    sh = raw / "index/shard_000000.jsonl.zst"
    rows = G.read_zst_rows(sh)
    hit = 0
    for r in rows:
        if r["path"].endswith("166559621.pdf"):
            r["triage"] = {
                **r["triage"],
                "canonical": True,
                "canonical_of": None,
                "flags": [f for f in r["triage"]["flags"] if f != "noncanonical_twin"],
            }
            hit += 1
    assert hit == 1
    G.write_zst_lines(sh, rows)
    how, probs = G.product_postcheck("raw", raw, source="admrul", corpus=scratch["corpus"])
    print(f"[raw 짝 지움] 제품({how}) {[p for p in probs if 'triage' in p][:2]}")
    assert any("raw_triage_recheck" in p for p in probs), (
        f"제품 postcheck 가 짝 결손을 의미 검사로 잡지 못함: {probs[:4]}"
    )


WS_MUTATIONS = {
    "끝 공백 두 칸(강제 줄바꿈)": lambda t: t.replace(
        "사무총장이 정한다.", "사무총장이  \n정한다.", 1
    ),
    "목록 밖 줄머리 공백 4칸(들여쓰기 코드)": lambda t: t.replace(
        "\n\n이 규칙은 「선거관리위원회법」", "\n\n    이 규칙은 「선거관리위원회법」", 1
    ),
    "끝 빈 줄": lambda t: t + "\n",
}


@pytest.mark.parametrize("name", list(WS_MUTATIONS))
def test_whitespace_rule_caught(scratch, name):
    text, raw = _text_and_raw(scratch, "law")
    main = "law:0100602026012300645"
    _mutate_docs(text, _set_text(main, WS_MUTATIONS[name]))
    doc = next(d for d in A.read_documents(text) if d["id"] == main)
    mine = G.generic_problems(doc, source="law")
    how, probs = G.product_postcheck(
        "text", text, source="law", corpus=scratch["corpus"], raw_dir=raw
    )
    print(f"[공백/{name}] 오라클 {mine[:1]} / 제품 {[p for p in probs if 'whitespace' in p][:1]}")
    assert mine, f"{name}: 오라클이 못 잡음"
    assert any("whitespace_rule" in p for p in probs), (
        f"{name}: 제품 ingest.whitespace_rule 이 못 잡음 — {probs[:4]}"
    )
