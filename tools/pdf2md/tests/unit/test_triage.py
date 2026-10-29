# SPDX-License-Identifier: Apache-2.0
"""triage 단위 시험 — 합성 fixture 의 쪽·파일 판정(EXPECT.json — 생성기 배치에서 손으로 도출한 값)과 문턱 배선(묶음 A 자기 시험)."""

from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import pytest
from pmodel_pdf2md import textlayer, triage
from pmodel_pdf2md.model import PageLayer, TriageConfig, TriageResult

TRIAGE_FLAGS = {"ocr_only", "prior_ocr_only", "near_empty"}
FIX = Path(__file__).resolve().parents[1] / "fixtures" / "make_pdfs.py"
# config convert.pdf_triage 의 지금 값(시험 입력 — 코드 상수가 아님)
CFG = TriageConfig(
    page_min_chars=30,
    garbled_page_share=0.10,
    garbled_file_share=0.50,
    hangul_missing_char_ratio=0.75,
    invisible_ocr_layer="exclude_and_count",
    revive_prior_ocr_only=None,
    vector_path_segments=15000,
)


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> dict[str, tuple[Path, dict]]:
    spec = importlib.util.spec_from_file_location("pdf2md_make_pdfs_unit", FIX)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    d = tmp_path_factory.mktemp("fx_triage")
    out = {}
    for name, (data, exp) in mod.build_all().items():
        p = d / exp["file"]
        p.write_bytes(data)
        out[name] = (p, exp)
    return out


def _classify(p: Path, cfg: TriageConfig = CFG, script: str = "ko") -> TriageResult:
    return triage.classify(textlayer.read_pages(p, chars=False), cfg, script)


def test_fixtures_match_expect(built: dict) -> None:
    seen = 0
    for name, (p, exp) in built.items():
        if exp.get("page_classes") is None or exp.get("failure_code"):
            continue
        r = _classify(p)
        assert [r.page_classes[k] for k in sorted(r.page_classes)] == exp["page_classes"], name
        assert r.file_class == exp["file_class"], name
        assert r.exclude_reason == exp["exclude_reason"], name
        assert {str(k): v for k, v in r.excluded.items()} == exp["pages"]["excluded"], name
        assert set(exp["flags_include"]) & TRIAGE_FLAGS <= set(r.flags), (
            name
        )  # text_stripped 등은 병합(B) 몫
        # 보존: 남은 쪽 + 뺀 쪽 = 전 쪽, 겹침 없음
        assert sorted(r.kept + list(r.excluded)) == list(range(1, r.pages_total + 1)), name
        seen += 1
    assert seen >= 20


def test_legacy_rule_only_when_revive_false(built: dict) -> None:
    p, exp = built["legacy_short"]
    assert _classify(p).file_class == "text"
    r = _classify(p, replace(CFG, revive_prior_ocr_only=False))
    assert r.file_class == "prior_ocr_only" and r.exclude_reason == exp["legacy"]["exclude_reason"]
    assert set(exp["legacy"]["flags_include"]) <= set(r.flags)
    assert {str(k): v for k, v in r.excluded.items()} == exp["legacy"]["pages_excluded"]
    assert r.legacy["scanned"] is True and r.kept == []
    # 계약 판 2(D2-0223 ⑤): true 에서도 옛 규칙을 계산하고 flag 를 붙이되 판정은 바꾸지 않음
    r_true = _classify(p, replace(CFG, revive_prior_ocr_only=True))
    assert r_true.file_class == "text", "true 모드에서 판정을 prior_ocr_only 로 바꾸지 않아야 함"
    assert "prior_ocr_only" in r_true.flags, "true 모드에서도 prior_ocr_only flag 가 붙어야 함"
    assert r_true.legacy is not None and r_true.legacy["scanned"] is True, (
        "true 모드에서도 legacy 계산"
    )
    assert r_true.kept != [], "true 모드에서는 파일을 변환해야 함"
    # D2-0190 ③: 새 규칙이 이미 파일째 빠지는 파일에도 flag 는 붙고, 판정·제외 사유는 앞선 것 그대로
    r2 = _classify(built["scan_only"][0], replace(CFG, revive_prior_ocr_only=False))
    assert r2.file_class == "scan_only" and r2.exclude_reason == "ocr_only"
    assert "prior_ocr_only" in r2.flags and r2.legacy["scanned"] is True
    # S-legacy-flag: true 모드에서도 scan_only 파일에 flag 붙음(판정은 그대로)
    r2t = _classify(built["scan_only"][0], replace(CFG, revive_prior_ocr_only=True))
    assert r2t.file_class == "scan_only" and r2t.exclude_reason == "ocr_only"
    assert "prior_ocr_only" in r2t.flags
    # 옛 규칙에 안 걸리는 정상 파일은 flag 없음
    r3 = _classify(built["two_column"][0], replace(CFG, revive_prior_ocr_only=False))
    assert r3.file_class == "text" and "prior_ocr_only" not in r3.flags and r3.legacy is not None
    # true 모드에서도 옛 규칙에 안 걸리는 정상 파일은 flag 없음
    r3t = _classify(built["two_column"][0], replace(CFG, revive_prior_ocr_only=True))
    assert r3t.file_class == "text" and "prior_ocr_only" not in r3t.flags and r3t.legacy is not None


