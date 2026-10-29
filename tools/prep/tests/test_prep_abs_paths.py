# SPDX-License-Identifier: Apache-2.0
"""prep.no_absolute_paths — 문서 본문 속 경로 꼴 글은 통과, 설정·측정 파일의 경로 꼴과 이 기계 루트는 계속 잡음(전체 실행 2026-10-25 발견)."""

from __future__ import annotations

import io
from pathlib import Path

import zstandard
from pmodel_prep import checks


def _zst(text: str) -> bytes:
    buf = io.BytesIO()
    with zstandard.ZstdCompressor().stream_writer(buf, closefd=False) as w:
        w.write(text.encode())
    return buf.getvalue()


def _out(tmp: Path, doc: str, other: str = "ok: 1\n") -> Path:
    (tmp / "documents").mkdir()
    (tmp / "documents" / "shard_000000.jsonl.zst").write_bytes(_zst(doc))
    (tmp / "resolved_config.yaml").write_text(other, encoding="utf-8")
    return tmp


def test_path_like_text_in_document_body_is_not_flagged(tmp_path):
    d = _out(tmp_path, "개인정보 DB를 ‘/data/cust.dmp’라는 덤프 포맷 파일로 저장")
    assert checks._abs_problems(d, ["/DATA/police-model"]) == []


def test_machine_root_in_document_is_still_flagged(tmp_path):
    d = _out(tmp_path, "본문 /DATA/police-model/output/x")
    assert checks._abs_problems(d, ["/DATA/police-model"])


def test_path_like_in_non_document_file_is_still_flagged(tmp_path):
    d = _out(tmp_path, "깨끗한 본문", other="path: /home/knpu/x\n")
    assert any("resolved_config.yaml" in p for p in checks._abs_problems(d, ["/DATA/police-model"]))
