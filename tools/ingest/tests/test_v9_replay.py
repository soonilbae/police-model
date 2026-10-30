# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001 — 한글 문장
"""ingest 계약 판 9 시험 ① — replay 어댑터(ingest.md §14.2·§14.3 ①): FineWeb-2 꼴·FineMath 꼴·Stack-Edu 꼴(등록만) (test-engineer).

기대값은 fixtures/v9_te/make_v9.py 의 입력 행에서 v9_lib 의 독립 오라클이 계약 문안대로 계산한다(제품 코드 미사용).
"""

from __future__ import annotations

import pytest
import v9_lib as V

FW2 = "hf_fineweb2_kor"
FM = "hf_finemath_4plus"
SE = "hf_stack_edu"
FW2_PREFIX = "replay/fw2/data"


@pytest.fixture(scope="module")
def fw2():
    return V.ok(V.run(FW2), "FineWeb-2 꼴")


def _fw2_expected():
    rows = V.ordered_rows(V.MK.FW2_FILES, FW2_PREFIX)
    ids = V.with_suffixes([f"{FW2}:{r['id']}" for _p, _i, r in rows])
    return [(p, i, r, did) for (p, i, r), did in zip(rows, ids, strict=True)]


def test_fw2_artifacts_shape(fw2):
    assert set(fw2.arts) == {"raw", "text"}, (
        f"replay 는 raw+text 만 낸다(qa 없음): {sorted(fw2.arts)}"
    )


def test_fw2_documents_ids_text_and_whitespace_only_row(fw2):
    """§14.2 ② 문서 id = <source>:<id>(겹침은 원천 순서로 :2 :3), ⑤ text = NFC 원문 그대로(앞뒤 공백 포함), 공백뿐인 본문은 문서 없음."""
    got = V.by_id(V.docs(fw2))
    exp = {did: r for _p, _i, r, did in _fw2_expected() if r["text"].strip()}
    assert set(got) == set(exp), (
        f"문서 id 집합 차이: 더 {sorted(set(got) - set(exp))} 덜 {sorted(set(exp) - set(got))}"
    )
    assert any(i.endswith(":2") for i in got) and any(i.endswith(":3") for i in got), (
        "겹침 접미사 :2·:3 이 없음"
    )
    for did, r in exp.items():
        assert got[did]["text"] == V.nfc(r["text"]), (
            f"{did} 본문이 NFC 원문과 다름: {got[did]['text']!r}"
        )
    ws = [r for _p, _i, r, _d in _fw2_expected() if not r["text"].strip()]
    assert len(ws) == 1 and not any(ws[0]["id"] in i for i in got), "공백뿐인 본문이 문서가 됨"


def test_fw2_leading_trailing_whitespace_kept(fw2):
    """⑤: raw 방언은 strip 하지 않는다(md-v1 의 text == text.strip() 규칙을 적용하지 않음)."""
    d = V.by_id(V.docs(fw2))[f"{FW2}:{V.MK.UUID('a2')}"]
    assert d["text"] == "  앞뒤 공백이 있는 본문  \n", repr(d["text"])


def test_fw2_nfd_text_becomes_nfc(fw2):
    d = V.by_id(V.docs(fw2))[f"{FW2}:{V.MK.UUID('a4')}"]
    assert d["text"] == "분해된 한글 문서" and d["text"] != V.MK.nfd("분해된 한글 문서")


def test_fw2_metadata(fw2):
    docs = V.docs(fw2)
    bad = []
    for d in docs:
        m = d["metadata"]
        if m["doc_kind"] != "fineweb2_doc":
            bad.append((d["id"], "doc_kind", m["doc_kind"]))
        if m["doc_role"] != "corpus":
            bad.append((d["id"], "doc_role", m["doc_role"]))
        if m["render"] != {"dialect": "raw", "renderer": "ingest.replay", "version": "1"}:
            bad.append((d["id"], "render", m["render"]))
        if "origin_method" in m or "origin_model" in m:
            bad.append(
                (
                    d["id"],
                    "되새김 문서에 origin_method/origin_model 이 있음(D2-0079 ③)",
                    m.get("origin_method"),
                )
            )
    assert not bad, bad[:5]


