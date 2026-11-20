# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""ingest 계약 판 19(ingest.md §25 — 외부 평가 벤치 반입: 새 모양 넷·csv·원천 칸 거름·내려받기) 자기 시험(tool-builder 최소분).

기대값은 §25 문안에서 이 파일이 손으로 적는다(제품 함수를 부르지 않음). 문항 글은 모두 지어낸 것(실제 벤치 문항·기출 내용 없음).
계약·골든·음성 대조의 본 시험은 test-engineer 몫 — 여기는 구현이 문장대로 나오는지와 일부러 어긋낸 입력이 잡히는지만 본다.
내려받기는 네트워크 없이: 단위 시험은 가짜 여는 함수(주소 → 바이트), 종단 시험은 파일이 이미 자리에 있는 경우(받을 것 0)만.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import v9_lib as V
import v13_lib as W

ALLOW_DL = {a: "deny" for a in ("store", "train", "evaluate", "rag_index", "serve_output", "distribute", "serve_passage",
                                 "cross_border_process", "release_weights")} | {"download": "allow", "store": "allow", "evaluate": "allow"}


def csv_text(head: list[str], rows: list[list[str]]) -> str:
    import csv

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(head)
    w.writerows(rows)
    return buf.getvalue()


# ── 모양 ①: choice_query_literal ─────────────────────────────────────────────
QL = [
    {"query": "가상 질문 하나\n### 선택지:\n(A) 가\n(B) 나", "options": "['가', '나', '다']", "answer": "(B)"},
    {"query": "가상 속담 만들기", "options": "nan", "answer": "가상 속담 정답"},
    {"query": "가상 질문 셋", "options": "['가', '나']", "answer": "(E)"},           # 보기 밖 → answer_not_in_options
    {"query": "가상 질문 넷", "options": "__import__('os')", "answer": "(A)"},        # 리터럴 아님 → 형식 오류(실행 안 됨)
]


def test_v19_choice_query_literal_rowwise_kind():
    r = W.ok(W.run({"ql.parquet": ("parquet", QL)}))
    by = W.by_id(r)
    pre = "qa:bench_kbl:ql.parquet:"
    a = by[pre + "1"]
    assert a["kind"] == "choice" and [o["text"] for o in a["prompt"]["options"]] == ["가", "나", "다"]
    assert a["answer"]["choice_index"] == 1 and a["answer"]["text"] == "나" and a["metadata"]["src"] == {}
    assert a["prompt"]["question"] == QL[0]["query"] and a["doc_ref"] is None
    f = by[pre + "2"]
    assert f["kind"] == "free" and f["answer"]["text"] == "가상 속담 정답" and f["prompt"]["options"] == []
    bad = by[pre + "3"]
    assert bad["triage"]["exclude_reason"] == "answer_not_in_options" and bad["metadata"]["src"] == {"answer": "(E)"}
    assert pre + "4" not in by
    m = V.measures(r, "qa")
    assert m["ingest.records_parse_error"] == 1 and m["ingest.qa_file_shapes"] == {"choice_query_literal": {"files": 1, "records": 4}}
    assert W.oracle_problems(r) == {}, W.oracle_problems(r)


# ── 모양 ②: question_answer_original(csv) + 원천 칸 거름 ──────────────────────
KSM_HEAD = ["question", "answer", "original", "original_answer", "category", "difficulty"]
KSM = [
    ["가상 문제 1\n둘째 줄", "\\frac{1}{6}", "Fake problem 1", "\\frac{1}{6}", "전공수학", "전공수학"],
    ["가상 문제 2", "3", "Fake problem 2", "3", "경시A", "고등"],
    ["가상 문제 3", "8\\pi", "Fake problem 3", "8\\pi", "시험B", ""],
    ["가상 문제 4", "", "Fake problem 4", "", "전공수학", ""],                         # 빈 답 → answer_missing
]
FILTER = [{"subset": "ksm_test", "field": "category", "values": ["경시A", "시험B"], "reason": "out_of_scope_origin", "decision": "D2-0567"}]


def _ksm(**extra):
    return W.run({"ksm_test.csv": ("raw", csv_text(KSM_HEAD, KSM))}, over={"inputs": ["x/*.csv"], **extra})


