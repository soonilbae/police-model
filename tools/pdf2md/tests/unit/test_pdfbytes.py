# SPDX-License-Identifier: Apache-2.0
"""pdfbytes.precheck_bytes 단위 시험(묶음 A 자기 시험 — 계약·음성 대조는 test-engineer 의 tests/test_*)."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest
from pmodel_pdf2md.pdfbytes import encrypt_filter, precheck_bytes

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "make_pdfs.py"


@pytest.fixture(scope="module")
def fx(tmp_path_factory) -> dict[str, Path]:
    spec = importlib.util.spec_from_file_location("pdf2md_make_pdfs_unit", FIX)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    d = tmp_path_factory.mktemp("fx_bytes")
    out = {}
    for name, (data, exp) in mod.build_all().items():
        p = d / exp["file"]
        p.write_bytes(data)
        out[name] = p
    return out


def test_empty_and_not_pdf(tmp_path: Path, fx: dict[str, Path]) -> None:
    assert precheck_bytes(fx["empty_file"]).failure_code == "empty_file"
    v = precheck_bytes(fx["html_as_pdf"])
    assert (v.failure_code, v.detail) == ("not_pdf", "html")
    p = tmp_path / "ad.pdf"
    p.write_bytes(b"\x00\x05\x16\x07" + b"\x00" * 200)
    assert precheck_bytes(p).detail == "appledouble"
    p.write_bytes(b"GIF89a....")
    assert precheck_bytes(p).detail == "magic"


def test_leading_junk_within_header_window(tmp_path: Path) -> None:
    p = tmp_path / "j.pdf"
    p.write_bytes(b"junk\r\n%PDF-1.4\n%%EOF\n")
    assert precheck_bytes(p).failure_code is None


def test_encrypt_filter_is_a_hint_not_a_verdict(fx: dict[str, Path]) -> None:
    # 계약 판 1.2 §3.1: 바이트로는 암호를 판정하지 않음 — 처리기 이름만 표지로
    v = precheck_bytes(fx["drm"])
    assert v.failure_code is None and v.encrypt_filter == "HLSW:TYP6"
    assert precheck_bytes(fx["encrypted_owneronly"]).encrypt_filter == "Standard"
    assert precheck_bytes(fx["two_column"]).encrypt_filter is None


def test_encrypt_filter_reads_the_referenced_dict_not_stream_filters() -> None:
    buf = (
        b"%PDF-1.7\n5 0 obj\n<< /Length 3 /Filter /FlateDecode >>\nstream\nabc\nendstream\nendobj\n"
        b"9 0 obj\n<< /Filter /Adobe.APS /V 2 >>\nendobj\ntrailer\n<< /Encrypt 9 0 R >>\n"
    )
    assert encrypt_filter(buf) == "Adobe.APS"
    assert (
        encrypt_filter(b"%PDF-1.7 trailer << /Encrypt << /Filter /Standard /R 3 >> >>")
        == "Standard"
    )
    assert encrypt_filter(b"%PDF-1.7 trailer << /Encrypt 3 0 R >>") == "?"  # 가리키는 객체 없음
    assert (
        encrypt_filter(b"%PDF-1.7 << /Encrypt 3 0 R >> 3 0 obj << /Filter /HLSW#3ATYP6 >> endobj")
        == "HLSW:TYP6"
    )


def test_count_zero_only_for_page_tree(tmp_path: Path, fx: dict[str, Path]) -> None:
    assert precheck_bytes(fx["zero_pages"]).count_zero is True
    assert precheck_bytes(fx["two_column"]).count_zero is False
    p = tmp_path / "outline.pdf"
    p.write_bytes(
        b"%PDF-1.7\n1 0 obj << /Type /Outlines /Count 0 >> endobj\n"
        + b" " * 600
        + b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
    )
    assert precheck_bytes(p).count_zero is False


def test_unreadable_file_is_that_files_failure(tmp_path: Path) -> None:
    """권한 000 등 읽을 수 없는 파일 — 실행 전체를 세우지 않고 그 파일의 open_failed(감사 PD44)."""
    p = tmp_path / "locked.pdf"
    p.write_bytes(b"%PDF-1.7\n%%EOF\n")
    p.chmod(0)
    try:
        if os.access(p, os.R_OK):
            pytest.skip("이 계정은 권한 000 파일도 읽음(root)")
        v = precheck_bytes(p)
        assert v.failure_code == "open_failed" and "PermissionError" in (v.detail or "")
    finally:
        p.chmod(0o644)
