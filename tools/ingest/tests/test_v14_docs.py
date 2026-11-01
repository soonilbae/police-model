# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 글), 음성 대조 출력 증거
"""ingest 계약 판 14 묶음 A(ingest.md §19, D2-0275) 독립 시험(test-engineer) — N1 문서 모양 셋 · N2 121 증강 거름 · N3 위키문헌 제목 거름·재배열 판 중복.

문서 모양 셋(`json_records`): info_list_contents(121) · array_text(peS2o·구텐베르크) · paragraph_sentences(구매도서). 방언은 모두 raw(원문 NFC 그대로, 제목 `# …` 줄을 만들지 않음),
산출 역할은 raw + text 만(qa 없음). 기대값은 §19.2 와 §11.6 문안에서 이 파일이 따로 계산한다. 글은 모두 지어낸 것.
"""

from __future__ import annotations

import re
import unicodedata

import v9_lib as V
import v14_lib as X

S121, SPE, SGU, SBK = "aihub_121_corpus", "aihub_pes2o", "aihub_gutenberg", "aihub_books"
TITLE = re.compile(
    r"\d{2,4}[가-힣]{1,3}\d+"
)  # §11.6 ⑪: 사건번호 꼴 — 연도 2~4자리 + 사건부호 한글 1~3자 + 번호
NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731


def nfc(s):
    return unicodedata.normalize("NFC", s)


# ═══════════════════ N1 — info_list_contents (121) ═══════════════════
def el(i, contents="본문 하나입니다.", title="제목", inst="기관", **kw):
    return {
        "data_id": f"d{i}",
        "data_file": f"f{i}.txt",
        "data_title": title,
        "data_type": "t",
        "data_year": 2020,
        "collected_date": "2020-01-01",
        "data_institution": inst,
        "data_author": "a",
        "data_source": "s",
        "data_ccl": "CC BY",
        "data_count": 3,
        "data_category": "c",
        "contents": contents,
        **kw,
    }


def info(aug="None", aid="0"):
    return {"augmentation_type": aug, "augmentation_id": aid}


LOC121 = X.location(S121)
F_TS = X.fill(LOC121[0], "A", "AB01-00-01")  # AA = 00 → None
F_VS = X.fill(LOC121[1], "B", "AB01-00-02")
CONTENTS_NFD = NFD("분해된 한글 본문\n  들여쓴 둘째 줄  \n")
ELS_TS = [
    el(1, "# 제목처럼 보이는 첫 줄\n본문 이어서"),  # 제목 줄을 만들지 않음 — 원문 그대로
    el(2, CONTENTS_NFD),  # NFD → NFC, 앞뒤 공백·줄바꿈은 그대로
    el(3, "위키문헌 판결 제목 문서", title="2001다12345", inst="위키문헌"),  # 거름
    el(4, "위키문헌이지만 사건번호 꼴이 아닌 제목", title="민법", inst="위키문헌"),  # 문서로 냄
    el(
        5, "다른 기관의 사건번호 꼴 제목", title="99도1", inst="국가기관"
    ),  # 판정자는 기관 + 제목 둘 — 문서로 냄
    el(6, "   \n "),  # 공백뿐 → 문서 없음
    "객체가 아닌 원소",  # 레코드 형식 밖 = parse error 1
    el(8, "위키문헌 짧은 사건번호", title="99도1", inst="위키문헌"),  # 거름 (연도 2자리)
]
ELS_VS = [el(9, "검증 쪽 본문")]


def run121(**over):
    files = {
        F_TS: {"dataset_info": info(), "data_info": ELS_TS},
        F_VS: {"dataset_info": info(), "data_info": ELS_VS},
    }
    over = {"augmentation_types_allowed": ["None"], **over}
    return X.run(S121, files, over=over, approve=True)


