# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLR2004, T201, PLC0415 — 한글 문자열은 의도, 기대 수치는 손으로 센 값, print 는 음성 대조 증거
"""독립 오라클 자체의 양성·음성 대조(test-engineer) — 제품 없이 돈다.

md_docs 오라클(hwp2md_te_lib.artifact_problems)이 손으로 지은 올바른 레코드를 통과시키고, 한 군데씩 깨뜨린 사본마다
**그 검사 이름**으로 잡는지 본다. 오라클이 틀리면 제품 시험 전부가 틀리므로 먼저 이것을 고정한다.
고르기·표본·층 고르기(계약 §2.2·§11)의 재계산도 손으로 센 작은 예로 고정한다.
"""

from __future__ import annotations

import copy
import json
import subprocess
import time
import unicodedata
from pathlib import Path

import hwp2md_te_lib as L
import pytest

TABLE = (
    '<table><tr><td colspan="2">병합 머리칸</td><td>셋째 열</td></tr>'
    '<tr><td rowspan="2">세로 병합</td><td>가운데 일</td><td>끝 일</td></tr>'
    "<tr><td>가운데 이</td><td>끝 이</td></tr></table>"
)
SMALL = "<table><tr><td>가</td><td>나</td></tr></table>"


def _paged(pages: list[str], labels: list[str | None] | None = None) -> tuple[str, list[dict]]:
    md, pm = "", []
    for k, body in enumerate(pages, start=1):
        lab = (labels or [None] * len(pages))[k - 1]
        mk = (
            f"<!-- page: {k} -->\n"
            if lab is None
            else f"<!-- page: {k} label={json.dumps(lab, ensure_ascii=False)} -->\n"
        )
        md += mk
        pm.append({"page": k, "label": lab, "start_char": len(md), "end_char": None})
        md += body
    for k, p in enumerate(pm):
        p["end_char"] = (
            pm[k + 1]["start_char"] - len(f"<!-- page: {k + 2} -->\n")
            if k + 1 < len(pm)
            else len(md)
        )
    # end_char = 다음 표식의 시작 — label 이 있는 표식 길이도 맞게 다시 셈
    starts = [m.start() for m in L._MARKER.finditer(md)]
    for k, p in enumerate(pm):
        p["end_char"] = starts[k + 1] if k + 1 < len(starts) else len(md)
    return md, pm


def _span(md: str, frag: str, start: int = 0) -> tuple[int, int]:
    s = md.index(frag, start)
    return s, s + len(frag)


