# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장(지어낸 것)
"""ingest 계약 판 16 묶음 B — N1: 표 밖 모양은 파일 이름과 함께 `input_schema_mismatch`(location 의 모든 파일), 레코드 단위 형식 밖은 parse error 로 세고 나머지는 계속(원천 문법 hard-fail 금지),
어댑터마다 허용하는 모양 표가 닫혀 있다(QA 모양 표 ≠ 대화 모양 표).
"""

from __future__ import annotations

import pytest
import v16_data as D
import v16_lib as X


@pytest.fixture(scope="module")
def recipe(tmp_path_factory):
    return X.make_recipe(tmp_path_factory.mktemp("v16rin") / "recipe")


# ═══════════════════ 표 밖 모양 → 멈춤(표본에 안 든 파일이라도) ═══════════════════
CASES = {
    "aihub_civil": (D.build_civil, 0, "민사법_zz_bad"),
    "aihub_rag": (D.build_rag, 0, "문어체/g9/zz_bad"),
    "aihub_mrc151": (D.build_151, 0, "span_extraction_zz"),
    "aihub_tech_multisession": (D.build_tech, 0, "zz_bad"),
    "aihub_summary_report": (D.build_summary, 0, "zz_bad"),
    "aihub_national_archives": (D.build_archives, 2, "validation(zz)"),
}


@pytest.mark.parametrize("key", list(CASES))
def test_unknown_shape_file_stops_the_run_naming_the_file(recipe, tmp_path, key):
    build, gi, name = CASES[key]
    files = build(recipe)
    glob = X.location(recipe, key)[gi]
    rel = X.fill(glob, *name.split("/")) if "*" in glob else glob
    if key == "aihub_national_archives":
        rel = X.fill(glob, "zz")
    files[rel] = {"unexpected": [1, 2], "keys": "not in the shape table"}
    r = X.run(recipe, key, X.put(tmp_path / "corpus", files), sample="files:1", tag="bad")
    txt = X.text_of(r)
    assert r.proc.returncode == 2 and "input_schema_mismatch" in txt, txt[-1200:]
    assert rel.rsplit("/", 1)[1] in txt, "어느 파일이 표 밖인지 메시지에 이름이 없음"
    assert r.arts == {}


# 이름은 정렬 순서에서 패턴의 첫·끝 파일이 아니도록(precheck 가 먼저 보는 두 파일을 피함): 민사 …_1 < …_1<i> < …_2, TECH-001 < TECH-001<i> < TECH-002, training(yes,no) < training(yes,no_z<i>) < training(의문사)
DECOY = {
    "aihub_civil": (
        D.build_civil,
        0,
        lambda i: (
            X.fill("민사법_*.json", f"판결문_질의응답_1{i}"),
            D.civil(f"Z{i}", "1", "01(QA)", ["문장"], q="질문?", out="답"),
        ),
    ),
    "aihub_tech_multisession": (
        D.build_tech,
        0,
        lambda i: (
            X.fill("TECH-*.json", f"001{i}"),
            D.tech(
                f"TECH-5{i}.json",
                f"mz{i}",
                "speaker1",
                "speaker2",
                [[D.turn("speaker1", "질문"), D.turn("speaker2", "답")]],
            ),
        ),
    ),
    "aihub_national_archives": (
        D.build_archives,
        1,
        lambda i: (
            X.fill("training(*).json", f"yes,no_z{i}"),
            {"data": [D.qrow(f"cz{i}", f"Z{i}", "지문", [D.lab_a(f"LZ{i}", "질문?", "네.")])]},
        ),
    ),
}