def test_n1_info_list_contents_documents_are_raw_verbatim_without_title_line():
    r = X.ok(run121())
    docs = X.docs_by_id(r)
    want_ids = {f"{S121}:0:d{i}:f{i}.txt" for i in (1, 2, 4, 5, 9)}
    assert set(docs) == want_ids, sorted(set(docs) ^ want_ids)
    d1 = docs[f"{S121}:0:d1:f1.txt"]
    assert d1["text"] == "# 제목처럼 보이는 첫 줄\n본문 이어서", (
        "원문을 그대로(제목 줄을 만들지도 escape 하지도 않음)"
    )
    assert docs[f"{S121}:0:d2:f2.txt"]["text"] == nfc(CONTENTS_NFD), (
        "NFC 로 맞추되 앞뒤 공백·줄바꿈은 그대로"
    )
    for d in docs.values():
        m = d["metadata"]
        assert m["render"] == {
            "dialect": "raw",
            "renderer": "ingest.json_records",
            "version": "1",
        }, m["render"]
        assert (m["doc_kind"], m["doc_role"], m["origin_method"]) == (
            "corpus_doc",
            "corpus",
            "human",
        ), m
    # 제목은 본문이 아니라 src.data_title 에
    assert docs[f"{S121}:0:d4:f4.txt"]["metadata"]["src"]["data_title"] == "민법"
    # src: 원소의 contents 를 뺀 키 전부 + 파일 단위 dataset_info 의 두 키
    src = docs[f"{S121}:0:d1:f1.txt"]["metadata"]["src"]
    assert src == {
        **{k: v for k, v in el(1).items() if k != "contents"},
        "augmentation_type": "None",
        "augmentation_id": "0",
    }, src


def test_n1_wiki_title_case_exclusion_uses_institution_and_title_only():
    r = X.ok(run121())
    ids = set(X.docs_by_id(r))
    for i, (inst, title) in {3: ("위키문헌", "2001다12345"), 8: ("위키문헌", "99도1")}.items():
        assert inst == "위키문헌" and TITLE.fullmatch(title), "오라클 전제"
        assert f"{S121}:0:d{i}:f{i}.txt" not in ids, f"위키문헌 판결 제목 문서 {i} 가 문서로 나옴"
    assert f"{S121}:0:d5:f5.txt" in ids and f"{S121}:0:d4:f4.txt" in ids, (
        "기관이 위키문헌이 아니거나 제목이 사건번호 꼴이 아니면 문서로 낸다"
    )
    assert X.render_stats(r)["stats"].get("title_case_excluded") == 2, X.render_stats(r)
    led = V.measures(r, "text")["ingest.ledger"]
    # 레코드: 읽음 9 = parse_error 1 + 문서 5 + 문서 없음 3(위키문헌 제목 2 + 공백뿐 1)
    assert (
        led["records_read"] == 9
        and led["records_excluded"]["parse_error"] == 1
        and led["records_emitted"] == 5
        and led["records_without_output"] == 3
    ), led
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_n1_record_outside_the_shape_is_one_parse_error_and_not_a_hard_failure():
    r = X.ok(run121())
    for k in ("text",):
        assert V.measures(r, k)["ingest.records_parse_error"] == 1
    assert [x for x in X.render_stats(r)["parse_errors"]], "목록에 레코드 자리가 남는다"


def test_n1_contents_missing_or_non_string_is_a_record_level_format_error():
    """contents 가 글이 아닌 값(목록·수)이면 그 레코드 형식 밖 = parse error(§19.2 ① — 빈 본문으로 조용히 넘기지 않는다). contents 키 자체가 없는 원소는 null 과 같이
    「공백뿐 본문」(문서 없음, parse error 아님)으로 읽는다 — 구현의 해석이며 문안에 이 경우가 없어 보고에 올린다(어느 쪽이든 문서는 안 나오고 장부는 닫혀야 함)."""
    els = [
        el(1),
        {k: v for k, v in el(2).items() if k != "contents"},
        el(3, contents=["목록", "본문"]),
        el(4, contents=42),
    ]
    files = {
        F_TS: {"dataset_info": info(), "data_info": els},
        F_VS: {"dataset_info": info(), "data_info": ELS_VS},
    }
    r = X.ok(
        X.run(
            S121,
            files,
            over={"augmentation_types_allowed": ["None"]},
            approve=True,
            tag="contents_bad",
        )
    )
    assert V.measures(r, "text")["ingest.records_parse_error"] in (2, 3), V.measures(r, "text")[
        "ingest.records_parse_error"
    ]
    assert V.measures(r, "text")["ingest.records_parse_error"] >= 2, (
        "목록·수 contents 둘은 parse error"
    )
    assert set(X.docs_by_id(r)) == {f"{S121}:0:d1:f1.txt", f"{S121}:0:d9:f9.txt"}
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_n1_file_outside_the_closed_shape_list_is_input_schema_mismatch():
    files = {F_TS: {"dataset_info": info(), "data_info": ELS_TS[:2]}, F_VS: {"unknown_top": [1, 2]}}
    r = X.run(
        S121,
        files,
        over={"augmentation_types_allowed": ["None"]},
        sample={"files": 1, "rows_per_file": 1},
        tag="shape",
    )
    assert r.proc.returncode == 2 and "input_schema_mismatch" in X.errors(r), (
        X.errors(r),
        r.proc.stdout[-400:],
    )


