# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLR2004, T201, PLC0415 — 한글 문자열은 의도, 끝 코드·수는 계약 값, print 는 음성 대조 증거
"""시작 전 검사 22 항목의 음성 대조(test-engineer, 계약 판 1 — hwp2md.md §7·§10, tool.toml [precheck]).

꼴: 짝 — 같은 입력의 양성(검사 통과)을 `test_baseline_*` 가 보이고, 한 군데를 깨뜨린 입력마다 **그 항목 이름과 오류 이름**이
status.json failures 에 있고 끝 코드 2·산출물 없음을 본다(설계 §2.4 「한 번에 모아 보고」는 `test_collects_all_failures`).
가정(계약 문장에서): status.json `failures[] = {item, error, message, recovery}` 의 item = tool.toml [precheck].items 이름,
error = [errors] 이름(spine.md §5.4 도구 실행 규약).
"""

from __future__ import annotations

import json
import os
import shutil

import hwp2md_te_lib as L
import pytest

pytestmark = pytest.mark.usefixtures("tool_installed")

FILES = ("hwpx/basic.hwpx", "docx/basic.docx", "xlsx/two_sheets.xlsx")


def setup(tmp_path, synth, rhwp, files=FILES, **raw_kw):
    env = L.Env(tmp_path / "r").make()
    if rhwp is not None:
        env.install_real(rhwp)
    c = L.Corpus(env.corpus)
    for k, f in enumerate(files):
        c.add(synth / f, f"synthsrc/files/{f}", attached_to=[f"synthsrc:99{k:04d}"])
    d, cid = L.write_raw(env.output, c, **raw_kw)
    return env, c, d, cid


def bp(d, cid, **over):
    """기본 = 표본 실행(files 1) — 승인 없이 precheck 대상 항목만 보게. 전체 실행은 sample=None 을 명시(§0 승인 필요)."""
    over.setdefault("sample", {"files": 1})
    return L.base_params(d, cid, **over)


def st_any(env, run="run1"):
    return L.status(env, run, sample=True) or L.status(env, run)


def pairs(st) -> list[tuple[str, str]]:
    return [(f.get("item"), f.get("error")) for f in (st or {}).get("failures") or []]


def expect_fail(env, params, item, error, **kw):
    r = L.run_convert(env, params, **kw)
    st = st_any(env)
    print(
        f"[음성 대조] {item} → rc={r.returncode} failures={pairs(st)}\n  stderr: {r.stderr.strip()[-300:]}"
    )
    assert r.returncode == 2, f"precheck 실패는 끝 코드 2 (지금 {r.returncode})"
    assert st is not None and st.get("state") == "failed", (
        "precheck 실패도 status.json(state failed)을 씀"
    )
    assert (item, error) in pairs(st), f"{item}/{error} 가 failures 에 없음: {pairs(st)}"
    assert L.md_artifacts(env) == [], "precheck 실패인데 산출물이 생김"
    for f in st["failures"]:
        assert f.get("message") and f.get("recovery"), f"메시지·회복 문구가 비어 있음: {f}"
    return r, st


def test_baseline_precheck_passes(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(env, bp(d, cid), extra=["--precheck-only"])
    print(r.stdout[-500:], r.stderr[-500:])
    assert r.returncode == 0
    assert st_any(env) is None, (
        "--precheck-only 는 status.json 을 쓰지 않음(ingest 선례, spine §5.4)"
    )
    assert L.md_artifacts(env) == []


# ── params.* ──────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("over", "items"),
    [
        (
            {"limit": 3},
            ("params.outdated", "params.schema"),
        ),  # 없는 키(spine 의 --limit 은 이 도구에 없음)
        ({"timeout_seconds": 0}, ("params.schema",)),
        ({"near_empty_chars": -1}, ("params.schema",)),
        ({"engine": "hancom"}, ("params.schema", "params.implemented")),
        ({"input_select": "magic"}, ("params.schema", "params.implemented")),
        (
            {"raw": {"ref": "x", "content_id": "merkle:sha256:" + "0" * 64, "path": "/abs/raw"}},
            ("params.schema",),
        ),
    ],
    ids=[
        "unknown-key",
        "timeout-0",
        "near-empty-neg",
        "engine-enum",
        "input-select-enum",
        "raw-path-abs",
    ],
)
def test_params_rejected(tmp_path, synth, need_rhwp, over, items):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    p = bp(d, cid)
    p.update(over)
    r = L.run_convert(env, p)
    st = st_any(env)
    print(f"[음성 대조] {over} → {pairs(st)}")
    ok_errors = ("param_invalid", "param_value_not_implemented")
    assert r.returncode == 2
    assert any(i in items and e in ok_errors for i, e in pairs(st)), pairs(st)


