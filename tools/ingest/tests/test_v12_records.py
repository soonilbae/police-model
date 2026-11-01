# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 12 레코드 규칙(ingest.md §17.3 ②③④⑤⑧⑨) 독립 시험(test-engineer) — T33 방언 raw 중복 키 · T34 깨진 행 · T35 id 모호함 · T37 비문자열 본문·NaN.

기대값은 §17.3 문안에서 이 파일이 따로 계산한다(제품 함수는 판정에 쓰지 않는다 — 단 방언별 키의 「같음/다름」은 body_hash 를 직접 불러 관계로만 본다).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
import v9_lib as V
import v11_lib as X

MK = V.MK
FW, FM, DO, SQ, NMK, OA = (
    "hf_fineweb2_kor",
    "hf_finemath_4plus",
    "hf_dolly15k",
    "hf_square",
    "hf_nemotron_safety_ko",
    "hf_oasst2",
)


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def sha(t: str) -> str:
    return hashlib.sha256(norm(t).encode("utf-8")).hexdigest()


# ═══════════════════ T33 — 방언 raw 문서의 중복 키 = 전체 본문 ═══════════════════
def _fw_row(i: str, text: str) -> dict:
    return {
        "id": f"<urn:uuid:{i}>",
        "text": text,
        "url": f"http://x/{i}",
        "language": "kor_Hang",
        "language_score": 0.9,
    }


T33_ROWS = [
    _fw_row("d1", "# 제목 A\n같은 본문 문단입니다. 길이를 조금 더 늘립니다."),
    _fw_row("d2", "# 제목 B\n같은 본문 문단입니다. 길이를 조금 더 늘립니다."),  # 첫 줄만 다름
    _fw_row(
        "d3", "# 제목 A\n같은  본문 문단입니다.  길이를 조금 더 늘립니다.\n"
    ),  # d1 과 공백만 다름 → 같은 묶음
    _fw_row("d4", "전혀 다른 문서입니다."),
]


def _fw_run(rows, tag):
    c = V.fresh_dir(f"t33_{tag}") / "corpus"
    MK.write_parquet(c / "replay/fw2/data/train-00000.parquet", rows, row_group_size=2)
    return V.ok(V.run(FW, corp=c, tag=f"t33_{tag}"))


def test_t33_raw_dialect_documents_differing_only_in_first_heading_line_are_not_duplicates():
    r = _fw_run(T33_ROWS, "a")
    by = {d["id"].split(":", 1)[1]: d for d in V.docs(r)}
    g = {k.strip("<>").split(":")[-1]: v["metadata"]["triage"]["dup_group"] for k, v in by.items()}
    print("dup_group:", g)
    assert all(d["metadata"]["render"]["dialect"] == "raw" for d in V.docs(r))
    assert g["d1"] is not None and g["d1"] == g["d3"], "공백만 다른 전체 본문은 한 묶음"
    assert g["d2"] is None, "첫 `# ` 줄만 다른데 본문 전체가 다른 문서와 한 묶음이 됨(판 11 결함)"
    assert g["d4"] is None
    m = V.measures(r, "text")
    assert m["ingest.dup_groups"] == 1 and m["ingest.dup_documents"] == 2, (
        m["ingest.dup_groups"],
        m["ingest.dup_documents"],
    )