def good_records() -> tuple[list[dict], dict[str, str]]:
    recs, fmts = [], {}
    # ① HWPX 두 쪽: 문단·병합 표·그림, 각주(anchor)·머리말
    p1 = "첫 문단 가나다라마바사아자차카타파하\n\n" + TABLE + "\n\n<!-- figure: 1 -->\n\n"
    p2 = "둘째 쪽 문단 일이삼사오육칠팔구십"
    md, pm = _paged([p1, p2])
    ts, te = _span(md, TABLE)
    fs, fe = _span(md, "<!-- figure: 1 -->")
    recs.append(
        {
            "id": "md:synthsrc/files/a.hwpx",
            "source_id": "raw:synthsrc/files/a.hwpx",
            "md": md,
            "page_basis": "rhwp-layout",
            "pages_total": 2,
            "page_map": pm,
            "pages_excluded": [],
            "extractor": {"tool": "hwp2md", "engine": "rhwp", "engine_version": "v0.8.7"},
            "quality": {
                "body_chars": L.body_chars(md),
                "engine_table_count": 1,
                "engine_image_count": 1,
            },
            "triage": {"flags": [], "exclude_reason": None},
            "page_parts": [
                {"page": 1, "role": "footnote", "text": "각주 본문", "anchor_char": 10},
                {"page": 1, "role": "header", "text": "머리말"},
            ],
            "tables": [
                {
                    "n": 1,
                    "page": 1,
                    "start_char": ts,
                    "end_char": te,
                    "rows": 3,
                    "cols": 3,
                    "cells": 7,
                    "merged_cells": 2,
                    "nested": 0,
                }
            ],
            "figures": [{"n": 1, "page": 1, "start_char": fs, "end_char": fe}],
        }
    )
    # ② DOCX: 쪽 없음
    md = "가상 서식 제목\n\n첫 문단은 지어낸 문장이다.\n\n" + SMALL
    s, e = _span(md, SMALL)
    recs.append(
        {
            "id": "md:synthsrc/files/b.docx",
            "source_id": "raw:synthsrc/files/b.docx",
            "md": md,
            "page_basis": "none",
            "pages_total": None,
            "page_map": [],
            "pages_excluded": [],
            "extractor": {"tool": "hwp2md", "engine": "hwp2md-docx", "engine_version": "0.1.0"},
            "quality": {"body_chars": L.body_chars(md)},
            "triage": {"flags": [], "exclude_reason": None},
            "page_parts": [
                {"page": None, "role": "header", "text": "머리말 워드"},
                {"page": None, "role": "footnote", "text": "각주 워드", "anchor_char": 5},
            ],
            "tables": [
                {
                    "n": 1,
                    "page": None,
                    "start_char": s,
                    "end_char": e,
                    "rows": 1,
                    "cols": 2,
                    "cells": 2,
                    "merged_cells": 0,
                    "nested": 0,
                }
            ],
        }
    )
    # ③ XLSX: 시트 = 쪽, label = 시트 이름
    md, pm = _paged(
        [SMALL + "\n\n", "<table><tr><td>둘째 시트 인라인 글</td></tr></table>"],
        ["첫시트", "둘째시트"],
    )
    t1 = _span(md, SMALL)
    t2 = _span(md, "<table><tr><td>둘째 시트 인라인 글</td></tr></table>")
    recs.append(
        {
            "id": "md:synthsrc/files/c.xlsx",
            "source_id": "raw:synthsrc/files/c.xlsx",
            "md": md,
            "page_basis": "xlsx-sheet",
            "pages_total": 2,
            "page_map": pm,
            "pages_excluded": [],
            "extractor": {"tool": "hwp2md", "engine": "hwp2md-xlsx", "engine_version": "0.1.0"},
            "quality": {"body_chars": L.body_chars(md)},
            "triage": {"flags": [], "exclude_reason": None},
            "tables": [
                {
                    "n": 1,
                    "page": 1,
                    "start_char": t1[0],
                    "end_char": t1[1],
                    "rows": 1,
                    "cols": 2,
                    "cells": 2,
                    "merged_cells": 0,
                    "nested": 0,
                },
                {
                    "n": 2,
                    "page": 2,
                    "start_char": t2[0],
                    "end_char": t2[1],
                    "rows": 1,
                    "cols": 1,
                    "cells": 1,
                    "merged_cells": 0,
                    "nested": 0,
                },
            ],
        }
    )
    # ④ 변환 실패(HWP)
    recs.append(
        {
            "id": "md:synthsrc/files/d.hwp",
            "source_id": "raw:synthsrc/files/d.hwp",
            "md": "",
            "page_basis": "none",
            "pages_total": None,
            "page_map": [],
            "pages_excluded": [],
            "extractor": {"tool": "hwp2md", "engine": "rhwp", "engine_version": "v0.8.7"},
            "quality": {"body_chars": 0},
            "triage": {"flags": ["conversion_error"], "exclude_reason": "conversion_error"},
            "failure": {
                "code": "UNSUPPORTED_FILE_FORMAT",
                "detail": "문서 파싱 실패 <corpus>/synthsrc/files/d.hwp",
            },
        }
    )
    # ⑤ 거의 빈 결과(그림만)
    md, pm = _paged(["<!-- figure: 1 -->"])
    fs, fe = _span(md, "<!-- figure: 1 -->")
    recs.append(
        {
            "id": "md:synthsrc/files/e.hwpx",
            "source_id": "raw:synthsrc/files/e.hwpx",
            "md": md,
            "page_basis": "rhwp-layout",
            "pages_total": 1,
            "page_map": pm,
            "pages_excluded": [],
            "extractor": {"tool": "hwp2md", "engine": "rhwp", "engine_version": "v0.8.7"},
            "quality": {"body_chars": 0, "engine_table_count": 0, "engine_image_count": 1},
            "triage": {"flags": ["near_empty"], "exclude_reason": "near_empty"},
            "figures": [{"n": 1, "page": 1, "start_char": fs, "end_char": fe}],
        }
    )
    fmts = {r["source_id"]: r["source_id"].rsplit(".", 1)[-1] for r in recs}
    return sorted(recs, key=lambda r: r["id"]), fmts


