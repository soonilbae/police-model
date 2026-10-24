# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001 — 늦은 import, 음성 대조 출력, 한글 문장
"""fixture 생성기·합성 입력·md_docs 오라클 자체 시험(test-engineer, pdf2md 계약 판 1 §10 머리·§6.4).

- 생성기는 결정적(두 번 = 같은 바이트)이고 커밋된 EXPECT.json(기대·sha256)과 같다.
- 생성기는 표준 라이브러리만 쓴다(reportlab·pypdf 없음, §6.4).
- 합성 raw_files 는 raw_files 오라클(pmodel_testing.artifacts)을 통과한다 — 입력이 틀려서 도구가 실패하는 일이 없게.
- md_docs 오라클은 일부러 깨뜨린 레코드를 검사 이름마다 잡는다(오라클 음성 대조 — 오라클이 늘 통과하면 시험이 무력).
"""

from __future__ import annotations

import ast
import copy
import json

import pdf2md_te_lib as L
import pytest


def test_generator_deterministic_and_matches_committed_expect():
    a, b = L.MK.build_all(), L.MK.build_all()
    assert {k: v[0] for k, v in a.items()} == {k: v[0] for k, v in b.items()}, (
        "같은 실행 두 번의 바이트가 다르다"
    )
    committed = json.loads((L.HERE / "fixtures/EXPECT.json").read_text(encoding="utf-8"))
    now = L.MK.expect_doc(a)
    diff = sorted(
        k
        for k in set(now["fixtures"]) | set(committed["fixtures"])
        if now["fixtures"].get(k) != committed["fixtures"].get(k)
    )
    assert not diff, (
        f"생성기 출력이 커밋된 EXPECT.json 과 다르다(--write-expect 로 다시 쓰고 차이를 본 뒤 커밋): {diff}"
    )
    for name, (data, exp) in a.items():
        assert exp["file"].isascii(), name
        assert L.MK.hashlib.sha256(data).hexdigest() == exp["sha256"], name


def test_generator_uses_stdlib_only():
    import sys

    for f in ("make_pdfs.py", "make_raw.py"):
        tree = ast.parse((L.HERE / "fixtures" / f).read_text(encoding="utf-8"))
        tops = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                tops |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                tops.add(n.module.split(".")[0])
        allowed = set(sys.stdlib_module_names) | (
            {"zstandard", "pmodel_core"} if f == "make_raw.py" else set()
        )
        assert tops <= allowed, (
            f"{f}: 표준 라이브러리 밖 import {sorted(tops - allowed)}(§6.4 — 생성기는 순수 파이썬)"
        )


def test_expect_covers_contract_fixture_table():
    """§10 의 fixture 줄마다 생성기 fixture 가 하나 이상 있다(없으면 그 시험을 못 씀)."""
    e = L.expect()
    need = {
        "S-2col": "two_column",
        "S-2col-interleaved": "two_column_interleaved",
        "S-spacing": "spacing_mix",
        "S-spacing-fail": "spacing_fail",
        "S-cid": "cid_broken",
        "S-spaceglyph": "space_glyph",
        "S-invisible": "invisible_text",
        "S-scan": "mixed_10p",
        "S-scanonly": "scan_only",
        "S-ocrlayer": "ocr_layer",
        "S-encrypt": "encrypted_userpw",
        "S-drm": "drm",
        "S-zeropages": "zero_pages",
        "S-parts": "parts",
        "S-lineends": "line_ends",
        "S-strip": "strip",
        "S-legacy": "legacy_short",
        "S-hangul": "hangul_missing",
        "S-nfd": "nfd",
        "S-engine-fault": "long_40p",
    }
    missing = {k: v for k, v in need.items() if v not in e}
    assert not missing, missing
    # 「없음」과 0 을 가름: 기대 쪽 수가 없는(None) fixture 는 열 수 없는 파일뿐
    for n, x in e.items():
        if x["pages_total"] is None:
            assert x["exclude_reason"] in ("conversion_error", "encrypted", "ocr_only"), n


def test_synthetic_raw_files_pass_oracle(tmp_path):
    from pmodel_testing import artifacts as A

    corpus, out, ref, ents = L.make_input(tmp_path)
    art = out / ref["path"].removeprefix("<output>/")
    rep = A.check_raw_files(art, L.TYPES_TOML, corpus_dir=corpus, source_key=L.RAW.SOURCE)
    assert set(rep), "검사가 하나도 돌지 않았다"
    assert not A.failures(rep), A.failures(rep)
    assert len(A.read_index(art)) == len(ents)


