# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201 — 제품은 시험 안에서 늦게 import, print 는 음성 대조 출력 증거
"""계약 판 9(docs/tools/ingest.md §14) 일반 분야 어댑터 6개 — 구현자(tool-builder) 자기 시험(정상 분기·읽기 도우미·표본 꼴).

계약 시험·골든·음성 대조는 test-engineer 의 몫이라 따로(여기는 구현이 자기 모양을 지키는지의 최소 시험). 합성 fixture 는
`fixtures/make_hf_dev_fixture.py`(열 이름·모양만 원천과 같게 — 원천 문장 없음).
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

_HERE = Path(__file__).resolve().parent
_TOOL = _HERE.parents[1]
_ROOT = _HERE.parents[3]
sys.path.insert(0, str(_TOOL / "src"))

from pmodel_ingest import cli  # noqa: E402
from pmodel_ingest.adapters import hfdata as H  # noqa: E402
from pmodel_ingest.params import sample_problem  # noqa: E402
from pmodel_ingest.shards import iter_shards  # noqa: E402


def _fixture_module():
    spec = importlib.util.spec_from_file_location(
        "make_hf_dev_fixture", _HERE.parent / "fixtures" / "make_hf_dev_fixture.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def hf_corpus(tmp_path_factory) -> Path:
    return _fixture_module().build(tmp_path_factory.mktemp("hfdev"))


def _register(
    corpus: Path, out: Path, *args: str, recipe: Path | None = None
) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(_TOOL / "src"), "HF_HUB_OFFLINE": "1", "UV_OFFLINE": "1"}
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_ingest",
            "register",
            "--recipe",
            str(recipe or _ROOT / "recipes/police"),
            "--corpus-dir",
            str(corpus),
            "--out",
            str(out),
            *args,
        ],
        cwd=str(out.parent),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def _recipe_for(corpus: Path, dest: Path) -> Path:
    """실제 레시피의 사본 — smoltalk2 의 language_index 를 합성 corpus 의 Aya 파일(+별도 색인 파일)의 sha256 으로 바꾼다(실제 Aya 의 해시는 합성 파일과 다름)."""
    import hashlib
    import re
    import shutil

    rc = dest / "rc"
    shutil.copytree(
        _ROOT / "recipes/police", rc, ignore=shutil.ignore_patterns("config.local.yaml")
    )
    paths = sorted(
        str(q.relative_to(corpus))
        for q in (corpus / "instruct").glob("aya_dataset*/data/*.parquet")
    )
    shas = [hashlib.sha256((corpus / q).read_bytes()).hexdigest() for q in paths]
    new = (
        f'language_index = {{ paths = {json.dumps(paths)}, sha256 = {json.dumps(shas)}, key_column = "inputs", '
        'language_column = "language_code", subsets = ["aya_dataset_Qwen3_32B_think"] }'
    )
    st = (rc / "sources.toml").read_text(encoding="utf-8")
    st2 = re.sub(r"^language_index = \{.*$", lambda _m: new, st, flags=re.M)
    assert st2 != st
    (rc / "sources.toml").write_text(st2, encoding="utf-8")
    return rc


def _is_full(art: Path) -> bool:
    import yaml

    body = yaml.safe_load((art / "resolved_config.yaml").read_text(encoding="utf-8"))
    return (body["params"].get("sample")) is None


def _art_any(out: Path, name: str) -> Path:
    found = [m.parent for m in (out / "ingest" / name).glob("*/manifest.json")]
    assert len(found) == 1, (name, found)
    return found[0]


def _art(out: Path, name: str) -> Path:
    """그 이름의 **전체 실행** 산출물 하나(승인에 쓴 표본 산출물은 같은 자리에 따로 있음)."""
    found = [
        m.parent for m in (out / "ingest" / name).glob("*/manifest.json") if _is_full(m.parent)
    ]
    assert len(found) == 1, (name, found)
    return found[0]


def _measures(art: Path) -> dict:
    return json.loads((art / "measures.json").read_text(encoding="utf-8"))


# ── 읽기 도우미 ──────────────────────────────────────────────────────────
def test_flatten_src_qualifies_only_colliding_leaves():
    row = {
        "a": 1,
        "text": "x",
        "s": {"name": [1], "count": [2]},
        "t": {"name": [3], "value": [4]},
        "nan": float("nan"),
    }
    got = H.flatten_src(row, {"text"})
    assert got == {"a": 1, "s.name": [1], "count": [2], "t.name": [3], "value": [4], "nan": None}


def test_common_prefix_and_rel():
    two = [
        "instruct/smoltalk2_qwen3/SFT/*.parquet",
        "instruct/smoltalk2_qwen3/Preference/*.parquet",
    ]
    assert H.common_prefix(two) == "instruct/smoltalk2_qwen3"
    assert (
        H.rel_of("instruct/smoltalk2_qwen3/SFT/a-00000-of-00001.parquet", H.common_prefix(two))
        == "SFT/a-00000-of-00001.parquet"
    )
    assert (
        H.common_prefix(["instruct/databricks-dolly-15k/databricks-dolly-15k.jsonl"])
        == "instruct/databricks-dolly-15k"
    )
    assert H.common_prefix(["replay/stack-edu/*/*.parquet"]) == "replay/stack-edu"


def test_split_tokens():
    assert H.split_of("hf_sft_pairs", "train-00000-of-00001.parquet") == "train"
    assert H.split_of("hf_sft_pairs", "test-00000-of-00001.parquet") == "test"
    assert H.split_of("hf_sft_pairs", "databricks-dolly-15k.jsonl") == "none"
    assert H.split_of("oasst2", "validation-00000-of-00001-x.parquet") == "val"
    assert H.split_of("square", "response_test_ood_annotations.json") == "test"
    assert H.split_of("square", "question_valid_annotations.json") == "val"
    assert H.split_of("nemotron_safety", "valid.jsonl") == "val"
    assert H.split_of("hf_sft_chat", "aya_dataset_Qwen3_32B_think-00000-of-00001.parquet") == "none"


def test_read_slice_reads_only_needed_row_groups(tmp_path, monkeypatch):
    p = tmp_path / "x.parquet"
    pq.write_table(pa.table({"v": list(range(40))}), p, row_group_size=4)
    calls: list[int] = []
    orig = pq.ParquetFile.read_row_group

    def spy(self, i, *a, **k):
        calls.append(i)
        return orig(self, i, *a, **k)

    monkeypatch.setattr(pq.ParquetFile, "read_row_group", spy)
    got = [(pos, r["v"]) for pos, r in H.read_slice(p, 0, 6)]
    assert got == [(i + 1, i) for i in range(6)]
    assert calls == [0, 1], "행 단위 표본은 앞 행 그룹만 읽어야 한다(파일 통째 읽기 금지)"
    assert [r["v"] for _p, r in H.read_slice(p, 9, 13)] == [9, 10, 11, 12]
    assert H.chunk_ranges(p, 40, 10) == [(0, 12), (12, 24), (24, 36), (36, 40)]
    assert H.chunk_ranges(p, 5, 10) == [(0, 5)]


def test_jsonl_slice_counts_nonblank_lines_and_nan(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_bytes(b'{"a": NaN}\n\n{"a": 2}\n   \n{broken\n[1]\n')
    n, err = H.count_records(p)
    assert (n, err) == (4, None)
    rows = list(H.read_slice(p, 0, None))
    assert [pos for pos, _ in rows] == [1, 2, 3, 4]
    assert isinstance(rows[2][1], H.BadRecord) and isinstance(rows[3][1], H.BadRecord)
    assert H.clean(rows[0][1]) == {"a": None}


def test_hash_file_lines_matches_nonblank_count(tmp_path):
    from pmodel_ingest import rawfiles

    p = tmp_path / "x.jsonl"
    data = b'{"a":1}\n' * 5 + b"\n   \n" + b'{"a":2}'
    p.write_bytes(data)
    size, sha, magic, n = rawfiles.hash_file_lines(p)
    assert (size, n, magic) == (len(data), 6, "text")
    assert sha == rawfiles.hash_file(p)[1]


# ── 표본 꼴 ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "v",
    [
        {"files": 1},
        {"fraction": 0.5},
        {"rows_per_file": 3},
        {"files": 2, "rows_per_file": 3},
        {"fraction": 1, "rows_per_file": 1},
    ],
)
def test_sample_shapes_accepted(v):
    assert sample_problem(v) is None


@pytest.mark.parametrize(
    "v",
    [
        {},
        None,
        {"files": 1, "fraction": 0.5},
        {"rows_per_file": 0},
        {"rows_per_file": True},
        {"rows": 3},
        {"files": 0},
        {"fraction": 0},
        "files:1",
    ],
)
def test_sample_shapes_rejected(v):
    assert sample_problem(v) is not None


def test_cli_parse_sample():
    assert cli.parse_sample("files:1,rows:2000") == {"files": 1, "rows_per_file": 2000}
    assert cli.parse_sample("rows:500") == {"rows_per_file": 500}
    assert cli.parse_sample("fraction:0.5,rows:7") == {"fraction": 0.5, "rows_per_file": 7}
    assert cli.parse_sample("files:3") == {"files": 3}
    for bad in ("rows:x", "files:1,files:2", "foo:1", "files"):
        with pytest.raises(cli.CliError):
            cli.parse_sample(bad)


# ── precheck 갈래 ────────────────────────────────────────────────────────
def _raw_params(adapter: str, **kw) -> dict:
    base = {
        "source": "hf_x",
        "adapter": adapter,
        "inputs": ["nothing/*.parquet"],
        "id_fields": [],
        "rights": {"store": "allow"},
        "origin_method": "human",
    }
    base.update(kw)
    return base


def _precheck(tmp_path: Path, raw: dict):
    from pmodel_ingest import checks

    return checks.precheck(
        raw,
        tmp_path,
        tmp_path / "out",
        source_review={"source": "hf_x", "pending_human_decision": False, "basis": []},
        create_output=False,
    )


def test_precheck_oasst2_rejects_rows_per_file(tmp_path):
    _p, fail, _i = _precheck(
        tmp_path,
        _raw_params(
            "oasst2",
            qa_extract="all",
            sample={"rows_per_file": 3},
            qa_id_fields=[{"subset": "all", "field": "message_id", "nullable": False}],
        ),
    )
    assert any(f.error == "param_not_applicable" and "rows_per_file" in f.message for f in fail), [
        f.line() for f in fail
    ]


def test_precheck_id_less_adapter_needs_empty_qa_id_fields(tmp_path):
    _p, fail, _i = _precheck(
        tmp_path,
        _raw_params(
            "hf_sft_pairs",
            qa_extract="all",
            qa_id_fields=[{"subset": "all", "field": "x", "nullable": False}],
        ),
    )
    assert any(f.error == "param_not_applicable" and "qa_id_fields" in f.message for f in fail), [
        f.line() for f in fail
    ]
    _p, fail, _i = _precheck(tmp_path, _raw_params("oasst2", qa_extract="all", qa_id_fields=[]))
    assert any(f.error == "param_not_applicable" and "qa_id_fields" in f.message for f in fail)


def test_precheck_replay_doc_kind_must_be_one(tmp_path):
    _p, fail, _i = _precheck(
        tmp_path,
        _raw_params(
            "replay",
            id_fields=[
                {"doc_kind": "a", "field": "id", "nullable": False},
                {"doc_kind": "b", "field": "x", "nullable": False},
            ],
        ),
    )
    assert any(f.error == "param_not_applicable" and "doc_kind" in f.message for f in fail), [
        f.line() for f in fail
    ]


# ── 끝까지(합성 fixture → 실제 레시피 sources.toml 행) ─────────────────────────
ALL = (
    "hf_fineweb2_kor",
    "hf_finemath_4plus",
    "hf_fineweb_edu_10bt",
    "hf_stack_edu",
    "hf_oasst2",
    "hf_dolly15k",
    "hf_aya",
    "hf_yisang_hq",
    "hf_yisang_stem_code",
    "hf_magpie_ko_reasoning",
    "hf_smoltalk2_qwen3",
    "hf_square",
    "hf_nemotron_safety_ko",
)


@pytest.fixture(scope="module")
def hf_out(tmp_path_factory, hf_corpus) -> Path:
    """13원천 전체 실행 — 판 11 잠금 때문에 원천마다 같은 out 에서 표본(files:1)을 먼저 돌려 그 raw id 로 승인하고(사본 레시피 config.local.yaml) 전체를 돈다."""
    base = tmp_path_factory.mktemp("hfout")
    out = base / "out"
    out.mkdir()
    rc = _recipe_for(hf_corpus, base)
    approvals: list[str] = []
    for src in ALL:
        # 판 12 ⑥: 고른 파일이 모든 파일이고 행 상한이 없거나 가장 긴 파일 이상이면 실질 전체 표본이라 승인 근거가 아님 — 파일이 하나뿐인 원천은 행 상한으로 부분만 읽음
        r = _register(
            hf_corpus,
            out,
            "--source",
            src,
            "--sample",
            "files:1" if src == "hf_oasst2" else "files:1,rows:2",
            recipe=rc,
        )
        assert r.returncode == 0, f"표본 {src}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}"
        raw = json.loads(
            (out / "_runs/register" / src / "status.sample.json").read_text(encoding="utf-8")
        )["raw"]
        approvals.append(f"    {src}: D2-0254@{Path(raw).name}")
        (rc / "config.local.yaml").write_text(
            "sources:\n  full_run_approval:\n" + "\n".join(approvals) + "\n", encoding="utf-8"
        )
        r = _register(hf_corpus, out, "--source", src, recipe=rc)
        assert r.returncode == 0, f"{src}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}"
    return out


def test_replay_ids_blank_and_raw_dialect(hf_out):
    art = _art(hf_out, "hf-fineweb2-kor-text")
    docs = list(iter_shards(art / "documents"))
    ids = [d["id"] for d in docs]
    assert (
        "hf_fineweb2_kor:<urn:uuid:00000001>:2" in ids
        and "hf_fineweb2_kor:<urn:uuid:00000001>:3" in ids
    )
    assert "hf_fineweb2_kor:<urn:uuid:00000002>" not in ids  # 공백뿐인 본문은 문서를 내지 않음
    d = next(x for x in docs if x["id"] == "hf_fineweb2_kor:<urn:uuid:00000003>")
    assert d["text"] == "문서 3 본문\n둘째 줄  "  # 앞뒤 공백도 원문 그대로
    assert d["metadata"]["render"] == {
        "dialect": "raw",
        "renderer": "ingest.replay",
        "version": "1",
    }
    assert d["metadata"]["src"]["language_score"] is None  # NaN → null
    assert "origin_method" not in d["metadata"]  # 되새김 문서는 생성 출처를 두지 않음
    m = _measures(art)
    assert (
        m["ingest.ledger"]["records_without_output"] == 1
        and m["ingest.doc_id_collisions_resolved"] == 2
    )


def test_finemath_id_uses_warc_pair(hf_out):
    ids = [d["id"] for d in iter_shards(_art(hf_out, "hf-finemath-4plus-text") / "documents")]
    assert "hf_finemath_4plus:crawl/a.warc.gz:100" in ids


def test_register_only_sources_have_raw_and_empty_outputs(hf_out):
    for stem in ("hf-stack-edu", "hf-yisang-hq"):
        raw = _art(hf_out, f"{stem}-raw")
        rows = list(iter_shards(raw / "index"))
        assert rows and all(r["triage"]["exclude_reason"] == "register_only" for r in rows)
        led = _measures(raw)["ingest.ledger"]
        assert led["records_excluded"]["register_only"] == led["records_read"] > 0
        text = _art(hf_out, f"{stem}-text")
        assert not list(iter_shards(text / "documents")) if (text / "documents").is_dir() else True
    stem_rows = _measures(_art(hf_out, "hf-stack-edu-raw"))["ingest.records_register_only_excluded"]
    assert stem_rows == 9  # 파일 꼬리의 행 수


def test_oasst2_paths(hf_out):
    art = _art(hf_out, "hf-oasst2-qa")
    recs = {r["id"]: r for r in iter_shards(art / "records")}
    # 판 10: T3 의 c4(경로 중간 발화 es)·T4 의 e2(잎 es)는 언어 허용 목록 [ko, en] 밖이라 기록 없음 — c2 는 경로가 모두 ko 라 냄
    assert sorted(recs) == [
        "qa:hf_oasst2:a2",
        "qa:hf_oasst2:a3",
        "qa:hf_oasst2:a5",
        "qa:hf_oasst2:b2",
        "qa:hf_oasst2:c2",
        "qa:hf_oasst2:v2",
    ]
    r = recs["qa:hf_oasst2:a5"]
    assert [m["src_id"] for m in r["dialogue"]["messages"]] == ["a1", "a2", "a4", "a5"]
    assert [m["role"] for m in r["dialogue"]["messages"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert (
        r["group_id"] == "T1" and r["kind"] == "dialogue" and r["metadata"]["src_split"] == "train"
    )
    assert r["metadata"]["src"]["path_lang"] == ["en", "en", "en", "ko"]
    assert recs["qa:hf_oasst2:v2"]["metadata"]["src_split"] == "val"
    m = _measures(art)
    assert (
        m["ingest.qa_records_without_output"] == 7 and m["ingest.qa_items_read"] == 6
    )  # prompter 7(a1·a4·b1·v1·c1·c3·e1)
    assert m["ingest.records_language_register_only"] == 2
    led = m["ingest.ledger"]
    assert (
        led["records_excluded"]["register_only_language"] == 2
        and led["records_emitted"] == 6
        and led["records_without_output"] == 7
    )


def test_dolly_context_documents_and_kinds(hf_out):
    docs = list(iter_shards(_art(hf_out, "hf-dolly15k-text") / "documents"))
    assert [d["id"] for d in docs] == [
        f"hf_dolly15k:databricks-dolly-15k.jsonl:{i}" for i in (1, 3, 4)
    ]
    assert all(
        d["metadata"]["doc_role"] == "qa_context"
        and d["metadata"]["doc_kind"] == "sft_context"
        and d["metadata"]["third_party_document"] is True
        for d in docs
    )
    recs = {
        r["metadata"]["src_item_id"]: r
        for r in iter_shards(_art(hf_out, "hf-dolly15k-qa") / "records")
    }
    assert (
        recs["databricks-dolly-15k.jsonl:1"]["kind"] == "summary"
        and recs["databricks-dolly-15k.jsonl:1"]["prompt"]["context_mode"] == "embedded"
    )
    assert recs["databricks-dolly-15k.jsonl:2"]["triage"]["flags"] == ["instruction_only"]
    assert (
        recs["databricks-dolly-15k.jsonl:5"]["triage"]["exclude_reason"] == "answer_missing"
    )  # 빈 답
    assert (
        recs["databricks-dolly-15k.jsonl:5"]["prompt"]["context_mode"] == "none"
    )  # 공백뿐인 지문은 지문이 아님
    assert (
        recs["databricks-dolly-15k.jsonl:3"]["group_id"]
        == recs["databricks-dolly-15k.jsonl:4"]["group_id"]
    )


def test_pairs_without_context_have_empty_text_and_no_source_id_fields(hf_out):
    assert not (_art(hf_out, "hf-aya-text") / "documents").is_dir()
    recs = list(iter_shards(_art(hf_out, "hf-aya-qa") / "records"))
    assert len(recs) == 11 and {r["metadata"]["src_split"] for r in recs} == {
        "train",
        "test",
        "val",
    }  # 판 10: validation 의 fra·"" 둘은 등록만
    assert {r["metadata"]["src"]["language_code"] for r in recs} == {"kor", "eng"}
    m = _measures(_art(hf_out, "hf-aya-qa"))
    assert (
        m["ingest.records_language_register_only"] == 2
        and m["ingest.ledger"]["records_excluded"]["register_only_language"] == 2
    )
    t = _measures(_art(hf_out, "hf-aya-text"))[
        "ingest.ledger"
    ]  # 지문 없는 QA 원천의 text 장부 — 낸 0(판 10 §12.5)
    assert (
        t["records_emitted"] == 0
        and t["units_emitted"] == {"documents": 0}
        and t["records_excluded"]["register_only_language"] == 2
    )
    assert t["records_without_output"] == t["records_read"] - 2 == 11
    assert all("row" not in r["metadata"]["src"] for r in recs)
    stem = list(iter_shards(_art(hf_out, "hf-yisang-stem-code-qa") / "records"))
    same = [r["group_id"] for r in stem if r["prompt"]["question"] == "같은 질문"]
    assert len(same) == 6 and len(set(same)) == 1  # 같은 질문 = 같은 묶음(파일을 넘어서도)


def test_smoltalk_dialogue_preference_and_register_only_subsets(hf_out):
    raw = _art(hf_out, "hf-smoltalk2-qwen3-raw")
    ro = {
        r["path"].rsplit("/", 1)[-1]
        for r in iter_shards(raw / "index")
        if r["triage"]["exclude_reason"] == "register_only"
    }
    assert ro == {"smoltalk_everyday_convs_reasoning_Qwen3_32B_think-00000-of-00001.parquet"}
    art = _art(hf_out, "hf-smoltalk2-qwen3-qa")
    recs = list(iter_shards(art / "records"))
    assert {r["kind"] for r in recs} == {"dialogue", "preference"} and len(
        recs
    ) == 9  # 선호 6 + 대화 3(판 11: aya 하위 8행 중 언어를 물려받아 목록 안인 3)
    aya = sorted(
        r["metadata"]["src_item_id"].rsplit(":", 1)[1] for r in recs if r["kind"] == "dialogue"
    )
    assert aya == [
        "1",
        "2",
        "7",
    ]  # "질문 0"(kor)·"시험 질문"(eng)·NFD 꼴 "질문 1"(NFC 로 같음, kor)
    pref = next(r for r in recs if r["kind"] == "preference")
    assert [x["rank"] for x in pref["answer"]["ranking"]] == [1, 2] and pref["answer"]["ranking"][
        0
    ]["text"].startswith("<think>")
    m = _measures(art)
    assert (
        m["ingest.records_parse_error"] == 1
    )  # 세 턴 chosen — 실패로 멈추지 않고 레코드 하나로 셈
    assert m["ingest.records_register_only_excluded"] == 5
    assert (
        m["ingest.records_language_register_only"] == 5
    )  # fra·"" · kor+fra(여러 언어 중 밖) · 일치 없음 · 앞뒤 공백만 다름
    assert m["ingest.qa_language_index"] == {
        "index_files": 4,
        "index_rows": 14,
        "index_keys": 13,
        "records_judged": 8,
        "matched_one": 5,
        "matched_multi": 1,
        "unmatched": 2,
        "emitted": 3,
    }


def test_square_and_nemotron_labels(hf_out):
    sq = list(iter_shards(_art(hf_out, "hf-square-qa") / "records"))
    resp = next(
        r
        for r in sq
        if r["metadata"]["subset"] == "response"
        and r["metadata"]["src_item_id"].endswith(":1")
        and "train" in r["metadata"]["src_item_id"]
    )
    assert resp["kind"] == "graded" and resp["answer"]["text"] is None
    assert resp["answer"]["grades"] == [{"src_pos": 0, "label": "0", "score": 0}]
    assert [x["value"] for x in resp["answer"]["labels"] if x["field"] == "category"] == [
        "contentious",
        "ethical",
    ]
    nm = {r["id"]: r for r in iter_shards(_art(hf_out, "hf-nemotron-safety-ko-qa") / "records")}
    assert (
        nm["qa:hf_nemotron_safety_ko:id3"]["metadata"]["origin_method"] == "llm_assisted"
    )  # 레코드 단위 출처가 앞섬
    assert nm["qa:hf_nemotron_safety_ko:id3"]["metadata"]["origin_model"] is None
    assert nm["qa:hf_nemotron_safety_ko:id1"]["metadata"]["origin_method"] == "llm_permitted"
    assert (
        "qa:hf_nemotron_safety_ko:id1:2" in nm and "qa:hf_nemotron_safety_ko:id11:2" in nm
    )  # id 겹침 접미사
    assert (
        nm["qa:hf_nemotron_safety_ko:id0"]["kind"] == "label"
        and nm["qa:hf_nemotron_safety_ko:id1"]["kind"] == "graded"
    )
    assert (
        nm["qa:hf_nemotron_safety_ko:id0"]["metadata"]["src"]["reconstruction_id_if_redacted"]
        is None
    )  # NaN → null
    mf = json.loads(
        (_art(hf_out, "hf-nemotron-safety-ko-qa") / "manifest.json").read_text(encoding="utf-8")
    )
    assert mf["provenance_class"] == "mixed"


def test_row_sample_is_deterministic_and_accounted(tmp_path, hf_corpus):
    ids = []
    for i in (1, 2):
        out = tmp_path / f"o{i}"
        out.mkdir()
        r = _register(hf_corpus, out, "--source", "hf_fineweb2_kor", "--sample", "files:1,rows:4")
        assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
        raw, text = _art_any(out, "hf-fineweb2-kor-raw"), _art_any(out, "hf-fineweb2-kor-text")
        ids.append((raw.name, text.name))
        smp = _measures(text)["ingest.sample"]
        rows = list(iter_shards(raw / "index"))
        assert (
            len(rows) == 1 and rows[0]["size"] > 0
        )  # 파일 하나(표본, 경로 해시 순) — sha256 은 파일 전체에서
        total = (
            10 if rows[0]["path"].endswith("000_00000.parquet") else 7
        )  # fixture 의 두 파일 행 수
        assert smp["rows_per_file"] == 4 and smp["records_in_sampled_files"] == total
        assert smp["records_unread"] == total - 4 and _measures(text)["ingest.records_read"] == 4
        assert (
            _measures(text)["ingest.extrapolated_full"]["basis"] == "bytes_parse_rows_build"
        )  # 행 단위 표본 — 읽기·짓기 두 몫(판 15)
    assert ids[0] == ids[1]


def test_oasst2_rows_sample_rejected_by_cli(tmp_path, hf_corpus):
    out = tmp_path / "o"
    out.mkdir()
    r = _register(hf_corpus, out, "--source", "hf_oasst2", "--sample", "rows:3")
    assert r.returncode == 2 and "param_not_applicable" in r.stderr


# ═══════════════ 계약 판 10(ingest.md §15) — 구현자 자기 시험(계약 시험은 test_v10_*.py, test-engineer) ═══════════════
def test_dup_key_graded_includes_candidate_text_choice_unchanged():
    from pmodel_ingest import qa as Q

    def graded(resp: str) -> dict:
        r = Q.skeleton(
            source="s",
            kind="graded",
            subset="response",
            src_item_id="x",
            group_id="g",
            src={},
            src_split="train",
            origin_method="human",
            raw_file_id="r",
            raw_sha256="0" * 64,
            context_mode="none",
        )
        r["prompt"]["question"] = "같은 질문"
        r["prompt"]["options"] = [{"text": resp, "src_pos": 0}]
        r["answer"]["grades"] = [{"src_pos": 0, "label": "1", "score": 1}]
        return r

    assert Q.dup_key(graded("응답 가")) != Q.dup_key(graded("응답 나"))
    assert Q.dup_key(graded("응답  가")) == Q.dup_key(graded("응답 가"))  # 공백 정규화

    def choice(opts: list[str]) -> dict:
        r = Q.skeleton(
            source="s",
            kind="choice",
            subset="x",
            src_item_id="x",
            group_id="g",
            src={},
            src_split="train",
            origin_method="human",
            raw_file_id="r",
            raw_sha256="0" * 64,
            context_mode="none",
        )
        r["prompt"]["question"] = "문제"
        r["prompt"]["options"] = [{"text": t, "src_pos": i} for i, t in enumerate(opts)]
        r["answer"]["choice_index"], r["answer"]["text"] = 0, opts[0]
        return r

    assert Q.dup_key(choice(["정답", "오답1"])) == Q.dup_key(
        choice(["정답", "오답2"])
    )  # choice 는 그대로(§15.3)


def test_extrapolate_formula_pins():
    """계약 판 12(§17.2) — 외삽은 시간만: 배율·행 길이 보정·고정 몫을 손으로 계산한 상수로 고정(메모리 칸 없음)."""
    from pmodel_ingest import ledger

    smp = {
        "byte_ratio": 0.25,
        "rows_per_file": 100,
        "records_in_sampled_files": 1000,
        "records_read": 100,
        "row_bytes_in_sampled_files": 2000,
        "row_bytes_read": 100,
    }
    raw = ledger.extrapolate(smp, 8.0, stage="raw")
    assert raw == {
        "basis": "bytes_linear",
        "multiplier": 4.0,
        "fixed_seconds": 0.0,
        "wall_seconds": 32.0,
    }  # 키는 넷뿐
    qa = ledger.extrapolate(smp, 2.0, stage="qa", fixed_seconds=0.5)
    assert (
        qa["multiplier"] == 40.0 and qa["basis"] == "bytes_parse_rows_build"
    )  # 짓기 몫 배율 4 × (1000 / 100)
    assert qa["wall_seconds"] == 0.5 + 1.5 * 40.0 and set(qa) == {
        "basis",
        "multiplier",
        "fixed_seconds",
        "wall_seconds",
        "parse_seconds",
        "build_seconds",
    }
    assert ledger.extrapolate(None, 1.0, stage="raw") is None
    files_only = ledger.extrapolate(
        {"byte_ratio": 0.5}, 1.0, stage="qa"
    )  # rows_per_file 없음 → q = 1
    assert files_only["multiplier"] == 2.0 and files_only["basis"] == "bytes_linear"
    json_array = {
        "byte_ratio": 1.0,
        "rows_per_file": 10,
        "records_in_sampled_files": 100,
        "records_read": 10,
        "row_bytes_in_sampled_files": None,
        "row_bytes_read": None,
    }  # square 꼴 — 레코드 비
    assert ledger.extrapolate(json_array, 1.0, stage="qa")["basis"] == "bytes_parse_rows_build"
    assert not hasattr(ledger, "current_rss_mb") and not hasattr(
        ledger, "WORK_FACTOR_QA"
    )  # 메모리 외삽 도구가 남지 않음


def test_end_screen_texts_match_cli_ko_and_render(tmp_path):
    import tomllib

    ko = tomllib.loads(
        (_ROOT / "packages/pmodel-core/src/pmodel_core/spec/cli_ko.toml").read_text(
            encoding="utf-8"
        )
    )["screen"]["run"]
    for k, v in cli.SCREEN_RUN.items():
        assert ko[k] == v, k  # 사본이 cli_ko.toml 과 글자 그대로 같음
    from types import SimpleNamespace

    d = tmp_path
    (d / "measures.json").write_text(
        json.dumps(
            {
                "ingest.sample": {
                    "files_sampled": 1,
                    "files_located": 25,
                    "records_read": 2000,
                    "records_in_sampled_files": 3000,
                }
            }
        ),
        encoding="utf-8",
    )
    p = SimpleNamespace(sample={"files": 1, "rows_per_file": 2000}, register_only=False)
    lines = cli.end_screen_lines(p, d, Path("x/status.sample.json"), "files:1,rows:2000")
    assert lines == [
        "      표본 실행(files:1,rows:2000): 읽은 2000 / 전체 3000 행(고른 파일 1/25개) — 전체 실행의 입력으로 못 씀(같은 표본 꼴의 다음 단계 표본 입력은 됨) — x/status.sample.json"
    ]
    (d / "measures.json").write_text(
        json.dumps(
            {
                "ingest.sample": {
                    "files_sampled": 2,
                    "files_located": 8,
                    "records_read": 7,
                    "records_in_sampled_files": None,
                }
            }
        ),
        encoding="utf-8",
    )
    lines = cli.end_screen_lines(
        SimpleNamespace(sample={"files": 2}, register_only=True), d, Path("s.json"), None
    )
    assert (
        lines[0]
        == "      표본 실행(files:2): 파일 2/8개, 읽은 7 행 — 전체 실행의 입력으로 못 씀(같은 표본 꼴의 다음 단계 표본 입력은 됨) — s.json"
    )
    assert lines[1] == "      등록만 — 문서·기록 0건(원본 목록에만 올림)"
    assert (
        cli.end_screen_lines(
            SimpleNamespace(sample=None, register_only=False), None, Path("s.json"), None
        )
        == []
    )


def test_precheck_languages_allowed_applicability_and_shape(tmp_path):
    for ad in ("replay", "hf_sft_chat", "square", "nemotron_safety"):
        _p, fail, _i = _precheck(tmp_path, _raw_params(ad, languages_allowed=["ko"]))
        assert any(
            f.error == "param_not_applicable" and "languages_allowed" in f.message for f in fail
        ), (ad, [f.line() for f in fail])
    _p, fail, _i = _precheck(tmp_path, _raw_params("oasst2", languages_allowed=[]))
    assert any(f.error == "param_invalid" for f in fail), [f.line() for f in fail]
    _p, fail, _i = _precheck(tmp_path, _raw_params("oasst2", languages_allowed="ko"))
    assert any(f.error == "param_invalid" for f in fail), [f.line() for f in fail]


def test_precheck_languages_allowed_needs_language_column(tmp_path, hf_corpus):
    # dolly 꼴(언어 열 없는 모양) + languages_allowed → param_not_applicable(inputs.schema_probe)
    out = tmp_path / "o"
    out.mkdir()
    import shutil

    cdir = tmp_path / "c"
    shutil.copytree(hf_corpus, cdir)
    params = {
        "source": "hf_dolly15k",
        "adapter": "hf_sft_pairs",
        "inputs": ["instruct/databricks-dolly-15k/*.jsonl"],
        "id_fields": [],
        "rights": {"store": "allow"},
        "origin_method": "human",
        "qa_extract": "all",
        "languages_allowed": ["en"],
    }
    pf = tmp_path / "p.json"
    pf.write_text(
        json.dumps(
            {
                "params": params,
                "source_review": {
                    "source": "hf_dolly15k",
                    "pending_human_decision": False,
                    "basis": [],
                },
            }
        ),
        encoding="utf-8",
    )
    env = {**os.environ, "PYTHONPATH": str(_TOOL / "src"), "HF_HUB_OFFLINE": "1"}
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pmodel_ingest",
            "register",
            "--params",
            str(pf),
            "--corpus-dir",
            str(cdir),
            "--out",
            str(out),
            "--precheck-only",
        ],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 2 and "param_not_applicable" in (r.stderr + r.stdout), (
        r.stdout[-600:] + r.stderr[-600:]
    )


@pytest.mark.parametrize(
    ("rel", "src"),
    [
        ("safety/Nemotron-Safety-Guard-Dataset-v3/ko/train.jsonl", "hf_nemotron_safety_ko"),
        (
            "safety/SQuARe/data/SQuARe/with_raw_annotations/question_train_annotations.json",
            "hf_square",
        ),
    ],
)
def test_schema_probe_checks_every_file_not_only_first_and_last(tmp_path, hf_corpus, rel, src):
    import shutil

    cdir = tmp_path / "c"
    shutil.copytree(hf_corpus, cdir)
    f = cdir / rel
    if f.suffix == ".jsonl":
        f.write_text(
            json.dumps({"id": "x", "prompt": "q"}) + "\n", encoding="utf-8"
        )  # 가운데(train) 파일의 키를 깨뜨림
    else:
        f.write_text(json.dumps([{"foo": 1}]), encoding="utf-8")
    out = tmp_path / "o"
    out.mkdir()
    r = _register(cdir, out, "--source", src, "--sample", "files:1", "--precheck-only")
    assert r.returncode == 2 and "input_schema_mismatch" in (r.stderr + r.stdout), (
        r.stdout[-600:] + r.stderr[-600:]
    )
    ok = _register(hf_corpus, out, "--source", src, "--sample", "files:1", "--precheck-only")
    assert ok.returncode == 0


def test_oasst_path_check_catches_swapped_equal_length_turns(hf_out, hf_corpus):
    """회차 1 의 xfail 탐침: 길이가 같은 두 발화의 순서를 바꾼 기록을 글자 수 합 대조는 못 잡지만 경로 재구성은 잡는다."""
    from pmodel_ingest import hfflow
    from pmodel_ingest.params import RegisterParams

    art = _art(hf_out, "hf-oasst2-qa")
    recs = list(iter_shards(art / "records"))
    import yaml

    body = yaml.safe_load((art / "resolved_config.yaml").read_text(encoding="utf-8"))
    params = RegisterParams(**body["params"])
    raw_dir = _art(hf_out, "hf-oasst2-raw")
    raw = {r["id"]: r for r in iter_shards(raw_dir / "index")}
    assert hfflow.oasst_path_problems(params, hf_corpus, raw, recs) == []
    a5 = next(r for r in recs if r["metadata"]["src_item_id"] == "a5")
    m = a5["dialogue"]["messages"]
    m[0]["text"], m[2]["text"] = (
        m[2]["text"],
        m[0]["text"],
    )  # user 발화 둘(질문1 ↔ 추가질문)의 본문을 맞바꿈
    probs = hfflow.oasst_path_problems(params, hf_corpus, raw, recs)
    assert probs and "경로 재구성" in probs[0]
    langs = [r for r in recs if r["metadata"]["src_item_id"] == "c2"]
    assert langs  # 다시 지은 언어 판정과 일치(위에서 [] 였음)