def test_fw2_src_has_all_columns_but_text_and_nan_is_null(fw2):
    """§14.2 ④: metadata.src = text 를 뺀 모든 열, NaN → null."""
    got = V.by_id(V.docs(fw2))
    for _p, _i, r, did in _fw2_expected():
        if did not in got:
            continue
        want = V.MK.nan_to_none({k: v for k, v in r.items() if k != "text"})
        assert got[did]["metadata"]["src"] == want, f"{did}: {got[did]['metadata']['src']} ≠ {want}"
    assert got[f"{FW2}:{V.MK.UUID('a4')}"]["metadata"]["src"]["language_score"] is None


def test_fw2_output_is_strict_json_nan_free(fw2):
    """T3: NaN 이 든 입력(language_score)에서도 산출 jsonl 이 표준 JSON 으로 읽힌다."""
    assert V.strict_records(fw2.arts["text"], "documents"), "읽은 문서가 없음"


def test_fw2_ledger_and_measures(fw2):
    mt = V.measures(fw2, "text")
    n_rows = sum(len(v) for v in V.MK.FW2_FILES.values())
    docs = [x for x in _fw2_expected() if x[2]["text"].strip()]
    led = mt["ingest.ledger"]
    assert led["records_read"] == n_rows
    assert led["records_emitted"] == len(docs) and led["records_without_output"] == n_rows - len(
        docs
    )
    assert led["units_emitted"] == {"documents": len(docs)}
    assert mt["ingest.doc_id_collisions_resolved"] == 2
    assert mt["ingest.documents"] == len(docs)
    assert (
        mt["ingest.sample"] is None and mt["ingest.extrapolated_full"] is None
    )  # 전체 실행 — 「없음」(0 이 아님)


def test_fw2_raw_rows_hash_whole_file(fw2):
    rows = V.raw_rows(fw2)
    assert sorted(r["path"] for r in rows) == sorted(f"{FW2_PREFIX}/{n}" for n in V.MK.FW2_FILES)
    for r in rows:
        sha, size = V.file_sha(fw2.corpus, r["path"])
        assert (r["sha256"], r["size"]) == (sha, size)
        assert r["origin"]["subtype"] == "record" and r["triage"]["exclude_reason"] is None


def test_fw2_independent_oracles_and_product_postcheck_clean(fw2, tmp_path):
    assert not V.oracle_problems(fw2), V.oracle_problems(fw2)
    probs = {k: V.postcheck(k, a, fw2) for k, a in fw2.arts.items()}
    assert not any(probs.values()), {k: v[:3] for k, v in probs.items() if v}


# ═══════════════════ FineMath 꼴 — id 열 없음, (warc_filename, warc_record_offset) ═══════════════════
@pytest.fixture(scope="module")
def fm():
    return V.ok(V.run(FM), "FineMath 꼴")


def test_fm_doc_ids_join_id_fields_in_order_and_suffix(fm):
    """§14.3 ①: 문서 id = <source>:<id_fields 의 field 값을 원천 순서대로 ':' 로 이음>. url 은 유일하지 않아도 충돌이 아니다."""
    rows = V.MK.FM_ROWS
    want = V.with_suffixes([f"{FM}:{r['warc_filename']}:{r['warc_record_offset']}" for r in rows])
    got = V.by_id(V.docs(fm))
    assert set(got) == set(want), sorted(got)
    assert f"{FM}:crawl/f1.warc.gz:100:2" in got
    # 같은 url 의 두 행은 둘 다 살아 있다(url 로 합치지 않음)
    assert sum(1 for d in got.values() if d["metadata"]["src"]["url"] == "http://m.example/p") == 2
    assert {d["metadata"]["doc_kind"] for d in got.values()} == {"finemath_doc"}


def test_fm_metadata_string_column_kept_as_string(fm):
    """§14.3 ①: FineMath 의 metadata 문자열 열은 문자열 그대로(펴지 않음)."""
    d = V.by_id(V.docs(fm))[f"{FM}:crawl/f2.warc.gz:100"]
    assert d["metadata"]["src"]["metadata"] == '{"a": 3}'
    assert d["metadata"]["src"]["warc_record_offset"] == 100


def test_fm_clean(fm):
    assert not V.oracle_problems(fm), V.oracle_problems(fm)
    assert V.measures(fm, "text")["ingest.doc_id_collisions_resolved"] == 1


# ═══════════════════ Stack-Edu 꼴 — 본문 열 없음, 등록만(T6) ═══════════════════
@pytest.fixture(scope="module")
def se():
    return V.ok(V.run(SE), "Stack-Edu 꼴 등록만")


