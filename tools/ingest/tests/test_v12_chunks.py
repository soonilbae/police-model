# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장, 음성 대조 출력 증거
"""ingest 계약 판 12 묶음(청크) 실패(ingest.md §17.3 ①) 독립 시험(test-engineer) — T31 즉시 중단·영수증·재개 · T32 읽기/쓰기 오류 이름.

T31 은 두 겹: ① `register.run_text_chunks` 에 가짜 묶음 함수를 넣은 단위 시험(기대값은 문안: 시작 안 한 묶음 취소·끝난 묶음은 영수증·상태 칸),
② 실제 명령에 sitecustomize 로 `hfflow.process_hf_chunk` 의 둘째 호출을 RuntimeError 로 바꿔 끼운 시험(status.json 의 error_type·failed_chunk·chunks, 재개).
"""

from __future__ import annotations

import errno
import os
import time
from pathlib import Path

import ingest_golden_lib as G
import ingest_qa_te_lib as L
import pytest
import v9_lib as V
import v11_lib as X

MK = V.MK
DO = "hf_dolly15k"


# ═══════════════════ T31 ① 단위 ═══════════════════
# 병렬 묶음 풀(ProcessPoolExecutor)은 워커와 통신하려고 로컬 소켓쌍(unix)을 만든다 — pytest-socket 의 `--disable-socket` 아래에서는 이 표지를 단 시험만 소켓을 허용한다
# (네트워크 시험이 아님: 외부로 나가는 연결은 없음). 이 파일을 따로 돌릴 때 같은 효과를 내려면 `--allow-unix-socket`.


def _fn(job):
    if job.get("sleep"):
        time.sleep(job["sleep"])
    if job.get("boom"):
        raise RuntimeError("te: 일부러 실패")
    Path(job["out"]).write_bytes(b"x")
    return {"hashes": [], "n": 1}


def _harness(tmp_path, jobs_spec, workers=1, fn=_fn):
    from pmodel_ingest import register

    part = register.Partial(tmp_path / "partial", "text")
    jobs = []
    for name, extra in jobs_spec:
        jobs.append(
            (
                name,
                {
                    "out": str(part.dir / f"{name}.jsonl.zst"),
                    "file": {"rel": f"x/{name}.jsonl"},
                    "start": 0,
                    "stop": 2,
                    **extra,
                },
            )
        )
    env = register.Env(
        corpus=tmp_path,
        out=tmp_path,
        raw_name="r",
        text_name="t",
        workers=workers,
        log=lambda m: None,
    )
    return register, part, jobs, env


def _receipts(part):
    return sorted(p.name for p in part.dir.glob("*.receipt.json"))


def test_t31_unit_second_chunk_fails_third_is_cancelled_first_keeps_its_receipt(tmp_path):
    register, part, jobs, env = _harness(
        tmp_path, [("c000000", {}), ("c000001", {"boom": "runtime"}), ("c000002", {})]
    )
    with pytest.raises(register.IngestError) as ei:
        register.run_text_chunks(jobs, part, env, fn=_fn)
    e = ei.value
    print("실패:", e.name, e.extra)
    assert e.name == "internal_error" and e.exit_code == 1
    assert _receipts(part) == ["c000000.receipt.json"], (
        "시작 안 한 셋째 묶음은 취소(영수증 없음), 첫째는 영수증 있음"
    )
    assert e.extra["chunks"] == {"total": 3, "reused": 0, "completed": 1, "cancelled": 1}, e.extra[
        "chunks"
    ]
    fc = e.extra["failed_chunk"]
    assert (
        fc["stage"] == "text"
        and fc["chunk"] == "c000001"
        and fc["file"] == "x/c000001.jsonl"
        and (fc["start"], fc["stop"]) == (0, 2)
    )
    assert fc["error"].startswith("RuntimeError") and len(fc["error"]) <= 200
    assert "traceback" in e.extra and "RuntimeError" in e.extra["traceback"], (
        "internal_error 는 traceback"
    )


def test_t31_unit_rerun_reuses_the_finished_chunk(tmp_path):
    register, part, jobs, env = _harness(
        tmp_path, [("c000000", {}), ("c000001", {"boom": "runtime"}), ("c000002", {})]
    )
    with pytest.raises(register.IngestError):
        register.run_text_chunks(jobs, part, env, fn=_fn)
    # 고친 뒤 재개: 첫째는 서명 대조 뒤 재사용, 나머지만 다시
    ran = []

    def counting(job):
        ran.append(Path(job["out"]).name)
        return _fn({**job, "boom": None})

    part2 = register.Partial(tmp_path / "partial", "text")
    jobs2 = [(n, {k: v for k, v in j.items() if k != "boom"}) for n, j in jobs]
    out = register.run_text_chunks(jobs2, part2, env, fn=counting)
    assert len(out) == 3
    assert ran == ["c000001.jsonl.zst", "c000002.jsonl.zst"], f"끝난 묶음을 다시 함: {ran}"
    assert part2.resumed == ["c000000"]
    assert _receipts(part2) == [f"c00000{i}.receipt.json" for i in range(3)]


