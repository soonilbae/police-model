# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""pdf2md 계약 판 2 — docs/tools/pdf2md.md §10 의 판 2 행(종단, 가짜 엔진, 네트워크 차단).

행: S-hyphen · S-inline · S-inline-respace(D2-0226 ①) · S-letterspaced · S-band · S-band-guard · S-parts-repeat · S-legacy·S-legacy-flag
(판 2 기대값) · S-report-legacy · S-aux-select · 계약 판 2 일치(tool.toml·params·manifest·toolspec) · 문서 단위 병렬(D2-0226 ③ — 종단).

- 줄끝 하이픈 표시는 **생성기**로 만든다(pdf2md_v2_support 머리 주석 — pdfium 이 Type3 「condi-」⏎「tions」의 `-` 에 FPDFText_IsHyphen = 1·
  U+0002 를 냄을 탐침으로 확인, `test_hyphen_fixture_has_pdfium_marks` 가 같은 확인을 매번 함). 합성 FPDFText_IsHyphen 층·실데이터 아님.
- 가짜 엔진이 내지 못하는 엔진 출력(하이픈 뺀 이어 붙임·줄 안 공백 붙임/띄움·띠 안 text 블록·제목 type)은 엔진 결과 캐시를 바꿔 넣는다.
- 동작 기대와 measure 꼴(계약 §2.6 이름)은 따로 시험한다 — 어느 쪽이 어긋났는지 따로 보이게.
- 음성 대조(slow, 맨 아래): 제품 사본의 한 자리를 깨뜨리고 대상 시험을 하위 pytest 로 돌려 실패해야 함. 대상 시험이 원본에서 이미 실패하면
  대조가 아무것도 증명하지 못하므로 xfail(이유: 원본에서 대상 시험이 실패).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import pdf2md_te_lib as L
import pdf2md_v2_support as S
import pytest
import test_pdf2md_pilot_select_te as PS
import test_pdf2md_report_te as RT

HERE = Path(__file__).resolve().parent
THIS = "tools/pdf2md/tests/test_pdf2md_v2_te.py"
WORKERS_ENV = "PMODEL_PDF2MD_WORKERS"


def _flags(rec: dict) -> set[str]:
    return set(rec["triage"]["flags"])


def _no_doc_check_failures(run: L.Run) -> None:
    m = L.measures(run.art)
    assert m["pdf2md.doc_check_failures"] == {}, m["pdf2md.doc_check_failures"]


# ── S-hyphen ────────────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def hyphen(tmp_path_factory) -> S.V2Run:
    """엔진이 줄끝 하이픈을 빼고 이어 붙인 꼴(「conditions」「empathyfocused」)을 캐시에 넣은 실행 + 가짜 엔진 그대로(「condi- tions」)의 첫 실행."""

    def tamper(res: dict) -> None:
        S.recontent(res, "condi- tions", "conditions")
        S.recontent(res, "empathy- focused", "empathyfocused")

    return S.run_tampered(tmp_path_factory.mktemp("hyphen"), ["v2_hyphen"], tamper)


def test_hyphen_fixture_has_pdfium_marks():
    """fixture 위생: 하이픈 쪽에 pdfium 하이픈 표시 2개, U+0002 공백 글리프 쪽에는 표시 0·표시 없는 U+0002 가 여럿."""
    data, exp = S.fx_hyphen()
    got = S.probe_hyphen(data)
    n_u2 = sum(ln.count(" ") for lines in exp["u2_lines"] for ln in lines)
    assert got == [(1, 2, 0), (2, 0, n_u2)], got


def _check_hyphen_page(rec: dict) -> None:
    want = [S.HY_A[0] + S.HY_A[1], S.HY_B[0] + S.HY_B[1]]
    got = S.block_texts(rec, 1)
    assert got == want, f"하이픈 쪽 블록 {got!r} ≠ {want!r}"
    md, le = rec["md"], rec["line_ends"]
    for head in (S.HY_A[0], S.HY_B[0]):
        at = md.index(head) + len(head)
        assert md[at - 1] == "-" and not md[at].isspace(), (
            f"하이픈 뒤에 공백: {md[at - 3 : at + 3]!r}"
        )
        assert at in le, f"line_ends 에 「-」 바로 뒤({at})가 없음: {le}"


def test_hyphen_engine_joined_is_restored(hyphen):
    """S-hyphen: 엔진이 하이픈을 빼고 이어 붙여도 출력 「condi-tions」「empathy-focused」, line_ends 는 `-` 바로 뒤, 격리 없음."""
    rec = hyphen.rec("v2_hyphen")
    S.not_isolated(rec)
    _check_hyphen_page(rec)
    _no_doc_check_failures(hyphen.run)


def test_hyphen_engine_kept_hyphen(hyphen):
    """가짜 엔진 그대로(「condi- tions」 — 하이픈 남기고 줄을 공백으로 이음)여도 같은 출력."""
    rec = hyphen.rec("v2_hyphen", fill=True)
    S.not_isolated(rec)
    _check_hyphen_page(rec)


def test_hyphen_measures(hyphen):
    """`hyphen_breaks = 2`(하이픈 쪽만 — 공백 글리프 쪽 0) · `hyphens_restored` = 엔진이 뺀 것만(바꿔 넣은 실행 2, 가짜 엔진 그대로 0)."""
    le = hyphen.m()["pdf2md.line_ends"]
    le0 = hyphen.m(fill=True)["pdf2md.line_ends"]
    assert (le.get("hyphen_breaks"), le.get("hyphens_restored")) == (2, 2), le
    assert (le0.get("hyphen_breaks"), le0.get("hyphens_restored")) == (2, 0), le0


def test_hyphen_u0002_space_glyph_page_stays_space(hyphen):
    """공백 글리프 쪽: U+0002 는 공백, 하이픈 없음(줄끝 표시와 글자값이 같아도 표시로만 가름). 하이픈 표시 글자는 space_glyph_to_space 에 세지 않음."""
    _, exp = S.fx_hyphen()
    rec = hyphen.rec("v2_hyphen")
    want = ["".join(lines) for lines in exp["u2_lines"]]
    got = S.block_texts(rec, 2)
    assert got == want, f"공백 글리프 쪽 블록 {got!r} ≠ {want!r}"
    assert "\x02" not in rec["md"]
    n_u2 = sum(ln.count(" ") for lines in exp["u2_lines"] for ln in lines)
    assert hyphen.m()["pdf2md.control_chars"]["space_glyph_to_space"] == n_u2


# ── S-inline · S-letterspaced ───────────────────────────────────────────────────────────────────────────

INLINE_CONTRACT_KEYS = {
    "from_raw",
    "from_generated",
    "restored",
    "engine_removed",
    "engine_judged",
    "letterspaced",
}


@pytest.fixture(scope="module")
def inline(tmp_path_factory) -> S.V2Run:
    return S.run_tampered(
        tmp_path_factory.mktemp("inline"),
        ["v2_inline"],
        lambda res: S.recontent(res, "비율은 측정값이 0.18이다", S.INL_ENGINE),
    )


@pytest.fixture(scope="module")
def letterspaced(tmp_path_factory) -> S.V2Run:
    def tamper(res: dict) -> None:
        for w in S.LS_WORDS:
            S.recontent(res, w, w.replace(" ", ""))

    return S.run_tampered(tmp_path_factory.mktemp("letterspaced"), ["v2_letterspaced"], tamper)