def test_t33_group_key_is_the_whitespace_normalized_full_text_hash():
    """같은 전체 본문 둘(d1·d3)의 키는 정규화한 전체 본문 sha256 으로 만든 값과 관계가 같다: d1·d3 → 같음, d2 → 다름 (오라클 관계)."""
    assert sha(T33_ROWS[0]["text"]) == sha(T33_ROWS[2]["text"]) != sha(T33_ROWS[1]["text"])
    from pmodel_ingest import checks, register

    t1, t2, t3 = (x["text"] for x in T33_ROWS[:3])
    # raw: 전체 본문
    assert (
        register.body_hash(t1, "raw")
        == register.body_hash(t3, "raw")
        != register.body_hash(t2, "raw")
    )
    assert (
        checks.body_hash_recheck(t1, "raw")
        == checks.body_hash_recheck(t3, "raw")
        != checks.body_hash_recheck(t2, "raw")
    )
    # md-v1: 첫 `# ` 줄을 뺀다 — 제목만 다른 둘은 같은 키(그대로)
    assert register.body_hash(t1, "md-v1") == register.body_hash(t2, "md-v1")
    assert checks.body_hash_recheck(t1, "md-v1") == checks.body_hash_recheck(t2, "md-v1")
    # 제품 키와 recheck 의 키가 같은 값
    for d in ("raw", "md-v1"):
        assert register.body_hash(t1, d) == checks.body_hash_recheck(t1, d)


def test_t33_triage_recheck_passes_and_catches_a_tampered_group(tmp_path):
    r = _fw_run(T33_ROWS, "b")
    assert not [p for p in V.postcheck("text", r.arts["text"], r) if "triage_recheck" in p]
    sc = V.scratch(r, tmp_path / "t")

    def merge(rows):
        by = {x["id"].split(":", 1)[1].strip("<>").split(":")[-1]: x for x in rows}
        by["d2"]["metadata"]["triage"]["dup_group"] = by["d1"]["metadata"]["triage"][
            "dup_group"
        ]  # 판 11 식 묶음으로 변조

    V.rewrite_shards(sc["text"], "documents", merge)
    probs = V.postcheck("text", sc["text"], r, sc)
    print("묶음 변조 →", [p[:110] for p in probs][:2])
    assert any("triage_recheck" in p or "dup" in p for p in probs), probs


def test_t33_dolly_context_documents_are_raw_dialect_too():
    c = V.fresh_dir("t33_do") / "corpus"
    rows = [
        {
            "instruction": "q1",
            "context": "# 지문 제목 A\n본문이 같은 지문입니다. 조금 더 긴 문장.",
            "response": "a1",
            "category": "x",
        },
        {
            "instruction": "q2",
            "context": "# 지문 제목 B\n본문이 같은 지문입니다. 조금 더 긴 문장.",
            "response": "a2",
            "category": "x",
        },
    ]
    MK.write_jsonl(c / "instruct/dolly/databricks-dolly-15k.jsonl", rows)
    r = V.ok(V.run(DO, corp=c, tag="t33_do"))
    assert [d["metadata"]["triage"]["dup_group"] for d in V.docs(r)] == [None, None]


# ═══════════════════ T34 — 깨진 행 = parse error 하나 ═══════════════════
def _jsonl_with_bad(
    path: Path, rows: list[dict], bad_at: int, bad: str = "{이건 JSON 이 아님"
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, ensure_ascii=False) for r in rows]
    lines.insert(bad_at, bad)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _kinds(r):
    """레코드를 풀어 읽는 단계(text·qa). raw 는 파일 행을 만들고 레코드를 다음 단계로 넘길 뿐이라 깨진 줄도 「넘긴 것」으로 셈한다(parse error 는 풀어 읽는 단계에서)."""
    return [k for k in ("text", "qa") if k in r.arts]


def _check_one_parse_error(r, ctrl, kinds=None):
    for k in kinds or _kinds(r):
        m, m0 = V.measures(r, k), V.measures(ctrl, k)
        led, led0 = m["ingest.ledger"], m0["ingest.ledger"]
        assert m["ingest.records_parse_error"] == 1, (k, m["ingest.records_parse_error"])
        assert m0["ingest.records_parse_error"] == 0, (k, "짝 대조: 깨진 줄이 없는데 parse error")
        assert led["records_excluded"]["parse_error"] == 1, (k, led)
        assert led["records_without_output"] == led0["records_without_output"], (
            k,
            "깨진 행이 빈 본문으로도 셈",
            led,
            led0,
        )
        assert led["records_read"] == led0["records_read"] + 1, (k, led, led0)


