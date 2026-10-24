# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLR2004, T201, PLC0415 — 한글 문자열은 의도, 수는 계약 값, print 는 음성 대조 증거
"""격리·실패 판정·글자 규칙·재개를 가짜 엔진으로(test-engineer, 계약 판 1 — hwp2md.md §3.4·§4.1·§5·§12).

가짜 엔진(fixtures/fake_rhwp.py)은 진짜 rhwp 를 대행하고(행동 대조 탐침 통과) 「대상」 입력에서만 잘못 행동한다 — 그래서
진짜 rhwp 가 있어야 돈다(없는 기계에서는 건너뜀). 문서 셋(HWPX basic·HWPX multi_section·DOCX basic)으로 짧게 돈다.
짝: `test_baseline_all_ok` 가 같은 입력의 양성(모두 표시 없음·오라클 통과)을 보인다.
"""

from __future__ import annotations

import json
import time
import unicodedata

import hwp2md_te_lib as L
import pytest

pytestmark = pytest.mark.usefixtures("tool_installed")

FILES = ("hwpx/basic.hwpx", "hwpx/multi_section.hwpx", "docx/basic.docx")
TARGET = "synthsrc/files/hwpx/basic.hwpx"
NE = 5  # 거의 빈 결과 문턱 — multi_section(약 20자)이 near_empty 로 빠지지 않게(시험 값)


def setup(tmp_path, synth, rhwp, **fake):
    env = L.Env(tmp_path / "r").make()
    c = L.Corpus(env.corpus)
    for k, f in enumerate(FILES):
        c.add(synth / f, f"synthsrc/files/{f}", attached_to=[f"synthsrc:99{k:04d}"])
    d, cid = L.write_raw(env.output, c)
    log = tmp_path / "engine_calls.jsonl"
    target_sha = next(r["sha256"] for r in c.rows if r["path"] == TARGET)
    fake.setdefault("targets", [target_sha])
    env.install_fake(rhwp, log=str(log), **fake)
    return env, c, d, cid, log


def sp(d, cid, **over):
    """표본 실행(문서 셋 전부) — 승인 없이 격리·판정만 봄. 전체 실행이 필요한 시험은 L.approved()."""
    over.setdefault("sample", {"files": len(FILES)})
    over.setdefault("near_empty_chars", NE)
    return L.base_params(d, cid, **over)


def converted(env, params, **kw):
    t0 = time.monotonic()
    r = L.run_convert(env, params, **kw)
    dt = time.monotonic() - t0
    print(f"rc={r.returncode} {dt:.1f}s\n{r.stderr.strip()[-600:]}")
    assert r.returncode == 0, "파일 하나의 변환 실패는 오류가 아님(§10) — 실행은 성공"
    from pmodel_core import manifest as M

    want_sample = params.get("sample") is not None
    arts = [
        a for a in L.md_artifacts(env) if M.is_sample_artifact(M.read_manifest(a), a) == want_sample
    ]
    assert arts, "산출물 없음"
    art = max(arts, key=lambda a: (a / "manifest.json").stat().st_mtime_ns)
    recs = L.by_source(L.read_records(art))
    return art, recs, dt


def oracle(art, c, env):
    fmts = {r["id"]: r["format"] for r in c.rows}
    return L.failures(
        L.artifact_problems(
            art, formats=fmts, near_empty_chars=NE, abs_paths=[str(env.root), str(L.ROOT)]
        )
    )