def test_inline_spaces_follow_text_layer(inline):
    """S-inline: 엔진 「비율은 측정값이0 . 1 8이다」 → 출력 「비율은 측정값이 0.18이다」(ⓐ 원문 공백 — 엔진이 이미 띄움 ⓑ 생성 공백 되살림, ⓒ 엔진 공백 지움)."""
    rec = inline.rec("v2_inline")
    S.not_isolated(rec)
    got = S.block_texts(rec, 1)
    assert got[0] == S.INL_EXPECT, f"{got[0]!r} ≠ {S.INL_EXPECT!r}"


def test_inline_measure_contract_shape(inline):
    """measure `pdf2md.inline_spaces` = 계약 §2.6 의 여섯 칸, S-inline 값 {from_raw 1, from_generated 1, restored 1, engine_removed 3}.
    restored 는 엔진이 그 자리를 붙여 놓은 것만 셈(M4) — 엔진이 이미 띄운 원문 공백 자리(ⓐ)는 from_raw 에만 들어 restored < from_raw + from_generated."""
    d = inline.m()["pdf2md.inline_spaces"]
    assert set(d) == INLINE_CONTRACT_KEYS, (
        f"칸 이름 {sorted(d)} ≠ 계약 {sorted(INLINE_CONTRACT_KEYS)}"
    )
    got = {k: d[k] for k in ("from_raw", "from_generated", "restored", "engine_removed")}
    assert got == {"from_raw": 1, "from_generated": 1, "restored": 1, "engine_removed": 3}, d
    assert d["restored"] < d["from_raw"] + d["from_generated"], d


def test_letterspaced_kept_as_text_layer(letterspaced):
    """S-letterspaced: 엔진 「구분」「항목」 → 출력 「구 분」「항 목」(한 글자 토막도 텍스트층대로)."""
    rec = letterspaced.rec("v2_letterspaced")
    S.not_isolated(rec)
    got = S.block_texts(rec, 1)[:2]
    assert got == list(S.LS_WORDS), got


def test_letterspaced_measure(letterspaced):
    d = letterspaced.m()["pdf2md.inline_spaces"]
    assert d.get("letterspaced") == 2, d


# ── S-inline-respace(D2-0226 ①) ─────────────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def respace(tmp_path_factory) -> S.V2Run:
    return S.run_tampered(
        tmp_path_factory.mktemp("respace"),
        ["v2_inline_respace"],
        lambda res: S.recontent(res, "비율은 측정값이 영점일팔이다", S.RSP_KEPT_ENGINE),
    )


def test_inline_respace_page_is_respaced(respace):
    rec = respace.rec("v2_inline_respace")
    S.not_isolated(rec)
    assert "respaced" in L.page_flags(rec)[1], L.page_flags(rec)
    assert respace.m()["pdf2md.respace"]["blocks_mismatch_kept"] >= 1


def test_inline_respace_respaced_blocks(respace):
    """재추출한 블록 = 재추출 문자열 그대로(fixture 의 문단 줄을 공백 없이 이은 것 — 그 자리에 줄 안 공백 없음)."""
    _, exp = S.fx_inline_respace()
    got = S.block_texts(respace.rec("v2_inline_respace"), 1)
    for want in exp["respaced_blocks"]:
        assert want in got, f"재추출 블록 {want[:30]!r}… 이 그대로 없음: {[g[:30] for g in got]}"


def test_inline_respace_kept_block_restores_generated_space(respace):
    """D2-0226 ① + D2-0223 ②: 재추출 대상 쪽에서 남긴 블록도 원문 공백·pdfium 생성 공백 자리를 공백으로, 가름 없는 자리의 엔진 공백
    (「영 점」)은 지우지 않음(엔진 판단 그대로 — 재추출하지 못한 블록은 엔진을 신뢰)."""
    got = S.block_texts(respace.rec("v2_inline_respace"), 1)
    assert S.RSP_KEPT_EXPECT in got, (
        f"남긴 블록 {S.RSP_KEPT_EXPECT!r} 없음: {[g for g in got if '측정값' in g]}"
    )


def test_inline_respace_measure_counts_kept_block_only(respace):
    """M4: 이 쪽에서 줄 안 공백은 남긴 블록(원문 공백 1·생성 공백 1)에서만 셈, 엔진이 붙여 놓은 두 자리를 되살림. 바뀐 블록은 더하지 않음 — 그 대조는 아래 단위 대조."""
    d = respace.m()["pdf2md.inline_spaces"]
    assert (d["from_raw"], d["from_generated"], d["restored"]) == (1, 1, 2), d
    assert d["engine_removed"] == 0, d  # 남긴 블록의 「영 점」 엔진 공백은 지우지 않음(M3)


def test_inline_respace_measure_counts_generated(respace):
    """§10 행: `inline_spaces.gen ≥ 1`(§2.6 이름으로는 from_generated)."""
    d = respace.m()["pdf2md.inline_spaces"]
    assert (d.get("from_generated") or d.get("gen") or 0) >= 1, d


# ── S-band · S-band-guard ───────────────────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def band(tmp_path_factory) -> S.V2Run:
    def tamper(res: dict) -> None:
        S.retype(res, 3, S.has_text(S.BAND_H3), "text")
        S.retype(res, 3, S.has_text("- 13 -"), "text")

    return S.run_tampered(tmp_path_factory.mktemp("band"), ["v2_band"], tamper)


def _ns_in(t: str, texts: list[str]) -> bool:
    return any(S.ns(t) == S.ns(x) for x in texts)


def test_band_blocks_moved_to_parts(band):
    """S-band: 쪽 3 의 띠 안 두 블록(머리말 숫자 다름·「- 13 -」)이 page_parts 로 옮겨지고 본문·blocks[] 에 없음, 띠 밖 같은 글은 남음."""
    rec = band.rec("v2_band")
    S.not_isolated(rec)
    body3 = S.block_texts(rec, 3)
    assert not _ns_in(S.BAND_H3, body3) and not _ns_in("- 13 -", body3), body3
    assert _ns_in(S.BAND_H, body3), f"띠 밖(본문 가운데)의 같은 글이 사라짐: {body3}"
    texts3 = {S.ns(t) for _, _, t in S.parts_of(rec, 3)}
    assert {S.ns(S.BAND_H3), S.ns("- 13 -")} <= texts3, S.parts_of(rec, 3)
    _no_doc_check_failures(band.run)


def test_band_roles_and_label(band):
    """옮긴 역할 = 다른 쪽에서 맞춘 쪽 부속의 역할(§3.4.1 — 「- 13 -」는 page_number), 쪽 3 에 label 「13」이 생김."""
    rec = band.rec("v2_band")
    roles = {(role, S.ns(t)) for _, role, t in S.parts_of(rec, 3)}
    labels = {it["page"]: it.get("label") for it in rec["page_map"]}
    bad = []
    if not {("header", S.ns(S.BAND_H3)), ("page_number", S.ns("- 13 -"))} <= roles:
        bad.append(f"쪽 3 옮긴 역할 {sorted(roles)}")
    if labels != {k: str(10 + k) for k in range(1, 6)}:
        bad.append(f"label {labels}")
    assert not bad, " · ".join(bad)