@pytest.mark.enable_socket
def test_t31_unit_parallel_failure_cancels_not_yet_started_and_waits_for_running(tmp_path):
    """워커 2: 첫째는 0.6 초 걸리는 정상, 둘째는 즉시 실패 → 셋째는 시작하지 않음. 돌던 첫째는 끝나기를 기다려 영수증을 씀(죽이지 않음)."""
    register, part, jobs, env = _harness(
        tmp_path,
        [("c000000", {"sleep": 0.6}), ("c000001", {"boom": "runtime"}), ("c000002", {})],
        workers=2,
    )
    with pytest.raises(register.IngestError) as ei:
        register.run_text_chunks(jobs, part, env, fn=_fn)
    e = ei.value
    assert e.name == "internal_error"
    assert _receipts(part) == ["c000000.receipt.json"], _receipts(part)
    assert e.extra["chunks"] == {"total": 3, "reused": 0, "completed": 1, "cancelled": 1}, e.extra[
        "chunks"
    ]
    assert e.extra["failed_chunk"]["chunk"] == "c000001"


@pytest.mark.enable_socket
def test_t31_unit_receipts_are_written_in_finish_order_but_output_order_is_the_job_order(tmp_path):
    register, part, jobs, env = _harness(
        tmp_path, [("c000000", {"sleep": 0.5}), ("c000001", {}), ("c000002", {})], workers=2
    )
    res = register.run_text_chunks(jobs, part, env, fn=_fn)
    assert [r["files"] for r in res] == [[f"c00000{i}.jsonl.zst"] for i in range(3)], (
        "조립 순서는 청크 목록(원천) 순서"
    )
    stamp = {p.name: p.stat().st_mtime_ns for p in part.dir.glob("*.receipt.json")}
    assert stamp["c000001.receipt.json"] < stamp["c000000.receipt.json"], (
        "끝난 순서대로 영수증을 써야 함(느린 첫째가 마지막)"
    )


@pytest.mark.parametrize(
    ("make", "name", "exit_code"),
    [
        (lambda: OSError(errno.ENOSPC, "No space left"), "disk_full", 2),
        (lambda: OSError(errno.EDQUOT, "Quota"), "disk_full", 2),
        (lambda: PermissionError(errno.EACCES, "denied"), "output_not_writable", 2),
        (lambda: OSError(errno.EROFS, "ro"), "output_not_writable", 2),
        (lambda: ValueError("그 밖"), "internal_error", 1),
    ],
    ids=["ENOSPC", "EDQUOT", "EACCES", "EROFS", "other"],
)
def test_t31_unit_error_names_by_exception_kind(tmp_path, make, name, exit_code):
    class _Raiser:
        def __init__(self, f):
            self.f = f

    register, part, jobs, env = _harness(tmp_path, [("c000000", {})])

    def fn(job):
        raise make()

    with pytest.raises(register.IngestError) as ei:
        register.run_text_chunks(jobs, part, env, fn=fn)
    assert (ei.value.name, ei.value.exit_code) == (name, exit_code), ei.value


def test_t31_unit_input_read_failed_class_exists_and_maps_to_exit_1(tmp_path):
    from pmodel_ingest import chunkerr

    register, part, jobs, env = _harness(tmp_path, [("c000000", {})])

    def fn(job):
        raise chunkerr.InputReadError("parquet 행 그룹 해독 실패")

    with pytest.raises(register.IngestError) as ei:
        register.run_text_chunks(jobs, part, env, fn=fn)
    assert (ei.value.name, ei.value.exit_code) == ("input_read_failed", 1)


# ═══════════════════ T31 ② 실제 명령 ═══════════════════
_SITE = """
import os
if os.environ.get("TE_ROWS_PER_CHUNK"):
    import pmodel_ingest.hfflow as _h
    _h.HF_ROWS_PER_CHUNK = int(os.environ["TE_ROWS_PER_CHUNK"])
    if os.environ.get("TE_FAIL_NTH"):
        _orig = _h.process_hf_chunk
        _n = {"i": 0}
        def _wrapped(job):
            _n["i"] += 1
            if _n["i"] == int(os.environ["TE_FAIL_NTH"]):
                raise RuntimeError("te: 일부러 실패")
            return _orig(job)
        _h.process_hf_chunk = _wrapped
"""
ROWS7 = [
    {
        "instruction": f"질문 {i}",
        "context": f"지문 {i} 입니다.",
        "response": f"답 {i}",
        "category": "x",
    }
    for i in range(1, 8)
]