@pytest.mark.parametrize(
    "sample",
    [
        {"files": 0},
        {"fraction": 0},
        {"fraction": 1.5},
        {"files": 1, "fraction": 0.5},
        {"files": 1.5},
    ],
    ids=["files-0", "fraction-0", "fraction-1.5", "both", "files-float"],
)
def test_sample_shape(tmp_path, synth, need_rhwp, sample):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(env, bp(d, cid, sample=sample))
    st = st_any(env)
    print(f"[음성 대조] sample={sample} → {pairs(st)}")
    assert r.returncode == 2
    assert any(
        e == "param_invalid" and i in ("params.sample_shape", "params.schema") for i, e in pairs(st)
    )


def _pilot(*strata):
    return {"strata": list(strata)}


S_HWPX = {"name": "hwpx", "count": 1, "where": [{"field": "raw.format", "values": ["hwpx"]}]}
S_DOCX = {"name": "docx", "count": 1, "where": [{"field": "raw.format", "values": ["docx"]}]}


@pytest.mark.parametrize(
    ("pilot", "sample", "why"),
    [
        (_pilot(S_HWPX, {**S_DOCX, "name": "hwpx"}), {"files": 2}, "층 이름 겹침"),
        (
            _pilot({**S_HWPX, "where": [{"field": "meta.format", "values": ["hwpx"]}]}),
            {"files": 1},
            "field 접두",
        ),
        (
            _pilot(
                {
                    **S_HWPX,
                    "where": [{"field": "text.metadata.src.소관부처명", "values": ["경찰청"]}],
                }
            ),
            {"files": 1},
            "text 필드인데 text 입력 없음",
        ),
        (
            _pilot(
                {
                    **S_HWPX,
                    "where": [
                        {
                            "field": "text_rule.metadata.triage.exclude_reason",
                            "values": ["body_in_attachment"],
                        }
                    ],
                }
            ),
            {"files": 1},
            "text_rule 필드인데 text 입력 없음",
        ),
        (
            _pilot({**S_HWPX, "where": [{"field": "raw.format", "values": []}]}),
            {"files": 1},
            "values 빈 목록",
        ),
        (_pilot({**S_HWPX, "order": "random"}), {"files": 1}, "order 닫힌 목록 밖"),
    ],
    ids=["dup-name", "field-prefix", "text-missing", "text-rule-missing", "empty-values", "order"],
)
def test_pilot_shape(tmp_path, synth, need_rhwp, pilot, sample, why):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(env, bp(d, cid, sample=sample, pilot=pilot))
    st = st_any(env)
    print(f"[음성 대조] pilot {why} → {pairs(st)}")
    assert r.returncode == 2
    assert any(
        e == "param_invalid" and i in ("params.pilot_shape", "params.schema") for i, e in pairs(st)
    ), why


