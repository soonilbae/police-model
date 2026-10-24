# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLR2004, T201 — 한글 문자열은 의도, 수는 시험 값, print 는 음성 대조 증거
"""r5 수정 두 가지(파일럿 2차 점검, D2-0201): ① DRM 용기 엑셀은 encrypted(깨진 zip 은 그대로 conversion_error)
② 끝 열 한 칸이 거대 빈 표를 만들지 않음(빈 행·열 제외, 값은 그대로, 뺀 수는 quality).
진짜 rhwp 가 없는 기계에서는 건너뜀(엔진 시험 관례). 짝(음성 대조): 평범한 깨진 zip → conversion_error 유지."""

from __future__ import annotations

import io
import zipfile

import hwp2md_te_lib as L
import pytest
from test_hwp2md_te_convert import NE, _setup_extra, converted, oracle

pytestmark = pytest.mark.usefixtures("tool_installed")

DRM = b"\x9b DRMONE  This Document is protected by Fasoo DRM" + bytes(range(256)) * 4


def _run(tmp_path, synth, rhwp, data, name, **fake):
    env, c, d, cid, t = _setup_extra(tmp_path, synth, rhwp, data, name, mode="passthrough", **fake)
    art, recs, _ = converted(
        env, L.base_params(d, cid, near_empty_chars=NE, sample={"files": len(c.rows)})
    )
    return env, c, art, recs, t


def test_drm_container_is_encrypted_not_broken(tmp_path, synth, need_rhwp):
    env, c, art, recs, t = _run(tmp_path, synth, need_rhwp, DRM, "drm.xlsx")
    r = recs[t["id"]]
    print(f"DRM 흉내 → {r['triage']} {r.get('failure')}")
    assert r["triage"]["exclude_reason"] == "encrypted"
    assert r["failure"]["code"] == "DRM_PROTECTED" and r["md"] == ""
    assert "encrypted" in r["triage"]["flags"]
    others = {
        k: x["triage"] for k, x in recs.items() if k != t["id"] and x["triage"]["exclude_reason"]
    }
    assert not others
    assert oracle(art, c, env) == {}
    ms = L.measures(art)
    assert ms["hwp2md.documents_by_format"]["xlsx"]["encrypted"] == 1
    assert ms["hwp2md.documents_by_format"]["xlsx"]["conversion_error"] == 0


def test_plain_broken_zip_stays_conversion_error(tmp_path, synth, need_rhwp):
    """음성 대조: DRM 표지 없는 깨진 파일 → 지금처럼 conversion_error(BadZipFile) — 「암호」로 잘못 묶이지 않음."""
    env, c, art, recs, t = _run(
        tmp_path, synth, need_rhwp, b"PK\x03\x04 not really a zip" * 20, "broken.xlsx"
    )
    r = recs[t["id"]]
    print(f"깨진 zip → {r['triage']} {r.get('failure')}")
    assert r["triage"]["exclude_reason"] == "conversion_error"
    assert r["failure"]["code"] == "BadZipFile" and r["md"] == ""
    assert oracle(art, c, env) == {}


def test_info_not_called_for_openable_xlsx(tmp_path, synth, need_rhwp):
    """info 는 zip 을 못 연 XLSX·DOCX 에서만: 정상 XLSX 는 info 를 부르지 않음(부르면 가짜 엔진이 TE_INFO_CALLED 로 실패)."""
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, L.sparse_xlsx(3), "ok.xlsx", mode="info_fails"
    )
    art, recs, _ = converted(
        env, L.base_params(d, cid, near_empty_chars=NE, sample={"files": len(c.rows)})
    )
    r = recs[t["id"]]
    assert (
        r["triage"]["exclude_reason"] in (None, "near_empty") and "failure" not in r
    )  # 칸이 둘뿐이라 near_empty 는 가능
    # 짝: 같은 엔진에서 깨진 zip 은 info 를 불러(가짜가 실패) 암호가 아님 → 그대로 conversion_error(BadZipFile)
    env, c, d, cid, t = _setup_extra(
        tmp_path / "b", synth, need_rhwp, b"PK\x03\x04 broken" * 9, "b.xlsx", mode="info_fails"
    )
    _, recs, _ = converted(
        env, L.base_params(d, cid, near_empty_chars=NE, sample={"files": len(c.rows)})
    )
    assert recs[t["id"]]["failure"]["code"] == "BadZipFile"