def _corpus7(tag):
    c = V.fresh_dir(f"t31_{tag}") / "corpus"
    MK.write_jsonl(c / "instruct/dolly/databricks-dolly-15k.jsonl", ROWS7)
    return c


def _go(c, out, *, fail_nth=None):
    env = {"TE_ROWS_PER_CHUNK": "2"}
    if fail_nth:
        env["TE_FAIL_NTH"] = str(fail_nth)
    return L._exec(
        DO,
        c,
        out,
        params=X.mkparams(DO, sample={"files": 1, "rows_per_file": 6}),
        extra=(),
        src=L.src_base(),
        timeout=300,
        name="p.json",
        site_extra=_SITE,
        env_extra=env,
    )


def test_t31_command_second_chunk_failure_status_and_resume():
    c = _corpus7("a")
    out = X.fresh("t31_a")
    r = _go(c, out, fail_nth=2)
    st = X.latest_status(out, DO)
    print("status →", {k: st.get(k) for k in ("state", "error_type", "failed_chunk", "chunks")})
    assert r.returncode == 1 and st["error_type"] == "internal_error", (r.stdout + r.stderr)[-800:]
    fc, ch = st["failed_chunk"], st["chunks"]
    assert (
        fc["stage"] == "text"
        and fc["file"].endswith("databricks-dolly-15k.jsonl")
        and fc["start"] == 2
        and fc["stop"] == 4
    ), fc
    assert fc["error"].startswith("RuntimeError")
    assert ch == {"total": 3, "reused": 0, "completed": 1, "cancelled": 1}, ch
    partial = [p for p in (out / "_partial").rglob("text/*.receipt.json")]
    assert len(partial) == 1, partial
    assert G.find_artifacts(out) == {} or not X.artifact_dirs(out, DO, "text"), (
        "실패했는데 text 완성본이 생김"
    )
    # 같은 명령 재실행 = 재개: 첫 묶음은 다시 하지 않고 끝까지 통과, 산출물은 처음부터 깨끗이 돈 것과 같은 id
    r2 = _go(c, out)
    assert r2.returncode == 0, (r2.stdout + r2.stderr)[-800:]
    assert "재개: 끝난 청크 1개를 건너뜀" in r2.stdout, r2.stdout[-1200:]
    out_clean = X.fresh("t31_clean")
    assert _go(c, out_clean).returncode == 0
    ids = lambda o: {k: sorted(d.name for d in v) for k, v in G.find_artifacts(o).items()}  # noqa: E731
    assert ids(out) == ids(out_clean), "재개한 산출물과 처음부터 돈 산출물의 id 가 다름"


def test_t31_command_without_the_injected_failure_has_no_failed_chunk_field():
    c = _corpus7("b")
    out = X.fresh("t31_b")
    assert _go(c, out).returncode == 0
    st = X.latest_status(out, DO)
    assert "failed_chunk" not in st and st["state"] == "completed"


# ═══════════════════ T32 — 읽기/쓰기 오류 이름 ═══════════════════
def corrupt_row_group(path: Path, g: int) -> None:
    """행 그룹 g 의 모든 열 청크 바이트를 0xFF 로 덮는다(꼬리 메타데이터는 그대로라 스키마 확인은 통과)."""
    import pyarrow.parquet as pq

    md = pq.ParquetFile(path).metadata
    rg = md.row_group(g)
    raw = bytearray(path.read_bytes())
    for ci in range(rg.num_columns):
        col = rg.column(ci)
        start = col.dictionary_page_offset or col.data_page_offset
        start = min(start, col.data_page_offset)
        for i in range(start, start + col.total_compressed_size):
            raw[i] = 0xFF
    path.write_bytes(bytes(raw))


def _rows8():
    return [
        {
            "inputs": f"질문 {i}",
            "targets": f"답 {i}",
            "language": "Korean",
            "language_code": "kor",
            "annotation_type": "x",
            "user_id": f"u{i}",
        }
        for i in range(8)
    ]


