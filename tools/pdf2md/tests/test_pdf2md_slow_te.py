# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, T201, RUF001, E501 — 늦은 import, 음성 대조 출력, 한글 문장
"""반복 실행이 필요한 종단 시험(slow — 기본 묶음 밖, 전체 명령 -m "not gpu and not network" 에서 돎).

S-engine-fault(hang·crash·range) · S-cache · partial 재개 · S-determinism · S-portable · S-pilot-mode · S-legacy(종단) ·
S-version(종단). 모두 engine = fake, 네트워크 차단.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from collections import Counter

import pdf2md_te_lib as L
import pytest

pytestmark = pytest.mark.slow

FAST_DEADLINE = {"PMODEL_PDF2MD_FAKE_DEADLINE_S": "2"}


def _sha12(name):
    return L.expect()[name]["sha256"][:12]


def _rec(run, ents, name):
    return L.records(run.art)[f"raw:{ents[name]['rel']}"]


# ── S-engine-fault ────────────────────────────────────────────────────────────────────────────────────────────


def test_fault_hang_times_out_after_retry(tmp_path):
    """hang: 시간 상한 → 재시도(새 워커, 30쪽 범위) → 모든 범위 초과 → conversion_timeout·engine_timeout, 실패 로그 남김. 다른 파일은 그대로."""
    corpus, out, ref, ents = L.make_input(tmp_path, ["two_column", "invisible_text"])
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out,
        extra_env={L.FAKE_FAULT_ENV: f"{_sha12('two_column')}:hang", **FAST_DEADLINE},
    )
    assert run.rc == 0, run
    r = _rec(run, ents, "two_column")
    assert (
        r["triage"]["exclude_reason"] == "conversion_timeout"
        and r["failure"]["code"] == "engine_timeout"
    ), r["triage"]
    assert _rec(run, ents, "invisible_text")["triage"]["exclude_reason"] is None
    m = L.measures(run.art)["pdf2md.engine_runs"]
    assert m["timeouts"] >= 2 and m["failed"] >= 1, m
    logs = sorted((run.art / "logs/engine_failures").glob("*.log"))
    assert logs, "엔진 실패 기록(앞 60줄 + 뒤 40줄)이 없다(§3.3.4 ③)"
    assert str(tmp_path) not in logs[0].read_text(encoding="utf-8"), "실패 기록에 절대경로"
    assert L.manifest(run.art)["producer"]["engine_versions"]["fake"].startswith("fake-1+fault:"), (
        "고장 손잡이가 판 문자열에 붙어야 함(캐시 키 분리)"
    )


def test_fault_crash_once_then_retry_ok(tmp_path):
    corpus, out, ref, ents = L.make_input(tmp_path, ["two_column"])
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out,
        extra_env={L.FAKE_FAULT_ENV: f"{_sha12('two_column')}:crash", **FAST_DEADLINE},
    )
    assert run.rc == 0, run
    assert _rec(run, ents, "two_column")["triage"]["exclude_reason"] is None
    m = L.measures(run.art)["pdf2md.engine_runs"]
    assert m["retry_ok"] == 1 and m["first_ok"] == 0 and m["failed"] == 0, m


def test_fault_range_isolates_only_that_30_page_range(tmp_path):
    """range:35 on 40쪽: 시도 1 실패 → 시도 2 범위 1~30 성공·31~40 실패 → 그 10쪽만 engine_failed, 나머지 30쪽 남음."""
    corpus, out, ref, ents = L.make_input(tmp_path, ["long_40p"])
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out,
        extra_env={L.FAKE_FAULT_ENV: f"{_sha12('long_40p')}:range:35", **FAST_DEADLINE},
    )
    assert run.rc == 0, run
    r = _rec(run, ents, "long_40p")
    assert r["triage"]["exclude_reason"] is None
    assert {x["page"]: x["reason"] for x in r["pages_excluded"]} == dict.fromkeys(
        range(31, 41), "engine_failed"
    )
    assert [x["page"] for x in r["page_map"]] == list(range(1, 31))
    led = L.measures(run.art)["pdf2md.ledger"]
    assert led["pages_excluded"].get("engine_failed") == 10, led
    assert L.measures(run.art)["pdf2md.engine_runs"]["pages_isolated"] == 10


# ── S-cache ─────────────────────────────────────────────────────────────────────────────────────────────────


CACHE_SET = ["two_column", "mixed_10p", "strip"]


def test_engine_cache_hits_and_misses(tmp_path):
    """같은 입력 두 번(다른 출력 자리, 같은 work) → 두 번째 엔진 호출 0·같은 content_id. 등급을 바꾸면 미적중."""
    corpus, out, ref, _ = L.make_input(tmp_path, CACHE_SET)
    w = tmp_path / "work"
    a = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out, work=w, tag="a")
    out2 = tmp_path / "out2"
    shutil.copytree(out / "ingest", out2 / "ingest")
    b = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out2, work=w, tag="b")
    assert a.rc == 0 and b.rc == 0, (a, b)
    ra, rb = L.measures(a.art)["pdf2md.engine_runs"], L.measures(b.art)["pdf2md.engine_runs"]
    assert ra["cache_hits"] == 0 and rb["cache_hits"] == len(CACHE_SET), (ra, rb)
    assert rb["calls"] == 0 or rb["calls"] == rb["cache_hits"], rb
    assert L.manifest(a.art)["content_id"] == L.manifest(b.art)["content_id"]
    out3 = tmp_path / "out3"
    shutil.copytree(out / "ingest", out3 / "ingest")
    c = L.run_convert(
        tmp_path, L.base_params(raw=ref, tier="standard"), corpus=corpus, out=out3, work=w, tag="c"
    )
    assert c.rc == 0, c
    assert L.measures(c.art)["pdf2md.engine_runs"]["cache_hits"] == 0, "등급이 바뀌었는데 캐시 적중"


def test_engine_cache_survives_merge_rule_change(tmp_path):
    """병합 규칙(도구 상수)만 바꾼 사본으로 다시 돌리면 엔진 캐시 적중(GPU 를 다시 쓰지 않고 CPU 로 다시 렌더 — v1 I2)."""
    corpus, out, ref, _ = L.make_input(tmp_path, CACHE_SET)
    w = tmp_path / "work"
    a = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out, work=w, tag="a")
    src = L.copy_src(tmp_path / "rules")
    L.mutate(src, "merge.py", "BBOX_MARGIN = 0.005", "BBOX_MARGIN = 0.006")
    out2 = tmp_path / "out2"
    shutil.copytree(out / "ingest", out2 / "ingest")
    b = L.run_convert(
        tmp_path, L.base_params(raw=ref), corpus=corpus, out=out2, work=w, src=src, tag="b"
    )
    assert a.rc == 0 and b.rc == 0, (a, b)
    assert L.manifest(a.art)["derivation_key"] != L.manifest(b.art)["derivation_key"], (
        "소스가 바뀌었는데 derivation_key 가 같음"
    )
    rb = L.measures(b.art)["pdf2md.engine_runs"]
    assert rb["cache_hits"] == len(CACHE_SET), f"병합 규칙만 바꿨는데 엔진 캐시 미적중: {rb}"


# ── partial 재개 ────────────────────────────────────────────────────────────────────────────────────────────


def _many(base, n=34):
    """청크(32개) 둘이 되게 같은 바이트 파일 n 개(이름만 다름)."""
    corpus, out = base / "corpus", base / "out"
    ents = L.RAW.write_corpus(corpus, ["two_column"])
    e0 = ents["two_column"]
    rows = []
    for i in range(n):
        rel = f"{L.RAW.SUBDIR}/dup_{i:02d}.pdf"
        shutil.copy2(corpus / e0["rel"], corpus / rel)
        rows.append(L.RAW.raw_row(dict(e0, rel=rel)))
    (corpus / e0["rel"]).unlink()
    ref = L.RAW.write_raw_files(out, rows)
    return corpus, out, ref


def test_partial_resume_after_crash(tmp_path):
    """청크 1 뒤 죽음(끝 코드 75, manifest 없음) → 같은 명령 다시 → 끝난 청크 건너뜀(resumed_from)·결과는 끊김 없는 실행과 같은 content_id."""
    corpus, out, ref = _many(tmp_path / "a")
    p = L.base_params(raw=ref)
    r1 = L.run_convert(
        tmp_path / "a",
        p,
        corpus=corpus,
        out=out,
        extra_env={"PMODEL_PDF2MD_CRASH_AFTER": "1"},
        tag="r1",
    )
    assert r1.rc == 75, r1
    assert not (out / "pdf2md" / L.OUT_NAME).exists() or not any(
        (d / "manifest.json").exists()
        for d in (out / "pdf2md" / L.OUT_NAME).iterdir()
        if d.is_dir()
    ), "죽은 실행이 완성본을 남김"
    r2 = L.run_convert(tmp_path / "a", p, corpus=corpus, out=out, tag="r2")
    assert r2.rc == 0, r2
    m2 = L.manifest(r2.art)
    assert m2["resumed_from"], "재개한 실행인데 manifest resumed_from 이 비었다"
    corpus_b, out_b, ref_b = _many(tmp_path / "b")
    clean = L.run_convert(
        tmp_path / "b", L.base_params(raw=ref_b), corpus=corpus_b, out=out_b, tag="clean"
    )
    assert clean.rc == 0, clean
    assert L.manifest(clean.art)["content_id"] == m2["content_id"], (
        "재개 결과가 끊김 없는 실행과 다름"
    )


# ── S-determinism · S-portable ──────────────────────────────────────────────────────────────────────────────


DET_SET = [
    "two_column",
    "parts",
    "line_ends",
    "strip",
    "spacing_mix",
    "mixed_10p",
    "drm",
    "scan_only",
]


def _strip_time(m):
    return {
        k: v
        for k, v in m.items()
        if k not in ("pdf2md.wall_seconds", "pdf2md.peak_rss_mb", "pdf2md.gpu_seconds")
    }


def test_determinism_two_runs_same_bytes(tmp_path):
    """fake 엔진으로 두 번(엔진 캐시 끔, 출력·work 다름) → 같은 content_id·derivation_key, 레코드 샤드 바이트 같음, 시간 밖 measures 같음."""
    corpus, out, ref, _ = L.make_input(tmp_path, DET_SET)
    env = {L.NO_CACHE_ENV: "1"}
    a = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out,
        work=tmp_path / "wa",
        extra_env=env,
        tag="a",
    )
    out2 = tmp_path / "out2"
    shutil.copytree(out / "ingest", out2 / "ingest")
    b = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out2,
        work=tmp_path / "wb",
        extra_env=env,
        tag="b",
    )
    assert a.rc == 0 and b.rc == 0, (a, b)
    ma, mb = L.manifest(a.art), L.manifest(b.art)
    assert ma["content_id"] == mb["content_id"], "렌더가 결정적이지 않음"
    assert ma["derivation_key"] == mb["derivation_key"]
    for f in sorted((a.art / "documents").iterdir()):
        assert f.read_bytes() == (b.art / "documents" / f.name).read_bytes(), f.name
    assert _strip_time(L.measures(a.art)) == _strip_time(L.measures(b.art))


def test_portable_two_repos_same_content_id(tmp_path):
    """S-portable: 서로 다른 절대경로의 두 저장소(제품 사본·corpus·출력·work 모두 다른 자리) → 같은 content_id, 산출물에 절대경로 없음."""
    ids = []
    for tag, deep in (("a", "x"), ("b", "y/z/w")):
        base = tmp_path / tag / deep
        repo, src = L.make_repo(base / "repo")
        corpus, out, ref, _ = L.make_input(base, DET_SET)
        run = L.run_convert(
            base,
            L.base_params(raw=ref),
            corpus=corpus,
            out=out,
            src=src,
            cwd=repo,
            extra_env={L.NO_CACHE_ENV: "1"},
            tag=tag,
        )
        assert run.rc == 0, run
        m = L.manifest(run.art)
        ids.append((m["content_id"], m["derivation_key"]))
        for f in sorted(run.art.rglob("*")):
            if f.is_file() and f.name != "run_context.json":
                data = f.read_bytes()
                if f.suffix == ".zst":
                    import zstandard

                    data = zstandard.ZstdDecompressor().stream_reader(data).read()
                t = data.decode("utf-8", "replace")
                assert str(base) not in t and str(L.ROOT) not in t, f"{f.name} 에 절대경로"
    assert ids[0] == ids[1], f"자리만 다른 두 저장소의 결과가 다름: {ids}"


# ── S-pilot-mode ────────────────────────────────────────────────────────────────────────────────────────────

PILOT_SET = ["two_column", "invisible_text", "scan_only"]


def _pilot(
    tmp_path, *, bad_sha=(), names=PILOT_SET, sample_n=None, raw=None, extra=None, scripts=None
):
    base = tmp_path / "p"
    repo, src = L.make_repo(base / "repo")
    corpus = base / "corpus"
    ents = L.RAW.write_corpus(corpus, names)
    sel = L.RAW.selection_tsv(list(ents.values()), bad_sha=set(bad_sha), scripts=scripts)
    rel = "recipes/police/pilots/synth_pilot.tsv"
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_bytes(sel)
    p = L.base_params(**L.RAW.pilot_params(rel, sel))
    if sample_n is not False:
        p["sample"] = {"files": sample_n or len(names)}
    if raw is not None:
        p["raw"] = raw
    p.update(extra or {})
    run = L.run_convert(base, p, corpus=corpus, out=base / "out", src=src, cwd=repo)
    return run, ents, sel


def test_pilot_mode_bad_sha_stops(tmp_path):
    run, _, _ = _pilot(tmp_path, bad_sha=["invisible_text"])
    assert run.rc == 2 and "pilot_selection_invalid" in run.codes(), run


def test_pilot_mode_converts_sample_artifact(tmp_path):
    """바른 목록 → 변환, 표본 산출물(status.sample.json)·parents 비고·source_inventory.sidecars 에 목록 sha256·source_id = raw:<경로>·장부 rows_in = 목록 행."""
    run, ents, sel = _pilot(tmp_path)
    assert run.rc == 0, run
    assert (run.run_dir / "status.sample.json").is_file()
    m = L.manifest(run.art)
    assert m["parents"] == [] and m["rights"] == L.RAW.RIGHTS_OK
    sys.path.insert(0, str(L.ROOT / "packages/pmodel-core/src"))
    from pmodel_core import manifest as M

    body = M.read_resolved_config(run.art / "resolved_config.yaml")["body"]
    inv = body.get("source_inventory") or {}
    side = inv.get("sidecars") or []
    assert {
        "path": "recipes/police/pilots/synth_pilot.tsv",
        "sha256": hashlib.sha256(sel).hexdigest(),
    } in side, inv
    assert inv.get("files") == len(PILOT_SET), inv
    assert M.is_sample_artifact(m, run.art)
    recs = L.records(run.art)
    assert set(recs) == {f"raw:{e['rel']}" for e in ents.values()}
    led = L.measures(run.art)["pdf2md.ledger"]
    assert led["rows_in"] == 3 and led["rows_not_routed"] == 0, led


def test_pilot_mode_requires_sample(tmp_path):
    run, _, _ = _pilot(tmp_path, sample_n=False)
    assert run.rc == 2 and "pilot_requires_sample" in run.codes(), run


def test_pilot_mode_sample_count_must_match_list(tmp_path):
    run, _, _ = _pilot(tmp_path, sample_n=2)
    assert run.rc == 2 and set(run.codes()) & {
        "pilot_selection_invalid",
        "pilot_requires_sample",
    }, run


def test_pilot_mode_with_raw_is_not_applicable(tmp_path):
    run, _, _ = _pilot(
        tmp_path,
        raw={
            "ref": "art://ingest/x@v1",
            "content_id": "merkle:sha256:" + "0" * 64,
            "path": "<output>/ingest/x/000000000000",
        },
    )
    assert run.rc == 2 and "param_not_applicable" in run.codes(), run


# ── S-legacy(종단) ──────────────────────────────────────────────────────────────────────────────────────────


def test_legacy_revive_false_end_to_end(tmp_path):
    corpus, out, ref, ents = L.make_input(tmp_path, ["legacy_short", "long_text"])
    run = L.run_convert(
        tmp_path, L.base_params(raw=ref, revive_prior_ocr_only=False), corpus=corpus, out=out
    )
    assert run.rc == 0, run
    r = _rec(run, ents, "legacy_short")
    leg = L.expect()["legacy_short"]["legacy"]
    assert r["triage"]["exclude_reason"] == "ocr_only" and set(leg["flags_include"]) <= set(
        r["triage"]["flags"]
    ), r["triage"]
    assert {str(x["page"]): x["reason"] for x in r["pages_excluded"]} == leg["pages_excluded"]
    assert r["quality"]["file_class"] == "prior_ocr_only"
    assert _rec(run, ents, "long_text")["triage"]["exclude_reason"] is None
    assert L.measures(run.art)["pdf2md.file_classes"]["prior_ocr_only"] == 1


# ── S-version(종단) ─────────────────────────────────────────────────────────────────────────────────────────


def fake_engine_python(d, mineru_version=None):
    """엔진 환경 파이썬 자리에 둘 가짜 — 어떤 인자로 불려도 판 탐침 꼴 JSON 한 줄(mineru = mineru_version)을 냄. 불린 횟수를 파일에 적음."""
    mineru_version = (
        mineru_version or L.lock_mineru()
    )  # 설치 판 = 엔진 lock 판(잠금 대조에는 안 걸리고 설정 판 대조만 보게)
    d.mkdir(parents=True, exist_ok=True)
    calls = d / "calls.log"
    doc = {
        "python": "3.12.0",
        "versions": {
            "mineru": mineru_version,
            "docvortex": "0",
            "mineru-vl-utils": "0",
            "vllm": "0",
            "torch": "0",
            "pypdfium2": "5.14.0",
        },
        "licenses": {},
    }
    p = d / "python"
    p.write_text(
        f"#!/bin/sh\necho \"$1 $2 $3\" >> '{calls}'\necho '{json.dumps(doc)}'\n", encoding="utf-8"
    )
    p.chmod(0o755)
    return p, calls


def test_engine_version_mismatch_stops_before_running(tmp_path):
    """S-version: 엔진 파이썬이 잠금 판(4.0.12)이라 답하는데 설정 engine_version = 4.0.11 → engine_version_mismatch(끝 코드 2, 「설정 판」 문장),
    실행 안 함(워커를 띄우지 않음). 설치 판 = 잠금 판이라 잠금 대조로는 안 잡히고 설정 판 대조만이 잡는다."""
    corpus, out, ref, _ = L.make_input(tmp_path, ["two_column"])
    py, calls = fake_engine_python(tmp_path / "fakeenv")
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref, engine="mineru", engine_version="4.0.11"),
        corpus=corpus,
        out=out,
        extra_env={L.ENGINE_PY_ENV: str(py)},
    )
    assert run.rc == 2 and "engine_version_mismatch" in run.codes(), run
    st = json.dumps(run.status, ensure_ascii=False)
    assert "4.0.11" in st and L.lock_mineru() in st and "설정 판" in st, st
    assert not (out / "pdf2md").exists() or not list((out / "pdf2md").rglob("manifest.json"))
    lines = calls.read_text().splitlines() if calls.exists() else []

    # 판 탐침만 허용: 옛 꼴 `-I -c <코드>`, 판 1.5 꼴 `-I <…>/engine/worker.py --probe`(PD54 — 탐침 코드를 worker.py 로 옮김)
    def is_probe(x):
        return x.startswith("-I -c") or (
            x.startswith("-I ")
            and x.split()[1].endswith("engine/worker.py")
            and x.endswith("--probe")
        )

    assert lines and all(is_probe(x) for x in lines), f"판 탐침 말고 엔진을 실제로 띄움: {lines}"


def test_pilot_mode_uses_selection_script_column(tmp_path):
    """판 1.3: 파일럿 방식은 행마다 선정 목록의 script 열로 글자 판정 — 같은 파일(숫자·라틴만, 한글 0)이 ko 면 한글 빠짐(ocr_only),
    latin 이면 변환(영어 논문이 한글 빠짐으로 빠지지 않게)."""
    out = {}
    for sc in ("ko", "latin"):
        run, ents, _ = _pilot(
            tmp_path / sc, names=["hangul_missing"], scripts={"hangul_missing": sc}
        )
        assert run.rc == 0, run
        r = L.records(run.art)[f"raw:{ents['hangul_missing']['rel']}"]
        out[sc] = (
            r["triage"]["exclude_reason"],
            r["quality"]["file_class"],
            r["quality"]["script"],
        )
    assert out["ko"] == ("ocr_only", "hangul_missing", "ko"), out
    assert out["latin"][0] is None and out["latin"][2] == "latin", out


def test_fake_deadline_knob_splits_cache_key(tmp_path):
    """판 1.3: 가짜 엔진 시간 상한 손잡이(PMODEL_PDF2MD_FAKE_DEADLINE_S) 유무로 엔진 캐시 키·판 문자열이 갈림(손잡이 결과가 섞이지 않게)."""
    corpus, out, ref, _ = L.make_input(tmp_path, ["two_column"])
    w = tmp_path / "work"
    a = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out, work=w, tag="a")
    out2 = tmp_path / "out2"
    shutil.copytree(out / "ingest", out2 / "ingest")
    b = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out2,
        work=w,
        extra_env=FAST_DEADLINE,
        tag="b",
    )
    assert a.rc == 0 and b.rc == 0, (a, b)
    assert L.measures(b.art)["pdf2md.engine_runs"]["cache_hits"] == 0, (
        "손잡이를 켰는데 손잡이 없는 실행의 캐시를 씀"
    )
    va = L.manifest(a.art)["producer"]["engine_versions"]["fake"]
    vb = L.manifest(b.art)["producer"]["engine_versions"]["fake"]
    assert va == "fake-1" and vb != va and "deadline" in vb, (va, vb)
    assert L.manifest(a.art)["derivation_key"] != L.manifest(b.art)["derivation_key"]


# ── 파일 실패 레코드 모양(판 1.4 D2-0185 ④ — 실패 코드마다 md "" · page_map [] · pages_excluded [] · pages_total null) ─────────────


def _failure_shape(r, code_head):
    assert r["failure"]["code"].split(":", 1)[0] == code_head, r["failure"]
    assert (
        r["md"] == ""
        and r["page_map"] == []
        and r["pages_excluded"] == []
        and r["pages_total"] is None
    ), {k: r[k] for k in ("md", "page_map", "pages_excluded", "pages_total")}
    assert r["triage"]["exclude_reason"] in r["triage"]["flags"]


def test_failure_shape_engine_error_all_ranges(tmp_path):
    """range:1 on 2쪽 문서: 시도 1 실패 → 시도 2 범위(1~2)도 실패 → 파일째 conversion_error·engine_error:<종류>, 실패 레코드 모양."""
    corpus, out, ref, ents = L.make_input(tmp_path, ["two_column", "invisible_text"])
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out,
        extra_env={L.FAKE_FAULT_ENV: f"{_sha12('two_column')}:range:1", **FAST_DEADLINE},
    )
    assert run.rc == 0, run
    r = _rec(run, ents, "two_column")
    assert r["triage"]["exclude_reason"] == "conversion_error", r["triage"]
    _failure_shape(r, "engine_error")


def test_failure_shape_engine_timeout(tmp_path):
    corpus, out, ref, ents = L.make_input(tmp_path, ["two_column"])
    run = L.run_convert(
        tmp_path,
        L.base_params(raw=ref),
        corpus=corpus,
        out=out,
        extra_env={L.FAKE_FAULT_ENV: f"{_sha12('two_column')}:hang", **FAST_DEADLINE},
    )
    assert run.rc == 0, run
    r = _rec(run, ents, "two_column")
    assert r["triage"]["exclude_reason"] == "conversion_timeout"
    _failure_shape(r, "engine_timeout")


def test_failure_shape_doc_check_isolates_only_that_document(tmp_path):
    """문서 단위 검사 위반(제품 사본이 한 문서 본문에 제어문자를 넣음) → 그 문서만 conversion_error·doc_check:<검사>, 실패 레코드 모양,
    나머지 문서는 그대로, measure doc_check_failures 에 셈, 실행은 성공(산출물 postcheck 통과)."""
    src = L.copy_src(tmp_path / "dc")
    L.mutate(
        src,
        "run.py",
        "    bad = C.doc_check(rec, by_page)\n",
        '    if "two_column" in rec["id"]:\n        rec["md"] = rec["md"] + "\\x07"\n    bad = C.doc_check(rec, by_page)\n',
    )
    corpus, out, ref, ents = L.make_input(tmp_path, ["two_column", "invisible_text"])
    run = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out, src=src)
    assert run.rc == 0, run
    r = _rec(run, ents, "two_column")
    assert r["triage"]["exclude_reason"] == "conversion_error" and r["failure"]["code"].startswith(
        "doc_check:"
    ), r.get("failure")
    _failure_shape(r, "doc_check")
    assert _rec(run, ents, "invisible_text")["triage"]["exclude_reason"] is None
    dcf = L.measures(run.art)["pdf2md.doc_check_failures"]
    assert dcf.get("pdf2md.no_control_chars") == 1, dcf  # 검사 이름별 위반 문서 수


_DC_MUTATION = (
    "    bad = C.doc_check(rec, by_page)\n",
    '    if "two_column" in rec["id"]:\n        rec["md"] = rec["md"] + "\\x07"\n    bad = C.doc_check(rec, by_page)\n',
)
# 처리 중 셈이 레코드에 남은 결과의 합이어야 하는 measure(M5) — 격리된 문서는 레코드에 남지 않으므로 더하지 않아야 함
_BALANCE_KEYS = (
    "pdf2md.parts",
    "pdf2md.chars_stripped",
    "pdf2md.chars_unplaced",
    "pdf2md.line_ends",
    "pdf2md.inline_spaces",
    "pdf2md.respace",
    "pdf2md.labels",
    "pdf2md.column_order",
    "pdf2md.parts_reclassified",
    "pdf2md.table_cells",
)


def _balance_run(tmp_path, names, *, mutate_dc: bool, drop_counts: bool = True):
    """names 를 변환(mutate_dc = 제품 사본이 two_column* 문서의 본문에 제어문자를 넣어 문서 검사로 격리시킴). drop_counts=False 면
    사본에서 격리 문서의 처리 중 셈을 지우는 호출도 뺌(= 옛 동작)."""
    src = None
    if mutate_dc or not drop_counts:
        src = L.copy_src(tmp_path / "dc")
        if mutate_dc:
            L.mutate(src, "run.py", *_DC_MUTATION)
        if not drop_counts:
            L.mutate(
                src,
                "run.py",
                "        _drop_processing_counts(side)\n",
                "        pass\n",
            )
    corpus, out, ref, ents = L.make_input(tmp_path, names)
    run = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out, src=src)
    assert run.rc == 0, run
    return run, ents


def _balance_measures(run) -> dict:
    m = L.measures(run.art)
    return {k: m[k] for k in _BALANCE_KEYS}


def _record_sums(run) -> dict:
    recs = list(L.records(run.art).values())
    parts: Counter = Counter()
    for r in recs:
        parts.update(pp["role"] for pp in r["page_parts"])
    return {
        "parts": dict(parts),
        "line_ends_recorded": sum(len(r["line_ends"]) for r in recs),
        "pages_with_label": sum(1 for r in recs for it in r["page_map"] if it.get("label")),
    }


def test_measures_count_only_what_survives_in_records(tmp_path):
    """M5: 문서 단위 검사로 격리된 문서(two_column*)의 처리 중 셈은 measure 에 더하지 않음 — 격리가 있는 실행의 measure 는 그 문서를
    처음부터 뺀 실행의 measure 와 같고, 레코드에서 다시 센 수(parts·line_ends.recorded·pages_with_label)와 맞음. doc_check_failures 는 격리를 셈."""
    all_names = list(L.FULL_SET)
    rest = [n for n in all_names if not n.startswith("two_column")]
    assert len(rest) < len(all_names)
    a, _ = _balance_run(tmp_path / "quar", all_names, mutate_dc=True)
    b, _ = _balance_run(tmp_path / "rest", rest, mutate_dc=False)
    ma, mb = _balance_measures(a), _balance_measures(b)
    assert ma == mb, {k: (ma[k], mb[k]) for k in ma if ma[k] != mb[k]}
    sums = _record_sums(a)
    m = L.measures(a.art)
    assert {k: v for k, v in m["pdf2md.parts"].items() if v} == {
        k: v for k, v in sums["parts"].items() if v
    }
    assert m["pdf2md.line_ends"]["recorded"] == sums["line_ends_recorded"], (
        m["pdf2md.line_ends"],
        sums,
    )
    assert m["pdf2md.labels"]["pages_with_label"] == sums["pages_with_label"], (
        m["pdf2md.labels"],
        sums,
    )
    assert sum(m["pdf2md.doc_check_failures"].values()) >= 2  # 격리 수는 그대로 셈
    assert m["pdf2md.ledger"]["files_failed"]["doc_check"] == 2


def test_negative_control_measures_count_quarantined_docs(tmp_path):
    """음성 대조(M5): 격리 문서의 처리 중 셈을 지우지 않는 사본 → 위 대조가 어긋남(measure 가 레코드에 없는 문서의 수를 더함)."""
    all_names = list(L.FULL_SET)
    rest = [n for n in all_names if not n.startswith("two_column")]
    a, _ = _balance_run(tmp_path / "quar", all_names, mutate_dc=True, drop_counts=False)
    b, _ = _balance_run(tmp_path / "rest", rest, mutate_dc=False)
    assert _balance_measures(a) != _balance_measures(b), "옛 동작인데도 같음 — 대조가 무의미"


# ── 엔진 결과 캐시에 넣은 엔진 출력으로 종단(판 1.6 — 가짜 엔진이 내지 않는 표 블록·다른 쪽 크기) ──────────────────────────────


def _rerun_with(tmp_path, names, fn, **over):
    corpus, out, ref, ents = L.make_input(tmp_path, names)
    w = tmp_path / "work"
    a = L.run_convert(
        tmp_path, L.base_params(raw=ref, **over), corpus=corpus, out=out, work=w, tag="a"
    )
    assert a.rc == 0, a
    assert L.tamper_engine_cache(w, fn) >= 1, "바꿀 엔진 결과 캐시가 없음"
    out2 = tmp_path / "out2"
    shutil.copytree(out / "ingest", out2 / "ingest")
    b = L.run_convert(
        tmp_path, L.base_params(raw=ref, **over), corpus=corpus, out=out2, work=w, tag="b"
    )
    assert b.rc == 0, b
    assert L.measures(b.art)["pdf2md.engine_runs"]["cache_hits"] >= 1, "바꾼 캐시를 읽지 않음"
    return b, ents


def _table_page(html):
    e = L.expect()["table_amp"]

    def fn(res):
        for pg in res["pages"]:
            if pg["page"] == 1:
                pg["blocks"] = [
                    {
                        "type": "text",
                        "index": 0,
                        "bbox": L.norm_box(e["body_box"]),
                        "content": e["body"],
                    },
                    {
                        "type": "table",
                        "index": 1,
                        "bbox": L.norm_box(e["table_box"]),
                        "content": "",
                        "html": html,
                    },
                ]
        return res

    return fn


def test_e2e_table_cell_entities_not_isolated(tmp_path):
    """PD41 종단: 표 칸 R&D·Q&A·가<나·x"y 가 든 엔진 표 → 문서가 격리되지 않고(postcheck 통과), 칸은 엔티티로, tables·table_cells 에 셈."""
    html = "<table><tr><td>R&amp;D</td><td>Q&amp;A</td></tr><tr><td>가&lt;나</td><td>x&quot;y</td></tr></table>"
    run, ents = _rerun_with(tmp_path, ["table_amp"], _table_page(html))
    r = L.records(run.art)[f"raw:{ents['table_amp']['rel']}"]
    assert r["triage"]["exclude_reason"] is None, (r["triage"], r.get("failure"))
    assert "R&amp;D" in r["md"] and "Q&amp;A" in r["md"], r["md"]
    assert len(r["tables"]) == 1 and r["tables"][0]["cells"] == 4, r["tables"]
    tc = L.measures(run.art)["pdf2md.table_cells"]
    assert tc["tables"] == 1 and tc["cells"] == 4 and tc["empty_cells"] == 0, tc