REPLAY_VALID = [_fw_row(f"v{i}", f"정상 문서 본문 {i}번입니다.") for i in range(1, 5)]


def test_t34_replay_broken_line_is_one_parse_error_not_also_empty_body():
    c = V.fresh_dir("t34_fw") / "corpus"
    _jsonl_with_bad(c / "replay/fw2/data/train-00000.jsonl", REPLAY_VALID, 2)
    c0 = V.fresh_dir("t34_fw0") / "corpus"
    _jsonl_with_bad(
        c0 / "replay/fw2/data/train-00000.jsonl", REPLAY_VALID, 99
    )  # 줄이 끝에 안 붙게 — 아래에서 따로 정상본을 씀
    (c0 / "replay/fw2/data/train-00000.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in REPLAY_VALID) + "\n", encoding="utf-8"
    )
    over = {"inputs": ["replay/fw2/data/*.jsonl"]}
    r = V.ok(V.run(FW, corp=c, over=over, tag="t34_fw"))
    ctrl = V.ok(V.run(FW, corp=c0, over=over, tag="t34_fw0"))
    _check_one_parse_error(r, ctrl)
    assert not V.oracle_problems(r)


def test_t34_pairs_broken_line_is_one_parse_error_in_every_artifact():
    rows = [
        {"instruction": f"질문 {i}", "context": "", "response": f"답 {i}", "category": "x"}
        for i in range(1, 5)
    ]
    c = V.fresh_dir("t34_do") / "corpus"
    _jsonl_with_bad(c / "instruct/dolly/databricks-dolly-15k.jsonl", rows, 1)
    c0 = V.fresh_dir("t34_do0") / "corpus"
    MK.write_jsonl(c0 / "instruct/dolly/databricks-dolly-15k.jsonl", rows)
    r = V.ok(V.run(DO, corp=c, tag="t34_do"))
    ctrl = V.ok(V.run(DO, corp=c0, tag="t34_do0"))
    _check_one_parse_error(r, ctrl)
    assert not V.oracle_problems(r)


def test_t34_non_object_line_counts_the_same_way():
    rows = [
        {"instruction": f"질문 {i}", "context": "", "response": f"답 {i}", "category": "x"}
        for i in range(1, 4)
    ]
    c = V.fresh_dir("t34_arr") / "corpus"
    _jsonl_with_bad(c / "instruct/dolly/databricks-dolly-15k.jsonl", rows, 2, bad="[1, 2, 3]")
    c0 = V.fresh_dir("t34_arr0") / "corpus"
    MK.write_jsonl(c0 / "instruct/dolly/databricks-dolly-15k.jsonl", rows)
    _check_one_parse_error(
        V.ok(V.run(DO, corp=c, tag="t34_arr")), V.ok(V.run(DO, corp=c0, tag="t34_arr0"))
    )


def test_t34_oasst2_broken_line_is_one_parse_error_not_silently_dropped():
    def pair(tag):
        return [
            MK._oa(f"R{tag}", None, "prompter", f"질문 {tag}", "ko", f"T{tag}"),
            MK._oa(f"A{tag}", f"R{tag}", "assistant", f"답 {tag}", "ko", f"T{tag}", rank=0),
        ]

    def write(c, with_bad):
        d = c / "instruct/oa/data"
        d.mkdir(parents=True)
        lines = [json.dumps(x, ensure_ascii=False) for x in pair("1") + pair("2")]
        if with_bad:
            lines.insert(2, "{이건 JSON 이 아님")
        (d / "train-00000-of-00001-aaaa.jsonl").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
        # 파일이 하나뿐이면 어떤 표본도 실질 전체 표본이라 승인용 표본을 못 만든다(판 12 ⑥) → 둘째 파일
        (d / "train-00001-of-00001-bbbb.jsonl").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in pair("3")) + "\n", encoding="utf-8"
        )

    c = V.fresh_dir("t34_oa") / "corpus"
    write(c, True)
    c0 = V.fresh_dir("t34_oa0") / "corpus"
    write(c0, False)
    over = {"inputs": ["instruct/oa/data/*.jsonl"]}
    r = V.ok(V.run(OA, corp=c, over=over, tag="t34_oa"))
    ctrl = V.ok(V.run(OA, corp=c0, over=over, tag="t34_oa0"))
    assert V.measures(r, "qa")["ingest.records_parse_error"] == 1
    assert V.measures(ctrl, "qa")["ingest.records_parse_error"] == 0
    # 나머지 세 대화는 그대로 (깨진 줄 하나 때문에 다른 레코드가 사라지지 않음)
    assert len(V.recs(r)) == len(V.recs(ctrl)) == 3


