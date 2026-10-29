# SPDX-License-Identifier: Apache-2.0
"""textlayer 단위 시험 — 열기 판정 순서·자르기 상자·보이지 않는 글자·좌표 틀(묶음 A 자기 시험)."""

from __future__ import annotations

import importlib.util
import re
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as R  # noqa: N812 — pypdfium2 관례 이름(monkeypatch 대상)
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
                    layer.hyphen,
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


# ───────────────────────────── 줄끝 하이픈 표시 (계약 판 2 §3.4.2 ②) ─────────────────────────────
# pdfium 의 FPDFText_IsHyphen 을 모의(monkeypatch)해 확인.
# 실데이터 시험은 tests/test_pdf2md_slow_te.py S-hyphen(slow, corpus 필요) — §10 S-hyphen.


def test_hyphen_char_becomes_dash_and_flag_set(built: dict, monkeypatch) -> None:
    """FPDFText_IsHyphen = 1 인 글자는 '-'(U+002D)로, hyphen[i] = True 로, 배열 길이 일치."""
    p, _ = built["space_glyph"]  # 공백 글리프가 있는 fixture — 구조가 단순

    # 모든 위치에서 FPDFText_IsHyphen 은 기본 0 을 돌려줌.
    # 패치: 첫 번째 비생성 가시 글자 위치를 줄끝 하이픈 표시로 흉내냄.
    target_pdfium_idx: list[int] = []

    def _fake_is_hyp(tp, idx: int) -> int:
        if not target_pdfium_idx and R.FPDFText_IsGenerated(tp, idx) == 0:
            target_pdfium_idx.append(idx)
        return 1 if target_pdfium_idx and idx == target_pdfium_idx[0] else 0

    monkeypatch.setattr(R, "FPDFText_IsHyphen", _fake_is_hyp)

    layers = textlayer.read_pages(p)
    assert target_pdfium_idx, "테스트 픽스처에 비생성 글자가 없음 — 픽스처 확인 필요"

    for lay in layers:
        n = len(lay.text)
        assert len(lay.hyphen) == n, "hyphen 배열 길이 != text 길이"

    # 첫 쪽에서 하이픈 표시가 붙은 글자 확인
    lay0 = layers[0]
    hyp_positions = [i for i, h in enumerate(lay0.hyphen) if h]
    assert hyp_positions, "첫 쪽에 하이픈 표시 글자가 없음"
    hyp_i = hyp_positions[0]
    assert lay0.text[hyp_i] == "-", (
        f"하이픈 표시 글자는 '-' 여야 함(실제: {repr(lay0.text[hyp_i])})"
    )
    # 하이픈 표시가 아닌 글자는 False
    assert all(not lay0.hyphen[j] for j in range(len(lay0.hyphen)) if j != hyp_i), (
        "하이픈 표시가 붙지 않은 글자에 True 가 있음"
    )


def test_hyphen_line_increment_not_doubled(built: dict, monkeypatch) -> None:
    """줄끝 하이픈 뒤에서 lines 가 올라가고, 뒤따르는 생성 \\r·\\n 에서 두 번 올라가지 않음.

    패치 전·후 lines 의 최댓값은 같아야 한다 — 하이픈에서 +1, 생성 \\n 건너뜀.
    pdfium 줄바꿈 패턴: non-gen char → gen \\r → gen \\n(측정: prev_gen=True, prev_u=13).
    그래서 비생성 글자 뒤 5칸 안에 생성 \\n 이 있는 위치를 찾는다.
    """
    p, _ = built["two_column"]  # 생성 \\n 이 있는(여러 줄) fixture

    # 패치 전 기준값
    orig_layers = textlayer.read_pages(p)
    orig_max_line = max(max(lay.lines, default=0) for lay in orig_layers if not lay.error)

    # 첫 쪽에서 생성 \n 의 바로 앞까지 생성 글자만 있는 마지막 비생성 글자 위치 찾기.
    # 즉: [non-gen k] [gen*] [gen \n] 패턴에서 k 찾기 → k 를 하이픈으로 패치하면
    # k 에서 line+1, 그 뒤 생성 글자들을 거쳐 gen \n 에서 건너뜀.
    doc = pdfium.PdfDocument(str(p))
    pg = doc[0]
    # R 은 모듈 상단에서 import 된 pypdfium2.raw — 패치 대상과 같은 객체
    tp2 = R.FPDFText_LoadPage(pg.raw)
    n2 = int(R.FPDFText_CountChars(tp2))
    target_idx: int | None = None
    for j in range(n2):
        if R.FPDFText_IsGenerated(tp2, j) != 1 or int(R.FPDFText_GetUnicode(tp2, j)) != ord("\n"):
            continue
        # j = 생성 \n 위치. j 앞에서 비생성 글자 찾기(생성 글자만 넘어서)
        k = j - 1
        while k >= 0 and R.FPDFText_IsGenerated(tp2, k) == 1:
            k -= 1
        if k >= 0 and R.FPDFText_IsGenerated(tp2, k) == 0:
            target_idx = k
            break
    R.FPDFText_ClosePage(tp2)
    pg.close()
    doc.close()

    if target_idx is None:
        pytest.skip("two_column fixture 에 '비생성글자 → (생성글자*) → 생성\\n' 패턴이 없음")

    def _fake_is_hyp(tp, idx: int) -> int:
        return 1 if idx == target_idx else 0

    monkeypatch.setattr(R, "FPDFText_IsHyphen", _fake_is_hyp)

    patched_layers = textlayer.read_pages(p)
    patched_max = max(max(lay.lines, default=0) for lay in patched_layers if not lay.error)

    # 총 줄 수(최대 줄 번호)는 같아야 함: 하이픈에서 +1, 생성 \n 건너뜀 → 증가 횟수 불변
    assert patched_max == orig_max_line, (
        f"패치 전 max line={orig_max_line}, 패치 후={patched_max} — 줄 번호가 두 번 올랐거나 안 올랐음"
    )

    # 패치된 하이픈 글자 바로 다음 글자(배열 기준)의 줄 번호가 +1 되어야 함
    lay0 = patched_layers[0]
    hyp_idx_in_arr = next((i for i, h in enumerate(lay0.hyphen) if h), None)
    if hyp_idx_in_arr is not None and hyp_idx_in_arr + 1 < len(lay0.lines):
        assert lay0.lines[hyp_idx_in_arr + 1] == lay0.lines[hyp_idx_in_arr] + 1, (
            "하이픈 표시 글자 바로 다음 글자의 줄 번호가 +1 되지 않음"
        )