@pytest.mark.parametrize("key", list(DECOY))
def test_shape_scan_covers_files_outside_the_sample(recipe, tmp_path, key):
    """표 밖 모양 파일이 **표본에 들지 않았고** 패턴의 첫·끝 파일도 아닐 때도 멈춘다 — 표본 실행의 열 판정은 location 의 모든 파일(§19.4).
    표본에 드는지는 그 경로에 올바른 모양의 파일을 두고 같은 표본 실행을 돌려 보아(고른 파일 집합이 안 변하면 안 든 것) 가린다."""
    build, gi, mk = DECOY[key]
    files = build(recipe)
    glob = X.location(recipe, key)[gi]
    base = X.put(tmp_path / "base", dict(files))
    r0 = X.ok(X.run(recipe, key, base, sample="files:1", tag="p0"))
    picked0 = {
        x["path"]
        for x in X.raw_rows(r0)
        if x["path"].endswith(".json") or x["path"].endswith(".txt")
    }
    bad_rel = None
    for i in range(1, 12):
        rel, obj = mk(i)
        rel = glob.replace(glob.rsplit("/", 1)[1], rel.rsplit("/", 1)[-1]) if "/" in glob else rel
        trial = dict(files)
        trial[rel] = obj
        c = X.put(tmp_path / f"t{i}", trial)
        rt = X.ok(X.run(recipe, key, c, sample="files:1", tag=f"p{i}"))
        if {
            x["path"]
            for x in X.raw_rows(rt)
            if x["path"].endswith(".json") or x["path"].endswith(".txt")
        } == picked0:
            bad_rel = rel
            break
    assert bad_rel, "표본에 안 드는 자리를 못 찾음"
    trial = dict(files)
    trial[bad_rel] = {"unexpected": [1, 2], "keys": "not in the shape table"}
    r = X.run(recipe, key, X.put(tmp_path / "bad", trial), sample="files:1", tag="bad")
    txt = X.text_of(r)
    assert (
        r.proc.returncode == 2
        and "input_schema_mismatch" in txt
        and bad_rel.rsplit("/", 1)[1] in txt
    ), txt[-1200:]
    assert r.arts == {}


def test_shape_tables_are_closed_per_adapter(recipe, tmp_path):
    """대화 어댑터에 QA 모양 파일(민사 꼴) / QA 어댑터에 대화 모양 파일(045 꼴)을 두면 둘 다 표 밖."""
    f1 = D.build_tech(recipe)
    f1[X.fill(X.location(recipe, "aihub_tech_multisession")[0], "qa_shaped")] = D.civil(
        "J9", "1", "01(QA)", ["문장"], q="질문?", out="답"
    )
    r1 = X.run(
        recipe, "aihub_tech_multisession", X.put(tmp_path / "c1", f1), sample="files:1", tag="x1"
    )
    assert (
        r1.proc.returncode == 2
        and "input_schema_mismatch" in X.text_of(r1)
        and "qa_shaped.json" in X.text_of(r1)
    )
    f2 = D.build_civil(recipe)
    f2[X.fill(X.location(recipe, "aihub_civil")[0], "대화꼴")] = D.flat(
        "Z1", [("질문자", "a", None, None), ("전문가", "b", None, None)]
    )
    r2 = X.run(recipe, "aihub_civil", X.put(tmp_path / "c2", f2), sample="files:1", tag="x2")
    assert (
        r2.proc.returncode == 2
        and "input_schema_mismatch" in X.text_of(r2)
        and "대화꼴.json" in X.text_of(r2)
    )


# ═══════════════════ 레코드 단위 형식 밖 = parse error 로 세고 계속 ═══════════════════
def _counts(r):
    led = X.ledger(r)
    return (
        led["records_read"],
        led["records_excluded"]["parse_error"],
        led["records_emitted"],
        led["records_without_output"],
    )


def test_rag_document_with_broken_contents_is_one_parse_error(recipe, tmp_path_factory):
    files = D.build_rag(recipe)
    k = next(iter(files))
    files[k] = [*files[k], {"id": "BAD", "data_counts": 1, "title": "t", "contents": "목록이 아님"}]
    r = X.ok(
        X.run_full(
            recipe,
            "aihub_rag",
            X.put(tmp_path_factory.mktemp("c1") / "corpus", files),
            pre="files:1,rows:1",
        )
    )
    assert _counts(r) == (4, 1, 3, 0), (
        "문서 4(R1·R2·BAD·W1) 중 BAD 하나만 parse error, 나머지 셋은 기록을 냄"
    )
    assert len(X.recs(r)) == 16 and not any("BAD" in x["id"] for x in X.recs(r))


def test_mrc151_element_without_paragraphs_is_one_parse_error(recipe, tmp_path_factory):
    files = D.build_151(recipe)
    tl = X.fill(D.g(recipe, "aihub_mrc151", 0), "span_extraction")
    files[tl]["data"].append({"doc_id": "BAD", "doc_title": "t"})
    r = X.ok(
        X.run_full(recipe, "aihub_mrc151", X.put(tmp_path_factory.mktemp("c2") / "corpus", files))
    )
    assert _counts(r) == (6, 1, 5, 0)
    assert {x["metadata"]["src"]["question_id"] for x in X.recs(r)} == {
        "P1",
        "P2",
        "T1",
        "T2",
        "T3",
        "M1",
        "M2",
        "P9",
    }


