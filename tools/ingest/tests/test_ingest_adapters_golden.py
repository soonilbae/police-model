# SPDX-License-Identifier: Apache-2.0
"""어댑터 층 골든 시험 — 원천 레코드 하나 → 문서(들) 의 본문 모양을 손으로 도출한 기대값과 대조.

어댑터는 순수 함수라 CLI 없이 먼저 확인할 수 있다. 다만 metadata(꼬리표·render·triage)는 register 가 조립하므로
여기서는 본문(text)·제외 사유·식별 필드만 본다 — metadata 기대값은 CLI 골든(test_ingest_cli_golden.py)이 본다.
어댑터 함수 모양(인자·반환형)은 tool-builder 의 현재 판을 따른다: 반환이 목록이면 레코드 하나의 여러 문서.
"""

from __future__ import annotations

import importlib
import json

import ingest_golden_lib as G
import pyarrow.parquet as pq
import pytest


def _norm(o) -> dict:
    get = (
        (lambda k, d=None: o.get(k, d))
        if isinstance(o, dict)
        else (lambda k, d=None: getattr(o, k, d))
    )
    meta = get("metadata") or {}
    src = get("src") or meta.get("src") or {}
    return {
        "id": get("id"),
        "text": get("text"),
        "src": src,
        "exclude_reason": get("exclude_reason"),
        "doc_kind": get("doc_kind"),
    }


def _render(source: str, record):
    mod = importlib.import_module(f"pmodel_ingest.adapters.{source}")
    out = mod.render(record)
    return [_norm(x) for x in (out if isinstance(out, (list, tuple)) else [out])]


def _records(corpus, source):
    if source == "law":
        for f in sorted((corpus / "lawcorpus/data/raw").glob("*.json")):
            yield json.loads(f.read_text(encoding="utf-8"))
    elif source == "precedent":
        for f in sorted((corpus / "lawcorpus/hf_joonhok/data").glob("*.parquet")):
            yield from pq.read_table(f).to_pylist()
    else:
        for f in sorted((corpus / "lawcorpus/admrul/raw").glob("*.json")):
            yield json.loads(f.read_text(encoding="utf-8"))


def _cases():
    for src in G.SOURCES:
        for e in G.load_expected(src):
            yield pytest.param(src, e, id=f"{src}-{'-'.join(map(str, G.exp_key(e)))}")


@pytest.fixture(scope="module")
def rendered(fixture_corpus):
    out = {}
    for src in G.SOURCES:
        docs = []
        for rec in _records(fixture_corpus, src):
            docs += _render(src, rec)
        out[src] = G.group_docs(docs, src)
    return out


@pytest.mark.parametrize("source, exp", list(_cases()))
def test_adapter_golden(rendered, source, exp):
    docs = rendered[source].get(G.exp_key(exp), [])
    probs = G.expectation_problems(docs, exp, with_metadata=False)
    for d in docs:
        if not d["exclude_reason"] or d["text"]:
            probs += [f"[{d['id']}] {x}" for x in G.generic_problems(d, source=source)]
    assert not probs, f"{exp['why']}\n" + "\n".join(probs)


@pytest.mark.parametrize("source", G.SOURCES)
def test_adapter_is_deterministic(fixture_corpus, source):
    """같은 레코드 두 번 → 같은 id·text(시각·난수·순서 의존 없음)."""
    a = [
        (_d["id"], _d["text"])
        for r in _records(fixture_corpus, source)
        for _d in _render(source, r)
    ]
    b = [
        (_d["id"], _d["text"])
        for r in _records(fixture_corpus, source)
        for _d in _render(source, r)
    ]
    assert a == b


@pytest.mark.parametrize("source", G.SOURCES)
def test_adapter_ids_unique_and_keyed(rendered, source):
    ids = [d["id"] for g in rendered[source].values() for d in g]
    assert len(ids) == len(set(ids)), f"문서 id 중복: {[i for i in ids if ids.count(i) > 1]}"
    assert None not in rendered[source], "식별 필드(metadata.src)가 없는 문서가 있음"
