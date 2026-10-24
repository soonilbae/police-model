# SPDX-License-Identifier: Apache-2.0
"""textlayer 단위 시험 — 열기 판정 순서·자르기 상자·보이지 않는 글자·좌표 틀(묶음 A 자기 시험)."""

from __future__ import annotations

import importlib.util
import re
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from pmodel_pdf2md import textlayer
from pmodel_pdf2md.textlayer import _Frame

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "make_pdfs.py"
WS = re.compile(r"\s+")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> dict[str, tuple[Path, dict]]:
    spec = importlib.util.spec_from_file_location("pdf2md_make_pdfs_unit", FIX)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    d = tmp_path_factory.mktemp("fx_layer")
    out = {}
    for name, (data, exp) in mod.build_all().items():
        p = d / exp["file"]
        p.write_bytes(data)
        out[name] = (p, exp)
    return out


# 계약 판 1.3(D2-0183 ③): 바이트 쪽 트리 /Count 가 0 이하(음수 포함)면 zero_pages·pages_total null — EXPECT 가 판 1.2 기준이면 여기 값
CONTRACT_1_3 = {"count_negative": ("zero_pages", None)}
OPEN_CASES = [
    "empty_file",
    "html_as_pdf",
    "zero_pages",
    "truncated",
    "drm",
    "encrypted_userpw",
    "count_negative",
    "encrypted_owneronly",
    "dead_encrypt",
    "two_column",
]


def test_open_document_matches_expect(built: dict) -> None:
    for name in OPEN_CASES:
        p, exp = built[name]
        d = textlayer.open_document(p)
        want = CONTRACT_1_3.get(name, (exp["failure_code"], exp["pages_total"]))
        assert (d.failure_code, d.pages_total) == want, name
    assert textlayer.open_document(built["encrypted_owneronly"][0]).encrypted_standard is True
    assert (
        textlayer.open_document(built["dead_encrypt"][0]).encrypted_standard is False
    )  # 바이트 /Encrypt 거짓 양성


def test_open_reason_does_not_depend_on_order(built: dict) -> None:
    """pdfium 오류 코드가 앞 파일 값을 남겨도 사유가 같아야 함(계약 §2.2.1 ※)."""
    names = ["zero_pages", "drm", "truncated", "encrypted_userpw", "two_column"]
    first = {n: textlayer.open_document(built[n][0]).failure_code for n in names}
    for order in (
        names[::-1],
        names[1:] + names[:1],
        ["drm", "zero_pages", "drm", "truncated", "drm"],
    ):
        for n in order:
            assert textlayer.open_document(built[n][0]).failure_code == first[n], (order, n)


def test_chars_equal_pdfium_bounded_text(built: dict) -> None:
    for name in ("two_column", "parts", "crop_outside", "space_glyph", "invisible_text"):
        p, _ = built[name]
        doc = pdfium.PdfDocument(str(p))
        for layer in textlayer.read_pages(p):
            pg = doc[layer.page - 1]
            tp = pg.get_textpage()
            bounded = tp.get_text_bounded(*pg.get_cropbox())
            tp.close()
            assert Counter(WS.sub("", layer.text.replace("\x00", ""))) == Counter(
                WS.sub("", bounded)
            ), name
            n = len(layer.text)
            assert all(
                len(x) == n
                for x in (
                    layer.boxes,
                    layer.sizes,
                    layer.visible,
                    layer.generated,
                    layer.lines,
                    layer.objs,
                )
            ), name
            assert all(
                0 <= v <= 1
                for b, g in zip(layer.boxes, layer.generated, strict=True)
                if not g
                for v in b
            )
        doc.close()


def test_crop_box_outside_text_dropped(built: dict) -> None:
    p, exp = built["crop_outside"]
    text = WS.sub("", textlayer.read_pages(p)[0].text)
    for s in exp["outside_crop"]:
        assert WS.sub("", s) not in text
    for s in exp["pages"]["kept"]["1"]["body"]:
        assert WS.sub("", s) in text


def test_invisible_chars_flagged(built: dict) -> None:
    p, exp = built["invisible_text"]
    layer = textlayer.read_pages(p)[0]
    hidden = "".join(
        c
        for c, v, g in zip(layer.text, layer.visible, layer.generated, strict=True)
        if not v and not g
    )
    assert WS.sub("", hidden) == exp["hidden"][0]
    assert layer.metrics["inv"] >= 1
    # 보이는 제목 한 벌 + 숨긴 사본 한 벌 → 보이는 글에는 한 벌만
    assert WS.sub("", layer.text).count(exp["hidden"][0]) == 2
    assert WS.sub("", layer.visible_text()).count(exp["hidden"][0]) == 1


def test_chars_false_skips_boxes_only(built: dict) -> None:
    p, _ = built["two_column"]
    a = textlayer.read_pages(p, [1])[0]
    b = textlayer.read_pages(p, [1], chars=False)[0]
    assert (
        (a.text, a.visible, a.metrics) == (b.text, b.visible, b.metrics)
        and b.boxes == []
        and b.sizes == []
    )


def test_unloadable_page_is_e_not_crash(built: dict) -> None:
    """쪽 트리가 쪽을 주지 못함(「Failed to load page」) — 실행을 세우지 않고 그 쪽만 E."""
    p, exp = built["pages_missing"]
    layers = textlayer.read_pages(p)
    assert [x.page for x in layers] == list(range(1, len(layers) + 1)) and all(
        x.error for x in layers
    )
    assert textlayer.open_document(p).pages_total == len(layers)


def test_page_out_of_range(built: dict) -> None:
    with pytest.raises(ValueError):
        textlayer.read_pages(built["two_column"][0], [3])


class _FakePage:
    def __init__(self, rot: int):
        self.rot = rot

    def get_cropbox(self):
        return (10.0, 20.0, 110.0, 220.0)  # 너비 100, 높이 200

    def get_rotation(self):
        return self.rot


@pytest.mark.parametrize(
    ("rot", "want"),
    [
        (0, (0.0, 0.0, 0.1, 0.05)),
        (90, (0.95, 0.0, 1.0, 0.1)),
        (180, (0.9, 0.95, 1.0, 1.0)),
        (270, (0.0, 0.9, 0.05, 1.0)),
    ],
)
def test_frame_rotation(rot: int, want: tuple) -> None:
    """왼쪽 위 모서리 글자(쪽 좌표 x 10~20, y 210~220)가 /Rotate 마다 표시 틀 어디로 가나."""
    f = _Frame(_FakePage(rot))
    assert f.norm(10, 210, 20, 220) == pytest.approx(want)
    assert f.display_size() == ((200.0, 100.0) if rot in (90, 270) else (100.0, 200.0))
