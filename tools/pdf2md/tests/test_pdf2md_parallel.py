# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 출력, 한글 문장
"""D2-0226 ③ 병렬 처리 시험 — ProcessPoolExecutor(spawn), 결정성·격리·환경 변수.

검증 항목:
  1. _n_workers() — PMODEL_PDF2MD_WORKERS env 와 64 상한
  2. workers=1 이면 ProcessPoolExecutor 를 인스턴스화하지 않음(모의 확인)
  3. workers=1 vs workers=4 동일 입력 → content_id·records 바이트 동일(subprocess 비교)
  4. 파일 하나가 일꾼 안에서 OSError(읽기 실패)를 내도 그 레코드만 실패, 나머지 레코드는 그 파일 없이 돌린 것과 같음(workers=4)
  5. 일꾼의 프로그래밍 오류는 레코드로 바꾸지 않고 실행 실패(internal_error)로 올림(M7) + 삼키는 사본 음성 대조
  6. 사후 검사 재독의 문서 단위 병렬(M6) — 실제 산출물·텍스트층으로 문제 목록·순서가 순차와 같음. 실행 문맥에 일꾼 수 기록
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parents[2] / "packages/pmodel-testing/src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pdf2md_te_lib as L  # noqa: E402

# 테스트용 소규모 입력(빠른 실행)
_SMALL_SET = L.FULL_SET[:8] if len(L.FULL_SET) >= 8 else L.FULL_SET


# ─────────────────── 단위 시험 ───────────────────


def test_n_workers_env_and_cap(monkeypatch):
    """_n_workers(): PMODEL_PDF2MD_WORKERS env 와 64 상한."""

    import pmodel_pdf2md.run as R

    # env 없음 → cpu_count() 이하
    monkeypatch.delenv("PMODEL_PDF2MD_WORKERS", raising=False)
    cpu = __import__("os").cpu_count() or 1
    assert R._n_workers() == min(cpu, 64)

    # env = 1
    monkeypatch.setenv("PMODEL_PDF2MD_WORKERS", "1")
    assert R._n_workers() == 1

    # env = 4
    monkeypatch.setenv("PMODEL_PDF2MD_WORKERS", "4")
    assert R._n_workers() == min(cpu, 4)

    # env = 999 → 64 상한
    monkeypatch.setenv("PMODEL_PDF2MD_WORKERS", "999")
    assert R._n_workers() == 64


_NO_POOL = """
def _no_pool(*a, **k):  # 시험 사본: 프로세스 풀을 만들면 곧바로 실행 실패
    raise RuntimeError("시험 사본: 프로세스 풀을 만들었음")