def test_band_parts_measure(band):
    """`parts_reclassified` = 계약 §2.6 꼴 {blocks 2, docs 1, by_role{header 1, page_number 1}, by_kind{text 2}, kept_first_heading 0},
    옮긴 항목도 `pdf2md.parts` 에 듦(= 레코드 page_parts 역할별 수)."""
    m = band.m()
    pr = m["pdf2md.parts_reclassified"]
    assert isinstance(pr, dict), f"parts_reclassified 가 dict 가 아님: {pr!r}"
    nz = lambda d: {k: v for k, v in (d or {}).items() if v}  # noqa: E731
    got = {**pr, "by_role": nz(pr.get("by_role")), "by_kind": nz(pr.get("by_kind"))}
    assert got == {
        "blocks": 2,
        "docs": 1,
        "by_role": {"header": 1, "page_number": 1},
        "by_kind": {"text": 2},
        "kept_first_heading": 0,
    }, pr
    by_role = Counter(role for _, role, _ in S.parts_of(band.rec("v2_band")))
    assert {k: v for k, v in m["pdf2md.parts"].items() if v} == dict(by_role), (
        m["pdf2md.parts"],
        by_role,
    )


@pytest.fixture(scope="module")
def band_guard(tmp_path_factory) -> S.V2Run:
    def tamper(res: dict) -> None:
        S.retype(res, 1, S.has_text(S.GUARD_T), "paragraph_title")
        S.retype(res, 1, S.has_text("02"), "text")

    return S.run_tampered(tmp_path_factory.mktemp("band_guard"), ["v2_band_guard"], tamper)


@pytest.fixture(scope="module")
def band_guard_late(tmp_path_factory) -> S.V2Run:
    return S.run_tampered(
        tmp_path_factory.mktemp("band_guard_late"),
        ["v2_band_guard_late"],
        lambda res: S.retype(res, 3, S.has_text(S.GUARD_T), "paragraph_title"),
    )


def test_band_guard_keeps_first_heading_and_digits(band_guard):
    """S-band-guard: 장 첫 쪽 위 띠의 제목(그 글이 처음 나온 쪽)은 본문에 남고, 숫자만인 「02」는 쪽 번호와 견주지 않아 남음."""
    rec = band_guard.rec("v2_band_guard")
    S.not_isolated(rec)
    body1 = S.block_texts(rec, 1)
    assert any(S.ns(S.GUARD_T) in S.ns(t) for t in body1), f"첫 쪽 제목이 본문에서 빠짐: {body1}"
    assert _ns_in("02", body1), f"「02」가 본문에서 빠짐: {body1}"
    assert not any(S.ns(t) in (S.ns(S.GUARD_T), "02") for _, _, t in S.parts_of(rec, 1)), (
        S.parts_of(rec, 1)
    )


def test_band_guard_measure(band_guard):
    pr = band_guard.m()["pdf2md.parts_reclassified"]
    assert isinstance(pr, dict) and pr.get("kept_first_heading") == 1 and pr.get("blocks") == 0, pr


def test_band_guard_first_page_counts_parts(band_guard_late):
    """§3.4.1 ④ 「처음 나오는 쪽 = 쪽 부속·본문 블록 통틀어」: 쪽 1·2 머리말과 같은 글이 쪽 3 위 띠에 제목으로 나오면 지킴 밖 → 옮겨짐."""
    rec = band_guard_late.rec("v2_band_guard_late")
    S.not_isolated(rec)
    assert not any(S.ns(S.GUARD_T) in S.ns(t) for t in S.block_texts(rec, 3)), S.block_texts(rec, 3)
    assert ("header", S.ns(S.GUARD_T)) in {(r, S.ns(t)) for _, r, t in S.parts_of(rec, 3)}, (
        S.parts_of(rec, 3)
    )


# ── S-parts-repeat ──────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def parts_twice(tmp_path_factory) -> tuple[L.Run, dict]:
    """ⓐ 는 따로 돌림(실행 전체가 실패해도 ⓑ 시험이 막히지 않게) — 실행 성공 여부도 시험이 봄."""
    base = tmp_path_factory.mktemp("parts_twice")
    corpus, out, ref, ents = S.make_input(base, ["v2_parts_repeat_twice"])
    return L.run_convert(base, S.sample_params(ref, 1), corpus=corpus, out=out), ents


@pytest.fixture(scope="module")
def parts_once(tmp_path_factory) -> S.V2Run:
    return S.run_tampered(tmp_path_factory.mktemp("parts_once"), ["v2_parts_repeat_once"], None)


def test_parts_repeat_twice_not_isolated(parts_twice):
    """ⓐ 머리말과 같은 글이 그 쪽에 실제로 두 번 인쇄 — 텍스트층 사본 2 = 출력 사본 2 → 격리 없음(본문 제목·쪽 부속 둘 다 남음).
    문서 검사(doc_check)뿐 아니라 산출물 사후 검사(postcheck)도 같은 판 2 판정이어야 실행이 성공함."""
    run, ents = parts_twice
    assert run.rc == 0 and run.art is not None, f"실행 실패(사후 검사가 판 1 판정?):\n{run}"
    rec = S.rec_of(run, ents, "v2_parts_repeat_twice")
    S.not_isolated(rec)
    assert _ns_in(S.REP_H, S.block_texts(rec, 1)), S.block_texts(rec, 1)
    assert ("header", S.ns(S.REP_H)) in {(r, S.ns(t)) for _, r, t in S.parts_of(rec, 1)}


def test_parts_repeat_once_not_isolated(parts_once):
    """ⓑ 텍스트층에 한 번뿐인 머리말 — 정상 병합은 통과(본문에 없음)."""
    rec = parts_once.rec("v2_parts_repeat_once")
    S.not_isolated(rec)
    assert not _ns_in(S.REP_H, S.block_texts(rec, 1))
    assert parts_once.m()["pdf2md.doc_check_failures"] == {}


@pytest.mark.slow
def test_parts_repeat_real_mix_still_isolated(tmp_path):
    """음성 대조(S-parts-repeat ⓑ): 병합이 머리말 블록을 쪽 부속과 본문 **둘 다**에 넣는 사본 → ⓑ 가 doc_check:pdf2md.no_parts_in_body 로 격리."""
    src = L.copy_src(tmp_path)
    old = '                out.parts.append({"page": view.page, "role": role, "text": text})\n                st[f"part_{role}"] += 1\n'
    L.mutate(
        src,
        "merge.py",
        old,
        old
        + '                if role == "header":\n'
        + '                    out.blocks.append(OutBlock("text", text, tuple(blk.bbox), n_lines=1))\n',
    )
    r = S.run_tampered(tmp_path / "run", ["v2_parts_repeat_once"], None, src=src)
    rec = r.rec("v2_parts_repeat_once")
    assert (rec.get("failure") or {}).get("code") == "doc_check:pdf2md.no_parts_in_body", (
        rec["triage"],
        rec.get("failure"),
    )


# ── S-legacy · S-legacy-flag(판 2 기대값, 종단) ───────────────────────────────────────────────────────────