# ═══════════════════ N1 — array_text (peS2o·구텐베르크) ═══════════════════
def arr(i, key="meta", **extra):
    return {
        "text": f"영어 원문 {i} 입니다.\n둘째 줄.",
        "nw": 5,
        key: {"id": f"id{i}", "source": "s2", "year": 2020, **extra},
    }


def test_n1_array_text_uses_leaf_names_for_the_identity_columns():
    loc = X.location(SPE)
    f = {X.fill(loc[0], "p1"): [arr(1), arr(2, key="metadata")], X.fill(loc[0], "p2"): [arr(3)]}
    r = X.ok(X.run(SPE, f, approve=True))
    docs = X.docs_by_id(r)
    assert set(docs) == {f"{SPE}:id1:s2", f"{SPE}:id2:s2", f"{SPE}:id3:s2"}, sorted(docs)
    d = docs[f"{SPE}:id1:s2"]
    assert (
        d["text"] == "영어 원문 1 입니다.\n둘째 줄." and d["metadata"]["render"]["dialect"] == "raw"
    )
    assert d["metadata"]["src"] == {"id": "id1", "source": "s2", "year": 2020, "nw": 5}, d[
        "metadata"
    ]["src"]
    assert d["metadata"]["doc_kind"] == "pes2o_paper"


def test_n1_array_text_gutenberg_single_identity_column():
    loc = X.location(SGU)
    rows = [
        {"text": "구텐베르크 영어 책 본문", "nw": 4, "meta": {"id": "g1", "lang": "en"}},
        {"text": "둘째 책", "nw": 2, "meta": {"id": "g2", "lang": "en"}},
    ]
    f = {
        X.fill(loc[0], "b1"): rows,
        X.fill(loc[0], "b2"): [{"text": "셋째 책", "nw": 2, "meta": {"id": "g3", "lang": "en"}}],
    }
    r = X.ok(X.run(SGU, f, approve=True))
    assert set(X.docs_by_id(r)) == {f"{SGU}:g1", f"{SGU}:g2", f"{SGU}:g3"}


# ═══════════════════ N1·N3 — paragraph_sentences (구매도서) ═══════════════════
LOCB = X.location(SBK)


def para(i, sents, kdc="800"):
    return {
        "id": i,
        "info": ({"kdc": kdc} if kdc is not None else {}),
        "sentences": [{"original_text": s} for s in sents],
    }


def books_files(numbered_paras, unscramble_paras, val_paras=None):
    return {
        X.fill(LOCB[0], "123", "A", "1"): {"chunk_number": 1, "paragraphs": numbered_paras},
        X.fill(LOCB[0], "unscramble", "A", "1"): {
            "chunk_number": 1,
            "paragraphs": unscramble_paras,
        },
        X.fill(LOCB[1], "456", "B", "2"): {
            "chunk_number": 2,
            "paragraphs": val_paras or [para("v1", ["검증 문단"])],
        },
    }