def test_thresholds_come_from_config(built: dict) -> None:
    """문턱을 바꾸면 판정이 바뀜(코드 상수가 아니라 파라미터에서 읽는다는 음성 확인)."""
    p, _ = built["two_column"]
    assert _classify(p).file_class == "text"
    huge = replace(CFG, page_min_chars=100000)  # 모든 쪽이 「글자 문턱 미만」 → 빈 쪽
    r = _classify(p, huge)
    assert (
        set(r.page_classes.values()) == {"B"}
        and r.exclude_reason == "near_empty"
        and r.kept == [1, 2]
    )
    p2, _ = built["cid_broken"]
    assert _classify(p2).file_class == "garbled"
    assert _classify(p2, replace(CFG, garbled_page_share=0.999)).file_class != "garbled"


def test_vector_segments_rule() -> None:
    m = {k: 0 for k in ("c", "cov", "imk", "ima", "pth", "vis", "inv", "bur")}
    m.update(seg=15000, err=0)
    th = triage._th(CFG)
    assert triage.page_class(dict(m), "ko", th, 15000) == "V"
    assert triage.page_class(dict(m, seg=14999), "ko", th, 15000) == "B"
    assert triage.page_class(dict(m, pth=300), "ko", th, 10**9) == "V"


def test_missing_vector_threshold_stops() -> None:
    with pytest.raises(ValueError, match="vector_path_segments"):
        triage.classify([], replace(CFG, vector_path_segments=None), "ko")


def test_space_glyphs_normalized_before_triage() -> None:
    t = triage.normalize_for_triage(
        "가나다" + "".join(map(chr, (0xFFFE, 0xFFFF, 1, 2, 3))) + "라\x00마\x07"
    )
    assert (
        t == "가나다     라마\x07"
    )  # 공백 글리프 → 공백, U+0000 지움, 그 밖 C0 는 남김(깨짐 신호)
    assert set(triage.SPACE_GLYPH_CHARS) == {chr(c) for c in (1, 2, 3, 0xFFFE, 0xFFFF)}
    nfd = "가" * 40  # NFD 「가」
    assert triage.normalize_for_triage(nfd) == "가" * 40


def test_all_pages_error_is_extract_failed() -> None:
    layers = [
        PageLayer(page=p, width_pt=595, height_pt=842, rotation=0, error="PdfiumError")
        for p in (1, 2)
    ]
    r = triage.classify(layers, CFG, "ko")
    assert (r.file_class, r.exclude_reason, r.failure_code, r.kept) == (
        "broken",
        "conversion_error",
        "extract_failed",
        [],
    )
    assert r.excluded == {1: "page_error", 2: "page_error"}


def test_script_for() -> None:
    assert triage.script_for(None, "ko") == "ko"
    assert triage.script_for("en", "ko") == "latin"
    assert triage.script_for("zh-CN", "ko") == "other"
    assert triage.script_for("xx", "ko") == "latin"  # 모르는 부호는 latin(깨짐을 덜 잡는 쪽)


def test_image_only_and_roundtrip(built: dict) -> None:
    r = triage.image_only()
    assert (r.file_class, r.exclude_reason, r.excluded, r.kept) == (
        "image_only",
        "ocr_only",
        {},
        [],
    )
    full = _classify(built["mixed_10p"][0])
    assert TriageResult.from_dict(json.loads(json.dumps(full.to_dict()))) == full
