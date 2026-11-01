# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001 — 한글 문장
"""ingest 계약 판 16 묶음 B(ingest.md §19 — json_qa_records·dialogue_records·mrc_paragraphs) 구현자(tool-builder)의 최소 자기 시험.

합성 fixture 로 열 원천을 끝까지(진짜 `recipes/police` + `--sample …`) + 결정성 두 번 + 재개 + 잠금 + 핵심 대응 + 음성 대조(독립 재집계가 걸림).
(D2-0277 로 묶음 B run·식별 경로·review 가 진짜 레시피에 들어옴 — 레시피 복사본 생성기는 걷었고, config 값을 바꾸는 시험만 `recipes/police` 의 일반 사본을 씀)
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


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, HERE / "fixtures" / "v16_dev" / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = _load("make_v16", "make_v16.py")

SAMPLE = {
    "aihub_civil": "files:6",
    "aihub_mrc151": "rows:2",
    "aihub_rag": "rows:1",
    "aihub_tech_multisession": "files:2",
    "aihub_assembly": "files:2",
    "aihub_civil_complaint": "rows:1",
    "aihub_summary_report": "files:2",
    "aihub_knowledge_dialog": "files:1",
    "aihub_empathy_dialog": "files:1",
    "aihub_national_archives": "files:1",
}


def _jl(art: Path, sub: str) -> list[dict]:
    out: list[dict] = []
    for f in sorted((art / sub).glob("*.jsonl.zst")):
        with open(f, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh).read().decode("utf-8")
        out += [json.loads(x) for x in raw.split("\n") if x.strip()]
    return out


@pytest.fixture(scope="module")
def tmp(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("v16")


def _copy_recipe(dst: Path) -> Path:
    """recipes/police 의 일반 사본(config.local.yaml·pilots·ledger 는 뺌) — config 값을 바꿔 보는 시험용."""
    shutil.copytree(
        G.ROOT / "recipes" / "police",
        dst,
        ignore=shutil.ignore_patterns("config.local.yaml", "pilots", "ledger", "__pycache__"),
    )
    return dst


@pytest.fixture(scope="module")
def recipe() -> Path:
    return G.ROOT / "recipes" / "police"


def _run(
    tmp: Path,
    recipe: Path,
    key: str,
    sample: str | None,
    *,
    tag: str = "a",
    corpus: Path | None = None,
    extra: tuple[str, ...] = (),
    src: Path | None = None,
):
    corpus = corpus or (tmp / "corpus")
    MK.build(corpus, key)
    out = tmp / f"out_{key}_{tag}"
    args = ["--recipe", str(recipe), "--out", str(out), "--source", key]
    if sample:
        args += ["--sample", sample]
    r = G.run_register(
        corpus, out, tmp / f"work_{key}_{tag}", recipe=recipe, args=args, extra=extra, src=src
    )
    return r, out


def _arts(out: Path, key: str) -> dict[str, Path]:
    a = G.find_artifacts(out)
    stem = key.replace("_", "-")
    return {k: G.one(a, f"{stem}-{k}") for k in ("raw", "text", "qa") if f"{stem}-{k}" in a}


_cache: dict[str, tuple] = {}


def _result(tmp: Path, recipe: Path, key: str):
    if key not in _cache:
        r, out = _run(tmp, recipe, key, SAMPLE[key])
        assert r.returncode == 0, f"{key}: {r.returncode}\n{r.stdout[-2500:]}\n{r.stderr[-1500:]}"
        a = _arts(out, key)
        raw_rows = _jl(a["raw"], "index")
        picked = {
            x["path"].rsplit("/", 1)[1]
            for x in raw_rows
            if (x.get("origin") or {}).get("subtype") == "record"
        }
        _cache[key] = (out, a, raw_rows, picked)
    return _cache[key]


def _fileop(raw_rows: list[dict]) -> dict[str, dict]:
    return {
        x["path"].rsplit("/", 1)[1]: x
        for x in raw_rows
        if (x.get("origin") or {}).get("subtype") == "record"
    }


# ═══════════════════ 열 원천이 끝까지(독립 재집계 postcheck 통과) ═══════════════════
@pytest.mark.parametrize("key", MK.SOURCES)
def test_each_source_runs_end_to_end(tmp, recipe, key):
    _out, a, _rows, picked = _result(tmp, recipe, key)
    assert {"raw", "text", "qa"} <= set(a) and picked
    m = G.measures(a["qa"])
    assert m["ingest.qa_records"] == len(_jl(a["qa"], "records"))
    led = m["ingest.ledger"]
    assert led["records_read"] >= 1


# ═══════════════════ 민사 ═══════════════════
def test_civil_documents_variants_and_flags(tmp, recipe):
    _out, a, rows, picked = _result(tmp, recipe, "aihub_civil")
    recs = {r["metadata"]["src_item_id"]: r for r in _jl(a["qa"], "records")}
    docs = {d["id"]: d for d in _jl(a["text"], "documents")}
    ok = {n[:-5] for n in picked if n != "민사법_유권해석_질의응답_6.json"}
    assert set(recs) == ok, "형식 밖(doc_class 9) 한 파일만 빠짐"
    led = G.measures(a["qa"])["ingest.ledger"]
    assert led["records_excluded"]["parse_error"] == (
        1 if "민사법_유권해석_질의응답_6.json" in picked else 0
    )
    for r in recs.values():  # 모든 지문 참조는 낸 문서를 가리키고 문서는 qa_context · 방언 raw
        dr = r["doc_ref"]
        assert (dr is None) == (r["prompt"]["context_mode"] == "none")
        if dr:
            assert (
                dr["doc_id"] in docs and docs[dr["doc_id"]]["metadata"]["doc_role"] == "qa_context"
            )
            assert docs[dr["doc_id"]]["metadata"]["render"]["dialect"] == "raw"
    if (
        "민사법_판결문_요약_3" in recs and "민사법_판결문_질의응답_1" in recs
    ):  # 같은 키 다른 본문 → 둘째 변형 :2
        assert (
            recs["민사법_판결문_요약_3"]["doc_ref"]["doc_id"]
            != recs["민사법_판결문_질의응답_1"]["doc_ref"]["doc_id"]
        )
        assert {d for d in docs if d.startswith("aihub_civil:D1")} == {
            "aihub_civil:D1",
            "aihub_civil:D1:2",
        }
    if (
        "민사법_판결문_질의응답_1" in recs and "민사법_판결문_질의응답_2" in recs
    ):  # 같은 본문 → 한 벌
        assert (
            recs["민사법_판결문_질의응답_1"]["doc_ref"]["doc_id"]
            == recs["민사법_판결문_질의응답_2"]["doc_ref"]["doc_id"]
        )
    if "민사법_법령_질의응답_4" in recs:  # doc_id 없는 법령 파일: 법령 이름이 키, 글 하나
        assert (
            recs["민사법_법령_질의응답_4"]["doc_ref"]["doc_id"] == "aihub_civil:법령A"
            and docs["aihub_civil:법령A"]["text"] == "조문 글 하나."
        )
    if "민사법_심결례_질의응답_5" in recs:
        r5 = recs["민사법_심결례_질의응답_5"]
        assert (
            r5["doc_ref"] is None
            and "answer_missing" in r5["triage"]["flags"]
            and r5["metadata"]["subset"] == "decision_qa"
        )
    if "민사법_판결문_요약_3" in recs:
        r3 = recs["민사법_판결문_요약_3"]
        assert (
            r3["kind"] == "summary"
            and r3["prompt"]["question"] is None
            and r3["answer"]["text"] == "요약 3"
        )
    assert all(
        r["metadata"]["origin_parts"]["answer"] == "human"
        or r["metadata"]["origin_parts"]["answer"] is None
        for r in recs.values()
    )


# ═══════════════════ 151 기계독해 ═══════════════════
def test_mrc151_rows_and_spans(tmp, recipe):
    _out, a, _rows, _picked = _result(tmp, recipe, "aihub_mrc151")
    recs = _jl(a["qa"], "records")
    docs = {d["id"]: d for d in _jl(a["text"], "documents")}
    ids = sorted(r["metadata"]["src"]["question_id"] for r in recs)
    assert ids == ["Q1", "Q2", "Q9", "QT1"], "TL 은 data[] 앞 2개, VL 은 1개(행 단위 표본 rows:2)"
    span = next(r for r in recs if r["metadata"]["src"]["question_id"] == "Q1")
    d = docs[span["doc_ref"]["doc_id"]]
    sp = span["answer"]["spans"][0]
    assert d["text"][sp["start"] : sp["end"]] == "38" and span["kind"] == "span"
    assert {r["metadata"]["src_split"] for r in recs} == {"train", "val"}
    assert all(d["metadata"]["doc_kind"] == "mrc151_context" for d in docs.values())
    tq = next(
        r for r in recs if r["metadata"]["src"]["question_id"] == "QT1"
    )  # 표 문항(§4.5 ⑥): 답 구간이 context + 표 HTML 기준이라 표 칸 글자에 닿아야 함
    sp = tq["answer"]["spans"][0]
    assert (
        tq["triage"]["flags"] == []
        and docs[tq["doc_ref"]["doc_id"]]["text"][sp["start"] : sp["end"]] == "79,572"
    )


# ═══════════════════ RAG 청크 ═══════════════════
def test_rag_chunks_subsets_and_without_items(tmp, recipe):
    _out, a, _rows, _picked = _result(tmp, recipe, "aihub_rag")
    recs = _jl(a["qa"], "records")
    docs = _jl(a["text"], "documents")
    assert len(recs) == 12 and len(docs) == 3, (
        "행 단위 표본 rows:1 — 구어체 R1(청크 3: QA 넷·넷·없음)·문어체 R3(청크 1)"
    )
    assert {r["metadata"]["subset"] for r in recs} == {"spoken", "written"}
    assert sorted(r["metadata"]["src_item_id"] for r in recs)[0] == "R1:0:1"
    assert all(
        r["prompt"]["context_mode"] == "embedded"
        and r["metadata"]["origin_method"] == "llm_assisted"
        for r in recs
    )
    tm = G.measures(a["text"])
    assert (
        tm["ingest.embedded_contexts_without_items"] == 1
        and tm["ingest.embedded_context_occurrences"] == 3
    )
    assert all(
        d["metadata"]["doc_kind"] == "rag_chunk" and d["metadata"]["doc_role"] == "qa_context"
        for d in docs
    )


# ═══════════════════ 기술과학 멀티세션 ═══════════════════
def test_tech_dialogue_roles_and_shared_reference(tmp, recipe):
    _out, a, _rows, picked = _result(tmp, recipe, "aihub_tech_multisession")
    recs = {r["metadata"]["src_item_id"]: r for r in _jl(a["qa"], "records")}
    docs = {d["id"]: d for d in _jl(a["text"], "documents")}
    assert set(recs) == {n[:-5] for n in picked}
    for r in recs.values():
        assert r["kind"] == "dialogue" and r["doc_ref"] is None
        ids = [rf["doc_id"] for m in r["dialogue"]["messages"] for rf in m["refs"] if rf["doc_id"]]
        assert (r["prompt"]["context_mode"] == "embedded") == bool(ids) and all(
            i in docs for i in ids
        )
        assert [m["role"] for m in r["dialogue"]["messages"]][:2] == ["user", "assistant"]
    if "TECH-001" in recs:
        assert [m["role"] for m in recs["TECH-001"]["dialogue"]["messages"]] == [
            "user",
            "assistant",
            "other",
        ], "표 밖 화자 = other"
    assert (
        all(d["metadata"]["doc_kind"] == "tech_reference_doc" for d in docs.values())
        and len(docs) <= 1
    ), "같은 참조 문서는 한 벌"
    if docs:
        assert next(iter(docs.values()))["text"].startswith("참조 문서\n첫째 문장.")


# ═══════════════════ 회의록 ═══════════════════
def test_assembly_meta_files_are_register_only(tmp, recipe):
    _out, a, rows, picked = _result(tmp, recipe, "aihub_assembly")
    fo = _fileop(rows)
    meta = [n for n in picked if n.startswith("SLAB_")]
    assert meta and all(fo[n]["triage"]["exclude_reason"] == "register_only" for n in meta)
    recs = _jl(a["qa"], "records")
    assert {r["metadata"]["src_item_id"] for r in recs} == {
        n[:-5] for n in picked if n.startswith("LAB_")
    }
    by_glob = G.measures(a["raw"])["ingest.sample"]["by_glob"]
    assert sorted(by_glob.values()) == [2, 2]
    labs = [n for n in picked if n.startswith("LAB_")]
    assert G.measures(a["text"])["ingest.unrendered_source_chars"] == {
        "context_learn": 2 * len(labs),
        "context_summary": 2 * len(labs),
    }, "범위 밖 글은 src 로 안 옮기고 글자 수만 셈"
    r = recs[0]
    assert (
        r["group_id"].startswith("aihub_assembly:conf:")
        and "question.tag" in r["metadata"]["src"]
        and "answer.tag" in r["metadata"]["src"]
    )
    assert r["metadata"]["src"]["id"] and "context_summary" not in r["metadata"]["src"]


# ═══════════════════ 민원 상담 ═══════════════════
def test_complaint_one_consult_document_and_normalization(tmp, recipe):
    _out, a, _rows, _picked = _result(tmp, recipe, "aihub_civil_complaint")
    recs = {r["kind"]: r for r in _jl(a["qa"], "records")}
    docs = _jl(a["text"], "documents")
    assert set(recs) == {"label", "summary", "free"} and len(docs) == 1, (
        "세 파일이 같은 상담 한 벌을 가리킴"
    )
    d = docs[0]
    assert (
        d["id"] == "aihub_civil_complaint:A:s1"
        and "_x000D_" not in d["text"]
        and "<NAME>" in d["text"]
        and "<NANE>" not in d["text"]
    )
    assert d["text"] == "상담 본문 <NAME> 입니다.\n둘째 줄\n셋째 줄", (
        "CR+LF 한 쌍은 줄바꿈 하나, 단독 _x000D_ 도 줄바꿈 하나(빈 줄이 끼지 않음)"
    )
    assert {r["doc_ref"]["doc_id"] for r in recs.values()} == {d["id"]}
    lab = recs["label"]
    assert all("output_prefix_unmet" not in r["triage"]["flags"] for r in recs.values()), (
        "따옴표가 든 민원 지시는 접두 지시가 아님"
    )
    assert (
        lab["answer"]["labels"] == [{"field": "민원분류", "value": "교통"}]
        and lab["metadata"]["src_item_id"] == "A:s1:i1"
    )
    assert lab["triage"]["flags"] == [], "분류 대상이 문서면 질문이 없어도 prompt_missing 이 아님"
    rs = json.loads((a["text"] / "logs" / "render_stats.json").read_text(encoding="utf-8"))["stats"]
    assert rs.get("x000d_replaced") and rs.get("tag_typo:NANE")


# ═══════════════════ 요약·레포트 ═══════════════════
def test_summary_report_three_subsets(tmp, recipe):
    _out, a, _rows, picked = _result(tmp, recipe, "aihub_summary_report")
    recs = _jl(a["qa"], "records")
    docs = {d["metadata"]["src"]["passage_id"]: d for d in _jl(a["text"], "documents")}
    fo = {"REPORT-a-00001.json": 2, "REPORT-a-00002.json": 1, "REPORT-a-00003.json": 2}
    assert len(recs) == sum(fo[n] for n in picked)
    assert all(r["kind"] == "summary" and r["answer"]["text"] for r in recs)
    assert {r["metadata"]["subset"] for r in recs} <= {"summary1", "summary2", "summary3"}
    assert all(
        r["prompt"]["instruction"] is None and r["prompt"]["question"] is None for r in recs
    ), "원천에 지시 글이 없음 — 지어 넣지 않음(D2-0277 ②)"
    for r in recs:  # 지문이 풀린 요약은 질문·지시 없어도 됨(prompt_missing 아님), 지문(passage)이 없는 파일의 요약은 지문 없는 요약 — instruction_only + prompt_missing
        has_doc = r["doc_ref"] is not None
        assert has_doc == (r["metadata"]["src"]["passage_id"] != "RP3")
        assert r["triage"]["flags"] == ([] if has_doc else ["instruction_only", "prompt_missing"])
        if has_doc:
            assert r["doc_ref"]["doc_id"] == docs[r["metadata"]["src"]["passage_id"]]["id"]
    assert "RP3" not in docs


# ═══════════════════ 대화 둘 ═══════════════════
def test_knowledge_dialog_reference_text_and_roles(tmp, recipe):
    _out, a, _rows, picked = _result(tmp, recipe, "aihub_knowledge_dialog")
    recs = {r["metadata"]["src_item_id"]: r for r in _jl(a["qa"], "records")}
    assert len(recs) == len(picked)
    for r in recs.values():
        assert (
            r["kind"] == "dialogue"
            and r["doc_ref"] is None
            and r["prompt"]["context_mode"] == "none"
        )
        assert [m["role"] for m in r["dialogue"]["messages"]][:2] == ["user", "assistant"]
    if "BK1" in recs:
        m = recs["BK1"]["dialogue"]["messages"]
        assert m[1]["refs"][0]["text"] == "참조 글" and m[1]["refs"][0]["doc_id"] is None, (
            "참조문은 기록 안 필드"
        )
        assert recs["BK1"]["metadata"]["src"]["reference_dates"] == {"BK1.2": "2022-06-09"}, (
            "엑셀 일련번호 44721 = 2022-06-09(1899-12-30 + 44721일)"
        )
        assert m[2]["role"] == "user"
    assert _jl(a["text"], "documents") == [], "참조문은 문서로 내지 않음 — text 산출물은 빈 산출물"


def test_knowledge_reference_text_excluded_by_config(tmp, recipe):
    rec2 = _copy_recipe(tmp / "recipe_ex")
    for cfg in [
        rec2 / "config.yaml",
        *sorted((rec2 / "config").glob("*.yaml")),
    ]:  # 설정 파일을 나눈 뒤에도(config/*.yaml) 그 키가 있는 파일을 찾아 바꿈
        t = cfg.read_text(encoding="utf-8")
        if "knowledge_dialog_reference_text: include" in t:
            cfg.write_text(
                t.replace(
                    "knowledge_dialog_reference_text: include",
                    "knowledge_dialog_reference_text: exclude_until_rights_confirmed",
                    1,
                ),
                encoding="utf-8",
            )
            break
    else:
        pytest.fail("knowledge_dialog_reference_text: include 를 못 찾음")
    r, out = _run(
        tmp, rec2, "aihub_knowledge_dialog", SAMPLE["aihub_knowledge_dialog"], tag="refex"
    )
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-800:]
    a = _arts(out, "aihub_knowledge_dialog")
    msgs = [m for x in _jl(a["qa"], "records") for m in x["dialogue"]["messages"]]
    assert all(m["refs"] == [] for m in msgs), "제외 값이면 참조문을 싣지 않음"
    _o, a0, _r, picked = _result(
        tmp, recipe, "aihub_knowledge_dialog"
    )  # 포함 판과 기록 id 는 같고 참조만 다름
    assert {x["id"] for x in _jl(a["qa"], "records")} == {x["id"] for x in _jl(a0["qa"], "records")}


def test_empathy_dialog_unmapped_role_is_other(tmp, recipe):
    _out, a, _rows, picked = _result(tmp, recipe, "aihub_empathy_dialog")
    recs = {r["metadata"]["src_item_id"]: r for r in _jl(a["qa"], "records")}
    assert len(recs) == len(picked)
    if "BE2" in recs:
        assert [m["role"] for m in recs["BE2"]["dialogue"]["messages"]] == ["user", "other"]
    if "BE1" in recs:
        assert [m["role"] for m in recs["BE1"]["dialogue"]["messages"]] == ["user", "assistant"]


# ═══════════════════ 국가기록물 ═══════════════════
def test_archives_three_kinds_and_draft_register_only(tmp, recipe):
    _out, a, rows, picked = _result(tmp, recipe, "aihub_national_archives")
    fo = _fileop(rows)
    draft = [n for n in picked if n.endswith(".txt")]
    assert draft and all(fo[n]["triage"]["exclude_reason"] == "out_of_scope" for n in draft), (
        "초안 txt = 하위 harmful_draft, 등록만"
    )
    recs = _jl(a["qa"], "records")
    docs = _jl(a["text"], "documents")
    kinds = {d["metadata"]["doc_kind"]: d["metadata"]["doc_role"] for d in docs}
    assert set(kinds) <= {"archive_document", "archive_qa_context"}
    if "archive_document" in kinds:
        assert kinds["archive_document"] == "corpus"
    by_glob = G.measures(a["raw"])["ingest.sample"]["by_glob"]
    assert len(by_glob) == 5 and all(v >= 1 for v in by_glob.values()), "다섯 glob 마다 하나씩"
    for r in recs:
        if r["metadata"]["subset"] == "harmful":
            src = r["metadata"]["src"]
            assert (
                r["kind"] == "prompt_only"
                and r["answer"]["labels"] == []
                and (src["level1_type"], src["level2_type"], src["persona"])
                == ("범죄", "절도", "[인물]")
            )
        elif r["metadata"]["src"].get("task") == "yes_no":
            assert r["kind"] in ("boolean", "free")
            if r["kind"] == "boolean":
                assert r["answer"]["polarity"] in ("yes", "no") and r["answer"]["label"]


def test_archives_polarity_unknown_falls_back_to_free(tmp, recipe):
    corpus = tmp / "corpus_arch_yn"
    MK.build(corpus, "aihub_national_archives")
    base = corpus / MK.ARCH
    (
        base / "training(의문사).json"
    ).unlink()  # 예/아니오 과제 파일만 남김(glob 마다 파일이 하나 이상이어야 함)
    out = tmp / "out_arch_yn"
    args = [
        "--recipe",
        str(recipe),
        "--out",
        str(out),
        "--source",
        "aihub_national_archives",
        "--sample",
        "files:1",
    ]
    r = G.run_register(corpus, out, tmp / "work_arch_yn", recipe=recipe, args=args)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-800:]
    a = _arts(out, "aihub_national_archives")
    yn = [x for x in _jl(a["qa"], "records") if x["metadata"]["src"].get("task") == "yes_no"]
    pol = {x["metadata"]["src"]["label_id"]: (x["kind"], x["answer"]["polarity"]) for x in yn}
    assert pol == {
        "L1": ("boolean", "yes"),
        "L2": ("boolean", "no"),
        "L3": ("free", None),
        "L5": ("boolean", "yes"),
        "L6": ("boolean", "yes"),
        "L7": ("boolean", "no"),
        "L8": ("boolean", "yes"),
        "L9": ("boolean", "no"),
    }, pol
    by = {x["metadata"]["src"]["label_id"]: x for x in yn}
    free = by["L3"]
    assert free["answer"]["text"] == "답변 : 글쎄요" and free["answer"]["label"] is None, (
        "극성을 못 정한 기록은 자유 서술로 싣고 원래 과제 이름을 src.task 에 남김"
    )
    # 접두 지시(D2-0277 ⑦): 답이 첫 따옴표 접두로 시작하지 않으면 표식 output_prefix_unmet(표시만 — 제외 아님)
    flagged = {lid for lid, x in by.items() if "output_prefix_unmet" in x["triage"]["flags"]}
    assert flagged == {"L7"} and by["L7"]["triage"]["exclude_reason"] is None
    assert G.measures(a["qa"])["ingest.qa_records"] == 9  # 예/아니오 여덟 + 유해질의 하나
    assert G.measures(a["qa"])["ingest.qa_flag_counts"].get("output_prefix_unmet") == 1
    assert {lid for lid, x in by.items() if "polarity_undetermined" in x["triage"]["flags"]} == {
        "L3"
    } and G.measures(a["qa"])["ingest.qa_flag_counts"].get("polarity_undetermined") == 1


# ═══════════════════ 결정성·재개·잠금 ═══════════════════
def test_determinism_and_resume(tmp, recipe):
    key = "aihub_rag"
    _o, a, _r, _p = _result(tmp, recipe, key)
    r2, out2 = _run(tmp, recipe, key, SAMPLE[key], tag="b")
    assert r2.returncode == 0
    a2 = _arts(out2, key)
    assert {k: G.manifest(v)["content_id"] for k, v in a.items()} == {
        k: G.manifest(v)["content_id"] for k, v in a2.items()
    }
    r3, out3 = _run(tmp, recipe, key, SAMPLE[key], tag="c", extra=("--stop-after-chunks", "1"))
    assert r3.returncode != 0 and "일부러 멈춤" in r3.stdout + r3.stderr
    r4, _ = _run(tmp, recipe, key, SAMPLE[key], tag="c")
    assert r4.returncode == 0 and "재개" in r4.stdout
    a3 = _arts(out3, key)
    assert {k: G.manifest(v)["content_id"] for k, v in a.items()} == {
        k: G.manifest(v)["content_id"] for k, v in a3.items()
    }


@pytest.mark.parametrize(
    "key", ["aihub_civil", "aihub_tech_multisession", "aihub_national_archives"]
)
def test_full_run_is_locked(tmp, recipe, key):
    r, out = _run(tmp, recipe, key, None, tag="lock")
    assert r.returncode == 2 and "full_run_not_approved" in r.stdout + r.stderr, r.stdout[-1500:]
    assert not G.find_artifacts(out)


def test_effectively_full_sample_is_refused(tmp, recipe):
    r, _out = _run(tmp, recipe, "aihub_civil", "files:7", tag="full")
    assert (
        r.returncode == 2
        and "full_run_not_approved" in r.stdout + r.stderr
        and "원천 전체를 읽음" in r.stdout + r.stderr
    ), r.stdout[-1200:]


def test_shape_outside_table_stops_even_when_not_picked(tmp, recipe):
    c = tmp / "corpus_badshape"
    MK.build(c, "aihub_civil")
    MK.jd(c / MK.CIVIL / "민사법_판결문_질의응답_99.json", {"unexpected": [1, 2]})
    r, _out = _run(tmp, recipe, "aihub_civil", "files:1", tag="bad", corpus=c)
    assert r.returncode == 2, r.stdout[-1500:]
    assert (
        "input_schema_mismatch" in r.stdout + r.stderr and "질의응답_99.json" in r.stdout + r.stderr
    )


# ═══════════════════ 음성 대조 — 제품 사본을 망가뜨리면 독립 재집계가 걸린다 ═══════════════════
def _broken_src(tmp: Path, name: str, rel: str, old: str, new: str) -> Path:
    dst = tmp / name
    if not dst.exists():
        shutil.copytree(G.TOOL / "src", dst, ignore=shutil.ignore_patterns("__pycache__"))
        p = dst / "pmodel_ingest" / rel
        s = p.read_text(encoding="utf-8")
        assert s.count(old) == 1, (rel, old)
        p.write_text(s.replace(old, new, 1), encoding="utf-8")
    return dst


def test_negative_wrong_role_mapping_is_caught(tmp, recipe):
    src = _broken_src(
        tmp,
        "src_role",
        "adapters/jsonqa.py",
        '"질문자": "user", "listener": "assistant"',
        '"질문자": "assistant", "listener": "assistant"',
    )
    r, _out = _run(
        tmp,
        recipe,
        "aihub_knowledge_dialog",
        SAMPLE["aihub_knowledge_dialog"],
        tag="neg_role",
        src=src,
    )
    assert r.returncode == 1 and "ingest.qa_item_closure" in r.stdout + r.stderr, (
        r.returncode,
        r.stdout[-1500:],
    )


def test_negative_dropped_normalization_is_caught(tmp, recipe):
    src = _broken_src(
        tmp,
        "src_norm",
        "adapters/jsonqa.py",
        'text = text.replace("_x000D_\\n", "\\n").replace("_x000D_", "\\n")',
        "text = text",
    )
    r, _out = _run(
        tmp,
        recipe,
        "aihub_civil_complaint",
        SAMPLE["aihub_civil_complaint"],
        tag="neg_norm",
        src=src,
    )
    assert r.returncode == 1 and "ingest.doc_id_rule" in r.stdout + r.stderr, (
        r.returncode,
        r.stdout[-1500:],
    )


# ═══════════════════ 순수 함수 — 지문 단위가 있고 문항이 없는 경우(measure embedded_contexts_without_items) ═══════════════════
def _ctx(shape: str, **kw):
    from pmodel_ingest.adapters import jsonqa as qa_mod

    return qa_mod, qa_mod.Ctx(
        source="s",
        shape=shape,
        rel="a/b.json",
        pos=1,
        split="none",
        origin_method="human",
        origin_model=None,
        raw_id="r",
        raw_sha="x",
        fctx=kw,
    )


def test_builders_count_context_without_items():
    qa_mod, c = _ctx("archive_qa", mode="wh")
    b = qa_mod.build(c, MK.arch_row("c", "s", "지문", []))
    assert b.recs == [] and b.docs == [] and b.notes["context_without_items"] == 1
    qa_mod, c = _ctx("chunk_qa")
    b = qa_mod.build(c, MK.rag_doc("R", [("0", "지문", 0), ("1", "   ", 0), ("2", "지문 둘", 2)]))
    assert len(b.recs) == 2 and len(b.docs) == 1 and b.notes["context_without_items"] == 1, (
        "공백 지문 단위는 세지 않음"
    )


def test_builder_row_errors_are_row_errors():
    qa_mod, c = _ctx("instruction_sentences")
    for bad in (
        MK.civil("D", "9", "01(QA)", ["x"]),
        MK.civil("D", "1", "03", ["x"]),
        MK.civil("D", "1", "01(QA)", [1, 2]),
    ):
        with pytest.raises(qa_mod.RowErr):
            qa_mod.build(c, bad)
    qa_mod, c = _ctx("consultation_instructions")
    with pytest.raises(qa_mod.RowErr):
        qa_mod.build(
            c,
            {
                "consult": {"source": "A", "source_id": "1", "consulting_content": "x"},
                "tuning_type": "기타",
                "item": {"instruction_id": "1"},
            },
        )


def test_output_prefix_rule_and_polarity_lexicon():
    from pmodel_ingest import qa as Q
    from pmodel_ingest.adapters import jsonqa as QA

    one = ["답변은 '답변 : '으로 시작하게 해줘"]
    two = ["답변과 근거 앞에 각각 '정답 : ', '근거 : '이라고 붙여줘."]
    assert (
        Q.output_prefix_unmet(one, "답변 : 네") is False
        and Q.output_prefix_unmet(one, "  답변 : 네") is False
        and Q.output_prefix_unmet(one, "네") is True
    )
    assert (
        Q.output_prefix_unmet(two, "정답 : 그렇다\n근거 : 글") is False
        and Q.output_prefix_unmet(two, "그렇다") is True
    ), "첫 따옴표 접두만 대조(기준선 1,853/11,435)"
    assert (
        Q.output_prefix_unmet(["존댓말로 답해줘"], "무엇") is None
        and Q.output_prefix_unmet(["'요' 로 끝나게 말해줘", "'네' 또는 '아니요'로 답해줘"], "무엇")
        is None
    ), (
        "접두 단서(앞에·시작·맨 앞·각각)가 없는 글의 따옴표는 접두 조건이 아님"
        and Q.output_prefix_unmet([], None) is None
    )
    assert Q.output_prefix_unmet(one, None) is True
    for text, want in {
        "네. 그렇습니다": "yes",
        "예": "yes",
        "응. 맞아": "yes",
        "그렇다. 이유": "yes",
        "맞아요": "yes",
        "아니요. 다릅니다": "no",
        "아니다": "no",
        "아니야": "no",
        "그렇지 않습니다": "no",
        "그렇지는 못해요": "no",
        "아뇨": "no",
        "정답 : 그렇다.": "yes",
        "답변: 아니오.": "no",
        "글쎄요": None,
        "": None,
        "아닙니다": "no",
        "물론이죠": "yes",
        "틀리다": "no",
        "해당하지 않습니다": "no",
        "안 됩니다": "no",
    }.items():
        assert QA.polarity_of(text) == want, text
    assert (
        QA.polarity_of("답변 : 네", "답변 : ") == "yes"
        and QA.polarity_of("정답 : 아니오", "근거 : ") == "no"
    )


def test_negative_prefix_flag_dropped_is_caught(tmp, recipe):
    src = _broken_src(
        tmp,
        "src_pfx",
        "adapters/jsonqa.py",
        '        if unmet:\n            flags.add("output_prefix_unmet")\n',
        "",
    )
    corpus = tmp / "corpus_pfx"
    MK.build(corpus, "aihub_national_archives")
    (corpus / MK.ARCH / "training(의문사).json").unlink()
    out = tmp / "out_pfx"
    args = [
        "--recipe",
        str(recipe),
        "--out",
        str(out),
        "--source",
        "aihub_national_archives",
        "--sample",
        "files:1",
    ]
    r = G.run_register(corpus, out, tmp / "work_pfx", recipe=recipe, args=args, src=src)
    assert r.returncode == 1 and "qa_triage_recheck" in r.stdout + r.stderr, (
        r.returncode,
        r.stdout[-1500:],
    )


def test_summary_subset_rejects_both_filled_and_counts_both_empty_as_no_items():
    qa_mod, c = _ctx("report_summaries")
    with pytest.raises(qa_mod.RowErr):
        qa_mod.build(c, MK.report("D", "P", "지문", "하나", "둘", "셋"))
    b = qa_mod.build(
        c, MK.report("D", "P", "지문", None, None, None)
    )  # 요약이 하나도 없는 지문 = 기록·문서 없음, 지문 단위 「문항 없음」으로 셈
    assert b.recs == [] and b.docs == [] and b.notes["context_without_items"] == 1
    b = qa_mod.build(c, MK.report("D", "P", "지문", "하나", None, "셋"))
    assert [r["metadata"]["subset"] for r in b.recs] == ["summary1", "summary3"]


def test_unreadable_file_is_a_parse_error_not_a_schema_mismatch(tmp, recipe):
    c = tmp / "corpus_broken"
    MK.build(c, "aihub_civil")
    (c / MK.CIVIL / "민사법_판결문_질의응답_99.json").write_text(
        "{깨진 파일", encoding="utf-8"
    )  # 목록의 끝 파일 — precheck 머리 훑기가 읽지 못함
    r, out = _run(tmp, recipe, "aihub_civil", "files:6", tag="broken", corpus=c)
    assert r.returncode == 0 and "input_schema_mismatch" not in r.stdout + r.stderr, r.stdout[
        -1500:
    ]
    a = _arts(out, "aihub_civil")
    assert G.measures(a["qa"])["ingest.ledger"]["records_excluded"]["parse_error"] >= 1