def write_art(d: Path, recs: list[dict]) -> Path:
    (d / "documents").mkdir(parents=True, exist_ok=True)
    (d / "documents/shard_000000.jsonl.zst").write_bytes(L.zst_bytes(recs))
    return d


def check(d: Path, fmts: dict, threshold: int = 10) -> dict[str, list[str]]:
    return L.failures(
        L.artifact_problems(d, formats=fmts, near_empty_chars=threshold, tool_version="0.1.0")
    )


def test_body_chars_hand_counted():
    md = "<!-- page: 1 -->\n가 나<table><tr><td>다</td><td>라<br>마</td></tr></table>\n<!-- figure: 1 -->\n바"
    assert L.body_chars(md) == 6  # 가·나·다·라·마·바


def test_body_chars_escapes_as_written_and_br_outside_table():
    """D2-0182 ⑤③: 이스케이프는 쓰인 대로(`&lt;` = 4), 표 밖 `<br>` 은 글자, 표 안 태그만 뺌."""
    md = "a&lt;b<br>c<table><tr><td>&amp;</td></tr></table>"
    assert L.body_chars(md) == 1 + 4 + 1 + 4 + 1 + 5


def test_body_chars_shared_definition_nested_and_outside_tags():
    """D2-0187 ① H45: 표 범위 안에서만 태그(중첩 포함)를 빼고, 범위 밖 `<…>` 는 글자."""
    nested = "<table><tr><td>가<table><tr><td>나</td></tr></table></td></tr></table>"
    md = "<b>굵</b>" + nested
    s, e = len("<b>굵</b>"), len(md)
    assert L.body_chars(md, [(s, e)]) == len("<b>굵</b>") + 2  # 바깥 7글자 + 가·나
    assert L.body_chars(md, []) == sum(
        1 for c in md if not c.isspace()
    )  # 범위가 없으면 태그도 글자


def test_parse_table_hand_counted():
    g = L.parse_table(TABLE)
    assert (g["rows"], g["cols"], g["cells"], g["merged_cells"], g["nested"]) == (3, 3, 7, 2, 0)
    nested = "<table><tr><td>밖<table><tr><td>안</td></tr></table></td><td>둘</td></tr></table>"
    g = L.parse_table(nested)
    assert (g["rows"], g["cols"], g["cells"], g["nested"], g["tables"]) == (1, 2, 2, 1, 1)


def test_oracle_passes_good_records(tmp_path):
    recs, fmts = good_records()
    assert check(write_art(tmp_path, recs), fmts) == {}


def _rec(recs, suffix):
    return next(r for r in recs if r["source_id"].endswith(suffix))


def _m_dup(recs):
    recs.append(copy.deepcopy(recs[0]))
    recs.sort(key=lambda r: r["id"])


def _m_set(suffix, path, value):
    def f(recs):
        o = _rec(recs, suffix)
        *head, last = path
        for k in head:
            o = o[k]
        if value is _DEL:
            del o[last]
        else:
            o[last] = value(o[last]) if callable(value) else value

    return f


_DEL = object()