def calls(log) -> list[dict]:
    return (
        [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
        if log.is_file()
        else []
    )


def corpus_calls(log, c) -> list[dict]:
    shas = {r["sha256"] for r in c.rows}
    return [x for x in calls(log) if x.get("input_sha256") in shas]


def uniq_sleep(tmp_path) -> int:
    import zlib

    return 3000 + zlib.crc32(str(tmp_path).encode()) % 900


def target_rec(recs):
    return recs["raw:" + TARGET]


def others_ok(recs):
    bad = {
        k: r["triage"]
        for k, r in recs.items()
        if k != "raw:" + TARGET and r["triage"]["exclude_reason"]
    }
    assert not bad, f"한 파일의 실패가 다른 파일에 번짐: {bad}"


def test_baseline_all_ok(tmp_path, synth, need_rhwp):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    art, recs, _ = converted(env, sp(d, cid))
    assert sorted(recs) == sorted(r["id"] for r in c.rows)
    assert all(r["triage"]["exclude_reason"] is None for r in recs.values()), {
        k: r["triage"] for k, r in recs.items()
    }
    assert oracle(art, c, env) == {}
    assert L.ledger_problems(L.measures(art), len(recs)) == []


@pytest.mark.parametrize("mode", ["hang", "hang_child"])
def test_timeout_isolated_and_group_killed(tmp_path, synth, need_rhwp, mode):
    nap = uniq_sleep(tmp_path)  # 시험마다 다른 수 — 다른 실행이 남긴 손자와 섞이지 않게
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode=mode, sleep=nap)
    art, recs, dt = converted(env, sp(d, cid, timeout_seconds=2))
    t = target_rec(recs)
    print(f"[음성 대조] {mode} → {t['triage']} {t.get('failure')}")
    assert t["triage"]["exclude_reason"] == "conversion_timeout"
    assert t["failure"]["code"] == "timeout" and t["md"] == "" and t["page_map"] == []
    others_ok(recs)
    assert dt < 60, f"상한 2초인데 {dt:.0f}초 — 시간 상한이 듣지 않음"
    time.sleep(0.5)
    assert (
        L.live_processes_with(f"sleep {nap}") == [] and L.live_processes_with(str(env.engine)) == []
    ), "그룹 전체를 끝내지 않음 — 떠도는 프로세스가 남음(§5.1)"
    assert oracle(art, c, env) == {}
    assert L.measures(art)["hwp2md.failure_codes"].get("timeout") == 1


def test_orphan_pipe_does_not_hang(tmp_path, synth, need_rhwp):
    """엔진은 끝 코드 0 으로 끝났는데 손자가 파이프를 쥠 — 파이프를 끝까지 읽는 구현은 여기서 멈춤(시간 상한으로 풀려야 함)."""
    nap = uniq_sleep(tmp_path)
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="orphan_pipe", sleep=nap)
    art, recs, dt = converted(env, sp(d, cid, timeout_seconds=3))
    print(f"[음성 대조] orphan_pipe → {target_rec(recs)['triage']} {dt:.1f}s")
    assert dt < 60
    assert target_rec(recs)["triage"]["exclude_reason"] in (None, "conversion_timeout")
    time.sleep(0.5)
    assert L.live_processes_with(f"sleep {nap}") == [], (
        "정상 종료 뒤 그룹에 남은 손자도 SIGKILL(§16 ⑤⑥)"
    )


@pytest.mark.parametrize(
    ("mode", "conf", "reason", "code"),
    [
        ("crash", {}, "conversion_error", "rhwp_exit_101"),
        (
            "fail",
            {"code": "UNSUPPORTED_FILE_FORMAT"},
            "conversion_error",
            "UNSUPPORTED_FILE_FORMAT",
        ),
        ("drm", {}, "encrypted", "DRM_PROTECTED"),
        ("no_output", {}, "conversion_error", "engine_no_output"),
    ],
)
def test_engine_failure_marked_not_fatal(tmp_path, synth, need_rhwp, mode, conf, reason, code):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode=mode, **conf)
    art, recs, _ = converted(env, sp(d, cid))
    t = target_rec(recs)
    print(f"[음성 대조] {mode} → {t['triage']} {t.get('failure')}")
    assert t["triage"]["exclude_reason"] == reason and reason in t["triage"]["flags"]
    assert t["failure"]["code"] == code
    assert t["md"] == "" and t["pages_total"] is None
    others_ok(recs)
    assert oracle(art, c, env) == {}
    m = L.measures(art)
    assert (
        m["hwp2md.exclude_reason_counts"].get(reason) == 1
        and m["hwp2md.failure_codes"].get(code) == 1
    )
    assert L.ledger_problems(m, len(recs)) == []


def test_failure_detail_has_no_absolute_path(tmp_path, synth, need_rhwp):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="abs_detail")
    art, recs, _ = converted(env, sp(d, cid))
    det = target_rec(recs)["failure"]["detail"]
    print(f"[음성 대조] detail = {det!r}")
    assert str(env.root) not in det and "/DATA/" not in det and len(det) <= 200
    assert "<corpus>/" + TARGET in det or TARGET not in det, (
        "입력 경로는 <corpus>/<상대경로> 로 바꿈(§5.3)"
    )
    assert "hwp2md.no_absolute_paths" not in oracle(art, c, env)


def test_engine_warning_flag(tmp_path, synth, need_rhwp):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="warn")
    art, recs, _ = converted(env, sp(d, cid))
    t = target_rec(recs)
    assert "engine_warning" in t["triage"]["flags"] and t["triage"]["exclude_reason"] is None
    assert t["quality"].get("engine_warnings", 0) >= 1
    assert L.measures(art)["hwp2md.engine_warnings"] >= 1