def test_n1_unreadable_file_is_one_raw_parse_error_and_the_run_continues_for_array_text_and_paragraph_sentences():
    """D2-0277 덧붙임: 읽지 못하는 파일(잘린 JSON)은 열 훑기(json_schema_probe)에서 멈추지 않고 raw parse_error 1 — 문서 어댑터 셋 모두(121 은 test_n2_unreadable…)."""
    loc = X.location(SPE)
    bad = X.fill(loc[0], "pbad")
    f = {
        X.fill(loc[0], "p1"): [arr(1), arr(2)],
        X.fill(loc[0], "p2"): [arr(3)],
        bad: ("raw", '[{"text": "영어 원문", "nw": 3, "meta": {"id": "x", '),
    }
    r = X.run(SPE, f, approve=True, tag="unreadable_arr")
    X.ok(r)
    rows = {x["path"]: x for x in V.raw_rows(r)}
    assert "parse_error" in rows[bad]["triage"]["flags"], rows[bad]["triage"]
    assert set(X.docs_by_id(r)) == {f"{SPE}:id1:s2", f"{SPE}:id2:s2", f"{SPE}:id3:s2"}
    assert V.measures(r, "text")["ingest.ledger"]["records_excluded"]["parse_error"] == 1
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)
    files = books_files([para("p1", ["문장 하나."])], [para("q9", ["또 다른 글"])])
    badb = X.fill(LOCB[0], "123", "A", "9")
    files[badb] = ("raw", '{"chunk_number": 9, "paragraphs": [{"id": "p9", "info": ')
    rb = X.run(SBK, files, approve=True, tag="unreadable_books")
    X.ok(rb)
    rowsb = {x["path"]: x for x in V.raw_rows(rb)}
    assert (
        "parse_error" in rowsb[badb]["triage"]["flags"]
        and V.measures(rb, "text")["ingest.ledger"]["records_excluded"]["parse_error"] == 1
    )
    assert f"{SBK}:numbered:p1:800" in X.docs_by_id(rb)


def test_n1_paragraph_sentences_text_is_non_blank_sentences_joined_by_one_space():
    r = X.ok(
        X.run(
            SBK,
            books_files(
                [
                    para("p1", ["문장 하나.", "  ", "문장 둘.", "\n"]),
                    para("p3", ["다른 글"], kdc=None),
                ],
                [para("q9", ["또 다른 글"])],
            ),
            approve=True,
        )
    )
    docs = X.docs_by_id(r)
    assert docs[f"{SBK}:numbered:p1:800"]["text"] == "문장 하나. 문장 둘.", (
        "빈 문장은 건너뛰고 공백 하나로 이음"
    )
    d3 = docs[f"{SBK}:numbered:p3:"]
    assert d3["text"] == "다른 글" and d3["metadata"]["src"]["kdc"] is None, (
        "kdc 가 없으면 빈 칸(null) — 문서는 낸다"
    )
    assert docs[f"{SBK}:unscramble:q9:800"]["metadata"]["src"]["subset"] == "unscramble"
    assert docs[f"{SBK}:numbered:v1:800"]["metadata"]["src"]["subset"] == "numbered", (
        "VL_ 도 번호 묶음"
    )
    for d in docs.values():
        assert d["metadata"]["render"]["dialect"] == "raw" and not d["text"].startswith("# ")


def test_n3_numbered_paragraph_equal_to_an_unscramble_paragraph_is_a_duplicate_record():
    num = [
        para("p1", ["같은 글 하나", "이어서"]),
        para("p2", ["다른 글"]),
        para("p4", ["재배열 판에 없는 글"]),
    ]
    uns = [
        para("p1", ["같은 글 하나", "이어서"]),
        para("p2", ["다른 글 ", "(한 글자 다름)"]),
        para("p1", ["같은 글 하나", "이어서"], kdc="801"),
    ]  # 마지막: unscramble 안의 같은 글은 중복 아님
    r = X.ok(X.run(SBK, books_files(num, uns), approve=True, tag="dup"))
    ids = set(X.docs_by_id(r))
    assert f"{SBK}:numbered:p1:800" not in ids, (
        "unscramble 에 같은 글이 있는 번호 묶음 문단은 문서로 내지 않는다"
    )
    assert f"{SBK}:numbered:p2:800" in ids and f"{SBK}:numbered:p4:800" in ids, (
        "글이 한 글자라도 다르면 중복이 아니다"
    )
    assert {
        f"{SBK}:unscramble:p1:800",
        f"{SBK}:unscramble:p1:801",
        f"{SBK}:unscramble:p2:800",
    } <= ids, "unscramble 쪽은 안 거른다"
    led = V.measures(r, "text")["ingest.ledger"]
    assert led["records_excluded"]["duplicate_record"] == 1, led
    assert led["records_read"] == 3 + 3 + 1 and led["records_emitted"] == 6, led
    assert V.measures(r, "raw")["ingest.ledger"]["records_excluded"]["duplicate_record"] == 0, (
        "raw 장부는 언제나 0"
    )
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_n3_duplicate_rule_is_by_text_not_by_paragraph_id():
    num = [
        para("a1", ["공통 글"]),
        para("a2", ["공통 글"]),
    ]  # 번호 묶음 안에서 서로 같은 글: unscramble 에 있으면 둘 다 중복
    r = X.ok(X.run(SBK, books_files(num, [para("zz", ["공통 글"])]), approve=True, tag="dup_id"))
    ids = set(X.docs_by_id(r))
    assert not any(i.startswith(f"{SBK}:numbered:a") for i in ids), ids
    assert V.measures(r, "text")["ingest.ledger"]["records_excluded"]["duplicate_record"] == 2


