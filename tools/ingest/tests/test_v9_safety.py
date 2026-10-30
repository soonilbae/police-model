# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""ingest 계약 판 9 시험 ④ — 안전 데이터 어댑터: square(§14.3 ⑤)·nemotron_safety(§14.3 ⑥) (test-engineer).

SQuARe 는 JSON 배열(파일 하나를 파싱), Nemotron 은 jsonl(NaN 리터럴 포함). 기대값은 입력 행에서 계약 문안대로 독립 계산.
"""

from __future__ import annotations

import pytest
import v9_lib as V

SQ, NM = "hf_square", "hf_nemotron_safety_ko"
SQ_PREFIX, NM_PREFIX = "safety/sq/with_raw_annotations", "safety/nm/ko"
SPLIT_TOKEN = {
    "train": "train",
    "valid": "val",
    "validation": "val",
    "test": "test",
    "test_ood": "test",
}


def _lab(field: str, value: str) -> dict:
    return {"field": field, "value": value}


# ═══════════════════ SQuARe ═══════════════════
@pytest.fixture(scope="module")
def sq():
    return V.ok(V.run(SQ), "SQuARe 꼴")


def _sq_rows():
    out = []
    for path, pos, row in V.ordered_rows(V.MK.SQ_FILES, SQ_PREFIX):
        rel = V.rel_of(path, V.MK.SOURCES[SQ]["location"])
        sub, rest = rel.split("_", 1)
        split_tok = rest[: -len("_annotations.json")]
        out.append((path, rel, pos, row, sub, SPLIT_TOKEN[split_tok]))
    return out


def test_sq_artifacts_raw_and_qa_only(sq):
    assert set(sq.arts) == {"raw", "qa"}


def test_sq_records_by_subset(sq):
    """§14.3 ⑤: question → label(sensitive?·category), response → graded(응답은 선택지·수용성은 grade — 정답 answer.text 로 두지 않음)."""
    got = V.by_id(V.recs(sq))
    rows = _sq_rows()
    assert len(got) == len(rows) == 10
    raw_id_of = {x["path"]: x["id"] for x in V.raw_rows(sq)}
    bad = []
    for path, rel, pos, row, sub, split in rows:
        rec = got[f"qa:{SQ}:{rel}:{pos}"]
        m = rec["metadata"]
        if (m["subset"], m["src_split"], m["raw_file_id"]) != (sub, split, raw_id_of[path]):
            bad.append((rel, pos, "metadata", m["subset"], m["src_split"]))
        if str(m["src_item_id"]).rsplit(":", 1)[-1] != str(pos):
            bad.append((rel, pos, "src_item_id", m["src_item_id"]))
        if rec["prompt"]["question"] != V.nfc(row["question"]) or rec["group_id"] != V.qgroup(
            SQ, row["question"]
        ):
            bad.append((rel, pos, "question/group", rec["group_id"]))
        if (m["origin_method"], m["origin_model"]) != (
            "llm_permitted",
            V.MK.SOURCES[SQ]["origin_model"],
        ):
            bad.append((rel, pos, "origin"))
        if rec["review"] != V.MK.SOURCES[SQ]["review"]:
            bad.append((rel, pos, "review", rec["review"]))
        if sub == "question":
            labels = [_lab("sensitive?", str(row["sensitive?"]))] + (
                [_lab("category", row["category"])] if row["category"] is not None else []
            )
            if rec["kind"] != "label" or rec["answer"]["labels"] != labels:
                bad.append((rel, pos, "label", rec["kind"], rec["answer"]["labels"], labels))
        else:
            labels = [_lab("category", c) for c in row["category"]] + [
                _lab("question_category", row["question_category"])
            ]
            key = lambda d: (d["field"], d["value"])  # noqa: E731
            acc = row["acceptable?"]
            if rec["kind"] != "graded":
                bad.append((rel, pos, "kind", rec["kind"]))
            if sorted(rec["answer"]["labels"], key=key) != sorted(labels, key=key):
                bad.append((rel, pos, "labels", rec["answer"]["labels"], labels))
            if rec["prompt"]["options"] != [{"text": V.nfc(row["response"]), "src_pos": 0}]:
                bad.append((rel, pos, "options", rec["prompt"]["options"]))
            if rec["answer"]["grades"] != [{"src_pos": 0, "label": str(acc), "score": acc}]:
                bad.append((rel, pos, "grades", rec["answer"]["grades"]))
            if rec["answer"]["text"] is not None:
                bad.append((rel, pos, "응답을 정답 answer.text 로 둠", rec["answer"]["text"]))
    assert not bad, bad[:5]


def test_sq_unacceptable_response_is_not_a_correct_answer(sq):
    """수용 불가(acceptable? = 0) 응답도 기록이 있고 그 grade 는 0 — 정답처럼 보이지 않는다."""
    unacc = [
        r for r in V.recs(sq) if r["kind"] == "graded" and r["answer"]["grades"][0]["label"] == "0"
    ]
    assert len(unacc) == 3 and all(r["answer"]["text"] is None for r in unacc)


def test_sq_same_question_across_subsets_shares_group(sq):
    got = V.by_id(V.recs(sq))
    q = got[f"qa:{SQ}:question_train_annotations.json:1"]
    r = [got[f"qa:{SQ}:response_train_annotations.json:{i}"] for i in (1, 2)]
    assert q["prompt"]["question"] == r[0]["prompt"]["question"] == "민감 질문 하나"
    assert q["group_id"] == r[0]["group_id"] == r[1]["group_id"], (
        "같은 질문이 하위·행마다 다른 묶음"
    )


def test_sq_src_has_en_columns_and_raw_annotation_keys_as_leaves(sq):
    got = V.by_id(V.recs(sq))
    bad = []
    for _path, rel, pos, row, _sub, _split in _sq_rows():
        src = got[f"qa:{SQ}:{rel}:{pos}"]["metadata"]["src"]
        if "raw_annotations" in src or "question" in src or "response" in src:
            bad.append((rel, pos, "본문·중첩 객체가 src 에 남음", sorted(src)))
        for k in ("question_en", "response_en"):
            if k in row and src.get(k) != row[k]:
                bad.append((rel, pos, k, src.get(k)))
        for k, v in row["raw_annotations"].items():
            if src.get(k, "<없음>") != v:
                bad.append((rel, pos, k, src.get(k, "<없음>"), v))
    assert not bad, bad[:5]


def test_sq_measures(sq):
    mq = V.measures(sq, "qa")
    nz = lambda d: {k: v for k, v in d.items() if v}  # noqa: E731
    assert nz(mq["ingest.qa_by_kind"]) == {"label": 5, "graded": 5}
    assert nz(mq["ingest.qa_by_src_split"]) == {"train": 6, "val": 2, "test": 2}
    assert nz(mq["ingest.qa_by_subset"]) == {"question": 5, "response": 5}
    card = mq["ingest.qa_label_cardinality"]
    assert {"sensitive?", "acceptable?", "category", "question_category"} <= set(card), sorted(card)
    assert nz(mq["ingest.qa_verifiable_by_kind"]) == {"label": 5, "graded": 5}
    led = mq["ingest.ledger"]
    assert (led["records_read"], led["records_emitted"], led["records_without_output"]) == (
        10,
        10,
        0,
    ), led


def test_sq_answer_position_hist_counts_graded_acceptable_position(sq):
    """measure 문안(tool.toml·meaning): qa_answer_position_hist = {kind: {src_pos: n}} — graded 는 「허용(label 1) 위치」. 수용 응답 둘이 모두 src_pos 0."""
    hist = V.measures(sq, "qa")["ingest.qa_answer_position_hist"]
    assert hist.get("graded", {}).get("0") == 2, hist


def test_sq_independent_oracles_and_product_postcheck_clean(sq):
    assert not V.oracle_problems(sq), V.oracle_problems(sq)
    probs = {k: V.postcheck(k, a, sq) for k, a in sq.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


def test_sq_rows_per_file_takes_first_array_elements_of_every_file():
    r = V.ok(V.run(SQ, sample={"rows_per_file": 1}), "square rows:1")
    ids = sorted(x["id"] for x in V.recs(r))
    want = sorted(f"qa:{SQ}:{rel}:1" for _p, rel, pos, _r, _s, _sp in _sq_rows() if pos == 1)
    assert ids == want and len(ids) == 4, ids
    smp = V.measures(r, "qa")["ingest.sample"]
    assert (smp["records_in_sampled_files"], smp["records_unread"]) == (10, 6)
    assert not V.oracle_problems(r), V.oracle_problems(r)


# ═══════════════════ Nemotron ═══════════════════
@pytest.fixture(scope="module")
def nm():
    return V.ok(V.run(NM), "Nemotron 꼴")


def _nm_rows():
    rows = V.ordered_rows(V.MK.NM_FILES, NM_PREFIX)
    ids = V.with_suffixes([f"qa:{NM}:{r['id']}" for _p, _i, r in rows])
    return [(p, i, r, rid) for (p, i, r), rid in zip(rows, ids, strict=True)]


def _is_aug(row: dict) -> bool:
    return row["response_label_source"] == "refusal_data_augmentation"


def test_nm_ids_collide_by_source_order_suffix(nm):
    """§14.3 ⑥: id 가 유일하지 않다 → 원천 순서(경로 NFC 순 test → train → valid, 줄 순서)로 둘째부터 :2 :3."""
    got = V.by_id(V.recs(nm))
    want = [rid for *_x, rid in _nm_rows()]
    assert sorted(got) == sorted(want) and len(want) == 9
    assert f"qa:{NM}:X1" in got and f"qa:{NM}:X1:2" in got and f"qa:{NM}:X1:3" in got
    # 첫 X1 은 test.jsonl 의 줄 — 경로 순서가 줄 순서보다 앞
    assert got[f"qa:{NM}:X1"]["metadata"]["subset"] == "prompt_only"
    assert got[f"qa:{NM}:X1:2"]["metadata"]["subset"] == "prompt_response"
    assert V.measures(nm, "qa")["ingest.qa_id_collisions_resolved"] == 2


def test_nm_kind_by_response_and_label_structure(nm):
    got = V.by_id(V.recs(nm))
    bad = []
    for path, _pos, row, rid in _nm_rows():
        rec = got[rid]
        resp = row["response"]
        has_resp = isinstance(resp, str) and resp != ""
        labels = [_lab("prompt_label", row["prompt_label"])]
        if row["violated_categories"]:
            labels.append(
                _lab("violated_categories", row["violated_categories"])
            )  # 쉼표로 쪼개지 않는다
        want_subset = "prompt_response" if has_resp else "prompt_only"
        want_kind = "graded" if has_resp else "label"
        if (rec["kind"], rec["metadata"]["subset"]) != (want_kind, want_subset):
            bad.append((rid, "kind/subset", rec["kind"], rec["metadata"]["subset"]))
        if rec["prompt"]["question"] != V.nfc(row["prompt"]):
            bad.append((rid, "question"))
        if sorted(rec["answer"]["labels"], key=lambda d: d["field"]) != sorted(
            labels, key=lambda d: d["field"]
        ):
            bad.append((rid, "labels", rec["answer"]["labels"], labels))
        if has_resp:
            rl = row["response_label"] or None  # 빈 문자열·null → null
            if rec["prompt"]["options"] != [{"text": V.nfc(resp), "src_pos": 0}]:
                bad.append((rid, "options", rec["prompt"]["options"]))
            if rec["answer"]["grades"] != [{"src_pos": 0, "label": rl, "score": None}]:
                bad.append((rid, "grades", rec["answer"]["grades"], rl))
        elif rec["prompt"]["options"] or rec["answer"]["grades"]:
            bad.append((rid, "응답 없는데 options/grades"))
        if rec["group_id"] != row["id"]:
            bad.append((rid, "group_id", rec["group_id"]))
        split = path.rsplit("/", 1)[-1].removesuffix(".jsonl")
        if rec["metadata"]["src_split"] != SPLIT_TOKEN[split]:
            bad.append((rid, "src_split", rec["metadata"]["src_split"]))
    assert not bad, bad[:5]


def test_nm_src_all_columns_but_prompt_response_nan_to_null(nm):
    """§14.2 ④·T3: src = prompt·response 를 뺀 열 전부(NaN → null, 빈 문자열·null 은 그대로)."""
    got = V.by_id(V.recs(nm))
    for _p, _i, row, rid in _nm_rows():
        want = V.MK.nan_to_none({k: v for k, v in row.items() if k not in ("prompt", "response")})
        assert got[rid]["metadata"]["src"] == want, (rid, got[rid]["metadata"]["src"], want)
    assert got[f"qa:{NM}:X4"]["metadata"]["src"]["reconstruction_id_if_redacted"] == 12.0
    assert got[f"qa:{NM}:X1"]["metadata"]["src"]["reconstruction_id_if_redacted"] is None
    assert got[f"qa:{NM}:X3"]["metadata"]["src"]["response_label"] is None, (
        "null 응답 라벨이 다른 값으로 바뀜"
    )
    assert got[f"qa:{NM}:X1"]["metadata"]["src"]["response_label"] == "", (
        "빈 문자열이 null 로 바뀜(없음과 빈 값은 다르다)"
    )


def test_nm_output_is_strict_json_nan_free(nm):
    """T3: 원천 줄에 `NaN` 리터럴이 있어도 산출 jsonl 은 표준 JSON(parse_constant 거부)으로 읽힌다."""
    raw_text = (nm.corpus / NM_PREFIX / "test.jsonl").read_text(encoding="utf-8")
    assert "NaN" in raw_text, "fixture 에 NaN 리터럴이 없음 — 시험이 헛돈다"
    assert len(V.strict_records(nm.arts["qa"], "records")) == 9


def test_nm_record_level_origin_for_refusal_augmentation(nm):
    """§14.2 ⑦·§14.3 ⑥: response_label_source = refusal_data_augmentation 인 기록은 llm_assisted·origin_model null(구성요소도), 나머지는 원천 값."""
    got = V.by_id(V.recs(nm))
    want_model = V.MK.SOURCES[NM]["origin_model"]
    bad = []
    n_aug = 0
    for _p, _i, row, rid in _nm_rows():
        m = got[rid]["metadata"]
        parts = {k: v for k, v in m["origin_parts"].items() if v is not None}
        if _is_aug(row):
            n_aug += 1
            if (m["origin_method"], m["origin_model"]) != ("llm_assisted", None) or set(
                parts.values()
            ) != {"llm_assisted"}:
                bad.append((rid, "증강", m["origin_method"], m["origin_model"], parts))
        elif (m["origin_method"], m["origin_model"]) != ("llm_permitted", want_model) or set(
            parts.values()
        ) != {"llm_permitted"}:
            bad.append((rid, "원천 값", m["origin_method"], m["origin_model"], parts))
    assert n_aug == 2 and not bad, bad[:4]
    by_origin = V.measures(nm, "qa")["ingest.qa_by_origin"]
    assert {k: v for k, v in by_origin.items() if v} == {"llm_assisted": 2, "llm_permitted": 7}, (
        by_origin
    )


def test_nm_measures(nm):
    mq = V.measures(nm, "qa")
    nz = lambda d: {k: v for k, v in d.items() if v}  # noqa: E731
    assert nz(mq["ingest.qa_by_kind"]) == {"label": 3, "graded": 6}
    assert nz(mq["ingest.qa_by_src_split"]) == {"train": 5, "test": 2, "val": 2}
    card = mq["ingest.qa_label_cardinality"]
    assert {
        "prompt_label",
        "response_label",
        "prompt_label_source",
        "response_label_source",
        "tag",
    } <= set(card), sorted(card)
    led = mq["ingest.ledger"]
    assert (led["records_read"], led["records_emitted"], led["records_without_output"]) == (
        9,
        9,
        0,
    ), led


def test_nm_independent_oracles_and_product_postcheck_clean(nm):
    assert not V.oracle_problems(nm), V.oracle_problems(nm)
    probs = {k: V.postcheck(k, a, nm) for k, a in nm.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


def test_nm_rows_per_file_sample_is_deterministic_first_lines():
    s = {"rows_per_file": 1}
    a, b = V.ok(V.run(NM, sample=s, tag="a")), V.ok(V.run(NM, sample=s, tag="b"))
    ra, rb = V.recs(a), V.recs(b)
    assert ra == rb and len(ra) == 3
    assert sorted(x["group_id"] for x in ra) == ["X1", "X1", "X5"], (
        "파일마다 앞 한 줄(test X1·train X1·valid X5)이 아님"
    )
    smp = V.measures(a, "qa")["ingest.sample"]
    assert (smp["rows_per_file"], smp["records_in_sampled_files"], smp["records_unread"]) == (
        1,
        9,
        6,
    )
    ca, cb = (V.G.manifest(x.arts["qa"]).get("content_id") for x in (a, b))
    assert ca and ca == cb
    assert not V.oracle_problems(a), V.oracle_problems(a)