def _far_col_xlsx() -> bytes:
    fx = L.fixtures_module()
    rows = [
        '<row r="1"><c r="B1"><v>11</v></c></row>',
        '<row r="3"><c r="C3" t="inlineStr"><is><t>가상 값</t></is></c></row>',
        '<row r="5"><c r="D5"><v>55</v></c><c r="XFD5"><v>99</v></c></row>',
    ]
    sheet = fx._sheet(rows, [])
    zin = zipfile.ZipFile(io.BytesIO(L.sparse_xlsx(2)))
    return fx.zip_bytes(
        [(n, sheet if n.endswith("sheet1.xml") else zin.read(n)) for n in zin.namelist()]
    )


def test_far_column_does_not_make_giant_grid(tmp_path, synth, need_rhwp):
    env, c, art, recs, t = _run(tmp_path, synth, need_rhwp, _far_col_xlsx(), "far.xlsx")
    r = recs[t["id"]]
    tb = r["tables"]
    print(
        f"먼 열 → tables={[(x['rows'], x['cols'], x['cells']) for x in tb]} md={len(r['md'])}자 q={ {k: v for k, v in r['quality'].items() if k.startswith('xlsx_')} }"
    )
    assert r["triage"]["exclude_reason"] is None
    assert len(tb) == 1
    # 값이 있는 행 {1,3,5} · 열 {B,C,D,XFD} = 3×4
    assert (tb[0]["rows"], tb[0]["cols"]) == (3, 4)
    for v in ("11", "가상 값", "55", "99"):
        assert v in r["md"], f"값 유실: {v}"
    assert len(r["md"]) < 2000
    p = (
        L.parse_table(r["md"][tb[0]["start_char"] : tb[0]["end_char"]])
        if "start_char" in tb[0]
        else None
    )
    if p:
        assert (p["rows"], p["cols"]) == (3, 4)
    q = r["quality"]
    # 원래 범위 B1:XFD5 = 5행 × 16383열 → 빈 행 2 · 빈 열 16383-4
    assert q["xlsx_empty_rows_dropped"] == 2
    assert q["xlsx_empty_cols_dropped"] == 16383 - 4
    assert q["cells_with_value"] == 4
    assert oracle(art, c, env) == {}


def test_dense_sheet_drops_nothing(tmp_path, synth, need_rhwp):
    """음성 대조: 빈 행·열이 없는 시트는 뺀 수 0(재지 않음이 아니라 0 으로 적힘)."""
    fx = L.fixtures_module()
    rows = [
        '<row r="1"><c r="A1"><v>1</v></c><c r="B1"><v>2</v></c></row>',
        '<row r="2"><c r="A2"><v>3</v></c><c r="B2"><v>4</v></c></row>',
    ]
    zin = zipfile.ZipFile(io.BytesIO(L.sparse_xlsx(2)))
    data = fx.zip_bytes(
        [
            (n, fx._sheet(rows, []) if n.endswith("sheet1.xml") else zin.read(n))
            for n in zin.namelist()
        ]
    )
    env, c, art, recs, t = _run(tmp_path, synth, need_rhwp, data, "dense.xlsx")
    q = recs[t["id"]]["quality"]
    assert q["xlsx_empty_rows_dropped"] == 0 and q["xlsx_empty_cols_dropped"] == 0
    assert (recs[t["id"]]["tables"][0]["rows"], recs[t["id"]]["tables"][0]["cols"]) == (2, 2)
    assert oracle(art, c, env) == {}
