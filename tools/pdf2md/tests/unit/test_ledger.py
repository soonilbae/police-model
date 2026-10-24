# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N803, N806 — 쪽(L)·엔진 쪽(E) 한 글자 이름
"""ledger — 장부와 보존식 ①~③(음성 대조 포함)."""

from __future__ import annotations

from pmodel_pdf2md import ledger as LG


def _rec(reason=None, code=None, pt=None, kept=0, excl=()):
    r = {
        "triage": {"exclude_reason": reason},
        "pages_total": pt,
        "page_map": [{}] * kept,
        "pages_excluded": [{"page": p, "reason": x} for p, x in excl],
    }
    if code:
        r["failure"] = {"code": code}
    return r


RECS = [
    _rec(pt=3, kept=2, excl=[(2, "scan_image")]),
    _rec("ocr_only", pt=2, excl=[(1, "scan_image"), (2, "ocr_only_file")]),
    _rec("encrypted", "drm:HLSW:TYP6"),
    _rec("conversion_error", "engine_error:crash"),
]


def test_build_and_close():
    lg = LG.build(
        RECS,
        rows_in=10,
        rows_not_routed=4,
        files_selected=6,
        files_sampled_out=1,
        files_limited_out=1,
        pages_blank=1,
    )
    assert lg["files_converted"] == 1 and lg["files_failed"] == {"drm": 1, "engine_error": 1}
    assert lg["files_pages_unknown"] == 2  # 쪽 수를 모르는 레코드는 0 쪽이 아니라 따로 셈
    assert (
        lg["pages_total"] == 5
        and lg["pages_kept"] == 2
        and lg["pages_excluded"] == {"ocr_only_file": 1, "scan_image": 2}
    )
    assert LG.closure_problems(lg, len(RECS)) == []


def test_closure_negative():
    lg = LG.build(
        RECS,
        rows_in=10,
        rows_not_routed=4,
        files_selected=6,
        files_sampled_out=1,
        files_limited_out=1,
        pages_blank=1,
    )
    bad = dict(lg, rows_in=11)
    assert any(p.startswith("①") for p in LG.closure_problems(bad, len(RECS)))
    bad = dict(lg, pages_kept=3)
    assert any(p.startswith("③") for p in LG.closure_problems(bad, len(RECS)))
    assert any(p.startswith("②") for p in LG.closure_problems(lg, len(RECS) + 1))