MUTATIONS = [
    ("id 겹침", _m_dup, "record.id_unique"),
    ("순서 뒤집기", lambda r: r.reverse(), "record.order_by_id"),
    ("md 없음", _m_set("a.hwpx", ["md"], _DEL), "record.required_fields"),
    (
        "id ≠ md:+source_id",
        _m_set("b.docx", ["id"], "md:synthsrc/files/b0.docx"),
        "record.required_fields",
    ),
    (
        "exclude_reason 이 flags 에 없음",
        _m_set("e.hwpx", ["triage", "flags"], []),
        "record.required_fields",
    ),
    (
        "failure 만 있음",
        _m_set("b.docx", ["failure"], {"code": "X", "detail": ""}),
        "record.required_fields",
    ),
    (
        "detail 200자 넘음",
        _m_set("d.hwp", ["failure", "detail"], "가" * 201),
        "record.required_fields",
    ),
    (
        "NFD 칸 글자",
        _m_set("b.docx", ["page_parts", 0, "text"], lambda v: unicodedata.normalize("NFD", v)),
        "text.nfc",
    ),
    ("pages_total 틀림", _m_set("a.hwpx", ["pages_total"], 3), "page.markers_match_map"),
    (
        "label 틀림",
        _m_set("c.xlsx", ["page_map", 1, "label"], "셋째시트"),
        "page.markers_match_map",
    ),
    (
        "start_char 하나 밀림",
        _m_set("a.hwpx", ["page_map", 1, "start_char"], lambda v: v + 1),
        "page.markers_match_map",
    ),
    (
        "end_char 본문 밖",
        _m_set("a.hwpx", ["page_map", 1, "end_char"], 10**6),
        "page.map_offsets_in_range",
    ),
    (
        "anchor_char 본문 밖",
        _m_set("a.hwpx", ["page_parts", 0, "anchor_char"], 10**6),
        "page.map_offsets_in_range",
    ),
    ("page_basis 닫힌 목록 밖", _m_set("a.hwpx", ["page_basis"], "pdf"), "page.basis_present"),
    (
        "DOCX 에 rhwp-layout",
        _m_set("b.docx", ["page_basis"], "rhwp-layout"),
        "hwp2md.engine_dispatch",
    ),
    (
        "엔진 판 다름",
        _m_set("a.hwpx", ["extractor", "engine_version"], "v0.8.8"),
        "hwp2md.engine_dispatch",
    ),
    (
        "실패 레코드에 rhwp-layout",
        _m_set("d.hwp", ["page_basis"], "rhwp-layout"),
        "hwp2md.engine_dispatch",
    ),
    (
        "DOCX 에 pages_unmapped",
        _m_set("b.docx", ["triage", "flags"], ["pages_unmapped"]),
        "hwp2md.engine_dispatch",
    ),
    ("실패인데 본문", _m_set("d.hwp", ["md"], "남은 글"), "hwp2md.exclusion_consistent"),
    (
        "near_empty 인데 글이 많음",
        _m_set("e.hwpx", ["quality", "body_chars"], 999),
        "hwp2md.exclusion_consistent",
    ),
    (
        "body_chars 하나 많음",
        _m_set("a.hwpx", ["quality", "body_chars"], lambda v: v + 1),
        "hwp2md.body_chars_recount",
    ),
    ("표 행 수 틀림", _m_set("a.hwpx", ["tables", 0, "rows"], 2), "hwp2md.tables_shape"),
    ("병합 칸 수 틀림", _m_set("a.hwpx", ["tables", 0, "merged_cells"], 0), "hwp2md.tables_shape"),
    (
        "엔진 표 수 다름(쪽 반복)",
        _m_set("a.hwpx", ["quality", "engine_table_count"], 2),
        "hwp2md.tables_shape",
    ),
    (
        "표 범위가 표 하나가 아님",
        _m_set("a.hwpx", ["tables", 0, "end_char"], lambda v: v - 1),
        "hwp2md.tables_shape",
    ),
    (
        "표가 쪽을 넘음",
        _m_set("c.xlsx", ["page_map", 0, "end_char"], lambda v: v - 30),
        "hwp2md.tables_shape",
    ),
    (
        "그림 수 다름",
        _m_set("a.hwpx", ["quality", "engine_image_count"], 0),
        "hwp2md.figures_shape",
    ),
    (
        "그림 자리 어긋남",
        _m_set("a.hwpx", ["figures", 0, "start_char"], lambda v: v + 1),
        "hwp2md.figures_shape",
    ),
    (
        "page_parts 쪽이 page_map 밖",
        _m_set("a.hwpx", ["page_parts", 1, "page"], 9),
        "hwp2md.page_parts_shape",
    ),
    (
        "머리말에 anchor_char",
        _m_set("a.hwpx", ["page_parts", 1, "anchor_char"], 3),
        "hwp2md.page_parts_shape",
    ),
    (
        "DOCX page_parts 에 쪽",
        _m_set("b.docx", ["page_parts", 0, "page"], 1),
        "hwp2md.page_parts_shape",
    ),
    (
        "C1 제어문자 U+0085",
        _m_set("b.docx", ["page_parts", 0, "text"], "머리\u0085말"),
        "hwp2md.control_chars",
    ),
    ("U+FFFE", _m_set("a.hwpx", ["page_parts", 0, "text"], "각주￾"), "hwp2md.control_chars"),
]