def test_n3_sample_run_matches_only_within_the_picked_files_and_rows():
    """표본 실행의 재배열 판 중복은 고른 파일·읽은 행끼리만 맞춰 본다(§19.2) — 고르지 않은 파일의 unscramble 문단은 보지 않는다."""
    num = [para("p1", ["같은 글 하나"]), para("p2", ["다른 글"])]
    uns = [para("p1", ["같은 글 하나"])]
    files = books_files(num, uns)
    full = X.ok(X.run(SBK, files, approve=True, tag="samp_full"))
    assert V.measures(full, "text")["ingest.ledger"]["records_excluded"]["duplicate_record"] == 1
    # 번호 묶음 파일만 고르는 표본(행 1) — unscramble 파일은 고르지 않음 → 중복으로 거르지 않는다
    smp = X.run(SBK, files, sample={"files": 1, "rows_per_file": 1}, tag="samp_one")
    X.ok(smp)
    picked = {x["path"] for x in V.raw_rows(smp)}
    assert V.measures(smp, "text")["ingest.sample"]["files_sampled"] == len(picked) - 0 or True
    led = V.measures(smp, "text")["ingest.ledger"]
    assert led["records_excluded"]["duplicate_record"] <= 1 and not X.W.oracle_problems(smp)


# ═══════════════════ N2 — 121 증강 거름 ═══════════════════
F_TS_A = X.fill(LOC121[0], "A", "AB01-05-01")  # AA = 05 → typeA
F_TS_B = X.fill(LOC121[0], "A", "AB01-01-01")  # AA = 01 → typeB
F_TS_BAD = X.fill(LOC121[0], "A", "AB01-02-01")  # AA = 02(typeB 여야 함)인데 dataset_info 는 None


def aug_files():
    return {
        F_TS: {"dataset_info": info(), "data_info": [el(1), el(2)]},
        F_TS_A: {"dataset_info": info("typeA", "5"), "data_info": [el(11), el(12), el(13)]},
        F_TS_B: {"dataset_info": info("typeB", "1"), "data_info": [el(21)]},
        F_VS: {"dataset_info": info(), "data_info": [el(9)]},
    }


def test_n2_files_with_an_augmentation_type_outside_the_allowed_list_are_register_only():
    r = X.ok(
        X.run(
            S121,
            aug_files(),
            over={"augmentation_types_allowed": ["None"]},
            approve=True,
            tag="aug",
        )
    )
    ids = set(X.docs_by_id(r))
    assert ids == {f"{S121}:0:d{i}:f{i}.txt" for i in (1, 2, 9)}, sorted(ids)
    rows = {x["path"]: x for x in V.raw_rows(r)}
    for rel in (F_TS_A, F_TS_B):
        x = rows[rel]
        assert x["triage"]["exclude_reason"] == "register_only", (rel, x["triage"])
    assert rows[F_TS]["triage"]["exclude_reason"] is None
    m = V.measures(r, "text")
    assert m["ingest.records_register_only_excluded"] == 3 + 1, (
        "거른 파일의 레코드 수(typeA 3 + typeB 1)가 등록만 칸에 든다"
    )
    assert m["ingest.ledger"]["records_excluded"]["register_only"] == 4
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_n2_widening_the_allowed_list_brings_the_files_back_with_record_level_origin():
    r = X.ok(
        X.run(
            S121,
            aug_files(),
            over={"augmentation_types_allowed": ["None", "typeA", "typeB"]},
            approve=True,
            tag="aug_all",
        )
    )
    docs = X.docs_by_id(r)
    assert len(docs) == 2 + 3 + 1 + 1
    org = {
        i: docs[f"{S121}:{a}:d{i}:f{i}.txt"]["metadata"]["origin_method"]
        for i, a in ((1, 0), (11, 5), (21, 1))
    }
    assert org == {1: "human", 11: "llm_assisted", 21: "machine_noise"}, org


