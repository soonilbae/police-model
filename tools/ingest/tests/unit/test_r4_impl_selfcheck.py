# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 제품은 시험 안에서 늦게 import
"""계약 판 12(docs/tools/ingest.md §17) 구현자(tool-builder) 자기 시험 — 최소한: 묶음 실패 분류·표식·글자 기준·id 모호함·본문 형 규칙·방언별 묶음 키.
계약 시험·음성 대조·실데이터는 test-engineer 의 몫(T31~T41)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1] / "src"))
sys.path.insert(0, str(_HERE.parent))

from pmodel_ingest import qaflow, register  # noqa: E402
from pmodel_ingest.adapters import hfdata as H  # noqa: E402
from pmodel_ingest.chunkerr import IdAmbiguous, InputReadError  # noqa: E402


def _jobs(tmp_path: Path, modes: list[str]) -> list[tuple[str, dict]]:
    d = tmp_path / "part" / "text"  # Partial 이 영수증과 청크 파일을 두는 자리
    d.mkdir(parents=True, exist_ok=True)
    return [
        (
            f"c{i:06d}",
            {
                "mode": m,
                "n": i,
                "out": str(d / f"c{i:06d}.jsonl.zst"),
                "file": {"rel": f"data/f{i}.parquet"},
                "start": 0,
                "stop": 5,
            },
        )
        for i, m in enumerate(modes)
    ]


def _env(workers: int) -> register.Env:
    return register.Env(
        corpus=Path("."),
        out=Path("."),
        raw_name="r",
        text_name="t",
        workers=workers,
        log=lambda *_: None,
    )


def _run(tmp_path: Path, modes: list[str], workers: int):
    import r4_helpers

    part = register.Partial(tmp_path / "part", "text")
    jobs = _jobs(tmp_path, modes)
    return (
        part,
        jobs,
        lambda p=part: register.run_text_chunks(jobs, p, _env(workers), fn=r4_helpers.chunk_fn),
    )


@pytest.mark.enable_socket  # workers=2 는 프로세스 풀의 로컬 소켓쌍을 만든다 — --disable-socket 아래에서도 이 시험만 허용(외부 연결 없음)
@pytest.mark.parametrize("workers", [1, 2])
def test_chunk_failure_cancels_unstarted_and_names_the_error(tmp_path, workers):
    part, jobs, go = _run(tmp_path, ["ok", "boom", "ok"], workers)
    with pytest.raises(register.IngestError) as ei:
        go()
    e = ei.value
    assert e.name == "internal_error" and e.exit_code == 1
    fc = e.extra["failed_chunk"]
    assert (
        fc["stage"] == "text"
        and fc["chunk"] == "c000001"
        and fc["file"] == "data/f1.parquet"
        and (fc["start"], fc["stop"]) == (0, 5)
    )
    assert fc["error"].startswith("RuntimeError")
    assert "traceback" in e.extra
    ch = e.extra["chunks"]
    assert (
        ch["total"] == 3
        and ch["reused"] == 0
        and ch["completed"] + ch["cancelled"] == 2
        and set(ch) == {"total", "reused", "completed", "cancelled"}
    )
    assert part.receipt_path("c000000").is_file()  # 끝난 묶음은 영수증이 있음
    if workers == 1:
        assert (
            ch["cancelled"] == 1 and not part.receipt_path("c000002").is_file()
        )  # 시작 안 한 묶음은 취소 — 영수증 없음
    # 재개: 고친 뒤 같은 명령 — 영수증 있는 묶음은 재사용
    import r4_helpers

    jobs2 = [
        (n, {**j, "mode": "ok"} if j["mode"] == "boom" else j) for n, j in jobs
    ]  # 실패했던 묶음만 고침 — 서명이 같은 끝난 묶음은 재사용
    part2 = register.Partial(tmp_path / "part", "text")
    got = register.run_text_chunks(jobs2, part2, _env(workers), fn=r4_helpers.chunk_fn)
    assert len(got) == 3 and "c000000" in part2.resumed


@pytest.mark.parametrize(
    ("mode", "name", "code"),
    [
        ("read", "input_read_failed", 1),
        ("enospc", "disk_full", 2),
        ("eacces", "output_not_writable", 2),
        ("amb", "record_id_ambiguous", 1),
    ],
)
def test_chunk_failure_names(tmp_path, mode, name, code):
    _part, _jobs_, go = _run(tmp_path, ["ok", mode], 1)
    with pytest.raises(register.IngestError) as ei:
        go()
    assert (ei.value.name, ei.value.exit_code) == (name, code)
    assert "traceback" not in ei.value.extra


def test_read_slice_wraps_reader_errors(tmp_path):
    bad = tmp_path / "x.parquet"
    bad.write_bytes(b"not a parquet")
    with pytest.raises(InputReadError):
        list(H.read_slice(bad, 0, None))
    js = tmp_path / "x.json"
    js.write_text("{깨진", encoding="utf-8")
    with pytest.raises(InputReadError):
        list(H.read_slice(js, 0, None))
    jl = tmp_path / "x.jsonl"
    jl.write_text('{"a": 1}\n{깨진\n[1]\n', encoding="utf-8")
    got = list(
        H.read_slice(jl, 0, None)
    )  # jsonl 한 줄의 오류는 레코드 하나의 BadRecord(파일 단위 아님)
    assert (
        got[0] == (1, {"a": 1})
        and isinstance(got[1][1], H.BadRecord)
        and isinstance(got[2][1], H.BadRecord)
    )


def test_body_hash_by_dialect():
    a, b = "# 제목 하나\n같은 본문", "# 다른 제목\n같은 본문"
    assert register.body_hash(a) == register.body_hash(b)  # md-v1: 첫 `# ` 줄(렌더 제목)은 뺌
    assert register.body_hash(a, "raw") != register.body_hash(b, "raw")  # raw: 전체 본문
    assert register.body_hash("a  b\nc", "raw") == register.body_hash("a b c", "raw")  # 공백 정규화
    from pmodel_ingest import checks

    assert checks.body_hash_recheck(a, "raw") == register.body_hash(
        a, "raw"
    ) and checks.body_hash_recheck(a) == register.body_hash(a)


def test_body_columns_must_be_strings():
    for bad in (42, 1.5, True, ["a"], {"a": 1}):
        with pytest.raises(H.RowError):
            H.check_body("instruction_response", {"instruction": "q", "response": bad})
        with pytest.raises(H.RowError):
            H.raw_doc(doc_id="x", doc_kind="k", text=bad, src={}, doc_role="corpus")
    H.check_body("instruction_response", {"instruction": None, "response": "a"})  # null 은 허용
    assert (
        H.row_outcome("nemotron_safety", None, None, {"id": "i", "prompt": 7, "response": None})[0]
        == "error"
    )
    with pytest.raises(H.RowError):
        H.square_record(
            source="s",
            subset="question",
            row={"question": 3},
            rel="r",
            pos=1,
            split="train",
            origin_method="human",
            origin_model=None,
            raw_id="raw:x",
            raw_sha="0" * 64,
        )


def test_square_score_nan_is_null():
    rec = H.square_record(
        source="s",
        subset="response",
        row={"question": "q", "response": "a", "acceptable?": float("nan")},
        rel="r",
        pos=1,
        split="train",
        origin_method="human",
        origin_model=None,
        raw_id="raw:x",
        raw_sha="0" * 64,
    )
    assert rec["answer"]["grades"][0]["score"] is None


def test_id_ambiguity():
    assert H.doc_id("s", ["a", "b"], {"a": "x/y.gz", "b": 12}) == "s:x/y.gz:12"
    with pytest.raises(IdAmbiguous):
        H.doc_id("s", ["a", "b"], {"a": "x:y", "b": 12})
    assert H.doc_id("s", ["a"], {"a": "<urn:uuid:1>"}) == "s:<urn:uuid:1>"  # 한 칸이면 조건 없음


def test_merge_qa_suffix_collision(tmp_path):
    from pmodel_ingest.shards import write_jsonl_zst

    def rec(i):
        return {
            "id": f"qa:s:{i}",
            "source": "s",
            "kind": "free",
            "prompt": {
                "question": f"q{i}",
                "instruction": None,
                "options": [],
                "context_mode": "none",
            },
            "answer": {
                "text": "a",
                "label": None,
                "polarity": None,
                "choice_index": None,
                "spans": [],
                "plausible_spans": [],
                "labels": [],
                "triples": [],
                "ranking": [],
                "grades": [],
                "unanswerable": False,
            },
            "doc_ref": None,
            "dialogue": None,
            "metadata": {"src_split": "train"},
            "triage": {"flags": [], "exclude_reason": None, "dup_group": None},
        }

    p = tmp_path / "c.jsonl.zst"
    write_jsonl_zst(p, [rec("X"), rec("X"), rec("X:2")])
    with pytest.raises(IdAmbiguous):
        qaflow.merge_qa([("c0", {"out": str(p)})])
    write_jsonl_zst(p, [rec("X"), rec("X"), rec("Y")])
    recs, mst = qaflow.merge_qa([("c0", {"out": str(p)})])
    assert (
        sorted(r["id"] for r in recs) == ["qa:s:X", "qa:s:X:2", "qa:s:Y"] and mst["collisions"] == 1
    )


def _rec(kind="free", **kw):
    r = {
        "kind": kind,
        "prompt": {"question": "q", "options": [], **kw.get("prompt", {})},
        "answer": {"text": None, "ranking": [], **kw.get("answer", {})},
        "dialogue": kw.get("dialogue"),
        "metadata": {"src": kw.get("src", {})},
    }
    return r


def test_think_truncated_rule():
    f = lambda t: "think_truncated" in H.marker_flags("hf_sft_pairs", _rec(answer={"text": t}))  # noqa: E731
    assert not f("<think>생각</think> 답")
    assert f("<think>생각만")
    assert f("<think>a</think> 답 <think>둘째만 열림")
    assert not f("답만")
    assert not H.marker_flags(
        "hf_sft_pairs", _rec(prompt={"question": "<think>사용자 글"})
    )  # 사용자 글은 안 봄
    assert "think_truncated" in H.marker_flags(
        "hf_sft_chat", _rec("preference", answer={"ranking": [{"text": "<think>x", "rank": 1}]})
    )
    assert "think_truncated" in H.marker_flags(
        "square", _rec("graded", prompt={"options": [{"text": "<think>"}]})
    )
    d = {"messages": [{"role": "user", "text": "<think>"}, {"role": "assistant", "text": "ok"}]}
    assert "think_truncated" not in H.marker_flags("oasst2", _rec("dialogue", dialogue=d))
    d["messages"][1]["text"] = "<think>열림"
    assert "think_truncated" in H.marker_flags("oasst2", _rec("dialogue", dialogue=d))


def test_oasst_markers():
    msgs = [
        {"role": "user", "text": "hi"},
        {"role": "assistant", "text": "I'm ChatGPT, a model"},
        {"role": "user", "text": "u"},
        {"role": "assistant", "text": "ok"},
    ]
    src = {
        "path_deleted": [False, False, False, True],
        "path_review_result": [None, True, None, False],
    }
    fl = H.marker_flags("oasst2", _rec("dialogue", dialogue={"messages": msgs}, src=src))
    assert fl == {
        "last_turn_deleted",
        "last_turn_review_rejected",
        "forbidden_self_intro_regex",
    }  # 정규식은 경로 중간 메시지여도
    src = {"path_deleted": [False, None], "path_review_result": [None, None]}  # null 은 표식 없음
    assert (
        H.marker_flags(
            "oasst2", _rec("dialogue", dialogue={"messages": [msgs[0], msgs[3]]}, src=src)
        )
        == set()
    )
    assert (
        H.SELF_INTRO.search("저는 챗GPT입니다")
        and H.SELF_INTRO.search("created by OpenAI")
        and not H.SELF_INTRO.search("I am Chatty")
    )


@pytest.mark.parametrize(
    ("ps", "rs", "kind", "want"),
    [
        ("human", "human", "graded", set()),
        ("llm_jury", "llm_jury", "graded", {"prompt_label_by_model", "response_label_by_model"}),
        ("llm_jury", None, "label", {"prompt_label_by_model"}),
        ("human", "refusal_data_augmentation", "graded", {"response_label_augmented"}),
        ("human", "llm_jury", "label", set()),  # 응답 등급이 없으면 응답 쪽 모델 표식 없음
        ("crowd", "human", "graded", {"label_source_unknown"}),
        ("human", "other", "graded", {"label_source_unknown"}),
    ],
)
def test_nemotron_label_source_markers(ps, rs, kind, want):
    r = _rec(kind, src={"prompt_label_source": ps, "response_label_source": rs})
    assert H.marker_flags("nemotron_safety", r) == want


def test_nemotron_prompt_redacted():
    assert "prompt_redacted" in H.marker_flags(
        "nemotron_safety", _rec(src={"reconstruction_id_if_redacted": "abc"})
    )
    assert "prompt_redacted" in H.marker_flags("nemotron_safety", _rec(prompt={"question": None}))
    assert "prompt_redacted" not in H.marker_flags(
        "nemotron_safety", _rec(src={"reconstruction_id_if_redacted": None})
    )


def test_script_rule_boundaries():
    s = ["hangul", "latin"]
    assert H.script_verdict("한글 abc 텍스트", s) == "emit"
    assert H.script_verdict("Привет мир", s) == "below"
    assert (
        H.script_verdict("123 !!! ???", s) == "no_letters"
        and H.script_verdict("", s) == "no_letters"
        and H.script_verdict(None, s) == "no_letters"
    )
    assert (
        H.script_verdict("ab Привет"[:2] + "ПР", s) == "emit"
    )  # 글자 4 중 허용 2 — 경계 0.5 정확히 냄
    assert H.script_verdict("abПРС", s) == "below"  # 2/5
    assert (
        H.script_verdict("가나Я", ["hangul"]) == "emit"
        and H.script_verdict("abc가", ["hangul"]) == "below"
    )
    assert (
        H.scripts_for(["kor", "eng"]) == ["hangul", "latin"]
        and H.scripts_for(["kor", "fra"]) is None
    )


def test_precheck_script_params(tmp_path):
    from pmodel_ingest import checks

    base = {
        "source": "s",
        "adapter": "hf_sft_chat",
        "inputs": ["x/*.parquet"],
        "qa_extract": "all",
        "qa_id_fields": [],
        "id_fields": [],
        "rights": {"store": "allow"},
        "language_script_subsets": ["a"],
        "languages_allowed": ["kor", "eng"],
    }
    (tmp_path / "x").mkdir()
    for ad, extra, want in (
        ("hf_sft_pairs", {}, True),
        ("hf_sft_chat", {"languages_allowed": None}, True),
        ("hf_sft_chat", {"languages_allowed": ["kor", "fra"]}, True),
    ):
        _p, fail, _i = checks.precheck(
            {**base, "adapter": ad, **extra}, tmp_path, tmp_path / "out", create_output=False
        )
        assert (
            any(
                f.error == "param_not_applicable" and "language_script_subsets" in f.message
                for f in fail
            )
            is want
        ), (ad, extra, [f.line() for f in fail])