def test_c1_control_removed_and_counted(tmp_path, synth, need_rhwp):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="inject_c1")
    art, recs, _ = converted(env, sp(d, cid))
    t = target_rec(recs)
    assert "\u0085" not in json.dumps(t, ensure_ascii=False)
    assert "지어낸" in t["md"], "제어문자만 지우고 글자는 남김"
    assert t["quality"].get("control_removed", 0) >= 1
    assert L.measures(art)["hwp2md.char_issues"]["control_removed"] >= 1
    assert "hwp2md.control_chars" not in oracle(art, c, env)


def test_nfd_engine_output_normalized(tmp_path, synth, need_rhwp):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="inject_nfd")
    art, recs, _ = converted(env, sp(d, cid))
    t = target_rec(recs)
    assert unicodedata.is_normalized("NFC", t["md"]) and "지어낸" in t["md"]
    assert L.measures(art)["hwp2md.char_issues"]["nfc_changed_docs"] >= 1
    assert "text.nfc" not in oracle(art, c, env)


def test_escape_does_not_reach_output_or_corpus(tmp_path, synth, need_rhwp):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="escape")
    before = {p: p.read_bytes() for p in env.corpus.rglob("*") if p.is_file()}
    art, recs, _ = converted(env, sp(d, cid))
    assert list(env.output.rglob("fake-rhwp-escaped.txt")) == []
    assert list(env.corpus.rglob("fake-rhwp-escaped.txt")) == []
    assert {p: p.read_bytes() for p in env.corpus.rglob("*") if p.is_file()} == before, (
        "원천 디렉터리에 씀(§5.1)"
    )


def test_engine_calls_closed_list_ascii_input_name(tmp_path, synth, need_rhwp):
    """§4.1 허용 명령(닫힌 목록) · §5.1 엔진에는 ASCII 임시 이름 input.<format> · DOCX 는 엔진에 가지 않음."""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    converted(env, sp(d, cid))
    allowed = set(L.tool_doc()["engines"]["rhwp"]["allowed_commands"])
    seen = calls(log)
    assert seen, "엔진 호출 기록이 없음(가짜 엔진 자리 <work_dir>/tools/bin/rhwp 를 쓰지 않음?)"
    bad = sorted(
        {
            x["argv"][0]
            for x in seen
            if x["argv"] and x["argv"][0] not in allowed | {"--version", "-V"}
        }
    )
    assert not bad, f"허용 목록 밖 명령: {bad}"
    fmt_by_sha = {r["sha256"]: r["format"] for r in c.rows}
    for x in corpus_calls(log, c):
        fmt = fmt_by_sha[x["input_sha256"]]
        assert fmt in L.RHWP_FORMATS, f"{fmt} 문서가 rhwp 로 감(§4.2)"
        names = [a.rsplit("/", 1)[-1] for a in x["argv"][1:] if not a.startswith("-")]
        assert f"input.{fmt}" in names, f"엔진 입력 이름이 input.{fmt} 가 아님: {x['argv']}"
        assert all(a.isascii() for a in x["argv"]), x["argv"]


def test_work_dir_cleaned(tmp_path, synth, need_rhwp):
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    converted(env, sp(d, cid))
    left = (
        [p for p in (env.work / "hwp2md").rglob("*") if p.is_file()]
        if (env.work / "hwp2md").is_dir()
        else []
    )
    assert left == [], f"파일별 임시 디렉터리를 지우지 않음(§5.1): {left[:5]}"


def test_second_run_reuses_without_engine(tmp_path, synth, need_rhwp):
    """같은 명령 두 번 = 재사용(두 번째는 문서 변환 엔진 호출 0). precheck 의 --version·탐침 호출은 셈에서 뺌."""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    p = L.approved(env, L.base_params(d, cid, near_empty_chars=NE))
    art1, _, _ = converted(env, p)
    n1 = len(corpus_calls(log, c))
    assert n1 > 0
    r = L.run_convert(env, p, run_name="run1")
    assert r.returncode == 0, r.stderr[-600:]
    st = L.status(env)
    assert len(corpus_calls(log, c)) == n1, "두 번째 실행이 문서를 다시 변환함"
    assert st["state"] == "completed" and st.get("cached", {}).get("md") is True
    assert art1 in L.md_artifacts(env) and len(L.md_artifacts(env)) == 2  # 표본 1 + 전체 1