# ── md_docs 오라클 음성 대조 ─────────────────────────────────────────────────────────────────────────────────

GOOD = {
    "id": "md:synth/pdf/a.pdf",
    "source_id": "raw:synth/pdf/a.pdf",
    "page_basis": "pdf-physical",
    "pages_total": 3,
    "md": '<!-- page: 1 -->\n가나다\n\n<!-- page: 3 label="9" -->\n라마',
    "page_map": [
        {"page": 1, "label": None, "start_char": 17, "end_char": 22},
        {"page": 3, "label": "9", "start_char": 49, "end_char": 51},
    ],
    "pages_excluded": [{"page": 2, "reason": "scan_image"}],
    "extractor": {"tool": "pdf2md", "engine": "fake", "engine_version": "fake-1"},
    "quality": {"body_chars": 5},
    "triage": {"flags": [], "exclude_reason": None},
    "blocks": [
        {
            "page": 1,
            "start_char": 17,
            "end_char": 20,
            "kind": "text",
            "source_bbox": [0.1, 0.1, 0.9, 0.2],
        }
    ],
    "line_ends": [18],
}


def _spec():
    from pmodel_testing import md_docs_oracle as oracle

    return oracle, oracle.load_spec(L.TYPES_TOML)


def test_oracle_good_record_passes():
    orc, spec = _spec()
    assert len(GOOD["md"]) == 51 and GOOD["md"][17:22] == "가나다\n\n"
    rep = orc.check_records([GOOD], spec)
    assert not orc.failures(rep), orc.failures(rep)


BREAKS = [
    ("record.required_fields", lambda r: r.update(page_basis="pdf")),
    (
        "record.required_fields",
        lambda r: r["triage"].update(exclude_reason="ocr_only"),
    ),  # flags 에 없음
    ("record.required_fields", lambda r: r.update(id="md:other")),
    ("record.required_fields", lambda r: r["blocks"][0].update(kind="paragraph")),
    ("record.required_fields", lambda r: r["page_map"][0].update(flags=["respaced", "nope"])),
    (
        "record.required_fields",
        lambda r: r.update(failure={"code": "x", "detail": ""}),
    ),  # failure ⇔ 사유
    ("text.nfc", lambda r: r.update(md=r["md"].replace("가", "가"))),
    (
        "page.markers_match_map",
        lambda r: r.update(
            md=r["md"].replace('<!-- page: 3 label="9" -->\n', "<!-- page: 3 -->\n")
        ),
    ),
    ("page.markers_match_map", lambda r: r.update(pages_excluded=[])),
    ("page.markers_match_map", lambda r: r["page_map"][1].update(page=2)),
    ("page.map_offsets_in_range", lambda r: r.update(line_ends=[99])),
    ("page.map_offsets_in_range", lambda r: r["blocks"][0].update(end_char=10)),
    ("page.basis_present", lambda r: r.update(page_basis=None)),
    ("quality.body_chars_rule", lambda r: r["quality"].update(body_chars=4)),
]


@pytest.mark.parametrize(
    ("name", "brk"), BREAKS, ids=[f"{n}-{i}" for i, (n, _) in enumerate(BREAKS)]
)
def test_oracle_catches_break(name, brk):
    orc, spec = _spec()
    r = copy.deepcopy(GOOD)
    brk(r)
    rep = orc.check_records([r], spec)
    print(f"[오라클 음성 대조 {name}] → {rep[name][:2]}")
    assert rep[name], f"오라클이 {name} 위반을 놓쳤다: {r}"


def test_oracle_batch_checks():
    orc, spec = _spec()
    a, b = copy.deepcopy(GOOD), copy.deepcopy(GOOD)
    rep = orc.check_records([a, b], spec)
    assert rep["record.id_unique"]
    b2 = copy.deepcopy(GOOD)
    b2.update(id="md:synth/pdf/0.pdf", source_id="raw:synth/pdf/0.pdf")
    rep = orc.check_records([a, b2], spec)
    assert rep["record.order_by_id"] and not rep["record.id_unique"]


def test_oracle_knows_every_declared_name():
    orc, spec = _spec()
    declared = set(spec["checks"]) | set(spec["requires"])
    assert declared <= set(orc.NAMES), declared - set(orc.NAMES)