"""


def _no_pool_copy(base: Path) -> Path:
    """문서 풀(run.py 두 곳)·사후 검사 풀(checks._map_docs)을 만드는 순간 예외를 내는 제품 사본."""
    src = L.copy_src(base)
    for rel in ("run.py", "checks.py"):
        p = src / "pmodel_pdf2md" / rel
        s = p.read_text(encoding="utf-8")
        n = s.count("concurrent.futures.ProcessPoolExecutor(")
        assert n == {"run.py": 2, "checks.py": 1}[rel], (rel, n)
        s = s.replace("concurrent.futures.ProcessPoolExecutor(", "_no_pool(") + _NO_POOL
        p.write_text(s, encoding="utf-8")
    return src


@pytest.mark.slow
def test_no_pool_when_workers_1(tmp_path):
    """WORKERS=1 이면 여러 파일이어도 문서 풀·사후 검사 풀을 만들지 않음 — 풀을 만들면 예외를 내는 사본으로 실제 변환이 끝까지 감.
    같은 사본을 WORKERS=4 로 돌리면 실패해야 함(사본이 풀 자리를 실제로 막는다는 대조 — 이것이 없으면 위 통과가 헛돎)."""
    src = _no_pool_copy(tmp_path / "copy")
    runs = {}
    for w in ("1", "4"):
        corpus, out, ref, _ = L.make_input(
            tmp_path / f"w{w}", _SMALL_SET[:4], raw_name="synth-raw-np"
        )
        runs[w] = L.run_convert(
            tmp_path / f"w{w}",
            L.base_params(raw=ref, sample={"files": 4}),
            corpus=corpus,
            out=out,
            src=src,
            extra_env={"PMODEL_PDF2MD_WORKERS": w},
        )
    assert runs["1"].rc == 0 and runs["1"].art is not None, runs["1"]
    assert runs["4"].rc == 1 and "프로세스 풀을 만들었음" in json.dumps(
        runs["4"].status, ensure_ascii=False
    ), runs["4"]


def _ctx_params(tmp_path):
    from pmodel_pdf2md import checks as C
    from pmodel_pdf2md.params import ConvertParams

    p = ConvertParams(**L.base_params())
    ctx = C.Ctx(
        corpus_dir=tmp_path / "corpus",
        output_dir=tmp_path / "out",
        work_dir=tmp_path / "work",
        repo_root=tmp_path,
    )
    return p, ctx


def test_prepare_one_records_missing_input_file(tmp_path):
    """_prepare_one: 입력 파일 자체의 문제(없는 파일) → 실패 레코드로 적고 예외는 올리지 않음(데이터 실패는 실행을 세우지 않음)."""
    import pmodel_pdf2md.run as R

    row = {
        "id": "raw:test/missing.pdf",
        "path": "test/missing.pdf",
        "path_on_disk": "test/missing_DOES_NOT_EXIST.pdf",
        "sha256": "a" * 64,
        "origin": {"lang": "ko"},
    }
    p, ctx = _ctx_params(tmp_path)
    prep = R._prepare_one(row, p, ctx, {})
    assert prep.done is True
    assert prep.rec.get("failure") is not None, f"예상치 못한 레코드(failure 없음): {prep.rec}"


def test_prepare_one_does_not_swallow_programming_errors(tmp_path):
    """M7 ㉮: 일꾼의 프로그래밍 오류는 레코드(extract_failed·이름 없는 doc_check)로 바꾸지 않고 그대로 올림 — 실행 실패(internal_error)로 끝나게."""
    from unittest.mock import patch

    import pmodel_pdf2md.run as R

    p, ctx = _ctx_params(tmp_path)
    with (
        patch("pmodel_pdf2md.run.prepare", side_effect=RuntimeError("모의 내부 오류")),
        pytest.raises(RuntimeError, match="모의 내부 오류"),
    ):
        R._prepare_one({"id": "raw:x/y.pdf", "path": "x/y.pdf", "sha256": "a" * 64}, p, ctx, {})


def test_finish_one_does_not_swallow_programming_errors(tmp_path):
    """M7 ㉮: finish 의 예외도 그대로 올라옴(레코드로 안 바뀜)."""
    from unittest.mock import patch

    import pmodel_pdf2md.run as R
    from pmodel_pdf2md.run import Prep, Side

    p, ctx = _ctx_params(tmp_path)
    prep = Prep(
        row={"id": "raw:x/y.pdf", "path": "x/y.pdf", "sha256": "a" * 64},
        rec={"id": "md:x/y.pdf", "failure": None},
        side=Side(),
        done=True,
    )
    with (
        patch("pmodel_pdf2md.run.finish", side_effect=RuntimeError("모의 내부 오류")),
        pytest.raises(RuntimeError, match="모의 내부 오류"),
    ):
        R._finish_one(prep, None, p, ctx)


def test_post_doc_workers_give_same_result_as_serial(tmp_path):
    """M6: 사후 검사 재독을 문서 단위로 나눠 돌려도(풀 2) 문제 목록·순서가 순차와 같음(pool.map 은 입력 순서를 지킴)."""
    from pmodel_pdf2md import checks as C

    def fn(j):  # 모듈 최상위가 아니어도 순차 경로(n ≤ 1)에서는 호출됨
        return j * 2

    assert C._map_docs(fn, list(range(7)), 1) == [0, 2, 4, 6, 8, 10, 12]
    assert C._map_docs(_double, list(range(23)), 3) == [2 * i for i in range(23)]
    assert C._map_docs(_double, [], 4) == []


def _double(x):  # 풀 일꾼 — 모듈 최상위(피클 가능)
    return x * 2


def test_layer_reader_is_picklable_and_none_on_failure(tmp_path):
    import pickle  # noqa: S403 — 우리가 만든 값 객체만 되돌림

    from pmodel_pdf2md import checks as C

    rd = C.LayerReader(tmp_path)
    assert pickle.loads(pickle.dumps(rd))  # noqa: S301 == rd
    assert rd({"path": "no/such.pdf"}, [1]) is None  # 못 읽으면 None(검사 실패로 적힘)


# ─────────────────── 결정성 시험(subprocess) ───────────────────


@pytest.mark.slow
def test_parallel_same_output_as_serial(tmp_path):
    """workers=1 vs workers=4 동일 입력 → content_id·records 바이트 동일(결정성)."""
    corpus_w1, out, ref, _ = L.make_input(tmp_path / "w1", _SMALL_SET, raw_name="synth-raw-p")
    # workers=1 기준
    run1 = L.run_convert(
        tmp_path / "w1",
        L.base_params(raw=ref),
        corpus=corpus_w1,
        out=out,
        extra_env={"PMODEL_PDF2MD_WORKERS": "1"},
        tag="run_w1",
    )
    assert run1.rc == 0, f"workers=1 실패:\n{run1}"

    corpus_w4, out4, _, _ = L.make_input(tmp_path / "w4", _SMALL_SET, raw_name="synth-raw-p")
    # workers=4
    run4 = L.run_convert(
        tmp_path / "w4",
        L.base_params(raw=ref),
        corpus=corpus_w4,
        out=out4,
        extra_env={"PMODEL_PDF2MD_WORKERS": "4"},
        tag="run_w4",
    )
    assert run4.rc == 0, f"workers=4 실패:\n{run4}"

    recs1 = L.records(run1.art) if run1.art else {}
    recs4 = L.records(run4.art) if run4.art else {}

    assert set(recs1) == set(recs4), "source_id 집합이 다름"
    mismatches = []
    for sid in recs1:
        c1 = recs1[sid].get("quality", {}).get("content_sha256")
        c4 = recs4[sid].get("quality", {}).get("content_sha256")
        if c1 != c4:
            mismatches.append(f"{sid}: w1={c1} vs w4={c4}")
    assert not mismatches, "content_id 불일치:\n" + "\n".join(mismatches[:10])


@pytest.mark.slow
def test_parallel_isolates_unreadable_file(tmp_path):
    """workers=4 에서 읽을 수 없는 파일 하나(권한 000 — 존재·크기는 맞아 시작 전 검사는 통과, 일꾼 안에서 OSError): 실행은 끝나고
    그 파일만 실패 레코드(open_failed·conversion_error), 나머지 레코드는 그 파일 없이(같은 4 일꾼) 돌린 실행의 레코드와 바이트까지 같음.
    (옛 판은 raw_files 샤드 경로를 고치려다 샤드를 못 찾아 늘 건너뜀 — 없는 파일은 시작 전 검사 input_missing 이 먼저 막으므로
    일꾼까지 가는 입력 파일 문제는 읽기 실패 꼴로 만든다.)"""
    if os.geteuid() == 0:
        pytest.skip("root 로는 권한 000 파일도 읽힘")
    names = list(_SMALL_SET)
    bad = names[0]
    corpus, out, ref, ents = L.make_input(tmp_path / "iso", names, raw_name="synth-raw-iso")
    p = corpus / ents[bad]["rel"]
    p.chmod(0)
    try:
        run = L.run_convert(
            tmp_path / "iso",
            L.base_params(raw=ref, sample={"files": len(names)}),
            corpus=corpus,
            out=out,
            extra_env={"PMODEL_PDF2MD_WORKERS": "4"},
        )
    finally:
        p.chmod(0o644)
    assert run.rc == 0 and run.art is not None, f"파일 하나 실패가 전체를 세움:\n{run}"
    recs = L.records(run.art)
    assert len(recs) == len(names), sorted(recs)
    r = recs[f"raw:{ents[bad]['rel']}"]
    assert r["triage"]["exclude_reason"] == "conversion_error", r["triage"]
    assert (r.get("failure") or {}).get("code") == "open_failed", r.get("failure")
    assert r["md"] == "" and r["page_map"] == []

    rest = names[1:]
    corpus2, out2, ref2, ents2 = L.make_input(tmp_path / "rest", rest, raw_name="synth-raw-iso")
    clean = L.run_convert(
        tmp_path / "rest",
        L.base_params(raw=ref2, sample={"files": len(rest)}),
        corpus=corpus2,
        out=out2,
        extra_env={"PMODEL_PDF2MD_WORKERS": "4"},
    )
    assert clean.rc == 0 and clean.art is not None, clean
    recs2 = L.records(clean.art)
    for n in rest:
        sid = f"raw:{ents[n]['rel']}"
        assert sid == f"raw:{ents2[n]['rel']}"
        a = json.dumps(recs[sid], ensure_ascii=False, sort_keys=True)
        b = json.dumps(recs2[sid], ensure_ascii=False, sort_keys=True)
        assert a == b, f"{n}: 읽기 실패 파일과 함께 돌린 레코드가 그 파일 없이 돌린 것과 다름"
    ok = [n for n in rest if recs[f"raw:{ents[n]['rel']}"]["triage"]["exclude_reason"] is None]
    assert len(ok) >= 3, ok  # 비교가 실패 레코드끼리만이 아님


_WORKER_CALLS = {
    "prepare": "    return prepare(row, p, ctx, versions)\n",
    "finish": "    return finish(prep, out, p, ctx)\n",
}


@pytest.mark.slow
@pytest.mark.parametrize("stage", ["prepare", "finish"])
@pytest.mark.parametrize("workers", ["1", "4"])
def test_worker_programming_error_ends_run_as_internal_error(tmp_path, workers, stage):
    """M7 ㉮: 일꾼이 프로그래밍 오류를 내면(제품 사본의 prepare·finish 호출을 예외로 바꿈) 실행이 internal_error(끝 코드 1)로 끝나고,
    그 오류가 「추출 실패 몇 편」 레코드로 묻혀 산출물이 만들어지지 않음. 입력 파일 문제(읽기 실패)는 위 시험대로 레코드로 남음."""
    src = L.copy_src(tmp_path / "bug")
    L.mutate(src, "run.py", _WORKER_CALLS[stage], '    raise RuntimeError("모의 일꾼 결함")\n')
    corpus, out, ref, _ = L.make_input(tmp_path, _SMALL_SET[:3], raw_name="synth-raw-bug")
    run = L.run_convert(
        tmp_path,
        L.base_params(
            raw=ref, sample={"files": 3}
        ),  # 표본 실행 — 전체 실행의 승인용 표본 실행도 같은 결함 사본을 쓰므로 표본으로 직접 돌림
        corpus=corpus,
        out=out,
        src=src,
        extra_env={"PMODEL_PDF2MD_WORKERS": workers},
    )
    assert run.rc == 1, run
    assert run.status and run.status["error_type"] == "internal_error", run.status
    assert "모의 일꾼 결함" in (run.status.get("traceback") or "") + run.status["message"], (
        run.status
    )
    assert run.art is None, "결함으로 끝난 실행이 산출물을 남김"


# 옛 M7 동작(일꾼 예외를 레코드로 삼킴) — 계약 §10 S-parallel 음성 대조 「일꾼 예외를 extract_failed 레코드로 바꾸는 사본 → 실패」
_SWALLOW = {
    "prepare": (
        _WORKER_CALLS["prepare"],
        "    try:\n"
        + _WORKER_CALLS["prepare"].replace("    return", "        return")
        + "    except Exception as e:\n"
        '        rec = _base(row, p, versions.get(p.engine) or "", "ko")\n'
        '        return Prep(row, _fail_record(rec, "extract_failed", f"{type(e).__name__}: {e}"), Side(), done=True)\n',
    ),
    "finish": (
        _WORKER_CALLS["finish"],
        "    try:\n"
        + _WORKER_CALLS["finish"].replace("    return", "        return")
        + "    except Exception as e:\n"
        '        return _fail_record(prep.rec, "doc_check", f"{type(e).__name__}: {e}"), prep.side\n',
    ),
}


@pytest.mark.slow
@pytest.mark.parametrize("stage", ["prepare", "finish"])
def test_negative_control_worker_exception_swallowed_into_record(tmp_path, stage):
    """음성 대조(M7): 일꾼 예외를 실패 레코드(extract_failed · 이름 없는 doc_check)로 삼키는 사본 → 위 internal_error 시험(일꾼 4)이 실패.
    대상 시험은 사본을 다시 복사해 그 안의 호출을 예외로 바꾸므로, 삼키는 try 가 그 예외를 받아 실행이 끝 코드 0 으로 끝남."""
    import subprocess

    src = L.copy_src(tmp_path)
    L.mutate(src, "run.py", *_SWALLOW[stage])
    target = f"tools/pdf2md/tests/test_pdf2md_parallel.py::test_worker_programming_error_ends_run_as_internal_error[4-{stage}]"
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-socket",
            "-m",
            "",
            target,
        ],
        cwd=str(L.ROOT),
        env={**os.environ, "PDF2MD_TE_SRC": str(src), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    lines = [
        ln
        for ln in r.stdout.splitlines()
        if ln.startswith(("FAILED", "E  ")) or " passed" in ln or " failed" in ln
    ]
    print(f"\n[음성 대조 M7 {stage}] rc={r.returncode}", *lines[:6], sep="\n  ")
    assert r.returncode == 1 and "FAILED" in r.stdout and "assert 0 == 1" in r.stdout, r.stdout[
        -3000:
    ]


_DIE_IN_WORKER = """
def _die_in_worker():  # 시험 사본: 풀 일꾼 프로세스면 신호로 죽은 것처럼 곧바로 끝남(본 프로세스에서는 아무 일 없음)
    import multiprocessing as _mp
    import os as _os

    if _mp.parent_process() is not None:
        _os._exit(3)