# ═══════════════════ T35 — id 모호함 ═══════════════════
def _status_error(out: Path, key: str) -> str | None:
    st = X.latest_status(out, key) or {}
    return st.get("error_type")


def _run_raw(key, corp, out, over=None, sample=None):
    return X.go(key, corp, out, X.mkparams(key, sample=sample, **(over or {})))


def test_t35_two_column_id_with_colon_in_the_first_column_is_ambiguous():
    c, files = V.corpus(FM)
    c2 = V.fresh_dir("t35_fm") / "corpus"
    rows = [dict(r) for r in MK.FM_ROWS]
    rows[-1]["warc_filename"] = (
        "crawl:f1.warc.gz"  # 앞 칸에 `:` (마지막 행 — 첫 행만 읽는 승인용 표본은 통과해야 함)
    )
    MK.write_parquet(c2 / "replay/fm/fm/train-00000.parquet", rows, row_group_size=2)
    out = X.fresh("t35_fm")
    # 전체 실행(부분 표본 승인은 run_qa 가 마련) — 첫 행만 읽는 표본에는 둘째 행부터의 충돌이 안 보인다
    r = X.full(FM, c2, out)
    print("앞 칸에 : →", r.returncode, _status_error(out, FM))
    assert r.returncode == 1 and _status_error(out, FM) == "record_id_ambiguous", (
        r.stdout + r.stderr
    )[-800:]
    # 짝 대조: 콜론 없는 원래 입력은 통과
    out0 = X.fresh("t35_fm0")
    assert X.full(FM, c, out0).returncode == 0


def test_t35_two_column_id_with_colon_in_the_last_column_is_fine():
    c2 = V.fresh_dir("t35_fm_last") / "corpus"
    rows = [dict(r) for r in MK.FM_ROWS]
    rows[-1]["warc_record_offset"] = (
        "off:set"  # 마지막 칸은 `:` 가 있어도 앞에서부터 자르면 하나로 정해짐
    )
    import pyarrow as pa

    tbl = {k: [r[k] for r in rows] for k in rows[0]}
    tbl["warc_record_offset"] = [str(r["warc_record_offset"]) for r in rows]
    import pyarrow.parquet as pq

    p = c2 / "replay/fm/fm/train-00000.parquet"
    p.parent.mkdir(parents=True)
    pq.write_table(pa.table(tbl), p, row_group_size=2)
    out = X.fresh("t35_fm_last")
    r = X.full(FM, c2, out)
    assert r.returncode == 0, (r.stdout + r.stderr)[-800:]


@pytest.mark.parametrize(
    "ids", [["A", "A", "A:2"], ["A", "A:2", "A"]], ids=["natural_after", "natural_between"]
)
def test_t35_suffix_colliding_with_a_natural_id_is_ambiguous_in_documents(ids):
    c2 = V.fresh_dir("t35_sfx") / "corpus"
    MK.write_parquet(
        c2 / "replay/fw2/data/train-00000.parquet",
        [_fw_row("x", f"본문 {i}번") | {"id": v} for i, v in enumerate(ids)],
        row_group_size=2,
    )
    out = X.fresh("t35_sfx")
    r = X.full(FW, c2, out)
    print("접미사 충돌 →", r.returncode, _status_error(out, FW))
    assert r.returncode == 1 and _status_error(out, FW) == "record_id_ambiguous", (
        r.stdout + r.stderr
    )[-800:]