def test_engine_identity_change_rebuilds(tmp_path, synth, need_rhwp):
    """D2-0187 ①: 엔진 정체 = rhwp 판·커밋·탐침 digest. 바이너리 해시만 다른 재빌드(가짜 대행 — 바이트만 다름)에서는
    완성본을 재사용하고(문서 변환 호출 0) 승인도 그대로 유지된다(양성). 계약 개정 전에는 「다시 만듦」이 기대였음(H38)."""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    env.install_real(need_rhwp)
    p = L.approved(env, L.base_params(d, cid, near_empty_chars=NE))
    r = L.run_convert(env, p)
    assert r.returncode == 0, r.stderr[-600:]
    env.install_fake(need_rhwp, log=str(log), mode="passthrough")
    n0 = len(corpus_calls(log, c))
    r = L.run_convert(env, p, run_name="run2")
    print(f"[재빌드] rc={r.returncode} 문서 변환 호출 {len(corpus_calls(log, c)) - n0}")
    assert r.returncode == 0, f"바이너리 해시만 다른 재빌드에서 승인·실행이 막힘: {r.stderr[-600:]}"
    assert len(corpus_calls(log, c)) == n0, "판·커밋·탐침이 같은데 완성본을 재사용하지 않음"
    assert L.status(env, "run2")["cached"]["md"] is True


def test_status_relative_artifact_path(tmp_path, synth, need_rhwp):
    """protocol 1: status.json 의 산출물 경로 = 출력 루트 기준 `<도구>/<이름>/<id 12자>`."""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    art, _, _ = converted(env, L.approved(env, L.base_params(d, cid, near_empty_chars=NE)))
    st = L.status(env)
    assert (
        st["md"] == "/".join(art.parts[-3:]) and st["exit_code"] == 0 and st["error_type"] is None
    )
    assert str(env.root) not in json.dumps(st, ensure_ascii=False), (
        "status.json 메시지에 절대경로(§8 no_absolute_paths 주석)"
    )


@pytest.mark.slow  # 승인 대조 — 표본 실행을 한 번 더 돌림(빠른 묶음 시간, 조율자 2026-10-23)
def test_approval_is_cache_ignored_and_logged(tmp_path, synth, need_rhwp):
    """D2-0182 ②③: 승인 값은 정체 밖(cache_ignore) — 결정 번호만 바꾼 두 번째 실행은 재사용, 값은 logs/run_context.json 의
    params_ignored 에만(logs/approval.json 은 쓰지 않음), resolved_config 에는 없음."""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    ap = L.approve(env, L.base_params(d, cid, near_empty_chars=NE, pilot=L.DEFAULT_PILOT))
    idp = ap.split("@")[1]
    art1, _, _ = converted(
        env,
        L.base_params(
            d, cid, near_empty_chars=NE, pilot=L.DEFAULT_PILOT, full_run_approval=f"D2-9998@{idp}"
        ),
    )
    n1 = len(corpus_calls(log, c))
    r = L.run_convert(
        env,
        L.base_params(
            d, cid, near_empty_chars=NE, pilot=L.DEFAULT_PILOT, full_run_approval=f"D2-9997@{idp}"
        ),
        run_name="run2",
    )
    assert r.returncode == 0, r.stderr[-600:]
    assert len(corpus_calls(log, c)) == n1 and art1 in L.md_artifacts(env)
    assert not (art1 / "logs/approval.json").exists()
    assert f"D2-9998@{idp}" in json.dumps(
        L.run_context(art1).get("params_ignored"), ensure_ascii=False
    )
    assert idp not in (art1 / "resolved_config.yaml").read_text(encoding="utf-8"), (
        "승인 값이 정체(resolved_config)에 듦"
    )


def test_by_key_tampered_completed_artifact(tmp_path, synth, need_rhwp):
    """output.by_key: 재사용하려던 완성본이 manifest 와 다르면 artifact_check_failed(끝 코드 1) — 조용히 재사용하지 않음."""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    p = L.approved(env, L.base_params(d, cid, near_empty_chars=NE))
    art, _, _ = converted(env, p)
    shard = next((art / "documents").glob("shard_*.jsonl.zst"))
    shard.chmod(0o644)
    with open(shard, "ab") as f:
        f.write(b"\0")
    r = L.run_convert(env, p, run_name="run2")
    st = L.status(env, "run2")
    print(
        f"[음성 대조] 깨진 완성본 재사용 → rc={r.returncode} {st and (st.get('error_type'), L.failure_errors(st))}"
    )
    assert r.returncode == 1
    assert "artifact_check_failed" in [st.get("error_type"), *L.failure_errors(st)]