def test_v19_csv_answer_original_and_record_filters():
    r = W.ok(_ksm(record_filters=FILTER), "거름")
    by = W.by_id(r)
    pre = "qa:bench_kbl:ksm_test.csv:"
    assert set(by) == {pre + "1", pre + "4"}, sorted(by)
    a = by[pre + "1"]
    assert a["kind"] == "free" and a["prompt"]["question"] == "가상 문제 1\n둘째 줄" and a["answer"]["text"] == "\\frac{1}{6}"
    assert a["metadata"]["src"] == {"original": "Fake problem 1", "original_answer": "\\frac{1}{6}", "category": "전공수학", "difficulty": "전공수학"}
    assert a["metadata"]["src_split"] == "test" and a["metadata"]["subset"] == "ksm_test"
    assert by[pre + "4"]["triage"]["exclude_reason"] == "answer_missing"
    m = V.measures(r, "qa")
    assert m["ingest.records_declared_excluded"] == {
        "total": 2, "by_reason": {"answer_conflict": 0, "duplicate_item": 0, "out_of_scope_origin": 2},
        "by_decision": {"D2-0567": 2}, "ids": ["ksm_test.csv:2", "ksm_test.csv:3"]}, m["ingest.records_declared_excluded"]
    assert m["ingest.ledger"]["records_excluded"]["declared"] == 2
    assert V.measures(r, "raw")["ingest.records_declared_excluded"]["by_reason"]["out_of_scope_origin"] == 0
    assert W.oracle_problems(r) == {}, W.oracle_problems(r)
    plain = W.ok(_ksm(), "거름 없음")
    assert len(W.by_id(plain)) == 4 and V.measures(plain, "qa")["ingest.records_declared_excluded"] is None


@pytest.mark.parametrize(("bad", "why"), [
    ({"values": ["없는값"]}, "values"),
    ({"field": "없는열"}, "field"),
    ({"subset": "없는하위"}, "subset"),
])
def test_v19_record_filters_unmatched_is_refused(bad, why):
    """음성 대조 — 거름이 원천과 맞지 않으면(오타·원천 변경) 조용히 0 이 되지 않고 시작 전에 멈춤."""
    r = _ksm(record_filters=[dict(FILTER[0], **bad)])
    assert r.proc.returncode != 0 and "record_exclusion_unmatched" in W.errors(r), (why, r.proc.stderr[-400:])


# ── 모양 ③: choice_option_index ───────────────────────────────────────────────
OI = [
    {"question_id": 70, "question": "Fake Q one", "options": ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"], "answer": "C",
     "answer_index": 2, "cot_content": "", "category": "law", "src": "ori_fake"},
    {"question_id": 71, "question": "Fake Q two", "options": ["a", "b", "c"], "answer": "A", "answer_index": 1, "cot_content": "",
     "category": "math", "src": "stemez-fake"},                                       # 글자와 자리가 엇갈림 → 제외
]


def test_v19_choice_option_index_letter_must_agree():
    r = W.ok(W.run({"test-00000-of-00001.parquet": ("parquet", OI)}, over={"qa_id_fields": [{"subset": "test-00000-of-00001", "field": "question_id", "nullable": False}]}))
    by = W.by_id(r)
    pre = "qa:bench_kbl:test-00000-of-00001.parquet:"
    a = by[pre + "70"]
    assert a["answer"]["choice_index"] == 2 and a["answer"]["text"] == "c" and len(a["prompt"]["options"]) == 10
    assert a["metadata"]["src"] == {"question_id": 70, "cot_content": "", "category": "law", "src": "ori_fake"}
    assert a["metadata"]["src_split"] == "test"
    b = by[pre + "71"]
    assert b["triage"]["exclude_reason"] == "answer_not_in_options" and b["metadata"]["src"]["answer"] == "A" and b["metadata"]["src"]["answer_index"] == 1
    assert W.oracle_problems(r) == {}, W.oracle_problems(r)


# ── 모양 ④: instruction_kwargs ────────────────────────────────────────────────
def test_v19_instruction_kwargs_without_ids():
    kw = {"num_words": None, "relation": None, "keyword": "가상"}
    rows = [{"instruction": "가상 지시 하나", "instruction_id_list": ["Korean:acrostic_poem", "keywords:frequency"], "kwargs": [kw, kw],
             "key": None, "source_kwargs": None, "source_prompt": None},
            {"instruction": "가상 지시 둘", "instruction_id_list": [], "kwargs": [], "key": None, "source_kwargs": None, "source_prompt": None}]
    p = V.fresh_dir("v19kw") / "f.parquet"
    pq.write_table(pa.Table.from_pylist(rows), p)
    r = W.ok(W.run({"test-00000-of-00001.parquet": ("raw", p.read_bytes())}))
    by = W.by_id(r)
    pre = "qa:bench_kbl:test-00000-of-00001.parquet:"
    a = by[pre + "1"]
    assert a["kind"] == "prompt_only" and a["prompt"]["instruction"] == "가상 지시 하나" and a["prompt"]["question"] is None
    assert [x["value"] for x in a["answer"]["labels"]] == ["Korean:acrostic_poem", "keywords:frequency"]
    assert a["metadata"]["src"]["kwargs"] == [kw, kw] and a["metadata"]["src"]["key"] is None
    assert by[pre + "2"]["triage"]["exclude_reason"] == "answer_missing"
    assert W.oracle_problems(r) == {}, W.oracle_problems(r)


