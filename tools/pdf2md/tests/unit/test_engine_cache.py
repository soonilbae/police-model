# SPDX-License-Identifier: Apache-2.0
"""엔진 결과 캐시 단위 시험 — 키에 드는 것·안 드는 것, 원자적 쓰기·변조 감지(계약 §3.3.6, v1 I1·I2)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from pmodel_pdf2md import model
from pmodel_pdf2md.engine import cache as C
from pmodel_pdf2md.model import EngineBlock, EngineEvents, EnginePage, EngineResult

BASE = dict(
    file_sha256="a" * 64,
    pages=[3, 1, 2],
    engine="mineru",
    versions={
        "mineru": "4.0.11",
        "docvortex": "0.5.12",
        "mineru_vl_utils": "2.0.5",
        "vllm": "0.28.0",
        "torch": "2.13.0",
        "pypdfium2": "5.14.0",
    },
    weights_lock_sha256="b" * 64,
    tier="flash",
    seed=0,
)


def _res() -> EngineResult:
    return EngineResult(
        engine="mineru",
        tier="flash",
        pages=[
            EnginePage(
                page=1,
                width_pt=595,
                height_pt=842,
                blocks=[
                    EngineBlock(
                        type="text",
                        index=0,
                        bbox=(0.1, 0.1, 0.9, 0.2),
                        content="본문",
                        inline_equations=[(0, 1)],
                    )
                ],
            )
        ],
        events=EngineEvents(dropped_blocks={1: 2}, post_ocr=None),
        versions=BASE["versions"],
    )


def test_key_depends_only_on_result_inputs() -> None:
    k = C.cache_key(**BASE)
    assert C.cache_key(**dict(BASE, pages=[1, 2, 3])) == k  # 쪽은 정렬해 넣음
    for change in (
        dict(tier="standard"),
        dict(seed=1),
        dict(file_sha256="c" * 64),
        dict(pages=[1, 2]),
        dict(engine="fake"),
        dict(weights_lock_sha256=None),
        dict(versions={**BASE["versions"], "docvortex": "0.5.16"}),
    ):
        assert C.cache_key(**dict(BASE, **change)) != k, change
    comp = C.key_components(**BASE)
    assert "contract_version" not in comp and "merge" not in str(
        comp
    )  # 병합 규칙을 바꿔도 적중(v1 I2)
    assert comp["ocr_mode"] == "txt" and comp["image_analysis"] is False


def test_empty_value_kept_as_null() -> None:
    """빈 값은 키에서 빼지 않고 null(v1 I1): 판 하나가 None 인 것과 그 키가 없는 것은 다른 키."""
    v = dict(BASE["versions"], vllm=None)
    w = {k: x for k, x in BASE["versions"].items() if k != "vllm"}
    assert C.cache_key(**dict(BASE, versions=v)) != C.cache_key(**dict(BASE, versions=w))
    assert C.key_components(**dict(BASE, versions=v))["engine_versions"]["vllm"] is None


def test_roundtrip_and_corruption(tmp_path: Path) -> None:
    c = C.EngineCache(tmp_path / "cache")
    k = C.cache_key(**BASE)
    assert c.get(k) is None
    c.put(k, _res())
    got = c.get(k)
    assert got is not None and got.to_dict() == _res().to_dict()
    blob = next((tmp_path / "cache").rglob("*.json.zst"))
    assert blob.parent.name == k[:2]
    assert not list((tmp_path / "cache").rglob("*.tmp"))
    blob.write_bytes(blob.read_bytes()[:-1] + b"\x00")
    assert c.get(k) is None and c.corrupt == 1
    assert c.stats()["hits"] == 1


def test_disabled_by_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(C.NO_CACHE_ENV, "1")
    c = C.EngineCache(tmp_path / "cache")
    c.put("k", _res())
    assert not c.enabled and c.get("k") is None and not (tmp_path / "cache").exists()
    assert not C.EngineCache(None).enabled


def test_block_type_table_single_source() -> None:
    """워커의 KNOWN(엔진 환경에서 단독으로 돌아 import 못 함) = model.ENGINE_BLOCK_TYPES(정본 — 감사 PD49)."""
    spec = importlib.util.spec_from_file_location(
        "pdf2md_worker_unit", Path(model.__file__).parent / "engine" / "worker.py"
    )
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    assert set(model.ENGINE_BLOCK_TYPES) == w.KNOWN
    # 표 본문이 문자열이 아니어도 글은 남음(감사 PD43)
    blk = {
        "type": "table",
        "index": 2,
        "bbox": [0, 0, 1, 1],
        "content": [
            {
                "type": "table_body",
                "index": 2,
                "bbox": [0, 0, 1, 1],
                "content": [{"type": "text", "content": "칸 글자"}],
            }
        ],
    }
    out = w.flatten(blk)
    assert out[0]["type"] == "table" and out[0]["html"] is None and out[0]["content"] == "칸 글자"
    blk["content"][0]["content"] = {"html": "<table><tr><td>가</td></tr></table>"}
    assert w.flatten(blk)[0]["html"].startswith("<table>")
    blk["content"][0]["content"] = {"cells": [{"text": "나"}]}
    assert w.flatten(blk)[0]["content"] == "나"