def test_selection_excludes_noncanonical_and_raw_excluded(tmp_path, synth, need_rhwp):
    """§2.2 임시 고르기: exclude_reason 이 있는 행·정본이 아닌 행은 고르지 않고 사유별로 셈(형식 → 제외 → 정본 아님 순서)."""
    env, c, _d, _cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    canon = c.rows[0]
    c.add(
        synth / "hwpx/basic.hwpx",
        "synthsrc/files/dup/basic_copy.hwpx",
        canonical=False,
        canonical_of=canon["id"],
    )
    c.add(
        synth / "hwpx/empty.hwpx", "synthsrc/files/stub/empty.hwpx", exclude_reason="response_stub"
    )
    c.add(b"%PDF-1.4\n", "synthsrc/files/x.pdf")
    d, cid = L.write_raw(env.output, c, name="mixed-raw")
    art, recs, _ = converted(env, sp(d, cid, sample={"files": len(FILES)}))
    sel, ns = L.select_rows(c.rows, "ingest_format")
    assert set(recs) == {r["id"] for r in sel} and len(sel) == len(FILES)
    got = L.measures(art)["hwp2md.selection"]["not_selected"]
    print(f"[음성 대조] not_selected = {got}")
    assert got == dict(ns) == {"noncanonical": 1, "raw_excluded": 1, "format_not_routed": 1}


def test_worker_killed_by_signal_marks_document(tmp_path, synth, need_rhwp):
    """D2-0187 ⑧: 파일별 작업 프로세스가 신호로 죽으면 그 문서만 conversion_error(code worker_signal_<n>), 실행은 성공."""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="kill_parent")
    art, recs, _ = converted(env, sp(d, cid))
    t = target_rec(recs)
    print(f"[음성 대조] 작업 프로세스 SIGKILL → {t['triage']} {t.get('failure')}")
    assert (
        t["triage"]["exclude_reason"] == "conversion_error"
        and t["failure"]["code"] == "worker_signal_9"
    )
    others_ok(recs)
    assert L.measures(art)["hwp2md.failure_groups"].get("tool_mismatch") == 1


# ── 감사 H56: 원천·엔진 출력의 예외는 그 문서의 표시(실행은 끝 코드 0) ─────────────────────────────────────


def _setup_extra(tmp_path, synth, rhwp, extra: bytes, name: str, **fake):
    env = L.Env(tmp_path / "r").make()
    c = L.Corpus(env.corpus)
    for k, f in enumerate(FILES):
        c.add(synth / f, f"synthsrc/files/{f}", attached_to=[f"synthsrc:99{k:04d}"])
    t = c.add(extra, f"synthsrc/files/h56/{name}", attached_to=["synthsrc:998888"])
    d, cid = L.write_raw(env.output, c)
    log = tmp_path / "engine_calls.jsonl"
    env.install_fake(rhwp, log=str(log), targets=[t["sha256"]], **fake)
    return env, c, d, cid, t


def _only_that_doc_failed(env, c, d, cid, t, why):
    art, recs, _ = converted(
        env, L.base_params(d, cid, near_empty_chars=NE, sample={"files": len(c.rows)})
    )
    r = recs[t["id"]]
    print(f"[음성 대조] {why} → {r['triage']} {r.get('failure')}")
    assert r["triage"]["exclude_reason"] == "conversion_error" and r["md"] == ""
    bad = {
        k: x["triage"] for k, x in recs.items() if k != t["id"] and x["triage"]["exclude_reason"]
    }
    assert not bad, f"다른 문서까지 번짐: {bad}"
    assert oracle(art, c, env) == {}


@pytest.mark.parametrize(
    ("why", "kw"),
    [
        ("구역 XML 멤버에 암호화 비트", {"encrypted": True}),
        ("지원 안 하는 압축 방식(deflate64 = 9)", {"method": 9}),
    ],
    ids=["zip-encrypted-bit", "zip-deflate64"],
)
def test_unreadable_zip_member_marks_document(tmp_path, synth, need_rhwp, why, kw):
    data = L.patch_zip_member(
        (synth / "hwpx/basic.hwpx").read_bytes(), "Contents/section0.xml", **kw
    )
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, data, "member.hwpx", mode="passthrough"
    )
    _only_that_doc_failed(env, c, d, cid, t, why)


def test_engine_layout_output_not_json(tmp_path, synth, need_rhwp):
    data = (synth / "hwpx/two_page_table.hwpx").read_bytes()
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, data, "noise.hwpx", mode="json_noise"
    )
    _only_that_doc_failed(env, c, d, cid, t, "쪽 배치 출력 앞에 JSON 아닌 줄")