def test_se_register_only_raw_only_text_empty(se):
    """§14.2 ⑧·T6: raw 에 모든 파일, text 는 빈 산출물, qa 없음, 레코드 수 = 파일 꼬리의 행 수."""
    n = sum(len(v) for v in V.MK.SE_FILES.values())
    assert set(se.arts) == {"raw", "text"}
    assert V.docs(se) == [], "등록만인데 문서가 나옴"
    rows = V.raw_rows(se)
    assert len(rows) == len(V.MK.SE_FILES)
    assert {r["triage"]["exclude_reason"] for r in rows} == {"register_only"}
    led = V.measures(se, "text")["ingest.ledger"]
    assert led["records_read"] == n and led["records_excluded"]["register_only"] == n, led
    assert led["records_emitted"] == 0 and led["records_without_output"] == 0
    assert led["units_emitted"] == {"documents": 0}, (
        "쓴 단위는 0 으로 적는다 — 키 없음(null)과 구분"
    )


def test_se_stack_edu_common_prefix_rel(se):
    """§14.2 ②: <rel> 은 glob 첫 와일드카드 앞 디렉터리에서 뗀 나머지 — 예 replay/se/Cpp/x.parquet → Cpp/x.parquet."""
    rows = V.raw_rows(se)
    globs = V.MK.SOURCES[SE]["location"]
    assert sorted(V.rel_of(r["path"], globs) for r in rows) == sorted(V.MK.SE_FILES)


def test_se_clean(se):
    assert not V.oracle_problems(se), V.oracle_problems(se)
    probs = {k: V.postcheck(k, a, se) for k, a in se.arts.items()}
    assert not any(probs.values()), probs


# ═══════════════════ 행 단위 표본(§14.4) — replay ═══════════════════
def _sample_checks(r, sample):
    read, total, chosen = V.sample_rows(V.MK.FW2_FILES, FW2_PREFIX, sample)
    mt = V.measures(r, "text")
    mr = V.measures(r, "raw")
    smp = mt["ingest.sample"]
    assert smp is not None
    m = sample.get("rows_per_file")
    assert smp["rows_per_file"] == m
    assert smp["records_in_sampled_files"] == total
    led = mt["ingest.ledger"]
    assert led["records_read"] == len(read), led
    assert smp["records_unread"] == total - len(read)
    assert led["records_read"] + smp["records_unread"] == smp["records_in_sampled_files"], (
        "§14.4 보존식"
    )
    # 표본이어도 raw 행은 고른 파일 전체의 바이트에서(sha256·size)
    raw = V.raw_rows(r)
    assert sorted(x["path"] for x in raw) == chosen
    for x in raw:
        sha, size = V.file_sha(r.corpus, x["path"])
        assert (x["sha256"], x["size"]) == (sha, size), "raw 의 sha256 이 파일 전체가 아님"
    # 문서 = 읽은 행에서 공백뿐이 아닌 것
    nonblank = [(p, i, row) for p, i, row in read if row["text"].strip()]
    docs = V.docs(r)
    assert len(docs) == len(nonblank) == mt["ingest.documents"]
    assert led["records_without_output"] == len(read) - len(nonblank)
    assert mr["ingest.sample"]["records_unread"] == smp["records_unread"], (
        "raw 쪽 ingest.sample 이 다름"
    )
    return read, docs, smp


def test_fw2_rows_per_file_2_reads_first_two_rows_of_every_file():
    r = V.ok(V.run(FW2, sample={"rows_per_file": 2}), "rows:2")
    read, docs, smp = _sample_checks(r, {"rows_per_file": 2})
    want = {f"{FW2}:{row['id']}" for _p, _i, row in read}
    assert {d["id"] for d in docs} == want and len(read) == 4
    # 판 11(§12.4): parquet 행 단위 표본은 행 길이 보정(행 바이트 비) — 레코드 비가 아니다
    assert V.measures(r, "text")["ingest.extrapolated_full"]["basis"].split("+")[0] == "bytes_rowbytes_linear"
    assert not V.oracle_problems(r), V.oracle_problems(r)


def test_fw2_rows_per_file_3_includes_blank_row_and_counts_it_read():
    r = V.ok(V.run(FW2, sample={"rows_per_file": 3}), "rows:3")
    read, docs, _smp = _sample_checks(r, {"rows_per_file": 3})
    assert len(read) == 6 and len({d["id"] for d in docs}) == len(docs) == 5
    assert not V.oracle_problems(r), V.oracle_problems(r)