LEGACY_NAMES = ["legacy_short", "long_text", "scan_only"]
LEGACY_MODES = {"false": False, "true": True, "null": None}
LEGACY_MEASURE = {
    "false": {
        "computed": True,
        "mode": "exclude",
        "flagged": 2,
        "excluded": 1,
        "revived": 0,
        "also_new_rule": 1,
    },
    "true": {
        "computed": True,
        "mode": "revive",
        "flagged": 2,
        "excluded": 0,
        "revived": 1,
        "also_new_rule": 1,
    },
    "null": {
        "computed": False,
        "mode": None,
        "flagged": None,
        "excluded": None,
        "revived": None,
        "also_new_rule": None,
    },
}


@pytest.fixture(scope="module")
def legacy(tmp_path_factory) -> dict[str, tuple[L.Run, dict]]:
    out = {}
    for key, val in LEGACY_MODES.items():
        base = tmp_path_factory.mktemp(f"legacy_{key}")
        corpus, o, ref, ents = L.make_input(base, LEGACY_NAMES)
        p = S.sample_params(ref, len(LEGACY_NAMES), revive_prior_ocr_only=val)
        run = L.run_convert(base, p, corpus=corpus, out=o)
        assert run.rc == 0 and run.art is not None, run
        out[key] = (run, ents)
    return out


def _lrec(legacy, mode: str, name: str) -> dict:
    run, ents = legacy[mode]
    return S.rec_of(run, ents, name)


@pytest.mark.parametrize("mode", list(LEGACY_MODES))
def test_legacy_records(legacy, mode):
    """S-legacy: false → ocr_only + prior_ocr_only · true → 변환(exclude_reason null) + flag prior_ocr_only · null → 변환·flag 없음."""
    r = _lrec(legacy, mode, "legacy_short")
    if mode == "false":
        assert r["triage"]["exclude_reason"] == "ocr_only", r["triage"]
        assert {"ocr_only", "prior_ocr_only"} <= _flags(r), r["triage"]
        assert r["quality"]["file_class"] == "prior_ocr_only"
    elif mode == "true":
        assert r["triage"]["exclude_reason"] is None, r["triage"]
        assert "prior_ocr_only" in _flags(r), r["triage"]
        assert r["quality"]["file_class"] == "text"
    else:
        assert r["triage"]["exclude_reason"] is None and "prior_ocr_only" not in _flags(r), r[
            "triage"
        ]
    long = _lrec(legacy, mode, "long_text")
    assert long["triage"]["exclude_reason"] is None and "prior_ocr_only" not in _flags(long)


@pytest.mark.parametrize("mode", ["false", "true"])
def test_legacy_flag_on_already_excluded(legacy, mode):
    """S-legacy-flag: 옛 규칙에도 새 규칙(스캔본)에도 걸리는 문서 — false·true 모두 ocr_only(file_class scan_only) + flag 둘 다(D2-0190 ③)."""
    r = _lrec(legacy, mode, "scan_only")
    assert r["triage"]["exclude_reason"] == "ocr_only", r["triage"]
    assert {"ocr_only", "prior_ocr_only"} <= _flags(r), r["triage"]
    assert r["quality"]["file_class"] == "scan_only"


@pytest.mark.parametrize("mode", list(LEGACY_MODES))
def test_legacy_measure(legacy, mode):
    """measure `pdf2md.prior_ocr_only`(§2.6): 세 모드의 여섯 값, computed 이면 flagged = excluded + revived + also_new_rule."""
    run, _ = legacy[mode]
    got = L.measures(run.art).get("pdf2md.prior_ocr_only")
    assert got == LEGACY_MEASURE[mode], f"{mode}: {got} ≠ {LEGACY_MEASURE[mode]}"


def test_legacy_file_classes_counts_flag(legacy):
    """`file_classes.prior_ocr_only` = flag 수(false·true 2 — 빠졌는지와 무관, null 0)."""
    got = {
        k: L.measures(r.art)["pdf2md.file_classes"]["prior_ocr_only"]
        for k, (r, _) in legacy.items()
    }
    assert got == {"false": 2, "true": 2, "null": 0}, got


# ── 계약 판 2 일치 ──────────────────────────────────────────────────────────────────────────────────────