def test_t32_corrupted_parquet_row_group_is_input_read_failed():
    """표본(첫 행 그룹만 읽음)으로 승인 근거를 만든 뒤 같은 크기로 셋째 행 그룹을 덮어쓰고 전체 실행 → 읽기 예외."""
    c = V.fresh_dir("t32_aya") / "corpus"
    p = c / "instruct/aya/data/train-00000-of-00001.parquet"
    MK.write_parquet(p, _rows8(), row_group_size=2)
    out = X.fresh("t32_aya")
    rid = X.sample_run("hf_aya", c, out, sample={"files": 1, "rows_per_file": 1})
    corrupt_row_group(
        p, 2
    )  # 같은 길이로 덮어씀 — 원천 목록(경로·크기)이 같아 승인 근거(키)가 그대로다
    r = X.go("hf_aya", c, out, X.mkparams("hf_aya", approval=X.approval_of(rid)))
    st = X.latest_status(out, "hf_aya")
    print("깨진 행 그룹 →", r.returncode, st.get("error_type"), (st.get("failed_chunk") or {}))
    assert r.returncode == 1 and st["error_type"] == "input_read_failed", (r.stdout + r.stderr)[
        -900:
    ]
    # 읽기 예외가 묶음 안(청크 풀)에서 났으면 failed_chunk 가 그 파일을 가리킨다. aya 는 text 가 빈 산출물이라 묶음이 없고 후검사 census 가 처음 읽으므로 칸이 없을 수 있다.
    if st.get("failed_chunk"):
        assert st["failed_chunk"]["file"].endswith("train-00000-of-00001.parquet"), st[
            "failed_chunk"
        ]
    assert "train-00000-of-00001.parquet" in st["message"], (
        "어느 파일을 못 읽었는지가 메시지에 있어야 함"
    )
    # 짝 대조: 같은 파일의 깨지지 않은 사본은 통과
    c0 = V.fresh_dir("t32_aya0") / "corpus"
    MK.write_parquet(
        c0 / "instruct/aya/data/train-00000-of-00001.parquet", _rows8(), row_group_size=2
    )
    assert X.full("hf_aya", c0, X.fresh("t32_aya0")).returncode == 0


def test_t32_oasst2_whole_file_read_failure_is_input_read_failed():
    c = V.fresh_dir("t32_oa") / "corpus"
    d = c / "instruct/oa/data"

    def rows(tag):
        return [
            MK._oa(f"R{tag}{i}", None, "prompter", f"질문 {tag}{i}", "ko", f"T{tag}{i}")
            for i in range(3)
        ] + [
            MK._oa(
                f"A{tag}{i}", f"R{tag}{i}", "assistant", f"답 {tag}{i}", "ko", f"T{tag}{i}", rank=0
            )
            for i in range(3)
        ]

    MK.write_parquet(
        d / "train-00000-of-00001-aaaa.parquet", rows("a"), schema=MK.OA_SCHEMA, row_group_size=3
    )
    MK.write_parquet(
        d / "train-00001-of-00001-bbbb.parquet", rows("b"), schema=MK.OA_SCHEMA, row_group_size=3
    )
    out = X.fresh("t32_oa")
    rid = X.sample_run("hf_oasst2", c, out, sample={"files": 1})
    corrupt_row_group(d / "train-00000-of-00001-aaaa.parquet", 1)
    corrupt_row_group(d / "train-00001-of-00001-bbbb.parquet", 1)
    r = X.go("hf_oasst2", c, out, X.mkparams("hf_oasst2", approval=X.approval_of(rid)))
    st = X.latest_status(out, "hf_oasst2")
    print("oasst2 깨짐 →", r.returncode, st.get("error_type"))
    assert r.returncode == 1 and st["error_type"] == "input_read_failed", (r.stdout + r.stderr)[
        -900:
    ]


@pytest.mark.skipif(os.geteuid() == 0, reason="root 는 읽기 전용 디렉터리에도 씀")
def test_t32_unwritable_output_is_output_not_writable():
    if os.geteuid() == 0:
        pytest.skip(
            "실행자가 root(uid 0 — unshare 의 root 매핑 포함) — 읽기 전용 폴더에도 써서 「쓰기 불가」를 만들 수 없음"
        )
    corp, _ = V.corpus(DO)
    out = X.fresh("t32_ro")
    X.sample_run(
        DO, corp, out, sample={"files": 1, "rows_per_file": 1}
    )  # 출력 루트·하위 폴더를 만들어 둔다
    locked = [out / "ingest", out / "_partial"]
    for d in locked:
        d.chmod(0o555)
    try:
        r = X.go(DO, corp, out, X.mkparams(DO, sample={"files": 1, "rows_per_file": 2}))
        st = X.latest_status(out, DO)
        names = X.failure_errors(out, DO) | {st.get("error_type")}
        print("읽기 전용 출력 →", r.returncode, names)
        assert r.returncode == 2 and "output_not_writable" in names, (r.stdout + r.stderr)[-800:]
    finally:
        for d in locked:
            d.chmod(0o755)