def test_fw2_files_1_rows_2_picks_file_by_hash_then_first_rows():
    s = {"files": 1, "rows_per_file": 2}
    r = V.ok(V.run(FW2, sample=s), "files:1,rows:2")
    read, docs, smp = _sample_checks(r, s)
    assert len({p for p, _i, _r in read}) == 1
    assert V.measures(r, "text")["ingest.ledger"]["files_sampled_out"] == 1
    assert (
        smp["records_in_sampled_files"] != sum(len(v) for v in V.MK.FW2_FILES.values())
        or len(V.MK.FW2_FILES) == 1
    )


def test_fw2_rows_per_file_larger_than_file_reads_everything_and_unread_is_zero():
    """M 이 파일 행 수보다 크면 전부 읽는다 — records_unread 는 0(null 이 아님)."""
    # 판 12 ⑥: 모든 파일 + 행 상한 ≥ 최대 레코드 수 = 실질 전체 표본 → 승인 값이 필요(run_qa 가 부분 표본을 먼저 돌려 마련)
    r = V.ok(V.run(FW2, sample={"rows_per_file": 1000}, force_approve=True), "rows:1000")
    _read, docs, smp = _sample_checks(r, {"rows_per_file": 1000})
    assert smp["records_unread"] == 0


def test_fw2_files_only_sample_leaves_new_sample_keys_null_and_basis_bytes_linear():
    r = V.ok(V.run(FW2, sample={"files": 1}), "files:1")
    smp = V.measures(r, "text")["ingest.sample"]
    assert (
        smp["rows_per_file"] is None
        and smp["records_in_sampled_files"] is None
        and smp["records_unread"] is None
    ), smp
    assert V.measures(r, "text")["ingest.extrapolated_full"]["basis"] == "bytes_linear"


def test_fw2_row_sample_is_deterministic_same_content():
    """T2: 같은 표본을 두 번(새 출력 디렉터리에) → 같은 문서·같은 content_id."""
    s = {"rows_per_file": 2}
    a = V.ok(V.run(FW2, sample=s, tag="a"))
    b = V.ok(V.run(FW2, sample=s, tag="b"))
    assert V.docs(a) == V.docs(b)
    for k in ("raw", "text"):
        ca, cb = (
            V.G.manifest(a.arts[k]).get("content_id"),
            V.G.manifest(b.arts[k]).get("content_id"),
        )
        assert ca and ca == cb, f"{k}: content_id {ca} ≠ {cb}"


def test_fw2_row_sample_equals_prefix_of_full_run(fw2):
    """표본의 문서 = 전체 실행에서 같은 행의 문서(본문·src 동일) — 표본이 다른 것을 내지 않는다."""
    r = V.ok(V.run(FW2, sample={"rows_per_file": 2}))
    full = V.by_id(V.docs(fw2))
    for d in V.docs(r):
        assert (
            d["id"] in full
            and d["text"] == full[d["id"]]["text"]
            and d["metadata"]["src"] == full[d["id"]]["metadata"]["src"]
        )


# ═══════════════════ 명령 줄 `--sample …,rows:<M>`(§14.4) ═══════════════════
@pytest.mark.parametrize(
    ("flag", "sample"),
    [
        ("rows:2", {"rows_per_file": 2}),
        ("files:1,rows:2", {"files": 1, "rows_per_file": 2}),
        ("fraction:0.5,rows:3", {"fraction": 0.5, "rows_per_file": 3}),
    ],
)
def test_cli_sample_flag_with_rows_equals_params_sample(flag, sample):
    """`--sample files:1,rows:2` 는 `sample = {files: 1, rows_per_file: 2}` 와 같은 산출물(같은 content_id)을 낸다."""
    corpus = V.corpus(FW2)[0]
    out = V.fresh_dir("cli_flag") / "out"
    proc = V.L.run_qa(
        FW2, corpus, out, params=V.MK.params(FW2), extra=("--sample", flag), src=V.L.src_base()
    )
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-800:]
    arts = V._arts(out, FW2)
    ref = V.ok(V.run(FW2, sample=sample), "params 로 준 같은 표본")
    for k in ("raw", "text"):
        assert V.G.manifest(arts[k])["content_id"] == V.G.manifest(ref.arts[k])["content_id"], (
            flag,
            k,
        )