def test_backwards_pages_with_wide_table(tmp_path, synth, need_rhwp):
    """쪽이 거꾸로 가 쪽 없이 다시 짓는 길 + DocLang 표 첫 행에 빈 칸 표지(격자 폭 > 칸). 감사 r4 의 「그 길의 표 불일치가
    실행 전체를 세움」을 바깥에서 겨눔 — 계약 요구는 「그 문서의 표시, 실행은 끝 코드 0」: 그 문서는 layout_mismatch 실패이거나
    쪽 없이(pages_unmapped) 온전한 본문이어야 하고 오라클(표 격자 대조 포함)을 통과해야 함. (2026-10-23 r3: 엔진이 빈 칸 표지를
    빈 칸으로 그려 표 불일치까지는 가지 않음 — 그 예외 처리 자체는 이 시험이 닿지 못함, 보고에 적음.)"""
    data = (synth / "hwpx/two_page_table.hwpx").read_bytes()
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, data, "wide.hwpx", mode="backwards_widetable"
    )
    art, recs, _ = converted(
        env, L.base_params(d, cid, near_empty_chars=NE, sample={"files": len(c.rows)})
    )
    r = recs[t["id"]]
    print(f"[음성 대조] 쪽 거꾸로 + 넓은 격자 → {r['triage']} {r.get('failure')}")
    ok_fail = (
        r["triage"]["exclude_reason"] == "conversion_error"
        and r["failure"]["code"] == "layout_mismatch"
    )
    ok_unmapped = r["triage"]["exclude_reason"] is None and "pages_unmapped" in r["triage"]["flags"]
    assert ok_fail or ok_unmapped, r["triage"]
    bad = {
        k: x["triage"] for k, x in recs.items() if k != t["id"] and x["triage"]["exclude_reason"]
    }
    assert not bad
    assert oracle(art, c, env) == {}


def _dense_xlsx(n_rows: int, n_cols: int = 6) -> bytes:
    """모든 행·열에 값이 있는 큰 시트 — 빈 행·열을 줄이는 격자(D2-0201)로도 작아지지 않아 판독·짓기가 상한을 넘김."""
    fx = L.fixtures_module()
    cols = [chr(ord("A") + k) for k in range(n_cols)]
    rows = [
        f'<row r="{r}">'
        + "".join(f'<c r="{c}{r}"><v>{r * 10 + k}</v></c>' for k, c in enumerate(cols))
        + "</row>"
        for r in range(1, n_rows + 1)
    ]
    import io as _io
    import zipfile as _zf

    zin = _zf.ZipFile(_io.BytesIO(L.sparse_xlsx(2)))  # 틀(통합 문서·관계)을 빌리고 시트만 바꿈
    sheet = fx._sheet(rows, [])
    return fx.zip_bytes(
        [(n, sheet if n.endswith("sheet1.xml") else zin.read(n)) for n in zin.namelist()]
    )


@pytest.mark.slow  # 상한을 넘는 큰 문서 — 상한 2초 + 유예(빠른 묶음 시간 예산)
def test_slow_build_xlsx_hits_timeout(tmp_path, synth, need_rhwp):
    """D2-0192 ②: 시간 상한은 파일 하나의 작업 전체(판독 + 본문 짓기). 모든 칸에 값이 있는 큰 XLSX(D2-0201 의 빈 행·열 줄이기로도
    작아지지 않음)가 상한 2초에서 그 문서만 conversion_timeout — 작업 프로세스 안전 상한까지 가지 않음(걸린 시간 ≤ 상한 + 여유)."""
    limit = 2
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, _dense_xlsx(60000), "dense.xlsx", mode="passthrough"
    )
    art, recs, dt = converted(
        env,
        L.base_params(
            d, cid, near_empty_chars=NE, timeout_seconds=limit, sample={"files": len(c.rows)}
        ),
    )
    r = recs[t["id"]]
    tm = L.measures(art)["hwp2md.timing"]
    print(
        f"[음성 대조] 큰 XLSX → {r['triage']} {r.get('failure')} 실행 {dt:.1f}s timing.max={tm.get('max')}"
    )
    assert (
        r["triage"]["exclude_reason"] == "conversion_timeout" and r["failure"]["code"] == "timeout"
    )
    assert tm["max"] <= limit + 3, (
        f"그 문서가 상한 {limit}초 + 여유 3초를 넘김(안전 상한까지 감?): {tm['max']}"
    )
    assert dt < 30
    others = {
        k: x["triage"] for k, x in recs.items() if k != t["id"] and x["triage"]["exclude_reason"]
    }
    assert not others


