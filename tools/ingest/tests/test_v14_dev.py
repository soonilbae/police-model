# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 한글 문장
"""ingest 계약 판 14 묶음 A(ingest.md §19 — json_records 문서 모양 셋·register_files) 구현자(tool-builder)의 최소 자기 시험.

합성 fixture 로 여섯 원천을 끝까지(`--recipe recipes/police --source <키> --sample …`) + 결정성 두 번 + 재개 + 핵심 대응 + 음성 대조(제품 사본을 망가뜨려 독립 재집계가 걸림).
계약 시험 N1~N12 의 본격 판은 test-engineer 몫이다(여기는 구현이 돌고 핵심 칸이 맞는지만).
"""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import ingest_golden_lib as G
import pytest
import zstandard

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "make_v14", HERE / "fixtures" / "v14_dev" / "make_v14.py"
)
MK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MK)

KEY_121 = "aihub_121_corpus"


def _docs(art: Path) -> list[dict]:
    out: list[dict] = []
    for f in sorted((art / "documents").glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return out


def _raw_rows(art: Path) -> list[dict]:
    out: list[dict] = []
    for f in sorted((art / "index").glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return out


def _run(
    tmp: Path,
    key: str,
    sample: str | None,
    *,
    tag: str = "a",
    corpus: Path | None = None,
    extra: tuple[str, ...] = (),
    src: Path | None = None,
):
    corpus = corpus or (tmp / "corpus")
    MK.build(corpus, key)  # 같은 corpus 에 원천마다 자기 location 자리에 — 덮어써도 같은 내용
    out = tmp / f"out_{key}_{tag}"
    args = ["--recipe", str(G.ROOT / "recipes/police"), "--out", str(out), "--source", key]
    if sample:
        args += ["--sample", sample]
    r = G.run_register(corpus, out, tmp / f"work_{key}_{tag}", args=args, extra=extra, src=src)
    return r, out


def _arts(out: Path, key: str) -> dict[str, Path]:
    a = G.find_artifacts(out)
    stem = key.replace("_", "-")
    return {k: G.one(a, f"{stem}-{k}") for k in ("raw", "text") if f"{stem}-{k}" in a}


@pytest.fixture(scope="module")
def tmp(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("v14")


@pytest.fixture(scope="module")
def r121(tmp):
    r, out = _run(tmp, KEY_121, "rows:6")
    assert r.returncode == 0, f"{r.returncode}\n{r.stdout[-2500:]}\n{r.stderr[-1000:]}"
    return out, _arts(out, KEY_121)


# ═══════════════════ 121 — info_list_contents ═══════════════════
def test_121_documents_filters_and_ledger(r121):
    _out, a = r121
    docs = _docs(a["text"])
    ids = [d["id"] for d in docs]
    # 원본(None) 파일: 앞 6행 = [1, 공백뿐, 위키문헌 판결 제목, 위키문헌 법령, 5, 6] → 문서 1·4·5·6, 둘째 원본: 21~26 여섯
    want = [f"{KEY_121}:0:id{i}:source/{i}.txt" for i in (1, 4, 5, 6, 21, 22, 23, 24, 25, 26)]
    assert ids == sorted(want)
    assert all(
        d["metadata"]["render"]
        == {"dialect": "raw", "renderer": "ingest.json_records", "version": "1"}
        for d in docs
    )
    assert all(d["metadata"].get("origin_method") == "human" for d in docs), (
        "레코드 단위 생성 출처(None → human)"
    )
    assert (
        docs[0]["metadata"]["src"]["augmentation_type"] == "None"
        and "contents" not in docs[0]["metadata"]["src"]
    )
    led = G.measures(a["text"])["ingest.ledger"]
    assert led["records_read"] == 6 + 3 + 6 + 1
    assert led["records_excluded"]["register_only"] == 3, "typeA 파일 = 등록만"
    assert led["records_excluded"]["parse_error"] == 1, (
        "파일 이름 증강 번호 00 ≠ 유형 typeB → 파일을 실패로 셈"
    )
    assert led["records_excluded"]["duplicate_record"] == 0
    assert (
        led["records_emitted"] == 10
        and led["records_without_output"] == 2
        and led["units_emitted"] == {"documents": 10}
    )
    stats = json.loads((a["text"] / "logs" / "render_stats.json").read_text(encoding="utf-8"))[
        "stats"
    ]
    assert stats["title_case_excluded"] == 1, "위키문헌 판결 제목 한 건(법령 제목은 문서로 냄)"


def test_121_raw_rows_flags_and_by_glob(r121):
    _out, a = r121
    rows = {r["path"].rsplit("/", 1)[1]: r for r in _raw_rows(a["raw"])}
    assert rows["SL01-05-00.json"]["triage"]["exclude_reason"] == "register_only"
    assert rows["WL01-00-01.json"]["triage"]["flags"] == ["parse_error"]
    assert (
        rows["SL01-00-00.json"]["origin"]["split"] == "train"
        and rows["WL01-00-00.json"]["origin"]["split"] == "val"
    )
    smp = G.measures(a["raw"])["ingest.sample"]
    assert (
        list(smp["by_glob"].values()) == [2, 2]
        and smp["files_sampled"] == 4
        and smp["rows_per_file"] == 6
    )


def test_121_is_deterministic_and_resumable(tmp, r121):
    _o, a = r121
    r2, out2 = _run(tmp, KEY_121, "rows:6", tag="b")
    assert r2.returncode == 0
    a2 = _arts(out2, KEY_121)
    assert {k: G.manifest(v)["content_id"] for k, v in a.items()} == {
        k: G.manifest(v)["content_id"] for k, v in a2.items()
    }
    # 일부러 죽였다 재개 — text 청크 하나 뒤 멈춤, 같은 명령 다시 → 같은 content_id
    r3, out3 = _run(tmp, KEY_121, "rows:6", tag="c", extra=("--stop-after-chunks", "1"))
    assert r3.returncode != 0 and "일부러 멈춤" in r3.stdout + r3.stderr
    r4, _ = _run(tmp, KEY_121, "rows:6", tag="c")
    assert r4.returncode == 0 and "재개" in r4.stdout
    a3 = _arts(out3, KEY_121)
    assert {k: G.manifest(v)["content_id"] for k, v in a.items()} == {
        k: G.manifest(v)["content_id"] for k, v in a3.items()
    }


def test_121_full_run_is_locked(tmp):
    r, out = _run(tmp, KEY_121, None, tag="lock")
    assert r.returncode == 2 and "full_run_not_approved" in r.stdout + r.stderr
    assert not G.find_artifacts(out)


def test_121_shape_outside_table_stops_even_when_not_picked(tmp):
    c = tmp / "corpus_badshape"
    MK.build(c, KEY_121)
    MK.jd(c / MK.AIHUB / "TS_01_구어체_SL01" / "SL09-00-00.json", {"unexpected": [1, 2]})
    r, _out = _run(tmp, KEY_121, "files:1,rows:2", tag="bad", corpus=c)
    assert r.returncode == 2, r.stdout[-1500:]
    assert (
        "input_schema_mismatch" in r.stdout + r.stderr and "SL09-00-00.json" in r.stdout + r.stderr
    )


# ═══════════════════ peS2o·구텐베르크 — array_text ═══════════════════
def test_pes2o_leaf_id_keys_and_blank_row(tmp):
    r, out = _run(tmp, "aihub_pes2o", "rows:4")
    assert r.returncode == 0, r.stdout[-2000:]
    a = _arts(out, "aihub_pes2o")
    docs = _docs(a["text"])
    assert len(docs) == 3 * 4 - 1, "p1.json 셋째 행은 공백뿐 — 문서 없음"
    d = docs[0]
    assert d["id"] == "aihub_pes2o:1000:s2ag/train"
    assert (
        d["metadata"]["src"]["id"] == "1000"
        and d["metadata"]["src"]["source"] == "s2ag/train"
        and "metadata.id" not in d["metadata"]["src"]
    )
    assert d["text"] == "Paper 0 text.\n\nSecond."
    led = G.measures(a["text"])["ingest.ledger"]
    assert led["records_without_output"] == 1 and led["records_read"] == 12


def test_gutenberg_id_overlap_suffix_in_source_order_and_bom_kept(tmp):
    r, out = _run(tmp, "aihub_gutenberg", "rows:4")
    assert r.returncode == 0, r.stdout[-2000:]
    a = _arts(out, "aihub_gutenberg")
    docs = {d["id"]: d for d in _docs(a["text"])}
    assert sorted(docs) == sorted(
        f"aihub_gutenberg:{x}" for x in ("1-0", "1-0:2", "1-0:3", "2-0", "4-0")
    )
    assert (
        docs["aihub_gutenberg:1-0"]["text"] == "﻿Book A"
        and docs["aihub_gutenberg:1-0:2"]["text"] == "Book A again"
    )
    assert docs["aihub_gutenberg:1-0:3"]["text"] == "Book D", "둘째 파일의 겹친 id = 셋째"
    assert G.measures(a["text"])["ingest.doc_id_collisions_resolved"] == 2


# ═══════════════════ 구매도서 — paragraph_sentences ═══════════════════
def test_books_unscramble_duplicate_goes_to_ledger(tmp):
    r, out = _run(tmp, "aihub_books", "rows:3")
    assert r.returncode == 0, r.stdout[-2000:]
    a = _arts(out, "aihub_books")
    docs = {d["id"]: d for d in _docs(a["text"])}
    assert "aihub_books:numbered:BOOK_320.2:320" not in docs, (
        "unscramble 에 같은 글이 있는 번호 묶음 문단"
    )
    assert "aihub_books:unscramble:BOOK_320.2:320" in docs
    assert docs["aihub_books:numbered:BOOK_320.1:327"]["text"] == "가나다. 라마바.", (
        "문장 original_text 를 공백 하나로 이음"
    )
    assert docs["aihub_books:numbered:BOOK_320.1:327"]["metadata"]["src"]["kdc"] == "327"
    assert len(docs) == 2 + 3 + 3
    led = G.measures(a["text"])["ingest.ledger"]
    assert (
        led["records_excluded"]["duplicate_record"] == 1
        and led["records_emitted"] == 8
        and led["records_read"] == 9
    )
    smp = G.measures(a["raw"])["ingest.sample"]
    assert smp["records_in_sampled_files"] == 12 and smp["records_unread"] == 3


# ═══════════════════ register_files — RLHF·114 ═══════════════════
def test_rlhf_register_only_and_per_glob_sample(tmp):
    r, out = _run(tmp, "aihub_rlhf", "files:1")
    assert r.returncode == 0, r.stdout[-2000:]
    a = G.find_artifacts(out)
    assert set(a) == {"aihub-rlhf-raw"}, "register_files 는 raw 만 — text·qa 산출물 없음"
    raw = G.one(a, "aihub-rlhf-raw")
    smp = G.measures(raw)["ingest.sample"]
    assert len(smp["by_glob"]) == 6 and set(smp["by_glob"].values()) == {1}, (
        "glob 마다 따로 1개(층화)"
    )
    rows = _raw_rows(raw)
    assert len(rows) == 6 and all(r["triage"]["exclude_reason"] == "register_only" for r in rows)
    led = G.measures(raw)["ingest.ledger"]
    assert (
        led["records_excluded"]["register_only"] == led["records_read"]
        and led["records_emitted"] == 0
    )


def test_114_out_of_scope_all(tmp):
    r, out = _run(tmp, "aihub_114", "files:2")
    assert r.returncode == 0, r.stdout[-2000:]
    raw = G.one(G.find_artifacts(out), "aihub-114-raw")
    assert {r["triage"]["exclude_reason"] for r in _raw_rows(raw)} == {"out_of_scope"}
    assert G.measures(raw)["ingest.ledger"]["records_excluded"]["out_of_scope"] == 2


def test_register_files_needs_a_register_only_value():
    from pmodel_ingest.checks import precheck

    raw = {
        "source": "aihub_x",
        "adapter": "register_files",
        "inputs": ["*.json"],
        "id_fields": [],
        "rights": {"store": "allow"},
    }
    _p, fail, _i = precheck(
        raw,
        Path("/nonexistent"),
        Path("/nonexistent/out"),
        source_review={"source": "aihub_x", "pending_human_decision": False, "basis": []},
        create_output=False,
    )
    assert any(f.error == "param_not_applicable" and "register_files" in f.message for f in fail)
    _p, fail2, _i = precheck(
        {**raw, "register_only": True},
        Path("/nonexistent"),
        Path("/nonexistent/out"),
        source_review={"source": "aihub_x", "pending_human_decision": False, "basis": []},
        create_output=False,
    )
    assert not any(
        "register_files" in f.message and f.error == "param_not_applicable" for f in fail2
    )


def test_augmentation_param_rules():
    from pmodel_ingest.checks import precheck

    sr = {"source": "aihub_x", "pending_human_decision": False, "basis": []}
    base = {
        "source": "aihub_x",
        "adapter": "json_records",
        "inputs": ["*.json"],
        "id_fields": [{"doc_kind": "d", "field": "a", "nullable": False}],
        "rights": {"store": "allow"},
    }
    p, fail, _ = precheck(
        {**base, "augmentation_types_allowed": ["typeC"]},
        Path("/nonexistent"),
        Path("/x/out"),
        source_review=sr,
        create_output=False,
    )
    assert p is None and fail[0].error == "param_invalid", (
        "원천 밖 값은 거부(오타 한 글자로 원천 전체가 조용히 빠지지 않게)"
    )
    _p, fail2, _ = precheck(
        {**base, "adapter": "replay", "augmentation_types_allowed": ["None"]},
        Path("/nonexistent"),
        Path("/x/out"),
        source_review=sr,
        create_output=False,
    )
    assert any(
        f.error == "param_not_applicable" and "augmentation_types_allowed" in f.message
        for f in fail2
    )
    from pmodel_ingest.params import RegisterParams

    assert "augmentation_types_allowed" not in RegisterParams.model_validate(base).hashed(), (
        "기본값(null)이면 params 해시에서 빠짐(§20.3)"
    )
    assert RegisterParams.model_validate({**base, "augmentation_types_allowed": ["None"]}).hashed()[
        "augmentation_types_allowed"
    ] == ["None"]


# ═══════════════════ 머리 훑기 ═══════════════════
def test_head_shape_reads_only_the_head(tmp):
    from pmodel_ingest.adapters import jsonrec as J

    big = [{"text": "가" * 300_000, "nw": 1, "meta": {"id": "1"}}] + [
        {"text": "x", "nw": 1, "meta": {"id": str(i)}} for i in range(3)
    ]
    p = tmp / "head_big.json"
    MK.jd(p, big, bom=True)
    assert J.head_shape(p) == {"shape": "array_text", "err": None}, (
        "첫 레코드가 64KB 보다 커도 버퍼를 키워 읽음 · BOM"
    )
    q = tmp / "head_obj.json"
    MK.jd(q, {"dataset_info": {"a": 1}, "data_info": [{"contents": "x", "k": 1}]})
    assert J.head_shape(q)["shape"] == "info_list_contents"
    z = tmp / "head_para.json"
    MK.jd(z, {"chunk_number": 1, "paragraphs": [MK.para("P.1", "1", ["가."])]})
    assert J.head_shape(z)["shape"] == "paragraph_sentences"
    w = tmp / "head_bad.json"
    MK.jd(w, {"x": [1]})
    assert J.head_shape(w) == {"shape": None, "err": None}
    (tmp / "head_broken.json").write_text("[{", encoding="utf-8")
    assert J.head_shape(tmp / "head_broken.json")["err"] is not None


# ═══════════════════ 음성 대조 — 제품 사본을 망가뜨리면 독립 재집계가 걸린다 ═══════════════════
def _mutated_src(tmp: Path, name: str, rel: str, old: str, new: str) -> Path:
    root = tmp / f"mut_{name}"
    dst = root / "tools" / "ingest" / "src"
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(G.TOOL / "src", dst, ignore=shutil.ignore_patterns("__pycache__"))
    f = dst / "pmodel_ingest" / rel
    s = f.read_text(encoding="utf-8")
    assert old in s, f"{rel} 에 {old!r} 가 없음 — 음성 대조의 자리가 바뀜"
    f.write_text(s.replace(old, new, 1), encoding="utf-8")
    return dst


@pytest.mark.parametrize(
    ("name", "key", "sample", "rel", "old", "new"),
    [
        (
            "join",
            "aihub_books",
            "rows:3",
            "adapters/jsonrec.py",
            'return " ".join(parts) if parts else None',
            'return "".join(parts) if parts else None',
        ),
        (
            "title",
            KEY_121,
            "rows:6",
            "adapters/jsonrec.py",
            'TITLE_CASE = re.compile(r"^\\d{2,4}[가-힣]{1,3}\\d+$")',
            'TITLE_CASE = re.compile(r"^$")',
        ),
        ("dedup", "aihub_books", "rows:3", "jsonflow.py", "if t in uns:", "if False:"),
    ],
)
def test_mutated_product_is_caught_by_the_independent_recount(
    tmp, name, key, sample, rel, old, new
):
    src = _mutated_src(tmp, name, rel, old, new)
    r, _out = _run(tmp, key, sample, tag=f"mut_{name}", corpus=tmp / f"corpus_mut_{name}", src=src)
    assert r.returncode == 1, f"망가뜨린 제품이 통과함({name})\n{r.stdout[-1500:]}"
    assert "postcheck" in r.stdout + r.stderr