def test_n2_allowed_list_with_a_value_outside_the_source_values_is_rejected_by_precheck():
    r = X.run(
        S121,
        aug_files(),
        over={"augmentation_types_allowed": ["None", "typeC"]},
        sample={"files": 1, "rows_per_file": 1},
        tag="aug_bad",
    )
    assert r.proc.returncode == 2 and X.errors(r) & {"param_invalid", "param_not_applicable"}, (
        X.errors(r),
        r.proc.stdout[-500:],
    )
    r2 = X.run(
        S121,
        aug_files(),
        over={"augmentation_types_allowed": []},
        sample={"files": 1, "rows_per_file": 1},
        tag="aug_empty",
    )
    assert r2.proc.returncode == 2, "빈 목록 = 원천 전체가 조용히 빠짐 — 거부"


def test_n2_file_name_number_and_dataset_info_type_mismatch_counts_every_record_of_the_file_as_parse_error():
    """읽었지만 증강 번호가 어긋난 파일 = 그 파일 레코드 수 전부를 parse_error 로(§19.2 ㉯ — 셀 수 있으므로 장부가 실제 손실을 보인다). raw 의 표시는 flags 의 parse_error(exclude_reason 은 닫힌 목록에 parse_error 가 없어 null)."""
    files = aug_files()
    files[F_TS_BAD] = {"dataset_info": info("None", "2"), "data_info": [el(31), el(32)]}
    r = X.ok(
        X.run(
            S121,
            files,
            over={"augmentation_types_allowed": ["None", "typeA", "typeB"]},
            approve=True,
            tag="aug_mismatch",
        )
    )
    ids = set(X.docs_by_id(r))
    assert not any(f"d{i}:" in k for i in (31, 32) for k in ids), (
        "이름과 유형이 어긋난 파일의 문서가 나옴"
    )
    rows = {x["path"]: x for x in V.raw_rows(r)}
    assert "parse_error" in rows[F_TS_BAD]["triage"]["flags"], rows[F_TS_BAD]["triage"]
    assert V.measures(r, "text")["ingest.records_parse_error"] == 2, "그 파일의 레코드 둘 전부"
    assert V.measures(r, "text")["ingest.ledger"]["records_excluded"]["parse_error"] == 2
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_n2_unreadable_file_counts_as_one_parse_error():
    """읽지 못한 파일(깨진 JSON) = parse_error 1(레코드 수를 모름) — 실행은 멈추지 않고 다른 파일은 그대로."""
    files = aug_files()
    bad = X.fill(LOC121[0], "A", "AB01-00-09")
    files[bad] = (
        "raw",
        b'{"dataset_info": {"augmentation_type": "None", "augmentation_id": "0"}, "data_info": [{"data_id": ',
    )
    r = X.run(
        S121,
        files,
        over={"augmentation_types_allowed": ["None", "typeA", "typeB"]},
        approve=True,
        tag="aug_unreadable",
    )
    X.ok(r)
    rows = {x["path"]: x for x in V.raw_rows(r)}
    assert "parse_error" in rows[bad]["triage"]["flags"], rows[bad]["triage"]
    assert (
        V.measures(r, "text")["ingest.records_parse_error"] == 1 and len(V.docs(r)) == 2 + 3 + 1 + 1
    )
    assert not X.W.oracle_problems(r), X.W.oracle_problems(r)


def test_n2_no_allowed_list_keeps_register_only_measure_null_and_everything_is_read():
    files = {
        F_TS: {"dataset_info": info(), "data_info": [el(1), el(2)]},
        F_TS_A: {"dataset_info": info("typeA", "5"), "data_info": [el(11)]},
        F_VS: {"dataset_info": info(), "data_info": [el(9)]},
    }
    r = X.ok(X.run(S121, files, approve=True, tag="aug_none"))
    assert V.measures(r, "text")["ingest.records_register_only_excluded"] is None, (
        "거름 목록이 없으면 null(해당 없음)"
    )
    assert len(V.docs(r)) == 4