@pytest.mark.slow
def test_sparse_xlsx_is_cheap(tmp_path, synth, need_rhwp):
    """짝(양성, D2-0201): 칸 두 개를 멀리 둔 성긴 시트(A1·Z60000)는 값이 있는 행·열만 격자로 — 빨리 끝나고 본문이 부풀지 않음."""
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, L.sparse_xlsx(60000), "sparse.xlsx", mode="passthrough"
    )
    art, recs, dt = converted(
        env,
        L.base_params(
            d, cid, near_empty_chars=NE, timeout_seconds=20, sample={"files": len(c.rows)}
        ),
    )
    r = recs[t["id"]]
    print(f"성긴 XLSX → {r['triage']} {len(r['md'])}자 {dt:.1f}s")
    assert r["triage"]["exclude_reason"] in (None, "near_empty") and "failure" not in r
    assert len(r["md"]) < 2000 and dt < 15
    assert all(x["rows"] <= 2 and x["cols"] <= 2 for x in r.get("tables") or [])


def test_wall_seconds_covers_run(tmp_path, synth, need_rhwp):
    """D2-0192 ③: wall_seconds 는 precheck 시작부터 실행 안 postcheck 를 마치고 커밋 직전까지 — 바깥에서 잰 실행 시간 이하이고,
    파일별 변환 시간의 최대보다 큼. (postcheck 를 포함하는지 자체는 바깥에서 가를 수 없음 — 하한·상한만 봄.)"""
    env, c, d, cid, log = setup(tmp_path, synth, need_rhwp, mode="passthrough")
    t0 = time.monotonic()
    art, _, _ = converted(env, sp(d, cid))
    outer = time.monotonic() - t0
    m = L.measures(art)
    ws, rss = m["hwp2md.wall_seconds"], m["hwp2md.peak_rss_mb"]
    print(
        f"wall_seconds={ws} 바깥={outer:.2f} timing.max={m['hwp2md.timing']['max']} peak_rss_mb={rss}"
    )
    assert 0 < ws <= outer and ws >= m["hwp2md.timing"]["max"]
    assert isinstance(rss, (int, float)) and rss > 0


# ── D2-0193 ─────────────────────────────────────────────────────────────────────────────────────────────────


def test_layout_timeout_keeps_body(tmp_path, synth, need_rhwp):
    """D2-0193 ①: 본문(DocLang)은 상한 안에 끝나고 조판(dump-pages·export-text)만 상한을 넘김 → 조판 쪽만 끝내고 본문은 살림:
    page_basis none + pages_unmapped + quality.pages_unmapped_reason = layout_timeout, 남은 프로세스 0."""
    data = (synth / "hwpx/two_page_table.hwpx").read_bytes()
    nap = uniq_sleep(tmp_path)
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, data, "slowlayout.hwpx", mode="slow_layout", sleep=nap
    )
    art, recs, dt = converted(
        env,
        L.base_params(
            d, cid, near_empty_chars=NE, timeout_seconds=3, sample={"files": len(c.rows)}
        ),
    )
    r = recs[t["id"]]
    print(
        f"[음성 대조] 조판만 상한 넘김 → {r['triage']} reason={r['quality'].get('pages_unmapped_reason')} {dt:.1f}s"
    )
    assert r["triage"]["exclude_reason"] is None and "pages_unmapped" in r["triage"]["flags"]
    assert (
        r["page_basis"] == "none" and r["quality"].get("pages_unmapped_reason") == "layout_timeout"
    )
    assert "첫 구역 문단 가나" in r["md"] and "둘째 구역 문단 다라" in r["md"], "본문을 살려야 함"
    assert dt < 40
    time.sleep(0.5)
    assert L.live_processes_with(str(env.engine)) == [], "조판 쪽 프로세스 그룹이 남음"
    ep = L.measures(art)["hwp2md.engine_paths"]
    print(f"engine_paths = {ep}")
    pu = ep.get("pages_unmapped")
    assert isinstance(pu, dict) and pu.get("layout_timeout", 0) >= 1, (
        f"engine_paths.pages_unmapped 는 사유별 키(D2-0193): {pu!r}"
    )
    assert oracle(art, c, env) == {}


