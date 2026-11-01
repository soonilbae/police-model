# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, E501, N802, N803 — 한글 문장, 모듈 별칭 R
"""파일럿 보고 모듈(tools/pdf2md/src/pmodel_pdf2md/pilot_report.py — `python -m pmodel_pdf2md report`) 단위 시험 — 합성 실행 요약으로 묶기·문구·경로를 확인(PDF·실행 없음).

대상: 보조 표본을 본 표본과 견주지 않음(M4) · 보조 표본 구역의 제목·숫자 한 곳(M3) · 엔진 캐시 재사용 표시(S2) ·
품질 4건 수락 셈 구역(S3) · 저장소 상대 경로.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture(scope="module")
def R():
    spec = importlib.util.spec_from_file_location(
        "pdf2md_report_t", ROOT / "tools/pdf2md/src/pmodel_pdf2md/pilot_report.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.SELECT = mod._select_module(ROOT)
    return mod


def _doc(blocks: int = 3) -> dict:
    return {"record_sha256": "x", "blocks": blocks}


def run(
    *,
    source="kci",
    tier="standard",
    aux=False,
    sig="s1",
    art="output/pdf2md/kci-md/aaaaaaaaaaaa",
    content_id="c1",
    hits=0,
    calls=10,
    prior=None,
    n=10,
    census_revived=8,
) -> dict:
    return {
        "artifact": art,
        "_art_abs": "/x/" + art,
        "aux": aux,
        "input_signature": [sig, {"files": n}, None],
        "content_id": content_id,
        "derivation_key": "k",
        "source": source,
        "tier": tier,
        "engine": "mineru",
        "engine_versions": {"mineru": "4.0.12"},
        "contract_version": 2,
        "records": n,
        "outcomes": {"정상": n},
        "success": {
            "all": {"converted": n, "files": n, "rate": 1.0},
            "excluding_triage_strata": {
                "converted": n,
                "files": n,
                "rate": 1.0,
                "excluded_strata": [],
            },
        },
        "census_differs": [],
        "prior_ocr_flagged": {
            "files": 10,
            "excluded_by_it": 0,
            "revived": census_revived,
            "prior_marked_in_sample": census_revived,
        },
        "prior_ocr_v2": prior,
        "pages": {"total": 20, "kept": 20, "excluded": {}},
        "respace": {"measure": {}, "page_flags": {"respaced": 0, "spacing_fail": 0}},
        "column_order": {"measure": {}, "page_flags": 0},
        "by_stratum": {
            ("옛 OCR 표지 확인용" if aux else "보통"): {
                "files": n,
                "converted": n,
                "success_rate": 1.0,
                "outcomes": {"정상": n},
                "pages_excluded": 0,
                "pages_total": 20,
                "respaced": 0,
                "spacing_fail": 0,
                "column_order_suspect": 0,
            }
        },
        "markers_match_docs": {"ok": n, "docs": n, "share": 1.0},
        "chars_stripped": {
            "total": 1,
            "engine_nonspace_chars": 100,
            "share": 0.01,
            "share_text_blocks": 0.01,
            "by_kind_share": {},
            "note": None,
        },
        "table_cells": None,
        "parts": {},
        "line_ends": {
            "recorded": 100,
            "engine_spaces_removed": 50,
            "hyphen_breaks": 7,
            "hyphens_restored": 3,
        },
        "inline_spaces": {
            "from_raw": 10,
            "from_generated": 5,
            "restored": 9,
            "engine_removed": 2,
            "engine_judged": 1,
            "letterspaced": 4,
        },
        "parts_reclassified": {
            "blocks": 6,
            "docs": 2,
            "kept_first_heading": 1,
            "by_role": {},
            "by_kind": {},
        },
        "reference_blocks": 0,
        "speed": {
            "pages_per_second": 70.0,
            "wall_seconds": 17.0,
            "gpu_seconds": 0.0,
            "peak_rss_mb": 1000.0,
            "engine_calls": calls,
            "engine_cache_hits": hits,
            "cache_reused": bool(hits),
        },
        "extrapolated_full": {
            "measure": None,
            "wall_human": "약 3시간 52분",
            "located": {"files": 5, "bytes": 9},
        },
        "weighting": {"unweighted": {}, "weighted": None, "note": None},
        "doc_check_failures": {},
        "engine_runs": {"calls": calls, "cache_hits": hits},
        "_per_doc": {"a.pdf": _doc(), "b.pdf": _doc()},
    }


def test_aux_sample_is_not_compared_with_main_sample(R):
    """M4: 같은 원천·같은 등급이어도 본 표본과 보조 표본(입력이 다름)은 결정성을 견주지 않음 — 「결정성: False」·「레코드가 다른 문서 60」이 안 나옴."""
    main = run(content_id="c-main", art="output/pdf2md/kci-md/aaaaaaaaaaaa", n=50)
    aux = run(aux=True, sig="s2", content_id="c-aux", art="work/aux/bbbbbbbbbbbb")
    det, _diffs, risks = R.compare_runs([main, aux])
    assert det == {}, det
    assert any("kci × standard: 같은 입력의 두 번째 실행이 없어" in x for x in risks), risks
    assert not any("보조" in x and "두 번째 실행이 없어" in x for x in risks), (
        risks
    )  # 보조 표본은 결정성 비교 대상이 아님


def test_two_runs_of_same_input_are_compared(R):
    a = run(content_id="c1", art="output/pdf2md/kci-md/aaaaaaaaaaaa")
    b = run(content_id="c1", art="output/pdf2md/kci-md/bbbbbbbbbbbb")
    det, _, _ = R.compare_runs([a, b])
    assert list(det) == ["kci × standard"] and det["kci × standard"]["same_content_id"] is True


def test_same_source_tier_but_different_input_not_compared(R):
    """원천·등급이 같아도 선정 목록이 다르면(입력 서명이 다름) 견주지 않음."""
    a = run(sig="s1", art="output/pdf2md/kci-md/aaaaaaaaaaaa")
    b = run(sig="s9", art="output/pdf2md/kci-md/bbbbbbbbbbbb")
    assert R.compare_runs([a, b])[0] == {}


def _render(R, runs, **kw) -> str:
    return R.render_md(
        {
            "date": "2026-10-26",
            "runs": runs,
            "determinism": R.compare_runs(runs)[0],
            "tier_diff": {},
            "risks": R.compare_runs(runs)[2],
            **kw,
        }
    )


def test_render_no_false_determinism_claim_for_main_vs_aux(R):
    md = _render(
        R,
        [
            run(art="output/pdf2md/kci-md/aaaaaaaaaaaa"),
            run(aux=True, sig="s2", art="work/aux/bbbbbbbbbbbb"),
        ],
    )
    assert "같은 content_id" not in md and "레코드가 다른 문서" not in md and "False" not in md, md
    assert "결정성을 견주지 않았음" in md


def test_aux_section_title_and_prior_ocr_counts_in_one_place(R):
    """M3: 보조 표본 구역은 제목이 본 표본과 다르고, 되살아난·표지에 걸린 수는 한 줄에만(옛 정답지 기준 8 을 나란히 두지 않음)."""
    prior = {
        "computed": True,
        "mode": "revive",
        "flagged": 10,
        "excluded": 0,
        "revived": 10,
        "also_new_rule": 0,
    }
    md = _render(
        R,
        [
            run(
                art="output/pdf2md/kci-md/aaaaaaaaaaaa", prior={**prior, "flagged": 0, "revived": 0}
            ),
            run(aux=True, sig="s2", art="work/aux/bbbbbbbbbbbb", prior=prior, census_revived=8),
        ],
    )
    assert "## 보조 표본 — 옛 OCR 표지 확인용" in md
    sec = md.split("## 보조 표본 — 옛 OCR 표지 확인용", 1)[1].split("\n## ", 1)[0]
    assert (
        sec.count("되살아난 파일") == 1
        and "되살아난 파일 10" in sec
        and "8" not in sec.split("판 2 계측:")[1].splitlines()[0]
    ), sec
    assert "층별:\n  - 옛 OCR 표지 확인용" in sec and "?" not in sec
    assert "깨짐·스캔 층(없음)" not in md  # 빈 층 목록을 「(없음) 뺀 분모」로 적지 않음
    assert md.count("\n## KCI 논문 × standard") == 1  # 본 표본 구역은 하나, 보조 표본은 따로


def test_engine_cache_reuse_is_flagged_next_to_speed_and_schedule(R):
    """S2: 캐시 적중이 있으면 속도·일정 줄마다 「엔진 캐시 재사용 — 속도·일정은 GPU 실행 기준이 아님」, 적중/호출 수 표시. 없으면 안 적음."""
    md = _render(R, [run(hits=50, calls=50, n=50)])
    note = R.CACHE_NOTE
    speed = next(ln for ln in md.splitlines() if ln.startswith("- 속도:"))
    assert "엔진 호출 50회 중 캐시 적중 50회" in speed and note in speed, speed
    ext = next(ln for ln in md.splitlines() if ln.startswith("- 전체 외삽"))
    assert note in ext, ext
    assert note in next(ln for ln in md.splitlines() if ln.startswith("- 층 가중 외삽"))
    assert any(note in x for x in R.compare_runs([run(hits=50, calls=50)])[2])  # 남은 위험에도
    md0 = _render(R, [run(hits=0, calls=50)])
    assert R.CACHE_NOTE not in md0 and "엔진 호출 50회 중 캐시 적중 0회" in md0


def test_acceptance_section_from_measures_without_judgement(R):
    """S3: 품질 4건 수락 셈 구역 — measure 로 센 값을 쉬운 말로, 독립 셈 보고서 위치와 함께. 판정 낱말(통과·미달) 없음."""
    prior = {
        "computed": True,
        "mode": "revive",
        "flagged": 0,
        "excluded": 0,
        "revived": 0,
        "also_new_rule": 0,
    }
    md = _render(R, [run(prior=prior)])
    sec = md.split("## 품질 4건 수락 셈", 1)[1].split("\n## ", 1)[0]
    assert R.JUDGE_REPORT_REL in sec and "work/research/2026-10-26_pdf2md_v5_judge/REPORT.md" in sec
    for want in (
        "하이픈으로 끊긴 낱말 7곳",
        "되살린 하이픈 3곳",
        "되살린 곳 9",
        "원문 공백 10곳",
        "한 글자씩 벌린 조판 4",
        "옮긴 블록 6개(2편)",
        "격리된 문서: 0편",
        "0(셈)",
    ):
        assert want in sec, (want, sec)
    for word in ("미달", "통과 ", "합격입니다", "불합격입니다"):
        assert word not in sec, word


def test_acceptance_counts_quarantine(R):
    r = run()
    r["doc_check_failures"] = {"pdf2md.no_control_chars": 2}
    md = _render(R, [r])
    assert "격리된 문서: 2편" in md


def test_paths_are_repo_relative(R, tmp_path):
    """E: 저장소 안 경로는 저장소 뿌리 기준 상대 경로, 밖이면 그대로."""
    inside = ROOT / "output/pdf2md/kci-md/abc"
    assert R.rel_path(inside, ROOT) == "output/pdf2md/kci-md/abc"
    assert R.rel_path(tmp_path / "x", ROOT) == (tmp_path / "x").as_posix()
    assert not R.rel_path(inside, ROOT).startswith("/")


def test_unknown_stratum_is_named_not_question_mark(R):
    assert R.stratum_ko("?") == "선정 목록에 없음"
    assert R.stratum_ko("kci_prior_ocr_revivable") == "옛 OCR 표지 확인용"
    assert R.stratum_ko("two_column") == "2단"