def test_t35_plain_duplicates_keep_the_v11_id_form():
    c2 = V.fresh_dir("t35_ok") / "corpus"
    ids = ["A", "A", "B", "A"]
    MK.write_parquet(
        c2 / "replay/fw2/data/train-00000.parquet",
        [_fw_row("x", f"본문 {i}번") | {"id": v} for i, v in enumerate(ids)],
        row_group_size=2,
    )
    r = V.ok(V.run(FW, corp=c2, tag="t35_ok"))
    got = [d["id"] for d in V.docs(r)]
    assert sorted(got) == sorted(f"{FW}:{x}" for x in ("A", "A:2", "B", "A:3")), got


def test_t35_suffix_collision_in_qa_ids():
    c2 = V.fresh_dir("t35_nm") / "corpus"
    rows = [
        MK._nm(i, f"프롬프트 {k}", "응답", "safe", "safe", "", "human", "human")
        for k, i in enumerate(["N1", "N1", "N1:2"])
    ]
    MK.write_jsonl(c2 / "safety/nm/ko/train.jsonl", rows)
    out = X.fresh("t35_nm")
    r = X.full(NMK, c2, out)
    assert r.returncode == 1 and _status_error(out, NMK) == "record_id_ambiguous", (
        r.stdout + r.stderr
    )[-800:]
    ok_rows = [
        MK._nm(i, f"프롬프트 {k}", "응답", "safe", "safe", "", "human", "human")
        for k, i in enumerate(["N1", "N1"])
    ]
    c3 = V.fresh_dir("t35_nm_ok") / "corpus"
    MK.write_jsonl(c3 / "safety/nm/ko/train.jsonl", ok_rows)
    r3 = V.ok(V.run(NMK, corp=c3, tag="t35_nm_ok"))
    assert sorted(x["id"] for x in V.recs(r3)) == [f"qa:{NMK}:N1", f"qa:{NMK}:N1:2"]


# ═══════════════════ T37 — 비문자열 본문·SQuARe NaN ═══════════════════
def test_t37_non_string_body_cells_are_parse_errors_and_never_str_converted():
    rows = [
        {"instruction": "정상 질문", "context": "", "response": "정상 답", "category": "x"},
        {"instruction": 42, "context": "", "response": "답", "category": "x"},  # 수
        {
            "instruction": "질문",
            "context": ["목록", "본문"],
            "response": "답",
            "category": "x",
        },  # 목록
        {"instruction": "질문", "context": "", "response": True, "category": "x"},  # 불리언
        {"instruction": "질문", "context": "", "response": {"a": 1}, "category": "x"},  # 객체
        {
            "instruction": "널 응답",
            "context": None,
            "response": None,
            "category": "x",
        },  # null 은 허용
    ]
    c = V.fresh_dir("t37") / "corpus"
    MK.write_jsonl(c / "instruct/dolly/databricks-dolly-15k.jsonl", rows)
    r = V.ok(V.run(DO, corp=c, tag="t37"))
    # qa 는 질문·답·지문 본문 칸을 모두 읽어 네 행이 형식 오류. text 는 지문(context)만 읽으므로 지문이 비문자열인 한 행(목록)만 형식 오류.
    assert V.measures(r, "qa")["ingest.records_parse_error"] == 4, V.measures(r, "qa")[
        "ingest.records_parse_error"
    ]
    assert V.measures(r, "text")["ingest.records_parse_error"] == 1, V.measures(r, "text")[
        "ingest.records_parse_error"
    ]
    blob = json.dumps(V.recs(r) + V.docs(r), ensure_ascii=False)
    for bad in ('"42"', '"True"', "'a'", "목록, 본문", '"[\\"목록'):
        assert bad not in blob, f"str() 로 바뀐 본문이 산출물에 있음: {bad}"
    assert not any(x["prompt"]["instruction"] == "42" for x in V.recs(r))
    texts = {x["prompt"]["instruction"] for x in V.recs(r)}
    assert "정상 질문" in texts and "널 응답" in texts, texts
    assert not V.oracle_problems(r)