def test_e2e_table_without_html_goes_to_unplaced(tmp_path):
    """PD43 종단: HTML 없는 표 블록 → 본문에 넣지 않고 그 자리 글자를 쪽 부속 unplaced 로, measure tables_without_html = 1."""
    run, ents = _rerun_with(tmp_path, ["table_amp"], _table_page(None))
    r = L.records(run.art)[f"raw:{ents['table_amp']['rel']}"]
    assert r["triage"]["exclude_reason"] is None, r["triage"]
    un = L.nonspace("".join(p["text"] for p in r["page_parts"] if p["role"] == "unplaced"))
    cells = L.nonspace("".join(c for row in L.expect()["table_amp"]["cells"] for c in row))
    assert sorted(cells) == sorted(un), (un, cells)
    m = L.measures(run.art)
    assert m["pdf2md.tables_without_html"] == 1 and m["pdf2md.chars_unplaced"] == len(cells), (
        m["pdf2md.tables_without_html"],
        m["pdf2md.chars_unplaced"],
    )


def test_e2e_page_size_mismatch_warns(tmp_path):
    """판 1.6: 엔진 쪽 크기가 텍스트층 쪽 크기와 1pt 넘게 다르면 engine_warning flag·measure page_size_mismatch(쪽 수). 1pt 이내는 경고 없음."""

    def bump(d):
        def fn(res):
            for pg in res["pages"]:
                pg["width_pt"] = pg["width_pt"] + d
            return res

        return fn

    run, ents = _rerun_with(tmp_path, ["two_column"], bump(5.0))
    r = L.records(run.art)[f"raw:{ents['two_column']['rel']}"]
    psm = L.measures(run.art)["pdf2md.page_size_mismatch"]
    assert psm == 2, psm
    assert "engine_warning" in r["triage"]["flags"], (
        f"measure page_size_mismatch = {psm} 인데 레코드 flag engine_warning 없음: {r['triage']}"
    )
    run2, ents2 = _rerun_with(tmp_path / "small", ["two_column"], bump(0.5))
    assert L.measures(run2.art)["pdf2md.page_size_mismatch"] == 0