@pytest.mark.parametrize(("name", "mut", "check_name"), MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_oracle_catches_each_mutation(tmp_path, name, mut, check_name):
    recs, fmts = good_records()
    mut(recs)
    got = check(write_art(tmp_path, recs), fmts)
    print(f"[음성 대조] {name} → {sorted(got)}")
    assert check_name in got, f"{name}: {check_name} 가 잡지 못함 — {got}"


def test_oracle_nfd_md_caught(tmp_path):
    recs, fmts = good_records()
    r = _rec(recs, "b.docx")
    r["md"] = unicodedata.normalize("NFD", r["md"])
    assert "text.nfc" in check(write_art(tmp_path, recs), fmts)


def test_oracle_threshold_both_directions(tmp_path):
    recs, fmts = good_records()
    d = write_art(tmp_path, recs)
    assert "hwp2md.exclusion_consistent" in check(
        d, fmts, threshold=1000
    )  # 표시 없는 문서가 문턱 아래


def test_oracle_layout_and_parse(tmp_path):
    recs, fmts = good_records()
    d = write_art(tmp_path / "a", recs)
    (d / "documents/notes.txt").write_text("x")
    assert "layout.documents_shards" in check(d, fmts)
    d = write_art(tmp_path / "b", recs)
    (d / "documents/shard_000000.jsonl.zst").rename(d / "documents/shard_000001.jsonl.zst")
    assert "layout.documents_shards" in check(d, fmts)
    d = write_art(tmp_path / "c", recs)
    import zstandard

    (d / "documents/shard_000000.jsonl.zst").write_bytes(
        zstandard.ZstdCompressor().compress(b'{"id": "x"}\n\xff\xfe\n')
    )
    assert "jsonl.parse_utf8" in check(d, fmts)


def test_oracle_absolute_paths(tmp_path):
    recs, fmts = good_records()
    d = write_art(tmp_path, recs)
    assert check(d, fmts) == {}
    (d / "logs").mkdir()
    (d / "logs/engine.txt").write_text(f"source: {tmp_path}/corpus/x.hwp\n")
    got = L.failures(
        L.artifact_problems(d, formats=fmts, near_empty_chars=10, abs_paths=[str(tmp_path)])
    )
    assert "hwp2md.no_absolute_paths" in got
    (d / "logs/engine.txt").write_text("source: /DATA/x\n")
    assert "hwp2md.no_absolute_paths" in L.failures(
        L.artifact_problems(d, formats=fmts, near_empty_chars=10)
    )


def test_oracle_absolute_paths_scope(tmp_path):
    """§8 목록(D2-0182 ①): logs/run_context.json·manifest.json 은 빼고, 도구가 쓰는 logs 파일·measures·resolved_config 는 봄."""
    recs, fmts = good_records()
    d = write_art(tmp_path, recs)
    (d / "logs").mkdir()
    (d / "logs/run_context.json").write_text('{"paths": {"corpus_dir": {"path": "/DATA/x"}}}')
    (d / "manifest.json").write_text('{"x": "/DATA/x"}')
    assert "hwp2md.no_absolute_paths" not in check(d, fmts)
    (d / "measures.json").write_text('{"m": "/DATA/x"}')
    assert "hwp2md.no_absolute_paths" in check(d, fmts)


def test_oracle_data_needle_only_outside_body(tmp_path):
    """D2-0187 ②: 본문·page_parts 의 `/DATA/`(원천 글자)는 통과, failure.detail 의 `/DATA/` 는 잡음."""
    recs, fmts = good_records()
    _rec(recs, "a.hwpx")["page_parts"][1]["text"] = "머리말 /DATA/원천 URL"
    r = _rec(recs, "b.docx")
    r["md"] = r["md"].replace("첫 문단", "/DATA/ 첫 문단")
    r["quality"]["body_chars"] = L.body_chars(
        r["md"], [(t["start_char"] + 7, t["end_char"] + 7) for t in r["tables"]]
    )
    for t in r["tables"]:
        t["start_char"] += 7
        t["end_char"] += 7
    d = write_art(tmp_path / "a", recs)
    assert "hwp2md.no_absolute_paths" not in check(d, fmts)
    _rec(recs, "d.hwp")["failure"]["detail"] = "실패 /DATA/leak"
    d = write_art(tmp_path / "b", recs)
    assert "hwp2md.no_absolute_paths" in check(d, fmts)


def test_producer_subset_oracle():
    recs, _ = good_records()
    assert L.producer_subset_problems(recs) == []
    for mut in (
        lambda r: r["triage"]["flags"].append("ocr_only"),
        lambda r: r.setdefault("page_parts", []).append(
            {"page": 1, "role": "figure_text", "text": "x"}
        ),
        lambda r: r.update(blocks=[]),
        lambda r: r["page_map"][0].update(flags=["respaced"]),
    ):
        rs = copy.deepcopy(recs)
        mut(_rec(rs, "a.hwpx"))
        assert L.producer_subset_problems(rs), mut


# ── 고르기·표본·층(계약 §2.2·§11) ────────────────────────────────────────────────────────────────────────


def _row(
    i: int, fmt: str = "hwp", *, magic: str = "ole", size: int = 10, sha: str | None = None, **tri
) -> dict:
    t = {"canonical": True, "convert": None, "route": None, "exclude_reason": None, "flags": []}
    t.update(tri)
    return {
        "id": f"raw:s/{i:03d}.{fmt}",
        "path": f"s/{i:03d}.{fmt}",
        "format": fmt,
        "magic": magic,
        "size": size,
        "sha256": sha or f"{i:064x}",
        "attached_to": [f"doc:{i}"],
        "triage": t,
    }


def test_select_ingest_format_reasons():
    rows = [
        _row(1),
        _row(2, "pdf", magic="pdf"),
        _row(3, exclude_reason="response_stub"),
        _row(4, canonical=False),
        _row(5, "xlsx", magic="zip"),
        _row(6, "hwtx", magic="zip"),
    ]
    sel, ns = L.select_rows(rows, "ingest_format")
    assert [r["path"] for r in sel] == ["s/001.hwp", "s/005.xlsx"]
    assert ns == {"format_not_routed": 2, "raw_excluded": 1, "noncanonical": 1}


def test_select_route():
    rows = [_row(1, convert=True, route="hwp2md"), _row(2, convert=True, route="pdf2md"), _row(3)]
    sel, ns = L.select_rows(rows, "route")
    assert [r["path"] for r in sel] == ["s/001.hwp"] and ns == {"not_routed_here": 2}


def test_sample_order_is_nfc_path_sha256():
    import hashlib

    rows = [_row(i) for i in range(10)]
    got = [r["path"] for r in L.sample_rows(rows, {"files": 3})]
    want = sorted((r["path"] for r in rows), key=lambda p: hashlib.sha256(p.encode()).hexdigest())[
        :3
    ]
    assert got == want
    assert len(L.sample_rows(rows, {"fraction": 0.01})) == 1  # ceil, 최소 1
    assert len(L.sample_rows(rows, {"fraction": 0.25})) == 3  # ceil(2.5)


def test_pilot_spill_dedupe_and_size_desc():
    rows = [
        _row(1, sha="a" * 64),
        _row(2, sha="b" * 64),
        _row(3, sha="a" * 64, size=99),
        _row(4, "hwpx", magic="zip", sha="c" * 64, size=5),
        _row(5, "hwpx", magic="zip", sha="d" * 64, size=50),
    ]
    strata = [
        {
            "name": "hwp_none",
            "count": 2,
            "where": [{"field": "raw.magic", "values": ["unknown"]}],
        },  # 0개 → 2 넘김
        {
            "name": "hwp",
            "count": 1,
            "where": [{"field": "raw.format", "values": ["hwp"]}],
        },  # 3개 원함, 같은 sha 하나
        {
            "name": "hwpx_big",
            "count": 1,
            "order": "size_desc",
            "where": [{"field": "raw.format", "values": ["hwpx"]}],
        },
    ]
    picked, by = L.pilot_rows(rows, strata)
    # hwpx_big: 몫 1 + 앞 층이 넘긴 1 = 2 → 크기 내림차순 005(50) · 004(5)
    assert [r["path"] for r in picked] == ["s/001.hwp", "s/002.hwp", "s/005.hwpx", "s/004.hwpx"]
    assert by == {
        "hwp_none": {"count": 2, "picked": 0, "spilled_to_next": 2},
        "hwp": {"count": 1, "picked": 2, "spilled_to_next": 1},
        "hwpx_big": {"count": 1, "picked": 2, "spilled_to_next": 0},
    }


def test_pilot_text_field_any_attached_doc():
    rows = [_row(1), _row(2)]
    rows[1]["attached_to"] = ["doc:x", "doc:2"]
    docs = {
        "doc:2": {"metadata": {"src": {"소관부처명": "경찰청"}}},
        "doc:1": {"metadata": {"src": {"소관부처명": "다른청"}}},
    }
    picked, _ = L.pilot_rows(
        rows,
        [
            {
                "name": "p",
                "count": 5,
                "where": [
                    {"field": "text.metadata.src.소관부처명", "values": ["경찰청", "해양경찰청"]}
                ],
            }
        ],
        docs,
    )
    assert [r["path"] for r in picked] == ["s/002.hwp"]


def test_pilot_text_rule_sub_documents():
    """D2-0184: 규칙 본문은 아니고 별표 문서만 body_in_attachment — text_rule. 은 그 첨부를 고르고, 같은 조건 text. 은 0 건.
    `doc:1` 의 하위는 `doc:1:` 로 시작하는 것뿐(`doc:10` 은 남)."""
    rows = [_row(1), _row(2), _row(3)]
    rows[0]["attached_to"] = ["doc:1"]
    rows[1]["attached_to"] = ["doc:2"]
    rows[2]["attached_to"] = ["doc:10x"]
    bia = {"metadata": {"triage": {"exclude_reason": "body_in_attachment"}}}
    docs = {
        "doc:1": {"metadata": {"triage": {"exclude_reason": None}}},
        "doc:1:annex1": bia,
        "doc:2": {"metadata": {"triage": {"exclude_reason": None}}},
        "doc:10x": {"metadata": {}},
        "doc:1x": bia,
    }
    cond = [{"field": "text_rule.metadata.triage.exclude_reason", "values": ["body_in_attachment"]}]
    picked, _ = L.pilot_rows(rows, [{"name": "attach", "count": 5, "where": cond}], docs)
    assert [r["path"] for r in picked] == ["s/001.hwp"]
    as_text = [{"field": "text.metadata.triage.exclude_reason", "values": ["body_in_attachment"]}]
    picked, by = L.pilot_rows(rows, [{"name": "attach", "count": 5, "where": as_text}], docs)
    assert picked == [] and by["attach"]["picked"] == 0


def test_pilot_raw_dotted_path():
    rows = [_row(1), _row(2)]
    rows[0]["origin"] = {"subtype": "annex"}
    rows[1]["origin"] = {"subtype": "attach"}
    picked, _ = L.pilot_rows(
        rows,
        [
            {
                "name": "o",
                "count": 5,
                "where": [{"field": "raw.origin.subtype", "values": ["annex"]}],
            }
        ],
    )
    assert [r["path"] for r in picked] == ["s/001.hwp"]


def test_ledger_oracle():
    m = {
        "hwp2md.ledger": {
            "rows_in": 10,
            "rows_not_selected": {"format_not_routed": 3},
            "rows_sampled_out": 2,
            "rows_selected": 5,
            "documents_emitted": 5,
            "documents_ok": 3,
            "documents_excluded": {
                "encrypted": 0,
                "conversion_timeout": 1,
                "conversion_error": 1,
                "near_empty": 0,
            },
        },
        "hwp2md.exclude_reason_counts": {"conversion_timeout": 1, "conversion_error": 1},
        "hwp2md.selection": {"rows_in": 10},
    }
    assert L.ledger_problems(m, 5) == []
    bad = copy.deepcopy(m)
    bad["hwp2md.ledger"]["documents_ok"] = 4
    assert any(p.startswith("③") for p in L.ledger_problems(bad, 5))
    assert any(p.startswith("④") for p in L.ledger_problems(m, 6))


# ── 입력 산출물 짓기 도우미 자체 ────────────────────────────────────────────────────────────────────────────


def test_raw_artifact_helper_passes_shared_oracle(tmp_path, synth):
    from pmodel_testing import artifacts as A

    env = L.Env(tmp_path).make()
    c = L.standard_corpus(env.corpus, synth)
    d, cid = L.write_raw(env.output, c)
    assert (
        A.failures(A.check_raw_files(d, L.TYPES_TOML, corpus_dir=env.corpus, source_key="synthsrc"))
        == {}
    )
    # 음성: 파일 하나를 지우면 공용 오라클의 entry.files_exist_size_match 가 잡음(입력 경계 재검사 시험의 전제)
    (env.corpus / c.rows[0]["path"]).unlink()
    got = A.failures(
        A.check_raw_files(d, L.TYPES_TOML, corpus_dir=env.corpus, source_key="synthsrc")
    )
    assert "entry.files_exist_size_match" in got


# ── 합성 fixture 생성기 ─────────────────────────────────────────────────────────────────────────────────────


def test_generator_is_deterministic_and_check_catches_tamper(tmp_path):
    mk = L.FIX / "make_fixtures.py"
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        r = subprocess.run(
            ["python3", "-I", str(mk), "--out", str(d)], capture_output=True, text=True, check=False
        )
        assert r.returncode == 0, r.stderr
    fa = sorted(p.relative_to(a) for p in a.rglob("*") if p.is_file())
    assert fa == sorted(p.relative_to(b) for p in b.rglob("*") if p.is_file())
    assert all((a / p).read_bytes() == (b / p).read_bytes() for p in fa)
    assert all(str(p).isascii() for p in fa) and all((a / p).stat().st_size < 1 << 20 for p in fa)
    with open(a / "hwpx/basic.hwpx", "ab") as f:
        f.write(b"x")
    r = subprocess.run(
        ["python3", "-I", str(mk), "--check", str(a)], capture_output=True, text=True, check=False
    )
    print("[음성 대조] --check:", r.stdout.strip().splitlines()[-1])
    assert r.returncode == 1 and "바이트 다름: hwpx/basic.hwpx" in r.stdout


# ── 가짜 엔진 자체 ─────────────────────────────────────────────────────────────────────────────────────────


def test_fake_engine_version_and_hang_group_kill(tmp_path, synth):
    env = L.Env(tmp_path).make()
    env.install_fake(None, mode="version_other")
    r = subprocess.run(
        [str(env.engine), "--version"], capture_output=True, text=True, timeout=20, check=False
    )
    assert r.stdout.strip() == "rhwp v0.9.0"
    env.install_fake(None, mode="hang_child", targets="*", sleep=371)
    import os
    import signal

    p = subprocess.Popen(
        [str(env.engine), "export-doclang", str(synth / "hwpx/basic.hwpx")],
        start_new_session=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    time.sleep(1.0)
    assert L.live_processes_with("sleep 371"), "손자 프로세스가 떠야 함"
    os.killpg(p.pid, signal.SIGKILL)
    p.communicate(timeout=10)
    time.sleep(0.3)
    assert L.live_processes_with("sleep 371") == []


def test_fake_engine_passthrough_and_target(tmp_path, synth, need_rhwp):
    env = L.Env(tmp_path).make()
    log = tmp_path / "calls.jsonl"
    basic = synth / "hwpx/basic.hwpx"
    env.install_fake(
        need_rhwp,
        mode="fail",
        code="DRM_PROTECTED",
        targets=[L.hashlib.sha256(basic.read_bytes()).hexdigest()],
        log=str(log),
    )
    r = subprocess.run(
        [str(env.engine), "export-tables", str(synth / "hwpx/multi_section.hwpx"), "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert r.returncode == 0 and json.loads(r.stdout)["tableCount"] == 0  # 대상 밖 = 진짜 엔진
    r = subprocess.run(
        [str(env.engine), "export-tables", str(basic), "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert r.returncode == 1 and "오류코드: DRM_PROTECTED" in r.stderr
    assert [json.loads(x)["target"] for x in log.read_text().splitlines()] == [False, True]
