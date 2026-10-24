# SPDX-License-Identifier: Apache-2.0
"""가짜 엔진·작업자 풀·재시도/쪽 격리 단위 시험(계약 §3.3.4·§3.3.5) — 하위 프로세스 워커를 실제로 띄움."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from pmodel_pdf2md.engine import EngineContext, engine_identity, get_engine, head_tail
from pmodel_pdf2md.engine import fake as F
from pmodel_pdf2md.model import EngineJob

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "make_pdfs.py"


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> dict[str, tuple[Path, dict]]:
    spec = importlib.util.spec_from_file_location("pdf2md_make_pdfs_unit", FIX)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    d = tmp_path_factory.mktemp("fx_engine")
    out = {}
    for name, (data, exp) in mod.build_all().items():
        if name in (
            "two_column",
            "two_column_interleaved",
            "parts",
            "strip",
            "long_40p",
            "line_ends",
        ):
            p = d / exp["file"]
            p.write_bytes(data)
            out[name] = (p, exp)
    return out


def _job(p: Path) -> EngineJob:
    n = len(pdfium.PdfDocument(str(p)))
    return EngineJob(
        job_id=p.stem,
        pdf_path=str(p),
        file_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
        pages=tuple(range(1, n + 1)),
    )


def _run(tmp_path: Path, jobs: list[EngineJob], cache: bool = False, workers: int = 2):
    ctx = EngineContext(
        tier="flash",
        seed=0,
        workdir=tmp_path / "wd",
        repo_root=Path("."),
        cache_dir=(tmp_path / "cache") if cache else None,
        max_workers=workers,
    )
    with get_engine("fake").open(ctx) as s:
        out = {o.job_id: o for o in s.run_many(jobs)}
        return out, s


def _body(o) -> list[str]:
    return [b.content for p in o.result.pages for b in p.blocks if b.type == "text"]


def test_two_column_order_and_quirks(tmp_path: Path, built: dict) -> None:
    out, s = _run(
        tmp_path, [_job(built["two_column"][0]), _job(built["strip"][0]), _job(built["parts"][0])]
    )
    assert s.run_context["engine"] == "fake" and set(out) == {"two_column", "strip", "parts"}
    exp = built["two_column"][1]["pages"]["kept"]
    body = _body(out["two_column"])
    want = [p for k in sorted(exp, key=int) for p in exp[k]["body"]]
    assert body == want  # 왼쪽 단 → 오른쪽 단, 쪽 순
    assert F.OCR_MARK in " ".join(_body(out["strip"]))  # 버릇 ②
    parts = out["parts"].result
    types = {b.type for p in parts.pages for b in p.blocks}
    assert {"header", "footer", "page_number"} <= types
    assert (
        parts.pages[1].blocks[[b.type for b in parts.pages[1].blocks].index("text")].continues_prev
        is True
    )
    assert out["two_column"].first_ok and not out["two_column"].cache_hit


def test_interleaved_columns_follow_engine_order(tmp_path: Path, built: dict) -> None:
    p, exp = built["two_column_interleaved"]
    out, _ = _run(tmp_path, [_job(p)])
    want = [
        x for k in sorted(exp["pages"]["kept"], key=int) for x in exp["pages"]["kept"][k]["body"]
    ]
    assert _body(out[p.stem]) == want


def test_deterministic(tmp_path: Path, built: dict) -> None:
    j = _job(built["parts"][0])
    a, _ = _run(tmp_path / "a", [j])
    b, _ = _run(tmp_path / "b", [j])
    assert a[j.job_id].result.to_dict() == b[j.job_id].result.to_dict()


def test_cache_hit_skips_engine(tmp_path: Path, built: dict) -> None:
    j = _job(built["parts"][0])
    a, s1 = _run(tmp_path, [j], cache=True)
    b, s2 = _run(tmp_path, [j], cache=True)
    assert (
        not a[j.job_id].cache_hit and b[j.job_id].cache_hit and s2.pool is None
    )  # 워커를 띄우지 않음
    assert a[j.job_id].result.to_dict() == b[j.job_id].result.to_dict()


def test_fault_range_isolates_30_pages(
    tmp_path: Path, built: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    j = _job(built["long_40p"][0])
    monkeypatch.setenv(F.FAULT_ENV, f"{j.file_sha256[:12]}:range:35")
    out, s = _run(tmp_path, [j, _job(built["parts"][0])])
    o = out[j.job_id]
    assert o.failed_pages == list(range(31, 41)) and o.failure is None
    assert [p.page for p in o.result.pages] == list(range(1, 31))
    assert not o.first_ok and not o.retry_ok
    assert out["parts"].first_ok  # 다른 파일은 영향 없음
    assert "+fault:" in s.versions["fake"]  # 손잡이가 판 문자열에 → 캐시 키가 갈림


def test_fault_crash_then_retry_ok(
    tmp_path: Path, built: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    j = _job(built["long_40p"][0])
    monkeypatch.setenv(F.FAULT_ENV, f"{j.file_sha256[:12]}:crash")
    out, _ = _run(tmp_path, [j])
    o = out[j.job_id]
    assert o.retry_ok and o.failed_pages == [] and o.attempts[0]["kind"] == "crash"
    assert [p.page for p in o.result.pages] == list(range(1, 41))


def test_failure_log_is_head_60_tail_40() -> None:
    lines = [f"줄 {i}" for i in range(500)]
    out = head_tail(lines)
    assert len(out) == 100 and out[:60] == lines[:60] and out[60:] == lines[-40:]
    assert head_tail(lines[:30]) == lines[:30]


def test_fault_hang_times_out(tmp_path: Path, built: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    j = _job(built["parts"][0])
    monkeypatch.setenv(F.FAULT_ENV, f"{j.file_sha256[:12]}:hang")
    monkeypatch.setenv(F.DEADLINE_ENV, "1")
    out, _ = _run(tmp_path, [j])
    o = out[j.job_id]
    assert o.failure is not None and o.failure.code == "engine_timeout" and o.result is None
    assert o.failed_pages == [1, 2, 3] and o.timeouts == 2


def test_identity_without_workers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = EngineContext(tier="flash", seed=3, workdir=tmp_path / "wd", repo_root=Path("."))
    ident = engine_identity("fake", ctx)
    assert ident == {
        "engine": "fake",
        "versions": F.versions(),
        "weights_lock_sha256": None,
        "tier": "flash",
        "seed": 3,
    }
    monkeypatch.setenv(F.FAULT_ENV, "abc:hang")
    monkeypatch.setenv(F.DEADLINE_ENV, "2")
    assert F.versions()["fake"] == "fake-1+fault:abc:hang+deadline:2"


def test_empty_job_and_registry(tmp_path: Path) -> None:
    j = EngineJob(job_id="x", pdf_path="/nonexistent.pdf", file_sha256="0" * 64, pages=())
    out, _ = _run(tmp_path, [j])
    assert out["x"].result is None and out["x"].attempts == []
    with pytest.raises(KeyError):
        get_engine("nope")