@pytest.mark.parametrize(
    ("sample", "why"),
    [({"files": 3}, "files ≠ 층 몫의 합"), ({"fraction": 0.5}, "fraction 과 pilot")],
    ids=["sum", "fraction"],
)
def test_pilot_sample_mismatch(tmp_path, synth, need_rhwp, sample, why):
    """§7·§0·tool.toml: 표본 수가 층 몫의 합과 다르거나 fraction 이면 pilot_sample_mismatch(문구에 맞는 명령)."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(env, bp(d, cid, sample=sample, pilot=_pilot(S_HWPX, S_DOCX)))
    st = st_any(env)
    print(f"[음성 대조] pilot {why} → {pairs(st)}")
    assert r.returncode == 2
    assert ("params.pilot_shape", "pilot_sample_mismatch") in pairs(st), pairs(st)
    msg = next(
        f["message"] + f["recovery"]
        for f in st["failures"]
        if f["error"] == "pilot_sample_mismatch"
    )
    assert "files:2" in msg, "층 몫의 합(2)을 알려 주는 명령이 문구에 있어야 함"


def test_full_run_not_approved(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    _r, st = expect_fail(
        env,
        bp(d, cid, sample=None, full_run_approval=None),
        "params.full_run_approved",
        "full_run_not_approved",
    )
    txt = " ".join(f["message"] + f["recovery"] for f in st["failures"])
    assert "--sample" in txt and "convert.hwp_full_run_approval" in txt, (
        "문구에 파일럿 명령과 승인 적는 자리(§0 2·6)"
    )


def test_sample_run_needs_no_approval(tmp_path, synth, need_rhwp):
    """짝(양성): 표본 실행은 승인 표시 없이 돎."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(
        env,
        bp(d, cid, full_run_approval=None, sample={"files": 1}),
        extra=["--precheck-only"],
    )
    assert r.returncode == 0, r.stderr[-800:]


@pytest.mark.parametrize(
    "val",
    [
        "D2-9999",
        "D2-1@abcdefabcdef",
        "Q2-0111@abcdefabcdef",
        "D2-9999@ABCDEF012345",
        "D2-9999@abc",
        "",
    ],
    ids=["no-id", "short-no", "not-d2", "upper-hex", "short-id", "empty"],
)
def test_full_run_approval_pattern(tmp_path, synth, need_rhwp, val):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(env, bp(d, cid, sample=None, full_run_approval=val))
    st = st_any(env)
    print(f"[음성 대조] full_run_approval={val!r} → {pairs(st)}")
    assert r.returncode == 2
    assert any(e in ("param_invalid", "full_run_not_approved") for _i, e in pairs(st)), pairs(st)


def test_pilot_sum_matches_passes(tmp_path, synth, need_rhwp):
    """짝(양성): 층 몫의 합 = files 이면 통과."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(
        env,
        bp(d, cid, sample={"files": 2}, pilot=_pilot(S_HWPX, S_DOCX)),
        extra=["--precheck-only"],
    )
    assert r.returncode == 0, r.stderr[-800:]


# ── inputs.* ──────────────────────────────────────────────────────────────────────────────────────────────


def test_inputs_manifest_wrong_content_id(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    p = bp(d, cid)
    p["raw"]["content_id"] = "merkle:sha256:" + "1" * 64
    expect_fail(env, p, "inputs.manifest", "input_missing")


def test_inputs_manifest_missing_dir(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    p = bp(d, cid)
    p["raw"]["path"] = L.OUTPUT_TOKEN + "ingest/synth-raw/000000000000"
    expect_fail(env, p, "inputs.manifest", "input_missing")


def test_inputs_manifest_wrong_type(tmp_path, synth, need_rhwp):
    env, c, d, cid = setup(tmp_path, synth, need_rhwp)
    td, tcid = L.write_text(env.output, [{"id": "synthsrc:990000"}], raw_cid=cid)
    expect_fail(env, bp(td, tcid), "inputs.manifest", "input_missing")


def test_inputs_not_sample(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp, sample={"files": 3})
    expect_fail(env, bp(d, cid, sample=None), "inputs.not_sample", "input_is_sample")


def test_inputs_sample_ok_for_sample_run(tmp_path, synth, need_rhwp):
    """짝(양성): 표본 산출물은 표본 실행의 입력이 됨(spine §5.4)."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp, sample={"files": 3})
    r = L.run_convert(env, bp(d, cid, sample={"files": 1}), extra=["--precheck-only"])
    assert r.returncode == 0, r.stderr[-800:]