def test_chars_stripped_share_denominator(tmp_path):
    """판 1.6 chars_stripped: share = 걷어낸 글자 / 엔진 출력 공백 아닌 글자 전부, share_text_blocks = 맞춘 블록만. strip 문서 하나(fake 엔진,
    수식·그림 블록 없음)라 둘이 같고 = 5 / (출력 공백 아닌 글자(본문 + 쪽 부속) + 5)."""
    corpus, out, ref, ents = L.make_input(tmp_path, ["strip"])
    run = L.run_convert(tmp_path, L.base_params(raw=ref), corpus=corpus, out=out)
    assert run.rc == 0, run
    r = L.records(run.art)[f"raw:{ents['strip']['rel']}"]
    kept = L.nonspace("".join(L.page_slices(r).values())) + L.nonspace(
        "".join(p["text"] for p in r["page_parts"])
    )
    cs = L.measures(run.art)["pdf2md.chars_stripped"]
    want = round(5 / (len(kept) + 5), 6)
    assert (
        cs["total"] == 5
        and abs(cs["share"] - want) < 1e-6
        and abs(cs["share_text_blocks"] - want) < 1e-6
    ), (cs, want)


def test_e2e_table_cell_line_break_recorded(tmp_path):
    """판 1.7: 표 칸 안 텍스트층 줄 바뀜(「확인에⏎필요한」, 경계 공백 없음)도 줄끝 규칙 — 칸 글은 「확인에필요한」(엔진이 끼운 공백 없음),
    line_ends 에 그 자리가 있음, 문서는 격리되지 않음(postcheck 통과)."""
    e = L.expect()["table_multiline"]

    def fn(res):
        for pg in res["pages"]:
            if pg["page"] == 1:
                pg["blocks"] = [
                    {
                        "type": "text",
                        "index": 0,
                        "bbox": L.norm_box(e["body_box"]),
                        "content": e["body"],
                    },
                    {
                        "type": "table",
                        "index": 1,
                        "bbox": L.norm_box(e["table_box"]),
                        "content": "",
                        "html": "<table><tr><td>확인에 필요한</td><td>값</td></tr><tr><td>둘째</td><td>칸</td></tr></table>",
                    },
                ]
        return res

    run, ents = _rerun_with(tmp_path, ["table_multiline"], fn)
    r = L.records(run.art)[f"raw:{ents['table_multiline']['rel']}"]
    assert r["triage"]["exclude_reason"] is None, (r["triage"], r.get("failure"))
    md = r["md"]
    assert "확인에필요한" in md and "확인에 필요한" not in md, md
    p = md.index("확인에필요한") + len("확인에")
    assert p in (r.get("line_ends") or []), (
        f"표 칸 안 줄 바뀜 자리 {p} 가 line_ends 에 없음: {r.get('line_ends')}"
    )