def test_info_never_called(tmp_path, synth, need_rhwp):
    """D2-0193 ①: rhwp `info` 는 어느 경로에서도 부르지 않음 — info 가 불리면 실패하는 가짜 엔진으로 모든 형식·깨진 파일을 돌림."""
    env = L.Env(tmp_path / "r").make()
    c = L.standard_corpus(env.corpus, synth)
    d, cid = L.write_raw(env.output, c)
    log = tmp_path / "calls.jsonl"
    env.install_fake(need_rhwp, mode="info_fails", targets="*", log=str(log))
    art, recs, _ = converted(
        env, L.base_params(d, cid, near_empty_chars=NE, sample={"files": len(c.rows)})
    )
    infos = [x for x in calls(log) if x["argv"][:1] == ["info"]]
    print(f"[음성 대조] info 호출 {len(infos)}건 / 전체 {len(calls(log))}")
    assert infos == [], f"info 를 부름: {infos[:3]}"
    assert not any(r.get("failure", {}).get("code") == "TE_INFO_CALLED" for r in recs.values())


def test_xlsx_inflated_dimension_is_cheap(tmp_path, synth, need_rhwp):
    """구현 3회차 고침(v1 G1 의 반대편): dimension 이 실제보다 훨씬 큰 시트(B1:XFD11360, 값 세 칸)가 빨리 끝나고 본문이 부풀지 않음
    — 선언된 범위를 믿지 않고 쓰인 칸만 읽음."""
    fx = L.fixtures_module()
    rows = [
        '<row r="1"><c r="B1"><v>11</v></c></row>',
        '<row r="2"><c r="C2" t="inlineStr"><is><t>가상 값</t></is></c></row>',
        '<row r="3"><c r="D3"><v>33</v></c></row>',
    ]
    sheet = fx._sheet(rows, []).replace(
        b"<sheetData>", b'<dimension ref="B1:XFD11360"/><sheetData>', 1
    )
    data = L.sparse_xlsx(2)  # 틀을 빌리고 시트만 바꿈
    import io as _io
    import zipfile as _zf

    zin = _zf.ZipFile(_io.BytesIO(data))
    data = fx.zip_bytes(
        [(n, sheet if n.endswith("sheet1.xml") else zin.read(n)) for n in zin.namelist()]
    )
    env, c, d, cid, t = _setup_extra(
        tmp_path, synth, need_rhwp, data, "dimension.xlsx", mode="passthrough"
    )
    art, recs, dt = converted(
        env,
        L.base_params(
            d, cid, near_empty_chars=NE, timeout_seconds=20, sample={"files": len(c.rows)}
        ),
    )
    r = recs[t["id"]]
    print(
        f"dimension 부풂 → {len(r['md'])}자 {dt:.1f}s tables={[(x['rows'], x['cols']) for x in r.get('tables') or []]}"
    )
    assert r["triage"]["exclude_reason"] is None and "가상 값" in r["md"] and "33" in r["md"]
    assert len(r["md"]) < 2000 and dt < 15
    assert all(x["cols"] <= 4 and x["rows"] <= 3 for x in r["tables"]), (
        "선언된 dimension 으로 격자를 폈음"
    )


def test_source_chars_counts_supplementary_pua_as_one(tmp_path, synth, need_rhwp):
    """원문 계측(§4.4)은 코드포인트로 셈 — 보조 평면 PUA 한 글자(U+F0001, UTF-16 으로는 서로게이트 둘)는 1."""
    fx = L.fixtures_module()
    base = fx.hwpx(
        [
            [
                fx._p(
                    fx._run(fx.SEC_PR)
                    + fx._run(fx._t("가상 계측 문장 가나다라마바사아자차카타파하"))
                )
            ]
        ],
        "a",
        preview="",
    )
    pua = fx.hwpx(
        [
            [
                fx._p(
                    fx._run(fx.SEC_PR)
                    + fx._run(fx._t("가상 계측 문장 가나다라마바사아자차카타파하\U000f0001"))
                )
            ]
        ],
        "a",
        preview="",
    )
    env = L.Env(tmp_path / "r").make()
    c = L.Corpus(env.corpus)
    a = c.add(base, "synthsrc/files/pua/base.hwpx")
    b = c.add(pua, "synthsrc/files/pua/pua.hwpx")
    d, cid = L.write_raw(env.output, c)
    env.install_fake(need_rhwp, mode="passthrough")
    art, recs, _ = converted(env, L.base_params(d, cid, near_empty_chars=NE, sample={"files": 2}))
    qa, qb = recs[a["id"]]["quality"], recs[b["id"]]["quality"]
    print(
        f"source_chars {qa.get('source_chars')} → {qb.get('source_chars')}, pua_chars {qb.get('pua_chars')}"
    )
    assert qb["source_chars"] - qa["source_chars"] == 1
    assert qb["pua_chars"] == 1 and "\U000f0001" in recs[b["id"]]["md"]
    assert qb["body_chars"] - qa["body_chars"] == 1