def test_complaint_instruction_with_unknown_type_is_one_parse_error(recipe, tmp_path_factory):
    files = D.build_complaint(recipe)
    k = X.fill(X.location(recipe, "aihub_civil_complaint")[2], "질의응답_가")
    files[k].append(D.consult("Gw", "k9", "다른 본문", "기타", [D.ins("c9", "지시", "답")]))
    r = X.ok(
        X.run_full(
            recipe,
            "aihub_civil_complaint",
            X.put(tmp_path_factory.mktemp("c3") / "corpus", files),
            pre="files:1,rows:1",
        )
    )
    rd, pe, em, _wo = _counts(r)
    assert (rd, pe, em) == (8, 1, 7) and len(X.recs(r)) == 7
    assert "aihub_civil_complaint:Gw:k9" not in X.doc_by_id(r)


def test_archive_qa_row_with_broken_labels_is_one_parse_error(recipe, tmp_path_factory):
    files = D.build_archives(recipe)
    k = X.fill(D.g(recipe, "aihub_national_archives", 2), "yes,no")
    files[k]["data"].append(D.qrow("cbad", "A9", "지문", "목록이 아님"))
    r = X.ok(
        X.run_full(
            recipe,
            "aihub_national_archives",
            X.put(tmp_path_factory.mktemp("c4") / "corpus", files),
            pre="files:1,rows:1",
        )
    )
    assert X.ledger(r)["records_excluded"]["parse_error"] == 1
    assert len(X.recs(r)) == 6 and "aihub_national_archives:cbad:A9" not in X.doc_by_id(r)


# ═══════════════════ 읽지 못하는 파일(잘린 JSON) — 학습 원천은 멈추지 않는다(D2-0277 덧붙임) ═══════════════════
UNREADABLE = {
    "aihub_civil": (D.build_civil, 0, ("민사법_판결문_질의응답_1z",), "files:1"),
    "aihub_rag": (D.build_rag, 0, ("구어체", "g1", "zz_cut"), "files:1,rows:1"),
    "aihub_tech_multisession": (D.build_tech, 0, ("0015",), "files:2"),
    "aihub_mrc151": (D.build_151, 0, ("text_entailment",), "files:1,rows:1"),
    "aihub_national_archives": (D.build_archives, 1, ("yes,no_cut",), "files:1,rows:1"),
}


@pytest.mark.parametrize("key", list(UNREADABLE))
def test_unreadable_file_is_one_raw_parse_error_and_the_run_continues(
    recipe, tmp_path_factory, key
):
    build, gi, stars, pre = UNREADABLE[key]
    files = build(recipe)
    good = X.run_full(
        recipe, key, X.put(tmp_path_factory.mktemp("g_" + key) / "corpus", files), pre=pre, tag="g"
    )
    X.ok(good)
    rel = X.fill(X.location(recipe, key)[gi], *stars)
    cut = (
        '{"Dataset": {}, "data": [{"doc_id": "CUT", "paragraphs": [{"context": "잘린'
        if key == "aihub_mrc151"
        else '[{"id": "CUT", "contents": [{"index": 0, "text": "잘린'
    )
    files[rel] = ("raw", cut)
    r = X.ok(
        X.run_full(
            recipe,
            key,
            X.put(tmp_path_factory.mktemp("b_" + key) / "corpus", files),
            pre=pre,
            tag="b",
        )
    )
    rows = {x["path"]: x for x in X.raw_rows(r)}
    assert "parse_error" in rows[rel]["triage"]["flags"], rows[rel]["triage"]
    assert (
        X.ledger(r)["records_excluded"]["parse_error"]
        == X.ledger(good)["records_excluded"]["parse_error"] + 1
    )
    assert X.ledger(r, "raw")["files_located"] == X.ledger(good, "raw")["files_located"] + 1
    assert {x["id"] for x in X.recs(r)} == {x["id"] for x in X.recs(good)}, (
        "읽지 못한 파일 말고는 기록이 같음"
    )