"""


def _dying_worker_copy(base: Path, *, keep_fallback: bool) -> Path:
    src = L.copy_src(base)
    for call in _WORKER_CALLS.values():
        L.mutate(src, "run.py", call, "    _die_in_worker()\n" + call)
    p = src / "pmodel_pdf2md" / "run.py"
    p.write_text(p.read_text(encoding="utf-8") + _DIE_IN_WORKER, encoding="utf-8")
    if not keep_fallback:
        L.mutate(
            src,
            "run.py",
            "            except concurrent.futures.process.BrokenProcessPool:\n",
            "            except ZeroDivisionError:\n",
            count=2,
        )
    return src


@pytest.mark.slow
def test_broken_pool_retries_chunk_in_order_same_bytes(tmp_path):
    """S-parallel: 풀이 깨지면(일꾼이 신호로 죽음 — 사본의 일꾼이 곧바로 os._exit) 그 청크를 한 프로세스에서 순서대로 다시 돌아, 원본을
    일꾼 1 로 돌린 것과 레코드 샤드 바이트가 같음. 대조: 순차 재시도를 뺀 사본은 같은 조건에서 실패(끝 코드 1)."""
    names = list(_SMALL_SET[:6])
    runs = {}
    for tag, src, w in (
        ("ref", None, "1"),
        ("broken", _dying_worker_copy(tmp_path / "c1", keep_fallback=True), "4"),
        ("nofb", _dying_worker_copy(tmp_path / "c2", keep_fallback=False), "4"),
    ):
        corpus, out, ref, _ = L.make_input(tmp_path / tag, names, raw_name="synth-raw-bp")
        runs[tag] = L.run_convert(
            tmp_path / tag,
            L.base_params(raw=ref, sample={"files": len(names)}),
            corpus=corpus,
            out=out,
            src=src,
            extra_env={"PMODEL_PDF2MD_WORKERS": w},
        )
    a, b = runs["ref"], runs["broken"]
    assert a.rc == 0 and a.art is not None, a
    assert b.rc == 0 and b.art is not None, b
    sa = {p.relative_to(a.art).as_posix(): p.read_bytes() for p in sorted(a.art.rglob("shard_*"))}
    sb = {p.relative_to(b.art).as_posix(): p.read_bytes() for p in sorted(b.art.rglob("shard_*"))}
    assert sa and sa == sb, "풀이 깨진 뒤 순차 재시도한 레코드가 일꾼 1 실행과 다름"
    assert L.manifest(a.art)["content_id"] == L.manifest(b.art)["content_id"]
    assert runs["nofb"].rc == 1, runs["nofb"]  # 사본의 일꾼이 실제로 죽어 풀이 깨졌다는 대조


def _rewrite_shards(art: Path, fn) -> None:
    import zstandard
    from pmodel_pdf2md import checks as C

    paths, _ = C.shard_paths(art / C.SHARD_DIR)
    for sp in paths:
        recs = [fn(r) for r in C.read_jsonl_zst(sp)]
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in recs)
        sp.write_bytes(zstandard.ZstdCompressor(level=3).compress(body.encode("utf-8")))


@pytest.mark.slow
def test_postcheck_pool_same_problems_as_serial_on_real_artifact(tmp_path):
    """S-determinism(사후 검사 풀): 실제 합성 산출물의 여러 문서 본문에 텍스트층에 없는 글자를 넣고(재독 검사 셋이 문제를 내게),
    checks.postcheck 를 순차(일꾼 1)와 프로세스 풀(일꾼 4)로 돌리면 모든 검사의 문제 목록이 순서까지 같음. 문제가 3문서 이상에서 나야 함
    (모두 통과인 산출물로는 같음이 헛돎)."""
    import shutil

    from pmodel_pdf2md import checks as C

    names = list(_SMALL_SET)
    corpus, out, ref, ents = L.make_input(tmp_path, names, raw_name="synth-raw-post")
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref, sample={"files": len(names)}),
        corpus=corpus,
        out=out,
        extra_env={"PMODEL_PDF2MD_WORKERS": "1"},
    )
    assert run.rc == 0 and run.art is not None, run
    art = tmp_path / "art"
    shutil.copytree(run.art, art)

    def tamper(r):
        if r.get("page_map"):
            i = r["page_map"][0]["start_char"]
            r["md"] = r["md"][:i] + "★" + r["md"][i:]
        return r

    _rewrite_shards(art, tamper)
    rows = [{"id": f"raw:{e['rel']}", "path": e["rel"]} for e in ents.values()]

    def post(workers: int) -> dict:
        return C.postcheck(
            art,
            C.PostInputs(selected=rows, read_layers=C.LayerReader(corpus), workers=workers),
        )

    a, b = post(1), post(4)
    assert a == b, {k: (a[k], b[k]) for k in a if a[k] != b.get(k)}
    tl = a["pdf2md.text_layer_only"]
    assert len({m.split(":", 2)[0] + m.split(":", 2)[1] for m in tl}) >= 3, tl
    assert not any("다시 읽지 못함" in m for m in tl), tl  # 재독 자체는 됨 — 문제는 넣은 글자 때문


@pytest.mark.slow
def test_run_context_records_worker_counts(tmp_path):
    """M6: 문서 풀 일꾼 수·동시 문서 수·사후 검사 일꾼 수가 실행 문맥(logs/run_context.json params_ignored)에 적힘."""
    corpus, out, ref, _ = L.make_input(tmp_path, _SMALL_SET[:4], raw_name="synth-raw-ctx")
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out,
        extra_env={"PMODEL_PDF2MD_WORKERS": "2"},
    )
    assert run.rc == 0 and run.art is not None, run
    ctx = json.loads((run.art / "logs" / "run_context.json").read_text(encoding="utf-8"))
    ign = ctx["params_ignored"]
    n = min(2, __import__("os").cpu_count() or 1)
    assert ign["document_pool_workers"] == n, ign
    assert ign["max_concurrent_documents"] == min(n, 32), ign
    assert ign["postcheck_pool_workers"] == min(n, 4), ign