# ── 내려받기(단위 — 가짜 여는 함수) ────────────────────────────────────────────
def _spec(files: dict[str, bytes], *, lfs: set[str] = frozenset(), extra: bytes | None = None, bad: str | None = None):
    from pmodel_ingest.params import Fetch

    def pin(name: str, b: bytes) -> dict:
        d = {"path": name, "size": len(b)}
        if name in lfs:
            d["sha256"] = hashlib.sha256(b).hexdigest() if name != bad else "0" * 64
        else:
            d["git_oid"] = hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest() if name != bad else "0" * 40   # noqa: S324
        return d
    ex = [] if extra is None else [{"url": "https://example.invalid/LICENSE.txt", "path": "_intake/LICENSE.txt", "size": len(extra),
                                    "sha256": hashlib.sha256(extra).hexdigest()}]
    return Fetch(hub="huggingface_dataset", repo="fake/bench", revision="a" * 40, dest="ev/fake",
                 files=[pin(n, b) for n, b in files.items()], extras=ex)


class _Opener:
    def __init__(self, by_url: dict[str, bytes]):
        self.by_url, self.calls = by_url, []

    def __call__(self, url: str):
        self.calls.append(url)
        return io.BytesIO(self.by_url[url])


def _urls(spec, files, extra=None):
    from pmodel_ingest import fetch as F

    d = {F.file_url(spec, n): b for n, b in files.items()}
    if extra is not None:
        d["https://example.invalid/LICENSE.txt"] = extra
    return d


FILES = {"README.md": b"# fake card\n", "data/a b.parquet": b"PAR1fake", "HRM8K/x.csv": "question,answer\n가,1\n".encode()}


def test_v19_fetch_downloads_once_and_pins(tmp_path):
    from pmodel_ingest import fetch as F

    spec = _spec(FILES, lfs={"data/a b.parquet"}, extra=b"license text\n")
    op = _Opener(_urls(spec, FILES, b"license text\n"))
    rep = F.ensure(spec, tmp_path, offline=False, opener=op)
    assert rep["downloaded"] == 4 and rep["reused"] == 0 and len(op.calls) == 4
    assert any("a%20b.parquet" in u and "/resolve/" + "a" * 40 + "/" in u for u in op.calls), op.calls
    for n, b in FILES.items():
        p = tmp_path / "ev/fake" / n
        assert p.read_bytes() == b and (p.stat().st_mode & 0o777) == 0o444
    assert (tmp_path / "ev/fake/_intake/LICENSE.txt").read_bytes() == b"license text\n"
    rec = tmp_path / "ev/fake" / F.record_name(spec)
    assert json.loads(rec.read_text(encoding="utf-8"))["revision"] == "a" * 40
    assert not (tmp_path / "ev/fake" / F.PARTIAL).exists()
    op2 = _Opener({})
    rep2 = F.ensure(spec, tmp_path, offline=True, opener=op2)   # 한 번만 — 모두 있으면 오프라인이어도 통과, 호출 0
    assert rep2["downloaded"] == 0 and rep2["reused"] == 4 and op2.calls == []


def test_v19_fetch_negative_controls(tmp_path):
    from pmodel_ingest import fetch as F

    spec = _spec(FILES, lfs={"data/a b.parquet"})
    with pytest.raises(F.FetchError) as e:                       # 남았는데 오프라인
        F.ensure(spec, tmp_path, offline=True, opener=_Opener({}))
    assert e.value.name == "fetch_offline"
    bad = _spec(FILES, lfs={"data/a b.parquet"}, bad="data/a b.parquet")
    with pytest.raises(F.FetchError) as e:                       # 받은 바이트가 고정값과 다름 → 자리에 두지 않음
        F.ensure(bad, tmp_path / "b", offline=False, opener=_Opener(_urls(bad, FILES)))
    assert e.value.name == "fetch_mismatch" and not (tmp_path / "b/ev/fake/data/a b.parquet").exists()
    F.ensure(spec, tmp_path / "c", offline=False, opener=_Opener(_urls(spec, FILES)))
    target = tmp_path / "c/ev/fake/README.md"
    os.chmod(target, 0o644)
    target.write_bytes(b"# changed\n")                           # 자리의 파일이 바뀜 → 덮어쓰지 않고 멈춤
    with pytest.raises(F.FetchError) as e:
        F.ensure(spec, tmp_path / "c", offline=False, opener=_Opener(_urls(spec, FILES)))
    assert e.value.name == "fetch_mismatch" and target.read_bytes() == b"# changed\n"
    print("음성 대조 — 바뀐 자리 파일:", e.value.details)