def test_t37_nemotron_non_string_prompt_is_a_parse_error():
    rows = [
        MK._nm("Z1", "정상 프롬프트", "응답", "safe", "safe", "", "human", "human"),
        MK._nm("Z2", 7, "응답", "safe", "safe", "", "human", "human"),
    ]
    c = V.fresh_dir("t37_nm") / "corpus"
    MK.write_jsonl(c / "safety/nm/ko/train.jsonl", rows)
    r = V.ok(V.run(NMK, corp=c, tag="t37_nm"))
    assert V.measures(r, "qa")["ingest.records_parse_error"] == 1
    assert [x["id"] for x in V.recs(r)] == [f"qa:{NMK}:Z1"]


def test_t37_square_nan_score_becomes_null_and_output_is_strict_json():
    c = V.fresh_dir("t37_sq") / "corpus"
    MK.build(c, SQ)
    f = c / "safety/sq/with_raw_annotations/response_train_annotations.json"
    rows = json.loads(f.read_text(encoding="utf-8"))
    rows.append(MK._sq_r("NaN 질문", "NaN 응답", float("nan"), [], "none"))
    f.write_text(
        json.dumps(rows, ensure_ascii=False), encoding="utf-8"
    )  # allow_nan 기본 → `NaN` 리터럴
    assert "NaN" in f.read_text(encoding="utf-8")
    r = V.ok(V.run(SQ, corp=c, tag="t37_sq"))
    recs = V.strict_records(r.arts["qa"], "records")  # NaN·Infinity 가 남아 있으면 ValueError
    hit = [
        x
        for x in recs
        if x["prompt"]["question"] == "NaN 질문" or x["prompt"]["instruction"] == "NaN 질문"
    ]
    assert hit, "NaN 응답 행의 기록이 없음"
    assert all(g["score"] is None for x in hit for g in x["answer"]["grades"]), [
        x["answer"]["grades"] for x in hit
    ]
    assert V.measures(r, "qa")["ingest.records_parse_error"] == 0


def test_t37_format_check_comes_before_the_language_judgement():
    """§17.5·구현 메모 §17.13-4: 본문 칸이 비문자열이고 언어도 목록 밖인 행은 형식 오류(parse error) 하나 — 언어 거름(등록만)으로 세지 않는다."""

    def row(q, a, code):
        return {
            "inputs": q,
            "targets": a,
            "language": "x",
            "language_code": code,
            "annotation_type": "x",
            "user_id": "u",
        }

    c = V.fresh_dir("t37_order") / "corpus"
    d = c / "instruct/aya/data"
    d.mkdir(parents=True)
    f1 = [
        row("한국어 질문", "답", "kor"),
        row(42, "답", "deu"),
        row("Deutsche Frage", "Antwort", "deu"),
        row("English", "ans", "eng"),
    ]
    f2 = [row("둘째 파일 질문", "답", "kor"), row("둘째 파일 영어", "ans", "eng")]
    for name, rows in (("train-00000-of-00002.jsonl", f1), ("train-00001-of-00002.jsonl", f2)):
        (d / name).write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8"
        )
    r = V.ok(
        V.run(
            "hf_aya",
            corp=c,
            over={"inputs": ["instruct/aya/data/*.jsonl"], "languages_allowed": ["kor", "eng"]},
            tag="t37_order",
        )
    )
    m = V.measures(r, "qa")
    assert m["ingest.records_parse_error"] == 1, "비문자열 본문 행은 parse error 하나"
    assert m["ingest.records_language_register_only"] == 1, (
        "언어 밖은 deu 정상 행 하나뿐(비문자열 행을 언어 거름으로 또 세면 2)"
    )
    led = m["ingest.ledger"]["records_excluded"]
    assert (led["parse_error"], led["register_only_language"]) == (1, 1), led
