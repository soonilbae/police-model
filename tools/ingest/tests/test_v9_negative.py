# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201 — 한글 문장, 제품 모듈 늦게 import, print 는 음성 대조 출력 증거
"""ingest 계약 판 9 시험 ⑤ — 음성 대조(test-engineer): 일부러 깨뜨린 입력·산출물이 선언된 이름으로 잡히는가.

오류·검사 이름은 tool.toml 에서 grep 한 것만 쓴다(test_v9_declare 가 존재를 대조):
  precheck 항목 params.adapter_applicability·params.sample_shape·params.subsets_known·inputs.schema_probe·params.register_only_by_spine,
  오류 param_not_applicable·param_invalid·input_schema_mismatch, postcheck text.nonempty·record.id_unique·qa_record.id_unique·
  ingest.ledger_closure·ingest.qa_id_rule.
짝 대조(헛통과 막음): 모든 음성은 같은 준비에서 **옳은 입력은 통과**함을 함께 본다.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pyarrow.parquet as pq
import pytest
import v9_lib as V

FW2, FM, SE = "hf_fineweb2_kor", "hf_finemath_4plus", "hf_stack_edu"
OA, DO, AY, ST, SQ, NM, YH = (
    "hf_oasst2",
    "hf_dolly15k",
    "hf_aya",
    "hf_smoltalk2_qwen3",
    "hf_square",
    "hf_nemotron_safety_ko",
    "hf_yisang_hq",
)
ONE = {"subset": "all", "field": "x", "nullable": False}


def clone(key: str, tmp: Path) -> Path:
    dst = tmp / "corpus"
    shutil.copytree(V.corpus(key)[0], dst)
    return dst


def pre(key: str, corpus: Path, tmp: Path, **over):
    return V.precheck(V.MK.params(key, **over)["params"], corpus, tmp / "out")


def brief(fail: list) -> list:
    return [(f.item, f.error, f.message[:100]) for f in fail]


def edit_parquet(path: Path, fn) -> None:
    t = pq.read_table(path)
    pq.write_table(fn(t), path)


# ═══════════════════ 1. 표본 꼴(params.sample_shape → param_invalid) ═══════════════════
BAD_SAMPLES = [
    {"rows_per_file": 0},
    {"rows_per_file": -1},
    {"rows_per_file": 1.5},
    {"rows_per_file": "3"},
    {"rows_per_file": True},
    {"files": 1, "fraction": 0.5, "rows_per_file": 1},
    {"files": 0, "rows_per_file": 1},
    {"fraction": 1.5, "rows_per_file": 1},
    {"rows_per_file": 2, "bogus": 1},
    {"rows": 3},
    {},
]


@pytest.mark.parametrize("value", BAD_SAMPLES, ids=[json.dumps(v) for v in BAD_SAMPLES])
def test_bad_sample_shape_is_param_invalid(tmp_path, value):
    corpus = V.corpus(FW2)[0]
    fail = pre(FW2, corpus, tmp_path, sample=value)
    hit = [f for f in fail if f.error == "param_invalid" and "sample" in f"{f.item} {f.message}"]
    print(f"표본 꼴 음성[{value!r}] →", brief(hit[:1]))
    assert hit, brief(fail)
    assert not pre(FW2, corpus, tmp_path, sample={"rows_per_file": 1}), (
        "옳은 {rows_per_file:1} 도 거부됨 — 키를 모름"
    )


@pytest.mark.parametrize(
    "value",
    [
        {"rows_per_file": 1},
        {"files": 1, "rows_per_file": 2},
        {"fraction": 0.5, "rows_per_file": 3},
        {"files": 2},
    ],
)
def test_good_sample_shapes_pass_precheck(tmp_path, value):
    fail = pre(FW2, V.corpus(FW2)[0], tmp_path, sample=value)
    assert not fail, brief(fail)


def test_bad_sample_shape_end_to_end_exit_2_status_names_and_no_artifact():
    """CLI 끝까지: rows_per_file = 0 → 종료코드 2, status.json 이 precheck·param_invalid 를 적고 산출물 디렉터리(manifest)가 없다."""
    r = V.run(FW2, sample={"rows_per_file": 0})
    assert r.proc.returncode == 2, (r.proc.returncode, r.proc.stderr[-500:])
    st = V.status(r, "status.sample.json") or V.status(r)
    assert st and "param_invalid" in V.error_names(st), st
    assert V.G.find_artifacts(r.out) == {}, "precheck 실패인데 산출물이 생김"


# ═══════════════════ 2. qa_id_fields 규칙(§14.2 ③ → param_not_applicable) ═══════════════════
NO_ID = [DO, AY, ST, SQ]
HAS_ID = [OA, NM]


@pytest.mark.parametrize("key", NO_ID)
def test_qa_id_fields_on_no_source_id_adapter_is_not_applicable(tmp_path, key):
    corpus = V.corpus(key)[0]
    fail = pre(key, corpus, tmp_path, qa_id_fields=[ONE])
    hit = [
        f
        for f in fail
        if f.error == "param_not_applicable" and "qa_id_fields" in f"{f.item} {f.message}"
    ]
    print(f"qa_id_fields 음성[{key}] →", brief(hit[:1]))
    assert hit, brief(fail)
    assert not pre(key, corpus, tmp_path), "짝 대조: qa_id_fields = [] 인 옳은 입력이 거부됨"


@pytest.mark.parametrize("key", HAS_ID)
def test_missing_qa_id_fields_on_id_adapter_is_not_applicable(tmp_path, key):
    """원천 ID 가 있는 어댑터는 qa_id_fields 가 필수(비지 않음) — 빈 목록이면 같은 오류."""
    corpus = V.corpus(key)[0]
    fail = pre(key, corpus, tmp_path, qa_id_fields=[])
    assert [
        f
        for f in fail
        if f.error == "param_not_applicable" and "qa_id_fields" in f"{f.item} {f.message}"
    ], brief(fail)
    assert not pre(key, corpus, tmp_path)


def test_replay_with_two_doc_kinds_is_not_applicable(tmp_path):
    corpus = V.corpus(FW2)[0]
    two = [
        {"doc_kind": "fineweb2_doc", "field": "id", "nullable": False},
        {"doc_kind": "other_doc", "field": "url", "nullable": False},
    ]
    fail = pre(FW2, corpus, tmp_path, id_fields=two)
    assert [
        f
        for f in fail
        if f.error == "param_not_applicable" and "id_fields" in f"{f.item} {f.message}"
    ], brief(fail)
    # 짝 대조: FineMath 처럼 doc_kind 하나에 field 둘은 통과
    assert not pre(FM, V.corpus(FM)[0], tmp_path)


def test_rows_per_file_on_pre_v9_adapter_is_not_applicable(tmp_path):
    """T9: 판 8 까지의 어댑터(mrc016)도 행 단위 표본을 받지 않는다."""
    v7 = V._load("v7lib", V.HERE / "fixtures" / "v7_te" / "v7lib.py")
    corpus = v7.MK.build(tmp_path / "corpus", "main")
    fail = v7.precheck(v7.params(sample={"rows_per_file": 2})["params"], corpus, tmp_path / "out")
    assert [
        f
        for f in fail
        if f.error == "param_not_applicable" and "rows_per_file" in f"{f.item} {f.message}"
    ], brief(fail)
    assert not v7.precheck(v7.params(sample={"files": 1})["params"], corpus, tmp_path / "out")


# ═══════════════════ 3. 하위·등록만 이름(params.subsets_known·params.register_only_by_spine) ═══════════════════
def test_unknown_subset_in_qa_id_fields_is_caught(tmp_path):
    corpus = V.corpus(OA)[0]
    bad = [{"subset": "no_such_subset", "field": "message_id", "nullable": False}]
    fail = pre(OA, corpus, tmp_path, qa_id_fields=bad)
    assert [f for f in fail if f.item == "params.subsets_known"], brief(fail)


def test_register_only_subsets_overlapping_out_of_scope_is_param_invalid(tmp_path):
    corpus = V.corpus(ST)[0]
    name = "smoltalk_systemchats_Qwen3_32B_think"
    fail = pre(ST, corpus, tmp_path, out_of_scope_subsets=[name], out_of_scope_mode="register_only")
    # 겹침의 오류 이름은 선언(tool.toml params.register_only_by_spine 주석)이 정하지 않았다 — 항목·오류 둘 다 모음으로 받고 보고서에 적는다
    hit = [
        f
        for f in fail
        if f.error in ("param_invalid", "param_not_applicable")
        and f.item in ("params.subsets_known", "params.register_only_by_spine")
        and "register_only_subsets" in f.message
    ]
    print("register_only_subsets 겹침 →", brief(hit[:1]))
    assert hit, brief(fail)
    assert not pre(ST, corpus, tmp_path), "짝 대조: 옳은 smoltalk2 꼴이 거부됨"


# ═══════════════════ 4. 열 모양(inputs.schema_probe → input_schema_mismatch) ═══════════════════
def _mismatch(fail) -> list:
    return [f for f in fail if f.error == "input_schema_mismatch"]


def test_replay_file_without_text_column_is_schema_mismatch(tmp_path):
    corpus = clone(FW2, tmp_path)
    f = sorted((corpus / "replay/fw2/data").glob("*.parquet"))[-1]
    edit_parquet(f, lambda t: t.drop(["text"]))
    fail = pre(FW2, corpus, tmp_path)
    print("replay text 열 누락 →", brief(_mismatch(fail)[:1]))
    assert _mismatch(fail) and _mismatch(fail)[0].item == "inputs.schema_probe", brief(fail)
    # 짝 대조: 같은 방식으로 둔 손대지 않은 corpus 는 통과
    assert not pre(FW2, V.corpus(FW2)[0], tmp_path)


def test_replay_file_without_id_field_column_is_schema_mismatch(tmp_path):
    corpus = clone(FW2, tmp_path)
    edit_parquet(
        sorted((corpus / "replay/fw2/data").glob("*.parquet"))[0], lambda t: t.drop(["id"])
    )
    assert _mismatch(pre(FW2, corpus, tmp_path)), "id_fields 의 field 열이 없어도 통과함"


def test_stack_edu_register_only_true_passes_false_is_schema_mismatch(tmp_path):
    """T6: 본문 열이 없는 stack-edu 꼴 — register_only = true 면 열을 보지 않아 통과, false 로 켜면 input_schema_mismatch."""
    corpus = V.corpus(SE)[0]
    assert not pre(SE, corpus, tmp_path), "등록만 true 가 거부됨"
    fail = pre(SE, corpus, tmp_path, register_only=False)
    print("stack-edu 본문 열 없음 + false →", brief(_mismatch(fail)[:1]))
    assert _mismatch(fail), brief(fail)


def test_stack_edu_register_only_false_end_to_end_exit_2_no_artifact():
    r = V.run(SE, over={"register_only": False}, tag="false")
    assert r.proc.returncode == 2, (r.proc.returncode, r.proc.stdout[-400:])
    st = V.status(r)
    assert "input_schema_mismatch" in V.error_names(st), st
    assert V.G.find_artifacts(r.out) == {}


def test_sft_pairs_extra_column_in_one_parquet_is_schema_mismatch(tmp_path):
    """T9: hf_sft_pairs 열 하나 더한 파일 → input_schema_mismatch(열 집합이 정확히 같아야 함)."""
    corpus = clone(AY, tmp_path)
    import pyarrow as pa

    f = sorted((corpus / "instruct/aya/data").glob("*.parquet"))[0]
    edit_parquet(f, lambda t: t.append_column("extra", pa.array([1] * t.num_rows)))
    fail = pre(AY, corpus, tmp_path)
    print("aya 열 하나 더함 →", brief(_mismatch(fail)[:1]))
    assert _mismatch(fail) and _mismatch(fail)[0].item == "inputs.schema_probe", brief(fail)
    assert not pre(AY, V.corpus(AY)[0], tmp_path)


def test_sft_pairs_missing_column_is_schema_mismatch(tmp_path):
    corpus = clone(AY, tmp_path)
    edit_parquet(
        sorted((corpus / "instruct/aya/data").glob("*.parquet"))[0], lambda t: t.drop(["user_id"])
    )
    assert _mismatch(pre(AY, corpus, tmp_path))


def test_sft_pairs_two_shapes_in_one_source_is_schema_mismatch(tmp_path):
    """한 원천의 파일은 모양 하나 — 두 번째 파일을 다른 닫힌 모양(instruction_response)으로 바꾸면 mismatch."""
    corpus = clone(AY, tmp_path)
    f = sorted((corpus / "instruct/aya/data").glob("*.parquet"))[1]
    V.MK.write_parquet(f, [{"instruction": "i", "response": "r"}])
    fail = pre(AY, corpus, tmp_path)
    assert _mismatch(fail), brief(fail)


def test_sft_pairs_unknown_shape_is_schema_mismatch(tmp_path):
    corpus = clone(AY, tmp_path)
    for f in (corpus / "instruct/aya/data").glob("*.parquet"):
        V.MK.write_parquet(f, [{"foo": "i", "bar": "r"}])
    assert _mismatch(pre(AY, corpus, tmp_path))


@pytest.mark.parametrize("mut", ["extra", "missing"])
def test_dolly_jsonl_first_line_keys_must_match_shape(tmp_path, mut):
    corpus = clone(DO, tmp_path)
    p = corpus / "instruct/dolly/databricks-dolly-15k.jsonl"
    lines = p.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[0])
    if mut == "extra":
        row["extra"] = 1
    else:
        row.pop("context")
    lines[0] = json.dumps(row, ensure_ascii=False)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert _mismatch(pre(DO, corpus, tmp_path)), mut


def test_chat_file_with_neither_chat_nor_preference_columns_is_schema_mismatch(tmp_path):
    corpus = clone(ST, tmp_path)
    f = corpus / "instruct/smol" / V.MK.SMOL_AYA
    edit_parquet(f, lambda t: t.drop(["source"]))
    fail = pre(ST, corpus, tmp_path)
    assert _mismatch(fail), brief(fail)
    assert not pre(ST, V.corpus(ST)[0], tmp_path)


def test_oasst2_missing_required_column_is_schema_mismatch(tmp_path):
    corpus = clone(OA, tmp_path)
    edit_parquet(
        sorted((corpus / "instruct/oa/data").glob("*.parquet"))[0], lambda t: t.drop(["parent_id"])
    )
    assert _mismatch(pre(OA, corpus, tmp_path))
    assert not pre(OA, V.corpus(OA)[0], tmp_path)


@pytest.mark.parametrize(
    ("key", "rel", "drop"),
    [
        (
            NM,
            "safety/nm/ko/test.jsonl",
            "prompt",
        ),  # 정렬 첫 파일 — 선언: 「첫·끝 파일 첫 줄 키」(가운데 파일은 보지 않음)
        (SQ, "safety/sq/with_raw_annotations/question_train_annotations.json", "question"),
    ],
)
def test_first_row_keys_missing_is_schema_mismatch(tmp_path, key, rel, drop):
    corpus = clone(key, tmp_path)
    p = corpus / rel
    if p.suffix == ".jsonl":
        lines = p.read_text(encoding="utf-8").splitlines()
        row = json.loads(lines[0])
        row.pop(drop)
        lines[0] = json.dumps(row, ensure_ascii=False)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        arr = json.loads(p.read_text(encoding="utf-8"))
        arr[0].pop(drop)
        p.write_text(json.dumps(arr, ensure_ascii=False), encoding="utf-8")
    assert _mismatch(pre(key, corpus, tmp_path)), key
    assert not pre(key, V.corpus(key)[0], tmp_path)


def test_mixed_shapes_end_to_end_exit_2_status_and_no_artifact(tmp_path):
    corpus = clone(AY, tmp_path)
    V.MK.write_parquet(
        sorted((corpus / "instruct/aya/data").glob("*.parquet"))[1],
        [{"instruction": "i", "response": "r"}],
    )
    r = V.run(AY, corp=corpus, tag="mixed")
    assert r.proc.returncode == 2
    assert "input_schema_mismatch" in V.error_names(V.status(r)), V.status(r)
    assert V.G.find_artifacts(r.out) == {}


# ═══════════════════ 5. 산출물 변조 → postcheck 가 선언된 이름으로 잡는다 ═══════════════════
@pytest.fixture(scope="module")
def base_fw2():
    return V.ok(V.run(FW2))


@pytest.fixture(scope="module")
def base_do():
    return V.ok(V.run(DO))


@pytest.fixture(scope="module")
def base_oa():
    return V.ok(V.run(OA))


def _hits(probs: list[str], name: str) -> list[str]:
    return [p for p in probs if p.startswith(name)]


def test_postcheck_clean_baselines_for_tamper_tests(base_fw2, base_do, base_oa):
    for r in (base_fw2, base_do, base_oa):
        probs = {k: V.postcheck(k, a, r) for k, a in r.arts.items()}
        assert not any(probs.values()), (r.key, {k: v[:2] for k, v in probs.items() if v})


@pytest.mark.parametrize("empty", ["", "   ", " \n\t "], ids=["빈 문자열", "공백뿐", "공백·개행"])
def test_empty_or_blank_document_body_caught_by_text_nonempty(base_fw2, tmp_path, empty):
    """⑤: 빈·공백뿐인 본문은 문서가 될 수 없다(text.nonempty — 제목이 없는 방언이라 헤딩으로 때울 수 없음)."""
    s = V.scratch(base_fw2, tmp_path)

    def fn(rows):
        rows[0]["text"] = empty

    V.rewrite_shards(s["text"], "documents", fn)
    probs = V.postcheck("text", s["text"], base_fw2, s)
    hit = _hits(probs, "text.nonempty")
    print(f"빈 본문 음성[{empty!r}] →", hit[:1] or probs[:2])
    assert hit, f"text.nonempty 가 잡지 못함 — {probs[:4]}"


def test_duplicate_document_id_caught(base_fw2, tmp_path):
    s = V.scratch(base_fw2, tmp_path)
    V.rewrite_shards(s["text"], "documents", lambda rows: rows.insert(1, dict(rows[0])))
    probs = V.postcheck("text", s["text"], base_fw2, s)
    hit = _hits(probs, "record.id_unique")
    print("문서 id 중복 →", hit[:1] or probs[:2])
    assert hit, probs[:4]
    # 독립 오라클도 같은 결함을 본다
    rep = V.A.check_text_jsonl(s["text"], V.TYPES)
    assert rep["record.id_unique"], "오라클이 중복을 못 봄"


def test_duplicate_qa_id_caught(base_do, tmp_path):
    s = V.scratch(base_do, tmp_path)
    V.rewrite_shards(s["qa"], "records", lambda rows: rows.insert(1, dict(rows[0])))
    probs = V.postcheck("qa", s["qa"], base_do, s)
    hit = _hits(probs, "qa_record.id_unique")
    print("QA id 중복 →", hit[:1] or probs[:2])
    assert hit, probs[:4]


def test_qa_id_not_tied_to_file_and_position_caught_by_id_rule(base_do, tmp_path):
    """T8: id 를 `<rel>:<위치>` 에서 어긋나게(위치 99) 바꾸면 ingest.qa_id_rule 이 원천에서 다시 계산한 값과 달라 잡는다."""
    s = V.scratch(base_do, tmp_path)

    def fn(rows):
        rows[0]["id"] = rows[0]["id"].rsplit(":", 1)[0] + ":99"
        rows.sort(key=lambda r: r["id"])

    V.rewrite_shards(s["qa"], "records", fn)
    probs = V.postcheck("qa", s["qa"], base_do, s)
    hit = _hits(probs, "ingest.qa_id_rule")
    print("QA id 위치 어긋남 →", hit[:1] or probs[:2])
    assert hit, probs[:4]


LEDGER_BREAKS = [
    (
        "records_emitted +1",
        "qa",
        lambda led: {**led, "records_emitted": led["records_emitted"] + 1},
    ),
    ("records_read +1", "text", lambda led: {**led, "records_read": led["records_read"] + 1}),
    ("files_read -1", "raw", lambda led: {**led, "files_read": led["files_read"] - 1}),
    (
        "register_only 칸에 없는 레코드를 올림",
        "qa",
        lambda led: {
            **led,
            "records_excluded": {
                **led["records_excluded"],
                "register_only": led["records_excluded"].get("register_only", 0) + 2,
            },
        },
    ),
]


@pytest.mark.parametrize(("name", "kind", "fn"), LEDGER_BREAKS, ids=[x[0] for x in LEDGER_BREAKS])
def test_ledger_closure_breaks_are_caught(base_do, tmp_path, name, kind, fn):
    s = V.scratch(base_do, tmp_path)
    V.set_measure(s[kind], "ingest.ledger", fn)
    probs = V.postcheck(kind, s[kind], base_do, s)
    hit = _hits(probs, "ingest.ledger_closure")
    print(f"장부 음성[{name}] →", hit[:1] or probs[:2])
    assert hit, f"{name}: ingest.ledger_closure 가 잡지 못함 — {probs[:4]}"
    from pmodel_testing import origin_rules as R

    assert R.ledger_problems(V.G.measures(s[kind])["ingest.ledger"]), (
        "독립 오라클도 같은 어긋남을 봐야 함(헛통과 막음)"
    )


SAMPLE_BREAKS = [
    ("records_unread +1", lambda s: {**s, "records_unread": s["records_unread"] + 1}),
    (
        "records_in_sampled_files -1",
        lambda s: {**s, "records_in_sampled_files": s["records_in_sampled_files"] - 1},
    ),
    ("records_unread 를 0 → null(없음)로", lambda s: {**s, "records_unread": None}),
]


@pytest.mark.parametrize(("name", "fn"), SAMPLE_BREAKS, ids=[x[0] for x in SAMPLE_BREAKS])
def test_row_sample_closure_break_is_caught(tmp_path, name, fn):
    """§14.4 보존식 ⑤: rows_per_file 가 있으면 records_read + records_unread = records_in_sampled_files — 어긋나면 ingest.ledger_closure."""
    r = V.ok(V.run(DO, sample={"rows_per_file": 2}))
    clean = {k: V.postcheck(k, a, r) for k, a in r.arts.items()}
    assert not any(clean.values()), f"짝 대조: 손대지 않은 표본 산출물이 이미 실패 {clean}"
    s = V.scratch(r, tmp_path)
    V.set_measure(s["qa"], "ingest.sample", fn)
    probs = V.postcheck("qa", s["qa"], r, s)
    hit = _hits(probs, "ingest.ledger_closure")
    print(f"표본 보존식 음성[{name}] →", hit[:1] or probs[:2])
    assert hit, f"{name}: ledger_closure 가 잡지 못함 — {probs[:4]}"


def test_gap_probe_tampered_oasst2_path_text_is_caught_by_qa_item_closure(base_oa, tmp_path):
    """(회차 1 의 xfail 탐침 → 판 10 통과 시험, §15.5 ③) 경로 안 발화 하나의 글자를 바꿔(원천과 달라짐) 두면
    postcheck ingest.qa_item_closure 가 원천을 다시 읽어 경로를 다시 만들어 대조하는 데서 잡는다. 짝 대조: 손대지 않은 산출물은 통과."""
    assert not V.postcheck("qa", base_oa.arts["qa"], base_oa), (
        "짝 대조: 손대지 않은 산출물이 이미 실패"
    )
    s = V.scratch(base_oa, tmp_path)

    def fn(rows):
        for r in rows:
            if r["id"].endswith(":A2"):
                r["dialogue"]["messages"][0]["text"] = "원천에 없는 발화"

    V.rewrite_shards(s["qa"], "records", fn)
    probs = V.postcheck("qa", s["qa"], base_oa, s)
    hit = [p for p in probs if "ingest.qa_item_closure" in p]
    print("oasst2 경로 변조 →", hit[:1] or probs[:2])
    assert hit, probs


def test_cli_rows_flag_on_pre_v9_adapter_is_not_applicable(tmp_path):
    """명령 줄 `--sample rows:3` 는 꼴이 맞지만 판 8 까지의 어댑터(mrc016)에는 param_not_applicable — 종료코드 2, 산출물 없음."""
    v7 = V._load("v7lib", V.HERE / "fixtures" / "v7_te" / "v7lib.py")
    corpus = v7.MK.build(tmp_path / "corpus", "main")
    r = v7.L.run_qa(
        "mrc016",
        corpus,
        tmp_path / "out",
        params=v7.params(),
        extra=("--sample", "rows:3"),
        src=V.L.src_base(),
    )
    assert r.returncode == 2, (r.returncode, (r.stdout + r.stderr)[-600:])
    assert "param_not_applicable" in r.stdout + r.stderr and "rows_per_file" in r.stdout + r.stderr
    assert not V.G.find_artifacts(tmp_path / "out")


def test_precheck_reports_all_defects_at_once(tmp_path):
    """경계 검사: 서로 다른 항목의 결함 둘 — qa_id_fields(params.adapter_applicability) + 열 확인(inputs.schema_probe, 첫 파일의 열 하나 제거) —
    이 있어도 첫 실패에서 멈추지 않고 한 번에 모아 보고한다."""
    c = clone(AY, tmp_path)
    edit_parquet(
        sorted((c / "instruct/aya/data").glob("*.parquet"))[0], lambda t: t.drop(["user_id"])
    )
    fail = pre(AY, c, tmp_path, qa_id_fields=[ONE])
    print("한 번에 모음 →", brief(fail))
    assert {
        ("params.adapter_applicability", "param_not_applicable"),
        ("inputs.schema_probe", "input_schema_mismatch"),
    } <= {(f.item, f.error) for f in fail}, brief(fail)
    # 짝 대조: 결함 하나씩만 주면 그 하나만
    assert {f.error for f in pre(AY, c, tmp_path)} == {"input_schema_mismatch"}
    assert {f.error for f in pre(AY, V.corpus(AY)[0], tmp_path, qa_id_fields=[ONE])} == {
        "param_not_applicable"
    }
