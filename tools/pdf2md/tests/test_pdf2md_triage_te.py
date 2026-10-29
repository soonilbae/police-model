# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력, 한글 문장
"""쪽·파일 판정(계약 §3.2, §10 S-cid·S-scan·S-scanonly·S-ocrlayer·S-legacy·S-hangul·S-nfd·S-spaceglyph·판 1.2 fixture).

묶음 A 의 내보낸 함수 `textlayer.read_pages` → `triage.classify`(§9 표)를 fixture 마다 부르고, 생성기가 배치에서 도출한
기대(EXPECT.json — 구현을 보지 않고 적음)와 견준다. 같은 판정이 종단 산출물에도 그대로 나오는지는 test_pdf2md_convert_te.
"""

from __future__ import annotations

import sys

import pdf2md_te_lib as L
import pytest

if str(L.SRC) not in sys.path:
    sys.path.insert(0, str(L.SRC))

OPENABLE = [
    n for n, e in L.expect().items() if e["pages_total"] is not None and e["format"] == "pdf"
]


@pytest.fixture(scope="module")
def fx_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("triage")
    L.MK.write(d)
    return d


def _cfg(**over):
    from dataclasses import fields

    from pmodel_pdf2md.model import TriageConfig

    p = L.base_params(**over)
    kw = {f.name: p[f.name] for f in fields(TriageConfig) if f.name in p}
    return TriageConfig(**kw)


def _classify(path, **over):
    from pmodel_pdf2md import textlayer, triage

    layers = textlayer.read_pages(path, chars=True)
    return layers, triage.classify(layers, _cfg(**over), "ko")


@pytest.mark.parametrize("name", OPENABLE)
def test_page_and_file_class(fx_dir, name):
    e = L.expect()[name]
    _, r = _classify(fx_dir / e["file"])
    got = [r.page_classes[k] for k in sorted(r.page_classes)]
    assert got == e["page_classes"], f"{name}: 쪽 판정 {got} ≠ 기대 {e['page_classes']}"
    assert r.file_class == e["file_class"], (
        f"{name}: 파일 판정 {r.file_class} ≠ 기대 {e['file_class']}"
    )
    assert r.exclude_reason == (
        e["exclude_reason"] if e["exclude_reason"] in ("ocr_only", "near_empty") else None
    ), name
    want_exc = {int(k): v for k, v in e.get("pages", {}).get("excluded", {}).items()}
    assert r.excluded == want_exc, f"{name}: 뺀 쪽 {r.excluded} ≠ 기대 {want_exc}"
    want_kept = [] if r.exclude_reason == "ocr_only" else sorted(int(k) for k in e["pages"]["kept"])
    assert r.kept == want_kept, f"{name}: 남은 쪽 {r.kept} ≠ {want_kept}"
    assert r.pages_total == e["pages_total"]


def test_legacy_rule_only_when_revive_false(fx_dir):
    """S-legacy(판 2): false → ocr_only + prior_ocr_only, true → 변환 + flag prior_ocr_only(D2-0223 ⑤), null → 변환·flag 없음."""
    e = L.expect()
    _, r_false = _classify(fx_dir / e["legacy_short"]["file"], revive_prior_ocr_only=False)
    _, r_null = _classify(fx_dir / e["legacy_short"]["file"], revive_prior_ocr_only=None)
    _, r_true = _classify(fx_dir / e["legacy_short"]["file"], revive_prior_ocr_only=True)
    _, long_false = _classify(fx_dir / e["long_text"]["file"], revive_prior_ocr_only=False)
    leg = e["legacy_short"]["legacy"]
    assert r_false.exclude_reason == leg["exclude_reason"], r_false
    assert set(leg["flags_include"]) <= set(r_false.flags), r_false.flags
    assert {str(k): v for k, v in r_false.excluded.items()} == leg["pages_excluded"]
    assert r_false.kept == []
    # null: 옛 규칙 계산 안 함 — flag 없음, legacy = None(D2-0223 ⑤)
    assert (
        r_null.exclude_reason is None
        and "prior_ocr_only" not in r_null.flags
        and r_null.kept == list(range(1, 11))
        and r_null.legacy is None
    ), r_null
    # true(판 2): 옛 규칙 계산해 flag 붙임, 판정은 바꾸지 않음(되살림 — D2-0223 ⑤, S-legacy 판 2)
    assert (
        r_true.exclude_reason is None
        and "prior_ocr_only" in r_true.flags
        and r_true.kept == list(range(1, 11))
        and r_true.legacy is not None
        and r_true.legacy["scanned"] is True
    ), r_true
    assert long_false.exclude_reason is None and long_false.kept == [1, 2], long_false


def test_invisible_chars_counted(fx_dir):
    """S-invisible: 보이지 않는 글자(렌더 모드 3)는 visible=False — 수가 생성기 사본 글자 수와 같음."""
    e = L.expect()["invisible_text"]
    layers, r = _classify(fx_dir / e["file"])
    hidden = "".join(
        c
        for c, v, g in zip(layers[0].text, layers[0].visible, layers[0].generated, strict=True)
        if not v and not g and not c.isspace()
    )
    assert hidden == e["hidden"][0], repr(hidden)
    assert L.nonspace(layers[0].visible_text()).count(e["hidden"][0]) == 1, (
        "보이는 글에는 제목이 한 벌만(보이는 제목) 있어야 함"
    )


def test_crop_box_outside_text_excluded(fx_dir):
    """판 1.2(조율자 통지): 자르기 상자 밖 글자는 텍스트층에서 뺀다 — 보이는 글에 상자 밖 문단이 없어야 함."""
    e = L.expect()["crop_outside"]
    layers, _ = _classify(fx_dir / e["file"])
    vis = L.nonspace(layers[0].visible_text())
    leaked = [p[:20] for p in e["outside_crop"] if L.nonspace(p)[:15] in vis]
    assert not leaked, f"자르기 상자 밖 글이 보이는 텍스트층에 남음: {leaked}"
    assert L.nonspace("".join(e["pages"]["kept"]["1"]["body"])) in vis


def test_ocr_layer_count(fx_dir):
    """S-ocrlayer: O 쪽 2 — 쪽 판정 measure 의 재료."""
    _, r = _classify(fx_dir / L.expect()["ocr_layer"]["file"])
    assert sum(1 for c in r.page_classes.values() if c == "O") == 2


@pytest.mark.parametrize("name", ["scan_only", "t3_no_tounicode"])
def test_legacy_flag_also_on_files_new_rule_excludes(fx_dir, name):
    """S-legacy-flag(판 1.6 D2-0190 결정 ③): 옛 규칙과 새 규칙이 둘 다 걸리면 ocr_only 와 prior_ocr_only 둘 다 표시하고, 제외 사유·파일 판정은
    앞선(새 규칙) 사유 그대로."""
    e = L.expect()[name]
    _, r = _classify(fx_dir / e["file"], revive_prior_ocr_only=False)
    assert r.exclude_reason == "ocr_only" and r.file_class == e["file_class"], (
        r.exclude_reason,
        r.file_class,
    )
    assert {"ocr_only", "prior_ocr_only"} <= set(r.flags), r.flags
    _, r0 = _classify(fx_dir / e["file"], revive_prior_ocr_only=None)
    assert "prior_ocr_only" not in r0.flags, "revive = null 이면 옛 규칙을 보지 않음"
