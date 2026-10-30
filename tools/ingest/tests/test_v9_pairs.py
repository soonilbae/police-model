# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""ingest 계약 판 9 시험 ③ — hf_sft_pairs 어댑터(§14.3 ③): dolly 꼴(jsonl·지문 문서)·aya·YiSang-STEM·Magpie·YiSang-HQ(등록만) (test-engineer).

id 규칙(§14.2 ② 원천 ID 없는 키 `<rel>:<위치>`)·묶음 키(⑪)·metadata.src(④)·NaN→null·레코드 출처를 입력 행에서 독립 계산한다.
"""

from __future__ import annotations

import pytest
import v9_lib as V

DO, AY, YS, MG, YH = (
    "hf_dolly15k",
    "hf_aya",
    "hf_yisang_stem_code",
    "hf_magpie_ko_reasoning",
    "hf_yisang_hq",
)
DOLLY_REL = "databricks-dolly-15k.jsonl"
DEFAULT_REVIEW = {"level": "none", "by": "unknown", "coverage": []}


def _expect_params(key: str) -> dict:
    return V.MK.params(key)["params"]


def _common(
    rec: dict, key: str, pos: int, rel: str, raw_id_of: dict[str, str], path: str
) -> list[str]:
    """모든 기록 공통: id 모양·src_item_id 의 위치·raw 참조·출처·검토."""
    p = _expect_params(key)
    m = rec["metadata"]
    bad = []
    if rec["id"] != f"qa:{key}:{rel}:{pos}":
        bad.append(f"id {rec['id']}")
    if str(m["src_item_id"]).rsplit(":", 1)[-1] != str(pos):
        bad.append(f"src_item_id {m['src_item_id']!r} 가 위치 {pos} 에 묶이지 않음")
    if m["raw_file_id"] != raw_id_of[path]:
        bad.append(f"raw_file_id {m['raw_file_id']}")
    if m["origin_method"] != p["origin_method"] or m["origin_model"] != p.get("origin_model"):
        bad.append(f"origin {m['origin_method']}/{m['origin_model']}")
    if rec["review"] != p.get("review", DEFAULT_REVIEW):
        bad.append(f"review {rec['review']}")
    if rec["source"] != key:
        bad.append("source")
    return bad


# ═══════════════════ dolly 꼴 — 지문 문서·summary·answer_missing ═══════════════════
@pytest.fixture(scope="module")
def do():
    return V.ok(V.run(DO), "dolly 꼴")


def test_do_artifacts_all_three(do):
    assert set(do.arts) == {"raw", "text", "qa"}


def test_do_records_kind_ids_group_prompt_and_context_ref(do):
    got = V.by_id(V.recs(do))
    raw_id_of = {x["path"]: x["id"] for x in V.raw_rows(do)}
    path = "instruct/dolly/" + DOLLY_REL
    assert V.rel_of(path, V.MK.SOURCES[DO]["location"]) == DOLLY_REL
    bad = []
    assert len(got) == len(V.MK.DOLLY_ROWS)
    for pos, row in enumerate(V.MK.DOLLY_ROWS, 1):
        rec = got[f"qa:{DO}:{DOLLY_REL}:{pos}"]
        bad += [(pos, b) for b in _common(rec, DO, pos, DOLLY_REL, raw_id_of, path)]
        want_kind = "summary" if row["category"] == "summarization" else "free"
        if rec["kind"] != want_kind:
            bad.append((pos, "kind", rec["kind"], want_kind))
        if rec["prompt"]["instruction"] != V.nfc(row["instruction"]) or rec["prompt"].get(
            "question"
        ) not in (None,):
            bad.append((pos, "prompt", rec["prompt"]))
        if rec["answer"]["text"] != (
            V.nfc(row["response"]) if row["response"] else rec["answer"]["text"]
        ):
            bad.append((pos, "answer.text", rec["answer"]["text"]))
        if rec["group_id"] != V.qgroup(DO, row["instruction"], row["context"]):
            bad.append((pos, "group_id", rec["group_id"]))
        if rec["metadata"]["src"] != {"category": row["category"]}:
            bad.append((pos, "src", rec["metadata"]["src"]))
        if (rec["metadata"]["subset"], rec["metadata"]["src_split"]) != (
            "instruction_context_response",
            "none",
        ):
            bad.append(
                (pos, "subset/src_split", rec["metadata"]["subset"], rec["metadata"]["src_split"])
            )
        if row["context"]:
            want_ref = {
                "doc_id": f"{DO}:{DOLLY_REL}:{pos}",
                "src_key": "context",
                "src_value": f"{DOLLY_REL}:{pos}",
                "resolved": True,
            }
            if (rec["prompt"]["context_mode"], rec["doc_ref"]) != ("embedded", want_ref):
                bad.append((pos, "context", rec["prompt"]["context_mode"], rec["doc_ref"]))
            if rec["metadata"]["third_party_excerpt"] != ["context"]:
                bad.append((pos, "third_party_excerpt", rec["metadata"]["third_party_excerpt"]))
            if rec["metadata"]["origin_parts"]["context"] != "human":
                bad.append((pos, "origin_parts.context", rec["metadata"]["origin_parts"]))
        else:
            if (rec["prompt"]["context_mode"], rec["doc_ref"]) != ("none", None):
                bad.append((pos, "지문 없음인데", rec["prompt"]["context_mode"], rec["doc_ref"]))
            if (
                rec["metadata"]["third_party_excerpt"] != []
                or rec["metadata"]["origin_parts"]["context"] is not None
            ):
                bad.append(
                    (
                        pos,
                        "지문 없는 기록의 third_party_excerpt/origin_parts.context",
                        rec["metadata"]["third_party_excerpt"],
                        rec["metadata"]["origin_parts"],
                    )
                )
    assert not bad, bad[:6]


def test_do_summarization_is_summary_kind_with_summary_origin(do):
    """§14.3 ③: category = summarization → kind summary(원천이 적은 필드로 — 지시문 휴리스틱 아님). summary 구성요소 출처, answer 는 null(§12.1)."""
    rec = V.by_id(V.recs(do))[f"qa:{DO}:{DOLLY_REL}:2"]
    assert rec["kind"] == "summary" and rec["answer"]["text"] == "한 줄 요약"
    op = rec["metadata"]["origin_parts"]
    assert op["summary"] == "human" and op["answer"] is None and op["question"] == "human"


def test_do_empty_response_is_answer_missing_exclusion_not_a_drop(do):
    """질문·답이 비면 지금 규칙: 기록은 내고 exclude_reason = answer_missing(제외는 삭제가 아님)."""
    got = V.by_id(V.recs(do))
    rec = got[f"qa:{DO}:{DOLLY_REL}:4"]
    assert rec["triage"]["exclude_reason"] == "answer_missing", rec["triage"]
    assert [r["id"] for r in got.values() if r["triage"]["exclude_reason"]] == [rec["id"]]
    assert V.measures(do, "qa")["ingest.qa_exclude_reason_counts"].get("answer_missing") == 1


def test_do_context_documents(do):
    """§14.3 ③: 지문 → 문서 `<source>:<rel>:<위치>`(같은 지문이어도 위치마다 따로), doc_kind sft_context, qa_context, 방언 raw, third_party_document."""
    got = V.by_id(V.docs(do))
    want_pos = [i for i, r in enumerate(V.MK.DOLLY_ROWS, 1) if r["context"]]
    assert set(got) == {f"{DO}:{DOLLY_REL}:{i}" for i in want_pos} and len(want_pos) == 3
    for i in want_pos:
        row = V.MK.DOLLY_ROWS[i - 1]
        d = got[f"{DO}:{DOLLY_REL}:{i}"]
        m = d["metadata"]
        assert d["text"] == V.nfc(row["context"]), d["text"]
        assert (m["doc_kind"], m["doc_role"]) == ("sft_context", "qa_context")
        assert m["render"] == {
            "dialect": "raw",
            "renderer": "ingest.hf_sft_pairs",
            "version": "1",
        }, m["render"]
        assert m["src"] == {"category": row["category"]}
        assert m.get("third_party_document") is True
        assert m["origin_method"] == "human"


def test_do_same_question_same_context_same_group_and_distinct_ids(do):
    got = V.by_id(V.recs(do))
    a, b = got[f"qa:{DO}:{DOLLY_REL}:3"], got[f"qa:{DO}:{DOLLY_REL}:5"]
    assert a["group_id"] == b["group_id"] and a["id"] != b["id"]
    c, d = got[f"qa:{DO}:{DOLLY_REL}:1"], got[f"qa:{DO}:{DOLLY_REL}:6"]
    assert c["group_id"] == d["group_id"], "같은 질문(지문 없음) 두 행은 같은 묶음"
    assert a["group_id"] != c["group_id"]


def test_do_measures_ledger(do):
    mq, mt = V.measures(do, "qa"), V.measures(do, "text")
    n = len(V.MK.DOLLY_ROWS)
    assert mq["ingest.ledger"]["records_read"] == n and mq["ingest.qa_records"] == n
    assert mq["ingest.ledger"]["units_emitted"] == {"qa_records": n}
    assert mt["ingest.ledger"]["units_emitted"] == {"documents": 3}
    nz = {k: v for k, v in mq["ingest.qa_by_kind"].items() if v}
    assert nz == {"free": 5, "summary": 1}, nz
    assert (
        mq["ingest.qa_by_context_mode"]["embedded"] == 3
        and mq["ingest.qa_by_context_mode"]["none"] == 3
    )
    assert "category" in mq["ingest.qa_label_cardinality"]


def test_do_independent_oracles_and_product_postcheck_clean(do):
    assert not V.oracle_problems(do), V.oracle_problems(do)
    probs = {k: V.postcheck(k, a, do) for k, a in do.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


# ═══════════════════ aya 꼴 — 두 파일·split 토큰 ═══════════════════
@pytest.fixture(scope="module")
def ay():
    return V.ok(V.run(AY), "aya 꼴")


def test_ay_records(ay):
    got = V.by_id(V.recs(ay))
    raw_id_of = {x["path"]: x["id"] for x in V.raw_rows(ay)}
    bad = []
    rows = V.ordered_rows(V.MK.AYA_FILES, "instruct/aya/data")
    assert len(got) == len(rows) == 5
    for path, pos, row in rows:
        rel = V.rel_of(path, V.MK.SOURCES[AY]["location"])
        rec = got[f"qa:{AY}:{rel}:{pos}"]
        bad += [(rel, pos, b) for b in _common(rec, AY, pos, rel, raw_id_of, path)]
        split = "train" if rel.startswith("train-") else "test"
        want_src = {k: row[k] for k in ("language", "language_code", "annotation_type", "user_id")}
        checks = {
            "kind": (rec["kind"], "free"),
            "question": (rec["prompt"]["question"], V.nfc(row["inputs"])),
            "answer": (rec["answer"]["text"], V.nfc(row["targets"])),
            "group": (rec["group_id"], V.qgroup(AY, row["inputs"])),
            "src": (rec["metadata"]["src"], want_src),
            "subset": (rec["metadata"]["subset"], "inputs_targets"),
            "split": (rec["metadata"]["src_split"], split),
            "ctx": ((rec["prompt"]["context_mode"], rec["doc_ref"]), ("none", None)),
        }
        bad += [(rel, pos, k, a, b) for k, (a, b) in checks.items() if a != b]
    assert not bad, bad[:6]


def test_ay_text_artifact_is_empty_without_context(ay):
    """§14.3 ③: 지문을 내지 않는 원천의 text 산출물은 빈 산출물(문서 0 — 키 없음이 아니라 0)."""
    assert V.docs(ay) == []
    assert V.measures(ay, "text")["ingest.ledger"]["units_emitted"] == {"documents": 0}


def test_ay_same_question_two_rows_same_group(ay):
    got = V.recs(ay)
    groups = [r["group_id"] for r in got if r["prompt"]["question"] == "한국어 질문 하나"]
    assert len(groups) == 2 and len(set(groups)) == 1


def test_ay_clean(ay):
    assert not V.oracle_problems(ay), V.oracle_problems(ay)
    probs = {k: V.postcheck(k, a, ay) for k, a in ay.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}
    card = V.measures(ay, "qa")["ingest.qa_label_cardinality"]
    assert {"language_code", "annotation_type"} <= set(card), sorted(card)


# ═══════════════════ YiSang-STEM·Magpie 꼴 ═══════════════════
@pytest.fixture(scope="module")
def ys():
    return V.ok(V.run(YS), "YiSang-STEM 꼴")


def test_ys_records_groups_and_index_column_kept(ys):
    got = V.by_id(V.recs(ys))
    raw_id_of = {x["path"]: x["id"] for x in V.raw_rows(ys)}
    path = "instruct/ys/data/train-00000.parquet"
    rel = "train-00000.parquet"
    bad = []
    for pos, row in enumerate(V.MK.YS_ROWS, 1):
        rec = got[f"qa:{YS}:{rel}:{pos}"]
        bad += [(pos, b) for b in _common(rec, YS, pos, rel, raw_id_of, path)]
        if rec["prompt"]["question"] != V.nfc(row["query"]) or rec["answer"]["text"] != V.nfc(
            row["responses"]
        ):
            bad.append((pos, "본문"))
        if rec["metadata"]["src"] != {"__index_level_0__": row["__index_level_0__"]}:
            bad.append((pos, "src", rec["metadata"]["src"]))
        if (rec["metadata"]["subset"], rec["group_id"]) != (
            "query_responses",
            V.qgroup(YS, row["query"]),
        ):
            bad.append((pos, "subset/group", rec["metadata"]["subset"], rec["group_id"]))
    assert not bad, bad[:5]
    g = [got[f"qa:{YS}:{rel}:{p}"]["group_id"] for p in (1, 3)]
    assert g[0] == g[1], "같은 질문의 두 응답이 다른 묶음 — 학습/평가 양쪽으로 갈릴 수 있음"
    assert got[f"qa:{YS}:{rel}:2"]["group_id"] != g[0]


def test_ys_think_span_marks_preserved_verbatim(ys):
    """§14.2 ⑩: assistant 텍스트의 <think>…</think> 는 표지 그대로(offset 필드 없음)."""
    rec = V.by_id(V.recs(ys))[f"qa:{YS}:train-00000.parquet:1"]
    assert rec["answer"]["text"] == "<think>생각</think>풀이 하나"


def test_ys_clean(ys):
    assert not V.oracle_problems(ys), V.oracle_problems(ys)
    probs = {k: V.postcheck(k, a, ys) for k, a in ys.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


@pytest.fixture(scope="module")
def mg():
    return V.ok(V.run(MG), "Magpie 꼴")


def test_mg_src_columns_and_nan_to_null_strict_json(mg):
    got = V.by_id(V.recs(mg))
    rel = "train-00000.parquet"
    for pos, row in enumerate(V.MK.MG_ROWS, 1):
        rec = got[f"qa:{MG}:{rel}:{pos}"]
        want = V.MK.nan_to_none(
            {k: row[k] for k in ("seed", "temperature", "top_p", "min_neighbor_distance")}
        )
        assert rec["metadata"]["src"] == want, (pos, rec["metadata"]["src"], want)
        assert rec["metadata"]["subset"] == "question_answer"
    assert got[f"qa:{MG}:{rel}:2"]["metadata"]["src"]["min_neighbor_distance"] is None
    assert V.strict_records(mg.arts["qa"], "records"), "표준 JSON 으로 읽히지 않음(T3)"


def test_mg_clean(mg):
    assert not V.oracle_problems(mg), V.oracle_problems(mg)
    probs = {k: V.postcheck(k, a, mg) for k, a in mg.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


# ═══════════════════ YiSang-HQ 꼴 — 등록만 ═══════════════════
@pytest.fixture(scope="module")
def yh():
    return V.ok(V.run(YH), "YiSang-HQ 꼴 등록만")


def test_yh_register_only_all_three_artifacts_empty_but_raw(yh):
    """§14.2 ⑧: 원천 전체 등록만 — raw 는 파일 전부, text·qa 는 빈 산출물, 장부의 register_only 칸 = 레코드 수."""
    assert set(yh.arts) == {"raw", "text", "qa"}
    assert V.docs(yh) == [] and V.recs(yh) == []
    rows = V.raw_rows(yh)
    assert len(rows) == 1 and rows[0]["triage"]["exclude_reason"] == "register_only"
    n = len(V.MK.YH_ROWS)
    for k in ("text", "qa"):
        led = V.measures(yh, k)["ingest.ledger"]
        assert led["records_read"] == n and led["records_excluded"]["register_only"] == n, (k, led)
        assert led["records_emitted"] == 0 and led["records_without_output"] == 0, (k, led)
    assert V.measures(yh, "qa")["ingest.qa_records_without_output"] == 0


def test_yh_clean(yh):
    assert not V.oracle_problems(yh), V.oracle_problems(yh)
    probs = {k: V.postcheck(k, a, yh) for k, a in yh.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


# ═══════════════════ 행 단위 표본 — jsonl·parquet ═══════════════════
def test_do_rows_per_file_reads_first_m_lines():
    """§14.4: jsonl = 앞 M 줄. 지문 문서도 읽은 줄의 것만."""
    r = V.ok(V.run(DO, sample={"rows_per_file": 3}), "dolly rows:3")
    recs = V.recs(r)
    assert sorted(x["id"] for x in recs) == [f"qa:{DO}:{DOLLY_REL}:{i}" for i in (1, 2, 3)]
    assert sorted(d["id"] for d in V.docs(r)) == [f"{DO}:{DOLLY_REL}:{i}" for i in (2, 3)]
    smp = V.measures(r, "qa")["ingest.sample"]
    n = len(V.MK.DOLLY_ROWS)
    assert (smp["rows_per_file"], smp["records_in_sampled_files"], smp["records_unread"]) == (
        3,
        n,
        n - 3,
    )
    assert V.measures(r, "qa")["ingest.ledger"]["records_read"] == 3
    assert not V.oracle_problems(r), V.oracle_problems(r)
    sha, size = V.file_sha(r.corpus, "instruct/dolly/" + DOLLY_REL)
    assert [(x["sha256"], x["size"]) for x in V.raw_rows(r)] == [(sha, size)], (
        "raw 가 파일 전체의 해시가 아님"
    )


def test_aya_rows_per_file_first_m_of_each_parquet_file():
    r = V.ok(V.run(AY, sample={"rows_per_file": 1}), "aya rows:1")
    ids = sorted(x["id"] for x in V.recs(r))
    assert ids == [
        f"qa:{AY}:test-00000-of-00001.parquet:1",
        f"qa:{AY}:train-00000-of-00001.parquet:1",
    ], ids
    smp = V.measures(r, "qa")["ingest.sample"]
    assert smp["records_in_sampled_files"] == 5 and smp["records_unread"] == 3