def test_v19_fetch_resume_discards_partial(tmp_path):
    """죽었다 다시 돎 — 받는 도중 실패(두 번째 파일에서 예외)한 뒤 다시 돌리면 받은 것은 두고 남은 것만 받음, 남은 조각은 버림."""
    from pmodel_ingest import fetch as F

    spec = _spec(FILES, lfs={"data/a b.parquet"})
    urls = _urls(spec, FILES)

    class Dies(_Opener):
        def __call__(self, url):
            if len(self.calls) == 1:
                self.calls.append(url)
                raise OSError("일부러 끊음")
            return super().__call__(url)
    F.RETRIES_SAVED = F.RETRIES
    try:
        F.RETRIES = 1
        with pytest.raises(F.FetchError) as e:
            F.ensure(spec, tmp_path, offline=False, opener=Dies(urls))
        assert e.value.name == "network_unavailable"
    finally:
        F.RETRIES = F.RETRIES_SAVED
    (tmp_path / "ev/fake" / F.PARTIAL).mkdir(parents=True, exist_ok=True)
    op = _Opener(urls)
    rep = F.ensure(spec, tmp_path, offline=False, opener=op)
    assert rep["reused"] == 1 and rep["downloaded"] == 2 and len(op.calls) == 2


# ── 내려받기(종단 — 파일이 이미 자리에 있음, 네트워크 0) ─────────────────────────
def _fetch_params(c: Path, data: dict[str, bytes]) -> dict:
    spec = {"hub": "huggingface_dataset", "repo": "fake/bench", "revision": "b" * 40, "dest": "x", "extras": [],
            "files": [{"path": n, "size": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in data.items()]}
    return spec


def test_v19_register_with_fetch_offline_when_present_and_refuses_extra_file():
    ql = V.fresh_dir("v19f") / "q.parquet"
    pq.write_table(pa.Table.from_pylist(QL[:2]), ql)
    data = {"keep.parquet": ql.read_bytes()}
    spec = _fetch_params(Path("."), data)
    r = W.ok(W.run({"keep.parquet": ("raw", data["keep.parquet"])}, over={"fetch": spec, "rights": ALLOW_DL}), "자리에 있음")
    st = json.loads((r.out / "_runs/register/bench_kbl/status.json").read_text(encoding="utf-8"))
    assert st["fetch"]["downloaded"] == 0 and st["fetch"]["reused"] == 1, st.get("fetch")
    assert (r.corpus / "x" / "_intake").is_dir()
    # 음성 대조 — 명세 밖 파일(반입에서 뺀 하위)이 자리에 있으면 받기 전에 멈춤
    bad = W.run({"keep.parquet": ("raw", data["keep.parquet"]), "csat_law.parquet": ("raw", data["keep.parquet"])},
                over={"fetch": spec, "rights": ALLOW_DL})
    assert bad.proc.returncode != 0 and "input_schema_mismatch" in W.errors(bad), bad.proc.stderr[-500:]
    print("음성 대조 — 명세 밖 파일:", [ln for ln in bad.proc.stderr.splitlines() if "명세 밖" in ln][:1])
    # 음성 대조 — 권리 download 가 allow 가 아님
    deny = W.run({"keep.parquet": ("raw", data["keep.parquet"])}, over={"fetch": spec, "rights": dict(ALLOW_DL, download="deny")})
    assert deny.proc.returncode != 0 and "rights_download_denied" in W.errors(deny)


def test_v19_new_params_default_keep_old_hash():
    """더하기만(§20.3): fetch·record_filters 기본값이면 params 해시에서 빠짐 — 판 18 run 과 params 가 같음."""
    from pmodel_ingest.params import RegisterParams

    p = W.params("bench_kbl", qa_id_fields=[])["params"]
    h = RegisterParams.model_validate(p).hashed()
    assert "fetch" not in h and "record_filters" not in h
    h2 = RegisterParams.model_validate(dict(p, record_filters=FILTER)).hashed()
    assert h2["record_filters"] == FILTER