def _toolspec_check(src: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")}
    env["PYTHONPATH"] = os.pathsep.join([str(src), *filter(None, [os.environ.get("PYTHONPATH")])])
    return subprocess.run(
        [sys.executable, "-m", "pmodel_pdf2md", "toolspec", "--check"],
        cwd=str(L.ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _resolved_body(art: Path) -> dict:
    lines = (art / "resolved_config.yaml").read_text(encoding="utf-8").splitlines()
    return json.loads("\n".join(ln for ln in lines if not ln.lstrip().startswith("#")))


def test_contract_version_agrees(legacy):
    """tool.toml · params.CONTRACT_VERSION · 산출 manifest · resolved_config 가 모두 2, `toolspec --check` 「같음」."""
    tool = tomllib.loads((L.SRC.parent / "tool.toml").read_text(encoding="utf-8"))
    params_src = (L.SRC / "pmodel_pdf2md/params.py").read_text(encoding="utf-8")
    m = re.search(r"^CONTRACT_VERSION\s*=\s*(\d+)", params_src, re.M)
    run, _ = legacy["null"]
    got = {
        "tool.toml": tool["tool"]["contract_version"],
        "params": int(m.group(1)) if m else None,
        "manifest": L.manifest(run.art)["contract_version"],
        "resolved_config": _resolved_body(run.art).get("contract_version"),
    }
    assert set(got.values()) == {2}, got
    r = _toolspec_check(L.SRC)
    assert r.returncode == 0 and "같음" in r.stdout, (
        r.returncode,
        r.stdout[-1500:],
        r.stderr[-1500:],
    )


def test_tool_version_agrees(legacy):
    """M9: 도구 판 = tool.toml · pyproject.toml · __init__.__version__ · 산출 manifest(producer.tool_version) · resolved_config 가 모두 같고
    지금 도구 판(0.3.0, D2-0240)과 같음(소스가 바뀐 도구가 옛 판 이름으로 남지 않음)."""
    root = L.SRC.parent
    tool = tomllib.loads((root / "tool.toml").read_text(encoding="utf-8"))
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    init_src = (L.SRC / "pmodel_pdf2md/__init__.py").read_text(encoding="utf-8")
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', init_src, re.M)
    run, _ = legacy["null"]
    got = {
        "tool.toml": tool["tool"]["version"],
        "pyproject": pyproject["project"]["version"],
        "__init__": m.group(1) if m else None,
        "manifest": L.manifest(run.art)["producer"]["tool_version"],
        "resolved_config": _resolved_body(run.art).get("tool_version"),
    }
    assert set(got.values()) == {tool["tool"]["version"]}, got


# ── S-report-legacy ─────────────────────────────────────────────────────────────────────────────────────

REPORT_MEASURES = {
    "c_false": {
        "computed": False,
        "mode": None,
        "flagged": None,
        "excluded": None,
        "revived": None,
        "also_new_rule": None,
    },
    "c_v1": None,  # measure 없음(계약 판 1 산출물)
    "c_zero": {
        "computed": True,
        "mode": "revive",
        "flagged": 0,
        "excluded": 0,
        "revived": 0,
        "also_new_rule": 0,
    },
}
REPORT_PHRASE = {"c_false": "셈 안 함", "c_v1": "이 판은 세지 않음", "c_zero": "0(셈)"}


@pytest.mark.slow
def test_report_legacy_three_phrases(tmp_path):
    """S-report-legacy: 보고 스크립트에 산출물 셋(computed false / measure 없음 / computed true·flagged 0) → 「셈 안 함」·「이 판은 세지 않음」·「0(셈)」."""
    repo, src, corpus, p = RT._setup(tmp_path)
    base = RT._run(tmp_path, repo, src, corpus, p, "a")
    arts = []
    for name, meas in REPORT_MEASURES.items():
        d = base.parent / name
        shutil.copytree(base, d)
        mp = d / "measures.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m.pop("pdf2md.prior_ocr_only", None)
        if meas is not None:
            m["pdf2md.prior_ocr_only"] = meas
        mp.write_text(json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        arts.append(d)
    RT._report(repo, arts, tmp_path / "rep")
    md = (tmp_path / "rep/REPORT.md").read_text(encoding="utf-8")
    got = {}
    for sec in md.split("\n## ")[1:]:
        name = next((n for n in REPORT_MEASURES if f"/{n}`" in sec), None)
        if name is None:
            continue
        line = next((ln for ln in sec.splitlines() if "판 2 계측:" in ln), "")
        got[name] = line.split("판 2 계측:", 1)[1].strip() if line else None
    assert got == REPORT_PHRASE, got


# ── S-aux-select ────────────────────────────────────────────────────────────────────────────────────────

AUX_OUT = "recipes/police/pilots/pdf2md_pilot_legacy_2026-10.tsv"
MAIN_OUT = "recipes/police/pilots/pdf2md_pilot_2026-10.tsv"
TRUTH_REL = "work/research/2026-10-23_pdf2md_baseline/pilot_truth.jsonl"


def _select(repo: Path, *extra: str) -> subprocess.CompletedProcess:
    r = subprocess.run(
        [sys.executable, "-I", str(PS.SCRIPT), "--repo", str(repo), "--no-verify", *extra],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return r


def _truth_row(
    path: str,
    *,
    flag: bool = True,
    fc: str = "text",
    script: str = "ko",
    source: str = "kci",
    old_flag: bool = True,
) -> dict:
    return {
        "path": path,
        "source": source,
        "script": script,
        "bytes": 100,
        "legacy": {"old_flag": old_flag, "expect_flag_pdf2md": flag},
        "expect": {"file_class": fc},
    }


def _aux_repo(
    tmp_path: Path, q: list[str], extra_census: list[str], same_bytes: dict[str, str] | None = None
):
    """합성 저장소: 본 목록 재료 + 보조 후보 census 행 q·extra_census(sha256 = 경로의 sha, same_bytes[a] = b 면 a 는 b 와 같은 바이트)
    → (repo, census 행, 본 목록 바이트)."""
    repo = tmp_path / "repo"
    extra = [PS._row("kci", p, in_scope=False) for p in [*q, *extra_census]]
    by_path = {r["path"]: r for r in extra}
    for a, b in (same_bytes or {}).items():
        by_path[a]["sha256"] = by_path[b]["sha256"]
    PS._materials(repo)
    cen = repo / "work/research/2026-10-23_pdf_census/census_files.jsonl"
    cen.write_text(
        cen.read_text(encoding="utf-8")
        + "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in extra),
        encoding="utf-8",
    )
    _select(repo)
    main0 = (repo / MAIN_OUT).read_bytes()
    return repo, extra, main0


def _write_truth(repo: Path, truth: list[dict]) -> None:
    (repo / TRUTH_REL).parent.mkdir(parents=True, exist_ok=True)
    (repo / TRUTH_REL).write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in truth), encoding="utf-8"
    )


def test_aux_select_from_truth(tmp_path):
    """S-aux-select(§5.4.1): 조건 = source kci ∧ legacy.expect_flag_pdf2md ∧ expect.file_class ∈ {text, mixed} ∧ 본 목록 밖 → 경로 sha 순 →
    같은 바이트는 첫 파일만 → 앞 10행. 조건 밖 행(표시 기대 없음·옛 표지만·garbled·scan_only·kci 아닌 원천·본 목록)은 들지 않음.
    stratum kci_prior_ocr_revivable · script = 정답지 · sha256·size = census, 두 번 생성 바이트 같음, 본 목록 파일은 바뀌지 않음."""
    q = [f"{PS.KCI}lg{i:02d}.pdf" for i in range(13)]
    outside = {
        "scan": f"{PS.KCI}lg_scan.pdf",
        "noexp": f"{PS.KCI}lg_noexp.pdf",  # 옛 표지는 붙었지만 이 도구 규칙은 표시하지 않을 문서(expect_flag_pdf2md = false)
        "garbled": f"{PS.KCI}lg_garbled.pdf",  # 새 규칙으로도 남지 않음
        "manual": f"{PS.KCI}lg_manual.pdf",  # 원천이 kci 가 아님
    }
    # 같은 바이트: 정렬 순서 셋째 파일이 둘째와 같은 바이트(sha256) → 셋째는 빠지고 뒤 파일이 한 칸씩 올라옴
    order = sorted(q, key=PS.pkey)
    dup = order[2]
    repo, extra, main0 = _aux_repo(tmp_path, q, list(outside.values()), {dup: order[1]})
    c_sha = {r["path"]: r["sha256"] for r in extra}
    _, sel = PS._tsv(main0)
    main_kci = sorted((r["path"] for r in sel if r["source"] == "kci"), key=PS.pkey)[0]
    truth = [
        _truth_row(p, fc="mixed" if i % 2 else "text", script="latin" if i % 3 == 0 else "ko")
        for i, p in enumerate(q)
    ]
    truth += [
        _truth_row(main_kci),
        _truth_row(outside["scan"], fc="scan_only"),
        _truth_row(outside["noexp"], flag=False),
        _truth_row(outside["garbled"], fc="garbled"),
        _truth_row(outside["manual"], source="police_manual"),
    ]
    _write_truth(repo, truth)
    _select(repo, "--legacy-aux")
    aux = repo / AUX_OUT
    assert aux.is_file(), "보조 목록이 만들어지지 않음(정답지가 아니라 census prior_fix 를 보는가?)"
    a1 = aux.read_bytes()
    assert (repo / MAIN_OUT).read_bytes() == main0, "--legacy-aux 가 본 목록 파일을 바꿈"
    _select(repo, "--legacy-aux")
    assert aux.read_bytes() == a1, "두 번 생성한 보조 목록 바이트가 다름"
    head, rows = PS._tsv(a1)
    want = [p for p in order if p != dup][:10]
    assert [r["path"] for r in rows] == want, [r["path"] for r in rows]
    assert {r["stratum"] for r in rows} == {"kci_prior_ocr_revivable"}, {r["stratum"] for r in rows}
    t_script = {t["path"]: t["script"] for t in truth}
    for r in rows:
        assert r["source"] == "kci" and r["script"] == t_script[r["path"]], r
        assert r["sha256"] == c_sha[r["path"]] and r["size"] == "100", r
    got_paths = {r["path"] for r in rows}
    assert not got_paths & {*outside.values(), main_kci, dup}, got_paths & set(outside.values())
    assert any("모자람: 없음" in h for h in head), head


def test_aux_select_shortfall_noted_in_header(tmp_path):
    """조건에 드는 문서가 10편이 안 되면 있는 만큼만 고르고 모자란 수를 머리 주석에 적는다(§5.4.1)."""
    q = [f"{PS.KCI}lg{i:02d}.pdf" for i in range(4)]
    repo, _, _ = _aux_repo(tmp_path, q, [])
    _write_truth(repo, [_truth_row(p) for p in q])
    _select(repo, "--legacy-aux")
    head, rows = PS._tsv((repo / AUX_OUT).read_bytes())
    assert len(rows) == 4, rows
    assert any("모자람: 6편" in h for h in head), head


# ── 문서 단위 병렬(D2-0226 ③, 종단) ──────────────────────────────────────────────────────────────────────

# 0_long_40p: 40쪽이라 처리가 가장 늦게 끝나는 문서를 id 순 맨 앞에 둠 — 완료 순서로 모으면 순서가 바뀌게(음성 대조가 실제로 갈리게)
PAR_RENAME = {"long_40p": "0_long_40p.pdf"}
PAR_GOOD = [
    "long_40p",
    "two_column",
    "spacing_mix",
    "mixed_10p",
    "parts",
    "line_ends",
    "nfd",
    "long_text",
]
PAR_BROKEN = ["truncated", "html_as_pdf", "drm", "scan_only"]


def _par_run(base: Path, names: list[str], workers: str) -> tuple[L.Run, dict]:
    corpus, out, ref, ents = L.make_input(base, names, rename=PAR_RENAME)
    run = L.run_convert(
        base,
        S.sample_params(ref, len(names)),
        corpus=corpus,
        out=out,
        extra_env={WORKERS_ENV: workers},
        tag=f"w{workers}",
    )
    assert run.rc == 0 and run.art is not None, run
    return run, ents


@pytest.fixture(scope="module")
def par(tmp_path_factory) -> dict[str, tuple[L.Run, dict]]:
    names = PAR_GOOD + PAR_BROKEN
    return {
        "w1": _par_run(tmp_path_factory.mktemp("par_w1"), names, "1"),
        "w4": _par_run(tmp_path_factory.mktemp("par_w4"), names, "4"),
        "clean_w4": _par_run(tmp_path_factory.mktemp("par_clean"), PAR_GOOD, "4"),
    }


def _shards(art: Path) -> dict[str, bytes]:
    return {p.relative_to(art).as_posix(): p.read_bytes() for p in sorted(art.rglob("shard_*"))}


def test_parallel_workers_1_vs_4_same_bytes(par):
    """같은 입력을 WORKERS=1·4 로: content_id 같음, 레코드 샤드 바이트 같음(문서 순서 포함)."""
    (a, _), (b, _) = par["w1"], par["w4"]
    ma, mb = L.manifest(a.art), L.manifest(b.art)
    assert ma["content_id"] == mb["content_id"], (ma["content_id"], mb["content_id"])
    sa, sb = _shards(a.art), _shards(b.art)
    assert sa and sa == sb, "레코드 샤드 바이트가 다름"


def test_parallel_broken_docs_isolated_rest_same(par):
    """깨진 문서가 섞여도: 깨진 문서의 격리 사유가 WORKERS=1·4 에서 같고, 나머지 문서 레코드는 깨진 문서 없이 돌린 실행과 같음."""
    (a, ents), (b, _), (c, _) = par["w1"], par["w4"], par["clean_w4"]
    ra, rb, rc = L.records(a.art), L.records(b.art), L.records(c.art)
    for n in PAR_BROKEN:
        sid = f"raw:{ents[n]['rel']}"
        ka = (ra[sid]["triage"]["exclude_reason"], (ra[sid].get("failure") or {}).get("code"))
        kb = (rb[sid]["triage"]["exclude_reason"], (rb[sid].get("failure") or {}).get("code"))
        assert ka == kb and ka[0] is not None, (n, ka, kb)
    for n in PAR_GOOD:
        sid = f"raw:{ents[n]['rel']}"
        assert rb[sid] == rc[sid], f"{n}: 깨진 문서와 함께 돌린 레코드가 혼자 돌린 것과 다름"


def test_parallel_worker_cap_64(monkeypatch):
    """프로세스 수 = min(CPU, env, 64) — 코어 256·env 없음/999 에서 64, env 4 에서 4."""
    from pmodel_pdf2md import run as RUN

    monkeypatch.setattr(RUN.os, "cpu_count", lambda: 256)
    monkeypatch.delenv(WORKERS_ENV, raising=False)
    assert RUN._n_workers() == 64
    monkeypatch.setenv(WORKERS_ENV, "999")
    assert RUN._n_workers() == 64
    monkeypatch.setenv(WORKERS_ENV, "4")
    assert RUN._n_workers() == 4


# ── 음성 대조(slow) ─────────────────────────────────────────────────────────────────────────────────────


def _t(name: str) -> str:
    return f"{THIS}::{name}"


HYP = "is_hyp = R.FPDFText_IsHyphen(tp, i) == 1"
GEN = '                pending_sep = _better_sep(pending_sep, "gen")\n'
CONTROLS = [
    (
        "S-hyphen: 하이픈 표시를 공백 글리프로 다루는 사본(판 1)",
        "textlayer.py",
        HYP,
        "is_hyp = False",
        [_t("test_hyphen_engine_joined_is_restored"), _t("test_hyphen_measures")],
    ),
    (
        "S-hyphen: 표시 대신 글자값 U+0002 로 가르는 사본",
        "textlayer.py",
        HYP,
        "is_hyp = u == 2",
        [_t("test_hyphen_u0002_space_glyph_page_stays_space")],
    ),
    (
        "S-inline: 줄 안에서 엔진 공백을 그대로 두는 사본(판 1)",
        "merge.py",
        "                adjacent = prev_tc >= 0 and cur_tc >= 0 and cur_tc == prev_tc + 1\n",
        "                adjacent = False\n",
        [_t("test_inline_spaces_follow_text_layer")],
    ),
    (
        "S-inline: 생성 공백을 버리는 사본",
        "merge.py",
        GEN,
        "                pass\n",
        [_t("test_inline_spaces_follow_text_layer")],
    ),
    (
        "S-inline-respace: 재추출 블록에 줄 안 공백을 넣는 사본",
        "merge.py",
        "                text, ends, last_sp = rs, rends, assigned[-1].space_after\n",
        "                text, ends, last_sp = al.text, al.line_ends, al.last_space_after\n",
        [_t("test_inline_respace_respaced_blocks")],
    ),
    (
        "S-inline-respace: 남긴 블록에서 생성 공백을 버리는 사본",
        "merge.py",
        GEN,
        "                pass\n",
        [_t("test_inline_respace_kept_block_restores_generated_space")],
    ),
    (
        "S-inline-respace: 남긴 블록에서도 가름 없는 자리의 엔진 공백을 지우는 사본(D2-0223 ② 되돌림 전)",
        "merge.py",
        "                    elif keep_engine_none and gap_spaces > 0:\n",
        "                    elif False:\n",
        [_t("test_inline_respace_kept_block_restores_generated_space")],
    ),
    (
        "S-inline: restored 를 from_raw + from_generated 로 세는 사본(M4 이전)",
        "merge.py",
        "                        if gap_spaces == 0:  # 엔진이 붙여 놓은 것을 되살림(이미 띄운 자리는 셈 밖)\n",
        "                        if True:\n",
        [_t("test_inline_measure_contract_shape")],
    ),
    (
        "S-letterspaced: 한 글자 토막에 엔진 판단을 두는 사본",
        "merge.py",
        '                    if sep_type in ("raw", "gen"):\n',
        '                    if sep_type in ("raw", "gen") and not (_is_single_korean(chars[prev_tc].ch) and _is_single_korean(chars[cur_tc].ch)):\n',
        [_t("test_letterspaced_kept_as_text_layer")],
    ),
    (
        "S-band: 옮기지 않는 사본",
        "merge.py",
        "                                reclassify = True\n",
        "                                reclassify = False\n",
        [_t("test_band_blocks_moved_to_parts")],
    ),
    (
        "S-band: 지우는 사본",
        "merge.py",
        '                                po.parts.append({"page": pg, "role": role, "text": raw_text})\n',
        "                                pass\n",
        [_t("test_band_blocks_moved_to_parts")],
    ),
    (
        "S-band-guard: 지킴 조건을 뺀 사본",
        "merge.py",
        '                            if blk.kind == "heading" and first_body_page.get(nt) == pg:\n',
        "                            if False:\n",
        [_t("test_band_guard_keeps_first_heading_and_digits")],
    ),
    (
        "S-band-guard: 숫자만인 글도 접어 견주는 사본",
        "merge.py",
        "                        if is_all_digit:\n",
        "                        if False:\n",
        [_t("test_band_guard_keeps_first_heading_and_digits")],
    ),
    (
        "S-parts-repeat ⓐ: 판 1 의 글 일치 판정 사본",
        "checks.py",
        '        "pdf2md.no_parts_in_body": parts_in_body_problems(r, layers),\n',
        '        "pdf2md.no_parts_in_body": parts_in_body_problems(r),\n',
        [_t("test_parts_repeat_twice_not_isolated")],
    ),
    (
        "S-legacy: true 에서 옛 규칙을 건너뛰는 사본(판 1)",
        "triage.py",
        '    if cfg.revive_prior_ocr_only is not None and verdict != "broken":\n',
        '    if cfg.revive_prior_ocr_only is False and verdict != "broken":\n',
        [_t("test_legacy_records[true]")],
    ),
    (
        "S-legacy: true 에서 빼는 사본",
        "triage.py",
        "            cfg.revive_prior_ocr_only is False\n            and prior_hit\n",
        "            cfg.revive_prior_ocr_only is not None\n            and prior_hit\n",
        [_t("test_legacy_records[true]")],
    ),
    (
        "S-legacy: null 을 0 으로 적는 사본",
        "run.py",
        '            "flagged": None,\n',
        '            "flagged": 0,\n',
        [_t("test_legacy_measure[null]")],
    ),
    (
        "S-legacy-flag: 이미 빠진 파일에 표시를 건너뛰는 사본",
        "triage.py",
        '        flags = ["ocr_only"] + (["prior_ocr_only"] if prior_hit else [])\n',
        '        flags = ["ocr_only"]\n',
        [
            _t("test_legacy_flag_on_already_excluded[false]"),
            _t("test_legacy_flag_on_already_excluded[true]"),
        ],
    ),
    (
        "계약 판: params.CONTRACT_VERSION 만 1 로 둔 사본",
        "params.py",
        "CONTRACT_VERSION = 2\n",
        "CONTRACT_VERSION = 1\n",
        [_t("test_contract_version_agrees")],
    ),
    (
        "병렬: 완료 순서로 모으고 마지막 id 정렬도 뺀 사본",
        "run.py",
        None,  # 여러 자리 — _parallel_mutation
        None,
        [_t("test_parallel_workers_1_vs_4_same_bytes")],
    ),
]


def _parallel_mutation(src: Path) -> None:
    """병렬 대조: 두 단계 모두 완료 순서(as_completed)로 모으고, 마지막 id 정렬도 뺌. 정렬만 남기면 출력이 같아 대조가 무의미(제품의 마지막
    정렬이 순서를 지킴 — 그것도 지켜야 할 자리)."""
    L.mutate(
        src,
        "run.py",
        "                    preps = [f.result() for f in futs]\n",
        "                    preps = [f.result() for f in concurrent.futures.as_completed(futs)]\n",
    )
    L.mutate(
        src,
        "run.py",
        "                    results = [f.result() for f in futs]\n",
        "                    results = [f.result() for f in concurrent.futures.as_completed(futs)]\n",
    )
    L.mutate(
        src,
        "run.py",
        '    order = sorted(range(len(recs)), key=lambda i: recs[i]["id"])\n',
        "    order = list(range(len(recs)))\n",
    )


@pytest.fixture(scope="module")
def baseline_outcomes(tmp_path_factory) -> dict[str, str]:
    """대조 대상 시험을 원본 제품으로 한 번 돌린 결과(이름 → passed/failed) — 원본에서 이미 실패하는 대상은 대조가 무의미."""
    targets = sorted({t for c in CONTROLS for t in c[4]} | {_t("test_report_legacy_three_phrases")})
    xml = tmp_path_factory.mktemp("baseline") / "junit.xml"
    env = {k: v for k, v in os.environ.items() if k not in ("PDF2MD_TE_SRC", "PDF2MD_TE_REPORT")}
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-socket",
            "-m",
            "not gpu and not network",
            f"--junitxml={xml}",
            *targets,
        ],
        cwd=str(L.ROOT),
        env={**env, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )
    assert xml.is_file(), r.stdout[-3000:] + r.stderr[-2000:]
    out = {}
    for tc in ET.parse(xml).getroot().iter("testcase"):
        bad = any(ch.tag in ("failure", "error") for ch in tc)
        skipped = any(ch.tag == "skipped" for ch in tc)
        out[tc.get("name")] = "failed" if bad else ("skipped" if skipped else "passed")
    return out


def _vacuous(baseline: dict[str, str], targets: list[str]) -> list[str]:
    names = [t.split("::", 1)[1] for t in targets]
    return [f"{n}={baseline.get(n, '없음')}" for n in names if baseline.get(n) != "passed"]


@pytest.mark.slow
@pytest.mark.parametrize("name,rel,old,new,targets", CONTROLS, ids=[c[0] for c in CONTROLS])
def test_negative_control_v2(tmp_path, baseline_outcomes, name, rel, old, new, targets):
    src = L.copy_src(tmp_path)
    if old is None:
        _parallel_mutation(src)
    else:
        L.mutate(src, rel, old, new)
    vac = _vacuous(baseline_outcomes, targets)
    if vac:
        pytest.xfail(f"원본에서 대상 시험이 이미 통과하지 않음 — 대조 무의미: {vac}")
    r = S.sub_pytest(targets, {"PDF2MD_TE_SRC": str(src)})
    print(f"\n[음성 대조] {name}: rc={r.returncode}", *S.summary(r.stdout), sep="\n  ")
    assert r.returncode == 1, (
        f"{name}: 깨뜨린 사본인데 대상 시험이 실패하지 않음(rc={r.returncode})\n{r.stdout[-3000:]}"
    )


UNIT_MERGE = "tools/pdf2md/tests/unit/test_merge.py::"


def _unit_pytest(src: Path, nodes: list[str]) -> subprocess.CompletedProcess:
    """단위 시험(설치된 제품을 프로세스 안에서 import)을 사본으로 돌림 — PYTHONPATH 맨 앞의 사본이 설치본을 가림(그 사실도 확인)."""
    env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": os.pathsep.join([str(src), *filter(None, [os.environ.get("PYTHONPATH")])]),
    }
    who = subprocess.run(
        [sys.executable, "-c", "import pmodel_pdf2md.merge as m; print(m.__file__)"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert who.stdout.strip().startswith(str(src)), (who.stdout, who.stderr[-800:])
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "", *nodes],
        cwd=str(L.ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def _unit_control(tmp_path: Path, name: str, old: str, new: str, nodes: list[str]) -> None:
    """음성 대조(단위 시험 대상): 원본에서는 대상 단위 시험이 통과하고, 깨뜨린 사본에서는 대상마다 실패해야 함."""
    base = _unit_pytest(L.SRC, nodes)
    assert base.returncode == 0, (
        f"원본에서 대상이 통과하지 않음 — 대조 무의미:\n{base.stdout[-2000:]}"
    )
    src = L.copy_src(tmp_path)
    L.mutate(src, "merge.py", old, new)
    r = _unit_pytest(src, nodes)
    print(f"\n[음성 대조] {name}: rc={r.returncode}", *S.summary(r.stdout), sep="\n  ")
    failed = {
        ln.split(" ", 1)[1].split(" ")[0]
        for ln in r.stdout.splitlines()
        if ln.startswith("FAILED ")
    }
    assert r.returncode == 1 and failed == set(nodes), (
        name,
        r.returncode,
        failed,
        r.stdout[-3000:],
    )


@pytest.mark.slow
def test_negative_control_respaced_text_ignores_generated_space(tmp_path):
    """음성 대조(M1·D2-0226 ①): 재추출 문자열이 pdfium 생성 공백을 모르는 사본 → 생성 공백 자리가 붙음. pdfium 은 글자 간격 0.2em 이상에서만 공백을
    만들어 종단 합성 PDF 로는 문턱 0.15em 과 가를 수 없으므로(§10 S-inline-respace), 이 자리를 지키는 단위 시험 둘 — respaced_text 직접,
    merge_page 를 거친 재추출 블록 — 이 사본에서 실패하는지 본다."""
    _unit_control(
        tmp_path,
        "M1 재추출 문자열이 생성 공백을 버림",
        '                or p.sep != "none"\n',
        "                or False\n",
        [
            UNIT_MERGE + "test_respaced_text_treats_generated_space_as_space",
            UNIT_MERGE + "test_inline_stats_not_added_for_replaced_block_but_added_for_kept_block",
        ],
    )


@pytest.mark.slow
def test_negative_control_replaced_block_inline_stats(tmp_path):
    """음성 대조(M4): 재추출 문자열로 바뀐 블록의 줄 안 공백도 세는 사본 → 바뀐 블록이 inline_spaces·letterspaced 에 들어감. 종단 합성 PDF 에서는
    바뀐 블록에 원문·생성 공백이 없어(재추출 대상 쪽은 공백이 사라진 쪽) 가를 수 없으므로 그 자리를 지키는 단위 시험이 사본에서 실패하는지 본다."""
    _unit_control(
        tmp_path,
        "M4 바뀐 블록도 inline_spaces 에 더함",
        "        if not replaced:\n            for k2, v2 in al.inline_spaces.items():",
        "        if True:\n            for k2, v2 in al.inline_spaces.items():",
        [UNIT_MERGE + "test_inline_stats_not_added_for_replaced_block_but_added_for_kept_block"],
    )


@pytest.mark.slow
def test_negative_control_kept_block_ignores_raw_and_generated_spaces(tmp_path):
    """음성 대조(D2-0226 ① 남긴 블록): 남긴 블록에서 원문·생성 공백 가름을 버리는(엔진 공백만 따르는) 사본 → 남긴 블록 단위 시험이 실패."""
    _unit_control(
        tmp_path,
        "남긴 블록이 텍스트층 가름을 버림",
        '                    if sep_type in ("raw", "gen"):\n',
        "                    if False:\n",
        [UNIT_MERGE + "test_kept_block_keeps_raw_and_generated_spaces_even_when_engine_joined"],
    )


@pytest.mark.slow
def test_negative_control_report_legacy_same_zero(tmp_path, baseline_outcomes):
    """S-report-legacy: 세 경우를 같은 「0」으로 적는 보고 스크립트 사본 → 실패."""
    rep = tmp_path / "pilot_report.py"
    s = (L.ROOT / "tools/pdf2md/src/pmodel_pdf2md/pilot_report.py").read_text(encoding="utf-8")
    for ph in ('"이 판은 세지 않음"', '"셈 안 함"', '"0(셈)"'):
        assert s.count(ph) == 1, (
            f"보고 스크립트에 대상 글 {ph} 가 {s.count(ph)}번 — 대조를 새 줄에 맞춰야 함"
        )
        s = s.replace(ph, '"0"')
    rep.write_text(s, encoding="utf-8")
    target = [_t("test_report_legacy_three_phrases")]
    vac = _vacuous(baseline_outcomes, target)
    if vac:
        pytest.xfail(f"원본에서 대상 시험이 이미 통과하지 않음 — 대조 무의미: {vac}")
    r = S.sub_pytest(target, {"PDF2MD_TE_REPORT": str(rep)})
    print(
        "\n[음성 대조] 보고 세 문구를 「0」으로:",
        f"rc={r.returncode}",
        *S.summary(r.stdout),
        sep="\n  ",
    )
    assert r.returncode == 1, r.stdout[-3000:]


@pytest.mark.slow
def test_negative_control_toolspec_detects_version_skew(tmp_path):
    """계약 판: params.CONTRACT_VERSION 만 1 인 사본 → `toolspec --check` 가 「같음」이 아님(종료 코드 ≠ 0)."""
    src = L.copy_src(tmp_path)
    L.mutate(src, "params.py", "CONTRACT_VERSION = 2\n", "CONTRACT_VERSION = 1\n")
    r = _toolspec_check(src)
    assert r.returncode != 0 and "같음" not in r.stdout, (r.returncode, r.stdout[-1500:])


# 하이픈 표시 fixture 가 쓰는 글이 판 1 의 NFC·자모 규칙에 걸리지 않음(시험 자체의 위생)
def test_v2_fixture_texts_are_nfc():
    for t in (
        *S.HY_A,
        *S.HY_B,
        *S.HY_U2,
        S.INL_EXPECT,
        S.RSP_KEPT_EXPECT,
        S.BAND_H,
        S.GUARD_T,
        S.REP_H,
    ):
        assert unicodedata.normalize("NFC", t) == t


def test_v2_fixtures_deterministic():
    """같은 생성기 두 번 = 같은 바이트(fixture 결정성)."""
    for name, fn in S.FIXTURES.items():
        assert hashlib.sha256(fn()[0]).digest() == hashlib.sha256(fn()[0]).digest(), name