@pytest.mark.parametrize("how", ["missing", "size"])
def test_inputs_boundary_recheck(tmp_path, synth, need_rhwp, how):
    env, c, d, cid = setup(tmp_path, synth, need_rhwp)
    p = env.corpus / c.rows[1]["path"]
    if how == "missing":
        p.unlink()
    else:
        with open(p, "ab") as f:
            f.write(b"\0")
    expect_fail(env, bp(d, cid), "inputs.boundary_recheck", "input_invalid")


def test_inputs_boundary_recheck_bad_row(tmp_path, synth, need_rhwp):
    """행 자체가 경계 검사를 못 넘음(절대 경로 path) — 생산자 검사가 놓친 산출물을 소비자가 다시 막는다."""
    env, c, _d, _cid = setup(tmp_path, synth, need_rhwp)
    rows = json.loads(json.dumps(c.rows))
    rows[0]["path"] = str(env.corpus / rows[0]["path"])
    d2, cid2 = L.write_raw(env.output, c, name="bad-raw", rows=rows)
    expect_fail(env, bp(d2, cid2), "inputs.boundary_recheck", "input_invalid")


def test_inputs_text_pairing(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    other = "merkle:sha256:" + "2" * 64
    td, tcid = L.write_text(env.output, [{"id": "synthsrc:990000"}], raw_cid=cid, parent_cid=other)
    p = bp(d, cid, text=L.art_ref(td, tcid))
    expect_fail(env, p, "inputs.text_pairing", "input_invalid")


def test_inputs_selection_route_empty(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    _r, st = expect_fail(
        env, bp(d, cid, input_select="route"), "inputs.selection", "no_rows_selected"
    )
    msg = next(f["message"] for f in st["failures"] if f["error"] == "no_rows_selected")
    assert "route" in msg, "방식과 그 방식으로 센 수를 함께 알림(§2.2)"


def test_inputs_selection_ingest_format_obsolete(tmp_path, synth, need_rhwp):
    env, c, _d, _cid = setup(tmp_path, synth, need_rhwp)
    rows = json.loads(json.dumps(c.rows))
    rows[0]["triage"].update(convert=True, route="hwp2md")
    d2, cid2 = L.write_raw(env.output, c, name="routed-raw", rows=rows)
    expect_fail(env, bp(d2, cid2), "inputs.selection", "input_select_obsolete")


def test_inputs_selection_route_mode_with_routes_passes(tmp_path, synth, need_rhwp):
    """짝(양성): 경로 배정이 있으면 route 방식이 그 행만 고름."""
    env, c, _d, _cid = setup(tmp_path, synth, need_rhwp)
    rows = json.loads(json.dumps(c.rows))
    rows[0]["triage"].update(convert=True, route="hwp2md")
    d2, cid2 = L.write_raw(env.output, c, name="routed-raw", rows=rows)
    r = L.run_convert(env, bp(d2, cid2, input_select="route"), extra=["--precheck-only"])
    assert r.returncode == 0, r.stderr[-800:]


def test_inputs_selection_no_convertible_format(tmp_path, synth, need_rhwp):
    env = L.Env(tmp_path / "r").make()
    env.install_real(need_rhwp)
    c = L.Corpus(env.corpus)
    c.add(b"%PDF-1.4\n%fake\n", "synthsrc/files/a.pdf")
    d, cid = L.write_raw(env.output, c)
    expect_fail(env, bp(d, cid), "inputs.selection", "no_rows_selected")


# ── rights · upstream ─────────────────────────────────────────────────────────────────────────────────────


def test_rights_store_denied(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp, rights={**L.FULL_RIGHTS, "store": "deny"})
    expect_fail(env, bp(d, cid), "rights.store_allowed", "rights_store_denied")


def test_rights_store_poc_only_passes(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(
        tmp_path, synth, need_rhwp, rights={**L.FULL_RIGHTS, "store": "poc_only"}
    )
    assert L.run_convert(env, bp(d, cid), extra=["--precheck-only"]).returncode == 0


def test_upstream_revoked(tmp_path, synth, need_rhwp):
    from pmodel_core import registry

    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    registry.revoke(
        env.output,
        content_id=cid,
        decision_id="D-te-revoke",
        reason="시험 철회",
        actor="test-engineer",
    )
    expect_fail(env, bp(d, cid), "upstream.revoked", "upstream_revoked")


# ── env.* ─────────────────────────────────────────────────────────────────────────────────────────────────


def test_engine_missing(tmp_path, synth):
    env, _c, d, cid = setup(tmp_path, synth, None)
    expect_fail(env, bp(d, cid), "env.engine_present", "engine_missing")


def test_engine_not_executable(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, None)
    shutil.copyfile(need_rhwp, env.engine)
    env.engine.chmod(0o644)
    expect_fail(env, bp(d, cid), "env.engine_present", "engine_missing")


@pytest.mark.parametrize(
    "body",
    ["#!/bin/sh\nexit 3\n", "\x7fELF garbage\n", "#!/nonexistent/interp\n"],
    ids=["exit-3", "bad-elf", "no-interp"],
)
def test_engine_cannot_run(tmp_path, synth, body):
    env, _c, d, cid = setup(tmp_path, synth, None)
    env.engine.write_text(body, encoding="utf-8")
    env.engine.chmod(0o755)
    expect_fail(env, bp(d, cid), "env.engine_runs", "engine_cannot_run")


def test_engine_version_mismatch(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, None)
    env.install_fake(need_rhwp, mode="version_other")
    expect_fail(env, bp(d, cid), "env.engine_version", "engine_version_mismatch")


def test_engine_probe_mismatch(tmp_path, synth, need_rhwp):
    """판 문자열은 「rhwp v0.8.7」 인데 행동이 다름 — 판만 보는 고정은 이 가짜를 통과시킨다(§4.1 ③)."""
    env, _c, d, cid = setup(tmp_path, synth, None)
    env.install_fake(need_rhwp, mode="corrupt", targets="*")
    expect_fail(env, bp(d, cid), "env.engine_probe", "engine_probe_mismatch")


def test_engine_other_build_passes_with_alert(tmp_path, synth, need_rhwp):
    """짝(양성): 해시가 기준과 다른 빌드(가짜 대행 — 파일 바이트가 다름)라도 행동이 같으면 통과하고 알림만(§4.1)."""
    env, _c, d, cid = setup(tmp_path, synth, None)
    env.install_fake(need_rhwp)
    r = L.run_convert(env, bp(d, cid), extra=["--precheck-only"])
    print(r.stdout[-600:], r.stderr[-600:])
    assert r.returncode == 0
    assert "기준" in (r.stdout + r.stderr), (
        "해시가 기준과 다르면 알림(「기준 빌드와 다른 빌드 — 행동 대조 통과」)"
    )


def test_python_deps_missing(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    site = L.block_import_site(tmp_path / "block", "zstandard")
    pp = os.pathsep.join(
        [str(site), str(L.tool_src()), *filter(None, [os.environ.get("PYTHONPATH")])]
    )
    expect_fail(
        env,
        bp(d, cid),
        "env.python_deps",
        "env_missing_dependency",
        extra_env={"PYTHONPATH": pp},
    )


def test_work_dir_not_writable(tmp_path, synth, need_rhwp):
    if os.geteuid() == 0:
        pytest.skip(
            "실행자가 root(uid 0 — unshare 의 root 매핑 포함) — 읽기 전용 폴더에도 써서 「쓰기 불가」를 만들 수 없음"
        )
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    env.work.chmod(0o555)
    try:
        expect_fail(env, bp(d, cid), "env.work_dir_writable", "output_not_writable")
    finally:
        env.work.chmod(0o755)


def test_output_not_writable(tmp_path, synth, need_rhwp):
    if os.geteuid() == 0:
        pytest.skip(
            "실행자가 root(uid 0 — unshare 의 root 매핑 포함) — 읽기 전용 폴더에도 써서 「쓰기 불가」를 만들 수 없음"
        )
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    run_dir = env.output / "_runs/convert-hwp/run1"
    run_dir.mkdir(parents=True)
    (env.output / "hwp2md").mkdir()
    (env.output / "hwp2md").chmod(0o555)
    env.output.chmod(0o555)
    try:
        r = L.run_convert(env, bp(d, cid))
        st = st_any(env)
        print(f"[음성 대조] output.dir_writable → rc={r.returncode} {pairs(st)}")
        assert r.returncode == 2
        assert ("output.dir_writable", "output_not_writable") in pairs(st)
    finally:
        env.output.chmod(0o755)
        (env.output / "hwp2md").chmod(0o755)


def test_paths_unknown(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    expect_fail(
        env,
        bp(d, cid),
        "env.paths_known",
        "paths_unknown",
        no_corpus_arg=True,
        extra_env={"PMODEL_CORPUS": None},
    )


def test_disk_free(tmp_path, synth, need_rhwp):
    """D2-0182 ⑤⑨: 여유 계산을 바꿔 끼워(디스크 여유 0) disk_full."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    site = L.disk_full_site(tmp_path / "diskfull")
    pp = os.pathsep.join(
        [str(site), str(L.tool_src()), *filter(None, [os.environ.get("PYTHONPATH")])]
    )
    expect_fail(env, bp(d, cid), "env.disk_free", "disk_full", extra_env={"PYTHONPATH": pp})


def test_collects_all_failures(tmp_path, synth):
    """설계 §2.4: 빠진 입력·권리·엔진 문제를 **한 번에 모아** 보고(첫 실패에서 멈추지 않음)."""
    env, c, d, cid = setup(tmp_path, synth, None, rights={**L.FULL_RIGHTS, "store": "deny"})
    (env.corpus / c.rows[0]["path"]).unlink()
    r = L.run_convert(env, bp(d, cid))
    got = pairs(st_any(env))
    print(f"[모아 보고] {got}")
    assert r.returncode == 2
    for want in (
        ("inputs.boundary_recheck", "input_invalid"),
        ("rights.store_allowed", "rights_store_denied"),
        ("env.engine_present", "engine_missing"),
    ):
        assert want in got, f"{want} 가 빠짐 — 모아 보고하지 않음: {got}"


# ── params.full_run_approved: 승인한 파일럿 표본과 지금 실행의 대조(§0, D2-0182 ②·D2-0187 ①⑦) ───────────────
SLOW = "승인 대조 — 표본 실행을 한 번 더 돌림(빠른 묶음 시간, 조율자 2026-10-23)"


def _full(d, cid, approval, **over):
    over.setdefault("pilot", L.DEFAULT_PILOT)
    return L.base_params(d, cid, sample=None, full_run_approval=approval, **over)


def _expect_not_approved(env, params, why, run="full"):
    r = L.run_convert(env, params, run_name=run)
    st = st_any(env, run)
    print(f"[음성 대조] 승인 대조 — {why} → rc={r.returncode} {pairs(st)}")
    assert r.returncode == 2
    assert ("params.full_run_approved", "full_run_not_approved") in pairs(st), pairs(st)
    return next(f["message"] for f in st["failures"] if f["error"] == "full_run_not_approved")


def _ok(env, params, run="full"):
    r = L.run_convert(env, params, run_name=run, extra=["--precheck-only"])
    print(r.stdout[-300:], r.stderr[-300:])
    assert r.returncode == 0


@pytest.mark.slow  # SLOW
def test_approval_matching_sample_passes(tmp_path, synth, need_rhwp):
    """짝(양성): 같은 파라미터·층·도구·엔진으로 만든 파일럿 표본을 가리키면 통과."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    _ok(env, _full(d, cid, L.approve(env, L.base_params(d, cid))))


@pytest.mark.slow  # SLOW
def test_approval_survives_rebuild_same_commit(tmp_path, synth, need_rhwp):
    """D2-0187 ①: 엔진 정체 = 판·커밋·탐침 digest. 바이너리 해시만 다른 재빌드(가짜 대행 — 바이트 다름)에서도 승인 유지(양성)."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    ap = L.approve(env, L.base_params(d, cid))
    env.install_fake(need_rhwp)
    _ok(env, _full(d, cid, ap))


@pytest.mark.slow  # SLOW
def test_approval_unknown_id(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    _expect_not_approved(env, _full(d, cid, f"{L.APPROVAL_NO}@0123456789ab"), "없는 id")


@pytest.mark.slow  # SLOW
def test_approval_points_to_full_artifact(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(env, L.approved(env, L.base_params(d, cid)), run_name="full1")
    assert r.returncode == 0, r.stderr[-600:]
    full = [a for a in L.md_artifacts(env) if a not in L.sample_artifacts(env)]
    assert len(full) == 1
    _expect_not_approved(
        env, _full(d, cid, f"{L.APPROVAL_NO}@{full[0].name}"), "표본이 아닌 산출물"
    )


@pytest.mark.slow  # SLOW
def test_approval_other_input(tmp_path, synth, need_rhwp):
    env, c, d, cid = setup(tmp_path, synth, need_rhwp)
    c2 = L.Corpus(env.corpus)
    c2.rows = [r for r in c.rows if r["format"] != "xlsx"]
    d2, cid2 = L.write_raw(env.output, c2, name="other-raw")
    ap = L.approve(env, L.base_params(d2, cid2))
    _expect_not_approved(env, _full(d, cid, ap), "다른 입력(raw content_id)")


@pytest.mark.slow  # SLOW
def test_approval_other_pilot(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    ap = L.approve(env, L.base_params(d, cid, pilot=_pilot(S_HWPX, S_DOCX)))
    _expect_not_approved(env, _full(d, cid, ap, pilot=_pilot(S_HWPX)), "다른 층(pilot)")
    _ok(env, _full(d, cid, ap, pilot=_pilot(S_HWPX, S_DOCX)), run="full2")  # 짝(양성): 같은 층


@pytest.mark.slow  # SLOW
def test_approval_other_timeout(tmp_path, synth, need_rhwp):
    """D2-0187 ⑦: 결과에 영향 주는 파라미터(timeout_seconds)만 다른 표본."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    ap = L.approve(env, L.base_params(d, cid, timeout_seconds=20))
    _expect_not_approved(env, _full(d, cid, ap, timeout_seconds=21), "timeout_seconds 만 다름")


@pytest.mark.slow  # SLOW
def test_approval_pilot_null_sample(tmp_path, synth, need_rhwp):
    """§0 ②: 층 무시 표본(pilot null — 「파일 몇 개만 빨리」)은 승인 근거가 될 수 없음."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    r = L.run_convert(env, L.base_params(d, cid, sample={"files": 1}, pilot=None), run_name="quick")
    assert r.returncode == 0, r.stderr[-600:]
    idp = L.Path(L.status(env, "quick", sample=True)["md"]).name
    _expect_not_approved(env, _full(d, cid, f"{L.APPROVAL_NO}@{idp}", pilot=None), "층 무시 표본")


@pytest.mark.slow  # SLOW
def test_approval_other_output_name(tmp_path, synth, need_rhwp):
    """§0: 지금 실행과 같은 산출물 이름 아래의 표본만 — 다른 이름 아래 표본은 거부."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    ap = L.approve(env, L.base_params(d, cid), out_name="other-md")
    _expect_not_approved(env, _full(d, cid, ap), "다른 산출물 이름 아래 표본")


@pytest.mark.slow  # SLOW
def test_approval_other_tool_source(tmp_path, synth, need_rhwp):
    """도구 소스 digest 가 다른 표본 — 제품 사본에 주석 한 줄을 더해 표본을 만들고, 원본 소스로 전체 실행."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    base = tmp_path / "srccopy"
    shutil.copytree(
        L.TOOL, base / "tools/hwp2md", ignore=shutil.ignore_patterns("tests", "__pycache__")
    )
    init = base / "tools/hwp2md/src/pmodel_hwp2md/__init__.py"
    init.write_text(
        init.read_text(encoding="utf-8") + "\n# te: 소스 digest 만 바꾸는 주석\n", encoding="utf-8"
    )
    old = os.environ.get("PMODEL_TE_SRC_BASE")
    os.environ["PMODEL_TE_SRC_BASE"] = str(base / "tools/hwp2md/src")
    try:
        ap = L.approve(env, L.base_params(d, cid))
    finally:
        if old is None:
            os.environ.pop("PMODEL_TE_SRC_BASE")
        else:
            os.environ["PMODEL_TE_SRC_BASE"] = old
    _expect_not_approved(env, _full(d, cid, ap), "다른 도구 소스 digest")


def _forged_sample(env, ap, edit):
    """표본 산출물 사본을 다른 id 자리에 두고 manifest 를 고침(제품 판·엔진을 진짜로 바꿀 수 없는 칸 — 꾸민 표본)."""
    src = env.output / "hwp2md/synth-md" / ap.split("@")[1]
    fake = src.parent / "fedcba987654"
    shutil.copytree(src, fake)
    m = json.loads((fake / "manifest.json").read_text(encoding="utf-8"))
    edit(m)
    (fake / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return f"{L.APPROVAL_NO}@fedcba987654"


@pytest.mark.slow  # SLOW
def test_approval_other_contract_version(tmp_path, synth, need_rhwp):
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    ap = _forged_sample(
        env,
        L.approve(env, L.base_params(d, cid)),
        lambda m: m.update(contract_version=m["contract_version"] + 1),
    )
    _expect_not_approved(env, _full(d, cid, ap), "다른 contract_version(꾸민 표본)")


@pytest.mark.slow  # SLOW
def test_approval_other_engine_probe(tmp_path, synth, need_rhwp):
    """엔진 정체(탐침 digest)가 다른 표본 — 진짜로는 precheck 가 막아 만들 수 없어 꾸민 표본. 해시만 다르면 통과(위 양성)."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)

    def edit(m):
        m["producer"]["engine_versions"]["rhwp_probe"] = "sha256:" + "0" * 64

    ap = _forged_sample(env, L.approve(env, L.base_params(d, cid)), edit)
    _expect_not_approved(env, _full(d, cid, ap), "다른 탐침 digest(꾸민 표본)")


@pytest.mark.slow  # SLOW
def test_approval_ref_form_differs_same_content(tmp_path, synth, need_rhwp):
    """D2-0192 ①: 입력은 content_id 로 비교 — ref 꼴만 다른(@v1 vs @approved) 같은 content_id 는 승인 통과(양성)."""
    env, _c, d, cid = setup(tmp_path, synth, need_rhwp)
    ap = L.approve(env, L.base_params(d, cid))
    p = _full(d, cid, ap)
    p["raw"] = {**p["raw"], "ref": p["raw"]["ref"].replace("@v1", "@approved")}
    _ok(env, p)


@pytest.mark.slow  # SLOW
def test_approval_same_ref_other_content(tmp_path, synth, need_rhwp):
    """D2-0192 ①: ref 문자열은 같아도(@v1) content_id 가 다른 입력이면 거부(음성)."""
    env, c, d, cid = setup(tmp_path, synth, need_rhwp)
    ap = L.approve(env, L.base_params(d, cid))
    c.add(synth / "hwpx/empty.hwpx", "synthsrc/files/extra/empty.hwpx")
    d2, cid2 = L.write_raw(env.output, c)  # 같은 이름(synth-raw)의 다른 판
    assert cid2 != cid
    p = _full(d2, cid2, ap)
    p["raw"] = {**p["raw"], "ref": L.art_ref(d, cid)["ref"]}
    _expect_not_approved(env, p, "ref 같고 content_id 다름")
