# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""종단 시험(빠른 묶음): 합성 raw_files(fixture 30개) → `convert`(engine = fake) 한 번의 산출물을 계약 §2·§3·§4·§10 으로 잰다.

기대값은 생성기 배치에서 도출한 EXPECT.json(구현을 보지 않음). 공용 md_docs 검사는 pmodel_testing.md_docs_oracle(독립 구현).
「텍스트층에 없는 글자 없음」은 생성기 정답(그 쪽에 그린 글)으로 다시 잰다 — 제품의 text_layer_only 와 독립.
"""

from __future__ import annotations

import json
import re
import tomllib
import unicodedata
from collections import Counter

import pdf2md_te_lib as L
import pytest
from pmodel_testing import md_docs_oracle as O

E = L.expect()
FAIL_REASONS = ("conversion_error", "conversion_timeout", "encrypted")
CTRL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f￾￿]|\(cid:")


def rec_of(full, name):
    rel = full["ents"][name]["rel"]
    r = full["records"].get(f"raw:{rel}")
    assert r is not None, f"{name}: 레코드가 없다(고른 행 하나 = 레코드 하나, §2.2)"
    return r


def test_run_completed(full):
    run = full["run"]
    assert run.rc == 0, str(run)
    s = run.status
    assert s["state"] == "completed" and s["error_type"] is None and s["exit_code"] == 0, s
    assert s["md"] == f"pdf2md/{L.OUT_NAME}/{full['art'].name}", (
        f"status.json md 는 출력 루트 기준 상대경로(spine.md §5.4): {s['md']}"
    )
    assert s.get("cached", {}).get("md") is False


def test_md_docs_oracle(full):
    """types.toml md_docs checks ∪ requires 전부(독립 오라클) + 공용 body_chars 정의."""
    rep = O.check_md_docs(full["art"], L.TYPES_TOML)
    assert set(O.NAMES) <= set(rep)
    assert not O.failures(rep), json.dumps(O.failures(rep), ensure_ascii=False, indent=1)[:4000]


def test_records_closed(full):
    """pdf2md.records_closed: 레코드 = 고른 행(전부 convert ∧ route = pdf2md), source_id 집합 = 행 id 집합."""
    want = {f"raw:{e['rel']}" for e in full["ents"].values()}
    assert set(full["records"]) == want
    for n, e in full["ents"].items():
        assert rec_of(full, n)["id"] == "md:" + e["rel"]


@pytest.mark.parametrize("name", sorted(L.FULL_SET))
def test_file_level_outcome(full, name):
    """파일 단위 사유·failure·flags·pages_total·page_basis(§2.2·§2.2.1)."""
    e, r = E[name], rec_of(full, name)
    tr = r["triage"]
    assert tr["exclude_reason"] == e["exclude_reason"], (
        f"{name}: exclude_reason {tr['exclude_reason']} ≠ {e['exclude_reason']}"
    )
    assert set(e["flags_include"]) <= set(tr["flags"]), (
        f"{name}: flags {tr['flags']} ⊉ {e['flags_include']}"
    )
    assert r["page_basis"] == "pdf-physical"
    assert r["extractor"] == {"tool": "pdf2md", "engine": "fake", "engine_version": "fake-1"}, r[
        "extractor"
    ]
    if e["exclude_reason"] in FAIL_REASONS:
        assert r["failure"]["code"] in [e["failure_code"], *e.get("failure_code_alt", [])], (
            f"{name}: failure.code {r['failure']} ≠ {e['failure_code']}"
        )
        d = r["failure"]["detail"]
        assert "\n" not in d and len(d) <= 200 and str(full["base"]) not in d, (
            f"detail 첫 줄 ≤ 200자·절대경로 없음: {d!r}"
        )
        assert (
            r["md"] == ""
            and r["pages_total"] is None
            and r["page_map"] == []
            and r["pages_excluded"] == []
        )
    else:
        assert r.get("failure") is None, r.get("failure")
        assert r["pages_total"] == e["pages_total"], (
            f"{name}: pages_total {r['pages_total']} ≠ {e['pages_total']}"
        )
    if "pages" in e:
        exc = {str(x["page"]): x["reason"] for x in r["pages_excluded"]}
        assert exc == e["pages"]["excluded"], (
            f"{name}: pages_excluded {exc} ≠ {e['pages']['excluded']}"
        )
        kept = [x["page"] for x in r["page_map"]]
        want = (
            [] if e["exclude_reason"] == "ocr_only" else sorted(int(k) for k in e["pages"]["kept"])
        )
        assert kept == want, f"{name}: 남은 쪽 {kept} ≠ {want}"
    if e["exclude_reason"] == "ocr_only":
        assert r["md"] == "" and r["page_map"] == [], (
            f"{name}: ocr_only 레코드는 md = '' · page_map = [](§3.2.3 ※)"
        )
        assert r.get("failure") is None
    if "file_class" in e and e["file_class"] != "broken":
        assert r["quality"].get("file_class") == e["file_class"], (
            f"{name}: quality.file_class {r['quality'].get('file_class')} ≠ {e['file_class']}"
        )
    if "encrypted_standard" in e:
        assert r["quality"].get("encrypted_standard") is e["encrypted_standard"], name


def _allowed_chars(e, page):
    """그 쪽에 생성기가 **보이게** 그린 글자(정답 다중집합) — 본문 + 머리말·꼬리말·쪽 번호."""
    k = e["pages"]["kept"][str(page)]
    parts = [k.get("header", ""), k.get("footer", ""), k.get("page_number", "")]
    return Counter(L.nonspace("".join(k["body"]) + "".join(parts)))


@pytest.mark.parametrize(
    "name",
    sorted(
        n
        for n, e in E.items()
        if e.get("pages", {}).get("kept")
        and e["exclude_reason"] is None
        and n in L.FULL_SET
        and not e.get("escape")
    ),
)
def test_page_bodies_in_reading_order(full, name):
    """남은 쪽마다 본문 범위의 공백 아닌 글자열 = 생성기 정답 문단을 읽는 순서대로 이은 것(S-2col·S-2col-interleaved·S-invisible·S-strip·
    S-spaceglyph·S-nfd·자르기 상자·U+FFFE 포함). 머리말·꼬리말·쪽 번호는 본문에 없음(S-parts), 보이지 않는 사본·상자 밖 글·▣OCR▣ 없음."""
    e, r = E[name], rec_of(full, name)
    sl = L.page_slices(r)
    for page, k in e["pages"]["kept"].items():
        got = L.nonspace(re.sub(r"<!-- figure: \d+ -->", "", sl[int(page)]))
        want = L.nonspace("".join(k["body"]))
        assert got == want, (
            f"{name} 쪽 {page}: 본문 순서·내용이 정답과 다름\n  얻음 {got[:160]}\n  정답 {want[:160]}"
        )


@pytest.mark.parametrize(
    "name",
    sorted(
        n
        for n, e in E.items()
        if e.get("pages", {}).get("kept")
        and e["exclude_reason"] is None
        and n in L.FULL_SET
        and not e.get("escape")
    ),
)
def test_text_layer_only_against_truth(full, name):
    """D2-0163 ② 수락 기준을 생성기 정답으로: 쪽마다 출력(본문 범위 + 그 쪽 page_parts)의 공백 아닌 글자 다중집합 ⊆ 그 쪽에 보이게 그린 글자."""
    e, r = E[name], rec_of(full, name)
    sl = L.page_slices(r)
    for page in e["pages"]["kept"]:
        p = int(page)
        out = Counter(L.nonspace(re.sub(r"<!-- figure: \d+ -->", "", sl[p]))) + Counter(
            L.nonspace("".join(x["text"] for x in r.get("page_parts", []) if x.get("page") == p))
        )
        extra = out - _allowed_chars(e, p)
        assert not extra, f"{name} 쪽 {page}: 텍스트층에 없는 글자 {dict(extra)}"


def test_no_control_chars_anywhere(full):
    """pdf2md.no_control_chars 를 독립으로: md·page_parts 에 C0(줄바꿈 제외)·C1·U+FFFE·U+FFFF·「(cid:」 없음(S-spaceglyph·U+FFFE fixture 포함)."""
    bad = []
    for sid, r in full["records"].items():
        for s in [r["md"], *[x["text"] for x in r.get("page_parts", [])]]:
            if m := CTRL.search(s):
                bad.append(f"{sid}: {m.group(0)!r}")
    assert not bad, bad[:20]


def test_two_column_order_measures(full):
    """S-2col: 쪽마다 단 전환 1 → column_order_suspect 없음, measure column_order 에 2단 쪽 3(two_column 2 + interleaved 1)."""
    for n in ("two_column", "two_column_interleaved"):
        for page, fl in L.page_flags(rec_of(full, n)).items():
            assert "column_order_suspect" not in fl, (n, page, fl)
    co = full["measures"]["pdf2md.column_order"]
    assert co["two_column_pages"] >= 3 and co["switches_gt_1"] == 0, co


def _boundaries(rec, page):
    """쪽 본문의 낱말 경계(공백 아닌 글자 색인 뒤) — 공백 또는 줄끝 기록 자리(줄끝 공백은 지워졌으므로)."""
    it = next(x for x in rec["page_map"] if x["page"] == page)
    le = set(rec.get("line_ends") or [])
    md, out, k = rec["md"], set(), -1
    for off in range(it["start_char"], it["end_char"]):
        ch = md[off]
        if not ch.isspace():
            k += 1
            if off + 1 in le:
                out.add(k)
        elif k >= 0:
            out.add(k)
    return out


def _truth_boundaries(words):
    out, k = set(), -1
    for w in words:
        k += len(w)
        out.add(k)
    return out


def _f1(got, want):
    tp = len(got & want)
    return 0.0 if not tp else 2 * tp / (len(got) + len(want))


def test_spacing_respaced_only_lost_pages(full):
    """S-spacing(판 1.3 — 간격은 전진 폭 상자 기준): 쪽 4(0.16em — 전진 폭 간격 1.6pt > 0.15em, pdfium 은 공백을 못 만듦)만 respaced·공백 위치
    F1 ≥ 0.99(생성기 정답). 쪽 1(0.1em — 전진 폭 간격 1.0pt 로 문턱 아래)은 재추출 못 해 spacing_fail. 정상 쪽(2)·pdfium 이 띄운 쪽(3)은 그대로."""
    e, r = E["spacing_mix"], rec_of(full, "spacing_mix")
    fl = L.page_flags(r)
    report = {}
    for page, k in e["pages"]["kept"].items():
        p = int(page)
        f1 = _f1(_boundaries(r, p), _truth_boundaries(k["words"]))
        report[p] = (fl.get(p), round(f1, 4), k["gap_em"])
    bad = [
        p
        for p, (f, f1, _) in report.items()
        if sorted(f) != sorted(e["pages"]["kept"][str(p)]["flags"])
        or (f1 < 0.99 and "spacing_fail" not in e["pages"]["kept"][str(p)]["flags"])
    ]
    assert not bad, f"쪽 → (flags, 공백 F1, 간격 em): {report} — 어긋난 쪽 {bad}"


def test_spacing_fail_flag(full):
    """S-spacing-fail: 간격이 문턱 아래(글자 상자 간격 0.1em < 0.15em)라 재추출로도 못 띄운 쪽 → page_map flags spacing_fail(P-3)."""
    r = rec_of(full, "spacing_fail")
    assert L.page_flags(r)[1] == ["spacing_fail"] or "spacing_fail" in L.page_flags(r)[1], (
        L.page_flags(r)
    )
    assert "respaced" not in L.page_flags(r)[1]


def test_space_glyph_becomes_space(full):
    """S-spaceglyph: U+0001 낱말 사이 → 출력 공백(깨짐 아님, 낱말 경계 F1 ≥ 0.99)."""
    e, r = E["space_glyph"], rec_of(full, "space_glyph")
    assert "\x01" not in r["md"]
    f1 = _f1(_boundaries(r, 1), _truth_boundaries(e["pages"]["kept"]["1"]["words"]))
    assert f1 >= 0.99, f1


def test_invisible_copy_removed(full):
    """S-invisible: 보이지 않는 제목 사본이 출력에 없음(제목은 보이는 한 벌만), invisible_chars_removed = 사본 글자 수."""
    e, r = E["invisible_text"], rec_of(full, "invisible_text")
    assert L.nonspace(r["md"]).count(e["hidden"][0]) == 1, "보이지 않는 사본이 본문에 들어감"
    assert r["quality"]["invisible_chars_removed"] == e["invisible_chars"], r["quality"]
    assert full["measures"]["pdf2md.invisible_chars_removed"] >= e["invisible_chars"]


def test_scan_pages_markers(full):
    """S-scan: 10쪽 중 3쪽 그림 → 표식 7·page_map 7·pages_excluded 3(scan_image)."""
    r = rec_of(full, "mixed_10p")
    assert (
        len(O.markers(r["md"])) == 7 and len(r["page_map"]) == 7 and len(r["pages_excluded"]) == 3
    )
    assert {x["reason"] for x in r["pages_excluded"]} == {"scan_image"}


def test_engine_not_called_for_excluded_files(full):
    """S-scanonly·S-cid·S-drm·S-hangul: 파일째 빠진 파일은 엔진 호출 0 — 호출 수 = 엔진에 가야 하는 파일 수(빈 work 라 캐시 적중 0)."""
    runs = full["measures"]["pdf2md.engine_runs"]
    want = sum(1 for n in full["ents"] if E[n]["engine_called"])
    assert runs["cache_hits"] == 0, runs
    assert runs["calls"] == want, (
        f"엔진 호출 {runs['calls']} ≠ 엔진에 가야 하는 파일 {want}(제외 파일을 엔진에 넘김?) — {runs}"
    )
    assert runs["first_ok"] == want and runs["failed"] == 0 and runs["timeouts"] == 0, runs


def test_ocr_layer_measure(full):
    """S-ocrlayer: O 쪽 2 빠짐(ocr_layer), ocr_layer_pages = 2(전체 입력에서 O 쪽은 이 fixture 뿐)."""
    assert full["measures"]["pdf2md.ocr_layer_pages"] == 2
    assert full["measures"]["pdf2md.page_classes"]["O"] == 2


def test_encrypted_standard_measure(full):
    """S-encrypt: 빈 암호로 열린 표준 암호 파일 = 1(owneronly) — 묻힌 /Encrypt(dead_encrypt)는 세지 않음."""
    assert full["measures"]["pdf2md.encrypted_standard_files"] == 1


def test_parts_and_labels(full):
    """S-parts: 쪽 부속에 역할별로(머리말·꼬리말·쪽 번호), 본문에 그 글 없음, label 217·218·219(같은 차이 3쪽)."""
    e, r = E["parts"], rec_of(full, "parts")
    parts = {(x["page"], x["role"]): L.nonspace(x["text"]) for x in r.get("page_parts", [])}
    sl = L.page_slices(r)
    for page, k in e["pages"]["kept"].items():
        p = int(page)
        assert parts.get((p, "header")) == L.nonspace(k["header"]), (p, parts)
        assert parts.get((p, "page_number")) == L.nonspace(k["page_number"]), (p, parts)
        assert parts.get((p, "footer")) == L.nonspace(k["footer"]), (p, parts)
        for t in (k["header"], k["footer"]):
            assert L.nonspace(t) not in L.nonspace(sl[p]), f"쪽 부속 글이 본문에 있음: {t}"
    labels = {x["page"]: x["label"] for x in r["page_map"]}
    assert labels == {int(p): k["label"] for p, k in e["pages"]["kept"].items()}, labels
    marks = {m[2]: m[3] for m in O.markers(r["md"])}
    assert marks == labels


def test_line_ends_recorded_and_engine_spaces_removed(full):
    """S-lineends: 블록 안 줄 바뀜마다 line_ends(코드포인트, 오름차순), 그 자리에 fake 엔진이 끼운 공백 없음 —
    텍스트층에 공백 글리프가 있던 줄끝(둘째 문단 첫 줄)만 공백이 남음."""
    e, r = E["line_ends"], rec_of(full, "line_ends")
    k = e["pages"]["kept"]["1"]
    md, le = r["md"], r.get("line_ends") or []
    assert le == sorted(le), "line_ends 오름차순"
    it = r["page_map"][0]
    off = it["start_char"]
    want, keep_space = [], None
    for i, lines in enumerate(k["lines"]):
        for j, ln in enumerate(lines):
            for ch in L.nonspace(ln):
                off = md.index(ch, off) + 1
            if j < len(lines) - 1:
                want.append(off)
                if [i, j] == k["trailing_space_line"]:
                    keep_space = off
    got = [x for x in le if it["start_char"] <= x <= it["end_char"]]
    assert got == want, f"줄끝 {got} ≠ 생성기 줄 경계 {want}"
    bad = [x for x in want if x != keep_space and md[x].isspace()]
    assert not bad, f"엔진이 끼운 줄끝 공백이 남음: {[md[x - 5 : x + 3] for x in bad]}"
    assert md[keep_space] == " ", "텍스트층에 있던 줄끝 공백은 남아야 함"


def test_strip_model_chars(full):
    """S-strip: ▣OCR▣ 없음, quality.chars_stripped = 5, flag text_stripped, measure chars_stripped.total = 5(PUA fixture 하나뿐)."""
    r = rec_of(full, "strip")
    assert "▣" not in r["md"] and "OCR" not in r["md"]
    assert r["quality"]["chars_stripped"] == 5, r["quality"]
    assert "text_stripped" in r["triage"]["flags"]
    cs = full["measures"]["pdf2md.chars_stripped"]
    assert cs["total"] == 5, cs
    assert all(not ("" <= ch <= "") for ch in r["md"]), (
        "사용자 정의 영역 글자가 남음(fake 가 바꾼 조각이라 텍스트층과 맞지 않음)"
    )


def test_nfd_output_nfc(full):
    """S-nfd: 출력 NFC(오라클 text.nfc 와 별개로 본문이 정답의 NFC 와 같음)."""
    r = rec_of(full, "nfd")
    assert unicodedata.is_normalized("NFC", r["md"])
    assert r["page_map"], (
        "NFD 한글 쪽이 쪽 판정에서 빠짐(정규화 전 글자로 판정했나 — 계약 §3.2·§3.4.2)"
    )


def _ledger_from_records(full):
    recs = list(full["records"].values())
    fe = Counter(r["triage"]["exclude_reason"] for r in recs if r["triage"]["exclude_reason"])
    pe = Counter(x["reason"] for r in recs for x in r["pages_excluded"])
    return {
        "rows_in": len(full["ents"]),
        "rows_not_routed": 0,
        "files_selected": len(full["ents"]),
        "files_sampled_out": 0,
        "files_limited_out": 0,
        "files_converted": sum(1 for r in recs if r["triage"]["exclude_reason"] is None),
        "files_excluded": dict(fe),
        "files_failed": dict(
            Counter(r["failure"]["code"].split(":", 1)[0] for r in recs if r.get("failure"))
        ),
        "pages_total": sum(r["pages_total"] or 0 for r in recs),
        "pages_kept": sum(len(r["page_map"]) for r in recs),
        "pages_excluded": dict(pe),
    }


def test_ledger_closure(full):
    """§4 보존식 ①②③ — 레코드에서 다시 센 값과 measure 장부가 같다(0 과 「없음」을 가름: 칸이 없으면 실패)."""
    led = full["measures"]["pdf2md.ledger"]
    want = _ledger_from_records(full)
    diff = {
        k: (led.get(k, "<없음>"), v)
        for k, v in want.items()
        if (
            led.get(k, "<없음>")
            if not isinstance(v, dict)
            else {a: b for a, b in (led.get(k) or {}).items() if b}
        )
        != v
    }
    assert not diff, f"장부 ≠ 레코드에서 다시 센 값 (장부, 다시 셈): {diff}"
    assert led["pages_total"] == led["pages_kept"] + sum((led["pages_excluded"] or {}).values())
    assert led["rows_in"] == led["rows_not_routed"] + led["files_selected"]


def test_measures_declared_and_full_run_not_sample(full):
    """artifact.measures_present: tool.toml [measures].names 가 모두 있고 그 밖 이름 없음. 전체 실행은 sample·extrapolated_full = null."""
    names = tomllib.loads((L.TOOL / "tool.toml").read_text(encoding="utf-8"))["measures"]["names"]
    names = [n for n in names if n != "pdf2md.digits"]  # 판 3: digits 명령의 산출에만 있는 이름(convert 의 measure 집합은 판 2 와 같음)
    m = full["measures"]
    assert set(names) <= set(m), sorted(set(names) - set(m))
    assert not (set(m) - set(names)), f"선언 밖 measure: {sorted(set(m) - set(names))}"
    assert m["pdf2md.sample"] is None and m["pdf2md.extrapolated_full"] is None
    assert m["pdf2md.doc_check_failures"] in ({}, None) or not any(
        m["pdf2md.doc_check_failures"].values()
    ), m["pdf2md.doc_check_failures"]


def test_manifest_lineage_and_identity(full):
    """parents = 입력 raw(carries_rights), rights 전파, type md_docs, provenance human, engine_versions 에 fake 판(pdf2md.engine_identity)."""
    m = L.manifest(full["art"])
    assert m["type"] == "md_docs" and m["provenance_class"] == "human" and m["name"] == L.OUT_NAME
    assert [(p["role"], p["content_id"]) for p in m["parents"]] == [
        ("raw", full["ref"]["content_id"])
    ]
    assert m["rights"] == L.RAW.RIGHTS_OK
    assert m["contract_version"] == 3  # 계약 판 3(명령 digits 추가 — convert 출력 규칙은 판 2 와 같음)
    ev = m["producer"]["engine_versions"] or {}
    assert m["producer"]["engine"] == "fake" and ev.get("fake") == "fake-1", m["producer"]


def test_no_absolute_paths(full):
    """pdf2md.no_absolute_paths(§6.1): 레코드·measures·logs·manifest·resolved_config 에 이 실행의 corpus·output·work·저장소 절대경로 없음.
    (logs/run_context.json 의 paths 는 spine 규약이 절대경로를 요구 — 제외)"""
    roots = [str(full["base"]), str(L.ROOT)]
    hits = []
    for f in sorted(full["art"].rglob("*")):
        if not f.is_file() or f.name == "run_context.json":
            continue
        data = f.read_bytes()
        if f.suffix == ".zst":
            import zstandard

            data = zstandard.ZstdDecompressor().stream_reader(data).read()
        text = data.decode("utf-8", "replace")
        hits += [f"{f.relative_to(full['art'])}: {root}" for root in roots if root in text]
    assert not hits, hits


def test_no_network_attempt(full):
    log = full["base"] / "run_netblock.log"
    assert not log.exists(), (
        f"fake 엔진 실행에서 네트워크 시도: {log.read_text()[:500] if log.exists() else ''}"
    )


def test_nonchar_glyphs_become_spaces(full):
    """판 1.2·1.3: U+FFFE·U+FFFF 글리프는 정규화로 공백 — 쪽은 T(격리·제외 없음), 출력에 그 글자 없음."""
    for n in ("fffe_glyph",):
        r = rec_of(full, n)
        assert r["triage"]["exclude_reason"] is None and [x["page"] for x in r["page_map"]] == [
            1
        ], (n, r["triage"])
        assert "\ufffe" not in r["md"] and "\uffff" not in r["md"], n


def test_extract_failed_all_pages(full):
    """판 1.3: 모든 쪽 추출 예외(쪽 판정이 모두 E) → conversion_error·extract_failed(파일째, 엔진 호출 없음)."""
    r = rec_of(full, "pages_missing")
    assert (
        r["triage"]["exclude_reason"] == "conversion_error"
        and r["failure"]["code"] == "extract_failed"
    ), (
        r["triage"],
        r.get("failure"),
    )


def test_escape_lookalike_not_isolated(full):
    """판 1.3: 원천에 처음부터 `&lt;!--`·`&amp;`·줄머리 `#`·`\\#`·백틱 셋이 있어도 문서 단위 검사로 격리되지 않음,
    진짜 `<!--` 는 표식 꼴로 남지 않음, 블록 머리의 `#`·백틱 셋은 구조로 읽히지 않게 막힘."""
    r = rec_of(full, "escape_lookalike")
    assert r["triage"]["exclude_reason"] is None and r.get("failure") is None, (
        r["triage"],
        r.get("failure"),
    )
    md = r["md"]
    stray = [
        m.group(0)
        for m in re.finditer(r"<!--.*?-->", md)
        if not re.fullmatch(r"<!-- (page|figure): .*-->", m.group(0))
    ]
    assert not stray, f"원천의 <!-- 가 표식 꼴로 남음: {stray}"
    heads = [ln for ln in md.split("\n") if ln.startswith(("#", "```"))]
    assert not heads, f"줄머리 # · ``` 가 막히지 않음: {heads}"
    assert "&lt;!--" in md and "&amp;" in md, "원천 글자가 사라짐"
    assert not any((full["measures"]["pdf2md.doc_check_failures"] or {}).values()), full[
        "measures"
    ]["pdf2md.doc_check_failures"]


def test_roman_and_conflict_labels_rule():
    """판 1.3 §3.5.3: 아라비아·로마 두 갈래를 따로, label 은 원문 글자 그대로, pages_label_conflict = 최빈 차이가 성립한 갈래에서 다른 후보 쪽 수.
    (가짜 엔진은 숫자만인 줄만 쪽 번호로 보므로 로마 숫자 쪽 번호는 종단으로 만들 수 없음 — 내보낸 함수 labels.compute 를 직접 부름)"""
    import sys

    sys.path.insert(0, str(L.SRC))
    from pmodel_pdf2md import labels

    parts = [
        {"page": p, "role": "page_number", "text": t}
        for p, t in [
            (1, "i"),
            (2, "ii"),
            (3, "iii"),
            (4, "IV"),
            (5, "x"),
            (6, "- 1 -"),
            (7, "2"),
            (8, "3"),
            (9, "9"),
        ]
    ]
    lab, conflict = labels.compute(range(1, 10), parts)
    assert lab == {1: "i", 2: "ii", 3: "iii", 4: "IV", 5: None, 6: "1", 7: "2", 8: "3", 9: None}, (
        lab
    )
    assert conflict == 2, conflict
    lab2, c2 = labels.compute(
        range(1, 3),
        [
            {"page": 1, "role": "page_number", "text": "i"},
            {"page": 2, "role": "page_number", "text": "ii"},
        ],
    )
    assert lab2 == {1: None, 2: None} and c2 == 0, "3쪽 미만 갈래는 label·충돌 모두 없음"


def test_image_footnote_maps_to_caption(tmp_path):
    """판 1.3 §3.4.1: 엔진 type image_footnote·table_footnote → 본문 kind caption(쪽 각주가 아님). merge.merge_page 를 직접 부름."""
    import sys

    sys.path.insert(0, str(L.SRC))
    from pmodel_pdf2md import merge, quality, textlayer
    from pmodel_pdf2md.model import EngineBlock, EnginePage

    L.MK.write(tmp_path)
    layer = textlayer.read_pages(tmp_path / E["long_text"]["file"], [1])[0]
    for t in ("image_footnote", "table_footnote"):
        ep = EnginePage(
            1,
            layer.width_pt,
            layer.height_pt,
            [EngineBlock(type=t, index=0, bbox=(0.0, 0.0, 1.0, 1.0), content=layer.visible_text())],
        )
        out = merge.merge_page(
            layer, ep, respace="off", detect_len=4.5, min_words=30, eojeol_fn=quality.eojeol_len
        )
        kinds = [b.kind for b in out.blocks]
        roles = [p["role"] for p in out.parts]
        assert kinds == ["caption"] and "footnote" not in roles, (t, kinds, roles)


def test_ffff_normalized_to_space():
    """판 1.3 §3.4.2: U+FFFF 도 공백 글리프로 정규화. (pdfium 은 ToUnicode 에 U+FFFF 를 적은 글리프를 글자 부호값으로 바꿔 내므로 —
    ㉠ 2026-10-23 — 합성 PDF 로는 U+FFFF 텍스트층을 만들 수 없어 쪽 텍스트층 자료형을 직접 지어 merge.normalize_layer 에 넣음.)"""
    import sys

    sys.path.insert(0, str(L.SRC))
    from pmodel_pdf2md import merge
    from pmodel_pdf2md.model import PageLayer

    text = "가나\uffff다라\ufffe마"
    n = len(text)
    layer = PageLayer(
        page=1,
        width_pt=595.0,
        height_pt=842.0,
        rotation=0,
        text=text,
        boxes=[(0.1 + 0.02 * i, 0.1, 0.11 + 0.02 * i, 0.12) for i in range(n)],
        sizes=[10.0] * n,
        visible=[True] * n,
        generated=[False] * n,
        lines=[0] * n,
        objs=[0] * n,
    )
    view = merge.normalize_layer(layer)
    chars = "".join(c.ch for c in view.chars)
    assert chars == "가나다라마", chars
    assert [c.space_after for c in view.chars] == [False, True, False, True, False], (
        "U+FFFF·U+FFFE 자리가 공백(앞 글자 뒤 공백)이 아님"
    )


def test_table_cells_emptied_by_strip_are_counted(tmp_path):
    """판 1.4 table_cells.empty_cells: 표 칸 글자가 텍스트층에 없어 모두 걷히면 빈 칸으로 남고(칸 구조 유지) 빈 칸 수로 셈(v1 F1 위험)."""
    import sys

    sys.path.insert(0, str(L.SRC))
    from pmodel_pdf2md import merge, quality, textlayer
    from pmodel_pdf2md.model import EngineBlock, EnginePage

    L.MK.write(tmp_path)
    layer = textlayer.read_pages(tmp_path / E["long_text"]["file"], [1])[0]
    first = L.nonspace(L.MK.PARAS[0])[:4]
    html = f"<table><tr><td>{first}</td><td>▣▣▣</td></tr><tr><td>QQ</td><td>{L.nonspace(L.MK.PARAS[1])[:3]}</td></tr></table>"
    ep = EnginePage(
        1,
        layer.width_pt,
        layer.height_pt,
        [EngineBlock(type="table", index=0, bbox=(0.0, 0.0, 1.0, 1.0), content="", html=html)],
    )
    out = merge.merge_page(
        layer, ep, respace="off", detect_len=4.5, min_words=30, eojeol_fn=quality.eojeol_len
    )
    tbl = [b for b in out.blocks if b.kind == "table"]
    assert len(tbl) == 1, [b.kind for b in out.blocks]
    assert out.stats.get("table_empty_cells") == 2, dict(out.stats)
    assert out.stats.get("chars_stripped", 0) >= 5


def test_space_glyph_table_single_source():
    """판 1.4 D2-0185 ⑧: 공백 글리프 표의 정본은 triage.SPACE_GLYPH_CHARS 한 곳 — U+0001~3·U+FFFE·U+FFFF 를 담고, 병합 정규화가 그 표의
    글자를 모두 공백으로 다룬다(쪽 판정과 병합이 같은 표)."""
    import sys

    sys.path.insert(0, str(L.SRC))
    from pmodel_pdf2md import merge, triage
    from pmodel_pdf2md.model import PageLayer

    assert set("\x01\x02\x03￾￿") <= set(triage.SPACE_GLYPH_CHARS), repr(triage.SPACE_GLYPH_CHARS)
    for g in triage.SPACE_GLYPH_CHARS:
        text = f"가{g}나"
        layer = PageLayer(
            page=1,
            width_pt=595.0,
            height_pt=842.0,
            rotation=0,
            text=text,
            boxes=[(0.1, 0.1, 0.11, 0.12), (0.12, 0.1, 0.13, 0.12), (0.14, 0.1, 0.15, 0.12)],
            sizes=[10.0] * 3,
            visible=[True] * 3,
            generated=[False] * 3,
            lines=[0] * 3,
            objs=[0] * 3,
        )
        v = merge.normalize_layer(layer)
        assert "".join(c.ch for c in v.chars) == "가나" and v.chars[0].space_after, (
            hex(ord(g)),
            [c.ch for c in v.chars],
        )


def test_line_end_spaces_regression_leading_space_lines(tmp_path):
    """사전 파일럿 회귀(2026-10-23 — 실데이터 KCI·매뉴얼 70편이 postcheck pdf2md.line_end_spaces 로 막힘)·계약 판 1.7(D2-0196) 규칙:
    텍스트층 줄 경계(앞 줄 끝 **또는 다음 줄 머리**)에 공백이 있었으면 출력에 공백 **하나**, 없었으면 없음, 자리는 line_ends.
    fixture: 글자 사이를 벌린 제목·점 리더 목차(다음 줄 머리 들여쓰기 공백)·줄머리마다 공백 글리프가 있는 여러 줄 문단·낱말 가운데서 끊긴 줄.
    기대: 실행 성공(postcheck 통과), 줄끝 기록이 있고, 본문 낱말 = 정답 낱말(경계 공백이 있던 자리에서 낱말이 붙지 않고 — 「공범이 있게」 →
    「공범이있게」 결함 — 끊긴 낱말은 붙음), 줄끝 자리 공백은 둘 이상이 아님.
    (판 1.6 까지의 이 시험은 「줄끝에 공백이 남지 않음」을 정답으로 고정해 줄머리 공백을 버리는 결함을 통과시켰다 — 재감사 지적으로 고침)"""
    corpus, out, ref, ents = L.make_input(tmp_path, ["line_spaces"])
    run = L.run_convert(
        tmp_path, L.base_params(raw=ref, sample={"files": 1}), corpus=corpus, out=out
    )
    assert run.rc == 0 and run.art is not None, str(run)
    r = L.records(run.art)[f"raw:{ents['line_spaces']['rel']}"]
    md, le = r["md"], r.get("line_ends") or []
    assert le, "여러 줄 블록이 있는데 줄끝 기록 0"
    body = L.page_slices(r)[1]
    want_words = " ".join(E["line_spaces"]["pages"]["kept"]["1"]["body"]).split()
    got_words = re.sub(r"<!--.*?-->", " ", body).split()
    assert got_words == want_words, (
        "본문 낱말이 정답과 다름(경계 공백을 버려 붙었거나 끊긴 낱말에 공백을 끼움)\n"
        f"  얻음 {got_words}\n  정답 {want_words}"
    )
    doubles = [md[max(0, x - 6) : x + 3] for x in le if md[x : x + 2] == "  "]
    assert not doubles, f"줄끝 자리 공백이 하나가 아님: {doubles}"


def test_parts_measure_equals_page_parts(full):
    """판 1.7: measure pdf2md.parts 의 역할별 수 = 레코드 page_parts 항목 수(역할별 합)."""
    got = Counter(p["role"] for r in full["records"].values() for p in r.get("page_parts", []))
    m = full["measures"]["pdf2md.parts"]
    diff = {
        k: (m.get(k, 0), got.get(k, 0)) for k in set(m) | set(got) if m.get(k, 0) != got.get(k, 0)
    }
    assert not diff, f"(measure, page_parts 셈) 이 다름: {diff}"
